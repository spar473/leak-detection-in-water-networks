"""Focused passive sensor-placement comparison for a 0.005 L/s leak.

The experiment uses the population-scaled Titahi Bay demand case, a known
leak magnitude, and paired Gaussian noise.  It compares one temporary sensor
chosen to separate the closest shortlisted hypotheses with one placed exactly
at the current top-ranked candidate node.
"""

from __future__ import annotations

from collections import Counter

import numpy as np
from scipy.stats import chi2, ncx2

from .additional_testing import (
    COST_TIE_ATOL,
    closest_pair,
    hypothesis_costs,
    predict_heads,
    rank_nodes,
    select_passive_sensor,
)
from .evaluation import network_distance
from .forward import HydraulicSolver
from .titahi_bay import (
    DEMAND_CASE_POPULATION_SCALED,
    MEASUREMENT_NOISE_HALF_WIDTH_M,
    SENSOR_NODES,
    build_titahi_bay_network,
)

DEFAULT_LEAK_LPS = 0.005
DEFAULT_NOISE_STD_M = MEASUREMENT_NOISE_HALF_WIDTH_M / np.sqrt(3.0)
DEFAULT_FALSE_ALARM_PROBABILITY = 0.01
NOISE_FREE_HEAD_TOLERANCE_M = 1e-7
DEFAULT_THRESHOLD_MAGNITUDES_LPS = (
    0.005,
    0.0075,
    0.01,
    0.015,
    0.02,
    0.03,
    0.04,
    0.06,
    0.08,
    0.10,
    0.14,
    0.18,
    0.20,
    0.22,
    0.23,
    0.24,
    0.25,
    0.26,
    0.28,
    0.30,
    0.35,
    0.375,
    0.40,
    0.45,
    0.50,
    0.75,
    1.00,
)


def _clean_ranking(ranking, count=5):
    return [
        {key: value for key, value in row.items() if key != "hypothesis_index"}
        for row in ranking[:count]
    ]


def _ranking_detail(ranking, true_node, distances):
    true_cost = next(row["cost"] for row in ranking if row["node"] == true_node)
    tied_best = [row["node"] for row in ranking if row["cost"] <= ranking[0]["cost"] + COST_TIE_ATOL]
    return {
        "top_five": _clean_ranking(ranking),
        "true_node_rank": next(index + 1 for index, row in enumerate(ranking) if row["node"] == true_node),
        "true_node_rank_interval_with_numerical_ties": [
            1 + sum(row["cost"] < true_cost - COST_TIE_ATOL for row in ranking),
            sum(row["cost"] <= true_cost + COST_TIE_ATOL for row in ranking),
        ],
        "numerically_tied_best_nodes": sorted(tied_best),
        "mean_tied_best_distance_to_truth_m": float(np.mean([distances[node] for node in tied_best])),
    }


def _trial_metrics(ranking, true_node, distances, cost_tie_atol=COST_TIE_ATOL):
    best_cost = ranking[0]["cost"]
    tied_best = [row["node"] for row in ranking if row["cost"] <= best_cost + cost_tie_atol]
    true_cost = next(row["cost"] for row in ranking if row["node"] == true_node)
    lower_rank = 1 + sum(row["cost"] < true_cost - cost_tie_atol for row in ranking)
    exact_credit = 1.0 / len(tied_best) if true_node in tied_best else 0.0
    return {
        "fractional_exact": exact_credit,
        "unique_exact": float(tied_best == [true_node]),
        "true_node_top_three": float(lower_rank <= 3),
        "distance_m": float(np.mean([distances[node] for node in tied_best])),
    }


def _summarise_trials(rows, mask=None):
    selected = rows if mask is None else [row for row, keep in zip(rows, mask, strict=True) if keep]
    if not selected:
        return None
    distances = np.asarray([row["distance_m"] for row in selected])
    return {
        "trials": len(selected),
        "fractional_exact_pct": float(100.0 * np.mean([row["fractional_exact"] for row in selected])),
        "unique_exact_pct": float(100.0 * np.mean([row["unique_exact"] for row in selected])),
        "true_node_top_three_pct": float(100.0 * np.mean([row["true_node_top_three"] for row in selected])),
        "mean_distance_to_truth_m": float(np.mean(distances)),
        "median_distance_to_truth_m": float(np.median(distances)),
        "within_500m_pct": float(100.0 * np.mean(distances <= 500.0)),
    }


def _selection_summary(selected_nodes, initial_sensors):
    counts = Counter(selected_nodes)
    total = len(selected_nodes)
    return {
        "selected_sensor_counts": [
            {"node": node, "count": count, "pct": 100.0 * count / total}
            for node, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        ],
        "co_located_with_initial_sensor_pct": float(
            100.0 * np.mean([node in initial_sensors for node in selected_nodes])
        ),
    }


