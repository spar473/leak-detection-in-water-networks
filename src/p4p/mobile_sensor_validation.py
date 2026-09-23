"""Cholewa-style validation with 12 fixed sensors and one mobile sensor."""

from __future__ import annotations

import argparse
import json

import numpy as np
from joblib import Parallel, delayed

from .blind_active_validation import DEFAULT_MAGNITUDES_LPS
from .blind_passive import _fit_ranking
from .evaluation import network_distance
from .forward import HydraulicSolver
from .low_flow_passive import DEFAULT_NOISE_STD_M
from .titahi_bay import (
    DEMAND_CASE_POPULATION_SCALED,
    POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS,
    SENSOR_NODES,
    build_titahi_bay_network,
)

METHODS = ("selected_mobile", "random_mobile", "repeat_only")


def _summary(ranking, true_node):
    rank = 1 + next(index for index, row in enumerate(ranking) if row["node"] == true_node)
    return {
        "top_node": int(ranking[0]["node"]),
        "true_node_rank": int(rank),
        "exact": rank == 1,
        "top_three": rank <= 3,
    }


def _selected_mobile_location(network, ranking, fixed_sensors):
    target = int(ranking[0]["node"])
    allowable = [node for node in range(1, network.num_nodes) if node not in fixed_sensors]
    location = min(
        allowable,
        key=lambda node: (network_distance(network, node, target), node),
    )
    return location, target


def run_mobile_sensor_case(
    *,
    true_node=10,
    leak_lps=DEFAULT_MAGNITUDES_LPS[0],
    noise_std_m=DEFAULT_NOISE_STD_M,
    rounds=5,
    seed=7,
):
    """Run cumulative inference with 12 fixed sensors and one relocated sensor."""
    if not isinstance(rounds, (int, np.integer)) or not 1 <= rounds <= 10:
        raise ValueError("rounds must be an integer from 1 to 10")
    if not np.isfinite(leak_lps) or leak_lps <= 0.0:
        raise ValueError("leak_lps must be finite and positive")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0.0:
        raise ValueError("noise_std_m must be finite and positive")

    network = build_titahi_bay_network(DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-3)
    candidates = list(range(1, network.num_nodes))
    fixed_sensors = list(SENSOR_NODES)
    if true_node not in candidates:
        raise ValueError("true_node must be a valid non-source node")

    baseline = solver.solve(network.demands)
    leaks = np.zeros(network.num_nodes)
    leaks[true_node] = float(leak_lps) / 1000.0
    truth = solver.solve(network.demands, leaks=leaks, initial_heads=baseline["heads"])
    if not truth.get("converged", False) and truth["residual"] >= solver.tolerance:
        raise RuntimeError("Truth hydraulic solve did not converge")

    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 1]))
    initial_noise = rng.normal(0.0, noise_std_m, len(fixed_sensors))
    fixed_followup_noise = rng.normal(0.0, noise_std_m, (rounds, len(fixed_sensors)))
    mobile_noise = rng.normal(0.0, noise_std_m, (rounds, network.num_nodes))
    initial_observed = truth["heads"][fixed_sensors] + initial_noise
    initial_ranking = _fit_ranking(
        solver,
        initial_observed,
        fixed_sensors,
        candidates,
        noise_std_m,
    )

    sensor_histories = {method: fixed_sensors.copy() for method in METHODS}
    observation_histories = {method: initial_observed.tolist() for method in METHODS}
    rankings = {method: initial_ranking for method in METHODS}
    outcomes = {method: [_summary(initial_ranking, true_node)] for method in METHODS}
    designs = {method: [] for method in METHODS}
    allowable = [node for node in candidates if node not in fixed_sensors]
    random_order = [
        int(node)
        for node in np.random.default_rng(np.random.SeedSequence([int(seed), 2])).permutation(allowable)
    ]
    previous_selected = None
    previous_random = None

    for round_index in range(rounds):
        fixed_values = truth["heads"][fixed_sensors] + fixed_followup_noise[round_index]

        selected_location, target = _selected_mobile_location(
            network,
            rankings["selected_mobile"],
            fixed_sensors,
        )
        sensor_histories["selected_mobile"].extend(fixed_sensors + [selected_location])
        observation_histories["selected_mobile"].extend(
            fixed_values.tolist()
            + [float(truth["heads"][selected_location] + mobile_noise[round_index, selected_location])]
        )
        rankings["selected_mobile"] = _fit_ranking(
            solver,
            observation_histories["selected_mobile"],
            sensor_histories["selected_mobile"],
            candidates,
            noise_std_m,
        )
        designs["selected_mobile"].append(
            {
                "round": round_index + 1,
                "target_top_candidate_node": target,
                "mobile_sensor_node": selected_location,
                "moved_from_previous_location": (
                    previous_selected is not None and selected_location != previous_selected
                ),
            }
        )
        previous_selected = selected_location
        outcomes["selected_mobile"].append(_summary(rankings["selected_mobile"], true_node))

        random_location = random_order[round_index]
        sensor_histories["random_mobile"].extend(fixed_sensors + [random_location])
        observation_histories["random_mobile"].extend(
            fixed_values.tolist()
            + [float(truth["heads"][random_location] + mobile_noise[round_index, random_location])]
        )
        rankings["random_mobile"] = _fit_ranking(
            solver,
            observation_histories["random_mobile"],
            sensor_histories["random_mobile"],
            candidates,
            noise_std_m,
        )
        designs["random_mobile"].append(
            {
                "round": round_index + 1,
                "mobile_sensor_node": random_location,
                "moved_from_previous_location": (
                    previous_random is not None and random_location != previous_random
                ),
            }
        )
        previous_random = random_location
        outcomes["random_mobile"].append(_summary(rankings["random_mobile"], true_node))

        sensor_histories["repeat_only"].extend(fixed_sensors)
        observation_histories["repeat_only"].extend(fixed_values.tolist())
        rankings["repeat_only"] = _fit_ranking(
            solver,
            observation_histories["repeat_only"],
            sensor_histories["repeat_only"],
            candidates,
            noise_std_m,
        )
        designs["repeat_only"].append({"round": round_index + 1})
        outcomes["repeat_only"].append(_summary(rankings["repeat_only"], true_node))

    return {
        "conditions": {
            "fixed_sensor_nodes": fixed_sensors,
            "physical_mobile_sensors": 1,
            "rounds": int(rounds),
            "noise_std_m": float(noise_std_m),
            "demand_or_model_error_included": False,
            "historical_readings_retained": True,
            "fixed_sensors_reread_each_round": True,
            "selected_rule": "place the mobile sensor nearest the current top-ranked candidate",
        },
        "synthetic_truth": {"node": int(true_node), "leak_lps": float(leak_lps)},
        "outcomes": outcomes,
        "designs": designs,
    }


