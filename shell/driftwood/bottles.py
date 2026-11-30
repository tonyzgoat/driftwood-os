"""Driftwood app bottles: one Wine prefix per Windows app.

A bottle is a directory under ~/.local/share/driftwood/bottles/<id>/:

    bottle.json   name, Windows version, DLL overrides, DXVK flag, apps
    prefix/       the WINEPREFIX (64-bit with 32-bit support, i.e. WoW64)

Why our own small manager instead of the Bottles Flatpak: Bottles needs the
GNOME Flatpak runtime (~1 GB download, ~150 MB RAM when open). Driftwood
targets 1 GB machines, so this module does the same core job — isolated
prefixes, Windows version, DLL overrides, runtimes via winetricks, DXVK —
with the system Wine and no extra runtime. Bottles can still be installed
from the App Store by anyone who prefers it.
"""
import datetime
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile

HOME = os.path.expanduser("~")
DATA_HOME = os.environ.get("XDG_DATA_HOME", os.path.join(HOME, ".local", "share"))
ROOT = os.path.join(DATA_HOME, "driftwood", "bottles")
APPS_DIR = os.path.join(DATA_HOME, "applications")
WINE_APPS_DIR = os.path.join(APPS_DIR, "wine")
ICON_DIR = os.path.join(DATA_HOME, "icons", "hicolor", "256x256", "apps")
DEFAULT_BOTTLE = "default"
WINDOWS_VERSIONS = [("win11", "Windows 11"), ("win10", "Windows 10"), ("win81", "Windows 8.1"),
                    ("win7", "Windows 7"), ("winxp64", "Windows XP (64-bit)")]
D3D_DLLS = ["d3d9", "d3d10core", "d3d11", "dxgi", "d3d12", "d3d12core"]


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "app"


def bottle_dir(bid):
    return os.path.join(ROOT, bid)


def prefix(bid):
    return os.path.join(bottle_dir(bid), "prefix")


def load(bid):
    try:
        with open(os.path.join(bottle_dir(bid), "bottle.json")) as f:
            data = json.load(f)
    except (OSError, ValueError):
        data = {}
    data.setdefault("id", bid)
    data.setdefault("name", bid.replace("-", " ").title())
    data.setdefault("windows", "win10")
    data.setdefault("dll_overrides", {})
    data.setdefault("dxvk", False)
    data.setdefault("apps", [])
    return data


def save(data):
    d = bottle_dir(data["id"])
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, "bottle.json.tmp")
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, os.path.join(d, "bottle.json"))


def list_bottles():
    if not os.path.isdir(ROOT):
        return []
    return [load(b) for b in sorted(os.listdir(ROOT)) if os.path.isdir(prefix(b))]


def env(bid, extra=None):
    e = dict(os.environ)
    e["WINEPREFIX"] = prefix(bid)
    e.setdefault("WINEDEBUG", "-all")
    e["DXVK_LOG_LEVEL"] = "none"
    e["VKD3D_DEBUG"] = "none"
    if extra:
        e.update(extra)
    return e


def wine_cmd():
    return shutil.which("wine") or "/opt/wine-stable/bin/wine"


def wait(bid):
    subprocess.call(["wineserver", "-w"], env=env(bid))


def create(name, windows="win10", bid=None):
    """Create and initialise a bottle. Blocks until wineboot finishes."""
    bid = bid or unique_id(slugify(name))
    data = load(bid)
    data.update(name=name, windows=windows,
                created=datetime.datetime.now().isoformat(timespec="seconds"))
    save(data)
    os.makedirs(prefix(bid), exist_ok=True)
    subprocess.call([wine_cmd(), "wineboot", "--init"], env=env(bid))
    wait(bid)
    set_windows_version(bid, windows)
    return bid


def ensure_default():
    if not os.path.isdir(prefix(DEFAULT_BOTTLE)):
        create("Run once (shared)", "win10", bid=DEFAULT_BOTTLE)
    return DEFAULT_BOTTLE


def unique_id(base):
    bid, n = base, 2
    while os.path.exists(bottle_dir(bid)):
        bid, n = "%s-%d" % (base, n), n + 1
    return bid


def set_windows_version(bid, version):
    subprocess.call([wine_cmd(), "winecfg", "-v", version], env=env(bid))
    wait(bid)
    data = load(bid)
    data["windows"] = version
    save(data)


