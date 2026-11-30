"""Local source preparation and scene plan checks."""

import argparse
from importlib.metadata import version
from pathlib import Path

from pakshi.plan import check_plan
from pakshi.source import prepare_source


def main() -> None:
    parser = argparse.ArgumentParser(description="Pakshi: an assisted Markdown-to-Manim experiment.")
    parser.add_argument("--version", action="version", version=version("pakshi"))
    commands = parser.add_subparsers(dest="command")
    prepare = commands.add_parser("prepare", help="Copy a chapter into a new run folder")
    prepare.add_argument("source", type=Path)
    prepare.add_argument("run_dir", type=Path)
    check = commands.add_parser("check-plan", help="Check a run's plan against its saved source")
    check.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            metadata = prepare_source(args.source, args.run_dir)
            print(f"Prepared {metadata['line_count']} lines in {args.run_dir}")
        elif args.command == "check-plan":
            check_plan(args.run_dir)
            print("Plan structure and source references are valid. Claims still need review.")
        else:
            parser.print_help()
    except (OSError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")
