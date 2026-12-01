from .common import *


def action(name, value=""):
    fixed = {
        "launcher": [str(SCRIPTS / "AppLauncher.sh")],
        "terminal": ["kitty", "--single-instance", "--instance-group", "hyprnerd-fast"],
        "files": [str(SCRIPTS / "WaybarScripts.sh"), "--files"],
        "browser": ["firefox"],
        "settings": [str(SCRIPTS / "Kool_Quick_Settings.sh")],
        "wallpaper": [str(SCRIPTS / "WallpaperSelect.sh")],
        "theme": [str(SCRIPTS / "ThemeChanger.sh")],
        "privacy": [str(SCRIPTS / "WallpaperPrivacy.py")],
        "help": [str(SCRIPTS / "KeyHints.sh")],
        "displays": [str(SCRIPTS / "DisplayProfileMenu.sh")],
        "overview": [str(SCRIPTS / "OverviewToggle.sh")],
        "lock": [str(SCRIPTS / "LockScreen.sh")],
        "power": ["wlogout"],
        "notifications": ["swaync-client", "-t", "-sw"],
        "dnd": ["swaync-client", "-d", "-sw"],
        "network": ["nm-connection-editor"],
        "bluetooth": ["blueman-manager"],
        "mixer": ["pavucontrol"],
        "nightlight": [str(SCRIPTS / "Hyprsunset.sh"), "toggle"],
        "idle": [str(SCRIPTS / "Hypridle.sh"), "toggle"],
        "keyboard": [str(SCRIPTS / "KeyboardLayout.sh"), "switch"],
    }
    code = None
    if name == "workspace-scope" and value in ("all", "monitor"):
        code = 'HYPRNERD_DESKTOP.set_scope("' + value + '")'
    elif name == "layout" and value in ("dwindle", "scrolling"):
        code = 'HYPRNERD_DESKTOP.set_mode("tiling");HYPRNERD_DESKTOP.set_layout("' + value + '")'
    elif name == "desktop" and isinstance(value, dict):
        target = value.get("group")
        output = value.get("output", "")
        if (
            type(target) != int
            or not 0 < target <= 2147483647
            or not re.fullmatch(r"[A-Za-z0-9_.-]+", output)
        ):
            raise ValueError("Invalid workspace or output")
        code = f'HYPRNERD_DESKTOP.switch({target},"{output}")'
    elif name in ("desktop", "move"):
        target = int(value)
        if not 0 < target <= 2147483647:
            raise ValueError("Invalid desktop number")
        code = (
            f"HYPRNERD_DESKTOP.switch({target})"
            if name == "desktop"
            else f"HYPRNERD_DESKTOP.move({target},true)"
        )
    elif name in ("next", "previous", "new", "mode"):
        output = ""
        if value and name != "mode":
            if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.-]+", value):
                raise ValueError("Invalid output")
            output = json.dumps(value)
        code = (
            "HYPRNERD_DESKTOP."
            + {
                "next": "step(1" + ("," + output if output else "") + ")",
                "previous": "step(-1" + ("," + output if output else "") + ")",
                "new": "new_workspace(" + output + ")",
                "mode": "toggle_mode()",
            }[name]
        )
    elif name == "focus":
        if not re.fullmatch(r"0x[0-9a-fA-F]+", value):
            raise ValueError("Invalid window address")
        code = 'hl.dispatch(hl.dsp.focus({window="address:' + value + '"}))'
    elif name == "brightness":
        amount = max(5, min(100, int(value)))
        fixed[name] = ["brightnessctl", "set", str(amount) + "%"]
    elif name == "profile" and value in ("power-saver", "balanced", "performance"):
        fixed[name] = ["powerprofilesctl", "set", value]
    if code:
        subprocess.run(
            ["hyprctl", "eval", code], check=True, capture_output=True, timeout=5
        )
    elif name in fixed:
        subprocess.Popen(
            fixed[name],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        raise ValueError("Unknown shell action: " + name)