def set_dll_override(bid, dll, mode):
    """mode: 'native,builtin', 'builtin,native', 'native', 'builtin', '' (disable) or None (remove)."""
    key = r"HKEY_CURRENT_USER\Software\Wine\DllOverrides"
    if mode is None:
        cmd = [wine_cmd(), "reg", "delete", key, "/v", dll, "/f"]
    else:
        cmd = [wine_cmd(), "reg", "add", key, "/v", dll, "/d", mode, "/f"]
    subprocess.call(cmd, env=env(bid), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    data = load(bid)
    if mode is None:
        data["dll_overrides"].pop(dll, None)
    else:
        data["dll_overrides"][dll] = mode
    save(data)


def vulkan_available():
    """True if a real (non-CPU) Vulkan device exists, i.e. DXVK can help."""
    try:
        out = subprocess.run(["vulkaninfo", "--summary"], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return False
    types = re.findall(r"deviceType\s*=\s*(\S+)", out)
    return any(t != "PHYSICAL_DEVICE_TYPE_CPU" for t in types)


def set_dxvk(bid, enabled, runner=None):
    """Enable DXVK+VKD3D-Proton (downloaded by winetricks) or go back to WineD3D."""
    if enabled:
        rc = winetricks(bid, ["dxvk", "vkd3d"], runner=runner)
        ok = rc == 0
    else:
        for dll in D3D_DLLS:
            set_dll_override(bid, dll, "builtin")
        ok = True
    if ok:
        data = load(bid)
        data["dxvk"] = enabled
        save(data)
    return ok


def winetricks(bid, verbs, runner=None):
    cmd = ["winetricks", "--unattended"] + list(verbs)
    if runner:
        return runner(cmd, env(bid))
    return subprocess.call(cmd, env=env(bid))


def kind_of(path):
    ext = os.path.splitext(path)[1].lower()
    return {".exe": "exe", ".msi": "msi", ".bat": "bat", ".cmd": "bat", ".lnk": "lnk"}.get(ext, "exe")


def command_for(path, args=()):
    k = kind_of(path)
    w = wine_cmd()
    if k == "msi":
        return [w, "msiexec", "/i", path] + list(args)
    if k == "bat":
        return [w, "cmd", "/c", path] + list(args)
    if k == "lnk":
        return [w, "start", "/unix", path] + list(args)
    return [w, path] + list(args)


def run(bid, path, args=(), wait_for_exit=False):
    cwd = os.path.dirname(os.path.abspath(path)) if os.path.exists(path) else HOME
    p = subprocess.Popen(command_for(path, args), env=env(bid), cwd=cwd,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    if wait_for_exit:
        p.wait()
        wait(bid)
    return p


def _wine_desktop_files():
    return set(glob.glob(os.path.join(WINE_APPS_DIR, "**", "*.desktop"), recursive=True))


def install(bid, installer, args=()):
    """Run an installer, wait for every process in the bottle, then register
    the shortcuts it created as Driftwood apps. Returns the new apps."""
    before = _wine_desktop_files()
    run(bid, installer, args, wait_for_exit=True)
    new = sorted(_wine_desktop_files() - before)
    apps = []
    for d in new:
        info = _read_desktop(d)
        if not info or re.search(r"uninstall|readme|help|website|manual", info.get("Name", ""), re.I):
            continue
        _tag_desktop(d, bid)
        apps.append({"name": info.get("Name", os.path.basename(d)), "desktop": d})
    if not apps:
        # The installer made no Start-menu shortcut: offer the largest new .exe.
        exe = guess_main_exe(bid)
        if exe:
            apps.append(make_launcher(bid, exe))
    data = load(bid)
    data["apps"] = data.get("apps", []) + apps
    save(data)
    subprocess.call(["update-desktop-database", APPS_DIR], stderr=subprocess.DEVNULL)
    return apps


def guess_main_exe(bid):
    pf = [os.path.join(prefix(bid), "drive_c", d) for d in ("Program Files", "Program Files (x86)")]
    best = None
    for root in pf:
        for exe in glob.glob(os.path.join(root, "**", "*.exe"), recursive=True):
            name = os.path.basename(exe).lower()
            if re.search(r"unins|setup|update|crash|helper|install|redist|vc_", name):
                continue
            size = os.path.getsize(exe)
            if best is None or size > best[0]:
                best = (size, exe)
    return best[1] if best else None


def _read_desktop(path):
    info = {}
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if "=" in line and not line.startswith("#"):
                    k, v = line.rstrip("\n").split("=", 1)
                    info.setdefault(k, v)
    except OSError:
        return None
    return info


def _tag_desktop(path, bid):
    """Mark a Wine-made launcher as a Driftwood Windows app and fix its icon."""
    txt = open(path, encoding="utf-8", errors="replace").read()
    if "X-Driftwood-Bottle" not in txt:
        txt = txt.rstrip("\n") + "\nX-Driftwood-Bottle=%s\n" % bid
    if not re.search(r"(?m)^Categories=", txt):
        txt += "Categories=X-Windows-Apps;\n"
    icon = re.search(r"(?m)^Icon=(.*)$", txt)
    if not icon or not _icon_exists(icon.group(1)):
        exe = re.search(r'(?m)^Exec=.*?wine\S*\s+(.*)$', txt)
        png = None
        if exe:
            png = extract_icon(_win_to_unix(bid, exe.group(1).strip().strip('"')), bid)
        txt = re.sub(r"(?m)^Icon=.*$", "", txt) + "Icon=%s\n" % (png or "wine")
    open(path, "w", encoding="utf-8").write(txt)


def _icon_exists(name):
    if os.path.isabs(name):
        return os.path.exists(name)
    return bool(glob.glob(os.path.join(DATA_HOME, "icons", "hicolor", "*", "apps", name + ".*")))


def _win_to_unix(bid, winpath):
    winpath = winpath.replace("\\\\", "\\")
    m = re.match(r"([A-Za-z]):\\(.*)", winpath)
    if not m:
        return winpath
    drive = os.path.join(prefix(bid), "dosdevices", m.group(1).lower() + ":")
    return os.path.join(drive, *m.group(2).split("\\"))


def extract_icon(exe, bid):
    """Pull the largest icon out of an .exe with icoutils; returns a PNG path."""
    if not exe or not os.path.exists(exe) or not shutil.which("wrestool"):
        return None
    os.makedirs(ICON_DIR, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        ico = os.path.join(tmp, "app.ico")
        subprocess.call(["wrestool", "-x", "-t", "14", "-o", ico, exe],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not os.path.exists(ico) or os.path.getsize(ico) == 0:
            # wrestool writes one .ico per group when -o is a directory.
            subprocess.call(["wrestool", "-x", "-t", "14", "-o", tmp + "/", exe],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            icos = sorted(glob.glob(os.path.join(tmp, "*.ico")), key=os.path.getsize, reverse=True)
            if not icos:
                return None
            ico = icos[0]
        subprocess.call(["icotool", "-x", "-o", tmp, ico], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        pngs = glob.glob(os.path.join(tmp, "*.png"))
        if not pngs:
            return None

        def size_of(p):
            m = re.search(r"_(\d+)x(\d+)x(\d+)\.png$", p)
            return (int(m.group(1)), int(m.group(3))) if m else (0, 0)
        best = max(pngs, key=size_of)
        name = "driftwood-wine-%s-%s" % (bid, slugify(os.path.splitext(os.path.basename(exe))[0]))
        dst = os.path.join(ICON_DIR, name + ".png")
        shutil.copyfile(best, dst)
        return dst


def make_launcher(bid, exe, name=None):
    """Create a menu/search/dock launcher for an .exe inside (or outside) a bottle."""
    name = name or os.path.splitext(os.path.basename(exe))[0]
    icon = extract_icon(exe, bid) or "wine"
    os.makedirs(APPS_DIR, exist_ok=True)
    desktop = os.path.join(APPS_DIR, "driftwood-wine-%s-%s.desktop" % (bid, slugify(name)))
    with open(desktop, "w") as f:
        f.write("""[Desktop Entry]
Type=Application
Name=%s
Comment=Windows app (bottle: %s)
Exec=driftwood-bottles run %s "%s"
Icon=%s
Terminal=false
Categories=X-Windows-Apps;
StartupWMClass=%s
X-Driftwood-Bottle=%s
""" % (name, load(bid)["name"], bid, exe.replace('"', '\\"'), icon,
           os.path.basename(exe).lower(), bid))
    os.chmod(desktop, 0o755)
    return {"name": name, "desktop": desktop, "exe": exe}


def delete(bid):
    data = load(bid)
    for app in data.get("apps", []):
        d = app.get("desktop")
        if d and os.path.exists(d):
            os.remove(d)
    for d in _wine_desktop_files():
        info = _read_desktop(d) or {}
        if info.get("X-Driftwood-Bottle") == bid or prefix(bid) in (info.get("Exec") or ""):
            os.remove(d)
    for icon in glob.glob(os.path.join(ICON_DIR, "driftwood-wine-%s-*.png" % bid)):
        os.remove(icon)
    subprocess.call(["wineserver", "-k"], env=env(bid), stderr=subprocess.DEVNULL)
    shutil.rmtree(bottle_dir(bid), ignore_errors=True)


def pin_to_dock(desktop_path):
    """Add a launcher to the dock (docklike plugin) and reload the panel."""
    rcs = glob.glob(os.path.join(HOME, ".config", "xfce4", "panel", "docklike-*.rc"))
    if not rcs:
        return False
    rc = rcs[0]
    txt = open(rc).read()
    m = re.search(r"(?m)^pinned=(.*)$", txt)
    pinned = [p for p in (m.group(1).split(";") if m else []) if p]
    if desktop_path not in pinned:
        pinned.append(desktop_path)
    line = "pinned=" + ";".join(pinned) + ";"
    txt = re.sub(r"(?m)^pinned=.*$", line, txt) if m else txt.replace("[user]", "[user]\n" + line, 1)
    open(rc, "w").write(txt)
    subprocess.Popen(["xfce4-panel", "-r"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def disk_usage(bid):
    total = 0
    for root, _dirs, files in os.walk(bottle_dir(bid)):
        for f in files:
            try:
                total += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return total
