from pathlib import Path
import tempfile
import unittest

from pakshi.source import prepare_source
from pakshi.storyboard_report import summarize, report_file


def board(choices):
    text = '- **Format:** storyboard-v2\n## Scene shop — Example\n'
    for i, (choice, seconds) in enumerate(choices):
        text += f'''### Beat shop.b{i}
- **Intent / evidence:** supported goal
- **Choice:** {choice} — reason over alternative
- **Visual evidence:** supported change or justified text
- **Estimated seconds:** {seconds}
- **Before:** initial state
- **Caption:** "exact words"
- **Sequence:** events and holds
- **After:** final state
'''
    return text


class StoryboardReportTests(unittest.TestCase):
    def test_totals_and_longest_sequence(self):
        result = summarize(board([('text', 3), ('comparison', 7), ('mechanism', 15), ('text', 6)]))
        self.assertEqual(result['estimated_total_seconds'], 31)
        self.assertEqual(result['text_and_comparison_seconds'], 16)
        self.assertEqual(result['longest_consecutive_text_or_comparison'], {'beats': ['shop.b0', 'shop.b1'], 'seconds': 10})

    def test_all_text_is_reported_without_quality_failure(self):
        self.assertEqual(summarize(board([('text', 500)]))['estimated_total_seconds'], 500)
        self.assertEqual(summarize(board([('mechanism', 10)]))['longest_consecutive_text_or_comparison']['seconds'], 0)

    def test_missing_fields_unknown_form_invalid_durations(self):
        good = board([('mechanism', 10)])
        for bad in [good.replace('- **Visual evidence:**', '- **Other:**'),
                    good.replace('mechanism —', 'typing —'),
                    good.replace('10\n', 'NaN\n'), good.replace('10\n', '-1\n'),
                    good.replace('10\n', '10 seconds\n')]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                summarize(bad)

    def test_ids_version_and_no_beats(self):
        good = board([('text', 3)])
        for bad in [good.replace('shop.b0', 'other.b0'), good + good[good.index('### Beat'):],
                    good.replace('storyboard-v2', 'storyboard-v1'), '- **Format:** storyboard-v2\n']:
            with self.assertRaises(ValueError):
                summarize(bad)

    def test_source_hash_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); source = root / 'note.md'; source.write_text('source\n')
            meta = prepare_source(source, root / 'run')
            path = root / 'run/storyboard.md'
            path.write_text(board([('text', 3)]) + '- **Source SHA-256:** ' + meta['sha256'] + '\n')
            self.assertEqual(report_file(path)['source_sha256'], meta['sha256'])
            path.write_text(path.read_text().replace(meta['sha256'], '0' * 64))
            with self.assertRaisesRegex(ValueError, 'hash'):
                report_file(path)
