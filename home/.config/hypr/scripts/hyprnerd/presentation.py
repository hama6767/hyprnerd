"""Presentation mode restores the pre-existing DND and wallpaper state."""

import json, subprocess
from .common import STATE, SCRIPTS, command
from .settings import atomic

PATH = STATE / "presentation.json"


def active():
    return PATH.exists()


def toggle():
    privacy = STATE / "wallpaper-privacy.json"
    if active():
        previous = json.loads(PATH.read_text())
        if previous["changedWallpaper"] and privacy.exists():
            subprocess.run([str(SCRIPTS / "WallpaperPrivacy.py")], check=True)
        now = command(["swaync-client", "-D"]) == "true"
        if now != previous["dnd"]:
            subprocess.run(
                ["swaync-client", "-d", "-sw"], check=True, stdout=subprocess.DEVNULL
            )
        PATH.unlink()
        return False
    previous = {
        "dnd": command(["swaync-client", "-D"]) == "true",
        "changedWallpaper": not privacy.exists(),
    }
    atomic(PATH, previous)
    try:
        if previous["changedWallpaper"]:
            subprocess.run([str(SCRIPTS / "WallpaperPrivacy.py")], check=True)
        if not previous["dnd"]:
            subprocess.run(
                ["swaync-client", "-d", "-sw"], check=True, stdout=subprocess.DEVNULL
            )
    except Exception:
        # Retain saved state so another toggle can restore a partially applied mode.
        raise
    return True
