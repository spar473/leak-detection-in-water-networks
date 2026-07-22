"""Reusable infrastructure for the EPANET large-network closure workstream.

The module consumes the frozen Phase 3 network family without modifying it.
It keeps hydraulic convergence, matrix completeness, and linear inverse
identifiability as separate outcomes and writes all artifacts atomically.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd
from scipy.optimize import nnls

ROOT = Path(__file__).resolve().parents[1]
FORWARD = ROOT / "forward-model-refined"
INVERSE = ROOT / "inverse-model"
SCRIPTS = ROOT / "scripts"
for import_path in (ROOT, SCRIPTS, FORWARD, INVERSE):
    if str(import_path) not in sys.path:
        sys.path.insert(0, str(import_path))

from core.hydraulics import HeadLossModel  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from metrics.ambiguity import ambiguity_families, sensitivity_column_correlation  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

from scripts import generate_realistic_map_network as network_generator  # noqa: E402
from scripts.run_phase3_cross_seed_validation import (  # noqa: E402
    CONFIGURATIONS,
    EPSILON,
    SEEDS,
    flow_initial_heads,
)
from scripts.validate_external_hydraulics import build_wntr_canonical_network  # noqa: E402

WORKSTREAM_ID = "epanet_large_network_closure_v1"
DEFAULT_OUTPUT = ROOT / "results" / "workstreams" / WORKSTREAM_ID
PHASE3_ROOT = ROOT / "results" / "next_phase" / "cross_seed_generalisation_v1"
ENGINE_LABELS = ("local_zero_start", "local_flow_initialised", "epanet_matched")
EVIDENCE_LABELS = (
    "matched_hydraulic_comparison",
    "linear_identifiability_diagnostic",
    "candidate_conditional",
    "all_node",
    "complete_matrix",
    "partial_matrix",
    "failed_matrix",
)
AMBIGUITY_THRESHOLDS = (0.95, 0.98, 0.999)
EPANET_CONTINUITY_TOLERANCE_M3S = 1e-8
LOCAL_TOLERANCE_M3S = 1e-6
ROOT_TOLERANCE = 1e-9
POSITIVE_RIDGE_ALPHA = 1e-12

LAYOUT_DIRS = (
    "config",
    "manifests",
    "inventory",
    "hydraulics",
    "matrices/epanet",
    "matrices/local_zero_start",
    "matrices/local_flow_initialised",
    "matrices/metadata",
    "identifiability",
    "inverse",
    "summaries",
    "figures/paper",
    "figures/report",
    "figures/presentation",
    "figures/source_data",
    "tables/paper",
    "tables/report",
    "tables/source_data",
    "logs/stage_logs",
    "logs/failure_traces",
    "scratch",
)

HYDRAULIC_STATUS_COLUMNS = [
    "network_id", "seed", "network_size", "engine", "candidate_node", "perturbation_m3s",
    "units", "backend_success", "primary_converged", "finite_state", "solver_code",
    "warning_code", "exception_type", "exception_message", "iterations_or_evaluations",
    "continuity_linf_m3s", "project_residual", "elapsed_seconds", "message", "matrix_status",
    "matrix_column_complete", "complete_column_count", "expected_column_count",
    "flow_initial_head_energy_linf_m",
]


def utc_now() -> str:
    """Return an ISO-8601 UTC timestamp."""

    return datetime.now(UTC).isoformat()


def repository_relative(path: Path) -> str:
    """Return a portable repository-relative path when possible."""

    try:
        return path.resolve().relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return path.resolve().as_posix()


def workstream_id_for_output(output: Path) -> str:
    """Return the versioned closure identity without changing v1 defaults."""

    if output.name == "epanet_large_network_closure_v2":
        return output.name
    return WORKSTREAM_ID


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stable_json(payload: Any) -> str:
    return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"


def _temporary_peer(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    return path.with_name(f".{path.name}.{os.getpid()}.tmp")


def atomic_write_text(path: Path, text: str) -> None:
    """Write UTF-8 text with an atomic same-directory rename."""

    temporary = _temporary_peer(path)
    try:
        temporary.write_text(text, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def atomic_write_json(path: Path, payload: Any) -> None:
    atomic_write_text(path, stable_json(payload))
    json.loads(path.read_text(encoding="utf-8"))


def atomic_write_csv(path: Path, frame: pd.DataFrame) -> None:
    """Write a CSV atomically and immediately validate that it parses."""

    if len(frame.columns) == 0:
        raise ValueError(f"CSV schema is required even when no rows exist: {path}")
    temporary = _temporary_peer(path)
    try:
        frame.to_csv(temporary, index=False, lineterminator="\n")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    pd.read_csv(path, nrows=1)


def atomic_save_npy(path: Path, array: np.ndarray) -> None:
    """Write a NumPy array atomically and validate shape and values."""

    temporary = _temporary_peer(path).with_suffix(".tmp.npy")
    try:
        np.save(temporary, np.asarray(array, dtype=float), allow_pickle=False)
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    loaded = np.load(path, allow_pickle=False)
    if loaded.shape != np.asarray(array).shape:
        raise RuntimeError(f"Array validation failed for {path}")


def merge_csv_rows(path: Path, rows: list[dict[str, Any]], keys: Sequence[str]) -> None:
    """Merge rows into a deterministic ledger without duplicate identities."""

    incoming = pd.DataFrame(rows)
    if path.exists():
        existing = pd.read_csv(path, keep_default_na=False)
        incoming = pd.concat([existing, incoming], ignore_index=True, sort=False)
    if incoming.empty:
        return
    incoming = incoming.drop_duplicates(subset=list(keys), keep="last")
    incoming = incoming.sort_values(list(keys), kind="stable").reset_index(drop=True)
    atomic_write_csv(path, incoming)


def ensure_output_tree(output: Path, *, resume: bool = False) -> None:
    """Create the canonical tree and refuse a non-empty root unless resuming."""

    if output.exists() and any(output.iterdir()) and not resume:
        raise FileExistsError(f"Refusing to overwrite non-empty workstream directory: {output}")
    output.mkdir(parents=True, exist_ok=True)
    for relative in LAYOUT_DIRS:
        (output / relative).mkdir(parents=True, exist_ok=True)


def initialise_empty_ledgers(output: Path) -> None:
    """Create required, schema-bearing ledgers before any solver is executed."""

    baseline_columns = [column for column in HYDRAULIC_STATUS_COLUMNS if column not in {
        "candidate_node", "perturbation_m3s", "units", "matrix_column_complete"
    }]
    for path, columns in (
        (output / "hydraulics/baseline_status.csv", baseline_columns),
        (output / "hydraulics/perturbation_status.csv", HYDRAULIC_STATUS_COLUMNS),
        (output / "hydraulics/warnings_and_failures.csv", HYDRAULIC_STATUS_COLUMNS),
    ):
        if not path.exists():
            atomic_write_csv(path, pd.DataFrame(columns=columns))


def network_stem(seed: int, size: int, engine: str) -> str:
    if engine not in ENGINE_LABELS:
        raise ValueError(f"Unknown engine label: {engine}")
    return f"n{int(size)}_seed_{int(seed)}_{engine}"


def parse_network_id(network_id: str) -> tuple[int, int]:
    seed_text, size_text = network_id.split(":", 1)
    return int(seed_text.removeprefix("seed_")), int(size_text.removeprefix("n"))


def graph_from_data(data: dict[str, Any]) -> nx.Graph:
    graph = nx.Graph()
    for node in data["nodes"]:
        graph.add_node(
            int(node["id"]),
            x_web=float(node.get("x", 0.0)),
            y_web=float(node.get("y", 0.0)),
        )
    for edge in data["edges"]:
        graph.add_edge(
            int(edge["source"]),
            int(edge["target"]),
            length=float(edge.get("length", 1.0)),
        )
    return graph


def unique_candidate_nodes(candidate_path: Path) -> list[int]:
    frame = pd.read_csv(candidate_path)
    column = "node_index" if "node_index" in frame.columns else "node_id"
    return sorted({int(value) for value in frame[column]})


def build_phase3_inventory(output: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Inventory all 25 frozen Phase 3 networks and all 80 sensor designs."""

    original = pd.read_csv(PHASE3_ROOT / "network_manifest.csv", keep_default_na=False)
    original_by_id = {str(row.network_id): row for row in original.itertuples(index=False)}
    network_rows: list[dict[str, Any]] = []
    sensor_rows: list[dict[str, Any]] = []
    candidate_rows: list[dict[str, Any]] = []
    hash_entries: dict[str, dict[str, Any]] = {}

    for seed in SEEDS:
        for size, (sensor_counts, expected_candidate_count) in CONFIGURATIONS.items():
            network_id = f"seed_{seed}:n{size}"
            network_dir = PHASE3_ROOT / "networks" / f"seed_{seed}" / f"n{size}"
            network_path = network_dir / "network.json"
            candidate_path = network_dir / "leak_candidates.csv"
            data = json.loads(network_path.read_text(encoding="utf-8"))
            graph = graph_from_data(data)
            source = int(data["metadata"].get("source_node", 0))
            original_row = original_by_id[network_id]
            original_status = str(original_row.hydraulic_projection_status)
            matrix_path = network_dir / "full_sensitivity.npy"
            candidates = pd.read_csv(candidate_path)
            candidate_column = "node_index" if "node_index" in candidates.columns else "node_id"

            network_rows.append(
                {
                    "network_id": network_id,
                    "seed": seed,
                    "network_size": size,
                    "network_path": repository_relative(network_path),
                    "candidate_path": repository_relative(candidate_path),
                    "node_count": len(data["nodes"]),
                    "pipe_count": len(data["edges"]),
                    "source_node": source,
                    "connected": nx.is_connected(graph),
                    "cycle_count": len(nx.cycle_basis(graph)),
                    "original_phase3_generation_status": original_status,
                    "original_phase3_sensitivity_status": "complete" if matrix_path.exists() else "failed",
                    "is_large_network": size in (100, 150),
                    "declared_sensor_configuration_count": len(sensor_counts),
                    "declared_asset_candidate_rows": len(candidates),
                    "declared_unique_asset_candidate_nodes": len(set(candidates[candidate_column].astype(int))),
                    "expected_asset_candidate_count": expected_candidate_count,
                    "network_sha256": sha256_file(network_path),
                    "candidate_sha256": sha256_file(candidate_path),
                }
            )
            for sensor_count in sensor_counts:
                sensor_nodes = network_generator.choose_sensor_nodes(graph, int(sensor_count), int(seed))
                sensor_rows.append(
                    {
                        "dataset_id": f"{network_id}:s{sensor_count}",
                        "network_id": network_id,
                        "seed": seed,
                        "network_size": size,
                        "sensor_count": sensor_count,
                        "sensor_nodes": ";".join(map(str, sensor_nodes)),
                        "sensor_node_order": "ascending_node_id_after_frozen_topology_placement",
                        "original_parent_sensitivity_status": "complete" if matrix_path.exists() else "failed",
                    }
                )
            for row_number, candidate in candidates.reset_index(drop=True).iterrows():
                candidate_rows.append(
                    {
                        "network_id": network_id,
                        "seed": seed,
                        "network_size": size,
                        "candidate_row": int(row_number),
                        "candidate_id": str(candidate.get("candidate_id", "")),
                        "node_id": int(candidate[candidate_column]),
                        "pipe_id": str(candidate.get("pipe_id", "")),
                        "nominal_leak_rate_m3s": float(candidate.get("nominal_leak_rate_m3s", np.nan)),
                    }
                )
            for source_path in (network_path, candidate_path):
                relative = repository_relative(source_path)
                hash_entries[relative] = {"bytes": source_path.stat().st_size, "sha256": sha256_file(source_path)}

    networks = pd.DataFrame(network_rows).sort_values(["seed", "network_size"]).reset_index(drop=True)
    sensors = pd.DataFrame(sensor_rows).sort_values(["seed", "network_size", "sensor_count"]).reset_index(drop=True)
    candidates = pd.DataFrame(candidate_rows).sort_values(["seed", "network_size", "candidate_row"]).reset_index(drop=True)
    atomic_write_csv(output / "inventory/phase3_network_inventory.csv", networks)
    atomic_write_json(output / "inventory/phase3_network_inventory.json", networks.to_dict(orient="records"))
    atomic_write_csv(output / "inventory/sensor_configuration_inventory.csv", sensors)
    atomic_write_csv(output / "inventory/candidate_node_inventory.csv", candidates)
    for source_path in (
        PHASE3_ROOT / "network_manifest.csv",
        PHASE3_ROOT / "failure_manifest.csv",
        ROOT / "requirements-external-validation.lock.txt",
        ROOT / "docs/archive/frozen_validation/CROSS_SEED_GENERALISATION_PROTOCOL.md",
        ROOT / "docs/archive/frozen_validation/EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md",
        ROOT / "docs/archive/frozen_validation/HYDRAULIC_NUMERICAL_STABILITY_PROTOCOL.md",
        ROOT / "docs/archive/frozen_validation/PHASE3_CLOSEOUT.md",
    ):
        relative = repository_relative(source_path)
        hash_entries[relative] = {"bytes": source_path.stat().st_size, "sha256": sha256_file(source_path)}
    atomic_write_json(output / "manifests/input_hashes.json", hash_entries)
    return networks, sensors, candidates