def _case_seed(seed, node, magnitude_lps, replicate):
    sequence = np.random.SeedSequence(
        [int(seed), int(node), int(round(magnitude_lps * 1e6)), int(replicate)]
    )
    return int(sequence.generate_state(1, dtype=np.uint32)[0])


def _run_case(node, magnitude_lps, replicate, rounds, seed):
    result = run_mobile_sensor_case(
        true_node=node,
        leak_lps=magnitude_lps,
        rounds=rounds,
        seed=_case_seed(seed, node, magnitude_lps, replicate),
    )
    return {
        "true_node": int(node),
        "magnitude_lps": float(magnitude_lps),
        "outcomes": result["outcomes"],
    }


def _curve(rows, method, rounds, network):
    curve = []
    for round_index in range(rounds + 1):
        outcomes = [row["outcomes"][method][round_index] for row in rows]
        distances = [
            network_distance(network, outcome["top_node"], row["true_node"])
            for row, outcome in zip(rows, outcomes, strict=True)
        ]
        curve.append(
            {
                "round": round_index,
                "physical_mobile_sensors": 0 if round_index == 0 or method == "repeat_only" else 1,
                "additional_pressure_readings": (
                    12 * round_index if method == "repeat_only" else 13 * round_index
                ),
                "exact_pct": float(100.0 * np.mean([outcome["exact"] for outcome in outcomes])),
                "top_three_pct": float(
                    100.0 * np.mean([outcome["top_three"] for outcome in outcomes])
                ),
                "within_500m_pct": float(
                    100.0 * np.mean([distance <= 500.0 for distance in distances])
                ),
                "mean_distance_m": float(np.mean(distances)),
            }
        )
    return curve


