# Pakshi

Pakshi turns Markdown study notes into narrated animations with [Manim](https://www.manim.community/).
Pick a note in the terminal app or run one command. Pakshi writes a storyboard,
records the narration, generates Python and renders an MP4 with subtitles.
The automatic workflow runs without approval prompts.

```bash
# After installation, open the app or generate directly
python pakshi.py
python pakshi.py generate ~/Notes/quicksort.md
```

Take the [Quicksort notes](notes/extra/Quick_Sort.md). The first partition puts
the pivot `2` in its final position, but the values to its right are still
`[7, 9, 8, 3]`. An animation can follow the swaps, hold the pivot in place,
and show exactly which part of the array still needs sorting. Each step in
the storyboard points back to the passage it explains.

## How it works

By default, one model conversation stays with the project from the first
storyboard through revisions. **LangGraph** runs the steps in order and saves
progress in a local **SQLite** database for recovery after a failure.

1. **Plan the explanation.** Pakshi saves a copy of the note and prompts. The
   author breaks the explanation into short steps called beats. Each beat pairs
   narration and a visual change with source references. The author reviews the
   storyboard against the note and revises major findings.
2. **Measure the narration.** Kokoro synthesizes the checked script locally
   on CUDA. Pakshi measures the clips so the author knows how much time each
   animation has.
3. **Write the animation.** The same author writes Manim Python using those
   timings. Pakshi checks syntax and timing references. The author reviews
   the draft. Major issues trigger bounded revisions.
4. **Render and verify.** Pakshi runs a Manim dry run, tests a short NVENC
   encode, exports the video and checks timing, stream integrity and presentation
   events. It also saves sample frames. Completion records automated checks only.

Speech and rendering run on your machine. Your selected author receives the
note and relevant run artifacts. Keep run folders private. Automatic runs use
Bubblewrap to run generated Python without host networking, credentials or
access to your home directory. See [execution limits](docs/workflow.md#automatic-generation).

## Installation

Run Pakshi from the repository root. Keep the checkout in place because the
launcher reads prompts and guides from it. No Pakshi wheel or editable install
is required.

### 1. Check prerequisites

- Linux with a running systemd user manager and cgroup v2. For automatic
  generation, install `bubblewrap` with support for `--disable-userns` and allow
  Bubblewrap to create user namespaces. Use a venv based on `/usr/bin/python3.12`.
  Textual supports other desktop platforms, but local generation requires Linux.
- Python 3.12 with `venv` and development headers, a compiler, `pkg-config`,
  Cairo and Pango development libraries. On Ubuntu the native build packages
  include `build-essential pkg-config libcairo2-dev libpango1.0-dev`.
- FFmpeg and ffprobe, plus an NVIDIA GPU and driver that support CUDA and
  FFmpeg's `h264_nvenc`. There is no automatic CPU or software H.264 fallback.
- At least **6 GiB available system RAM** when synthesis starts and **5 GiB**
  for export. Both figures include a 3 GiB desktop reserve. Guarded stages
  disable swap. Speech limits the PyTorch CUDA allocator to 65% of GPU memory.
- For the default author, install Codex CLI, run `codex login`, and confirm
  access to `gpt-6.1-sol`. [Gemini and Ollama](docs/providers.md) are also
  available with an explicit model.

### 2. Set up the workflow and renderer

```bash
python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python pakshi.py smoke-test
```

The offline smoke test checks imports, guide loading, source tracking and Python
syntax. It uses no model tokens. You can stop here to explore the CLI with
`python pakshi.py --help`.

### 3. Set up local speech

Keep the main environment active. The following commands create a separate
interpreter for speech and download the CUDA 12.4 build used in the trials,
the English language model and the three files Pakshi needs from Kokoro-82M.

```bash
python3.12 -m venv runs/speech-env
speech_python="$PWD/runs/speech-env/bin/python"
"$speech_python" -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu124
"$speech_python" -m pip install -r requirements-speech.txt
"$speech_python" -m spacy download en_core_web_sm

HF_HOME="$PWD/runs/.kokoro-cache" "$speech_python" - <<'PY'
from huggingface_hub import hf_hub_download

for name in ("config.json", "kokoro-v1_0.pth", "voices/af_aoede.pt"):
    hf_hub_download("hexgrad/Kokoro-82M", name,
                    revision="f3ff3571791e39611d31c381e3a41a3af07b4987")
PY
```

Create `runs/speech-environment.json` with absolute paths for your checkout.
If you already have a compatible interpreter and cache, point to those instead.

```json
{
  "cuda_python": "/absolute/path/to/pakshi/runs/speech-env/bin/python",
  "hf_home": "/absolute/path/to/pakshi/runs/.kokoro-cache"
}
```

Run `python pakshi.py doctor` to check local tools, paths, cached files and
memory readiness. Check each stage's `ready` flag even if the overall status
reads `passed`. The workflow checks CUDA and NVENC during guarded execution.
It won't fetch missing speech files. See [speech prerequisites](docs/workflow.md#pipeline-managed-speech-prerequisites)
and [resource limits](docs/resources.md) for troubleshooting.

## Make your first video

Run `python pakshi.py` in an interactive terminal. Press **Ctrl+O** to browse
files and preview Markdown, or paste a path. Select a provider and press
**Generate**. **Ctrl+P** opens the command palette, **Ctrl+T** changes theme
and **Ctrl+C** cancels generation. Open the finished video from the app or
select a recent project to inspect its outcome.

Open the source menu to see available providers. Dimmed sources are still
selectable for setup. **Refresh** reloads the catalogs. Select a model and,
for Codex, one of its supported effort levels. You can also enter a custom ID.
See [provider settings](docs/providers.md) for local server and key storage details.

After completion, choose **Save as…** in the result screen or reopen the run
from **Recent projects**. Enter a destination folder or a filename ending in
`.mp4`, then choose **Move files**. The video and subtitles move together.
The project keeps its history and opens the new location.

Generation sends real requests, including model reviews, and may incur charges.
The default author is GPT-6.1 Sol Medium via Codex CLI. The same automatic
workflow is available without the UI.

```bash
python pakshi.py models
python pakshi.py generate ~/Notes/quicksort.md --model gpt-6.1-sol --effort medium --output ~/Videos
python pakshi.py history
python pakshi.py resume quicksort
```

The generate command creates a fresh folder under `runs/` and copies the MP4 and
SRT to the optional output directory. Existing files are preserved. Use the
actual run name from history for recovery. Add `--effort high` for Codex or
choose an [alternative author](docs/providers.md) with `--provider` and `--model`.
Use `python pakshi.py generate --help` for all options.

To move a completed export from the command line, use the name from history.

```bash
python pakshi.py save quicksort ~/Videos/Partition.mp4
```

### Developer workflow

For manual reviews, use the existing supervised commands. These require
inspection of generated Python before local execution.

```bash
python pakshi.py workflow start runs/my_video \
  --source notes/extra/Quick_Sort.md --allow-render --monitor
```

The default is **GPT-6.1 Sol Medium** via Codex CLI. Use `--model` and
`--effort` on `workflow start` to choose a different combination. The experimental `--semantic` mode uses separate sessions.
`--allow-render` gives permission to render once you approve the code.

At each pause, inspect the listed files. Save your decision as `decision.json`
with **all** the current artifact hashes from the review prompt. Follow the
[decision example](docs/workflow.md#stages-and-review-decisions) to approve,
request changes or stop. Each review needs a fresh decision.

```bash
python pakshi.py workflow status runs/my_video
python pakshi.py workflow resume runs/my_video --decision decision.json --monitor
python pakshi.py workflow usage runs/my_video
```

Look for `MainScene.mp4` in the successful export's folder, for example
`runs/my_video/media/attempt-001/`. The matching `MainScene.srt` supplies
optional subtitles. Later attempts
have their own numbered directories. Pakshi keeps the source, storyboard,
audio, timings, code and reviews alongside the run history. Request revisions
before final acceptance. Completed runs cannot currently be reopened for edits.

## Tested environment

| Component | Tested with |
| :--- | :--- |
| Host | Ubuntu 26.04.1 LTS, Python 3.12.16, NVIDIA GeForce RTX 4050 Laptop GPU |
| Workflow | LangGraph 1.3.2, langgraph-checkpoint-sqlite 3.2.0 |
| Authoring | Codex CLI 0.177.1 adapter trials, GPT-6.1 Sol at Medium and High effort |
| Speech | PyTorch 2.6.0+cu124, Kokoro 0.9.4 (`af_aoede`), Transformers 4.51.3, spaCy `en_core_web_sm` 3.8.0 |
| Video | Manim Community 0.22.1, FFmpeg 8.0.1, NVENC H.264 and AAC |

## Further reading

- [Workflow and recovery](docs/workflow.md#single-session-mode) · [Provider settings and visual review](docs/providers.md)
- [Storyboard format](docs/storyboard.md) · [Narration and subtitles](docs/narration.md) · [Rendering](docs/rendering.md)
- [Workplan and trial records](WORKPLAN.md) · [Deferred improvements](SUGGESTIONS.md)

Pakshi is released under the [MIT License](LICENSE).
