#!/usr/bin/env python3
"""One event-driven desktop stream and low-rate system sampling for Quickshell."""
import argparse
import json
import os
import pathlib
import re
import select
import shutil
import socket
import subprocess
import sys
import time

sys.dont_write_bytecode = True
from WorkspaceOverview import collect, group_number
from MonitorIndicator import monitor_label

HOME = pathlib.Path.home()
CONFIG = pathlib.Path(os.environ.get('XDG_CONFIG_HOME', HOME / '.config'))
RUNTIME = pathlib.Path(os.environ.get('XDG_RUNTIME_DIR', '/run/user/' + str(os.getuid())))
SCRIPTS = CONFIG / 'hypr/scripts'


def read(path, default=''):
    try:
        return pathlib.Path(path).read_text().strip()
    except (OSError, UnicodeError):
        return default


def number(path):
    try:
        return float(read(path))
    except ValueError:
        return None


def command(args, default='', timeout=2):
    try:
        return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, timeout=timeout).strip()
    except (OSError, subprocess.SubprocessError):
        return default


def battery_status(root=pathlib.Path('/sys/class/power_supply')):
    batteries = []
    for path in sorted(root.glob('*')):
        if read(path / 'type') != 'Battery' or read(path / 'scope') == 'Device' or read(path / 'present', '1') == '0':
            continue
        capacity = number(path / 'capacity')
        now, full = number(path / 'energy_now'), number(path / 'energy_full')
        power = number(path / 'power_now')
        if now is None or full is None:
            charge, total, voltage = number(path / 'charge_now'), number(path / 'charge_full'), number(path / 'voltage_now')
            if charge is not None and total and voltage:
                now, full = charge * voltage / 1e6, total * voltage / 1e6
                current = number(path / 'current_now')
                if current is not None:
                    power = current * voltage / 1e6
        if capacity is None and now is not None and full:
            capacity = 100 * now / full
        batteries.append({'name': path.name, 'percent': None if capacity is None else round(max(0, min(100, capacity))),
                          'status': read(path / 'status', 'Unknown'), 'energy': now, 'full': full, 'power': power})
    if not batteries:
        return {'present': False, 'percent': None, 'devices': []}
    known = [b['percent'] for b in batteries if b['percent'] is not None]
    if all(b['energy'] is not None and b['full'] and b['full'] > 0 for b in batteries):
        percent = round(100 * sum(b['energy'] for b in batteries) / sum(b['full'] for b in batteries))
    else:
        percent = round(sum(known) / len(known)) if known else None
    charging = any(b['status'] == 'Charging' for b in batteries)
    discharging = any(b['status'] == 'Discharging' for b in batteries)
    minutes = None
    if all(b['power'] and b['power'] > 0 and b['energy'] is not None and b['full'] for b in batteries):
        energy = sum(b['full'] - b['energy'] if charging else b['energy'] for b in batteries)
        minutes = round(60 * energy / sum(b['power'] for b in batteries))
    return {'present': True, 'percent': None if percent is None else max(0, min(100, percent)),
            'charging': charging, 'discharging': discharging, 'minutes': minutes,
            'status': '充電中' if charging else '使用中' if discharging else '電源接続',
            'devices': batteries, 'critical': discharging and percent is not None and percent <= 10}


def query(name):
    return json.loads(command(['hyprctl', '-j', name], '{}'))


def desktop_status():
    monitors, windows, workspaces = query('monitors'), query('clients'), query('workspaces')
    if not isinstance(monitors, list):
        return {'connected': False, 'monitors': [], 'groups': [], 'current': 1}
    monitors = sorted((m for m in monitors if not m.get('disabled') and m.get('mirrorOf') in (None, '', 'none', -1)),
                      key=lambda m: (m['x'], m['y'], m['name']))
    active = next((m for m in monitors if m.get('focused')), {})
    current = group_number(active.get('activeWorkspace', {})) or 1
    groups = collect(workspaces, windows, current)
    titles = {m['name']: next((w.get('title', '') for w in windows if w.get('monitor') == m['id'] and w.get('focusHistoryID') == 0), '') for m in monitors}
    for group in groups:
        group['windows'] = [{'address': w['address'], 'title': w.get('title', ''), 'app': w.get('class', '')}
                            for w in windows if group_number(w.get('workspace', {})) == group['id'] and w.get('mapped') is not False]
    # Retain saved per-layout bar output restrictions when switching renderers.
    try:
        layout = json.loads(read(RUNTIME / 'kooldots-display-profiles/active-layout.json', '{}'))
        rule = layout.get('waybar', {})
        mode = rule.get('mode', 'all')
        primary = next((m.get('port') for m in layout.get('monitors', []) if m.get('identity') == layout.get('primary')), None)
        selected = {m.get('port') for m in layout.get('monitors', []) if m.get('identity') in rule.get('outputs', []) or m.get('port') in rule.get('outputs', [])}
    except (ValueError, TypeError):
        mode, primary, selected = 'all', None, set()
    return {'connected': True, 'current': current, 'groups': groups,
            'mode': read(HOME / '.local/state/hyprnerd/window-mode', 'tiling'),
            'monitors': [{'name': m['name'], 'label': monitor_label(i + 1), 'focused': m.get('focused', False),
                          'title': titles[m['name']], 'showBar': mode == 'all' or (mode == 'primary' and m['name'] == primary) or (mode == 'selected' and m['name'] in selected)}
                         for i, m in enumerate(monitors)]}


