"""Finalize the E5 noise-bank rerun from retained/generated artifacts only."""
from __future__ import annotations

import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import scipy

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from representation_study.build_e5_1f_linear import (  # noqa: E402
    RUN_ROOT,
    RUNGS,
    build_gap_attribution,
    build_invariance,
    build_reference_comparison,
    study_cases,
    write_json,
)
from representation_study.build_e5_1f_nonlinear import write_summary  # noqa: E402
from representation_study.config import CONFIG  # noqa: E402
from representation_study.gates import require  # noqa: E402
from representation_study.noise import NoiseBank, sha256_of  # noqa: E402

ORIGINAL_NONLINEAR = ROOT / "results/representation/e5_20260915/1F_nonlinear"
PREDECLARATION = ROOT / "docs/STAGE1_PREDECLARATION.md"


def refresh_linear_analysis() -> tuple[dict, dict, dict]:
    frames = {
        rung["k"]: pd.read_csv(RUN_ROOT / "1F_linear" / f"k{rung['k']}_trials.csv")
        for rung in RUNGS
    }
    summary = json.loads(
        (RUN_ROOT / "1F_linear/1F_linear_summary.json").read_text(encoding="utf-8")
    )
    comparison = build_reference_comparison(frames[610])
    invariance = build_invariance(frames, summary["rungs"])
    selected_cases = study_cases(NoiseBank().state_ids)
    attribution = build_gap_attribution(frames[610], selected_cases, comparison)
    write_json(RUN_ROOT / "e3_reference_comparison.json", comparison)
    write_json(RUN_ROOT / "linear_invariance_check.json", invariance)
    write_json(RUN_ROOT / "gap_attribution.json", attribution)
    return comparison, invariance, attribution


def regenerate_nonlinear_summary() -> dict:
    output = RUN_ROOT / "1F_nonlinear/1F_nonlinear_summary.json"
    regenerated = write_summary(ORIGINAL_NONLINEAR, output)
    retained = json.loads(
        (ORIGINAL_NONLINEAR / "1F_nonlinear_summary.json").read_text(encoding="utf-8")
    )
    comparisons = []
    for old, new in zip(retained["rungs"], regenerated["rungs"], strict=True):
        normalized = dict(new)
        normalized["mean_wall_clock_completed_seconds"] = normalized.pop(
            "mean_estimator_internal_seconds_completed"
        )
        comparisons.append({
            "k": old["k"],
            "all_other_fields_byte_for_value_equal": normalized == old,
        })
    require(
        all(row["all_other_fields_byte_for_value_equal"] for row in comparisons),
        "e5_nonlinear_summary_rename_only",
    )
    verification = {
        "source_summary": (
            ORIGINAL_NONLINEAR / "1F_nonlinear_summary.json"
        ).relative_to(ROOT).as_posix(),
        "source_summary_sha256": sha256_of(
            ORIGINAL_NONLINEAR / "1F_nonlinear_summary.json"
        ),
        "source_trial_sha256": {
            path.name: sha256_of(path)
            for path in sorted(ORIGINAL_NONLINEAR.glob("k*_trials.jsonl"))
        },
        "renamed_field": {
            "from": "mean_wall_clock_completed_seconds",
            "to": "mean_estimator_internal_seconds_completed",
        },
        "per_rung_comparison": comparisons,
        "all_other_fields_byte_for_value_equal": True,
        "no_solver_runs": True,
    }
    write_json(RUN_ROOT / "1F_nonlinear/nonlinear_summary_verification.json", verification)
    return verification


def write_manifest(comparison: dict, invariance: dict, nonlinear: dict) -> dict:
    metadata = json.loads(
        (RUN_ROOT / "run_metadata.json").read_text(encoding="utf-8")
    )
    predecl_hash = sha256_of(PREDECLARATION)
    require(
        predecl_hash == CONFIG.predeclaration_sha256,
        "e5_predeclaration_hash_finalization",
    )
    source_files = [
        ROOT / "scripts/representation_study/build_e5_1f_linear.py",
        ROOT / "scripts/representation_study/estimators.py",
        ROOT / "scripts/representation_study/noise.py",
        ROOT / "scripts/representation_study/build_e5_1f_nonlinear.py",
        ROOT / "scripts/representation_study/run_e5_1f_nonlinear_parallel.py",
        ROOT / "scripts/representation_study/build_e5_figures.py",
        ROOT / "scripts/representation_study/analyze_e5_runtime_steps.py",
        Path(__file__),
    ]
    artifact_hashes = {
        path.relative_to(RUN_ROOT).as_posix(): sha256_of(path)
        for path in sorted(RUN_ROOT.rglob("*"))
        if path.is_file() and path.name != "manifest.json"
    }
    manifest = {
        "source_head": metadata["source_head"],
        "branch": metadata["branch"],
        "start_wall_clock_timestamp": metadata["start_wall_clock_timestamp"],
        "linear_rerun_end_wall_clock_timestamp": metadata[
            "linear_rerun_end_wall_clock_timestamp"
        ],
        "finalization_end_wall_clock_timestamp": datetime.now()
        .astimezone()
        .isoformat(),
        "environment": {
            "python": sys.version,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "platform": platform.platform(),
        },
        "predeclaration_sha256_start": metadata["predeclaration_sha256"],
        "predeclaration_sha256_end": predecl_hash,
        "noise_bank": metadata["noise_bank"],
        "execution": metadata["execution"],
        "outcome": comparison["classification"],
        "all_rungs_invariant": invariance["all_rungs_invariant"],
        "nonlinear_summary_rename_only_verified": nonlinear[
            "all_other_fields_byte_for_value_equal"
        ],
        "source_sha256": {
            path.relative_to(ROOT).as_posix(): sha256_of(path) for path in source_files
        },
        "artifact_sha256": artifact_hashes,
        "git_head_at_finalization": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "no_solver_runs_during_finalization": True,
    }
    write_json(RUN_ROOT / "manifest.json", manifest)
    return manifest


def main() -> None:
    require(RUN_ROOT.exists(), "e5_rerun_exists", path=str(RUN_ROOT))
    comparison, invariance, _ = refresh_linear_analysis()
    nonlinear = regenerate_nonlinear_summary()
    manifest = write_manifest(comparison, invariance, nonlinear)
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
