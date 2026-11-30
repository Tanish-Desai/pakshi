# <Video title>

- **Format:** storyboard-v1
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

- **Visual meanings:** <shapes, colors, arrow styles and their meanings>
- **Illustrations:** <what must not imply a physical or quantitative claim>
- **Assets:** <local IDs and meanings, labeled fallbacks, or none>
- **Display title:** "<exact text>"

## Scene <id> — <title>

- **Purpose and takeaway:** <question, answer, place in the story>
- **Evidence:** <claim IDs and source ranges>
- **Visual choice:** <form and reason; why motion helps or is unnecessary>
- **Static/omitted:** <what stays still or is left out and why>
- **Opening state:** <all visible objects and caption, or empty>

| Entity ID | Exact label / appearance | Parent or attachment | Enter | Exit / carry |
|---|---|---|---|---|
| <id> | <label, or none; connector/highlight style> | <ID or none> | <beat ID> | <beat ID or destination scene and reason> |

### Beat <scene_id>.<name>

- **Intent / evidence:** <what to notice; claims and source ranges, or presentation only>
- **Before:** <required visible state>
- **Caption:** "<exact text>", `keep`, or `clear`
- **Sequence:** <ordered actions; initial pause; caption appearance; minimum
  static reading hold; action duration; settling hold; deliberate removals>
- **After:** <resulting visible state and caption>

Repeat beats as needed; avoid a second explanation hidden in stage directions.

**Closing state and transition:** <all remaining objects/caption; exits; what
carries to which scene and why; viewpoint change or explicit reset>

Repeat scenes in execution order. At the end, specify whether the final
composition holds through the cut or fades away.

## Review

- **Review record:** <relative path; source/storyboard hashes recorded there>
- **Open issues:** <issues or none>
- **Ready for code generation:** no — <what remains>

Use [the format guide](storyboard.md) for the review checklist. Remove template
instructions and replace all placeholders before review.
