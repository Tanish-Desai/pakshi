"""Save exact UTF-8 source bytes and inspectable line metadata."""

import hashlib
import io
import json
import os
from pathlib import Path


def source_metadata(data: bytes, original_path: str) -> dict:
    """Keep line endings in numbered text, including a final unterminated line."""
    text = data.decode("utf-8")
    lines = io.StringIO(text, newline="").readlines()
    return {
        "format_version": 1,
        "original_path": original_path,
        "sha256": hashlib.sha256(data).hexdigest(),
        "encoding": "utf-8",
        "line_count": len(lines),
        "lines": [{"number": i, "text": line} for i, line in enumerate(lines, 1)],
    }


def prepare_source(source: Path, run_dir: Path) -> dict:
    """Create a new run directory; never overwrite an existing experiment."""
    data = source.read_bytes()
    metadata = source_metadata(data, os.path.relpath(source.resolve(), Path.cwd()))
    run_dir.parent.mkdir(parents=True, exist_ok=True)
    run_dir.mkdir()  # Existing runs must remain intact.
    (run_dir / "source.md").write_bytes(data)
    (run_dir / "source.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return metadata


def load_source(run_dir: Path) -> dict:
    """Check saved metadata against the actual snapshot, not the original note."""
    metadata = json.loads((run_dir / "source.json").read_text(encoding="utf-8"))
    if not isinstance(metadata, dict) or not isinstance(metadata.get("original_path"), str):
        raise ValueError("source.json: expected metadata with original_path")
    expected = source_metadata((run_dir / "source.md").read_bytes(), metadata["original_path"])
    # JSON true must not pass as integer 1.
    if json.dumps(metadata, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("source.json: metadata does not match saved source.md")
    return expected
