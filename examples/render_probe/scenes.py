"""Hand-authored renderer diagnostic. No source claims or chapter generation.
Only writes Manim frames. PROBE_VARIANT selects independent workaround parts.
"""
from math import ceil
import os
from manim import MovingCamera, MovingCameraScene, Text, Square, RIGHT, UP, DOWN

VARIANT = int(os.environ.get('PROBE_VARIANT', '0'))

class FreshCamera(MovingCamera):
    def get_cached_cairo_context(self, pixel_array):
        return None

    def cache_cairo_context(self, pixel_array, ctx):
        pass

class MainScene(MovingCameraScene):
    def __init__(self, **kwargs):
        if VARIANT & 4:
            kwargs['camera_class'] = FreshCamera
        super().__init__(**kwargs)

    def get_moving_mobjects(self, *animations):
        if VARIANT & 2:
            return self.get_mobject_family_members()
        return super().get_moving_mobjects(*animations)

    def wait(self, duration=1, **kwargs):
        if not VARIANT & 1:
            return super().wait(duration, **kwargs)
        self.renderer.static_image = None
        self.renderer.update_frame(self, ignore_skipping=True)
        frame = self.renderer.get_frame()
        for _ in range(ceil(duration * self.camera.frame_rate)):
            self.renderer.add_frame(frame.copy())

    def construct(self):
        label = Text('PERSISTENT 123', font='DejaVu Sans', font_size=30).shift(UP * 2)
        box = Square(side_length=1, color='#58D6C7').shift(RIGHT * -2)
        footer = Text('READ THIS DURING THE PAUSE', font='DejaVu Sans', font_size=24).shift(DOWN * 2)
        self.add(label, box, footer)
        self.wait(1)
        self.play(box.animate.shift(RIGHT * 4), run_time=1, rate_func=lambda t: t)
        self.wait(2)
        self.play(self.camera.frame.animate.scale(0.8), run_time=1, rate_func=lambda t: t)
        self.wait(1)
        self.play(self.camera.frame.animate.scale(1.25), run_time=1, rate_func=lambda t: t)
        self.wait(1)
