"""The System Settings panel catalogue (also searched by Driftwood Find).

`builtin` panels are implemented in driftwood.settings_app; `exec` panels
open the matching Xfce (or other) settings tool.
"""
import shutil

PANELS = [
    # ---- Driftwood
    dict(id="appearance", name="Appearance", icon="preferences-desktop-theme", group="Personal",
         builtin=True, keywords=["dark", "light", "accent", "colour", "color", "theme", "wallpaper", "background"]),
    dict(id="dock", name="Dock & Menu Bar", icon="preferences-desktop", group="Personal",
         builtin=True, keywords=["dock", "panel", "autohide", "pin", "menu bar"]),
    dict(id="effects", name="Reduce Effects", icon="preferences-desktop-effects", group="Personal",
         builtin=True, keywords=["animation", "shadow", "blur", "compositor", "performance", "transparency"]),
    dict(id="keyboard", name="Keyboard", icon="preferences-desktop-keyboard", group="Hardware",
         builtin=True, keywords=["shortcut", "layout", "super", "mac", "ctrl", "command"]),
    dict(id="winapps", name="Windows Apps", icon="wine", group="Apps",
         builtin=True, keywords=["wine", "exe", "msi", "bottle", "windows", ".net", "dotnet", "fonts", "directx"]),
    dict(id="apps", name="Optional Apps", icon="system-software-install", group="Apps",
         builtin=True, keywords=["libreoffice", "office", "thunderbird", "mail", "printer", "install"]),
    dict(id="updates", name="Updates", icon="system-software-update", group="System",
         builtin=True, keywords=["upgrade", "security", "apt", "flatpak"]),
    dict(id="about", name="About this PC", icon="computer", group="System",
         builtin=True, keywords=["version", "memory", "ram", "cpu", "disk", "hardware", "about"]),
    # ---- wrapped tools
    dict(id="display", name="Displays", icon="video-display", group="Hardware",
         exec=["xfce4-display-settings"], keywords=["resolution", "monitor", "screen", "scale"]),
    dict(id="sound", name="Sound", icon="audio-volume-high", group="Hardware",
         exec=["pavucontrol"], keywords=["volume", "audio", "speaker", "microphone"]),
    dict(id="network", name="Network", icon="network-wireless", group="Hardware",
         exec=["nm-connection-editor"], keywords=["wifi", "wi-fi", "ethernet", "vpn", "proxy"]),
    dict(id="bluetooth", name="Bluetooth", icon="bluetooth", group="Hardware",
         exec=["blueman-manager"], keywords=["bluetooth", "headphones", "pair"]),
    dict(id="power", name="Power & Battery", icon="battery", group="Hardware",
         exec=["xfce4-power-manager-settings"], keywords=["battery", "sleep", "suspend", "lid", "brightness"]),
    dict(id="mouse", name="Mouse & Touchpad", icon="input-mouse", group="Hardware",
         exec=["xfce4-mouse-settings"], keywords=["mouse", "touchpad", "scroll", "pointer", "cursor"]),
    dict(id="disks", name="Disks", icon="drive-harddisk", group="Hardware",
         exec=["gnome-disks"], keywords=["disk", "partition", "format", "usb"]),
    dict(id="removable", name="Removable Media", icon="drive-removable-media", group="Hardware",
         exec=["thunar-volman-settings"], keywords=["usb", "autorun", "camera"]),
    dict(id="windows", name="Window Behaviour", icon="preferences-system-windows", group="Personal",
         exec=["xfwm4-tweaks-settings"], keywords=["window", "focus", "snap", "tile"]),
    dict(id="workspaces", name="Workspaces", icon="preferences-desktop-workspaces", group="Personal",
         exec=["xfwm4-workspace-settings"], keywords=["workspace", "desktop", "virtual"]),
    dict(id="notifications", name="Notifications", icon="preferences-system-notifications", group="Personal",
         exec=["xfce4-notifyd-config"], keywords=["notification", "do not disturb", "dnd", "alert"]),
    dict(id="defaultapps", name="Default Apps", icon="preferences-desktop-default-applications", group="Apps",
         exec=["xfce4-mime-settings"], keywords=["default", "browser", "open with", "mime"]),
    dict(id="startup", name="Startup & Session", icon="xfce4-session", group="System",
         exec=["xfce4-session-settings"], keywords=["autostart", "login", "session"]),
    dict(id="accessibility", name="Accessibility", icon="preferences-desktop-accessibility", group="System",
         exec=["xfce4-accessibility-settings"], keywords=["contrast", "sticky keys", "zoom"]),
    dict(id="backup", name="Backups", icon="deja-dup", group="System",
         exec=["deja-dup"], keywords=["backup", "restore", "deja dup"]),
]

GROUPS = ["Personal", "Hardware", "Apps", "System"]


def available(p):
    return p.get("builtin") or shutil.which(p["exec"][0]) is not None


def by_id(pid):
    for p in PANELS:
        if p["id"] == pid:
            return p
    return None
