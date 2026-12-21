"""Standard-library checks for helper logs and likely presentation bypasses.

These check declarations/recorded actions, not explanation quality or all pixels.
"""
import ast
import json
import math


def check_log(text):
    events = [json.loads(line.split('PAKSHI_PRESENT ', 1)[1])
              for line in text.splitlines() if line.startswith('PAKSHI_PRESENT ')]
    if not events:
        raise ValueError('no presentation events')
    visible = set()
    pending = None
    previous = -1
    finished = False
    for e in events:
        t, kind = e['time'], e['event']
        if not math.isfinite(t) or t < previous or finished:
            raise ValueError('invalid time order or events after finish')
        previous = t
        if pending:
            expected = pending['event'].replace('_start', '_end')
            if kind != expected:
                raise ValueError('overlapping or incomplete presentation action')
            if kind == 'enter_end':
                if e['id'] != pending['id']:
                    raise ValueError('entrance ID mismatch')
                visible.add(e['id'])
            elif kind == 'reveal_end':
                if e['ids'] != pending['ids']:
                    raise ValueError('batch entrance mismatch')
                visible.update(e['ids'])
            elif kind == 'exit_end':
                if e['ids'] != pending['ids']:
                    raise ValueError('exit IDs mismatch')
                visible.difference_update(e['ids'])
            elif kind == 'camera_end':
                if e['id'] != pending['id']:
                    raise ValueError('camera ID mismatch')
            elif kind == 'read_end' and t - pending['time'] + 1e-5 < pending['minimum']:
                raise ValueError('reading hold shorter than declared minimum')
            pending = None
        elif kind in ('enter_start', 'reveal_start', 'exit_start', 'read_start', 'action_start', 'camera_start'):
            if kind == 'reveal_start' and (not e['ids'] or visible.intersection(e['ids']) or len(set(e['ids'])) != len(e['ids'])):
                raise ValueError('invalid batch entrance')
            if kind == 'enter_start' and (e['id'] in visible or not e['id'] or e['entrance'] not in {'draw', 'fade', 'type'}):
                raise ValueError('invalid entrance')
            if kind == 'exit_start' and (e['exit'] != 'fade' or not e['ids'] or
                    len(set(e['ids'])) != len(e['ids']) or not set(e['ids']) <= visible):
                raise ValueError('invalid exit')
            if kind == 'camera_start' and (not e.get('id') or not set(e.get('targets', [])) <= visible or
                    not math.isfinite(e.get('width', 0)) or e.get('width', 0) <= 0):
                raise ValueError('invalid camera transition')
            if kind == 'read_start' and (not math.isfinite(e['minimum']) or e['minimum'] <= 0):
                raise ValueError('invalid reading duration')
            pending = e
        elif kind == 'finish':
            if visible:
                raise ValueError('entities remain at finish')
            finished = True
        else:
            raise ValueError('unexpected presentation event')
    if pending or not finished:
        raise ValueError('incomplete presentation log')
    return {'events': len(events), 'status': 'passed'}


def audit_code(code):
    """Return review findings, not a security verdict or proof of compliance."""
    findings = []
    for node in ast.walk(ast.parse(code)):
        if not isinstance(node, ast.Call):
            continue
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, 'attr', '')
        if name in {'Uncreate', 'Unwrite', 'RemoveTextLetterByLetter'}:
            findings.append((node.lineno, 'reverse-draw exit: use dismiss'))
        if isinstance(node.func, ast.Attribute):
            receiver = ast.unparse(node.func.value)
            if receiver in {'self', 'scene', 'self.scene'} and name in {'play', 'add', 'remove', 'clear', 'wait'}:
                findings.append((node.lineno, 'direct scene operation: review helper bypass'))
    return sorted(findings)


