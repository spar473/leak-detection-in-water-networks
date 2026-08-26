"""Shared loading and solving helpers for the parent / exact-reduced arms.

The canonical parent package is deliberately *not* solver-ready: it carries no
demand vector. This module builds the solver-facing parent hydraulic case by
combining

    canonical parent topology and pipe properties
  + parent_experiment lifted consumption demands

under exactly the same fixed-head/source convention the controlled map_reduced
arm already uses: the source node is index 0, its head is the reference head,
and its throughput is recovered from continuity rather than imposed as an
ordinary junction demand.

Two things here are worth knowing before reading the numbers:

1. ``parent_pipes.csv`` carries a ``hazen_williams_r_si`` column, but it is a
   *rounded reporting* value (8 decimals, ~1e-6 relative error). It is never
   used as hydraulic input. Resistances are recomputed with the solver's own
   :meth:`HeadLossModel.compute_resistance_coefficient` so the parent and the
   exact-reduced arm share bit-identical inputs.

2. The project solver roots continuity with ``scipy.optimize.root(method=
   "hybr")``. On the 770-node parent that root-find does not converge from the
   default all-zero start: the parent contains many branches whose true flow is
   exactly zero, and ``dQ/d(dh)`` is unbounded at ``dh = 0``. A deterministic
   damped-Newton pre-solve supplies ``initial_heads``; the project solver is
   still the solver of record and still reports the accepted residual.
"""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla
from core.hydraulics import HeadLossModel
from core.network import WaterNetwork
from core.solver import HydraulicSolver

ROOT = Path(__file__).resolve().parents[2]
STUDY_DIR = ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill"
PARENT_DIR = STUDY_DIR / "parent"
EXPERIMENT_DIR = STUDY_DIR / "parent_experiment"
MAP_REDUCED_DIR = STUDY_DIR / "map_reduced"

SOURCE_PARENT_NODE_ID = "PN0000"
LPS_TO_M3S = 1.0 / 1000.0

#: Solver tolerances used identically for every arm of the comparison.
STRICT_TOLERANCE = 1e-6
ROOT_TOLERANCE = 1e-12


# ---------------------------------------------------------------------------
# provenance guards
# ---------------------------------------------------------------------------


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_manifest(directory: Path, manifest_name: str = "MANIFEST.json") -> dict:
    """Verify every file listed in a package manifest before it is used."""
    manifest_path = directory / manifest_name
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    checked, problems = [], []
    for filename, expected in sorted(manifest["files"].items()):
        path = directory / filename
        if not path.exists():
            problems.append(f"{filename}: missing")
            continue
        actual = sha256_of(path)
        size = path.stat().st_size
        ok = actual == expected["sha256"] and size == expected["bytes"]
        if not ok:
            problems.append(f"{filename}: sha256/bytes mismatch")
        checked.append({"file": filename, "sha256_matches": actual == expected["sha256"]})
    return {
        "manifest": str(manifest_path.relative_to(ROOT)).replace("\\", "/"),
        "manifest_sha256": sha256_of(manifest_path),
        "files_checked": len(checked),
        "all_match": not problems,
        "problems": problems,
    }


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# ---------------------------------------------------------------------------
# parent case
# ---------------------------------------------------------------------------


@dataclass
class ParentCase:
    """The canonical parent made hydraulically executable."""

    node_ids: list[str]
    node_index: dict[str, int]
    pipe_ids: list[str]
    pipe_from: list[str]
    pipe_to: list[str]
    edges: np.ndarray
    length_m: np.ndarray
    diameter_mm: np.ndarray
    roughness_c: np.ndarray
    r: np.ndarray
    r_reported_rounded: np.ndarray
    pipe_source_assets: list[str]
    roles: dict[str, dict]
    protected: set[str]
    demand_node_ids: list[str]
    sensor_parent_node_ids: list[str]
    candidate_parent_node_ids: list[str]
    candidate_ids_by_node: dict[str, list[str]]
    anchor_parent_node_ids: list[str]
    map_reduced_id_by_parent: dict[str, str]

    @property
    def num_nodes(self) -> int:
        return len(self.node_ids)

    @property
    def num_edges(self) -> int:
        return len(self.pipe_ids)

    def pipe_records(self) -> list[dict]:
        """Input records for :class:`~network_design.exact_reduction.ExactReducer`."""
        return [
            {
                "parent_pipe_id": self.pipe_ids[i],
                "from_parent_node_id": self.pipe_from[i],
                "to_parent_node_id": self.pipe_to[i],
                "r": float(self.r[i]),
                "length_m": float(self.length_m[i]),
            }
            for i in range(self.num_edges)
        ]


