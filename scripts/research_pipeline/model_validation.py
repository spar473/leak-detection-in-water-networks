"""Model-validation layer for the point-estimation study.

This module answers a question that logically precedes every estimator
comparison: *what location information does this sensor configuration actually
contain?* Only once that is established does asking whether an estimator
extracts it correctly become a meaningful question.

Three notions of candidate indistinguishability are kept deliberately separate,
because conflating them is what turns a property of the sensor layout into an
apparent estimator failure.

``structural`` (topological, exact)
    Two candidates are structurally equivalent when a cut vertex separates one
    from every anchor -- the source and all sensors. Every drop of a leak in a
    sensor-free pendant component must pass through its attachment vertex, so
    the induced flow field *outside* that component is identical to that of a
    leak at the attachment vertex, and no sensor sees the difference. This is
    provable from the graph alone. It holds at every leak magnitude, at every
    noise level, under any forward model, and no estimator of any kind can break
    it. It is the irreducible floor.

``hydraulic`` (nonlinear, numerical)
    Two candidates are hydraulically equivalent when the observation generated
    by a leak at one is reproduced, to within the solver's own numerical floor,
    by an amplitude-fitted leak at the other under the *full nonlinear model*.
    This is the empirical ground truth: it depends on no Jacobian and no
    linearisation. It should recover the structural classes, and may add pairs
    that are equivalent for hydraulic reasons the topology alone does not show.

``signature`` (sensitivity-column cosine)
    Two candidates whose columns of ``A`` are nearly parallel. This is the
    weakest notion and the only one that depends on how ``A`` was built. A pair
    can appear separable here purely because finite-difference truncation error
    contributed a spurious perpendicular component -- precisely the failure mode
    :func:`finite_difference_sweep` exists to detect.

Reporting exact-node recovery without conditioning on the structural classes
charges a property of the sensor layout to the estimator's account.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import networkx as nx
import numpy as np
from scipy.optimize import least_squares

# --- structural (topological) equivalence ------------------------------------


def anchor_nodes(sensor_nodes: list[int], source_node: int = 0) -> set[int]:
    """Nodes at which the network state is observed or held fixed.

    Sensors are observed directly; the source is the reference head and the
    compensating supply point. A leak is hidden only when it is separated from
    *all* of these.
    """
    return {int(source_node), *(int(node) for node in sensor_nodes)}


def structural_equivalence_classes(
    graph: nx.Graph,
    sensor_nodes: list[int],
    source_node: int = 0,
) -> dict[int, int]:
    """Map every node to the attachment vertex that makes it observationally identical.

    A node keeps its own identity unless some cut vertex ``p`` separates it from
    every anchor, in which case the whole sensor-free component is folded onto
    ``p``. Returns ``{node: representative}``; a node that is its own
    representative is distinguishable from all others by this argument.

    The fold is applied transitively, so a pendant hanging off a pendant
    collapses all the way onto the anchor-bearing core.
    """
    anchors = anchor_nodes(sensor_nodes, source_node)
    representative = {int(node): int(node) for node in graph.nodes}

    for cut_vertex in nx.articulation_points(graph):
        reduced = graph.copy()
        reduced.remove_node(cut_vertex)
        for component in nx.connected_components(reduced):
            if component & anchors:
                continue
            for node in component:
                representative[int(node)] = int(cut_vertex)

    for node in list(representative):
        seen = {node}
        current = representative[node]
        while current != representative[current] and current not in seen:
            seen.add(current)
            current = representative[current]
        representative[node] = current
    return representative


def classes_from_representatives(representative: dict[int, int], members: list[int]) -> list[list[int]]:
    """Group ``members`` by shared representative. Sorted and deterministic."""
    grouped: dict[int, list[int]] = {}
    for node in members:
        grouped.setdefault(int(representative[int(node)]), []).append(int(node))
    return sorted((sorted(group) for group in grouped.values()), key=lambda group: group[0])


def classes_from_pairs(members: list[int], equivalent: np.ndarray) -> list[list[int]]:
    """Connected components of a boolean equivalence matrix over ``members``."""
    order = [int(node) for node in members]
    graph = nx.Graph()
    graph.add_nodes_from(range(len(order)))
    rows, columns = np.nonzero(np.asarray(equivalent, dtype=bool))
    graph.add_edges_from((int(r), int(c)) for r, c in zip(rows, columns) if r < c)
    return sorted(
        (sorted(order[index] for index in component) for component in nx.connected_components(graph)),
        key=lambda group: group[0],
    )


def structural_ceiling(classes: list[list[int]]) -> float:
    """Best achievable *raw* exact-node accuracy under uniform tie-breaking.

    Within an equivalent class of size ``m`` no evidence whatsoever separates the
    members, so the best any estimator can do is choose uniformly and be right
    with probability ``1/m``. Summing over candidates gives ``n_classes /
    n_candidates``. Degeneracy-aware accuracy has a ceiling of 1.0 by
    construction, which is why it is the metric worth reporting.
    """
    total = sum(len(group) for group in classes)
    if total == 0:
        return float("nan")
    return float(len(classes)) / float(total)


def representative_lookup(classes: list[list[int]]) -> dict[int, int]:
    """Map each member to its class's lowest-numbered member, for metric folding."""
    lookup: dict[int, int] = {}
    for group in classes:
        for node in group:
            lookup[int(node)] = int(group[0])
    return lookup


