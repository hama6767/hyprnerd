"""User-level source installs must retain existing binaries and reject tampering."""
import hashlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('desktop_setup', Path(__file__).resolve().parents[1] / 'setup-desktop.py')
setup = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(setup)


class SourceInstallTests(unittest.TestCase):
    def test_verified_build_repairs_link_and_preserves_existing_binary(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(setup.urllib.request, 'urlopen') as download:
            home = Path(temporary)
            target = home / '.local/opt/hyprnerd-desktop/wallust-test'
            (target / 'bin').mkdir(parents=True)
            (target / 'bin/wallust').write_text('built binary')
            (target / '.verified-sha256').write_text('verified')
            binary = home / '.local/bin/wallust'
            binary.parent.mkdir(parents=True)
            binary.write_text('existing binary')
            with patch.object(setup.Path, 'home', return_value=home):
                setup.install_source('wallust', {'version': 'test', 'sha256': 'verified'})
                self.assertEqual(binary.resolve(), target / 'bin/wallust')
                self.assertEqual(binary.with_name('wallust.before-hyprnerd').read_text(), 'existing binary')
                setup.install_source('wallust', {'version': 'test', 'sha256': 'verified'})
                self.assertEqual(binary.resolve(), target / 'bin/wallust')
            download.assert_not_called()

    def test_tampered_source_never_runs_build(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(setup.Path, 'home', return_value=Path(temporary)), patch.object(setup, 'run') as build:
            spec = {'version': 'test', 'url': 'https://example.test/source.tar.gz', 'sha256': hashlib.sha256(b'expected').hexdigest()}
            with patch.object(setup.urllib.request, 'urlopen', return_value=io.BytesIO(b'tampered')):
                with self.assertRaisesRegex(RuntimeError, 'checksum mismatch'):
                    setup.install_source('wallust', spec)
            build.assert_not_called()