def review_windows(text, changed_prefixes=(), padding=0.3):
    """Select entrance/exit clips; keep full-timeline continuity anchors.

    IDs should start with a scene ID. Filtering affects visual samples only;
    check_log still checks the entire run. Clips must be watched, not just stills.
    """
    check_log(text)
    events = [json.loads(line.split('PAKSHI_PRESENT ', 1)[1])
              for line in text.splitlines() if line.startswith('PAKSHI_PRESENT ')]
    clips = []
    for start, end in zip(events, events[1:]):
        if start['event'] not in {'enter_start', 'exit_start', 'camera_start'}:
            continue
        ids = [start['id']] if 'id' in start else start['ids']
        if changed_prefixes and not any(i.startswith(p) for i in ids for p in changed_prefixes):
            continue
        clips.append({'ids': ids, 'start': max(0, start['time'] - padding),
                      'end': min(events[-1]['time'], end['time'] + padding)})
    return {'transition_clips': clips,
            'continuity_seconds': [round(events[-1]['time'] * f, 3) for f in (0, .25, .5, .75, 1)],
            'note': 'Review clips plus a whole-video continuity/playback pass; anchors alone are insufficient.'}


def check_duration(text, video_seconds, frame_rate):
    check_log(text)
    events = [json.loads(line.split('PAKSHI_PRESENT ', 1)[1])
              for line in text.splitlines() if line.startswith('PAKSHI_PRESENT ')]
    # Helper timestamps use the scene's absolute clock, including initial pauses.
    expected = events[-1]['time']
    if not math.isfinite(video_seconds) or frame_rate <= 0 or abs(video_seconds - expected) > 1 / frame_rate + 1e-5:
        raise ValueError('video duration differs from the helper timeline; check omitted hold frames')
    return {'video_seconds': video_seconds, 'timeline_seconds': expected, 'status': 'passed'}


if __name__ == '__main__':
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('log', type=Path)
    parser.add_argument('--code', type=Path)
    parser.add_argument('--video', type=Path)
    parser.add_argument('--changed-prefix', action='append', default=[])
    args = parser.parse_args()
    log = args.log.read_text()
    result = {'checks': check_log(log), 'review': review_windows(log, args.changed_prefix)}
    if args.code:
        result['code_findings'] = audit_code(args.code.read_text())
    if args.video:
        import subprocess
        from fractions import Fraction
        probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
            '-show_entries', 'stream=duration,r_frame_rate', '-of', 'json', str(args.video)],
            capture_output=True, text=True, check=True)
        stream = json.loads(probe.stdout)['streams'][0]
        result['video_duration'] = check_duration(log, float(stream['duration']), float(Fraction(stream['r_frame_rate'])))
    print(json.dumps(result, indent=2))


def check_runtime_calls(tree):
    """Reject known mistakes on inferred helper instances without executing scene code."""
    from pakshi.speech_timeline import SpeechTimeline
    from pathlib import Path
    # Parsing the helper avoids loading Manim in the unguarded workflow process.
    source = Path(__file__).with_name('presentation.py').read_text()
    methods = {cls.name: {fn.name for fn in cls.body if isinstance(fn, ast.FunctionDef)}
               for cls in ast.parse(source).body if isinstance(cls, ast.ClassDef)}
    methods['SpeechTimeline'] = set(dir(SpeechTimeline))
    known = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
            call = node.value.func
            for target in node.targets:
                if isinstance(target, ast.Name) and isinstance(call, ast.Name):
                    known[target.id] = call.id
    errors = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Store):
            base = node.value
            while isinstance(base, ast.Subscript):
                base = base.value
            if isinstance(base, ast.Name) and known.get(base.id) == 'ArrayView':
                errors.append(f'line {node.lineno}: use ArrayView.swap to preserve slot bookkeeping')
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        receiver = node.func.value
        kind = known.get(receiver.id) if isinstance(receiver, ast.Name) else None
        name = node.func.attr
        if kind in ('Presentation', 'SpeechTimeline') and name not in methods[kind]:
            errors.append(f'line {node.lineno}: {kind} has no {name} method')
        if name == 'set_text':
            errors.append(f'line {node.lineno}: replace set_text with Transform to a new Text')
    if errors:
        raise ValueError('\n'.join(errors[:12]))
