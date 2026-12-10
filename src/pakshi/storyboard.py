"""Validate source-linked storyboards without interpreting teaching claims."""
import re
from pathlib import Path

from pakshi.source import load_source
from pakshi.storyboard_report import _field, report_file


def check_storyboard(run_dir: Path) -> dict:
    """Check v2/v3 beat structure and explicit inclusive source ranges per scene."""
    report = report_file(run_dir / "storyboard.md")
    source = load_source(run_dir)
    text = (run_dir / "storyboard.md").read_text(encoding="utf-8")
    for heading in re.findall(r"^#{2,3} (?:Scene|Beat)[^\n]*", text, re.M):
        if not (re.fullmatch(r"## Scene [\w-]+ — .+", heading)
                or re.fullmatch(r"### Beat [\w-]+\.[\w.-]+", heading)):
            raise ValueError(f"malformed scene/beat heading: {heading}")
    headings = list(re.finditer(r"^## [^\n]+", text, re.M))
    for i, heading in enumerate(headings):
        if not heading.group().startswith("## Scene "):
            continue
        block = text[heading.end():headings[i + 1].start() if i + 1 < len(headings) else len(text)]
        scene_fields = block.split("### Beat ", 1)[0]
        for label in ("Purpose and takeaway", "Evidence", "Visual choice", "Opening state"):
            _field(scene_fields, label)
        ranges = _field(scene_fields, "Source lines")
        for span in ranges.split(","):
            match = re.fullmatch(r"\s*([0-9]+)(?:\s*[-–]\s*([0-9]+))?\s*", span)
            if not match:
                raise ValueError(f"{heading.group()}: Source lines requires comma-separated numbers or ranges")
            start = int(match[1])
            end = int(match[2] or match[1])
            if not 1 <= start <= end <= source["line_count"]:
                raise ValueError(f"{heading.group()}: source range must be within 1..{source['line_count']}")
        if not re.search(r"^\*\*Closing state and transition:\*\*\s*\S", block, re.M):
            raise ValueError(f"{heading.group()}: missing Closing state and transition")
    return report


def check_run_plan(run_dir: Path, plan_format: str | None = None) -> str:
    """Select one authority; never silently prefer one of two planning files."""
    from pakshi.plan import check_plan

    formats = {"storyboard": "storyboard.md", "json": "plan.json"}
    if plan_format is None:
        found = [name for name, filename in formats.items() if (run_dir / filename).exists()]
        if len(found) != 1:
            raise ValueError("expected one planning file; use --plan-format storyboard or --plan-format json when both exist")
        plan_format = found[0]
    if plan_format not in formats:
        raise ValueError("plan_format must be storyboard or json")
    if plan_format == "storyboard":
        check_storyboard(run_dir)
    else:
        check_plan(run_dir)
    return plan_format
