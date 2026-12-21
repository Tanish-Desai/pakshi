"""Live monitor checks with SQLite and fake stages; no model, speech or render."""
import io
from contextlib import redirect_stdout
from unittest.mock import patch
import json
from pathlib import Path
import tempfile
import threading
import unittest

from pakshi.workflow import initialize, execute
from pakshi.terminal_monitor import TerminalMonitor
from test_graph_workflow import FakeServices


class Output(io.StringIO):
    def __init__(self, ready=None, tty=False):
        super().__init__()
        self.ready = ready
        self.tty = tty
    def isatty(self): return self.tty
    def write(self, text):
        result = super().write(text)
        if self.ready and 'generate_storyboard' in text and '| running' in text:
            self.ready.set()
        return result


class MonitorTests(unittest.TestCase):
    def test_progress_arrives_before_node_finishes_and_lock_stays(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); note = root / 'note.md'; note.write_text('PRIVATE SOURCE')
            run = root / 'run'; initialize(note, run, semantic=False)
            release, ready = threading.Event(), threading.Event()
            output = Output(ready)
            class Slow(FakeServices):
                def generate(self, state, stage, attempt):
                    if not release.wait(5): raise ValueError('test timeout')
                    return super().generate(state, stage, attempt)
            results, errors = [], []
            def work():
                try: results.append(execute(run, 'start', services=Slow(), monitor=True, monitor_output=output))
                except BaseException as error: errors.append(error)
            worker = threading.Thread(target=work)
            worker.start()
            try:
                self.assertTrue(ready.wait(3), output.getvalue())
                self.assertTrue(worker.is_alive())
                self.assertIn('gpt-6-luna/high', output.getvalue())
                self.assertNotIn('Tokens:', output.getvalue())
                with self.assertRaisesRegex(ValueError, 'another workflow process'):
                    execute(run, 'status')
            finally:
                release.set(); worker.join(6)
            self.assertFalse(worker.is_alive())
            self.assertEqual(errors, [])
            self.assertEqual(results[0]['interrupts'][0]['gate'], 'storyboard')
            self.assertIn('Paused: storyboard review', output.getvalue())
            self.assertNotIn('PRIVATE SOURCE', output.getvalue())
            self.assertNotIn('\x1b', output.getvalue())
            payload = results[0]['interrupts'][0]
            decision = {'action': 'request_changes', 'target': 'storyboard', 'reviewer': 'test',
                        'comments': 'revise', 'hashes': {k: v['sha256'] for k, v in payload['artifacts'].items()}}
            other = Output()
            result = execute(run, 'resume', decision, FakeServices(), monitor=True, monitor_output=other)
            self.assertIn('gpt-6-luna/medium', other.getvalue())
            self.assertNotIn('storyboard', result['state']['reviews'])

    def test_blocker_and_tty_cleanup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); note = root / 'note'; note.write_text('source')
            run = root / 'run'; initialize(note, run, semantic=False)
            services = FakeServices(); services.fail = True
            output = Output(tty=True)
            result = execute(run, 'start', services=services, monitor=True, monitor_output=output)
            self.assertEqual(result['interrupts'][0]['kind'], 'blocked')
            self.assertIn('Paused: blocked', output.getvalue())
            self.assertIn('\x1b[2J', output.getvalue())
            monitor = TerminalMonitor(run, Output(tty=True), interval=.01)
            with self.assertRaises(KeyboardInterrupt):
                with monitor: raise KeyboardInterrupt
            self.assertFalse(monitor.thread.is_alive())
            self.assertIn('Stopped: KeyboardInterrupt', monitor.output.getvalue())

    def test_monitor_rejects_nonexecution_actions(self):
        with self.assertRaisesRegex(ValueError, 'start/resume'):
            execute('/unused', 'usage', monitor=True)

    def test_cli_flag_and_default_json_output(self):
        from pakshi.cli import main
        with tempfile.TemporaryDirectory() as folder:
            decision = Path(folder) / 'decision.json'
            decision.write_text('{}')
            for flag in ([], ['--monitor']):
                output = io.StringIO()
                result = {'state': {}, 'next': [], 'interrupts': []}
                with patch('sys.argv', ['pakshi', 'workflow', 'resume', folder, '--decision', str(decision), *flag]), \
                     patch('pakshi.workflow.execute', return_value=result) as execute_call, redirect_stdout(output):
                    main()
                self.assertEqual(execute_call.call_args.kwargs['monitor'], bool(flag))
                if flag:
                    self.assertEqual(output.getvalue(), '')
                else:
                    self.assertEqual(json.loads(output.getvalue()), result)

    def test_live_panel_has_one_current_phase_no_live_tokens(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Output(tty=True)
            with TerminalMonitor(folder, output, interval=10) as monitor:
                event = {'node': 'generate_storyboard', 'stage': 'storyboard', 'phase': 'running',
                         'attempt': 1, 'model': 'gpt-6-luna', 'effort': 'high'}
                monitor.handle(event)
                panel = output.getvalue().rsplit('\x1b[2J', 1)[1]
                self.assertEqual(panel.count('generate_storyboard'), 1)
                self.assertNotIn('Tokens:', panel)
                monitor.handle({**event, 'phase': 'finished'})
                self.assertEqual(len([line for line in monitor.history if 'Tokens:' in line]), 1)
                self.assertIsNone(monitor.current)
                with patch('shutil.get_terminal_size', return_value=(45, 9)):
                    monitor._draw()
                panel = output.getvalue().rsplit('\x1b[2J', 1)[1]
                self.assertTrue(all(len(line) <= 44 for line in panel.splitlines()))
            self.assertIn('\x1b[?1049l', output.getvalue())
