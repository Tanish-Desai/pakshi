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
