"""Resolve local speech settings and check offline prerequisites without synthesis."""
import json
import os
from pathlib import Path

from pakshi.speech import MODEL_REVISION, VOICE

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / 'runs/speech-environment.json'
FILES = ('config.json', 'kokoro-v1_0.pth', f'voices/{VOICE}.pt')


def resolve(settings):
    """Explicit run settings win; local configuration supplies missing values."""
    local = json.loads(CONFIG.read_text()) if CONFIG.exists() else {}
    if not isinstance(local, dict) or set(local) - {'cuda_python', 'hf_home'}:
        raise ValueError(f'{CONFIG}: expected only cuda_python and hf_home')
    if any(not isinstance(value, str) or not value.strip() for value in local.values()):
        raise ValueError(f'{CONFIG}: environment paths must be nonempty strings')
    interpreter = settings.get('cuda_python') or local.get('cuda_python') or os.environ.get('PAKSHI_CUDA_PYTHON')
    if not isinstance(interpreter, str) or not interpreter or not Path(interpreter).is_absolute() or not Path(interpreter).is_file() or not os.access(interpreter, os.X_OK):
        raise ValueError(f'configure an absolute installed CUDA Python in {CONFIG} or --cuda-python')
    cache = settings.get('hf_home') or local.get('hf_home') or os.environ.get('HF_HOME')
    if not cache:
        candidates = [ROOT / 'runs/.kokoro-cache', Path(os.environ.get('XDG_CACHE_HOME', str(Path.home() / '.cache'))) / 'huggingface']
        cache = next((str(p) for p in candidates if cached_files(p)), str(candidates[0]))
    if not isinstance(cache, str) or not Path(cache).is_absolute():
        raise ValueError('hf_home must be an absolute cache directory')
    if not cached_files(Path(cache)):
        raise ValueError(f'Kokoro offline prerequisites missing in {cache}: require revision {MODEL_REVISION}, files {", ".join(FILES)}. Configure hf_home; downloads are manual.')
    return {'cuda_python': str(Path(interpreter).absolute()), 'hf_home': cache}


def cached_files(cache):
    snapshot = Path(cache) / 'hub/models--hexgrad--Kokoro-82M/snapshots' / MODEL_REVISION
    return all((snapshot / name).is_file() and (snapshot / name).stat().st_size > 0 for name in FILES)


def check():
    """Called only inside the guarded CUDA interpreter; never load speech weights."""
    from importlib.metadata import version
    import torch
    import spacy
    from huggingface_hub import hf_hub_download
    from pakshi.speech import configure_cuda
    packages = {name: version(name) for name in ('kokoro', 'transformers', 'huggingface-hub', 'spacy')}
    configure_cuda(torch)
    if not spacy.util.is_package('en_core_web_sm'):
        raise ValueError('missing cached spaCy package en_core_web_sm; user installation required')
    files = {name: hf_hub_download('hexgrad/Kokoro-82M', name, revision=MODEL_REVISION, local_files_only=True) for name in FILES}
    return {'status': 'passed', 'device': 'cuda', 'gpu_memory_fraction': .65, 'packages': packages, 'model_files': files}


if __name__ == '__main__':
    import sys
    try:
        Path(sys.argv[1]).write_text(json.dumps(check(), indent=2) + '\n')
    except Exception as error:
        print(f'speech prerequisite check failed: {error}', file=sys.stderr)
        raise SystemExit(1)
