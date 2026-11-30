"""Settings › Windows Apps: bottles, runtimes, compatibility list, VM fallback."""
import json
import os
import shutil
import subprocess
import threading

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

from . import DATA_DIR, bottles, runtimes  # noqa: E402

COMPAT_FILE = os.path.join(DATA_DIR, "windows-compat.json")
USER_RESULTS = os.path.join(bottles.DATA_HOME, "driftwood", "compat-results.json")
BADGE = {"works": ("Works", "dw-badge-works"), "tweaks": ("Works with tweaks", "dw-badge-tweaks"),
         "broken": ("Doesn't work", "dw-badge-broken"), "untested": ("Not tested yet", "dw-badge-untested")}


def _dim(text):
    l = Gtk.Label(label=text, xalign=0, wrap=True)
    l.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
    l.get_style_context().add_class("dw-dim")
    return l


def _heading(text):
    l = Gtk.Label(label=text, xalign=0)
    l.get_style_context().add_class("dw-heading")
    return l


class LogWindow(Gtk.Window):
    """Runs a command and streams its output; used for winetricks."""
    def __init__(self, title, cmd, env, on_done=None):
        super().__init__(title=title)
        self.set_default_size(620, 380)
        self.set_border_width(10)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.status = Gtk.Label(label="Working… downloads can take several minutes.", xalign=0)
        self.view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.CHAR)
        sc = Gtk.ScrolledWindow()
        sc.add(self.view)
        v.pack_start(self.status, False, False, 0)
        v.pack_start(sc, True, True, 0)
        self.add(v)
        self.show_all()
        self.on_done = on_done
        threading.Thread(target=self._run, args=(cmd, env), daemon=True).start()

    def _append(self, text):
        buf = self.view.get_buffer()
        buf.insert(buf.get_end_iter(), text)
        self.view.scroll_to_iter(buf.get_end_iter(), 0, False, 0, 0)
        return False

    def _run(self, cmd, env):
        p = subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in p.stdout:
            GLib.idle_add(self._append, line)
        rc = p.wait()
        GLib.idle_add(self.status.set_text, "Finished." if rc == 0 else "Failed (exit code %d)." % rc)
        if self.on_done:
            GLib.idle_add(self.on_done, rc)


def confirm_runtime(parent, rt):
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=Gtk.MessageType.QUESTION,
                          buttons=Gtk.ButtonsType.NONE, text="Download %s?" % rt["name"])
    d.format_secondary_text(
        "%s\n\nDownloaded from: %s\nSize: %s\nLicence: %s\n\n"
        "Nothing is downloaded until you press Download." %
        (rt["what"], rt["source"], rt["size"], rt["licence"]))
    d.add_button("Cancel", Gtk.ResponseType.CANCEL)
    ok = d.add_button("Download", Gtk.ResponseType.OK)
    ok.get_style_context().add_class("suggested-action")
    r = d.run()
    d.destroy()
    return r == Gtk.ResponseType.OK


def load_compat():
    try:
        data = json.load(open(COMPAT_FILE))
    except (OSError, ValueError):
        data = {"apps": []}
    try:
        user = json.load(open(USER_RESULTS))
        for app in data["apps"]:
            if app["id"] in user:
                app["user_result"] = user[app["id"]]
    except (OSError, ValueError):
        pass
    return data


