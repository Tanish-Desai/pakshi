"""Run only the scene in a private Linux namespace. Keep encoding on the host."""
from pathlib import Path
import os
import stat
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def sandbox():
    if sys.platform != 'linux' or not Path('/usr/bin/bwrap').is_file():
        raise ValueError('Automatic rendering needs Linux and /usr/bin/bwrap (bubblewrap).')
    args = ['/usr/bin/bwrap', '--unshare-all', '--unshare-user', '--disable-userns', '--die-with-parent',
            '--new-session', '--cap-drop', 'ALL', '--clearenv',
            '--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp', '--chdir', '/tmp',
            '--setenv', 'HOME', '/tmp', '--setenv', 'LANG', 'C.UTF-8',
            '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'OPENBLAS_NUM_THREADS', '1']
    for path in ('/usr/bin', '/usr/lib', '/usr/lib64', '/usr/share', '/etc/fonts',
                 '/etc/ld.so.cache', '/var/cache/fontconfig'):
        if Path(path).exists():
            args += ['--ro-bind', path, path]
    for name in ('bin', 'lib', 'lib64'):
        args += ['--symlink', 'usr/' + name, '/' + name]
    return args


def scene_command(code, media=None):
    args = sandbox()
    # Only expose dependencies, Pakshi runtime and one immutable scene.
    python = Path(sys.executable).resolve()
    if not python.is_relative_to('/usr/bin') or sys.prefix == sys.base_prefix:
        raise ValueError('Use a virtual environment created with /usr/bin/python3.12 for isolation.')
    for source, dest in ((Path(sys.prefix) / 'lib', '/env/lib'),
                         (Path(sys.prefix) / 'pyvenv.cfg', '/env/pyvenv.cfg'),
                         (ROOT / 'src/pakshi', '/app/src/pakshi'),
                         (ROOT / 'pakshi.py', '/app/pakshi.py'),
                         (ROOT / 'assets/icons', '/app/assets/icons'),
                         (code, '/scene/scenes.py')):
        args += ['--ro-bind', str(source), dest]
    args += ['--symlink', str(python), '/env/bin/python']
    if media is None:
        args += ['--setenv', 'PAKSHI_PREFLIGHT', '1']
        options = ['-s', '--dry_run', '--media_dir', '/tmp/media']
    else:
        media.mkdir(parents=True, exist_ok=False)
        args += ['--bind', str(media), '/frames']
        options = ['--renderer', 'cairo', '--format', 'png-sequence',
                   '--media_dir', '/frames', '--output_file', 'MainScene']
    return [*args, '--', '/env/bin/python', '-I', '/app/pakshi.py', '--module',
            'pakshi.render_frames', 'render', '-ql', '--disable_caching',
            '--progress_bar', 'none', *options, '/scene/scenes.py', 'MainScene']


def probe():
    # Test the actual mounts and interpreter before making a paid request.
    command = scene_command(ROOT / 'pakshi.py')
    result = subprocess.run(command[:command.index('-I')] + ['-I', '-c',
        'import importlib.util; assert importlib.util.find_spec("manim")'],
        capture_output=True, text=True, timeout=10)
    if result.returncode:
        raise ValueError('Cannot start isolated Manim. Check bubblewrap and user namespaces. '
                         + result.stderr[-400:])


def check_outputs(directory):
    # Do not let the encoder follow links out of the writable frame directory.
    for root, dirs, files in os.walk(directory, onerror=raise_error):
        for name in dirs + files:
            info = (Path(root) / name).lstat()
            if not (stat.S_ISDIR(info.st_mode) or
                    (stat.S_ISREG(info.st_mode) and info.st_nlink == 1)):
                raise ValueError('Unsafe file in isolated Manim output')


def raise_error(error):
    raise error
