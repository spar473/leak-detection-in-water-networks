"""Matched-data comparison of least-squares and Bayesian leak localisation."""

from __future__ import annotations

import argparse
import json

import numpy as np
from joblib import Parallel, delayed

from .active_binary_search import (
    _solve_truth_withdrawal_continuation,
    select_active_binary_withdrawal_grid,
)
from .additional_testing import withdrawal_demands
from .evaluation import network_distance
from .forward import HydraulicSolver
from .inverse.bayesian import solve_single_leak_multistate_bayesian
from .inverse.nonlinear import solve_single_leak_multistate_nonlinear
from .low_flow_passive import DEFAULT_NOISE_STD_M
from .titahi_bay import (
    DEMAND_CASE_POPULATION_SCALED,
    FOLLOWUP_LEAK_MAGNITUDES_LPS,
    POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
    SENSOR_NODES,
    _perturb_demands_fixed_total,
    build_titahi_bay_network,
)


def _case_seed(seed, node, magnitude_lps, replicate):
    sequence = np.random.SeedSequence(
        [int(seed), int(node), int(round(magnitude_lps * 1e6)), int(replicate)]
    )
    return int(sequence.generate_state(1, dtype=np.uint32)[0])


def _least_squares_summary(fit, true_node):
    ranking = sorted(fit["candidate_results"], key=lambda row: (row["objective"], row["node"]))
    rank = 1 + next(index for index, row in enumerate(ranking) if row["node"] == true_node)
    return {
        "top_node": ranking[0]["node"],
        "top_magnitude_lps": float(ranking[0]["magnitude"] * 1000.0),
        "true_node_rank": rank,
        "exact": rank == 1,
        "top_three": rank <= 3,
    }


def _bayesian_summary(fit, true_node):
    ranking = sorted(
        fit["candidate_results"],
        key=lambda row: (-row["posterior_probability"], row["node"]),
    )
    rank = 1 + next(index for index, row in enumerate(ranking) if row["node"] == true_node)
    true_row = next(row for row in ranking if row["node"] == true_node)
    return {
        "top_node": ranking[0]["node"],
        "top_magnitude_lps": float(ranking[0]["posterior_mean_magnitude"] * 1000.0),
        "top_node_probability": ranking[0]["posterior_probability"],
        "true_node_probability": true_row["posterior_probability"],
        "true_node_rank": rank,
        "exact": rank == 1,
        "top_three": rank <= 3,
        "credible_set_size_90pct": len(fit["credible_nodes"]),
        "posterior_entropy_nats": fit["posterior_entropy_nats"],
    }


