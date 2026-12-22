# Pakshi

Pakshi turns Markdown study notes into narrated [Manim](https://www.manim.community/)
animations. Choose a note in the terminal app or pass it to the CLI to get an
MP4 with matching SRT subtitles.

![Quicksort places pivots 3 and 7 in order as the active range shrinks](docs/quicksort.gif)

*Quicksort · Generated with GPT-6.1 Sol (High) · Sped-up excerpt*

## Installation

- Linux with systemd user services, cgroup v2 and Bubblewrap with user namespaces and `--disable-userns` support.
- System Python 3.12 with `venv` and development headers, a C compiler, `pkg-config`, Cairo and Pango development libraries.
- An NVIDIA GPU with CUDA and NVENC support, FFmpeg with `h264_nvenc`, and ffprobe.
- 6 GiB of available RAM for speech and 5 GiB for rendering.

From the repository root, install the dependencies and sign in to Codex CLI.
The default model is GPT-6.1 Sol Medium. [Gemini and Ollama](docs/providers.md)
are also supported.

```bash
/usr/bin/python3.12 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
codex login
```

[Set up Kokoro speech](docs/speech-setup.md), then run `python pakshi.py doctor`
to check dependencies and available memory.

## Make your first video

Launch the terminal app with `python pakshi.py` or generate directly from a note.

```bash
python pakshi.py generate ~/Notes/quicksort.md --output ~/Videos
```

Generation sends your note to the selected model and may incur charges.
Pakshi keeps the project in `runs/` and copies the video and subtitles to `--output`.

## How it works

One model conversation plans a storyboard tied to your notes, then writes
Manim Python timed to the narration Kokoro records locally. LangGraph saves
progress in SQLite so interrupted runs can resume.

[Automatic generation](docs/workflow.md#automatic-generation) runs the code
locally inside Bubblewrap without approval prompts. FFmpeg encodes the video
and Pakshi checks the output. For manual review, use the
[supervised workflow](docs/workflow.md#stages-and-review-decisions).

## Tested environment

| Component | Tested with |
| :--- | :--- |
| Host | Ubuntu 26.04.1 LTS, Python 3.12.16, NVIDIA GeForce RTX 4050 Laptop GPU |
| Workflow | LangGraph 1.3.2, langgraph-checkpoint-sqlite 3.2.0 |
| Authoring | Codex CLI 0.177.1 adapter trials, GPT-6.1 Sol at Medium and High effort |
| Speech | PyTorch 2.6.0+cu124, Kokoro 0.9.4 (`af_aoede`), Transformers 4.51.3, spaCy `en_core_web_sm` 3.8.0 |
| Video | Manim Community 0.22.1, FFmpeg 8.0.1, NVENC H.264 and AAC |

[MIT License](LICENSE)