def _paired_distance_summary(left_rows, right_rows, mask=None):
    pairs = list(zip(left_rows, right_rows, strict=True))
    if mask is not None:
        pairs = [pair for pair, keep in zip(pairs, mask, strict=True) if keep]
    if not pairs:
        return None
    differences = np.asarray([left["distance_m"] - right["distance_m"] for left, right in pairs])
    exact_differences = np.asarray(
        [left["fractional_exact"] - right["fractional_exact"] for left, right in pairs]
    )
    tolerance = 1e-9
    return {
        "trials": len(pairs),
        "left_better_distance_pct": float(100.0 * np.mean(differences < -tolerance)),
        "same_distance_pct": float(100.0 * np.mean(np.abs(differences) <= tolerance)),
        "right_better_distance_pct": float(100.0 * np.mean(differences > tolerance)),
        "left_minus_right_mean_distance_m": float(np.mean(differences)),
        "left_minus_right_fractional_exact_percentage_points": float(100.0 * np.mean(exact_differences)),
    }


def run_low_flow_passive_comparison(
    *,
    true_node,
    replicates=1000,
    seed=7,
    leak_lps=DEFAULT_LEAK_LPS,
    false_alarm_probability=DEFAULT_FALSE_ALARM_PROBABILITY,
):
    """Compare two adaptive one-sensor rules under fixed low-flow conditions.

    The leak flow is treated as known during localisation, leaving 44 candidate
    node hypotheses.  The initial 12-sensor detection gate is reported both as
    theoretical power and as the realised pass rate.  Localisation is reported
    for all replicates and for the subset that passes that gate.
    """
    if not isinstance(true_node, (int, np.integer)) or not 1 <= true_node < 45:
        raise ValueError("true_node must be an integer from 1 to 44")
    if not isinstance(replicates, (int, np.integer)) or replicates <= 0:
        raise ValueError("replicates must be a positive integer")
    if not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    if not np.isfinite(leak_lps) or leak_lps <= 0:
        raise ValueError("leak_lps must be finite and positive")
    if not np.isfinite(false_alarm_probability) or not 0 < false_alarm_probability < 1:
        raise ValueError("false_alarm_probability must be between zero and one")

    network = build_titahi_bay_network(DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-8)
    sensors = list(SENSOR_NODES)
    candidates = list(range(1, network.num_nodes))
    leak_m3_s = leak_lps / 1000.0
    hypotheses = [(node, leak_m3_s) for node in candidates]
    predictions = predict_heads(solver, network.demands, hypotheses)
    true_heads = predict_heads(solver, network.demands, [(true_node, leak_m3_s)])[0]
    baseline = solver.solve(network.demands)
    if not baseline["converged"] and baseline["residual"] >= solver.tolerance:
        raise RuntimeError("Low-flow passive-test baseline hydraulic solve failed")

    threshold = float(chi2.ppf(1.0 - false_alarm_probability, len(sensors)))
    standardised_signal = (true_heads[sensors] - baseline["heads"][sensors]) / DEFAULT_NOISE_STD_M
    noncentrality = float(np.sum(standardised_signal**2))
    theoretical_power = float(ncx2.sf(threshold, len(sensors), noncentrality))
    distances = {node: network_distance(network, node, true_node) for node in candidates}

    metrics = {"initial_12": [], "pair_separation": [], "top_candidate": []}
    selected_nodes = {"pair_separation": [], "top_candidate": []}
    detected = []
    representative = None

    for replicate in range(replicates):
        rng = np.random.default_rng(np.random.SeedSequence([int(seed), replicate]))
        initial_observed = true_heads[sensors] + rng.normal(0.0, DEFAULT_NOISE_STD_M, len(sensors))
        initial_costs = hypothesis_costs(predictions[:, sensors], initial_observed, DEFAULT_NOISE_STD_M)
        initial_ranking = rank_nodes(hypotheses, initial_costs)
        shortlist = initial_ranking[:3]
        pair = closest_pair(
            predictions[:, sensors],
            [row["hypothesis_index"] for row in shortlist],
            DEFAULT_NOISE_STD_M,
        )
        available = [node for node in candidates if node not in sensors]
        pair_actions = select_passive_sensor(predictions[list(pair)], available, DEFAULT_NOISE_STD_M)
        pair_sensor = pair_actions[0]["node"]
        top_sensor = initial_ranking[0]["node"]
        selected_nodes["pair_separation"].append(pair_sensor)
        selected_nodes["top_candidate"].append(top_sensor)

        initial_residual = (initial_observed - baseline["heads"][sensors]) / DEFAULT_NOISE_STD_M
        statistic = float(np.sum(initial_residual**2))
        detected.append(statistic > threshold)
        metrics["initial_12"].append(_trial_metrics(initial_ranking, true_node, distances))

        extra_noise = rng.normal(0.0, DEFAULT_NOISE_STD_M, network.num_nodes)
        follow_up_rankings = {}
        for strategy, node in (("pair_separation", pair_sensor), ("top_candidate", top_sensor)):
            extra_observed = np.asarray([true_heads[node] + extra_noise[node]])
            extra_costs = hypothesis_costs(
                predictions[:, [node]], extra_observed, DEFAULT_NOISE_STD_M
            )
            ranking = rank_nodes(hypotheses, initial_costs + extra_costs)
            follow_up_rankings[strategy] = ranking
            metrics[strategy].append(_trial_metrics(ranking, true_node, distances))

        if representative is None:
            pair_hypotheses = [hypotheses[index] for index in pair]
            representative = {
                "replicate": replicate,
                "detection_statistic": statistic,
                "detection_passed": detected[-1],
                "initial": _ranking_detail(initial_ranking, true_node, distances),
                "design_shortlist_nodes": [row["node"] for row in shortlist],
                "target_pair": [
                    {"node": node, "magnitude_lps": magnitude * 1000.0}
                    for node, magnitude in pair_hypotheses
                ],
                "pair_separation": {
                    "selected_sensor_node": pair_sensor,
                    "predicted_pair_separation_noise_units": pair_actions[0][
                        "separation_noise_units"
                    ],
                    "after": _ranking_detail(
                        follow_up_rankings["pair_separation"], true_node, distances
                    ),
                },
                "top_candidate": {
                    "selected_sensor_node": top_sensor,
                    "co_located_with_initial_sensor": top_sensor in sensors,
                    "after": _ranking_detail(
                        follow_up_rankings["top_candidate"], true_node, distances
                    ),
                },
            }

    detected_count = sum(detected)
    strategies = {}
    for name, rows in metrics.items():
        strategies[name] = {
            "all_trials": _summarise_trials(rows),
            "detected_only": _summarise_trials(rows, detected),
        }
        if name in selected_nodes:
            strategies[name].update(_selection_summary(selected_nodes[name], sensors))

    comparison = {
        "pair_separation_minus_initial_12": {
            "all_trials": _paired_distance_summary(metrics["pair_separation"], metrics["initial_12"]),
            "detected_only": _paired_distance_summary(
                metrics["pair_separation"], metrics["initial_12"], detected
            ),
        },
        "top_candidate_minus_initial_12": {
            "all_trials": _paired_distance_summary(metrics["top_candidate"], metrics["initial_12"]),
            "detected_only": _paired_distance_summary(
                metrics["top_candidate"], metrics["initial_12"], detected
            ),
        },
        "pair_separation_minus_top_candidate": {
            "all_trials": _paired_distance_summary(
                metrics["pair_separation"], metrics["top_candidate"]
            ),
            "detected_only": _paired_distance_summary(
                metrics["pair_separation"], metrics["top_candidate"], detected
            ),
        }
    }

    return {
        "experiment": "paired adaptive passive placement at one low-flow leak node",
        "conditions": {
            "synthetic_only": True,
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "nominal_dma_demand_lps": float(1000.0 * np.sum(network.demands[1:])),
            "true_node": int(true_node),
            "known_leak_magnitude_lps": float(leak_lps),
            "candidate_nodes": candidates,
            "initial_sensor_nodes": sensors,
            "replicates": int(replicates),
            "seed": int(seed),
            "noise_distribution": "independent Gaussian",
            "fixed_noise_std_m": float(DEFAULT_NOISE_STD_M),
            "noise_basis": "variance-equivalent to uniform pressure error on [-0.025, 0.025] m",
            "paired_noise": True,
            "model_error_included": False,
            "false_alarm_probability": float(false_alarm_probability),
            "detection_gate_uses_initial_12_sensors_only": True,
            "top_candidate_rule": "place an independent temporary measurement exactly at the initial top-ranked node",
            "pair_separation_rule": (
                "among nodes without an initial sensor, maximise the predicted separation of the closest pair "
                "in the initial top-three shortlist"
            ),
            "numerical_cost_tie_atol": COST_TIE_ATOL,
        },
        "detection": {
            "chi_square_threshold": threshold,
            "signal_noncentrality": noncentrality,
            "theoretical_power_pct": 100.0 * theoretical_power,
            "realised_passes": detected_count,
            "realised_power_pct": 100.0 * detected_count / replicates,
        },
        "strategies": strategies,
        "paired_comparison": comparison,
        "representative_first_replicate": representative,
        "interpretation_limits": [
            "This is a synthetic exact-model test at one true node, not field validation.",
            "The known 0.005 L/s magnitude isolates node localisation from leak-size estimation.",
            "Detected-only results condition on a gate computed before either temporary sensor is added.",
            "A top-candidate sensor may be co-located with an initial sensor and is treated as an independent reading.",
            "The variance-equivalent Gaussian noise is a modelling translation of the cited uniform error interval.",
        ],
    }


