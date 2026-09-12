"""Operational-tolerance warm/cold precision diagnostics; never a scoring gate."""
import csv

import numpy as np
from network_design.localisation_validation import sha256_of

from representation_study.arms import arm_layout, cases, consumer_total
from representation_study.gates import precision_diagnostic, require
from representation_study.probes import exact_probe

PRECISION_COLUMNS = ("case_id", "state", "location", "magnitude", "y_clean_inf", "p_h", "ratio", "status")


def _diagnostic_row(row):
    diagnostic = precision_diagnostic(row["case_id"], float(row["y_clean_inf"]), float(row["p_h"]))
    return {**row, **diagnostic, "status": "below_numerical_resolution"
            if diagnostic["below_numerical_resolution"] else "scorable"}


def read_precision(output):
    """Read a precision artifact without allowing it to select or reject cases."""
    path = output / "precision_check.csv"
    require(path.exists(), "precision_required", path=str(path))
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        require(tuple(reader.fieldnames or ()) == PRECISION_COLUMNS, "precision_schema", path=str(path))
        rows = [_diagnostic_row(row) for row in reader]
    require(len(rows) == 108 and len({r["case_id"] for r in rows}) == 108, "precision_inventory")
    return {r["case_id"]: r for r in rows}


def run(context, output, manifest):
    path = output / "precision_check.csv"
    if path.exists():
        return read_precision(output)
    sensors, candidates = arm_layout(context, "exact_reduced")
    values, spreads, total_calls = [], [], 0
    for case in cases(context):
        demands = context.demands["exact_reduced"]["controlled"][case.state_position]
        probe = exact_probe(context.arms["exact_reduced"], demands, sensors, profile="operational")
        magnitude = case.fraction * consumer_total(demands)
        clean, warm = probe.full_heads(candidates[case.location_index], magnitude)
        leaks = np.zeros(probe.solver.num_nodes)
        leaks[candidates[case.location_index]] = magnitude
        cold = probe.solver.solve(demands, leaks=leaks, initial_heads=None)
        spreads.append(float(np.max(np.abs(np.asarray(warm["heads"])[sensors] - np.asarray(cold["heads"])[sensors]))))
        values.append((case, float(np.max(np.abs(clean[sensors])))))
        total_calls += probe.solver.n_solver_calls_total
    precision = max(spreads)
    rows = []
    for case, signal in values:
        diagnostic = precision_diagnostic(case.case_id, signal, precision)
        rows.append({"case_id": case.case_id, "state": case.state, "location": case.location,
                     "magnitude": case.fraction, "y_clean_inf": signal, "p_h": precision,
                     "ratio": diagnostic["precision_ratio"],
                     "status": "below_numerical_resolution" if diagnostic["below_numerical_resolution"] else "scorable"})
    with path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=PRECISION_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    manifest.data["precision_sha256"] = sha256_of(path)
    manifest.data["precision_solver_calls_total"] = total_calls
    manifest.data["gate_results"]["precision"] = {
        "passed": True, "non_blocking": True, "p_h": precision, "cases": len(rows),
        "below_numerical_resolution": [r["case_id"] for r in rows if r["status"] == "below_numerical_resolution"],
    }
    manifest.save()
    return {r["case_id"]: _diagnostic_row(r) for r in rows}
