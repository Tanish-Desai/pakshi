import unittest
import test_speech
from pakshi.subtitles import export_vtt,timestamp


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
