"""Runs at every login (via /etc/xdg/autostart/driftwood-session.desktop).

First login: per-user defaults (shortcuts, Thunar Quick Look key, folders).
Every login: re-apply appearance (wallpaper per monitor, accent), start the
compositor, and in live mode put the installer on the desktop.
"""
import os
import shutil
import subprocess

from . import appearance, config, keyboard

HOME = os.path.expanduser("~")
THUNAR_ACCELS = """; Driftwood: Space opens Quick Look (driftwood-peek) on the selected file.
(gtk_accel_path "<Actions>/ThunarActions/uca-action-driftwood-peek" "space")
"""


def is_live():
    try:
        return "boot=live" in open("/proc/cmdline").read()
    except OSError:
        return False


def first_run(settings):
    subprocess.call(["xdg-user-dirs-update"])
    keyboard.apply_defaults()
    appearance.copy_default_panel_rc()
    accels = os.path.join(appearance.XDG_CONFIG, "Thunar", "accels.scm")
    os.makedirs(os.path.dirname(accels), exist_ok=True)
    if not os.path.exists(accels) or "driftwood-peek" not in open(accels).read():
        with open(accels, "a") as f:
            f.write(THUNAR_ACCELS)
    config.update(first_run_done=True)


def live_desktop():
    desk = subprocess.run(["xdg-user-dir", "DESKTOP"], stdout=subprocess.PIPE, text=True).stdout.strip() \
        or os.path.join(HOME, "Desktop")
    os.makedirs(desk, exist_ok=True)
    # Debian's own installer icon, if anything put it there: ours replaces it.
    for stray in ("install-debian.desktop", "calamares.desktop"):
        try:
            os.remove(os.path.join(desk, stray))
        except OSError:
            pass
    src = "/usr/share/applications/driftwood-install.desktop"
    dst = os.path.join(desk, "driftwood-install.desktop")
    if os.path.exists(src) and not os.path.exists(dst):
        shutil.copyfile(src, dst)
        os.chmod(dst, 0o755)
        # Mark as trusted so xfdesktop launches it without a warning.
        subprocess.call(["gio", "set", dst, "metadata::xfce-exe-checksum",
                         subprocess.run(["sha256sum", dst], stdout=subprocess.PIPE,
                                        text=True).stdout.split()[0]])


def main():
    s = config.load()
    if not s.get("first_run_done"):
        first_run(s)
        s = config.load()
    appearance.apply_appearance(s)
    appearance.apply_effects(s)
    if is_live():
        live_desktop()


if __name__ == "__main__":
    main()
