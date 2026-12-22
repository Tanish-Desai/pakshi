"""Local source preparation and scene plan checks."""

import argparse
import sys
import tomllib
from pathlib import Path

from pakshi.authoring import EFFORTS
from pakshi.plan import check_plan
from pakshi.storyboard import check_storyboard
from pakshi.source import prepare_source
from pakshi.render import render_run


def main() -> None:
    parser = argparse.ArgumentParser(description="Turn Markdown into narrated Manim videos. Run without arguments for the interactive app.")
    parser.add_argument("--version", action="version", version=tomllib.loads((Path(__file__).resolve().parents[2] / "pyproject.toml").read_text())["project"]["version"])
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("tui", help="Open the interactive terminal app")
    models = commands.add_parser("models", help="List provider models and reasoning levels")
    models.add_argument("--provider", choices=("codex", "gemini", "ollama"))
    save = commands.add_parser("save", help="Move a completed video and subtitles")
    save.add_argument("run", type=Path)
    save.add_argument("destination", type=Path)
    generate = commands.add_parser("generate", help="Make a narrated video automatically")
    generate.add_argument("source", type=Path)
    generate.add_argument("--output", type=Path, help="Also copy the MP4 and SRT into this directory")
    generate.add_argument("--run-dir", type=Path, help="New run folder (default runs/<topic>)")
    generate.add_argument("--provider", choices=("codex", "gemini", "ollama"), default="codex")
    generate.add_argument("--model", help="Author model ID (see models)")
    generate.add_argument("--ollama-url", help="Ollama server address")
    generate.add_argument("--effort", choices=EFFORTS, help="Codex effort")
    generate.add_argument("--vision-model", help="Optional installed Ollama frame reviewer")
    commands.add_parser("history", help="List automatic runs")
    commands.add_parser("resume", help="Recover an automatic run").add_argument("run", type=Path)
    commands.add_parser("smoke-test", help="Run an offline checkout smoke check (zero model tokens)")
    doctor_parser = commands.add_parser("doctor", help="Check installed tools and speech configuration without inference")
    doctor_parser.add_argument("--provider", choices=("codex", "ollama", "gemini"), default="codex")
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
    subtitles = commands.add_parser("export-subtitles", help="Write external SRT or WebVTT subtitles from measured speech (.srt/.vtt)")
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
    render.add_argument("--isolated", action="store_true", help=argparse.SUPPRESS)
    render.add_argument("--code-reviewed", action="store_true", help="Confirm scenes.py was inspected before execution")
    render.add_argument("--timeout", type=int, default=300, help="Maximum seconds per render/export stage (default: 300)")
    workflow = commands.add_parser("workflow", help="Start, inspect or resume the local checkpointed workflow")
    workflow.add_argument("action", choices=("start", "status", "resume", "usage"))
    workflow.add_argument("run_dir", type=Path)
    workflow.add_argument("--monitor", action="store_true", help="Show live terminal progress for start/resume")
    workflow.add_argument("--source", type=Path, help="Required for a new run")
    workflow.add_argument("--cuda-python", default="", help="Absolute installed CUDA Python for speech")
    workflow.add_argument("--hf-home", default="", help="Offline Hugging Face cache root for speech")
    workflow.add_argument("--allow-render", action="store_true", help="Permit rendering after exact-code approval")
    workflow.add_argument("--effort", choices=EFFORTS, help="Codex effort (default medium, start only)")
    modes = workflow.add_mutually_exclusive_group()
    modes.add_argument("--single-session", dest="single_session", action="store_true", default=None,
                       help="Use one authoring conversation (default for new runs)")
    modes.add_argument("--semantic", dest="single_session", action="store_false",
                       help="Use the experimental multi-session semantic workflow (start only)")
    workflow.add_argument("--self-review", action=argparse.BooleanOptionalAction, default=None,
                          help="Advisory author review before storyboard and code approval (default for new single sessions)")
    workflow.add_argument("--vision-model", help="Installed local Ollama model for sampled frame review")
    workflow.add_argument("--provider", choices=("codex", "ollama", "gemini"), default=None)
    workflow.add_argument("--model", help="Author model ID (see models)")
    workflow.add_argument("--ollama-url", default=None, help="Ollama server URL (default http://localhost:11434)")
    fallbacks = workflow.add_mutually_exclusive_group()
    fallbacks.add_argument("--fallback-model", action="append", help="Ordered Gemini fallback; repeat to override defaults")
    fallbacks.add_argument("--no-fallbacks", action="store_true", help="Disable Gemini fallback")
    workflow.add_argument("--decision", type=Path, help="JSON review/retry decision for resume")
    args = parser.parse_args()
    try:
        if args.command == "tui" or (args.command is None and sys.stdin.isatty() and sys.stdout.isatty()):
            try:
                from pakshi.tui import Pakshi
            except ModuleNotFoundError as error:
                raise ValueError("Install the UI with python -m pip install -r requirements.txt") from error
            Pakshi().run()
        elif args.command == "models":
            import asyncio
            from pakshi.catalog import list_models
            asyncio.run(list_models(args.provider))
        elif args.command in ("generate", "resume", "history", "save"):
            from pakshi.guided import launch
            launch(args)
        elif args.command in ("smoke-test", "doctor"):
            import json
            from pakshi.smoke import check, doctor
            result = check() if args.command == "smoke-test" else doctor(args.provider)
            print(json.dumps(result, indent=2))
            if result['status'] != 'passed':
                raise SystemExit(1)
        elif args.command == "workflow":
            import json
            from pakshi.workflow import initialize, execute
            if args.monitor and args.action not in ("start", "resume"):
                raise ValueError("--monitor applies only to workflow start/resume")
            if args.decision and args.action != "resume":
                raise ValueError("--decision applies only to resume")
            if args.action == "start":
                if args.source is None:
                    raise ValueError("workflow start requires --source")
                initialize(args.source, args.run_dir, cuda_python=args.cuda_python, hf_home=args.hf_home, allow_render=args.allow_render, single_session=args.single_session is not False, provider=args.provider or "codex", model=args.model, ollama_url=args.ollama_url, fallback_models=[] if args.no_fallbacks else args.fallback_model,
                           self_review=args.single_session is not False if args.self_review is None else args.self_review,
                           vision_model=args.vision_model, effort=args.effort)
            elif args.self_review is not None or args.vision_model is not None:
                raise ValueError("review settings apply only to start")
            elif args.effort or args.provider or args.model or args.ollama_url or args.fallback_model or args.no_fallbacks:
                raise ValueError("provider, model and server are start-only; resume retains saved settings")
            elif args.single_session is not None:
                raise ValueError("workflow mode applies only to start; resume retains the saved mode")
            elif args.source or args.cuda_python or args.hf_home or args.allow_render:
                raise ValueError("source, CUDA interpreter and render permission are start-only settings")
            decision = json.loads(args.decision.read_text()) if args.decision else None
            result = execute(args.run_dir, args.action, decision, monitor=args.monitor)
            if not args.monitor:
                print(json.dumps(result, indent=2))
        elif args.command == "prepare":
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
            from pakshi.subtitles import export_subtitles
            print(export_subtitles(args.run_dir, args.timing, args.output))
        elif args.command == "synthesize":
            if not args.script_reviewed:
                raise ValueError("review storyboard narration against source, then pass --script-reviewed")
            from pakshi.speech import synthesize
            print(synthesize(args.run_dir.resolve(), args.output.resolve(), args.sentence_pause))
        elif args.command == "render":
            video = render_run(args.run_dir, code_reviewed=args.code_reviewed, isolated=args.isolated, timeout=args.timeout, plan_format=args.plan_format, speech_timing=args.speech_timing)
            print(f"Rendered {video}")
            print("Review the video for readability, event order, and fidelity to the source.")
        else:
            parser.print_help()
    except (OSError, ValueError) as error:
        parser.exit(1, f"error: {error}\n")
