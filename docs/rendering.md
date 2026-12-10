# Assisted planning, code generation, and rendering

The prompts are plain files for use by the assistant in chat. The CLI does not
call a model or generate plan/code automatically.

1. Prepare a new run with `pakshi prepare SOURCE RUN_DIR`.
2. Give the assistant `prompts/plan.txt`, `docs/storyboard.md`, its template and
   the saved source. Save `storyboard.md` (v2) with explanation choices and time estimates.
3. Run `python -m pakshi.storyboard_report RUN_DIR/storyboard.md`; review source
   support, missed visual opportunities, decorative motion and continuity in the
   same planning review. Correct before code. The duration report is not a
   semantic validator or quality gate. Run `pakshi check-storyboard RUN_DIR` with explicit scene Source lines.
   New runs need no JSON conversion. If both files exist, rendering requires
   `--plan-format storyboard` or `--plan-format json`. Legacy JSON-only planning remains
   available in `prompts/plan-v1.txt` with `docs/scene-plan.md`.
4. Give the assistant `prompts/code.txt`, the reviewed storyboard and review,
   saved source, and storyboard/presentation guides. Save `RUN_DIR/scenes.py`.
5. Inspect all code, including imports and top-level statements, before execution.
6. Run `pakshi render RUN_DIR --code-reviewed` (select `--plan-format` when both
   plans exist). The shared runner preserves PNG holds and exports with NVENC.
7. Inspect the video against the plan and saved source, then record findings in
   `review.json`. Repair and re-render as necessary. Keep factual uncertainty
   distinct from structural validity and render success.

## Runner behaviour

### FFmpeg export policy (2026-11-30)

Future H.264 exports must use `h264_nvenc`, as requested by the user. This
accelerates encoding; it does not change Cairo frame drawing. Historical run
commands remain records of how earlier files were produced.

Before rendering a full sequence, test actual encoder operation:

```bash
ffmpeg -hide_banner -loglevel error -f lavfi -i color=c=black:s=854x480:r=15 -t 1 -an -c:v h264_nvenc -pix_fmt yuv420p -f null -
```

After inspected Manim code has exported its PNG sequence, encode it with:

```bash
ffmpeg -framerate 15 -i RUN_DIR/media/attempt-NNN/images/scenes/MainScene/%04d.png -an -c:v h264_nvenc -pix_fmt yuv420p -movflags +faststart RUN_DIR/media/attempt-NNN/videos/scenes/480p15/MainScene.mp4
```

Use the actual run, frame rate, frame numbering, and a new output path; ensure
the output directory exists. Inspect decoded samples and still holds, and retain
encoding logs with the run review. Do not copy x264-specific options such as
`-x264-params asm=0` to NVENC. Quality settings need validation on a real sample.
If the driver/GPU is unavailable, report the failure without a CPU fallback.

### Shared PNG/NVENC runner (2026-12-10)

The runner performs an actual NVENC preflight before drawing, renders retained
PNG frames, then invokes FFmpeg with `h264_nvenc`. There is no CPU fallback.
GPU access is required; device restrictions can prevent preflight even when the
host GPU works. Each stage's command and output are retained in the attempt log.

A child-process image-writer adapter expands Manim's frozen-frame repetition
into individual PNGs. Scenes use normal `wait()` calls; no custom hold override
is needed. It preserves Manim's native wait/updater timing rather than imposing
static waits. The adapter is tested with Manim 0.22.1 and depends on its internal
writer API; changes to that API need verification. Fresh-camera/full-redraw
chapter overrides remain separate: no general missing-region repair is claimed.

The runner checks the saved source and plan, parses Python for syntax, requires
a top-level `MainScene` class, and invokes the current Python environment's
Manim. A syntax check does not prove safety or that the class works.

Rendering uses Cairo PNGs and a silent NVENC MP4 at 480p/15fps without opening a player.
Each external stage has a five-minute default timeout; use `--timeout SECONDS` if a reviewed scene
needs a different limit. `--code-reviewed` acknowledges inspection of the current
code; it does not perform an automated safety review.

Every attempt keeps a numbered log (`render-001.log`, etc.) and its own media
folder (`media/attempt-001/`, etc.). `render.log` is a copy of the latest attempt's
log. Re-rendering preserves earlier attempts. A failure prints a readable reason
and log path; a success prints the video path. Missing/non-contiguous PNGs, failed encoding, or a missing/empty
`MainScene.mp4` are treated as failures. PNGs remain available for inspection. The runner never writes or
marks visual checks in `review.json` automatically.

Manim runs from a temporary working directory with a temporary home/config/cache
directory. Its environment includes only PATH for the current Python environment
and system tools, HOME, XDG_CONFIG_HOME, XDG_CACHE_HOME, LANG, and TMPDIR. Inherited
API keys, cloud credentials, and PYTHONPATH are not passed through. The generated
file must not depend on a user's Manim config. New helper-based scenes require
the installed project package and its `pakshi.presentation` API; retain helper
versions with review records. Use Text rather than Tex/MathTex.

This is not a sandbox: code still has this user's filesystem and network access.
Do not use it for unreviewed code, unattended jobs, or a shared service. Stronger
isolation remains S-009 in SUGGESTIONS.md.

See `examples/workflow_setup/` for an explicitly hand-authored setup sample and
its verification record. Version 2 planning has a source-reviewed RDS example;
its new explanation choices still need a rendered playback trial.