class SystemSampler:
    def __init__(self):
        self.cpu = None
        self.last_notice = False

    def sample(self, notify=True):
        values = [int(v) for v in read('/proc/stat').splitlines()[0].split()[1:]]
        total, idle = sum(values[:8]), sum(values[3:5])
        cpu = 0 if self.cpu is None or total == self.cpu[0] else round(100 * (1 - (idle - self.cpu[1]) / (total - self.cpu[0])))
        self.cpu = total, idle
        memory = dict(re.findall(r'^(\w+):\s+(\d+)', read('/proc/meminfo'), re.M))
        ram = round(100 * (1 - int(memory.get('MemAvailable', 0)) / max(1, int(memory.get('MemTotal', 1)))))
        battery = battery_status()
        if notify and battery.get('critical') and not self.last_notice:
            subprocess.Popen(['notify-send', '-u', 'critical', 'バッテリー残量が少なくなっています', str(battery['percent']) + '% · 電源を接続してください'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) if shutil.which('notify-send') else None
        self.last_notice = battery.get('critical', False)
        network = command(['nmcli', '-t', '-f', 'TYPE,STATE,CONNECTION', 'device', 'status'])
        connected = [line.split(':', 2) for line in network.splitlines() if ':connected:' in line and not line.startswith('loopback:')]
        connection = next((c for c in connected if c[0] in ('wifi', 'ethernet')), connected[0] if connected else None)
        backlight = next(iter(pathlib.Path('/sys/class/backlight').glob('*')), None)
        brightness = None
        if backlight and number(backlight / 'max_brightness'):
            brightness = round(100 * (number(backlight / 'brightness') or 0) / number(backlight / 'max_brightness'))
        temperatures = [number(p) for p in pathlib.Path('/sys/class/thermal').glob('thermal_zone*/temp')]
        temperatures = [v / 1000 for v in temperatures if v is not None and 0 < v < 150000]
        disk = shutil.disk_usage(HOME)
        caps = any(read(p) == '1' for p in pathlib.Path('/sys/class/leds').glob('*capslock/brightness'))
        palette = dict(re.findall(r'@define-color\s+(\w+)\s+(#[0-9a-fA-F]{6})', read(CONFIG / 'hypr/waybar/wallust/colors-waybar.css')))
        return {'battery': battery, 'cpu': cpu, 'memory': ram, 'temperature': round(max(temperatures)) if temperatures else None,
                'disk': round(100 * disk.used / disk.total), 'brightness': brightness, 'caps': caps,
                'network': {'connected': bool(connection), 'wireless': bool(connection and connection[0] == 'wifi'), 'name': connection[2].replace('\\:', ':') if connection else '未接続'},
                'nightlight': read(HOME / '.cache/.hyprsunset_state') == 'on',
                'idleInhibited': not bool(command(['pgrep', '-x', 'hypridle'])),
                'notifications': command(['swaync-client', '-c'], '0'),
                'dnd': command(['swaync-client', '-D'], 'false') == 'true',
                'profile': command(['powerprofilesctl', 'get'], ''),
                'palette': palette}


def action(name, value=''):
    fixed = {'launcher': ['rofi', '-show', 'drun', '-modi', 'run,drun,filebrowser,window'],
             'terminal': ['kitty', '--single-instance', '--instance-group', 'hyprnerd-fast'],
             'files': [str(SCRIPTS / 'WaybarScripts.sh'), '--files'], 'browser': ['firefox'],
             'settings': [str(SCRIPTS / 'Kool_Quick_Settings.sh')], 'wallpaper': [str(SCRIPTS / 'WallpaperSelect.sh')],
             'theme': [str(SCRIPTS / 'ThemeChanger.sh')], 'privacy': [str(SCRIPTS / 'WallpaperPrivacy.py')],
             'help': [str(SCRIPTS / 'KeyHints.sh')], 'displays': [str(SCRIPTS / 'DisplayProfileMenu.sh')],
             'overview': [str(SCRIPTS / 'OverviewToggle.sh')], 'lock': [str(SCRIPTS / 'LockScreen.sh')],
             'power': ['wlogout'], 'notifications': ['swaync-client', '-t', '-sw'], 'dnd': ['swaync-client', '-d', '-sw'],
             'network': ['nm-connection-editor'], 'bluetooth': ['blueman-manager'], 'mixer': ['pavucontrol'],
             'nightlight': [str(SCRIPTS / 'Hyprsunset.sh'), 'toggle'], 'idle': [str(SCRIPTS / 'Hypridle.sh'), 'toggle'],
             'keyboard': [str(SCRIPTS / 'KeyboardLayout.sh'), 'switch']}
    code = None
    if name in ('desktop', 'move'):
        target = int(value)
        if not 0 < target <= 2147483647:
            raise ValueError('Invalid desktop number')
        code = f'HYPRNERD_DESKTOP.switch({target})' if name == 'desktop' else f'HYPRNERD_DESKTOP.move({target},true)'
    elif name in ('next', 'previous', 'new', 'mode'):
        code = 'HYPRNERD_DESKTOP.' + {'next': 'step(1)', 'previous': 'step(-1)', 'new': 'new_workspace()', 'mode': 'toggle_mode()'}[name]
    elif name == 'focus':
        if not re.fullmatch(r'0x[0-9a-fA-F]+', value):
            raise ValueError('Invalid window address')
        code = 'hl.dispatch(hl.dsp.focus({window="address:' + value + '"}))'
    elif name == 'brightness':
        amount = max(5, min(100, int(value)))
        fixed[name] = ['brightnessctl', 'set', str(amount) + '%']
    elif name == 'profile' and value in ('power-saver', 'balanced', 'performance'):
        fixed[name] = ['powerprofilesctl', 'set', value]
    if code:
        subprocess.run(['hyprctl', 'eval', code], check=True)
    elif name in fixed:
        subprocess.Popen(fixed[name], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        raise ValueError('Unknown shell action: ' + name)


def stream():
    sampler = SystemSampler()
    signature = os.environ.get('HYPRLAND_INSTANCE_SIGNATURE', '')
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.connect(str(RUNTIME / 'hypr' / signature / '.socket2.sock'))
    connection.setblocking(False)
    next_system, desktop_due, pending = 0, 0, b''
    last = {}
    def emit(kind, data):
        encoded = json.dumps({'kind': kind, 'data': data}, ensure_ascii=False)
        if last.get(kind) != encoded:
            print(encoded, flush=True)
            last[kind] = encoded
    while True:
        now = time.monotonic()
        if desktop_due is not None and now >= desktop_due:
            emit('desktop', desktop_status());desktop_due = None
        if now >= next_system:
            emit('system', sampler.sample());next_system = time.monotonic() + 5
            # Mode changes and display restrictions can be updated without IPC.
            if desktop_due is None:desktop_due = next_system
        ready, _, _ = select.select([connection], [], [], max(0, min(next_system, desktop_due or next_system) - time.monotonic()))
        if ready:
            chunk = connection.recv(65536)
            if not chunk:return
            pending += chunk
            while b'\n' in pending:
                line, pending = pending.split(b'\n', 1)
                event = line.partition(b'>>')[0]
                if event in (b'focusedmon', b'activewindowv2', b'windowtitlev2', b'openwindow', b'closewindow', b'movewindow', b'workspace', b'monitoradded', b'monitorremoved', b'configreloaded'):
                    desktop_due = min(desktop_due or float('inf'), time.monotonic() + .08)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--battery', action='store_true')
    parser.add_argument('--action', nargs='+')
    args = parser.parse_args()
    try:
        if args.action:action(*args.action)
        elif args.battery:print(json.dumps(battery_status(), ensure_ascii=False))
        elif args.once:print(json.dumps({'desktop': desktop_status(), 'system': SystemSampler().sample(notify=False)}, ensure_ascii=False))
        else:stream()
    except BrokenPipeError:
        pass
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        print('Hyprnerd shell: ' + str(error), file=sys.stderr);sys.exit(1)
