"""Textual front end. A separate CLI process owns the workflow and its signals."""
import asyncio
from datetime import datetime
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from rich.text import Text
from textual import on, work
from textual.app import App, ComposeResult, SystemCommand
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Button, Collapsible, Footer, Input, Label, OptionList, Select, Static

from pakshi.api_authoring import api_keys
from pakshi.catalog import Catalog, FETCH, SOURCES, gemini_key
from pakshi.authoring import EFFORTS, DEFAULT_CODEX
from pakshi.provider_config import DEFAULT_URL, local_url, write_setting
from pakshi.checkout import module_command
from pakshi.guided import STAGES, history, new_run
from pakshi.terminal_monitor import clean
from pakshi.usage import report

DOVE = """⠀⠀⢀
⠀⠀⣿⣷⣄⡀
⠀⢀⡈⠛⢿⣿⣶⣤⣀⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⡀
⠀⠸⢿⣿⣶⣾⣿⣿⣿⣿⣷⣦⣄⡀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣀⣴⣾⠇
⠀⠀⢤⣤⣾⣿⣿⣿⣿⣿⣿⣿⣿⣿⣦⠀⠀⣠⣤⣴⣶⣶⣾⣿⡿⠟⠋⣁⡀
⠀⠀⠘⢉⣩⣷⣿⣿⣿⣿⣿⣿⣿⣿⣿⣷⣾⣿⣿⣿⣿⣿⣿⣿⣿⣟⠛⠛⠁
⠀⠀⠀⠈⠻⢻⣿⣿⣿⣿⣿⣿⣿⣿⣿⡿⠿⣿⣿⣿⣿⣿⣿⣿⣟⠿⣿⠃
⠀⠀⠀⠀⠀⠈⠻⠟⣿⣿⣿⣿⣿⣿⣿⣿⣄⣿⣿⣿⣿⣿⣿⣿⣿⡷
⠀⠀⠀⠀⠀⠀⠀⠀⠉⠉⣉⣽⣿⣿⣿⣿⡿⢻⣿⣿⣿⢿⣿⠎⠉
⠀⠀⠀⠀⢀⣤⣴⣶⣾⣿⣿⣿⣿⣿⣿⣿⣦⡀⠈⠉⠉⠁⠁
⠀⠀⠀⠀⣉⣭⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣶⣄
⠀⠀⠀⠀⠙⠋⣽⣿⣟⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡿⣷⡀
⠀⠀⠀⠀⠀⠘⠿⠋⣸⣿⡟⢸⣿⣿⠉⣿⣿⡘⢿⡷
⠀⠀⠀⠀⠀⠀⠀⠀⠙⠛⠀⢸⣿⡏⠀⠸⠿⠃""".splitlines()

SMALL_DOVE = """⠀⣦⡀
⠀⠻⣿⣷⣦⣄⠀⠀⠀⣀⣤⣶⠃
⠀⠐⢿⣿⣿⣿⣷⣾⣿⣿⣿⠟
⠀⠀⠀⠙⢿⣿⣿⠿⣿⣿⠟
⠀⠀⣠⣴⣾⣿⣿⣶⡀
⠀⠀⠛⠿⣽⣿⢿⣿⠷
⠀⠀⠀⠀⠈⠟⠀⠁""".splitlines()

WORDMARK = """██████  █████  ██  ██  ██████ ██  ██ ██
██  ██ ██   ██ ██ ██   ██     ██  ██ ██
██████ ███████ ████    ██████ ██████ ██
██     ██   ██ ██ ██       ██ ██  ██ ██
██     ██   ██ ██  ██  ██████ ██  ██ ██""".splitlines()


