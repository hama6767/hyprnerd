import json, pathlib, subprocess, sys
from . import maintenance
from .common import CONFIG


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "doctor"
    if command == "ssh":
        from .github_ssh import main as ssh

        ssh(sys.argv[2:])
    elif command in ("profiles", "settings", "weather"):
        subprocess.run(
            [
                "qs",
                "ipc",
                "-p",
                str(CONFIG / "quickshell/hyprnerd"),
                "call",
                "shell",
                "panel",
                command,
            ],
            check=True,
        )
    elif command == "repair-shell":
        data = json.loads(maintenance.INSTALLATION.read_text())
        repo = pathlib.Path(data.get("source", data["repository"]))
        subprocess.run(
            ["python3", str(repo / "scripts/install-quickshell.py"), "--ensure"],
            check=True,
        )
        maintenance.check_live()
    else:
        maintenance.main(sys.argv[1:] or ["doctor"])
