"""User-approved regression: stored predictions and before/after objectives.

The historical CSV has no objectives. The unmodified source at 55987b4 supplies
the objective reference; no historical value is invented or backfilled.
"""
import ast
import csv
import subprocess
from pathlib import Path

import numpy as np
import pytest
from network_design.build_localisation_validation import load_context
from network_design.build_sensitivity_validation import make_presolve
from research_pipeline import nonlinear_estimation as nle
from research_pipeline.packed_comparison import load_retained_arrays, stable_rng, unique_sensitivity
from research_pipeline.packed_probes import ExactPackedProbe

ROOT = Path(__file__).resolve().parents[1]
BASE_COMMIT = "55987b46b5157da1d67f124aaa44ffb639ad0435"


@pytest.fixture(scope="module")
def regression_inputs():
    source = subprocess.check_output(
        ["git", "show", f"{BASE_COMMIT}:scripts/benchmarks/run_final_packed_network_comparison.py"],
        cwd=ROOT, text=True, encoding="utf-8",
    )
    original = next(n for n in ast.parse(source).body if isinstance(n, ast.ClassDef) and n.name == "ExactPackedProbe")
    namespace = {"np": np, "nle": nle, "make_presolve": make_presolve}
    exec(compile(ast.Module(body=[original], type_ignores=[]), "historical_probe", "exec"), namespace)
    with (ROOT / "results/final/nonlinear_vs_linear_packed_network/tables/case_results.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    return load_context(), load_retained_arrays(), rows, namespace["ExactPackedProbe"]


@pytest.mark.parametrize("state", [195, 34, 114])
@pytest.mark.parametrize("replicate", [-1, 0])
def test_original_and_extracted_probe(regression_inputs, tmp_path, state, replicate):
    context, arrays, rows, original_class = regression_inputs
    position = arrays["state_ids"].astype(int).tolist().index(state)
    arm = context.arms["exact_reduced"]
    demands = context.demands["exact_reduced"]["controlled"][position]
    sensors = [context.arm_indices["exact_reduced"][n] for n in context.identities["sensor_parent_node_ids"]]
    ids = context.equivalence.location_parent_node_ids
    candidates = [context.arm_indices["exact_reduced"][n] for n in ids]
    y = arrays["clean_residuals"][position, 0].copy()
    if replicate >= 0:
        y += arrays["noise"][position, replicate, 0].astype(float)
    outcomes = []
    for cls in (original_class, ExactPackedProbe):
        probe = cls(arm, demands, sensors)
        estimate = nle.exhaustive_nonlinear_estimate(
            probe, candidates, y, A_S=unique_sensitivity(context, position),
            max_magnitude=0.30 * float(demands.sum()), continuity_scale=float(demands.sum()),
        )
        prediction, _ = nle.seeded_prediction(estimate, stable_rng(state, 0, replicate))
        index = candidates.index(prediction)
        outcomes.append((ids[index], estimate.fits[index].objective))
    stored = next(r for r in rows if int(r["state_id"]) == state and int(r["scenario_index"]) == 0
                  and int(r["noise_replicate"]) == replicate and r["method"] == "nonlinear_one_sparse"
                  and float(r["noise_sd_mm"]) == (0.0 if replicate < 0 else 0.1))
    assert outcomes[0][0] == outcomes[1][0] == stored["predicted_parent_node_id"]
    assert abs(outcomes[0][1] - outcomes[1][1]) <= 1e-12
    with (tmp_path / "regression.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["implementation", "prediction", "objective"])
        writer.writerows((label, *result) for label, result in zip(("original", "extracted"), outcomes))
