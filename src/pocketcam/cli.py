from __future__ import annotations

import argparse
import json
import sys

from pocketcam.workflow.batch import run_batch
from pocketcam.workflow.run import run_project
from pocketcam.workflow.validate_run import validate_run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pocketcam")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="generate one PocketCAM case")
    run.add_argument("--student-id", required=True)
    run.add_argument("--out", required=True)

    validate = sub.add_parser("validate", help="validate a generated run directory")
    validate.add_argument("--run", required=True)

    batch = sub.add_parser("batch", help="run generated cases in batch")
    batch.add_argument("--mode", choices=["variants9", "suffix100"], required=True)
    batch.add_argument("--out", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            result = run_project(args.student_id, args.out)
            result = {
                "ok": result["ok"],
                "out": result["out"],
                "manifest": f"{args.out.rstrip('/')}/manifest.json",
                "variant": result["manifest"]["variant"],
                "metrics": result["validation"]["metrics"],
            }
        elif args.command == "validate":
            result = validate_run(args.run)
        elif args.command == "batch":
            result = run_batch(args.mode, args.out)
        else:
            parser.error("unknown command")
            return 2
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1
