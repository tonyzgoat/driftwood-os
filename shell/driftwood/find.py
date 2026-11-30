"""Driftwood Find (Super+Space): apps, files, settings and calculations.

Started on demand (no daemon, no file index). File search walks your home
folder only after you have typed 2+ characters, in a background thread,
with depth and time limits so it stays light on old disks.

`driftwood-find --apps` shows every app as a grid (the dock's Apps button).
"""
import ast
import math
import operator
import os
import subprocess
import sys
import threading
import time
import urllib.parse

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

from . import panels  # noqa: E402

HOME = os.path.expanduser("~")
MAX_FILE_RESULTS = 12
FILE_WALK_SECONDS = 1.2
SKIP_DIRS = {"node_modules", "__pycache__", ".git", ".cache", ".local", ".wine", "drive_c"}

# ---------------------------------------------------------------- calculator
_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
        ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos}
_FUNCS = {k: getattr(math, k) for k in ("sqrt", "sin", "cos", "tan", "log", "log10", "log2",
                                         "exp", "floor", "ceil", "factorial", "radians", "degrees")}
_FUNCS["abs"] = abs
_FUNCS["round"] = round
_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau}


def calc(expr):
    """Safely evaluate a maths expression; returns a number or None."""
    expr = expr.strip().replace("^", "**").replace("×", "*").replace("÷", "/").replace(",", ".")
    if expr.startswith("="):
        expr = expr[1:]
    if not expr or not any(c.isdigit() for c in expr):
        return None
    if not any(c in expr for c in "+-*/%()") and not any(f in expr for f in _FUNCS):
        return None

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            left, right = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(right) > 10000:
                raise ValueError("too large")
            return _OPS[type(n.op)](left, right)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS:
            return _FUNCS[n.func.id](*[ev(a) for a in n.args])
        if isinstance(n, ast.Name) and n.id in _CONSTS:
            return _CONSTS[n.id]
        raise ValueError("unsupported")
    try:
        val = ev(ast.parse(expr, mode="eval"))
    except Exception:
        return None
    if isinstance(val, float):
        if val.is_integer() and abs(val) < 1e15:
            return int(val)
        return float("%.12g" % val)
    return val


# ---------------------------------------------------------------- matching
def score(query, *fields):
    q = query.lower()
    best = 0
    for i, f in enumerate(fields):
        if not f:
            continue
        f = f.lower()
        weight = 1.0 if i == 0 else 0.6
        if f == q:
            s = 100
        elif f.startswith(q):
            s = 80
        elif any(w.startswith(q) for w in f.replace("-", " ").split()):
            s = 60
        elif q in f:
            s = 40
        else:
            continue
        best = max(best, s * weight)
    return best


class Result:
    def __init__(self, kind, title, subtitle, icon, action, score=0):
        self.kind, self.title, self.subtitle = kind, title, subtitle
        self.icon, self.action, self.score = icon, action, score


def app_results(query, apps):
    out = []
    for app in apps:
        kw = " ".join(app.get_keywords() or []) if hasattr(app, "get_keywords") else ""
        s = score(query, app.get_display_name(), app.get_generic_name() or "", kw,
                  app.get_executable() or "")
        if s:
            out.append(Result("App", app.get_display_name(), app.get_description() or "",
                              app.get_icon(), ("app", app), s + 10))
    return out


def settings_results(query):
    out = []
    for p in panels.PANELS:
        s = score(query, p["name"], " ".join(p.get("keywords", [])))
        if s:
            out.append(Result("Setting", p["name"], "System Settings", Gio.ThemedIcon.new(p["icon"]),
                              ("setting", p["id"]), s))
    return out


def walk_files(query, stop):
    q = query.lower()
    found = []
    deadline = time.monotonic() + FILE_WALK_SECONDS
    for root, dirs, files in os.walk(HOME):
        if stop.is_set() or time.monotonic() > deadline:
            break
        depth = root[len(HOME):].count(os.sep)
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in SKIP_DIRS and depth < 6]
        for name in dirs + files:
            if q in name.lower():
                found.append(os.path.join(root, name))
                if len(found) >= MAX_FILE_RESULTS:
                    return found
    return found


