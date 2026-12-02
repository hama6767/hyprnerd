"""Desktop-entry catalog and launch; never copy live process arguments or titles."""

import configparser, os, pathlib, re, shlex, subprocess
from .common import HOME


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", value.lower().removesuffix(".desktop"))


def catalog():
    result = {}
    roots = [
        HOME / ".local/share/applications",
        *[
            pathlib.Path(p) / "applications"
            for p in os.environ.get(
                "XDG_DATA_DIRS", "/usr/local/share:/usr/share"
            ).split(":")
        ],
        pathlib.Path("/var/lib/flatpak/exports/share/applications"),
        HOME / ".local/share/flatpak/exports/share/applications",
    ]
    for root in roots:
        for path in sorted(root.glob("*.desktop")):
            if path.name in result:
                continue
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            try:
                parser.read(path)
                entry = parser["Desktop Entry"]
                if (
                    entry.get("Type", "Application") != "Application"
                    or entry.get("Hidden", "false") == "true"
                    or entry.get("NoDisplay", "false") == "true"
                    or not entry.get("Exec")
                ):
                    continue
                result[path.name] = {
                    "id": path.name,
                    "name": entry.get("Name", path.stem),
                    "icon": entry.get("Icon", "application-x-executable"),
                    "class": entry.get("StartupWMClass", ""),
                    "exec": entry["Exec"],
                    "terminal": entry.get("Terminal", "false") == "true",
                    "path": str(path),
                }
            except (OSError, ValueError, KeyError, configparser.Error):
                continue
    return result


def match(app, entries):
    needle = normalize(app)
    for value in entries.values():
        aliases = [value["id"], value["class"], value["name"]]
        if any(normalize(a) == needle for a in aliases):
            return value
    for value in entries.values():
        if needle and (
            normalize(value["id"]).endswith(needle)
            or needle.startswith("firefox")
            and "firefox" in normalize(value["id"])
        ):
            return value
    return None


def launch_environment():
    """Keep the shell's bundled loaders out of ordinary desktop applications."""
    env = os.environ.copy()
    bundles = {str(HOME / ".local/share/ml4w-tools/quickshell")}
    sharun = env.get("SHARUN_DIR", "")
    if os.path.isabs(sharun) and os.path.realpath(sharun) != "/":
        bundles.add(sharun)
    bundles = {os.path.realpath(path) for path in bundles}

    def private_path(value):
        path = os.path.realpath(value) if value else ""
        return any(path == root or path.startswith(root + "/") for root in bundles)

    for name in ("PATH", "XDG_DATA_DIRS", "GCONV_PATH", "GSETTINGS_SCHEMA_DIR", "LD_LIBRARY_PATH"):
        if name not in env:
            continue
        paths = [path for path in env[name].split(os.pathsep) if not private_path(path)]
        if paths:
            env[name] = os.pathsep.join(paths)
        else:
            env.pop(name)
    for name in ("SHARUN_DIR", "CROSS_LIBC_DLOPEN_ROOT"):
        if private_path(env.get(name, "")):
            env.pop(name, None)
    return env


def launch(identifier):
    entry = catalog().get(identifier)
    if entry is None:
        raise ValueError("アプリが見つかりません: " + str(identifier))
    args = []
    for token in shlex.split(entry["exec"]):
        if token == "%i":
            args += ["--icon", entry["icon"]]
        elif token == "%c":
            args.append(entry["name"])
        elif token == "%k":
            args.append(entry["path"])
        elif token not in ("%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%v", "%m"):
            args.append(token.replace("%%", "%"))
    if not args:
        raise ValueError("起動コマンドがありません")
    if entry["terminal"]:
        args = [
            "kitty",
            "--single-instance",
            "--instance-group",
            "hyprnerd-fast",
            "-e",
            *args,
        ]
    subprocess.Popen(
        args,
        env=launch_environment(),
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
