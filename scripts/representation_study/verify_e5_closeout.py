"""Run the declared E5 final-closeout verification surface."""
from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "results/representation/e5_closeout_20260916/verification.json"
PYTHON = ROOT / ".venv/Scripts/python.exe"
PREDECLARATION = ROOT / "docs/STAGE1_PREDECLARATION.md"
EXPECTED_PREDECLARATION_SHA256 = (
    "b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d"
)


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(name: str, command: list[str]) -> dict[str, object]:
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
        ROOT / "scripts/representation_study/build_e5_closeout_checks.py",
        ROOT / "scripts/representation_study/finalize_e5_closeout.py",
        ROOT / "scripts/representation_study/verify_e5_closeout.py",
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
        (
            "protected_result_roots_diff",
            [
                "git",
                "diff",
                "--name-only",
                "--",
                "results/representation/e5_20260915",
                "results/representation/e5_rerun_noisebank_20260916",
                "results/representation/e5_stage2_20260916",
            ],
        ),
        ("git_status", ["git", "status", "--short", "--branch"]),
    ]
    started_at = now_local()
    results = [run(name, command) for name, command in commands]
    staged = next(result for result in results if result["name"] == "git_staged_files")
    protected = next(
        result for result in results if result["name"] == "protected_result_roots_diff"
    )
    staged_count = len(
        [line for line in str(staged["stdout"]).splitlines() if line.strip()]
    )
    protected_diff_count = len(
        [line for line in str(protected["stdout"]).splitlines() if line.strip()]
    )
    predeclaration_hash = sha256(PREDECLARATION)
    payload = {
        "started_at": started_at,
        "completed_at": now_local(),
        "results": results,
        "all_commands_passed": all(result["return_code"] == 0 for result in results),
        "staged_file_count": staged_count,
        "protected_result_roots_diff_count": protected_diff_count,
        "predeclaration_sha256": predeclaration_hash,
        "predeclaration_matches_expected": (
            predeclaration_hash == EXPECTED_PREDECLARATION_SHA256
        ),
    }
    OUTPUT.write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    if (
        not payload["all_commands_passed"]
        or staged_count
        or protected_diff_count
        or not payload["predeclaration_matches_expected"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
