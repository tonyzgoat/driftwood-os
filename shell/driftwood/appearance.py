"""Apply Driftwood appearance settings to the running Xfce session.

Light/dark, accent colour, wallpaper, reduce-effects and dock options all
end up here, so System Settings and the login-time session script share
one code path.
"""
import glob
import os
import re
import shutil
import subprocess

from . import DATA_DIR, config

WALLPAPER_DIR = "/usr/share/backgrounds/driftwood"
THEMES_DIR = "/usr/share/themes"
HOME = os.path.expanduser("~")
XDG_CONFIG = os.environ.get("XDG_CONFIG_HOME", os.path.join(HOME, ".config"))

PANEL_RGBA = {
    "light": {"panel-1": (0.957, 0.937, 0.910, 0.86), "panel-2": (0.980, 0.965, 0.945, 0.72)},
    "dark":  {"panel-1": (0.133, 0.153, 0.169, 0.88), "panel-2": (0.165, 0.188, 0.208, 0.74)},
}


def run(*cmd, check=False):
    try:
        return subprocess.run(cmd, check=check, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True).stdout
    except FileNotFoundError:
        return ""


def xfconf(channel, prop, value, kind=None):
    """Set an xfconf property, creating it if needed."""
    if kind is None:
        kind = {bool: "bool", int: "int", float: "double"}.get(type(value), "string")
    if isinstance(value, bool):
        value = "true" if value else "false"
    run("xfconf-query", "-c", channel, "-p", prop, "-n", "-t", kind, "-s", str(value))


def xfconf_array(channel, prop, values, kind="double"):
    args = ["xfconf-query", "-c", channel, "-p", prop, "-n", "--force-array"]
    for v in values:
        args += ["-t", kind, "-s", str(v)]
    run(*args)


def accent_hex(key):
    return config.ACCENTS.get(key, config.ACCENTS["tide"])[1]


def _shade(hexcol, factor):
    r, g, b = (int(hexcol[i:i + 2], 16) for i in (1, 3, 5))
    f = lambda c: max(0, min(255, int(c * factor)))
    return "#%02X%02X%02X" % (f(r), f(g), f(b))


def write_gtk_overrides(mode, accent):
    acc = accent_hex(accent)
    gtk3 = os.path.join(XDG_CONFIG, "gtk-3.0")
    os.makedirs(gtk3, exist_ok=True)
    marker = "/* driftwood-accent */"
    path = os.path.join(gtk3, "gtk.css")
    user = ""
    if os.path.exists(path):
        user = open(path).read()
        user = re.sub(r"/\* driftwood-accent \*/.*?/\* end driftwood-accent \*/\n?", "", user, flags=re.S)
    block = "%s\n@define-color dw_accent %s;\n/* end driftwood-accent */\n" % (marker, acc)
    with open(path, "w") as f:
        f.write(block + user)

    # libadwaita reads only ~/.config/gtk-4.0/gtk.css, so it gets the palette too.
    gtk4 = os.path.join(XDG_CONFIG, "gtk-4.0")
    os.makedirs(gtk4, exist_ok=True)
    theme = "Driftwood-Dark" if mode == "dark" else "Driftwood"
    src = os.path.join(THEMES_DIR, theme, "gtk-4.0", "gtk.css")
    css = open(src).read() if os.path.exists(src) else ""
    css = re.sub(r"@define-color accent_bg_color [^;]+;", "@define-color accent_bg_color %s;" % acc, css)
    css = re.sub(r"@define-color accent_color [^;]+;", "@define-color accent_color %s;"
                 % (_shade(acc, 1.25) if mode == "dark" else _shade(acc, 0.88)), css)
    with open(os.path.join(gtk4, "gtk.css"), "w") as f:
        f.write(css)


def wallpaper_path(settings):
    name = settings.get("wallpaper", "auto")
    if name == "auto":
        name = "nightwater" if settings.get("mode") == "dark" else "tideline"
    if os.path.isabs(name):
        return name
    return os.path.join(WALLPAPER_DIR, name + ".png")


