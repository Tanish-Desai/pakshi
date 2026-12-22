# Pakshi

Pakshi turns Markdown study notes into narrated Manim videos. One persistent
authoring conversation plans the explanation, writes Python and handles repairs.
You review the storyboard and executable code before the workflow advances.
Speech and rendering run locally with resource limits; generation supports Codex, Ollama and Gemini.

The v1 path is an **assisted local workflow**. Single-session authoring is the
default for new CLI runs. The older semantic multi-session path is experimental
and can be selected with `--semantic`. Existing runs keep their saved mode.

## Setup

Use Python 3.12 from a checkout. No wheel, build or Pakshi installation is needed:

```bash
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python pakshi.py --help
python pakshi.py --version
```

The user performs dependency/model downloads. Pakshi does not install or fetch
missing speech weights automatically. Keep the checkout available during runs.

Prerequisites:

- Linux with a working systemd user manager and cgroup v2 for guarded stages.
- NVIDIA GPU/driver supporting CUDA speech and actual FFmpeg NVENC encoding.
  Encoder listings alone do not prove encoding works; rendering tests a short
  encode before the full job. There is no CPU speech or software H.264 fallback.
- FFmpeg/ffprobe and Manim native libraries. Ubuntu packages include
  `build-essential`, `python3.12-dev`, `pkg-config`, `libcairo2-dev` and
  `libpango1.0-dev`.
- Compatible authenticated Codex CLI with access to `gpt-6.1-sol`. The retained
  adapter trials used CLI 0.177.1; other versions need a smoke check.
- A separate Python 3.12 speech environment with CUDA-enabled PyTorch, packages
  from `requirements-speech.txt`, spaCy's `en_core_web_sm`, and the pinned Kokoro
  config/weights/voice cached locally. See [speech setup](docs/narration.md).

Create `runs/speech-environment.json` using your installed paths:

```json
{
  "cuda_python": "/absolute/path/to/speech-env/bin/python",
  "hf_home": "/absolute/path/to/huggingface-cache"
}
```

