# Visual vocabulary reference sheet

Hand-authored static Manim example for the
[visual vocabulary](../../docs/visual-vocabulary.md). It shows a container,
labeled engine component, separate data shape, boundary endpoint,
annotation and connection legend. It illustrates drawing conventions only:
placement, record count and connections are not an AWS architecture claim.

`build_sheet()` constructs ordinary objects; `MainScene` places the static
sheet on black. The direct `add` is intentional for this reference, which has
no entrances, exits, reading holds or explanatory sequence. It is not a chapter
presentation-helper example, reusable renderer or end-to-end LLM result.
All marks are local geometric shapes; no external assets or usage terms apply.
The engine uses a labeled-shape fallback, pending the separate icon-pack choice;
this example does not create custom icons or select a catalogue.

Verification on 2026-12-08: Python syntax and non-rendering Manim object/geometry
checks performed (frame bounds, label containment and separation). No render,
image, video, GPU preflight or export performed, as requested by the user.
Rendered legibility at 480p, final appearance and user visual acceptance remain
open. Object bounds alone do not establish these qualities.

If later rendering is requested, inspect the code and follow
[rendering guidance](../../docs/rendering.md). A still inspection is sufficient
for the sheet; it does not require a chapter video. Any H.264 export must follow
the NVENC preflight policy. No render command was run for this change.
