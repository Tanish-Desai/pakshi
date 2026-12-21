"""Real SQLite/LangGraph execution with fake model and heavy stages. No renders."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import sys

from pakshi.workflow import initialize, execute, Workflow, check_bindings, digest
from pakshi.workflow_stages import dump


class FakeServices:
    def __init__(self):
        self.calls = []
        self.bad = False
        self.fail = False

    def generate(self, state, stage, attempt):
        self.calls.append(stage)
        if self.fail:
            return {'status': 'failed', 'failure': {'category': 'invocation'}, 'issues': []}
        if state['settings'].get('supervised_checks') and stage in state['artifacts']:
            base = state['artifacts'][stage]['sha256']
            return {'status': 'completed', 'artifact': json.dumps({
                'base': base, 'changes': [{'old': 'synthetic', 'new': 'revised'}]}), 'issues': []}
        return {'status': 'completed', 'artifact': 'bad' if self.bad else f'{stage} synthetic', 'issues': []}

    def validate_storyboard(self, run):
        if (run / 'storyboard.md').read_text() == 'bad':
            raise ValueError('synthetic bad storyboard')
        dump(run / 'narration-script.json', {'synthetic': True})

    def check_code(self, run, timing):
        if (run / 'scenes.py').read_text() == 'bad':
            raise ValueError('synthetic bad code')
        return []

    def heavy(self, state, stage, attempt):
        self.calls.append(stage)
        if stage == 'render':
            (Path(state['run_dir']) / 'render.log').write_text('synthetic log')
        path = attempt / ('timing.json' if stage == 'speech' else 'output.txt')
        path.write_text('synthetic ' + stage)
        return path


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.note = self.root / 'note.md'
        self.note.write_text('Synthetic source.\n')
        self.run = self.root / 'run'
        self.services = FakeServices()

    def start(self, allow_render=False):
        initialize(self.note, self.run, structured_animation=False, allow_render=allow_render)
        return execute(self.run, 'start', services=self.services)

    def resume(self, result, action='approve', **fields):
        payload = result['interrupts'][0]
        decision = {'action': action, 'reviewer': 'test human', 'comments': '', **fields}
        if payload['kind'] == 'review':
            decision['hashes'] = {k: v['sha256'] for k, v in payload['artifacts'].items()}
        return execute(self.run, 'resume', decision, self.services)

    def test_restart_reviews_and_full_mock_path(self):
        result = self.start(True)
        self.assertEqual(result['interrupts'][0]['gate'], 'storyboard')
        self.assertEqual(self.services.calls, ['storyboard'])
        result = execute(self.run, 'status')  # reopen SQLite from a fresh graph
        result = self.resume(result)
        self.assertEqual(result['interrupts'][0]['gate'], 'code')
        self.assertEqual(self.services.calls, ['storyboard', 'speech', 'code'])
        result = self.resume(result)
        self.assertEqual(result['interrupts'][0]['gate'], 'result')
        result = self.resume(result, checks={'visual': 'passed', 'listening': 'pending',
                                             'continuous_playback': 'pending', 'user_acceptance': 'pending'})
        self.assertEqual(result['state']['completion']['status'], 'rendered_review_pending')
        self.assertFalse(result['next'])
        check_bindings(result['state'])

    def test_single_session_graph_routes_direct_code_and_retains_review_gates(self):
        initialize(self.note, self.run, single_session=True)
        result = execute(self.run, 'start', services=self.services)
        self.assertEqual(result['interrupts'][0]['gate'], 'storyboard')
        self.assertEqual(self.services.calls, ['storyboard'])
        result = self.resume(result)
        self.assertEqual(result['interrupts'][0]['gate'], 'code')
        self.assertEqual(self.services.calls, ['storyboard', 'speech', 'code'])
        result = self.resume(result, 'request_changes', target='code', comments='improve spacing')
        self.assertEqual(result['interrupts'][0]['gate'], 'code')
        self.assertEqual(self.services.calls, ['storyboard', 'speech', 'code', 'code'])
        self.assertTrue(result['state']['settings']['single_session'])
        result = self.resume(result)
        self.assertEqual(result['interrupts'][0]['kind'], 'blocked')
        self.assertIn('render disabled', result['interrupts'][0]['message'])
        self.assertNotIn('render', self.services.calls)

    def test_hash_bound_decisions_and_tampering(self):
        result = self.start()
        with self.assertRaisesRegex(ValueError, 'hashes'):
            execute(self.run, 'resume', {'action': 'approve', 'reviewer': 'test', 'comments': ''}, self.services)
        Path(result['state']['artifacts']['storyboard']['path']).write_text('changed')
        with self.assertRaisesRegex(ValueError, 'artifact changed'):
            self.resume(result)
        self.assertNotIn('speech', self.services.calls)

    def test_validation_repairs_stop_at_budget(self):
        self.services.bad = True
        result = self.start()
        self.assertEqual(self.services.calls, ['storyboard'] * 3)
        self.assertEqual(result['interrupts'][0]['kind'], 'blocked')
        self.assertIn('budget exhausted', result['interrupts'][0]['message'])
        result = self.resume(result, 'retry', comments='explicit retry')
        self.assertEqual(len(self.services.calls), 3)
        result = self.resume(result, 'stop')
        self.assertEqual(result['state']['completion']['status'], 'stopped')

    def test_adapter_failure_does_not_retry(self):
        self.services.fail = True
        result = self.start()
        self.assertEqual(self.services.calls, ['storyboard'])
        self.assertEqual(result['interrupts'][0]['kind'], 'blocked')
        self.services.fail = False
        result = self.resume(result, 'retry', comments='user resolved blocker')
        self.assertEqual(result['interrupts'][0]['gate'], 'storyboard')
        self.assertEqual(result['state']['attempts']['storyboard'], 2)

    def test_no_render_without_explicit_permission(self):
        result = self.resume(self.start())
        result = self.resume(result)
        self.assertEqual(result['interrupts'][0]['kind'], 'blocked')
        self.assertNotIn('render', self.services.calls)

    def test_visual_revision_reuses_speech_and_requires_code_review(self):
        result = self.resume(self.resume(self.start(True)))
        result = self.resume(result, 'request_changes', target='code', comments='fix label')
        self.assertEqual(result['interrupts'][0]['gate'], 'code')
        self.assertEqual(self.services.calls.count('speech'), 1)
        self.assertEqual(self.services.calls.count('code'), 2)
        self.assertNotIn('code', result['state']['reviews'])

    def test_uncertain_and_completed_operation_replay(self):
        state = initialize(self.note, self.run, structured_animation=False)
        workflow = Workflow(self.services)
        first = workflow.generate(json.loads(json.dumps(state)), 'storyboard')
        replay = workflow.generate(json.loads(json.dumps(state)), 'storyboard')
        self.assertEqual(first, replay)
        self.assertEqual(self.services.calls, ['storyboard'])
        completed = self.run / 'workflow/attempts/storyboard-001/completed.json'
        completed.unlink()
        uncertain = workflow.generate(state, 'storyboard')
        self.assertEqual(uncertain['next'], 'resolve_blocker')
        self.assertIn('uncertain', uncertain['pending_action']['message'])
        self.assertEqual(self.services.calls, ['storyboard'])

    def test_interrupted_generation_is_not_repeated_on_restart(self):
        initialize(self.note, self.run, structured_animation=False)
        with patch.object(self.services, 'generate', side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                execute(self.run, 'start', services=self.services)
        result = execute(self.run, 'resume', services=self.services)
        self.assertEqual(result['interrupts'][0]['kind'], 'blocked')
        self.assertIn('uncertain', result['interrupts'][0]['message'])
        self.assertEqual(self.services.calls, [])

    def test_storyboard_revision_invalidates_audio_and_code(self):
        result = self.resume(self.resume(self.start(True)))
        result = self.resume(result, 'request_changes', target='storyboard', comments='revise explanation')
        self.assertEqual(result['interrupts'][0]['gate'], 'storyboard')
        self.assertNotIn('timing', result['state']['artifacts'])
        self.assertNotIn('code', result['state']['artifacts'])
        self.assertEqual(result['state']['reviews'], {})

    def test_guarded_services_commands(self):
        from pakshi.workflow_stages import Services
        state = initialize(self.note, self.run, structured_animation=False, cuda_python=sys.executable, allow_render=True)
        state['artifacts']['timing'] = {'path': str(self.run / 'timing.json')}
        state['artifacts']['video'] = {'path': str(self.run / 'movie.mp4')}
        def fake_stage(command, output, **limits):
            if 'synthesize' in command:
                target = Path(command[command.index('synthesize') + 2])
                target.mkdir()
                (target / 'timing.json').write_text('{}')
            elif 'render' in command:
                (self.run / 'render.log').write_text('Video: ' + str(self.run / 'movie.mp4') + '\n')
                (self.run / 'movie.mp4').write_bytes(b'fake')
            else:
                Path(command[-1]).write_text('{}')
            return 0
        with patch('pakshi.speech_environment.resolve', return_value={'cuda_python': sys.executable, 'hf_home': str(self.root)}), patch('pakshi.resources.run_stage', side_effect=fake_stage) as guard:
            for stage, memory in [('speech', 4096), ('render', 2048), ('verify', 1024)]:
                attempt = self.run / stage
                attempt.mkdir()
                Services().heavy(state, stage, attempt)
                args, kwargs = guard.call_args
                self.assertEqual(kwargs, {'memory_mib': memory, 'reserve_mib': 3072})
                self.assertNotIn('pakshi.cli', args[0])
                if stage == 'speech':
                    self.assertIn(sys.executable, args[0])
                    self.assertIn('HF_HUB_OFFLINE=1', args[0])
        state['settings']['allow_render'] = False
        with patch('pakshi.resources.run_stage') as guard:
            with self.assertRaisesRegex(ValueError, 'disabled'):
                Services().heavy(state, 'render', self.run)
            guard.assert_not_called()

    def test_speech_blocker_retry_resolves_environment_without_reapproval(self):
        from pakshi.workflow_stages import Services
        result = self.start()
        self.services.heavy = Services().heavy
        environment = {'cuda_python': sys.executable, 'hf_home': str(self.root)}
        def successful_stage(command, output, **limits):
            if 'synthesize' in command:
                folder = Path(command[command.index('synthesize') + 2])
                folder.mkdir()
                (folder / 'timing.json').write_text('{}')
            else:
                Path(command[-1]).write_text('{}')
            return 0
        with patch('pakshi.speech_environment.resolve', return_value=environment):
            with patch('pakshi.resources.run_stage', return_value=1):
                result = self.resume(result)
            self.assertEqual(result['interrupts'][0]['target'], 'speech')
            approval = result['state']['reviews']['storyboard']
            self.assertEqual(result['state']['attempts']['code'], 0)
            with patch('pakshi.resources.run_stage', side_effect=successful_stage) as guard:
                result = self.resume(result, 'retry', comments='local prerequisites repaired')
            self.assertEqual(guard.call_count, 2)
        self.assertEqual(result['interrupts'][0]['gate'], 'code')
        self.assertEqual(result['state']['reviews']['storyboard'], approval)
        self.assertEqual(result['state']['settings']['hf_home'], str(self.root))
        self.assertEqual(result['state']['attempts']['speech'], 2)
        self.assertEqual(result['state']['attempts']['render'], 0)
        self.assertFalse(result['state']['settings']['allow_render'])

    def test_code_repairs_are_bounded(self):
        result = self.start(True)
        self.services.bad = True
        result = self.resume(result)
        self.assertEqual(self.services.calls.count('code'), 3)
        self.assertIn('budget exhausted', result['interrupts'][0]['message'])

    def test_render_failure_can_route_to_reviewed_code_repair(self):
        result = self.resume(self.start(True))
        original = self.services.heavy
        def fail_render(state, stage, attempt):
            if stage == 'render': raise ValueError('synthetic render code defect')
            return original(state, stage, attempt)
        with patch.object(self.services, 'heavy', side_effect=fail_render):
            result = self.resume(result)
        self.assertEqual(result['interrupts'][0]['kind'], 'blocked')
        result = self.resume(result, 'request_changes', target='code', comments='repair the code defect')
        self.assertEqual(result['interrupts'][0]['gate'], 'code')
        self.assertEqual(self.services.calls.count('speech'), 1)

    def test_real_storyboard_and_code_checks_without_execution(self):
        from pakshi.workflow_stages import Services
        from test_storyboard import StoryboardTests
        from test_narration import narrated
        fixture = StoryboardTests()
        fixture.setUp()
        try:
            fixture.path.write_text(narrated(fixture.text))
            service = Services()
            service.validate_storyboard(fixture.run)
            self.assertEqual(json.loads((fixture.run / 'narration-script.json').read_text())['format'], 'storyboard-v3')
            timing = fixture.run / 'timing.json'
            timing.write_text('{}')
            (fixture.run / 'scenes.py').write_text(
                'raise RuntimeError("must not execute")\n'
                + 'SPEECH_MANIFEST_SHA256 = ' + repr(digest(timing)) + '\nclass MainScene: pass\n')
            with patch('pakshi.speech.validate_timing'):
                self.assertEqual(service.check_code(fixture.run, timing), [])
        finally:
            fixture.doCleanups()

    def test_render_retries_stop_at_budget(self):
        result = self.resume(self.start(True))
        with patch.object(self.services, 'heavy', side_effect=ValueError('blocked renderer')) as heavy:
            result = self.resume(result)
            for _ in range(3):
                result = self.resume(result, 'retry', comments='user requested another attempt')
            self.assertEqual(heavy.call_count, 3)
            self.assertIn('budget exhausted', result['interrupts'][0]['message'])

    def test_approval_can_fill_missing_speech_environment_only(self):
        result = self.start()
        result = self.resume(result, speech_environment={'cuda_python': sys.executable, 'hf_home': str(self.root)})
        self.assertEqual(result['state']['settings']['cuda_python'], sys.executable)
        self.assertFalse(result['state']['settings']['allow_render'])
        self.assertEqual(result['interrupts'][0]['gate'], 'code')
        self.assertEqual(result['state']['feedback'], '')

    def test_code_approval_can_explicitly_enable_render(self):
        result = self.start()
        with self.assertRaisesRegex(ValueError, 'exact-code approval'):
            self.resume(result, allow_render=True)
        result = self.resume(result)
        with self.assertRaisesRegex(ValueError, 'exact-code approval'):
            self.resume(result, allow_render=False)
        result = self.resume(result, allow_render=True)
        self.assertTrue(result['state']['settings']['allow_render'])
        self.assertEqual(result['interrupts'][0]['gate'], 'result')

    def test_explicit_user_revision_adds_one_attempt_without_reset(self):
        result = self.resume(self.resume(self.start(True)))
        old = result['state']['attempts']['code']
        result = self.resume(result, 'request_changes', target='code', comments='user visual changes', additional_code_attempts=1)
        self.assertEqual(result['state']['settings']['additional_code_attempts'], 1)
        self.assertEqual(result['state']['attempts']['code'], old + 1)
        self.assertEqual(result['interrupts'][0]['gate'], 'code')

    def test_user_clarification_can_extend_blocked_code_revision_once(self):
        result = self.resume(self.start(True))
        with patch.object(self.services, 'heavy', side_effect=ValueError('needs clarification')):
            result = self.resume(result)
        old = result['state']['attempts']['code']
        result = self.resume(result, 'request_changes', target='code', comments='user clarified visual change', additional_code_attempts=1)
        self.assertEqual(result['state']['attempts']['code'], old + 1)
        self.assertEqual(result['state']['settings']['additional_code_attempts'], 1)


if __name__ == '__main__': unittest.main()
