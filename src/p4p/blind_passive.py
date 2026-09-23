"""Blind passive localisation with adaptive temporary pressure sensors."""

from __future__ import annotations

import argparse
import json

import numpy as np
from joblib import Parallel, delayed
from scipy.stats import chi2

from .additional_testing import closest_pair, predict_heads, select_passive_sensor
from .evaluation import network_distance
from .forward import HydraulicSolver, SensitivityAnalyzer
from .inverse.nonlinear import solve_single_leak_nonlinear
from .low_flow_passive import DEFAULT_LEAK_LPS, DEFAULT_NOISE_STD_M
from .titahi_bay import (
    DEMAND_CASE_POPULATION_SCALED,
    FOLLOWUP_LEAK_MAGNITUDES_LPS,
    POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
    SENSOR_NODES,
    _perturb_demands_fixed_total,
    build_titahi_bay_network,
)
from .traditional_search import linearised_candidate_queue

STRATEGIES = ("pair_separation", "top_candidate")


def _fit_ranking(solver, observed, sensors, candidates, noise_std_m):
    fit = solve_single_leak_nonlinear(
        solver,
        np.asarray(observed),
        sensors,
        candidate_nodes=candidates,
        magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
        weights=np.full(len(sensors), 1.0 / noise_std_m**2),
    )
    return sorted(fit["candidate_results"], key=lambda row: (row["objective"], row["node"]))


def _ranking_summary(network, ranking, true_node, true_magnitude_lps):
    rank = 1 + next(index for index, row in enumerate(ranking) if row["node"] == true_node)
    top = ranking[0]
    return {
        "top_node": top["node"],
        "top_magnitude_lps": top["magnitude"] * 1000.0,
        "true_node_rank": rank,
        "exact": rank == 1,
        "top_three": rank <= 3,
        "distance_to_truth_m": float(network_distance(network, top["node"], true_node)),
        "absolute_magnitude_error_lps": float(abs(top["magnitude"] * 1000.0 - true_magnitude_lps)),
    }


def _select_sensor(solver, network, ranking, sensors, candidates, strategy, noise_std_m):
    available = [node for node in candidates if node not in sensors]
    if not available:
        raise RuntimeError("No uninstrumented candidate nodes remain")
    if strategy == "top_candidate":
        top_node = ranking[0]["node"]
        selected = min(
            available,
            key=lambda node: (network_distance(network, node, top_node), node),
        )
        return {
            "selected_sensor_node": int(selected),
            "target_top_candidate_node": int(top_node),
            "co_location_prevented": selected != top_node,
            "truth_used_by_design": False,
        }
    if strategy != "pair_separation":
        raise ValueError("strategy must be pair_separation or top_candidate")
    shortlist = ranking[:3]
    hypotheses = [(row["node"], row["magnitude"]) for row in shortlist]
    predictions = predict_heads(solver, network.demands, hypotheses)
    pair_indices = closest_pair(predictions[:, sensors], range(len(hypotheses)), noise_std_m)
    actions = select_passive_sensor(predictions[list(pair_indices)], available, noise_std_m)
    return {
        "selected_sensor_node": actions[0]["node"],
        "target_pair": [
            {
                "node": hypotheses[index][0],
                "fitted_magnitude_lps": hypotheses[index][1] * 1000.0,
            }
            for index in pair_indices
        ],
        "predicted_pair_separation_noise_units": actions[0]["separation_noise_units"],
        "truth_used_by_design": False,
    }


