# Bounded stage execution

Before heavy profiling, use `python -m pakshi.resources` from the installed
project environment. It requires Linux cgroup v2 and a functioning systemd user
manager. It refuses to run when those facilities or memory headroom are missing.
It does not change global system settings.

```bash
venv/bin/python -m pakshi.resources --memory-mib 4096 --reserve-mib 3072 NEW_STAGE_FOLDER -- /absolute/path/to/command arguments
```

Options must precede the output directory. Each stage gets a new user service:
4 GiB hard RAM limit by default, throttling above 3 GiB, no swap, whole-service
cleanup and OOM kill policy. Children inherit the service cgroup. Startup requires
available system RAM to cover the entire budget plus the 3 GiB desktop reserve.
An independent half-second check stops the service if available RAM falls below
that reserve. This sampled reserve check cannot guarantee desktop responsiveness
against instantaneous allocations or unrelated processes.

The new folder retains command/cwd metadata, stdout/stderr, sampled cgroup memory
and system headroom, and final cgroup result/peak counters when available. Limits
are actual cgroup RAM accounting, not Python virtual-address-space limits.

Wrap synthesis and rendering separately using their existing reviewed CLI flags.
For profiling, first wrap import-only commands, then model construction, then a
short synthesis, then a small reviewed render. Compare their retained peaks.
Do not start a full chapter just to reproduce a freeze. Existing direct commands
remain available: protection applies only when using this wrapper. Profiling the
real model and rendering remains pending; no claimed cause or chosen ideal budget.

## GPU speech default

Speech synthesis now requires CUDA; choose a CUDA-enabled Python explicitly.
The guard's Python can remain the main CPU environment. For example:

```bash
venv/bin/python -m pakshi.resources --memory-mib 4096 --reserve-mib 3072 \
  NEW_SPEECH_STAGE_FOLDER -- "$CUDA_PYTHON" -m pakshi.cli synthesize \
  RUN_DIR RUN_DIR/speech-001 --script-reviewed
```

Set CUDA_PYTHON to an absolute interpreter path. GPU speech also retains CUDA
allocator peaks in speech-001/gpu-memory.json and sets a 65% allocator fraction.
RAM limits do not bound VRAM; the allocator fraction excludes context and other
GPU allocations. Do not drop the RAM guard when using CUDA. Direct synthesize
commands still require the wrapper for resource protection; CUDA selection alone
does not install a cgroup limit. Download installation remains the user's task.


## V1 workflow budgets

The desktop reserve stays at 3 GiB. The CUDA allocator limit stays at 65%.
Stage swap remains disabled.

| Stage | RAM budget | Required available RAM |
|---|---:|---:|
| Speech prerequisite check | 1 GiB | 4 GiB |
| Kokoro CUDA narration | 3 GiB | 6 GiB |
| Manim preflight | 1 GiB | 4 GiB |
| Manim render and export | 2 GiB | 5 GiB |
| Output verification | 512 MiB | 3.5 GiB |

The generic resource wrapper retains its 4 GiB default. Workflow stages supply
the limits above explicitly. Each guarded launch displays available memory,
budget, reserve, required memory and shortfall. Doctor reports readiness for
each stage before authoring. These revised budgets have offline routing checks;
live speech and rendering under these limits remain to be verified.
