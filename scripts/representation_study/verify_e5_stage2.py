"""Run the declared E5 Stage 2 verification surface and save one JSON record."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "results/representation/e5_stage2_20260916/verification.json"
PYTHON = ROOT / ".venv/Scripts/python.exe"


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def run(name: str, command: list[str]) -> dict:
    started_at = now_local()
    completed = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return {
        "name": name,
        "command": command,
        "started_at": started_at,
        "completed_at": now_local(),
        "return_code": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }


def main() -> None:
    representation_tests = sorted((ROOT / "tests").glob("test_representation_*.py"))
    tests = [
        ROOT / "tests/test_e5_rerun.py",
        ROOT / "tests/test_exact_network_reduction.py",
        *representation_tests,
    ]
    python_files = [
        ROOT / "scripts/representation_study/build_e5_stage2_tail.py",
        ROOT / "scripts/representation_study/finalize_e5_stage2.py",
        ROOT / "scripts/representation_study/run_e5_stage2_k0_sequential.py",
        ROOT / "scripts/representation_study/verify_e5_stage2.py",
    ]
    commands = [
        (
            "e5_and_representation_pytest",
            [str(PYTHON), "-m", "pytest", *[str(path.relative_to(ROOT)) for path in tests]],
        ),
        (
            "ruff_changed_python_files",
            [
                str(PYTHON),
                "-m",
                "ruff",
                "check",
                *[str(path.relative_to(ROOT)) for path in python_files],
            ],
        ),
        ("git_diff_check", ["git", "diff", "--check"]),
        ("git_staged_files", ["git", "diff", "--cached", "--name-only"]),
        ("git_status", ["git", "status", "--short", "--branch"]),
    ]
    started_at = now_local()
    results = [run(name, command) for name, command in commands]
    staged = next(result for result in results if result["name"] == "git_staged_files")
    staged_count = len([line for line in staged["stdout"].splitlines() if line.strip()])
    payload = {
        "started_at": started_at,
        "completed_at": now_local(),
        "results": results,
        "all_commands_passed": all(result["return_code"] == 0 for result in results),
        "staged_file_count": staged_count,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    if not payload["all_commands_passed"] or staged_count:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
