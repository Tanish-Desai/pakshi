# Visual direction for measured speech

Return one JSON object inside artifact. Keys are exact beat IDs in speech
order. First value is the exact title string. Each later value is an ordered
list of complete visible states. Example for a two-sentence beat

```json
{"intro":"Capacity","load":[
  {"cue":1,"heading":"One slot left","values":["A","B","–"],"marks":{"2":"free"}},
  {"cue":2,"heading":"Full","values":["A","B","C"],"marks":{"2":"new"}}]}
```

Use cue (integer sentence number within this beat, starting at 1) on every
state. Start at 1. Keep cues in order. A skipped sentence holds the previous
state. Repeat a cue only for ordered steps in one sentence. These split the
available window equally. One state changes all its parts together.
Preserve the evidence for a decision while it is explained. Let the result
appear at its own cue. A static definition or useful hold can use one state.
For each cue allow about 1.1 seconds per replacement plus reading time.
Leave another 0.54 seconds for the last fade. The supplied seconds are
relative to the beat. Do not return times, coordinates, code or other fields.

Omitted parts disappear. Repeat unchanged parts exactly to keep them in place.
Each state has optional short heading and caption and at most one diagram.
Keep relevant objects visible through a qualification. Keep words sparse.
Use a caption for a brief relation when necessary, never transcribe speech.

For an ordered collection use values (1–10 short strings or integers)
and optional marks keyed by zero-based index. Indices appear automatically.
Use very short marks on the important slots. Keep excluded values visible.
For one shared property across contiguous slots use "spans" instead of
repeated marks. Example for five values with zero-based inclusive bounds
is "spans":[[0,2,"checked"],[3,4,"next"]]. Spans use the marker row.
Do not put a mark or another span in those same slots.

For a flow use nodes with one to three components in stable order, for
example [{"id":"a","label":"Client"},{"id":"b","label":"Server","group":"Zone B"}].
Optional links maps sending node ID to the short label of its arrow to
the immediate next node. Omit inactive links. Group labels name the enclosing
box. Preserve IDs through role changes. Keep slots stable by retaining
components and changing labels. No reverse or crossing paths. Separate
distinct views where necessary. Never invent routing or facts. If the
essential evidence cannot be represented, report needs_input.
