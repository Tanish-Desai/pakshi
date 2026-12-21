"""Usage aggregation never counts cached input twice or treats unknown as free."""
import json
from pathlib import Path
import tempfile
import unittest
from pakshi.usage import report


class UsageTests(unittest.TestCase):
    def test_aggregates_once_per_attempt_including_failures_and_missing_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            attempts = root / 'workflow/attempts'
            for name, value in [('storyboard-001', {'status': 'completed', 'metadata': {'usage':
                    {'input_tokens': 100, 'cached_input_tokens': 40, 'output_tokens': 10, 'reasoning_output_tokens': 2}}}),
                    ('code-001', {'status': 'failed', 'metadata': {'usage': None}}),
                    ('code-002', {'status': 'needs_input', 'metadata': {'usage': {'input_tokens': 50}}})]:
                path = attempts / name / 'adapter'
                path.mkdir(parents=True)
                (path / 'result.json').write_text(json.dumps(value))
                (path.parent / 'adapter-result.json').write_text(json.dumps(value))
            (attempts / 'code-003').mkdir()
            result = report(root)
            self.assertEqual(len(result['attempts']), 4)
            totals = result['totals']['fields']
            self.assertEqual(totals['input_tokens']['reported_sum'], 150)
            self.assertEqual(totals['input_tokens']['unknown_attempts'], 2)
            self.assertEqual(totals['uncached_input_tokens']['reported_sum'], 60)
            self.assertEqual(totals['uncached_input_tokens']['unknown_attempts'], 3)
            self.assertEqual(result['by_stage']['code']['attempts'], 3)

    def test_cli_session_totals_are_differenced_not_summed(self):
        from pakshi.codex_cli import usage_delta
        first = {'input_tokens': 7742, 'cached_input_tokens': 6528, 'output_tokens': 25}
        second = {'input_tokens': 15580, 'cached_input_tokens': 6528, 'output_tokens': 53}
        self.assertEqual(usage_delta(second, first), {'input_tokens': 7838, 'cached_input_tokens': 0, 'output_tokens': 28})
        self.assertIsNone(usage_delta(second, None))
        self.assertEqual(usage_delta({'input_tokens': 1}, first), {})