# --- hydraulic (nonlinear) equivalence ---------------------------------------


@dataclass
class HydraulicProbe:
    """Warm-started nonlinear observation generator for one parameter set.

    Every response is taken relative to a single shared baseline solve, matching
    the convention in ``model_mismatch.simulate_observation``, and every leaked
    solve is warm-started from that baseline. The warm start is a speed measure
    only; :func:`solver_numerical_floor` verifies it does not move the answer.
    """

    solver: object
    demands: np.ndarray
    sensor_nodes: list[int]
    baseline_heads: np.ndarray = field(init=False)
    baseline_record: dict = field(init=False)

    def __post_init__(self) -> None:
        self.demands = np.asarray(self.demands, dtype=float)
        self.sensor_nodes = [int(node) for node in self.sensor_nodes]
        baseline = self.solver.solve(self.demands, leaks=None)
        if not baseline.get("converged", False):
            raise RuntimeError("baseline hydraulic solve did not converge")
        self.baseline_heads = np.asarray(baseline["heads"], dtype=float)
        self.baseline_record = baseline

    def full_heads(self, node: int, magnitude: float) -> tuple[np.ndarray, dict]:
        """All-node head residual plus the raw solver record."""
        leaks = np.zeros(self.solver.num_nodes, dtype=float)
        leaks[int(node)] = float(magnitude)
        solution = self.solver.solve(self.demands, leaks=leaks, initial_heads=self.baseline_heads)
        heads = np.asarray(solution["heads"], dtype=float)
        return heads - self.baseline_heads, solution

    def response(self, node: int, magnitude: float) -> np.ndarray:
        """Sensor head residual for a single leak, relative to the shared baseline."""
        residual, _ = self.full_heads(node, magnitude)
        return residual[self.sensor_nodes]