def _smallest_budget(curve, predicate):
    return next((row["additional_sensors"] for row in curve if predicate(row)), None)


def run_network_sensor_budget(
    *,
    replicates_per_node=100,
    max_additional_sensors=None,
    seed=7,
    leak_lps=DEFAULT_LEAK_LPS,
    top_three_target=0.80,
    within_500m_target=0.80,
    required_node_coverage=0.80,
    false_alarm_probability=DEFAULT_FALSE_ALARM_PROBABILITY,
):
    """Estimate an all-node curve for sequential temporary-sensor additions.

    Each trial starts from the same 12 permanent sensors. At each step, the
    method reranks all 44 fixed-magnitude node hypotheses, identifies the
    closest pair in the current top-three shortlist, and adds the unused sensor
    location with the largest predicted difference for that pair. No temporary
    sensor can duplicate a permanent or previously added sensor.
    """
    if not isinstance(replicates_per_node, (int, np.integer)) or replicates_per_node <= 0:
        raise ValueError("replicates_per_node must be a positive integer")
    if not isinstance(seed, (int, np.integer)) or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    if not np.isfinite(leak_lps) or leak_lps <= 0:
        raise ValueError("leak_lps must be finite and positive")
    for value, name in (
        (top_three_target, "top_three_target"),
        (within_500m_target, "within_500m_target"),
        (required_node_coverage, "required_node_coverage"),
    ):
        if not np.isfinite(value) or not 0 < value <= 1:
            raise ValueError(f"{name} must be between zero and one")
    if not np.isfinite(false_alarm_probability) or not 0 < false_alarm_probability < 1:
        raise ValueError("false_alarm_probability must be between zero and one")

    network = build_titahi_bay_network(DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-8)
    sensors = list(SENSOR_NODES)
    candidates = list(range(1, network.num_nodes))
    available_initially = [node for node in candidates if node not in sensors]
    if max_additional_sensors is None:
        max_additional_sensors = len(available_initially)
    if (
        not isinstance(max_additional_sensors, (int, np.integer))
        or not 0 <= max_additional_sensors <= len(available_initially)
    ):
        raise ValueError(
            f"max_additional_sensors must be an integer from 0 to {len(available_initially)}"
        )

    leak_m3_s = leak_lps / 1000.0
    hypotheses = [(node, leak_m3_s) for node in candidates]
    predictions = predict_heads(solver, network.demands, hypotheses)
    baseline = solver.solve(network.demands)
    if not baseline["converged"] and baseline["residual"] >= solver.tolerance:
        raise RuntimeError("Network sensor-budget baseline hydraulic solve failed")

    distance_matrix = {
        true_node: {
            estimate_node: network_distance(network, estimate_node, true_node)
            for estimate_node in candidates
        }
        for true_node in candidates
    }
    threshold = float(chi2.ppf(1.0 - false_alarm_probability, len(sensors)))
    standardised_signals = (
        predictions[:, sensors] - baseline["heads"][sensors]
    ) / DEFAULT_NOISE_STD_M
    noncentralities = np.sum(standardised_signals**2, axis=1)
    theoretical_powers = ncx2.sf(threshold, len(sensors), noncentralities)

    budget_rows = [[] for _ in range(max_additional_sensors + 1)]
    selection_counts = [Counter() for _ in range(max_additional_sensors)]
    detection_by_node = {node: [] for node in candidates}

    for truth_index, true_node in enumerate(candidates):
        true_heads = predictions[truth_index]
        for replicate in range(replicates_per_node):
            rng = np.random.default_rng(
                np.random.SeedSequence([int(seed), int(true_node), replicate])
            )
            noise = rng.normal(0.0, DEFAULT_NOISE_STD_M, network.num_nodes)
            observed = true_heads[sensors] + noise[sensors]
            costs = hypothesis_costs(predictions[:, sensors], observed, DEFAULT_NOISE_STD_M)
            ranking = rank_nodes(hypotheses, costs)
            initial_residual = (observed - baseline["heads"][sensors]) / DEFAULT_NOISE_STD_M
            detected = bool(np.sum(initial_residual**2) > threshold)
            detection_by_node[true_node].append(detected)
            initial_metrics = _trial_metrics(ranking, true_node, distance_matrix[true_node])
            budget_rows[0].append({**initial_metrics, "true_node": true_node, "detected": detected})
            available = available_initially.copy()
            measurement_nodes = sensors.copy()

            for step in range(max_additional_sensors):
                shortlist = ranking[:3]
                pair = closest_pair(
                    predictions[:, measurement_nodes],
                    [row["hypothesis_index"] for row in shortlist],
                    DEFAULT_NOISE_STD_M,
                )
                actions = select_passive_sensor(predictions[list(pair)], available, DEFAULT_NOISE_STD_M)
                selected_node = actions[0]["node"]
                selection_counts[step][selected_node] += 1
                available.remove(selected_node)
                measurement_nodes.append(selected_node)
                extra_observed = np.asarray([true_heads[selected_node] + noise[selected_node]])
                costs = costs + hypothesis_costs(
                    predictions[:, [selected_node]], extra_observed, DEFAULT_NOISE_STD_M
                )
                ranking = rank_nodes(hypotheses, costs)
                trial = _trial_metrics(ranking, true_node, distance_matrix[true_node])
                budget_rows[step + 1].append(
                    {**trial, "true_node": true_node, "detected": detected}
                )

    curve = []
    for budget, rows in enumerate(budget_rows):
        all_summary = _summarise_trials(rows)
        detected_mask = [row["detected"] for row in rows]
        detected_summary = _summarise_trials(rows, detected_mask)
        per_node = {}
        nodes_meeting = []
        for node in candidates:
            node_rows = [row for row in rows if row["true_node"] == node]
            node_summary = _summarise_trials(node_rows)
            per_node[node] = node_summary
            if (
                node_summary["true_node_top_three_pct"] >= 100.0 * top_three_target
                and node_summary["within_500m_pct"] >= 100.0 * within_500m_target
            ):
                nodes_meeting.append(node)
        hardest_top_three = sorted(
            candidates,
            key=lambda node: (per_node[node]["true_node_top_three_pct"], node),
        )[:5]
        hardest_within_500m = sorted(
            candidates,
            key=lambda node: (per_node[node]["within_500m_pct"], node),
        )[:5]
        curve.append(
            {
                "additional_sensors": budget,
                "total_sensors": len(sensors) + budget,
                "all_trials": all_summary,
                "detected_only": detected_summary,
                "nodes_meeting_both_localisation_targets": nodes_meeting,
                "node_coverage_pct": 100.0 * len(nodes_meeting) / len(candidates),
                "hardest_five_nodes_by_top_three": [
                    {
                        "node": node,
                        "top_three_pct": per_node[node]["true_node_top_three_pct"],
                    }
                    for node in hardest_top_three
                ],
                "hardest_five_nodes_by_within_500m": [
                    {"node": node, "within_500m_pct": per_node[node]["within_500m_pct"]}
                    for node in hardest_within_500m
                ],
            }
        )

    pooled_budget = _smallest_budget(
        curve,
        lambda row: (
            row["all_trials"]["true_node_top_three_pct"] >= 100.0 * top_three_target
            and row["all_trials"]["within_500m_pct"] >= 100.0 * within_500m_target
        ),
    )
    coverage_budget = _smallest_budget(
        curve,
        lambda row: row["node_coverage_pct"] >= 100.0 * required_node_coverage,
    )
    all_nodes_budget = _smallest_budget(curve, lambda row: row["node_coverage_pct"] == 100.0)
    detection_rates = {
        node: 100.0 * np.mean(outcomes) for node, outcomes in detection_by_node.items()
    }
    selection_by_step = [
        {
            "additional_sensor_number": step + 1,
            "counts": [
                {"node": node, "count": count, "pct": 100.0 * count / (44 * replicates_per_node)}
                for node, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))
            ],
        }
        for step, counter in enumerate(selection_counts)
    ]

    return {
        "experiment": "all-node sequential passive sensor-budget curve",
        "conditions": {
            "synthetic_only": True,
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "nominal_dma_demand_lps": float(1000.0 * np.sum(network.demands[1:])),
            "truth_nodes": candidates,
            "known_leak_magnitude_lps": float(leak_lps),
            "initial_sensor_nodes": sensors,
            "available_temporary_sensor_nodes": available_initially,
            "replicates_per_node": int(replicates_per_node),
            "total_trials_per_budget": 44 * int(replicates_per_node),
            "maximum_additional_sensors": int(max_additional_sensors),
            "seed": int(seed),
            "fixed_noise_std_m": float(DEFAULT_NOISE_STD_M),
            "noise_distribution": "independent Gaussian",
            "noise_basis": "variance-equivalent to uniform pressure error on [-0.025, 0.025] m",
            "temporary_sensor_co_location_allowed": False,
            "model_error_included": False,
            "selection_uses_truth": False,
            "selection_rule": (
                "sequentially maximise predicted separation of the closest pair in the current top-three"
            ),
            "false_alarm_probability": float(false_alarm_probability),
            "detection_gate_uses_initial_12_sensors_only": True,
        },
        "good_localisation_definition": {
            "pooled_top_three_target_pct": 100.0 * top_three_target,
            "pooled_within_500m_target_pct": 100.0 * within_500m_target,
            "required_truth_node_coverage_pct": 100.0 * required_node_coverage,
            "note": "Targets apply to all noise trials because passive placement starts after a leak is suspected.",
        },
        "detection_before_temporary_placement": {
            "chi_square_threshold": threshold,
            "mean_theoretical_power_pct": float(100.0 * np.mean(theoretical_powers)),
            "median_theoretical_power_pct": float(100.0 * np.median(theoretical_powers)),
            "minimum_theoretical_power_pct": float(100.0 * np.min(theoretical_powers)),
            "maximum_theoretical_power_pct": float(100.0 * np.max(theoretical_powers)),
            "nodes_with_at_least_95pct_theoretical_power_pct": float(
                100.0 * np.mean(theoretical_powers >= 0.95)
            ),
            "realised_power_pct": float(np.mean(list(detection_rates.values()))),
            "hardest_five_nodes_realised": [
                {"node": node, "detection_power_pct": detection_rates[node]}
                for node in sorted(candidates, key=lambda node: (detection_rates[node], node))[:5]
            ],
        },
        "sensor_budget_curve": curve,
        "target_results": {
            "smallest_budget_meeting_both_pooled_localisation_targets": pooled_budget,
            "smallest_budget_where_required_fraction_of_nodes_each_meet_both_targets": coverage_budget,
            "smallest_budget_where_every_node_meets_both_targets": all_nodes_budget,
        },
        "selection_counts_by_step": selection_by_step,
        "interpretation_limits": [
            "This is an exact-model synthetic result, not a field sensor-count requirement.",
            "All 44 leak nodes receive equal weight; this is not a probability model for where leaks occur.",
            "The known leak magnitude isolates location discrimination from leak-size estimation.",
            "The initial detection gate is not recalibrated after adaptive sensor selection.",
            "Only one independent steady-state reading is taken at each temporary sensor.",
            "Sensor access, installation constraints, demand error, model error, bias, and transients are excluded.",
        ],
    }


