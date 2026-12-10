from types import SimpleNamespace
import unittest
from pakshi.render_frames import install_png_repeat_fix


class FrameRepeatTests(unittest.TestCase):
    def test_png_expands_repeat_and_video_passes_through(self):
        class Writer:
            def __init__(self, png):
                self.output_spec = SimpleNamespace(is_image_sequence=png)
                self.frames = []
            def write_frame(self, pixels, *, repeat=1):
                self.frames.append((pixels, repeat))
        install_png_repeat_fix(Writer)
        png = Writer(True)
        pixels = [1, 2, 3]
        png.write_frame(pixels, repeat=30)
        self.assertEqual(len(png.frames), 30)
        self.assertTrue(all(frame == pixels and repeat == 1 for frame, repeat in png.frames))
        pixels[0] = 9
        self.assertEqual(png.frames[0][0][0], 1)
        video = Writer(False)
        video.write_frame(pixels, repeat=30)
        self.assertEqual(len(video.frames), 1)
        self.assertEqual(video.frames[0][1], 30)

class ExportPipelineTests(unittest.TestCase):
    def test_preflight_failure_stops_before_manim(self):
        import subprocess
        from unittest.mock import patch
        from test_render import RenderTests
        from pakshi.render import render_run
        case = RenderTests()
        case.setUp()
        try:
            with patch('pakshi.render.subprocess.run', return_value=subprocess.CompletedProcess([], 1)) as execute:
                with self.assertRaisesRegex(ValueError, 'NVENC preflight'):
                    render_run(case.run, code_reviewed=True)
                self.assertEqual(execute.call_count, 1)
                self.assertIn('h264_nvenc', execute.call_args.args[0])
        finally:
            case.doCleanups()

    def test_stages_use_nvenc_and_retain_pngs(self):
        import subprocess
        from unittest.mock import patch
        from test_render import RenderTests, fake_render_output
        from pakshi.render import render_run
        case = RenderTests()
        case.setUp()
        try:
            def succeed(command, **kwargs):
                fake_render_output(command)
                return subprocess.CompletedProcess(command, 0)
            with patch('pakshi.render.subprocess.run', side_effect=succeed) as execute:
                video = render_run(case.run, code_reviewed=True)
                commands = [call.args[0] for call in execute.call_args_list]
                self.assertEqual(len(commands), 3)
                self.assertIn('h264_nvenc', commands[0])
                self.assertIn('pakshi.render_frames', commands[1])
                self.assertIn('png-sequence', commands[1])
                self.assertIn('h264_nvenc', commands[2])
                self.assertTrue(video.exists())
                self.assertEqual(len(list(video.parent.rglob('*.png'))), 2)
        finally:
            case.doCleanups()
