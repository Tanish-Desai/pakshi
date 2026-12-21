"""Small opt-in Manim presentation helpers; not an explanation renderer."""
import json
import math
import os
import textwrap

from manim import (
    AddTextLetterByLetter, Create, FadeIn, FadeOut, Line, Rectangle,
    Text, VGroup,
)
from manim.animation.animation import prepare_animation


class TextPanel(VGroup):
    """A padded surface around existing content; never shrinks or reflows it.

    Explicit dimensions give related/replaced panels stable geometry. Plain mode
    keeps the same group interface for annotations. Animate the group by fade;
    use .content when changing text colour, and .surface for border/fill styling.
    """
    @classmethod
    def label(cls, text, *, width, height=None, font_size=20, color='#F1F5F9',
              padding=0.16, **style):
        """Wrap plain text at its requested size, preserving explicit line breaks."""
        content = wrapped_text(text, width - 2 * padding, font_size, color)
        return cls(content, width=width, height=height, padding=padding, **style)

    def __init__(self, content, *, width=None, height=None, padding=0.16,
                 decorated=True, fill_color='#172536', border_color='#8296AD'):
        if not math.isfinite(padding) or padding < 0:
            raise ValueError('padding must be finite and nonnegative')
        w = content.width + 2 * padding if width is None else width
        h = content.height + 2 * padding if height is None else height
        if any(not math.isfinite(v) or v <= 0 for v in (w, h)):
            raise ValueError('panel dimensions must be finite and positive')
        if decorated and (content.width > w - 2 * padding + 1e-6
                          or content.height > h - 2 * padding + 1e-6):
            raise ValueError('panel content needs wrapping or a larger panel; do not shrink text')
        self.content = content
        self.surface = None
        if decorated:
            self.surface = Rectangle(width=w, height=h, stroke_width=1.3,
                                     stroke_color=border_color, fill_color=fill_color,
                                     fill_opacity=1).move_to(content.get_center())
            super().__init__(self.surface, content)
        else:
            super().__init__(content)


def wrapped_text(text, width, font_size=20, color='#F1F5F9'):
    if not text.strip() or not math.isfinite(width) or width <= 0:
        raise ValueError('provide text and positive available width')
    lines = text.split('\n')
    limit = max(map(len, lines))
    while limit:
        body = '\n'.join(textwrap.fill(line, width=limit, break_on_hyphens=False)
                         for line in lines)
        item = Text(body, font='DejaVu Sans', font_size=font_size, color=color)
        if item.width <= width + 1e-6:
            return item
        limit = min(limit - 1, int(limit * width / item.width))
    raise ValueError('text requires a wider column')


def table_frame(column_widths, row_heights, *, center=(0, 0, 0),
                fill_color='#172536', header_fill='#263E56', border_color='#8296AD'):
    """One coordinated table surface; first row is the header. Add text separately.

    No text, timing or reading holds are created here. Row/column sizes must be
    chosen for the content; this helper does not assign semantic containment.
    """
    widths, heights = list(column_widths), list(row_heights)
    if not widths or not heights or any(not math.isfinite(v) or v <= 0
                                       for v in widths + heights):
        raise ValueError('table needs positive finite column widths and row heights')
    w, h = sum(widths), sum(heights)
    body = Rectangle(width=w, height=h, stroke_width=1.3, stroke_color=border_color,
                     fill_color=fill_color, fill_opacity=1)
    header = Rectangle(width=w, height=heights[0], stroke_width=0,
                       fill_color=header_fill, fill_opacity=1).move_to([0, (h-heights[0])/2, 0])
    parts = [body, header]
    x = -w/2
    for width in widths[:-1]:
        x += width
        parts.append(Line([x, -h/2, 0], [x, h/2, 0], color=border_color, stroke_width=1))
    y = h/2
    for height in heights[:-1]:
        y -= height
        parts.append(Line([-w/2, y, 0], [w/2, y, 0], color=border_color, stroke_width=1))
    return VGroup(*parts).move_to(center)