def run_blind_passive_case(
    *,
    true_node=10,
    leak_lps=DEFAULT_LEAK_LPS,
    noise_std_m=DEFAULT_NOISE_STD_M,
    demand_error_std_fraction=0.0,
    max_additional_sensors=5,
    seed=7,
):
    """Run paired passive strategies while hiding node and magnitude."""
    network = build_titahi_bay_network(demand_case=DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-3)
    candidates = list(range(1, network.num_nodes))
    initial_sensors = list(SENSOR_NODES)
    if true_node not in candidates:
        raise ValueError("true_node must be a valid non-source node")
    if not np.isfinite(leak_lps) or leak_lps <= 0.0:
        raise ValueError("leak_lps must be finite and positive")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0.0:
        raise ValueError("noise_std_m must be finite and positive")
    if not np.isfinite(demand_error_std_fraction) or demand_error_std_fraction < 0.0:
        raise ValueError("demand_error_std_fraction must be finite and non-negative")
    maximum = len(candidates) - len(set(initial_sensors))
    if not isinstance(max_additional_sensors, (int, np.integer)) or not 1 <= max_additional_sensors <= maximum:
        raise ValueError("max_additional_sensors must fit the uninstrumented candidate count")

    nominal_baseline = solver.solve(network.demands)
    demand_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 1]))
    actual_demands = _perturb_demands_fixed_total(
        network.demands,
        demand_rng,
        demand_error_std_fraction,
    )
    leaks = np.zeros(network.num_nodes)
    leaks[true_node] = leak_lps / 1000.0
    truth = solver.solve(actual_demands, leaks=leaks, initial_heads=nominal_baseline["heads"])
    if not truth.get("converged", False) and truth["residual"] >= solver.tolerance:
        raise RuntimeError("Truth hydraulic solve did not converge")
    noise_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 2]))
    initial_noise = noise_rng.normal(0.0, noise_std_m, len(initial_sensors))
    follow_up_noise = noise_rng.normal(0.0, noise_std_m, (max_additional_sensors, network.num_nodes))
    initial_observed = truth["heads"][initial_sensors] + initial_noise
    initial_ranking = _fit_ranking(solver, initial_observed, initial_sensors, candidates, noise_std_m)
    initial_summary = _ranking_summary(network, initial_ranking, true_node, leak_lps)

    initial_residual = (initial_observed - nominal_baseline["heads"][initial_sensors]) / noise_std_m
    detection_threshold = float(chi2.ppf(0.99, len(initial_sensors)))
    detected = float(np.dot(initial_residual, initial_residual)) > detection_threshold

    full_sensitivity = SensitivityAnalyzer(solver).compute_A_autodiff(
        network.demands,
        sensor_nodes=range(network.num_nodes),
    )["A"]
    queue = linearised_candidate_queue(
        nominal_baseline["heads"],
        initial_observed,
        full_sensitivity[initial_sensors],
        initial_sensors,
        candidates,
        noise_std_m=noise_std_m,
        magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
    )
    queue_nodes = [row["node"] for row in queue]
    exhaustive_winner = initial_ranking[0]["node"]
    budget_ranking = sorted(
        [row for row in initial_ranking if row["node"] in queue_nodes[:5]],
        key=lambda row: (row["objective"], row["node"]),
    )

    exact_top_node = initial_ranking[0]["node"]
    exact_top_sensors = initial_sensors + [exact_top_node]
    exact_top_observed = initial_observed.tolist() + [
        float(truth["heads"][exact_top_node] + follow_up_noise[0, exact_top_node])
    ]
    exact_top_ranking = _fit_ranking(
        solver,
        exact_top_observed,
        exact_top_sensors,
        candidates,
        noise_std_m,
    )

    available = [node for node in candidates if node not in initial_sensors]
    control_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 3]))
    random_order = [int(node) for node in control_rng.permutation(available)]
    random_sensors = initial_sensors.copy()
    random_observed = initial_observed.tolist()
    random_sensor_steps = []
    for step, random_sensor in enumerate(random_order[:max_additional_sensors], start=1):
        random_sensors.append(random_sensor)
        random_observed.append(
            float(truth["heads"][random_sensor] + follow_up_noise[step - 1, random_sensor])
        )
        random_ranking = _fit_ranking(
            solver,
            random_observed,
            random_sensors,
            candidates,
            noise_std_m,
        )
        random_sensor_steps.append(
            {
                "step": step,
                "design": {
                    "selected_sensor_node": random_sensor,
                    "truth_used_by_design": False,
                },
                "localisation": _ranking_summary(network, random_ranking, true_node, leak_lps),
            }
        )

    strategy_results = {}
    for strategy in STRATEGIES:
        sensors = initial_sensors.copy()
        observed = initial_observed.tolist()
        ranking = initial_ranking
        steps = []
        for step in range(1, max_additional_sensors + 1):
            design = _select_sensor(
                solver,
                network,
                ranking,
                sensors,
                candidates,
                strategy,
                noise_std_m,
            )
            selected = design["selected_sensor_node"]
            sensors.append(selected)
            observed.append(float(truth["heads"][selected] + follow_up_noise[step - 1, selected]))
            ranking = _fit_ranking(solver, observed, sensors, candidates, noise_std_m)
            steps.append(
                {
                    "step": step,
                    "design": design,
                    "localisation": _ranking_summary(network, ranking, true_node, leak_lps),
                }
            )
        strategy_results[strategy] = {"steps": steps, "final": steps[-1]["localisation"]}

    return {
        "conditions": {
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "fixed_noise_std_m": float(noise_std_m),
            "demand_error_std_fraction": float(demand_error_std_fraction),
            "magnitude_known_to_locator": False,
            "truth_used_only_for_simulation_and_scoring": True,
            "initial_sensor_count": len(initial_sensors),
            "max_additional_sensors": int(max_additional_sensors),
            "active_comparator_included": False,
            "temporary_sensors_unique_and_not_initial": True,
        },
        "synthetic_truth": {"node": int(true_node), "leak_lps": float(leak_lps), "seed": int(seed)},
        "initial": initial_summary,
        "initial_detection_gate": {
            "false_alarm_probability": 0.01,
            "detected": bool(detected),
            "statistic": float(np.dot(initial_residual, initial_residual)),
            "threshold": detection_threshold,
        },
        "best_first_initial_search": {
            "nonlinear_budget": 5,
            "selected_node": budget_ranking[0]["node"],
            "matches_exhaustive": budget_ranking[0]["node"] == exhaustive_winner,
            "truth_evaluated_within_budget": true_node in queue_nodes[:5],
            "true_node_search_position": 1 + queue_nodes.index(true_node),
            "exhaustive_winner_search_position": 1 + queue_nodes.index(exhaustive_winner),
            "truth_used_by_search": False,
        },
        "one_sensor_at_exact_top_candidate": {
            "selected_sensor_node": exact_top_node,
            "co_located_with_initial_sensor": exact_top_node in initial_sensors,
            "independent_repeat_at_same_node_if_co_located": True,
            "truth_used_by_design": False,
            "localisation": _ranking_summary(network, exact_top_ranking, true_node, leak_lps),
        },
        "one_random_sensor": {
            "selected_sensor_node": random_sensor_steps[0]["design"]["selected_sensor_node"],
            "co_located_with_initial_sensor": False,
            "truth_used_by_design": False,
            "localisation": random_sensor_steps[0]["localisation"],
        },
        "random_sensor_steps": random_sensor_steps,
        "strategies": strategy_results,
    }


