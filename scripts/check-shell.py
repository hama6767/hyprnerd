#!/usr/bin/env python3
"""Exercise the complete QML shell in an isolated headless Wayland display (no real actions)."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import socket
import struct
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


class VirtualPointer:
    """A real wlr-virtual-pointer for the isolated Sway seat; no system input access."""

    def __init__(self, path):
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.socket.settimeout(3)
        self.socket.connect(str(path))
        self.buffer = b""
        self.next_id = 6
        self.send(1, 1, struct.pack("=I", 2))
        self.send(1, 0, struct.pack("=I", 3))
        name = None
        while True:
            obj, opcode, data = self.receive()
            if obj == 2 and opcode == 0:
                global_id, size = struct.unpack_from("=II", data)
                interface = data[8 : 8 + size - 1].decode()
                if interface == "zwlr_virtual_pointer_manager_v1":
                    name = global_id
            if obj == 3:
                break
        if name is None:
            raise RuntimeError("Sway does not expose a virtual pointer")
        interface = b"zwlr_virtual_pointer_manager_v1\0"
        encoded = (
            struct.pack("=I", len(interface))
            + interface
            + b"\0" * ((-len(interface)) % 4)
        )
        self.send(2, 0, struct.pack("=I", name) + encoded + struct.pack("=II", 1, 4))
        self.send(4, 0, struct.pack("=II", 0, 5))
        self.sync()

    def send(self, obj, opcode, data=b""):
        self.socket.sendall(
            struct.pack("=II", obj, ((len(data) + 8) << 16) | opcode) + data
        )

    def receive(self):
        while len(self.buffer) < 8:
            self.buffer += self.socket.recv(65536)
        obj, word = struct.unpack_from("=II", self.buffer)
        size = word >> 16
        while len(self.buffer) < size:
            self.buffer += self.socket.recv(65536)
        data = self.buffer[8:size]
        self.buffer = self.buffer[size:]
        if obj == 1 and word & 65535 == 0:
            raise RuntimeError("Wayland protocol error: " + repr(data))
        return obj, word & 65535, data

    def sync(self):
        target = self.next_id
        self.next_id += 1
        self.send(1, 0, struct.pack("=I", target))
        while self.receive()[0] != target:
            pass

    def move(self, x, y):
        self.send(
            5,
            1,
            struct.pack(
                "=IIIII", int(time.monotonic() * 1000) & 0xFFFFFFFF, x, y, 1280, 800
            ),
        )
        self.send(5, 4)
        self.sync()

    def click(self):
        for state in (1, 0):
            self.send(
                5,
                2,
                struct.pack(
                    "=III", int(time.monotonic() * 1000) & 0xFFFFFFFF, 272, state
                ),
            )
            self.send(5, 4)
            self.sync()

    def close(self):
        self.socket.close()


def main():
    os.environ["PATH"] = str(Path.home() / ".local/bin") + ":" + os.environ.get("PATH", "")
    qs = shutil.which("qs") or shutil.which("quickshell")
    sway = shutil.which("sway")
    pipewire = shutil.which("pipewire")
    if not qs or not sway or not pipewire:
        raise SystemExit(
            "Install Quickshell 0.3.2, Sway and PipeWire to run this UI test."
        )
    with tempfile.TemporaryDirectory(prefix="hyprnerd-shell-test-") as temporary:
        base = Path(temporary)
        runtime = base / "runtime"
        runtime.mkdir(mode=0o700)
        config = base / "shell"
        shutil.copytree(ROOT / "home/.config/quickshell/hyprnerd", config)
        env = {
            **os.environ,
            "XDG_RUNTIME_DIR": str(runtime),
            "XDG_CACHE_HOME": str(base / "cache"),
            "QT_QPA_PLATFORM": "wayland",
            "QT_QUICK_BACKEND": "software",
            "QT_STYLE_OVERRIDE": "Fusion",
            "HYPRNERD_SHELL_TEST": "1",
            "QS_NO_RELOAD_POPUP": "1",
        }
        for key in (
            "QT_PLUGIN_PATH",
            "QT_QPA_PLATFORMTHEME",
            "HYPRLAND_INSTANCE_SIGNATURE",
            "WAYLAND_DISPLAY",
        ):
            env.pop(key, None)
        env.update(
            WLR_BACKENDS="headless", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1"
        )
        compositor_config = base / "sway.conf"
        compositor_config.write_text(
            "output * mode 1280x800\nseat * hide_cursor 1000\nxwayland disable\n"
        )
        server_log = (base / "sway.log").open("w+")
        server = subprocess.Popen(
            [sway, "-c", str(compositor_config)],
            env=env,
            stdout=server_log,
            stderr=subprocess.STDOUT,
        )
        sound = subprocess.Popen(
            [pipewire], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        try:
            for _ in range(100):
                sockets = [p for p in runtime.glob("wayland-*") if p.is_socket()]
                if sockets and (runtime / "pipewire-0").is_socket():
                    break
                if server.poll() is not None:
                    server_log.seek(0)
                    raise RuntimeError(server_log.read())
                time.sleep(0.1)
            else:
                raise RuntimeError("Headless Sway/PipeWire did not start")
            env["WAYLAND_DISPLAY"] = sockets[0].name
            env["SWAYSOCK"] = str(next(runtime.glob("sway-ipc.*.sock")))
            with (base / "shell.log").open("w+") as log:
                shell = subprocess.Popen(
                    [qs, "-p", str(config), "--no-color"],
                    env=env,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                )

                def ipc(*args):
                    return subprocess.run(
                        [qs, "ipc", "-p", str(config), "call", "shell", *args],
                        env=env,
                        capture_output=True,
                        text=True,
                        timeout=5,
                    )

                try:
                    for _ in range(100):
                        if shell.poll() is not None:
                            raise RuntimeError("Shell exited during startup")
                        if ipc("ping").returncode == 0:
                            break
                        time.sleep(0.1)
                    else:
                        raise RuntimeError("Shell IPC never became ready")
                    for page in (
                        "dashboard",
                        "calendar",
                        "apps",
                        "workspaces",
                        "connections",
                        "weather",
                        "settings",
                        "profiles",
                    ):
                        assert ipc("panel", page).returncode == 0, page
                        time.sleep(0.3)
                        state = json.loads(ipc("status").stdout)
                        assert (
                            state["popup"] == page and state["battery"]["percent"] == 66
                        ), state
                        if os.environ.get("HYPRNERD_SCREENSHOTS"):
                            destination = Path(os.environ["HYPRNERD_SCREENSHOTS"])
                            destination.mkdir(parents=True, exist_ok=True)
                            subprocess.run(
                                ["grim", str(destination / (page + ".png"))],
                                env=env,
                                check=True,
                                stdout=subprocess.DEVNULL,
                            )
                        assert ipc("close").returncode == 0
                    pointer = VirtualPointer(runtime / env["WAYLAND_DISPLAY"])
                    pointer.move(640, 798)
                    time.sleep(0.4)
                    assert (
                        json.loads(ipc("status").stdout)["docks"].get("HEADLESS-1")
                        is True
                    ), ipc("status").stdout
                    pointer.move(640, 400)
                    time.sleep(0.9)
                    assert (
                        json.loads(ipc("status").stdout)["docks"].get("HEADLESS-1")
                        is False
                    )
                    pointer.close()
                    assert ipc("toggle").returncode == 0
                    assert ipc("toggle").returncode == 0
                    subprocess.run(
                        ["swaymsg", "create_output"],
                        env=env,
                        check=True,
                        stdout=subprocess.DEVNULL,
                    )
                    time.sleep(0.5)
                    assert len(json.loads(ipc("status").stdout)["screens"]) == 2
                    subprocess.run(
                        ["swaymsg", "output", "HEADLESS-2", "disable"],
                        env=env,
                        check=True,
                        stdout=subprocess.DEVNULL,
                    )
                    time.sleep(0.5)
                    assert len(json.loads(ipc("status").stdout)["screens"]) == 1
                    time.sleep(0.3)
                finally:
                    shell.terminate()
                    try:
                        shell.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        shell.kill()
                        shell.wait()
                    log.seek(0)
                    output = log.read()
                    print(output)
                assert "HYPRNERD_SHELL_READY" in output, output
                assert not re.search(
                    r"\bERROR\b|ReferenceError|TypeError|Binding loop|Cannot assign|Unable to assign|is not a type|built against Qt",
                    output,
                    re.I,
                ), output
                print(
                    "PASS: Quickshell loads; battery, eight panels, IPC, visibility and monitor add/remove work at 1280×800."
                )
        finally:
            sound.terminate()
            sound.wait(timeout=5)
            server_log.close()
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


if __name__ == "__main__":
    main()
