# Lucide import preview

Hand-authored static Manim sheet of all 14 catalogue SVGs on black. No animation,
video export or LLM generation is involved. Original SVGs remain unchanged.

Run from the repository root:

```sh
venv/bin/python -m manim -ql -s --disable_caching --media_dir runs/icon_catalogue_preview/media examples/icons/scenes.py IconCatalogue
```

Manim needs explicit white strokes, zero fill and round caps on all icon parts.
The example uses stroke width 4 and icon height 0.85 (about 51 pixels at 480p).
Round caps preserve tiny upstream line segments used as dots in server, storage
and info icons. Initial width-2/default-cap rendering made these dots disappear.
These are display settings, not newly drawn or modified icon assets.

2026-12-08 verification: all 14 imported with Manim 0.22.1. Inspected the final
854×480 sheet: labels are readable, no overlap or clipping, strokes visible,
and tiny dots retained. Initial and revised renders remain under
`runs/icon_catalogue_001/` and `runs/icon_catalogue_002/`. A fresh-camera still and
JPEG viewing copy are in `runs/icon_catalogue_003/`. PNG tool previews sometimes
omitted labels despite nonzero label pixels in the file; inspected the JPEG copy
with all labels visible. This does not establish or fix S-012's renderer issue.
No chapter, motion or smaller-size legibility check is claimed.