def load_inventory(output: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    return (
        pd.read_csv(output / "inventory/phase3_network_inventory.csv"),
        pd.read_csv(output / "inventory/sensor_configuration_inventory.csv", keep_default_na=False),
        pd.read_csv(output / "inventory/candidate_node_inventory.csv", keep_default_na=False),
    )


def select_networks(inventory: pd.DataFrame, network_ids: Sequence[str] | None, max_networks: int | None) -> pd.DataFrame:
    selected = inventory.copy()
    if network_ids:
        selected = selected[selected["network_id"].isin(network_ids)]
        missing = sorted(set(network_ids) - set(selected["network_id"]))
        if missing:
            raise ValueError(f"Unknown network IDs: {missing}")
    if max_networks is not None:
        selected = selected.head(int(max_networks))
    return selected.sort_values(["seed", "network_size"]).reset_index(drop=True)


def row_slice_all_junction_matrix(
    matrix: np.ndarray,
    observation_nodes: Sequence[int],
    sensor_nodes: Sequence[int],
) -> np.ndarray:
    """Select sensor rows by node identity, never by assumed node offset."""

    array = np.asarray(matrix, dtype=float)
    lookup = {int(node): index for index, node in enumerate(observation_nodes)}
    missing = [int(node) for node in sensor_nodes if int(node) not in lookup]
    if missing:
        raise ValueError(f"Sensor nodes are not eligible observation rows: {missing}")
    return array[np.asarray([lookup[int(node)] for node in sensor_nodes], dtype=int), :]


def _balanced_demands(network: Any, leaks: np.ndarray) -> np.ndarray:
    balanced = (np.asarray(network.demands, dtype=float) + np.asarray(leaks, dtype=float)).copy()
    imbalance = float(np.sum(balanced))
    if abs(imbalance) > 1e-12:
        balanced[0] -= imbalance
    return balanced


def _local_state_status(
    *, network: Any, result: dict[str, Any], balanced: np.ndarray, elapsed: float, engine: str
) -> tuple[dict[str, Any], np.ndarray, np.ndarray]:
    heads = np.asarray(result["heads"], dtype=float)
    flows = np.asarray(result["flows"], dtype=float)
    continuity = np.asarray(network.B @ flows - balanced, dtype=float)
    finite = bool(np.isfinite(heads).all() and np.isfinite(flows).all())
    continuity_linf = float(np.max(np.abs(continuity))) if finite else float("inf")
    converged = bool(result["converged"] and finite and continuity_linf <= LOCAL_TOLERANCE_M3S)
    return (
        {
            "engine": engine,
            "backend_success": bool(result["converged"]),
            "primary_converged": converged,
            "finite_state": finite,
            "solver_code": "",
            "warning_code": "",
            "exception_type": "",
            "exception_message": "",
            "iterations_or_evaluations": int(result.get("iterations", 0)),
            "continuity_linf_m3s": continuity_linf,
            "project_residual": float(result.get("residual", np.nan)),
            "elapsed_seconds": elapsed,
            "message": str(result.get("message", "")),
        },
        heads,
        flows,
    )


def run_local_sensitivity(network_path: Path, engine: str) -> dict[str, Any]:
    """Generate a failure-aware all-junction local sensitivity matrix."""

    if engine not in ("local_zero_start", "local_flow_initialised"):
        raise ValueError(engine)
    data = json.loads(network_path.read_text(encoding="utf-8"))
    network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(
        network,
        max_iterations=200,
        tolerance=LOCAL_TOLERANCE_M3S,
        root_tolerance=ROOT_TOLERANCE,
        source_index=0,
    )
    node_ids = [int(node) for node in network.nodes]
    source = int(data["metadata"].get("source_node", 0))
    observation_nodes = [node for node in node_ids if node != source]
    candidate_nodes = observation_nodes.copy()
    id_to_index = {node: index for index, node in enumerate(node_ids)}
    zeros = np.zeros(network.num_nodes, dtype=float)
    balanced = _balanced_demands(network, zeros)
    initial = flow_initial_heads(solver, np.asarray(network.demands, dtype=float), zeros) if engine == "local_flow_initialised" else None
    initial_energy = float("nan")
    if initial is not None:
        initial_flows = solver._init_flows(balanced)
        head_diff = initial[solver.edge_src_idx] - initial[solver.edge_tgt_idx]
        initial_energy = float(np.max(np.abs(head_diff - HeadLossModel.head_loss(initial_flows, solver.r))))
    started = time.perf_counter()
    baseline = solver.solve(np.asarray(network.demands, dtype=float), leaks=zeros, initial_heads=initial)
    baseline_status, baseline_heads, baseline_flows = _local_state_status(
        network=network,
        result=baseline,
        balanced=balanced,
        elapsed=time.perf_counter() - started,
        engine=engine,
    )
    baseline_status["flow_initial_head_energy_linf_m"] = initial_energy
    matrix = np.full((len(observation_nodes), len(candidate_nodes)), np.nan, dtype=float)
    perturbations: list[dict[str, Any]] = []
    for column, node in enumerate(candidate_nodes):
        row = {
            "engine": engine,
            "candidate_node": node,
            "perturbation_m3s": EPSILON,
            "units": "head_response_m_per_m3s",
        }
        if not baseline_status["primary_converged"]:
            row.update(
                {
                    "backend_success": False,
                    "primary_converged": False,
                    "finite_state": False,
                    "solver_code": "",
                    "warning_code": "",
                    "exception_type": "BaselineUnavailable",
                    "exception_message": "Local baseline did not satisfy the frozen validity contract",
                    "iterations_or_evaluations": 0,
                    "continuity_linf_m3s": np.nan,
                    "project_residual": np.nan,
                    "elapsed_seconds": 0.0,
                    "message": "baseline_unavailable",
                }
            )
            perturbations.append(row)
            continue
        leaks = np.zeros(network.num_nodes, dtype=float)
        leaks[id_to_index[node]] = EPSILON
        column_initial = baseline_heads if engine == "local_flow_initialised" else None
        try:
            started = time.perf_counter()
            result = solver.solve(np.asarray(network.demands, dtype=float), leaks=leaks, initial_heads=column_initial)
            status, heads, _ = _local_state_status(
                network=network,
                result=result,
                balanced=_balanced_demands(network, leaks),
                elapsed=time.perf_counter() - started,
                engine=engine,
            )
            row.update(status)
            if status["primary_converged"]:
                response = (heads - baseline_heads) / EPSILON
                matrix[:, column] = response[np.asarray([id_to_index[item] for item in observation_nodes], dtype=int)]
        except Exception as exc:  # pragma: no cover - backend exceptions are data-dependent
            row.update(
                {
                    "backend_success": False,
                    "primary_converged": False,
                    "finite_state": False,
                    "solver_code": "",
                    "warning_code": "",
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc),
                    "iterations_or_evaluations": 0,
                    "continuity_linf_m3s": np.nan,
                    "project_residual": np.nan,
                    "elapsed_seconds": 0.0,
                    "message": "exception",
                }
            )
        perturbations.append(row)
    return {
        "matrix": matrix,
        "observation_nodes": observation_nodes,
        "candidate_nodes": candidate_nodes,
        "baseline_heads": baseline_heads,
        "baseline_flows": baseline_flows,
        "baseline_status": baseline_status,
        "perturbation_status": perturbations,
    }