def run_noise_free_sensor_budget(
    *,
    max_additional_sensors=None,
    leak_lps=DEFAULT_LEAK_LPS,
    top_three_target=0.80,
    within_500m_target=0.80,
    required_node_coverage=0.80,
):
    """Run the all-node sensor-budget curve without measurement noise.

    This deterministic control uses raw squared head residuals. Candidate
    predictions whose RMS discrepancy is within the declared hydraulic
    numerical tolerance are treated as indistinguishable.
    """
    if not np.isfinite(leak_lps) or leak_lps <= 0:
        raise ValueError("leak_lps must be finite and positive")
    for value, name in (
        (top_three_target, "top_three_target"),
        (within_500m_target, "within_500m_target"),
        (required_node_coverage, "required_node_coverage"),
    ):
        if not np.isfinite(value) or not 0 < value <= 1:
            raise ValueError(f"{name} must be between zero and one")

    network = build_titahi_bay_network(DEMAND_CASE_POPULATION_SCALED)
    solver = HydraulicSolver(network, tolerance=1e-8)
    sensors = list(SENSOR_NODES)
    candidates = list(range(1, network.num_nodes))
    available_initially = [node for node in candidates if node not in sensors]
    if max_additional_sensors is None:
        max_additional_sensors = len(available_initially)
    if (
        not isinstance(max_additional_sensors, (int, np.integer))
        or not 0 <= max_additional_sensors <= len(available_initially)
    ):
        raise ValueError(
            f"max_additional_sensors must be an integer from 0 to {len(available_initially)}"
        )

    leak_m3_s = leak_lps / 1000.0
    hypotheses = [(node, leak_m3_s) for node in candidates]
    predictions = predict_heads(solver, network.demands, hypotheses)
    baseline = solver.solve(network.demands)
    if not baseline["converged"] and baseline["residual"] >= solver.tolerance:
        raise RuntimeError("Noise-free sensor-budget baseline hydraulic solve failed")
    distance_matrix = {
        true_node: {
            estimate_node: network_distance(network, estimate_node, true_node)
            for estimate_node in candidates
        }
        for true_node in candidates
    }

    budget_rows = [[] for _ in range(max_additional_sensors + 1)]
    selection_counts = [Counter() for _ in range(max_additional_sensors)]
    detectable_nodes = []
    for truth_index, true_node in enumerate(candidates):
        true_heads = predictions[truth_index]
        if np.max(np.abs(true_heads[sensors] - baseline["heads"][sensors])) > NOISE_FREE_HEAD_TOLERANCE_M:
            detectable_nodes.append(true_node)
        measurement_nodes = sensors.copy()
        available = available_initially.copy()
        costs = np.sum((predictions[:, measurement_nodes] - true_heads[measurement_nodes]) ** 2, axis=1)
        ranking = rank_nodes(hypotheses, costs)
        tie_atol = len(measurement_nodes) * NOISE_FREE_HEAD_TOLERANCE_M**2
        metrics = _trial_metrics(ranking, true_node, distance_matrix[true_node], tie_atol)
        tied_best = [row["node"] for row in ranking if row["cost"] <= ranking[0]["cost"] + tie_atol]
        budget_rows[0].append({**metrics, "true_node": true_node, "tied_best_nodes": tied_best})

        for step in range(max_additional_sensors):
            shortlist = ranking[:3]
            pair = closest_pair(
                predictions[:, measurement_nodes],
                [row["hypothesis_index"] for row in shortlist],
                1.0,
            )
            actions = select_passive_sensor(predictions[list(pair)], available, 1.0)
            selected_node = actions[0]["node"]
            selection_counts[step][selected_node] += 1
            available.remove(selected_node)
            measurement_nodes.append(selected_node)
            costs = costs + np.sum(
                (predictions[:, [selected_node]] - true_heads[[selected_node]]) ** 2,
                axis=1,
            )
            ranking = rank_nodes(hypotheses, costs)
            tie_atol = len(measurement_nodes) * NOISE_FREE_HEAD_TOLERANCE_M**2
            metrics = _trial_metrics(ranking, true_node, distance_matrix[true_node], tie_atol)
            tied_best = [
                row["node"] for row in ranking if row["cost"] <= ranking[0]["cost"] + tie_atol
            ]
            budget_rows[step + 1].append(
                {**metrics, "true_node": true_node, "tied_best_nodes": tied_best}
            )

    curve = []
    for budget, rows in enumerate(budget_rows):
        summary = _summarise_trials(rows)
        per_node = {node: next(row for row in rows if row["true_node"] == node) for node in candidates}
        nodes_meeting = [
            node
            for node in candidates
            if per_node[node]["true_node_top_three"] >= top_three_target
            and per_node[node]["distance_m"] <= 500.0
        ]
        curve.append(
            {
                "additional_sensors": budget,
                "total_sensors": len(sensors) + budget,
                "all_nodes": summary,
                "nodes_meeting_both_localisation_targets": nodes_meeting,
                "node_coverage_pct": 100.0 * len(nodes_meeting) / len(candidates),
                "nodes_not_in_top_three": [
                    node for node in candidates if not per_node[node]["true_node_top_three"]
                ],
                "nodes_more_than_500m_from_truth": [
                    node for node in candidates if per_node[node]["distance_m"] > 500.0
                ],
                "numerically_ambiguous_truth_nodes": [
                    {
                        "true_node": node,
                        "tied_best_nodes": per_node[node]["tied_best_nodes"],
                    }
                    for node in candidates
                    if len(per_node[node]["tied_best_nodes"]) > 1
                ],
            }
        )

    pooled_budget = _smallest_budget(
        curve,
        lambda row: (
            row["all_nodes"]["true_node_top_three_pct"] >= 100.0 * top_three_target
            and row["all_nodes"]["within_500m_pct"] >= 100.0 * within_500m_target
        ),
    )
    coverage_budget = _smallest_budget(
        curve,
        lambda row: row["node_coverage_pct"] >= 100.0 * required_node_coverage,
    )
    all_nodes_budget = _smallest_budget(curve, lambda row: row["node_coverage_pct"] == 100.0)

    return {
        "experiment": "all-node noise-free sequential passive sensor-budget control",
        "conditions": {
            "synthetic_only": True,
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "truth_nodes": candidates,
            "known_leak_magnitude_lps": float(leak_lps),
            "measurement_noise_std_m": 0.0,
            "hydraulic_head_tolerance_m": NOISE_FREE_HEAD_TOLERANCE_M,
            "initial_sensor_nodes": sensors,
            "available_temporary_sensor_nodes": available_initially,
            "maximum_additional_sensors": int(max_additional_sensors),
            "temporary_sensor_co_location_allowed": False,
            "selection_uses_truth": False,
            "selection_rule": (
                "sequentially maximise predicted separation of the closest pair in the current top-three"
            ),
            "model_error_included": False,
        },
        "ideal_detection": {
            "criterion": "maximum absolute initial-sensor head change exceeds hydraulic tolerance",
            "detectable_nodes": detectable_nodes,
            "detectable_node_pct": 100.0 * len(detectable_nodes) / len(candidates),
        },
        "good_localisation_definition": {
            "pooled_top_three_target_pct": 100.0 * top_three_target,
            "pooled_within_500m_target_pct": 100.0 * within_500m_target,
            "required_truth_node_coverage_pct": 100.0 * required_node_coverage,
        },
        "sensor_budget_curve": curve,
        "target_results": {
            "smallest_budget_meeting_both_pooled_localisation_targets": pooled_budget,
            "smallest_budget_where_required_fraction_of_nodes_each_meet_both_targets": coverage_budget,
            "smallest_budget_where_every_node_meets_both_targets": all_nodes_budget,
        },
        "selection_counts_by_step": [
            {
                "additional_sensor_number": step + 1,
                "counts": [
                    {"node": node, "count": count, "pct": 100.0 * count / len(candidates)}
                    for node, count in sorted(counter.items(), key=lambda item: (-item[1], item[0]))
                ],
            }
            for step, counter in enumerate(selection_counts)
        ],
        "interpretation_limits": [
            "This is a structural exact-model control, not a physically noise-free field claim.",
            "Head differences below the declared numerical tolerance are treated as indistinguishable.",
            "The leak magnitude is known and one steady state is used.",
        ],
    }