class TableView(VGroup):
    """One filled grid with measured row heights. Present as a single object."""
    def __init__(self, rows, widths, *, font_size=18, padding=0.16):
        if not rows or not widths or any(len(row) != len(widths) for row in rows):
            raise ValueError('each row must match the columns')
        cells = [[wrapped_text(str(value), w - 2 * padding, font_size,
                               '#93C5FD' if i == 0 else '#F1F5F9')
                  for value, w in zip(row, widths)] for i, row in enumerate(rows)]
        heights = [max(item.height for item in row) + 2 * padding for row in cells]
        grid = table_frame(widths, heights)
        y = sum(heights) / 2
        for row, height in zip(cells, heights):
            x = -sum(widths) / 2
            for item, width in zip(row, widths):
                item.move_to([x + width/2, y - height/2, 0])
                x += width
            y -= height
        super().__init__(grid, *(VGroup(*row) for row in cells))


class ArrayView(VGroup):
    """Fixed backgrounds and indices, with a separate layer for moving values."""
    def __init__(self, values, *, width=0.95, gap=0.12, font_size=24):
        if not values:
            raise ValueError('empty array')
        boxes, indices, labels = [], [], []
        for i, value in enumerate(values):
            x = (i - (len(values)-1)/2) * (width + gap)
            box = Rectangle(width=width, height=0.9, stroke_width=1.5,
                            stroke_color='#8296AD', fill_color='#172536', fill_opacity=1)
            boxes.append(box.move_to([x, 0, 0]))
            indices.append(Text(str(i), font_size=16, color='#94A3B8').move_to([x, .68, 0]))
            label = Text(str(value), font_size=font_size)
            if label.width > width - .12 or label.height > .78:
                raise ValueError('increase array cell dimensions')
            labels.append(label.move_to([x, 0, 0]).set_z_index(2))
        super().__init__(VGroup(*boxes), VGroup(*indices), VGroup(*labels))
        self.slots = labels

    def center_at(self, index):
        if not 0 <= index < len(self.slots):
            raise IndexError('outside array (use a separate empty-region marker)')
        return self[0][index].get_center()

    def swap(self, presentation, a, b, *, seconds=.8):
        left, right = self.center_at(a), self.center_at(b)
        if a == b:
            from manim import Indicate
            presentation.action(Indicate(self.slots[a]), seconds=seconds)
            return
        presentation.action(self.slots[a].animate(path_arc=.55).move_to(right),
                            self.slots[b].animate(path_arc=.55).move_to(left), seconds=seconds)
        self.slots[a], self.slots[b] = self.slots[b], self.slots[a]

    def highlight(self, presentation, index, *, fixed=False):
        self.center_at(index)
        stroke, fill = ('#34D399', '#064E3B') if fixed else ('#C084FC', '#3B1B54')
        presentation.action(self[0][index].animate.set_stroke(stroke).set_fill(fill))

    def pointer(self, name, index, *, color='#38BDF8'):
        from manim import Arrow, DOWN
        bottom = self.center_at(index) + DOWN * (self[0][index].height/2 + .08)
        arrow = Arrow(bottom + DOWN * .48, bottom, buff=0, color=color)
        return VGroup(arrow, Text(f'{name} = {index}', font_size=17, color=color)
                      .next_to(arrow, DOWN, buff=.08))

    def move_pointer(self, presentation, pointer, name, index, **style):
        from manim import Transform
        presentation.action(Transform(pointer, self.pointer(name, index, **style)))


class DiagramNode(TextPanel):
    def connect(self, other, **style):
        from manim import Arrow
        direction = other.get_center() - self.get_center()
        if not any(direction):
            raise ValueError('diagram nodes must have distinct centers')
        return Arrow(self.get_boundary_point(direction), other.get_boundary_point(-direction),
                     buff=.06, **style)


