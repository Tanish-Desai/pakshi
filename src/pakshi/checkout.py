"""Commands that locate this checkout without an installed Pakshi package."""
from pathlib import Path


def module_command(interpreter, module, *arguments):
    launcher = Path(__file__).resolve().parents[2] / 'pakshi.py'
    if not launcher.is_file():
        raise ValueError('Pakshi requires its checkout; pakshi.py is missing')
    command = [str(interpreter), str(launcher)]
    if module != 'pakshi':
        command += ['--module', module]
    return [*command, *map(str, arguments)]
