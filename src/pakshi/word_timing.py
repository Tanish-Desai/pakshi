"""Retain Kokoro's predicted word boundaries without loading the speech engine."""
import math
import re

RATE = 24000


def normalized(text):
    return ' '.join(text.split())


def retain_words(outputs, text):
    """Convert result-local token seconds to sentence-local sample offsets."""
    words, cursor, prefix = [], 0, ''
    for result in outputs:
        tokens = result.tokens
        if not tokens:
            raise ValueError('Kokoro did not return word timing tokens')
        source, spans = '', []
        frames = len(result.audio)
        for token in tokens:
            start = len(source)
            source += token.text
            spans.append((start, len(source), token))
            source += token.whitespace or ''
        for match in re.finditer(r'\S+', source):
            timed = [t for a, b, t in spans if a < match.end() and b > match.start()
                     and t.start_ts is not None and t.end_ts is not None]
            if not timed:
                # Standalone punctuation has no sound; include it with its neighbour.
                if any(c.isalnum() for c in match.group()):
                    raise ValueError('Kokoro omitted a spoken word timestamp')
                if words:
                    words[-1]['text'] += ' ' + match.group()
                else:
                    prefix += match.group() + ' '
                continue
            first, last = timed[0].start_ts, timed[-1].end_ts
            if not all(math.isfinite(t) for t in (first, last)):
                raise ValueError('Kokoro returned nonfinite word timestamps')
            # Predicted boundaries can extend into padding beyond the waveform.
            start = min(frames, max(0, round(first * RATE)))
            end = min(frames, max(0, round(last * RATE)))
            words.append({'text': prefix + match.group(), 'start_sample': cursor + start,
                          'end_sample': cursor + end})
            prefix = ''
        cursor += frames
    validate_words(words, text, cursor)
    return words


def validate_words(words, text, frames):
    if not words or normalized(' '.join(w['text'] for w in words)) != normalized(text):
        raise ValueError('word timing text differs from sentence')
    previous = 0
    for word in words:
        start, end = word['start_sample'], word['end_sample']
        if (type(start) is not int or type(end) is not int or
                not previous <= start < end <= frames):
            raise ValueError('word timestamps overlap or exceed sentence audio')
        previous = end
