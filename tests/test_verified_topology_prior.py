from __future__ import annotations

import networkx as nx
import numpy as np
import pytest
from research_pipeline.graph_structured_inverse import combinatorial_laplacian  # noqa: E402
from research_pipeline.verified_topology_prior import (  # noqa: E402
    assess_bounded_solution,
    build_augmented_system,
    kkt_diagnostics,
    objective_diagnostics,
    solve_verified_bounded,
    solve_verified_unrestricted,
    validate_laplacian_factor,
)

from scripts.run_topology_prior_solver_validation import refuse_existing  # noqa: E402
from scripts.run_verified_topology_prior_replication import (  # noqa: E402
    configurations,
    write_vector_package,
)


def path_laplacian(size: int) -> tuple[np.ndarray, np.ndarray]:
    laplacian, square_root, _ = combinatorial_laplacian(
        nx.path_graph(size), list(range(size))
    )
    return laplacian, square_root


def test_realistic_scale_clean_exact_fit_nnls() -> None:
    matrix = np.array(
        [
            [410.0, 409.999999, 20.0, 0.0, 12.0],
            [380.0, 379.999999, 18.0, 0.0, 11.0],
            [250.0, 249.999999, 30.0, 0.0, 8.0],
        ]
    )
    truth = np.array([2.4e-5, 0.0, 0.0, 0.0, 1.7e-5])
    observation = matrix @ truth
    laplacian, square_root = path_laplacian(matrix.shape[1])
    system = build_augmented_system(matrix, observation, laplacian, square_root, 0.0, 0.0)
    result = solve_verified_bounded(system, exact_fit=True, truth=truth)
    assert result.validity_pass, result.validity_failure_reason
    assert result.data_relative_residual <= 1e-10
    assert result.kkt.projected_gradient_lipschitz_normalised <= 1e-8


def test_underdetermined_correlated_zero_and_near_duplicate_columns() -> None:
    matrix = np.array(
        [
            [1.0, 1.0 + 1e-12, 0.0, 0.5, 0.5000000001, 0.2],
            [0.7, 0.7 + 2e-12, 0.0, 0.1, 0.1000000001, 0.3],
            [0.2, 0.2 - 1e-12, 0.0, 0.4, 0.4000000001, 0.8],
        ]
    )
    truth = np.array([0.0, 2e-5, 0.0, 0.0, 0.0, 3e-5])
    laplacian, square_root = path_laplacian(matrix.shape[1])
    system = build_augmented_system(
        matrix, matrix @ truth, laplacian, square_root, 0.0, 0.0
    )
    result = solve_verified_bounded(system, exact_fit=True, truth=truth)
    assert result.validity_pass, result.validity_failure_reason
    assert np.isfinite(result.x).all()
    assert np.min(result.x) >= 0


def test_positive_ridge_augmented_objective_equivalence() -> None:
    matrix = np.array([[1.0, 0.99, 0.0], [0.0, 0.01, 1.0]])
    observation = np.array([2e-5, 1e-5])
    laplacian, square_root = path_laplacian(3)
    system = build_augmented_system(
        matrix, observation, laplacian, square_root, 1e-3, 0.0
    )
    result = solve_verified_bounded(system)
    diagnostics = objective_diagnostics(system, result.x)
    assert result.validity_pass, result.validity_failure_reason
    assert np.isclose(diagnostics.full, diagnostics.augmented_residual_squared, rtol=1e-12)
    assert diagnostics.graph == 0.0


def test_graph_positive_ridge_augmented_objective_equivalence() -> None:
    matrix = np.array([[1.0, 0.8, 0.0], [0.0, 0.2, 1.0]])
    observation = np.array([2e-5, 1e-5])
    laplacian, square_root = path_laplacian(3)
    factor = validate_laplacian_factor(laplacian, square_root)
    assert factor["symmetric"]
    assert factor["positive_semidefinite"]
    assert factor["factor_reconstructs"]
    system = build_augmented_system(
        matrix, observation, laplacian, square_root, 1e-6, 1e-3
    )
    result = solve_verified_bounded(system)
    assert result.validity_pass, result.validity_failure_reason
    assert result.objective.graph >= 0
    assert result.objective.consistency_relative_error <= 1e-12


def test_active_bound_kkt_diagnostics() -> None:
    matrix = np.eye(3)
    observation = np.array([1.0, -1.0, 0.5])
    x = np.array([1.0, 0.0, 0.5])
    diagnostics = kkt_diagnostics(matrix, observation, x)
    assert diagnostics.primal_abs == 0
    assert diagnostics.stationarity_abs == 0
    assert diagnostics.dual_abs == 0
    assert diagnostics.complementarity_abs == 0
    assert diagnostics.projected_gradient_lipschitz_normalised == 0


