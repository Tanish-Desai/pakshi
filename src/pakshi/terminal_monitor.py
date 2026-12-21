"""Resize-safe active phase panel; completed phases get their details once."""
import json
import shutil
import sys
import threading
import time
from pakshi.usage import report


def clean(value):
    return ''.join(char if char.isprintable() else ' ' for char in str(value))


class TerminalMonitor:
    def __init__(self, run, output=None, interval=0.25):
        self.run = run
        self.output = output if output is not None else sys.stderr
        self.interval = interval
        self.tty = self.output.isatty()
        self.lock = threading.Lock()
        self.stop = threading.Event()
        self.current = None
        self.started = time.monotonic()
        self.node_started = self.started
        self.thread = None
        self.history = []
        self.summary = []

    def __enter__(self):
        if self.tty:
            self.output.write('\x1b[?1049h')  # preserve the caller's terminal/scrollback
        else:
            self.output.write(f'Pakshi | {clean(self.run)}\n')
        self.output.flush()
        if self.tty:
            self.thread = threading.Thread(target=self._refresh, daemon=True)
            self.thread.start()
        return self

    def _identity(self, event):
        text = event['node']
        if event.get('attempt') is not None:
            text += f" | attempt {event['attempt']}"
        if event.get('model'):
            text += f" | {event['model']}/{event['effort']}"
        return clean(text)

    def _active(self):
        if self.current is None:
            return []
        return [self._identity(self.current) + ' | running',
                f'Elapsed: {time.monotonic()-self.node_started:.1f}s']

    def _draw(self):
        if not self.tty:
            return
        width, height = shutil.get_terminal_size(fallback=(120, 24))
        active = self._active()
        room = max(0, height - len(active) - len(self.summary) - 6)
        previous = self.history[-room:] if room else []
        hidden = len(self.history) - len(previous)
        lines = [f'Pakshi | {clean(self.run)}', 'Completed phases:']
        if hidden:
            lines.append(f'({hidden} earlier lines hidden; full transcript printed on exit)')
        lines += previous
        if active:
            lines += ['', 'Current phase:', *active]
        lines += self.summary
        self.output.write('\x1b[H\x1b[2J' + '\n'.join(clean(line)[:max(1, width-1)] for line in lines[:max(1,height-1)]))
        self.output.flush()

    def _refresh(self):
        while not self.stop.wait(self.interval):
            with self.lock:
                if self.stop.is_set(): return
                self._draw()

    def _completed_lines(self, event):
        lines = [self._identity(event) + f" | {event['phase']} | {time.monotonic()-self.node_started:.1f}s"]
        if event.get('model'):
            attempt = f"{event['stage']}-{event['attempt']:03d}"
            row = next((row for row in report(self.run)['attempts'] if row['attempt'] == attempt), None)
            if row and row.get('selected_model') and row['selected_model'] != event['model']:
                lines.append('  Used model: ' + clean(row['selected_model']))
            usage = row['usage'] if row else {}
            def value(key):
                n = usage.get(key)
                return f'{n:,}' if n is not None else 'unknown'
            lines.append(f"  Tokens: input {value('input_tokens')} | cached {value('cached_input_tokens')} | output {value('output_tokens')}")
        if event.get('message'):
            lines.append('  Reason: ' + clean(event['message']))
        return lines

    def handle(self, event):
        with self.lock:
            if event['phase'] == 'running':
                self.current = dict(event)
                self.node_started = time.monotonic()
                if not self.tty:
                    self.output.write(self._identity(event) + ' | running\n')
            else:
                # Review/blocker pauses are shown by finish, not duplicated here.
                if not event['node'].startswith('review_') and event['node'] != 'resolve_blocker':
                    lines = self._completed_lines(event)
                    self.history += lines
                    if not self.tty: self.output.write('\n'.join(lines) + '\n')
                self.current = None
            self._draw()
            self.output.flush()

    def finish(self, result):
        with self.lock:
            pauses = result['interrupts']
            if pauses:
                pause = pauses[0]
                status = 'Paused: ' + (pause.get('gate', '') + ' review' if pause['kind'] == 'review' else 'blocked')
                message = pause.get('message')
                if message:
                    try:
                        detail = json.loads(message)
                        message = '; '.join(detail.get('issues') or []) or str(detail.get('failure') or message)
                    except (ValueError, TypeError): pass
                    status += ' | ' + clean(message)
            else:
                status = 'Finished: ' + result['state'].get('completion', {}).get('status', 'complete')
            self.current = None
            self.summary = [clean(status)]
            if pauses and 'advice' in pause:
                advice = pause['advice']
                status = clean(advice['status'])
                path = pause['artifacts'][pause['gate'] + '_critique']['path']
                self.summary.append(f'Model advice: {status} | {clean(path)}')
            for name in ('storyboard', 'code', 'video'):
                ref = result['state'].get('artifacts', {}).get(name)
                if ref: self.summary.append(f'{name}: {clean(ref["path"])}')
            self.summary.append(f'Usage: {clean(self.run)}/workflow/usage.json')
            if not self.tty: self.output.write('\n'.join(self.summary) + '\n')
            self.stop.set()
            self.output.flush()

    def __exit__(self, kind, value, traceback):
        self.stop.set()
        if self.thread: self.thread.join()
        if kind is not None: self.summary.append(f'Stopped: {clean(kind.__name__)}')
        if self.tty:
            self.output.write('\x1b[?1049l')
            # One durable completed-phase transcript, no repeated running snapshots.
            self.output.write(f'Pakshi | {clean(self.run)}\n' + '\n'.join(self.history + self.summary) + '\n')
        elif kind is not None: self.output.write(self.summary[-1] + '\n')
        self.output.flush()
