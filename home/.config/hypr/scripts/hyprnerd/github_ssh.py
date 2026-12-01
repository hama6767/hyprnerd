"""Per-device encrypted Ed25519 keys; only the public key is sent to GitHub."""

import argparse, base64, json, os, pathlib, re, socket, struct, subprocess, sys, tempfile
from .common import HOME, RUNTIME, STATE
from .settings import atomic

KEY_NAME = "id_ed25519_hyprnerd"
# GitHub's published Ed25519 host key, verified against the official fingerprint.
HOST_KEY = "github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl\n"
HOST_FINGERPRINT = "SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU"


def write(path, text, mode=0o600):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if path.is_symlink():
        raise ValueError("SSH設定のシンボリックリンクは変更しません: " + str(path))
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        f.write(text)
        temporary = pathlib.Path(f.name)
    temporary.chmod(mode)
    temporary.replace(path)


def encrypted(path):
    text = path.read_text()
    body = "".join(text.splitlines()[1:-1])
    data = base64.b64decode(body)
    prefix = b"openssh-key-v1\0"
    if not data.startswith(prefix):
        raise ValueError("OpenSSH形式の鍵が必要です")
    length = struct.unpack(">I", data[len(prefix) : len(prefix) + 4])[0]
    return data[len(prefix) + 4 : len(prefix) + 4 + length] != b"none"


def prepare(home=HOME):
    folder = home / ".ssh"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = folder / KEY_NAME
    public = key.with_suffix(".pub")
    if key.is_symlink() or public.is_symlink():
        raise ValueError("鍵ファイルがシンボリックリンクです")
    if not key.exists():
        if public.exists():
            raise ValueError("公開鍵が既にあります。既存の鍵を確認してください")
        if not sys.stdin.isatty():
            raise ValueError(
                "ターミナルで hyprnerd ssh を実行し、鍵のパスフレーズを設定してください"
            )
        print(
            "この端末専用の鍵を作ります。空欄ではないパスフレーズを入力してください。",
            flush=True,
        )
        subprocess.run(
            [
                "ssh-keygen",
                "-t",
                "ed25519",
                "-a",
                "100",
                "-f",
                str(key),
                "-C",
                "hyprnerd@" + socket.gethostname(),
            ],
            check=True,
        )
    if not encrypted(key):
        raise ValueError(
            "鍵が暗号化されていません。ssh-keygen -p -a 100 -f "
            + str(key)
            + " でパスフレーズを設定してください"
        )
    if not public.is_file():
        raise ValueError("公開鍵ファイルがありません: " + str(public))
    key.chmod(0o600)
    public.chmod(0o644)
    known = folder / "known_hosts.hyprnerd"
    write(known, HOST_KEY)
    actual = subprocess.check_output(
        ["ssh-keygen", "-lf", str(known)], text=True
    ).split()[1]
    if actual != HOST_FINGERPRINT:
        raise ValueError("GitHubホスト鍵の照合に失敗しました")
    fragment = folder / "config.d/hyprnerd-github.conf"
    content = (
        "Host github.com\n    HostName github.com\n    User git\n    IdentityFile ~/.ssh/"
        + KEY_NAME
        + "\n    IdentitiesOnly yes\n    AddKeysToAgent yes\n    UserKnownHostsFile ~/.ssh/known_hosts.hyprnerd\n    StrictHostKeyChecking yes\n"
    )
    write(fragment, content)
    config = folder / "config"
    old = config.read_text() if config.exists() else ""
    include = "Include ~/.ssh/config.d/hyprnerd-github.conf"
    if include not in old.splitlines():
        if config.exists():
            backup = config.with_name("config.before-hyprnerd")
            if not backup.exists():
                write(backup, old)
        write(config, include + "\n\n" + old)
    return public


