"""Deterministic 45-node Titahi Bay localisation experiment.

The compact network constants are derived from the synthetic, GIS-contextual
``titahi_bay_gloaming_hill_n45_sensors12`` case on the Regression branch
(seed 20260606). Geometry is realistic context; sensors and leaks are synthetic.
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from .evaluation import calibrate_top_k, calibrated_candidate_set, linearised_update, network_distance, rank_candidates
from .forward import HydraulicSolver, SensitivityAnalyzer, WaterNetwork
from .inverse import LassoSolver, RidgeSolver
from .inverse.nonlinear import bootstrap_single_leak_uncertainty, solve_single_leak_nonlinear

SOURCE_INDEX = 0
SENSOR_NODES = (2, 4, 8, 9, 19, 20, 26, 28, 35, 36, 37, 43)
LEAK_NODES = tuple(range(1, 45))
DEMAND_CASE_ORIGINAL = "original"
DEMAND_CASE_POPULATION_SCALED = "population_scaled"
TITAHI_BAY_2023_CENSUS_POPULATION = 6_453
REGIONAL_RESIDENTIAL_USE_L_PER_PERSON_DAY = 220.0
POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS = (
    TITAHI_BAY_2023_CENSUS_POPULATION * REGIONAL_RESIDENTIAL_USE_L_PER_PERSON_DAY / 86400.0
)
# Use system-relative leak sizes for the headline follow-up comparison.  The
# former 0.003--0.0075 L/s grid remains available in the focused low-flow tests.
FOLLOWUP_LEAK_FRACTIONS_OF_DMA_DEMAND = (0.01, 0.02, 0.03)
FOLLOWUP_LEAK_MAGNITUDES_LPS = tuple(
    fraction * POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS
    for fraction in FOLLOWUP_LEAK_FRACTIONS_OF_DMA_DEMAND
)
RECORDED_EVENT_NODE = 27
RECORDED_EVENT_MAGNITUDE = 8e-5
LEAK_MAGNITUDES = (1.8e-5, 7e-5, 1.4e-4)
DEMAND_ERROR_STD_FRACTION = 0.10
MEASUREMENT_NOISE_HALF_WIDTH_M = 0.025
NONLINEAR_MAGNITUDE_BOUNDS = (0.0, 2e-4)
POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS = (
    0.0,
    0.04 * POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS / 1000.0,
)
SMALL_AREA_RADIUS_M = 500.0

# Hourly means of the first 24 hours of BattLeDIM's five-minute
# ``P-Residential`` pattern.  The experiment normalises these values to mean
# one before applying them to Titahi Bay, so the original average demands are
# preserved.
LTOWN_RESIDENTIAL_DAY_HOURLY = (
    0.6442,
    0.4039,
    0.2496,
    0.1757,
    0.1521,
    0.2893,
    0.9302,
    1.3961,
    1.4692,
    1.4763,
    1.4528,
    1.4235,
    1.3923,
    1.3609,
    1.2783,
    1.1434,
    1.1342,
    1.1899,
    1.2470,
    1.2946,
    1.3178,
    1.3226,
    1.1141,
    0.9047,
)

DEMANDS = (
    -0.000699228, 2.4937e-05, 2.7067e-05, 1.2127e-05, 1.3177e-05, 8.549e-06, 1.8251e-05,
    1.3483e-05, 1.2534e-05, 2.9158e-05, 3.0004e-05, 9.57e-06, 1.4553e-05, 1.3083e-05,
    1.066e-05, 1.2832e-05, 1.9068e-05, 1.2834e-05, 8e-06, 1.3425e-05, 1.4294e-05,
    2.2484e-05, 1.1834e-05, 1.5378e-05, 1.1884e-05, 1.0221e-05, 1.2446e-05, 1.9521e-05,
    1.8129e-05, 5.3578e-05, 1.3734e-05, 5.18e-06, 1.6376e-05, 1.2385e-05, 9.861e-06,
    7.828e-06, 2.1476e-05, 1.5391e-05, 1.6124e-05, 1.0957e-05, 1.8925e-05, 1.4809e-05,
    1.0585e-05, 1.2165e-05, 2.035e-05,
)


def population_scaled_titahi_bay_demands(
    population=TITAHI_BAY_2023_CENSUS_POPULATION,
    residential_use_l_per_person_day=REGIONAL_RESIDENTIAL_USE_L_PER_PERSON_DAY,
):
    """Scale the original spatial allocation to a population-based daily total.

    The defaults combine the 2023 Titahi Bay census population with Porirua
    City's public 220 L/person/day regional-use reference. The relative demand
    assigned to every non-source node remains unchanged, so this is a
    population-scaled synthetic allocation rather than calibrated nodal demand.
    """
    population = float(population)
    residential_use_l_per_person_day = float(residential_use_l_per_person_day)
    if not np.isfinite(population) or population <= 0.0:
        raise ValueError("population must be finite and positive")
    if not np.isfinite(residential_use_l_per_person_day) or residential_use_l_per_person_day <= 0.0:
        raise ValueError("residential_use_l_per_person_day must be finite and positive")

    demands = np.asarray(DEMANDS, dtype=float).copy()
    target_total_m3_s = population * residential_use_l_per_person_day / (1000.0 * 86400.0)
    original_total_m3_s = float(np.sum(demands[1:]))
    demands[1:] *= target_total_m3_s / original_total_m3_s
    demands[SOURCE_INDEX] = -float(np.sum(demands[1:]))
    return demands


def titahi_bay_demands(demand_case=DEMAND_CASE_ORIGINAL):
    """Return a fresh Titahi Bay demand vector for the requested case."""
    if demand_case == DEMAND_CASE_ORIGINAL:
        return np.asarray(DEMANDS, dtype=float).copy()
    if demand_case == DEMAND_CASE_POPULATION_SCALED:
        return population_scaled_titahi_bay_demands()
    raise ValueError(
        f"unknown demand_case {demand_case!r}; expected "
        f"{DEMAND_CASE_ORIGINAL!r} or {DEMAND_CASE_POPULATION_SCALED!r}"
    )

EDGES = (
    (0, 17), (5, 11), (6, 2), (6, 11), (9, 7), (9, 14), (10, 4), (10, 6), (11, 2), (12, 8),
    (12, 13), (0, 21), (12, 16), (14, 21), (17, 21), (17, 23), (17, 26), (18, 15), (18, 25),
    (19, 13), (20, 15), (21, 23), (0, 23), (21, 26), (22, 19), (22, 27), (24, 19), (24, 28),
    (26, 23), (28, 25), (28, 33), (29, 26), (29, 30), (0, 26), (29, 35), (30, 26), (31, 28),
    (31, 33), (31, 37), (32, 26), (32, 30), (35, 34), (36, 33), (36, 40), (3, 8), (37, 34),
    (38, 33), (39, 34), (39, 35), (39, 41), (40, 38), (41, 34), (42, 36), (42, 38), (42, 40),
    (5, 1), (43, 38), (44, 43), (5, 2), (5, 6), (5, 8),
)

LENGTHS = (
    282.24, 238.34, 286.46, 386.34, 414.63, 443.91, 232.82, 308.79, 395.8, 209.75, 236.5,
    209.48, 294.91, 264.85, 356.5, 209.78, 321.12, 209.91, 254.5, 372.44, 341.94, 146.72,
    72.46, 254.83, 172.26, 246.24, 296.51, 245.13, 111.34, 291.04, 324.79, 343.01, 351.12,
    141.75, 460.34, 324.5, 207.38, 228.89, 377.86, 320.92, 183.52, 348.54, 232.88, 196.82,
    438.47, 344.37, 213.37, 207.28, 328.43, 165.33, 221.86, 372.61, 303.96, 329.0, 107.14,
    234.95, 300.49, 379.6, 385.32, 375.86, 397.01,
)

DIAMETERS = (
    150.0, 100.0, 100.0, 100.0, 100.0, 100.0, 50.0, 100.0, 100.0, 187.5, 225.0, 150.0,
    150.0, 100.0, 50.0, 100.0, 75.0, 150.0, 150.0, 225.0, 100.0, 50.0, 150.0, 150.0,
    200.0, 100.0, 100.0, 200.0, 50.0, 150.0, 150.0, 100.0, 100.0, 200.0, 100.0, 50.0,
    100.0, 100.0, 150.0, 50.0, 100.0, 100.0, 150.0, 100.0, 100.0, 150.0, 100.0, 125.0,
    100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 162.5, 100.0, 225.0,
)

ROUGHNESS = (
    114.111, 112.564, 116.805, 117.532, 116.413, 113.929, 116.687, 116.886, 115.1, 119.909,
    117.907, 111.915, 131.215, 108.819, 114.057, 114.799, 115.318, 110.781, 120.621, 133.732,
    114.035, 113.612, 113.853, 111.665, 142.203, 118.559, 130.115, 114.803, 115.837, 110.336,
    111.642, 113.556, 111.41, 111.86, 112.309, 111.257, 118.248, 120.057, 136.915, 113.097,
    109.812, 117.56, 111.004, 113.497, 127.321, 136.316, 129.984, 130.846, 112.361, 113.788,
    127.699, 121.369, 111.776, 122.73, 109.48, 111.834, 127.271, 110.743, 112.789, 115.63, 116.072,
)


def build_titahi_bay_network(demand_case=DEMAND_CASE_ORIGINAL):
    """Build the compact 45-node Titahi Bay network for one demand case."""
    network = WaterNetwork(
        nodes=np.arange(len(DEMANDS), dtype=int),
        edges=np.asarray(EDGES, dtype=int),
        demands=titahi_bay_demands(demand_case),
        params={
            "roughness": np.asarray(ROUGHNESS, dtype=float),
            "diameter": np.asarray(DIAMETERS, dtype=float),
            "length": np.asarray(LENGTHS, dtype=float),
        },
    )
    network.validate(source_node=SOURCE_INDEX)
    return network


def titahi_bay_hourly_demands(demand_case=DEMAND_CASE_ORIGINAL):
    """Return the mean-preserving 24-hour Titahi Bay demand schedule."""
    multipliers = np.asarray(LTOWN_RESIDENTIAL_DAY_HOURLY, dtype=float)
    multipliers = multipliers / np.mean(multipliers)
    hourly_demands = multipliers[:, np.newaxis] * titahi_bay_demands(demand_case)
    hourly_demands[:, SOURCE_INDEX] = -np.sum(hourly_demands[:, 1:], axis=1)
    return multipliers, hourly_demands


def _leak_solution(solver, demands, node, magnitude, initial_heads):
    leaks = np.zeros(solver.network.num_nodes, dtype=float)
    leaks[node] = magnitude
    solution = solver.solve(demands, leaks=leaks, initial_heads=initial_heads)
    if not solution["converged"]:
        raise RuntimeError(f"Titahi Bay hydraulic solve failed for leak node {node}")
    return solution


def _perturb_demands_fixed_total(demands, rng, error_std_fraction):
    """Perturb nodal allocation while preserving measured total DMA demand."""
    perturbed = np.asarray(demands, dtype=float).copy()
    nominal_total = float(np.sum(perturbed[1:]))
    perturbed[1:] *= 1.0 + rng.normal(
        0.0,
        float(error_std_fraction),
        size=perturbed.size - 1,
    )
    perturbed[1:] *= nominal_total / float(np.sum(perturbed[1:]))
    perturbed[SOURCE_INDEX] = -np.sum(perturbed[1:])
    return perturbed


def _uncertain_observation(
    solver,
    baseline_heads,
    node,
    magnitude,
    seed,
    *,
    demand_error_std_fraction=DEMAND_ERROR_STD_FRACTION,
    measurement_noise_half_width_m=MEASUREMENT_NOISE_HALF_WIDTH_M,
):
    rng = np.random.RandomState(seed)
    actual_demands = _perturb_demands_fixed_total(
        solver.network.demands,
        rng,
        demand_error_std_fraction,
    )
    solution = _leak_solution(solver, actual_demands, node, magnitude, baseline_heads)
    half_width = float(measurement_noise_half_width_m)
    absolute = solution["heads"][list(SENSOR_NODES)] + rng.uniform(
        -half_width,
        half_width,
        size=len(SENSOR_NODES),
    )
    return absolute, absolute - baseline_heads[list(SENSOR_NODES)]


def _nonlinear_scores(result):
    by_node = {row["node"]: row for row in result["candidate_results"]}
    return np.asarray([-by_node[node]["objective"] for node in LEAK_NODES], dtype=float)


def _fit_linear_single_leak(A, residual, magnitude_bounds=NONLINEAR_MAGNITUDE_BOUNDS):
    """Fit one bounded leak magnitude independently at every candidate node."""
    A = np.asarray(A, dtype=float)
    residual = np.asarray(residual, dtype=float)
    if A.ndim != 2 or residual.shape != (A.shape[0],):
        raise ValueError("A and residual must have aligned observation rows")
    if A.shape[1] != len(LEAK_NODES) or not np.all(np.isfinite(A)) or not np.all(np.isfinite(residual)):
        raise ValueError("A must contain one finite column per Titahi Bay leak node")

    lower, upper = (float(value) for value in magnitude_bounds)
    if lower < 0.0 or upper <= lower:
        raise ValueError("magnitude_bounds must satisfy 0 <= lower < upper")

    column_energy = np.sum(A * A, axis=0)
    if np.any(column_energy <= np.finfo(float).eps):
        raise RuntimeError("A leak candidate has no measurable sensitivity")

    # This is the exact bounded scalar least-squares optimum for each candidate,
    # not post-hoc clipping of a multi-node inverse estimate.
    magnitudes = np.clip((A.T @ residual) / column_energy, lower, upper)
    predictions = A * magnitudes[np.newaxis, :]
    objectives = np.sum((predictions - residual[:, np.newaxis]) ** 2, axis=0)
    order = np.argsort(objectives, kind="stable")
    return {
        "magnitudes": magnitudes,
        "objectives": objectives,
        "ranked_nodes": [LEAK_NODES[index] for index in order],
    }


def _snapshot_point_result(network, fit, true_node, true_magnitude):
    ranked = fit["ranked_nodes"]
    point_node = int(ranked[0])
    point_index = LEAK_NODES.index(point_node)
    magnitude = float(fit["magnitudes"][point_index])
    return {
        "point_node": point_node,
        "exact_node": point_node == int(true_node),
        "distance_m": float(network_distance(network, point_node, true_node)),
        "true_node_rank": int(ranked.index(int(true_node)) + 1),
        "magnitude_lps": magnitude * 1000.0,
        "magnitude_relative_error": float(abs(magnitude - true_magnitude) / true_magnitude),
        "residual_l2": float(np.sqrt(fit["objectives"][point_index])),
    }


def _summarise_snapshot_points(rows):
    return {
        "num_snapshots": len(rows),
        "point_exact": int(sum(row["exact_node"] for row in rows)),
        "point_exact_rate": float(np.mean([row["exact_node"] for row in rows])),
        "median_distance_m": float(np.median([row["distance_m"] for row in rows])),
        "max_distance_m": float(np.max([row["distance_m"] for row in rows])),
        "median_true_node_rank": float(np.median([row["true_node_rank"] for row in rows])),
        "max_true_node_rank": int(np.max([row["true_node_rank"] for row in rows])),
        "median_magnitude_relative_error": float(
            np.median([row["magnitude_relative_error"] for row in rows])
        ),
    }


@lru_cache(maxsize=4)
def run_titahi_bay_snapshot_experiment(
    demand_error_std_fraction=DEMAND_ERROR_STD_FRACTION,
    measurement_noise_half_width_m=MEASUREMENT_NOISE_HALF_WIDTH_M,
    seed=20260606,
):
    """Localise one persistent nodal leak separately and jointly over 24 hours."""
    demand_error_std_fraction = float(demand_error_std_fraction)
    measurement_noise_half_width_m = float(measurement_noise_half_width_m)
    if demand_error_std_fraction < 0.0 or measurement_noise_half_width_m < 0.0:
        raise ValueError("error magnitudes must be non-negative")

    network = build_titahi_bay_network()
    solver = HydraulicSolver(network, tolerance=1e-8, max_iterations=500)
    analyzer = SensitivityAnalyzer(solver)
    multipliers, hourly_demands = titahi_bay_hourly_demands()
    rng = np.random.RandomState(int(seed))

    sensitivity_blocks = []
    clean_residual_blocks = []
    uncertain_residual_blocks = []
    snapshots = []
    truth = np.zeros(len(LEAK_NODES), dtype=float)
    truth[LEAK_NODES.index(RECORDED_EVENT_NODE)] = RECORDED_EVENT_MAGNITUDE

    for hour, (multiplier, nominal_demands) in enumerate(zip(multipliers, hourly_demands, strict=True)):
        sensitivity = analyzer.compute_A_autodiff(nominal_demands, sensor_nodes=SENSOR_NODES)
        A = sensitivity["A"][:, list(LEAK_NODES)]
        baseline_heads = sensitivity["baseline_heads"]

        clean_solution = _leak_solution(
            solver,
            nominal_demands,
            RECORDED_EVENT_NODE,
            RECORDED_EVENT_MAGNITUDE,
            baseline_heads,
        )
        clean_residual = (
            clean_solution["heads"][list(SENSOR_NODES)] - baseline_heads[list(SENSOR_NODES)]
        )

        actual_demands = _perturb_demands_fixed_total(
            nominal_demands,
            rng,
            demand_error_std_fraction,
        )
        uncertain_solution = _leak_solution(
            solver,
            actual_demands,
            RECORDED_EVENT_NODE,
            RECORDED_EVENT_MAGNITUDE,
            baseline_heads,
        )
        uncertain_observed = uncertain_solution["heads"][list(SENSOR_NODES)] + rng.uniform(
            -measurement_noise_half_width_m,
            measurement_noise_half_width_m,
            size=len(SENSOR_NODES),
        )
        uncertain_residual = uncertain_observed - baseline_heads[list(SENSOR_NODES)]

        clean_point = _snapshot_point_result(
            network,
            _fit_linear_single_leak(A, clean_residual),
            RECORDED_EVENT_NODE,
            RECORDED_EVENT_MAGNITUDE,
        )
        uncertain_point = _snapshot_point_result(
            network,
            _fit_linear_single_leak(A, uncertain_residual),
            RECORDED_EVENT_NODE,
            RECORDED_EVENT_MAGNITUDE,
        )
        linearisation_error = np.linalg.norm(A @ truth - clean_residual) / np.linalg.norm(clean_residual)

        snapshots.append(
            {
                "hour": int(hour),
                "demand_multiplier": float(multiplier),
                "linearisation_relative_error": float(linearisation_error),
                "clean": clean_point,
                "with_error": uncertain_point,
            }
        )
        sensitivity_blocks.append(A)
        clean_residual_blocks.append(clean_residual)
        uncertain_residual_blocks.append(uncertain_residual)

    stacked_A = np.vstack(sensitivity_blocks)
    stacked_clean = np.concatenate(clean_residual_blocks)
    stacked_uncertain = np.concatenate(uncertain_residual_blocks)
    reference_A = sensitivity_blocks[0]
    reference_energy = float(np.sum(reference_A * reference_A))
    proportionality_errors = []
    for block in sensitivity_blocks[1:]:
        scale = float(np.sum(reference_A * block) / reference_energy)
        proportionality_errors.append(
            float(np.linalg.norm(block - scale * reference_A) / np.linalg.norm(block))
        )
    rank_relative_tolerance = 1e-8

    def effective_rank(matrix):
        singular_values = np.linalg.svd(matrix, compute_uv=False)
        return int(np.sum(singular_values > rank_relative_tolerance * singular_values[0]))

    single_ranks = [effective_rank(block) for block in sensitivity_blocks]
    stacked_rank = effective_rank(stacked_A)
    combined_clean = _snapshot_point_result(
        network,
        _fit_linear_single_leak(stacked_A, stacked_clean),
        RECORDED_EVENT_NODE,
        RECORDED_EVENT_MAGNITUDE,
    )
    combined_uncertain = _snapshot_point_result(
        network,
        _fit_linear_single_leak(stacked_A, stacked_uncertain),
        RECORDED_EVENT_NODE,
        RECORDED_EVENT_MAGNITUDE,
    )
    combined_clean["linearisation_relative_error"] = float(
        np.linalg.norm(stacked_A @ truth - stacked_clean) / np.linalg.norm(stacked_clean)
    )
    combined_clean["observation_count"] = int(stacked_A.shape[0])
    combined_uncertain["observation_count"] = int(stacked_A.shape[0])

    clean_rows = [snapshot["clean"] for snapshot in snapshots]
    uncertain_rows = [snapshot["with_error"] for snapshot in snapshots]
    clean_summary = _summarise_snapshot_points(clean_rows)
    uncertain_summary = _summarise_snapshot_points(uncertain_rows)
    clean_summary["median_linearisation_relative_error"] = float(
        np.median([snapshot["linearisation_relative_error"] for snapshot in snapshots])
    )
    clean_summary["max_linearisation_relative_error"] = float(
        np.max([snapshot["linearisation_relative_error"] for snapshot in snapshots])
    )

    return {
        "pattern": {
            "source": "BattLeDIM L-Town P-Residential first 24 hours",
            "source_resolution_minutes": 5,
            "simulation_timestep_hours": 1,
            "hours": len(multipliers),
            "multipliers": [float(value) for value in multipliers],
            "mean_multiplier": float(np.mean(multipliers)),
            "minimum_multiplier": float(np.min(multipliers)),
            "maximum_multiplier": float(np.max(multipliers)),
            "same_multiplier_at_every_demand_node": True,
            "original_average_demands_preserved": bool(
                np.allclose(np.mean(hourly_demands, axis=0), network.demands)
            ),
        },
        "event": {
            "true_node": RECORDED_EVENT_NODE,
            "magnitude_lps": RECORDED_EVENT_MAGNITUDE * 1000.0,
            "persistent_across_all_snapshots": True,
            "candidate_type": "node_only",
        },
        "error_regime": {
            "demand_error_std_fraction": demand_error_std_fraction,
            "demand_total_preserved": True,
            "measurement_noise_distribution": "uniform",
            "measurement_noise_half_width_m": measurement_noise_half_width_m,
            "seed": int(seed),
        },
        "information_content": {
            "rank_relative_tolerance": rank_relative_tolerance,
            "minimum_individual_sensitivity_rank": int(np.min(single_ranks)),
            "maximum_individual_sensitivity_rank": int(np.max(single_ranks)),
            "stacked_sensitivity_rank": stacked_rank,
            "max_block_proportionality_error": float(np.max(proportionality_errors)),
            "stacking_added_linear_rank": stacked_rank > int(np.max(single_ranks)),
        },
        "snapshots": snapshots,
        "individual_summary": {
            "clean": clean_summary,
            "with_error": uncertain_summary,
        },
        "combined": {
            "clean": combined_clean,
            "with_error": combined_uncertain,
            "method": "stacked hourly sensitivities with one common node and magnitude",
        },
        "comparison": {
            "clean": {
                "individual_exact_rate": clean_summary["point_exact_rate"],
                "combined_exact": combined_clean["exact_node"],
                "individual_median_distance_m": clean_summary["median_distance_m"],
                "combined_distance_m": combined_clean["distance_m"],
                "individual_median_true_node_rank": clean_summary["median_true_node_rank"],
                "combined_true_node_rank": combined_clean["true_node_rank"],
            },
            "with_error": {
                "individual_exact_rate": uncertain_summary["point_exact_rate"],
                "combined_exact": combined_uncertain["exact_node"],
                "individual_median_distance_m": uncertain_summary["median_distance_m"],
                "combined_distance_m": combined_uncertain["distance_m"],
                "individual_median_true_node_rank": uncertain_summary["median_true_node_rank"],
                "combined_true_node_rank": combined_uncertain["true_node_rank"],
            },
        },
    }


def _target_metrics(exact, distances):
    exact = np.asarray(exact, dtype=bool)
    distances = np.asarray(distances, dtype=float)
    return {
        "exact_node_test": {
            "successes": int(np.sum(exact)),
            "success_rate": float(np.mean(exact)),
        },
        "small_area_test": {
            "definition": "selected node is within the radius of the true node along network pipes",
            "radius_m": SMALL_AREA_RADIUS_M,
            "successes": int(np.sum(distances <= SMALL_AREA_RADIUS_M)),
            "success_rate": float(np.mean(distances <= SMALL_AREA_RADIUS_M)),
        },
    }


def _point_metrics(network, score_rows, truth, *, absolute):
    exact = []
    distances = []
    for scores, true_node in zip(score_rows, truth, strict=True):
        ranked = rank_candidates(scores, LEAK_NODES, absolute=absolute)
        exact.append(ranked[0] == true_node)
        distances.append(network_distance(network, ranked[0], true_node))
    return {
        "point_exact": int(np.sum(exact)),
        "num_scenarios": int(len(exact)),
        "median_distance_m": float(np.median(distances)),
        "max_distance_m": float(np.max(distances)),
        **_target_metrics(exact, distances),
    }


def _method_metrics(network, score_rows, truth, calibration, *, absolute):
    metrics = _point_metrics(network, score_rows, truth, absolute=absolute)
    contained = []
    for scores, true_node in zip(score_rows, truth, strict=True):
        candidate_set = calibrated_candidate_set(scores, calibration, LEAK_NODES, absolute=absolute)
        contained.append(true_node in candidate_set)
    return {
        **metrics,
        "set_coverage": float(np.mean(contained)),
    }


def _clean_sweep(solver, network, baseline_heads, A, lasso, ridge):
    magnitudes = LEAK_MAGNITUDES
    by_magnitude = {}
    overall = {name: {"exact": 0, "distances": [], "magnitude_errors": []} for name in ("lasso", "ridge", "nonlinear")}

    for magnitude in magnitudes:
        linearisation_errors = []
        methods = {name: {"exact": 0, "distances": [], "magnitude_errors": []} for name in overall}
        for node in LEAK_NODES:
            solution = _leak_solution(solver, network.demands, node, magnitude, baseline_heads)
            absolute_heads = solution["heads"][list(SENSOR_NODES)]
            residual = absolute_heads - baseline_heads[list(SENSOR_NODES)]
            truth = np.zeros(len(LEAK_NODES))
            truth[LEAK_NODES.index(node)] = magnitude
            linearisation_errors.append(float(np.linalg.norm(A @ truth - residual) / np.linalg.norm(residual)))

            estimates = {
                "lasso": lasso.solve(A, residual),
                "ridge": ridge.solve(A, residual),
            }
            nonlinear = solve_single_leak_nonlinear(
                solver,
                absolute_heads,
                SENSOR_NODES,
                candidate_nodes=LEAK_NODES,
                magnitude_bounds=NONLINEAR_MAGNITUDE_BOUNDS,
                xatol=1e-9,
            )
            point_results = {
                "lasso": (
                    rank_candidates(estimates["lasso"], LEAK_NODES, absolute=True)[0],
                    estimates["lasso"],
                ),
                "ridge": (
                    rank_candidates(estimates["ridge"], LEAK_NODES, absolute=True)[0],
                    estimates["ridge"],
                ),
                "nonlinear": (nonlinear["node"], None),
            }
            for name, (estimated_node, estimate) in point_results.items():
                estimated_magnitude = (
                    nonlinear["magnitude"] if name == "nonlinear" else estimate[LEAK_NODES.index(estimated_node)]
                )
                for target in (methods[name], overall[name]):
                    target["exact"] += int(estimated_node == node)
                    target["distances"].append(network_distance(network, estimated_node, node))
                    target["magnitude_errors"].append(abs(estimated_magnitude - magnitude) / magnitude)

        by_magnitude[f"{magnitude * 1000.0:.3f}"] = {
            "linearisation_relative_error_median": float(np.median(linearisation_errors)),
            "linearisation_relative_error_max": float(np.max(linearisation_errors)),
            "methods": {
                name: {
                    "point_exact": values["exact"],
                    "num_scenarios": len(LEAK_NODES),
                    "median_distance_m": float(np.median(values["distances"])),
                    "max_distance_m": float(np.max(values["distances"])),
                    "median_magnitude_relative_error": float(np.median(values["magnitude_errors"])),
                    **_target_metrics(
                        [True] * values["exact"] + [False] * (len(LEAK_NODES) - values["exact"]),
                        values["distances"],
                    ),
                }
                for name, values in methods.items()
            },
        }

    return {
        "conditions": "exact demands and zero measurement noise",
        "magnitudes_lps": [magnitude * 1000.0 for magnitude in magnitudes],
        "num_scenarios": len(LEAK_NODES) * len(magnitudes),
        "by_magnitude_lps": by_magnitude,
        "overall_methods": {
            name: {
                "point_exact": values["exact"],
                "num_scenarios": len(LEAK_NODES) * len(magnitudes),
                "median_distance_m": float(np.median(values["distances"])),
                "max_distance_m": float(np.max(values["distances"])),
                "median_magnitude_relative_error": float(np.median(values["magnitude_errors"])),
                **_target_metrics(
                    [True] * values["exact"]
                    + [False] * (len(LEAK_NODES) * len(magnitudes) - values["exact"]),
                    values["distances"],
                ),
            }
            for name, values in overall.items()
        },
    }


@lru_cache(maxsize=4)
def run_titahi_bay(n_bootstrap=30, calibration_replicates=1, evaluation_replicates=1):
    """Run every localisation extension on the deterministic Titahi Bay case."""
    network = build_titahi_bay_network()
    solver = HydraulicSolver(network, tolerance=1e-8, max_iterations=500)
    analyzer = SensitivityAnalyzer(solver)
    baseline = solver.solve(network.demands)
    if not baseline["converged"]:
        raise RuntimeError("Titahi Bay baseline solve failed")
    baseline_heads = baseline["heads"]

    autodiff = analyzer.compute_A_autodiff(network.demands, sensor_nodes=SENSOR_NODES)
    step_sweep = {}
    for epsilon in (1e-5, 1e-6, 1e-7):
        finite = SensitivityAnalyzer(solver, epsilon=epsilon).compute_A(
            network.demands,
            sensor_nodes=SENSOR_NODES,
            method="central",
            one_sided_if_negative=False,
        )
        difference = finite["A"] - autodiff["A"]
        step_sweep[f"{epsilon:.0e}"] = float(np.linalg.norm(difference) / np.linalg.norm(autodiff["A"]))

    A = autodiff["A"][:, list(LEAK_NODES)]
    training_magnitude = 4e-5
    x_train = np.eye(len(LEAK_NODES)) * training_magnitude
    y_train = []
    for node in LEAK_NODES:
        solution = _leak_solution(solver, network.demands, node, training_magnitude, baseline_heads)
        y_train.append(solution["heads"][list(SENSOR_NODES)] - baseline_heads[list(SENSOR_NODES)])
    y_train = np.asarray(y_train)

    lasso = LassoSolver(
        lambda_range=(1e-12, 1e-6),
        n_lambdas=13,
        cv_folds=5,
        normalize_columns=True,
        verbose=0,
    )
    ridge = RidgeSolver(
        lambda_range=(1e-12, 1e-4),
        n_lambdas=17,
        cv_folds=5,
        use_closed_form=True,
        verbose=0,
    )
    lasso.fit(A, y_train, x_train=x_train)
    ridge.fit(A, y_train)

    clean_sweep = _clean_sweep(solver, network, baseline_heads, A, lasso, ridge)

    calibration_scores = {"lasso": [], "ridge": [], "nonlinear": []}
    calibration_truth = []
    for replicate in range(int(calibration_replicates)):
        for magnitude_index, magnitude in enumerate(LEAK_MAGNITUDES):
            for node_index, node in enumerate(LEAK_NODES):
                absolute, residual = _uncertain_observation(
                    solver,
                    baseline_heads,
                    node,
                    magnitude,
                    seed=1000 + 10000 * replicate + 1000 * magnitude_index + node_index,
                )
                calibration_truth.append(node)
                calibration_scores["lasso"].append(lasso.solve(A, residual))
                calibration_scores["ridge"].append(ridge.solve(A, residual))
                nonlinear = solve_single_leak_nonlinear(
                    solver,
                    absolute,
                    SENSOR_NODES,
                    candidate_nodes=LEAK_NODES,
                    magnitude_bounds=NONLINEAR_MAGNITUDE_BOUNDS,
                    xatol=1e-8,
                )
                calibration_scores["nonlinear"].append(_nonlinear_scores(nonlinear))

    calibrations = {}
    for name, rows in calibration_scores.items():
        calibrations[name] = calibrate_top_k(
            np.asarray(rows),
            np.asarray(calibration_truth),
            LEAK_NODES,
            coverage=0.9,
            absolute=name != "nonlinear",
        )

    error_regimes = {
        "measurement_noise_only": {
            "demand_error_std_fraction": 0.0,
            "measurement_noise_half_width_m": MEASUREMENT_NOISE_HALF_WIDTH_M,
        },
        "demand_error_only": {
            "demand_error_std_fraction": DEMAND_ERROR_STD_FRACTION,
            "measurement_noise_half_width_m": 0.0,
        },
        "combined": {
            "demand_error_std_fraction": DEMAND_ERROR_STD_FRACTION,
            "measurement_noise_half_width_m": MEASUREMENT_NOISE_HALF_WIDTH_M,
        },
    }
    evaluation_scores = {"lasso": [], "ridge": [], "nonlinear": []}
    evaluation_truth = []
    evaluation_ablation = {
        regime: {
            f"{magnitude * 1000.0:.3f}": {
                "scores": [],
                "truth": [],
                "true_magnitudes": [],
                "estimated_magnitudes": [],
            }
            for magnitude in LEAK_MAGNITUDES
        }
        for regime in error_regimes
    }
    evaluation_by_magnitude = evaluation_ablation["combined"]
    for replicate in range(int(evaluation_replicates)):
        for regime, error_settings in error_regimes.items():
            for magnitude_index, magnitude in enumerate(LEAK_MAGNITUDES):
                magnitude_key = f"{magnitude * 1000.0:.3f}"
                bucket = evaluation_ablation[regime][magnitude_key]
                for node_index, node in enumerate(LEAK_NODES):
                    absolute, residual = _uncertain_observation(
                        solver,
                        baseline_heads,
                        node,
                        magnitude,
                        seed=5000 + 10000 * replicate + 1000 * magnitude_index + node_index,
                        **error_settings,
                    )
                    nonlinear = solve_single_leak_nonlinear(
                        solver,
                        absolute,
                        SENSOR_NODES,
                        candidate_nodes=LEAK_NODES,
                        magnitude_bounds=NONLINEAR_MAGNITUDE_BOUNDS,
                        xatol=1e-8,
                    )
                    nonlinear_scores = _nonlinear_scores(nonlinear)
                    bucket["scores"].append(nonlinear_scores)
                    bucket["truth"].append(node)
                    bucket["true_magnitudes"].append(magnitude)
                    bucket["estimated_magnitudes"].append(nonlinear["magnitude"])

                    if regime == "combined":
                        evaluation_truth.append(node)
                        evaluation_scores["lasso"].append(lasso.solve(A, residual))
                        evaluation_scores["ridge"].append(ridge.solve(A, residual))
                        evaluation_scores["nonlinear"].append(nonlinear_scores)

    set_results = {}
    for name, rows in evaluation_scores.items():
        metrics = _method_metrics(
            network,
            rows,
            evaluation_truth,
            calibrations[name],
            absolute=name != "nonlinear",
        )
        set_results[name] = {
            "k": int(calibrations[name]["k"]),
            "target_coverage": 0.9,
            "calibration_coverage": float(calibrations[name]["calibration_coverage"]),
            **metrics,
        }

    nonlinear_by_magnitude = {}
    for magnitude in LEAK_MAGNITUDES:
        magnitude_key = f"{magnitude * 1000.0:.3f}"
        bucket = evaluation_by_magnitude[magnitude_key]
        metrics = _method_metrics(
            network,
            bucket["scores"],
            bucket["truth"],
            calibrations["nonlinear"],
            absolute=False,
        )
        relative_errors = np.abs(np.asarray(bucket["estimated_magnitudes"]) - magnitude) / magnitude
        nonlinear_by_magnitude[magnitude_key] = {
            "true_magnitude_lps": magnitude * 1000.0,
            "point_exact_rate": metrics["point_exact"] / metrics["num_scenarios"],
            "median_magnitude_relative_error": float(np.median(relative_errors)),
            "calibrated_candidate_set_size": int(calibrations["nonlinear"]["k"]),
            **metrics,
        }

    nonlinear_error_ablation = {
        "fixed_sensor_nodes": list(SENSOR_NODES),
        "small_area_radius_m": SMALL_AREA_RADIUS_M,
        "regimes": {
            "clean": {
                "demand_error_std_fraction": 0.0,
                "demand_total_preserved": True,
                "measurement_noise_distribution": "uniform",
                "measurement_noise_half_width_m": 0.0,
                "overall": clean_sweep["overall_methods"]["nonlinear"],
                "by_magnitude_lps": {
                    magnitude: values["methods"]["nonlinear"]
                    for magnitude, values in clean_sweep["by_magnitude_lps"].items()
                },
            }
        },
    }
    for regime, error_settings in error_regimes.items():
        by_magnitude = {}
        all_scores = []
        all_truth = []
        all_true_magnitudes = []
        all_estimated_magnitudes = []
        for magnitude in LEAK_MAGNITUDES:
            magnitude_key = f"{magnitude * 1000.0:.3f}"
            bucket = evaluation_ablation[regime][magnitude_key]
            metrics = _point_metrics(network, bucket["scores"], bucket["truth"], absolute=False)
            relative_errors = np.abs(
                np.asarray(bucket["estimated_magnitudes"]) - np.asarray(bucket["true_magnitudes"])
            ) / np.asarray(bucket["true_magnitudes"])
            by_magnitude[magnitude_key] = {
                **metrics,
                "median_magnitude_relative_error": float(np.median(relative_errors)),
            }
            all_scores.extend(bucket["scores"])
            all_truth.extend(bucket["truth"])
            all_true_magnitudes.extend(bucket["true_magnitudes"])
            all_estimated_magnitudes.extend(bucket["estimated_magnitudes"])

        overall = _point_metrics(network, all_scores, all_truth, absolute=False)
        overall_relative_errors = np.abs(
            np.asarray(all_estimated_magnitudes) - np.asarray(all_true_magnitudes)
        ) / np.asarray(all_true_magnitudes)
        nonlinear_error_ablation["regimes"][regime] = {
            **error_settings,
            "demand_total_preserved": True,
            "measurement_noise_distribution": "uniform",
            "overall": {
                **overall,
                "median_magnitude_relative_error": float(np.median(overall_relative_errors)),
            },
            "by_magnitude_lps": by_magnitude,
        }

    recorded_solution = _leak_solution(
        solver,
        network.demands,
        RECORDED_EVENT_NODE,
        RECORDED_EVENT_MAGNITUDE,
        baseline_heads,
    )
    recorded_absolute = recorded_solution["heads"][list(SENSOR_NODES)]
    recorded_residual = recorded_absolute - baseline_heads[list(SENSOR_NODES)]
    recorded_scores = {
        "lasso": lasso.solve(A, recorded_residual),
        "ridge": ridge.solve(A, recorded_residual),
    }
    recorded_nonlinear = solve_single_leak_nonlinear(
        solver,
        recorded_absolute,
        SENSOR_NODES,
        candidate_nodes=LEAK_NODES,
        magnitude_bounds=NONLINEAR_MAGNITUDE_BOUNDS,
        xatol=1e-9,
    )
    recorded_scores["nonlinear"] = _nonlinear_scores(recorded_nonlinear)

    point_results = {}
    for name, scores in recorded_scores.items():
        absolute = name != "nonlinear"
        ranked = rank_candidates(scores, LEAK_NODES, absolute=absolute)
        point_results[name] = {
            "node": int(ranked[0]),
            "distance_m": float(network_distance(network, ranked[0], RECORDED_EVENT_NODE)),
            "truth_rank": int(ranked.index(RECORDED_EVENT_NODE) + 1),
            "candidate_set": calibrated_candidate_set(
                scores,
                calibrations[name],
                LEAK_NODES,
                absolute=absolute,
            ),
        }
    point_results["lasso"]["magnitude_lps"] = float(
        recorded_scores["lasso"][LEAK_NODES.index(point_results["lasso"]["node"])] * 1000.0
    )
    point_results["ridge"]["magnitude_lps"] = float(
        recorded_scores["ridge"][LEAK_NODES.index(point_results["ridge"]["node"])] * 1000.0
    )
    point_results["nonlinear"]["magnitude_lps"] = float(recorded_nonlinear["magnitude"] * 1000.0)

    true_leaks_full = np.zeros(network.num_nodes)
    true_leaks_full[RECORDED_EVENT_NODE] = RECORDED_EVENT_MAGNITUDE
    true_leaks_candidates = true_leaks_full[list(LEAK_NODES)]
    true_state = analyzer.compute_A_autodiff(
        network.demands,
        baseline_leaks=true_leaks_full,
        sensor_nodes=SENSOR_NODES,
    )
    true_A = true_state["A"][:, list(LEAK_NODES)]
    oracle_estimate = linearised_update(
        ridge,
        true_A,
        recorded_absolute,
        recorded_absolute,
        true_leaks_candidates,
    )

    model_errors = []
    for sample in range(2 * len(LEAK_NODES)):
        rng = np.random.RandomState(7000 + sample)
        perturbed_demands = _perturb_demands_fixed_total(
            network.demands,
            rng,
            DEMAND_ERROR_STD_FRACTION,
        )
        no_leak = solver.solve(perturbed_demands, initial_heads=baseline_heads)
        model_errors.append(no_leak["heads"][list(SENSOR_NODES)] - baseline_heads[list(SENSOR_NODES)])
    uncertainty = bootstrap_single_leak_uncertainty(
        solver,
        recorded_absolute,
        SENSOR_NODES,
        measurement_std=MEASUREMENT_NOISE_HALF_WIDTH_M / np.sqrt(3.0),
        model_error_samples=np.asarray(model_errors),
        n_bootstrap=int(n_bootstrap),
        confidence=0.9,
        seed=20260606,
        candidate_nodes=LEAK_NODES,
        magnitude_bounds=NONLINEAR_MAGNITUDE_BOUNDS,
        xatol=1e-8,
    )
    snapshot_experiment = run_titahi_bay_snapshot_experiment()

    return {
        "network": {
            "name": "titahi_bay_gloaming_hill_n45_sensors12",
            "nodes": network.num_nodes,
            "pipes": network.num_edges,
            "sensors": len(SENSOR_NODES),
            "searched_leak_nodes": len(LEAK_NODES),
            "baseline_residual": float(baseline["residual"]),
            "evidence_class": "synthetic leaks and sensors on realistic GIS context",
        },
        "derivatives": {
            "finite_difference_relative_error": step_sweep,
            "hydraulic_jacobian_condition": float(autodiff["hydraulic_jacobian_condition"]),
        },
        "recorded_single_leak_event": {
            "true_node": RECORDED_EVENT_NODE,
            "true_magnitude_lps": RECORDED_EVENT_MAGNITUDE * 1000.0,
            "point_and_set": point_results,
            "no_leak_tangent_error_l2": float(np.linalg.norm(A @ true_leaks_candidates - recorded_residual)),
            "oracle_estimate_lps": [float(value * 1000.0) for value in oracle_estimate],
            "oracle_uses_true_operating_point": True,
        },
        "clean_nonlinearity_sweep": clean_sweep,
        "nonlinear_error_ablation": nonlinear_error_ablation,
        "time_varying_day": snapshot_experiment,
        "held_out_regime": {
            "demand_error_std_fraction": DEMAND_ERROR_STD_FRACTION,
            "demand_total_preserved": True,
            "measurement_noise_distribution": "uniform",
            "measurement_noise_half_width_m": MEASUREMENT_NOISE_HALF_WIDTH_M,
            "magnitudes_lps": [magnitude * 1000.0 for magnitude in LEAK_MAGNITUDES],
            "calibration_scenarios": len(calibration_truth),
            "evaluation_scenarios": len(evaluation_truth),
            "methods": set_results,
            "nonlinear_by_magnitude_lps": nonlinear_by_magnitude,
        },
        "uncertainty": {
            "confidence": float(uncertainty["confidence"]),
            "n_bootstrap": int(uncertainty["n_bootstrap"]),
            "magnitude_interval_lps": [float(value * 1000.0) for value in uncertainty["magnitude_interval"]],
            "bootstrap_candidate_set": uncertainty["candidate_set"],
            "node_frequency": uncertainty["node_frequency"],
            "includes_measurement_error": bool(uncertainty["includes_measurement_error"]),
            "includes_model_error": bool(uncertainty["includes_model_error"]),
            "coverage_calibrated": bool(uncertainty["coverage_calibrated"]),
        },
    }
