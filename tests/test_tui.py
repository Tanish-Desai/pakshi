"""Small terminal smoke test with a local note and simulated project history."""
import tempfile
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import patch

from textual.widgets import Input
from pakshi.tui import Pakshi


class TerminalTests(IsolatedAsyncioTestCase):
    async def test_browse_then_open_recent_result(self):
        with tempfile.TemporaryDirectory() as temp:
            run = Path(temp)
            note = run / 'lesson.md'
            note.write_text('A sample note')
            app = Pakshi()
            row = dict(status='completed', run=run, video=str(run / 'example.mp4'))
            with patch('pakshi.tui.history', return_value=[row]), app_test_folder(run), \
                 patch.object(Pakshi, 'discover'):
                async with app.run_test(size=(90, 30)) as pilot:
                    await pilot.press('ctrl+o', 'l', 'e', 's', 'enter')
                    self.assertEqual(app.query_one('#source', Input).value, str(note))
                    app.query_one('#recent').focus()
                    await pilot.press('enter')
                    self.assertTrue(app.query_one('#open').display)
                    await pilot.click('#back')
                    self.assertTrue(app.query_one('#home').display)


def app_test_folder(path):
    return patch('pakshi.tui.Path.cwd', return_value=path)
