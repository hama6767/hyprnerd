#!/usr/bin/env python3
"""Keep Quickshell's private Qt ABI aligned; rebuild a pinned source when required."""
import argparse, hashlib, json, os, pathlib, re, shutil, subprocess, tarfile, tempfile, urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
HOME = pathlib.Path.home()


def probe(binary="qs"):
    with tempfile.TemporaryDirectory(prefix="hyprnerd-qt-probe-") as name:
        folder = pathlib.Path(name)
        (folder / "shell.qml").write_text(
            "import QtQuick\nimport Quickshell\nShellRoot { Timer { interval: 50; running: true; onTriggered: Qt.quit() } }\n"
        )
        env = {
            **os.environ,
            "QT_QPA_PLATFORM": "offscreen",
            "QT_QUICK_BACKEND": "software",
            "QT_STYLE_OVERRIDE": "Fusion",
            "XDG_CACHE_HOME": str(folder / "cache"),
        }
        for key in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORMTHEME", "WAYLAND_DISPLAY"):
            env.pop(key, None)
        result = subprocess.run(
            [binary, "-p", str(folder), "--no-color"],
            env=env,
            capture_output=True,
            text=True,
            timeout=15,
        )
        log = result.stdout + result.stderr
        mismatch = re.search(r"built against Qt ([\d.]+).*updated to Qt ([\d.]+)", log)
        return {
            "ok": result.returncode == 0 and mismatch is None,
            "built": mismatch[1] if mismatch else None,
            "runtime": mismatch[2] if mismatch else None,
            "error": log[-2000:] if result.returncode else "",
        }


def build():
    if "ID=arch" not in pathlib.Path("/etc/os-release").read_text():
        raise SystemExit(
            "Native rebuild supports Arch. Keep Ubuntu’s matched Qt/Quickshell bundle together."
        )
    spec = json.loads((ROOT / "dependencies.lock.json").read_text())[
        "quickshell_source"
    ]
    qt = subprocess.check_output(
        ["pkg-config", "--modversion", "Qt6Core"], text=True
    ).strip()
    prefix = HOME / ".local/opt/hyprnerd-quickshell" / (spec["version"] + "-qt" + qt)
    marker = prefix / "hyprnerd-build.json"
    expected = {"source": spec["sha256"], "qt": qt, "version": spec["version"]}
    if (
        not marker.exists()
        or json.loads(marker.read_text()) != expected
        or not (prefix / "bin/qs").exists()
    ):
        cache = HOME / ".cache/hyprnerd-build"
        cache.mkdir(parents=True, exist_ok=True)
        archive = cache / ("quickshell-" + spec["version"] + ".tar.gz")
        if (
            not archive.exists()
            or hashlib.sha256(archive.read_bytes()).hexdigest() != spec["sha256"]
        ):
            with urllib.request.urlopen(spec["url"], timeout=60) as response:
                data = response.read()
            if hashlib.sha256(data).hexdigest() != spec["sha256"]:
                raise ValueError("Quickshell source checksum mismatch")
            archive.write_bytes(data)
        source = cache / ("quickshell-" + spec["version"])
        if not source.exists():
            with tarfile.open(archive) as tf:
                tf.extractall(cache, filter="data")
        command = [
            "cmake",
            "-S",
            str(source),
            "-B",
            str(source / "build"),
            "-GNinja",
            "-DCMAKE_BUILD_TYPE=Release",
            "-DCMAKE_C_COMPILER=clang",
            "-DCMAKE_CXX_COMPILER=clang++",
            "-DCMAKE_CXX_FLAGS=-pthread",
            "-DDISTRIBUTOR=hyprnerd",
            "-DINSTALL_QML_PREFIX=lib/qt6/qml",
            "-DCMAKE_INSTALL_PREFIX=" + str(prefix),
        ]
        subprocess.run(command, check=True)
        subprocess.run(
            [
                "cmake",
                "--build",
                str(source / "build"),
                "-j" + str(min(4, os.cpu_count() or 2)),
            ],
            check=True,
        )
        subprocess.run(["cmake", "--install", str(source / "build")], check=True)
        if not probe(str(prefix / "bin/qs"))["ok"]:
            raise RuntimeError(
                "Built Quickshell failed its Qt probe; previous launcher retained"
            )
        marker.write_text(json.dumps(expected) + "\n")
    wrapper = HOME / ".local/bin/qs"
    wrapper.parent.mkdir(parents=True, exist_ok=True)
    if wrapper.exists() and not wrapper.with_name("qs.before-hyprnerd").exists():
        shutil.copy2(wrapper, wrapper.with_name("qs.before-hyprnerd"))
    # The shell wrapper checks a Qt patch change before loading private Qt APIs.
    content = "#!/bin/sh\nunset QT_PLUGIN_PATH QT_QPA_PLATFORMTHEME\nexport QT_STYLE_OVERRIDE=Fusion\n"
    content += (
        'if [ "$(pkg-config --modversion Qt6Core 2>/dev/null)" != "'
        + qt
        + '" ]; then\n  printf "%s\\n" "Qt changed: run hyprnerd repair-shell" >&2\n  exit 78\nfi\n'
    )
    content += (
        'exec "$HOME/.local/opt/hyprnerd-quickshell/' + prefix.name + '/bin/qs" "$@"\n'
    )
    temporary = wrapper.with_name("qs.tmp")
    temporary.write_text(content)
    temporary.chmod(0o755)
    temporary.replace(wrapper)
    print("Quickshell " + spec["version"] + " / Qt " + qt)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--ensure", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    result = probe()
    if result["ok"]:
        print("Quickshell / Qt: OK")
        return
    if a.apply or a.ensure:
        build()
    else:
        print(json.dumps(result, ensure_ascii=False))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
