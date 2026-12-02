"""Driftwood System Settings: one window, a grid of panels.

Driftwood's own panels are built here; the rest open the Xfce tool for the
job (see panels.py). `driftwood-settings --panel ID` opens one directly.
"""
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import threading

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402

from . import DATA_DIR, appearance, bottles, config, keyboard, panels, runtimes, version  # noqa: E402

ROOT_HELPER = "/usr/lib/driftwood/root-helper"


def heading(text):
    l = Gtk.Label(label=text, xalign=0)
    l.get_style_context().add_class("dw-heading")
    return l


def dim(text, wrap=True):
    l = Gtk.Label(label=text, xalign=0, wrap=wrap)
    l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    l.get_style_context().add_class("dw-dim")
    return l


def row(label, widget, sub=None):
    h = Gtk.Box(spacing=12)
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    v.pack_start(Gtk.Label(label=label, xalign=0), False, False, 0)
    if sub:
        v.pack_start(dim(sub), False, False, 0)
    h.pack_start(v, True, True, 0)
    h.pack_end(widget, False, False, 0)
    widget.set_valign(Gtk.Align.CENTER)
    return h


def page():
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    v.set_border_width(24)
    s = Gtk.ScrolledWindow()
    s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    s.add(v)
    return s, v


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return "%.0f %s" % (n, unit) if unit in ("B", "KB") else "%.1f %s" % (n, unit)
        n /= 1024.0
    return "%.1f PB" % n


def run_privileged(args, on_done=None):
    """Run the root helper in a background thread; callback(rc, output) on the UI thread."""
    def work():
        p = subprocess.run(["pkexec", ROOT_HELPER] + args, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True)
        if on_done:
            GLib.idle_add(on_done, p.returncode, p.stdout)
    threading.Thread(target=work, daemon=True).start()


class SettingsWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="System Settings")
        self.set_default_size(860, 600)
        self.set_icon_name("preferences-system")
        self.settings = config.load()

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.add(outer)
        bar = Gtk.Box(spacing=8)
        bar.set_border_width(8)
        self.back = Gtk.Button.new_from_icon_name("go-previous-symbolic", Gtk.IconSize.BUTTON)
        self.back.get_style_context().add_class("flat")
        self.back.connect("clicked", lambda *_: self.show_home())
        self.title = Gtk.Label(label="System Settings")
        self.title.get_style_context().add_class("dw-heading")
        self.search = Gtk.SearchEntry(placeholder_text="Search settings")
        self.search.connect("search-changed", lambda *_: self.filter_home())
        bar.pack_start(self.back, False, False, 0)
        bar.pack_start(self.title, False, False, 6)
        bar.pack_end(self.search, False, False, 0)
        outer.pack_start(bar, False, False, 0)
        outer.pack_start(Gtk.Separator(), False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(0 if self.settings.get("reduce_effects") else 150)
        outer.pack_start(self.stack, True, True, 0)
        self.build_home()
        self.pages = {}
        self.show_all()
        self.show_home()

    # ---------------------------------------------------------------- home
    def build_home(self):
        scroller, v = page()
        self.tiles = []
        for group in panels.GROUPS:
            items = [p for p in panels.PANELS if p["group"] == group and panels.available(p)]
            if not items:
                continue
            lbl = Gtk.Label(label=group, xalign=0)
            lbl.get_style_context().add_class("dw-dim")
            v.pack_start(lbl, False, False, 0)
            flow = Gtk.FlowBox()
            flow.set_selection_mode(Gtk.SelectionMode.NONE)
            flow.set_max_children_per_line(6)
            flow.set_min_children_per_line(3)
            flow.set_row_spacing(10)
            flow.set_column_spacing(10)
            flow.set_homogeneous(True)
            for p in items:
                btn = Gtk.Button()
                btn.get_style_context().add_class("dw-tile")
                btn.get_style_context().add_class("flat")
                b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
                img = Gtk.Image.new_from_icon_name(p["icon"], Gtk.IconSize.DIALOG)
                img.set_pixel_size(40)
                b.pack_start(img, False, False, 0)
                name = Gtk.Label(label=p["name"], justify=Gtk.Justification.CENTER, wrap=True)
                name.set_max_width_chars(14)
                b.pack_start(name, False, False, 0)
                btn.add(b)
                btn.connect("clicked", lambda _b, pid=p["id"]: self.open_panel(pid))
                flow.add(btn)
                self.tiles.append((p, btn, flow))
            v.pack_start(flow, False, False, 0)
        self.stack.add_named(scroller, "home")

    def filter_home(self):
        q = self.search.get_text().strip().lower()
        if self.stack.get_visible_child_name() != "home":
            self.show_home()
        for p, btn, _flow in self.tiles:
            hay = (p["name"] + " " + " ".join(p.get("keywords", []))).lower()
            btn.get_parent().set_visible(not q or q in hay)   # the FlowBoxChild

    def show_home(self):
        self.stack.set_visible_child_name("home")
        self.back.set_sensitive(False)
        self.title.set_text("System Settings")

    def open_panel(self, pid):
        p = panels.by_id(pid)
        if not p:
            return
        if not p.get("builtin"):
            subprocess.Popen(p["exec"], start_new_session=True)
            return
        if pid not in self.pages:
            builder = getattr(self, "panel_" + pid)
            widget = builder()
            widget.show_all()
            self.stack.add_named(widget, pid)
            self.pages[pid] = widget
        self.stack.set_visible_child_name(pid)
        self.back.set_sensitive(True)
        self.title.set_text(p["name"])

    def save(self, **kw):
        self.settings = config.update(**kw)

    # ---------------------------------------------------------- Appearance
    def panel_appearance(self):
        s, v = page()
        v.pack_start(heading("Mode"), False, False, 0)
        modes = Gtk.Box(spacing=10)
        light = Gtk.RadioButton.new_with_label(None, "Light")
        dark = Gtk.RadioButton.new_with_label_from_widget(light, "Dark")
        (dark if self.settings["mode"] == "dark" else light).set_active(True)
        light.connect("toggled", lambda b: b.get_active() and self.set_mode("light"))
        dark.connect("toggled", lambda b: b.get_active() and self.set_mode("dark"))
        modes.pack_start(light, False, False, 0)
        modes.pack_start(dark, False, False, 0)
        v.pack_start(modes, False, False, 0)

        v.pack_start(heading("Accent colour"), False, False, 0)
        accents = Gtk.Box(spacing=8)
        group = None
        for key, (label, hexcol) in config.ACCENTS.items():
            btn = Gtk.RadioButton.new_from_widget(group)
            group = group or btn
            btn.set_mode(False)
            btn.set_tooltip_text(label)
            swatch = Gtk.DrawingArea()
            swatch.set_size_request(26, 26)
            swatch.connect("draw", self._draw_swatch, hexcol)
            btn.add(swatch)
            btn.get_style_context().add_class("flat")
            if key == self.settings["accent"]:
                btn.set_active(True)
            btn.connect("toggled", lambda b, k=key: b.get_active() and self.set_accent(k))
            accents.pack_start(btn, False, False, 0)
        v.pack_start(accents, False, False, 0)

        v.pack_start(heading("Wallpaper"), False, False, 0)
        flow = Gtk.FlowBox()
        flow.set_max_children_per_line(4)
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        auto = Gtk.Button(label="Match light/dark mode")
        auto.connect("clicked", lambda *_: self.set_wallpaper("auto"))
        v.pack_start(auto, False, False, 0)
        for path in appearance.wallpapers():
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, 176, 99, False)
            except GLib.Error:
                continue
            btn = Gtk.Button()
            btn.add(Gtk.Image.new_from_pixbuf(pb))
            btn.set_tooltip_text(os.path.splitext(os.path.basename(path))[0].title())
            btn.connect("clicked", lambda _b, p=path: self.set_wallpaper(p))
            flow.add(btn)
        pick = Gtk.Button(label="Choose a picture…")
        pick.connect("clicked", self.choose_wallpaper)
        v.pack_start(flow, False, False, 0)
        v.pack_start(pick, False, False, 0)
        return s

    def _draw_swatch(self, area, cr, hexcol):
        r, g, b = (int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
        w, h = area.get_allocated_width(), area.get_allocated_height()
        cr.arc(w / 2, h / 2, min(w, h) / 2 - 1, 0, 6.2832)
        cr.set_source_rgb(r, g, b)
        cr.fill()

    def set_mode(self, mode):
        self.save(mode=mode)
        appearance.apply_appearance(self.settings)

    def set_accent(self, key):
        self.save(accent=key)
        appearance.apply_appearance(self.settings)

    def set_wallpaper(self, path):
        self.save(wallpaper=path if path == "auto" else
                  (os.path.splitext(os.path.basename(path))[0]
                   if path.startswith(appearance.WALLPAPER_DIR) else path))
        appearance.set_wallpaper(appearance.wallpaper_path(self.settings))

    def choose_wallpaper(self, *_):
        d = Gtk.FileChooserNative.new("Choose a wallpaper", self, Gtk.FileChooserAction.OPEN, "Use", "Cancel")
        f = Gtk.FileFilter()
        f.add_pixbuf_formats()
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.ACCEPT:
            self.set_wallpaper(d.get_filename())

    # ---------------------------------------------------------------- Dock
    def panel_dock(self):
        s, v = page()
        hide = Gtk.Switch(active=self.settings.get("dock_autohide", False))
        hide.connect("notify::active", lambda w, _p: (self.save(dock_autohide=w.get_active()),
                                                      appearance.set_dock(self.settings)))
        v.pack_start(row("Hide the dock when a window covers it", hide), False, False, 0)
        size = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 36, 80, 2)
        size.set_value(self.settings.get("dock_size", 56))
        size.set_size_request(220, -1)
        size.connect("value-changed", lambda w: (self.save(dock_size=int(w.get_value())),
                                                 appearance.set_dock(self.settings)))
        v.pack_start(row("Dock size", size), False, False, 0)
        icons = Gtk.Switch(active=appearance.desktop_icons_enabled())
        icons.connect("notify::active", lambda w, _p: appearance.set_desktop_icons(w.get_active()))
        v.pack_start(row("Show files on the desktop", icons), False, False, 0)
        v.pack_start(dim("Off by default: showing desktop files keeps the file manager and the "
                         "thumbnail service running, about 50 MB of memory."), False, False, 0)
        v.pack_start(dim("Pin an app: right-click its icon in the dock and choose “Pin to Dock”, "
                         "or drag it from the Applications grid onto the dock. "
                         "Drop files on the Trash to delete them."), False, False, 0)
        v.pack_start(dim("Magnification isn't available in the Xfce-based dock; Driftwood keeps "
                         "the dock static, which is also lighter on old graphics chips."), False, False, 0)
        adv = Gtk.Button(label="Advanced panel settings…")
        adv.connect("clicked", lambda *_: subprocess.Popen(["xfce4-panel", "--preferences"]))
        v.pack_start(adv, False, False, 0)
        return s

    # ------------------------------------------------------------- Effects
    def panel_effects(self):
        s, v = page()
        sw = Gtk.Switch(active=self.settings.get("reduce_effects", False))

        def toggled(w, _p):
            self.save(reduce_effects=w.get_active())
            appearance.apply_effects(self.settings)
        sw.connect("notify::active", toggled)
        v.pack_start(row("Reduce effects", sw,
                         "Turns off the compositor: no shadows, rounded corners, transparency, "
                         "blur or animations. Saves 20–60 MB of RAM and helps very old "
                         "or VM graphics."), False, False, 0)
        return s

    # ------------------------------------------------------------ Keyboard
    def panel_keyboard(self):
        s, v = page()
        v.pack_start(heading("Shortcuts"), False, False, 0)
        for k, what in (("Super+Space", "Driftwood Find"), ("Super+Tab", "Overview of all windows"),
                        ("Super+Q / Super+W", "Close window"), ("Super+M", "Minimise"),
                        ("Super+L", "Lock screen"), ("Super+Shift+3 / 4", "Screenshot (screen / area)")):
            v.pack_start(row(what, Gtk.Label(label=k)), False, False, 0)
        v.pack_start(Gtk.Separator(), False, False, 4)
        sw = Gtk.Switch(active=keyboard.mac_shortcuts_enabled())
        sw.set_sensitive(keyboard.keyd_available())
        sub = ("Super+C, V, X, Z, A, S, F, T, N, O, P and R act like Ctrl+… in every app. "
               "Ctrl shortcuts keep working too. Needs your password once.")
        if not keyboard.keyd_available():
            sub = "Not available: the keyd package isn't installed on this system."

        def toggled(w, _p):
            def done(rc, out):
                if rc != 0:
                    w.handler_block_by_func(toggled)
                    w.set_active(not w.get_active())
                    w.handler_unblock_by_func(toggled)
            run_privileged(["keyd-on" if w.get_active() else "keyd-off"], done)
        sw.connect("notify::active", toggled)
        v.pack_start(row("Mac-style shortcuts (Super as Ctrl)", sw, sub), False, False, 0)
        more = Gtk.Button(label="Layouts and all shortcuts…")
        more.connect("clicked", lambda *_: subprocess.Popen(["xfce4-keyboard-settings"]))
        v.pack_start(more, False, False, 0)
        return s

    # -------------------------------------------------------- Windows Apps
    def panel_winapps(self):
        from . import winapps_panel
        return winapps_panel.build(self)

    # ------------------------------------------------------- Optional apps
    OPTIONAL_APPS = [
        ("libreoffice", "LibreOffice", "Office suite: documents, spreadsheets, presentations (~ 350 MB).",
         "libreoffice-writer"),
        ("thunderbird", "Thunderbird", "Email and calendar (~ 120 MB).", "thunderbird"),
        ("printing", "Printing", "Printer support (CUPS) and the printer settings tool (~ 40 MB).", "cupsd"),
        ("winvm", "Windows VM support", "QEMU/KVM, to run a Windows installation you provide (~ 150 MB).",
         "qemu-system-x86_64"),
    ]

    def panel_apps(self):
        s, v = page()
        v.pack_start(dim("These are left off the installer image to keep it small. "
                         "They come from Debian's archive (free software) and need an internet "
                         "connection."), False, False, 0)
        for key, name, desc, probe in self.OPTIONAL_APPS:
            installed = shutil.which(probe) is not None or os.path.exists("/usr/sbin/" + probe)
            btn = Gtk.Button(label="Installed" if installed else "Install")
            btn.set_sensitive(not installed)
            if not installed:
                btn.get_style_context().add_class("suggested-action")

            def click(b, k=key):
                b.set_sensitive(False)
                b.set_label("Installing…")
                run_privileged(["install", k], lambda rc, out, b=b: b.set_label(
                    "Installed" if rc == 0 else "Failed — try again") or b.set_sensitive(rc != 0))
            btn.connect("clicked", click)
            v.pack_start(row(name, btn, desc), False, False, 0)
        store = Gtk.Button(label="Browse more apps in the App Store…")
        store.connect("clicked", lambda *_: subprocess.Popen(["gnome-software"]))
        v.pack_start(store, False, False, 6)
        return s

    # ------------------------------------------------------------- Updates
    def panel_updates(self):
        s, v = page()
        v.pack_start(dim("Driftwood is built on Debian stable and receives Debian's security "
                         "updates. Nothing updates in the background: check here or in the App Store."),
                     False, False, 0)
        status = dim("")
        out = Gtk.TextView(editable=False, monospace=True)
        out.set_size_request(-1, 220)
        sc = Gtk.ScrolledWindow()
        sc.add(out)
        btn = Gtk.Button(label="Check for and install updates")
        btn.get_style_context().add_class("suggested-action")

        def click(b):
            b.set_sensitive(False)
            status.set_text("Updating… this can take a while.")

            def done(rc, text):
                out.get_buffer().set_text(text[-20000:])
                status.set_text("Up to date." if rc == 0 else "Update failed (see log).")
                b.set_sensitive(True)
            run_privileged(["update"], done)
        btn.connect("clicked", click)
        auto = Gtk.Switch(active=os.path.exists("/etc/apt/apt.conf.d/52driftwood-unattended"))
        auto.connect("notify::active", lambda w, _p: run_privileged(
            ["auto-updates", "on" if w.get_active() else "off"]))
        v.pack_start(row("Install security updates automatically (daily)", auto), False, False, 0)
        v.pack_start(btn, False, False, 0)
        v.pack_start(status, False, False, 0)
        v.pack_start(sc, True, True, 0)
        return s

    # --------------------------------------------------------------- About
    def panel_about(self):
        s, v = page()
        logo = "/usr/share/driftwood/logo/driftwood-logo.svg"
        if os.path.exists(logo):
            v.pack_start(Gtk.Image.new_from_pixbuf(
                GdkPixbuf.Pixbuf.new_from_file_at_size(logo, 96, 96)), False, False, 0)
        t = Gtk.Label()
        t.set_markup("<span size='x-large' weight='bold'>Driftwood</span>\nVersion %s"
                     % GLib.markup_escape_text(version()))
        t.set_justify(Gtk.Justification.CENTER)
        v.pack_start(t, False, False, 0)
        grid = Gtk.Grid(column_spacing=18, row_spacing=6, halign=Gtk.Align.CENTER)
        for i, (k, val) in enumerate(self._about_facts()):
            a = Gtk.Label(label=k, xalign=1)
            a.get_style_context().add_class("dw-dim")
            grid.attach(a, 0, i, 1, 1)
            grid.attach(Gtk.Label(label=val, xalign=0, selectable=True), 1, i, 1, 1)
        v.pack_start(grid, False, False, 8)
        v.pack_start(dim("Driftwood is free software built on Debian, Xfce and Wine. Its look and "
                         "artwork are original."), False, False, 0)
        return s

    def _about_facts(self):
        facts = []
        try:
            with open("/proc/cpuinfo") as f:
                m = re.search(r"model name\s*:\s*(.*)", f.read())
            facts.append(("Processor", "%s (%d threads)" % (m.group(1).strip() if m else platform.machine(),
                                                           os.cpu_count() or 1)))
        except OSError:
            pass
        try:
            with open("/proc/meminfo") as f:
                mem = dict(l.split(":", 1) for l in f if ":" in l)
            total = int(mem["MemTotal"].split()[0]) * 1024
            avail = int(mem["MemAvailable"].split()[0]) * 1024
            facts.append(("Memory", "%s (%s in use)" % (human(total), human(total - avail))))
        except (OSError, KeyError, ValueError):
            pass
        st = os.statvfs("/")
        facts.append(("Disk", "%s free of %s" % (human(st.f_bavail * st.f_frsize), human(st.f_blocks * st.f_frsize))))
        gpu = subprocess.run("lspci | grep -iE 'vga|3d|display' | head -n1 | cut -d: -f3",
                             shell=True, stdout=subprocess.PIPE, text=True).stdout.strip()
        if gpu:
            facts.append(("Graphics", gpu))
        facts.append(("Kernel", platform.release()))
        try:
            deb = open("/etc/debian_version").read().strip()
            facts.append(("Debian base", deb))
        except OSError:
            pass
        try:
            wine = dict(l.strip().split("=", 1) for l in open(os.path.join(DATA_DIR, "wine-versions")) if "=" in l)
            facts.append(("Wine", wine.get("wine", "?")))
        except OSError:
            pass
        facts.append(("Mode", "Live session" if "boot=live" in open("/proc/cmdline").read() else "Installed"))
        return facts


class SettingsApp(Gtk.Application):
    def __init__(self, panel=None):
        super().__init__(application_id="org.driftwood.Settings",
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.panel = panel
        self.win = None

    def do_command_line(self, cmdline):
        args = cmdline.get_arguments()
        panel = args[args.index("--panel") + 1] if "--panel" in args and args.index("--panel") + 1 < len(args) else None
        if not self.win:
            self.win = SettingsWindow(self)
        if panel:
            self.win.open_panel(panel)
        self.win.present()
        return 0


def main(argv=None):
    argv = argv if argv is not None else sys.argv
    return SettingsApp().run(argv)
