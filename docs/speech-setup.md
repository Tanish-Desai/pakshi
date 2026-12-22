# Set up Kokoro speech

Run these commands from the repository root after [installing Pakshi’s dependencies](../README.md#installation).

Keep the main environment active. The following commands create a separate
interpreter for speech and download the CUDA 12.4 build used in the trials,
the English language model and the three files Pakshi needs from Kokoro-82M.

```bash
/usr/bin/python3.12 -m venv runs/speech-env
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
It won't fetch missing speech files. See [speech prerequisites](workflow.md#pipeline-managed-speech-prerequisites)
and [resource limits](resources.md) for troubleshooting.
