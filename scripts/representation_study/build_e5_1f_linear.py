"""Stage 1F-a — E5 linear localisation sweep, all six rungs, BROAD grid.

Nearest-signature estimator, 108 sec.2-grid cases x 16 noise conditions
(noiseless + 3 replicates x 5 sigma levels) = 1728 trials per rung, matching
the E2/E3/E4 convention (confirmed cost-free per noise condition in Stage 1E).

This re-run shares ``NoiseBank.vector`` and the production E3 linear scoring
and tie-key path. It reads retained evidence without mutation and writes only
under ``results/representation/e5_rerun_noisebank_20260916/``.
"""
from __future__ import annotations

import json
import math
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import scipy

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from network_design import exact_reduction as xr  # noqa: E402
from network_design import localisation_validation as lv  # noqa: E402
from network_design.build_sensitivity_validation import make_presolve  # noqa: E402
from network_design.parent_hydraulics import (  # noqa: E402
    LPS_TO_M3S,
    PARENT_DIR,
    build_arm,
    load_demand_states,
    load_parent_case,
    read_csv,
)
from research_pipeline.packed_comparison import stable_rng  # noqa: E402

from representation_study.arms import Case  # noqa: E402
from representation_study.config import CONFIG  # noqa: E402
from representation_study.estimators import linear_nearest_signature_details  # noqa: E402
from representation_study.gates import require  # noqa: E402
from representation_study.noise import NoiseBank, sha256_of  # noqa: E402
from representation_study.probes import exact_probe  # noqa: E402

RUN_ROOT = ROOT / "results" / "representation" / "e5_rerun_noisebank_20260916"
OUTPUT_DIR = RUN_ROOT / "1F_linear"
EPSILON = 1e-5
FD_METHOD = "forward"
CANDIDATE_RECORDS_PATH = ROOT / "data/network_design/titahi_bay_gloaming_hill/exact_reduced/leak_candidate_records.csv"
NOISE_PATH = ROOT / "data/network_design/titahi_bay_gloaming_hill/localisation_validation/noise_realizations.npy"
E3_METRICS_PATH = ROOT / "results/representation/execution_20260912/metrics/metrics_by_noise.csv"
E3_CASE_RESULTS_PATH = ROOT / "results/representation/execution_20260912/comparison/E3/case_results.csv"
ORIGINAL_E5_K610_PATH = ROOT / "results/representation/e5_20260915/1F_linear/k610_trials.csv"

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


def study_cases(state_ids: list[int]) -> list[Case]:
    return [
        Case(
            state=state,
            state_position=state_ids.index(state),
            location=location,
            location_index=location_index,
            fraction=fraction,
            source_scenario=(
                location_index * len(CONFIG.retained_magnitudes)
                + CONFIG.retained_magnitudes.index(
                    0.05 if fraction == 0.01 else fraction
                )
            ),
        )
        for state in CONFIG.states
        for location_index, location in enumerate(CONFIG.candidate_ids)
        for fraction in CONFIG.magnitudes
    ]


def validate_noise_mapping(noise: NoiseBank, selected: list[Case]) -> dict:
    expected_shape = (336, 30, 27, len(CONFIG.sensor_ids))
    require(
        tuple(noise.retained.shape) == expected_shape,
        "e5_noise_bank_shape",
        expected=expected_shape,
        actual=tuple(noise.retained.shape),
    )
    require(
        all(case.state in noise.state_ids for case in selected),
        "e5_noise_bank_states",
    )
    require(
        max(case.source_scenario for case in selected) < noise.retained.shape[2],
        "e5_noise_bank_trial_order",
    )
    require(
        CONFIG.replicates <= noise.retained.shape[1]
        and CONFIG.retained_noise_mm in CONFIG.noise_mm,
        "e5_noise_bank_replicates_and_sigma",
    )
    retained_mappings = {
        (noise.state_ids.index(case.state), replicate, case.source_scenario)
        for case in selected
        if case.fraction in CONFIG.retained_magnitudes
        for replicate in REPLICATES
    }
    require(
        len(retained_mappings)
        == len(CONFIG.states)
        * len(CONFIG.candidate_ids)
        * len(CONFIG.retained_magnitudes)
        * CONFIG.replicates,
        "e5_noise_bank_one_to_one_mapping",
    )
    return {
        "path": NOISE_PATH.relative_to(ROOT).as_posix(),
        "sha256": sha256_of(NOISE_PATH),
        "shape": list(noise.retained.shape),
        "dtype": str(noise.retained.dtype),
        "selected_state_positions": {
            str(state): noise.state_ids.index(state) for state in CONFIG.states
        },
        "replicates_used": REPLICATES,
        "retained_sigma_mm": CONFIG.retained_noise_mm,
        "unique_retained_trial_mappings": len(retained_mappings),
        "exploratory_0p01_rule": (
            "reuses the matching 0.05-fraction scenario index, as predeclared"
        ),
    }