def _smallest_round(curve, top_three_target_pct, within_500m_target_pct):
    return next(
        (
            row["round"]
            for row in curve
            if row["top_three_pct"] >= top_three_target_pct
            and row["within_500m_pct"] >= within_500m_target_pct
        ),
        None,
    )


def run_mobile_sensor_validation(
    *,
    magnitudes_lps=DEFAULT_MAGNITUDES_LPS,
    replicates_per_node=1,
    nodes=None,
    rounds=5,
    top_three_target_pct=80.0,
    within_500m_target_pct=80.0,
    seed=20260909,
    n_jobs=1,
):
    """Build all-node relocation-round curves with noise but exact demands."""
    candidates = list(range(1, 45))
    truth_nodes = candidates if nodes is None else [int(node) for node in nodes]
    magnitudes = [float(value) for value in magnitudes_lps]
    if not truth_nodes or len(set(truth_nodes)) != len(truth_nodes) or any(
        node not in candidates for node in truth_nodes
    ):
        raise ValueError("nodes must contain unique valid non-source indices")
    if not isinstance(replicates_per_node, (int, np.integer)) or replicates_per_node < 1:
        raise ValueError("replicates_per_node must be a positive integer")
    if not isinstance(rounds, (int, np.integer)) or not 1 <= rounds <= 10:
        raise ValueError("rounds must be an integer from 1 to 10")
    if not magnitudes or any(not np.isfinite(value) or value <= 0.0 for value in magnitudes):
        raise ValueError("magnitudes_lps must contain positive finite values")

    cases = [
        (node, magnitude, replicate)
        for magnitude in magnitudes
        for node in truth_nodes
        for replicate in range(int(replicates_per_node))
    ]
    rows = Parallel(n_jobs=n_jobs)(
        delayed(_run_case)(node, magnitude, replicate, int(rounds), seed)
        for node, magnitude, replicate in cases
    )
    network = build_titahi_bay_network(DEMAND_CASE_POPULATION_SCALED)

    def summarise(selected):
        curves = {method: _curve(selected, method, int(rounds), network) for method in METHODS}
        return {
            "trials": len(selected),
            "curves": curves,
            "smallest_round_meeting_both_targets": {
                method: _smallest_round(
                    curves[method],
                    float(top_three_target_pct),
                    float(within_500m_target_pct),
                )
                for method in METHODS
            },
        }

    regimes = {
        f"leak_{magnitude:g}": summarise(
            [row for row in rows if row["magnitude_lps"] == magnitude]
        )
        for magnitude in magnitudes
    }
    return {
        "experiment": "12 fixed sensors plus one Cholewa-style mobile sensor",
        "conditions": {
            "truth_nodes": len(truth_nodes),
            "replicates_per_node": int(replicates_per_node),
            "total_cases": len(rows),
            "nominal_dma_demand_lps": float(POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS),
            "leak_magnitudes_lps": magnitudes,
            "rounds": int(rounds),
            "noise_std_m": float(DEFAULT_NOISE_STD_M),
            "demand_or_model_error_included": False,
            "physical_sensor_budget": "12 fixed plus one mobile",
            "historical_readings_retained": True,
        },
        "target": {
            "top_three_pct": float(top_three_target_pct),
            "within_500m_pct": float(within_500m_target_pct),
        },
        "overall": summarise(rows),
        "regimes": regimes,
        "interpretation_limits": [
            "This adapts the top-candidate relocation principle, not Cholewa's full time-series algorithm.",
            "The same mobile sensor is reused; prior measurements remain evidence after it moves.",
            "Every round rereads the 12 fixed sensors with fresh independent Gaussian noise.",
            "This exact-demand synthetic experiment is not a field deployment result.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicates-per-node", type=int, default=1)
    parser.add_argument("--rounds", type=int, default=5)
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20260909)
    args = vars(parser.parse_args())
    try:
        result = run_mobile_sensor_validation(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
