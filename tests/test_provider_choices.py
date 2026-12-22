"""Provider and delivery checks without inference, real credentials or media."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, IsolatedAsyncioTestCase
from unittest.mock import patch, AsyncMock
import httpx
from textual.widgets import Input, Select

from pakshi import catalog, provider_config
from pakshi.api_authoring import api_keys
from pakshi.cli import main
from pakshi.guided import move_video
from pakshi.tui import Pakshi
from pakshi.workflow import initialize, execute, check_bindings
from test_automatic import AutomaticServices


class ChoiceTests(TestCase):
    def test_both_cli_paths_retain_model_and_effort(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            note = root / 'test.md'
            note.write_text('source')
            for mode in ('generate', 'workflow'):
                run = root / mode
                argv = ['generate', str(note), '--run-dir', str(run)] if mode == 'generate' else [
                    'workflow', 'start', str(run), '--source', str(note)]
                with patch('sys.argv', ['pakshi', *argv, '--model', 'chosen', '--effort', 'xhigh']), \
                     patch('pakshi.guided.ready'), patch('pakshi.workflow.execute', return_value={
                        'state': {'completion': {'status':'completed'}, 'artifacts': {'video': {'path':'demo.mp4'}}}}):
                    main()
                settings = json.loads((run / 'workflow/initial.json').read_text())['settings']
                self.assertEqual((settings['model'], settings['reasoning_effort']), ('chosen','xhigh'))

    def test_move_updates_completed_checkpoint_and_refuses_collisions(self):
        class Media(AutomaticServices):
            def heavy(self, state, stage, attempt):
                output = super().heavy(state, stage, attempt)
                if stage == 'render':
                    video = Path(state['run_dir']) / 'media' / 'MainScene.mp4'
                    video.parent.mkdir()
                    video.with_suffix('.srt').write_text('captions')
                    return output.rename(video)
                return output

        with TemporaryDirectory() as folder:
            root = Path(folder)
            note = root / 'test.md'
            note.write_text('source')
            run = root / 'my-topic'
            initialize(note, run, automatic=True)
            state = execute(run, 'start', services=Media())['state']
            video = Path(state['artifacts']['video']['path'])
            progress = run / 'workflow/progress.json'
            progress.write_text(json.dumps(dict(status='completed', video=str(video))))
            existing = root / 'taken.srt'
            existing.write_text('mine')
            with self.assertRaises(FileExistsError):
                move_video(run, root / 'taken.mp4')
            self.assertEqual(existing.read_text(), 'mine')
            self.assertFalse((root / 'taken.mp4').exists())
            saved = move_video(run, root / 'new folder' / 'result.mp4')
            self.assertEqual(saved.with_suffix('.srt').read_text(), 'captions')
            self.assertFalse(video.exists())
            self.assertFalse(video.with_suffix('.srt').exists())
            self.assertEqual(json.loads(progress.read_text())['video'], str(saved))
            current = execute(run, 'status')
            self.assertFalse(current['next'])
            check_bindings(current['state'])
            self.assertEqual(current['state']['artifacts']['video']['path'], str(saved))


class CatalogTests(IsolatedAsyncioTestCase):
    async def test_pagination_and_rejected_key(self):
        def handler(request):
            if request.headers['x-goog-api-key'] == 'bad':
                return httpx.Response(403)
            if 'pageToken' not in request.url.params:
                return httpx.Response(200, json={'models':[{'name':'embedding'}], 'nextPageToken':'2'})
            return httpx.Response(200, json={'models':[dict(name='models/fresh',
                supportedGenerationMethods=['generateContent'])]})
        client = httpx.AsyncClient
        with patch('pakshi.catalog.httpx.AsyncClient', side_effect=lambda **kw:
                   client(transport=httpx.MockTransport(handler), **kw)), \
             patch('pakshi.catalog.api_keys', return_value=['bad','ok']):
            result = await catalog.gemini()
            self.assertEqual(result.invalid, (0,))
            self.assertEqual(result.models, {'fresh': ()})

    async def test_tui_key_pool_and_dynamic_efforts(self):
        providers = {'codex': AsyncMock(return_value=catalog.Catalog('ready', {'chosen': ('low','high')})),
                     'gemini': AsyncMock(return_value=catalog.Catalog('missing')),
                     'ollama': AsyncMock(return_value=catalog.Catalog('missing'))}
        with TemporaryDirectory() as folder, patch.object(provider_config, 'CONFIG', Path(folder)), \
             patch.dict(catalog.FETCH, providers), patch('pakshi.tui.gemini_key',
                    AsyncMock(return_value=catalog.Catalog('verified', {'new':()}))):
            app = Pakshi()
            async with app.run_test(size=(105,46)) as pilot:
                await pilot.pause()
                self.assertEqual(app.query_one('#models', Select).value, 'chosen')
                self.assertEqual(app.query_one('#effort', Select).value, 'low')
                provider = app.query_one('#provider', Select)
                provider.value = 'ollama'
                await pilot.pause()
                self.assertTrue(app.query_one('#server-row').display)
                self.assertEqual(app.query_one('#server', Input).value, provider_config.DEFAULT_URL)
                provider.value = 'gemini'
                await pilot.pause()
                for i in range(5):
                    field = app.query_one('#secret', Input)
                    self.assertTrue(field.password)
                    field.value = f'fixture-{i}'
                    await pilot.click('#another' if i < 4 else '#save-key')
                    await pilot.pause(.35)
                    self.assertEqual(field.value, '')
                self.assertEqual(len(api_keys('gemini')), 5)
                self.assertEqual((Path(folder)/'gemini.json').stat().st_mode & 0o777, 0o600)
                self.assertFalse(app.query_one('#add-key').display)
                self.assertFalse(app.query_one('#key-row').display)
