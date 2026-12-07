# Source and plan checks

Run `venv/bin/python -m unittest discover -s tests -v` from the project root.
Checks cover exact source bytes and physical lines, overwrite refusal, changed
snapshots and metadata, invalid encoding, valid synthetic plans, invalid source
ranges, duplicate IDs, unknown entity references, malformed plans, and CLI errors.
Runner checks cover review acknowledgement, invalid code/source rejection, failure
logs, timeout, missing output, preserving attempts, and excluding inherited credentials
from the subprocess environment. Mock output is not treated as a real render.
They do not establish the factual accuracy of a chapter plan.

Presentation checks cover incomplete/overlapping actions, typing before reading,
minimum holds, fade-only exits, entity lifetimes, likely code bypasses,
changed-scene review selection, and omitted video hold frames. These tests use
synthetic logs and require no Manim. The separate rendered helper check is
documented in `examples/presentation/README.md`.

Storyboard report checks cover declared treatment totals/longest text sequences,
missing fields, invalid durations/forms/IDs, historical-version rejection, and
source-hash binding. A structurally valid report does not judge the form's
teaching value, enforce animation quotas, or verify factual support.

Storyboard integration checks cover CLI validation, scene source bounds, missing
fields, invalid hashes, explicit selection when both plans exist, and rejecting
invalid plans before execution. A mocked storyboard-only render verifies the
runner handoff and selected-format log; it is not a real rendered video.
