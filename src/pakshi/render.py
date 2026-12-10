"""Render inspected local code. Environment cleanup is not a security sandbox."""

import ast
import json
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
        sys.executable, "-m", "pakshi.render_frames", "render", "-ql", "--renderer", "cairo",
        "--format", "png-sequence", "--disable_caching", "--progress_bar", "none",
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
                def execute(command, stage):
                    output.write(f"Stage: {stage}\nCommand: {json.dumps(command)}\n")
                    output.flush()
                    result = subprocess.run(
                        command, cwd=folder, env=environment, stdout=output,
                        stderr=subprocess.STDOUT, timeout=timeout, check=False,
                    )
                    if result.returncode:
                        raise ValueError(f"{stage} exited with code {result.returncode}")

                options = ["-an", "-c:v", "h264_nvenc", "-preset", "p5",
                           "-rc", "vbr", "-cq", "18", "-b:v", "0", "-g", "15",
                           "-bf", "0", "-pix_fmt", "yuv420p"]
                execute(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
                         "-i", "color=c=black:s=854x480:r=15", "-t", "1",
                         *options, "-f", "null", "-"], "NVENC preflight (no CPU fallback)")
                execute(command, "Manim PNG render")
                sequences = list(media.glob("images/**/MainScene"))
                sequences = [path for path in sequences if path.is_dir() and list(path.glob("*.png"))]
                if len(sequences) != 1:
                    raise ValueError("Manim did not produce one PNG sequence")
                frames = sorted(sequences[0].glob("*.png"))
                numbers = [int(frame.stem) for frame in frames]
                if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
                    raise ValueError("PNG sequence has missing or unordered frame numbers")
                video = media / "MainScene.mp4"
                execute(["ffmpeg", "-hide_banner", "-loglevel", "error", "-n",
                         "-framerate", "15", "-start_number", str(numbers[0]),
                         "-i", str(sequences[0] / "%04d.png"), *options,
                         "-movflags", "+faststart", str(video)], "NVENC export")
                if not video.exists() or video.stat().st_size == 0:
                    raise ValueError("NVENC did not produce a nonempty MainScene.mp4")
                output.write(f"PNG frames: {len(frames)}\nVideo: {video}\n")
        return video
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"Render stage exceeded {timeout} seconds; see {log}") from error
    except (OSError, ValueError) as error:
        raise ValueError(f"{error}; see {log}") from error
    finally:
        # Convenient latest log; the numbered original is always retained.
        shutil.copyfile(log, run_dir / "render.log")
