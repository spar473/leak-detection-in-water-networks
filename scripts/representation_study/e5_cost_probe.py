"""Stage 1E — E5 cost probe: linear nearest-signature (BROAD) at one rung,
and nonlinear one-sparse spot-check at the worst (parent-scale) rung.

Read-only against locked evidence: reads the same parent/, parent_experiment/
and localisation_validation/ inputs the production pipeline reads. Writes
only under results/representation/e5_20260915/cost_probe/.

BROAD reading = 108 cases x (1 noiseless + 3 replicates x 5 noise levels)
= 1728 trials per estimator per rung, matching the E2/E3/E4 convention.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from network_design import exact_reduction as xr  # noqa: E402
from network_design import localisation_validation as lv  # noqa: E402
from network_design.build_localisation_validation import SCORE_CONFIG  # noqa: E402
from network_design.build_sensitivity_validation import make_presolve  # noqa: E402
from network_design.parent_hydraulics import (  # noqa: E402
    LPS_TO_M3S,
    build_arm,
    load_demand_states,
    load_parent_case,
    read_csv,
)
from representation_study.config import CONFIG  # noqa: E402
from representation_study.probes import exact_probe  # noqa: E402
from research_pipeline import nonlinear_estimation as nle  # noqa: E402
from research_pipeline.packed_comparison import extra_noise_vector, stable_rng  # noqa: E402

OUTPUT_DIR = ROOT / "results" / "representation" / "e5_20260915" / "cost_probe"
EPSILON = 1e-5
FD_METHOD = "forward"

CANDIDATE_RECORDS_PATH = ROOT / "data/network_design/titahi_bay_gloaming_hill/exact_reduced/leak_candidate_records.csv"


def build_reducer(case, demand_m3s) -> xr.ExactReducer:
    return xr.ExactReducer(
        node_ids=case.node_ids, pipes=case.pipe_records(),
        protected=case.protected, demand_m3s=demand_m3s,
    )


def build_rung_arm(case, demand_m3s, k: int):
    reducer = build_reducer(case, demand_m3s)
    result = reducer.run(stop_after_operations=k)
    node_ids = result.nodes
    index_of = {node_id: i for i, node_id in enumerate(node_ids)}
    edges = np.array([[index_of[e.a], index_of[e.b]] for e in result.edges], dtype=int)
    r_eq = np.array([e.prov.r for e in result.edges], dtype=float)
    arm = build_arm(
        name=f"rung_k{k}", node_ids=node_ids, edges=edges,
        length_m=np.ones(len(edges)), diameter_mm=np.ones(len(edges)), roughness_c=np.ones(len(edges)),
        explicit_r=r_eq,
    )
    return arm, index_of, len(node_ids), len(result.edges)


def rung_demand_vector(states, state_position, num_nodes, index_of):
    vector = np.zeros(num_nodes, dtype=float)
    for position, node_id in enumerate(states.demand_node_ids):
        vector[index_of[node_id]] = states.consumption_lps[state_position, position] * LPS_TO_M3S
    return vector


def load_equivalence():
    rows = read_csv(CANDIDATE_RECORDS_PATH)
    rows.sort(key=lambda r: int(r["leak_candidate_id"][1:]))
    candidate_ids = [r["leak_candidate_id"] for r in rows]
    parent_node_ids = [r["parent_node_id"] for r in rows]
    return lv.CandidateEquivalence.from_records(candidate_ids, parent_node_ids), candidate_ids, parent_node_ids


NOISE_LEVELS_MM = [s for s in CONFIG.noise_mm if s > 0]  # 0.05, 0.1, 0.2, 0.5, 1.0
REPLICATES = list(range(CONFIG.replicates))  # 0, 1, 2


def noise_conditions():
    """(sigma_mm, replicate) pairs for the BROAD reading: noiseless + 3 reps x 5 sigmas."""
    return [(0.0, -1)] + [(sigma, r) for sigma in NOISE_LEVELS_MM for r in REPLICATES]


def linear_cost_probe(k: int) -> dict:
    t_start = time.perf_counter()
    case = load_parent_case()
    states = load_demand_states(case)
    demand_m3s = {
        node_id: float(states.consumption_lps[:, position].max() * LPS_TO_M3S)
        for position, node_id in enumerate(states.demand_node_ids)
    }
    equivalence, candidate_ids, parent_node_ids = load_equivalence()
    arm, index_of, n_nodes, n_edges = build_rung_arm(case, demand_m3s, k)
    sensor_positions = [index_of[s] for s in CONFIG.sensor_ids]
    candidate_positions = [index_of[p] for p in parent_node_ids]  # 10 records
    location_columns = [records[0] for records in equivalence.location_to_records]  # 9 unique
    t_setup = time.perf_counter()

    # -- sensitivity-matrix build: one tensor for the 3 sec.2-grid states -----
    t0 = time.perf_counter()
    analyzer = SensitivityAnalyzer(arm.solver, epsilon=EPSILON, method=FD_METHOD, presolve=make_presolve(arm))
    state_positions = {s: states.state_ids.index(s) for s in CONFIG.states}
    A = {}  # state -> (12, 10) matrix
    a_build_solver_calls = 0
    for state in CONFIG.states:
        demand = rung_demand_vector(states, state_positions[state], n_nodes, index_of)
        result = analyzer.compute_A(demand, sensor_nodes=sensor_positions, leak_nodes=candidate_positions)
        A[state] = result["A"]
        a_build_solver_calls += 1 + len(candidate_positions)  # 1 baseline + 1 per column (forward FD)
    t_sensitivity_build = time.perf_counter() - t0

    # -- clean truth: one baseline+leak probe per state, all 36 (location x magnitude) draws -----
    t0 = time.perf_counter()
    clean = {}  # case_id -> sensor delta-H (12,)
    truth_solver_calls_before = 0
    truth_solver_calls_after = 0
    for state in CONFIG.states:
        demand = rung_demand_vector(states, state_positions[state], n_nodes, index_of)
        probe = exact_probe(arm, demand, sensor_positions, profile="operational", role="truth")
        truth_solver_calls_before += probe.solver.n_solver_calls_total  # counts the baseline solve already done in __init__
        total_consumption = float(np.sum(demand))
        for location in CONFIG.candidate_ids:
            loc_index = index_of[location]
            for fraction in CONFIG.magnitudes:
                magnitude = fraction * total_consumption
                delta, _ = probe.full_heads(loc_index, magnitude)
                clean[f"s{state}_{location}_f{fraction:.2f}"] = delta[sensor_positions]
        truth_solver_calls_after += probe.solver.n_solver_calls_total
    t_clean_truth = time.perf_counter() - t0
    truth_solver_calls = truth_solver_calls_after  # includes the per-state baseline + 36 leak solves

    # -- trial evaluation: BROAD reading, 108 cases x 16 noise conditions -----
    t0 = time.perf_counter()
    conditions = noise_conditions()
    n_trials = 0
    n_hydraulic_evaluations_total = 0
    for i_state, state in enumerate(CONFIG.states):
        raw_matrix = A[state]  # (12, 10)
        matrix = raw_matrix[:, location_columns]  # (12, 9)
        for i_loc, location in enumerate(CONFIG.candidate_ids):
            for fraction in CONFIG.magnitudes:
                case_id = f"s{state}_{location}_f{fraction:.2f}"
                clean_vec = clean[case_id]
                scenario = i_loc * len(CONFIG.retained_magnitudes) + CONFIG.retained_magnitudes.index(
                    0.05 if fraction == 0.01 else fraction
                )
                for sigma, replicate in conditions:
                    if sigma == 0.0:
                        noise_vector = np.zeros(len(CONFIG.sensor_ids))
                    else:
                        noise_vector = extra_noise_vector(state, scenario, replicate, sigma, len(CONFIG.sensor_ids))
                    observation = clean_vec + noise_vector
                    scores, _ = lv.score_estimator("nearest_signature", raw_matrix, observation[None, :], SCORE_CONFIG, None)
                    scores = equivalence.aggregate_scores(scores, "nearest_signature")
                    key = np.asarray(
                        [np.uint64(stable_rng(state, "linear_tie", scenario, sigma, replicate).integers(0, 2**63))],
                        dtype=np.uint64,
                    )
                    priorities = lv.tie_priorities(key, len(CONFIG.candidate_ids), CONFIG.linear_tie_seed)
                    order, _, _ = lv.tolerance_rank_order(scores, priorities)
                    winner = int(order[0][0])
                    q_hat = float(nle.linear_start_magnitudes(matrix, observation)[winner])
                    n_trials += 1
                    n_hydraulic_evaluations_total += 0  # linear method performs zero solves per trial, by convention
    t_trial_eval = time.perf_counter() - t0

    t_total = time.perf_counter() - t_start
    return {
        "rung_k": k, "n_nodes": n_nodes, "n_edges": n_edges,
        "n_trials": n_trials,
        "timing_seconds": {
            "setup": t_setup - t_start,
            "sensitivity_matrix_build": t_sensitivity_build,
            "clean_truth_generation": t_clean_truth,
            "trial_evaluation": t_trial_eval,
            "total": t_total,
        },
        "solver_calls": {
            "sensitivity_matrix_build": a_build_solver_calls,
            "clean_truth_generation": truth_solver_calls,
            "trial_evaluation_n_hydraulic_evaluations": n_hydraulic_evaluations_total,
        },
        "note": (
            "n_hydraulic_evaluations is defined as 0 for the linear estimator by the existing "
            "project convention (estimators.py sets evaluations=0 for method==linear_nearest_signature); "
            "the real one-time hydraulic cost for this rung is "
            f"{a_build_solver_calls} (sensitivity-matrix build) + {truth_solver_calls} (clean-truth "
            "generation) solver calls, independent of how many noise trials are scored against them."
        ),
    }


def nonlinear_spot_check(k: int) -> dict:
    t_start = time.perf_counter()
    case = load_parent_case()
    states = load_demand_states(case)
    demand_m3s = {
        node_id: float(states.consumption_lps[:, position].max() * LPS_TO_M3S)
        for position, node_id in enumerate(states.demand_node_ids)
    }
    equivalence, candidate_ids, parent_node_ids = load_equivalence()
    arm, index_of, n_nodes, n_edges = build_rung_arm(case, demand_m3s, k)
    sensor_positions = [index_of[s] for s in CONFIG.sensor_ids]
    # Search space is the 9 unique locations (production's arm_layout/candidates),
    # not the 10 raw candidate records: PN0466 (C6/C9) is one physical node and
    # must not be searched twice.
    candidate_positions = [index_of[loc] for loc in CONFIG.candidate_ids]
    t_setup = time.perf_counter() - t_start

    state = 114
    state_position = states.state_ids.index(state)
    demand = rung_demand_vector(states, state_position, n_nodes, index_of)
    total_consumption = float(np.sum(demand))
    fraction = 0.10
    magnitude = fraction * total_consumption

    analyzer = SensitivityAnalyzer(arm.solver, epsilon=EPSILON, method=FD_METHOD, presolve=make_presolve(arm))
    t0 = time.perf_counter()
    a_result = analyzer.compute_A(demand, sensor_nodes=sensor_positions, leak_nodes=candidate_positions)
    t_matrix = time.perf_counter() - t0
    A_S = a_result["A"]

    probe = exact_probe(arm, demand, sensor_positions, profile="operational", role="truth")
    calls_before_truth = probe.solver.n_solver_calls_total

    trials = []
    solver_tolerance_used = f"operational (tolerance={arm.solver.tolerance:.0e}, root_tolerance={arm.solver.root_tolerance:.0e})"
    t0 = time.perf_counter()
    for location in CONFIG.candidate_ids:
        loc_index = index_of[location]
        delta, _ = probe.full_heads(loc_index, magnitude)
        observation = delta[sensor_positions]

        search_probe = exact_probe(arm, demand, sensor_positions, profile="operational", role="search")
        calls_before = search_probe.solver.n_solver_calls_total
        t_trial0 = time.perf_counter()
        estimate = nle.exhaustive_nonlinear_estimate(
            search_probe, candidate_positions, observation, A_S=A_S,
            max_magnitude=CONFIG.max_magnitude_fraction * total_consumption,
            continuity_scale=total_consumption, tie_tolerance=CONFIG.nonlinear_tie_tolerance,
        )
        t_trial = time.perf_counter() - t_trial0
        calls_after = search_probe.solver.n_solver_calls_total
        trials.append({
            "location": location,
            "wall_clock_seconds": t_trial,
            "n_hydraulic_evaluations": estimate.total_function_evaluations(),
            "n_solver_calls": calls_after - calls_before,
        })
    t_trials_total = time.perf_counter() - t0
    t_total = time.perf_counter() - t_start

    return {
        "rung_k": k, "n_nodes": n_nodes, "n_edges": n_edges,
        "state": state, "fraction": fraction, "n_trials": len(trials),
        "solver_tolerance_used": solver_tolerance_used,
        "timing_seconds": {
            "setup": t_setup,
            "sensitivity_matrix_build": t_matrix,
            "trials_total": t_trials_total,
            "total": t_total,
        },
        "per_trial": trials,
        "n_hydraulic_evaluations_total": sum(t["n_hydraulic_evaluations"] for t in trials),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["linear", "nonlinear"])
    parser.add_argument("--k", type=int, required=True)
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if args.mode == "linear":
        payload = linear_cost_probe(args.k)
        out_path = OUTPUT_DIR / f"linear_broad_k{args.k}.json"
    else:
        payload = nonlinear_spot_check(args.k)
        out_path = OUTPUT_DIR / f"nonlinear_spotcheck_k{args.k}.json"
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(payload, indent=2))
