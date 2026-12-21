# <Video title>

- **Format:** storyboard-v3
- **Status:** draft
- **Scope:** <full chapter or excerpt; exclusions>
- **Source:** `source.md`, `source.json`
- **Source SHA-256:** <exact hash>

## Screenplay

- **Question:** <one connecting question>
- **Takeaway:** <answer to retain>
- **Connecting example:** <source-supported example>

| Order | Scene ID | Question answered | Why the next scene follows |
|---|---|---|---|
| 1 | <id> | <question> | <transition reason, or end> |

### Coverage

| Claim ID | Required claim and qualification | Source lines | Where visible |
|---|---|---|---|
| C1 | <claim> | <inclusive range> | <beat IDs> |

- **Omitted/combined:** <material and reason; none if applicable>
- **Unresolved source questions:** <questions, or none>

### Visual meanings and assets

- **Visual meanings:** <shapes, colors, arrow styles and their meanings;
  use [vocabulary defaults](visual-vocabulary.md), declare local variations>
- **Illustrations:** <what must not imply a physical or quantitative claim>
- **Assets:** <local IDs and meanings, labeled fallbacks, or none>
- **Display title:** "<exact text>"

## Scene <id> — <title>

- **Purpose and takeaway:** <question, answer, place in the story>
- **Source lines:** <comma-separated inclusive numbers/ranges, e.g. 5, 11–12, 47>
- **Evidence:** <claim IDs and source ranges>
- **Visual choice:** <form and reason; why motion helps or is unnecessary>
- **Static/omitted:** <what stays still or is left out and why>
- **Opening state:** <all visible objects and caption, or empty>

| Entity ID | Exact label / appearance | Parent or attachment | Enter beat / method | Exit beat / method or carry |
|---|---|---|---|---|
| <id> | <label, or none; connector/highlight style> | <ID or none> | <beat ID; draw, fade, or type> | <beat ID; fade, or destination scene and reason> |

### Beat <scene_id>.<name>

- **Intent / evidence:** <what to notice; claims and source ranges, or presentation only>
- **Before:** <required visible state>
- **Choice:** <mechanism|relationship|comparison|text|transition> — <why this form instead of an alternative>
- **Visual evidence:** <source-supported relationship/change/consequence the viewer sees; for text, why motion adds little or is unsupported>
- **Narration ID:** <scene_id>.<name>.voice
- **Narration:** <exact spoken sentence or closely connected sentences; no stage directions>
- **Visual cue:** <what starts, changes or finishes with this narration segment>
- **Sequence:** <ordered actions linked to this narration segment; explicit draw/fade/type entrances and fade exits; type section headings and text-heavy explanatory content; fade diagram labels and short mechanism annotations; reserve typing for substantial passages or text-heavy explanatory bodies and state why; retain presentation entrance/exit choices and normal motion/typing durations; no burned-in bottom subtext; finish speech before exiting the beat>
- **After:** <resulting visible state and caption>

Repeat beats as needed; avoid a second explanation hidden in stage directions.

**Closing state and transition:** <all remaining objects/caption; exits; what
carries to which scene and why; viewpoint change or explicit reset>

Repeat scenes in execution order. At the end, specify whether the final
composition holds through the cut or fades away.

## Review

- **Review record:** <relative path; source/storyboard hashes recorded there>
- **Explanation review:** <missed visual opportunities, decorative motion and unsupported implications reconsidered; corrections>
- **Narration review:** <source fidelity, wording and visual cues; audio/timing pending until TTS clips are generated and measured>
- **Open issues:** <issues or none>
- **Ready for code generation:** no — <what remains>

Use [the narration workflow](narration.md) and [the format guide](storyboard.md) for the review checklist. Remove template
instructions and replace all placeholders before review.

Default to a stationary overview; zero zooms is valid. For each zoom, justify
what necessary detail/action the overview cannot adequately communicate at the
delivered size, what the close-up enables, and why highlighting or clearer
layout would not suffice. Remove zooms with no necessary explanatory benefit.
For beats using camera movement, include in Sequence: named starting view,
focus IDs/reason, framing and annotation room, surrounding entity lifetimes,
background activity and return view/point tied to narration. State the
resulting view in After. Camera return preserves current object states.
