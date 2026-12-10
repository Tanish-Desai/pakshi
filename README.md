# Pakshi

Pakshi explores turning Markdown study notes into explanatory Manim animations.
The first experiment uses `notes/M4_03_RDS_MultiAZ_and_Read_Replicas.md` and an
assistant in chat to plan and write code. No model API key is required.

Source preparation, scene plan validation, generation prompts, and the local
render runner are implemented. The first chapter plan has been generated and
reviewed by the assistant in `runs/multi_az_001/`; its generated code and
revised 201-second silent preview are saved there too. The final video is
`media/attempt-012/videos/scenes/480p15/MainScene.mp4` within that run.
Sampled drawing/event frames and timing checks passed; the user accepted the
revised output. This revision requires the local PNG/encoding workaround
recorded in `runs/multi_az_001/render-notes.txt`; the standard runner is unchanged.
See `WORKPLAN.md` for scope, completion checks, and progress.

## Python setup

Use Python 3.12. The local environment is named `venv`:

```bash
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -e .
pakshi --help
python -m pakshi --version
```

If using uv instead of pip:

```bash
uv venv --python 3.12 venv
source venv/bin/activate
uv pip install --python venv/bin/python -e .
```

The base package uses only the Python standard library. Manim is recorded as
the `render` extra so the scaffold can be installed before native dependencies
are available. On Ubuntu, Manim's native build prerequisites include
`build-essential`, `python3.12-dev`, `pkg-config`, `libcairo2-dev`, and
`libpango1.0-dev`. Keep FFmpeg available for video inspection. Follow the
[Manim installation guide](https://docs.manim.community/en/stable/installation/uv.html)
for platform setup, then install the render extra:

```bash
python -m pip install -e '.[render]'
# Or: uv pip install --python venv/bin/python -e '.[render]'
python -m manim --version
```

Installing dependencies alone does not complete the Phase 1 setup check: a tiny
hand-authored scene must also render and be inspected. The setup check has now
passed; see `examples/setup/README.md` for the command and review limits.

## Layout

- `notes/`: supplied source material, treated as input data.
- `src/pakshi/`: CLI, source preparation, plan validation, and render runner.
- `prompts/`: the planning and code generation prompts for use in chat.
- `examples/multi_az/`: reserved for a reviewed example once proven.
- `tests/`: focused source, plan, and CLI checks.
- `runs/`: local source snapshots, plans, generated code, logs, reviews, and media.

The virtual environment and run artifacts are ignored by Git. Inspect generated
Python before running it and keep credentials out of the rendering environment.

## Source preparation and plan checks

New generations can use the [presentation helpers](docs/presentation.md) for
draw/fade/type entrances, faded exits, typed comparisons, and mechanical log
checks. A [synthetic rendered check](examples/presentation/README.md) verifies
the helper API; existing chapter runs retain their original code.

New narrated planning uses [storyboard v3](docs/storyboard.md), its
[template](docs/storyboard-template.md), and `prompts/plan.txt`.
The [RDS planning example](examples/storyboard_rds_v2/storyboard.md) demonstrates
mechanisms versus text and one responsibility comparison; it is not rendered.
See [narration workflow](docs/narration.md): scene-based script, measured TTS
speech and a fixed one-second gap between segments, including scene boundaries.
Validate with `pakshi check-storyboard RUN_DIR` and extract the script with
`pakshi extract-narration RUN_DIR RUN_DIR/narration-script.json`. No audio is
generated. Kokoro-82M with voice `af_aoede` is selected. Generate clips with
CUDA `synthesize --script-reviewed` inside the [resource guard](docs/resources.md)
(no CPU fallback), and render inspected narrated code with
`--speech-timing RUN_DIR/speech-001/timing.json`; see the narration workflow. Historical examples stay v2.
For legacy v2 only, summarize declared durations with `python -m pakshi.storyboard_report RUN_DIR/storyboard.md`.
The CLI validates storyboard v2 and v3 directly with explicit scene `Source lines` fields.
Use `pakshi check-storyboard RUN_DIR`; compatibility JSON is unnecessary.
If both planning files exist, rendering requires `--plan-format storyboard` or
`--plan-format json`. Existing JSON-only runs remain supported.
The legacy JSON prompt is `prompts/plan-v1.txt`.

```bash
source venv/bin/activate
pakshi prepare notes/M4_03_RDS_MultiAZ_and_Read_Replicas.md runs/multi_az_001
# After writing/reviewing storyboard.md in a new run:
pakshi check-storyboard RUN_DIR
# Historical JSON-only runs:
pakshi check-plan runs/multi_az_001
python -m unittest discover -s tests -v
```

`runs/multi_az_001/` has already been prepared locally. Preparation refuses an
existing run folder; use a new name for another attempt. See
[the scene plan format](docs/scene-plan.md) for metadata and plan fields.
A valid structure does not establish that a plan faithfully explains the source.

## Render inspected code

After reviewing the plan and inspecting `RUN_DIR/scenes.py` (including imports):

```bash
pakshi render RUN_DIR --code-reviewed
```

The shared runner preserves static PNG holds and exports with `h264_nvenc`
after an actual GPU preflight; there is no CPU fallback. Scenes use normal
Manim `wait()` calls. PNG frames remain available for inspection.
The fixed entry scene is `MainScene`. Each attempt retains its own log and
media folder. See [the assisted workflow](docs/rendering.md) and the
[hand-authored setup sample](examples/workflow_setup/README.md).

## Amazon RDS chapter run

The assisted workflow has also produced `runs/rds_001/media/attempt-002/MainScene.mp4`
(about 2 minutes 38 seconds). The run retains the exact source, reviewed plan,
generated Python, render commands/logs, earlier attempt, and sampled review.
See `runs/rds_001/review.json` and `render-notes.txt` for checks and reproduction.
This uses the same local export workaround. User playback feedback has been
received and is driving the screenplay/storyboard revision in `WORKPLAN.md`.

## RDS explanation-choice playback test

Latest RDS render: `runs/rds_explanation_001/media/attempt-002/MainScene.mp4`
(about 3:09, silent NVENC). It uses one responsibility comparison and visual
sequences for backup time/choice, standby takeover, read routing and capacity.
The folder retains storyboard v2, source, code/helper snapshots, earlier attempt,
logs and review. Source/mechanical and sampled visual checks passed; user
continuous playback/quality acceptance remains pending. The earlier text-heavy
helper trial is retained in `runs/rds_presentation_001/`.

## Multi-AZ storyboard trial

The revised workflow produced
`runs/multi_az_storyboard_001/media/attempt-003/MainScene-nvenc.mp4`
(3 minutes 41 seconds, silent, 480p/15 fps). Its `storyboard.md` was source/state
reviewed before code; `plan.json` is a derived compatibility artifact. The run
retains code, earlier attempts, NVENC preflight/export logs, and `review.json`.
All 18 beats, reading holds, full decode, and 42 final visual samples were checked.
User playback and quality acceptance remain pending; shared CLI/prompt migration
and the icon catalogue are not completed by this manual trial.

## Cell division trial

The user-requested biology chapter trial produced
`runs/cell_division_001/media/attempt-004/MainScene-nvenc.mp4`
(5 minutes 39.6 seconds, silent, 480p/15 fps). It uses the existing assisted
storyboard/code workflow and local PNG/NVENC workaround. The run retains its
source snapshot, 28-beat plan, generated code, earlier attempts, and review.
Full decode, event/reading checks, and 66 sampled visual checks passed;
continuous playback and user feedback remain pending. See the run's `review.json`.

## Binary-search narration test

`runs/binary_search_speech_001/media/attempt-002/MainScene.mp4` is a 3 minute
28 second narrated test using local Kokoro `af_aoede`, measured speech timing
and one-second inter-segment gaps. NVENC H.264/AAC export, full decode, cue
order/timing and persistent array glyph checks passed; 28 decoded frames were
inspected. Listening/continuous playback acceptance is pending. Both render
variants have byte-identical PNGs; suspicious previews did not prove a defect.
