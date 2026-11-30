# Hand-authored workflow setup sample

This is a synthetic source, plan, and scene, written by hand to check the local
tools. It is not an LLM-generated chapter explanation or a test of the prompts'
explanation quality. The code was inspected before execution.

From the project root, with venv activated:

```bash
pakshi prepare examples/workflow_setup/source.md runs/workflow_setup_002
cp examples/workflow_setup/plan.json examples/workflow_setup/scenes.py runs/workflow_setup_002/
pakshi check-plan runs/workflow_setup_002
# Inspect the copied Python before this command:
pakshi render runs/workflow_setup_002 --code-reviewed
```

Use an unused run name. The example plan hash matches this exact source file.
The first verified run is `runs/workflow_setup_001/` (local, ignored by Git).

Verification on 2026-11-26: the source and plan checks passed, the runner produced
a five-second H.264 video at 854 x 480 / 15 fps, and FFmpeg decoded all frames
without errors. Frames at 1.5 and 4.5 seconds were inspected: text was readable,
no clipping or overlaps were visible, and movement/title order matched the
inspected code and plan. Continuous playback was not watched. This limited
visual review does not establish the quality of a real chapter explanation.
