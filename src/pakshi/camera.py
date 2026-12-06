"""Explicit, logged camera moves; explanation and entity lifetimes stay in plans."""
import math
from manim import MovingCamera, smooth


class CameraViews:
    def __init__(self, presentation):
        self.p = presentation
        if not isinstance(self.p.scene.camera, MovingCamera):
            raise ValueError('CameraViews requires a MovingCameraScene / MovingCamera')
        self.frame = self.p.scene.camera.frame
        self.views = {}

    def remember(self, name):
        if not isinstance(name, str) or not name.strip() or name in self.views:
            raise ValueError('use a new nonempty view name')
        self.views[name] = (self.frame.get_center().copy(), self.frame.width)

    def _move(self, center, width, transition_id, targets, seconds):
        if self.p.reading:
            raise ValueError('cannot move camera during a reading hold')
        if not isinstance(transition_id, str) or not transition_id.strip():
            raise ValueError('camera transition needs an ID')
        duration = self.p._duration(seconds)
        self.p._log('camera_start', id=transition_id, targets=list(targets),
                    center=list(map(float, center)), width=float(width))
        self.p.scene.play(self.frame.animate.move_to(center).set(width=width),
                          run_time=duration, rate_func=smooth)
        # Manim adds animated frames to the scene. They are camera controls,
        # not presentation entities; keep their updaters empty during reading.
        self.p._log('camera_end', id=transition_id)

    def focus(self, *entity_ids, transition_id, padding=0.5, seconds=1.2):
        if not entity_ids or not set(entity_ids) <= self.p.visible.keys():
            raise ValueError('focus needs visible entity IDs')
        if not math.isfinite(padding) or padding < 0:
            raise ValueError('padding must be finite and nonnegative')
        from manim import Group
        target = Group(*(self.p.visible[key] for key in entity_ids))
        width = max(target.width + 2 * padding,
                    (target.height + 2 * padding) * self.frame.width / self.frame.height)
        if not math.isfinite(width) or width <= 0:
            raise ValueError('focus bounds must have a positive size')
        self._move(target.get_center(), width, transition_id, entity_ids, seconds)

    def return_to(self, name, *, transition_id, seconds=1.2):
        center, width = self.views[name]
        self._move(center, width, transition_id, (), seconds)
