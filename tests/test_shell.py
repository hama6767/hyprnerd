"""Battery hardware variants and reversible SDDM changes, without a desktop."""
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'home/.config/hypr/scripts'))
import ShellState as state
spec = importlib.util.spec_from_file_location('login_setup', ROOT / 'scripts/configure-login.py')
login = importlib.util.module_from_spec(spec)
spec.loader.exec_module(login)


class BatteryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def battery(self, name='CMB1', **values):
        folder = self.root / name
        folder.mkdir()
        for key, value in {'type': 'Battery', 'status': 'Discharging', **values}.items():
            (folder / key).write_text(str(value))

    def test_cmb1_is_detected_without_bat0(self):
        self.battery(capacity=66, status='Charging')
        result = state.battery_status(self.root)
        self.assertEqual(result['percent'], 66)
        self.assertTrue(result['charging'])
        self.assertEqual(result['devices'][0]['name'], 'CMB1')

    def test_absent_and_peripheral_batteries_are_not_laptop_battery(self):
        self.battery('mouse', scope='Device', capacity=10)
        self.battery('BAT0', present=0)
        self.assertFalse(state.battery_status(self.root)['present'])

    def test_mixed_charge_energy_units_are_weighted(self):
        self.battery('BAT0', energy_now=10_000_000, energy_full=20_000_000, power_now=5_000_000)
        self.battery('CMB1', charge_now=3_000_000, charge_full=4_000_000, voltage_now=10_000_000, current_now=500_000)
        result = state.battery_status(self.root)
        self.assertEqual(result['percent'], 67)
        self.assertEqual(result['minutes'], 240)

    def test_unknown_capacity_and_zero_full_do_not_crash(self):
        self.battery(energy_full=0, energy_now=0)
        result = state.battery_status(self.root)
        self.assertIsNone(result['percent'])
        self.assertFalse(result['critical'])

    def test_critical_only_when_discharging(self):
        self.battery(capacity=8)
        self.assertTrue(state.battery_status(self.root)['critical'])
        (self.root / 'CMB1/status').write_text('Charging')
        self.assertFalse(state.battery_status(self.root)['critical'])


class LoginTests(unittest.TestCase):
    def test_background_preserves_session_and_other_theme_options(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            theme = root / 'usr/share/sddm/themes/kubuntu'
            theme.mkdir(parents=True)
            (theme / 'Main.qml').touch()
            original = theme / 'theme.conf.user'
            original.write_text('[General]\nfontSize=13\nbackground=old.png\n')
            settings = root / 'etc/sddm.conf'
            settings.parent.mkdir()
            before = '[Theme]\nCurrent=kubuntu\n[Autologin]\nSession=plasma\nUser=tester\n'
            settings.write_text(before)
            name, files = login.plan(root)
            self.assertEqual(name, 'kubuntu')
            self.assertEqual(settings.read_text(), before)
            login.apply(root, files)
            self.assertEqual(settings.read_text(), before)
            conf = login.config([original])
            self.assertEqual(conf['General']['fontSize'], '13')
            self.assertEqual(conf['General']['color'], '#000000')
            first = original.stat().st_mtime_ns
            login.apply(root, login.plan(root)[1])
            self.assertEqual(original.stat().st_mtime_ns, first)
            backups = list((root / 'var/lib/hyprnerd/login-backups').iterdir())
            self.assertEqual(len(backups), 1)
            self.assertIn('old.png', (backups[0] / original.relative_to(root)).read_text())

    def test_rejects_theme_path_traversal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / 'etc').mkdir()
            (root / 'etc/sddm.conf').write_text('[Theme]\nCurrent=../../outside\n')
            with self.assertRaises(RuntimeError):
                login.plan(root)

    def test_sddm_user_suffix_overrides_earlier_conf(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            directory = root / 'etc/sddm.conf.d'
            directory.mkdir(parents=True)
            (directory / '90-hyprnerd-background.conf').write_text('[Theme]\nCurrent=maldives\n')
            (directory / 'theme.conf.user').write_text('[Theme]\nCurrent=simple-sddm-2\n')
            theme = root / 'usr/share/sddm/themes/simple-sddm-2'
            theme.mkdir(parents=True)
            (theme / 'Main.qml').touch()
            self.assertEqual(login.plan(root)[0], 'simple-sddm-2')
