import json, os, pathlib, re, shutil, subprocess, time

HOME = pathlib.Path.home()
CONFIG = pathlib.Path(os.environ.get("XDG_CONFIG_HOME", HOME / ".config"))
RUNTIME = pathlib.Path(
    os.environ.get("XDG_RUNTIME_DIR", "/run/user/" + str(os.getuid()))
)
SCRIPTS = CONFIG / "hypr/scripts"


def read(path, default=""):
    try:
        return pathlib.Path(path).read_text().strip()
    except (OSError, UnicodeError):
        return default


def number(path):
    try:
        return float(read(path))
    except ValueError:
        return None


def command(args, default="", timeout=2):
    try:
        return subprocess.check_output(
            args, text=True, stderr=subprocess.DEVNULL, timeout=timeout
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return default


STATE = (
    pathlib.Path(os.environ.get("XDG_STATE_HOME", HOME / ".local/state")) / "hyprnerd"
)