def banner(width, height, theme):
    bird = DOVE if width >= 94 and height >= 36 else SMALL_DOVE
    letters = WORDMARK if width >= 74 else ['PAKSHI']
    subtitle = ['Turn your notes into a narrated animation']
    if width < 74:
        subtitle = ['Turn your notes into', 'a narrated animation']
    words = [*letters, *subtitle]
    if width < 40:
        bird = []
    offset = max(0, (len(bird) - len(words)) // 2)
    result = Text()
    for i in range(max(len(bird), len(words))):
        if i:
            result.append('\n')
        if bird:
            line = bird[i] if i < len(bird) else ''
            result.append(line.ljust(max(map(len, bird)), '⠀'), theme.primary)
            result.append('   ')
        j = i - offset
        word = words[j] if 0 <= j < len(words) else ''
        style = theme.secondary if j >= len(letters) else theme.accent
        result.append(word.ljust(max(map(len, words)), '⠀'), style)
    return result


def preview(path):
    try:
        with path.open(encoding='utf-8', errors='replace') as file:
            return '\n'.join(clean(line) for line in file.read(8000).splitlines())
    except OSError as error:
        return clean(error)


class Picker(ModalScreen):
    BINDINGS = [('escape', 'dismiss', 'Close')]

    def compose(self):
        with Vertical(id='picker'):
            yield Label('Browse notes', id='folder')
            yield Input(placeholder='Filter this folder…', id='filter')
            with Horizontal():
                yield OptionList(id='files')
                with VerticalScroll():
                    yield Static('', id='preview', markup=False)
            yield Label('Enter  Select     ·     Esc  Close')

    def on_mount(self):
        self.folder = Path.cwd()
        self.refresh_files()

    @on(Input.Changed, '#filter')
    def refresh_files(self):
        query = self.query_one(Input).value.casefold()
        try:
            entries = sorted((p for p in self.folder.iterdir()
                              if not p.name.startswith('.') and query in p.name.casefold()
                              and (p.is_dir() or p.suffix.lower() in ('.md', '.markdown'))),
                             key=lambda p: (not p.is_dir(), p.name.casefold()))
        except OSError:
            entries = []
        self.paths = [self.folder.parent, *entries]
        self.query_one('#folder', Label).update(Text(str(self.folder)))
        options = self.query_one(OptionList)
        options.clear_options().add_options([Text('↑  ..'), *[
            Text('›  ' + p.name + '/' if p.is_dir() else '   ' + p.name) for p in entries]])
        options.highlighted = 1 if query and entries else 0

    @on(OptionList.OptionHighlighted)
    def highlight(self, event):
        if event.option_index < len(self.paths):
            path = self.paths[event.option_index]
            self.query_one('#preview', Static).update(preview(path) if path.is_file() else '')

    @on(Input.Submitted)
    @on(OptionList.OptionSelected)
    def choose(self):
        index = self.query_one(OptionList).highlighted
        if index is None:
            return
        path = self.paths[index]
        if path.is_dir():
            self.folder = path
            self.query_one(Input).value = ''
            self.refresh_files()
            self.query_one(OptionList).focus()
        else:
            self.dismiss(str(path))


class Pakshi(App):
    TITLE = 'Pakshi'
    CSS_PATH = 'tui.tcss'
    BINDINGS = [
        ('ctrl+o', 'browse', 'Browse'), ('ctrl+t', 'toggle_dark', 'Theme'),
        Binding('ctrl+c', 'cancel', 'Cancel', priority=True),
        ('ctrl+q', 'quit', 'Quit'),
    ]

    def compose(self) -> ComposeResult:
        with VerticalScroll(id='page'):
            with Vertical(id='home'):
                yield Static('', id='logo')
                with Horizontal(classes='row', id='markdown-path'):
                    yield Input(placeholder='Path to a Markdown file…', id='source')
                    yield Button('Browse', id='browse')
                with Horizontal(classes='row'):
                    yield Select([(label, name) for name, label in SOURCES.items()],
                                 value='codex', allow_blank=False, id='provider')
                    yield Select([('Loading models…', '')], allow_blank=False, id='models')
                    yield Select([('Medium', 'medium')], allow_blank=False, id='effort')
                yield Input(placeholder='Custom model ID', id='model')
                yield Static('Checking availability…', id='sources', markup=False, classes='hint')
                with Horizontal(id='server-row', classes='row'):
                    yield Input(value=DEFAULT_URL, placeholder='Ollama server URL', id='server')
                    yield Button('Save', id='save-server')
                with Horizontal(id='key-row', classes='row'):
                    yield Input(password=True, placeholder='One Gemini API key', id='secret')
                    yield Button('Save key', id='save-key')
                    yield Button('Save + add', id='another')
                with Horizontal(classes='row', id='actions'):
                    yield Button('Add key', id='add-key')
                    yield Button('Refresh', id='refresh')
                    yield Button('Generate  →', variant='primary', id='generate')
                yield Static('Your author receives the note. Generation may incur charges.', classes='hint')
                yield Label('Recent projects', classes='section')
                yield OptionList(id='recent')
                yield Static('Your first video will appear here.', id='empty', classes='hint')
            with Vertical(id='workspace'):
                yield Static('', id='title', markup=False)
                yield Static('', id='status', markup=False)
                with Horizontal(id='dashboard'):
                    yield Static('', id='steps', markup=False)
                    yield Static('', id='stats', markup=False)
                yield Static('', id='message', markup=False)
                with Horizontal(classes='row'):
                    yield Button('← Home', id='back')
                    yield Button('Resume', id='resume', variant='primary')
                    yield Button('Open video ↗', id='open', variant='success')
                    yield Button('Save as…', id='save-as')
                    yield Button('Cancel', id='cancel', variant='error')
                with Horizontal(classes='row', id='move-row'):
                    yield Input(placeholder='Destination folder or .mp4 file', id='destination')
                    yield Button('Move files', id='move')
                with Collapsible(title='Activity log'):
                    yield Static('', id='log', markup=False)
                with Collapsible(title='Storyboard'):
                    yield Static('', id='story', markup=False)
        yield Footer()

    def on_mount(self):
        self.theme = 'catppuccin-mocha'
        self.update_banner()
        self.catalogs = {}
        self.child = None
        self.project = None
        self.metrics = ''
        self.logs = []
        self.last_read = None
        self.show_home()
        self.discover()
        self.set_interval(.25, self.refresh_active)
        self.set_interval(3, self.measure)

    def update_banner(self, size=None):
        size = size or self.size
        if self.screen_stack:
            for logo in self.screen_stack[0].query('#logo'):
                logo.update(banner(size.width, size.height, self.current_theme))

    def on_resize(self, event):
        self.update_banner(event.size)

    def action_toggle_dark(self):
        self.theme = 'catppuccin-latte' if self.current_theme.dark else 'catppuccin-mocha'
        self.update_banner()

    def get_system_commands(self, screen):
        yield from super().get_system_commands(screen)
        yield SystemCommand('Browse notes', 'Choose a Markdown file', self.action_browse)
        yield SystemCommand('Project history', 'Return to recent projects', self.show_home)

    def show_home(self):
        if self.child:
            return
        self.project = None
        self.query_one('#workspace').display = False
        self.query_one('#home').display = True
        self.rows = history()
        recent = self.query_one('#recent', OptionList)
        recent.clear_options()
        for row in self.rows:
            status = row['status']
            color = {'completed': 'green', 'failed': 'red', 'running': 'cyan'}.get(status, 'yellow')
            date = datetime.fromtimestamp(row.get('updated', 0)).strftime('%d %b · %H:%M')
            item = Text('  ' + row['run'].name, style='bold')
            item.append('    ' + status.capitalize(), style=color)
            details = [date, SOURCES.get(row.get('provider')), row.get('model'), row.get('effort')]
            item.append('\n  ' + '   ·   '.join(filter(None, details)), style='dim')
            recent.add_option(item)
        if self.rows:
            recent.highlighted = 0
        recent.display = bool(self.rows)
        self.query_one('#empty').display = not self.rows
        self.query_one('#source').focus()

    @on(Button.Pressed, '#refresh')
    @work(exclusive=True, group='discovery')
    async def discover(self):
        async def fetch(name):
            self.catalogs[name] = await FETCH[name]()
            self.refresh_providers(name)
        await asyncio.gather(*(fetch(name) for name in SOURCES))

    def refresh_providers(self, changed):
        source = self.screen_stack[0].query_one('#provider', Select)
        current = source.value
        with source.prevent(Select.Changed):
            source.set_options([(Text(label, style='grey50' if name in self.catalogs
                                      and not self.catalogs[name].models else ''), name)
                                for name, label in SOURCES.items()])
            source.value = current
        if current == changed:
            self.configure_sources()

    @on(Select.Changed, '#provider')
    def configure_sources(self):
        home = self.screen_stack[0]
        provider = home.query_one('#provider', Select).value
        if provider not in SOURCES:
            return
        same = getattr(self, 'active_provider', None) == provider
        self.active_provider = provider
        catalog = self.catalogs.get(provider, Catalog('Checking availability…'))
        models = home.query_one('#models', Select)
        previous = models.value
        choices = [(Text(name), name) for name in catalog.models]
        loading = provider not in self.catalogs
        if loading:
            choices.append(('Loading models…', ''))
        elif not choices and (provider == 'ollama' or (provider == 'gemini' and
                               (not catalog.count or catalog.invalid)) or
                               (provider == 'codex' and not shutil.which('codex'))):
            choices.append(('Set up provider below', ''))
        else:
            choices.append(('Enter model ID…', '*'))
        models.disabled = choices[0][1] == ''
        with models.prevent(Select.Changed):
            models.set_options(choices)
            if same and previous in catalog.models:
                models.value = previous
            elif same and previous == '*' and choices[-1][1] == '*' and home.query_one('#model', Input).value:
                models.value = '*'
            elif provider == 'codex' and DEFAULT_CODEX in catalog.models:
                models.value = DEFAULT_CODEX
            else:
                models.value = choices[0][1]
        if not same:
            home.query_one('#model', Input).value = ''
            home.query_one('#secret', Input).value = ''
        self.model_changed()
        extra = '  ·  Model-default effort' if provider != 'codex' and catalog.models else ''
        home.query_one('#sources', Static).update(catalog.status + extra)
        home.query_one('#server-row').display = provider == 'ollama' and not catalog.models
        if provider == 'ollama' and not same:
            try:
                home.query_one('#server', Input).value = local_url()
            except ValueError:
                home.query_one('#server', Input).value = DEFAULT_URL
        setup = provider == 'gemini' and provider in self.catalogs
        prompt = setup and (not catalog.count or bool(catalog.invalid))
        home.query_one('#key-row').display = prompt
        home.query_one('#add-key').display = setup and not prompt and catalog.count < 5
        home.query_one('#another').display = catalog.count < 4 and not catalog.invalid
        home.query_one('#generate').disabled = loading or prompt or (
            provider == 'ollama' and not catalog.models) or (
            provider == 'codex' and not shutil.which('codex'))

    @on(Select.Changed, '#models')
    def model_changed(self):
        home = self.screen_stack[0]
        provider = home.query_one('#provider', Select).value
        model = home.query_one('#models', Select).value
        home.query_one('#model').display = model == '*'
        effort = home.query_one('#effort', Select)
        effort.display = provider == 'codex' and bool(model)
        if provider == 'codex':
            levels = self.catalogs.get(provider, Catalog('')).models.get(model, EFFORTS)
            previous = effort.value
            effort.set_options([(level.title(), level) for level in levels])
            effort.value = previous if previous in levels else ('medium' if 'medium' in levels else levels[0])

    @on(Button.Pressed, '#save-server')
    async def save_server(self):
        try:
            address = local_url(self.query_one('#server', Input).value)
            write_setting('ollama.json', address)
        except (OSError, ValueError) as error:
            self.notify(str(error), severity='error')
            return
        self.discover()

    @on(Button.Pressed, '#add-key')
    def add_key(self):
        self.query_one('#key-row').display = True
        self.query_one('#add-key').display = False
        self.query_one('#secret').focus()

    @on(Button.Pressed, '#save-key')
    @on(Button.Pressed, '#another')
    async def save_key(self, event):
        field = self.query_one('#secret', Input)
        key = field.value.strip()
        if not key or not key.isascii() or any(c.isspace() for c in key):
            self.notify('Enter one API key.', severity='warning')
            return
        field.value = ''
        catalog = self.catalogs['gemini']
        keys = api_keys('gemini') if catalog.count else []
        if key in keys or (len(keys) >= 5 and not catalog.invalid):
            self.notify('Use a different key. Up to five keys are supported.', severity='warning')
            return
        self.query_one('#sources', Static).update('Validating the key with Gemini…')
        result = await gemini_key(key)
        if not result.models:
            self.query_one('#sources', Static).update(result.status)
            return
        if catalog.invalid:
            keys[catalog.invalid[0]] = key
        else:
            keys.append(key)
        try:
            write_setting('gemini.json', keys)
        except OSError:
            self.notify('Could not write private Gemini settings.', severity='error')
            return
        self.catalogs['gemini'] = Catalog(f'{len(keys)} keys configured', catalog.models | result.models,
                                          catalog.invalid[1:], len(keys))
        self.refresh_providers('gemini')
        if event.button.id == 'another' and len(keys) < 5:
            self.add_key()
        self.notify('Key saved in your private Pakshi settings.')

    def action_browse(self):
        if self.project is None and not isinstance(self.screen, Picker):
            self.push_screen(Picker(), self.selected)

    def selected(self, value):
        if value:
            self.query_one('#source', Input).value = value
            self.query_one('#source').focus()

    @on(OptionList.OptionSelected, '#recent')
    def recent_selected(self, event):
        row = self.rows[event.option_index]
        self.show_project(row['run'], row)

    def show_project(self, path, row):
        self.query_one('#move-row').display = False
        self.project = path
        self.record = row
        self.started = time.monotonic()
        self.logs = []
        self.last_read = None
        self.tokens = ''
        self.narration = ''
        self.query_one('#home').display = False
        self.query_one('#workspace').display = True
        self.query_one('#title', Static).update('PAKSHI   /   ' + path.name)
        for name in ('story', 'log'):
            self.query_one('#' + name, Static).update('')
        self.tick()

    @on(Input.Submitted, '#source')
    @on(Button.Pressed, '#generate')
    async def generate(self):
        if self.child or self.query_one('#generate').disabled:
            return
        source = Path(self.query_one('#source', Input).value.strip()).expanduser()
        if not source.is_file() or source.suffix.lower() not in ('.md', '.markdown'):
            self.notify('Choose a Markdown file first.', severity='warning')
            return
        provider = self.query_one('#provider', Select).value
        model = self.query_one('#models', Select).value
        if model == '*':
            model = self.query_one('#model', Input).value.strip()
        if not model:
            self.notify('Enter a model ID for this provider.', severity='warning')
            return
        path = new_run(source)
        options = ['--model', model]
        if provider == 'codex':
            options += ['--effort', self.query_one('#effort', Select).value]
        await self.start(path, ['generate', source.resolve(), '--run-dir', path, '--provider', provider, *options])

    @on(Button.Pressed)
    async def buttons(self, event):
        match event.button.id:
            case 'browse':
                self.action_browse()
            case 'back':
                self.show_home()
            case 'resume':
                if not self.child:
                    await self.start(self.project, ['resume', self.project])
            case 'cancel':
                self.action_cancel()
            case 'save-as':
                self.query_one('#move-row').display = True
                field = self.query_one('#destination', Input)
                field.value = str(Path.home() / 'Videos' / (self.project.name + '.mp4'))
                field.focus()
                field.cursor_position = len(field.value)
            case 'move':
                self.move_result()
            case 'open':
                path = Path(self.record['video'])
                if path.is_file() and path.suffix == '.mp4':
                    try:
                        if sys.platform == 'win32':
                            os.startfile(path)
                        else:
                            subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(path.resolve())],
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    except OSError as error:
                        self.notify(str(error), severity='error')

    @on(Input.Submitted, '#destination')
    @work(exclusive=True, group='move')
    async def move_result(self):
        value = self.query_one('#destination', Input).value.strip()
        if not value:
            self.notify('Enter a destination folder or MP4 path.', severity='warning')
            return
        project = self.project
        process = await asyncio.create_subprocess_exec(
            *module_command(sys.executable, 'pakshi', 'save', project, Path(value).expanduser()),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        output, _ = await process.communicate()
        if process.returncode:
            self.notify(clean(output.decode(errors='replace'))[-300:], severity='error')
        elif project == self.project:
            self.query_one('#move-row').display = False
            self.tick()
            self.notify('Video and subtitles moved.')

    async def start(self, path, args):
        if sys.platform != 'linux':
            self.notify('Local generation requires Linux with CUDA and NVENC.', severity='error')
            return
        self.child = await asyncio.create_subprocess_exec(*module_command(sys.executable, 'pakshi', *args),
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      stdin=subprocess.DEVNULL, start_new_session=True)
        self.show_project(path, dict(status='running'))
        self.follow(self.child)
        self.measure()

    @work
    async def follow(self, child):
        async for line in child.stdout:
            if line.strip():
                self.logs.append(clean(line.decode(errors='replace').strip()))
        code = await child.wait()
        self.child = None
        self.read_progress()
        if code:
            self.record.update(status='cancelled' if code in (130, -2) else 'failed',
                               message=self.logs[-1] if self.logs else 'Stopped.')
        self.tick()

    def action_cancel(self):
        if self.child and self.child.returncode is None:
            self.child.send_signal(signal.SIGINT)

    async def action_quit(self):
        if self.child:
            self.notify('Cancel the active run with Ctrl+C before quitting.')
        else:
            self.exit()

    @work(group='resources')
    async def measure(self):
        if not self.child:
            return
        from pakshi.resources import available_bytes
        lines = [f'RAM free  {available_bytes()/1024**3:.1f} GiB']
        if shutil.which('nvidia-smi'):
            try:
                probe = await asyncio.create_subprocess_exec('nvidia-smi',
                    '--query-gpu=utilization.gpu,memory.used,memory.total', '--format=csv,noheader,nounits',
                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                try:
                    values, _ = await asyncio.wait_for(probe.communicate(), timeout=2)
                finally:
                    if probe.returncode is None:
                        probe.kill()
                        await probe.wait()
                gpu, used, total = map(int, values.splitlines()[0].split(b','))
                for label, percent in [('GPU ', gpu), ('VRAM', round(100*used/total))]:
                    lines.append(f'{label}  ' + '━'*(percent//10) + '─'*(10-percent//10) + f' {percent}%')
            except (OSError, ValueError, IndexError, subprocess.SubprocessError):
                pass
        self.metrics = '\n'.join(lines)

    def read_progress(self):
        file = self.project / 'workflow/progress.json'
        try:
            stamp = file.stat().st_mtime_ns
            if stamp != self.last_read:
                self.record = json.loads(file.read_text())
                self.last_read = stamp
                fields = report(self.project)['totals']['fields']
                self.tokens = '\n'.join(label + '  ' + (f"{fields[key]['reported_sum']:,}" if
                    fields[key]['known_attempts'] else '—') for label, key in
                    [('Input', 'input_tokens'), ('Output', 'output_tokens')])
                story = self.project / 'storyboard.md'
                if story.exists():
                    self.screen_stack[0].query_one('#story', Static).update(preview(story))
                timings = sorted((file.parent / 'attempts').glob('speech-*/speech/timing.json'))
                if timings:
                    timing = json.loads(timings[-1].read_text())
                    duration = round(timing['total_samples'] / 24000)
                    self.narration = f"{len(timing['segments'])} beats  ·  {duration//60}:{duration%60:02}"
        except (ValueError, OSError):
            pass
        return file

    def refresh_active(self):
        if self.child or (self.project and self.record['status'] == 'running'):
            self.tick()

    def tick(self):
        if self.project is None or len(self.screen_stack) > 1:
            return
        file = self.read_progress()
        record = self.record
        running = bool(self.child)
        seconds = int(time.monotonic() - self.started)
        status = record['status'].capitalize()
        if running:
            spin = '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'[int(time.monotonic()*4) % 10]
            status = f"{spin}  {STAGES.get(record.get('node'), 'Checking setup')}    {seconds//60:02}:{seconds%60:02}"
            if record.get('attempt'):
                status += f"   ·   attempt {record['attempt']}"
        self.query_one('#status', Static).update(status)
        steps = Text()
        for key, label in STAGES.items():
            phase = record.get('steps', {}).get(key)
            if key == 'critique_result' and not phase:
                continue
            icon, style = {'finished': ('✓', 'green'), 'running': ('›', 'bold cyan'),
                           'blocked': ('×', 'red'), 'needs repair': ('↻', 'yellow')}.get(phase, ('·', 'dim'))
            steps.append(f'{icon}  {label}\n', style=style)
        self.query_one('#steps', Static).update(steps)
        self.query_one('#stats', Static).update('\n\n'.join(filter(None, [
            record.get('model'), self.narration, self.metrics if running else '', self.tokens])))
        self.query_one('#message', Static).update(record.get('message') or record.get('video', ''))
        self.query_one('#log', Static).update('\n'.join(self.logs[-40:]) or str(self.project / 'workflow/attempts'))
        self.query_one('#cancel').display = running
        self.query_one('#back').display = not running
        self.query_one('#open').display = not running and bool(record.get('video'))
        self.query_one('#save-as').display = self.query_one('#open').display
        self.query_one('#resume').display = not running and file.exists() and record['status'] != 'completed'
