#!/usr/bin/env python3
"""Install a root-owned, fixed-function battery charge-limit helper and boot service."""
import argparse, pathlib, shutil, subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
HELPER = """#!/usr/bin/python3
import json,os,pathlib,re,sys,tempfile
ROOT=pathlib.Path('/sys/class/power_supply')
CONFIG=pathlib.Path('/etc/hyprnerd/charge-limits.json')
def apply(name,limit):
    if not re.fullmatch(r'[A-Za-z0-9_-]+',name) or type(limit)!=int or not 60<=limit<=100:raise ValueError('Invalid battery or limit')
    battery=ROOT/name
    if not battery.exists():return False
    if (battery/'type').read_text().strip()!='Battery':raise ValueError('Not a battery')
    target=battery/'charge_control_end_threshold'
    if not target.is_file():raise ValueError('Charge limit unsupported')
    target.write_text(str(limit));return True
if os.geteuid()!=0:raise SystemExit('Administrator authentication required')
if len(sys.argv)==2 and sys.argv[1]=='--restore':
    if CONFIG.is_file():
        for name,limit in json.loads(CONFIG.read_text()).items():
            try:apply(name,limit)
            except (OSError,ValueError) as error:print(str(error),file=sys.stderr)
elif len(sys.argv)==3:
    name,limit=sys.argv[1],int(sys.argv[2])
    if not apply(name,limit):raise SystemExit('Battery is disconnected')
    data=json.loads(CONFIG.read_text()) if CONFIG.exists() else {};data[name]=limit
    CONFIG.parent.mkdir(parents=True,exist_ok=True,mode=0o755)
    with tempfile.NamedTemporaryFile('w',dir=CONFIG.parent,delete=False) as out:json.dump(data,out);temporary=out.name
    os.chmod(temporary,0o644);os.replace(temporary,CONFIG)
else:raise SystemExit('Usage: hyprnerd-charge BATTERY LIMIT | --restore')
"""
POLICY = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE policyconfig PUBLIC "-//freedesktop//DTD PolicyKit Policy Configuration 1.0//EN" "http://www.freedesktop.org/standards/PolicyKit/1/policyconfig.dtd">
<policyconfig><action id="org.hyprnerd.charge"><description>Set battery charge limit</description><description xml:lang="ja">バッテリーの充電上限を変更</description><message>Authenticate to set the battery charge limit</message><defaults><allow_any>no</allow_any><allow_inactive>no</allow_inactive><allow_active>auth_admin_keep</allow_active></defaults><annotate key="org.freedesktop.policykit.exec.path">/usr/libexec/hyprnerd-charge</annotate></action></policyconfig>
"""
SERVICE = """[Unit]
Description=Restore Hyprnerd battery charge limits
After=multi-user.target
ConditionPathExists=/etc/hyprnerd/charge-limits.json
[Service]
Type=oneshot
ExecStart=/usr/libexec/hyprnerd-charge --restore
[Install]
WantedBy=graphical.target
"""


def files():
    return {
        "usr/libexec/hyprnerd-charge": (HELPER, 0o755),
        "usr/share/polkit-1/actions/org.hyprnerd.charge.policy": (POLICY, 0o644),
        "etc/systemd/system/hyprnerd-charge.service": (SERVICE, 0o644),
    }


def install(root):
    for relative, (text, mode) in files().items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(mode)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--apply", action="store_true")
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    if not a.apply:
        for path in files():
            print("/" + path)
        return
    import os

    if os.geteuid() != 0:
        raise SystemExit("Run sudo python3 scripts/configure-power.py --apply")
    install(pathlib.Path("/"))
    if pathlib.Path("/run/systemd/system").exists():
        subprocess.run(["systemctl", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "enable", "hyprnerd-charge.service"], check=True)
    else:
        subprocess.run(
            ["systemctl", "--root=/", "enable", "hyprnerd-charge.service"], check=True
        )
    print("充電上限ヘルパーを導入しました。上限値は変更していません。")


if __name__ == "__main__":
    main()
