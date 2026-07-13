#!/usr/bin/env python3
"""Audit a clean Phase 3 reproduction against the frozen evidence package."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

SCIENTIFIC_TABLES = (
    "dataset_manifest.csv",
    "scenario_manifest.csv",
    "failed_generation_confirmation.csv",
    "calibration_selections.csv",
    "test_results.csv",
    "oracle_diagnostics.csv",
    "candidate_calibration_selections.csv",
    "candidate_results.csv",
    "candidate_oracle_diagnostics.csv",
    "ambiguity_diagnostics.csv",
    "seed_level_summary.csv",
    "pooled_summary.csv",
    "cross_seed_contrasts.csv",
)

DIAGNOSTIC_TABLES = (
    "hydraulic_generation_diagnostics.csv",
    "failed_hydraulic_generation_diagnostics.csv",
    "failure_manifest.csv",
)

NONDETERMINISTIC_COLUMNS = {
    "elapsed_seconds",
    "network_sha256",
    "exception_message",
    "warning_message",
    # Generation attempt 1 used RuntimeError; the diagnostics-only amendment
    # introduced this more specific subclass without changing the failure gate.
    "exception_type",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _compare_csv(authority: Path, reproduced: Path) -> dict[str, object]:
    left = pd.read_csv(authority)
    right = pd.read_csv(reproduced)
    columns = [column for column in left.columns if column not in NONDETERMINISTIC_COLUMNS]
    schema_match = columns == [
        column for column in right.columns if column not in NONDETERMINISTIC_COLUMNS
    ]
    row_count_match = len(left) == len(right)
    mismatches: list[str] = []
    if schema_match and row_count_match:
        for column in columns:
            a = left[column]
            b = right[column]
            if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
                same = np.isclose(
                    a.to_numpy(dtype=float),
                    b.to_numpy(dtype=float),
                    rtol=1e-12,
                    atol=1e-14,
                    equal_nan=True,
                )
            else:
                same = a.fillna("<NA>").astype(str).to_numpy() == b.fillna("<NA>").astype(str).to_numpy()
            if not bool(np.all(same)):
                mismatches.append(column)
    return {
        "authority_rows": len(left),
        "reproduced_rows": len(right),
        "schema_match": schema_match,
        "row_count_match": row_count_match,
        "mismatched_scientific_columns": mismatches,
        "scientifically_equivalent": schema_match and row_count_match and not mismatches,
    }


def _compare_arrays(authority: Path, reproduced: Path) -> dict[str, object]:
    left = np.load(authority)
    right = np.load(reproduced)
    shape_match = left.shape == right.shape
    close = shape_match and bool(np.allclose(left, right, rtol=1e-12, atol=1e-14, equal_nan=True))
    return {
        "shape": list(left.shape),
        "shape_match": shape_match,
        "byte_identical": _sha256(authority) == _sha256(reproduced),
        "numerically_equivalent": close,
    }


def audit(authority: Path, reproduced: Path) -> dict[str, object]:
    tables = {
        name: _compare_csv(authority / name, reproduced / name)
        for name in (*SCIENTIFIC_TABLES, *DIAGNOSTIC_TABLES)
    }
    arrays: dict[str, dict[str, object]] = {}
    for path in sorted(authority.glob("**/*.npy")):
        relative = path.relative_to(authority).as_posix()
        counterpart = reproduced / relative
        if counterpart.exists():
            arrays[relative] = _compare_arrays(path, counterpart)

    authority_summary = json.loads((authority / "phase3_summary.json").read_text())
    reproduced_summary = json.loads((reproduced / "phase3_summary.json").read_text())
    authority_scientific_summary = {
        key: value for key, value in authority_summary.items() if key != "completion_status"
    }
    reproduced_scientific_summary = {
        key: value for key, value in reproduced_summary.items() if key != "completion_status"
    }
    summary_match = authority_scientific_summary == reproduced_scientific_summary
    table_pass = all(item["scientifically_equivalent"] for item in tables.values())
    array_pass = all(item["numerically_equivalent"] for item in arrays.values())

    return {
        "protocol_id": "cross_seed_generalisation_v1",
        "status": (
            "scientific_outputs_reproduced_nonhydraulic_material_labels_nondeterministic"
            if table_pass and array_pass and summary_match
            else "reproduction_mismatch"
        ),
        "scientific_tables_equivalent": table_pass,
        "numeric_arrays_equivalent": array_pass,
        "phase3_scientific_summary_equivalent": summary_match,
        "selection_hashes_exact": {
            "parameter": _sha256(authority / "calibration_selections.csv")
            == _sha256(reproduced / "calibration_selections.csv"),
            "candidate": _sha256(authority / "candidate_calibration_selections.csv")
            == _sha256(reproduced / "candidate_calibration_selections.csv"),
        },
        "declared_nondeterminism": (
            "Tied nonhydraulic material-mode labels and elapsed times can differ. "
            "The diagnostic amendment also refines RuntimeError to "
            "SensitivityGenerationError while preserving stage and failed column. "
            "Topology, hydraulic attributes, sensitivity arrays, scenarios, selections, "
            "test/oracle results, summaries, and scientific conclusions are audited separately."
        ),
        "tables": tables,
        "arrays": arrays,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authority", type=Path, required=True)
    parser.add_argument("--reproduced", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.authority, args.reproduced)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(
        json.dumps(
            {
                key: result[key]
                for key in (
                    "status",
                    "scientific_tables_equivalent",
                    "numeric_arrays_equivalent",
                    "phase3_scientific_summary_equivalent",
                )
            },
            sort_keys=True,
        )
    )
    if result["status"] == "reproduction_mismatch":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