def _run_epanet_state(data: dict[str, Any], scratch: Path, leak_node: int | None = None) -> dict[str, Any]:
    import wntr
    from wntr.epanet.toolkit import ENepanet
    from wntr.epanet.util import EN

    model = build_wntr_canonical_network(data)
    if leak_node is not None:
        junction = model.get_node(f"N{int(leak_node)}")
        junction.demand_timeseries_list[0].base_value = float(junction.base_demand) + EPSILON
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="epanet_case_", dir=scratch) as temporary_dir:
        prefix = str(Path(temporary_dir) / "state")
        inp_path, report_path, binary_path = prefix + ".inp", prefix + ".rpt", prefix + ".bin"
        wntr.network.write_inpfile(model, inp_path, units="LPS", version=2.2, force_coordinates=True)
        toolkit = ENepanet(version=2.2)
        started = time.perf_counter()
        try:
            toolkit.ENopen(inp_path, report_path, binary_path)
            toolkit.ENsolveH()
            elapsed = time.perf_counter() - started
            error_code = int(toolkit.errcode)
            heads = {
                name: float(toolkit.ENgetnodevalue(toolkit.ENgetnodeindex(name), EN.HEAD))
                for name in model.node_name_list
            }
            demands = {
                name: float(toolkit.ENgetnodevalue(toolkit.ENgetnodeindex(name), EN.DEMAND)) / 1000.0
                for name in model.node_name_list
            }
            flows = {
                name: float(toolkit.ENgetlinkvalue(toolkit.ENgetlinkindex(name), EN.FLOW)) / 1000.0
                for name in model.link_name_list
            }
        finally:
            if toolkit.isOpen():
                toolkit.ENclose()
    source = f"N{int(data['metadata'].get('source_node', 0))}"
    source_head = heads[source]
    return {
        "heads_relative": {name: value - source_head for name, value in heads.items()},
        "flows": flows,
        "demands": demands,
        "error_code": error_code,
        "backend_success": error_code < 100,
        "elapsed_seconds": elapsed,
    }


def _epanet_status(
    data: dict[str, Any], local_network: Any, state: dict[str, Any], leaks: np.ndarray
) -> tuple[dict[str, Any], np.ndarray, np.ndarray]:
    node_ids = [int(node) for node in local_network.nodes]
    pipe_names = [str(edge.get("pipe_id") or f"P{index}") for index, edge in enumerate(data["edges"])]
    heads = np.asarray([state["heads_relative"][f"N{node}"] for node in node_ids], dtype=float)
    flows = np.asarray([state["flows"][name] for name in pipe_names], dtype=float)
    balanced = _balanced_demands(local_network, leaks)
    continuity = np.asarray(local_network.B @ flows + balanced, dtype=float)
    finite = bool(np.isfinite(heads).all() and np.isfinite(flows).all())
    continuity_linf = float(np.max(np.abs(continuity))) if finite else float("inf")
    converged = bool(state["backend_success"] and finite and continuity_linf <= EPANET_CONTINUITY_TOLERANCE_M3S)
    return (
        {
            "engine": "epanet_matched",
            "backend_success": bool(state["backend_success"]),
            "primary_converged": converged,
            "finite_state": finite,
            "solver_code": int(state["error_code"]),
            "warning_code": int(state["error_code"]) if 0 < int(state["error_code"]) < 100 else "",
            "exception_type": "",
            "exception_message": "",
            "iterations_or_evaluations": "",
            "continuity_linf_m3s": continuity_linf,
            "project_residual": continuity_linf,
            "elapsed_seconds": float(state["elapsed_seconds"]),
            "message": "warning" if 0 < int(state["error_code"]) < 100 else "success",
        },
        heads,
        flows,
    )


def run_epanet_sensitivity(network_path: Path, scratch: Path) -> dict[str, Any]:
    """Generate a complete all-junction EPANET matrix while retaining failures."""

    data = json.loads(network_path.read_text(encoding="utf-8"))
    local_network = load_network_from_json(str(network_path))
    node_ids = [int(node) for node in local_network.nodes]
    source = int(data["metadata"].get("source_node", 0))
    observation_nodes = [node for node in node_ids if node != source]
    candidate_nodes = observation_nodes.copy()
    id_to_index = {node: index for index, node in enumerate(node_ids)}
    zeros = np.zeros(local_network.num_nodes, dtype=float)
    try:
        baseline_state = _run_epanet_state(data, scratch)
        baseline_status, baseline_heads, baseline_flows = _epanet_status(data, local_network, baseline_state, zeros)
    except Exception as exc:  # pragma: no cover - external backend exceptions are platform-dependent
        baseline_status = {
            "engine": "epanet_matched",
            "backend_success": False,
            "primary_converged": False,
            "finite_state": False,
            "solver_code": "",
            "warning_code": "",
            "exception_type": type(exc).__name__,
            "exception_message": str(exc),
            "iterations_or_evaluations": "",
            "continuity_linf_m3s": np.nan,
            "project_residual": np.nan,
            "elapsed_seconds": 0.0,
            "message": "exception",
        }
        baseline_heads = np.full(local_network.num_nodes, np.nan)
        baseline_flows = np.full(local_network.num_edges, np.nan)

    matrix = np.full((len(observation_nodes), len(candidate_nodes)), np.nan, dtype=float)
    perturbations: list[dict[str, Any]] = []
    for column, node in enumerate(candidate_nodes):
        row = {
            "engine": "epanet_matched",
            "candidate_node": node,
            "perturbation_m3s": EPSILON,
            "units": "head_response_m_per_m3s",
        }
        if not baseline_status["primary_converged"]:
            row.update(
                {
                    "backend_success": False,
                    "primary_converged": False,
                    "finite_state": False,
                    "solver_code": "",
                    "warning_code": "",
                    "exception_type": "BaselineUnavailable",
                    "exception_message": "EPANET baseline did not satisfy the validity contract",
                    "iterations_or_evaluations": "",
                    "continuity_linf_m3s": np.nan,
                    "project_residual": np.nan,
                    "elapsed_seconds": 0.0,
                    "message": "baseline_unavailable",
                }
            )
            perturbations.append(row)
            continue
        leaks = np.zeros(local_network.num_nodes, dtype=float)
        leaks[id_to_index[node]] = EPSILON
        try:
            leaked_state = _run_epanet_state(data, scratch, node)
            status, leaked_heads, _ = _epanet_status(data, local_network, leaked_state, leaks)
            row.update(status)
            if status["primary_converged"]:
                # Frozen Phase 3 uses (perturbed - baseline) / epsilon.
                response = (leaked_heads - baseline_heads) / EPSILON
                matrix[:, column] = response[np.asarray([id_to_index[item] for item in observation_nodes], dtype=int)]
        except Exception as exc:  # pragma: no cover
            row.update(
                {
                    "backend_success": False,
                    "primary_converged": False,
                    "finite_state": False,
                    "solver_code": "",
                    "warning_code": "",
                    "exception_type": type(exc).__name__,
                    "exception_message": str(exc),
                    "iterations_or_evaluations": "",
                    "continuity_linf_m3s": np.nan,
                    "project_residual": np.nan,
                    "elapsed_seconds": 0.0,
                    "message": "exception",
                }
            )
        perturbations.append(row)
    return {
        "matrix": matrix,
        "observation_nodes": observation_nodes,
        "candidate_nodes": candidate_nodes,
        "baseline_heads": baseline_heads,
        "baseline_flows": baseline_flows,
        "baseline_status": baseline_status,
        "perturbation_status": perturbations,
    }


def _engine_directory(output: Path, engine: str) -> Path:
    mapping = {
        "epanet_matched": output / "matrices/epanet",
        "local_zero_start": output / "matrices/local_zero_start",
        "local_flow_initialised": output / "matrices/local_flow_initialised",
    }
    return mapping[engine]


