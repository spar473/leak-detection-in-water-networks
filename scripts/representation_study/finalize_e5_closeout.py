"""Write the E5 final-closeout provenance manifest after verification."""
from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import scipy

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "results/representation/e5_closeout_20260916"
PREDECLARATION = ROOT / "docs/STAGE1_PREDECLARATION.md"
EXPECTED_PREDECLARATION_SHA256 = (
    "b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d"
)


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def git(*args: str) -> str:
    completed = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return completed.stdout.strip()


def read_json(name: str) -> dict[str, object]:
    return json.loads((OUTPUT / name).read_text(encoding="utf-8"))


def main() -> None:
    predeclaration_end = sha256(PREDECLARATION)
    if predeclaration_end != EXPECTED_PREDECLARATION_SHA256:
        raise RuntimeError(
            "Frozen predeclaration hash mismatch: "
            f"{predeclaration_end} != {EXPECTED_PREDECLARATION_SHA256}"
        )

    cpu = read_json("cpu_attribution.json")
    designation = read_json("magnitude_level_designation.json")
    state195 = read_json("state195_diagnostic.json")
    e4_bias = read_json("e4_magnitude_bias.json")
    claim = read_json("claim3_verification.json")
    register = read_json("corrections_register_search.json")
    verification = read_json("verification.json")
    if not claim["all_checks_passed"]:
        raise RuntimeError("Claim 3 verification did not pass")
    if not verification["all_commands_passed"]:
        raise RuntimeError("Verification commands did not all pass")

    scripts = [
        ROOT / "scripts/representation_study/build_e5_closeout_checks.py",
        ROOT / "scripts/representation_study/verify_e5_closeout.py",
        ROOT / "scripts/representation_study/finalize_e5_closeout.py",
    ]
    documentation = [
        ROOT / "docs/archive/E5_CLOSEOUT.md",
        ROOT / "docs/archive/E5_INTERPRETATION_NOTE.md",
        ROOT / "docs/RESEARCH_LOG.md",
        ROOT / "docs/PROJECT_GUIDE.md",
        ROOT / "docs/S2_RESEARCH_SCOPE.md",
        ROOT / "docs/VALIDATION_CONTRACTS.md",
    ]
    artifacts = sorted(
        path
        for path in OUTPUT.iterdir()
        if path.is_file() and path.name != "manifest.json"
    )
    payload = {
        "generated_at": now_local(),
        "source": {
            "head": git("rev-parse", "HEAD"),
            "branch": git("branch", "--show-current"),
        },
        "environment": {
            "python": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "pandas": pd.__version__,
            "platform": platform.platform(),
        },
        "predeclaration": {
            "path": relative(PREDECLARATION),
            "sha256_at_start": EXPECTED_PREDECLARATION_SHA256,
            "sha256_at_end": predeclaration_end,
            "unchanged": predeclaration_end == EXPECTED_PREDECLARATION_SHA256,
        },
        "check_timing": {
            "check_1_cpu_attribution": {
                "started_at": cpu["started_at"],
                "completed_at": cpu["completed_at"],
            },
            "check_2_magnitude_designation": {
                "started_at": designation["started_at"],
                "completed_at": designation["completed_at"],
            },
            "check_3_state195": {
                "started_at": state195["started_at"],
                "completed_at": state195["completed_at"],
            },
            "check_4_e4_bias": {
                "started_at": e4_bias["started_at"],
                "completed_at": e4_bias["completed_at"],
            },
            "claim_3_verification": {
                "started_at": claim["started_at"],
                "completed_at": claim["completed_at"],
            },
            "verification": {
                "started_at": verification["started_at"],
                "completed_at": verification["completed_at"],
            },
        },
        "verdicts": {
            "cpu_attribution": cpu["classification"],
            "magnitude_level_designation": designation["classification"],
            "state195": state195["verdict"],
            "e4_magnitude_bias": e4_bias["verdict"],
            "claim3_verified": claim["all_checks_passed"],
            "corrections_register": register["classification"],
        },
        "artifact_sha256": {relative(path): sha256(path) for path in artifacts},
        "script_sha256": {relative(path): sha256(path) for path in scripts},
        "documentation_sha256": {relative(path): sha256(path) for path in documentation},
        "verification": {
            "all_commands_passed": verification["all_commands_passed"],
            "staged_file_count": verification["staged_file_count"],
            "protected_result_roots_diff_count": verification[
                "protected_result_roots_diff_count"
            ],
            "predeclaration_matches_expected": verification[
                "predeclaration_matches_expected"
            ],
        },
        "manifest_self_hash_note": (
            "manifest.json cannot include its own SHA-256 without recursion; all "
            "other new closeout artifacts are hashed above."
        ),
    }
    (OUTPUT / "manifest.json").write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    main()
