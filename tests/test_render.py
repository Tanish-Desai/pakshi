"""Runner checks without executing unreviewed code or requiring Manim in tests."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pakshi.render import render_run
from pakshi.source import prepare_source
from test_workflow import sample_plan


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        source = root / 'note.md'
        source.write_bytes(b'Circle\nMoves right\n')
        self.run = root / 'run'
        metadata = prepare_source(source, self.run)
        (self.run / 'plan.json').write_text(json.dumps(sample_plan(metadata)))
        (self.run / 'scenes.py').write_text('class MainScene:\n    pass\n')

    @patch('pakshi.render.subprocess.run')
    def test_review_required(self, execute):
        with self.assertRaisesRegex(ValueError, 'inspect scenes.py'):
            render_run(self.run)
        execute.assert_not_called()

    @patch('pakshi.render.subprocess.run')
    def test_invalid_inputs_do_not_execute(self, execute):
        for code in ('class OtherScene: pass', 'class MainScene(: pass'):
            (self.run / 'scenes.py').write_text(code)
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, 'scenes.py'):
                render_run(self.run, code_reviewed=True)
        (self.run / 'source.md').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'does not match'):
            render_run(self.run, code_reviewed=True)
        execute.assert_not_called()

    @patch('pakshi.render.subprocess.run')
    def test_failed_render_retains_log(self, execute):
        def fail(*args, **kwargs):
            kwargs['stdout'].write('Example Manim traceback\n')
            return subprocess.CompletedProcess(args[0], 2)
        execute.side_effect = fail
        with self.assertRaisesRegex(ValueError, 'code 2; see .*render-001.log'):
            render_run(self.run, code_reviewed=True)
        self.assertIn('Example Manim traceback', (self.run / 'render.log').read_text())
        self.assertEqual((self.run / 'render.log').read_bytes(), (self.run / 'render-001.log').read_bytes())

    @patch('pakshi.render.subprocess.run', side_effect=subprocess.TimeoutExpired('manim', 1))
    def test_timeout(self, execute):
        with self.assertRaisesRegex(ValueError, 'exceeded 1 seconds; see'):
            render_run(self.run, code_reviewed=True, timeout=1)
        self.assertTrue((self.run / 'render-001.log').exists())

    @patch('pakshi.render.subprocess.run', return_value=subprocess.CompletedProcess([], 0))
    def test_no_video_is_not_success(self, execute):
        with self.assertRaisesRegex(ValueError, 'PNG sequence'):
            render_run(self.run, code_reviewed=True)

    @patch.dict(os.environ, {'AWS_SECRET_ACCESS_KEY': 'test-secret', 'PYTHONPATH': '/fake'})
    @patch('pakshi.render.subprocess.run')
    def test_attempts_retained_and_environment_clean(self, execute):
        def succeed(command, **kwargs):
            self.assertNotIn('AWS_SECRET_ACCESS_KEY', kwargs['env'])
            self.assertNotIn('PYTHONPATH', kwargs['env'])
            self.assertNotEqual(kwargs['cwd'], str(self.run))
            fake_render_output(command)
            return subprocess.CompletedProcess(command, 0)
        execute.side_effect = succeed
        first = render_run(self.run, code_reviewed=True)
        first_log = (self.run / 'render-001.log').read_bytes()
        second = render_run(self.run, code_reviewed=True)
        self.assertNotEqual(first, second)
        self.assertTrue(first.exists())
        self.assertTrue(second.exists())
        self.assertEqual((self.run / 'render-001.log').read_bytes(), first_log)

    @patch('pakshi.render.subprocess.run')
    def test_frame_numbers_cross_four_digit_boundary(self, execute):
        def succeed(command, **kwargs):
            fake_render_output(command)
            if '--media_dir' in command:
                media = Path(command[command.index('--media_dir') + 1])
                frames = media / 'images/scenes/MainScene'
                for frame in frames.glob('*.png'):
                    frame.unlink()
                for number in (9998, 9999, 10000, 10001):
                    (frames / f'{number:04d}.png').write_bytes(b'synthetic PNG')
            return subprocess.CompletedProcess(command, 0)
        execute.side_effect = succeed
        self.assertTrue(render_run(self.run, code_reviewed=True).exists())
        self.assertIn('PNG frames: 4', (self.run / 'render.log').read_text())
        export = execute.call_args.args[0]
        self.assertEqual(export[export.index('-start_number') + 1], '9998')


def fake_render_output(command):
    if '--media_dir' in command:
        media = Path(command[command.index('--media_dir') + 1])
        frames = media / 'images/scenes/MainScene'
        frames.mkdir(parents=True)
        (frames / '0000.png').write_bytes(b'synthetic PNG')
        (frames / '0001.png').write_bytes(b'synthetic PNG')
    elif command[-1].endswith('.mp4'):
        Path(command[-1]).write_bytes(b'synthetic video')