def register(public, title):
    parts = public.read_text().strip().split()
    if len(parts) < 2 or parts[0] != "ssh-ed25519":
        raise ValueError("Ed25519公開鍵が必要です")
    key = " ".join(parts[:2])
    subprocess.run(["ssh-keygen", "-lf", str(public)], check=True)
    status = subprocess.run(
        ["gh", "auth", "status", "--hostname", "github.com"],
        capture_output=True,
        text=True,
    )
    if status.returncode:
        # HTTPS login avoids the CLI's separate, potentially unencrypted SSH key wizard.
        subprocess.run(
            [
                "gh",
                "auth",
                "login",
                "--hostname",
                "github.com",
                "--git-protocol",
                "https",
                "--web",
                "--scopes",
                "admin:public_key",
            ],
            check=True,
        )
    result = subprocess.run(
        ["gh", "api", "user/keys", "--paginate", "--jq", ".[].key"],
        capture_output=True,
        text=True,
    )
    if result.returncode and (
        "admin:public_key" in result.stderr or "read:public_key" in result.stderr
    ):
        print("GitHub CLIに公開鍵登録の権限を追加します。", flush=True)
        subprocess.run(
            ["gh", "auth", "refresh", "-h", "github.com", "-s", "admin:public_key"],
            check=True,
        )
        result = subprocess.run(
            ["gh", "api", "user/keys", "--paginate", "--jq", ".[].key"],
            capture_output=True,
            text=True,
            check=True,
        )
    if result.returncode:
        raise RuntimeError("GitHub API: " + result.stderr.strip())
    if not any(line.split()[:2] == parts[:2] for line in result.stdout.splitlines()):
        subprocess.run(
            ["gh", "ssh-key", "add", str(public), "--title", title], check=True
        )
    subprocess.run(
        ["gh", "config", "set", "git_protocol", "ssh", "--host", "github.com"],
        check=True,
    )
    print("公開鍵の登録を確認しました。秘密鍵はこの端末から出していません。")


def activate():
    service = HOME / ".config/systemd/user/hyprnerd-ssh-agent.service"
    unit = "[Unit]\nDescription=Hyprnerd SSH agent\n[Service]\nType=simple\nExecStart=/usr/bin/ssh-agent -D -a %t/hyprnerd-ssh-agent.sock -t 8h\nRestart=on-failure\n[Install]\nWantedBy=default.target\n"
    write(service, unit, 0o644)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(
        ["systemctl", "--user", "enable", "--now", "hyprnerd-ssh-agent.service"],
        check=True,
    )
    import time

    sock = RUNTIME / "hyprnerd-ssh-agent.sock"
    for _ in range(30):
        if sock.exists():
            break
        time.sleep(0.1)
    fragment = HOME / ".ssh/config.d/hyprnerd-github.conf"
    text = fragment.read_text()
    if "    IdentityAgent " not in text:
        write(fragment, text + "    IdentityAgent " + str(sock) + "\n")
    env = {**os.environ, "SSH_AUTH_SOCK": str(sock)}
    subprocess.run(
        ["ssh-add", "-t", "8h", str(HOME / ".ssh" / KEY_NAME)], env=env, check=True
    )
    result = subprocess.run(
        [
            "ssh",
            "-T",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=10",
            "git@github.com",
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    success = "successfully authenticated" in result.stderr
    atomic(
        STATE / "github-ssh.json", {"authenticated": success, "checked": time.time()}
    )
    print(result.stderr.strip())
    if not success:
        raise RuntimeError("GitHub SSH接続を確認できませんでした")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prepare-only", action="store_true")
    p.add_argument("--activate", action="store_true")
    p.add_argument("--register-public", type=pathlib.Path)
    p.add_argument("--title", default="hyprnerd / " + socket.gethostname())
    a = p.parse_args(argv)
    if a.activate:
        activate()
        return
    if a.register_public:
        register(a.register_public, a.title)
        return
    public = prepare()
    if a.prepare_only:
        print("公開鍵の準備完了:", public)
        return
    register(public, a.title)
    activate()


if __name__ == "__main__":
    main()
