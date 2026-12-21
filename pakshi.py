"""Run Pakshi from its checkout: python pakshi.py --help."""
from pathlib import Path
import runpy
import sys


def main():
    source = Path(__file__).resolve().parent / 'src'
    sys.path.insert(0, str(source))
    module = 'pakshi'
    # Internal stages also enter through this launcher, including from a
    # sanitized render directory or a separate CUDA Python environment.
    if sys.argv[1:2] == ['--module']:
        allowed = {'pakshi.resources', 'pakshi.render_frames', 'pakshi.plan_runtime',
                   'pakshi.speech_environment', 'pakshi.workflow_stages'}
        if len(sys.argv) < 3 or sys.argv[2] not in allowed:
            raise SystemExit('unsupported internal Pakshi module')
        module = sys.argv[2]
        sys.argv = [module, *sys.argv[3:]]
    runpy.run_module(module, run_name='__main__')


if __name__ == '__main__':
    main()
else:
    # A root script shares its name with the package. Imports (including
    # python -m pakshi.resources from the checkout) must see the real package.
    import importlib.util
    package = Path(__file__).resolve().parent / 'src' / 'pakshi'
    spec = importlib.util.spec_from_file_location(
        __name__, package / '__init__.py', submodule_search_locations=[str(package)])
    module = importlib.util.module_from_spec(spec)
    sys.modules[__name__] = module
    spec.loader.exec_module(module)