def run_bayesian_withdrawal_case(
    *,
    true_node=10,
    leak_lps=FOLLOWUP_LEAK_MAGNITUDES_LPS[1],
    noise_std_m=DEFAULT_NOISE_STD_M,
    withdrawal_grid_lps=(0.1, 0.4, 1.6),
    shortlist_size=10,
    magnitude_grid_points=16,
    demand_error_std_fraction=0.0,
    seed=7,
):
    """Compare both locators on one identical selected-withdrawal experiment."""
    network = build_titahi_bay_network(demand_case=DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-3)
    candidates = list(range(1, network.num_nodes))
    sensors = list(SENSOR_NODES)
    if true_node not in candidates:
        raise ValueError("true_node must be a valid non-source node")
    if not np.isfinite(leak_lps) or leak_lps <= 0.0:
        raise ValueError("leak_lps must be finite and positive")
    if not np.isfinite(noise_std_m) or noise_std_m <= 0.0:
        raise ValueError("noise_std_m must be finite and positive")
    if not isinstance(magnitude_grid_points, (int, np.integer)) or magnitude_grid_points < 2:
        raise ValueError("magnitude_grid_points must be an integer of at least two")
    if not isinstance(shortlist_size, (int, np.integer)) or not 2 <= shortlist_size <= len(candidates):
        raise ValueError("shortlist_size must be between 2 and the candidate count")
    if not np.isfinite(demand_error_std_fraction) or demand_error_std_fraction < 0.0:
        raise ValueError("demand_error_std_fraction must be finite and non-negative")

    baseline = solver.solve(network.demands)
    demand_rng = np.random.default_rng(np.random.SeedSequence([int(seed), 1]))
    actual_demands = _perturb_demands_fixed_total(
        network.demands,
        demand_rng,
        demand_error_std_fraction,
    )
    leaks = np.zeros(network.num_nodes)
    leaks[true_node] = leak_lps / 1000.0
    normal_truth = solver.solve(actual_demands, leaks=leaks, initial_heads=baseline["heads"])
    if not normal_truth.get("converged", False):
        raise RuntimeError("Truth hydraulic solve did not converge")

    rng = np.random.default_rng(np.random.SeedSequence([int(seed), 2]))
    observed_normal = normal_truth["heads"][sensors] + rng.normal(0.0, noise_std_m, len(sensors))
    initial_demands = network.demands[None, :]
    initial_observed = observed_normal[None, :]
    initial_ls = solve_single_leak_multistate_nonlinear(
        solver,
        initial_observed,
        sensors,
        initial_demands,
        candidate_nodes=candidates,
        magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
        weights=np.full((1, len(sensors)), 1.0 / noise_std_m**2),
    )
    initial_ranking = sorted(
        initial_ls["candidate_results"],
        key=lambda row: (row["objective"], row["node"]),
    )
    hypotheses = [(row["node"], row["magnitude"]) for row in initial_ranking[:shortlist_size]]
    design = select_active_binary_withdrawal_grid(
        solver,
        network.demands,
        hypotheses,
        sensors,
        candidates,
        withdrawal_grid_lps=withdrawal_grid_lps,
        noise_std_m=noise_std_m,
    )
    action_node = design["selected_action_node"]
    action_flow_lps = design["selected_withdrawal_lps"]
    active_inference_demands = withdrawal_demands(
        network.demands,
        action_node,
        action_flow_lps / 1000.0,
        solver.source_index,
    )
    active_truth = _solve_truth_withdrawal_continuation(
        solver,
        actual_demands,
        leaks,
        action_node,
        action_flow_lps,
        normal_truth["heads"],
    )
    if active_truth is None:
        raise RuntimeError("Selected truth withdrawal did not converge")
    follow_up_noise = rng.normal(0.0, noise_std_m, len(sensors))
    observed_active = active_truth["heads"][sensors] + follow_up_noise
    observed_repeat = normal_truth["heads"][sensors] + follow_up_noise

    active_observed = np.vstack((observed_normal, observed_active))
    repeat_observed = np.vstack((observed_normal, observed_repeat))
    active_demands = np.vstack((network.demands, active_inference_demands))
    repeat_demands = np.vstack((network.demands, network.demands))
    two_state_weights = np.full((2, len(sensors)), 1.0 / noise_std_m**2)
    active_ls = solve_single_leak_multistate_nonlinear(
        solver,
        active_observed,
        sensors,
        active_demands,
        candidate_nodes=candidates,
        magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
        weights=two_state_weights,
    )
    repeat_ls = solve_single_leak_multistate_nonlinear(
        solver,
        repeat_observed,
        sensors,
        repeat_demands,
        candidate_nodes=candidates,
        magnitude_bounds=POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
        weights=two_state_weights,
    )

    magnitude_upper = POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS[1]
    # Condition on a detected non-zero leak.  Sixteen equal-mass grid points
    # correspond to 0.25%--4% of nominal DMA demand and include the 1%--3%
    # validation magnitudes exactly.
    magnitude_grid = np.linspace(
        magnitude_upper / magnitude_grid_points,
        magnitude_upper,
        magnitude_grid_points,
    )
    bayesian_options = {
        "magnitude_grid": magnitude_grid,
        "measurement_std": noise_std_m,
        "candidate_nodes": candidates,
    }
    initial_bayes = solve_single_leak_multistate_bayesian(
        solver,
        initial_observed,
        sensors,
        initial_demands,
        **bayesian_options,
    )
    active_bayes = solve_single_leak_multistate_bayesian(
        solver,
        active_observed,
        sensors,
        active_demands,
        **bayesian_options,
    )
    repeat_bayes = solve_single_leak_multistate_bayesian(
        solver,
        repeat_observed,
        sensors,
        repeat_demands,
        **bayesian_options,
    )

    return {
        "conditions": {
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "fixed_noise_std_m": float(noise_std_m),
            "demand_error_std_fraction": float(demand_error_std_fraction),
            "withdrawal_grid_lps": [float(value) for value in withdrawal_grid_lps],
            "magnitude_grid_lps": [float(value * 1000.0) for value in magnitude_grid],
            "uniform_node_prior": True,
            "uniform_discrete_magnitude_prior": True,
            "pipe_condition_uncertainty_included": False,
            "same_observations_and_action_for_both_locators": True,
            "action_selected_from_least_squares_shortlist": True,
            "truth_used_only_for_simulation_and_scoring": True,
        },
        "synthetic_truth": {"node": int(true_node), "leak_lps": float(leak_lps), "seed": int(seed)},
        "design": design,
        "least_squares": {
            "initial": _least_squares_summary(initial_ls, true_node),
            "repeat": _least_squares_summary(repeat_ls, true_node),
            "active": _least_squares_summary(active_ls, true_node),
        },
        "bayesian": {
            "initial": _bayesian_summary(initial_bayes, true_node),
            "repeat": _bayesian_summary(repeat_bayes, true_node),
            "active": _bayesian_summary(active_bayes, true_node),
        },
        "interpretation_limits": [
            "This is a finite-grid Bayesian classifier, not a reproduction of a literature implementation.",
            "The likelihood models measurement noise only; nominal demands and pipe parameters are treated as exact.",
            "The existing least-squares shortlist selects the intervention so the localisers receive identical evidence.",
            "Posterior probabilities are conditional on the synthetic model and declared priors; calibration is untested.",
        ],
    }


