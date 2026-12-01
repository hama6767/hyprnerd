"""Power profiles use the system D-Bus service; charge limits use a narrow polkit helper."""

import pathlib, subprocess
from .common import command

HELPER = pathlib.Path("/usr/libexec/hyprnerd-charge")


def automatic(settings, battery):
    if not settings["automatic"] or not battery.get("present"):
        return
    target = settings["battery" if battery.get("discharging") else "ac"]
    if command(["powerprofilesctl", "get"]) != target:
        command(["powerprofilesctl", "set", target])


def limit(value):
    name = value.get("device", "")
    limit = value.get("limit")
    if (
        type(limit) != int
        or not 60 <= limit <= 100
        or not name
        or "/" in name
        or name in (".", "..")
    ):
        raise ValueError("充電上限は60〜100%です")
    if not HELPER.exists():
        raise ValueError("充電上限ヘルパーが未導入です: hyprnerd doctor")
    try:
        subprocess.run(
            ["pkexec", str(HELPER), name, str(limit)],
            check=True,
            timeout=120,
            capture_output=True,
        )
    except subprocess.SubprocessError:
        raise RuntimeError(
            "充電上限を変更できませんでした。認証と機種の対応値を確認してください。"
        )