def build(win):
    s = Gtk.ScrolledWindow()
    s.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    v.set_border_width(24)
    s.add(v)

    wine_ver = "not installed"
    try:
        for line in open(os.path.join(DATA_DIR, "wine-versions")):
            if line.startswith("wine="):
                wine_ver = line.split("=", 1)[1].strip()
    except OSError:
        if shutil.which("wine"):
            wine_ver = subprocess.run(["wine", "--version"], stdout=subprocess.PIPE, text=True).stdout.strip()
    v.pack_start(_dim(
        "Double-click any .exe or .msi to run it. Driftwood uses Wine (%s), which runs many — "
        "but not all — Windows programs. Games with anti-cheat, programs that install drivers, "
        "and most Adobe/Autodesk suites won't run; for those, use a Windows virtual machine below."
        % wine_ver), False, False, 0)

    vk = bottles.vulkan_available()
    v.pack_start(_dim("3D: " + ("a Vulkan GPU was found, so DXVK can be enabled per bottle for faster games."
                                if vk else "no Vulkan GPU found (normal in a VM). Windows 3D apps use "
                                "WineD3D over OpenGL and may be slow or not start.")), False, False, 0)

    # ---------------------------------------------------------------- bottles
    v.pack_start(_heading("App bottles"), False, False, 0)
    bottle_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    v.pack_start(bottle_box, False, False, 0)

    def refresh():
        for c in bottle_box.get_children():
            bottle_box.remove(c)
        bl = bottles.list_bottles()
        if not bl:
            bottle_box.pack_start(_dim("No bottles yet. They're created when you open a Windows "
                                       "installer, or here:"), False, False, 0)
        for b in bl:
            bottle_box.pack_start(bottle_row(win, b, refresh, vk), False, False, 0)
        new = Gtk.Button(label="New bottle…")
        new.connect("clicked", lambda *_: new_bottle(win, refresh))
        bottle_box.pack_start(new, False, False, 0)
        bottle_box.show_all()
    refresh()

    # ---------------------------------------------------------------- runtimes
    v.pack_start(_heading("Runtimes and fonts"), False, False, 0)
    v.pack_start(_dim("Installed into one bottle at a time, only when you ask. Each shows what it "
                      "downloads and its licence first. None of these are on the Driftwood image."),
                 False, False, 0)
    rt_bottle = Gtk.ComboBoxText()

    def fill_rt_bottles(*_):
        rt_bottle.remove_all()
        for b in bottles.list_bottles():
            rt_bottle.append(b["id"], b["name"])
        rt_bottle.set_active(0)
    fill_rt_bottles()
    h = Gtk.Box(spacing=8)
    h.pack_start(Gtk.Label(label="Bottle:"), False, False, 0)
    h.pack_start(rt_bottle, False, False, 0)
    v.pack_start(h, False, False, 0)
    for rt in runtimes.RUNTIMES:
        if rt["id"] == "dxvk" and not vk:
            continue
        r = Gtk.Box(spacing=12)
        lbls = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        lbls.pack_start(Gtk.Label(label=rt["name"], xalign=0), False, False, 0)
        lbls.pack_start(_dim("%s  ·  %s" % (rt["size"], rt["licence"].split(":")[0].split("(")[0].strip())),
                        False, False, 0)
        r.pack_start(lbls, True, True, 0)
        btn = Gtk.Button(label="Install…")

        def click(_b, rt=rt):
            bid = rt_bottle.get_active_id() or bottles.ensure_default()
            if confirm_runtime(win, rt):
                LogWindow("Installing %s" % rt["name"], ["winetricks", "--unattended"] + rt["verbs"],
                          bottles.env(bid))
        btn.connect("clicked", click)
        r.pack_end(btn, False, False, 0)
        v.pack_start(r, False, False, 0)

    # ---------------------------------------------------------------- compat
    v.pack_start(_heading("Compatibility list"), False, False, 0)
    data = load_compat()
    v.pack_start(_dim(data.get("note", "Ratings come from Driftwood's own test runs. "
                                       "“Not tested yet” means exactly that.")), False, False, 0)
    grid = Gtk.Grid(column_spacing=16, row_spacing=6)
    for i, app in enumerate(data.get("apps", [])):
        name = Gtk.Label(label=app["name"], xalign=0)
        rating = app.get("user_result", {}).get("rating") or app.get("rating", "untested")
        text, cls = BADGE.get(rating, BADGE["untested"])
        badge = Gtk.Label(label=text, xalign=0)
        badge.get_style_context().add_class(cls)
        note = _dim(app.get("notes", ""))
        grid.attach(name, 0, i, 1, 1)
        grid.attach(badge, 1, i, 1, 1)
        grid.attach(note, 2, i, 1, 1)
    v.pack_start(grid, False, False, 0)

    # ---------------------------------------------------------------- VM
    v.pack_start(_heading("When Wine isn't enough"), False, False, 0)
    v.pack_start(_dim("Run a full copy of Windows in a virtual machine. You provide the Windows "
                      "installer (.iso) and a valid licence — Driftwood doesn't include Windows. "
                      "Windows 10/11 need at least 4 GB of RAM for the VM itself, so this is only "
                      "practical on PCs with 8 GB or more."), False, False, 0)
    vm = Gtk.Button(label="Run in a Windows VM…")
    vm.connect("clicked", lambda *_: subprocess.Popen(["driftwood-winvm"], start_new_session=True))
    v.pack_start(vm, False, False, 0)
    return s


