"""WebVTT sidecars from measured speech, without rendering text in the video."""
from html import escape

from pakshi.speech import RATE, validate_timing


def timestamp(samples):
    milliseconds = round(samples * 1000 / RATE)
    seconds, milliseconds = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours:02}:{minutes:02}:{seconds:02}.{milliseconds:03}'


def export_vtt(run_dir, timing_path, output):
    manifest, _ = validate_timing(run_dir, timing_path)
    lines = ['WEBVTT', '']
    for segment in manifest['segments']:
        # New synthesis records each sentence; old clips have beat-level timing.
        cues = segment.get('sentences') or [segment]
        for cue in cues:
            start = cue['start_sample']
            end = cue['end_sample']
            if 'sentences' in segment:
                start += segment['start_sample']
                end += segment['start_sample']
            lines.extend([f'{timestamp(start)} --> {timestamp(end)}',
                          escape(cue['text'], quote=False), ''])
    with output.open('x', encoding='utf-8') as target:
        target.write('\n'.join(lines) + '\n')
    return output
