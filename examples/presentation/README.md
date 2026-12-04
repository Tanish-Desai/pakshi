# Presentation helper check

This hand-authored synthetic sample checks helper behavior, not chapter factual
accuracy or an end-to-end LLM workflow. It exercises draw/fade entrances, a state
change, typed headers/rows, reading holds, and faded exits. See
[the helper guide](../../docs/presentation.md).

Local verification (2026-12-05): `runs/presentation_helpers_002/` retains the
14.6-second NVENC video, log, checks, and eight decoded visual samples. Full
decode, 35 helper events, actual video duration versus timeline, and source audit
passed. Samples show partial typing, complete aligned headers/rows, and fades
without clipping. No continuous playback or independent visual review claimed.

The initial sample in `runs/presentation_helpers_001/` exposed omitted PNG hold
frames. The retained second run uses the existing explicit PNG hold workaround
in the sample's `wait` override. This is not a shared renderer fix. The helper
itself delegates waits to its supplied scene.

To repeat: inspect this code and the helper, perform the NVENC preflight in
[rendering guidance](../../docs/rendering.md), export `MainScene` as a 480p/15fps
PNG sequence to a new run folder, then encode those frames with `h264_nvenc`.
Do not use the legacy direct-MP4 CLI for this sample.

```bash
python -m pakshi.presentation_checks RUN_DIR/render.log \
  --code examples/presentation/scenes.py --video RUN_DIR/MainScene.mp4
```

The output includes timestamp windows for transition review. Playback and source
review remain separate; passing logs cannot prove presentation quality.