def original_e5_tie_key(case: Case, sigma: float, replicate: int) -> np.ndarray:
    return np.asarray(
        [
            np.uint64(
                stable_rng(
                    case.state,
                    "linear_tie",
                    case.source_scenario,
                    sigma,
                    replicate,
                ).integers(0, 2**63)
            )
        ],
        dtype=np.uint64,
    )


def run_rung(
    rung,
    case,
    states,
    demand_m3s,
    equivalence,
    location_columns,
    hop,
    length,
    selected_cases: list[Case],
    noise: NoiseBank,
) -> tuple[pd.DataFrame, dict]:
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
    for study_case in selected_cases:
        state = study_case.state
        raw_matrix = A[state]  # (12, 10)
        matrix9 = raw_matrix[:, location_columns]  # (12, 9)
        true_location_index = study_case.location_index
        case_id = study_case.case_id
        clean_vec, true_magnitude = clean[case_id]
        for sigma, replicate in conditions:
            trial_t0 = time.perf_counter()
            noise_vector = noise.vector(study_case, sigma, replicate)
            observation = clean_vec + noise_vector
            details = linear_nearest_signature_details(
                case=study_case,
                sigma=sigma,
                replicate=replicate,
                observation=observation,
                matrix=matrix9,
                raw_matrix=raw_matrix,
                equivalence=equivalence,
                candidate_ids=CONFIG.candidate_ids,
            )
            winner = details["winner"]
            order_row = details["order"]
            q_hat = details["q_hat"]
            runtime = time.perf_counter() - trial_t0
            snr = (
                None
                if sigma == 0.0
                else float(
                    np.linalg.norm(clean_vec)
                    / ((sigma / 1000.0) * np.sqrt(len(clean_vec)))
                )
            )
            rows.append({
                "rung_k": k, "rung_target": target, "case_id": case_id,
                "state": state, "true_location": study_case.location,
                "true_location_index": true_location_index,
                "magnitude_fraction": study_case.fraction, "sigma_mm": sigma,
                "replicate": replicate,
                "predicted_location": CONFIG.candidate_ids[winner],
                "predicted_location_index": winner,
                "exact_location_correct": winner == true_location_index,
                "top3_correct": true_location_index in order_row[:3].tolist(),
                "true_magnitude_m3s": true_magnitude,
                "estimated_magnitude_m3s": q_hat,
                "absolute_magnitude_error_m3s": abs(q_hat - true_magnitude),
                "relative_magnitude_error": abs(q_hat - true_magnitude) / true_magnitude,
                "hop_distance": float(hop[true_location_index, winner]),
                "pipe_path_distance_m": float(length[true_location_index, winner]),
                "runtime_seconds": runtime, "n_hydraulic_evaluations": 0,
                "snr": snr,
                "near_ties": details["near_ties"],
                "candidate_scores_json": json.dumps(
                    details["score_vector"].tolist(), separators=(",", ":")
                ),
                "near_tie_candidate_ids_json": json.dumps(
                    details["near_tie_candidate_ids"], separators=(",", ":")
                ),
                "tie_priority_key": details["tie_priority_key"],
                "tie_priorities_json": json.dumps(
                    details["tie_priorities"].tolist(), separators=(",", ":")
                ),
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


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def comparable_subset(frame: pd.DataFrame) -> pd.DataFrame:
    return frame[
        (frame["sigma_mm"] == CONFIG.retained_noise_mm)
        & frame["magnitude_fraction"].isin(CONFIG.retained_magnitudes)
    ].copy()


def build_reference_comparison(frame: pd.DataFrame) -> dict:
    reference_rows = pd.read_csv(E3_METRICS_PATH)
    match = reference_rows[
        (reference_rows["experiment"] == "E3")
        & (reference_rows["estimator"] == "linear_nearest_signature")
        & (reference_rows["sigma_mm"] == CONFIG.retained_noise_mm)
        & (reference_rows["magnitude_label"] == "retained")
    ]
    require(len(match) == 1, "e5_e3_reference_row", rows=len(match))
    reference = match.iloc[0]
    rerun = comparable_subset(frame)
    require(len(rerun) == int(reference["n"]), "e5_e3_comparable_denominator")
    reference_metrics = {
        "n": int(reference["n"]),
        "exact_hits": int(reference["exact_hits"]),
        "top3_hits": int(reference["top3_hits"]),
        "mean_distance_m": float(reference["mean_distance_m"]),
    }
    rerun_metrics = {
        "n": len(rerun),
        "exact_hits": int(rerun["exact_location_correct"].sum()),
        "top3_hits": int(rerun["top3_correct"].sum()),
        "mean_distance_m": float(rerun["pipe_path_distance_m"].mean()),
    }
    e3_trials = pd.read_csv(E3_CASE_RESULTS_PATH)
    e3_trials = e3_trials[
        (e3_trials["estimator"] == "linear_nearest_signature")
        & (e3_trials["sigma_mm"] == CONFIG.retained_noise_mm)
        & (e3_trials["magnitude_label"] == "retained")
    ]
    paired = rerun.merge(
        e3_trials,
        on=["case_id", "sigma_mm", "replicate"],
        suffixes=("_rerun", "_e3"),
        validate="one_to_one",
    )
    trial_identity = {
        "n_paired": len(paired),
        "predicted_locations_identical": int(
            (paired["predicted_location"] == paired["predicted_parent_node_id"]).sum()
        ),
        "exact_flags_identical": int(
            (
                paired["exact_location_correct_rerun"]
                == paired["exact_location_correct_e3"]
            ).sum()
        ),
        "top3_flags_identical": int(
            (paired["top3_correct_rerun"] == paired["top3_correct_e3"]).sum()
        ),
        "distance_values_identical": int(
            (paired["pipe_path_distance_m"] == paired["graph_distance_m"]).sum()
        ),
        "max_abs_estimated_magnitude_difference_m3s": float(
            np.max(
                np.abs(
                    paired["estimated_magnitude_m3s_rerun"]
                    - paired["estimated_magnitude_m3s_e3"]
                )
            )
        ),
    }
    all_trial_metrics_identical = all(
        trial_identity[name] == len(paired)
        for name in (
            "predicted_locations_identical",
            "exact_flags_identical",
            "top3_flags_identical",
            "distance_values_identical",
        )
    )
    mean_delta = rerun_metrics["mean_distance_m"] - reference_metrics["mean_distance_m"]
    checks = {
        "n": rerun_metrics["n"] == reference_metrics["n"],
        "exact_hits": rerun_metrics["exact_hits"] == reference_metrics["exact_hits"],
        "top3_hits": rerun_metrics["top3_hits"] == reference_metrics["top3_hits"],
        "mean_distance_m": trial_identity["distance_values_identical"] == len(paired),
    }
    return {
        "classification": "REPRODUCES" if all(checks.values()) else "DOES NOT REPRODUCE",
        "reference_source": E3_METRICS_PATH.relative_to(ROOT).as_posix(),
        "reference_source_sha256": sha256_of(E3_METRICS_PATH),
        "trial_reference_source": E3_CASE_RESULTS_PATH.relative_to(ROOT).as_posix(),
        "trial_reference_source_sha256": sha256_of(E3_CASE_RESULTS_PATH),
        "reference_filter": {
            "experiment": "E3",
            "estimator": "linear_nearest_signature",
            "sigma_mm": CONFIG.retained_noise_mm,
            "magnitude_label": "retained",
        },
        "reference_metrics": reference_metrics,
        "rerun_k610_metrics": rerun_metrics,
        "exact_match_checks": checks,
        "trial_level_identity": trial_identity,
        "all_trial_metrics_identical": all_trial_metrics_identical,
        "serialized_mean_distance_delta_m": mean_delta,
        "serialized_mean_distance_within_one_ulp": abs(mean_delta)
        <= math.ulp(reference_metrics["mean_distance_m"]),
        "floating_reduction_note": (
            "The stored means differ by one binary64 ULP because the identical "
            "243 distance values were reduced in a different row order."
        ),
    }


def build_invariance(frames: dict[int, pd.DataFrame], summaries: list[dict]) -> dict:
    key = ["case_id", "sigma_mm", "replicate"]
    baseline = frames[0].sort_values(key).reset_index(drop=True)
    trial_checks = []
    for rung in RUNGS:
        current = frames[rung["k"]].sort_values(key).reset_index(drop=True)
        require(current[key].equals(baseline[key]), "e5_invariance_trial_keys", k=rung["k"])
        trial_checks.append({
            "k": rung["k"],
            "n_trials": len(current),
            "identical_predicted_locations": int(
                (current["predicted_location"] == baseline["predicted_location"]).sum()
            ),
            "identical_exact_flags": int(
                (current["exact_location_correct"] == baseline["exact_location_correct"]).sum()
            ),
            "max_abs_estimated_magnitude_difference_m3s": float(
                np.max(
                    np.abs(
                        current["estimated_magnitude_m3s"].to_numpy()
                        - baseline["estimated_magnitude_m3s"].to_numpy()
                    )
                )
            ),
        })
    metric_names = [
        "location_equivalence_top1_macro",
        "top3_recall",
        "pipe_path_distance_m_median",
        "pipe_path_distance_m_p90",
        "hop_distance_median",
        "hop_distance_p90",
        "magnitude_relative_error_mean",
        "magnitude_relative_error_median",
        "snr_mean_noisy_only",
    ]
    metric_checks = {
        name: bool(
            np.allclose(
                [float(row[name]) for row in summaries],
                float(summaries[0][name]),
                rtol=1e-12,
                atol=1e-15,
            )
        )
        for name in metric_names
    }
    passed = all(
        row["identical_predicted_locations"] == row["n_trials"]
        and row["identical_exact_flags"] == row["n_trials"]
        for row in trial_checks
    ) and all(metric_checks.values())
    return {
        "standard": "aggregate metrics equal to 12 significant figures plus trial-level prediction identity",
        "trial_checks_against_k0": trial_checks,
        "metric_checks": metric_checks,
        "all_rungs_invariant": passed,
    }


def build_gap_attribution(
    frame: pd.DataFrame, selected_cases: list[Case], comparison: dict
) -> dict:
    subset = comparable_subset(frame)
    cases_by_id = {case.case_id: case for case in selected_cases}
    original_key_hits = 0
    changed_predictions = 0
    for row in subset.itertuples(index=False):
        case = cases_by_id[row.case_id]
        scores = np.asarray(json.loads(row.candidate_scores_json), dtype=float)[None, :]
        key = original_e5_tie_key(case, float(row.sigma_mm), int(row.replicate))
        priorities = lv.tie_priorities(key, len(CONFIG.candidate_ids), CONFIG.linear_tie_seed)
        order, _, _ = lv.tolerance_rank_order(scores, priorities)
        original_winner = int(order[0, 0])
        original_key_hits += int(original_winner == int(row.true_location_index))
        changed_predictions += int(original_winner != int(row.predicted_location_index))

    old = pd.read_csv(ORIGINAL_E5_K610_PATH)
    old = comparable_subset(old)
    old_hits = int(old["exact_location_correct"].sum())
    e3_key_hits = int(subset["exact_location_correct"].sum())
    reference_hits = comparison["reference_metrics"]["exact_hits"]
    return {
        "method": (
            "sequential counterfactual: original E5 result -> retained noise bank "
            "with original E5 key -> retained noise bank with E3 key"
        ),
        "original_e5_source": ORIGINAL_E5_K610_PATH.relative_to(ROOT).as_posix(),
        "original_e5_source_sha256": sha256_of(ORIGINAL_E5_K610_PATH),
        "original_e5_exact_hits": old_hits,
        "retained_bank_original_e5_key_exact_hits": original_key_hits,
        "retained_bank_e3_key_exact_hits": e3_key_hits,
        "e3_reference_exact_hits": reference_hits,
        "trials_changed_by_tie_key_on_retained_bank": changed_predictions,
        "noise_bank_component_hits": original_key_hits - old_hits,
        "tie_keying_component_hits": e3_key_hits - original_key_hits,
        "total_recovered_hits": e3_key_hits - old_hits,
        "additivity_check": (
            (original_key_hits - old_hits) + (e3_key_hits - original_key_hits)
            == e3_key_hits - old_hits
        ),
        "path_dependence_note": (
            "Components use the stated sequential path; the unavailable original-noise "
            "score vectors prevent evaluating the reverse ordering without solving again."
        ),
    }


def main() -> None:
    started_at = datetime.now().astimezone().isoformat()
    noise = NoiseBank()
    selected_cases = study_cases(noise.state_ids)
    noise_mapping = validate_noise_mapping(noise, selected_cases)
    require(not RUN_ROOT.exists(), "e5_fresh_output_directory", path=str(RUN_ROOT))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=False)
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
    frames = {}
    for rung in RUNGS:
        print(f"1F-a: rung k={rung['k']} (target {rung['target']}) ...", flush=True)
        frame, summary = run_rung(
            rung, case, states, demand_m3s, equivalence, location_columns,
            hop, length, selected_cases, noise,
        )
        frames[rung["k"]] = frame
        summaries.append(summary)
        print(f"  -> top1_macro={summary['location_equivalence_top1_macro']:.4f} "
              f"top3={summary['top3_recall']:.4f} total_time={summary['timing_seconds']['total']:.1f}s", flush=True)

    payload = {
        "rungs": summaries,
        "wall_clock_seconds": time.perf_counter() - t_run_start,
    }
    write_json(OUTPUT_DIR / "1F_linear_summary.json", payload)
    comparison = build_reference_comparison(frames[610])
    invariance = build_invariance(frames, summaries)
    attribution = build_gap_attribution(frames[610], selected_cases, comparison)
    write_json(RUN_ROOT / "e3_reference_comparison.json", comparison)
    write_json(RUN_ROOT / "linear_invariance_check.json", invariance)
    write_json(RUN_ROOT / "gap_attribution.json", attribution)
    source_files = [
        Path(__file__),
        ROOT / "scripts/representation_study/estimators.py",
        ROOT / "scripts/representation_study/noise.py",
    ]
    metadata = {
        "source_head": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
        ).strip(),
        "branch": subprocess.check_output(
            ["git", "branch", "--show-current"], cwd=ROOT, text=True
        ).strip(),
        "start_wall_clock_timestamp": started_at,
        "linear_rerun_end_wall_clock_timestamp": datetime.now().astimezone().isoformat(),
        "environment": {
            "python": sys.version,
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "platform": platform.platform(),
        },
        "predeclaration_sha256": CONFIG.predeclaration_sha256,
        "noise_bank": noise_mapping,
        "execution": {
            "sequential_rungs": True,
            "rung_order": [r["k"] for r in RUNGS],
            "trial_loop": (
                "NoiseBank.vector plus estimators.linear_nearest_signature_details, "
                "the shared E3 scoring and tie-key path"
            ),
            "candidate_score_order": list(CONFIG.candidate_ids),
        },
        "source_sha256": {
            path.relative_to(ROOT).as_posix(): sha256_of(path) for path in source_files
        },
        "outcome": comparison["classification"],
        "all_rungs_invariant": invariance["all_rungs_invariant"],
    }
    write_json(RUN_ROOT / "run_metadata.json", metadata)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
