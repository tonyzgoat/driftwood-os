"""Per-user Driftwood settings (~/.config/driftwood/settings.json)."""
import json
import os

CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "driftwood")
PATH = os.path.join(CONFIG_DIR, "settings.json")

DEFAULTS = {
    "mode": "light",            # light | dark
    "accent": "blue",
    "wallpaper": "auto",        # auto = bloom (light) / bloom-night (dark)
    "reduce_effects": False,
    "mac_shortcuts": False,     # Super+C/V/... mapped to Ctrl+C/V/... via keyd
    "dock_magnify": False,
    "dock_autohide": False,
    "dock_size": 56,
    "first_run_done": False,
}

ACCENTS = {
    "blue":  ("Blue",  "#1E7CF2"),
    "tide":  ("Tide",  "#2F8F8A"),
    "coral": ("Coral", "#D9674F"),
    "kelp":  ("Kelp",  "#5E9A4A"),
    "dusk":  ("Dusk",  "#6C6FD1"),
    "amber": ("Amber", "#C98A1E"),
    "shell": ("Shell", "#C35C8C"),
    "slate": ("Slate", "#5B7083"),
}


def load():
    data = dict(DEFAULTS)
    try:
        with open(PATH) as f:
            data.update(json.load(f))
    except (OSError, ValueError):
        pass
    return data


def save(data):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2, sort_keys=True)
    os.replace(tmp, PATH)


def update(**kw):
    data = load()
    data.update(kw)
    save(data)
    return data
