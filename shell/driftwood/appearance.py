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
    # Frosted menu bar and a glassier dock; picom adds blur on capable GPUs.
    "light": {"panel-1": (1.0, 1.0, 1.0, 0.72), "panel-2": (1.0, 1.0, 1.0, 0.42)},
    "dark":  {"panel-1": (0.11, 0.11, 0.12, 0.70), "panel-2": (0.16, 0.16, 0.17, 0.50)},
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
    return config.ACCENTS.get(key, config.ACCENTS["blue"])[1]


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
        name = "bloom-night" if settings.get("mode") == "dark" else "bloom"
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


def desktop_icons_enabled():
    return run("xfconf-query", "-c", "xfce4-desktop", "-p", "/desktop-icons/style").strip() == "2"


def set_desktop_icons(on):
    """2 = file icons (Desktop folder + drives), 0 = wallpaper only."""
    xfconf("xfce4-desktop", "/desktop-icons/style", 2 if on else 0, "int")


def set_dock(settings):
    xfconf("xfce4-panel", "/panels/panel-2/autohide-behavior", 1 if settings.get("dock_autohide", False) else 0, "uint")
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
    # Frosted-glass blur needs real GPU acceleration; without it (VMs, very
    # old or unsupported GPUs) picom stays on the cheap xrender path with
    # plain translucency.
    name = "picom-blur.conf" if has_gpu_accel() else "picom.conf"
    conf = os.path.join(DATA_DIR, name)
    subprocess.Popen(["picom", "--config", conf], stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


GPU_DRIVERS = ("i915", "amdgpu", "radeon", "nouveau")


def has_gpu_accel():
    """True when a render node is driven by a real 3D-capable GPU driver."""
    for node in glob.glob("/sys/class/drm/renderD*/device/driver"):
        if os.path.basename(os.path.realpath(node)) in GPU_DRIVERS:
            return True
    return False


def apply_appearance(settings=None, restart_panel=False):
    s = settings or config.load()
    mode = "dark" if s.get("mode") == "dark" else "light"
    theme = "Driftwood-Dark" if mode == "dark" else "Driftwood"
    write_gtk_overrides(mode, s.get("accent", "blue"))
    xfconf("xsettings", "/Net/ThemeName", theme)
    xfconf("xfwm4", "/general/theme", theme)
    run("gsettings", "set", "org.gnome.desktop.interface", "color-scheme",
        "prefer-dark" if mode == "dark" else "default")
    run("gsettings", "set", "org.gnome.desktop.interface", "gtk-theme", theme)
    for panel, rgba in PANEL_RGBA[mode].items():
        xfconf("xfce4-panel", "/panels/%s/background-style" % panel, 1, "uint")
        xfconf_array("xfce4-panel", "/panels/%s/background-rgba" % panel, rgba)
    # The dock's running-app dots stay neutral grey whatever the accent.
    set_wallpaper(wallpaper_path(s))
    if restart_panel:
        subprocess.Popen(["xfce4-panel", "-r"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Nudge GTK3 apps to reload user CSS (they re-read it on theme change).
    xfconf("xsettings", "/Net/ThemeName", theme)


def wallpapers():
    return sorted(glob.glob(os.path.join(WALLPAPER_DIR, "*.png")))


def copy_default_panel_rc():
    """Copy the default docklike rc and launcher items into the user's panel
    config, so later changes stick and no launcher falls back to a
    placeholder icon."""
    dst = os.path.join(XDG_CONFIG, "xfce4", "panel")
    os.makedirs(dst, exist_ok=True)
    for rc in glob.glob("/etc/xdg/xfce4/panel/docklike-*.rc"):
        target = os.path.join(dst, os.path.basename(rc))
        if not os.path.exists(target):
            shutil.copyfile(rc, target)
    for item in glob.glob("/etc/xdg/xfce4/panel/launcher-*/*.desktop"):
        target = os.path.join(dst, os.path.basename(os.path.dirname(item)), os.path.basename(item))
        if not os.path.exists(target):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copyfile(item, target)