def _smallest_sustained_passing(rows, key):
    return next(
        (
            row["leak_lps"]
            for index, row in enumerate(rows)
            if row[key] and all(later[key] for later in rows[index:])
        ),
        None,
    )


def run_leak_threshold_for_sensor_budget(
    *,
    additional_sensors=5,
    magnitudes_lps=DEFAULT_THRESHOLD_MAGNITUDES_LPS,
    replicates_per_node=100,
    seed=7,
    top_three_target=0.80,
    within_500m_target=0.80,
    required_node_coverage=0.80,
    exact_target=0.80,
):
    """Search a tested magnitude grid for localisation with a fixed sensor budget."""
    if not isinstance(additional_sensors, (int, np.integer)) or not 0 <= additional_sensors <= 32:
        raise ValueError("additional_sensors must be an integer from 0 to 32")
    magnitudes_lps = tuple(float(value) for value in magnitudes_lps)
    if not magnitudes_lps or any(not np.isfinite(value) or value <= 0 for value in magnitudes_lps):
        raise ValueError("magnitudes_lps must contain finite positive values")
    if any(left >= right for left, right in zip(magnitudes_lps, magnitudes_lps[1:], strict=False)):
        raise ValueError("magnitudes_lps must be strictly ascending")
    if not np.isfinite(exact_target) or not 0 < exact_target <= 1:
        raise ValueError("exact_target must be between zero and one")

    rows = []
    for magnitude_lps in magnitudes_lps:
        result = run_network_sensor_budget(
            replicates_per_node=replicates_per_node,
            max_additional_sensors=additional_sensors,
            seed=seed,
            leak_lps=magnitude_lps,
            top_three_target=top_three_target,
            within_500m_target=within_500m_target,
            required_node_coverage=required_node_coverage,
        )
        initial = result["sensor_budget_curve"][0]["all_trials"]
        after = result["sensor_budget_curve"][-1]["all_trials"]
        node_coverage_pct = result["sensor_budget_curve"][-1]["node_coverage_pct"]
        pooled_pass = (
            after["true_node_top_three_pct"] >= 100.0 * top_three_target
            and after["within_500m_pct"] >= 100.0 * within_500m_target
        )
        node_coverage_pass = node_coverage_pct >= 100.0 * required_node_coverage
        exact_pass = after["fractional_exact_pct"] >= 100.0 * exact_target
        rows.append(
            {
                "leak_lps": magnitude_lps,
                "initial_12": initial,
                "after_sensor_budget": after,
                "node_coverage_pct": node_coverage_pct,
                "pooled_localisation_target_passed": pooled_pass,
                "node_coverage_target_passed": node_coverage_pass,
                "exact_target_passed": exact_pass,
                "initial_detection_mean_theoretical_power_pct": result[
                    "detection_before_temporary_placement"
                ]["mean_theoretical_power_pct"],
                "initial_detection_minimum_theoretical_power_pct": result[
                    "detection_before_temporary_placement"
                ]["minimum_theoretical_power_pct"],
            }
        )

    return {
        "experiment": "leak-magnitude threshold search for a fixed adaptive sensor budget",
        "conditions": {
            "synthetic_only": True,
            "demand_case": DEMAND_CASE_POPULATION_SCALED,
            "truth_nodes": list(range(1, 45)),
            "additional_sensors": int(additional_sensors),
            "replicates_per_node": int(replicates_per_node),
            "trials_per_magnitude": 44 * int(replicates_per_node),
            "seed": int(seed),
            "fixed_noise_std_m": float(DEFAULT_NOISE_STD_M),
            "temporary_sensor_co_location_allowed": False,
            "known_magnitude_used_in_each_localisation_catalogue": True,
            "selection_rule": (
                "sequentially maximise predicted separation of the closest pair in the current top-three"
            ),
        },
        "good_localisation_definition": {
            "pooled_top_three_target_pct": 100.0 * top_three_target,
            "pooled_within_500m_target_pct": 100.0 * within_500m_target,
            "required_truth_node_coverage_pct": 100.0 * required_node_coverage,
            "pooled_fractional_exact_reference_target_pct": 100.0 * exact_target,
        },
        "by_magnitude_ascending": rows,
        "tested_grid_thresholds": {
            "smallest_tested_magnitude_meeting_pooled_targets_lps": next(
                (row["leak_lps"] for row in rows if row["pooled_localisation_target_passed"]),
                None,
            ),
            "smallest_tested_magnitude_sustaining_pooled_targets_lps": _smallest_sustained_passing(
                rows, "pooled_localisation_target_passed"
            ),
            "smallest_tested_magnitude_meeting_node_coverage_target_lps": next(
                (row["leak_lps"] for row in rows if row["node_coverage_target_passed"]),
                None,
            ),
            "smallest_tested_magnitude_sustaining_node_coverage_target_lps": (
                _smallest_sustained_passing(rows, "node_coverage_target_passed")
            ),
            "smallest_tested_magnitude_meeting_exact_reference_target_lps": next(
                (row["leak_lps"] for row in rows if row["exact_target_passed"]),
                None,
            ),
            "smallest_tested_magnitude_sustaining_exact_reference_target_lps": (
                _smallest_sustained_passing(rows, "exact_target_passed")
            ),
        },
        "interpretation_limits": [
            "The informative boundary is the smallest successful leak, not the largest leak.",
            "Thresholds are limited to the tested magnitude grid and are not interpolated field limits.",
            "The exact-node target is a reference metric, not part of the top-three/500 m good-area definition.",
            "The leak magnitude is supplied to localisation; magnitude-estimation error is excluded.",
            "Results use an exact hydraulic model and one independent steady-state reading per sensor.",
            "Operational pressure constraints are not represented by the relative-head model.",
        ],
    }
