# Scene plan format, version 1

This remains the CLI's supported legacy JSON format. New runs can instead use
`pakshi check-storyboard RUN_DIR` with storyboard v2 directly. Rendering requires
`--plan-format storyboard` or `--plan-format json` when both files exist. New planning uses
`prompts/plan.txt` and [storyboard v2](storyboard.md); new runs need no derived JSON.
The earlier JSON prompt is preserved as `prompts/plan-v1.txt`.

Save each experiment in its own run folder. First prepare the chapter:

```bash
pakshi prepare notes/M4_03_RDS_MultiAZ_and_Read_Replicas.md runs/multi_az_001
```

The destination must not exist. A new attempt uses a new folder; there is no
force-overwrite option. Invalid UTF-8 input is rejected before creating the run.

## Saved source

`source.md` is a byte-for-byte copy. `source.json` contains:

- `format_version`: integer 1.
- `original_path`: absolute path to the original chapter, for provenance only.
- `sha256`: SHA-256 of the original bytes, also used by the plan.
- `encoding`: `utf-8`.
- `line_count`: number of physical lines.
- `lines`: objects with a one-based `number` and `text` including its line ending.

LF, CRLF, and CR separate physical lines. Blank lines and a final unterminated
line are retained; a trailing newline does not create another empty line.
Joining all numbered text and encoding it as UTF-8 reproduces the source bytes.
Markdown tables, code blocks, and diagrams are not parsed or modified.

## Plan

Create `plan.json` alongside the saved source. This illustrative synthetic plan
is not a chapter plan. Replace the hash with the saved source hash and use real
source references when planning an actual chapter.

```json
{
  "format_version": 1,
  "source_sha256": "<sha256 from source.json>",
  "title": "Synthetic movement example",
  "scenes": [
    {
      "id": "move",
      "teaching_goal": "Show a circle moving right.",
      "source_ranges": [{"start_line": 1, "end_line": 2}],
      "required_claims": ["The circle moves right."],
      "entities": [{"id": "circle", "label": "Circle"}],
      "events": [
        {
          "id": "move_right",
          "description": "Move the circle right.",
          "entity_ids": ["circle"],
          "on_screen_text": "Move right"
        }
      ]
    }
  ]
}
```

All shown fields are required; unknown fields are rejected to catch typos.
All text must be nonempty after stripping whitespace. Every list must contain
at least one item. Version is integer 1, not a string or boolean.

Scene IDs are unique across the plan. Entity and event IDs are unique within
each scene; they may be reused in other scenes. An event's entity references
must name entities in that scene. Array order defines scene and event order.
Source ranges use inclusive, one-based integer endpoints in the saved snapshot.

The teaching goal guides the explanation. Required claims record statements and
qualifications the generated animation must preserve. On-screen text is what
the viewer reads. Description explains what happens visually. Exact timing,
colours, and layout remain decisions for code generation.

Check a saved plan:

```bash
pakshi check-plan runs/multi_az_001
```

The checker recomputes the source metadata, checks it against `source.json`,
and checks the plan's hash, structure, IDs, references, and line bounds.
The original chapter may change or move without invalidating a saved snapshot.

A passing check does not establish that claims are true, cited passages support
them, qualifications are complete, or the explanation will be readable. Those
remain review tasks. No generated Python is executed by these commands.
