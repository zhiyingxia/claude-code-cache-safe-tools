#!/usr/bin/env python3
"""Run commands with cache-safe output for Claude Code.

The wrapper writes full stdout/stderr to an artifact file and prints a compact
JSON summary. Use --kind optional for exploratory commands where non-zero exit is
structured data, not a failed tool call. Use --kind gate for verification commands
where non-zero should stop the chain.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import subprocess
import sys
import time
from typing import Sequence


def _clip_text(value: str, max_chars: int) -> str:
    if max_chars <= 0:
        return ""
    if len(value) <= max_chars:
        return value
    suffix = f"\n...[truncated {len(value) - max_chars} chars; see artifact]"
    keep = max(0, max_chars - len(suffix))
    return value[:keep] + suffix


def _decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def _write_artifact(path: pathlib.Path, command: Sequence[str], cwd: str | None, stdout: str, stderr: str, exit_code: int, elapsed_ms: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = []
    content.append("# safe_cmd artifact")
    content.append(f"cwd: {cwd or os.getcwd()}")
    content.append("command: " + json.dumps(list(command), ensure_ascii=False))
    content.append(f"exit_code: {exit_code}")
    content.append(f"elapsed_ms: {elapsed_ms}")
    content.append("")
    content.append("## stdout")
    content.append(stdout)
    content.append("")
    content.append("## stderr")
    content.append(stderr)
    path.write_text("\n".join(content), encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Cache-safe command wrapper for Claude Code")
    parser.add_argument("--kind", choices=("optional", "gate"), required=True, help="optional converts non-zero to structured data; gate preserves failure")
    parser.add_argument("--name", required=True, help="Human-readable command label")
    parser.add_argument("--out", required=True, type=pathlib.Path, help="Artifact path for full stdout/stderr")
    parser.add_argument("--cwd", default=None, help="Working directory for the command")
    parser.add_argument("--timeout-sec", type=float, default=None, help="Optional timeout in seconds")
    parser.add_argument("--max-preview", type=int, default=1800, help="Maximum characters per stdout/stderr preview")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="Command after --")
    args = parser.parse_args()

    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        summary = {
            "ok": False,
            "kind": args.kind,
            "name": args.name,
            "exit_code": 2,
            "error": "missing command after --",
            "artifact": str(args.out),
        }
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 2

    start = time.monotonic()
    timed_out = False
    try:
        proc = subprocess.run(
            command,
            cwd=args.cwd,
            capture_output=True,
            timeout=args.timeout_sec,
            check=False,
        )
        exit_code = int(proc.returncode)
        stdout = _decode(proc.stdout)
        stderr = _decode(proc.stderr)
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        exit_code = 124
        stdout = _decode(exc.stdout or b"") if isinstance(exc.stdout, (bytes, bytearray)) else str(exc.stdout or "")
        stderr = _decode(exc.stderr or b"") if isinstance(exc.stderr, (bytes, bytearray)) else str(exc.stderr or "")
        stderr = (stderr + "\n" if stderr else "") + f"safe_cmd timeout after {args.timeout_sec} seconds"
    except FileNotFoundError as exc:
        exit_code = 127
        stdout = ""
        stderr = str(exc)
    elapsed_ms = int((time.monotonic() - start) * 1000)

    _write_artifact(args.out, command, args.cwd, stdout, stderr, exit_code, elapsed_ms)

    optional_nonzero = args.kind == "optional" and exit_code != 0
    gate_failed = args.kind == "gate" and exit_code != 0
    ok = args.kind == "optional" or exit_code == 0

    summary = {
        "ok": ok,
        "kind": args.kind,
        "name": args.name,
        "exit_code": exit_code,
        "interpreted_as": "timeout" if timed_out else ("optional_nonzero" if optional_nonzero else ("gate_failed" if gate_failed else "success")),
        "elapsed_ms": elapsed_ms,
        "stdout_bytes": len(stdout.encode("utf-8")),
        "stderr_bytes": len(stderr.encode("utf-8")),
        "artifact": str(args.out),
        "stdout_preview": _clip_text(stdout, args.max_preview),
        "stderr_preview": _clip_text(stderr, args.max_preview),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    if args.kind == "optional":
        return 0
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