def bottle_row(win, b, refresh, vk):
    frame = Gtk.Frame()
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    box.set_border_width(10)
    frame.add(box)
    top = Gtk.Box(spacing=10)
    title = Gtk.Label(xalign=0)
    title.set_markup("<b>%s</b>" % GLib.markup_escape_text(b["name"]))
    top.pack_start(title, True, True, 0)
    ver = Gtk.ComboBoxText()
    for vid, label in bottles.WINDOWS_VERSIONS:
        ver.append(vid, label)
    ver.set_active_id(b.get("windows", "win10"))
    ver.connect("changed", lambda c: threading.Thread(
        target=bottles.set_windows_version, args=(b["id"], c.get_active_id()), daemon=True).start())
    top.pack_end(ver, False, False, 0)
    box.pack_start(top, False, False, 0)

    apps = ", ".join(a["name"] for a in b.get("apps", [])) or "no shortcuts"
    box.pack_start(_dim("Apps: %s  ·  %s on disk" % (apps, _human(bottles.disk_usage(b["id"])))), False, False, 0)

    btns = Gtk.Box(spacing=6)

    def add(label, fn):
        bt = Gtk.Button(label=label)
        bt.connect("clicked", lambda *_: fn())
        btns.pack_start(bt, False, False, 0)

    def run_program():
        d = Gtk.FileChooserNative.new("Run a program in %s" % b["name"], win, Gtk.FileChooserAction.OPEN, "Run", "Cancel")
        f = Gtk.FileFilter()
        f.set_name("Windows programs")
        for pat in ("*.exe", "*.msi", "*.bat", "*.lnk", "*.EXE", "*.MSI"):
            f.add_pattern(pat)
        d.add_filter(f)
        d.set_current_folder(os.path.join(bottles.prefix(b["id"]), "drive_c"))
        if d.run() == Gtk.ResponseType.ACCEPT:
            bottles.run(b["id"], d.get_filename())

    def add_shortcut():
        d = Gtk.FileChooserNative.new("Choose the app's .exe", win, Gtk.FileChooserAction.OPEN, "Add", "Cancel")
        d.set_current_folder(os.path.join(bottles.prefix(b["id"]), "drive_c"))
        if d.run() == Gtk.ResponseType.ACCEPT:
            app = bottles.make_launcher(b["id"], d.get_filename())
            data = bottles.load(b["id"])
            data["apps"].append(app)
            bottles.save(data)
            refresh()

    def dll_overrides():
        dlg = Gtk.Dialog(title="DLL overrides — %s" % b["name"], transient_for=win, modal=True)
        dlg.add_button("Close", Gtk.ResponseType.CLOSE)
        area = dlg.get_content_area()
        area.set_border_width(12)
        area.set_spacing(8)
        area.add(_dim("Tell Wine to prefer a Windows (native) DLL the app ships, or Wine's own "
                      "(builtin). Only change this if a guide for your app says so."))
        h = Gtk.Box(spacing=6)
        name = Gtk.Entry(placeholder_text="e.g. d3dx9_43")
        mode = Gtk.ComboBoxText()
        for m in ("native,builtin", "builtin,native", "native", "builtin", "disabled"):
            mode.append(m, m)
        mode.set_active(0)
        addb = Gtk.Button(label="Set")
        h.pack_start(name, True, True, 0)
        h.pack_start(mode, False, False, 0)
        h.pack_start(addb, False, False, 0)
        area.add(h)
        lst = Gtk.Label(xalign=0)

        def show():
            ov = bottles.load(b["id"])["dll_overrides"]
            lst.set_text("\n".join("%s = %s" % kv for kv in sorted(ov.items())) or "No overrides.")
        addb.connect("clicked", lambda *_: (bottles.set_dll_override(
            b["id"], name.get_text().strip(), "" if mode.get_active_id() == "disabled" else mode.get_active_id()),
            show()) if name.get_text().strip() else None)
        show()
        area.add(lst)
        dlg.show_all()
        dlg.run()
        dlg.destroy()

    def delete():
        d = Gtk.MessageDialog(transient_for=win, modal=True, message_type=Gtk.MessageType.WARNING,
                              buttons=Gtk.ButtonsType.NONE, text="Delete the “%s” bottle?" % b["name"])
        d.format_secondary_text("This removes the bottle, every program installed in it, its settings "
                                "and its shortcuts. Files you saved to your own folders are kept. "
                                "This can't be undone.")
        d.add_button("Cancel", Gtk.ResponseType.CANCEL)
        x = d.add_button("Delete", Gtk.ResponseType.OK)
        x.get_style_context().add_class("destructive-action")
        if d.run() == Gtk.ResponseType.OK:
            bottles.delete(b["id"])
            refresh()
        d.destroy()

    add("Run program…", run_program)
    add("Add app shortcut…", add_shortcut)
    add("DLL overrides…", dll_overrides)
    add("Open C: drive", lambda: subprocess.Popen(["exo-open", os.path.join(bottles.prefix(b["id"]), "drive_c")]))
    add("Wine settings", lambda: subprocess.Popen([bottles.wine_cmd(), "winecfg"], env=bottles.env(b["id"])))
    add("Delete…", delete)
    box.pack_start(btns, False, False, 0)

    if vk:
        sw = Gtk.Switch(active=b.get("dxvk", False))

        def toggled(w, _p):
            if w.get_active():
                rt = runtimes.by_id("dxvk")
                if not confirm_runtime(win, rt):
                    w.set_active(False)
                    return
                LogWindow("Enabling DXVK", ["winetricks", "--unattended", "dxvk", "vkd3d"], bottles.env(b["id"]),
                          on_done=lambda rc: _mark_dxvk(b["id"], rc == 0))
            else:
                threading.Thread(target=bottles.set_dxvk, args=(b["id"], False), daemon=True).start()
        sw.connect("notify::active", toggled)
        h = Gtk.Box(spacing=8)
        h.pack_start(Gtk.Label(label="Faster 3D with DXVK / VKD3D-Proton", xalign=0), True, True, 0)
        h.pack_end(sw, False, False, 0)
        box.pack_start(h, False, False, 0)
    return frame


