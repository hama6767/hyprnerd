#!/usr/bin/env python3
"""Install the desktop from a base Arch system, then the backed-up user profile.

Ubuntu: use install.py with an existing Hyprland 0.57/Quickshell installation.
Run as the intended desktop user, not root. No logout or reboot is performed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent
PACKAGES = '''hyprland quickshell sddm xorg-xwayland xdg-desktop-portal-hyprland
xdg-desktop-portal-gtk kitty rofi swaync awww hyprlock hypridle
hyprsunset hyprpolkitagent wl-clipboard cliphist grim slurp swappy jq socat inotify-tools
network-manager-applet networkmanager blueman pavucontrol wireplumber pipewire
pipewire-pulse brightnessctl playerctl upower power-profiles-daemon xdg-utils polkit
qt6-svg kvantum qt5ct qt6ct xdg-user-dirs fontconfig noto-fonts noto-fonts-cjk
ttf-jetbrains-mono-nerd xsettingsd imagemagick parallel ffmpeg curl git python
base-devel unzip fzf openssl fcitx5 fcitx5-mozc fcitx5-gtk fcitx5-qt rust meson ninja
gtk3 gtk-layer-shell scdoc python-gobject python-pillow python-requests libnotify
btop thunar dolphin tumbler gvfs zsh gsettings-desktop-schemas dconf nwg-displays nwg-look
qt5-graphicaleffects qt5-quickcontrols2 github-cli openssh cmake clang cli11 cpptrace qt6-shadertools spirv-tools vulkan-headers'''.split()


def run(command, **kwargs):
    print('+', ' '.join(map(str, command)), flush=True)
    subprocess.run(list(map(str, command)), check=True, **kwargs)


def family():
    values = dict(line.split('=', 1) for line in Path('/etc/os-release').read_text().splitlines() if '=' in line)
    return values.get('ID', '').strip('"')


def install_source(name, spec):
    target = Path.home() / '.local/opt/hyprnerd-desktop' / (name + '-' + spec['version'])
    marker = target / '.verified-sha256'
    verified = marker.is_file() and marker.read_text() == spec['sha256'] and (target / 'bin' / name).is_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    if not verified:
        with tempfile.TemporaryDirectory(prefix=name + '-', dir=target.parent) as temporary:
            work = Path(temporary)
            archive = work / 'source.tar.gz'
            request = urllib.request.Request(spec['url'], headers={'User-Agent': 'hyprnerd-desktop'})
            with urllib.request.urlopen(request, timeout=60) as response, archive.open('wb') as output:
                shutil.copyfileobj(response, output)
            if hashlib.sha256(archive.read_bytes()).hexdigest() != spec['sha256']:
                raise RuntimeError('Source checksum mismatch: ' + name)
            with tarfile.open(archive) as source:
                source.extractall(work, filter='data')
            directory = work / spec['directory']
            if name == 'wallust':
                run(['cargo', 'build', '--release', '--locked', '-j', str(min(4, os.cpu_count() or 2))], cwd=directory)
                (target / 'bin').mkdir(parents=True, exist_ok=True)
                shutil.copy2(directory / 'target/release/wallust', target / 'bin/wallust')
            elif name == 'wlogout':
                run(['meson', 'setup', 'build', '--prefix', target, '--sysconfdir', target / 'etc',
                     '--buildtype=release', '-Dwerror=false', '-Dman-pages=disabled'], cwd=directory)
                run(['meson', 'compile', '-C', 'build', '-j', str(min(4, os.cpu_count() or 2))], cwd=directory)
                run(['meson', 'install', '-C', 'build'], cwd=directory)
            marker.write_text(spec['sha256'])
    binary = Path.home() / '.local/bin' / name
    binary.parent.mkdir(parents=True, exist_ok=True)
    if binary.exists() or binary.is_symlink():
        # Preserve a pre-existing user binary once; subsequent runs are idempotent.
        if binary.is_symlink() and binary.resolve() == target / 'bin' / name:
            return
        backup = binary.with_name(name + '.before-hyprnerd')
        if backup.exists() or backup.is_symlink():
            raise RuntimeError('Existing binary and backup both present; review: ' + str(binary))
        binary.rename(backup)
    binary.symlink_to(target / 'bin' / name)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Print the plan without changing files')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--print-packages', action='store_true', help='Arch package list, for image builds/CI')
    parser.add_argument('--skip-packages', action='store_true', help='Packages already installed by an image builder')
    parser.add_argument('--build-only', action='store_true', help='Prepare verified desktop binaries without applying the profile')
    parser.add_argument('--desktop-only', action='store_true', help='Keep existing foundation tools; apply only the desktop')
    parser.add_argument('--enable-login', action='store_true', help='Enable SDDM for the next boot; never switch a running display manager')
    parser.add_argument('--profile', choices=['generic', 'arch-laptop'], default='generic')
    args = parser.parse_args(argv)
    if args.print_packages:
        print('\n'.join(PACKAGES)); return
    if args.apply == args.check:
        parser.error('Choose exactly one of --check or --apply')
    print('Target: Arch Linux x86_64; Hyprland 0.57.x / Quickshell 0.3.2')
    print('Packages:', ' '.join(PACKAGES))
    print('Build verified sources as user: Wallust 3.5.2, wlogout 1.2.2')
    print('Install: foundation tools, LazyVim, Japanese input, desktop profile; black SDDM background')
    print('The package step performs a complete pacman -Syu; existing user files are backed up.')
    if args.check:
        if family() != 'arch':
            print('This host is not Arch. A clean Ubuntu 24.04/26.04 install is not supported by this script; use install.py after providing Hyprland 0.57 and Quickshell.')
        return
    if family() != 'arch' or os.uname().machine != 'x86_64':
        parser.error('Clean installation currently supports Arch x86_64 only.')
    if os.geteuid() == 0:
        parser.error('Run as your desktop user. The script uses sudo only for system packages/configuration.')
    # Refuse a requested display-manager change before making any changes.
    manager = Path('/etc/systemd/system/display-manager.service')
    if args.enable_login and manager.exists() and manager.resolve().name != 'sddm.service':
        parser.error('Another display manager is enabled. Omit --enable-login to preserve it.')
    if not args.skip_packages:
        run(['sudo', 'pacman', '-Syu', '--needed', '--noconfirm', *PACKAGES])
    version = subprocess.check_output(['Hyprland', '--version'], text=True)
    if not re.search(r'\b0\.57\.', version):
        raise RuntimeError('This profile requires Hyprland 0.57.x. The user profile has not been applied.')
    os.environ['PATH'] = str(Path.home() / '.local/bin') + ':' + os.environ.get('PATH', '')
    sources = json.loads((ROOT / 'dependencies.lock.json').read_text())['desktop_sources']
    for name, spec in sources.items():
        install_source(name, spec)
    run(['python3', ROOT / 'scripts/install-quickshell.py', '--ensure'])
    if args.build_only:
        return
    if not args.desktop_only:
        run(['python3', ROOT / 'bootstrap.py', '--apply', '--skip-packages', '--no-session'])
    run(['python3', ROOT / 'install.py', '--apply', '--profile', args.profile, '--no-reload'])
    run(['sudo', 'python3', ROOT / 'scripts/configure-login.py', '--apply'])
    run(['sudo', 'python3', ROOT / 'scripts/configure-power.py', '--apply'])
    if args.enable_login:
        run(['sudo', 'systemctl', 'enable', 'sddm.service'])
    print('Desktop installed. Select Hyprland at your next login. No reboot or logout was performed.')


if __name__ == '__main__':
    main()
