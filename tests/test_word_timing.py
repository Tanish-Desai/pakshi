import unittest
from types import SimpleNamespace as NS

from pakshi.word_timing import retain_words, validate_words
from pakshi.subtitles import subtitle_chunks


def token(text, start, end, whitespace=' '):
    return NS(text=text, start_ts=start, end_ts=end, whitespace=whitespace)


class WordTimingTests(unittest.TestCase):
    def test_multiple_outputs_keep_offsets_and_punctuation(self):
        outputs = [NS(audio=range(24000), tokens=[token('Hello', .1, .4, ''),
                    token(',', None, None)]),
                   NS(audio=range(24000), tokens=[token('world.', .2, .8)])]
        words = retain_words(outputs, 'Hello, world.')
        self.assertEqual(words, [dict(text='Hello,', start_sample=2400, end_sample=9600),
                                dict(text='world.', start_sample=28800, end_sample=43200)])

    def test_untimed_leading_punctuation_is_preserved(self):
        words = retain_words([NS(audio=range(24000), tokens=[
            token('—', None, None), token('Hello', .1, .5)])], '— Hello')
        self.assertEqual(words[0]['text'], '— Hello')
        self.assertEqual(words[0]['start_sample'], 2400)

    def test_bad_timings_and_missing_text_rejected(self):
        for tokens in ([token('Hello', .4, .2)], [token('Hello', None, None)],
                       [token('Hello', float('nan'), .5)],
                       [token('Hello', .1, .5), token('world', .4, .9)]):
            with self.assertRaises(ValueError):
                retain_words([NS(audio=range(24000), tokens=tokens)],
                             ' '.join(t.text for t in tokens))
        with self.assertRaises(ValueError):
            validate_words([dict(text='changed', start_sample=0, end_sample=1)], 'original', 2)

    def test_chunks_preserve_text_boundaries_and_two_lines(self):
        text = ('These measured words explain a long sentence with enough detail to '
                'require several separate subtitle entries, while keeping the original order.')
        words = [dict(text=w, start_sample=i*2400, end_sample=i*2400+1800)
                 for i, w in enumerate(text.split())]
        cue = dict(text=text, words=words, start_sample=12000,
                   end_sample=12000+len(words)*2400)
        chunks = subtitle_chunks(cue)
        self.assertGreater(len(chunks), 1)
        self.assertEqual(' '.join(' '.join(c['text'].split()) for c in chunks), text)
        for c in chunks:
            self.assertLessEqual(len(c['text'].splitlines()), 2)
            self.assertTrue(all(len(line) <= 42 for line in c['text'].splitlines()))
        self.assertEqual(chunks[0]['start_sample'], 12000)
        self.assertEqual(chunks[-1]['end_sample'], 12000+words[-1]['end_sample'])
        for a,b in zip(chunks,chunks[1:]):
            self.assertLessEqual(a['end_sample'], b['start_sample'])

    def test_export_adds_sentence_and_segment_offsets(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from pakshi.subtitles import export_subtitles
        cue = dict(text='Hello world.', start_sample=12000, end_sample=36000,
                   words=[dict(text='Hello', start_sample=2400, end_sample=9600),
                          dict(text='world.', start_sample=12000, end_sample=21600)])
        manifest = dict(segments=[dict(start_sample=48000, sentences=[cue])])
        with tempfile.TemporaryDirectory() as folder, patch(
                'pakshi.subtitles.validate_timing', return_value=(manifest, None)):
            for suffix, separator in [('srt', ','), ('vtt', '.')]:
                path = Path(folder)/('subs.'+suffix)
                export_subtitles(None, None, path)
                self.assertIn(f'00:00:02{separator}600 --> 00:00:03{separator}400', path.read_text())

    def test_historical_cue_is_unchanged(self):
        cue = dict(text='Old recording.', start_sample=0, end_sample=24000)
        self.assertEqual(subtitle_chunks(cue), [cue])
