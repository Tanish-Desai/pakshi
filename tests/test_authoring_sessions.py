"""Persistent session routing and compact revisions, with no real model calls."""
import json
import io
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from pakshi.workflow import initialize
from pakshi.workflow_stages import Services


class AuthoringTests(unittest.TestCase):
    def test_two_sessions_delta_prompts_and_effort_policy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            note = root / 'note.md'; note.write_text('source')
            state = initialize(note, root / 'run', structured_animation=False)
            calls = []
            def model(request, output):
                calls.append(request)
                index = 1 if 'storyboard' in request.request_id else 2
                return {'status': 'completed', 'artifact': 'candidate', 'metadata': {
                    'thread_id': f'00000000-0000-4000-8000-00000000000{index}',
                    'working_directory': str(root)}}
            services = Services()
            with patch('pakshi.workflow_stages.generate', side_effect=model):
                for stage in ('storyboard', 'code'):
                    if stage == 'code':
                        timing = root / 'timing.json'; timing.write_text('{}')
                        state['artifacts']['timing'] = {'path': str(timing), 'sha256': 'test'}
                    for number in (1, 2):
                        attempt = root / f'{stage}-{number}'; attempt.mkdir()
                        state['feedback'] = 'fix title' if number == 2 else ''
                        if number == 2:
                            state['settings'].update(model='gpt-6.1-sol', reasoning_effort='low')
                        services.generate(state, stage, attempt)
                        state['attempts'][stage] += 1
            self.assertEqual([r.timeout() for r in calls], [600, 600, 900, 900])
            self.assertTrue(all(r.model == 'gpt-6-luna' for r in calls))
            self.assertEqual(set(state['authoring_sessions']), {'storyboard', 'code'})
            self.assertNotEqual(calls[0].session_id, calls[1].session_id)
            self.assertEqual([r.reasoning_effort for r in calls], ['high', 'medium', 'high', 'medium'])
            self.assertEqual(calls[1].session_id, state['authoring_sessions']['storyboard']['thread_id'])
            self.assertEqual(calls[3].session_id, state['authoring_sessions']['code']['thread_id'])
            for request in (calls[1], calls[3]):
                self.assertNotIn('source', json.loads(request.context))
                self.assertNotIn('guides', json.loads(request.context))
                self.assertIn('repair_feedback', json.loads(request.context))

    def test_single_session_snapshots_only_its_authoring_instructions(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); note = root / 'note'; note.write_text('source')
            state = initialize(note, root / 'single', single_session=True)
            self.assertEqual(state['settings']['reasoning_effort'], 'medium')
            guides = json.loads(Path(state['artifacts']['guides']['path']).read_text())
            self.assertIn('prompts/single-session-plan.txt', guides)
            self.assertIn('prompts/single-session-code.txt', guides)
            for name in ('prompts/plan.txt', 'prompts/code.txt', 'prompts/explain.txt',
                         'docs/animation-plan.md', 'docs/direction.md'):
                self.assertNotIn(name, guides)
            self.assertNotIn('## Measured direction workflow', guides['docs/storyboard.md'])
            self.assertNotIn('Let the visual author', guides['docs/storyboard.md'])
            for options in ({}, {'structured_animation': False}):
                run = root / ('semantic' if not options else 'legacy')
                other = initialize(note, run, **options)
                retained = json.loads(Path(other['artifacts']['guides']['path']).read_text())
                self.assertIn('docs/animation-plan.md', retained)
                self.assertIn('prompts/plan.txt', retained)
                self.assertNotIn('prompts/single-session-plan.txt', retained)

    def test_single_session_cli_start_and_reject_mode_change(self):
        from pakshi.cli import main
        result = {'state': {}, 'next': [], 'interrupts': []}
        with patch('sys.argv', ['pakshi', 'workflow', 'start', '/tmp/synthetic-run',
                                '--source', '/tmp/synthetic-note', '--single-session']), \
             patch('pakshi.workflow.initialize') as init, \
             patch('pakshi.workflow.execute', return_value=result), redirect_stdout(io.StringIO()):
            main()
        self.assertTrue(init.call_args.kwargs['single_session'])
        for action in ('resume', 'status', 'usage'):
            with patch('sys.argv', ['pakshi', 'workflow', action, '/tmp/synthetic-run', '--single-session']), \
                 patch('pakshi.workflow.execute') as execute, redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit):
                    main()
            execute.assert_not_called()

    def test_cli_defaults_single_session_and_semantic_is_explicit(self):
        from pakshi.cli import main
        for flags, expected in (([], True), (['--single-session'], True), (['--semantic'], False)):
            with patch('sys.argv', ['pakshi', 'workflow', 'start', '/tmp/synthetic-run',
                                    '--source', '/tmp/synthetic-note', *flags]), \
                 patch('pakshi.workflow.initialize') as init, \
                 patch('pakshi.workflow.execute', return_value={}), redirect_stdout(io.StringIO()):
                main()
            self.assertEqual(init.call_args.kwargs['single_session'], expected)

    def test_single_session_cross_stage_resume_context_and_usage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            note = root / 'note'; note.write_text('exact source')
            state = initialize(note, root / 'run', single_session=True, effort='medium')
            self.assertFalse(state['settings']['structured_animation'])
            self.assertFalse(state['settings']['sentence_cues'])
            calls = []
            sid = '11111111-1111-4111-8111-111111111111'
            def model(request, output):
                calls.append(request)
                turn = len(calls)
                self.assertEqual(request.session_id, sid if turn > 1 else None)
                self.assertEqual(request.model, 'gpt-6.1-sol')
                self.assertEqual(request.reasoning_effort, 'medium')
                if turn > 1:
                    self.assertEqual(request.session_usage, {'input_tokens': (turn-1)*100})
                return {'status': 'completed', 'artifact': 'candidate', 'metadata': {
                    'thread_id': sid, 'working_directory': str(root),
                    'session_cumulative_usage': {'input_tokens': turn*100}}}
            timing = root / 'timing'; timing.write_text('{}')
            state['artifacts']['timing'] = {'path': str(timing), 'sha256': 'timing-hash'}
            with patch('pakshi.workflow_stages.generate', side_effect=model):
                for number, stage in enumerate(('storyboard', 'code', 'code', 'storyboard', 'code')):
                    attempt = root / f'turn-{number}'; attempt.mkdir()
                    # Reopening the checkpoint must use the registry, even if memory is stale.
                    state['authoring_sessions'] = {}
                    Services().generate(state, stage, attempt)
                    state['attempts'][stage] += 1
            self.assertEqual([r.timeout() for r in calls], [600, 1800, 1800, 600, 1800])
            self.assertEqual(set(state['authoring_sessions']), {'single'})
            self.assertIn('You are the single author', calls[0].instructions)
            self.assertIn('Continue as the single author', calls[1].instructions)
            self.assertIn('You are the single author', calls[3].instructions)
            for call in calls:
                context = json.loads(call.context)
                for excluded in ('docs/animation-plan.md', 'docs/direction.md', 'prompts/explain.txt'):
                    self.assertNotIn(excluded, context.get('guides', {}))
                self.assertNotIn('Measured direction workflow', call.context)
                self.assertNotIn('Keep the animation silent', call.instructions)
            self.assertIn('Current stage instructions:', calls[1].instructions)
            self.assertIn('Current stage instructions:', calls[3].instructions)
            self.assertNotIn('source', json.loads(calls[1].context))
            self.assertIn('runtime_apis', json.loads(calls[1].context))
            self.assertNotIn('runtime_apis', json.loads(calls[2].context))
            self.assertNotIn('runtime_apis', json.loads(calls[4].context))
            self.assertEqual(len(list((root / 'run/workflow/authoring').glob('*.json'))), 1)

    def test_single_session_interrupted_stage_switch_recovers_same_thread(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); note = root / 'note'; note.write_text('source')
            state = initialize(note, root / 'run', single_session=True)
            sid = '11111111-1111-4111-8111-111111111111'
            first = root / 'first'; first.mkdir()
            def model(request, output):
                return {'status': 'completed', 'artifact': 'candidate', 'metadata': {
                    'thread_id': sid, 'working_directory': str(root)}}
            with patch('pakshi.workflow_stages.generate', side_effect=model):
                Services().generate(state, 'storyboard', first)
            timing = root / 'timing'; timing.write_text('{}')
            state['artifacts']['timing'] = {'path': str(timing), 'sha256': 'hash'}
            second = root / 'second'; second.mkdir()
            with patch('pakshi.workflow_stages.generate', side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    Services().generate(state, 'code', second)
            third = root / 'third'; third.mkdir()
            def resumed(request, output):
                self.assertEqual(request.session_id, sid)
                self.assertIsNone(request.session_usage)
                self.assertIn('source', json.loads(request.context))
                self.assertIn('Current stage instructions:', request.instructions)
                return model(request, output)
            with patch('pakshi.workflow_stages.generate', side_effect=resumed):
                Services().generate(state, 'code', third)

    def test_interrupted_call_recovers_identity_without_new_session(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            note = root / 'note.md'; note.write_text('source')
            state = initialize(note, root / 'run', structured_animation=False)
            first = root / 'storyboard-1'; first.mkdir()
            sid = '11111111-1111-4111-8111-111111111111'
            def interrupted(request, output):
                output.mkdir()
                (output / 'events.jsonl').write_text(json.dumps({'type': 'thread.started', 'thread_id': sid}) + '\n')
                raise KeyboardInterrupt
            with patch('pakshi.workflow_stages.generate', side_effect=interrupted):
                with self.assertRaises(KeyboardInterrupt): Services().generate(state, 'storyboard', first)
            state['attempts']['storyboard'] = 1
            second = root / 'storyboard-2'; second.mkdir()
            def resumed(request, output):
                self.assertEqual(request.session_id, sid)
                self.assertEqual(request.reasoning_effort, 'medium')
                return {'status': 'completed', 'artifact': 'ok', 'metadata': {'thread_id': sid, 'working_directory': request.session_directory}}
            with patch('pakshi.workflow_stages.generate', side_effect=resumed):
                Services().generate(json.loads(json.dumps(state)), 'storyboard', second)

    def test_source_hash_repair_resends_authoritative_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); note = root / 'note'; note.write_text('exact source')
            state = initialize(note, root / 'run', structured_animation=False)
            def model(request, output):
                if request.session_id:
                    context = json.loads(request.context)
                    self.assertEqual(context['source'], 'exact source')
                    self.assertIn('sha256', json.loads(context['source_metadata']))
                return {'status': 'completed', 'artifact': 'candidate', 'metadata': {
                    'thread_id': '11111111-1111-4111-8111-111111111111', 'working_directory': str(root)}}
            with patch('pakshi.workflow_stages.generate', side_effect=model):
                for number in (1, 2):
                    attempt = root / f'storyboard-{number}'; attempt.mkdir()
                    Services().generate(state, 'storyboard', attempt)
                    state['attempts']['storyboard'] += 1
                    state['feedback'] = 'source hash mismatch: expected correct hash'