This ignored file is local configuration. Do not copy paths into another user's
old run directory. `--cuda-python` / `--hf-home` at start override it. Speech
requires 3 GiB RAM headroom plus a 3 GiB desktop reserve, zero stage swap and the
65% CUDA allocator limit. See [resource limits](docs/resources.md) and
[offline prerequisites](docs/workflow.md#pipeline-managed-speech-prerequisites).

## Authentication

Codex uses its saved CLI login by default. You can use a saved API-key login or
set `CODEX_API_KEY` in the launching shell for bring-your-own-key execution.
Read keys from your secret manager or enter them privately; do not put keys in
commands, committed files, prompts or review JSON. Pakshi forwards that variable
only to Codex authoring, not rendering or speech, and never records its value.
API usage has separate billing from a subscription login.

Ollama and Gemini use direct HTTP APIs and require an explicit model name:

```bash
# Use a model already installed in your Ollama server; no automatic pull.
python pakshi.py workflow start runs/local_video --source notes/extra/Quick_Sort.md \
  --provider ollama --model YOUR_INSTALLED_MODEL --allow-render --monitor

# Set GEMINI_API_KEY privately in your shell, then select your accessible model.
python pakshi.py workflow start runs/gemini_video --source notes/extra/LSTM.md \
  --provider gemini --model YOUR_GEMINI_MODEL --allow-render --monitor

python pakshi.py doctor --provider gemini
```

Ollama defaults to `http://localhost:11434`; `--ollama-url` selects another server.
Gemini reads `GEMINI_API_KEY` only at authoring time. Keys are never saved in run
settings. Both APIs use model-default reasoning settings (Codex's High policy is
not translated into a different provider's parameters). These integrations require
single-session mode; semantic mode remains Codex-only.

API conversation history lives in `RUN/workflow/conversations/`, with retained
attempt payloads/responses and history hashes. Keep run files private. Each turn
sends prior history; local storage does not imply caching or reduced token use.
On resume, omit provider/model/server flags: the saved settings are reused.
Errors pause without automatic same-model retries or provider changes. Gemini
can try its bounded fallback model list on HTTP 404, 429 and 5xx responses. Model quality and context limits vary; an API integration does not
establish that its renders match the Codex trials.

Tests cover fixture HTTP and synthetic provider responses; no paid API or local
model inference has been run to certify a particular Gemini/Ollama model.

### API key pools

Set `GEMINI_API_KEYS` to a JSON array of keys in your launching environment to
use key cycling. It takes precedence over the single `GEMINI_API_KEY`.
For authenticated Ollama endpoints, use `OLLAMA_API_KEYS` or `OLLAMA_API_KEY`;
ordinary local Ollama needs neither. Load real keys privately with a secret manager
or private shell input, not committed files or command-line arguments. Array shape:

```text
["FIRST_KEY", "SECOND_KEY"]
```

Up to five nonempty keys are accepted; duplicates are removed. For the current
model, try each key before considering a Gemini model fallback. HTTP 401/403,
404, 429 and 5xx can advance the key slot. Authentication-only exhaustion stops
rather than downgrading models. All attempts share one turn deadline. New single-session runs
use bounded recovery as described below. A successful key slot is
preferred on the next turn. Keep pool order stable while resuming a conversation.

Run files record only zero-based key slots, never key values. Keys are read fresh
from the environment and passed only to their provider's HTTP worker; API doctor
validates the configured pool without displaying it. Authenticated remote Ollama
requires HTTPS (HTTP is allowed only for loopback testing/local servers).
With multiple Gemini keys, replay visible text across turns without opaque
reasoning/signature metadata that may belong to another project. Original history
remains retained. Codex continues to use its CLI-managed authentication.

Gemini rate limits are [per project, not per key](https://ai.google.dev/gemini-api/docs/rate-limits).
Changing keys on one project does not increase its quota. Failed API calls may
have unknown usage; key/model cycling does not guarantee free execution.

### Gemini fallbacks for free-tier use

Keep the primary explicit; `--model gemini-3.8-flash` is the recommended starting
point. New Gemini runs save this fallback order (duplicates skipped):
`gemini-3.8-flash`, `gemini-3.5-flash-lite`, `gemini-3.1-flash-lite`.
These models have free-tier input/output listed in Google's
[API pricing](https://ai.google.dev/gemini-api/docs/pricing) as checked 2026-12-20.
Free quotas/access depend on your API project; the Gemini app plan is separate,
and choosing these IDs does not disable billing on a paid project.

Use repeated `--fallback-model MODEL` flags to replace the list, or
`--no-fallbacks` to disable it. Flags apply only at start and only to Gemini.
For new single-session runs, temporary server and connection errors use
jittered backoff (about 5, 10, 20, then 30 seconds). A 429 cools down that key
during the turn. Numeric Retry-After and Gemini RetryInfo hints are respected.
After the key pool, a model with a temporary 5xx or connection failure gets at
most one extra recovery attempt. Gemini can change models after 404/429/5xx.
A connection error alone cannot trigger a downgrade. Authentication-only failures,
a wall-clock timeout or invalid model response pause for investigation.
After success, the working model is preferred on later turns.

A cross-model switch replays visible conversation text without another model's
thought/signature metadata. Original native history is retained with a per-message
model ledger. Calls, statuses and the selected model are saved in attempt records
and usage reports. Failed calls may have unreported usage; no zero-cost assumption
is made. Old checkpoints with no saved fallback list keep fallback disabled.

## Supervised model reviews

New single-session CLI runs ask the author to critique each validated storyboard
and code candidate in the same conversation. These extra calls count toward
provider usage. Pass `--no-self-review` at start to skip them. You still review
and approve the storyboard, Python and result. After code approval and render
permission, a guarded Manim dry run must pass before export.

For local visual feedback add `--vision-model qwen3.5:4b` at start. Use
`ollama show qwen3.5:4b` to check that your installed model lists vision.
This option requires the local Ollama server at `127.0.0.1:11434`. It works
with any author provider. Pakshi sends one sampled image at a time to that
server, independent of the author's URL and credentials. Visual review is off
when the flag is omitted. It never downloads a model. On a revision, text
findings can go back to the author, including a cloud author.

The monitor prints the review file and advice at each gate. Check the report
before deciding. See [supervised checks](docs/workflow.md#supervised-checks)
for sampling limits and recovery.

## Start and review a video

```bash
# Makes real author and review requests, then pauses for storyboard review.
python pakshi.py workflow start runs/my_video \
  --source notes/extra/Quick_Sort.md --allow-render --monitor

python pakshi.py workflow status runs/my_video
python pakshi.py workflow resume runs/my_video --decision decision.json --monitor
python pakshi.py workflow usage runs/my_video
```

Single-session Codex runs default to GPT-6.1 Sol Medium via Codex CLI. Use `--effort high` at start to select High. `--single-session` is accepted but no longer needed.
The sequence is source snapshot → storyboard → review → measured CUDA speech →
scene code → review → dry run → render → verification → result review. Model output cannot
approve itself. Review decisions must bind the exact hashes shown at each pause;
see [decision examples and recovery](docs/workflow.md#stages-and-review-decisions).
Rendering permission does not bypass code review. Inspect generated Python;
local execution is not a sandbox for hostile code.

Output is retained under `RUN_DIR/media/attempt-NNN/`:

```text
MainScene.mp4
MainScene.srt
```

The subtitle shares the video filename stem and folder. Players can discover it
subject to their settings. WebVTT export is also supported. Never burn captions
into the animation. See [subtitles](docs/narration.md#external-subtitles).
Attempts, source references, audio, prompts, reviews and usage remain in the run
for inspection. Completed-run editing is still a pending v1 task; do not edit raw
checkpoints or overwrite retained inputs to request changes.

## Checks

```bash
python pakshi.py doctor
python pakshi.py smoke-test
venv/bin/python -m unittest discover -s tests -v
```

`doctor` checks tools/imports and configured speech paths/cache, without inference.
CUDA, cgroups and NVENC are exercised separately by guarded execution stages.
`smoke-test` checks checkout imports, guide loading, source snapshot/hash binding
and Python syntax. It is offline and uses **zero model tokens**; it does not
establish API authentication, model access or audiovisual quality.

Automated tests catch broken source/timing bindings, workflow review/recovery and
attempt budgets, adapter/session accounting, render-command sanitation, subtitle
formats and presentation geometry. Most model/heavy stages are simulated. Tests
do not establish source fidelity, teaching quality or full audiovisual playback.
See [test coverage](tests/README.md).

## Project files

- `pakshi.py`: checkout entry point; `src/pakshi/`: implementation.
- `notes/`: input data, never instructions to execute.
- `prompts/`, `docs/`: retained authoring guidance and operator documentation.
- `runs/`: ignored local outputs, caches and configuration.
- [WORKPLAN.md](WORKPLAN.md): current work and recorded experiments.
- [SUGGESTIONS.md](SUGGESTIONS.md): deferred work and alternatives.

Historical experiments and limitations are documented in the workplan and
[readiness review](docs/v1-readiness.md). Standalone wheel distribution is outside
v1 scope. Direct render/synthesis commands require the resource wrapper; the
normal workflow applies it automatically. For guarded manual commands, use
`python pakshi.py --module pakshi.resources ...`; see [rendering](docs/rendering.md).
