#!/usr/bin/env python3
"""Select expensive checks from changed files; manual/tag/unknown bases run everything."""
import json, os, pathlib, re, subprocess

event = json.loads(pathlib.Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
base = event.get("pull_request", {}).get("base", {}).get("sha") or event.get(
    "before", ""
)
full = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch" or os.environ.get(
    "GITHUB_REF", ""
).startswith("refs/tags/")
try:
    if not re.fullmatch(r"[0-9a-f]{40}", base) or set(base) == {"0"}:
        raise ValueError("No previous commit")
    paths = subprocess.check_output(
        ["git", "diff", "--name-only", base, "HEAD"],
        text=True,
        stderr=subprocess.DEVNULL,
    ).splitlines()
except (ValueError, subprocess.CalledProcessError):
    full, paths = True, []
installer = full or any(
    p in ("setup-desktop.py", "install.py", "bootstrap.py", "dependencies.lock.json")
    or p.startswith(
        (
            ".github/",
            "foundation/",
            "scripts/install-",
            "scripts/configure-",
            "scripts/ci-",
        )
    )
    for p in paths
)
foundation = installer or any(
    p.startswith(("scripts/check-foundation", "tests/test_bootstrap")) for p in paths
)
desktop = installer or any(
    p.startswith(("home/", "hosts/", "scripts/check-shell")) for p in paths
)
values = {"foundation": foundation, "desktop": desktop, "full_install": installer}
with open(os.environ["GITHUB_OUTPUT"], "a") as output:
    for key, value in values.items():
        output.write(f"{key}={str(value).lower()}\n")
with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as output:
    output.write("## 今回の検証範囲\n\n| 検証 | 実施 |\n|---|---|\n")
    for key, label in [
        ("foundation", "基本道具の新規導入"),
        ("desktop", "デスクトップ・画面"),
        ("full_install", "基本道具を含む完全セットアップ"),
    ]:
        output.write(f'| {label} | {"実施" if values[key] else "関連変更なし"} |\n')