def test_success_flag_cannot_override_validity_gate() -> None:
    matrix = np.eye(2)
    observation = np.array([1.0, 2.0])
    laplacian, square_root = path_laplacian(2)
    system = build_augmented_system(matrix, observation, laplacian, square_root, 0.0, 0.0)
    bad = np.array([0.0, 0.0])
    reference = np.array([1.0, 2.0])
    result = assess_bounded_solution(
        system,
        bad,
        backend_success=True,
        backend_status=1,
        backend_message="false success",
        backend_iterations=1,
        backend_function_evaluations=1,
        runtime_seconds=0.0,
        reference_x=reference,
        reference_success=True,
        reference_status=1,
        reference_message="reference",
        reference_iterations=1,
        reference_runtime_seconds=0.0,
        exact_fit=True,
        truth=reference,
    )
    assert not result.validity_pass
    assert "exact_fit_production_residual" in result.validity_failure_reason
    assert "active_coordinate_dual_feasibility" in result.validity_failure_reason


def test_ill_conditioned_regularised_problem_agrees_with_reference_objective() -> None:
    singular_values = np.array([1.0, 1e-4, 1e-8])
    matrix = np.diag(singular_values)
    observation = np.array([1e-5, 2e-9, -1e-12])
    laplacian, square_root = path_laplacian(3)
    system = build_augmented_system(
        matrix, observation, laplacian, square_root, 1e-6, 1e-6
    )
    result = solve_verified_bounded(system)
    assert result.validity_pass, result.validity_failure_reason
    assert result.comparison.objective_gap_protocol <= 1e-10
    assert result.comparison.objective_gap_problem_scaled <= 1e-10
    assert result.kkt.stationarity_normalised <= 1e-8


def test_solver_validity_package_refuses_overwrite(tmp_path) -> None:
    output = tmp_path / "solver_validity"
    output.mkdir()
    (output / "retained.txt").write_text("prior evidence")
    with pytest.raises(FileExistsError, match="Refusing to overwrite"):
        refuse_existing(output)


def test_unrestricted_ridge_satisfies_scaled_objective() -> None:
    matrix = np.array([[1.0, 0.99, 0.0], [0.0, 0.01, 1.0]])
    observation = np.array([2e-5, -1e-5])
    laplacian, square_root = path_laplacian(3)
    system = build_augmented_system(
        matrix, observation, laplacian, square_root, 1e-3, 0.0
    )
    result = solve_verified_unrestricted(system)
    assert result.validity_pass, result.validity_failure_reason
    assert result.stationarity.stationarity_normalised <= 1e-8
    assert result.comparison.objective_gap_problem_scaled <= 1e-10
    assert result.minimum_coefficient < 0


def test_unrestricted_zero_penalty_rank_deficient_tiny_observation() -> None:
    matrix = np.array(
        [
            [1.0, 1.0 + 1e-13, 0.0, 0.0],
            [0.0, 0.0, 1.0, 1.0 - 1e-13],
        ]
    )
    observation = np.array([2e-10, -3e-10])
    laplacian, square_root = path_laplacian(4)
    system = build_augmented_system(
        matrix, observation, laplacian, square_root, 0.0, 0.0
    )
    result = solve_verified_unrestricted(system)
    assert result.validity_pass, result.validity_failure_reason
    assert result.stationarity.stationarity_normalised <= 1e-8
    assert result.reference_stationarity.stationarity_normalised <= 1e-6
    assert result.comparison.objective_gap_problem_scaled <= 1e-10


def test_frozen_configuration_inventory() -> None:
    rows = configurations()
    assert len(rows) == 111
    assert sum(method == "ridge" for method, _, _ in rows) == 10
    assert sum(method == "nnls" for method, _, _ in rows) == 1
    assert sum(method == "positive_ridge" for method, _, _ in rows) == 10
    assert sum(method == "graph_positive_ridge" for method, _, _ in rows) == 90


def test_coefficient_vector_package_retains_every_case(tmp_path) -> None:
    output = tmp_path / "vectors.npz"
    write_vector_package(
        output,
        ["case-a", "case-b"],
        [2, 3],
        [np.array([1.0, 2.0]), np.array([3.0, 4.0, 5.0])],
        [np.array([1.0, 2.0]), np.array([3.0, 4.0, 5.0])],
        [np.zeros(2), np.zeros(3)],
        [np.zeros(2), np.zeros(3)],
        [np.array([1.0, 0.0]), np.array([0.0, 4.0, 0.0])],
    )
    package = np.load(output)
    assert package["case_ids"].tolist() == ["case-a", "case-b"]
    assert package["coefficient_lengths"].tolist() == [2, 3]
    assert package["production_coefficients"].shape == (2, 3)
    assert np.isnan(package["production_coefficients"][0, 2])