def persist_matrix_result(
    output: Path,
    network_row: pd.Series,
    sensor_inventory: pd.DataFrame,
    result: dict[str, Any],
    engine: str,
) -> dict[str, Any]:
    seed, size = int(network_row.seed), int(network_row.network_size)
    network_id = str(network_row.network_id)
    stem = network_stem(seed, size, engine)
    directory = _engine_directory(output, engine)
    matrix = np.asarray(result["matrix"], dtype=float)
    column_complete = np.isfinite(matrix).all(axis=0)
    complete_count = int(column_complete.sum())
    matrix_status = "complete_matrix" if complete_count == matrix.shape[1] else ("partial_matrix" if complete_count else "failed_matrix")
    all_path = directory / f"{stem}_all_junction_sensitivity.npy"
    atomic_save_npy(all_path, matrix)
    atomic_save_npy(directory / f"{stem}_baseline_heads.npy", np.asarray(result["baseline_heads"], dtype=float))
    atomic_save_npy(directory / f"{stem}_baseline_flows.npy", np.asarray(result["baseline_flows"], dtype=float))

    sensors_for_network = sensor_inventory[sensor_inventory["network_id"] == network_id].sort_values("sensor_count")
    sensor_files: list[dict[str, Any]] = []
    for sensor_row in sensors_for_network.itertuples(index=False):
        nodes = [int(item) for item in str(sensor_row.sensor_nodes).split(";") if item]
        selected = row_slice_all_junction_matrix(matrix, result["observation_nodes"], nodes)
        sensor_path = directory / f"{stem}_sensors_{int(sensor_row.sensor_count)}_sensitivity.npy"
        atomic_save_npy(sensor_path, selected)
        sensor_files.append(
            {
                "sensor_count": int(sensor_row.sensor_count),
                "sensor_nodes": nodes,
                "path": repository_relative(sensor_path),
                "shape": list(selected.shape),
                "sha256": sha256_file(sensor_path),
            }
        )
    metadata = {
        "workstream_id": workstream_id_for_output(output),
        "network_id": network_id,
        "seed": seed,
        "network_size": size,
        "engine": engine,
        "evidence_class": "matched_hydraulic_comparison",
        "matrix_status": matrix_status,
        "matrix_role": "all_eligible_junction_rows_by_all_non_source_candidate_columns",
        "units": "head_response_m_per_m3s",
        "epsilon_m3s": EPSILON,
        "observation_nodes": result["observation_nodes"],
        "candidate_nodes": result["candidate_nodes"],
        "matrix_shape": list(matrix.shape),
        "complete_column_count": complete_count,
        "incomplete_column_count": int(matrix.shape[1] - complete_count),
        "all_junction_matrix_path": repository_relative(all_path),
        "all_junction_matrix_sha256": sha256_file(all_path),
        "sensor_matrices": sensor_files,
        "created_at_utc": utc_now(),
    }
    atomic_write_json(output / "matrices/metadata" / f"{stem}_sensitivity_metadata.json", metadata)

    baseline_row = {
        "network_id": network_id,
        "seed": seed,
        "network_size": size,
        **result["baseline_status"],
        "matrix_status": matrix_status,
        "complete_column_count": complete_count,
        "expected_column_count": matrix.shape[1],
    }
    perturbation_rows = [
        {
            "network_id": network_id,
            "seed": seed,
            "network_size": size,
            **row,
            "matrix_column_complete": bool(column_complete[index]),
            "matrix_status": matrix_status,
        }
        for index, row in enumerate(result["perturbation_status"])
    ]
    merge_csv_rows(output / "hydraulics/baseline_status.csv", [baseline_row], ("network_id", "engine"))
    merge_csv_rows(
        output / "hydraulics/perturbation_status.csv",
        perturbation_rows,
        ("network_id", "engine", "candidate_node"),
    )
    warnings_or_failures = [
        row
        for row in perturbation_rows
        if not bool(row["primary_converged"]) or str(row.get("warning_code", "")).strip() not in {"", "0"}
    ]
    if not bool(baseline_row["primary_converged"]) or str(baseline_row.get("warning_code", "")).strip() not in {"", "0"}:
        warnings_or_failures.append({**baseline_row, "candidate_node": -1, "matrix_column_complete": False})
    if warnings_or_failures:
        merge_csv_rows(
            output / "hydraulics/warnings_and_failures.csv",
            warnings_or_failures,
            ("network_id", "engine", "candidate_node"),
        )
    return metadata


def execute_matrix_stage(
    output: Path,
    engine: str,
    network_ids: Sequence[str] | None = None,
    max_networks: int | None = None,
) -> list[dict[str, Any]]:
    networks, sensors, _ = load_inventory(output)
    selected = select_networks(networks, network_ids, max_networks)
    produced: list[dict[str, Any]] = []
    for network_row in selected.itertuples(index=False):
        network_path = ROOT / str(network_row.network_path)
        log_path = output / "logs/stage_logs" / f"{network_stem(network_row.seed, network_row.network_size, engine)}.log"
        atomic_write_text(log_path, f"started_at_utc={utc_now()}\nnetwork_id={network_row.network_id}\nengine={engine}\n")
        try:
            if engine == "epanet_matched":
                result = run_epanet_sensitivity(network_path, output / "scratch")
            else:
                result = run_local_sensitivity(network_path, engine)
        except Exception as exc:  # retain unexpected backend/setup failures in declared denominators
            data = json.loads(network_path.read_text(encoding="utf-8"))
            nodes = [int(node["id"]) for node in data["nodes"]]
            source = int(data["metadata"].get("source_node", 0))
            eligible = [node for node in nodes if node != source]
            edges = data["edges"]
            status = {
                "engine": engine,
                "backend_success": False,
                "primary_converged": False,
                "finite_state": False,
                "solver_code": "",
                "warning_code": "",
                "exception_type": type(exc).__name__,
                "exception_message": str(exc),
                "iterations_or_evaluations": 0,
                "continuity_linf_m3s": np.nan,
                "project_residual": np.nan,
                "elapsed_seconds": 0.0,
                "message": "unexpected_stage_exception",
            }
            result = {
                "matrix": np.full((len(eligible), len(eligible)), np.nan),
                "observation_nodes": eligible,
                "candidate_nodes": eligible,
                "baseline_heads": np.full(len(nodes), np.nan),
                "baseline_flows": np.full(len(edges), np.nan),
                "baseline_status": status,
                "perturbation_status": [
                    {
                        **status,
                        "candidate_node": node,
                        "perturbation_m3s": EPSILON,
                        "units": "head_response_m_per_m3s",
                    }
                    for node in eligible
                ],
            }
            atomic_write_text(
                output / "logs/failure_traces" / f"{network_stem(network_row.seed, network_row.network_size, engine)}.txt",
                f"{type(exc).__name__}: {exc}\n",
            )
        metadata = persist_matrix_result(output, pd.Series(network_row._asdict()), sensors, result, engine)
        produced.append(metadata)
        atomic_write_text(
            log_path,
            log_path.read_text(encoding="utf-8")
            + f"completed_at_utc={utc_now()}\nmatrix_status={metadata['matrix_status']}\n"
            + f"complete_columns={metadata['complete_column_count']}/{metadata['matrix_shape'][1]}\n",
        )
    return produced


def effective_rank(singular_values: np.ndarray) -> float:
    values = np.asarray(singular_values, dtype=float)
    total = float(np.sum(values))
    if total <= 0.0 or not np.isfinite(total):
        return 0.0
    probabilities = values / total
    probabilities = probabilities[probabilities > 0.0]
    return float(np.exp(-np.sum(probabilities * np.log(probabilities))))


def _matrix_metadata(output: Path) -> list[dict[str, Any]]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in sorted((output / "matrices/metadata").glob("*_metadata.json"))]


