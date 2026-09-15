"""Stage 1F-a — E5 linear localisation sweep, all six rungs, BROAD grid.

Nearest-signature estimator, 108 sec.2-grid cases x 16 noise conditions
(noiseless + 3 replicates x 5 sigma levels) = 1728 trials per rung, matching
the E2/E3/E4 convention (confirmed cost-free per noise condition in Stage 1E).

Read-only against locked evidence: reads parent/, parent_experiment/ and
localisation_validation/ inputs, same as the production pipeline. Writes
only under results/representation/e5_20260915/1F_linear/.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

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
    LPS_TO_M3S, PARENT_DIR, build_arm, load_demand_states, load_parent_case, read_csv,
)
from representation_study.config import CONFIG  # noqa: E402
from representation_study.probes import exact_probe  # noqa: E402
from research_pipeline import nonlinear_estimation as nle  # noqa: E402
from research_pipeline.packed_comparison import extra_noise_vector, stable_rng  # noqa: E402

OUTPUT_DIR = ROOT / "results" / "representation" / "e5_20260915" / "1F_linear"
EPSILON = 1e-5
FD_METHOD = "forward"
CANDIDATE_RECORDS_PATH = ROOT / "data/network_design/titahi_bay_gloaming_hill/exact_reduced/leak_candidate_records.csv"

RUNGS = [
    {"target": 770, "k": 0},
    {"target": 561, "k": 209},
    {"target": 466, "k": 312},
    {"target": 370, "k": 413},
    {"target": 275, "k": 512},
    {"target": 179, "k": 610},
]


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
    equivalence = lv.CandidateEquivalence.from_records(candidate_ids, parent_node_ids)
    assert tuple(equivalence.location_parent_node_ids) == CONFIG.candidate_ids, "candidate order mismatch"
    return equivalence, candidate_ids, parent_node_ids


NOISE_LEVELS_MM = [s for s in CONFIG.noise_mm if s > 0]
REPLICATES = list(range(CONFIG.replicates))


def noise_conditions():
    return [(0.0, -1)] + [(sigma, r) for sigma in NOISE_LEVELS_MM for r in REPLICATES]


def run_rung(rung, case, states, demand_m3s, equivalence, location_columns, hop, length) -> tuple[pd.DataFrame, dict]:
    k, target = rung["k"], rung["target"]
    t_start = time.perf_counter()
    arm, index_of, n_nodes, n_edges = build_rung_arm(case, demand_m3s, k)
    sensor_positions = [index_of[s] for s in CONFIG.sensor_ids]
    record_positions = [index_of[p] for p in equivalence.parent_node_ids]  # 10, for the raw A matrix
    t_setup = time.perf_counter() - t_start

    t0 = time.perf_counter()
    analyzer = SensitivityAnalyzer(arm.solver, epsilon=EPSILON, method=FD_METHOD, presolve=make_presolve(arm))
    state_positions = {s: states.state_ids.index(s) for s in CONFIG.states}
    A = {}
    for state in CONFIG.states:
        demand = rung_demand_vector(states, state_positions[state], n_nodes, index_of)
        result = analyzer.compute_A(demand, sensor_nodes=sensor_positions, leak_nodes=record_positions)
        A[state] = result["A"]  # (12, 10) record-ordered
    t_matrix = time.perf_counter() - t0

    t0 = time.perf_counter()
    clean = {}
    for state in CONFIG.states:
        demand = rung_demand_vector(states, state_positions[state], n_nodes, index_of)
        probe = exact_probe(arm, demand, sensor_positions, profile="operational", role="truth")
        total_consumption = float(np.sum(demand))
        for location in CONFIG.candidate_ids:
            loc_index = index_of[location]
            for fraction in CONFIG.magnitudes:
                magnitude = fraction * total_consumption
                delta, _ = probe.full_heads(loc_index, magnitude)
                clean[f"s{state}_{location}_f{fraction:.2f}"] = (delta[sensor_positions], magnitude)
    t_truth = time.perf_counter() - t0

    rows = []
    t0 = time.perf_counter()
    conditions = noise_conditions()
    for state in CONFIG.states:
        raw_matrix = A[state]  # (12, 10)
        matrix9 = raw_matrix[:, location_columns]  # (12, 9)
        for i_loc, location in enumerate(CONFIG.candidate_ids):
            true_location_index = i_loc
            for fraction in CONFIG.magnitudes:
                case_id = f"s{state}_{location}_f{fraction:.2f}"
                clean_vec, true_magnitude = clean[case_id]
                scenario = i_loc * len(CONFIG.retained_magnitudes) + CONFIG.retained_magnitudes.index(
                    0.05 if fraction == 0.01 else fraction
                )
                for sigma, replicate in conditions:
                    trial_t0 = time.perf_counter()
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
                    order, _, near_ties = lv.tolerance_rank_order(scores, priorities)
                    order_row = order[0].astype(int)
                    winner = int(order_row[0])
                    q_hat = float(nle.linear_start_magnitudes(matrix9, observation)[winner])
                    runtime = time.perf_counter() - trial_t0
                    snr = None if sigma == 0.0 else float(np.linalg.norm(clean_vec) / ((sigma / 1000.0) * np.sqrt(len(clean_vec))))
                    rows.append({
                        "rung_k": k, "rung_target": target, "case_id": case_id, "state": state,
                        "true_location": location, "true_location_index": true_location_index,
                        "magnitude_fraction": fraction, "sigma_mm": sigma, "replicate": replicate,
                        "predicted_location": CONFIG.candidate_ids[winner], "predicted_location_index": winner,
                        "exact_location_correct": winner == true_location_index,
                        "top3_correct": true_location_index in order_row[:3].tolist(),
                        "true_magnitude_m3s": true_magnitude, "estimated_magnitude_m3s": q_hat,
                        "absolute_magnitude_error_m3s": abs(q_hat - true_magnitude),
                        "relative_magnitude_error": abs(q_hat - true_magnitude) / true_magnitude,
                        "hop_distance": float(hop[true_location_index, winner]),
                        "pipe_path_distance_m": float(length[true_location_index, winner]),
                        "runtime_seconds": runtime, "n_hydraulic_evaluations": 0,
                        "snr": snr,
                    })
    t_trials = time.perf_counter() - t0
    t_total = time.perf_counter() - t_start

    df = pd.DataFrame(rows)
    df.to_csv(OUTPUT_DIR / f"k{k}_trials.csv", index=False)

    macro_top1 = df.groupby("true_location_index")["exact_location_correct"].mean().mean()
    summary = {
        "target": target, "k": k, "n_nodes": n_nodes, "n_edges": n_edges,
        "n_trials": len(df),
        "location_equivalence_top1_macro": float(macro_top1),
        "top3_recall": float(df["top3_correct"].mean()),
        "pipe_path_distance_m_median": float(df["pipe_path_distance_m"].median()),
        "pipe_path_distance_m_p90": float(df["pipe_path_distance_m"].quantile(0.90)),
        "hop_distance_median": float(df["hop_distance"].median()),
        "hop_distance_p90": float(df["hop_distance"].quantile(0.90)),
        "magnitude_relative_error_mean": float(df["relative_magnitude_error"].mean()),
        "magnitude_relative_error_median": float(df["relative_magnitude_error"].median()),
        "runtime_seconds_mean_per_trial": float(df["runtime_seconds"].mean()),
        "n_hydraulic_evaluations_mean": 0.0,
        "snr_mean_noisy_only": float(df.loc[df["sigma_mm"] > 0, "snr"].mean()),
        "timing_seconds": {
            "setup": t_setup, "sensitivity_matrix_build": t_matrix,
            "clean_truth_generation": t_truth, "trial_evaluation": t_trials, "total": t_total,
        },
    }
    return df, summary


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    t_run_start = time.perf_counter()
    case = load_parent_case()
    states = load_demand_states(case)
    demand_m3s = {
        node_id: float(states.consumption_lps[:, position].max() * LPS_TO_M3S)
        for position, node_id in enumerate(states.demand_node_ids)
    }
    equivalence, candidate_ids, parent_node_ids = load_equivalence()
    location_columns = [records[0] for records in equivalence.location_to_records]
    parent_graph = lv.build_parent_graph(read_csv(PARENT_DIR / "parent_pipes.csv"))
    hop, length = lv.location_distance_matrices(parent_graph, equivalence.location_parent_node_ids)

    summaries = []
    for rung in RUNGS:
        print(f"1F-a: rung k={rung['k']} (target {rung['target']}) ...", flush=True)
        _, summary = run_rung(rung, case, states, demand_m3s, equivalence, location_columns, hop, length)
        summaries.append(summary)
        print(f"  -> top1_macro={summary['location_equivalence_top1_macro']:.4f} "
              f"top3={summary['top3_recall']:.4f} total_time={summary['timing_seconds']['total']:.1f}s", flush=True)

    payload = {"rungs": summaries, "wall_clock_seconds": time.perf_counter() - t_run_start}
    (OUTPUT_DIR / "1F_linear_summary.json").write_text(
        json.dumps(payload, indent=2, sort_keys=False) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
