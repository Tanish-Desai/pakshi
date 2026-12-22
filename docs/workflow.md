# Local LangGraph workflow

The default [single-session workflow](#single-session-mode) uses one author for the storyboard and Manim Python.
The experimental semantic workflow instead compiles [visual direction](direction.md) into scenes.
LangGraph saves progress in a local SQLite database.
There is no web service, agent delegation or LangChain agent integration.

Installed/tested workflow versions: `langgraph==1.3.2` and
`langgraph-checkpoint-sqlite==3.2.0`. They are declared in the optional `workflow`
extra. For another environment, the user can install `.[workflow]` there.
For the supported checkout setup, install the external dependencies from
`requirements.txt` and run `python pakshi.py workflow ...` from the repository
root. Pakshi itself needs no pip/editable installation. Child stages enter through
the absolute checkout launcher, including in the separate CUDA interpreter.
Existing speech/render environments and cached assets remain prerequisites.

Workflow 4 stores visual direction as `animation_plan`. Review the resolved plan
and frame windows alongside the code. New semantic runs use Sol Medium for
both authors. Visual revisions replace affected beats against the previous
SHA-256. Storyboard repairs use exact text replacements. Unchanged speech
survives visual edits. Repeated validation errors pause for investigation. Older descriptions
of Luna and model-generated Python below apply to earlier runs.

## Automatic generation

The terminal app and `generate` share the single-session graph. New automatic
runs save their execution policy with the checkpoint. Manual `workflow start`
and existing supervised runs keep the decision format described below.

Pakshi checks the source and setup before the first request. Storyboard and
code critiques are mandatory. Major findings request targeted changes, as do
repairable scene failures. Code revisions reuse measured narration. Optional
`--vision-model TAG` adds local frame review. Missing required critiques,
exhausted budgets, repeated invalid changes and infrastructure failures end
the run. The limits are three storyboard drafts, five code drafts and three
render attempts. Provider recovery has its own limits. Automatic completion
records mechanical checks, never human acceptance.

`history` lists automatic projects under `runs/`. `resume NAME` or
`resume PATH` retries a failed stage after its cause is fixed. It preserves
attempt counts. An uncertain operation or exhausted budget cannot be retried
this way. Start a fresh run in those cases. Inspect `workflow/progress.json`,
`workflow/usage.json` and `workflow/attempts/` for details.

The Linux runner probes Bubblewrap before authoring. Both Manim stages run
inside the existing memory guards and private namespaces with an empty initial
environment. Read-only mounts provide system dependencies, virtual environment
libraries, Pakshi runtime, icons and scene code. Temporary storage is private.
Only the full render has a writable host frame directory. Pakshi rejects links
and special files there before FFmpeg reads frames. FFmpeg runs outside the
scene namespace for hardware encoding. Isolation failure stops generation.
This setup assumes trusted local dependencies and a private workstation.
It does not bound disk consumption or provide a multi-user hosting service.

## Single-session mode

New CLI runs default to single-session mode. `--single-session` remains an explicit alias; `--semantic` selects the experimental multi-session path.

```bash
venv/bin/python pakshi.py workflow start runs/my_single_session \
  --source notes/M4_03_RDS_MultiAZ_and_Read_Replicas.md \
  --single-session --monitor
```

This makes real Codex requests and pauses for storyboard review. It uses one
persistent `gpt-6.1-sol` conversation at **medium** effort by default (set `--effort high` on start for High) for the storyboard,
direct Manim Python, and all repairs/revisions. After storyboard approval,
guarded CUDA speech measures narration before that same conversation writes
scene code. There is no structured direction/animation-plan authoring stage.
LangGraph still schedules the steps, stores checkpoints and enforces reviews.
One conversation does not mean one model call or one uninterrupted process.

Single-session runs snapshot their own planning and code prompts:
`prompts/single-session-plan.txt` and `prompts/single-session-code.txt`.
They retain shared source, storyboard-format, narration, presentation and visual
vocabulary references. The structured animation-plan guide, semantic direction
contract, compact multi-session writing prompt, and the storyboard's measured
direction handoff section are excluded. The single-session prompts define the
narrated rules over historical silent examples in shared references. You do not
need to supply extra instructions to override another workflow.

Use a fresh run created after this prompt separation. Existing retained prompts
and conversation history are not rewritten; a single-session run with the older
prompt snapshot stops with a message to start a fresh run.

Before running, ensure the installed Codex CLI is authenticated and configure
the existing CUDA interpreter/cache in `runs/speech-environment.json` (see below).
Use `--single-session` only at start. Add `--allow-render` at start if you want
rendering permitted after exact-code approval, or grant it with the code review
decision. This does not bypass storyboard or code review. Review saved artifacts
and use hash-bound JSON decisions to resume; do not edit retained run files.
Keep the Codex session history available for subsequent revisions.

Direct-code requests in single-session mode have a 1,800-second wall-clock
limit, including targeted revisions. Other direct-code
calls retain a 900-second limit on both creation and repair. The generic repair
limit no longer shortens code turns to 600 seconds. These remain bounded calls;
timeouts pause for investigation without automatic retry or counter resets.

The single session registry is `workflow/authoring/single.json`. Stage attempts,
usage, source bindings and review decisions remain separate retained records.
Usage baselines follow the shared conversation across stage changes. Missing or
uncertain identity blocks recovery rather than creating another conversation.
New single-session runs allow three storyboard candidates and five code
candidates, including patches. API generation failures count separately, up to
three failed turns per stage. Code budget extensions remain explicit. Three
exports allow at most two rerenders after an initial export.

Resume normally, without `--single-session`; the mode is saved at start and
cannot be switched on an existing run. Existing checkpoints keep their saved paths; `--semantic` explicitly selects the experimental path for a new run. Configure installed offline speech
prerequisites as described below. Rendering still requires explicit permission
and exact-code review; resource guards and NVENC preflight still apply.

### Supervised checks

The CLI enables author critique for new single-session runs unless you pass
`--no-self-review`. The library accepts `initialize(..., self_review=True)`.
Each validated candidate gets a separate review turn in the existing session.
Review evidence is bound to the candidate hash. Major findings recommend
revision. An unavailable reviewer is recorded separately from a clean review.
These steps never approve execution or user acceptance. Inspect the saved
`workflow/attempts/critique_*/review.json` and submit a normal decision using
all hashes in the review payload, including the critique. Requesting changes
includes relevant findings alongside the overseer's feedback. The author
returns exact replacements against the current hash. Stale, ambiguous or
unchanged edits are rejected. Repeated identical errors pause for inspection.

Static checks catch common helper mistakes before review. Once the reviewer
approves code and permits rendering, Pakshi runs Manim with `-s --dry_run`
under the render limits and a clean environment. It checks speech windows,
presentation events, and tracked object bounds after actions on fixed cameras.
The preflight is a separate journaled stage. Inspect failures before requesting
changes. Its diagnostic tail accompanies code revision feedback. This check
executes Python and still requires a trusted overseer. It cannot prove that
all text remains visible or that motion is correct.

Optional `--vision-model qwen3.5:4b` uses the local Ollama server, independently
of author selection. Use a locally installed model with vision and structured
output support. The verifier decodes a midpoint per beat and up to two extra
samples near the first action and last settled state. The reviewer sees one
sample per request with beat text and expected visual evidence. Frame hashes,
timestamps, local token counts and findings are saved under `critique_result-*`.
Local inference runs on the existing Ollama server outside the render cgroup.
Author usage includes text critiques. Local frame usage stays in its own report.
Sampled frames cannot establish full playback quality, audio or synchronization.


## Commands

Start with a new run directory. This command **makes a paid/plan-limited Codex
request** and stops for storyboard review:

```bash
venv/bin/python pakshi.py workflow start runs/my_workflow \
  --source notes/M4_03_RDS_MultiAZ_and_Read_Replicas.md \
  --cuda-python /absolute/path/to/cuda-environment/bin/python
```

Experimental semantic runs use `gpt-6.1-sol` at medium effort in both sessions. Older checkpoints retain their legacy workflow. The CUDA
interpreter path is preserved without dereferencing its virtual-environment
symlink. Model and resource settings are fixed in the run configuration; missing speech paths are resolved by the pipeline before speech execution. Explicit stage permissions are recorded with approvals.
Do not edit checkpoint files or settings during a run.

Rendering is disabled by default. To permit a future run to render after code
approval, supply `--allow-render` **at start**. Alternatively, an exact-code approval decision may explicitly include
`"allow_render": true`; this grants render permission without changing other settings. Approval of the storyboard advances into real guarded speech
synthesis and then code generation; approval of code advances into rendering
only when that start-time permission was supplied. No model or heavy work is
performed by status:

```bash
venv/bin/python pakshi.py workflow status runs/my_workflow
venv/bin/python pakshi.py workflow resume runs/my_workflow --decision decision.json
```

Resume without a decision only when recovering a process interrupted outside a
review pause. Existing completed runs cannot be restarted or overwritten.
Use the same environment to resume. One OS file lock prevents concurrent workers
on the same run; each run has its own SQLite database/thread.

## Stages and review decisions

Source snapshot → generate storyboard → validate/extract script → **review** →
guarded CUDA speech → Manim Python → static checks → **review** → guarded
render → guarded mechanical verification/samples → **result review**.

In semantic mode, visual direction, layout and timing checks precede Python generation.

The source snapshot is prepared before the first graph checkpoint; the graph's
source node verifies it. Planning/code prompts and relevant guides are copied
into the run. Codex receives stage instructions, exact source metadata, selected
artifacts, measured timing for code, and relevant guides explicitly. It does not
inherit this chat's history. Structural errors feed a bounded repair request.
Code checks parse Python without importing or executing it, check the speech
manifest binding and report helper bypasses for review. They are not a security
verdict. The adapter's own execution limitations still apply.

Each review interrupt includes artifact paths/hashes and any code audit findings.
Read those artifacts before submitting a decision. Example decision shape:

```json
{
  "action": "approve",
  "reviewer": "Your name",
  "comments": "Reviewed source support and narration",
  "hashes": {"source": "COPY ALL hashes FROM THE REVIEW PAYLOAD"}
}
```

`hashes` must contain **every** artifact name and its exact SHA-256 from the
current review payload. It is not just the illustrative `source` entry above.
Alternatively use `request_changes` with a nonempty comment and `target` of
`storyboard` or `code` (storyboard review permits only storyboard revisions), or
`stop`. Regeneration retains the previous candidate and feedback. Hashes are
checked again before resume and every node; modified retained inputs must be
restored before continuing. Canonical `storyboard.md`, `narration-script.json`,
`scenes.py` and `render.log` are runner copies of retained authoritative artifacts;
do not edit them to request changes. Submit revision feedback instead.

Code-only revisions retain matching speech and require another code review.
Storyboard revisions invalidate all downstream artifacts/approvals conservatively,
even for small wording changes. Old files remain on disk as evidence.

Result approval additionally requires:

```json
"checks": {
  "visual": "passed",
  "listening": "pending",
  "continuous_playback": "pending",
  "user_acceptance": "pending"
}
```

Each value is `passed` or `pending`. All four must pass to record `accepted`;
otherwise the final state is `rendered_review_pending`. Label assistant self-review
honestly. Model output cannot grant approval. Review nodes perform no generation,
synthesis or rendering before their interrupt.

## Failures, retries and recovery

- Workflow 4 allows three calls each for storyboard and visual direction. The code review target routes to visual direction. Python entry points cost no model calls. Both automatic repairs
  and human revisions share those counters. Three render attempts maximum.
- Direct API turns have bounded recovery within their deadline (below). CLI failures and exhausted API turns pause.
  Adapter `needs_input`, resource failures and unknown execution failures pause.
- A blocker decision can `retry` after user investigation, `request_changes`
  targeting storyboard/code, or `stop`. It requires reviewer and comments;
  retry/revision comments must be nonempty. No hashes are requested for blocker
  decisions, but the existing artifacts and approvals are still checked.
- Budget exhaustion never resets counters. A new scope/budget requires an explicit
  design change or a separately authorized new run, not repeated retry decisions.
- Before any side effect, an attempt journal is reserved. A completed journal
  can be replayed without another model/heavy call. Incomplete/uncertain journals
  pause for investigation; retries consume a new attempt. This is not a guarantee
  of exactly-once cloud execution across crashes.

Attempts, responses, reports and checkpoints stay under `RUN/workflow/`.
The stage journals record the state fingerprint before work. SQLite and operation
records are local trusted state, not tamper-proof audit logs. Keep run contents
private; prompts/source, review comments and checkpoints can contain sensitive data.

## Heavy execution and verification limits

Speech uses the explicit CUDA interpreter, existing 65% allocator cap, 3 GiB RAM
cap, zero swap and 3 GiB desktop reserve. Render uses a 2 GiB cap and the existing
sanitized render child environment/NVENC preflight; verification uses 1 GiB.
No CPU synthesis or software H.264 fallback is added. Missing systemd/cgroup/GPU
facilities pause rather than weakening the limits. Child commands use
`python -m pakshi`, not the non-invoking `python -m pakshi.cli` form.

Verification checks source/audio binding, speech boundaries, presentation logs,
stream durations, frame count and full decode. It exports WebVTT and a middle
frame per narrated beat for **later manual inspection**. Chapter-specific expected
states are not inferred; their absence is recorded. Sample extraction does not
establish legibility, listening or explanation quality.

All 76 project tests passed, including 14 graph/service tests.
Implementation verification used real SQLite/LangGraph with fake model/heavy
services and actual source/storyboard/static checks. No real model invocation,
speech synthesis, Manim render, NVENC export or audiovisual review was performed
for this workflow implementation. The earlier adapter smoke check remains
separate evidence, not an end-to-end workflow result.

## Filling an omitted speech environment

A storyboard approval may supply `speech_environment` with absolute `cuda_python`
and `hf_home` paths for an already installed CUDA interpreter and cached models.
This is permitted only while the interpreter setting is empty and no speech
attempt has started. The settings are recorded with the hash-bound approval;
render permission can be granted only by a separate exact-code approval. Speech commands set `HF_HUB_OFFLINE=1` and
`TRANSFORMERS_OFFLINE=1`, and use the retained cache path explicitly. Approval
clears old revision feedback before downstream generation. The normal RAM guard
may refuse launch if 3 GiB speech budget plus 3 GiB reserve are unavailable.

A new user-requested code revision can explicitly include
`"additional_code_attempts": 1` in a hash-bound `request_changes` decision targeting
code. This adds one call to both code and total generation ceilings, records the
extension in settings/decision history and never resets existing counters. It
does not extend render limits or permit automatic fallback/retry.

## Persistent authors and token usage

New runs (workflow version 2) keep **two authoring sessions**: storyboard and code.
Each uses `gpt-6-luna`, **high** on its first generation attempt and **medium** on
subsequent revisions/repairs. A session is created only when that stage runs;
review nodes remain human decisions and ordinary validators make no model calls.
Existing version-1 runs retain their historical independent-session behavior;
the accepted excerpt is not migrated or regenerated.

Stage session IDs, working directories, last known context hashes and usage
baselines are retained in checkpoint state and `workflow/authoring/{stage}.json`.
Each invocation still gets a new numbered attempt with its prompt, schema,
response and events. Codex retains actual conversation history in its usual local
session store. Do not delete those histories while a run needs revision.
Workspaces are empty directories outside the repository; if temporary-directory
cleanup removes one, the workflow can recreate that same empty directory before
resuming the saved session ID. It never substitutes `resume --last`.

Creation supplies the source and stage guides. Revision resumes the matching
session with feedback and changed context fields (such as a revised approved
storyboard or measured timing). Unchanged guides and the model's own previous
artifact are not resent. Complete candidate artifacts are still returned and
validated locally. Runtime API snapshots and approval metadata remain available
to code creation. Changed model configuration is explicit on each invocation.

Failed/uncertain attempts do not silently start replacement sessions. The
operation journal and registry preserve identity; an interrupted turn can recover
its ID from retained events. Unknown identity pauses for investigation. If usage
baseline or delivered-context state is uncertain, counters remain unknown and
context is resent on an explicitly authorized retry rather than guessed.

Inspect token usage with:

```bash
venv/bin/python pakshi.py workflow usage runs/my_chapter
```

This produces `workflow/usage.json` with one row per generation attempt, node,
purpose, model, effort, session ID, elapsed time, status/failure, reported input,
cached input, cache-write input, output and reasoning-output counts. Totals are
grouped by stage and model/effort, with known/unknown attempt counts for each field.
The report is also refreshed after workflow execution, including interruptions.
It is derived from retained attempt files, so replaying a completed journal or
rebuilding a report cannot duplicate a call. In-progress/missing evidence remains
unknown. The command does not change approvals or launch model/heavy stages.

**Codex CLI 0.177.1 reports cumulative session usage on resumed turns.** The
adapter stores those raw counters and derives per-turn usage by subtracting the
last known baseline. Missing/decreasing counters are not treated as zero. Cached
input is a subset of input; reasoning output is retained separately and not added
again to output totals. Reports describe CLI tokens, not ChatGPT subscription
quota or monetary cost. Session persistence may improve prefix caching but does
not guarantee lower token counts or cache hits; recheck usage semantics on CLI
upgrades.

Verification: synthetic adapter/session/accounting tests plus a tiny real CLI
medium-creation/low-revision pair reused one exact session and recalled the first
artifact. No new authoring workflow render, speech or LLM reviewer was run.

## Terminal monitor

Add `--monitor` to an executing command:

```bash
venv/bin/python pakshi.py workflow start runs/my_chapter \
  --source notes/my_chapter.md --monitor

venv/bin/python pakshi.py workflow resume runs/my_chapter \
  --decision storyboard-approval.json --monitor
```

The monitor consumes custom LangGraph events in that same process. A TTY uses
an alternate-screen panel with completed phases above one current phase. The
active phase shows node, requested attempt, model/effort and elapsed time, without
token totals. After a phase ends its final duration/status are retained; authoring
phases then show that attempt's reported input/cached/output tokens (or unknown).
Validation failures are labeled needs repair with their reason, not finished.

The panel re-reads terminal dimensions and redraws bounded, non-wrapping lines;
older rows are hidden when necessary rather than stacking duplicate live rows.
On exit it restores the shell and prints one completed-phase transcript plus the
pause/result summary. Redirected output is plain start/completion event lines
without screen control codes. Unknown usage is never shown as measured zero.

Output goes to stderr and ends with the review/blocker/completion summary plus
artifact and usage-report paths. Monitor mode suppresses the usual full JSON
snapshot on stdout. Without the flag, existing JSON output is unchanged. It is
valid only for start/resume; it neither bypasses reviews nor approves them, and
cannot attach to another running process. The exclusive run lock still blocks
concurrent execution and separate status inspection. Stop at each review and
resume with a decision exactly as before. The monitor's display thread is stopped on exit/error; existing workflow and
adapter interruption/timeout behavior is unchanged. No new dependencies needed.

Storyboard source hashes may be plain or wrapped in matching Markdown backticks.
The exact 64-character lowercase hexadecimal value must match source.json, whose
own snapshot binding is checked first. Missing/malformed/duplicate fields and
actual mismatches remain errors. Hash-error feedback includes the expected value;
persistent storyboard repair also resends source and source metadata rather than
assuming the previous context is sufficient.

The legacy authoring policy is centralized in `pakshi.authoring`: GPT-6 Luna
(`gpt-6-luna`), high creation / medium revision. It applies to authoring
calls in versions 1–3. The request and checkpoint record the policy used.
Existing session IDs are reused with an explicit model override. Historical
responses, usage and approvals retain their original model/effort. Changing the
model can affect cache reuse; usage counters still preserve unknown/reset fields.
No reviewers or resource settings change with this policy.

## Structured animation path (workflow version 3)

New runs now refine the approved storyboard into a validated animation plan after
speech measurement, before constrained code generation. See
[animation-plan contract](animation-plan.md). The plan is retained and bound into
code approval. Feedback targeting code returns to plan authoring; translation
repairs reuse the validated plan. Human storyboard/code/result gates remain.
Plan authoring adds a third persistent session, its own ten-attempt budget,
monitor events and token accounting. Resource/infrastructure failures block;
invalid plans receive targeted diagnostics. Old checkpoints keep their original
path. The stopped excerpt is not restarted or migrated.

This is a bounded first vocabulary, not unrestricted Manim generation. The model
can invent content/IDs, but cannot invent executable action semantics. Richer
primitives and per-scene inference are future extensions; no local inference
backend is added in this change.

## Pipeline-managed speech prerequisites

Speech environment paths belong to local execution configuration, not review
comments. Configure them once in the ignored `runs/speech-environment.json`:

```json
{
  "cuda_python": "/absolute/path/to/cuda-environment/bin/python",
  "hf_home": "/absolute/path/to/huggingface-cache"
}
```

Explicit run settings (`--cuda-python`, `--hf-home` at start) take precedence.
Missing values come from the local file, then `PAKSHI_CUDA_PYTHON` / `HF_HOME`.
Without a cache setting, the pipeline checks the documented project cache
`runs/.kokoro-cache`, then the standard Hugging Face cache, for all three pinned
Kokoro files. An explicitly selected incomplete cache is reported, never silently
replaced. Interpreter paths preserve virtual-environment symlinks.

Before each speech attempt, the pipeline resolves and retains the environment,
checks the pinned config/checkpoint/voice files, then runs an offline prerequisite
check in the selected interpreter through `pakshi.resources`. This verifies the
speech packages, spaCy `en_core_web_sm`, accessible CUDA with the .65 allocator
limit, and Hugging Face's cached-file resolution. No model weights are loaded
and no speech is generated by this check. Logs and a report are retained inside
the attempt. Prerequisite checking uses a 1 GiB RAM budget. Synthesis uses a 3 GiB RAM
cap, 3 GiB desktop reserve and zero swap; all cache roots are passed explicitly
to the service. Failures block without downloads, fallback or automatic retry.

For an older run blocked on speech with a missing cache setting, configure the
local file and submit an ordinary speech-blocker retry decision. The next speech
attempt fills missing settings itself and retains them in its attempt/checkpoint.
No storyboard reapproval, raw checkpoint edit or run restart is required. Existing
explicit run settings remain authoritative; local configuration fills gaps only.
Review gates and rendering permissions are unchanged. The older optional
`speech_environment` review field remains compatible but is not needed for this
normal configuration/recovery path.

## Sol Medium explanation trials

The [workplan](../EXPLANATION_QUALITY_WORKPLAN.md) and [trial report](sol-medium-explanation-baseline.md) cover the seven runs.
New semantic runs snapshot [the compact guide](../prompts/explain.txt) and
require sentence numbers on direction states. A visual repair returns a base
digest and a mapping of changed beat IDs to replacement lists in `beats`.
Other beats and speech stay bound. Unnumbered historical directions retain
equal timing on replay.

Review `samples/decisions.json` alongside `frame-N.png` in the verify attempt.
Times in this index are zero-based frames at 15 fps. The three samples show
the prior state, transition and settled result. Inspect the corresponding
clip with sound. At a result gate with `sentence_cues` set, include
`"explanation": "passed"` or `"explanation": "pending"` alongside the four
existing checks. Pending leaves the run unaccepted. For a defect request a
revision with the time, expected evidence and observation. Use storyboard for
reasoning or speech and code for direction. Stop on incorrect Python execution.

## Direct API providers

New single-session runs accept `--provider ollama|gemini --model MODEL`.
Both require an explicit nonempty model. Ollama uses `/api/chat`, structured JSON,
non-streaming responses and `keep_alive: 0`; no pull/install requests are made.
`--ollama-url` defaults to `http://localhost:11434`. An existing external server's
model memory is managed by that server, not Pakshi's speech/render cgroups.
Gemini uses the fixed HTTPS generateContent endpoint, `GEMINI_API_KEY` in a header,
and JSON-schema output. No tools are offered or executed. Unexpected tool calls,
truncated/blocked/malformed responses pause without retries. Gemini HTTP 404/429/5xx
can advance through the saved fallback list; other HTTP failures pause.

The single author registry retains a UUID and digest of its per-run transcript
in `workflow/conversations/`. Gemini model content parts/signatures are preserved
for replay. Each turn sends local history plus changed context; a missing or
modified transcript blocks rather than starting a replacement conversation.
The existing attempt journal and approvals still apply, including uncertain-turn
recovery. Completed turns append to history atomically; failed HTTP attempts do
not append a guessed assistant response. Cancelling/timing out an HTTP client
does not guarantee remote inference stopped or that no provider usage occurred.

API usage is reported per request rather than subtracting Codex-style cumulative
counters. Unreported fields remain unknown; provider is included in usage rows.
API reasoning effort is model-default, not Codex High. API keys are passed only
to the HTTP child and never serialized in retained headers or payload metadata.
Redirects are refused. Errors omit server bodies that might echo credentials.
Run payloads/transcripts still contain private source and model output.

References: [Ollama chat](https://docs.ollama.com/api/chat),
[Gemini generation](https://ai.google.dev/api/generate-content),
[structured output](https://ai.google.dev/gemini-api/docs/structured-output).
Implementation checks use fixture HTTP and synthetic responses, not live-model
quality or billing checks. The zero-token smoke test remains offline.

### Gemini fallback policy

See [Gemini free-tier setup](providers.md#gemini-fallbacks-for-free-tier-use).
Default new-run candidates after the explicit primary are gemini-3.8-flash,
gemini-3.5-flash-lite and gemini-3.1-flash-lite; duplicates skipped. Selection
is saved at initialization, not recomputed on resume. Older runs remain unchanged.
Overrides: repeat --fallback-model, or --no-fallbacks; at most four fallbacks.
No cross-provider fallback. The entire
chain shares the existing generation deadline. Every subcall is journaled in
calls.json; selected_model appears in usage rows and grouping. Failed subcalls
with unknown usage remain explicitly unreported, never counted as zero.
A 404 (unavailable model), 429 or 5xx advances; other errors stop.

On model changes, request history includes prior visible user/assistant text.
Thought parts/signatures are only replayed natively to their originating model.
The original transcript is not overwritten by the simplified request view.
This text-only authoring adapter does not implement tool-call continuation.
[Google's signature guidance](https://docs.cloud.google.com/gemini/platform/models/capabilities/thinking/thought-signatures)
explains the model scope of reasoning state. No live free-tier quota or billing
checks were performed; fixture tests do not establish equal output quality.

### Key selection precedes model fallback

`GEMINI_API_KEYS` and `OLLAMA_API_KEYS` accept JSON arrays of up to five keys,
with duplicates removed; plural variables override their singular equivalents.
Local Ollama still works without a key. Key values are not run configuration:
only selected_key_slot, active_key_slot and per-call slot numbers are retained.
For each model, 401/403/404/429/5xx try remaining keys before model fallback.
After all slots fail, Gemini advances a model only if at least one failure was
404/429/5xx. All-auth failures stop. New single-session runs use jittered
exponential backoff for 429, 5xx and classified network interruptions. A 429
cooldown applies to that slot for this turn. Numeric Retry-After and RetryInfo
delays must fit the deadline. A 5xx or transient connection failure permits
one extra recovery request per model after rotating keys (up to 30 requests
with five keys and five models). Invalid output, TLS errors, 400 responses,
safety blocks and the overall deadline stop the chain. Logs omit server bodies.
Existing checkpoints keep their original retry policy.

Gemini key pools replay visible text rather than opaque signatures because keys
may belong to different projects. The native transcript is preserved. Keep key
order stable across resumes. Ollama keys are sent as Authorization: Bearer headers;
non-loopback authenticated HTTP is rejected. Doctor validates Gemini pool shape
without exposing values. Provider keys never reach render/speech children.

[Gemini limits](https://ai.google.dev/gemini-api/docs/rate-limits) apply per project,
so multiple keys do not imply independent quotas. [Ollama authentication](https://docs.ollama.com/api/authentication)
documents optional local vs bearer-authenticated cloud requests. No live quota,
key validity or generation quality claims are established by fixture tests.
