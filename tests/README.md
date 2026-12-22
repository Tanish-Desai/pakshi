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

Narration checks cover v3 script order, required narration IDs/text/visual cues,
rejection of legacy duration and pause fields, fixed one-second gap policy,
CLI extraction with source/storyboard hashes, overwrite refusal and preventing
v3 from reaching the silent renderer. No TTS or real render is run. V2 regression
checks retain their legacy duration report and mocked render handoff.

Speech checks cover measured mono WAV assembly, exact one-second gaps,
source/script/settings/audio invalidation, frame-clock rounding and visual
overrun rejection, matching scene/manifest binding and mocked NVENC/AAC audio
mapping. Real synthesis and playback are separate run-local verification.

Codex CLI adapter checks use synthetic subprocesses to cover response envelopes,
failed turns, unexpected tool activity, known setup warnings, missing responses,
timeout/cancellation (including descendants), overwrite refusal and retained
evidence. They make no model calls. The separate real probe is recorded in
[the adapter guide](../docs/codex-cli.md).

LangGraph tests use real SQLite checkpoints and fake generation/heavy services.
They cover review/hash binding, restart, crash/uncertain-attempt recovery, repair
budgets, invalidation, guarded command construction and render permission. Actual
source/storyboard validation and code parsing are tested without executing generated
Python. These tests never invoke a model, speech engine or renderer. Install the
workflow optional dependencies before running the full suite.

Persistent authoring/accounting tests cover explicit resume IDs, medium/low effort,
two stage sessions, compact context deltas, interrupted-session recovery, cumulative
CLI counter differences and aggregation without duplicate wrapper/checkpoint counts.
No reviewer model is invoked. Real CLI session smoke evidence is kept separately.

Terminal monitor tests use slow fake services and real SQLite/LangGraph streaming
to verify progress appears before a node finishes, correct medium/low display,
review/blocker summaries, preserved execution locks, plain redirected output and
TTY/interrupt cleanup. No model or heavy stages run for these checks.

Hash validation accepts matching inline-code backticks while rejecting malformed,
duplicate and wrong values; repair tests verify source metadata is resent on hash
errors. Terminal tests cover one live phase, completion-only usage and resizing.

Structured-intent tests in test_animation_plan.py cover plan budgets/lifetimes,
installed text geometry without rendering, guarded-entry AST restrictions,
compact mocked translation context, a synthetic execution clock and real SQLite
workflow gates with fake authoring/speech. They do not establish model reliability
or rendered animation quality. Legacy workflow fixtures explicitly select the
legacy setting to preserve checkpoint compatibility coverage.

Speech environment tests cover local configuration, automatic cache discovery,
explicit invalid-cache rejection, missing pinned voice files and interpreter,
and guarded prerequisite failure before synthesis. They use synthetic cache files
and mocked services; real offline prerequisite checks are separate runtime evidence.

The explanation tests cover sentence offsets and ordering, repeated cues,
legacy timing, static holds, grouped labels, repair scope, reviewer checks
and compact requests. Use the [evaluation key](../docs/explanation-benchmark.md)
for review only. The test suite does not assess student learning.

Single-session mode checks cover one shared author identity across storyboard/code
handoffs, checkpoint-like reloads and interrupted handoffs, cumulative usage
baselines across stages, changed-context delivery, Sol Medium default, direct-code
graph routing, visual revisions reusing speech, and retained review/render gates.
These are synthetic checks; they do not measure animation quality.

Single-session prompt-isolation checks inspect retained guides and delivered
requests across stage changes: dedicated prompts are selected, structured-plan
and semantic-direction guides/handoff instructions are absent, and legacy/default
modes retain their own snapshots. No model or renderer is invoked.

Structured-surface geometry tests use actual Manim shapes without rendering:
content size/identity is preserved, fixed panels keep replacement dimensions,
undersized panels are rejected, plain mode omits the surface, and table grids
have coordinated dimensions and validated row/column sizes.

Subtitle checks cover numbered SRT cues, comma timestamps, VTT compatibility,
absolute sentence offsets, overwrite refusal, unsupported extensions and automatic
same-stem SRT placement next to narrated MP4 exports. Desktop player auto-loading
is not exercised by these tests.

Checkout launcher checks run a clean temporary source copy under Python `-S`
(no site-packages or installed distribution) from a different cwd. They cover
help/version, source preparation, internal resource-command entry with a sanitized
environment and requirement-list parity with dependency metadata. No model,
CUDA, speech or rendering work is started by these checks.

Direct API authoring tests use synthetic Ollama/Gemini responses plus a local HTTP
fixture server for the real subprocess worker. They check cross-stage history and
Gemini signature preservation, explicit model selection, transcript integrity,
unknown usage, API-key isolation, malformed/truncated/tool responses and bounded
no-retry failures. They make no paid API calls, run no model inference and download
nothing. One exact-prompt-wording test was removed; operational checks retained.

Gemini fallback tests check 404/429/5xx progression, no fallback for authentication,
network/timeout, malformed or blocked output, working-model preference across
turns, cross-model visible-text replay and same-model signature preservation.
The local worker fixture checks redacted HTTP status reporting. No quota used.

Key-pool checks cover key-before-model ordering, successful-slot preference on
resume, ordered exhaustion, duplicate/invalid pool validation, missing secrets
in retained artifacts, authenticated Ollama rotation/HTTPS and real fixture-worker
bearer headers. Existing stop-condition tests protect against cycling on bad
output, blocked generation, network errors and timeouts. No real keys are used.
