"""Command-line interface for Zerg process supervision."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .supervisor import SupervisorError, run_command, write_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="zerg-gov")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run a command under external process limits")
    run.add_argument("--max-wall-seconds", type=float, required=True)
    run.add_argument("--max-cpu-seconds", type=int)
    run.add_argument("--max-memory-mb", type=int)
    run.add_argument("--grace-seconds", type=float, default=1.0)
    run.add_argument("--cwd", type=Path)
    run.add_argument("--report", type=Path)
    run.add_argument("--inherit-environment", action="store_true")
    run.add_argument("--capture-output", action="store_true", help="capture child output and record SHA-256 digests")
    run.add_argument("--max-output-bytes", type=int, default=1_048_576, help="maximum captured bytes per stream (default: 1048576)")
    run.add_argument("command_argv", nargs=argparse.REMAINDER)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    command = args.command_argv
    if command and command[0] == "--":
        command = command[1:]
    try:
        result, _ = run_command(
            command,
            max_wall_seconds=args.max_wall_seconds,
            max_cpu_seconds=args.max_cpu_seconds,
            max_memory_mb=args.max_memory_mb,
            grace_seconds=args.grace_seconds,
            cwd=args.cwd,
            inherit_environment=args.inherit_environment,
            capture_output=args.capture_output,
            max_output_bytes=args.max_output_bytes,
        )
        if args.report:
            write_report(args.report, result)
        print(json.dumps(result.__dict__, sort_keys=True))
        return int(result.exit_code if result.exit_code is not None else 125)
    except SupervisorError as exc:
        print(f"REJECT: {exc}", file=sys.stderr)
        return 125


if __name__ == "__main__":
    raise SystemExit(main())
