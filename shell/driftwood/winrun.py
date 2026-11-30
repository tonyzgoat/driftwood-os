"""Handler for double-clicked .exe / .msi / .bat / .lnk files.

Installers (setup.exe, *.msi, anything that looks like one) get the
"where should this go?" dialog: a new app bottle, an existing bottle, or
run once in the shared bottle. Everything else runs straight away in the
shared bottle — unless it lives inside a bottle already, in which case it
runs in that bottle.
"""
import os
import re
import sys
import threading

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from . import bottles  # noqa: E402

INSTALLER_RE = re.compile(r"(setup|install|installer|_inst|-x64|-win64|-win32|\.msi$)", re.I)


def looks_like_installer(path):
    return path.lower().endswith(".msi") or bool(INSTALLER_RE.search(os.path.basename(path)))


def bottle_owning(path):
    real = os.path.realpath(path)
    root = os.path.realpath(bottles.ROOT)
    if real.startswith(root + os.sep):
        return real[len(root) + 1:].split(os.sep)[0]
    return None


class Chooser(Gtk.Dialog):
    def __init__(self, path):
        super().__init__(title="Open Windows program")
        self.path = path
        self.set_default_size(460, -1)
        self.set_border_width(14)
        self.set_position(Gtk.WindowPosition.CENTER)
        name = os.path.basename(path)
        guess = re.sub(INSTALLER_RE, "", os.path.splitext(name)[0]).strip(" -_.") or "New app"
        guess = re.sub(r"[-_.]?v?\d+(\.\d+)*.*$", "", guess).strip(" -_.") or guess

        box = self.get_content_area()
        box.set_spacing(10)
        title = Gtk.Label(xalign=0)
        title.set_markup("<b>%s</b>" % GLib.markup_escape_text(name))
        box.add(title)
        info = Gtk.Label(xalign=0, wrap=True)
        info.set_text("This is a Windows program. Driftwood runs it with Wine, which works for many "
                      "programs but not all. Each app can live in its own “bottle” so a problem "
                      "with one app can't affect the others.")
        info.get_style_context().add_class("dw-dim")
        box.add(info)

        self.r_new = Gtk.RadioButton.new_with_label(None, "Install in a new app bottle (recommended)")
        new_row = Gtk.Box(spacing=8, margin_start=26)
        self.name_entry = Gtk.Entry(text=guess)
        self.win_combo = Gtk.ComboBoxText()
        for vid, label in bottles.WINDOWS_VERSIONS:
            self.win_combo.append(vid, label)
        self.win_combo.set_active_id("win10")
        new_row.pack_start(Gtk.Label(label="Name"), False, False, 0)
        new_row.pack_start(self.name_entry, True, True, 0)
        new_row.pack_start(self.win_combo, False, False, 0)

        self.r_existing = Gtk.RadioButton.new_with_label_from_widget(self.r_new, "Install in an existing bottle")
        self.bottle_combo = Gtk.ComboBoxText(margin_start=26)
        existing = bottles.list_bottles()
        for b in existing:
            self.bottle_combo.append(b["id"], b["name"])
        if existing:
            self.bottle_combo.set_active(0)
        else:
            self.r_existing.set_sensitive(False)
            self.bottle_combo.set_sensitive(False)

        self.r_once = Gtk.RadioButton.new_with_label_from_widget(self.r_new, "Just run it once (shared bottle)")
        for w in (self.r_new, new_row, self.r_existing, self.bottle_combo, self.r_once):
            box.add(w)
        if not looks_like_installer(path):
            self.r_once.set_active(True)

        self.add_button("Cancel", Gtk.ResponseType.CANCEL)
        ok = self.add_button("Continue", Gtk.ResponseType.OK)
        ok.get_style_context().add_class("suggested-action")
        self.set_default_response(Gtk.ResponseType.OK)
        self.show_all()

    def choice(self):
        if self.r_new.get_active():
            return ("new", self.name_entry.get_text().strip() or "App", self.win_combo.get_active_id())
        if self.r_existing.get_active():
            return ("existing", self.bottle_combo.get_active_id(), None)
        return ("once", None, None)


class Progress(Gtk.Window):
    """Small non-blocking 'working…' window while a bottle is set up."""
    def __init__(self, text):
        super().__init__(title="Windows Apps")
        self.set_default_size(380, -1)
        self.set_border_width(16)
        self.set_position(Gtk.WindowPosition.CENTER)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.label = Gtk.Label(label=text, xalign=0, wrap=True)
        self.bar = Gtk.ProgressBar()
        box.add(self.label)
        box.add(self.bar)
        self.add(box)
        self.show_all()
        self._pulse = GLib.timeout_add(120, lambda: (self.bar.pulse(), True)[1])

    def set_text(self, t):
        self.label.set_text(t)

    def done(self):
        GLib.source_remove(self._pulse)
        self.destroy()


def finish_dialog(apps, bid):
    d = Gtk.MessageDialog(message_type=Gtk.MessageType.INFO, buttons=Gtk.ButtonsType.NONE,
                          text="Installation finished" if apps else "The installer has closed")
    if apps:
        names = ", ".join(a["name"] for a in apps)
        d.format_secondary_text("%s is now in Find, the Applications grid and the app menu." % names)
        d.add_button("Pin to Dock", 1)
        d.add_button("Open now", 2)
    else:
        d.format_secondary_text("No app shortcut was created. You can add one in "
                                "System Settings › Windows Apps › %s." % bottles.load(bid)["name"])
    d.add_button("Done", Gtk.ResponseType.CLOSE)
    r = d.run()
    d.destroy()
    if apps and r == 1:
        bottles.pin_to_dock(apps[0]["desktop"])
    elif apps and r == 2:
        info = bottles._read_desktop(apps[0]["desktop"]) or {}
        exe = apps[0].get("exe")
        if exe:
            bottles.run(bid, exe)
        elif info.get("Exec"):
            GLib.spawn_command_line_async(re.sub(r"%[fFuUick]", "", info["Exec"]))


def do_install(path, choice):
    kind, a, b = choice
    prog = Progress("Preparing…")
    result = {}

    def work():
        if kind == "new":
            GLib.idle_add(prog.set_text, "Creating the “%s” bottle (first time takes a minute)…" % a)
            bid = bottles.create(a, b)
        elif kind == "existing":
            bid = a
        else:
            GLib.idle_add(prog.set_text, "Preparing the shared bottle…")
            bid = bottles.ensure_default()
        GLib.idle_add(prog.set_text, "Running %s…\nFollow the installer's own steps." % os.path.basename(path))
        if kind == "once" and not looks_like_installer(path):
            bottles.run(bid, path)
            result["apps"] = None
        else:
            result["apps"] = bottles.install(bid, path)
        result["bid"] = bid
        GLib.idle_add(finish)

    def finish():
        prog.done()
        if result.get("apps") is not None:
            finish_dialog(result["apps"], result["bid"])
        Gtk.main_quit()

    threading.Thread(target=work, daemon=True).start()
    Gtk.main()


def main(argv=None):
    argv = argv if argv is not None else sys.argv
    if len(argv) < 2:
        print("usage: driftwood-winrun FILE.exe|.msi|.bat|.lnk [args...]")
        return 2
    path = os.path.abspath(argv[1])
    owner = bottle_owning(path)
    if owner:
        bottles.run(owner, path, argv[2:])
        return 0
    dlg = Chooser(path)
    resp = dlg.run()
    choice = dlg.choice()
    dlg.destroy()
    if resp != Gtk.ResponseType.OK:
        return 1
    do_install(path, choice)
    return 0
