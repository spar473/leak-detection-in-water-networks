#!/usr/bin/env python3
"""Compare deterministic Phase 4 science fields across clean runs."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

TABLES = (
    "laplacian_manifest.csv",
    "calibration_grid_summary.csv",
    "calibration_selections.csv",
    "test_results.csv",
    "one_leak_calibration_grid_summary.csv",
    "one_leak_calibration_selections.csv",
    "one_leak_test_results.csv",
    "controlled_comparison_summary.csv",
    "paired_graph_comparison.csv",
    "seed_level_graph_comparison.csv",
    "pooled_graph_comparison.csv",
)
TIMING = {"mean_runtime_seconds", "runtime_seconds"}


def compare(left_path: Path, right_path: Path) -> dict[str, object]:
    left = pd.read_csv(left_path)
    right = pd.read_csv(right_path)
    columns = [column for column in left.columns if "runtime_seconds" not in column]
    mismatches = []
    if len(left) == len(right) and columns == [
        column for column in right.columns if "runtime_seconds" not in column
    ]:
        for column in columns:
            a, b = left[column], right[column]
            if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
                same = np.isclose(a.astype(float), b.astype(float), rtol=1e-12, atol=1e-14, equal_nan=True)
            else:
                same = a.fillna("<NA>").astype(str).to_numpy() == b.fillna("<NA>").astype(str).to_numpy()
            if not bool(np.all(same)):
                mismatches.append(column)
    else:
        mismatches.append("schema_or_row_count")
    return {"rows": len(left), "mismatched_columns": mismatches, "equivalent": not mismatches}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--authority", type=Path, required=True)
    parser.add_argument("--reproduced", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    tables = {name: compare(args.authority / name, args.reproduced / name) for name in TABLES}
    result = {
        "protocol_id": "graph_structured_inverse_v1",
        "status": "scientific_outputs_reproduced_timing_fields_environment_dependent"
        if all(item["equivalent"] for item in tables.values())
        else "reproduction_mismatch",
        "timing_fields_excluded": sorted(TIMING),
        "tables": tables,
    }
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": result["status"], "tables": len(tables)}))
    if result["status"] == "reproduction_mismatch":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
