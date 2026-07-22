"""Graph-Laplacian regularised non-negative inverse solver."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

import networkx as nx
import numpy as np
from scipy.optimize import lsq_linear


@dataclass(frozen=True)
class GraphInverseResult:
    x: np.ndarray
    success: bool
    status: int
    message: str
    iterations: int | None
    elapsed_seconds: float
    scaled_residual_norm: float
    optimality: float


def scaled_system(matrix: np.ndarray, observation: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """Apply the preregistered RMS/Frobenius objective scaling."""
    matrix = np.asarray(matrix, dtype=float)
    observation = np.asarray(observation, dtype=float)
    if matrix.ndim != 2 or observation.shape != (matrix.shape[0],):
        raise ValueError("Expected A with shape (m, p) and y with shape (m,).")
    scale = float(np.linalg.norm(matrix) / np.sqrt(matrix.shape[0] * matrix.shape[1]))
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Sensitivity RMS scale must be finite and positive.")
    divisor = np.sqrt(matrix.shape[0]) * scale
    return matrix / divisor, observation / divisor, scale


def combinatorial_laplacian(
    graph: nx.Graph,
    node_ids: list[int],
) -> tuple[np.ndarray, np.ndarray, float]:
    """Build the unweighted, spectral-radius-normalised Laplacian and square root."""
    simple = nx.Graph()
    simple.add_nodes_from(int(node) for node in node_ids)
    allowed = set(simple.nodes)
    simple.add_edges_from(
        (int(u), int(v))
        for u, v in graph.edges()
        if int(u) in allowed and int(v) in allowed and int(u) != int(v)
    )
    adjacency = nx.to_numpy_array(simple, nodelist=node_ids, weight=None, dtype=float)
    laplacian = np.diag(adjacency.sum(axis=1)) - adjacency
    eigenvalues, eigenvectors = np.linalg.eigh(laplacian)
    radius = float(np.max(eigenvalues))
    if not np.isfinite(radius) or radius <= 0:
        raise ValueError("Laplacian spectral radius must be finite and positive.")
    normalised = laplacian / radius
    values, vectors = np.linalg.eigh(normalised)
    threshold = 1e-12 * float(np.max(values))
    values = np.where(values > threshold, values, 0.0)
    square_root = np.diag(np.sqrt(values)) @ vectors.T
    return normalised, square_root, radius


def solve_graph_positive_ridge(
    matrix: np.ndarray,
    observation: np.ndarray,
    laplacian_sqrt: np.ndarray,
    lambda_value: float,
    gamma_value: float,
    *,
    tolerance: float = 1e-10,
    max_iterations: int = 1000,
) -> GraphInverseResult:
    """Solve the frozen augmented bounded least-squares objective."""
    if lambda_value < 0 or gamma_value < 0:
        raise ValueError("lambda and gamma must be non-negative.")
    matrix_s, observation_s, _ = scaled_system(matrix, observation)
    p = matrix.shape[1]
    if laplacian_sqrt.shape != (p, p):
        raise ValueError("Laplacian factor does not match the inverse space.")
    blocks = [matrix_s]
    targets = [observation_s]
    if lambda_value > 0:
        blocks.append(np.sqrt(lambda_value) * np.eye(p))
        targets.append(np.zeros(p))
    if gamma_value > 0:
        blocks.append(np.sqrt(gamma_value) * laplacian_sqrt)
        targets.append(np.zeros(p))
    augmented = np.vstack(blocks)
    target = np.concatenate(targets)
    started = perf_counter()
    result = lsq_linear(
        augmented,
        target,
        bounds=(0.0, np.inf),
        method="trf",
        tol=tolerance,
        lsq_solver="exact",
        max_iter=max_iterations,
    )
    elapsed = perf_counter() - started
    x = np.asarray(result.x, dtype=float)
    valid = bool(result.success and np.all(np.isfinite(x)) and np.min(x) >= -1e-12)
    x = np.clip(x, 0.0, None)
    return GraphInverseResult(
        x=x,
        success=valid,
        status=int(result.status),
        message=str(result.message),
        iterations=None if result.nit is None else int(result.nit),
        elapsed_seconds=float(elapsed),
        scaled_residual_norm=float(np.linalg.norm(matrix_s @ x - observation_s)),
        optimality=float(result.optimality),
    )


def solution_spread(x: np.ndarray) -> dict[str, float | int]:
    """Return support/spread diagnostics used by the oversmoothing analysis."""
    x = np.clip(np.asarray(x, dtype=float), 0.0, None)
    l1 = float(np.linalg.norm(x, 1))
    l2 = float(np.linalg.norm(x, 2))
    active = int(np.sum(x > 1e-8))
    effective = float((l1 / l2) ** 2) if l2 > 0 else 0.0
    if l1 > 0:
        probabilities = x[x > 0] / l1
        entropy = float(-np.sum(probabilities * np.log(probabilities)))
        normalised_entropy = entropy / np.log(len(x)) if len(x) > 1 else 0.0
    else:
        normalised_entropy = 0.0
    return {
        "solution_l1": l1,
        "solution_l2": l2,
        "nonzero_count": active,
        "effective_support_size": effective,
        "normalised_entropy": float(normalised_entropy),
    }
