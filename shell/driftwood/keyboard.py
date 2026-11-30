"""Keyboard shortcuts: Driftwood defaults and the optional Mac-style layer.

Default (Ctrl-based) shortcuts stay as in any Linux desktop. Driftwood adds
Super-key shortcuts that never clash with apps:

    Super+Space   Driftwood Find          Super+Tab   Overview
    Super+Q/W     Close window            Super+M     Minimise
    Super+L       Lock                    Super+E     Files
    Super+Shift+3/4  Screenshot (full / area)

"Mac-style shortcuts" (Settings > Keyboard) additionally maps Super+C/V/X/
Z/A/S/F/T/N/O/P/R to the Ctrl equivalents system-wide using keyd, so
Super+C copies in every app. That needs root, so it goes through pkexec.
"""
import os
import shutil
import subprocess

from .appearance import run, xfconf

COMMANDS = {
    "<Super>space": "driftwood-find",
    "<Super>Tab": "driftwood-overview",
    "<Super>l": "xflock4",
    "<Super>e": "thunar",
    "<Super><Shift>3": "xfce4-screenshooter -f",
    "<Super><Shift>4": "xfce4-screenshooter -r",
    "Print": "xfce4-screenshooter",
    "<Primary><Alt>t": "xfce4-terminal",
    "<Primary><Alt>Delete": "xfce4-session-logout",
    "<Primary><Shift>Escape": "xfce4-taskmanager",
}

WM_KEYS = {
    "<Super>q": "close_window_key",
    "<Super>w": "close_window_key",
    "<Super>m": "hide_window_key",
    "<Super>Up": "maximize_window_key",
    "<Super>Left": "tile_left_key",
    "<Super>Right": "tile_right_key",
}

KEYD_CONF = "/etc/keyd/driftwood.conf"
KEYD_BODY = """# Driftwood "Mac-style shortcuts": Super+letter acts like Ctrl+letter.
# Written by System Settings > Keyboard. Delete this file to undo.
[ids]
*

[meta]
c = C-c
v = C-v
x = C-x
z = C-z
a = C-a
s = C-s
f = C-f
t = C-t
n = C-n
o = C-o
p = C-p
r = C-r
"""


def apply_defaults():
    # Free Super+Tab from xfwm4's window cycling so it can open the overview.
    run("xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", "/xfwm4/custom/<Super>Tab", "-r")
    for key, cmd in COMMANDS.items():
        xfconf("xfce4-keyboard-shortcuts", "/commands/custom/" + key, cmd)
    for key, action in WM_KEYS.items():
        xfconf("xfce4-keyboard-shortcuts", "/xfwm4/custom/" + key, action)
    # The bare Super key opens nothing (avoid clashing with Super+letter).
    run("xfconf-query", "-c", "xfce4-keyboard-shortcuts", "-p", "/commands/custom/Super_L", "-r")


def keyd_available():
    return shutil.which("keyd") is not None


def mac_shortcuts_enabled():
    return os.path.exists(KEYD_CONF)


def set_mac_shortcuts(enabled):
    """Returns True on success. Calls the root helper via pkexec."""
    if not keyd_available():
        return False
    action = "keyd-on" if enabled else "keyd-off"
    rc = subprocess.call(["pkexec", "/usr/lib/driftwood/root-helper", action])
    return rc == 0