def build_identifiability(output: Path) -> None:
    """Derive rank, ambiguity, singular-value, and cross-solver diagnostics."""

    _, sensor_inventory, _ = load_inventory(output)
    diagnostic_rows: list[dict[str, Any]] = []
    column_rows: list[dict[str, Any]] = []
    family_rows: list[dict[str, Any]] = []
    singular_rows: list[dict[str, Any]] = []
    metadata_records = _matrix_metadata(output)
    for metadata in metadata_records:
        if metadata["matrix_status"] != "complete_matrix":
            continue
        network_id = str(metadata["network_id"])
        network_path = PHASE3_ROOT / "networks" / f"seed_{metadata['seed']}" / f"n{metadata['network_size']}" / "network.json"
        data = json.loads(network_path.read_text(encoding="utf-8"))
        graph = graph_from_data(data)
        candidate_nodes = [int(node) for node in metadata["candidate_nodes"]]
        sensor_rows = sensor_inventory[sensor_inventory["network_id"] == network_id].sort_values("sensor_count")
        for sensor_row in sensor_rows.itertuples(index=False):
            sensor_count = int(sensor_row.sensor_count)
            sensor_nodes = [int(item) for item in str(sensor_row.sensor_nodes).split(";") if item]
            sensor_file = next(item for item in metadata["sensor_matrices"] if item["sensor_count"] == sensor_count)
            matrix = np.load(ROOT / sensor_file["path"], allow_pickle=False)
            singular = np.linalg.svd(matrix, compute_uv=False)
            rank = int(np.linalg.matrix_rank(matrix))
            correlation = sensitivity_column_correlation(matrix)
            np.fill_diagonal(correlation, -np.inf)
            nearest_indices = np.argmax(correlation, axis=1)
            nearest_values = correlation[np.arange(len(candidate_nodes)), nearest_indices]
            finite_singular = singular[singular > np.finfo(float).eps * max(matrix.shape) * singular[0]] if singular.size else singular
            condition = float(singular[0] / finite_singular[-1]) if finite_singular.size else float("inf")
            diagnostic = {
                    "network_id": network_id,
                    "seed": metadata["seed"],
                    "network_size": metadata["network_size"],
                    "engine": metadata["engine"],
                    "sensor_count": sensor_count,
                    "matrix_status": metadata["matrix_status"],
                    "row_count": matrix.shape[0],
                    "column_count": matrix.shape[1],
                    "rank": rank,
                    "normalised_rank": rank / matrix.shape[1],
                    "effective_rank_entropy": effective_rank(singular),
                    "normalised_effective_rank": effective_rank(singular) / matrix.shape[1],
                    "condition_number_numerical_rank": condition,
                    "minimum_column_norm": float(np.min(np.linalg.norm(matrix, axis=0))),
                    "median_nearest_competing_cosine": float(np.median(nearest_values)),
                    "minimum_nearest_competing_cosine": float(np.min(nearest_values)),
                    "maximum_nearest_competing_cosine": float(np.max(nearest_values)),
                    "evidence_class": "linear_identifiability_diagnostic",
                }
            finite_pairs = correlation[np.triu_indices_from(correlation, k=1)]
            diagnostic.update(
                {
                    "pairwise_column_cosine_q05": float(np.quantile(finite_pairs, 0.05)),
                    "pairwise_column_cosine_median": float(np.median(finite_pairs)),
                    "pairwise_column_cosine_q95": float(np.quantile(finite_pairs, 0.95)),
                }
            )
            for singular_index, value in enumerate(singular, start=1):
                singular_rows.append(
                    {
                        "network_id": network_id,
                        "seed": metadata["seed"],
                        "network_size": metadata["network_size"],
                        "engine": metadata["engine"],
                        "sensor_count": sensor_count,
                        "singular_index": singular_index,
                        "singular_value": float(value),
                        "normalised_singular_value": float(value / singular[0]) if singular[0] > 0 else 0.0,
                    }
                )
            family_lookup: dict[float, dict[int, tuple[int, int]]] = {}
            for threshold in AMBIGUITY_THRESHOLDS:
                families = ambiguity_families(matrix, node_ids=candidate_nodes, threshold=threshold)
                lookup: dict[int, tuple[int, int]] = {}
                for family_index, family in enumerate(families, start=1):
                    family_id = f"{network_id}:{metadata['engine']}:s{sensor_count}:t{threshold:g}:f{family_index}"
                    family_rows.append(
                        {
                            "dataset": f"{network_id}:s{sensor_count}",
                            "network_id": network_id,
                            "seed": metadata["seed"],
                            "network_size": metadata["network_size"],
                            "engine": metadata["engine"],
                            "sensor_count": sensor_count,
                            "measurement_mode": "clean",
                            "threshold": threshold,
                            "family_id": family_id,
                            "family_nodes": ";".join(map(str, family)),
                            "family_size": len(family),
                            "representative_node": min(family),
                            "evidence_class": "linear_identifiability_diagnostic",
                        }
                    )
                    for node in family:
                        lookup[node] = (family_index, len(family))
                family_lookup[threshold] = lookup
                diagnostic[f"ambiguity_family_count_{str(threshold).replace('.', '_')}"] = len(families)
                diagnostic[f"maximum_ambiguity_family_size_{str(threshold).replace('.', '_')}"] = max(
                    map(len, families), default=0
                )
                diagnostic[f"maximum_ambiguity_family_fraction_{str(threshold).replace('.', '_')}"] = (
                    max(map(len, families), default=0) / len(candidate_nodes)
                )
            diagnostic_rows.append(diagnostic)
            for column, node in enumerate(candidate_nodes):
                nearest_node = candidate_nodes[int(nearest_indices[column])]
                row = {
                    "network_id": network_id,
                    "seed": metadata["seed"],
                    "network_size": metadata["network_size"],
                    "engine": metadata["engine"],
                    "sensor_count": sensor_count,
                    "candidate_node": node,
                    "is_sensor_node": node in sensor_nodes,
                    "nearest_competing_node": nearest_node,
                    "nearest_competing_cosine": float(nearest_values[column]),
                    "nearest_competing_graph_distance_hops": int(nx.shortest_path_length(graph, node, nearest_node)),
                }
                for threshold in AMBIGUITY_THRESHOLDS:
                    row[f"ambiguity_family_size_{str(threshold).replace('.', '_')}"] = family_lookup[threshold][node][1]
                column_rows.append(row)
    diagnostic_columns = [
        "network_id", "seed", "network_size", "engine", "sensor_count", "matrix_status",
        "row_count", "column_count", "rank", "normalised_rank", "effective_rank_entropy",
        "normalised_effective_rank", "condition_number_numerical_rank", "minimum_column_norm",
        "median_nearest_competing_cosine", "minimum_nearest_competing_cosine",
        "maximum_nearest_competing_cosine", "evidence_class", "pairwise_column_cosine_q05",
        "pairwise_column_cosine_median", "pairwise_column_cosine_q95",
    ] + [
        f"{prefix}_{str(threshold).replace('.', '_')}"
        for threshold in AMBIGUITY_THRESHOLDS
        for prefix in (
            "ambiguity_family_count",
            "maximum_ambiguity_family_size",
            "maximum_ambiguity_family_fraction",
        )
    ]
    column_columns = [
        "network_id", "seed", "network_size", "engine", "sensor_count", "candidate_node",
        "is_sensor_node", "nearest_competing_node", "nearest_competing_cosine",
        "nearest_competing_graph_distance_hops",
    ] + [f"ambiguity_family_size_{str(value).replace('.', '_')}" for value in AMBIGUITY_THRESHOLDS]
    family_columns = [
        "dataset", "network_id", "seed", "network_size", "engine", "sensor_count",
        "measurement_mode", "threshold", "family_id", "family_nodes", "family_size",
        "representative_node", "evidence_class",
    ]
    singular_columns = [
        "network_id", "seed", "network_size", "engine", "sensor_count", "singular_index",
        "singular_value", "normalised_singular_value",
    ]
    atomic_write_csv(
        output / "identifiability/matrix_diagnostics.csv",
        pd.DataFrame(diagnostic_rows, columns=diagnostic_columns),
    )
    atomic_write_csv(
        output / "identifiability/column_ambiguity.csv", pd.DataFrame(column_rows, columns=column_columns)
    )
    atomic_write_csv(
        output / "identifiability/ambiguity_families.csv", pd.DataFrame(family_rows, columns=family_columns)
    )
    atomic_write_csv(
        output / "identifiability/singular_value_summary.csv", pd.DataFrame(singular_rows, columns=singular_columns)
    )
    build_solver_comparisons(output, metadata_records)


