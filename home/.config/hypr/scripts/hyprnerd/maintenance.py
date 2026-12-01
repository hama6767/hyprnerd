"""Transactional file updates from CI-passed commits, with private backups and conflict checks."""

import argparse, datetime, fcntl, hashlib, json, os, pathlib, re, shlex, shutil, subprocess, tarfile, tempfile, time, urllib.request
from .common import HOME, STATE, SCRIPTS, CONFIG, command
from .settings import atomic

INSTALLATION = STATE / "installation.json"
BACKUPS = STATE / "updates"
PROTECTED = {
    ".config/hypr/UserConfigs/" + n
    for n in ("monitors.lua", "workspaces.lua", "user_env.lua", "user_settings.lua")
}
PROTECTED.update(
    {
        ".config/hypr/wallust/wallust-hyprland.conf",
        ".config/hypr/waybar/wallust/colors-waybar.css",
        ".config/hypr/rofi/wallust/colors-rofi.rasi",
        ".config/hypr/UserConfigs/kitty-themes/01-Wallust.conf",
        ".config/kitty/kitty.conf",
        ".config/swaync/style.css",
    }
)


def protected(rel):
    return (
        rel in PROTECTED
        or rel.startswith("Pictures/")
        or "/.current_wallpaper" in rel
        or "/.wallpaper_current" in rel
        or rel.startswith(".config/hypr/reference-palette/")
    )


def safe(home, rel):
    p = pathlib.PurePosixPath(rel)
    if (
        p.is_absolute()
        or ".." in p.parts
        or not p.parts
        or p.parts[0] not in (".config", ".local", ".icons", "Pictures")
    ):
        raise ValueError("Unsafe managed path: " + rel)
    result = home / p
    if not result.parent.resolve().is_relative_to(home.resolve()):
        raise ValueError("Path leaves HOME: " + rel)
    return result


def signature(path):
    if path.is_symlink():
        return {"link": os.readlink(path)}
    if not path.exists():
        return None
    if not path.is_file():
        raise ValueError("Expected a file: " + str(path))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(root):
    source = json.loads((root / "assets-manifest.json").read_text())
    result = {}
    for key, value in source.items():
        if not key.startswith("home/"):
            raise ValueError("Invalid asset path")
        rel = key[5:]
        path = safe(root / "home", rel)
        if signature(path) != value:
            raise ValueError("Asset verification failed: " + rel)
        if path.is_symlink() and not path.resolve().is_relative_to(
            (root / "home").resolve()
        ):
            raise ValueError("External asset link")
        result[rel] = value
    return result


def previous(repo, commit):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("A full commit SHA is required")
    data = json.loads(
        subprocess.check_output(
            ["git", "-C", str(repo), "show", commit + ":assets-manifest.json"],
            text=True,
        )
    )
    return {k[5:]: v for k, v in data.items() if k.startswith("home/")}


def plan(root, old, home=HOME):
    new = manifest(root)
    changes = []
    conflicts = []
    for rel in sorted(set(old) | set(new)):
        if protected(rel) or old.get(rel) == new.get(rel):
            continue
        dst = safe(home, rel)
        current = signature(dst)
        if current == new.get(rel):
            continue
        if current != old.get(rel) and current is not None:
            conflicts.append(rel)
            continue
        changes.append(rel)
    return changes, conflicts, new


def copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.is_dir() and not dst.is_symlink():
        raise ValueError("Refusing to replace a directory: " + str(dst))
    temporary = dst.with_name(dst.name + ".hyprnerd-tmp")
    if temporary.exists() or temporary.is_symlink():
        temporary.unlink()
    if src.is_symlink():
        temporary.symlink_to(os.readlink(src))
    else:
        shutil.copy2(src, temporary)
    temporary.replace(dst)


def check_live():
    subprocess.run(
        ["Hyprland", "--verify-config", "-c", str(CONFIG / "hypr/hyprland.lua")],
        check=True,
        capture_output=True,
        timeout=30,
    )
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        subprocess.run(
            ["hyprctl", "reload", "config-only"],
            check=True,
            capture_output=True,
            timeout=10,
        )
        if command(["hyprctl", "configerrors"]):
            raise RuntimeError("Hyprland設定にエラーがあります")
        # Polkit authorizes desktop-session children; an SSH-spawned shell is inactive.
        launch = shlex.quote(str(SCRIPTS / "ShellStartup.sh")) + " --restart"
        subprocess.run(
            [
                "hyprctl",
                "eval",
                "hl.exec_cmd(" + json.dumps(launch, ensure_ascii=False) + ")",
            ],
            check=True,
            capture_output=True,
            timeout=10,
        )
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            try:
                state = json.loads(
                    command(
                        [
                            "qs",
                            "ipc",
                            "-p",
                            str(CONFIG / "quickshell/hyprnerd"),
                            "call",
                            "shell",
                            "status",
                        ],
                        "{}",
                    )
                )
                if state.get("online") and state.get("screens"):
                    break
            except ValueError:
                pass
            time.sleep(0.15)
        else:
            raise RuntimeError("Quickshellの起動確認に失敗しました")