# ---------------------------------------------------------------- UI
class FindWindow(Gtk.Window):
    def __init__(self, app, grid_mode=False):
        super().__init__(application=app, title="Driftwood Find")
        self.grid_mode = grid_mode
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.set_visual(visual)
            self.set_app_paintable(True)
        self.get_style_context().add_class("dw-find-window")

        self.apps = [a for a in Gio.AppInfo.get_all() if a.should_show()]
        self.apps.sort(key=lambda a: a.get_display_name().lower())
        self.file_thread_stop = threading.Event()
        self.pending = None

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.get_style_context().add_class("dw-find")
        self.add(box)

        self.entry = Gtk.SearchEntry()
        self.entry.set_placeholder_text("Search apps and files, or type a sum" if not grid_mode
                                        else "Search apps")
        self.entry.connect("changed", self.on_changed)
        self.entry.connect("activate", self.on_activate)
        box.pack_start(self.entry, False, False, 0)

        scroller = Gtk.ScrolledWindow()
        scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        box.pack_start(scroller, True, True, 0)

        if grid_mode:
            self.flow = Gtk.FlowBox()
            self.flow.set_max_children_per_line(7)
            self.flow.set_min_children_per_line(4)
            self.flow.set_selection_mode(Gtk.SelectionMode.SINGLE)
            self.flow.set_homogeneous(True)
            self.flow.set_row_spacing(10)
            self.flow.set_column_spacing(10)
            self.flow.connect("child-activated", lambda f, c: self.launch(c.result))
            scroller.add(self.flow)
            geo = self._monitor_geometry()
            self.set_default_size(int(geo.width * 0.7), int(geo.height * 0.7))
            self.populate_grid("")
        else:
            self.list = Gtk.ListBox()
            self.list.set_selection_mode(Gtk.SelectionMode.BROWSE)
            self.list.connect("row-activated", lambda l, r: self.launch(r.result))
            scroller.add(self.list)
            scroller.set_max_content_height(420)
            scroller.set_propagate_natural_height(True)
            self.set_default_size(640, -1)
            self.hint = Gtk.Label(label="Enter to open  ·  ↑↓ to choose  ·  Esc to close", xalign=0)
            self.hint.get_style_context().add_class("dw-hint")
            box.pack_end(self.hint, False, False, 2)

        self.connect("key-press-event", self.on_key)
        self.connect("focus-out-event", lambda *a: self.close())
        self.show_all()
        if not grid_mode:
            self.move_to_top_third()
        self.entry.grab_focus()

    def _monitor_geometry(self):
        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        return mon.get_workarea()

    def move_to_top_third(self):
        geo = self._monitor_geometry()
        w, _ = self.get_size()
        self.move(geo.x + (geo.width - w) // 2, geo.y + geo.height // 5)

    # ------------------------------------------------------------ results
    def on_changed(self, entry):
        q = entry.get_text().strip()
        if self.grid_mode:
            self.populate_grid(q)
            return
        self.file_thread_stop.set()
        results = []
        if q:
            v = calc(q)
            if v is not None:
                results.append(Result("Calculator", "= %s" % v, "Press Enter to copy",
                                      Gio.ThemedIcon.new("accessories-calculator"), ("copy", str(v)), 1000))
            results += app_results(q, self.apps)
            results += settings_results(q)
            results.sort(key=lambda r: -r.score)
            results = results[:8]
            results.append(Result("Web", 'Search the web for "%s"' % q, "Opens your browser",
                                  Gio.ThemedIcon.new("web-browser"), ("web", q), -1))
        self.show_results(results)
        if len(q) >= 2 and calc(q) is None:
            stop = threading.Event()
            self.file_thread_stop = stop
            threading.Thread(target=self._files_bg, args=(q, stop), daemon=True).start()

    def _files_bg(self, q, stop):
        paths = walk_files(q, stop)
        if not stop.is_set() and paths:
            GLib.idle_add(self._add_files, q, paths)

    def _add_files(self, q, paths):
        if self.entry.get_text().strip() != q:
            return False
        for p in paths:
            gfile = Gio.File.new_for_path(p)
            try:
                info = gfile.query_info("standard::icon", Gio.FileQueryInfoFlags.NONE, None)
                icon = info.get_icon()
            except GLib.Error:
                icon = Gio.ThemedIcon.new("text-x-generic")
            rel = os.path.dirname(p).replace(HOME, "~", 1)
            self._append_row(Result("File", os.path.basename(p), rel, icon, ("file", p)), before_last=True)
        self.list.show_all()
        return False

    def show_results(self, results):
        for child in self.list.get_children():
            self.list.remove(child)
        for r in results:
            self._append_row(r)
        self.list.show_all()
        first = self.list.get_row_at_index(0)
        if first:
            self.list.select_row(first)
        self.hint.set_visible(not results)

    def _append_row(self, r, before_last=False):
        row = Gtk.ListBoxRow()
        row.result = r
        h = Gtk.Box(spacing=10)
        img = Gtk.Image.new_from_gicon(r.icon, Gtk.IconSize.DND) if r.icon else Gtk.Image()
        img.set_pixel_size(32)
        h.pack_start(img, False, False, 0)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t = Gtk.Label(label=r.title, xalign=0)
        t.set_ellipsize(Pango.EllipsizeMode.END)
        v.pack_start(t, False, False, 0)
        if r.subtitle:
            s = Gtk.Label(label=r.subtitle, xalign=0)
            s.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            s.get_style_context().add_class("dw-dim")
            v.pack_start(s, False, False, 0)
        h.pack_start(v, True, True, 0)
        k = Gtk.Label(label=r.kind)
        k.get_style_context().add_class("dw-dim")
        h.pack_end(k, False, False, 4)
        row.add(h)
        if before_last:
            n = len(self.list.get_children())
            self.list.insert(row, max(0, n - 1))
        else:
            self.list.add(row)

    def populate_grid(self, q):
        for c in self.flow.get_children():
            self.flow.remove(c)
        apps = self.apps if not q else [a for a in self.apps if score(q, a.get_display_name(),
                                                                       a.get_generic_name() or "")]
        for a in apps:
            child = Gtk.FlowBoxChild()
            child.result = Result("App", a.get_display_name(), "", a.get_icon(), ("app", a))
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            img = Gtk.Image.new_from_gicon(a.get_icon(), Gtk.IconSize.DIALOG) if a.get_icon() else Gtk.Image()
            img.set_pixel_size(64)
            lbl = Gtk.Label(label=a.get_display_name())
            lbl.set_ellipsize(Pango.EllipsizeMode.END)
            lbl.set_max_width_chars(14)
            v.pack_start(img, False, False, 0)
            v.pack_start(lbl, False, False, 0)
            v.set_margin_top(8)
            v.set_margin_bottom(8)
            child.add(v)
            self.flow.add(child)
        self.flow.show_all()

    # ------------------------------------------------------------ actions
    def on_activate(self, *_):
        if self.grid_mode:
            kids = self.flow.get_selected_children() or self.flow.get_children()[:1]
            if kids:
                self.launch(kids[0].result)
            return
        row = self.list.get_selected_row() or self.list.get_row_at_index(0)
        if row:
            self.launch(row.result)

    def on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.close()
            return True
        if not self.grid_mode and ev.keyval in (Gdk.KEY_Down, Gdk.KEY_Up):
            rows = self.list.get_children()
            if not rows:
                return True
            cur = self.list.get_selected_row()
            i = cur.get_index() if cur else -1
            i = min(len(rows) - 1, i + 1) if ev.keyval == Gdk.KEY_Down else max(0, i - 1)
            self.list.select_row(rows[i])
            rows[i].grab_focus()
            self.entry.grab_focus_without_selecting()
            return True
        return False

    def launch(self, r):
        kind, val = r.action
        if kind == "app":
            val.launch([], Gdk.Display.get_default().get_app_launch_context())
        elif kind == "setting":
            subprocess.Popen(["driftwood-settings", "--panel", val], start_new_session=True)
        elif kind == "file":
            Gio.AppInfo.launch_default_for_uri(Gio.File.new_for_path(val).get_uri(), None)
        elif kind == "copy":
            cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            cb.set_text(val, -1)
            cb.store()
        elif kind == "web":
            Gio.AppInfo.launch_default_for_uri(
                "https://duckduckgo.com/?q=" + urllib.parse.quote(val), None)
        self.close()


class FindApp(Gtk.Application):
    def __init__(self, grid):
        super().__init__(application_id="org.driftwood.Find" + (".Apps" if grid else ""),
                         flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.grid = grid

    def do_activate(self):
        wins = self.get_windows()
        if wins:            # pressing the shortcut again closes it
            wins[0].close()
            return
        FindWindow(self, grid_mode=self.grid)


def main(argv=None):
    argv = argv if argv is not None else sys.argv
    grid = "--apps" in argv
    return FindApp(grid).run([argv[0]])
