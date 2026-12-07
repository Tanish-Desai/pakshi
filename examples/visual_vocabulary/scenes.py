"""Hand-authored static drawing reference; not a chapter or a process model.

No assets, downloads, animation or video export. MainScene is an intentional
static-sheet exception to chapter presentation rules. See README.md.
"""
from manim import (
    Arrow, BLACK, DashedLine, Dot, GRAY_B, RIGHT, Line, Rectangle,
    RoundedRectangle, Scene, Text, VGroup, WHITE,
)

CYAN = "#69D2E7"
AMBER = "#F2C66D"


def label(text, size=26):
    return Text(text, font_size=size, color=WHITE)


def record_stack():
    """Illustrative information, with no record-count or storage claim."""
    return VGroup(*(
        Rectangle(width=1.5, height=0.55, color=GRAY_B,
                  fill_color=BLACK, fill_opacity=1).shift([offset, offset, 0])
        for offset in (0.16, 0.08, 0)
    ))


def build_sheet():
    """Build ordinary Manim objects without creating a renderer."""
    title = label("Visual vocabulary", 36).move_to([0, 3.25, 0])
    boundary = Rectangle(width=6, height=4, color=GRAY_B).move_to([-3.5, 0, 0])
    instance_label = label("Instance").move_to([-3.5, 1.65, 0])

    engine_box = RoundedRectangle(width=2.4, height=1.1, corner_radius=0.12)
    engine_box.move_to([-4.7, 0.45, 0])
    engine_label = label("SQL engine", 24).move_to([-4.7, 0.45, 0])
    engine = VGroup(engine_box, engine_label)

    records = record_stack().move_to([-2.5, -0.65, 0])
    data_label = label("Data", 24).move_to([-2.5, -1.3, 0])
    data = VGroup(records, data_label)

    # Boundary right edge: the endpoint belongs to the instance, not the legend.
    endpoint = Dot([-0.5, 0.45, 0], radius=0.08, color=CYAN)
    endpoint_label = label("Endpoint", 24).move_to([-1.55, 1.05, 0])
    endpoint_leader = Line([-1, 0.9, 0], [-0.5, 0.55, 0], color=GRAY_B)
    incoming = Arrow([0.65, 0.45, 0], endpoint.get_center(), buff=0.08,
                     color=CYAN, stroke_width=3)
    diagram = VGroup(boundary, instance_label, engine, data, endpoint,
                     endpoint_label, endpoint_leader, incoming)
    note = label("Boundary, software and data\nhave distinct meanings.", 24)
    note.move_to([-3.5, -2.7, 0])

    legend_title = label("Connections", 28).move_to([4, 2.1, 0])
    flow = Arrow([1.4, 1.3, 0], [2.7, 1.3, 0], buff=0, color=CYAN)
    relation = DashedLine([1.4, 0.35, 0], [2.7, 0.35, 0], dash_length=0.12)
    relation.add_tip(tip_length=0.16)
    leader = Line([1.4, -0.6, 0], [2.7, -0.6, 0], color=GRAY_B)
    legend = VGroup(legend_title, flow, relation, leader)
    for text, y in (("Flow", 1.3), ("Relationship", 0.35), ("Annotation", -0.6)):
        legend.add(label(text, 24).next_to([3.05, y, 0], direction=RIGHT, buff=0))
    connection_note = label("Labels define each connection.\nDashes do not encode timing.", 24)
    connection_note.move_to([4, -1.7, 0])
    legend.add(connection_note)

    footer = label("Illustrative shapes only; not a system topology", 22)
    footer.set_color(AMBER).move_to([0, -3.55, 0])
    return VGroup(title, diagram, note, legend, footer)


class MainScene(Scene):
    def construct(self):
        self.camera.background_color = BLACK
        # Static reference sheet: intentionally no chapter lifecycle/timing demo.
        self.add(build_sheet())
