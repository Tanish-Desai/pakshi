# Source and plan checks

Run `venv/bin/python -m unittest discover -s tests -v` from the project root.
Checks cover exact source bytes and physical lines, overwrite refusal, changed
snapshots and metadata, invalid encoding, valid synthetic plans, invalid source
ranges, duplicate IDs, unknown entity references, malformed plans, and CLI errors.
Runner checks cover review acknowledgement, invalid code/source rejection, failure
logs, timeout, missing output, preserving attempts, and excluding inherited credentials
from the subprocess environment. Mock output is not treated as a real render.
They do not establish the factual accuracy of a chapter plan.
