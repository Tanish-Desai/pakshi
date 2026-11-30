"""Hand-authored installation check, not a chapter explanation."""

from manim import BLUE, RIGHT, Circle, Create, FadeIn, Scene, Text, Transform


class MainScene(Scene):
    def construct(self):
        # Scene setup, source lines 1–5; events appear, move, finish.
        title = Text("Pakshi setup test", font_size=42).move_to([0, 2, 0])
        caption = Text("Hand-authored installation check", font_size=25).move_to([0, -2, 0])
        dot = Circle(radius=0.6, color=BLUE).set_fill(BLUE, opacity=0.6)
        self.play(FadeIn(title), FadeIn(caption), Create(dot), run_time=1)
        self.wait(1)
        self.play(dot.animate.shift(2 * RIGHT), run_time=1)
        self.play(Transform(title, Text("Rendering works", font_size=42).move_to([0, 2, 0])), run_time=1)
        self.wait(1)
