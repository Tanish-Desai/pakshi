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

The next planning revision is documented in the [storyboard format](docs/storyboard.md),
with a [blank template](docs/storyboard-template.md) and a
[reviewed two-scene RDS excerpt](examples/storyboard_rds/storyboard.md).
The excerpt checks explanation planning only; it has not been rendered.
Storyboard support in prompts and the CLI is still pending, so the commands
below continue to use version 1 JSON plans.

```bash
source venv/bin/activate
pakshi prepare notes/M4_03_RDS_MultiAZ_and_Read_Replicas.md runs/multi_az_001
# After the assistant writes and reviews plan.json in that folder:
pakshi check-plan runs/multi_az_001
python -m unittest discover -s tests -v
```

`runs/multi_az_001/` has already been prepared locally. Preparation refuses an
existing run folder; use a new name for another attempt. See
[the scene plan format](docs/scene-plan.md) for metadata and plan fields.
A valid structure does not establish that a plan faithfully explains the source.

## Render inspected code

After reviewing the plan and inspecting `RUN_DIR/scenes.py`:

```bash
pakshi render RUN_DIR --code-reviewed
```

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