def _column_cosines(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    denominator = np.linalg.norm(left, axis=0) * np.linalg.norm(right, axis=0)
    return np.divide(np.sum(left * right, axis=0), denominator, out=np.zeros(left.shape[1]), where=denominator > 0)


def _as_bool(value: Any) -> bool:
    return value if isinstance(value, bool) else str(value).strip().lower() == "true"


def build_solver_comparisons(output: Path, metadata_records: list[dict[str, Any]] | None = None) -> None:
    records = metadata_records or _matrix_metadata(output)
    by_key = {(record["network_id"], record["engine"]): record for record in records}
    baseline = pd.read_csv(output / "hydraulics/baseline_status.csv", keep_default_na=False)
    baseline_lookup = {
        (str(row.network_id), str(row.engine)): row
        for row in baseline.itertuples(index=False)
    }
    rows: list[dict[str, Any]] = []
    for network_id in sorted({record["network_id"] for record in records}):
        pairs = (
            ("epanet_matched", "local_zero_start"),
            ("epanet_matched", "local_flow_initialised"),
            ("local_zero_start", "local_flow_initialised"),
        )
        for reference_engine, comparison_engine in pairs:
            reference = by_key.get((network_id, reference_engine))
            comparison = by_key.get((network_id, comparison_engine))
            if reference is None or comparison is None:
                continue
            reference_stem = network_stem(reference["seed"], reference["network_size"], reference_engine)
            comparison_stem = network_stem(comparison["seed"], comparison["network_size"], comparison_engine)
            reference_heads = np.load(
                _engine_directory(output, reference_engine) / f"{reference_stem}_baseline_heads.npy"
            )
            comparison_heads = np.load(
                _engine_directory(output, comparison_engine) / f"{comparison_stem}_baseline_heads.npy"
            )
            reference_flows = np.load(
                _engine_directory(output, reference_engine) / f"{reference_stem}_baseline_flows.npy"
            )
            comparison_flows = np.load(
                _engine_directory(output, comparison_engine) / f"{comparison_stem}_baseline_flows.npy"
            )
            # EPANET uses conventional positive head and pipe-flow directions;
            # the local model uses the algebraically opposite state convention.
            if reference_engine != "epanet_matched":
                reference_heads, reference_flows = -reference_heads, -reference_flows
            if comparison_engine != "epanet_matched":
                comparison_heads, comparison_flows = -comparison_heads, -comparison_flows
            head_scale = max(float(np.max(np.abs(reference_heads))), np.finfo(float).tiny)
            flow_scale = max(float(np.sum(np.abs(reference_flows))), np.finfo(float).tiny)
            active = np.abs(reference_flows) > 1e-12
            reference_status = baseline_lookup[(network_id, reference_engine)]
            comparison_status = baseline_lookup[(network_id, comparison_engine)]
            common_success = _as_bool(reference_status.primary_converged) and _as_bool(
                comparison_status.primary_converged
            )
            row = {
                "network_id": network_id,
                "seed": reference["seed"],
                "network_size": reference["network_size"],
                "reference_engine": reference_engine,
                "comparison_engine": comparison_engine,
                "reference_primary_converged": _as_bool(reference_status.primary_converged),
                "comparison_primary_converged": _as_bool(comparison_status.primary_converged),
                "hydraulic_comparison_available": common_success,
                "reference_residual": float(reference_status.project_residual),
                "comparison_residual": float(comparison_status.project_residual),
                "reference_runtime_seconds": float(reference_status.elapsed_seconds),
                "comparison_runtime_seconds": float(comparison_status.elapsed_seconds),
                "head_normalised_mae": (
                    float(np.mean(np.abs(comparison_heads - reference_heads)) / head_scale) if common_success else np.nan
                ),
                "head_max_abs_error_m": (
                    float(np.max(np.abs(comparison_heads - reference_heads))) if common_success else np.nan
                ),
                "flow_normalised_l1_error": (
                    float(np.sum(np.abs(comparison_flows - reference_flows)) / flow_scale) if common_success else np.nan
                ),
                "flow_max_abs_error_m3s": (
                    float(np.max(np.abs(comparison_flows - reference_flows))) if common_success else np.nan
                ),
                "active_flow_direction_agreement": (
                    float(np.mean(np.sign(comparison_flows[active]) == np.sign(reference_flows[active])))
                    if common_success and np.any(active)
                    else np.nan
                ),
                "matrix_comparison_available": False,
                "matrix_relative_frobenius_error": np.nan,
                "matrix_max_abs_error": np.nan,
                "minimum_column_cosine": np.nan,
                "median_column_cosine": np.nan,
                "lower_quantile_column_cosine": np.nan,
                "minimum_column_norm_ratio": np.nan,
                "median_column_norm_ratio": np.nan,
                "maximum_column_norm_ratio": np.nan,
            }
            if reference["matrix_status"] == "complete_matrix" and comparison["matrix_status"] == "complete_matrix":
                reference_matrix = np.load(ROOT / reference["all_junction_matrix_path"])
                comparison_matrix = np.load(ROOT / comparison["all_junction_matrix_path"])
                if reference_engine != "epanet_matched":
                    reference_matrix = -reference_matrix
                if comparison_engine != "epanet_matched":
                    comparison_matrix = -comparison_matrix
                cosines = _column_cosines(comparison_matrix, reference_matrix)
                norm_ratios = np.divide(
                    np.linalg.norm(comparison_matrix, axis=0),
                    np.linalg.norm(reference_matrix, axis=0),
                    out=np.full(reference_matrix.shape[1], np.nan),
                    where=np.linalg.norm(reference_matrix, axis=0) > 0,
                )
                row.update(
                    {
                        "matrix_comparison_available": True,
                        "matrix_relative_frobenius_error": float(
                            np.linalg.norm(comparison_matrix - reference_matrix)
                            / max(np.linalg.norm(reference_matrix), np.finfo(float).tiny)
                        ),
                        "matrix_max_abs_error": float(np.max(np.abs(comparison_matrix - reference_matrix))),
                        "minimum_column_cosine": float(np.min(cosines)),
                        "median_column_cosine": float(np.median(cosines)),
                        "lower_quantile_column_cosine": float(np.quantile(cosines, 0.05)),
                        "minimum_column_norm_ratio": float(np.nanmin(norm_ratios)),
                        "median_column_norm_ratio": float(np.nanmedian(norm_ratios)),
                        "maximum_column_norm_ratio": float(np.nanmax(norm_ratios)),
                    }
                )
            rows.append(row)
    columns = [
        "network_id", "seed", "network_size", "reference_engine", "comparison_engine",
        "reference_primary_converged", "comparison_primary_converged", "hydraulic_comparison_available",
        "reference_residual", "comparison_residual", "reference_runtime_seconds", "comparison_runtime_seconds",
        "head_normalised_mae", "head_max_abs_error_m", "flow_normalised_l1_error",
        "flow_max_abs_error_m3s", "active_flow_direction_agreement", "matrix_comparison_available",
        "matrix_relative_frobenius_error", "matrix_max_abs_error", "minimum_column_cosine",
        "median_column_cosine", "lower_quantile_column_cosine", "minimum_column_norm_ratio",
        "median_column_norm_ratio", "maximum_column_norm_ratio",
    ]
    atomic_write_csv(output / "hydraulics/solver_comparison.csv", pd.DataFrame(rows, columns=columns))


def deterministic_ranking(scores: np.ndarray, node_ids: Sequence[int]) -> list[int]:
    return [int(node_ids[index]) for index in sorted(range(len(node_ids)), key=lambda index: (-float(scores[index]), int(node_ids[index])))]


def solve_identifiability_case(matrix: np.ndarray, observation: np.ndarray, method: str) -> np.ndarray:
    if method == "nnls":
        return np.asarray(nnls(matrix, observation, maxiter=10000)[0], dtype=float)
    if method == "positive_ridge":
        augmented_matrix = np.vstack([matrix, np.sqrt(POSITIVE_RIDGE_ALPHA) * np.eye(matrix.shape[1])])
        augmented_observation = np.concatenate([observation, np.zeros(matrix.shape[1])])
        return np.asarray(nnls(augmented_matrix, augmented_observation, maxiter=10000)[0], dtype=float)
    raise ValueError(method)


def build_inverse_diagnostic(output: Path) -> None:
    """Run a labelled noiseless single-leak linear identifiability ceiling."""

    _, sensor_inventory, candidate_inventory = load_inventory(output)
    case_rows: list[dict[str, Any]] = []
    failure_rows: list[dict[str, Any]] = []
    parameter_rows = [
        {"method": "nnls", "parameter": "none", "value": "", "selection_source": "fixed_validated_solver"},
        {
            "method": "positive_ridge",
            "parameter": "alpha",
            "value": POSITIVE_RIDGE_ALPHA,
            "selection_source": "phase1_external_inverse_fixed_value",
        },
    ]
    for metadata in _matrix_metadata(output):
        if metadata["matrix_status"] != "complete_matrix":
            continue
        network_id = str(metadata["network_id"])
        network_path = PHASE3_ROOT / "networks" / f"seed_{metadata['seed']}" / f"n{metadata['network_size']}" / "network.json"
        graph = graph_from_data(json.loads(network_path.read_text(encoding="utf-8")))
        all_nodes = [int(node) for node in metadata["candidate_nodes"]]
        assets = sorted(
            {
                int(value)
                for value in candidate_inventory.loc[candidate_inventory["network_id"] == network_id, "node_id"]
                if int(value) in all_nodes
            }
        )
        for sensor_row in sensor_inventory[sensor_inventory["network_id"] == network_id].itertuples(index=False):
            sensor_count = int(sensor_row.sensor_count)
            sensor_nodes = {int(item) for item in str(sensor_row.sensor_nodes).split(";") if item}
            sensor_file = next(item for item in metadata["sensor_matrices"] if item["sensor_count"] == sensor_count)
            full_matrix = np.load(ROOT / sensor_file["path"])
            for scope, nodes in (("all_node", all_nodes), ("candidate_conditional", assets)):
                indices = [all_nodes.index(node) for node in nodes]
                matrix = full_matrix[:, indices]
                families = ambiguity_families(matrix, node_ids=nodes, threshold=0.98)
                family_by_node = {node: family for family in families for node in family}
                for true_index, true_node in enumerate(nodes):
                    observation = matrix[:, true_index] * EPSILON
                    for method in ("nnls", "positive_ridge"):
                        try:
                            solution = solve_identifiability_case(matrix, observation, method)
                            ranking = deterministic_ranking(solution, nodes)
                            top1 = ranking[0]
                            distance = int(nx.shortest_path_length(graph, true_node, top1))
                            true_rank = ranking.index(true_node) + 1
                            residual = float(np.linalg.norm(matrix @ solution - observation))
                            relative_residual = residual / max(float(np.linalg.norm(observation)), np.finfo(float).tiny)
                            case_rows.append(
                                {
                                    "network_id": network_id,
                                    "seed": metadata["seed"],
                                    "network_size": metadata["network_size"],
                                    "engine": metadata["engine"],
                                    "sensor_count": sensor_count,
                                    "method": method,
                                    "scope": scope,
                                    "evidence_class": (
                                        "linear_identifiability_diagnostic"
                                        if scope == "all_node"
                                        else "candidate_conditional"
                                    ),
                                    "true_node": true_node,
                                    "is_sensor_node": true_node in sensor_nodes,
                                    "top1_node": top1,
                                    "top1_hit": int(top1 == true_node),
                                    "within_1_hop": int(distance <= 1),
                                    "within_2_hop": int(distance <= 2),
                                    "top3_hit": int(true_node in ranking[:3]),
                                    "top5_hit": int(true_node in ranking[:5]),
                                    "top1_graph_distance_hops": distance,
                                    "inspection_burden_until_true": true_rank,
                                    "ambiguity_family_size_0_98": len(family_by_node[true_node]),
                                    "ambiguity_family_hit": int(top1 in family_by_node[true_node]),
                                    "residual_norm": residual,
                                    "relative_residual_norm": relative_residual,
                                    "solver_valid": bool(np.isfinite(solution).all()),
                                }
                            )
                        except Exception as exc:
                            failure_rows.append(
                                {
                                    "network_id": network_id,
                                    "engine": metadata["engine"],
                                    "sensor_count": sensor_count,
                                    "method": method,
                                    "scope": scope,
                                    "true_node": true_node,
                                    "exception_type": type(exc).__name__,
                                    "exception_message": str(exc),
                                }
                            )
    case_columns = [
        "network_id", "seed", "network_size", "engine", "sensor_count", "method", "scope",
        "evidence_class", "true_node", "is_sensor_node", "top1_node", "top1_hit", "within_1_hop",
        "within_2_hop", "top3_hit", "top5_hit", "top1_graph_distance_hops",
        "inspection_burden_until_true", "ambiguity_family_size_0_98", "ambiguity_family_hit",
        "residual_norm", "relative_residual_norm", "solver_valid",
    ]
    failure_columns = [
        "network_id", "engine", "sensor_count", "method", "scope", "true_node",
        "exception_type", "exception_message",
    ]
    cases = pd.DataFrame(case_rows, columns=case_columns)
    atomic_write_csv(output / "inverse/case_results.csv", cases)
    atomic_write_csv(output / "inverse/failure_ledger.csv", pd.DataFrame(failure_rows, columns=failure_columns))
    atomic_write_csv(output / "inverse/selected_parameter_records.csv", pd.DataFrame(parameter_rows))
    if cases.empty:
        atomic_write_csv(
            output / "inverse/aggregate_results.csv",
            pd.DataFrame(
                columns=[
                    "network_size", "engine", "sensor_count", "method", "scope", "evidence_class",
                    "case_count", "exact_top1_rate", "within_1_hop_rate", "within_2_hop_rate",
                    "top3_coverage_rate", "top5_coverage_rate", "mean_graph_distance_hops",
                    "mean_inspection_burden", "ambiguity_family_coverage_rate",
                    "mean_relative_residual_norm",
                ]
            ),
        )
        return
    aggregates = (
        cases.groupby(["network_size", "engine", "sensor_count", "method", "scope", "evidence_class"], dropna=False)
        .agg(
            case_count=("true_node", "size"),
            exact_top1_rate=("top1_hit", "mean"),
            within_1_hop_rate=("within_1_hop", "mean"),
            within_2_hop_rate=("within_2_hop", "mean"),
            top3_coverage_rate=("top3_hit", "mean"),
            top5_coverage_rate=("top5_hit", "mean"),
            mean_graph_distance_hops=("top1_graph_distance_hops", "mean"),
            mean_inspection_burden=("inspection_burden_until_true", "mean"),
            ambiguity_family_coverage_rate=("ambiguity_family_hit", "mean"),
            mean_relative_residual_norm=("relative_residual_norm", "mean"),
        )
        .reset_index()
    )
    atomic_write_csv(output / "inverse/aggregate_results.csv", aggregates)


def build_summaries(output: Path) -> None:
    """Regenerate summaries from row-level ledgers only."""

    baseline = pd.read_csv(output / "hydraulics/baseline_status.csv", keep_default_na=False)
    perturbations = pd.read_csv(output / "hydraulics/perturbation_status.csv", keep_default_na=False)
    diagnostics_path = output / "identifiability/matrix_diagnostics.csv"
    diagnostics = pd.read_csv(diagnostics_path) if diagnostics_path.exists() and diagnostics_path.stat().st_size else pd.DataFrame()
    perturbations["primary_converged"] = perturbations["primary_converged"].astype(str).str.lower().eq("true")
    baseline["primary_converged"] = baseline["primary_converged"].astype(str).str.lower().eq("true")
    network_summary = (
        perturbations.groupby(["network_id", "seed", "network_size", "engine", "matrix_status"], dropna=False)
        .agg(
            attempted_columns=("candidate_node", "size"),
            complete_columns=("primary_converged", "sum"),
            total_perturbation_runtime_seconds=("elapsed_seconds", "sum"),
            median_perturbation_runtime_seconds=("elapsed_seconds", "median"),
        )
        .reset_index()
    )
    network_summary["sensitivity_column_completion_rate"] = network_summary["complete_columns"] / network_summary["attempted_columns"]
    network_summary = network_summary.merge(
        baseline[["network_id", "engine", "primary_converged", "elapsed_seconds"]].rename(
            columns={"primary_converged": "baseline_complete", "elapsed_seconds": "baseline_runtime_seconds"}
        ),
        on=["network_id", "engine"],
        how="left",
    )
    network_summary["complete_matrix"] = network_summary["matrix_status"].eq("complete_matrix")
    atomic_write_csv(output / "summaries/network_level_summary.csv", network_summary)
    size_summary = (
        network_summary.groupby(["network_size", "engine"], dropna=False)
        .agg(
            network_count=("network_id", "size"),
            baseline_completion_rate=("baseline_complete", "mean"),
            sensitivity_column_completion_rate=("sensitivity_column_completion_rate", "mean"),
            complete_matrix_rate=("complete_matrix", "mean"),
            median_baseline_runtime_seconds=("baseline_runtime_seconds", "median"),
            median_matrix_runtime_seconds=("total_perturbation_runtime_seconds", "median"),
        )
        .reset_index()
    )
    atomic_write_csv(output / "summaries/size_level_summary.csv", size_summary)
    solver_summary = (
        network_summary.groupby("engine")
        .agg(
            network_count=("network_id", "size"),
            baseline_completion_rate=("baseline_complete", "mean"),
            sensitivity_column_completion_rate=("sensitivity_column_completion_rate", "mean"),
            complete_matrix_rate=("complete_matrix", "mean"),
            total_runtime_seconds=("total_perturbation_runtime_seconds", "sum"),
        )
        .reset_index()
    )
    atomic_write_csv(output / "summaries/solver_level_summary.csv", solver_summary)
    headline = {
        "workstream_id": WORKSTREAM_ID,
        "status": "pilot_incomplete_full_family_not_executed",
        "generated_at_utc": utc_now(),
        "executed_networks": sorted(network_summary["network_id"].unique().tolist()),
        "executed_network_count": int(network_summary["network_id"].nunique()),
        "complete_matrix_counts": {
            str(row.engine): int(row.complete_matrices)
            for row in network_summary.groupby("engine").agg(complete_matrices=("complete_matrix", "sum")).reset_index().itertuples()
        },
        "full_phase3_denominator_networks": 25,
        "full_large_network_denominator_networks": 10,
        "full_experiment_executed": False,
        "claim_boundary": (
            "Matched-equation pilot evidence only; not corrected Phase 3, field, "
            "pressure-calibrated, or operational evidence."
        ),
    }
    if not diagnostics.empty:
        headline["identifiability_matrix_rows"] = len(diagnostics)
    atomic_write_json(output / "summaries/headline_results.json", headline)
    for name, frame in (
        ("table_02_hydraulic_completion_summary", size_summary),
        (
            "table_05_identifiability_by_network_size",
            diagnostics
            if len(diagnostics.columns)
            else pd.DataFrame(columns=["network_id", "network_size", "engine", "sensor_count"]),
        ),
        ("table_07_failure_ledger_summary", perturbations.loc[~perturbations["primary_converged"]]),
    ):
        atomic_write_csv(output / "tables/source_data" / f"{name}.csv", frame)


def git_context() -> dict[str, Any]:
    branch = subprocess.run(["git", "branch", "--show-current"], cwd=ROOT, check=False, capture_output=True, text=True).stdout.strip()
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=False, capture_output=True, text=True).stdout.strip()
    status = subprocess.run(["git", "status", "--short"], cwd=ROOT, check=False, capture_output=True, text=True).stdout.splitlines()
    return {"branch": branch, "commit": commit, "working_tree_dirty": bool(status), "status_line_count": len(status)}