def _summarise(rows, extractor):
    values = [extractor(row) for row in rows]
    return {
        "exact_pct": float(100.0 * np.mean([value["exact"] for value in values])),
        "top_three_pct": float(100.0 * np.mean([value["top_three"] for value in values])),
        "within_500m_pct": float(100.0 * np.mean([value["distance_to_truth_m"] <= 500.0 for value in values])),
        "mean_distance_m": float(np.mean([value["distance_to_truth_m"] for value in values])),
        "median_distance_m": float(np.median([value["distance_to_truth_m"] for value in values])),
        "mean_true_node_rank": float(np.mean([value["true_node_rank"] for value in values])),
        "mean_absolute_magnitude_error_lps": float(
            np.mean([value["absolute_magnitude_error_lps"] for value in values])
        ),
    }


def _run_validation_case(node, magnitude, demand_error, replicate, seed, max_additional_sensors):
    case_seed = int(
        np.random.SeedSequence(
            [seed, node, int(round(magnitude * 1e6)), int(round(demand_error * 1e6)), replicate]
        ).generate_state(1, dtype=np.uint32)[0]
    )
    return run_blind_passive_case(
        true_node=node,
        leak_lps=magnitude,
        demand_error_std_fraction=demand_error,
        max_additional_sensors=max_additional_sensors,
        seed=case_seed,
    )


