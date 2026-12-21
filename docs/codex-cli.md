# Codex CLI generation adapter

`pakshi.codex_cli` makes one bounded generation request using the installed,
logged-in Codex CLI. It uses only Python's standard library. It does not run
LangGraph, speech, Manim, generated code, repairs or automatic retries.

## Calling it

From the project environment, after the user has installed Codex and completed
`codex login` with ChatGPT:

```python
from pathlib import Path
from pakshi.codex_cli import Request, generate

result = generate(
    Request(
        request_id="storyboard-001",
        stage="storyboard",
        model="gpt-6-luna",
        reasoning_effort="high",
        instructions="Draft a storyboard using only the supplied source.",
        context="Exact selected source passages and relevant planning guidance...",
    ),
    Path("runs/my_run/generation/storyboard-001"),
)
```

The attempt directory must not exist. The caller supplies exact context as a
string; file contents are not fetched by the model. Put source metadata/line
references in that context when required. The adapter records the exact prompt
and request; it does not check that source facts support the explanation.

Stages are `storyboard` (600 seconds), `scene_code` (900), `repair` (600), and
`probe` (120). An explicit positive finite `timeout_seconds` overrides these.
Preflight has its own 15-second limit. Cancellation accepts a `threading.Event`
via `generate(..., cancel=event)`. Timeout/cancellation terminates the Linux
process group, allowing five seconds before forced termination. Keyboard
interrupt also saves a cancellation record and propagates the interrupt.

## Response and records

The fixed model-response schema has exactly three fields:

- `status`: `completed` or `needs_input`.
- `artifact`: a string; nonempty for `completed`.
- `issues`: strings describing unresolved problems; required for `needs_input`.

The adapter independently checks this envelope. It returns those fields plus
`failure`, `metadata` and `records`. Adapter failures have status `failed` and
no accepted artifact. Failures include preflight, invocation, response,
unexpected activity, timeout and cancellation. Authentication, quota, model
access and network failures remain invocation diagnostics in the raw logs;
they are not guessed from arbitrary error prose. No model fallback occurs.
Invalid request arguments and existing attempt directories raise before launch.

Retained files: request, prompt, fixed JSON Schema, CLI command, preflight
output, JSONL events, stderr, raw final response when available, and result.
`result.json` references and hashes the other files. It does not hash itself.
Usage and thread IDs are taken from events; absent metadata stays unknown.
`requested_model` is explicit, while `reported_model` stays unknown unless an
independent model identity is available (the current event parser has none).
Record the CLI version and settings; identical requests need not yield identical
responses. Logs and prompts can contain private source material; keep them local.

## Execution limits

Standalone requests default to a fresh ephemeral session. Workflow version-2
requests set persist_session and retain one session per authoring stage. Revisions
use session_id plus session_directory and the previous cumulative session_usage
baseline. Both modes ignore user config, suppress project instructions, disable
host skill discovery and use controlled working directories outside the repository. CLI authentication remains in
its normal location; the adapter does not copy, serialize or read credentials.
The authoring environment permits CODEX_API_KEY for non-interactive BYOK while excluding other API-key overrides and desktop session state. The key value is never retained in request/command records and render children do not inherit it. Saved CLI authentication still works.
It retains only core environment, saved-login location, keyring and network/TLS
settings needed by the CLI. Do not pass this authentication environment to renders.

The invocation uses a read-only sandbox, no approval escalation, disabled web
search, command tools, apps, plugins, browser/computer use, image generation,
Code Mode host and delegation. Some settings are version-specific: verified on
Codex CLI **0.177.1**. Disabling the host deliberately causes a retained Code
Mode diagnostic. Host skill suppression is an under-development CLI feature.
Only these two known setup warnings are accepted as nonfatal `error` items.
Other error items fail; unknown non-message/non-reasoning item types fail closed.

**This is not a hostile-code sandbox or proof that all tools are absent.**
Managed configuration still applies. Unexpected tool activity is detected from
retained events after the process returns, not intercepted before execution.
Recheck restrictions after CLI upgrades or managed-policy changes. Generation
instructions prohibit tools as an additional behavioral constraint. Never use
this adapter to execute generated Python or bypass code inspection.

## Verification, 2026-12-12

All 62 project tests passed, including seven synthetic adapter tests.

The real source-bound probe explicitly requested `gpt-6.1-sol`, medium reasoning,
and returned:

> Adding a read replica can move some read requests away from the primary, while writes remain on the primary.

Final smoke attempt: `runs/codex_adapter_smoke_003/`, exit 0, completed envelope,
6.734 seconds, 7,800 input tokens and 41 output tokens reported. No command/tool
items were observed. The CLI did not independently report model identity.
The token count includes Codex harness context, not just our short prompt.

Earlier attempts are retained: 001 failed before inference because this CLI
rejected a documented configuration override; 002 returned the same correct
sentence but our initial parser rejected known setup warnings. The corrected
parser was tested and attempt 003 completed through the adapter. No network
retry, downloads, model substitution, generated-code execution or render occurred.
This probe establishes invocation/response handling, not Manim generation quality
or a complete source-to-video workflow.

## Prompt delivery correction

The title revision exposed a local stdin-delivery bug: a 0.1-second
`communicate(input=...)` poll could time out before a slow CLI consumed a large
prompt. Subsequent calls with `input=None` stopped registering stdin for writing
in the installed Python 3.12 implementation, leaving the CLI waiting for input/EOF.
A delayed-reader synthetic CLI reproduced timeout with zero events without any
network/model call. The adapter now uses the retained prompt file directly as
stdin and polls process completion independently, preserving cancellation and
wall-clock termination. A 150 KB delayed-reader regression test passes; all
77 project tests pass. Prior timeout evidence is retained unchanged.

For persistent calls, metadata retains `session_cumulative_usage` and normalized
per-turn `usage` (`usage_basis=session_delta` for resume). Unknown baselines yield
unknown per-turn usage. Explicit resume-ID mismatches fail rather than accepting
an unrelated session. See [workflow session/usage behavior](workflow.md).
