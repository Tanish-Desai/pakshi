# Hand-authored setup check

This five-second scene checks text, a shape, movement, and a text transition.
It contains no chapter claims and is not an end-to-end generation result.
The code was inspected before execution.

Run from the project root:

```bash
source venv/bin/activate
mkdir -p runs/setup
python -m manim -ql --disable_caching --media_dir runs/setup/media examples/setup/scenes.py SetupTest > runs/setup/render.log 2>&1
```

Output: `runs/setup/media/videos/scenes/480p15/SetupTest.mp4`.

Verified on 2026-11-26 with Python 3.12.16 and Manim 0.22.1:
render succeeded (H.264, 854 x 480, 15 fps, five seconds), full video decoded
without errors, and installed dependencies passed `pip check`.
Frames at 1.5 and 4.5 seconds were visually inspected: labels were readable,
no overlap or clipping was visible, and the circle moved right before the final
title appeared, consistent with the inspected code. Continuous playback was
not watched. This is a limited setup check, not a chapter animation review.

Logs, frame captures, and installed versions are retained in `runs/setup/`.
