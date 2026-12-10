"""Local source preparation and scene plan checks."""

import argparse
from importlib.metadata import version
from pathlib import Path

from pakshi.plan import check_plan
from pakshi.storyboard import check_storyboard
from pakshi.source import prepare_source
from pakshi.render import render_run


def main() -> None:
    parser = argparse.ArgumentParser(description="Pakshi: an assisted Markdown-to-Manim experiment.")
    parser.add_argument("--version", action="version", version=version("pakshi"))
    commands = parser.add_subparsers(dest="command")
    prepare = commands.add_parser("prepare", help="Copy a chapter into a new run folder")
    prepare.add_argument("source", type=Path)
    prepare.add_argument("run_dir", type=Path)
    check = commands.add_parser("check-plan", help="Check a run's plan against its saved source")
    check.add_argument("run_dir", type=Path)
    storyboard = commands.add_parser("check-storyboard", help="Check storyboard v2 against its saved source")
    storyboard.add_argument("run_dir", type=Path)
    render = commands.add_parser("render", help="Render inspected scenes.py using MainScene")
    render.add_argument("run_dir", type=Path)
    render.add_argument("--plan-format", choices=("storyboard", "json"), help="Required when both planning files exist")
    render.add_argument("--code-reviewed", action="store_true", help="Confirm scenes.py was inspected before execution")
    render.add_argument("--timeout", type=int, default=300, help="Maximum seconds per render/export stage (default: 300)")
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            metadata = prepare_source(args.source, args.run_dir)
            print(f"Prepared {metadata['line_count']} lines in {args.run_dir}")
        elif args.command == "check-plan":
            check_plan(args.run_dir)
            print("Plan structure and source references are valid. Claims still need review.")
        elif args.command == "check-storyboard":
            check_storyboard(args.run_dir)
            print("Storyboard structure and source ranges are valid. Claims and visual quality still need review.")
        elif args.command == "render":
            video = render_run(args.run_dir, code_reviewed=args.code_reviewed, timeout=args.timeout, plan_format=args.plan_format)
            print(f"Rendered {video}")
            print("Review the video for readability, event order, and fidelity to the source.")
        else:
            parser.print_help()
    except (OSError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")
