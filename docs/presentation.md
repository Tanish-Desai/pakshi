# Presentation rules and helpers

This small, opt-in layer controls presentation of ordinary Manim objects. It
does not choose the explanation, interpret the storyboard, or replace Manim.

First review the [storyboard's explanation choices](storyboard.md): mechanism,
relationship, comparison, text or transition, with a concrete reason and visible
evidence. Good typing/fades cannot fix a mechanism reduced to a feature table.
Use Comparison only when the reviewed lesson calls for comparison. The planning
duration report is a review signal, not a target for how much motion to add.
It requires the existing `render` dependency extra. Older chapter runs remain
reproducible with their original code.

## Structured text surfaces

Use `TextPanel(content, width=..., height=...)` for structured nodes and persistent
calculations. Decoration defaults on: dark slate fill, muted border and padding.
It preserves text size and rejects undersized panels. Use explicit shared sizes
for replacements; use `.content` to recolour text without changing the fill.
Fade/present/dismiss the entire group through Presentation. Typing still requires
a separate Text entrance with the panel retained; do not pass a VGroup to type.
`decorated=False` provides a plain group for a deliberate exception.

Use `table_frame([column widths], [header height, row heights...], center=...)`
behind separately revealed text for one coherent table; keep frame/header/rows
in the intended lifecycle. Headings, brief annotations, arrow labels and labels
already inside shapes remain plain. Never wrap individual symbols or imply
source-domain containment through an editorial background. Route connectors to
panel edges and reserve room for the padded surface, not just the text.

## Narrated workflow

For storyboard-v3, narration sets scene/beat start and end boundaries. Preserve
these presentation choices and ordinary draw/type/fade/action durations. Use
SpeechTimeline to wait on the useful completed composition until speech ends;
do not stretch animations to audio length. Bottom subtext is removed; generate
external WebVTT from measured narration. Keep labels/formulas/headings and
necessary visual qualifications. See [narration workflow](narration.md).

## Legacy silent storyboard choices

Layout template: call `p.title_scene(video_title)` once at the beginning on an
empty scene. This fixed helper centers the title at 48 pt (fits long titles),
fades in for 0.8 s, gently scales for 0.8 s, holds 2 s, fades out for 0.6 s and
pauses on empty for 0.4 s. The LLM supplies wording, not timing or choreography.
Never repeat the main title during content. Omit visible chapter/source footers;
retain provenance in source, plan/storyboard and review files. Place section
headings near the top and subtext near the bottom, reserving the expanded middle
area for visuals. Check the layout at delivered size before acceptance.

Give each entity an entrance (`draw`, `fade`, or `type`) and an exit (`fade`).
Type section headings. Fade diagram labels, numbers, short formulas/comparisons
and mechanism annotations by default, even inside a text-majority section. Use draw when
construction helps explain an object or connection. Use typing for section headings and a
substantial passage (roughly a sentence or more) or the explanatory body of a
text-heavy scene, such as differences, a comparison or a summary. A short label
inside such a scene still defaults to fade. Choose by the text's role and amount,
not merely because it is a Text object; no rigid character threshold is needed.
General text helpers must default to fade; opt into typing explicitly for each
qualifying passage.
State an exception explicitly rather than drawing every object automatically.
Avoid visible instant additions/removals, including temporary moving markers.
Do not reverse a draw, erase text, or use `Uncreate`/`Unwrite` for exits.

Introduce comparison headers before body rows. Use distinct header bands or
underlines and consistent column alignment. Fade headers and short rows;
explicitly select typing for substantial explanatory rows in text-heavy
comparisons. Reveal one row at a time, and start its static reading hold only
after all its text has finished appearing.

## Code interface

```python
from pakshi.presentation import Presentation, Comparison

p = Presentation(self)  # inside MainScene.construct
p.present(region, 'availability.region', entrance='draw')
p.present(label, 'availability.label')  # default fade
p.present(explanation, 'availability.explanation', entrance='type')
p.read_hold(4)
p.action(region.animate.shift([1, 0, 0]), seconds=0.8)
p.dismiss('availability.label', 'availability.explanation', 'availability.region')

table = Comparison(p, 'recap.comparison')
table.headers('Traditional Multi-AZ', 'Read replicas')
p.read_hold(2)
table.row('Availability', 'Read scaling', read_seconds=3)  # short cells fade
# For substantial explanatory rows, opt in with row(..., entrance='type').
table.dismiss()
p.finish()  # once at video end, after every tracked object has exited
```

Generate a top-level `MainScene(Scene)` and import these helpers rather than
copying them into each generated file. Namespace IDs with scene IDs; retain the
same ID when an entity carries across scenes. Group objects before presenting
them and do not separately register a parent and its already-visible children.
`Comparison.headers()` fades headings. `Comparison.row()` defaults to fade;
pass `entrance='type'` only for qualifying explanatory rows. It does not infer
text length or choose the treatment for the agent.
`type` accepts a single Manim `Text`; type substantial text groups item by item. `action`
accepts ordinary animations and `.animate` builders for existing objects, and
rejects animations declared as entrances/removals. Do not use it to hide objects
by setting opacity or to introduce untracked children.

Durations are rounded up to full frames. `read_hold` rejects active mobject
updaters. `dismiss` always uses FadeOut. The comparison helper checks text width,
row height, and available vertical space; shorten, wrap, or split content when
it rejects overflow instead of shrinking labels. It supports two columns only.

## Mechanical checks and visual review

Helpers emit JSON lines prefixed `PAKSHI_PRESENT` to stdout. Render logs retain
start/end timestamps for entrances, exits, actions, and reading holds. Run:

```bash
python -m pakshi.presentation_checks RUN_DIR/render.log --code RUN_DIR/scenes.py --video RUN_DIR/MainScene.mp4
# For a repaired scene, filter only the visual-review clip selection:
python -m pakshi.presentation_checks RUN_DIR/render.log --changed-prefix recap.
```

With `--video`, the checker also compares decoded duration metadata with the
logged timeline to detect omitted hold frames; this assumes a constant frame
rate, no unlogged trailing sequence, and an untrimmed export starting at time 0.
The checker rejects incomplete/overlapping actions, short declared holds,
unmatched IDs, non-fade exits, and tracked objects remaining at finish. It checks
the entire log even when changed-scene filtering is supplied. Code auditing
flags likely direct scene-operation bypasses and reverse-draw exits for review.
It is a convention check, not a security sandbox: aliases, custom opacity
changes, untracked objects, camera updaters, or incorrect declarations can escape
these checks. A log alone does not prove the pixels or timing intent are correct.

The report supplies timestamp windows around entrances/exits, filtered by ID
prefix after a repair, plus full-timeline continuity anchors. Extract/watch those
clips; use settled frames for layout/wording. Continue source checks and full
decode checks on the final video. Review changed scenes in their surrounding
context and retain a whole-video continuity/playback pass. The anchors do not
substitute for playback. Record unperformed checks honestly; samples cannot
certify smoothness, reading comfort, or understanding.

See the [synthetic sample](../examples/presentation/scenes.py). Its purpose is
helper verification, not an end-to-end LLM chapter result. NVENC preflight and
PNG export still follow [rendering guidance](rendering.md); this change does not
repair the standard runner or migrate the JSON/storyboard workflow.

## Camera detail views

Use only when the reviewed storyboard establishes necessity under
[Camera focus planning](storyboard.md#camera-focus-planning). Default to the
stationary overview; a video may use zero zooms. Availability of this API,
attention alone, or enlarging already-readable labels is not a justification.

For camera moves use `MainScene(MovingCameraScene)` and
`from pakshi.camera import CameraViews`. Ordinary scenes remain supported.

```python
views = CameraViews(p)
views.remember('overview')
views.focus('scene.table', 'scene.table_values',
            transition_id='scene.table_focus', padding=0.5, seconds=1.2)
p.read_hold(2)
# Detail actions using the existing presentation helpers.
views.return_to('overview', transition_id='scene.overview', seconds=1.2)
```

Focus IDs must be currently presented. Fit includes both dimensions, current
aspect ratio and world-space padding. Include every required label and reserve
room for later annotations with padding or a suitable visible container. Avoid
chasing changing bounds during reading. Saved views keep center and width;
returning never restores object state or removes entities. The LLM decides which
entities remain, change or exit. Off-screen entities remain tracked and must
still be deliberately dismissed at video end.

Headings/captions are ordinary scene objects: this helper does not pin them to
the screen. Explicitly retain, move, or fade them in the storyboard and include
important qualifications in the focused composition. Margins and legibility must
be checked against the current view. No camera movement during static reading;
finish moves before starting a hold. Camera logs use stable scene-prefixed
transition IDs; presentation checks include them in review clip selection.

The sample in `examples/zoom/` retains the S-012 PNG/full-redraw/still-hold
workaround using a MovingCamera subclass. A regular Camera subclass cannot
replace it. This is not a general runner repair or a screen-overlay system.

### Narrated opening

For a measured first narration segment, call `timeline.begin(title_beat_id)`
then `p.title_scene(title, speech_timeline=timeline)`. This optional argument
preserves normal entrances, scale action and minimum readable hold, then calls
`timeline.end()` while the title is visible. Only its completed hold extends.
The normal 0.6-second fade and 0.4-second pause occupy the one-second gap before
the next beat. Do not call timeline.end twice for this beat. A title clip shorter
than the normal entrance/scale/minimum hold is a timing conflict, not a reason
to speed effects up. Silent `title_scene(title)` behavior is unchanged.
