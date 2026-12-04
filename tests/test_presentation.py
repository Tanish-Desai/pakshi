import json
import unittest

from pakshi.presentation_checks import audit_code, check_log, review_windows, check_duration


def log(events):
    return '\n'.join('PAKSHI_PRESENT ' + json.dumps(e) for e in events)


class PresentationChecks(unittest.TestCase):
    def setUp(self):
        self.events = [
            dict(event='enter_start', time=0, id='intro.label', entrance='type'),
            dict(event='enter_end', time=1, id='intro.label'),
            dict(event='read_start', time=1, minimum=2),
            dict(event='read_end', time=3),
            dict(event='exit_start', time=3, ids=['intro.label'], exit='fade'),
            dict(event='exit_end', time=3.5, ids=['intro.label']),
            dict(event='finish', time=3.5)]

    def test_complete_lifecycle_and_changed_scene_selection(self):
        self.assertEqual(check_log(log(self.events))['status'], 'passed')
        self.assertEqual(len(review_windows(log(self.events), ['intro.'])['transition_clips']), 2)
        self.assertEqual(review_windows(log(self.events), ['other.'])['transition_clips'], [])
        self.assertEqual(len(review_windows(log(self.events), ['other.'])['continuity_seconds']), 5)

    def test_typing_must_finish_before_reading(self):
        self.events[1:2] = []
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            check_log(log(self.events))

    def test_video_with_omitted_hold_frames_rejected(self):
        self.assertEqual(check_duration(log(self.events), 3.5, 15)['status'], 'passed')
        with self.assertRaisesRegex(ValueError, 'omitted hold'):
            check_duration(log(self.events), 1.5, 15)

    def test_motion_during_reading_rejected(self):
        self.events.insert(3, dict(event='action_start', time=2))
        with self.assertRaisesRegex(ValueError, 'overlapping'):
            check_log(log(self.events))

    def test_short_hold_rejected(self):
        self.events[3]['time'] = 2
        with self.assertRaisesRegex(ValueError, 'shorter'):
            check_log(log(self.events))

    def test_reverse_exit_and_ghost_exit_rejected(self):
        for fields in [dict(exit='draw'), dict(ids=['absent'])]:
            with self.subTest(fields=fields):
                events = [dict(e) for e in self.events]
                events[4].update(fields)
                with self.assertRaisesRegex(ValueError, 'invalid exit'):
                    check_log(log(events))

    def test_unfinished_and_retained_entities_rejected(self):
        for events in [self.events[:-1], self.events[:2] + [dict(event='finish', time=2)]]:
            with self.assertRaises(ValueError):
                check_log(log(events))

    def test_bypass_audit_does_not_flag_building_groups(self):
        findings = audit_code('self.add(node)\nself.play(Uncreate(node))\ngroup.add(label)\np.present(label, "label")')
        self.assertEqual(len(findings), 3)
        self.assertEqual(audit_code('p.dismiss("label")\np.read_hold(2)'), [])
