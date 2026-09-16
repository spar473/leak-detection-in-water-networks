"""Check whether efig05 runtime steps align with reduction-operation changes.

Reads retained Stage-1 artifacts only. When the observed steps do not align,
updates only the efig05 catalog caption; it does not regenerate the figure or
run a solver.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from representation_study.noise import sha256_of  # noqa: E402

E5 = ROOT / "results/representation/e5_20260915"
RERUN = ROOT / "results/representation/e5_rerun_noisebank_20260916"
CURVE_PATH = E5 / "1G_continuous_curve/prefix_curve.csv"
OPERATIONS_PATH = (
    ROOT
    / "data/network_design/titahi_bay_gloaming_hill/exact_reduced/exact_reduction_operations.json"
)
CATALOG_PATH = E5 / "figures/figure_catalog.json"
OUTPUT_PATH = RERUN / "runtime_step_diagnostic.json"


def operation_runs(operations: list[dict]) -> list[dict]:
    runs = []
    start = 1
    operation = operations[0]["operation"]
    node_count = 770
    start_nodes = node_count
    for prefix, row in enumerate(operations, 1):
        if row["operation"] != operation:
            runs.append({
                "start_prefix": start,
                "end_prefix": prefix - 1,
                "operation": operation,
                "start_node_count": start_nodes,
                "end_node_count": node_count,
            })
            start = prefix
            operation = row["operation"]
            start_nodes = node_count
        if row["operation"] != "merge_parallel":
            node_count -= 1
    runs.append({
        "start_prefix": start,
        "end_prefix": len(operations),
        "operation": operation,
        "start_node_count": start_nodes,
        "end_node_count": node_count,
    })
    return runs


def locate_step(
    curve: pd.DataFrame, operations: list[dict], runs: list[dict], low: int, high: int
) -> dict:
    frame = curve[curve["node_count"].between(low, high)].copy()
    frame["joint_log_change"] = (
        np.log(frame["runtime_seconds_state0"]).diff().abs()
        + np.log(frame["runtime_seconds_state114"]).diff().abs()
    ) / 2.0
    same_direction = (
        np.sign(np.log(frame["runtime_seconds_state0"]).diff())
        == np.sign(np.log(frame["runtime_seconds_state114"]).diff())
    )
    frame = frame[same_direction]
    row = frame.loc[frame["joint_log_change"].idxmax()]
    prefix = int(row["prefix"])
    before = curve.loc[curve["prefix"] == prefix - 1].iloc[0]
    current_operation = operations[prefix - 1]["operation"]
    previous_operation = operations[prefix - 2]["operation"]
    run = next(
        item for item in runs if item["start_prefix"] <= prefix <= item["end_prefix"]
    )
    return {
        "before_prefix": prefix - 1,
        "after_prefix": prefix,
        "before_node_count": int(before["node_count"]),
        "after_node_count": int(row["node_count"]),
        "state0_runtime_ratio_after_over_before": float(
            row["runtime_seconds_state0"] / before["runtime_seconds_state0"]
        ),
        "state114_runtime_ratio_after_over_before": float(
            row["runtime_seconds_state114"] / before["runtime_seconds_state114"]
        ),
        "previous_operation": previous_operation,
        "current_operation": current_operation,
        "operation_type_changed_at_step": previous_operation != current_operation,
        "containing_operation_run": run,
    }


def main() -> None:
    curve = pd.read_csv(CURVE_PATH)
    operations = json.loads(OPERATIONS_PATH.read_text(encoding="utf-8"))
    runs = operation_runs(operations)
    steps = [
        locate_step(curve, operations, runs, 480, 570),
        locate_step(curve, operations, runs, 280, 380),
    ]
    aligned = all(step["operation_type_changed_at_step"] for step in steps)
    payload = {
        "hypothesis": (
            "runtime steps near 525 and 325 nodes align with operation-type transitions, "
            "including the end of the pure-prune block at k=209"
        ),
        "method": (
            "within fixed node-count windows around the two visible steps, select the "
            "largest adjacent joint log-runtime change shared by states 0 and 114; "
            "compare that exact prefix with the retained operation log"
        ),
        "steps": steps,
        "pure_prune_boundary": {
            "end_prefix": 209,
            "end_node_count": 561,
            "next_prefix": 210,
            "next_operation": operations[209]["operation"],
        },
        "verdict": "ALIGN" if aligned else "DO_NOT_ALIGN",
        "interpretation": (
            "Both discontinuities occur inside uninterrupted contract_series runs, "
            "not at operation-type transitions; they are therefore likely solver-internal."
        ),
        "sources": {
            CURVE_PATH.relative_to(ROOT).as_posix(): sha256_of(CURVE_PATH),
            OPERATIONS_PATH.relative_to(ROOT).as_posix(): sha256_of(OPERATIONS_PATH),
        },
        "no_solver_runs": True,
    }
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(
        json.dumps(payload, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    if aligned:
        raise SystemExit(
            "The steps align; this script intentionally stops before the separately "
            "required supplementary-figure implementation."
        )

    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    entry = next(
        item
        for item in catalog["figures"]
        if item["name"] == "efig05_forward_solve_runtime"
    )
    entry["caption"] = (
        "Wall-clock for a single baseline (no-leak) forward solve at operational "
        "tolerance, for every one of the 611 exact-reduction prefixes, at demand "
        "states 0 and 114, against retained node count. Cost rises with network size "
        "from about 0.015 s at 179 nodes to about 2.0 s at 770 nodes. The two visible "
        "step discontinuities occur at prefixes 246 (527 to 526 nodes) and 464 (323 "
        "to 322 nodes). Both are contract_series operations inside uninterrupted "
        "contract_series runs (prefixes 231-257 and 455-479), so they do not align "
        "with operation-type transitions; the pure-prune block ends earlier at k=209 "
        "and 561 nodes. The steps are therefore likely solver-internal. Scatter within "
        "a node count reflects ordinary timing variation and parallel merges, which "
        "remove edges but no node. Measured with one other CPU-bound process running "
        "on a 28-core machine, so these are indicative rather than controlled "
        "benchmark timings."
    )
    entry["caption_update_generator"] = Path(__file__).relative_to(ROOT).as_posix()
    entry["caption_update_generator_sha256"] = sha256_of(Path(__file__))
    entry["runtime_step_diagnostic"] = OUTPUT_PATH.relative_to(ROOT).as_posix()
    entry["runtime_step_diagnostic_sha256"] = sha256_of(OUTPUT_PATH)
    entry["figure_outputs_unchanged"] = True
    CATALOG_PATH.write_text(
        json.dumps(catalog, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