def run_blind_passive_validation(
    *,
    magnitudes_lps=FOLLOWUP_LEAK_MAGNITUDES_LPS,
    demand_error_std_fractions=(0.0, 0.10),
    replicates_per_node=3,
    nodes=None,
    max_additional_sensors=5,
    seed=20260909,
    n_jobs=1,
    include_trials=False,
):
    """Run the all-node blind passive matrix with paired strategy noise."""
    candidates = list(range(1, 45))
    truth_nodes = candidates if nodes is None else [int(node) for node in nodes]
    magnitudes = [float(value) for value in magnitudes_lps]
    demand_errors = [float(value) for value in demand_error_std_fractions]
    if not truth_nodes or len(set(truth_nodes)) != len(truth_nodes) or any(node not in candidates for node in truth_nodes):
        raise ValueError("nodes must contain unique valid non-source indices")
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
        delayed(_run_validation_case)(node, magnitude, demand_error, replicate, seed, max_additional_sensors)
        for node, magnitude, demand_error, replicate in cases
    )
    regimes = {}
    case_index = 0
    for magnitude in magnitudes:
        for demand_error in demand_errors:
            count = len(truth_nodes) * int(replicates_per_node)
            selected = rows[case_index : case_index + count]
            case_index += count
            by_sensor_count = {"initial_12": _summarise(selected, lambda row: row["initial"])}
            by_sensor_count["exact_top_candidate_plus_1"] = _summarise(
                selected,
                lambda row: row["one_sensor_at_exact_top_candidate"]["localisation"],
            )
            by_sensor_count["random_sensor_plus_1"] = _summarise(
                selected,
                lambda row: row["one_random_sensor"]["localisation"],
            )
            for strategy in STRATEGIES:
                for step in range(1, max_additional_sensors + 1):
                    by_sensor_count[f"{strategy}_plus_{step}"] = _summarise(
                        selected,
                        lambda row, strategy=strategy, step=step: row["strategies"][strategy]["steps"][step - 1][
                            "localisation"
                        ],
                    )
            regimes[f"leak_{magnitude:g}_demand_error_{demand_error:g}"] = {
                "leak_lps": magnitude,
                "demand_error_std_fraction": demand_error,
                "trials": len(selected),
                "initial_detection_pct": float(
                    100.0 * np.mean([row["initial_detection_gate"]["detected"] for row in selected])
                ),
                "best_first_initial": {
                    "matches_exhaustive_pct": float(
                        100.0 * np.mean([row["best_first_initial_search"]["matches_exhaustive"] for row in selected])
                    ),
                    "truth_evaluated_within_five_pct": float(
                        100.0
                        * np.mean(
                            [row["best_first_initial_search"]["truth_evaluated_within_budget"] for row in selected]
                        )
                    ),
                    "mean_true_node_search_position": float(
                        np.mean([row["best_first_initial_search"]["true_node_search_position"] for row in selected])
                    ),
                },
                "localisation": by_sensor_count,
            }
    result = {
        "conditions": {
            "truth_nodes": len(truth_nodes),
            "replicates_per_node": int(replicates_per_node),
            "total_cases": len(rows),
            "fixed_noise_std_m": float(DEFAULT_NOISE_STD_M),
            "magnitudes_known_to_locator": False,
            "continuous_magnitude_fit": True,
            "maximum_additional_sensors": int(max_additional_sensors),
            "active_comparator_included": False,
            "truth_used_only_for_simulation_and_scoring": True,
        },
        "regimes": regimes,
        "interpretation_limits": [
            "Temporary sensors are simulated as independent point-pressure readings at candidate nodes.",
            "The top-candidate strategy uses the nearest uninstrumented node when the candidate is already instrumented.",
            "Demand error is persistent within a case and hidden from the nominal locator.",
            "This exact-topology synthetic experiment is not field validation.",
        ],
    }
    if include_trials:
        result["trials"] = rows
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicates-per-node", type=int, default=3)
    parser.add_argument("--max-additional-sensors", type=int, default=5)
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20260909)
    parser.add_argument("--include-trials", action="store_true")
    args = vars(parser.parse_args())
    try:
        result = run_blind_passive_validation(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
