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
    storyboard = commands.add_parser("check-storyboard", help="Check storyboard against its saved source")
    storyboard.add_argument("run_dir", type=Path)
    narration = commands.add_parser("extract-narration", help="Extract a validated v3 script for TTS (no synthesis)")
    narration.add_argument("run_dir", type=Path)
    narration.add_argument("output", type=Path, help="New output JSON file; existing files are preserved")
    subtitles = commands.add_parser("export-subtitles", help="Write external WebVTT subtitles from measured speech")
    subtitles.add_argument("run_dir", type=Path)
    subtitles.add_argument("timing", type=Path)
    subtitles.add_argument("output", type=Path)
    speech = commands.add_parser("synthesize", help="Generate Kokoro af_aoede speech on CUDA (no CPU fallback); run inside pakshi.resources")
    speech.add_argument("run_dir", type=Path)
    speech.add_argument("output", type=Path, help="New folder inside RUN_DIR")
    speech.add_argument("--sentence-pause", type=float, default=0.75, help="Seconds of inserted silence between sentences (default: 0.75)")
    speech.add_argument("--script-reviewed", action="store_true")
    render = commands.add_parser("render", help="Render inspected scenes.py using MainScene")
    render.add_argument("run_dir", type=Path)
    render.add_argument("--plan-format", choices=("storyboard", "json"), help="Required when both planning files exist")
    render.add_argument("--speech-timing", type=Path, help="Measured timing.json for a narrated v3 run")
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
        elif args.command == "extract-narration":
            import json
            report = check_storyboard(args.run_dir)
            if report.get("format") != "storyboard-v3":
                raise ValueError("narration extraction requires storyboard-v3")
            script = {key: report[key] for key in (
                "format", "source_sha256", "storyboard_sha256", "segment_gap_seconds", "narration")}
            with args.output.open("x", encoding="utf-8") as output:
                output.write(json.dumps(script, indent=2, ensure_ascii=False) + "\n")
            print(f"Extracted script to {args.output}. No audio generated; source support still needs review.")
        elif args.command == "export-subtitles":
            from pakshi.subtitles import export_vtt
            print(export_vtt(args.run_dir, args.timing, args.output))
        elif args.command == "synthesize":
            if not args.script_reviewed:
                raise ValueError("review storyboard narration against source, then pass --script-reviewed")
            from pakshi.speech import synthesize
            print(synthesize(args.run_dir.resolve(), args.output.resolve(), args.sentence_pause))
        elif args.command == "render":
            video = render_run(args.run_dir, code_reviewed=args.code_reviewed, timeout=args.timeout, plan_format=args.plan_format, speech_timing=args.speech_timing)
            print(f"Rendered {video}")
            print("Review the video for readability, event order, and fidelity to the source.")
        else:
            parser.print_help()
    except (OSError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")