def stop_shell():
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        subprocess.run(
            [str(SCRIPTS / "ShellStartup.sh"), "--stop"],
            check=False,
            capture_output=True,
            timeout=10,
        )


def snapshot(home, changes, old_installation, backups=BACKUPS):
    directory = backups / datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    directory.mkdir(parents=True, mode=0o700)
    records = {}
    for rel in changes:
        source = safe(home, rel)
        records[rel] = signature(source)
        if source.exists() or source.is_symlink():
            copy(source, directory / "files" / rel)
    atomic(
        directory / "manifest.json",
        {
            "home": str(home),
            "files": records,
            "installation": old_installation,
            "after": {},
        },
    )
    return directory


def restore(directory, home=HOME, verify=check_live):
    data = json.loads((directory / "manifest.json").read_text())
    if data["home"] != str(home):
        raise ValueError("別のHOMEのバックアップです")
    # Verify everything before the first write, including backup contents.
    for rel, expected in data["files"].items():
        safe(home, rel)
        if expected is not None and signature(directory / "files" / rel) != expected:
            raise ValueError("バックアップが変更されています: " + rel)
        if data.get("after") and signature(safe(home, rel)) != data["after"].get(rel):
            raise ValueError("更新後に編集されたため復元を中止しました: " + rel)
    stop_shell()
    for rel, expected in data["files"].items():
        dst = safe(home, rel)
        if expected is None:
            if dst.exists() or dst.is_symlink():
                dst.unlink()
        else:
            copy(directory / "files" / rel, dst)
    if home == HOME:
        atomic(INSTALLATION, data["installation"])
    if verify:
        verify()
    print("復元しました:", directory.name)


def apply(root, old, commit, home=HOME, verify=check_live, backups=BACKUPS):
    changes, conflicts, new = plan(root, old, home)
    if conflicts:
        raise ValueError(
            "手元で変更されたファイルがあります。更新を中止しました:\n"
            + "\n".join(conflicts)
        )
    previous_install = (
        json.loads(INSTALLATION.read_text())
        if INSTALLATION.exists()
        else {"repository": str(root), "commit": None}
    )
    if not changes:
        if home == HOME:
            atomic(
                INSTALLATION,
                {
                    "repository": previous_install["repository"],
                    "commit": commit,
                    "source": str(root),
                },
            )
        print("更新対象はありません")
        return None
    directory = snapshot(home, changes, previous_install, backups)
    stop_shell()
    try:
        for rel in changes:
            dst = safe(home, rel)
            if rel in new:
                copy(root / "home" / rel, dst)
            elif dst.exists() or dst.is_symlink():
                dst.unlink()
        if verify:
            verify()
        data = json.loads((directory / "manifest.json").read_text())
        data["after"] = {rel: signature(safe(home, rel)) for rel in changes}
        atomic(directory / "manifest.json", data)
        if home == HOME:
            atomic(
                INSTALLATION,
                {
                    "repository": previous_install["repository"],
                    "commit": commit,
                    "source": str(root),
                },
            )
    except BaseException:
        restore(directory, home, verify)
        raise
    print("更新しました:", len(changes), "ファイル / バックアップ:", directory.name)
    return directory


