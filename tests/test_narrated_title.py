"""Test the actual title helper orchestration without constructing Manim objects."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


class TitleTests(unittest.TestCase):
    def test_title_timeline_hook_and_legacy_sequence(self):
        tree = ast.parse(Path('src/pakshi/presentation.py').read_text())
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'Presentation')
        method = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == 'title_scene')
        scope = {}
        class Text:
            width = 1
            height = 1
            def __init__(self, *args, **kwargs): pass
            def move_to(self, *args): return self
            @property
            def animate(self): return self
            def scale(self, *args): return self
        exec(compile(ast.Module(body=[method], type_ignores=[]), '<title method>', 'exec'), {'Text': Text}, scope)
        for narrated in (False, True):
            calls = []
            p = SimpleNamespace(visible={}, scene=SimpleNamespace(mobjects=[]),
                present=lambda *a, **kw: calls.append(('present', kw['seconds'])),
                action=lambda *a, **kw: calls.append(('action', kw['seconds'])),
                read_hold=lambda seconds: calls.append(('hold', seconds)),
                dismiss=lambda *a, **kw: calls.append(('dismiss', kw['seconds'])))
            timeline = SimpleNamespace(end=lambda: calls.append(('speech_end', None)))
            scope['title_scene'](p, 'Title', speech_timeline=timeline if narrated else None)
            expected = [('present', .8), ('action', .8), ('hold', 2)]
            if narrated: expected.append(('speech_end', None))
            expected += [('dismiss', .6), ('hold', .4)]
            self.assertEqual(calls, expected)
            with self.assertRaises(ValueError): scope['title_scene'](p, 'Again')
