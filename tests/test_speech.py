"""Measured audio assembly and stale-artifact/render timing checks, without TTS."""
import json
import unittest
import test_storyboard
from test_narration import narrated
from pakshi.speech import assemble, validate_timing, save_pcm, pcm, check_speech_log, digest


class SpeechTests(unittest.TestCase):
    def test_cuda_required_without_cpu_fallback(self):
        from unittest.mock import Mock
        from pakshi.speech import configure_cuda
        torch = Mock()
        torch.cuda.is_available.return_value = False
        with self.assertRaisesRegex(ValueError, 'No CPU fallback'):
            configure_cuda(torch)
        torch.cuda.set_per_process_memory_fraction.assert_not_called()

    def test_cuda_allocator_budget_and_peak_reset(self):
        from unittest.mock import Mock
        from pakshi.speech import configure_cuda
        torch = Mock()
        torch.cuda.is_available.return_value = True
        configure_cuda(torch)
        torch.cuda.set_per_process_memory_fraction.assert_called_once_with(.65)
        torch.cuda.reset_peak_memory_stats.assert_called_once_with()

    def setUp(self):
        self.fixture = test_storyboard.StoryboardTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.run = self.fixture.run
        text = narrated(self.fixture.text)
        beat = text[text.index('### Beat'):text.index('**Closing state')].replace('shop.b0', 'shop.b1')
        self.fixture.path.write_text(text.replace('**Closing state', beat+'**Closing state'))
        self.folder = self.run/'speech'
        self.folder.mkdir()
        for name in ['shop.b0.voice', 'shop.b1.voice']:
            save_pcm(self.folder/f'{name}.wav', b'\x01\x00'*12000)
        self.path = assemble(self.run, self.folder, {'voice':'af_aoede','speed':1})

    def test_measured_clips_and_exact_gap(self):
        manifest, audio = validate_timing(self.run, self.path)
        self.assertEqual(manifest['segments'][1]['start_sample'], 36000)
        self.assertEqual(manifest['total_samples'], 48000)
        self.assertEqual(pcm(audio)[24000:72000], bytes(48000))
        log='\n'.join('PAKSHI_SPEECH '+json.dumps({'id':s['id'],'event':e,'time':s[k]/24000}) for s in manifest['segments'] for e,k in [('start','start_sample'),('end','end_sample')])
        check_speech_log(log,manifest)
        with self.assertRaises(ValueError):
            check_speech_log(log.replace('"time": 1.5','"time": 1.9'),manifest)

    def test_changed_script_settings_clip_and_gap_rejected(self):
        original = self.path.read_text()
        for change in [lambda m:m.update(segment_gap_seconds=.5),
                       lambda m:m['settings'].update(voice='af_heart'),
                       lambda m:m['segments'][1].update(start_sample=12000),
                       lambda m:m['segments'][0].update(text='different')]:
            manifest=json.loads(original); change(manifest)
            self.path.write_text(json.dumps(manifest))
            with self.assertRaises(ValueError): validate_timing(self.run,self.path)
        self.path.write_text(original)
        save_pcm(self.folder/'shop.b0.voice.wav',b'\x02\x00'*12000)
        with self.assertRaises(ValueError): validate_timing(self.run,self.path)

    def test_narrated_render_maps_audio_and_checks_manifest_binding(self):
        from unittest.mock import patch
        import subprocess
        from pakshi.speech import digest
        from pakshi.render import render_run
        (self.run/'scenes.py').write_text(f'SPEECH_MANIFEST_SHA256 = {digest(self.path)!r}\nclass MainScene: pass\n')
        manifest,_ = validate_timing(self.run,self.path)
        def fake(command, **kwargs):
            if 'pakshi.render_frames' in command:
                from pathlib import Path
                media=Path(command[command.index('--media_dir')+1])
                sequence=media/'images/scenes/MainScene'; sequence.mkdir(parents=True)
                for i in range(30): (sequence/f'{i:04d}.png').write_bytes(b'fake')
                for s in manifest['segments']:
                    for event,key in [('start','start_sample'),('end','end_sample')]:
                        kwargs['stdout'].write('PAKSHI_SPEECH '+json.dumps({'id':s['id'],'event':event,'time':s[key]/24000})+'\n')
            elif command[-1].endswith('.mp4'):
                from pathlib import Path
                Path(command[-1]).write_bytes(b'fake')
                self.assertIn('1:a:0',command)
                self.assertNotIn('-an',command)
                self.assertIn('h264_nvenc',command)
            return subprocess.CompletedProcess(command,0)
        with patch('pakshi.render.subprocess.run',side_effect=fake):
            video = render_run(self.run,code_reviewed=True,speech_timing=self.path)
            self.assertTrue(video.exists())
            self.assertTrue(video.with_suffix('.srt').exists())
            self.assertIn('00:00:01,500 --> 00:00:02,000', video.with_suffix('.srt').read_text())
        (self.run/'scenes.py').write_text('class MainScene: pass\n')
        with patch('pakshi.render.subprocess.run') as execute:
            with self.assertRaisesRegex(ValueError,'bind SPEECH_MANIFEST'):
                render_run(self.run,code_reviewed=True,speech_timing=self.path)
            execute.assert_not_called()

    def test_frame_rounding_uses_cumulative_audio_clock(self):
        from types import SimpleNamespace
        from contextlib import redirect_stdout
        from io import StringIO
        from pakshi.speech_timeline import SpeechTimeline
        scene=SimpleNamespace(time=0,camera=SimpleNamespace(frame_rate=15))
        scene.wait=lambda seconds:setattr(scene,'time',scene.time+seconds)
        segments=[{'id':'a.voice','beat_id':'a','start_sample':0,'end_sample':8000,'duration_seconds':1/3},
                  {'id':'b.voice','beat_id':'b','start_sample':32000,'end_sample':40000,'duration_seconds':1/3}]
        with redirect_stdout(StringIO()):
            timeline=SpeechTimeline(scene,segments)
            timeline.begin('a'); timeline.end()
            timeline.begin('b'); timeline.end()
        self.assertAlmostEqual(scene.time,25/15)

    def test_visual_overrun_is_rejected(self):
        from types import SimpleNamespace
        from contextlib import redirect_stdout
        from io import StringIO
        from pakshi.speech_timeline import SpeechTimeline
        scene=SimpleNamespace(time=0,camera=SimpleNamespace(frame_rate=15))
        timeline=SpeechTimeline(scene,[{'id':'a.voice','beat_id':'a','start_sample':0,'end_sample':24000,'duration_seconds':1}])
        with redirect_stdout(StringIO()):timeline.begin('a')
        scene.time=2
        with self.assertRaisesRegex(ValueError,'exceed'):timeline.end()

    def test_sentence_gap_assembly_and_timing(self):
        from pakshi.speech import join_sentences,check_sentences
        pieces=[{'text':'First sentence.','audio':'speech/shop.b0.voice.wav',
                 'audio_sha256':digest(self.folder/'shop.b0.voice.wav'),
                 'data':pcm(self.folder/'shop.b0.voice.wav'),
                 'words':[{'text':'First sentence.','start_sample':100,'end_sample':11000}]},
                {'text':'Second sentence.','audio':'speech/shop.b1.voice.wav',
                 'audio_sha256':digest(self.folder/'shop.b1.voice.wav'),
                 'data':pcm(self.folder/'shop.b1.voice.wav')}]
        audio,sentences=join_sentences(pieces,.75)
        self.assertEqual(sentences[1]['start_sample'],30000)
        self.assertEqual(audio[24000:60000],bytes(36000))
        segment={'sentences':sentences,'text':'First sentence. Second sentence.'}
        check_sentences(self.run,segment,.75,audio)
        self.assertEqual(sentences[0]['words'], pieces[0]['words'])
        sentences[0]['words'][0]['end_sample'] = 13000
        with self.assertRaises(ValueError):check_sentences(self.run,segment,.75,audio)
        sentences[0]['words'][0]['end_sample'] = 11000
        with self.assertRaises(ValueError):check_sentences(self.run,segment,.5,audio)
