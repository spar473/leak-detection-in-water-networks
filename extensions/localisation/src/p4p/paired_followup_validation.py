"""Paired blind comparison of passive sensing and active withdrawals."""

from __future__ import annotations

import argparse
import json

import numpy as np
from joblib import Parallel, delayed

from .active_binary_search import run_sequential_active_search
from .blind_active_validation import DEFAULT_DEMAND_ERRORS, DEFAULT_MAGNITUDES_LPS
from .blind_passive import run_blind_passive_case
from .evaluation import network_distance
from .low_flow_passive import DEFAULT_NOISE_STD_M
from .titahi_bay import (
    POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS,
    POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
    SENSOR_NODES,
    build_titahi_bay_network,
)

METHODS = (
    "initial_12",
    "repeat_only_12",
    "random_sensor_1",
    "selected_sensor_pair_1",
    "selected_sensor_top_1",
    "random_withdrawal_12",
    "selected_withdrawal_12",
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


def _normalise(summary, true_magnitude_lps):
    top_node = summary["top_node"]
    top_magnitude = summary["top_magnitude_lps"]
    return {
        "top_node": top_node,
        "top_magnitude_lps": top_magnitude,
        "true_node_rank": summary["true_node_rank"],
        "exact": bool(summary["exact"]),
        "top_three": bool(summary["top_three"]),
        "absolute_magnitude_error_lps": (
            None if top_magnitude is None else float(abs(top_magnitude - true_magnitude_lps))
        ),
        "action_failure": top_node is None,
    }


def _run_case(node, magnitude_lps, demand_error, replicate, seed, withdrawal_grid_lps):
    case_seed = _case_seed(seed, node, magnitude_lps, demand_error, replicate)
    passive = run_blind_passive_case(
        true_node=node,
        leak_lps=magnitude_lps,
        demand_error_std_fraction=demand_error,
        max_additional_sensors=1,
        seed=case_seed,
    )
    active = run_sequential_active_search(
        true_node=node,
        leak_lps=magnitude_lps,
        demand_error_std_fraction=demand_error,
        withdrawal_grid_lps=withdrawal_grid_lps,
        max_actions=1,
        strategy="binary",
        seed=case_seed,
    )
    active_step = active["steps"][0]
    if (
        passive["initial"]["top_node"] != active["initial"]["top_node"]
        or passive["initial"]["true_node_rank"] != active["initial"]["true_node_rank"]
    ):
        raise RuntimeError("Paired passive and active runs did not share the same initial localisation")

    methods = {
        "initial_12": _normalise(passive["initial"], magnitude_lps),
        "repeat_only_12": _normalise(active_step["paired_repeat"], magnitude_lps),
        "random_sensor_1": _normalise(passive["one_random_sensor"]["localisation"], magnitude_lps),
        "selected_sensor_pair_1": _normalise(
            passive["strategies"]["pair_separation"]["steps"][0]["localisation"],
            magnitude_lps,
        ),
        "selected_sensor_top_1": _normalise(
            passive["strategies"]["top_candidate"]["steps"][0]["localisation"],
            magnitude_lps,
        ),
        "random_withdrawal_12": _normalise(active_step["random_action"], magnitude_lps),
        "selected_withdrawal_12": _normalise(active_step["active"], magnitude_lps),
    }
    return {
        "true_node": int(node),
        "magnitude_lps": float(magnitude_lps),
        "demand_error_std_fraction": float(demand_error),
        "replicate": int(replicate),
        "seed": case_seed,
        "initial_detection_gate": passive["initial_detection_gate"],
        "methods": methods,
        "designs": {
            "random_sensor_node": passive["one_random_sensor"]["selected_sensor_node"],
            "selected_pair_sensor_node": passive["strategies"]["pair_separation"]["steps"][0]["design"][
                "selected_sensor_node"
            ],
            "selected_top_sensor_node": passive["strategies"]["top_candidate"]["steps"][0]["design"][
                "selected_sensor_node"
            ],
            "random_withdrawal": active_step["random_design"],
            "selected_withdrawal": active_step["design"],
        },
    }


def _method_metrics(rows, method, network):
    estimates = [row["methods"][method] for row in rows]
    feasible_rows = [
        (row, estimate)
        for row, estimate in zip(rows, estimates, strict=True)
        if not estimate["action_failure"]
    ]
    distances = [
        network_distance(network, estimate["top_node"], row["true_node"])
        for row, estimate in feasible_rows
    ]
    magnitude_errors = [estimate["absolute_magnitude_error_lps"] for _, estimate in feasible_rows]
    ranks = [estimate["true_node_rank"] for _, estimate in feasible_rows]
    return {
        "exact_pct": float(100.0 * np.mean([estimate["exact"] for estimate in estimates])),
        "top_three_pct": float(100.0 * np.mean([estimate["top_three"] for estimate in estimates])),
        "within_500m_pct": float(
            100.0
            * np.mean(
                [
                    False
                    if estimate["action_failure"]
                    else network_distance(network, estimate["top_node"], row["true_node"]) <= 500.0
                    for row, estimate in zip(rows, estimates, strict=True)
                ]
            )
        ),
        "action_failure_pct": float(100.0 * np.mean([estimate["action_failure"] for estimate in estimates])),
        "mean_distance_m_conditional_on_feasible": float(np.mean(distances)) if distances else None,
        "median_distance_m_conditional_on_feasible": float(np.median(distances)) if distances else None,
        "mean_true_node_rank_conditional_on_feasible": float(np.mean(ranks)) if ranks else None,
        "mean_absolute_magnitude_error_lps_conditional_on_feasible": (
            float(np.mean(magnitude_errors)) if magnitude_errors else None
        ),
    }


def _cluster_interval(rows, differences, seed):
    nodes = np.asarray([row["true_node"] for row in rows])
    node_means = np.asarray(
        [np.mean(differences[nodes == node]) for node in np.unique(nodes)],
        dtype=float,
    )
    rng = np.random.default_rng(seed)
    samples = rng.choice(node_means, size=(2000, len(node_means)), replace=True).mean(axis=1)
    return (100.0 * np.quantile(samples, [0.025, 0.975])).tolist()


def _paired_comparison(rows, treatment, control, seed):
    treatment_rows = [row["methods"][treatment] for row in rows]
    control_rows = [row["methods"][control] for row in rows]
    exact_differences = np.asarray(
        [
            float(treatment_row["exact"]) - float(control_row["exact"])
            for treatment_row, control_row in zip(treatment_rows, control_rows, strict=True)
        ]
    )
    top_three_differences = np.asarray(
        [
            float(treatment_row["top_three"]) - float(control_row["top_three"])
            for treatment_row, control_row in zip(treatment_rows, control_rows, strict=True)
        ]
    )
    comparable = [
        (treatment_row, control_row)
        for treatment_row, control_row in zip(treatment_rows, control_rows, strict=True)
        if treatment_row["true_node_rank"] is not None and control_row["true_node_rank"] is not None
    ]
    return {
        "treatment": treatment,
        "control": control,
        "exact_gain_percentage_points": float(100.0 * np.mean(exact_differences)),
        "exact_gain_node_cluster_bootstrap_95_interval_pp": _cluster_interval(
            rows,
            exact_differences,
            seed,
        ),
        "top_three_gain_percentage_points": float(100.0 * np.mean(top_three_differences)),
        "rank_comparable_cases": len(comparable),
        "treatment_better_rank_pct_of_comparable": (
            float(
                100.0
                * np.mean(
                    [
                        treatment_row["true_node_rank"] < control_row["true_node_rank"]
                        for treatment_row, control_row in comparable
                    ]
                )
            )
            if comparable
            else None
        ),
        "same_rank_pct_of_comparable": (
            float(
                100.0
                * np.mean(
                    [
                        treatment_row["true_node_rank"] == control_row["true_node_rank"]
                        for treatment_row, control_row in comparable
                    ]
                )
            )
            if comparable
            else None
        ),
        "treatment_worse_rank_pct_of_comparable": (
            float(
                100.0
                * np.mean(
                    [
                        treatment_row["true_node_rank"] > control_row["true_node_rank"]
                        for treatment_row, control_row in comparable
                    ]
                )
            )
            if comparable
            else None
        ),
    }


def run_paired_followup_validation(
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
    """Run blind passive and active follow-ups on identical synthetic cases."""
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
    for regime_index, magnitude in enumerate(magnitudes):
        for demand_error in demand_errors:
            selected = [
                row
                for row in rows
                if row["magnitude_lps"] == magnitude and row["demand_error_std_fraction"] == demand_error
            ]
            comparison_seed = int(seed) + regime_index
            regimes[f"leak_{magnitude:g}_demand_error_{demand_error:g}"] = {
                "leak_lps": magnitude,
                "demand_error_std_fraction": demand_error,
                "trials": len(selected),
                "initial_detection_pct": float(
                    100.0 * np.mean([row["initial_detection_gate"]["detected"] for row in selected])
                ),
                "methods": {method: _method_metrics(selected, method, network) for method in METHODS},
                "measurement_matched_comparisons": {
                    "selected_sensor_vs_random_sensor": _paired_comparison(
                        selected,
                        "selected_sensor_pair_1",
                        "random_sensor_1",
                        comparison_seed,
                    ),
                    "selected_withdrawal_vs_random_withdrawal": _paired_comparison(
                        selected,
                        "selected_withdrawal_12",
                        "random_withdrawal_12",
                        comparison_seed,
                    ),
                    "selected_withdrawal_vs_repeat_only": _paired_comparison(
                        selected,
                        "selected_withdrawal_12",
                        "repeat_only_12",
                        comparison_seed,
                    ),
                },
                "field_action_comparison_not_measurement_matched": _paired_comparison(
                    selected,
                    "selected_withdrawal_12",
                    "selected_sensor_pair_1",
                    comparison_seed,
                ),
            }

    result = {
        "conditions": {
            "truth_nodes": len(truth_nodes),
            "replicates_per_node": int(replicates_per_node),
            "total_paired_cases": len(rows),
            "initial_sensor_nodes": list(SENSOR_NODES),
            "fixed_noise_std_m": float(DEFAULT_NOISE_STD_M),
            "nominal_dma_demand_lps": float(POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS),
            "leak_magnitudes_lps": magnitudes,
            "leak_magnitudes_pct_of_nominal_dma_demand": [
                100.0 * magnitude / POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS
                for magnitude in magnitudes
            ],
            "magnitude_bounds_lps": [
                1000.0 * value for value in POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS
            ],
            "magnitudes_known_to_locator": False,
            "continuous_magnitude_fit": True,
            "withdrawal_grid_lps": [float(value) for value in withdrawal_grid_lps],
            "truth_used_only_for_simulation_and_scoring": True,
            "same_initial_noise_and_demand_error_across_methods": True,
        },
        "resource_budgets": {
            "initial_12": {"additional_pressure_readings": 0, "temporary_sensors": 0, "interventions": 0},
            "repeat_only_12": {"additional_pressure_readings": 12, "temporary_sensors": 0, "interventions": 0},
            "random_sensor_1": {"additional_pressure_readings": 1, "temporary_sensors": 1, "interventions": 0},
            "selected_sensor_pair_1": {
                "additional_pressure_readings": 1,
                "temporary_sensors": 1,
                "interventions": 0,
            },
            "selected_sensor_top_1": {
                "additional_pressure_readings": 1,
                "temporary_sensors": 1,
                "interventions": 0,
            },
            "random_withdrawal_12": {
                "additional_pressure_readings": 12,
                "temporary_sensors": 0,
                "interventions": 1,
            },
            "selected_withdrawal_12": {
                "additional_pressure_readings": 12,
                "temporary_sensors": 0,
                "interventions": 1,
            },
        },
        "overall": {
            "trials": len(rows),
            "methods": {method: _method_metrics(rows, method, network) for method in METHODS},
            "measurement_matched_comparisons": {
                "selected_sensor_vs_random_sensor": _paired_comparison(
                    rows,
                    "selected_sensor_pair_1",
                    "random_sensor_1",
                    int(seed),
                ),
                "selected_withdrawal_vs_random_withdrawal": _paired_comparison(
                    rows,
                    "selected_withdrawal_12",
                    "random_withdrawal_12",
                    int(seed),
                ),
                "selected_withdrawal_vs_repeat_only": _paired_comparison(
                    rows,
                    "selected_withdrawal_12",
                    "repeat_only_12",
                    int(seed),
                ),
            },
            "field_action_comparison_not_measurement_matched": _paired_comparison(
                rows,
                "selected_withdrawal_12",
                "selected_sensor_pair_1",
                int(seed),
            ),
        },
        "regimes": regimes,
        "interpretation_limits": [
            "Selected-versus-random comparisons are measurement matched within passive and active testing.",
            "Selected withdrawal versus repeat-only is the causal test of information added by intervention.",
            "One temporary sensor and one withdrawal are both single field actions but collect different numbers of readings.",
            "All pressures, leaks, temporary sensors, and interventions are synthetic; this is not field validation.",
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
    parser.add_argument("--summary-only", action="store_true")
    args = vars(parser.parse_args())
    try:
        summary_only = args.pop("summary_only")
        result = run_paired_followup_validation(**args)
    except ValueError as exc:
        parser.error(str(exc))
    if summary_only:
        result = {
            "conditions": result["conditions"],
            "resource_budgets": result["resource_budgets"],
            "overall": result["overall"],
            "regime_comparisons": {
                key: {
                    "trials": regime["trials"],
                    "initial_detection_pct": regime["initial_detection_pct"],
                    "measurement_matched_comparisons": regime["measurement_matched_comparisons"],
                    "field_action_comparison_not_measurement_matched": regime[
                        "field_action_comparison_not_measurement_matched"
                    ],
                }
                for key, regime in result["regimes"].items()
            },
            "interpretation_limits": result["interpretation_limits"],
        }
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
