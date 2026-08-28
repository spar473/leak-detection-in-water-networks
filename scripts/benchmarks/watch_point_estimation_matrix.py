#!/usr/bin/env python3
r"""Live progress view for a running eight-cell sweep.

The sweep prints a progress line every 25 work units and streams its rows to a
gzip CSV as it goes, so progress can be read without touching the running
process. This renders both as a bar with a measured rate and an ETA, and reports
what has already been made durable on disk -- which is the number that matters if
the run has to be interrupted.

Usage (PowerShell, from the repository root)::

    .\.venv\Scripts\python.exe scripts\benchmarks\watch_point_estimation_matrix.py
    .\.venv\Scripts\python.exe scripts\benchmarks\watch_point_estimation_matrix.py --follow

The log is found automatically: the newest ``phase6*.log`` under the agent
scratchpad directories or under the repository. Pass ``--log`` to override.
Ctrl-C stops ``--follow``; neither mode touches the running sweep.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW = (
    ROOT / "results" / "workstreams" / "point_estimation_model_validation_v1"
    / "titahi_bay_gloaming_hill_n45_sensors12" / "raw" / "phase6"
    / "point_estimation_matrix_raw.csv.gz"
)

PROGRESS = re.compile(
    r"(\d+)/(\d+) units, ([\d,]+) rows \((\d+) min elapsed, ~(\d+) min left\)"
)
WARNING = re.compile(r"WARNING (.+)")
DONE = re.compile(r"(\d[\d,]*) raw rows in (\d+)s")

#: Where a sweep log is likely to be. Searched newest-first so a re-run is picked
#: up without the caller having to know the session directory's random name.
LOG_SEARCH_ROOTS: tuple[Path, ...] = (
    Path.home() / "AppData" / "Local" / "Temp" / "claude",
    Path("/tmp"),
    ROOT,
)


def discover_log() -> Path | None:
    """Newest ``phase6*.log`` anywhere the sweep is likely to have written one."""
    candidates: list[Path] = []
    for root in LOG_SEARCH_ROOTS:
        if not root.is_dir():
            continue
        try:
            candidates.extend(root.rglob("phase6*.log"))
        except (OSError, PermissionError):
            continue
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_mtime)


def clear_screen() -> None:
    """Clear the console in a way that works outside a modern terminal too.

    ``powershell.exe`` does not always have virtual-terminal processing enabled,
    in which case an ANSI escape is printed literally instead of clearing and
    ``--follow`` becomes an unreadable wall of repeated frames.
    """
    if not sys.stdout.isatty():
        return
    os.system("cls" if os.name == "nt" else "clear")


def render(log: Path, raw: Path, width: int = 46) -> str:
    if not log.is_file():
        return f"no log at {log}"
    text = log.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    done = None
    last = None
    for line in lines:
        match = PROGRESS.search(line)
        if match:
            last = match
        finished = DONE.search(line)
        if finished:
            done = finished

    out: list[str] = []
    warnings = [WARNING.search(line).group(1) for line in lines if WARNING.search(line)]
    header = next((line for line in lines if line.startswith("[phase")), "")
    if header:
        out.append(header.strip())

    if done:
        out.append(f"COMPLETE - {done.group(1)} rows in {int(done.group(2)) / 60:.0f} min")
    elif last:
        current, total = int(last.group(1)), int(last.group(2))
        rows, elapsed, remaining = last.group(3), int(last.group(4)), int(last.group(5))
        fraction = current / total
        filled = int(round(fraction * width))
        bar = "#" * filled + "." * (width - filled)
        finish = datetime.now() + timedelta(minutes=remaining)
        out.append(f"[{bar}] {100 * fraction:5.1f}%   {current:,}/{total:,} units")
        out.append(
            f"  {rows} rows scored   {elapsed} min elapsed   ~{remaining} min left"
            f"   (ETA {finish:%H:%M})"
        )
    else:
        out.append("starting: building states and asserting parameter mismatch ...")

    if raw.is_file():
        size = raw.stat().st_size / 1e6
        age = time.time() - raw.stat().st_mtime
        out.append(f"  durable on disk: {size:,.1f} MB, last written {age:.0f}s ago")

    if warnings:
        out.append("  warnings:")
        out.extend(f"    - {warning}" for warning in warnings)

    if any("Traceback" in line for line in lines):
        out.append("  ERRORS PRESENT - see the log")
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--log", type=Path, default=None, help="defaults to the newest phase6*.log"
    )
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--follow", action="store_true", help="refresh until the run finishes")
    parser.add_argument("--interval", type=float, default=30.0)
    args = parser.parse_args()

    log = args.log or discover_log()
    if log is None:
        print("No phase6*.log found. Pass --log <path> if the sweep wrote elsewhere.")
        return 1

    if not args.follow:
        if args.log is None:
            print(f"(watching {log})\n")
        print(render(log, args.raw))
        return 0

    try:
        while True:
            frame = render(log, args.raw)
            clear_screen()
            print(frame, flush=True)
            if "COMPLETE" in frame or "ERRORS PRESENT" in frame:
                return 0
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
