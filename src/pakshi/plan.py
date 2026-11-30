"""Structural checks for version 1 plans; these do not verify chapter claims."""

import json
from pathlib import Path

from pakshi.source import load_source


def _object(value, fields: set[str], path: str) -> None:
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected an object")
    missing = fields - value.keys()
    extra = value.keys() - fields
    if missing or extra:
        raise ValueError(f"{path}: missing fields {sorted(missing)}; unknown fields {sorted(extra)}")


def _text(value, path: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{path}: expected nonempty text")


def _items(value, path: str) -> list:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{path}: expected a nonempty list")
    return value


def _unique(value, seen: set[str], path: str) -> None:
    _text(value, path)
    if value in seen:
        raise ValueError(f"{path}: duplicate ID {value!r}")
    seen.add(value)


def validate_plan(plan, source: dict) -> None:
    """Reject malformed plans, invalid references, and mismatched source hashes."""
    _object(plan, {"format_version", "source_sha256", "title", "scenes"}, "plan")
    if type(plan["format_version"]) is not int or plan["format_version"] != 1:
        raise ValueError("format_version: expected integer 1")
    if plan["source_sha256"] != source["sha256"]:
        raise ValueError("source_sha256: does not match saved source.md")
    _text(plan["title"], "title")
    scene_ids = set()
    for i, scene in enumerate(_items(plan["scenes"], "scenes")):
        path = f"scenes[{i}]"
        _object(scene, {"id", "teaching_goal", "source_ranges", "required_claims", "entities", "events"}, path)
        _unique(scene["id"], scene_ids, f"{path}.id")
        _text(scene["teaching_goal"], f"{path}.teaching_goal")
        for j, span in enumerate(_items(scene["source_ranges"], f"{path}.source_ranges")):
            loc = f"{path}.source_ranges[{j}]"
            _object(span, {"start_line", "end_line"}, loc)
            start, end = span["start_line"], span["end_line"]
            if type(start) is not int or type(end) is not int or not 1 <= start <= end <= source["line_count"]:
                raise ValueError(f"{loc}: expected inclusive lines within 1..{source['line_count']}")
        for j, claim in enumerate(_items(scene["required_claims"], f"{path}.required_claims")):
            _text(claim, f"{path}.required_claims[{j}]")
        entity_ids = set()
        for j, entity in enumerate(_items(scene["entities"], f"{path}.entities")):
            loc = f"{path}.entities[{j}]"
            _object(entity, {"id", "label"}, loc)
            _unique(entity["id"], entity_ids, f"{loc}.id")
            _text(entity["label"], f"{loc}.label")
        event_ids = set()
        for j, event in enumerate(_items(scene["events"], f"{path}.events")):
            loc = f"{path}.events[{j}]"
            _object(event, {"id", "description", "entity_ids", "on_screen_text"}, loc)
            _unique(event["id"], event_ids, f"{loc}.id")
            for field in ("description", "on_screen_text"):
                _text(event[field], f"{loc}.{field}")
            for ref in _items(event["entity_ids"], f"{loc}.entity_ids"):
                _text(ref, f"{loc}.entity_ids")
                if ref not in entity_ids:
                    raise ValueError(f"{loc}.entity_ids: unknown entity {ref!r}")


def check_plan(run_dir: Path) -> None:
    """Check plan.json against its sibling snapshot and metadata."""
    source = load_source(run_dir)
    plan = json.loads((run_dir / "plan.json").read_text(encoding="utf-8"))
    validate_plan(plan, source)
