"""Synthetic CLI subprocesses test the adapter, not model generation quality."""
import json
from pathlib import Path
import tempfile
import threading
import os
import unittest

from pakshi.codex_cli import Request, generate


FAKE = '''#!/usr/bin/env python3
import json, os, pathlib, signal, subprocess, sys, time
if '--version' in sys.argv:
    print('codex-cli synthetic'); sys.exit()
mode = MODE
out = pathlib.Path(sys.argv[sys.argv.index('--output-last-message') + 1])
assert 'OPENAI_API_KEY' not in os.environ
if mode == 'slow_input': time.sleep(.3)
prompt = sys.stdin.read()
if mode == 'slow_input': assert len(prompt) > 100000 and 'ENDMARK' in prompt
assert 'CONTEXT JSON:' in prompt
if mode == 'child':
    child = subprocess.Popen([sys.executable, '-c', 'import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(30)'])
    out.with_name('child.pid').write_text(str(child.pid))
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    time.sleep(30)
if mode == 'timeout':
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    time.sleep(30)
if mode == 'missing': sys.exit()
if mode == 'nonzero': sys.exit(9)
print(json.dumps({'type': 'thread.started', 'thread_id': '11111111-1111-4111-8111-111111111111'}))
if mode == 'failed': print(json.dumps({'type': 'turn.failed'}))
if mode == 'tool': print(json.dumps({'type': 'item.started', 'item': {'type': 'command_execution'}}))
if mode == 'event': print('not-json')
if mode == 'warning': print(json.dumps({'type': 'item.completed', 'item': {'type': 'error', 'message': 'Code Mode is unavailable because code-mode host is disabled.'}}))
if mode == 'modelwarning': print(json.dumps({'type': 'item.completed', 'item': {'type': 'error', 'message': 'This session was recorded with model `gpt-6.1-sol` but is resuming with `gpt-6-luna`. Consider switching back to `gpt-6.1-sol` as it may affect Codex performance.'}}))
if mode == 'erroritem': print(json.dumps({'type': 'item.completed', 'item': {'type': 'error', 'message': 'something failed'}}))
print(json.dumps({'type': 'turn.completed', 'usage': {'input_tokens': 17 if 'resume' in sys.argv else 10}}))
value = {'status': 'completed', 'artifact': 'hello', 'issues': []}
if mode == 'needs': value = {'status': 'needs_input', 'artifact': '', 'issues': ['supply a source']}
if mode == 'empty': value['artifact'] = ''
if mode == 'extra': value['unexpected'] = True
if mode != 'noresponse': out.write_text('broken' if mode == 'malformed' else json.dumps(value))
'''