def write_static_workstream_files(output: Path, command: str) -> None:
    """Write protocol draft, configuration, and provenance manifests."""

    import matplotlib
    import scipy
    import wntr

    config = {
        "workstream_id": WORKSTREAM_ID,
        "phase3_input_root": repository_relative(PHASE3_ROOT),
        "network_seeds": list(SEEDS),
        "configurations": {
            str(size): {"sensor_counts": list(values[0]), "asset_candidate_rows": values[1]}
            for size, values in CONFIGURATIONS.items()
        },
        "engines": list(ENGINE_LABELS),
        "evidence_labels": list(EVIDENCE_LABELS),
        "epsilon_m3s": EPSILON,
        "hydraulic_assumptions": {
            "analysis": "steady_state",
            "demand_model": "demand_driven",
            "headloss": "Hazen-Williams",
            "source_reference": 0,
            "junction_elevations_m": 0.0,
            "reservoir_head_m": 0.0,
        },
        "matrix_contract": "all_non_source_observation_nodes_by_all_non_source_candidate_nodes",
        "ambiguity_thresholds": list(AMBIGUITY_THRESHOLDS),
        "positive_ridge_alpha": POSITIVE_RIDGE_ALPHA,
    }
    metrics = {
        "effective_rank_entropy": "exp(-sum(p_i log p_i)), where p_i = singular_value_i / sum(singular_values)",
        "matrix_relative_frobenius_error": "||A_local - A_epanet||_F / ||A_epanet||_F",
        "head_normalised_mae": "mean(abs(-h_local - h_epanet_relative)) / max(abs(h_epanet_relative))",
        "flow_normalised_l1_error": "sum(abs(-q_local - q_epanet)) / sum(abs(q_epanet))",
        "ambiguity_family": "connected component of absolute sensitivity-column cosine >= threshold",
        "complete_matrix": "baseline valid and every declared non-source perturbation column finite and valid",
        "inverse_scope": "noiseless A @ x single-leak linear identifiability diagnostic",
    }
    figure_manifest = {
        "workstream_id": WORKSTREAM_ID,
        "figures": [
            {
                "figure_number": number,
                "canonical_stem": stem,
                "scientific_question": question,
                "completion_status": "pending",
                "reason": "Figure builder has not yet run",
            }
            for number, stem, question in (
                (1, "figure_01_hydraulic_completion_by_network_size", "Which engines complete baselines and perturbation columns by size?"),
                (2, "figure_02_complete_sensitivity_matrix_rate", "Which engines generate complete sensitivity matrices by size?"),
                (3, "figure_03_solver_runtime_by_network_size", "How does baseline and sensitivity runtime scale?"),
                (4, "figure_04_epanet_local_head_agreement", "Do common successful local and EPANET baselines agree?"),
                (5, "figure_05_sensitivity_matrix_frobenius_error", "Do complete local and EPANET matrices agree in Frobenius norm?"),
                (6, "figure_06_minimum_column_cosine_by_network_size", "Do matched sensitivity-column directions agree?"),
                (7, "figure_07_ambiguity_family_size_distribution", "Does sensitivity ambiguity worsen with network size?"),
                (8, "figure_08_singular_value_spectrum", "How do normalised singular spectra change with size?"),
                (9, "figure_09_single_leak_localisation_by_network_size", "How does linear-identifiability localisation vary by size?"),
                (10, "figure_10_sensor_vs_non_sensor_localisation", "Do sensor-node leaks localise more exactly?"),
            )
        ],
    }
    atomic_write_json(output / "config/workstream_config.json", config)
    atomic_write_json(output / "config/metric_definitions.json", metrics)
    if not (output / "config/figure_manifest.json").exists():
        atomic_write_json(output / "config/figure_manifest.json", figure_manifest)
    run_id = hashlib.sha256(f"{WORKSTREAM_ID}|{utc_now()}|{command}".encode()).hexdigest()[:16]
    environment = {
        "captured_at_utc": utc_now(),
        "python": sys.version,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "pandas": pd.__version__,
        "wntr": wntr.__version__,
        "matplotlib": matplotlib.__version__,
        "operating_system": platform.platform(),
        "epanet_requested_version": "2.2",
    }
    run_manifest = {
        "workstream_id": WORKSTREAM_ID,
        "run_id": run_id,
        "started_at_utc": utc_now(),
        "command": command,
        "git": git_context(),
        "configuration_sha256": hashlib.sha256(stable_json(config).encode()).hexdigest(),
        "full_experiment_executed": False,
    }
    atomic_write_json(output / "manifests/environment_manifest.json", environment)
    atomic_write_json(output / "manifests/run_manifest.json", run_manifest)
    history = output / "manifests/command_history.txt"
    prior = history.read_text(encoding="utf-8") if history.exists() else ""
    atomic_write_text(history, prior + f"{utc_now()}\t{command}\n")
    atomic_write_text(output / "logs/workstream.log", f"{utc_now()} workstream initialised\n")


