"""Local preferences outside the checkout, run metadata and command arguments."""
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import urlsplit

DEFAULT_URL = 'http://localhost:11434'
CONFIG = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'pakshi'


def read_setting(name, default=None):
    path = CONFIG / name
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (ValueError, OSError):
        raise ValueError(f'Cannot read {path}') from None


def write_setting(name, value):
    CONFIG.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w', dir=CONFIG, delete=False) as file:
        temp = Path(file.name)
        json.dump(value, file)
    try:
        temp.replace(CONFIG / name)
    finally:
        temp.unlink(missing_ok=True)


def local_url(value=None):
    if value is None:
        value = read_setting('ollama.json', DEFAULT_URL)
    try:
        url = urlsplit(value.strip())
        if (url.scheme in ('http', 'https') and url.hostname in ('localhost', '127.0.0.1', '::1')
                and url.username is None and url.password is None and url.path in ('', '/')
                and not url.query and not url.fragment and url.port != 0):
            return f'{url.scheme}://{url.netloc}'
    except (ValueError, AttributeError):
        pass
    raise ValueError('Enter a local URL such as http://localhost:11434')
