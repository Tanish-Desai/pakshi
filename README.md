# Pakshi

Pakshi turns Markdown study notes into narrated Manim videos. One persistent
authoring conversation plans the explanation, writes Python and handles repairs.
You review the storyboard and executable code before the workflow advances.
Speech and rendering run locally with resource limits; generation uses Codex.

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
requires 4 GiB RAM headroom plus a 3 GiB desktop reserve, zero stage swap and the
65% CUDA allocator limit. See [resource limits](docs/resources.md) and
[offline prerequisites](docs/workflow.md#pipeline-managed-speech-prerequisites).

## Authentication

Codex uses its saved CLI login by default. You can use a saved API-key login or
set `CODEX_API_KEY` in the launching shell for bring-your-own-key execution.
Read keys from your secret manager or enter them privately; do not put keys in
commands, committed files, prompts or review JSON. Pakshi forwards that variable
only to Codex authoring, not rendering or speech, and never records its value.
API usage has separate billing from a subscription login.

Ollama/Gemini integration is being scoped; they are not supported commands yet.

## Start and review a video

```bash
# Makes a real model request, then pauses for storyboard review.
python pakshi.py workflow start runs/my_video \
  --source notes/extra/Quick_Sort.md --allow-render --monitor

python pakshi.py workflow status runs/my_video
python pakshi.py workflow resume runs/my_video --decision decision.json --monitor
python pakshi.py workflow usage runs/my_video
```

New Codex runs use Sol High. `--single-session` is accepted but no longer needed.
The sequence is source snapshot → storyboard → review → measured CUDA speech →
scene code → review → render → verification → result review. Model output cannot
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
