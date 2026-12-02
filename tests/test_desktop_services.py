"""デスクトップ機能・更新処理・個人データ保護。実際のアプリは起動しません。"""

import importlib.util, json, pathlib, subprocess, sys, tempfile, unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "home/.config/hypr/scripts"))
from hyprnerd import (
    settings,
    weather,
    profiles,
    maintenance,
    apps,
    github_ssh,
    hardware,
    power,
    presentation,
    desktop,
)


class SettingsTests(unittest.TestCase):
    def test_workspace_icons_are_scoped_to_output(self):
        """同じ番号のワークスペースでも他画面のアプリアイコンを混ぜない"""
        a = {"id": 0, "name": "DP-1", "activeWorkspace": {"name": "1"}}
        b = {"id": 1, "name": "HDMI-A-1", "activeWorkspace": {"name": "hyprnerd-2-HDMI-A-1"}}
        workspaces = [{"name": "1", "monitor": "DP-1"}, {"name": "hyprnerd-1-HDMI-A-1", "monitor": "HDMI-A-1"}]
        windows = [{"class": "kitty", "monitor": 0, "workspace": {"name": "1"}}, {"class": "firefox", "monitor": 1, "workspace": {"name": "hyprnerd-1-HDMI-A-1"}}]
        left, right = desktop.monitor_groups(workspaces, windows, a), desktop.monitor_groups(workspaces, windows, b)
        self.assertEqual([app["name"] for app in left[0]["apps"]], ["kitty"])
        self.assertEqual([app["name"] for app in right[0]["apps"]], ["firefox"])
        self.assertEqual(right[1], {"id": 2, "apps": []})
        windows[0]["monitor"] = 1
        self.assertEqual(desktop.monitor_groups(workspaces, windows, a)[0]["apps"], [])
        self.assertEqual(len(desktop.monitor_groups(workspaces, windows, b)[0]["apps"]), 2)

    def test_roundtrip_and_reject_invalid_settings(self):
        """設定の保存・再読込と不正な値の拒否"""
        with tempfile.TemporaryDirectory() as t, patch.object(
            settings, "PATH", pathlib.Path(t) / "settings.json"
        ):
            settings.change("bar.height", 44)
            settings.change("outputs.DP-2", {"bar": False, "dock": True})
            self.assertEqual(settings.load()["bar"]["height"], 44)
            self.assertFalse(settings.load()["outputs"]["DP-2"]["bar"])
            for k, v in [
                ("bar.height", 100),
                ("dock.pins", ["../key.desktop"]),
                ("weather.latitude", 91),
                ("outputs.X", {"bar": 1}),
            ]:
                with self.assertRaises(ValueError):
                    settings.change(k, v)
            self.assertEqual(settings.PATH.stat().st_mode & 0o777, 0o600)


