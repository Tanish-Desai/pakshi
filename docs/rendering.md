# Assisted planning, code generation, and rendering

The prompts are plain files for use by the assistant in chat. The CLI does not
call a model or generate plan/code automatically.

1. Prepare a new run with `pakshi prepare SOURCE RUN_DIR`.
2. Give the assistant `prompts/plan.txt`, `docs/scene-plan.md`, and the run's
   saved `source.md` and `source.json`. Save the resulting `plan.json` in the run.
3. Run `pakshi check-plan RUN_DIR`, then review the plan's meaning and cited
   passages. Correct the plan before code generation if needed.
4. Give the assistant `prompts/code.txt`, the reviewed plan, saved source, and
   format documentation. Save its Python as `RUN_DIR/scenes.py`.
5. Inspect all code, including imports and top-level statements, before execution.
6. Run `pakshi render RUN_DIR --code-reviewed`.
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

The current `pakshi render` command still requests Manim's direct MP4 output;
it does not select NVENC. Use the explicit PNG-sequence/FFmpeg export path for
this policy until the standard runner is integrated (P1 — Fix, linked to S-012).
This does not establish that the earlier missing-region issue is resolved.

### Existing direct MP4 runner

The runner checks the saved source and plan, parses Python for syntax, requires
a top-level `MainScene` class, and invokes the current Python environment's
Manim. A syntax check does not prove safety or that the class works.

Rendering uses Cairo, MP4, and a 480p/15fps preview without opening a player.
It has a five-minute default timeout; use `--timeout SECONDS` if a reviewed scene
needs a different limit. `--code-reviewed` acknowledges inspection of the current
code; it does not perform an automated safety review.

Every attempt keeps a numbered log (`render-001.log`, etc.) and its own media
folder (`media/attempt-001/`, etc.). `render.log` is a copy of the latest attempt's
log. Re-rendering preserves earlier attempts. A failure prints a readable reason
and log path; a success prints the video path. A successful exit without a
nonempty `MainScene.mp4` is treated as a failure. The runner never writes or
marks visual checks in `review.json` automatically.

Manim runs from a temporary working directory with a temporary home/config/cache
directory. Its environment includes only PATH for the current Python environment
and system tools, HOME, XDG_CONFIG_HOME, XDG_CACHE_HOME, LANG, and TMPDIR. Inherited
API keys, cloud credentials, and PYTHONPATH are not passed through. The generated
file must be self-contained; do not depend on a project's Manim config or local
helper imports. Use Text rather than Tex/MathTex for this first workflow.

This is not a sandbox: code still has this user's filesystem and network access.
Do not use it for unreviewed code, unattended jobs, or a shared service. Stronger
isolation remains S-009 in SUGGESTIONS.md.

See `examples/workflow_setup/` for an explicitly hand-authored setup sample and
its verification record. The prompts still need testing on the actual chapter
in Phase 2.