def load_parent_case() -> ParentCase:
    """Load the canonical parent topology and the controlled experimental roles."""
    nodes = read_csv(PARENT_DIR / "parent_nodes.csv")
    pipes = read_csv(PARENT_DIR / "parent_pipes.csv")
    roles = {row["parent_node_id"]: row for row in read_csv(EXPERIMENT_DIR / "parent_experimental_roles.csv")}
    definition = json.loads((EXPERIMENT_DIR / "parent_experiment_definition.json").read_text(encoding="utf-8"))

    node_ids = [row["parent_node_id"] for row in nodes]
    if node_ids != sorted(node_ids):
        raise ValueError("parent_nodes.csv is expected in sorted parent_node_id order")
    if node_ids[0] != SOURCE_PARENT_NODE_ID:
        raise ValueError(f"{SOURCE_PARENT_NODE_ID} must occupy solver index 0")
    node_index = {node_id: i for i, node_id in enumerate(node_ids)}
    for row in nodes:
        if int(row["node_index"]) != node_index[row["parent_node_id"]]:
            raise ValueError("parent node_index disagrees with row order")

    pipe_ids = [row["parent_pipe_id"] for row in pipes]
    pipe_from = [row["from_parent_node_id"] for row in pipes]
    pipe_to = [row["to_parent_node_id"] for row in pipes]
    length_m = np.array([float(row["length_m"]) for row in pipes], dtype=float)
    diameter_mm = np.array([float(row["diameter_mm"]) for row in pipes], dtype=float)
    roughness_c = np.array([float(row["hazen_williams_c"]) for row in pipes], dtype=float)
    r_reported = np.array([float(row["hazen_williams_r_si"]) for row in pipes], dtype=float)
    # Authoritative resistance: recomputed by the solver's own function, never
    # read from the rounded reporting column.
    r = HeadLossModel.compute_resistance_coefficient(roughness_c, diameter_mm, length_m)

    protected = {n for n, row in roles.items() if row["is_protected"] == "True"}
    demand_node_ids = sorted(n for n, row in roles.items() if row["has_experimental_demand"] == "True")
    anchors = sorted(n for n, row in roles.items() if row["is_comparison_anchor"] == "True")
    map_reduced_id_by_parent = {
        n: row["map_reduced_node_id"] for n, row in roles.items() if row["map_reduced_node_id"]
    }

    return ParentCase(
        node_ids=node_ids,
        node_index=node_index,
        pipe_ids=pipe_ids,
        pipe_from=pipe_from,
        pipe_to=pipe_to,
        edges=np.array(
            [[node_index[a], node_index[b]] for a, b in zip(pipe_from, pipe_to)], dtype=int
        ),
        length_m=length_m,
        diameter_mm=diameter_mm,
        roughness_c=roughness_c,
        r=r,
        r_reported_rounded=r_reported,
        pipe_source_assets=[row["representative_source_asset_id"] for row in pipes],
        roles=roles,
        protected=protected,
        demand_node_ids=demand_node_ids,
        sensor_parent_node_ids=list(definition["sensor_parent_node_ids"]),
        candidate_parent_node_ids=list(definition["leak_candidate_parent_node_ids"]),
        candidate_ids_by_node={
            k: list(v) for k, v in definition["leak_candidate_ids_by_parent_node_id"].items()
        },
        anchor_parent_node_ids=anchors,
        map_reduced_id_by_parent=map_reduced_id_by_parent,
    )


# ---------------------------------------------------------------------------
# demand states
# ---------------------------------------------------------------------------


@dataclass
class DemandStates:
    """The 336 controlled demand states, lifted onto parent node identities."""

    state_ids: list[int]
    clock_times: list[str]
    columns: list[str]
    consumption_lps: np.ndarray  # (states, demand_nodes)
    source_column_lps: np.ndarray  # (states,) the negative balancing accounting value
    demand_node_ids: list[str]

    @property
    def num_states(self) -> int:
        return len(self.state_ids)

    def parent_demand_vector(self, state: int, case: ParentCase) -> np.ndarray:
        """Consumption demands in m3/s on parent node indices.

        The source node is left at exactly 0.0: its negative balancing value is
        an accounting entry, not a junction load, and the solver recovers the
        source throughput from continuity.
        """
        vector = np.zeros(case.num_nodes, dtype=float)
        for position, node_id in enumerate(self.demand_node_ids):
            vector[case.node_index[node_id]] = self.consumption_lps[state, position] * LPS_TO_M3S
        return vector

    def map_reduced_demand_vector(self, state: int, num_nodes: int, index_by_column: dict[str, int]) -> np.ndarray:
        vector = np.zeros(num_nodes, dtype=float)
        for position, node_id in enumerate(self.demand_node_ids):
            column = self.columns[position]
            vector[index_by_column[column]] = self.consumption_lps[state, position] * LPS_TO_M3S
        return vector