class CodexTests(unittest.TestCase):
    def run_fake(self, root, mode='success', timeout=2, cancel=None):
        fake = root / 'fake-codex'
        fake.write_text(FAKE.replace('MODE', repr(mode)))
        fake.chmod(0o700)
        return generate(Request('test', 'probe', 'Return hello', 'source text', 'gpt-6.1-sol',
                                timeout_seconds=timeout), root / 'attempt', executable=str(fake), cancel=cancel)

    def test_success_retains_bindings_and_restricted_command(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            result = self.run_fake(root)
            self.assertEqual(result['status'], 'completed')
            self.assertEqual(result['artifact'], 'hello')
            self.assertEqual(result['metadata']['usage']['input_tokens'], 10)
            self.assertIsNone(result['metadata']['reported_model'])
            command = json.loads((root / 'attempt/command.json').read_text())
            self.assertIn('--ignore-user-config', command)
            self.assertIn('read-only', command)
            self.assertIn('shell_tool', command)
            self.assertIn('web_search="disabled"', command)
            self.assertIn('prompt.txt', result['records'])
            self.assertEqual(len(result['records']['prompt.txt']['sha256']), 64)
            self.assertFalse(Path(command[command.index('-C') + 1]).exists())
            with self.assertRaises(FileExistsError): self.run_fake(root)

    def test_response_and_invocation_failures(self):
        for mode in ('missing', 'noresponse', 'nonzero', 'failed', 'tool', 'event', 'empty', 'extra', 'malformed', 'erroritem'):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as folder:
                result = self.run_fake(Path(folder), mode)
                self.assertEqual(result['status'], 'failed')
                self.assertIsNone(result['artifact'])
                self.assertIsNotNone(result['failure'])

    def test_known_cli_warning_is_retained(self):
        with tempfile.TemporaryDirectory() as folder:
            result = self.run_fake(Path(folder), 'warning')
            self.assertEqual(result['status'], 'completed')
            self.assertEqual(len(result['metadata']['diagnostics']), 1)

    def test_large_prompt_with_delayed_stdin_reader(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            fake = root / 'fake-codex'
            fake.write_text(FAKE.replace('MODE', repr('slow_input')))
            fake.chmod(0o700)
            result = generate(Request('slow', 'probe', 'Return hello', 'x' * 150000 + 'ENDMARK',
                                      'gpt-6.1-sol', timeout_seconds=2), root / 'attempt', executable=str(fake))
            self.assertEqual(result['status'], 'completed')

    def test_persistent_creation_and_explicit_resume(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            fake = root / 'fake-codex'
            fake.write_text(FAKE.replace('MODE', repr('success')))
            fake.chmod(0o700)
            work = root / 'workspace'
            work.mkdir()
            first = generate(Request('first', 'probe', 'Return hello', '', 'gpt-6.1-sol',
                                     persist_session=True, session_directory=str(work)),
                             root / 'first', executable=str(fake))
            session_id = first['metadata']['thread_id']
            second = generate(Request('second', 'repair', 'Revise it', 'Only feedback', 'gpt-6.1-sol',
                                      reasoning_effort='low', persist_session=True, session_id=session_id,
                                      session_directory=str(work), session_usage=first['metadata']['session_cumulative_usage']), root / 'second', executable=str(fake))
            self.assertEqual(second['status'], 'completed')
            self.assertTrue(work.exists())
            self.assertEqual(second['metadata']['usage']['input_tokens'], 7)
            self.assertEqual(second['metadata']['session_cumulative_usage']['input_tokens'], 17)
            for name in ('first', 'second'):
                command = json.loads((root / name / 'command.json').read_text())
                self.assertNotIn('--ephemeral', command)
                self.assertIn('read-only', command)
            command = json.loads((root / 'second/command.json').read_text())
            self.assertEqual(command[-3:], ['resume', session_id, '-'])
            self.assertIn('model_reasoning_effort="low"', command)

    def test_model_switch_warning_is_diagnostic_not_failure(self):
        with tempfile.TemporaryDirectory() as folder:
            result = self.run_fake(Path(folder), 'modelwarning')
            self.assertEqual(result['status'], 'completed')
            self.assertEqual(len(result['metadata']['diagnostics']), 1)

    def test_needs_input(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(self.run_fake(Path(folder), 'needs')['status'], 'needs_input')

    def test_timeout_and_cancellation(self):
        for cancel in (None, threading.Event()):
            if cancel is not None: cancel.set()
            with self.subTest(cancel=cancel is not None), tempfile.TemporaryDirectory() as folder:
                result = self.run_fake(Path(folder), 'timeout', timeout=0.2, cancel=cancel)
                self.assertEqual(result['failure']['category'], 'timeout' if cancel is None else 'cancelled')
                self.assertIsNotNone(result['metadata']['exit_code'])
                self.assertTrue((Path(folder) / 'attempt/result.json').exists())

    def test_cancellation_stops_descendants(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            cancel = threading.Event()
            timer = threading.Timer(0.5, cancel.set)
            timer.start()
            try:
                result = self.run_fake(root, 'child', timeout=10, cancel=cancel)
            finally:
                timer.cancel()
                timer.join()
            self.assertEqual(result['failure']['category'], 'cancelled')
            pid = int((root / 'attempt/child.pid').read_text())
            # An orphan zombie awaiting init reaping has stopped executing too.
            stat = Path(f'/proc/{pid}/stat')
            if stat.exists():
                self.assertEqual(stat.read_text().split(') ')[1].split()[0], 'Z')

    def test_missing_executable_and_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            request = Request('test', 'probe', 'hello', '', 'gpt-6.1-sol')
            result = generate(request, root / 'attempt', executable=str(root / 'missing'))
            self.assertEqual(result['failure']['category'], 'preflight')
            for timeout in (-1, float('nan'), True):
                with self.assertRaises(ValueError):
                    generate(Request('test', 'probe', 'hello', '', 'gpt-6.1-sol', timeout_seconds=timeout), root / 'invalid')
            self.assertFalse((root / 'invalid').exists())


if __name__ == '__main__': unittest.main()
