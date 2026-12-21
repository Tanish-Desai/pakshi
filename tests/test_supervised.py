"""Offline decision, API and geometry checks. No scene execution or inference."""
import ast
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from pakshi.api_authoring import generate_api
from pakshi.codex_cli import Request
from pakshi.presentation_checks import check_runtime_calls
from pakshi.review import extra_frames, validate_report, visual_review
from pakshi.speech_timeline import SpeechTimeline
from pakshi.workflow import initialize, execute
from pakshi.workflow_stages import Services

REPORT = {'evidence': 'Beat 2 conflicts with source line 3.', 'findings': [
    {'severity': 'major', 'location': 'beat 2', 'problem': 'missing assumption', 'fix': 'add distinct keys'}]}


class SupervisedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.run = self.root / 'run'
        self.note = self.root / 'note'
        self.note.write_text('Synthetic source')

    def test_author_review_stays_in_session_and_requires_overseer(self):
        initialize(self.note, self.run, single_session=True, self_review=True)
        sid = '11111111-1111-4111-8111-111111111111'
        def fake(req, folder):
            ctx = json.loads(req.context)
            if 'candidate' in ctx:
                self.assertEqual(req.session_id, sid)
                self.assertIn('1 Synthetic source', ctx['numbered_source'])
                artifact = json.dumps(REPORT)
            elif 'base' in ctx:
                self.assertIn('missing assumption', ctx['repair_feedback'])
                artifact = json.dumps({'base': ctx['base'], 'changes': [
                    {'old': 'first', 'new': 'second'}]})
            else:
                artifact = 'first version'
            return dict(status='completed', artifact=artifact, issues=[],
                        metadata=dict(thread_id=sid, working_directory=str(self.root)))
        with patch('pakshi.workflow_stages.generate', side_effect=fake) as calls, \
             patch.object(Services, 'validate_storyboard',
                          side_effect=lambda r: (r/'narration-script.json').write_text('{}')):
            result = execute(self.run, 'start')
            gate = result['interrupts'][0]
            self.assertEqual(gate['advice']['status'], 'revise')
            self.assertEqual(gate['gate'], 'storyboard')
            self.assertEqual(execute(self.run, 'status')['interrupts'][0], gate)
            hashes = {k: v['sha256'] for k,v in gate['artifacts'].items()}
            result = execute(self.run, 'resume', dict(action='request_changes', target='storyboard',
                            reviewer='tester', comments='fix it', hashes=hashes))
            self.assertEqual(calls.call_count, 4)
            self.assertEqual((self.run/'storyboard.md').read_text(), 'second version')
            self.assertEqual(result['state']['attempts']['speech'], 0)

    def test_unavailable_review_never_approves(self):
        initialize(self.note, self.run, single_session=True, self_review=True)
        with patch.object(Services, 'generate', return_value=dict(status='completed',artifact='first')), \
             patch.object(Services, 'validate_storyboard',
                          side_effect=lambda r: (r/'narration-script.json').write_text('{}')), \
             patch.object(Services, 'critique', side_effect=ValueError('bad reply')):
            result = execute(self.run, 'start')
        self.assertEqual(result['interrupts'][0]['advice']['status'], 'unavailable')
        self.assertFalse(result['state']['reviews'])
        with self.assertRaises(ValueError):
            validate_report({'evidence':'', 'findings':[]})

    def test_local_vision_one_frame_at_a_time_and_reject_remote(self):
        timing = {'segments':[dict(beat_id='b',start_sample=0,end_sample=240000)]}
        for name in ('000.png','000-after-100.png'):
            (self.root/name).write_bytes(b'synthetic image')
        with patch('pakshi.review.local_call',return_value={'remote_host':'remote','capabilities':['vision']}) as api:
            with self.assertRaises(ValueError):
                visual_review('local', timing, self.root, self.root)
            api.assert_called_once()
        response = dict(done=True, message={'content':json.dumps(REPORT)})
        with patch('pakshi.review.local_call',side_effect=[{'model_info':{'general.architecture':'qwen35'}, 'capabilities':['vision']},response,response]) as api:
            report = visual_review('local', timing, self.root, self.root)
        self.assertEqual(len(report['frames']),2)
        self.assertFalse(report['unavailable'])
        for call in api.call_args_list[1:]:
            self.assertEqual(len(call.args[1]['messages'][0]['images']),1)
        self.assertEqual(api.call_args.args[1]['keep_alive'],0)
        invalid = dict(done=True, message={'content':'{}'})
        local = {'model_info':{'general.architecture':'qwen35'},'capabilities':['vision']}
        with patch('pakshi.review.local_call',side_effect=[local,response,invalid]):
            partial = visual_review('local', timing, self.root, self.root)
        self.assertTrue(partial['unavailable'])
        self.assertEqual(len(partial['findings']),1)
        log = '\n'.join('PAKSHI_PRESENT '+json.dumps(dict(time=t,event=e)) for t,e in
                         [(2,'action_start'),(6,'action_end'),(9,'exit_start')])
        self.assertEqual(list(extra_frames(timing['segments'],log)),[(0,'before',29),(0,'after',91)])

    def test_exit_reserves_rounded_frames_and_rejects_overrun(self):
        from types import SimpleNamespace
        scene = SimpleNamespace(time=0, camera=SimpleNamespace(frame_rate=15))
        scene.wait = lambda s: setattr(scene,'time',scene.time+s)
        timeline = SpeechTimeline(scene,[dict(beat_id='one',id='one',start_sample=0,
                                             end_sample=240000,duration_seconds=10)])
        with patch('builtins.print'):
            timeline.begin('one')
            timeline.at(3)
            timeline.hold_until_exit()
            self.assertAlmostEqual(timeline.remaining(),8/15)
            scene.time = 9.9
            with self.assertRaises(ValueError):
                timeline.hold_until_exit()

    def test_invalid_helper_methods(self):
        with self.assertRaisesRegex(ValueError, 'no wait_to'):
            check_runtime_calls(ast.parse('p = Presentation(self)\np.wait_to(4)'))
        with self.assertRaisesRegex(ValueError,'set_text'):
            check_runtime_calls(ast.parse('a[2].animate.set_text("5")'))

    def test_key_first_backoff_with_hint_and_last_recovery(self):
        req = Request('one','storyboard','test','data','primary',persist_session=True,
                      session_directory=str(self.root))
        errors = [dict(http_status=503,retry_after=12),dict(http_status=429,retry_after=14),
                  dict(cause='connection'),dict(http_status=503)]
        replies = [subprocess.CompletedProcess([],1,'',json.dumps(x)) for x in errors]
        # First model gets three slots and one recovery. Credentials never enter the body.
        replies.append(subprocess.CompletedProcess([],1,'',json.dumps({'http_status':400})))
        with patch.dict(os.environ,{'GEMINI_API_KEYS':'["a","b","c"]'},clear=True), \
             patch('pakshi.api_authoring.time.sleep') as sleep, \
             patch('pakshi.api_authoring.random.uniform',return_value=1), \
             patch('pakshi.api_authoring.subprocess.run',side_effect=replies):
            out=generate_api(req,self.root/'try',provider='gemini',base='http://localhost',
                             history_dir=self.root/'history',fallback_models=['secondary'],recovery=True)
        self.assertEqual([c.args[0] for c in sleep.call_args_list],[12,10,20,30])
        calls=out['metadata']['calls']
        self.assertEqual([c['key_slot'] for c in calls],[0,1,2,0,0])
        self.assertEqual([c['model'] for c in calls],['primary']*4+['secondary'])

    def test_array_slots_and_table_geometry_without_scene_execution(self):
        from manim import Rectangle
        from pakshi.presentation import ArrayView, TableView
        from unittest.mock import Mock
        def label(text, **kwargs):
            return Rectangle(width=.1 * max(map(len, text.splitlines())), height=.2 * len(text.splitlines()))
        with patch('pakshi.presentation.Text', side_effect=label):
            array = ArrayView([9, 3, 7, 1, 8, 2])
            original = list(array.slots)
            fixed_positions = [array.center_at(i).tolist() for i in range(6)]
            presentation = Mock()
            for a,b in [(0,3), (1,5), (2,5), (3,5)]:
                array.swap(presentation, a, b)
            self.assertEqual([original.index(obj) for obj in array.slots], [3,5,1,2,4,0])
            self.assertTrue(all(obj.z_index > array[0][0].z_index for obj in array.slots))
            self.assertEqual(fixed_positions, [array.center_at(i).tolist() for i in range(6)])
            with self.assertRaises(IndexError):
                array.swap(presentation, -1, 0)
            table = TableView([['A','B'], ['test','word word word word']], [1,1])
            self.assertAlmostEqual(table.width, 2)
            self.assertGreater(table[2].height, table[1].height)

    def test_failure_budget_independent_of_storyboard_revision_budget(self):
        initialize(self.note, self.run, single_session=True, provider='gemini', api_model='primary')
        failure = dict(status='failed', issues=[], failure={'category':'api'})
        with patch.object(Services, 'generate', return_value=failure) as calls:
            result = execute(self.run, 'start')
            for _ in range(3):
                result = execute(self.run, 'resume', dict(action='retry', reviewer='tester', comments='retry'))
        self.assertEqual(calls.call_count, 3)
        self.assertEqual(result['state']['failed_requests']['storyboard'], 3)
        self.assertIn('budget exhausted', result['interrupts'][0]['message'])

    def test_backoff_respects_turn_deadline(self):
        req = Request('one','storyboard','test','data','primary',timeout_seconds=1,
                      persist_session=True,session_directory=str(self.root))
        reply = subprocess.CompletedProcess([],1,'',json.dumps({'http_status':503}))
        with patch.dict(os.environ,{'GEMINI_API_KEYS':'["a","b"]'},clear=True), \
             patch('pakshi.api_authoring.time.sleep') as sleep, \
             patch('pakshi.api_authoring.subprocess.run',return_value=reply) as calls:
            out=generate_api(req,self.root/'try',provider='gemini',base='http://localhost',
                             history_dir=self.root/'history',recovery=True)
        self.assertEqual(out['failure']['category'], 'timeout')
        sleep.assert_not_called()
        calls.assert_called_once()
