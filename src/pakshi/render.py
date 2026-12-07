"""Render inspected local code. Environment cleanup is not a security sandbox."""

import ast
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from pakshi.storyboard import check_run_plan


ENTRY_SCENE = "MainScene"


def _new_log(run_dir: Path) -> tuple[Path, Path]:
    """Reserve an attempt number without replacing earlier logs or media."""
    number = 1
    while True:
        log = run_dir / f"render-{number:03d}.log"
        media = run_dir / "media" / f"attempt-{number:03d}"
        if not media.exists():
            try:
                log.touch(exist_ok=False)
                return log, media
            except FileExistsError:
                pass
        number += 1


def render_run(run_dir: Path, *, code_reviewed: bool = False, timeout: int = 300, plan_format: str | None = None) -> Path:
    """Check inputs and render the fixed scene, retaining each attempt's output."""
    if not code_reviewed:
        raise ValueError("inspect scenes.py before execution, then pass --code-reviewed")
    if type(timeout) is not int or timeout <= 0:
        raise ValueError("timeout must be a positive number of seconds")
    run_dir = run_dir.resolve()
    selected_format = check_run_plan(run_dir, plan_format)
    code = run_dir / "scenes.py"
    try:
        tree = ast.parse(code.read_text(encoding="utf-8"), filename=str(code))
    except SyntaxError as error:
        raise ValueError(f"scenes.py:{error.lineno}: {error.msg}") from error
    if not any(isinstance(node, ast.ClassDef) and node.name == ENTRY_SCENE for node in tree.body):
        raise ValueError(f"scenes.py: define a top-level class {ENTRY_SCENE}(Scene)")

    log, media = _new_log(run_dir)
    command = [
        sys.executable, "-m", "manim", "render", "-ql", "--renderer", "cairo",
        "--format", "mp4", "--disable_caching", "--progress_bar", "none",
        "--media_dir", str(media), "--output_file", ENTRY_SCENE,
        str(code), ENTRY_SCENE,
    ]
    try:
        with tempfile.TemporaryDirectory(prefix="pakshi-render-") as folder:
            # No inherited API keys, cloud credentials, PYTHONPATH, or user config.
            # Reviewed code still has normal filesystem/network access as this user.
            environment = {
                "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.defpath]),
                "HOME": folder, "XDG_CONFIG_HOME": folder, "XDG_CACHE_HOME": folder,
                "LANG": "C.UTF-8", "TMPDIR": folder,
            }
            with log.open("w", encoding="utf-8") as output:
                output.write(f"Plan format: {selected_format}\n")
                output.write(f"Entry scene: {ENTRY_SCENE}\nCode review acknowledged: yes\n")
                output.flush()
                result = subprocess.run(
                    command, cwd=folder, env=environment, stdout=output,
                    stderr=subprocess.STDOUT, timeout=timeout, check=False,
                )
        if result.returncode:
            raise ValueError(f"Manim exited with code {result.returncode}")
        videos = list(media.rglob(f"{ENTRY_SCENE}.mp4"))
        if len(videos) != 1 or videos[0].stat().st_size == 0:
            raise ValueError("Manim did not produce one nonempty MainScene.mp4")
        return videos[0]
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"Manim exceeded {timeout} seconds; see {log}") from error
    except (OSError, ValueError) as error:
        raise ValueError(f"{error}; see {log}") from error
    finally:
        # Convenient latest log; the numbered original is always retained.
        shutil.copyfile(log, run_dir / "render.log")
