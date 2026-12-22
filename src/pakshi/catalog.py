"""Read provider catalogs without submitting a prompt or downloading models."""
import asyncio
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import shutil

import httpx

from pakshi.api_authoring import api_keys
from pakshi.authoring import EFFORTS
from pakshi.provider_config import local_url


@dataclass
class Catalog:
    status: str
    models: dict = field(default_factory=dict)
    invalid: tuple = ()
    count: int = 0


def codex_models(data):
    models = {}
    for item in data['models']:
        if item.get('visibility', 'list') != 'list':
            continue
        levels = tuple(level['effort'] for level in item.get('supported_reasoning_levels', [])
                       if level['effort'] in EFFORTS)
        if levels:
            models[item['slug']] = levels
    return models


async def codex():
    executable = shutil.which('codex')
    if not executable:
        return Catalog('Install Codex CLI and sign in.')
    try:
        child = await asyncio.create_subprocess_exec(executable, 'debug', 'models',
                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        try:
            data, _ = await asyncio.wait_for(child.communicate(), timeout=8)
        finally:
            if child.returncode is None:
                child.kill()
                await child.wait()
        if not child.returncode:
            models = codex_models(json.loads(data))
            if models:
                return Catalog('CLI catalog · access depends on your login', models)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')
    try:
        models = codex_models(json.loads((home / 'models_cache.json').read_text()))
        return Catalog('Cached CLI catalog · refresh unavailable', models)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return Catalog('Cannot read the CLI catalog. Check codex login or enter a model ID.')


async def ollama():
    try:
        base = local_url()
        async with httpx.AsyncClient(trust_env=False, timeout=3) as client:
            response = await client.get(base + '/api/tags')
            response.raise_for_status()
            models = {m['name']: () for m in response.json()['models'] if m['name']
                      and 'cloud' not in m['name'].lower() and not m.get('remote_model')
                      and not m.get('remote_host')}
        return Catalog(base if models else 'No local models found.', models)
    except (OSError, httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        return Catalog('Cannot reach Ollama. Check your local server address.')


async def gemini_key(key):
    models = {}
    params = {'pageSize': 1000}
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=6) as client:
            for _ in range(10):
                response = await client.get('https://generativelanguage.googleapis.com/v1beta/models',
                                            headers={'x-goog-api-key': key}, params=params)
                if response.status_code in (400, 401, 403):
                    return Catalog('Key rejected. Check the key and API permissions.', invalid=(0,))
                response.raise_for_status()
                page = response.json()
                for item in page.get('models', []):
                    if 'generateContent' in item.get('supportedGenerationMethods', []):
                        models[item['name'].removeprefix('models/')] = ()
                if not page.get('nextPageToken'):
                    break
                params['pageToken'] = page['nextPageToken']
        return Catalog('Key verified' if models else 'No generation models available.', models)
    except (httpx.HTTPError, ValueError, TypeError, KeyError, AttributeError):
        return Catalog('Cannot fetch Gemini models. Check connectivity or quota.')


async def gemini():
    try:
        keys = api_keys('gemini')
    except ValueError:
        return Catalog('Enter a Gemini API key.')
    results = await asyncio.gather(*(gemini_key(key) for key in keys))
    invalid = tuple(i for i, result in enumerate(results) if result.invalid)
    models = {model: () for result in results for model in result.models}
    if invalid:
        status = f'Key {invalid[0]+1} rejected. Enter a replacement.'
    elif models:
        status = f'{sum(bool(r.models) for r in results)} of {len(keys)} keys verified'
    else:
        status = results[0].status
    return Catalog(status, models, invalid, len(keys))


SOURCES = {'codex': 'Codex CLI', 'gemini': 'Gemini API', 'ollama': 'Ollama'}
FETCH = {'codex': codex, 'gemini': gemini, 'ollama': ollama}


async def list_models(provider=None):
    names = [provider] if provider else list(SOURCES)
    for name, catalog in zip(names, await asyncio.gather(*(FETCH[n]() for n in names))):
        print(SOURCES[name], '·', catalog.status)
        for model, efforts in catalog.models.items():
            print(' ', model, '·', ', '.join(efforts) or 'model default')
