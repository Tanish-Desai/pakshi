"""Exercise automatic decisions with real checkpoints and synthetic stages."""
from pathlib import Path
import tempfile
import unittest

from test_graph_workflow import FakeServices
from pakshi.workflow import initialize, execute, check_bindings
from pakshi.isolation import check_outputs


class AutomaticServices(FakeServices):
    revise = None
    unavailable = False
    broken = False

    def critique(self, state, gate, folder):
        if self.unavailable:
            raise ValueError('bad response')
        findings = []
        if gate == self.revise:
            findings.append(dict(severity='major', problem='missing label'))
            self.revise = None
        return dict(findings=findings)

    def preflight(self, state, folder):
        self.calls.append('preflight')
        if self.broken:
            self.broken = False
            raise ValueError('Manim preflight failed: bad placement')
        log = folder / 'log.txt'
        log.write_text('fixture')
        return log


class AutomaticTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.run = Path(tmp.name) / 'run'
        note = Path(tmp.name) / 'test.md'
        note.write_text('A note')
        initialize(note, self.run, automatic=True)
        self.services = AutomaticServices()

    def drive(self, action='start'):
        events = []
        snapshot = execute(self.run, action, services=self.services, progress=events.append)
        self.assertFalse(snapshot['interrupts'])
        self.assertFalse(snapshot['next'])
        self.assertTrue(events)
        check_bindings(snapshot['state'])
        return snapshot['state']

    def test_automated_repair_and_completion(self):
        self.services.revise = 'storyboard'
        self.services.broken = True
        state = self.drive()
        self.assertEqual(self.services.calls, ['storyboard', 'storyboard', 'speech', 'code',
                                              'preflight', 'code', 'preflight', 'render', 'verify'])
        self.assertEqual(state['completion'], dict(status='completed', mechanical='passed'))
        self.assertEqual(state['reviews']['result']['action'], 'passed')

    def test_failed_review_stops_before_speech_and_recovers(self):
        self.services.unavailable = True
        self.assertEqual(self.drive()['completion']['status'], 'failed')
        self.assertEqual(self.services.calls, ['storyboard'])
        self.services.unavailable = False
        self.assertEqual(self.drive('recover')['completion']['status'], 'completed')
        self.assertEqual(self.services.calls.count('storyboard'), 1)

    def test_repeated_invalid_draft_ends_without_approval(self):
        self.services.bad = True
        self.assertEqual(self.drive()['completion']['status'], 'failed')
        self.assertNotIn('speech', self.services.calls)
        self.assertLessEqual(len(self.services.calls), 3)

    def test_output_cannot_redirect_encoder(self):
        frames = self.run / 'frames'
        frames.mkdir()
        (frames / 'images').symlink_to(self.run)
        with self.assertRaises(ValueError):
            check_outputs(frames)
