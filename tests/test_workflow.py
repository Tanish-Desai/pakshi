"""Focused checks for snapshot fidelity and plan rejection."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from pakshi.plan import check_plan, validate_plan
from pakshi.source import load_source, prepare_source, source_metadata


def sample_plan(source):
    return {
        "format_version": 1, "source_sha256": source["sha256"], "title": "Synthetic setup example",
        "scenes": [{
            "id": "move", "teaching_goal": "Show a circle moving right.",
            "source_ranges": [{"start_line": 1, "end_line": 2}],
            "required_claims": ["The circle moves right."],
            "entities": [{"id": "circle", "label": "Circle"}],
            "events": [{"id": "move_right", "description": "Move the circle right.",
                        "entity_ids": ["circle"], "on_screen_text": "Move right"}],
        }],
    }


class SourceTests(unittest.TestCase):
    def test_exact_bytes_and_lines(self):
        data = '# Café\r\n\r\n```mermaid\nA-->B\r```\n|a|b|\nlast'.encode()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            note = root / "note.md"
            note.write_bytes(data)
            run = root / "run"
            metadata = prepare_source(note, run)
            self.assertEqual((run / "source.md").read_bytes(), data)
            self.assertEqual(''.join(line['text'] for line in metadata['lines']).encode(), data)
            self.assertEqual(metadata['lines'][1], {"number": 2, "text": "\r\n"})
            self.assertEqual(metadata['lines'][-1]['text'], 'last')
            note.write_text("original changed")
            self.assertEqual(load_source(run), metadata)
            with self.assertRaises(FileExistsError):
                prepare_source(note, run)
            self.assertEqual((run / "source.md").read_bytes(), data)
            (run / "source.md").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "does not match"):
                load_source(run)

    def test_invalid_encoding_creates_no_run(self):
        with tempfile.TemporaryDirectory() as folder:
            note = Path(folder) / "note.md"
            run = Path(folder) / "run"
            note.write_bytes(b'\xff')
            with self.assertRaises(UnicodeDecodeError):
                prepare_source(note, run)
            self.assertFalse(run.exists())

    def test_line_boundaries(self):
        for data, count in [(b'', 0), (b'a\n', 1), (b'a', 1), (b'a\n\n', 2), (b'a\rb\r\n', 2)]:
            with self.subTest(data=data):
                self.assertEqual(source_metadata(data, "note")["line_count"], count)

    def test_metadata_tampering(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            note = root / 'note.md'
            note.write_bytes(b'a\nb')
            run = root / 'run'
            metadata = prepare_source(note, run)
            metadata['lines'][0]['text'] = 'wrong\n'
            (run / 'source.json').write_text(json.dumps(metadata))
            with self.assertRaisesRegex(ValueError, 'does not match'):
                load_source(run)


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.source = source_metadata(b'Circle\nMoves right\n', 'synthetic.md')
        self.plan = sample_plan(self.source)

    def test_valid(self):
        validate_plan(self.plan, self.source)

    def test_invalid_ranges(self):
        for start, end in [(0, 1), (2, 1), (1, 3), (True, 2), ('1', 2)]:
            with self.subTest(start=start, end=end):
                plan = copy.deepcopy(self.plan)
                plan['scenes'][0]['source_ranges'] = [{'start_line': start, 'end_line': end}]
                with self.assertRaisesRegex(ValueError, 'source_ranges'):
                    validate_plan(plan, self.source)

    def test_duplicate_ids(self):
        for field in ('scenes', 'entities', 'events'):
            with self.subTest(field=field):
                plan = copy.deepcopy(self.plan)
                items = plan['scenes'] if field == 'scenes' else plan['scenes'][0][field]
                items.append(copy.deepcopy(items[0]))
                with self.assertRaisesRegex(ValueError, 'duplicate ID'):
                    validate_plan(plan, self.source)

    def test_unknown_entity(self):
        self.plan['scenes'][0]['events'][0]['entity_ids'] = ['replica']
        with self.assertRaisesRegex(ValueError, 'unknown entity'):
            validate_plan(self.plan, self.source)

    def test_malformed_fields(self):
        cases = [None, [], {}, {**self.plan, 'format_version': True},
                 {**self.plan, 'source_sha256': 'wrong'}, {**self.plan, 'title': ' '},
                 {**self.plan, 'scenes': []}, {**self.plan, 'typo': 1}]
        for malformed in (None, [], 'scene', {'id': 'only'}):
            cases.append({**self.plan, 'scenes': [malformed]})
        for plan in cases:
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                validate_plan(plan, self.source)
        for field in ('required_claims', 'entities', 'events', 'source_ranges'):
            plan = copy.deepcopy(self.plan)
            plan['scenes'][0][field] = []
            with self.subTest(field=field), self.assertRaises(ValueError):
                validate_plan(plan, self.source)

    def test_saved_plan_and_cli_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            note = root / 'note.md'
            note.write_bytes(b'Circle\nMoves right\n')
            run = root / 'run'
            prepare = subprocess.run([sys.executable, '-m', 'pakshi', 'prepare', str(note), str(run)], capture_output=True, text=True)
            self.assertEqual(prepare.returncode, 0, prepare.stderr)
            path = run / 'plan.json'
            path.write_text(json.dumps(self.plan))
            check_plan(run)
            valid = subprocess.run([sys.executable, '-m', 'pakshi', 'check-plan', str(run)], capture_output=True, text=True)
            self.assertEqual(valid.returncode, 0, valid.stderr)
            for content in ('{bad json', 'null'):
                path.write_text(content)
                invalid = subprocess.run([sys.executable, '-m', 'pakshi', 'check-plan', str(run)], capture_output=True, text=True)
                self.assertEqual(invalid.returncode, 1)
                self.assertIn('error:', invalid.stderr)
                self.assertNotIn('Traceback', invalid.stderr)


if __name__ == '__main__':
    unittest.main()