def _method_metrics(rows, locator, stage, network):
    estimates = [row[locator][stage] for row in rows]
    distances = [
        network_distance(network, estimate["top_node"], row["synthetic_truth"]["node"])
        for row, estimate in zip(rows, estimates, strict=True)
    ]
    return {
        "exact_pct": float(100.0 * np.mean([estimate["exact"] for estimate in estimates])),
        "top_three_pct": float(100.0 * np.mean([estimate["top_three"] for estimate in estimates])),
        "within_500m_pct": float(100.0 * np.mean(np.asarray(distances) <= 500.0)),
        "mean_distance_m": float(np.mean(distances)),
        "mean_true_node_rank": float(np.mean([estimate["true_node_rank"] for estimate in estimates])),
    }


def run_bayesian_withdrawal_validation(
    *,
    nodes=None,
    magnitudes_lps=(FOLLOWUP_LEAK_MAGNITUDES_LPS[1],),
    replicates_per_node=1,
    n_jobs=1,
    seed=20260915,
    include_trials=False,
    **case_options,
):
    """Run a compact all-node matched-data localiser comparison."""
    candidates = list(range(1, 45))
    truth_nodes = candidates if nodes is None else [int(node) for node in nodes]
    magnitudes = [float(value) for value in magnitudes_lps]
    if not truth_nodes or len(set(truth_nodes)) != len(truth_nodes) or any(node not in candidates for node in truth_nodes):
        raise ValueError("nodes must contain unique valid non-source nodes")
    if not magnitudes or any(not np.isfinite(value) or value <= 0.0 for value in magnitudes):
        raise ValueError("magnitudes_lps must contain positive finite values")
    if not isinstance(replicates_per_node, (int, np.integer)) or replicates_per_node < 1:
        raise ValueError("replicates_per_node must be a positive integer")
    cases = [
        (node, magnitude, replicate)
        for magnitude in magnitudes
        for node in truth_nodes
        for replicate in range(int(replicates_per_node))
    ]
    rows = Parallel(n_jobs=n_jobs)(
        delayed(run_bayesian_withdrawal_case)(
            true_node=node,
            leak_lps=magnitude,
            seed=_case_seed(seed, node, magnitude, replicate),
            **case_options,
        )
        for node, magnitude, replicate in cases
    )
    network = build_titahi_bay_network(demand_case=DEMAND_CASE_POPULATION_SCALED)
    methods = {
        f"{locator}_{stage}": _method_metrics(rows, locator, stage, network)
        for locator in ("least_squares", "bayesian")
        for stage in ("initial", "repeat", "active")
    }
    regimes = {}
    for magnitude in magnitudes:
        selected = [row for row in rows if row["synthetic_truth"]["leak_lps"] == magnitude]
        regime_methods = {
            f"{locator}_{stage}": _method_metrics(selected, locator, stage, network)
            for locator in ("least_squares", "bayesian")
            for stage in ("initial", "repeat", "active")
        }
        regimes[f"leak_{magnitude:g}_lps"] = {
            "leak_lps": magnitude,
            "cases": len(selected),
            "methods": regime_methods,
            "active_minus_repeat_exact_gain_pp": {
                locator: regime_methods[f"{locator}_active"]["exact_pct"]
                - regime_methods[f"{locator}_repeat"]["exact_pct"]
                for locator in ("least_squares", "bayesian")
            },
        }
    result = {
        "conditions": {
            "truth_nodes": len(truth_nodes),
            "magnitudes_lps": magnitudes,
            "replicates_per_node": int(replicates_per_node),
            "total_cases": len(rows),
            "same_observations_and_action_for_both_locators": True,
            "case_conditions": rows[0]["conditions"],
            "seed": int(seed),
            **case_options,
        },
        "methods": methods,
        "regimes": regimes,
        "active_minus_repeat_exact_gain_pp": {
            locator: methods[f"{locator}_active"]["exact_pct"]
            - methods[f"{locator}_repeat"]["exact_pct"]
            for locator in ("least_squares", "bayesian")
        },
        "interpretation_limits": rows[0]["interpretation_limits"],
    }
    if include_trials:
        result["trials"] = rows
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--true-node", type=int)
    parser.add_argument("--all-nodes", action="store_true")
    parser.add_argument("--leak-lps", type=float, default=FOLLOWUP_LEAK_MAGNITUDES_LPS[1])
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=20260915)
    args = parser.parse_args()
    if args.all_nodes:
        result = run_bayesian_withdrawal_validation(
            magnitudes_lps=(args.leak_lps,),
            n_jobs=args.n_jobs,
            seed=args.seed,
        )
    else:
        result = run_bayesian_withdrawal_case(
            true_node=10 if args.true_node is None else args.true_node,
            leak_lps=args.leak_lps,
            seed=args.seed,
        )
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))
