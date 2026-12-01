#!/usr/bin/env python3
"""Exercise the complete QML shell in an isolated headless Wayland display (no real actions)."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    qs = shutil.which('qs') or shutil.which('quickshell')
    sway = shutil.which('sway')
    pipewire = shutil.which('pipewire')
    if not qs or not sway or not pipewire:
        raise SystemExit('Install Quickshell 0.3.2, Sway and PipeWire to run this UI test.')
    with tempfile.TemporaryDirectory(prefix='hyprnerd-shell-test-') as temporary:
        base = Path(temporary)
        runtime = base / 'runtime'
        runtime.mkdir(mode=0o700)
        config = base / 'shell'
        shutil.copytree(ROOT / 'home/.config/quickshell/hyprnerd', config)
        env = {**os.environ, 'XDG_RUNTIME_DIR': str(runtime), 'XDG_CACHE_HOME': str(base / 'cache'),
               'QT_QPA_PLATFORM': 'wayland', 'QT_QUICK_BACKEND': 'software', 'QT_STYLE_OVERRIDE': 'Fusion',
               'HYPRNERD_SHELL_TEST': '1', 'QS_NO_RELOAD_POPUP': '1'}
        for key in ('QT_PLUGIN_PATH', 'QT_QPA_PLATFORMTHEME', 'HYPRLAND_INSTANCE_SIGNATURE', 'WAYLAND_DISPLAY'):
            env.pop(key, None)
        env.update(WLR_BACKENDS='headless', WLR_RENDERER='pixman', WLR_LIBINPUT_NO_DEVICES='1')
        compositor_config = base / 'sway.conf'
        compositor_config.write_text('output * mode 1280x800\nseat * hide_cursor 1000\nxwayland disable\n')
        server_log = (base / 'sway.log').open('w+')
        server = subprocess.Popen([sway, '-c', str(compositor_config)], env=env, stdout=server_log, stderr=subprocess.STDOUT)
        sound = subprocess.Popen([pipewire], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                sockets = [p for p in runtime.glob('wayland-*') if p.is_socket()]
                if sockets and (runtime / 'pipewire-0').is_socket():
                    break
                if server.poll() is not None:
                    server_log.seek(0)
                    raise RuntimeError(server_log.read())
                time.sleep(.1)
            else:
                raise RuntimeError('Headless Sway/PipeWire did not start')
            env['WAYLAND_DISPLAY'] = sockets[0].name
            env['SWAYSOCK'] = str(next(runtime.glob('sway-ipc.*.sock')))
            with (base / 'shell.log').open('w+') as log:
                shell = subprocess.Popen([qs, '-p', str(config), '--no-color'], env=env, stdout=log, stderr=subprocess.STDOUT)
                def ipc(*args):
                    return subprocess.run([qs, 'ipc', '-p', str(config), 'call', 'shell', *args], env=env, capture_output=True, text=True, timeout=5)
                try:
                    for _ in range(100):
                        if shell.poll() is not None:
                            raise RuntimeError('Shell exited during startup')
                        if ipc('ping').returncode == 0:
                            break
                        time.sleep(.1)
                    else:
                        raise RuntimeError('Shell IPC never became ready')
                    for page in ('dashboard', 'calendar', 'apps', 'workspaces'):
                        assert ipc('panel', page).returncode == 0, page
                        time.sleep(.3)
                        state = json.loads(ipc('status').stdout)
                        assert state['popup'] == page and state['battery']['percent'] == 66, state
                        assert ipc('close').returncode == 0
                    assert ipc('toggle').returncode == 0
                    assert ipc('toggle').returncode == 0
                    subprocess.run(['swaymsg', 'create_output'], env=env, check=True, stdout=subprocess.DEVNULL)
                    time.sleep(.5)
                    assert len(json.loads(ipc('status').stdout)['screens']) == 2
                    subprocess.run(['swaymsg', 'output', 'HEADLESS-2', 'disable'], env=env, check=True, stdout=subprocess.DEVNULL)
                    time.sleep(.5)
                    assert len(json.loads(ipc('status').stdout)['screens']) == 1
                    time.sleep(.3)
                finally:
                    shell.terminate()
                    try:
                        shell.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        shell.kill(); shell.wait()
                    log.seek(0)
                    output = log.read()
                    print(output)
                assert 'HYPRNERD_SHELL_READY' in output, output
                assert not re.search(r'ERROR|ReferenceError|TypeError|Binding loop|Cannot assign|Unable to assign|is not a type', output, re.I), output
                print('PASS: Quickshell loads; battery, four panels, IPC, visibility and monitor add/remove work at 1280×800.')
        finally:
            sound.terminate()
            sound.wait(timeout=5)
            server_log.close()
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill(); server.wait()


if __name__ == '__main__':
    main()