class Presentation:
    def __init__(self, scene):
        self.scene = scene
        self.visible = {}
        self.reading = False

    def _log(self, event, **fields):
        if os.environ.get('PAKSHI_PREFLIGHT') and event.endswith('_end'):
            camera = self.scene.camera
            if not hasattr(camera, 'frame'):
                for name, item in self.visible.items():
                    if (abs(item.get_x()) + item.width/2 > camera.frame_width/2 + 1e-5
                            or abs(item.get_y()) + item.height/2 > camera.frame_height/2 + 1e-5):
                        raise ValueError(f'{name} extends outside the camera frame at {self.scene.time:.2f}s')
        print('PAKSHI_PRESENT ' + json.dumps(
            {'event': event, 'time': round(self.scene.time, 6), **fields}), flush=True)

    def _duration(self, seconds):
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError('duration must be finite and positive')
        return math.ceil(seconds * self.scene.camera.frame_rate) / self.scene.camera.frame_rate

    def present(self, item, entity_id, *, entrance='fade', seconds=None):
        if self.reading:
            raise ValueError('cannot introduce objects during a reading hold')
        if not isinstance(entity_id, str) or not entity_id.strip() or entity_id in self.visible:
            raise ValueError('use a nonempty ID that is not currently visible')
        family = set(item.get_family())
        if family.intersection(self.scene.get_mobject_family_members()):
            raise ValueError('present an object before adding it to the scene')
        if entrance == 'fade':
            animations = [FadeIn(item)]
            duration = self._duration(0.5 if seconds is None else seconds)
        elif entrance == 'draw':
            animations = [Create(item)]
            duration = self._duration(0.8 if seconds is None else seconds)
        elif entrance == 'type':
            if not isinstance(item, Text):
                raise ValueError('type entrance requires Text; reveal text groups item by item')
            animations = [AddTextLetterByLetter(item)]
            duration = self._duration(max(0.6, len(item.text) * 0.045) if seconds is None else seconds)
        else:
            raise ValueError('entrance must be fade, draw, or type')
        self._log('enter_start', id=entity_id, entrance=entrance)
        self.scene.play(*animations, run_time=duration)
        self.visible[entity_id] = item
        self._log('enter_end', id=entity_id)
        return item

    def reveal(self, items):
        if self.reading or not items or self.visible.keys() & items.keys():
            raise ValueError('batch must contain hidden items outside a hold')
        self._log('reveal_start', ids=list(items))
        self.scene.play(*(FadeIn(item) for item in items.values()), run_time=self._duration(.5))
        self.visible.update(items)
        self._log('reveal_end', ids=list(items))

    def read_hold(self, seconds):
        duration = self._duration(seconds)
        # Cairo truncates duration / frame_period. At 15 fps 8.2 seconds
        # can divide to 122.999... and silently lose a frozen frame.
        period = 1 / self.scene.camera.frame_rate
        if int(duration / period) < round(duration / period):
            duration = math.nextafter(duration, math.inf)
        # A stationary camera alone does not stop an updater moving an object.
        if any(m.get_updaters() for m in self.scene.get_mobject_family_members()):
            raise ValueError('remove active updaters before a static reading hold')
        self._log('read_start', minimum=seconds)
        self.reading = True
        try:
            self.scene.wait(duration)
        finally:
            self.reading = False
        self._log('read_end')

    def action(self, *animations, seconds=0.8):
        """Run a storyboard state change; entrances/exits use the named helpers."""
        if self.reading:
            raise ValueError('cannot animate during a reading hold')
        duration = self._duration(seconds)
        animations = [prepare_animation(animation) for animation in animations]
        # Prevent this escape hatch from silently becoming an entrance/exit API.
        family = set(self.scene.get_mobject_family_members())
        for animation in animations:
            if animation.is_introducer() or animation.is_remover() or animation.mobject not in family:
                raise ValueError('use present/dismiss for entrances and exits')
        self._log('action_start')
        self.scene.play(*animations, run_time=duration)
        self._log('action_end')

    def dismiss(self, *entity_ids, seconds=0.5):
        if self.reading:
            raise ValueError('cannot dismiss during a reading hold')
        if not entity_ids or len(set(entity_ids)) != len(entity_ids):
            raise ValueError('specify distinct visible IDs')
        items = [self.visible[entity_id] for entity_id in entity_ids]
        duration = self._duration(seconds)
        self._log('exit_start', ids=list(entity_ids), exit='fade')
        self.scene.play(*[FadeOut(item) for item in items], run_time=duration)
        for entity_id in entity_ids:
            del self.visible[entity_id]
        self._log('exit_end', ids=list(entity_ids))

    def finish(self):
        if self.visible:
            raise ValueError('entities still visible: ' + ', '.join(self.visible))
        self._log('finish')

    def title_scene(self, title, *, speech_timeline=None):
        """Fixed opening template: centered fade, gentle scale, hold, fade, pause.

        Only title wording is supplied by generation. Keep the timeline/layout
        here so every video uses the same opening and never repeats its title.
        """
        if self.visible or self.scene.mobjects:
            raise ValueError('title_scene must start on an empty scene')
        if getattr(self, '_title_shown', False):
            raise ValueError('title_scene may run only once per video')
        if not isinstance(title, str) or not title.strip():
            raise ValueError('title must be nonempty text')
        item = Text(title, font='DejaVu Sans', font_size=48).move_to([0, 0, 0])
        if item.width > 11.5:
            item.scale_to_fit_width(11.5)
        if item.height > 2.5:
            item.scale_to_fit_height(2.5)
        self._title_shown = True
        self.present(item, 'intro.title', seconds=0.8)
        self.action(item.animate.scale(1.04), seconds=0.8)
        self.read_hold(2)
        if speech_timeline is not None:
            # Caller began the title beat. Keep normal effects/hold, then extend
            # only the completed composition to measured speech completion.
            # The 0.6 s exit + 0.4 s pause occupy the fixed inter-beat gap.
            speech_timeline.end()
        self.dismiss('intro.title', seconds=0.6)
        self.read_hold(0.4)


