"""Inspected runner: clean child environment, PNG only; no video encoding."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parent
records = []
for variant in range(8):
    media = root / f'variant-{variant}'
    if media.exists():
        raise SystemExit(f'Refusing existing output {media}')
    command = [sys.executable, '-m', 'manim', 'render', '-ql', '--renderer', 'cairo',
               '--format', 'png-sequence', '--disable_caching', '--progress_bar', 'none',
               '--media_dir', str(media), str(root / 'scenes.py'), 'MainScene']
    with tempfile.TemporaryDirectory(prefix='pakshi-probe-') as tmp:
        env = {'PATH': os.pathsep.join([str(Path(sys.executable).parent), os.defpath]),
               'HOME': tmp, 'XDG_CONFIG_HOME': tmp, 'XDG_CACHE_HOME': tmp,
               'LANG': 'C.UTF-8', 'TMPDIR': tmp, 'PROBE_VARIANT': str(variant)}
        with (root / f'variant-{variant}.log').open('x') as log:
            result = subprocess.run(command, cwd=tmp, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=60)
    frames = sorted(media.rglob('*.png'))
    records.append({'variant': variant, 'explicit_holds': bool(variant & 1),
                    'full_redraw': bool(variant & 2), 'fresh_context': bool(variant & 4),
                    'returncode': result.returncode, 'frame_count': len(frames), 'expected_frames': 120,
                    'command': command})
    print(json.dumps(records[-1]), flush=True)
(root / 'results.json').write_text(json.dumps(records, indent=2) + '\n')