def load_demand_states(case: ParentCase) -> DemandStates:
    rows = read_csv(EXPERIMENT_DIR / "parent_experimental_demand_timeseries.csv")
    demand_node_ids = case.demand_node_ids
    columns = [case.map_reduced_id_by_parent[node_id] for node_id in demand_node_ids]
    source_column = case.map_reduced_id_by_parent[SOURCE_PARENT_NODE_ID]

    consumption = np.array(
        [[float(row[column]) for column in columns] for row in rows], dtype=float
    )
    source_values = np.array([float(row[source_column]) for row in rows], dtype=float)
    return DemandStates(
        state_ids=[int(row["hour"]) for row in rows],
        clock_times=[row["clock_time"] for row in rows],
        columns=columns,
        consumption_lps=consumption,
        source_column_lps=source_values,
        demand_node_ids=demand_node_ids,
    )


# ---------------------------------------------------------------------------
# solving
# ---------------------------------------------------------------------------


def newton_presolve(
    edges: np.ndarray,
    r: np.ndarray,
    demands: np.ndarray,
    source_index: int = 0,
    max_iterations: int = 300,
) -> tuple[np.ndarray, float, int]:
    """Damped Newton on the same continuity equations the project solver roots.

    Returns ``(heads, max_abs_continuity_residual, iterations)``. This only
    produces an ``initial_heads`` guess; it never replaces the project solver
    and never changes the equations being solved.

    Three details matter on this network:

    * The Jacobian is a weighted graph Laplacian whose conductances span ~9
      orders of magnitude, because the parent's zero-flow branches want an
      effectively infinite conductance (they must end at ``dh = 0``). A plain
      sparse solve loses most of its digits there, so each Newton step is
      cleaned up with iterative refinement against a single LU factorisation.
    * The line search is decided on the 2-norm - the max-norm stalls on this
      problem - while the max-norm iterate is tracked separately and returned,
      because the max-norm is what the project solver reports.
    * A stalled step raises the refinement count rather than giving up
      immediately, which recovers the handful of demand states that otherwise
      plateau around 1e-11 instead of 1e-16.
    """
    num_nodes = len(demands)
    num_edges = len(edges)
    src, tgt = edges[:, 0], edges[:, 1]
    unknown = np.array([i for i in range(num_nodes) if i != source_index], dtype=int)

    balanced = demands.astype(float, copy=True)
    balanced[source_index] -= balanced.sum()
    scale = max(float(np.abs(balanced[unknown]).sum()), 1e-12)
    flow_floor = scale * 1e-12
    exponent = HeadLossModel.ALPHA

    incidence = sp.csr_matrix(
        (
            np.concatenate([np.ones(num_edges), -np.ones(num_edges)]),
            (
                np.concatenate([src, tgt]),
                np.concatenate([np.arange(num_edges), np.arange(num_edges)]),
            ),
        ),
        shape=(num_nodes, num_edges),
    )
    reduced_incidence = incidence[unknown, :]

    def flows(heads: np.ndarray) -> np.ndarray:
        head_diff = heads[src] - heads[tgt]
        return np.sign(head_diff) * np.power(np.abs(head_diff) / r, 1.0 / exponent)

    def residual(heads: np.ndarray) -> np.ndarray:
        return (incidence @ flows(heads) - balanced)[unknown]

    heads = np.zeros(num_nodes, dtype=float)
    current = residual(heads)
    two_norm = float(np.linalg.norm(current))
    best_inf = float(np.max(np.abs(current)))
    best_heads = heads.copy()
    refinements = 2
    stalls = 0
    iteration = 0

    for iteration in range(1, max_iterations + 1):
        conductance = 1.0 / (
            exponent * r * np.power(np.maximum(np.abs(flows(heads)), flow_floor), exponent - 1.0)
        )
        jacobian = (reduced_incidence @ sp.diags(conductance) @ reduced_incidence.T).tocsc()
        try:
            factorisation = spla.splu(jacobian)
        except Exception:  # pragma: no cover - singular guard
            break
        step = factorisation.solve(-current)
        for _ in range(refinements):
            step = step + factorisation.solve(-current - jacobian @ step)
        if not np.all(np.isfinite(step)):
            break

        candidate = None
        damping = 1.0
        for _ in range(60):
            trial = heads.copy()
            trial[unknown] = heads[unknown] + damping * step
            trial_residual = residual(trial)
            trial_norm = float(np.linalg.norm(trial_residual))
            if candidate is None or trial_norm < candidate[2]:
                candidate = (trial, trial_residual, trial_norm)
            if trial_norm < two_norm:
                break
            damping *= 0.5

        if candidate is not None and candidate[2] < two_norm:
            heads, current, two_norm = candidate
            stalls = 0
            infinity_norm = float(np.max(np.abs(current)))
            if infinity_norm < best_inf:
                best_inf, best_heads = infinity_norm, heads.copy()
        else:
            stalls += 1
            refinements += 3
            if stalls >= 3:
                break
        if best_inf <= scale * 1e-15:
            break

    return best_heads, best_inf, iteration


