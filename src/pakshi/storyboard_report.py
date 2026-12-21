"""Summarize source-linked storyboard explanation choices; not a quality verdict."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

from pakshi.source import load_source

CHOICES = ('mechanism', 'relationship', 'comparison', 'text', 'transition')


def _field(block, label):
    matches = re.findall(r'^- \*\*' + re.escape(label) + r':\*\*[ \t]*(.*(?:\n[ \t]+[^\n]+)*)', block, re.M)
    if len(matches) != 1 or not matches[0].strip():
        raise ValueError(f'expected one nonempty {label} field per beat')
    return ' '.join(matches[0].split())


def summarize(text):
    version = re.search(r'^- \*\*Format:\*\* `?(storyboard-v[23])`?\s*$', text, re.M)
    if not version:
        raise ValueError('expected storyboard-v2 or storyboard-v3; keep historical v1 records unchanged')
    narrated = version[1] == 'storyboard-v3'
    segments = []
    scenes = re.findall(r'^## Scene ([\w-]+) — ', text, re.M)
    if not scenes or len(scenes) != len(set(scenes)):
        raise ValueError('expected unique scene IDs')
    beats = []
    current_scene = None
    # Limit each block to the next heading; fields in a later scene cannot fill
    # a missing field in this beat.
    headings = list(re.finditer(r'^#{2,3} [^\n]+', text, re.M))
    for i, heading in enumerate(headings):
        title = heading.group()
        scene = re.match(r'## Scene ([\w-]+) — ', title)
        if scene:
            current_scene = scene[1]
        beat = re.fullmatch(r'### Beat ([\w-]+\.[\w.-]+)', title)
        if not beat:
            continue
        block = text[heading.end():headings[i+1].start() if i+1 < len(headings) else len(text)]
        name = beat[1]
        if name.split('.')[0] != current_scene or any(b['id'] == name for b in beats):
            raise ValueError('beat IDs must be unique and belong to their enclosing scene')
        for label in ('Intent / evidence', 'Before', 'After', 'Sequence', 'Visual evidence') + (() if narrated else ('Caption',)):
            _field(block, label)
        choice, separator, reason = _field(block, 'Choice').partition(' — ')
        if choice not in CHOICES or not separator or not reason.strip():
            raise ValueError('Choice requires a known form, em dash and reason')
        if narrated:
            if re.search(r'^- \*\*(?:Estimated seconds|Pause intent|Pause seconds):', block, re.M):
                raise ValueError('narrated beats use measured audio and the fixed gap, not duration/pause fields')
            segment_id = _field(block, 'Narration ID')
            if not re.fullmatch(re.escape(name) + r'\.[\w-]+', segment_id):
                raise ValueError('Narration ID must be prefixed by its beat ID')
            spoken = _field(block, 'Narration')
            cue = _field(block, 'Visual cue')
            segments.append({'id': segment_id, 'scene_id': current_scene, 'beat_id': name,
                             'text': spoken, 'visual_cue': cue,
                             'evidence': _field(block, 'Intent / evidence')})
            seconds = None
        else:
            try:
                seconds = float(_field(block, 'Estimated seconds'))
            except ValueError as error:
                raise ValueError('Estimated seconds must be a positive finite number') from error
            if not math.isfinite(seconds) or seconds <= 0:
                raise ValueError('Estimated seconds must be a positive finite number')
        beats.append({'id': name, 'choice': choice, 'seconds': seconds, 'reason': reason})
    if not beats or any(not any(b['id'].startswith(s + '.') for b in beats) for s in scenes):
        raise ValueError('each scene needs at least one beat')
    if narrated:
        return {'format': version[1], 'timing_status': 'awaiting_audio',
                'segment_gap_seconds': 1.0, 'estimated_total_seconds': None,
                'timeline': beats, 'narration': segments,
                'interpretation': 'Script structure only; generate and measure audio before timing/code generation. One second between segments, including scene boundaries, with no leading/trailing gap.'}
    totals = {choice: sum(b['seconds'] for b in beats if b['choice'] == choice) for choice in CHOICES}
    longest, run = [], []
    for beat in beats:
        run = run + [beat] if beat['choice'] in {'text', 'comparison'} else []
        if sum(b['seconds'] for b in run) > sum(b['seconds'] for b in longest):
            longest = run.copy()
    return {'estimated_total_seconds': sum(totals.values()), 'seconds_by_choice': totals,
            'text_only_seconds': totals['text'], 'text_and_comparison_seconds': totals['text'] + totals['comparison'],
            'longest_consecutive_text_or_comparison': {
                'beats': [b['id'] for b in longest], 'seconds': sum(b['seconds'] for b in longest)},
            'timeline': beats,
            'interpretation': 'Declared estimates only. No quota, threshold or quality pass; review missed mechanisms, decorative motion and source support. Transitions/other forms break consecutive runs.'}


def report_file(path):
    text = path.read_text(encoding='utf-8')
    metadata = load_source(path.parent)
    fields = re.findall(r'^- \*\*Source SHA-256:\*\*[ \t]*(.*)$', text, re.M)
    value = re.fullmatch(r'(`?)([0-9a-f]{64})\1', fields[0].strip()) if len(fields) == 1 else None
    if value is None:
        raise ValueError('expected exactly one Source SHA-256 field containing 64 lowercase hex digits '
                         '(plain or enclosed in matching backticks); expected value: ' + metadata['sha256'])
    if value[2] != metadata['sha256']:
        raise ValueError('storyboard source hash mismatch: expected ' + metadata['sha256'] + ', found ' + value[2])
    return {**summarize(text), 'source_sha256': metadata['sha256'],
            'storyboard_sha256': hashlib.sha256(path.read_bytes()).hexdigest()}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('storyboard', type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(report_file(args.storyboard), indent=2))
    except (ValueError, OSError) as error:
        parser.exit(2, str(error) + '\n')
