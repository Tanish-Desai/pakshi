"""Zero-token checkout smoke check. No inference, speech or rendering."""
import ast
import importlib.util
import shutil
import tempfile
from pathlib import Path


def check():
    from pakshi.source import prepare_source, load_source
    from pakshi.workflow_stages import authoring_guides
    ROOT = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix='pakshi-smoke-') as folder:
        root = Path(folder)
        source = root / 'note.md'
        source.write_text('# Smoke check\nA small source snapshot.\n')
        prepare_source(source, root / 'run')
        load_source(root / 'run')
    guides = authoring_guides(single_session=True)
    assert 'prompts/single-session-code.txt' in guides
    for path in (ROOT / 'src/pakshi').glob('*.py'):
        ast.parse(path.read_text(), filename=str(path))
    return {'status': 'passed', 'model_calls': 0, 'tokens': 0,
            'checks': ['checkout imports', 'source snapshot and hash binding',
                       'single-session guide loading', 'Python source syntax'],
            'not_checked': ['model authentication/connectivity', 'GPU speech', 'rendering']}


def doctor(provider='codex'):
    from pakshi.speech_environment import resolve
    ROOT = Path(__file__).resolve().parents[2]
    from pakshi.resources import STAGE_MEMORY_MIB, memory_status
    checks = {}
    for name in ('langgraph', 'langgraph.checkpoint.sqlite', 'manim'):
        try:
            checks[name] = importlib.util.find_spec(name) is not None
        except ModuleNotFoundError:
            checks[name] = False
    checks.update({name: shutil.which(name) is not None
                   for name in (('codex',) if provider == 'codex' else ()) + ('ffmpeg', 'ffprobe', 'systemctl')})
    if provider in ('gemini', 'ollama'):
        from pakshi.api_authoring import api_keys
        try:
            api_keys(provider)
            checks[provider+'_key_configuration_valid'] = True
        except ValueError:
            checks[provider+'_key_configuration_valid'] = False
    try:
        resolve({})
        checks['configured_speech_paths_and_cache'] = True
    except (ValueError, OSError) as error:
        checks['configured_speech_paths_and_cache'] = False
        speech_issue = str(error)
    return {'status': 'passed' if all(checks.values()) else 'needs_setup', 'checks': checks,
            'ram_guard': {stage: memory_status(budget) for stage, budget in STAGE_MEMORY_MIB.items()},
            'speech_issue': locals().get('speech_issue'), 'model_calls': 0,
            'limits': 'Path/import checks only. CUDA, cgroups and NVENC are tested by guarded stages.'}