def update():
    data = json.loads(INSTALLATION.read_text())
    repo = pathlib.Path(data["repository"])
    origin = subprocess.check_output(
        ["git", "-C", str(repo), "remote", "get-url", "origin"], text=True
    ).strip()
    if origin not in (
        "https://github.com/hama6767/hyprnerd.git",
        "https://github.com/hama6767/hyprnerd",
        "git@github.com:hama6767/hyprnerd.git",
    ):
        raise ValueError("更新元は hama6767/hyprnerd のみ対応しています")
    subprocess.run(["git", "-C", str(repo), "fetch", "origin", "main"], check=True)
    request = urllib.request.Request(
        "https://api.github.com/repos/hama6767/hyprnerd/actions/workflows/ci.yml/runs?branch=main&status=success&per_page=30",
        headers={"User-Agent": "hyprnerd", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        runs = json.load(response)["workflow_runs"]
    commit = next(
        (
            r["head_sha"]
            for r in runs
            if r["event"] in ("push", "workflow_dispatch")
            and r["conclusion"] == "success"
        ),
        None,
    )
    if not commit:
        raise RuntimeError("CIを通過したリビジョンがありません")
    subprocess.run(
        ["git", "-C", str(repo), "merge-base", "--is-ancestor", commit, "origin/main"],
        check=True,
    )
    if commit == data["commit"]:
        print("検証済みの最新版です")
        return
    old = previous(repo, data["commit"])
    stage = STATE / "sources" / commit
    if not stage.exists():
        stage.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.TemporaryDirectory(prefix="source-", dir=stage.parent) as name:
            temporary = pathlib.Path(name)
            archive = temporary / "source.tar"
            subprocess.run(
                [
                    "git",
                    "-C",
                    str(repo),
                    "archive",
                    "--format=tar",
                    "--output=" + str(archive),
                    commit,
                ],
                check=True,
            )
            with tarfile.open(archive) as tf:
                tf.extractall(temporary / "repo", filter="data")
            manifest(temporary / "repo")
            (temporary / "repo").replace(stage)
    apply(stage, old, commit)


def doctor():
    checks = {}
    for name in ("Hyprland", "qs", "python3", "kitty", "wpctl", "brightnessctl", "gh"):
        checks[name] = shutil.which(name) is not None
    checks["充電上限ヘルパー"] = pathlib.Path("/usr/libexec/hyprnerd-charge").is_file()
    checks["導入記録"] = INSTALLATION.exists()
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        checks["Hyprland設定"] = not bool(command(["hyprctl", "configerrors"]))
        checks["Quickshell応答"] = (
            command(
                [
                    "qs",
                    "ipc",
                    "-p",
                    str(CONFIG / "quickshell/hyprnerd"),
                    "call",
                    "shell",
                    "ping",
                ]
            )
            == "hyprnerd-ready"
        )
    for label, ok in checks.items():
        print(("OK   " if ok else "確認 ") + label)
    if INSTALLATION.exists():
        data = json.loads(INSTALLATION.read_text())
        repo = pathlib.Path(data.get("source", data["repository"]))
        subprocess.run(
            ["python3", str(repo / "scripts/install-quickshell.py"), "--check"]
        )


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument(
        "action", choices=["doctor", "update", "rollback", "backup", "backups", "apply"]
    )
    p.add_argument("backup", nargs="?")
    p.add_argument("--source", type=pathlib.Path)
    p.add_argument("--base")
    p.add_argument("--commit")
    p.add_argument("--no-reload", action="store_true")
    a = p.parse_args(argv)
    STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (STATE / "maintenance.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if a.action == "doctor":
            doctor()
        elif a.action == "update":
            update()
        elif a.action == "backup":
            record = json.loads(INSTALLATION.read_text())
            source = pathlib.Path(record.get("source", record["repository"]))
            paths = [
                rel
                for rel in manifest(source)
                if safe(HOME, rel).exists() or safe(HOME, rel).is_symlink()
            ]
            for private in (CONFIG / "hyprnerd", STATE / "worksets"):
                if private.exists():
                    paths.extend(
                        str(p.relative_to(HOME))
                        for p in private.rglob("*.json")
                        if p.is_file()
                    )
            directory = snapshot(HOME, sorted(set(paths)), record)
            data = json.loads((directory / "manifest.json").read_text())
            data["after"] = data["files"]
            atomic(directory / "manifest.json", data)
            print("バックアップ:", directory.name)
        elif a.action == "backups":
            for path in sorted(BACKUPS.glob("*/manifest.json")):
                print(path.parent.name)
        elif a.action == "rollback":
            names = sorted(p.parent for p in BACKUPS.glob("*/manifest.json"))
            if not names:
                raise ValueError("バックアップがありません")
            directory = BACKUPS / a.backup if a.backup else names[-1]
            if directory.parent != BACKUPS or not re.fullmatch(
                r"\d{8}-\d{6}-\d{6}", directory.name
            ):
                raise ValueError("バックアップIDが不正です")
            restore(directory)
        else:
            if not a.source or not a.base:
                p.error("apply requires --source and --base")
            apply(
                a.source.resolve(),
                previous(a.source, a.base),
                a.commit or a.base,
                verify=None if a.no_reload else check_live,
            )
