"""Driftwood Shell: settings, search, Windows Apps and small desktop tools.

Everything here is Python 3 + GTK3 (PyGObject), the one toolkit Driftwood
standardises on. GPL-3.0-or-later, Driftwood OS project.
"""
import os

DATA_DIR = os.environ.get("DRIFTWOOD_DATA", "/usr/share/driftwood")


def version():
    try:
        with open(os.path.join(DATA_DIR, "VERSION")) as f:
            return f.read().strip()
    except OSError:
        return "dev"
