"""Clean checkout entry and subprocess routing without site-packages/Pakshi install."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CheckoutTests(unittest.TestCase):
    def test_clean_copy_without_site_packages_from_another_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / 'checkout'
            root.mkdir()
            for name in ('pakshi.py', 'pyproject.toml'):
                shutil.copyfile(ROOT / name, root / name)
            shutil.copytree(ROOT / 'src', root / 'src', ignore=shutil.ignore_patterns('__pycache__', '*.egg-info'))
            def run(*args):
                result = subprocess.run([sys.executable, '-S', str(root/'pakshi.py'), *args],
                                        cwd=folder, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout
            self.assertIn('workflow', run('--help'))
            self.assertEqual(run('--version').strip(), '1.0.0')
            note = Path(folder) / 'note.md'; note.write_text('Exact source.\n')
            target = Path(folder) / 'run'
            run('prepare', str(note), str(target))
            self.assertEqual((target/'source.md').read_text(), note.read_text())
            self.assertIn('usage:', run('--module', 'pakshi.resources', '--help'))

    def test_internal_command_works_in_sanitized_cwd_without_site_packages(self):
        from pakshi.checkout import module_command
        with tempfile.TemporaryDirectory() as folder:
            command = module_command(sys.executable, 'pakshi.resources', '--help')
            command.insert(1, '-S')
            result = subprocess.run(command, cwd=folder, env={'PATH': '/usr/bin:/bin'},
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('usage:', result.stdout)

    def test_dependency_lists_match_existing_extras(self):
        config = tomllib.loads((ROOT/'pyproject.toml').read_text())['project']
        for filename, extras in [('requirements.txt', ['workflow', 'render']),
                                  ('requirements-speech.txt', ['speech'])]:
            dependencies = {line.strip() for line in (ROOT/filename).read_text().splitlines()
                            if line.strip() and not line.startswith('#')}
            self.assertEqual(dependencies, {d for e in extras for d in config['optional-dependencies'][e]})
