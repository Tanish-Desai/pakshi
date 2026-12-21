"""Real geometry checks without rendering, fonts, speech or model calls."""
import unittest
from manim import Rectangle
from pakshi.presentation import TextPanel, table_frame


class PanelTests(unittest.TestCase):
    def test_preserves_content_and_explicit_geometry_across_replacements(self):
        for width in (1, 2):
            content = Rectangle(width=width, height=.4).move_to([2, 1, 0])
            panel = TextPanel(content, width=3, height=1)
            self.assertIs(panel.content, content)
            self.assertAlmostEqual(content.width, width)
            self.assertAlmostEqual(panel.width, 3)
            self.assertAlmostEqual(panel.height, 1)
            self.assertAlmostEqual(panel.get_center()[0], 2)
            self.assertIs(panel[0], panel.surface)
            self.assertEqual(len(panel.get_family()), len(set(panel.get_family())))

    def test_oversize_rejected_and_plain_has_no_surface(self):
        with self.assertRaisesRegex(ValueError, 'wrapping'):
            TextPanel(Rectangle(width=3, height=1), width=2)
        plain = TextPanel(Rectangle(), decorated=False)
        self.assertIsNone(plain.surface)
        self.assertEqual(len(plain), 1)
        with self.assertRaises(ValueError):
            TextPanel(Rectangle(), padding=-1)

    def test_table_grid_dimensions_and_validation(self):
        grid = table_frame([3, 4], [1, .8, .8], center=[1, -1, 0])
        self.assertAlmostEqual(grid.width, 7)
        self.assertAlmostEqual(grid.height, 2.6)
        self.assertEqual(len(grid), 5)  # surface, header, one vertical, two horizontal
        self.assertAlmostEqual(grid.get_center()[1], -1)
        for widths, heights in (([], [1]), ([2], [0]), ([float('nan')], [1])):
            with self.assertRaises(ValueError):
                table_frame(widths, heights)