def monitors():
    out = run("xrandr", "--listactivemonitors")
    names = []
    for line in out.splitlines()[1:]:
        parts = line.split()
        if parts:
            names.append(parts[-1])
    return names or ["Virtual-1", "default"]


def set_wallpaper(path):
    keys = [k for k in run("xfconf-query", "-c", "xfce4-desktop", "-l").splitlines()
            if k.endswith("/last-image")]
    for mon in monitors():
        for ws in range(4):
            keys.append("/backdrop/screen0/monitor%s/workspace%d/last-image" % (mon, ws))
    for k in sorted(set(keys)):
        xfconf("xfce4-desktop", k, path)
        xfconf("xfce4-desktop", k.replace("last-image", "image-style"), 5, "int")  # zoomed


def set_dock(settings):
    xfconf("xfce4-panel", "/panels/panel-2/autohide-behavior", 1 if settings.get("dock_autohide", True) else 0, "uint")
    size = int(settings.get("dock_size", 56))
    xfconf("xfce4-panel", "/panels/panel-2/size", size, "uint")
    xfconf("xfce4-panel", "/panels/panel-2/icon-size", max(24, size - 12), "uint")


def set_docklike_colour(accent):
    acc = accent_hex(accent)
    rgba = "rgba(%d,%d,%d,1)" % tuple(int(acc[i:i + 2], 16) for i in (1, 3, 5))
    for rc in glob.glob(os.path.join(XDG_CONFIG, "xfce4", "panel", "docklike-*.rc")):
        txt = open(rc).read()
        if "indicatorColor=" in txt:
            txt = re.sub(r"(?m)^indicatorColor=.*$", "indicatorColor=" + rgba, txt)
        else:
            txt = txt.replace("[user]\n", "[user]\nindicatorColor=%s\n" % rgba, 1)
        open(rc, "w").write(txt)


def apply_effects(settings):
    """(Re)start the compositor according to the reduce-effects toggle."""
    run("pkill", "-x", "picom")
    if settings.get("reduce_effects"):
        return
    conf = os.path.join(DATA_DIR, "picom.conf")
    subprocess.Popen(["picom", "--config", conf], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def apply_appearance(settings=None, restart_panel=False):
    s = settings or config.load()
    mode = "dark" if s.get("mode") == "dark" else "light"
    theme = "Driftwood-Dark" if mode == "dark" else "Driftwood"
    write_gtk_overrides(mode, s.get("accent", "tide"))
    xfconf("xsettings", "/Net/ThemeName", theme)
    xfconf("xfwm4", "/general/theme", theme)
    run("gsettings", "set", "org.gnome.desktop.interface", "color-scheme",
        "prefer-dark" if mode == "dark" else "default")
    run("gsettings", "set", "org.gnome.desktop.interface", "gtk-theme", theme)
    for panel, rgba in PANEL_RGBA[mode].items():
        xfconf("xfce4-panel", "/panels/%s/background-style" % panel, 1, "uint")
        xfconf_array("xfce4-panel", "/panels/%s/background-rgba" % panel, rgba)
    set_docklike_colour(s.get("accent", "tide"))
    set_wallpaper(wallpaper_path(s))
    if restart_panel:
        subprocess.Popen(["xfce4-panel", "-r"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Nudge GTK3 apps to reload user CSS (they re-read it on theme change).
    xfconf("xsettings", "/Net/ThemeName", theme)


def wallpapers():
    return sorted(glob.glob(os.path.join(WALLPAPER_DIR, "*.png")))


def copy_default_panel_rc():
    """Make sure the per-user docklike rc exists so colour changes stick."""
    dst = os.path.join(XDG_CONFIG, "xfce4", "panel")
    os.makedirs(dst, exist_ok=True)
    for rc in glob.glob("/etc/xdg/xfce4/panel/docklike-*.rc"):
        target = os.path.join(dst, os.path.basename(rc))
        if not os.path.exists(target):
            shutil.copyfile(rc, target)
