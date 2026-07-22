"""Compare the frozen Phase 0 outputs with the declared Python 3.12 reproduction."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ORIGINAL = ROOT / "results/next_phase/evaluation_protocol_20260711"
DEFAULT_REPRODUCED = Path("/tmp/p4p-phase0-output-repro-312")
DEFAULT_OUTPUT = ROOT / "results/next_phase/evaluation_protocol_20260711_py312_audit"
BASELINE_COMMIT = "1975b05b356bdb0a885c2aa9fdf661d109b0cb99"
CSV_FILES = (
    "split_manifest.csv",
    "parameter_selection_results.csv",
    "candidate_uncertainty_results.csv",
    "hydraulic_failure_audit.csv",
)
ALL_FILES = (
    "evaluation_config.yaml",
    "split_manifest.csv",
    "parameter_selection_results.csv",
    "candidate_uncertainty_results.csv",
    "hydraulic_failure_audit.csv",
    "NEXT_PHASE_READOUT.md",
)
EXPECTED_OUTPUTS = (
    "reproduction_config.yaml",
    "file_comparison.csv",
    "parameter_selection_changes.csv",
    "candidate_policy_changes.csv",
    "reproduction_summary.json",
    "REPRODUCTION_READOUT.md",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def portable_source(value: object) -> str:
    text = str(value)
    for marker in ("data/current/", "results/current/"):
        if marker in text:
            return text[text.index(marker) :]
    return text


def dataframe_difference(original: pd.DataFrame, reproduced: pd.DataFrame) -> dict[str, Any]:
    if list(original.columns) != list(reproduced.columns) or original.shape != reproduced.shape:
        return {
            "schema_equal": False,
            "nonnumeric_difference_count": None,
            "numeric_difference_count": None,
            "maximum_numeric_absolute_difference": None,
            "maximum_numeric_relative_difference": None,
        }
    nonnumeric_count = 0
    numeric_count = 0
    maximum_absolute = 0.0
    maximum_relative = 0.0
    for column in original.columns:
        left = original[column]
        right = reproduced[column]
        if pd.api.types.is_numeric_dtype(left) and pd.api.types.is_numeric_dtype(right):
            left_values = pd.to_numeric(left, errors="coerce").to_numpy(float)
            right_values = pd.to_numeric(right, errors="coerce").to_numpy(float)
            finite = np.isfinite(left_values) & np.isfinite(right_values)
            differences = np.abs(left_values[finite] - right_values[finite])
            numeric_count += int(np.sum(differences > 0.0))
            numeric_count += int(np.sum(np.isnan(left_values) != np.isnan(right_values)))
            if differences.size:
                maximum_absolute = max(maximum_absolute, float(np.max(differences)))
                scale = np.maximum(np.maximum(np.abs(left_values[finite]), np.abs(right_values[finite])), 1e-30)
                maximum_relative = max(maximum_relative, float(np.max(differences / scale)))
        else:
            left_values = left.fillna("<NA>").map(portable_source).astype(str).to_numpy()
            right_values = right.fillna("<NA>").map(portable_source).astype(str).to_numpy()
            nonnumeric_count += int(np.sum(left_values != right_values))
    return {
        "schema_equal": True,
        "nonnumeric_difference_count": nonnumeric_count,
        "numeric_difference_count": numeric_count,
        "maximum_numeric_absolute_difference": maximum_absolute,
        "maximum_numeric_relative_difference": maximum_relative,
    }


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"Cannot write empty CSV: {path}")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def compare_files(original: Path, reproduced: Path) -> list[dict[str, Any]]:
    rows = []
    for name in ALL_FILES:
        original_path = original / name
        reproduced_path = reproduced / name
        row: dict[str, Any] = {
            "file": name,
            "original_sha256": sha256(original_path),
            "py312_sha256": sha256(reproduced_path),
            "byte_identical": int(original_path.read_bytes() == reproduced_path.read_bytes()),
            "original_rows": None,
            "py312_rows": None,
            "schema_equal": None,
            "nonnumeric_difference_count_after_path_normalisation": None,
            "numeric_difference_count": None,
            "maximum_numeric_absolute_difference": None,
            "maximum_numeric_relative_difference": None,
            "interpretation": "text_or_configuration_file",
        }
        if name in CSV_FILES:
            left = pd.read_csv(original_path)
            right = pd.read_csv(reproduced_path)
            metrics = dataframe_difference(left, right)
            row.update(
                {
                    "original_rows": len(left),
                    "py312_rows": len(right),
                    "schema_equal": int(bool(metrics["schema_equal"])),
                    "nonnumeric_difference_count_after_path_normalisation": metrics["nonnumeric_difference_count"],
                    "numeric_difference_count": metrics["numeric_difference_count"],
                    "maximum_numeric_absolute_difference": metrics["maximum_numeric_absolute_difference"],
                    "maximum_numeric_relative_difference": metrics["maximum_numeric_relative_difference"],
                    "interpretation": "parsed_csv_comparison",
                }
            )
        elif name == "NEXT_PHASE_READOUT.md":
            row["interpretation"] = "curated_readout_not_command_byte_reproducible"
        rows.append(row)
    return rows


def parameter_changes(original: pd.DataFrame, reproduced: pd.DataFrame) -> list[dict[str, Any]]:
    keys = ["dataset", "model", "measurement_mode", "parameter_selection_method", "evaluation_role"]
    merged = original.merge(reproduced, on=keys, suffixes=("_original", "_py312"), validate="one_to_one")
    changed = ~np.isclose(
        merged["selected_parameter_original"],
        merged["selected_parameter_py312"],
        rtol=0.0,
        atol=0.0,
        equal_nan=True,
    )
    columns = [
        *keys,
        "selected_parameter_original",
        "selected_parameter_py312",
        "mean_graph_distance_original",
        "mean_graph_distance_py312",
        "oracle_gap_original",
        "oracle_gap_py312",
    ]
    return merged.loc[changed, columns].to_dict(orient="records")


def candidate_changes(original: pd.DataFrame, reproduced: pd.DataFrame) -> list[dict[str, Any]]:
    keys = ["dataset", "model", "measurement_mode", "target_coverage", "evaluation_role"]
    merged = original.merge(reproduced, on=keys, suffixes=("_original", "_py312"), validate="one_to_one")
    changed = np.zeros(len(merged), dtype=bool)
    for column in ("rule_type", "calibration_target_status", "target_status"):
        changed |= (
            merged[f"{column}_original"].fillna("<NA>").astype(str)
            != merged[f"{column}_py312"].fillna("<NA>").astype(str)
        ).to_numpy()
    for column in ("rule_parameter", "complete_support_coverage", "mean_candidate_count"):
        changed |= ~np.isclose(
            merged[f"{column}_original"], merged[f"{column}_py312"], rtol=0.0, atol=0.0, equal_nan=True
        )
    columns = [
        *keys,
        "rule_type_original",
        "rule_type_py312",
        "rule_parameter_original",
        "rule_parameter_py312",
        "calibration_target_status_original",
        "calibration_target_status_py312",
        "target_status_original",
        "target_status_py312",
        "complete_support_coverage_original",
        "complete_support_coverage_py312",
        "mean_candidate_count_original",
        "mean_candidate_count_py312",
    ]
    return merged.loc[changed, columns].to_dict(orient="records")


def graph_outcomes(frame: pd.DataFrame) -> dict[str, Any]:
    test = frame[frame["evaluation_role"] == "test_evaluation"]
    pivot = test.pivot_table(
        index=["dataset", "model", "measurement_mode"],
        columns="parameter_selection_method",
        values="mean_graph_distance",
        aggfunc="first",
    )
    difference = pivot["calibration_graph_primary"] - pivot["residual_minimum"]
    graph_rows = test[test["parameter_selection_method"] == "calibration_graph_primary"]
    return {
        "graph_primary_better": int(np.sum(difference < -1e-12)),
        "graph_primary_tied": int(np.sum(np.abs(difference) <= 1e-12)),
        "graph_primary_worse": int(np.sum(difference > 1e-12)),
        "median_test_to_oracle_gap": float(np.nanmedian(graph_rows["oracle_gap"])),
    }


def candidate_headline(frame: pd.DataFrame, target: float) -> dict[str, Any]:
    rows = frame[
        (frame["measurement_mode"] == "scenario_noisy")
        & (frame["target_coverage"] == target)
        & (frame["evaluation_role"] == "test_evaluation")
    ]
    feasible = rows["calibration_target_status"] == "target_achieved"
    met = rows["target_status"] == "target_achieved"
    return {
        "calibration_feasible_groups": int(np.sum(feasible)),
        "test_target_achieved_groups": int(np.sum(met)),
        "mean_test_coverage_among_calibration_feasible": float(rows.loc[feasible, "complete_support_coverage"].mean()),
        "mean_test_candidate_count_among_calibration_feasible": float(rows.loc[feasible, "mean_candidate_count"].mean()),
    }


def write_config(output: Path) -> None:
    lines = [
        "audit_id: evaluation_protocol_20260711_py312_reproduction",
        f"baseline_commit: {BASELINE_COMMIT}",
        "baseline_environment: recorded_cpython_3_11_5",
        "reproduction_python: 3.12.13",
        "reproduction_lock: requirements-lock.txt",
        "tests: 144_passed",
        "baseline_replacement: false",
        "evidence_class: environment_reproduction_audit",
    ]
    (output / "reproduction_config.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_readout(output: Path, summary: dict[str, Any]) -> None:
    original = summary["headline_comparison"]["original"]
    reproduced = summary["headline_comparison"]["py312"]
    original_graph = original["graph_primary"]
    reproduced_graph = reproduced["graph_primary"]
    original_80 = original["coverage_0_80"]
    reproduced_80 = reproduced["coverage_0_80"]
    original_90 = original["coverage_0_90"]
    reproduced_90 = reproduced["coverage_0_90"]
    lines = [
        "# Phase 0 Python 3.12 Reproduction Audit",
        "",
        "Status: **TESTS PASS; OUTPUTS ARE NOT ENVIRONMENT-EQUIVALENT**.",
        "",
        (
            "The exact baseline commit passed all 144 tests under the declared Python 3.12 lock. The original Phase 0 "
            "outputs remain frozen because several selection-dependent tables change materially under the locked "
            "dependency versions."
        ),
        "",
        f"- Selected-parameter rows changed: {summary['selected_parameter_rows_changed']}/864.",
        f"- Calibration-selection rows changed: {summary['calibration_selection_rows_changed']}/384.",
        (
            "- Original graph-primary better/tied/worse: "
            f"{original_graph['graph_primary_better']}/{original_graph['graph_primary_tied']}/"
            f"{original_graph['graph_primary_worse']}."
        ),
        (
            "- Python 3.12 graph-primary better/tied/worse: "
            f"{reproduced_graph['graph_primary_better']}/{reproduced_graph['graph_primary_tied']}/"
            f"{reproduced_graph['graph_primary_worse']}."
        ),
        (
            f"- Original 0.80 coverage feasible/met: {original_80['calibration_feasible_groups']}/"
            f"{original_80['test_target_achieved_groups']}."
        ),
        (
            f"- Python 3.12 0.80 coverage feasible/met: {reproduced_80['calibration_feasible_groups']}/"
            f"{reproduced_80['test_target_achieved_groups']}."
        ),
        (
            f"- Original 0.90 coverage feasible/met: {original_90['calibration_feasible_groups']}/"
            f"{original_90['test_target_achieved_groups']}."
        ),
        (
            f"- Python 3.12 0.90 coverage feasible/met: {reproduced_90['calibration_feasible_groups']}/"
            f"{reproduced_90['test_target_achieved_groups']}."
        ),
        "",
        (
            "Decision: preserve the original Phase 0 evidence as the commit-level baseline tied to its recorded "
            "environment. Treat this package as environment-sensitivity evidence. All future phases must use one "
            "declared environment without mixing selection results across locks."
        ),
    ]
    (output / "REPRODUCTION_READOUT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build(original: Path, reproduced: Path, output: Path) -> dict[str, Any]:
    for directory in (original, reproduced):
        missing = [name for name in ALL_FILES if not (directory / name).exists()]
        if missing:
            raise FileNotFoundError(f"Missing reproduction inputs in {directory}: {missing}")
    output.mkdir(parents=True, exist_ok=True)
    files = compare_files(original, reproduced)
    original_parameter = pd.read_csv(original / "parameter_selection_results.csv")
    reproduced_parameter = pd.read_csv(reproduced / "parameter_selection_results.csv")
    original_candidate = pd.read_csv(original / "candidate_uncertainty_results.csv")
    reproduced_candidate = pd.read_csv(reproduced / "candidate_uncertainty_results.csv")
    parameter = parameter_changes(original_parameter, reproduced_parameter)
    candidate = candidate_changes(original_candidate, reproduced_candidate)
    calibration_changes = sum(row["evaluation_role"] == "calibration_selection" for row in parameter)
    summary = {
        "audit_id": "evaluation_protocol_20260711_py312_reproduction",
        "baseline_commit": BASELINE_COMMIT,
        "test_result": {"python": "3.12.13", "lock": "requirements-lock.txt", "passed": 144, "failed": 0},
        "overall_status": "tests_passed_outputs_not_environment_equivalent",
        "baseline_replaced": False,
        "file_comparison": files,
        "selected_parameter_rows_changed": len(parameter),
        "calibration_selection_rows_changed": calibration_changes,
        "candidate_rows_changed": len(candidate),
        "headline_comparison": {
            "original": {
                "graph_primary": graph_outcomes(original_parameter),
                "coverage_0_80": candidate_headline(original_candidate, 0.8),
                "coverage_0_90": candidate_headline(original_candidate, 0.9),
            },
            "py312": {
                "graph_primary": graph_outcomes(reproduced_parameter),
                "coverage_0_80": candidate_headline(reproduced_candidate, 0.8),
                "coverage_0_90": candidate_headline(reproduced_candidate, 0.9),
            },
        },
        "interpretation": (
            "The baseline code is test-compatible with Python 3.12, but selection-dependent results are sensitive "
            "to the numerical-library environment. The original baseline remains authoritative for its recorded environment."
        ),
    }
    write_config(output)
    write_csv(output / "file_comparison.csv", files)
    write_csv(output / "parameter_selection_changes.csv", parameter)
    write_csv(output / "candidate_policy_changes.csv", candidate)
    (output / "reproduction_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_readout(output, summary)
    actual = sorted(path.name for path in output.iterdir() if path.is_file())
    if actual != sorted(EXPECTED_OUTPUTS):
        raise RuntimeError(f"Phase 0 audit output inventory mismatch: {actual}")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-dir", type=Path, default=DEFAULT_ORIGINAL)
    parser.add_argument("--reproduced-dir", type=Path, default=DEFAULT_REPRODUCED)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    summary = build(args.original_dir, args.reproduced_dir, args.output_dir)
    print(
        json.dumps(
            {
                "overall_status": summary["overall_status"],
                "selected_parameter_rows_changed": summary["selected_parameter_rows_changed"],
                "output_dir": str(args.output_dir),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
