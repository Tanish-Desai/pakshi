# Visual vocabulary

This is a small drawing guide for direct Manim generation, agreed on 2026-12-08
under workplan step 3 (S-011). It defines visual meanings, not a renderer library
or an icon catalogue. Use it with the [storyboard guide](storyboard.md) and
[presentation rules](presentation.md). The reviewed source and storyboard still
decide what to explain; these drawing conventions never supply missing facts.

## Shapes and their meanings

| Kind | Default drawing | Meaning and limits |
|---|---|---|
| Container | Thin rectangular boundary, label near its top edge; little or no fill | Groups things within a named scope, such as a Region, zone or instance. Nest only when the source supports containment. A boundary alone does not claim a network or security barrier. |
| Component | Compact rounded rectangle with a label and, when useful, a simple symbol | A working part, such as engine software. Keep it distinct from its enclosing instance and from stored data. Do not turn every feature into a component. |
| Data | Small labeled stack of sheets/records; a labeled cylinder when the lesson needs a database/storage symbol | Information being stored or copied. A cylinder alone must not stand for both software and its instance. Stack size and shape do not imply record counts, capacity, disks or physical layout. |
| Interface | Small connection point on its owner's boundary, with an attached label | Where a connection reaches the represented system. The point is a diagram convention, not a claim about a physical socket. |
| Annotation | Nearby text, a short leader without an arrowhead, or a temporary outline | A definition, qualification or emphasis. An annotation is not another system entity or a flow. |

These are defaults for system diagrams, not a requirement to turn algorithms,
biology or every source concept into boxes. Use arrays, timelines and other
chapter-appropriate forms when they explain better. Record their meanings in
the same storyboard fields. Avoid extra boundaries or icons that add no meaning.

### Database endpoint and engine

- Place the endpoint dot on the database instance boundary; attach its label
  nearby and end incoming connection arrows at the dot. Move the dot, label and
  attached connectors with their owner. Do not draw the endpoint as a separate
  server, a floating title, or a second database.
- Put a labeled `SQL engine` component inside its instance. A suitable locally
  catalogued software icon can distinguish it further; retain the label. Until
  the icon catalogue is selected, use the labeled component shape. Do not draw
  a custom icon to preempt pack selection. Use an actual engine name only when
  supported by the source. An icon does not depict internal machinery.
- Show stored data separately only when the explanation needs that distinction.
  Placement inside an illustrative boundary does not establish actual storage
  topology. Do not infer that the endpoint connects to a particular internal
  component, or draw an engine-to-storage protocol, without source support.
- Keep identity and role separate. If a source-supported failover changes a
  standby's role, update the role label without silently replacing the entity.
  Endpoint continuity, routing, retries and reconnection must follow the source;
  a stationary dot does not prove uninterrupted connections.

## Connections

| Drawing | Default meaning | Required description |
|---|---|---|
| Solid arrow | Directed flow or action, such as a request or copying data | Name what flows and the direction; label it when the meaning is not immediately clear. A still arrow shows a route; it does not by itself demonstrate a completed operation. |
| Dashed arrow | Directed relationship, rather than an active flow | Name the relationship. An undirected relationship uses a dashed line without an arrowhead. A conditional path may use this style only with an explicit condition and a declared local meaning. |
| Thin line without arrowhead | Annotation leader | Connect explanatory text to the feature it describes; keep it visually separate from system connections. |

Declare the chosen styles once in **Visual meanings** and use them consistently
throughout the chapter. If the chapter needs another distinction, define a
small local variation explicitly rather than silently switching meanings.
Dashed does not inherently mean asynchronous, optional, delayed or failed.
Solid does not inherently mean synchronous or instantaneous. In particular,
use explicit `Synchronous replication` / `Asynchronous replication` wording
when supported; use source-backed event order to explain the distinction.
Do not inherit a Mermaid arrow's meaning without reviewing it.

Moving dots or records may demonstrate flow when useful. State what a marker
represents and whether it is illustrative; its count, speed, travel distance
and spacing must not imply unsupported quantities or timing. Use opposing
arrows only when both directions are supported, not as shorthand for an
unspecified connection. Remove obsolete arrows with the relationship they show.

## Color, spacing and motion

- Use a black background, white primary labels and gray boundaries/supporting
  marks. Supporting marks must remain visible at the delivered size.
- Use a small accent palette: cyan for the current interface/action and amber
  for temporary attention or a qualification. Declare any different local use.
  Retain a label, shape or text status so color is not the only distinction.
  Red may identify a source-supported failure when explicitly labeled; do not
  assign permanent primary/standby roles solely by color.
- Keep the composition compact with whitespace around it. Group related items
  rather than stretching a diagram to every edge. Do not shrink labels to make
  an overloaded layout fit: simplify, wrap or split it.
- Leave clear padding inside containers and between labels, connectors and
  arrowheads. Route arrows around labels. At the current 480p delivery size,
  start with 24–28 pt diagram labels and larger headings; these are starting
  values, not proof of legibility. Inspect at delivered size when rendering is
  authorized. Avoid zooming merely to rescue crowded layouts.
- Introduce boundaries before children. Follow the presentation helpers for
  entrances, reading holds and faded exits. Change an object's state only when
  the change explains the lesson; do not animate everything in the vocabulary.
- Track labels, points, arrows and highlights in the storyboard's existing
  entity table, including attachment, entrance and exit/carry. Preserve spatial
  identity across scenes; remove temporary annotations deliberately.

## Use in planning and code review

No new storyboard format or parser is required. In **Visual meanings**, name
the kinds used, any local variations, color roles and arrow meanings. In
**Illustrations**, state what geometry or motion must not imply. In **Assets**,
list local IDs or explicit labeled-shape fallbacks. The entity table records
ownership, exact wording and lifetimes. Use claim IDs/source ranges for factual
labels and actions; a familiar symbol is not evidence for a claim.

Before code generation, check that:

- Enclosures, software, data and interfaces cannot be mistaken for each other.
- Endpoint labels attach to boundary points; engine labels sit with software
  components inside instances. Grouping does not invent a storage architecture.
- Every arrow has an explained relationship/direction and consistent style.
- Qualifications and status remain readable without relying on color alone.
- All children, labels, connectors and annotations have clear lifetimes.

Use local Manim shapes for the fallbacks. The labeled component and record stack
in the [reference sheet](../examples/visual_vocabulary/README.md) are drawing
examples, not catalogue icons. Missing icons use labeled shapes or an asset
request before rendering. Generated code must not search for/download assets.
Asset selection/provenance (step 4), broader prompt/CLI integration (step 5),
and S-008's reusable library remain separate work.

## Reference and verification status

The hand-authored [reference-sheet code](../examples/visual_vocabulary/scenes.py)
combines an illustrative instance, SQL engine, data, endpoint and connection
legend. It is a static design reference, not a chapter or a source-backed AWS
topology. Static addition is intentional here; chapter videos still follow
the presentation rules. No render or video export was run, at the user's
request. Syntax, object construction and geometry checks are recorded in the
example README; rendered legibility and visual acceptance remain unverified.
