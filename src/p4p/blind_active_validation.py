"""Held-out blind validation for controlled-withdrawal and pressure actions."""

from __future__ import annotations

import argparse
import json

import numpy as np
from joblib import Parallel, delayed

from .active_binary_search import run_sequential_active_search
from .evaluation import network_distance
from .titahi_bay import FOLLOWUP_LEAK_MAGNITUDES_LPS, build_titahi_bay_network
from .van_lagen_active import run_van_lagen_pressure_test

DEFAULT_MAGNITUDES_LPS = FOLLOWUP_LEAK_MAGNITUDES_LPS
DEFAULT_DEMAND_ERRORS = (0.0, 0.10)
METHODS = (
    "farghadan_repeat",
    "farghadan_random",
    "farghadan_active",
    "van_lagen_repeat",
    "van_lagen_active",
)


def _case_seed(seed, node, magnitude_lps, demand_error, replicate):
    sequence = np.random.SeedSequence(
        [
            int(seed),
            int(node),
            int(round(magnitude_lps * 1e6)),
            int(round(demand_error * 1e6)),
            int(replicate),
        ]
    )
    return int(sequence.generate_state(1, dtype=np.uint32)[0])


def _run_case(node, magnitude_lps, demand_error, replicate, seed, withdrawal_grid_lps):
    case_seed = _case_seed(seed, node, magnitude_lps, demand_error, replicate)
    farghadan = run_sequential_active_search(
        true_node=node,
        leak_lps=magnitude_lps,
        withdrawal_grid_lps=withdrawal_grid_lps,
        max_actions=1,
        strategy="binary",
        demand_error_std_fraction=demand_error,
        seed=case_seed,
    )
    pressure = run_van_lagen_pressure_test(
        true_node=node,
        leak_lps=magnitude_lps,
        demand_error_std_fraction=demand_error,
        seed=case_seed,
    )
    farghadan_step = farghadan["steps"][0]
    return {
        "true_node": node,
        "magnitude_lps": magnitude_lps,
        "demand_error_std_fraction": demand_error,
        "replicate": replicate,
        "seed": case_seed,
        "separation_gain_noise_units": {
            "farghadan_active": farghadan_step["design"]["separation_gain_noise_units"],
            "van_lagen_active": pressure["design"]["separation_gain_noise_units"],
        },
        "selected_action": {
            "farghadan_node": farghadan_step["design"]["selected_action_node"],
            "farghadan_withdrawal_lps": farghadan_step["design"]["selected_withdrawal_lps"],
            "van_lagen_source_head_m": pressure["design"]["selected_source_head_m"],
        },
        "methods": {
            "farghadan_repeat": farghadan_step["paired_repeat"],
            "farghadan_random": farghadan_step["random_action"],
            "farghadan_active": farghadan_step["active"],
            "van_lagen_repeat": pressure["repeat_without_pressure_action"],
            "van_lagen_active": pressure["after_pressure_action"],
        },
    }


def _method_metrics(rows, method, network):
    estimates = [row["methods"][method] for row in rows]
    feasible = [estimate["top_node"] is not None for estimate in estimates]
    distances = [
        network_distance(network, estimate["top_node"], row["true_node"])
        for row, estimate, is_feasible in zip(rows, estimates, feasible, strict=True)
        if is_feasible
    ]
    magnitude_errors = [
        abs(estimate["top_magnitude_lps"] - row["magnitude_lps"])
        if "top_magnitude_lps" in estimate
        else abs(estimate["top_normal_leak_lps"] - row["magnitude_lps"])
        for row, estimate, is_feasible in zip(rows, estimates, feasible, strict=True)
        if is_feasible
    ]
    ranks = [estimate["true_node_rank"] for estimate in estimates if estimate["true_node_rank"] is not None]
    within_500 = []
    distance_index = 0
    for is_feasible in feasible:
        if is_feasible:
            within_500.append(distances[distance_index] <= 500.0)
            distance_index += 1
        else:
            within_500.append(False)
    return {
        "exact_pct": float(100.0 * np.mean([estimate["exact"] for estimate in estimates])),
        "top_three_pct": float(100.0 * np.mean([estimate["top_three"] for estimate in estimates])),
        "within_500m_pct": float(100.0 * np.mean(within_500)),
        "action_failure_pct": float(100.0 * (1.0 - np.mean(feasible))),
        "mean_distance_m_conditional_on_feasible": float(np.mean(distances)) if distances else None,
        "median_distance_m_conditional_on_feasible": float(np.median(distances)) if distances else None,
        "mean_true_node_rank_conditional_on_feasible": float(np.mean(ranks)) if ranks else None,
        "mean_absolute_magnitude_error_lps_conditional_on_feasible": (
            float(np.mean(magnitude_errors)) if magnitude_errors else None
        ),
    }


