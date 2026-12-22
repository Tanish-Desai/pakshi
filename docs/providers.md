# Authoring providers and reviews

Run the commands below from the [checkout](../README.md#installation) with the main environment active.

## Model selection

Run `python pakshi.py models` for all providers or add `--provider codex`,
`--provider gemini` or `--provider ollama`. The TUI uses the same sources.
Discovery runs on startup and Refresh. No prompts or study notes are sent.

- Codex reads `codex debug models`, with the local CLI cache as a fallback.
  Only visible entries with supported effort levels appear. A listing does
  not guarantee account access.
- Gemini requests the paginated [model list](https://ai.google.dev/api/models)
  for configured keys and shows models advertising generateContent. Some
  models may lack the structured responses required for authoring.
- Ollama reads installed local tags from `/api/tags`. If unavailable, select
  Ollama, enter the loopback URL and save. Both CLIs use this address on new
  runs unless overridden with `--ollama-url`.

Use `--provider`, `--model` and, for Codex, `--effort` on either `generate`
or `workflow start`. Resuming retains the saved selection.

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
python pakshi.py workflow start runs/local_video --source examples/workflow_setup/source.md \
  --provider ollama --model YOUR_INSTALLED_MODEL --allow-render --monitor

# Set GEMINI_API_KEY privately in your shell, then select your accessible model.
python pakshi.py workflow start runs/gemini_video --source examples/workflow_setup/source.md \
  --provider gemini --model YOUR_GEMINI_MODEL --allow-render --monitor

python pakshi.py doctor --provider gemini
```

Ollama defaults to `http://localhost:11434`; `--ollama-url` selects another server.
Both APIs use model-default reasoning settings.

Select Gemini to enter a missing or rejected key. **Save key** validates one
key against the model list. **Save + add** also opens the next entry, up to
five keys. Use **Add key** to extend a working pool. The TUI saves the full
pool, including existing environment keys when adding to them. Keys are stored
as plaintext in a user-only file (`~/.config/pakshi/gemini.json`, mode 0600
on Linux). The local URL uses `ollama.json` alongside it. Both respect
`XDG_CONFIG_HOME`. Saved keys take precedence over environment keys for both
CLIs. Remove the saved key file to return to environment-only configuration.
Keys stay out of run settings. These integrations require
single-session mode; semantic mode remains Codex-only.

API conversation history lives in `RUN/workflow/conversations/`, with retained
attempt payloads/responses and history hashes. Keep run files private. Each turn
sends prior history; local storage does not imply caching or reduced token use.
On resume, omit provider/model/server flags: the saved settings are reused.
Gemini
can try its bounded fallback model list on HTTP 404, 429 and 5xx responses. Model quality and context limits vary; an API integration does not
establish that its renders match the Codex trials.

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
before deciding. See [supervised checks](workflow.md#supervised-checks)
for sampling limits and recovery.
