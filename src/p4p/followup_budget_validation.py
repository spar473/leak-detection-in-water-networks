"""Sequential passive-sensor and active-withdrawal budget curves."""

from __future__ import annotations

import argparse
import json

import numpy as np
from joblib import Parallel, delayed

from .active_binary_search import run_sequential_active_search
from .blind_active_validation import DEFAULT_DEMAND_ERRORS, DEFAULT_MAGNITUDES_LPS
from .blind_passive import run_blind_passive_case
from .evaluation import network_distance
from .titahi_bay import POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS, build_titahi_bay_network

METHODS = (
    "selected_passive_sensor",
    "random_passive_sensor",
    "selected_active_withdrawal",
    "random_active_withdrawal",
    "repeat_only",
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


def _normalise(summary):
    top_node = summary.get("top_node")
    return {
        "top_node": top_node,
        "true_node_rank": summary.get("true_node_rank"),
        "exact": bool(summary.get("exact", False)),
        "top_three": bool(summary.get("top_three", False)),
        "action_failure": top_node is None,
    }


def _run_case(node, magnitude_lps, demand_error, replicate, seed, max_actions, withdrawal_grid_lps):
    case_seed = _case_seed(seed, node, magnitude_lps, demand_error, replicate)
    passive = run_blind_passive_case(
        true_node=node,
        leak_lps=magnitude_lps,
        demand_error_std_fraction=demand_error,
        max_additional_sensors=max_actions,
        seed=case_seed,
    )
    active = run_sequential_active_search(
        true_node=node,
        leak_lps=magnitude_lps,
        demand_error_std_fraction=demand_error,
        withdrawal_grid_lps=withdrawal_grid_lps,
        max_actions=max_actions,
        strategy="binary",
        seed=case_seed,
    )
    if passive["initial"]["top_node"] != active["initial"]["top_node"]:
        raise RuntimeError("Passive and active budget curves did not share the initial localisation")

    outcomes = {method: [_normalise(active["initial"])] for method in METHODS}
    for step_index in range(max_actions):
        outcomes["selected_passive_sensor"].append(
            _normalise(passive["strategies"]["pair_separation"]["steps"][step_index]["localisation"])
        )
        outcomes["random_passive_sensor"].append(
            _normalise(passive["random_sensor_steps"][step_index]["localisation"])
        )
        if step_index < len(active["steps"]):
            step = active["steps"][step_index]
            outcomes["selected_active_withdrawal"].append(_normalise(step["active"]))
            outcomes["random_active_withdrawal"].append(_normalise(step["random_action"]))
            outcomes["repeat_only"].append(_normalise(step["paired_repeat"]))
        else:
            failure = {
                "top_node": None,
                "true_node_rank": None,
                "exact": False,
                "top_three": False,
                "action_failure": True,
            }
            for method in (
                "selected_active_withdrawal",
                "random_active_withdrawal",
                "repeat_only",
            ):
                outcomes[method].append(failure.copy())
    return {
        "true_node": int(node),
        "magnitude_lps": float(magnitude_lps),
        "demand_error_std_fraction": float(demand_error),
        "replicate": int(replicate),
        "outcomes": outcomes,
    }


def _metrics(rows, method, action_count, network):
    outcomes = [row["outcomes"][method][action_count] for row in rows]
    distances = [
        network_distance(network, outcome["top_node"], row["true_node"])
        for row, outcome in zip(rows, outcomes, strict=True)
        if not outcome["action_failure"]
    ]
    return {
        "field_actions": int(action_count),
        "additional_pressure_readings": (
            int(action_count) if "passive_sensor" in method else 12 * int(action_count)
        ),
        "exact_pct": float(100.0 * np.mean([outcome["exact"] for outcome in outcomes])),
        "top_three_pct": float(100.0 * np.mean([outcome["top_three"] for outcome in outcomes])),
        "within_500m_pct": float(
            100.0
            * np.mean(
                [
                    False
                    if outcome["action_failure"]
                    else network_distance(network, outcome["top_node"], row["true_node"]) <= 500.0
                    for row, outcome in zip(rows, outcomes, strict=True)
                ]
            )
        ),
        "action_failure_pct": float(
            100.0 * np.mean([outcome["action_failure"] for outcome in outcomes])
        ),
        "mean_distance_m_conditional_on_feasible": float(np.mean(distances)) if distances else None,
    }


def _curve(rows, method, max_actions, network):
    return [_metrics(rows, method, action_count, network) for action_count in range(max_actions + 1)]


def _smallest_meeting_target(curve, top_three_target, within_500m_target):
    return next(
        (
            row["field_actions"]
            for row in curve
            if row["top_three_pct"] >= top_three_target
            and row["within_500m_pct"] >= within_500m_target
        ),
        None,
    )


def _summarise_group(rows, max_actions, network, top_three_target, within_500m_target):
    curves = {method: _curve(rows, method, max_actions, network) for method in METHODS}
    return {
        "trials": len(rows),
        "curves": curves,
        "smallest_field_action_count_meeting_both_targets": {
            method: _smallest_meeting_target(
                curves[method],
                top_three_target,
                within_500m_target,
            )
            for method in METHODS
        },
    }


def run_followup_budget_validation(
    *,
    magnitudes_lps=DEFAULT_MAGNITUDES_LPS,
    demand_error_std_fractions=DEFAULT_DEMAND_ERRORS,
    replicates_per_node=1,
    nodes=None,
    max_actions=5,
    withdrawal_grid_lps=(0.1, 0.4, 1.6),
    top_three_target_pct=80.0,
    within_500m_target_pct=80.0,
    seed=20260909,
    n_jobs=1,
):
    """Evaluate localisation after every sequential passive or active action."""
    candidates = list(range(1, 45))
    truth_nodes = candidates if nodes is None else [int(node) for node in nodes]
    magnitudes = [float(value) for value in magnitudes_lps]
    demand_errors = [float(value) for value in demand_error_std_fractions]
    if not truth_nodes or len(set(truth_nodes)) != len(truth_nodes) or any(
        node not in candidates for node in truth_nodes
    ):
        raise ValueError("nodes must contain unique valid non-source indices")
    if not magnitudes or any(not np.isfinite(value) or value <= 0.0 for value in magnitudes):
        raise ValueError("magnitudes_lps must contain positive finite values")
    if not demand_errors or any(not np.isfinite(value) or value < 0.0 for value in demand_errors):
        raise ValueError("demand_error_std_fractions must contain finite non-negative values")
    if not isinstance(replicates_per_node, (int, np.integer)) or replicates_per_node < 1:
        raise ValueError("replicates_per_node must be a positive integer")
    if not isinstance(max_actions, (int, np.integer)) or not 1 <= max_actions <= 5:
        raise ValueError("max_actions must be an integer from 1 to 5")
    for value, name in (
        (top_three_target_pct, "top_three_target_pct"),
        (within_500m_target_pct, "within_500m_target_pct"),
    ):
        if not np.isfinite(value) or not 0.0 < value <= 100.0:
            raise ValueError(f"{name} must be in (0, 100]")

    cases = [
        (node, magnitude, demand_error, replicate)
        for magnitude in magnitudes
        for demand_error in demand_errors
        for node in truth_nodes
        for replicate in range(int(replicates_per_node))
    ]
    rows = Parallel(n_jobs=n_jobs)(
        delayed(_run_case)(
            node,
            magnitude,
            demand_error,
            replicate,
            seed,
            int(max_actions),
            withdrawal_grid_lps,
        )
        for node, magnitude, demand_error, replicate in cases
    )
    network = build_titahi_bay_network(demand_case="population_scaled")
    regimes = {}
    for magnitude in magnitudes:
        for demand_error in demand_errors:
            selected = [
                row
                for row in rows
                if row["magnitude_lps"] == magnitude
                and row["demand_error_std_fraction"] == demand_error
            ]
            regimes[f"leak_{magnitude:g}_demand_error_{demand_error:g}"] = _summarise_group(
                selected,
                int(max_actions),
                network,
                float(top_three_target_pct),
                float(within_500m_target_pct),
            )

    return {
        "experiment": "sequential passive-sensor and active-withdrawal budget curves",
        "conditions": {
            "truth_nodes": len(truth_nodes),
            "replicates_per_node": int(replicates_per_node),
            "total_cases": len(rows),
            "nominal_dma_demand_lps": float(POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS),
            "leak_magnitudes_lps": magnitudes,
            "leak_magnitudes_pct_of_nominal_dma_demand": [
                100.0 * magnitude / POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS
                for magnitude in magnitudes
            ],
            "demand_error_std_fractions": demand_errors,
            "maximum_field_actions": int(max_actions),
            "withdrawal_grid_lps": [float(value) for value in withdrawal_grid_lps],
            "magnitude_known_to_locator": False,
        },
        "target": {
            "top_three_pct": float(top_three_target_pct),
            "within_500m_pct": float(within_500m_target_pct),
            "both_required": True,
        },
        "overall": _summarise_group(
            rows,
            int(max_actions),
            network,
            float(top_three_target_pct),
            float(within_500m_target_pct),
        ),
        "regimes": regimes,
        "interpretation_limits": [
            "One passive action adds one temporary sensor and one pressure reading.",
            "One active action adds one withdrawal state and twelve pressure readings.",
            "Repeat-only adds twelve readings per round but no intervention.",
            "A target reported as null was not reached within the tested five-action ceiling.",
            "This is an exact-topology synthetic experiment, not a field deployment requirement.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicates-per-node", type=int, default=1)
    parser.add_argument("--max-actions", type=int, default=5)
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20260909)
    args = vars(parser.parse_args())
    try:
        result = run_followup_budget_validation(**args)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
