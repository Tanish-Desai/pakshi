"""Hand-authored synthetic helper check, not an LLM chapter workflow result."""
from math import ceil
from manim import Scene, Rectangle, Text
from pakshi.presentation import Presentation, Comparison


class MainScene(Scene):
    def wait(self, duration=1):
        # Existing PNG-export workaround: the normal frozen Wait path does not
        # repeat PNG frames on this installation. This is not a helper feature.
        if not self.renderer.file_writer.output_spec.is_image_sequence:
            raise ValueError('Export this verification sample as a PNG sequence')
        self.renderer.static_image = None
        self.renderer.update_frame(self, ignore_skipping=True)
        frame = self.renderer.get_frame()
        for _ in range(ceil(duration * self.camera.frame_rate)):
            self.renderer.add_frame(frame.copy())

    def construct(self):
        p = Presentation(self)
        title = Text('Presentation helper check', font_size=30).move_to([0, 3.1, 0])
        p.present(title, 'intro.title')
        shape = Rectangle(width=2, height=1)
        p.present(shape, 'intro.boundary', entrance='draw')
        p.read_hold(1)
        p.action(shape.animate.shift([2, 0, 0]))
        p.dismiss('intro.boundary')
        table = Comparison(p, 'compare')
        table.headers('First option', 'Second option')
        p.read_hold(1.5)
        table.row('First property', 'Other property', read_seconds=2)
        table.row('Second property', 'Another property', read_seconds=2)
        table.dismiss()
        p.dismiss('intro.title')
        p.finish()
