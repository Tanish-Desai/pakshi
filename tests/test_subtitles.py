import unittest
import test_speech
from pakshi.subtitles import export_vtt,timestamp,export_subtitles


class SubtitleTests(unittest.TestCase):
    def test_sidecar_follows_audio_and_leaves_gap_empty(self):
        fixture=test_speech.SpeechTests();fixture.setUp()
        try:
            output=fixture.run/'narration.vtt'
            export_vtt(fixture.run,fixture.path,output)
            text=output.read_text()
            self.assertTrue(text.startswith('WEBVTT\n\n'))
            self.assertIn('00:00:00.000 --> 00:00:00.500',text)
            self.assertIn('00:00:01.500 --> 00:00:02.000',text)
            self.assertEqual(text.count('Compare the middle value.'),2)
            with self.assertRaises(FileExistsError):export_vtt(fixture.run,fixture.path,output)
        finally:fixture.doCleanups()

    def test_timestamp_carries_milliseconds(self):
        self.assertEqual(timestamp(24000*60),'00:01:00.000')
        self.assertEqual(timestamp(24000*3600),'01:00:00.000')

    def test_srt_has_numbered_cues_comma_times_and_refuses_overwrite(self):
        fixture = test_speech.SpeechTests(); fixture.setUp()
        try:
            output = fixture.run / 'MainScene.srt'
            export_subtitles(fixture.run, fixture.path, output)
            text = output.read_text()
            self.assertTrue(text.startswith('1\n00:00:00,000 --> 00:00:00,500\n'))
            self.assertIn('2\n00:00:01,500 --> 00:00:02,000', text)
            self.assertNotIn('WEBVTT', text)
            with self.assertRaises(FileExistsError):
                export_subtitles(fixture.run, fixture.path, output)
            with self.assertRaises(ValueError):
                export_subtitles(fixture.run, fixture.path, output.with_suffix('.txt'))
        finally:
            fixture.doCleanups()

    def test_sentence_offsets_are_absolute_in_both_formats(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        manifest = {'segments': [{'start_sample': 48000, 'end_sample': 96000,
                    'sentences': [{'start_sample': 12000, 'end_sample': 24000,
                                   'text': 'A measured sentence.'}]}]}
        with tempfile.TemporaryDirectory() as folder, \
             patch('pakshi.subtitles.validate_timing', return_value=(manifest, None)):
            for suffix, timing in (('srt', '00:00:02,500 --> 00:00:03,000'),
                                   ('vtt', '00:00:02.500 --> 00:00:03.000')):
                output = Path(folder) / ('MainScene.' + suffix)
                export_subtitles(None, None, output)
                self.assertIn(timing, output.read_text())
