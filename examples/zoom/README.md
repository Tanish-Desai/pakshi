# Graph/table zoom sample

Hand-authored synthetic check, not an LLM-generated chapter result. Source is
`scenes.py`; rendered run and retained logs live in `runs/zoom_sample_001/`.

Sequence: overview with y=2x and matching values; graph point moves to (2,4);
focus the table; highlight/rewrite its second row; return while retaining that
row and highlight; graph resumes at (3,6) and highlight follows the third row.
Camera return never resets content. Surrounding heading deliberately fades.

Uses CameraViews with a MovingCamera/full-redraw subclass and the existing PNG
still-hold workaround, followed by actual NVENC preflight and encoding. General
S-012 repair and pinned screen captions are outside this sample.

Attempt 001: 25.93 seconds, 854×480, 15 fps. Full decode, logged duration, all
eight raw static-hold endpoint checks passed. Inspected 13 decoded samples
including 0/25/50/75/100% of both moves and settled views. Graph context reappears
and the changed row/highlight remain. Small graph fragments at the focus-view
left edge are retained context. Continuous playback/user acceptance pending;
sampled frames cannot establish smoothness or reading comfort.