def _mark_dxvk(bid, ok):
    if ok:
        d = bottles.load(bid)
        d["dxvk"] = True
        bottles.save(d)


def new_bottle(win, refresh):
    dlg = Gtk.Dialog(title="New bottle", transient_for=win, modal=True)
    dlg.add_button("Cancel", Gtk.ResponseType.CANCEL)
    ok = dlg.add_button("Create", Gtk.ResponseType.OK)
    ok.get_style_context().add_class("suggested-action")
    area = dlg.get_content_area()
    area.set_border_width(12)
    area.set_spacing(8)
    name = Gtk.Entry(placeholder_text="Name, e.g. Notepad++")
    ver = Gtk.ComboBoxText()
    for vid, label in bottles.WINDOWS_VERSIONS:
        ver.append(vid, label)
    ver.set_active_id("win10")
    area.add(name)
    area.add(ver)
    dlg.show_all()
    if dlg.run() == Gtk.ResponseType.OK and name.get_text().strip():
        n, wv = name.get_text().strip(), ver.get_active_id()
        dlg.destroy()

        def work():
            bottles.create(n, wv)
            GLib.idle_add(refresh)
        threading.Thread(target=work, daemon=True).start()
    else:
        dlg.destroy()


def _human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return "%.0f %s" % (n, unit)
        n /= 1024.0
    return "%.1f TB" % n
