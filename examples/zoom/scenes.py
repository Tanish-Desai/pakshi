"""Hand-authored graph/table camera check; no LLM chapter generation claimed."""
from math import ceil
from manim import MovingCameraScene, MovingCamera, VGroup, Text, Rectangle, Axes, Dot, Transform
from pakshi.presentation import Presentation
from pakshi.camera import CameraViews


class FreshMovingCamera(MovingCamera):
    # Continued S-012 full-redraw workaround, separate from camera helpers.
    def get_cached_cairo_context(self, pixel_array):
        return None

    def cache_cairo_context(self, pixel_array, ctx):
        pass


class MainScene(MovingCameraScene):
    def __init__(self, **kwargs):
        super().__init__(camera_class=FreshMovingCamera, **kwargs)

    def get_moving_mobjects(self, *animations):
        return self.get_mobject_family_members()

    def wait(self, duration=1):
        if not self.renderer.file_writer.output_spec.is_image_sequence:
            raise ValueError('Use PNG export and NVENC encoding')
        self.renderer.static_image = None
        self.renderer.update_frame(self, ignore_skipping=True)
        frame = self.renderer.get_frame()
        for _ in range(ceil(duration * self.camera.frame_rate)):
            self.renderer.add_frame(frame.copy())

    def construct(self):
        p = Presentation(self)
        camera = CameraViews(p)
        camera.remember('overview')
        title = Text('A graph and its values', font_size=30).move_to([0, 3.2, 0])
        axes = Axes(x_range=[0, 3, 1], y_range=[0, 7, 1], x_length=5, y_length=4,
                    axis_config={'include_tip': False}).move_to([-3, 0, 0])
        formula = Text('y = 2x', font_size=26).move_to([-3, 2.5, 0])
        graph = axes.plot(lambda x: 2*x, x_range=[0, 3], color='#58D6C7')
        dot = Dot(axes.c2p(1, 2), color='#FFCC70')
        table = VGroup(Rectangle(width=3.6, height=3.1, color='#71819A').move_to([3.3, .3, 0]),
                       Text('Input     Output', font_size=24).move_to([3.3, 1.4, 0]))
        rows = [Text(f'{x}             {2*x}', font_size=25).move_to([3.3, .65-i*.65, 0]) for i,x in enumerate([1,2,3])]
        p.present(title, 'demo.title')
        p.present(axes, 'demo.axes', entrance='draw')
        p.present(formula, 'demo.formula')
        p.present(graph, 'demo.graph', entrance='draw')
        p.present(dot, 'demo.dot')
        p.present(table, 'demo.table')
        for i,row in enumerate(rows):
            p.present(row, f'demo.row{i}', entrance='type')
        p.read_hold(2)
        p.action(dot.animate.move_to(axes.c2p(2,4)), seconds=1)
        p.read_hold(1)
        p.dismiss('demo.title')  # deliberate sample choice; camera does no cleanup
        camera.focus('demo.table', 'demo.row0', 'demo.row1', 'demo.row2', transition_id='demo.focus', padding=.65)
        p.read_hold(1)
        highlight = Rectangle(width=3.1, height=.5, color='#FFCC70').move_to(rows[1])
        p.present(highlight, 'demo.highlight', entrance='draw')
        p.read_hold(2)
        p.action(Transform(rows[1], Text('2     ->     4', font_size=25, color='#FFCC70').move_to(rows[1])), seconds=.8)
        p.read_hold(2)
        camera.return_to('overview', transition_id='demo.return')
        p.read_hold(2)  # keep highlight and edited row: proves return changes view only
        p.action(dot.animate.move_to(axes.c2p(3,6)), seconds=1)
        p.action(highlight.animate.move_to(rows[2]), seconds=.8)
        p.read_hold(2)
        p.dismiss(*list(p.visible))
        p.read_hold(.5)
        p.finish()