def _paired_metrics(rows, active, repeat):
    active_estimates = [row["methods"][active] for row in rows]
    repeat_estimates = [row["methods"][repeat] for row in rows]
    gains = [row["separation_gain_noise_units"][active] for row in rows]
    comparable = [
        (active_row, repeat_row)
        for active_row, repeat_row in zip(active_estimates, repeat_estimates, strict=True)
        if active_row["true_node_rank"] is not None and repeat_row["true_node_rank"] is not None
    ]
    active_failed = [active_row["true_node_rank"] is None for active_row in active_estimates]
    return {
        "exact_gain_percentage_points": float(
            100.0
            * np.mean(
                [
                    float(active_row["exact"]) - float(repeat_row["exact"])
                    for active_row, repeat_row in zip(active_estimates, repeat_estimates, strict=True)
                ]
            )
        ),
        "active_action_failure_pct": float(100.0 * np.mean(active_failed)),
        "rank_comparable_cases": len(comparable),
        "active_better_rank_pct_of_comparable": float(
            100.0
            * np.mean(
                [
                    active_row["true_node_rank"] < repeat_row["true_node_rank"]
                    for active_row, repeat_row in comparable
                ]
            )
        ) if comparable else None,
        "same_rank_pct_of_comparable": float(
            100.0
            * np.mean(
                [
                    active_row["true_node_rank"] == repeat_row["true_node_rank"]
                    for active_row, repeat_row in comparable
                ]
            )
        ) if comparable else None,
        "active_worse_rank_pct_of_comparable": float(
            100.0
            * np.mean(
                [
                    active_row["true_node_rank"] > repeat_row["true_node_rank"]
                    for active_row, repeat_row in comparable
                ]
            )
        ) if comparable else None,
        "mean_separation_gain_noise_units": float(np.mean(gains)),
        "maximum_separation_gain_noise_units": float(np.max(gains)),
        "actions_reaching_one_sigma_gain_pct": float(100.0 * np.mean(np.asarray(gains) >= 1.0)),
    }


def run_blind_active_validation(
    *,
    magnitudes_lps=DEFAULT_MAGNITUDES_LPS,
    demand_error_std_fractions=DEFAULT_DEMAND_ERRORS,
    replicates_per_node=3,
    nodes=None,
    withdrawal_grid_lps=(0.1, 0.4, 1.6),
    seed=20260909,
    n_jobs=1,
    include_trials=False,
):
    """Cross all requested truths with fresh noise and hidden demand error."""
    candidates = list(range(1, 45))
    truth_nodes = candidates if nodes is None else [int(node) for node in nodes]
    magnitudes = [float(value) for value in magnitudes_lps]
    demand_errors = [float(value) for value in demand_error_std_fractions]
    if not truth_nodes or len(set(truth_nodes)) != len(truth_nodes) or any(node not in candidates for node in truth_nodes):
        raise ValueError("nodes must contain unique valid non-source indices")
    if not magnitudes or any(not np.isfinite(value) or value <= 0.0 for value in magnitudes):
        raise ValueError("magnitudes_lps must contain positive finite values")
    if not demand_errors or any(not np.isfinite(value) or value < 0.0 for value in demand_errors):
        raise ValueError("demand_error_std_fractions must contain finite non-negative values")
    if not isinstance(replicates_per_node, (int, np.integer)) or replicates_per_node < 1:
        raise ValueError("replicates_per_node must be a positive integer")

    cases = [
        (node, magnitude, demand_error, replicate)
        for magnitude in magnitudes
        for demand_error in demand_errors
        for node in truth_nodes
        for replicate in range(int(replicates_per_node))
    ]
    rows = Parallel(n_jobs=n_jobs)(
        delayed(_run_case)(node, magnitude, demand_error, replicate, seed, withdrawal_grid_lps)
        for node, magnitude, demand_error, replicate in cases
    )
    network = build_titahi_bay_network(demand_case="population_scaled")
    regimes = {}
    for magnitude in magnitudes:
        for demand_error in demand_errors:
            key = f"leak_{magnitude:g}_demand_error_{demand_error:g}"
            selected = [
                row
                for row in rows
                if row["magnitude_lps"] == magnitude and row["demand_error_std_fraction"] == demand_error
            ]
            regimes[key] = {
                "leak_lps": magnitude,
                "demand_error_std_fraction": demand_error,
                "trials": len(selected),
                "methods": {method: _method_metrics(selected, method, network) for method in METHODS},
                "farghadan_active_vs_repeat": _paired_metrics(
                    selected,
                    "farghadan_active",
                    "farghadan_repeat",
                ),
                "farghadan_active_vs_random": _paired_metrics(
                    selected,
                    "farghadan_active",
                    "farghadan_random",
                ),
                "van_lagen_active_vs_repeat": _paired_metrics(
                    selected,
                    "van_lagen_active",
                    "van_lagen_repeat",
                ),
            }
    result = {
        "conditions": {
            "truth_nodes": len(truth_nodes),
            "replicates_per_node": int(replicates_per_node),
            "total_paired_cases": len(rows),
            "fixed_noise_std_m": 0.025 / np.sqrt(3.0),
            "magnitudes_known_to_locator": False,
            "continuous_magnitude_or_emitter_fit": True,
            "withdrawal_grid_lps": [float(value) for value in withdrawal_grid_lps],
            "pressure_action_heads_m": [45.0, 47.5, 52.5, 55.0],
            "passive_comparator_included": False,
            "random_withdrawal_control_included": True,
            "truth_used_only_for_simulation_and_scoring": True,
        },
        "regimes": regimes,
        "interpretation_limits": [
            "Demand perturbations are persistent within a trial and hidden from the nominal locator.",
            "All conditions remain synthetic; no absolute service-pressure constraint is validated.",
            "Pressure-control results use synthetic zero elevations and a synthetic 50 m normal source head.",
        ],
    }
    if include_trials:
        result["trials"] = rows
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicates-per-node", type=int, default=3)
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--include-trials", action="store_true")
    args = vars(parser.parse_args())
    try:
        result = run_blind_active_validation(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
