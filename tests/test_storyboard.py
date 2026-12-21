"""Source bounds, format selection, and render gates for Markdown planning."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from pakshi.source import prepare_source
from pakshi.storyboard import check_storyboard, check_run_plan
from pakshi.render import render_run
from test_storyboard_report import board
from test_workflow import sample_plan


class StoryboardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        source = root / 'note.md'
        source.write_text('first\nsecond\n')
        self.run = root / 'run'
        self.meta = prepare_source(source, self.run)
        self.text = board([('mechanism', 10)]).replace(
            '### Beat', '- **Purpose and takeaway:** goal\n- **Evidence:** source-backed claim\n'
            '- **Visual choice:** mechanism\n- **Opening state:** empty\n'
            '- **Source lines:** 1–2\n### Beat', 1)
        self.text += '\n**Closing state and transition:** hold final state\n'
        self.text = '- **Source SHA-256:** ' + self.meta['sha256'] + '\n' + self.text
        self.path = self.run / 'storyboard.md'
        self.path.write_text(self.text)
        (self.run / 'scenes.py').write_text('class MainScene: pass\n')

    def test_hash_markdown_format_and_mismatch_diagnostics(self):
        sha = self.meta['sha256']
        self.path.write_text(self.text.replace(sha, '`' + sha + '`'))
        self.assertEqual(check_storyboard(self.run)['source_sha256'], sha)
        for value in ('`' + sha, sha + '`', '0' * 64):
            self.path.write_text(self.text.replace(sha, value))
            with self.assertRaises(ValueError) as error:
                check_storyboard(self.run)
            self.assertIn(sha, str(error.exception))
        self.path.write_text(self.text + '\n- **Source SHA-256:** ' + sha + '\n')
        with self.assertRaisesRegex(ValueError, 'exactly one'):
            check_storyboard(self.run)

    def test_valid_and_cli(self):
        self.assertEqual(check_run_plan(self.run), 'storyboard')
        self.assertEqual(check_storyboard(self.run)['estimated_total_seconds'], 10)
        result = subprocess.run([sys.executable, '-m', 'pakshi', 'check-storyboard', str(self.run)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('still need review', result.stdout)

    @patch('pakshi.render.subprocess.run')
    def test_invalid_storyboard_blocks_execution(self, execute):
        for old, new in [('1–2', '1–3'), ('1–2', '2-1'), ('1–2', '0'),
                         ('1–2', '1, nonsense'), ('Source lines', 'Missing'),
                         ('Opening state', 'Missing'), ('### Beat shop.b0', '### Beat invalid'), ('Caption', 'Missing'),
                         ('Closing state and transition', 'Missing'),
                         (self.meta['sha256'], '0' * 64)]:
            with self.subTest(new=new):
                self.path.write_text(self.text.replace(old, new))
                with self.assertRaises(ValueError):
                    render_run(self.run, code_reviewed=True)
        execute.assert_not_called()

    def test_both_require_selection_and_never_fall_back(self):
        (self.run / 'plan.json').write_text(json.dumps(sample_plan(self.meta)))
        with self.assertRaisesRegex(ValueError, '--plan-format'):
            check_run_plan(self.run)
        self.assertEqual(check_run_plan(self.run, 'json'), 'json')
        self.assertEqual(check_run_plan(self.run, 'storyboard'), 'storyboard')
        self.path.write_text('invalid')
        with self.assertRaises(ValueError):
            check_run_plan(self.run, 'storyboard')
        self.assertEqual(check_run_plan(self.run, 'json'), 'json')

    @patch('pakshi.render.subprocess.run')
    def test_storyboard_only_reaches_runner_and_records_authority(self, execute):
        def succeed(command, **kwargs):
            from test_render import fake_render_output
            fake_render_output(command)
            return subprocess.CompletedProcess(command, 0)
        execute.side_effect = succeed
        render_run(self.run, code_reviewed=True)
        self.assertIn('Plan format: storyboard', (self.run / 'render.log').read_text())
