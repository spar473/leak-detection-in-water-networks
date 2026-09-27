"""Write the E5 Stage 2 provenance manifest after execution and verification."""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import scipy

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "results/representation/e5_stage2_20260916"
PREDECLARATION = ROOT / "docs/STAGE1_PREDECLARATION.md"
INTERPRETATION_NOTE = ROOT / "docs/archive/E5_INTERPRETATION_NOTE.md"
EXPECTED_PREDECLARATION_SHA256 = (
    "b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d"
)
DECISION_RECORD = {
    "recorded_at_local": "2026-09-16T18:35:43.4608619+12:00",
    "recorded_at_utc": "2026-09-16T06:35:43.4608619Z",
    "file_last_write_local": "2026-09-16T18:35:34.8329313+12:00",
    "file_last_write_utc": "2026-09-16T06:35:34.8329313Z",
    "sha256_immediately_after_decisions_5_and_6": (
        "7e9f87971fe74b6b2982add1f6382d8be067ca26eedb38cc95850c9428eae568"
    ),
}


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


def local_mtime(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime).astimezone().isoformat(
        timespec="microseconds"
    )


def sequential_wrapper_execution_sha256() -> str:
    """Reconstruct the wrapper bytes loaded when the background run started.

    During the run, only the later summary label was corrected so timed-out
    trials report unavailable estimator-internal time as null. The Stage 1
    worker and every measurement setting were unchanged.
    """
    path = ROOT / "scripts/representation_study/run_e5_stage2_k0_sequential.py"
    text = path.read_text(encoding="utf-8")
    current = (
        '                "estimator_internal_seconds": (\n'
        '                    row.get("elapsed_seconds")\n'
        '                    if row["status"] == "completed"\n'
        "                    else None\n"
        "                ),\n"
    )
    execution = (
        '                "estimator_internal_seconds": row.get("elapsed_seconds"),\n'
    )
    if current not in text:
        raise RuntimeError("Cannot reconstruct the measurement-time wrapper source")
    text = text.replace(current, execution)
    repair_start = text.index("\n\ndef repair_summary_labels() -> None:")
    repair_end = text.index("\n\ndef main() -> None:", repair_start)
    text = text[:repair_start] + text[repair_end:]
    final_dispatch = (
        'if __name__ == "__main__":\n'
        '    if "--repair-summary-labels" in sys.argv:\n'
        "        repair_summary_labels()\n"
        "    else:\n"
        "        main()\n"
    )
    execution_dispatch = 'if __name__ == "__main__":\n    main()\n'
    if final_dispatch not in text:
        raise RuntimeError("Cannot reconstruct the measurement-time wrapper dispatch")
    text = text.replace(final_dispatch, execution_dispatch)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase4-start", required=True)
    args = parser.parse_args()

    predeclaration_end = sha256(PREDECLARATION)
    if predeclaration_end != EXPECTED_PREDECLARATION_SHA256:
        raise RuntimeError(
            "Frozen predeclaration hash changed: "
            f"{predeclaration_end} != {EXPECTED_PREDECLARATION_SHA256}"
        )

    tail_summary = json.loads((OUTPUT / "tail_summary.json").read_text(encoding="utf-8"))
    sequential = json.loads(
        (OUTPUT / "k0_nonlinear_sequential_summary.json").read_text(encoding="utf-8")
    )
    verification = json.loads((OUTPUT / "verification.json").read_text(encoding="utf-8"))
    classification = json.loads(
        (OUTPUT / "contention_classification.json").read_text(encoding="utf-8")
    )

    item_a_outputs = [
        OUTPUT / "tail_source.json",
        OUTPUT / "tail_numerator_denominator.json",
        OUTPUT / "tail_stratification.csv",
        OUTPUT / "tail_cross_arm.csv",
        OUTPUT / "tail_summary.json",
        OUTPUT / "figures/e5s2fig01_magnitude_tail_by_location_outcome.pdf",
        OUTPUT / "figures/e5s2fig01_magnitude_tail_by_location_outcome.svg",
        OUTPUT / "figures/e5s2fig01_magnitude_tail_by_location_outcome.png",
        OUTPUT / "figures/tables/relative_magnitude_error_by_location_outcome.csv",
        OUTPUT / "figures/figure_catalog.json",
    ]
    decision_time = datetime.fromisoformat(DECISION_RECORD["file_last_write_utc"])
    item_a_ordering = {
        relative(path): {
            "last_write_local": local_mtime(path),
            "postdates_decision_5": (
                datetime.fromtimestamp(path.stat().st_mtime).astimezone()
                > decision_time.astimezone()
            ),
        }
        for path in item_a_outputs
    }
    if not all(record["postdates_decision_5"] for record in item_a_ordering.values()):
        raise RuntimeError("At least one Item A output does not post-date Decision 5")

    source_scripts = [
        ROOT / "scripts/representation_study/build_e5_stage2_tail.py",
        ROOT / "scripts/representation_study/run_e5_stage2_k0_sequential.py",
        ROOT / "scripts/representation_study/verify_e5_stage2.py",
        ROOT / "scripts/representation_study/finalize_e5_stage2.py",
        ROOT / "scripts/representation_study/build_e5_1f_nonlinear.py",
        ROOT / "scripts/representation_study/run_e5_1f_nonlinear_parallel.py",
        ROOT / "scripts/representation_study/build_e5_1f_linear.py",
        ROOT / "scripts/visual_reports/p4p_figure_style.py",
    ]
    source_evidence = [
        ROOT / "results/representation/e5_20260915/1F_linear/k610_trials.csv",
        ROOT
        / "results/representation/e5_rerun_noisebank_20260916/1F_linear/k610_trials.csv",
        ROOT / "results/representation/E2_matched_20260912/case_results.csv",
        ROOT
        / "results/representation/execution_20260912/comparison/E3/case_results.csv",
        ROOT
        / "results/representation/execution_20260912/comparison/E4/case_results.csv",
        ROOT
        / "results/representation/e5_20260915/1F_nonlinear/k0_trials.jsonl",
        ROOT
        / "results/representation/e5_20260915/1F_nonlinear/k209_trials.jsonl",
        ROOT
        / "data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/A_exact_reduced.npy",
        ROOT
        / "data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/state_index.csv",
        ROOT
        / "data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/candidate_columns.csv",
    ]
    documentation = [
        ROOT / "docs/archive/E5_CLOSEOUT.md",
        INTERPRETATION_NOTE,
        ROOT / "docs/RESEARCH_LOG.md",
        ROOT / "docs/PROJECT_GUIDE.md",
        ROOT / "docs/S2_RESEARCH_SCOPE.md",
        ROOT / "docs/VALIDATION_CONTRACTS.md",
    ]
    phase2_trials = sequential.get("trials", [])
    phase2_end = (
        max(trial["trial_ended_at"] for trial in phase2_trials)
        if phase2_trials
        else sequential["precheck"]["timestamp"]
    )
    artifact_paths = sorted(
        path
        for path in OUTPUT.rglob("*")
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
            "platform": platform.platform(),
        },
        "predeclaration": {
            "path": relative(PREDECLARATION),
            "sha256_at_start": EXPECTED_PREDECLARATION_SHA256,
            "sha256_at_end": predeclaration_end,
            "unchanged": predeclaration_end == EXPECTED_PREDECLARATION_SHA256,
        },
        "decisions": {
            "decision_5": {
                **DECISION_RECORD,
                "title": "Magnitude-error reporting rule (Stage 2)",
            },
            "decision_6": {
                **DECISION_RECORD,
                "title": "Contention classification rule (Stage 2)",
            },
            "interpretation_note_final_sha256": sha256(INTERPRETATION_NOTE),
            "item_a_output_ordering": item_a_ordering,
            "all_item_a_outputs_postdate_decision_5": True,
        },
        "phase_timing": {
            "phase_1_decisions": {
                "started_at": DECISION_RECORD["file_last_write_local"],
                "completed_at": DECISION_RECORD["recorded_at_local"],
            },
            "phase_2_contention_and_remeasurement": {
                "started_at": classification["classification_timestamp"],
                "measurement_started_at": sequential["precheck"]["timestamp"],
                "completed_at": phase2_end,
            },
            "phase_3_tail_analysis": tail_summary["phase_timing"],
            "phase_4_documentation": {
                "started_at": args.phase4_start,
                "completed_at": max(local_mtime(path) for path in documentation),
            },
            "verification": {
                "started_at": verification["started_at"],
                "completed_at": verification["completed_at"],
            },
        },
        "item_b_outcome": sequential["outcome_classification"],
        "artifact_sha256": {relative(path): sha256(path) for path in artifact_paths},
        "source_script_sha256": {relative(path): sha256(path) for path in source_scripts},
        "measurement_source_note": {
            "sequential_wrapper_execution_sha256": (
                sequential_wrapper_execution_sha256()
            ),
            "sequential_wrapper_final_sha256": sha256(
                ROOT
                / "scripts/representation_study/run_e5_stage2_k0_sequential.py"
            ),
            "difference": (
                "Only the derived summary field for timed-out trials changed from "
                "the parent-observed elapsed value to null estimator-internal time; "
                "the unchanged Stage 1 worker produced every measurement."
            ),
        },
        "source_evidence_sha256": {relative(path): sha256(path) for path in source_evidence},
        "documentation_sha256": {relative(path): sha256(path) for path in documentation},
        "verification": {
            "all_commands_passed": verification["all_commands_passed"],
            "staged_file_count": verification["staged_file_count"],
            "commands": [
                {
                    "name": result["name"],
                    "command": result["command"],
                    "return_code": result["return_code"],
                }
                for result in verification["results"]
            ],
        },
        "manifest_self_hash_note": (
            "manifest.json cannot include its own SHA-256 without recursion; all "
            "other new Stage 2 artifacts are hashed above."
        ),
    }
    (OUTPUT / "manifest.json").write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


if __name__ == "__main__":
    main()