def fit_magnitude(
    probe: HydraulicProbe,
    node: int,
    observation: np.ndarray,
    initial_magnitude: float,
    xtol: float = 1e-15,
    ftol: float = 1e-15,
) -> dict:
    """Solve ``min_{q >= 0} ||observation - f_NL(q e_node)||_2``.

    The starting point is supplied by the caller rather than derived from ``A``
    inside this routine, so the search itself carries no linear dependency; it is
    an exhaustive per-candidate fit, not a shortlist refinement.
    """
    observation = np.asarray(observation, dtype=float)
    evaluations = {"count": 0}

    def residual(parameters: np.ndarray) -> np.ndarray:
        evaluations["count"] += 1
        return probe.response(int(node), max(float(parameters[0]), 0.0)) - observation

    result = least_squares(
        residual,
        x0=[max(float(initial_magnitude), 0.0)],
        bounds=([0.0], [np.inf]),
        xtol=xtol,
        ftol=ftol,
        gtol=None,
    )
    return {
        "node": int(node),
        "magnitude": float(result.x[0]),
        "residual_norm": float(np.linalg.norm(result.fun)),
        "n_evaluations": int(evaluations["count"]),
        "converged": bool(result.success),
        "status": int(result.status),
    }


def hydraulic_equivalence_matrix(
    probe: HydraulicProbe,
    candidates: list[int],
    magnitude: float,
    initial_magnitudes: dict[int, float] | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Relative residual of explaining each candidate's observation by every other.

    Returns ``(relative_residual, fitted_magnitude)``, both ``(n, n)`` with rows
    indexing the candidate that *generated* the observation and columns the
    candidate being fitted to it. Entry ``[i, j]`` near the solver's numerical
    floor means a leak at ``j`` reproduces a leak at ``i`` exactly, as far as
    these sensors can tell -- under the full nonlinear model, with no Jacobian
    involved anywhere.
    """
    candidates = [int(node) for node in candidates]
    size = len(candidates)
    relative = np.full((size, size), np.nan, dtype=float)
    fitted = np.full((size, size), np.nan, dtype=float)

    for row, source in enumerate(candidates):
        observation = probe.response(source, magnitude)
        scale = float(np.linalg.norm(observation))
        for column, target in enumerate(candidates):
            start = magnitude if initial_magnitudes is None else initial_magnitudes.get(target, magnitude)
            outcome = fit_magnitude(probe, target, observation, start)
            fitted[row, column] = outcome["magnitude"]
            relative[row, column] = outcome["residual_norm"] / scale if scale > 0.0 else np.nan
    return relative, fitted


def solver_numerical_floor(
    probe: HydraulicProbe,
    candidates: list[int],
    magnitude: float,
    perturbation: float = 1e-3,
) -> dict:
    """Measure how reproducible a sensor response is under irrelevant changes.

    The same physical question is asked three ways -- warm-started from the
    baseline, cold-started, and warm-started from a perturbed initial guess. The
    physics is identical, so any spread is pure numerics. That spread, not a
    chosen constant, is what sets the tie tolerance below which two candidate
    objectives cannot honestly be ordered.
    """
    spreads: list[float] = []
    relative_spreads: list[float] = []
    for node in candidates:
        warm = probe.response(node, magnitude)
        leaks = np.zeros(probe.solver.num_nodes, dtype=float)
        leaks[int(node)] = float(magnitude)
        cold_solution = probe.solver.solve(probe.demands, leaks=leaks)
        cold = (np.asarray(cold_solution["heads"], dtype=float) - probe.baseline_heads)[probe.sensor_nodes]
        shifted_start = probe.baseline_heads + perturbation
        shifted_solution = probe.solver.solve(probe.demands, leaks=leaks, initial_heads=shifted_start)
        shifted = (np.asarray(shifted_solution["heads"], dtype=float) - probe.baseline_heads)[probe.sensor_nodes]

        stack = np.vstack([warm, cold, shifted])
        spread = float(np.max(np.linalg.norm(stack - stack.mean(axis=0), axis=1)))
        scale = float(np.linalg.norm(warm))
        spreads.append(spread)
        relative_spreads.append(spread / scale if scale > 0.0 else np.nan)

    return {
        "absolute_spread_max": float(np.nanmax(spreads)),
        "absolute_spread_median": float(np.nanmedian(spreads)),
        "relative_spread_max": float(np.nanmax(relative_spreads)),
        "relative_spread_median": float(np.nanmedian(relative_spreads)),
        "n_candidates": len(candidates),
        "magnitude": float(magnitude),
    }


def residual_components(solver, solution: dict) -> dict:
    """Split the solver's reported residual into its two physical parts.

    ``HydraulicSolver.solve`` returns ``max(continuity, energy)``, which mixes
    m^3/s with metres and cannot be compared against a single tolerance in any
    principled way. This recomputes both from the returned heads and flows and
    reports them separately, without touching the production solver -- the units
    problem is documented and measured here rather than silently rewritten.
    """
    from core.hydraulics import HeadLossModel

    heads = np.asarray(solution["heads"], dtype=float)
    flows = np.asarray(solution["flows"], dtype=float)
    demands = np.asarray(solution["balanced_demands"], dtype=float)
    continuity = solver.B @ flows - demands
    head_difference = heads[solver.edge_src_idx] - heads[solver.edge_tgt_idx]
    energy = head_difference - HeadLossModel.head_loss(flows, solver.r)
    return {
        "continuity_residual_m3s": float(np.max(np.abs(continuity))) if continuity.size else 0.0,
        "energy_residual_m": float(np.max(np.abs(energy))) if energy.size else 0.0,
        "reported_residual": float(solution.get("residual", np.nan)),
        "iterations": int(solution.get("iterations", 0)),
        "converged": bool(solution.get("converged", False)),
    }


# --- sensitivity-matrix construction and its convergence ----------------------


def build_jacobian(
    probe: HydraulicProbe,
    epsilon: float,
    scheme: str = "forward",
) -> np.ndarray:
    """Finite-difference Jacobian ``dh/dl`` at the zero-leak baseline.

    ``forward`` reproduces the production convention in
    ``core.sensitivity.SensitivityAnalyzer`` (truncation error ``O(epsilon)``);
    ``central`` is the ``O(epsilon**2)`` alternative. Both warm-start from the
    baseline heads, as the production path does.
    """
    if scheme not in {"forward", "central"}:
        raise ValueError(f"unknown scheme: {scheme}")
    num_nodes = probe.solver.num_nodes
    columns = np.zeros((len(probe.sensor_nodes), num_nodes), dtype=float)
    for node in range(num_nodes):
        if scheme == "forward":
            plus = probe.response(node, epsilon)
            columns[:, node] = plus / epsilon
        else:
            plus = probe.response(node, epsilon)
            minus = probe.response(node, -epsilon)
            columns[:, node] = (plus - minus) / (2.0 * epsilon)
    return columns


def column_cosines(A: np.ndarray, candidates: list[int]) -> np.ndarray:
    """Pairwise cosine of the candidate columns of ``A``."""
    block = np.asarray(A, dtype=float)[:, [int(node) for node in candidates]]
    norms = np.linalg.norm(block, axis=0, keepdims=True)
    safe = np.where(norms > 0.0, norms, 1.0)
    normalised = block / safe
    return np.clip(normalised.T @ normalised, -1.0, 1.0)


def linearisation_error(
    probe: HydraulicProbe,
    A: np.ndarray,
    node: int,
    magnitude: float,
) -> dict:
    """Relative departure of the nonlinear response from its linear surrogate.

    ``E_lin = ||f_NL(q e_j) - q a_j|| / ||f_NL(q e_j)||``. This is the quantity
    that decides how much of the linear estimators' error is attributable to the
    forward model rather than to the estimator.
    """
    observed = probe.response(node, magnitude)
    predicted = float(magnitude) * np.asarray(A, dtype=float)[:, int(node)]
    scale = float(np.linalg.norm(observed))
    return {
        "node": int(node),
        "magnitude": float(magnitude),
        "observed_norm": scale,
        "absolute_error": float(np.linalg.norm(observed - predicted)),
        "relative_error": float(np.linalg.norm(observed - predicted) / scale) if scale > 0.0 else np.nan,
    }
