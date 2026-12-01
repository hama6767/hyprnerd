#!/usr/bin/env python3
"""Give SDDM a black background, preserving its theme, authentication and session.

No display manager is restarted. Run --check first, then sudo ... --apply.
"""
import argparse
import configparser
import datetime
import io
import os
from pathlib import Path
import re
import shutil
import struct
import tempfile
import zlib


def config(paths):
    result = configparser.ConfigParser(interpolation=None, strict=False)
    result.optionxform = str
    result.read([str(p) for p in paths if p.is_file()])
    return result


def encoded(conf):
    output = io.StringIO()
    conf.write(output)
    return output.getvalue().encode()


def black_png():
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', 1, 1, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b'\x00\x00\x00\x00')) + chunk(b'IEND', b''))


def plan(root=Path('/')):
    # SDDM reads every file in these directories, including theme.conf.user.
    settings = config([*sorted((root / 'usr/lib/sddm/sddm.conf.d').glob('*')),
                       *sorted((root / 'etc/sddm.conf.d').glob('*')), root / 'etc/sddm.conf'])
    theme = settings.get('Theme', 'Current', fallback='').strip('"\'')
    themes = root / 'usr/share/sddm/themes'
    if not theme:
        theme = next((name for name in ('breeze', 'kubuntu', 'maldives', 'elarun', 'maya')
                      if (themes / name / 'Main.qml').is_file()), '')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', theme) or theme in ('.', '..'):
        raise RuntimeError('No supported installed SDDM theme found; install SDDM first.')
    directory = themes / theme
    if not (directory / 'Main.qml').is_file():
        raise RuntimeError('SDDM theme is missing: ' + theme)
    target = directory / 'theme.conf.user'
    conf = config([target])
    if not conf.has_section('General'):
        conf.add_section('General')
    image = '/usr/share/backgrounds/hyprnerd/black.png'
    for key, value in {'background': image, 'Background': image, 'type': 'color',
                       'color': '#000000', 'BackgroundColor': '#000000'}.items():
        conf.set('General', key, value)
    if theme.startswith('simple-sddm'):
        for key in ('FullBlur', 'PartialBlur'):
            conf.set('General', key, 'false')
    override = config([])
    override['Theme'] = {'Current': theme, 'background': image}
    return theme, {root / image.lstrip('/'): black_png(), target: encoded(conf),
                   root / 'etc/sddm.conf.d/90-hyprnerd-background.conf': encoded(override)}


def apply(root, files):
    changed = {path: data for path, data in files.items() if not path.is_file() or path.read_bytes() != data}
    if not changed:
        print('Already configured; no files changed.')
        return
    backup = root / 'var/lib/hyprnerd/login-backups' / datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    backup.mkdir(parents=True, mode=0o700)
    for path, data in changed.items():
        if not path.resolve().is_relative_to(root.resolve()):
            raise RuntimeError('Refusing target outside installation root: ' + str(path))
        if path.exists():
            saved = backup / path.relative_to(root)
            saved.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, saved)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temporary = Path(handle.name)
            handle.write(data)
        temporary.chmod(0o644)
        temporary.replace(path)
    print('Backup:', backup)
    print('Black login background installed. It takes effect at the next login; the current session is untouched.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--root', type=Path, default=Path('/'), help='Alternative system root (for image builds/tests)')
    args = parser.parse_args()
    if args.check == args.apply:
        parser.error('Choose exactly one of --check or --apply')
    root = args.root.resolve()
    theme, files = plan(root)
    print('SDDM theme:', theme)
    for path in files:
        print('Configure:', path)
    if args.apply:
        if root == Path('/') and os.geteuid() != 0:
            parser.error('System files require sudo. No files have been changed.')
        apply(root, files)


if __name__ == '__main__':
    main()
