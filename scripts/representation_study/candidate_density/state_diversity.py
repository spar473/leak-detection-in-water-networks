"""Candidate-density follow-up, Addendum 1: state diversity (linear only).

Implements ``docs/CANDIDATE_DENSITY_FOLLOWUP_ADDENDUM_01.md``: the parent study's
primary claim (top-1 at P = 178 minus P = 9) re-tested for the linear estimator
over 40 randomly drawn demand states, with the state as the resampled unit.

The tensor builder (``compute_arm_matrices``), truth path, linear record path
and winner rule are Stage 1/2's, unchanged. GQ0 proves the builder reproduces
the retained tensor; GQ1 proves the runner reproduces Stage 2's linear rows.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
from network_design.build_sensitivity_validation import compute_arm_matrices
from network_design.localisation_validation import sha256_of
from research_pipeline.hierarchical_bootstrap import paired_contrast_bootstrap
from research_pipeline.packed_comparison import extra_noise_vector
from threadpoolctl import threadpool_limits

from representation_study.arms import Case, consumer_total, study_context
from representation_study.candidate_density.config import CD_CONFIG, canonical_pool
from representation_study.candidate_density.derive import ParentGeometry, macro_average
from representation_study.candidate_density.followup import OUTPUT, preconditions
from representation_study.candidate_density.stage1 import (
    BLAS_ENV,
    POOL_A,
    candidate_records_for_trial,
    code_provenance,
    git,
    package_versions,
    read_csv,
    select_payload,
    utc_now,
    write_csv,
    write_json,
)
from representation_study.candidate_density.stage2 import STAGE2_OUTPUT
from representation_study.config import CONFIG, ROOT
from representation_study.gates import require
from representation_study.probes import exact_probe

ADDENDUM = ROOT / "docs/CANDIDATE_DENSITY_FOLLOWUP_ADDENDUM_01.md"
ADDENDUM_SHA256 = "43b0e1369f39678147f503fe1aa86a493af19005abd2b25c245ce3599124077a"
OUT = OUTPUT / "05_state_diversity"
STATE_SEED = 20260924
N_STATES = 40
METHOD = "linear_nearest_signature"
MAGNITUDES = (0.05, 0.10, 0.20)
SIGMAS = (0.0, 0.05, 0.1, 0.2, 0.5, 1.0)
GQ1_SIGMAS = (0.0, 0.05, 0.2, 0.5, 1.0)

_CONTEXT = None
_POOL = None
_GEOMETRY = None


def draw_states(context) -> list[int]:
    original = set(CONFIG.states)
    eligible = sorted(int(s) for s in context.states.state_ids if int(s) not in original)
    require(len(eligible) == 333, "q3_eligible_states", actual=len(eligible))
    rng = np.random.default_rng(STATE_SEED)
    return sorted(int(eligible[i]) for i in rng.choice(len(eligible), size=N_STATES, replace=False))


def state_tensor(context, pool, state: int) -> np.ndarray:
    position = [int(s) for s in context.states.state_ids].index(state)
    matrices = compute_arm_matrices(
        context.arms[CD_CONFIG.arm], context.arm_indices[CD_CONFIG.arm],
        {"sensor_parent_node_ids": list(CONFIG.sensor_ids), "candidate_parent_node_ids": list(pool)},
        np.stack([context.demands[CD_CONFIG.arm]["controlled"][position]]), [str(state)],
    )
    return np.asarray(matrices["A"], dtype=float)[0]


def initialize_worker() -> None:
    global _CONTEXT, _POOL, _GEOMETRY
    _CONTEXT = study_context()
    _POOL = canonical_pool(_CONTEXT)
    _GEOMETRY = ParentGeometry(_CONTEXT)


def noise_vector(state: int, scenario: int, sigma: float) -> np.ndarray:
    if sigma == 0.0:
        return np.zeros(len(CONFIG.sensor_ids), dtype=float)
    return extra_noise_vector(state, scenario, 0, sigma, len(CONFIG.sensor_ids))


def evaluate_state(task: tuple[int, tuple[float, ...]]) -> dict:
    """Every trial for one state; returns its tensor and its trial rows."""
    state, sigmas = task
    context, pool, geometry = _CONTEXT, _POOL, _GEOMETRY
    truth_nine = tuple(CD_CONFIG.truth_ids)
    arm = context.arms[CD_CONFIG.arm]
    index = context.arm_indices[CD_CONFIG.arm]
    sensors = [index[node] for node in CONFIG.sensor_ids]
    position = [int(s) for s in context.states.state_ids].index(state)
    demands = context.demands[CD_CONFIG.arm]["controlled"][position]
    rows = []
    with threadpool_limits(limits=1):
        matrix = state_tensor(context, pool, state)
        candidates = [index[node] for node in pool]
        continuity_scale = consumer_total(demands)
        for profile in ("verification", "operational"):
            chosen = [s for s in sigmas if (s == 0.0) == (profile == "verification")]
            if not chosen:
                continue
            truth = exact_probe(arm, demands, sensors, profile=profile, role="truth")
            search = exact_probe(arm, demands, sensors, profile=profile, role="search")
            for location_index, location in enumerate(truth_nine):
                for fraction in MAGNITUDES:
                    case = Case(state, position, location, location_index, fraction,
                                location_index * 3 + CONFIG.retained_magnitudes.index(fraction))
                    magnitude = fraction * consumer_total(truth.demands)
                    difference, _ = truth.full_heads(index[location], magnitude)
                    clean = np.asarray(difference[truth.sensor_nodes], dtype=float)
                    for sigma in chosen:
                        replicate = -1 if sigma == 0.0 else 0
                        observation = clean + noise_vector(state, case.source_scenario, sigma)
                        records, meta = candidate_records_for_trial(
                            method=METHOD, case=case, sigma=sigma, replicate=replicate,
                            observation=observation, matrix=matrix, pool_ids=pool,
                            candidate_indices=candidates, search=search, verifier=search,
                            continuity_scale=continuity_scale)
                        payload = {"estimator": METHOD, "candidate_records": records,
                                   "true_parent_node_id": location, **meta}
                        row = {"state_id": state, "case_id": case.case_id, "true_parent_node_id": location,
                               "magnitude_fraction": fraction, "sigma_mm": sigma, "replicate": replicate}
                        for size, members in ((9, truth_nine), (178, pool)):
                            selection = select_payload(payload, members)
                            row[f"predicted_p{size}"] = selection.winner_node_id
                            row[f"rank_p{size}"] = selection.true_location_rank
                            row[f"tie_p{size}"] = len(selection.tie_set_node_ids)
                            row[f"correct_p{size}"] = selection.winner_node_id == location
                            row[f"distance_m_p{size}"] = geometry.distance_m(location, selection.winner_node_id)
                        rows.append(row)
    return {"state": state, "tensor": matrix, "rows": rows}


def gq0(context, pool) -> dict:
    retained = np.load(POOL_A, allow_pickle=False)
    identical = {state: bool(np.array_equal(state_tensor(context, pool, state), retained[i]))
                 for i, state in enumerate(CONFIG.states)}
    return {"passed": all(identical.values()), "bit_identical": {str(k): v for k, v in identical.items()}}


def gq1(results: list[dict]) -> dict:
    stage2 = {(r["case_id"], float(r["sigma_mm"]), int(r["replicate"])): r
              for r in read_csv(STAGE2_OUTPUT / "case_results.csv") if r["estimator"] == METHOD}
    comparisons, mismatches = 0, []
    tied = 0
    for result in results:
        for row in result["rows"]:
            reference = stage2[(row["case_id"], float(row["sigma_mm"]), int(row["replicate"]))]
            if row["tie_p178"] != 1 or int(reference["tie_set_size"]) != 1:
                tied += 1
                continue
            comparisons += 1
            if (row["predicted_p178"] != reference["predicted_parent_node_id"]
                    or int(row["rank_p178"]) != int(reference["true_location_rank"])):
                mismatches.append({k: row[k] for k in ("case_id", "sigma_mm", "predicted_p178", "rank_p178")})
    return {"passed": not mismatches and comparisons > 0, "untied_comparisons": comparisons,
            "tied_in_either": tied, "mismatches": mismatches[:20]}


def c3(frame: pd.DataFrame) -> dict:
    long = pd.concat([
        frame.assign(pool_label=str(size), correct=frame[f"correct_p{size}"].astype(bool))
        for size in (9, 178)
    ], ignore_index=True)
    long["scenario_id"] = long["case_id"]
    long["replicate_id"] = long["sigma_mm"].astype(str)
    long["correct_value"] = long["correct"].astype(float)
    outcome = paired_contrast_bootstrap(long, method_column="pool_label", method_a="178",
                                        method_b="9", value_column="correct_value")
    top9 = macro_average(long[long["pool_label"] == "9"], "correct")
    top178 = macro_average(long[long["pool_label"] == "178"], "correct")
    per_state = (frame.groupby("state_id")[["correct_p9", "correct_p178"]].mean()
                 .assign(difference=lambda d: d["correct_p178"] - d["correct_p9"]))
    strong = frame["true_parent_node_id"].isin(["PN0019", "PN0048"])
    split = {label: {"top1_p9": float(sub["correct_p9"].mean()), "top1_p178": float(sub["correct_p178"].mean())}
             for label, sub in (("PN0019_PN0048", frame[strong]), ("other_seven", frame[~strong]))}
    clean = frame[frame["sigma_mm"] == 0.0].groupby("state_id")["correct_p178"].mean()
    verdict = ("supported" if outcome.ci_high < -0.05 else
               "equivalent" if outcome.ci_low >= -0.05 and outcome.ci_high <= 0.05 else "inconclusive")
    return {
        "claim": "C3: linear top-1 at P = 178 minus P = 9 across 40 new demand states, headline magnitudes",
        "bootstrap": {"implementation": "paired_contrast_bootstrap", "B": 2000, "seed": 20260802,
                      "clustering": "state_id -> case_id -> sigma"},
        "macro_top1_p9": top9, "macro_top1_p178": top178, "macro_difference": top178 - top9,
        "point_estimate": outcome.point_estimate, "ci_low": outcome.ci_low, "ci_high": outcome.ci_high,
        "n_states": int(frame["state_id"].nunique()), "verdict": verdict,
        "per_state_difference": {"min": float(per_state["difference"].min()),
                                 "median": float(per_state["difference"].median()),
                                 "max": float(per_state["difference"].max()),
                                 "share_negative": float((per_state["difference"] < 0).mean())},
        "strong_location_split": split,
        "noiseless_p178_top1_across_states": {"min": float(clean.min()), "median": float(clean.median()),
                                               "max": float(clean.max())},
    }


def run(workers: int) -> dict:
    started = time.perf_counter()
    require(sha256_of(ADDENDUM) == ADDENDUM_SHA256, "q3_addendum", actual=sha256_of(ADDENDUM))
    gates = preconditions()
    context = study_context()
    pool = canonical_pool(context)
    OUT.mkdir(parents=True, exist_ok=True)
    gates["GQ0"] = gq0(context, pool)
    require(gates["GQ0"]["passed"], "GQ0", result=gates["GQ0"])
    states = draw_states(context)
    with ProcessPoolExecutor(max_workers=workers, initializer=initialize_worker) as executor:
        anchor = list(executor.map(evaluate_state, [(s, GQ1_SIGMAS) for s in CONFIG.states]))
        gates["GQ1"] = gq1(anchor)
        write_json(OUT / "gq1_anchor.json", gates["GQ1"])
        require(gates["GQ1"]["passed"], "GQ1", result=gates["GQ1"])
        results = []
        for done, result in enumerate(executor.map(evaluate_state, [(s, SIGMAS) for s in states]), 1):
            results.append(result)
            print(f"state_diversity: {done}/{len(states)} states", flush=True)
    frame = pd.DataFrame([row for result in results for row in result["rows"]])
    require(len(frame) == N_STATES * 9 * 3 * len(SIGMAS), "q3_trial_count", actual=len(frame))
    frame.to_csv(OUT / "trial_rows.csv", index=False, lineterminator="\n")
    np.save(OUT / "A_states40.npy", np.stack([r["tensor"] for r in results]), allow_pickle=False)
    write_csv(OUT / "states.csv", [{"tensor_position": i, "state_id": s} for i, s in enumerate(states)])
    claim = c3(frame)
    write_json(OUT / "c3_state_diversity_claim.json", claim)
    write_json(OUT / "manifest.json", {
        "schema_version": 1, "status": "complete", "generated_at": utc_now(),
        "purpose": "Follow-up Addendum 1: linear state diversity of the primary claim",
        "addendum": ADDENDUM.relative_to(ROOT).as_posix(), "addendum_sha256": ADDENDUM_SHA256,
        "addendum_committed_at_run": git("ls-files", ADDENDUM.relative_to(ROOT).as_posix()) != "",
        "code_commit": git("rev-parse", "HEAD"), "code_provenance": code_provenance(),
        "package_versions": package_versions(), "seeds": {"states": STATE_SEED},
        "blas_environment": {name: os.environ.get(name) for name in BLAS_ENV},
        "states": states, "gate_results": gates, "runtime_citable": False,
        "wall_clock_seconds": time.perf_counter() - started,
        "output_sha256": {p.name: sha256_of(p) for p in sorted(OUT.glob("*")) if p.name != "manifest.json"},
    })
    return {"gates": {k: v.get("passed") for k, v in gates.items()}, "C3": claim}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    for name in BLAS_ENV:
        os.environ[name] = "1"
    print(json.dumps(run(args.workers), indent=2, default=str))


if __name__ == "__main__":
    main()