class WorksetTests(unittest.TestCase):
    def row(self):
        return {
            "app": "kitty.desktop",
            "class": "kitty",
            "output": "DP-1",
            "identity": ["A", "Panel", "123"],
            "group": 3,
            "floating": True,
            "rect": [0.1, 0.2, 0.6, 0.5],
        }

    def test_output_identity_and_disconnection_fallback(self):
        """ポート変更・モニター取り外し時の作業配置"""
        monitor = {"name": "DP-3", "make": "A", "model": "Panel", "serial": "123"}
        fallback = {"name": "eDP-1", "focused": True}
        self.assertEqual(profiles.output_for(self.row(), [fallback, monitor]), monitor)
        self.assertEqual(profiles.output_for(self.row(), [fallback]), fallback)

    def test_capture_does_not_store_titles_or_process_arguments(self):
        """作業セットにウィンドウ名・URL・実行引数を保存しない"""
        monitor = {
            "id": 0,
            "name": "DP-1",
            "width": 1920,
            "height": 1080,
            "x": 0,
            "y": 0,
            "scale": 1,
        }
        window = {
            "class": "kitty",
            "initialClass": "kitty",
            "title": "private-token-secret",
            "address": "0x11",
            "monitor": 0,
            "workspace": {"name": "3"},
            "at": [100, 100],
            "size": [600, 400],
            "floating": True,
        }
        with tempfile.TemporaryDirectory() as t, patch.object(
            profiles, "DIRECTORY", pathlib.Path(t)
        ), patch.object(
            profiles,
            "query",
            side_effect=lambda n: [monitor] if n == "monitors" else [window],
        ), patch.object(
            apps, "catalog", return_value={}
        ):
            data = profiles.capture("開発")
            self.assertNotIn("private-token", json.dumps(data))
            self.assertEqual(data["windows"][0]["group"], 3)
            profiles.remove(data["id"])
            self.assertFalse(profiles.listing())
            self.assertEqual(len(list((pathlib.Path(t) / "trash").glob("*"))), 1)

    def test_place_rejects_lua_injection(self):
        """ウィンドウ移動でLua文字列注入を拒否"""
        for value in [
            {"address": '0x1");os.exit()', "output": "DP-1", "group": 1},
            {"address": "0x1", "output": 'DP-1"', "group": 1},
            {"address": "0x1", "output": "DP-1", "group": -1},
        ]:
            with self.assertRaises(ValueError):
                profiles.place(value)

    def test_desktop_launch_never_uses_shell(self):
        """アプリ起動の引数をシェルとして実行しない"""
        entry = {
            "id": "test.desktop",
            "exec": 'app --name "$(touch /tmp/bad)" %U',
            "terminal": False,
            "name": "Test",
            "path": "/test",
            "icon": "test",
        }
        with patch.object(
            apps, "catalog", return_value={"test.desktop": entry}
        ), patch.object(subprocess, "Popen") as launch:
            apps.launch("test.desktop")
            self.assertEqual(
                launch.call_args.args[0], ["app", "--name", "$(touch /tmp/bad)"]
            )
            self.assertNotIn("shell", launch.call_args.kwargs)

    def test_desktop_launch_drops_bundle_paths_but_preserves_user_environment(self):
        """アプリ起動時だけ同梱ライブラリ環境を除去し、ROSと通常PATHを保持"""
        bundle = str(apps.HOME / ".local/share/ml4w-tools/quickshell")
        inherited = {
            "SHARUN_DIR": "/opt/quickshell",
            "CROSS_LIBC_DLOPEN_ROOT": bundle,
            "PATH": bundle + "/bin:" + str(apps.HOME / ".local/bin") + ":/usr/bin",
            "XDG_DATA_DIRS": bundle + "/share:/usr/share:/opt/quickshell-other/share",
            "GCONV_PATH": "/opt/quickshell/lib/gconv",
            "GSETTINGS_SCHEMA_DIR": bundle + "/share/glib-2.0/schemas:/usr/share/glib-2.0/schemas",
            "LD_LIBRARY_PATH": "/opt/quickshell/lib:/opt/ros/jazzy/lib",
            "LD_PRELOAD": "/usr/lib/x86_64-linux-gnu/libGLX.so.0",
            "WAYLAND_DISPLAY": "wayland-1",
        }
        entry = {"exec": "dolphin", "terminal": False}
        with patch.dict(apps.os.environ, inherited, clear=True), patch.object(
            apps, "catalog", return_value={"org.kde.dolphin.desktop": entry}
        ), patch.object(subprocess, "Popen") as launch:
            apps.launch("org.kde.dolphin.desktop")
            env = launch.call_args.kwargs["env"]
            self.assertEqual(env["PATH"], str(apps.HOME / ".local/bin") + ":/usr/bin")
            self.assertEqual(env["XDG_DATA_DIRS"], "/usr/share:/opt/quickshell-other/share")
            self.assertEqual(env["GSETTINGS_SCHEMA_DIR"], "/usr/share/glib-2.0/schemas")
            self.assertEqual(env["LD_LIBRARY_PATH"], "/opt/ros/jazzy/lib")
            self.assertEqual(env["LD_PRELOAD"], inherited["LD_PRELOAD"])
            self.assertEqual(env["WAYLAND_DISPLAY"], inherited["WAYLAND_DISPLAY"])
            for name in ("GCONV_PATH", "SHARUN_DIR", "CROSS_LIBC_DLOPEN_ROOT"):
                self.assertNotIn(name, env)
            self.assertEqual(dict(apps.os.environ), inherited)
        clean = {"PATH": "/usr/bin", "GCONV_PATH": "/opt/custom/gconv", "LD_LIBRARY_PATH": "/opt/ros/jazzy/lib"}
        with patch.dict(apps.os.environ, clean, clear=True):
            self.assertEqual(apps.launch_environment(), clean)


