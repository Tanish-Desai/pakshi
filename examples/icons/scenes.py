"""Static, hand-authored Lucide import/legibility check; no video export."""
import json
from pathlib import Path
from manim import BLACK, WHITE, Scene, SVGMobject, Text, VGroup
from manim.constants import CapStyleType

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / 'assets/icons/lucide'


def build_sheet():
    manifest = json.loads((BUNDLE / 'catalogue.json').read_text())
    sheet = VGroup(Text('Lucide catalogue', font_size=34).move_to([0, 3.45, 0]))
    for i, entry in enumerate(manifest['icons']):
        x, y = (i % 5 - 2) * 2.75, 2.05 - (i // 5) * 2.1
        # Explicit scene style: keep upstream bytes, avoid currentColor defaults.
        icon = SVGMobject(str(BUNDLE / entry['file']), height=0.85,
                          fill_opacity=0, stroke_color=WHITE, stroke_width=4)
        icon.set_fill(opacity=0).set_stroke(WHITE, width=4)
        for part in icon.family_members_with_points():
            part.cap_style = CapStyleType.ROUND
        icon.move_to([x, y, 0])
        name = Text(entry['id'].removeprefix('lucide.'), font_size=26,
                    color=WHITE).move_to([x, y - 0.8, 0])
        sheet.add(icon, name)
    sheet.add(Text('Original SVGs | explicit white strokes | 480p', font_size=22)
              .move_to([0, -3.55, 0]))
    return sheet


class IconCatalogue(Scene):
    def construct(self):
        self.camera.background_color = BLACK
        self.add(build_sheet())
