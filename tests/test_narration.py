"""Narration planning and extraction checks; no TTS, Manim or FFmpeg calls."""
import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from pakshi.storyboard_report import summarize
from pakshi.storyboard import check_storyboard
from pakshi.render import render_run
import test_storyboard
from test_storyboard_report import board


def narrated(text):
    return text.replace('storyboard-v2', 'storyboard-v3').replace(
        '- **Estimated seconds:** 10',
        '- **Narration ID:** shop.b0.voice\n'
        '- **Narration:** Compare the middle value.\n'
        '- **Visual cue:** Highlight the middle value during this line.')


class NarrationTests(unittest.TestCase):
    def test_unmeasured_timing_and_fixed_gap(self):
        result = summarize(narrated(board([('mechanism', 10)])))
        self.assertEqual(result['timing_status'], 'awaiting_audio')
        self.assertIsNone(result['estimated_total_seconds'])
        self.assertEqual(result['segment_gap_seconds'], 1)
        self.assertEqual(result['narration'][0]['text'], 'Compare the middle value.')
        self.assertEqual(result['narration'][0]['beat_id'], 'shop.b0')
        self.assertNotIn('seconds_by_choice', result)

    def test_missing_fields_and_old_timing_rejected(self):
        good = narrated(board([('mechanism', 10)]))
        for bad in [good.replace('Narration ID', 'Missing'),
                    good.replace('Narration:**', 'Missing:**'),
                    good.replace('Visual cue', 'Missing'),
                    good.replace('shop.b0.voice', 'other.b0.voice'),
                    good.replace('Compare the middle value.', ''),
                    good + '- **Estimated seconds:** 10\n',
                    good + '- **Pause intent:** observation\n']:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                summarize(bad)

    def test_scene_order_preserved(self):
        first = narrated(board([('mechanism', 10)]))
        second = first[first.index('## Scene'):].replace('shop', 'next')
        result = summarize(first + second)
        self.assertEqual([s['scene_id'] for s in result['narration']], ['shop', 'next'])
        self.assertEqual(result['segment_gap_seconds'], 1)

    def test_cli_extraction_source_binding_overwrite_and_render_gate(self):
        fixture = test_storyboard.StoryboardTests()
        fixture.setUp()
        try:
            fixture.path.write_text(narrated(fixture.text))
            output = fixture.run / 'narration-script.json'
            command = [sys.executable, '-m', 'pakshi', 'extract-narration', str(fixture.run), str(output)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            script = json.loads(output.read_text())
            self.assertEqual(script['source_sha256'], fixture.meta['sha256'])
            self.assertEqual(script['storyboard_sha256'], check_storyboard(fixture.run)['storyboard_sha256'])
            self.assertEqual(script['narration'][0]['id'], 'shop.b0.voice')
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 1)
            self.assertEqual(json.loads(output.read_text()), script)
            with patch('pakshi.render.subprocess.run') as execute:
                with self.assertRaisesRegex(ValueError, 'narrated rendering requires'):
                    render_run(fixture.run, code_reviewed=True)
                execute.assert_not_called()
            fixture.path.write_text(fixture.path.read_text().replace(fixture.meta['sha256'], '0' * 64))
            with self.assertRaisesRegex(ValueError, 'hash'):
                check_storyboard(fixture.run)
        finally:
            fixture.doCleanups()