class WeatherTests(unittest.TestCase):
    def test_offline_cache_keeps_only_matching_city(self):
        """天気の通信失敗時に同じ地点のキャッシュだけを使う"""
        with tempfile.TemporaryDirectory() as t, patch.object(
            weather, "PATH", pathlib.Path(t) / "weather.json"
        ), patch.object(weather, "request", side_effect=OSError("offline")):
            settings.atomic(
                weather.PATH,
                {"key": [1, 2, "celsius"], "temperature": 10, "updated": 0},
            )
            old = weather.current(
                {"latitude": 1, "longitude": 2, "unit": "celsius", "city": "A"}
            )
            self.assertEqual(old["temperature"], 10)
            self.assertTrue(old["stale"])
            changed = weather.current(
                {"latitude": 3, "longitude": 2, "unit": "celsius", "city": "B"}
            )
            self.assertNotIn("temperature", changed)


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = pathlib.Path(self.temp.name)
        self.home = self.base / "home"
        self.home.mkdir()
        self.repo = self.base / "repo"
        (self.repo / "home/.config/demo").mkdir(parents=True)
        self.rel = ".config/demo/config"
        self.old = {self.rel: self.write(self.home / self.rel, "old")}
        self.write(self.repo / "home" / self.rel, "new")
        self.manifest()
        self.patches = [
            patch.object(maintenance, "stop_shell"),
            patch.object(maintenance, "INSTALLATION", self.base / "installation.json"),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def write(self, p, text):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        return maintenance.signature(p)

    def manifest(self):
        files = {
            "home/" + str(p.relative_to(self.repo / "home")): maintenance.signature(p)
            for p in (self.repo / "home").rglob("*")
            if p.is_file()
        }
        (self.repo / "assets-manifest.json").write_text(json.dumps(files))

    def test_update_and_rollback(self):
        """更新成功後にバックアップから元の内容を復元"""
        backup = maintenance.apply(
            self.repo,
            self.old,
            "a" * 40,
            home=self.home,
            verify=None,
            backups=self.base / "backups",
        )
        self.assertEqual((self.home / self.rel).read_text(), "new")
        maintenance.restore(backup, self.home, verify=None)
        self.assertEqual((self.home / self.rel).read_text(), "old")

    def test_failed_health_check_rolls_back(self):
        """更新後の検証失敗時に自動復元"""

        def fail():
            raise RuntimeError("invalid config")

        with self.assertRaises(RuntimeError):
            maintenance.apply(
                self.repo,
                self.old,
                "a" * 40,
                home=self.home,
                verify=fail,
                backups=self.base / "backups",
            )
        self.assertEqual((self.home / self.rel).read_text(), "old")

    def test_user_edits_are_not_overwritten(self):
        """利用者が編集したファイルとの競合では書込み前に停止"""
        (self.home / self.rel).write_text("custom")
        with self.assertRaises(ValueError):
            maintenance.apply(
                self.repo,
                self.old,
                "a" * 40,
                home=self.home,
                verify=None,
                backups=self.base / "backups",
            )
        self.assertEqual((self.home / self.rel).read_text(), "custom")

    def test_path_escape_rejected(self):
        """更新・復元のパストラバーサルを拒否"""
        for rel in ("../etc/passwd", "/etc/passwd", ".ssh/private"):
            with self.assertRaises(ValueError):
                maintenance.safe(self.home, rel)
        (self.home / ".config").mkdir(exist_ok=True)
        (self.home / ".config/external").symlink_to("/tmp")
        with self.assertRaises(ValueError):
            maintenance.safe(self.home, ".config/external/file")


class SshTests(unittest.TestCase):
    def test_first_login_and_existing_public_key(self):
        """GitHub未認証時にログインし登録済み公開鍵を重複登録しない"""
        with tempfile.TemporaryDirectory() as t:
            public = pathlib.Path(t) / "fixture.pub"
            public.write_text("ssh-ed25519 fixture-key fixture-comment\n")
            calls = []

            def run(args, **kwargs):
                calls.append(args)
                if args[:3] == ["gh", "auth", "status"]:
                    return subprocess.CompletedProcess(args, 1, "", "not logged in")
                return subprocess.CompletedProcess(
                    args, 0, "ssh-ed25519 fixture-key\n", ""
                )

            with patch.object(subprocess, "run", side_effect=run):
                github_ssh.register(public, "test")
            login = next(args for args in calls if args[:3] == ["gh", "auth", "login"])
            self.assertIn("admin:public_key", login)
            self.assertNotIn(
                ["gh", "ssh-key", "add", str(public), "--title", "test"], calls
            )
            self.assertFalse(any("--slurp" in args for args in calls))

    def test_host_key_matches_official_fingerprint(self):
        """GitHubの固定ホスト鍵を公式フィンガープリントと照合"""
        with tempfile.TemporaryDirectory() as t:
            p = pathlib.Path(t) / "known_hosts"
            p.write_text(github_ssh.HOST_KEY)
            result = subprocess.check_output(["ssh-keygen", "-lf", str(p)], text=True)
            self.assertIn(github_ssh.HOST_FINGERPRINT, result)

    def test_encrypted_key_config_is_idempotent(self):
        """暗号化鍵を保ちSSH設定を重複なく追加"""
        with tempfile.TemporaryDirectory() as t:
            home = pathlib.Path(t)
            folder = home / ".ssh"
            folder.mkdir()
            key = folder / github_ssh.KEY_NAME
            subprocess.run(
                [
                    "ssh-keygen",
                    "-q",
                    "-t",
                    "ed25519",
                    "-N",
                    "test-only-fixture",
                    "-f",
                    str(key),
                ],
                check=True,
            )
            (folder / "config").write_text("Host example\n  HostName example.org\n")
            github_ssh.prepare(home)
            github_ssh.prepare(home)
            self.assertEqual((folder / "config").read_text().count("Include "), 1)
            self.assertIn("Host example", (folder / "config").read_text())
            self.assertTrue(github_ssh.encrypted(key))


class PowerAndPresentationTests(unittest.TestCase):
    def test_automatic_power_respects_source_and_user_choice(self):
        """AC・バッテリーで電源設定を切替え無効時は変更しない"""
        config = {"automatic": True, "ac": "balanced", "battery": "power-saver"}
        with patch.object(power, "command", return_value="balanced") as command:
            power.automatic(config, {"present": True, "discharging": True})
            command.assert_any_call(["powerprofilesctl", "set", "power-saver"])
            command.reset_mock()
            power.automatic(config, {"present": True, "discharging": False})
            self.assertEqual(command.call_count, 1)
            command.reset_mock()
            power.automatic({**config, "automatic": False}, {"present": True})
            command.assert_not_called()

    def test_presentation_preserves_existing_privacy_and_dnd(self):
        """発表モード終了時に既存の黒壁紙・通知停止を解除しない"""
        with tempfile.TemporaryDirectory() as t, patch.object(
            presentation, "STATE", pathlib.Path(t)
        ), patch.object(
            presentation, "PATH", pathlib.Path(t) / "presentation.json"
        ), patch.object(
            presentation, "command", return_value="true"
        ), patch.object(
            subprocess, "run"
        ) as run:
            (pathlib.Path(t) / "wallpaper-privacy.json").write_text("{}")
            self.assertTrue(presentation.toggle())
            self.assertFalse(presentation.toggle())
            run.assert_not_called()
