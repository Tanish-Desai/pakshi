"""External subtitles from measured speech; never burned into the video."""
from html import escape
from pathlib import Path
import textwrap

from pakshi.word_timing import validate_words

from pakshi.speech import RATE, validate_timing


def timestamp(samples):
    milliseconds = round(samples * 1000 / RATE)
    seconds, milliseconds = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f'{hours:02}:{minutes:02}:{seconds:02}.{milliseconds:03}'



LINE_WIDTH = 42


def subtitle_chunks(cue):
    """Use retained words; historical sentence/beat cues remain unchanged."""
    if 'words' not in cue:
        return [cue]
    words = cue['words']
    validate_words(words, cue['text'], cue['end_sample'] - cue['start_sample'])
    chunks, pending = [], []

    def wrapped(group):
        return textwrap.wrap(' '.join(w['text'] for w in group), width=LINE_WIDTH,
                             break_long_words=True, break_on_hyphens=False)

    def emit():
        chunks.append({'text': '\n'.join(wrapped(pending)),
                       'start_sample': cue['start_sample'] + pending[0]['start_sample'],
                       'end_sample': cue['start_sample'] + pending[-1]['end_sample']})

    for word in words:
        if len(wrapped([word])) > 2:
            raise ValueError('a subtitle word exceeds the two-line text budget')
        if pending and len(wrapped(pending + [word])) > 2:
            emit()
            pending = []
        pending.append(word)
        # Prefer a phrase boundary once the entry occupies its second line.
        if len(wrapped(pending)) == 2 and word['text'].endswith((',', ';', ':', '.', '!', '?')):
            emit()
            pending = []
    if pending:
        emit()
    return chunks

def export_subtitles(run_dir, timing_path, output):
    """Select SRT or WebVTT by extension; preserve measured sentence/beat cues."""
    output = Path(output)
    kind = output.suffix.lower()
    if kind not in ('.srt', '.vtt'):
        raise ValueError('subtitle output must end in .srt or .vtt')
    manifest, _ = validate_timing(run_dir, timing_path)
    lines = ['WEBVTT', ''] if kind == '.vtt' else []
    number = 0
    for segment in manifest['segments']:
        cues = [chunk for cue in (segment.get('sentences') or [segment])
                for chunk in subtitle_chunks(cue)]
        for cue in cues:
            start, end = cue['start_sample'], cue['end_sample']
            if 'sentences' in segment:
                start += segment['start_sample']
                end += segment['start_sample']
            number += 1
            first, last = timestamp(start), timestamp(end)
            if kind == '.srt':
                lines.append(str(number))
                first, last = first.replace('.', ','), last.replace('.', ',')
            lines.extend([f'{first} --> {last}', escape(cue['text'], quote=False), ''])
    with output.open('x', encoding='utf-8') as target:
        target.write('\n'.join(lines) + '\n')
    return output


def export_vtt(run_dir, timing_path, output):
    """Backward-compatible WebVTT entry point."""
    if Path(output).suffix.lower() != '.vtt':
        raise ValueError('WebVTT output must end in .vtt')
    return export_subtitles(run_dir, timing_path, output)
