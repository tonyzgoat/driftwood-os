"""Logo-menu power actions with a short, cancellable confirmation."""
import subprocess
import sys

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

ACTIONS = {
    "restart": ("Restart now?", "Your PC will restart in %d seconds.", "Restart", ["xfce4-session-logout", "--reboot", "--fast"]),
    "shutdown": ("Shut down now?", "Your PC will shut down in %d seconds.", "Shut Down", ["xfce4-session-logout", "--halt", "--fast"]),
    "logout": ("Log out now?", "You'll be logged out in %d seconds.", "Log Out", ["xfce4-session-logout", "--logout", "--fast"]),
}
DIRECT = {
    "sleep": ["xfce4-session-logout", "--suspend"],
    "lock": ["xflock4"],
}


def main(argv=None):
    argv = argv if argv is not None else sys.argv
    act = argv[1] if len(argv) > 1 else ""
    if act in DIRECT:
        return subprocess.call(DIRECT[act])
    if act not in ACTIONS:
        print("usage: driftwood-power restart|shutdown|logout|sleep|lock")
        return 2
    title, body, verb, cmd = ACTIONS[act]
    left = [30]
    d = Gtk.MessageDialog(message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE, text=title)
    d.set_position(Gtk.WindowPosition.CENTER)
    d.set_keep_above(True)
    d.format_secondary_text(body % left[0])
    d.add_button("Cancel", Gtk.ResponseType.CANCEL)
    ok = d.add_button(verb, Gtk.ResponseType.OK)
    ok.get_style_context().add_class("destructive-action" if act != "logout" else "suggested-action")
    d.set_default_response(Gtk.ResponseType.OK)

    def tick():
        left[0] -= 1
        if left[0] <= 0:
            d.response(Gtk.ResponseType.OK)
            return False
        d.format_secondary_text(body % left[0])
        return True
    GLib.timeout_add_seconds(1, tick)
    r = d.run()
    d.destroy()
    if r == Gtk.ResponseType.OK:
        return subprocess.call(cmd)
    return 1
