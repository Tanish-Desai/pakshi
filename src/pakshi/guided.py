"""User-facing commands and small, durable progress records for the terminal UI."""
import json
from pathlib import Path
import re
import shutil
import sys
import time

from pakshi.terminal_monitor import clean

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / 'runs'
STAGES = {
    'prepare_source': 'Reading notes', 'generate_storyboard': 'Planning the explanation',
    'validate_storyboard': 'Checking source references', 'critique_storyboard': 'Reviewing the storyboard',
    'synthesize_speech': 'Recording narration', 'generate_code': 'Writing the animation',
    'check_code': 'Checking timing and syntax', 'critique_code': 'Reviewing the animation',
    'preflight': 'Testing the scene', 'render': 'Rendering the video',
    'verify_output': 'Checking video and audio', 'critique_result': 'Reviewing sampled frames',
}


def new_run(source):
    stem = re.sub(r'[^\w-]+', '-', source.stem).strip('-') or 'video'
    path = RUNS / stem
    number = 1
    while path.exists():
        number += 1
        path = RUNS / f'{stem}-{number}'
    return path


def history():
    rows = []
    for file in RUNS.glob('*/workflow/progress.json'):
        try:
            row = json.loads(file.read_text())
            run = file.parents[1]
            initial = file.with_name('initial.json')
            if 'provider' not in row and initial.exists():
                settings = json.loads(initial.read_text())['settings']
                row['provider'] = settings.get('provider', 'codex')
                if row['provider'] == 'codex':
                    row['effort'] = settings.get('reasoning_effort')
            rows.append(dict(row, run=run))
        except (OSError, ValueError, TypeError, KeyError):
            continue
    return sorted(rows, key=lambda row: row['updated'], reverse=True)


def ready(provider, speech=True):
    from pakshi.isolation import probe
    from pakshi.smoke import doctor
    probe()
    report = doctor(provider)
    missing = [name for name, ok in report['checks'].items() if not ok]
    if missing:
        raise ValueError(report.get('speech_issue') or 'Missing prerequisites: ' + ', '.join(missing))
    ram = report['ram_guard']['speech']
    if speech and not ram['ready']:
        raise ValueError(f"Speech needs {ram['required_gib']:g} GiB free including the desktop reserve. "
                         f"Currently available: {ram['available_gib']:.1f} GiB.")


def export_pair(video, directory, name):
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / (name + '.mp4')
    copy_pair(video, target)
    return target


def copy_pair(video, target):
    """Create both files exclusively, rolling back only our own partial copies."""
    created = []
    try:
        for suffix in ('.mp4', '.srt'):
            path = target.with_suffix(suffix)
            with video.with_suffix(suffix).open('rb') as source, path.open('xb') as dest:
                created.append(path)
                shutil.copyfileobj(source, dest)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise


def move_video(run, destination):
    from pakshi.workflow import session, check_bindings, digest
    from pakshi.workflow_stages import dump
    file = run / 'workflow/progress.json'
    with session(run) as (graph, config):
        state = graph.get_state(config).values
        if not state or not state['settings'].get('automatic') or state['completion'].get('status') != 'completed':
            raise ValueError('Select a completed automatic project.')
        record = json.loads(file.read_text())
        ref = state['artifacts']['video']
        video = Path(ref['path'])
        target = destination.expanduser().absolute()
        if target.is_dir() or target.suffix.lower() != '.mp4':
            target = target / (run.name + '.mp4')
        target = target.with_suffix('.mp4')
        if target == video:
            return video
        check_bindings(state)
        target.parent.mkdir(parents=True, exist_ok=True)
        copy_pair(video, target)
        # Rebind only the latest checkpoint. Preserve original attempt logs.
        if digest(target) != ref['sha256']:
            raise ValueError('Video copy failed verification. Original files retained.')
        for refs in [state['artifacts'], state['reviews']['result']['artifacts']]:
            refs['video']['path'] = str(target)
        check_bindings(state)
        graph.update_state(config, state, as_node='review_result')
        dump(file, dict(record, video=str(target)))
        video.with_suffix('.srt').unlink()
        video.unlink()
        return target


def launch(args):
    if args.command == 'save':
        run = args.run if args.run.is_dir() else RUNS / args.run
        print('Moved to', move_video(run, args.destination))
        return
    if args.command == 'history':
        rows = history()
        for row in rows:
            print(clean(f"{row['status']:12} {row['run'].name}  {row.get('video', '')}"))
        if not rows:
            print('No automatic runs yet.')
        return
    if sys.platform != 'linux':
        raise ValueError('Local generation requires Linux, systemd and NVIDIA CUDA/NVENC.')
    from pakshi.workflow import execute, initialize
    from pakshi.workflow_stages import dump
    if args.command == 'generate':
        source = args.source.expanduser().resolve()
        if not source.is_file() or source.suffix.lower() not in ('.md', '.markdown'):
            raise ValueError('Choose an existing Markdown file (.md or .markdown).')
        if not source.read_text(encoding='utf-8').strip():
            raise ValueError('The note is empty.')
        ready(args.provider)
        run = args.run_dir or new_run(source)
        initial = initialize(source, run, automatic=True, provider=args.provider, model=args.model, ollama_url=args.ollama_url,
                             effort=args.effort, vision_model=args.vision_model)
        action = 'start'
    else:
        run = args.run if args.run.is_dir() else RUNS / args.run
        initial = json.loads((run / 'workflow/initial.json').read_text())
        if not initial['settings'].get('automatic'):
            raise ValueError('This is a supervised run. Use workflow resume.')
        snapshot = execute(run, 'status')
        state = snapshot['state']
        if state and state['completion'].get('status') == 'completed':
            print('Video:', state['artifacts']['video']['path'])
            return
        ready(initial['settings']['provider'], not state or 'timing' not in state['artifacts'])
        action = 'recover' if state else 'start'
    progress = run / 'workflow/progress.json'
    print('Run:', run, flush=True)
    settings = initial['settings']
    record = dict(status='running', model=settings['model'], provider=settings['provider'],
                  effort=settings['reasoning_effort'] if settings['provider'] == 'codex' else None, steps={})

    def update(**fields):
        record.update(fields, updated=time.time())
        dump(progress, record)

    def event(item):
        node = item['node']
        if node in STAGES:
            record['steps'][node] = item['phase']
            update(node=node, attempt=item['attempt'])
            if item['phase'] == 'running':
                attempt = item['attempt']
                print(STAGES[node], f'· attempt {attempt}' if attempt else '', flush=True)

    update()
    try:
        state = execute(run, action, progress=event)['state']
        if state['completion'].get('status') != 'completed':
            raise ValueError(state['completion'].get('message', 'Workflow did not finish.'))
        video = Path(state['artifacts']['video']['path'])
        update(status='completed', video=str(video))
    except KeyboardInterrupt:
        update(status='cancelled', message='Cancelled. Saved attempts retained.')
        raise SystemExit(130)
    except Exception as error:
        message = clean(error) or type(error).__name__
        update(status='failed', message=message)
        raise ValueError(f'{message} (run {run.name})') from error
    print('Video:', video)
    print('Subtitles:', video.with_suffix('.srt'))
    if getattr(args, 'output', None):
        print('Copied to:', export_pair(video, args.output.expanduser(), run.name))