def write_reader_files(output: Path) -> None:
    """Create reader-facing workstream documentation without altering frozen authorities."""

    readme = """# EPANET large-network closure v1

This separate, versioned workstream tests whether the frozen Phase 3 n100/n150
failures were primarily local-solver failures and whether large-network
sensitivity matrices also show worse linear leak-localisation ambiguity.

Evidence is limited to matched-equation, steady-state, demand-driven,
Hazen-Williams simulations with zero junction elevation and source-referenced
heads. It is not a corrected Phase 3 result, calibrated-pressure evidence, or
field/operational validation.

Use `scripts/run_epanet_large_network_closure.py --help` for stage commands.
Every summary is regenerated from retained row-level outputs. Failed baselines,
perturbations, incomplete matrices, and inverse failures remain in their declared
denominators.
"""
    protocol = f"""# EPANET large-network closure v1 protocol draft

Status: working protocol draft; not a frozen authority and not a completed study.

## Scientific questions

1. Can EPANET generate complete matrices for frozen n100/n150 networks?
2. Does frozen flow-derived initialisation close the local-solver gap?
3. Where both local starts succeed, are states and matrices equivalent?
4. Where local and EPANET succeed, do heads, flows, and sensitivities agree?
5. Do larger networks have worse rank, column ambiguity, or linear localisation?

## Frozen inputs and matched assumptions

Inputs are read from `{repository_relative(PHASE3_ROOT)}` for seeds
{', '.join(map(str, SEEDS))}. The study retains topology, demands, pipe
properties, sensor sets, and declared asset candidates. Hydraulics are steady
state, demand driven, Hazen-Williams, zero junction elevation, zero-metre source
reference, and EPANET 2.2. No frozen input or closeout is modified.

## Matrix contract

One baseline and one perturbation per non-source junction are solved at
`epsilon = {EPSILON:.9g} m^3/s`. `A_all` contains all non-source observation
rows by all non-source candidate columns in deterministic node order, in
`m per (m^3/s)`. Sensor matrices are exact row slices of `A_all`.

## Hydraulic paths and acceptance

The paths are `local_zero_start`, `local_flow_initialised`, and
`epanet_matched`. Local solver settings remain 200 iterations/evaluations,
project tolerance `{LOCAL_TOLERANCE_M3S:.1e} m^3/s`, and root tolerance
`{ROOT_TOLERANCE:.1e}`. EPANET must return a backend code below 100, finite
states, and continuity L-infinity at most
`{EPANET_CONTINUITY_TOLERANCE_M3S:.1e} m^3/s`. A matrix is complete only when
the baseline and every declared column are valid and finite. Warnings and
failures are retained, never converted to successes.

## Metrics and inverse scope

Hydraulic and matrix agreement, numerical rank, entropy effective rank,
singular spectra, column cosines, graph distance, and ambiguity families at
0.95, 0.98, and 0.999 are computed only where their prerequisites exist.
The inverse stage is a noiseless single-leak `A @ x` identifiability ceiling
using validated NNLS and fixed positive Ridge; all-node and asset-candidate
conditional scopes are reported separately. Residual is supporting evidence.

## Failure handling, outputs, and claim boundary

Every attempt remains in ledgers and incomplete matrices retain NaN columns.
Summaries use declared attempts as denominators. Figures read saved CSV/JSON/NPY
evidence and never rerun hydraulics. Conclusions are restricted to these frozen,
matched-equation synthetic networks; no field, SCADA, pressure-calibration,
operational, or realistic multi-state claim is authorised.
"""
    result_index = """# Result index

Status: infrastructure/pilot workstream. See `summaries/headline_results.json`
for the machine-readable execution status.

- `inventory/`: frozen family, sensor, and asset-candidate inventories.
- `hydraulics/`: baseline, perturbation, failure, and common-success comparisons.
- `matrices/`: all-junction matrices, deterministic sensor slices, and metadata.
- `identifiability/`: rank, singular-value, cosine, and ambiguity diagnostics.
- `inverse/`: labelled linear-identifiability cases and aggregates.
- `summaries/`: summaries regenerated from row-level ledgers.
- `figures/` and `tables/`: derived publication/report/presentation artifacts.
- `manifests/`: environment, command, input, and output provenance.

Any current figures are preliminary and reflect only the networks listed in the
headline manifest. Unexecuted frozen networks remain outside the pilot numerator;
the full 25-network family and full 10-network n100/n150 denominator have not been
completed unless the headline manifest explicitly says otherwise. This workstream
cannot yet establish corrected Phase 3, operational, or field conclusions.
"""
    headline_path = output / "summaries/headline_results.json"
    network_summary_path = output / "summaries/network_level_summary.csv"
    if headline_path.exists() and network_summary_path.exists():
        headline = json.loads(headline_path.read_text(encoding="utf-8"))
        network_summary = pd.read_csv(network_summary_path, keep_default_na=False)
        rows = [
            "| Network | Engine | Baseline | Columns | Matrix |",
            "|---|---|---:|---:|---|",
        ]
        for row in network_summary.sort_values(["network_size", "engine"]).itertuples(index=False):
            rows.append(
                f"| {row.network_id} | `{row.engine}` | {_as_bool(row.baseline_complete)} | "
                f"{int(row.complete_columns)}/{int(row.attempted_columns)} | {row.matrix_status} |"
            )
        result_index += (
            "\n## Executed pilot\n\nExecuted networks: "
            + ", ".join(f"`{item}`" for item in headline["executed_networks"])
            + ".\n\n"
            + "\n".join(rows)
            + "\n\nAll ten declared figures are pilot/preliminary until the remaining frozen seeds are run.\n"
        )
    atomic_write_text(output / "README.md", readme)
    atomic_write_text(output / "PROTOCOL.md", protocol)
    atomic_write_text(output / "RESULT_INDEX.md", result_index)


def write_output_hashes(output: Path) -> None:
    excluded = {output / "manifests/output_hashes.json"}
    payload = {
        repository_relative(path): {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
        for path in sorted(output.rglob("*"))
        if path.is_file() and path not in excluded and "scratch" not in path.parts
    }
    atomic_write_json(output / "manifests/output_hashes.json", payload)
