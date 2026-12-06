"""Camera declarations join existing lifetime and reading checks."""
import json
import unittest
from pakshi.presentation_checks import check_log, review_windows


class CameraChecks(unittest.TestCase):
    def events(self):
        return [dict(event='enter_start',time=0,id='s.table',entrance='fade'),
                dict(event='enter_end',time=1,id='s.table'),
                dict(event='camera_start',time=1,id='s.focus',targets=['s.table'],width=5),
                dict(event='camera_end',time=2,id='s.focus'),
                dict(event='read_start',time=2,minimum=2),
                dict(event='read_end',time=4),
                dict(event='exit_start',time=4,ids=['s.table'],exit='fade'),
                dict(event='exit_end',time=5,ids=['s.table']),
                dict(event='finish',time=5)]

    def log(self, events):
        return '\n'.join('PAKSHI_PRESENT '+json.dumps(e) for e in events)

    def test_camera_is_reviewed_and_does_not_change_lifetimes(self):
        log=self.log(self.events())
        self.assertEqual(check_log(log)['status'],'passed')
        self.assertEqual(len(review_windows(log, ['s.focus'])['transition_clips']),1)

    def test_camera_rejects_invalid_target_width_and_completion(self):
        for changes in [dict(targets=['missing']),dict(width=0),dict(width=float('nan'))]:
            events=self.events();events[2].update(changes)
            with self.assertRaises(ValueError):check_log(self.log(events))
        events=self.events();events[3]['id']='wrong'
        with self.assertRaises(ValueError):check_log(self.log(events))

    def test_camera_cannot_overlap_reading(self):
        events=self.events();events[4:4]=[dict(event='read_start',time=2,minimum=2)]
        with self.assertRaises(ValueError):check_log(self.log(events))
