from __future__ import annotations

import sys
from pathlib import Path

import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.graph_structured_inverse import (  # noqa: E402
    combinatorial_laplacian,
    scaled_system,
    solution_spread,
    solve_graph_positive_ridge,
)


def test_path_graph_laplacian_and_square_root() -> None:
    graph = nx.path_graph(3)
    laplacian, square_root, radius = combinatorial_laplacian(graph, [0, 1, 2])
    expected = np.array([[1, -1, 0], [-1, 2, -1], [0, -1, 1]], dtype=float) / 3.0
    assert np.allclose(laplacian, expected)
    assert np.allclose(square_root.T @ square_root, laplacian)
    assert np.isclose(radius, 3.0)


def test_zero_penalties_match_nonnegative_exact_solution() -> None:
    matrix = np.eye(3)
    y = np.array([1.0, 0.0, 2.0])
    graph = nx.path_graph(3)
    _, square_root, _ = combinatorial_laplacian(graph, [0, 1, 2])
    result = solve_graph_positive_ridge(matrix, y, square_root, 0.0, 0.0)
    assert result.success
    assert np.allclose(result.x, y, atol=1e-10)


def test_graph_penalty_smooths_adjacent_coefficients() -> None:
    matrix = np.eye(3)
    y = np.array([1.0, 0.0, 0.0])
    graph = nx.path_graph(3)
    laplacian, square_root, _ = combinatorial_laplacian(graph, [0, 1, 2])
    unregularised = solve_graph_positive_ridge(matrix, y, square_root, 0.0, 0.0).x
    smoothed = solve_graph_positive_ridge(matrix, y, square_root, 0.0, 1.0).x
    assert smoothed @ laplacian @ smoothed < unregularised @ laplacian @ unregularised
    assert smoothed[1] > 0


def test_candidate_principal_submatrix_matches_zero_embedding() -> None:
    graph = nx.path_graph(4)
    laplacian, _, _ = combinatorial_laplacian(graph, [0, 1, 2, 3])
    candidate = [0, 2]
    principal = laplacian[np.ix_(candidate, candidate)]
    x_candidate = np.array([2.0, 3.0])
    x_full = np.array([2.0, 0.0, 3.0, 0.0])
    assert np.isclose(x_candidate @ principal @ x_candidate, x_full @ laplacian @ x_full)


def test_scaling_and_spread_are_well_defined() -> None:
    matrix_s, y_s, scale = scaled_system(np.eye(2), np.array([1.0, 2.0]))
    assert scale > 0
    assert matrix_s.shape == (2, 2)
    assert y_s.shape == (2,)
    sparse = solution_spread(np.array([1.0, 0.0, 0.0]))
    diffuse = solution_spread(np.ones(3))
    assert sparse["effective_support_size"] == 1.0
    assert np.isclose(diffuse["effective_support_size"], 3.0)
    assert diffuse["normalised_entropy"] > sparse["normalised_entropy"]