@dataclass
class ArmSolver:
    """A solver-facing arm (parent, exact_reduced or map_reduced)."""

    name: str
    node_ids: list[str]
    network: WaterNetwork
    solver: HydraulicSolver
    edges: np.ndarray
    r: np.ndarray

    def solve_state(self, demands: np.ndarray) -> dict:
        warm, warm_residual, warm_iterations = newton_presolve(self.edges, self.r, demands)
        result = self.solver.solve(demands, initial_heads=warm)
        result["warm_start_residual"] = warm_residual
        result["warm_start_iterations"] = warm_iterations
        return result


def build_arm(
    name: str,
    node_ids: list[str],
    edges: np.ndarray,
    length_m: np.ndarray,
    diameter_mm: np.ndarray,
    roughness_c: np.ndarray,
    explicit_r: np.ndarray | None = None,
) -> ArmSolver:
    """Assemble a `WaterNetwork` + `HydraulicSolver` with the shared conventions."""
    params = {
        "roughness": np.asarray(roughness_c, dtype=float),
        "diameter": np.asarray(diameter_mm, dtype=float),
        "length": np.asarray(length_m, dtype=float),
    }
    if explicit_r is not None:
        params["hazen_williams_r_si"] = np.asarray(explicit_r, dtype=float)
    network = WaterNetwork(
        np.arange(len(node_ids)), np.asarray(edges, dtype=int), np.zeros(len(node_ids)), params
    )
    network.validate(source_node=0, require_connected=True)
    solver = HydraulicSolver(network, tolerance=STRICT_TOLERANCE, root_tolerance=ROOT_TOLERANCE)
    return ArmSolver(
        name=name,
        node_ids=list(node_ids),
        network=network,
        solver=solver,
        edges=np.asarray(edges, dtype=int),
        r=solver.r,
    )


def solve_all_states(
    arm: ArmSolver,
    demand_vectors: np.ndarray,
    progress_every: int = 48,
) -> dict:
    """Solve every controlled demand state, recording convergence evidence."""
    states = demand_vectors.shape[0]
    heads = np.zeros((states, len(arm.node_ids)), dtype=float)
    flows = np.zeros((states, arm.edges.shape[0]), dtype=float)
    residuals = np.zeros(states, dtype=float)
    iterations = np.zeros(states, dtype=int)
    converged = np.zeros(states, dtype=bool)
    source_flow = np.zeros(states, dtype=float)
    balance_error = np.zeros(states, dtype=float)
    warm_start_residuals = np.zeros(states, dtype=float)
    messages: set[str] = set()

    for state in range(states):
        demands = demand_vectors[state]
        result = arm.solve_state(demands)
        heads[state] = result["heads"]
        flows[state] = result["flows"]
        residuals[state] = result["residual"]
        iterations[state] = result["iterations"]
        converged[state] = bool(result["converged"])
        source_flow[state] = -float(result["balanced_demands"][0])
        balance_error[state] = abs(float(result["balanced_demands"][0]) + float(demands.sum()))
        warm_start_residuals[state] = float(result["warm_start_residual"])
        messages.add(str(result["message"]))
        if progress_every and (state + 1) % progress_every == 0:
            print(
                f"    {arm.name}: {state + 1}/{states} states, "
                f"max residual so far {float(np.max(residuals[: state + 1])):.3e}",
                flush=True,
            )

    return {
        "heads": heads,
        "flows": flows,
        "residuals": residuals,
        "iterations": iterations,
        "converged": converged,
        "source_flow_m3s": source_flow,
        "source_balance_error_m3s": balance_error,
        "warm_start_residuals": warm_start_residuals,
        "messages": sorted(messages),
    }
