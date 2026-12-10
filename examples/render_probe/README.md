# Tiny renderer diagnostic — 2026-12-10

Hand-authored synthetic experiment, not an LLM chapter run. Local artifacts:
`runs/render_probe_001/`. Manim 0.22.1, Cairo, 854×480, 15 fps.

Eight variants independently toggle explicit still frames (bit 1), full redraw
(bit 2), and fresh Cairo contexts (bit 4). Each scene lasts eight seconds:
1 s hold, 1 s square movement, 2 s hold, 1 s zoom, 1 s hold, 1 s return,
1 s final hold. Persistent labels remain visible throughout.

| Variants | Explicit still frames | PNG count | Expected |
|---|---|---|---|
| 0, 2, 4, 6 | No | 49 | 120 |
| 1, 3, 5, 7 | Yes | 120 | 120 |

All 120 frames in variants 1, 3 and 5 match variant 7 pixel-for-pixel.
All four hold intervals in each complete variant are byte-identical internally.
Both label bands have bright pixels in every frame of all eight variants.
Inspected a 12-panel raw-frame comparison covering hold, movement and camera
states. This is sampled visual inspection, not continuous playback.

NVENC preflight failed inside the restricted environment (CUDA_ERROR_NO_DEVICE),
then passed with GPU access. Variants 0, 1 and 7 were NVENC-encoded and fully
decoded: 49 frames / about 3.266 s versus 120 frames / 8 s for both complete
variants. Across every decoded frame, 100% of raw pixels brighter than 150
retain decoded brightness above 80. This threshold check is not exact equality
or a general visual-quality test. No software H.264 fallback was used.

Installed Manim inspection explains the hold loss: CairoRenderer's frozen-frame
path passes repetition through add_frame to SceneFileWriter.write_frame; video
output uses repetition, but PNG output calls output_image only once. Four static
holds produce four PNGs rather than 75, alongside 45 animated frames = 49.

Conclusion: static-hold loss reproduced in PNG export before encoding. This
sample did not reproduce transient missing regions, and supplies no evidence
that full redraw or fresh contexts are necessary here. It does not establish
that these can be removed from all chapters. Shared renderer remains unchanged.

Scripts are retained here for inspection. To repeat, copy the scripts into a
fresh run directory, inspect them, then run run_probe.py with the project venv.
It refuses existing variant directories. check_frames.py creates raw checks and
a contact sheet. encode_probe.py requires a successful actual NVENC preflight
and GPU access; it encodes only variants 0, 1 and 7. Run records/logs retain exact
commands; generated PNGs and videos stay outside version control.

P1 — Fix, next proposal: handle still-frame repetition in the shared export path,
then verify a retained chapter before removing its redraw/context overrides.
S-012 remains open until that integration and chapter verification are complete.