class Comparison:
    """Two columns with faded headings and rows; typing is an explicit row choice."""
    def __init__(self, presentation, entity_id='comparison', *, top=1.8, row_gap=0.65):
        self.p = presentation
        self.id = entity_id
        self.top = top
        self.row_gap = row_gap
        self.ids = []
        self.rows = 0

    def _pair(self, left, right, y, prefix, size, entrance='fade'):
        for column, words, x in [('left', left, -3), ('right', right, 3)]:
            item = Text(words, font='DejaVu Sans', font_size=size).move_to([x, y, 0])
            if item.width > 5.1 or item.height > self.row_gap - 0.1:
                raise ValueError('comparison text needs shorter wording or an explicit line break')
            key = f'{self.id}.{prefix}.{column}'
            self.p.present(item, key, entrance=entrance)
            self.ids.append(key)

    def headers(self, left, right):
        if self.ids:
            raise ValueError('headers must be introduced exactly once, before rows')
        bands = VGroup(*[
            Rectangle(width=5.6, height=0.7, stroke_width=1.2,
                      stroke_color='#71819A', fill_color='#192334', fill_opacity=0.8)
            .move_to([x, self.top, 0]) for x in [-3, 3]])
        bands.add(Line([0, self.top + 0.35, 0], [0, -1.8, 0], color='#71819A', stroke_width=1))
        key = self.id + '.frame'
        self.p.present(bands, key, entrance='fade')
        self.ids.append(key)
        self._pair(left, right, self.top, 'header', 25)

    def row(self, left, right, *, read_seconds, entrance='fade'):
        if not self.ids:
            raise ValueError('introduce column headers before rows')
        y = self.top - (self.rows + 1) * self.row_gap
        if y < -1.5:
            raise ValueError('comparison is full; split the content into another beat')
        self._pair(left, right, y, f'row{self.rows}', 22, entrance=entrance)
        self.rows += 1
        self.p.read_hold(read_seconds)

    def dismiss(self):
        self.p.dismiss(*self.ids)
