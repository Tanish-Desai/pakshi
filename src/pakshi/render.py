"""Render inspected local code. Environment cleanup is not a security sandbox."""

import ast
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from pakshi.checkout import module_command
from pakshi.storyboard import check_run_plan, check_storyboard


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


def render_run(run_dir: Path, *, code_reviewed: bool = False, isolated: bool = False, timeout: int = 300, plan_format: str | None = None, speech_timing: Path | None = None) -> Path:
    """Check inputs and render the fixed scene, retaining each attempt's output."""
    if not (code_reviewed or isolated):
        raise ValueError("inspect scenes.py before execution, then pass --code-reviewed")
    if type(timeout) is not int or timeout <= 0:
        raise ValueError("timeout must be a positive number of seconds")
    run_dir = run_dir.resolve()
    selected_format = check_run_plan(run_dir, plan_format)
    narration, audio = None, None
    narrated = selected_format == "storyboard" and check_storyboard(run_dir).get("format") == "storyboard-v3"
    if narrated:
        if speech_timing is None:
            raise ValueError("narrated rendering requires --speech-timing with retained, measured audio")
        from pakshi.speech import validate_timing
        narration, audio = validate_timing(run_dir, speech_timing.resolve())
    elif speech_timing is not None:
        raise ValueError("speech timing requires storyboard-v3")
    code = run_dir / "scenes.py"
    try:
        tree = ast.parse(code.read_text(encoding="utf-8"), filename=str(code))
    except SyntaxError as error:
        raise ValueError(f"scenes.py:{error.lineno}: {error.msg}") from error
    if not any(isinstance(node, ast.ClassDef) and node.name == ENTRY_SCENE for node in tree.body):
        raise ValueError(f"scenes.py: define a top-level class {ENTRY_SCENE}(Scene)")

    if narration is not None:
        from pakshi.speech import digest
        binding = [node.value.value for node in tree.body if isinstance(node, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == 'SPEECH_MANIFEST_SHA256' for t in node.targets)
                   and isinstance(node.value, ast.Constant)]
        if binding != [digest(speech_timing)]:
            raise ValueError('scenes.py must bind SPEECH_MANIFEST_SHA256 to the reviewed timing manifest')

    log, media = _new_log(run_dir)
    command = module_command(sys.executable, "pakshi.render_frames") + [
        "render", "-ql", "--renderer", "cairo",
        "--format", "png-sequence", "--disable_caching", "--progress_bar", "none",
        "--media_dir", str(media), "--output_file", ENTRY_SCENE,
        str(code), ENTRY_SCENE,
    ]
    try:
        with tempfile.TemporaryDirectory(prefix="pakshi-render-") as folder:
            # No inherited API keys, cloud credentials, PYTHONPATH, or user config.
            if isolated:
                from pakshi.isolation import scene_command, check_outputs
                command = scene_command(code, media / 'frames')
            environment = {
                "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.defpath]),
                "HOME": folder, "XDG_CONFIG_HOME": folder, "XDG_CACHE_HOME": folder,
                "LANG": "C.UTF-8", "TMPDIR": folder,
            }
            with log.open("w", encoding="utf-8") as output:
                output.write(f"Plan format: {selected_format}\n")
                output.write(f"Entry scene: {ENTRY_SCENE}\nIsolated: {isolated}, code review acknowledged: {code_reviewed}\n")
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
                if isolated:
                    check_outputs(media / 'frames')
                base = media / 'frames' if isolated else media
                sequences = list(base.glob("images/**/MainScene"))
                sequences = [path for path in sequences if path.is_dir() and list(path.glob("*.png"))]
                if len(sequences) != 1:
                    raise ValueError("Manim did not produce one PNG sequence")
                frames = sorted(sequences[0].glob("*.png"), key=lambda frame: int(frame.stem))
                numbers = [int(frame.stem) for frame in frames]
                if numbers != list(range(numbers[0], numbers[0] + len(numbers))):
                    raise ValueError("PNG sequence has missing or unordered frame numbers")
                if narration is not None:
                    from pakshi.speech import check_speech_log
                    output.flush()
                    check_speech_log(log.read_text(), narration)
                    if abs(len(frames)/15 - narration['total_samples']/24000) > 1/15 + 1e-6:
                        raise ValueError('video frame count differs from measured speech timeline')
                video = media / "MainScene.mp4"
                export_options = options
                audio_input = []
                if audio is not None:
                    audio_input = ['-i', str(audio)]
                    export_options = [option for option in options if option != '-an'] + [
                        '-map', '0:v:0', '-map', '1:a:0', '-c:a', 'aac', '-b:a', '160k',
                        '-af', 'apad', '-t', str(len(frames)/15)]
                execute(["ffmpeg", "-hide_banner", "-loglevel", "error", "-n",
                         "-framerate", "15", "-start_number", str(numbers[0]),
                         "-i", str(sequences[0] / "%04d.png"), *audio_input, *export_options,
                         "-movflags", "+faststart", str(video)], "NVENC export")
                if not video.exists() or video.stat().st_size == 0:
                    raise ValueError("NVENC did not produce a nonempty MainScene.mp4")
                if narration is not None:
                    from pakshi.subtitles import export_subtitles
                    subtitle = export_subtitles(run_dir, speech_timing, video.with_suffix('.srt'))
                    output.write(f"Subtitles: {subtitle}\n")
                output.write(f"PNG frames: {len(frames)}\nVideo: {video}\n")
        return video
    except subprocess.TimeoutExpired as error:
        raise ValueError(f"Render stage exceeded {timeout} seconds; see {log}") from error
    except (OSError, ValueError) as error:
        raise ValueError(f"{error}; see {log}") from error
    finally:
        # Convenient latest log; the numbered original is always retained.
        shutil.copyfile(log, run_dir / "render.log")
