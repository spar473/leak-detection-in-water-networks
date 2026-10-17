"""Deterministic, in-memory forward and inverse baseline demonstration."""

from __future__ import annotations

import json
from typing import Any

import numpy as np

from .evaluation import network_distance, point_estimate, top_k_candidates
from .forward import HydraulicSolver, MeasurementModel, SensitivityAnalyzer, WaterNetwork
from .inverse import LassoSolver, RidgeSolver
from .inverse.nonlinear import solve_single_leak_nonlinear

SOURCE_INDEX = 0
SENSOR_NODES = (1, 2, 3)
CANDIDATE_NODES = (1, 2, 3)


def build_demo_network() -> WaterNetwork:
    """Construct the small deterministic network used by the baseline."""
    network = WaterNetwork(
        nodes=np.arange(4, dtype=int),
        edges=np.array([[0, 1], [1, 2], [1, 3]], dtype=int),
        demands=np.array([-0.004, 0.001, 0.0015, 0.0015], dtype=float),
        params={
            "roughness": np.full(3, 130.0, dtype=float),
            "diameter": np.full(3, 250.0, dtype=float),
            "length": np.array([100.0, 120.0, 140.0], dtype=float),
        },
    )
    network.validate(source_node=SOURCE_INDEX)
    return network


def _nonlinear_residual(
    solver: HydraulicSolver,
    measurement: MeasurementModel,
    baseline_heads: np.ndarray,
    candidate_leaks: np.ndarray,
) -> np.ndarray:
    leaks = np.zeros(solver.network.num_nodes, dtype=float)
    leaks[list(CANDIDATE_NODES)] = candidate_leaks
    leaked = solver.solve(
        solver.network.demands,
        leaks=leaks,
        initial_heads=baseline_heads,
    )
    if not leaked["converged"]:
        raise RuntimeError("Demo leak-state hydraulic solve did not converge")
    return measurement.measure(leaked["heads"]) - measurement.measure(baseline_heads)


def run_baseline() -> dict[str, Any]:
    """Run the complete deterministic baseline and return JSON-safe results."""
    network = build_demo_network()
    solver = HydraulicSolver(network, tolerance=1e-8)
    measurement = MeasurementModel(sensor_nodes=list(SENSOR_NODES))

    analyzer = SensitivityAnalyzer(solver, epsilon=1e-5)
    sensitivity = analyzer.compute_A(
        network.demands,
        sensor_nodes=list(SENSOR_NODES),
    )
    full_matrix = sensitivity["A"]
    matrix = full_matrix[:, list(CANDIDATE_NODES)]
    baseline_heads = sensitivity["baseline_heads"]

    training_leaks = np.diag(np.array([8e-5, 1e-4, 1.2e-4], dtype=float))
    training_measurements = np.vstack(
        [_nonlinear_residual(solver, measurement, baseline_heads, leak_vector) for leak_vector in training_leaks]
    )

    true_leaks = np.array([0.0, 0.0, 1e-4], dtype=float)
    observed = _nonlinear_residual(solver, measurement, baseline_heads, true_leaks)
    full_true_leaks = np.zeros(network.num_nodes, dtype=float)
    full_true_leaks[list(CANDIDATE_NODES)] = true_leaks
    leaked_solution = solver.solve(network.demands, leaks=full_true_leaks, initial_heads=baseline_heads)
    if not leaked_solution["converged"]:
        raise RuntimeError("Demo leak-state hydraulic solve did not converge")

    derivative_check = analyzer.compare_autodiff(
        network.demands,
        sensor_nodes=list(SENSOR_NODES),
    )
    true_state_matrix = analyzer.compute_A_autodiff(
        network.demands,
        baseline_leaks=full_true_leaks,
        sensor_nodes=list(SENSOR_NODES),
    )["A"][:, list(CANDIDATE_NODES)]
    nonlinear = solve_single_leak_nonlinear(
        solver,
        leaked_solution["heads"][list(SENSOR_NODES)],
        list(SENSOR_NODES),
        candidate_nodes=list(CANDIDATE_NODES),
        magnitude_bounds=(0.0, 3e-4),
    )

    lasso = LassoSolver(
        lambda_range=(1e-7, 1e-7),
        n_lambdas=1,
        cv_folds=3,
        normalize_columns=True,
        verbose=0,
    )
    ridge = RidgeSolver(
        lambda_range=(1e-8, 1e-8),
        n_lambdas=1,
        cv_folds=3,
        use_closed_form=True,
        verbose=0,
    )
    lasso.fit(matrix, training_measurements)
    ridge.fit(matrix, training_measurements)

    zero_residual = float(np.linalg.norm(observed))
    solver_results: dict[str, dict[str, Any]] = {}
    for name, inverse_solver in (("lasso", lasso), ("ridge", ridge)):
        estimate, diagnostics = inverse_solver.solve_with_diagnostics(matrix, observed)
        estimated_node = point_estimate(estimate, CANDIDATE_NODES, absolute=True)
        solver_results[name] = {
            "lambda": float(inverse_solver.lambda_),
            "estimate_m3_s": [float(value) for value in estimate],
            "top_candidate_node": int(estimated_node),
            "top_two_candidate_nodes": top_k_candidates(estimate, 2, CANDIDATE_NODES, absolute=True),
            "distance_to_true_m": float(network_distance(network, estimated_node, CANDIDATE_NODES[2])),
            "measurement_residual_l2": float(diagnostics["residual_norm"]),
            "post_hoc_clipping": bool(diagnostics["post_hoc_clipping"]),
        }

    return {
        "forward": {
            "converged": bool(sensitivity["baseline_solution"]["converged"]),
            "hydraulic_residual": float(sensitivity["baseline_solution"]["residual"]),
            "sensitivity_shape": list(full_matrix.shape),
            "source_column_max_abs": float(np.max(np.abs(full_matrix[:, SOURCE_INDEX]))),
            "autodiff_relative_error": float(derivative_check["relative_error"]),
        },
        "inverse": {
            **solver_results,
            "nonlinear_single_leak": {
                "estimate_m3_s": [float(value) for value in nonlinear["leak_vector"][list(CANDIDATE_NODES)]],
                "top_candidate_node": int(nonlinear["node"]),
                "magnitude_m3_s": float(nonlinear["magnitude"]),
                "measurement_residual_l2": float(nonlinear["residual_l2"]),
                "distance_to_true_m": float(network_distance(network, nonlinear["node"], CANDIDATE_NODES[2])),
                "post_hoc_clipping": False,
            },
        },
        "synthetic_case": {
            "candidate_nodes": list(CANDIDATE_NODES),
            "true_leak_m3_s": [float(value) for value in true_leaks],
            "true_node": int(CANDIDATE_NODES[int(np.argmax(true_leaks))]),
            "zero_estimate_residual_l2": zero_residual,
            "linearisation_error_l2": float(np.linalg.norm(matrix @ true_leaks - observed)),
            "true_state_tangent_error_l2": float(np.linalg.norm(true_state_matrix @ true_leaks - observed)),
            "true_state_diagnostic_is_oracle": True,
        },
    }


def main() -> None:
    """Print the baseline result as stable, human-readable JSON."""
    print(json.dumps(run_baseline(), indent=2, sort_keys=True))
