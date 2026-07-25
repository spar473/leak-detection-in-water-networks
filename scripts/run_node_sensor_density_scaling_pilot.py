#!/usr/bin/env python3
"""Run the preregistered node_sensor_density_scaling_v1 pilot (110 attempts).

Executes only the frozen "Pilot dependency" scope of
docs/node_sensor_leak_scaling_v1/NODE_SENSOR_DENSITY_SCALING_PROTOCOL.md:

- Densification probe: sizes 45 and 90, seeds 20260801/20260802, both
  initialization policies, all 11 cases = 88 primary attempts, plus the
  sensitivity-eligibility pass for cells whose flow_derived baseline converges.
- Large-scale probe: size 400, seed 20260801, both initialization policies,
  all 11 cases = 22 primary attempts, plus its sensitivity-eligibility pass
  if the flow_derived baseline converges.

This script must not be used to generate anything outside the 110-attempt
pilot scope. The full densification grid (2,200 attempts) and large-scale
tier (550 attempts) require separate, explicitly authorised execution.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np
import pandas as pd
from scipy.optimize import root

ROOT = Path(__file__).resolve().parents[1]
FORWARD_ROOT = ROOT / "forward-model-refined"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(FORWARD_ROOT) not in sys.path:
    sys.path.insert(0, str(FORWARD_ROOT))

from core.hydraulics import HeadLossModel  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

PROTOCOL_ID = "node_sensor_density_scaling_v1"
PILOT_ID = "node_sensor_density_scaling_v1_pilot"
PROTOCOL_DOCUMENT = (
    ROOT / "docs" / "node_sensor_leak_scaling_v1" / "NODE_SENSOR_DENSITY_SCALING_PROTOCOL.md"
)
DEFAULT_OUTPUT = ROOT / "results" / "next_phase" / PILOT_ID
GIS_SNAPSHOT = ROOT / "data" / "previous_generated" / "map_backed_titahi_bay_20260613" / "raw_gis"

# --- Pilot cell definitions (frozen; do not extend without new sign-off) ---
DENSIFICATION_SIZES = (45, 90)
DENSIFICATION_SEEDS = (20260801, 20260802)
LARGE_SCALE_SIZE = 400
LARGE_SCALE_SEED = 20260801

PILOT_CELLS = [
    {"tier": "densification", "size": size, "seed": seed}
    for size in DENSIFICATION_SIZES
    for seed in DENSIFICATION_SEEDS
] + [{"tier": "large_scale", "size": LARGE_SCALE_SIZE, "seed": LARGE_SCALE_SEED}]

INITIALIZATION_POLICIES = ("zero_start", "flow_derived")

SENSOR_COUNT = 12
CANDIDATE_COUNT = 10
POPULATION = 270
DAYS = 14
TRUE_LEAK_COUNT = 2
LEAKAGE_FRACTION = 0.08
RATE_MIN_LPS = 0.002
RATE_MEDIAN_LPS = 0.018
RATE_MAX_LPS = 0.08

QUANTILES = (("q00", 0.0), ("q25", 0.25), ("q50", 0.5), ("q75", 0.75), ("q100", 1.0))
PAIR_CASES = (
    ("pair_q00_q100", "q00", "q100"),
    ("pair_q25_q75", "q25", "q75"),
    ("pair_q00_q50", "q00", "q50"),
    ("pair_q50_q100", "q50", "q100"),
    ("pair_q25_q100", "q25", "q100"),
)
SINGLE_RATE_M3S = 1e-5
PAIR_RATE_M3S = 1.5e-5

ROOT_TOLERANCE = 1e-9
PROJECT_TOLERANCE_M3S = 1e-6
ENERGY_TOLERANCE_M = 1e-10
BALANCE_TOLERANCE_M3S = 1e-12
SCALED_ACCEPTANCE_TOLERANCE = 1e-3
MAX_ITERATIONS = 200
MAXFEV = max(2000, MAX_ITERATIONS * 20)
SENSITIVITY_EPSILON_M3S = 1e-5

SOURCE_HASHES = {
    "scripts/generate_realistic_map_network.py": "925ddcfb943a753d5d5af7bceb7f238f89816444396ce68eb4fe3959147558e0",
    "forward-model-refined/core/solver.py": "bb863322df76d3c4e4b829c72608e61aa048ce5e863f2bca2a4b79525cb1a73f",
    "forward-model-refined/core/hydraulics.py": "55caaebfbab6f0b61d31e0e02a4b070dd90632995c6e8c3921fa623d28b9931d",
    "forward-model-refined/core/sensitivity.py": "e464561b6edb95dbb6c2504fc0008d785f75ba04a4d92cfadd10d085e2b24837",
    "scripts/validate_external_hydraulics.py": "b434eb4d0817ac1b8c2a595f74878b4bcb146ac9b4be61721c717664cb3f9840",
    "requirements-lock.txt": "017d5d67b245ec19260f7f2502e46ac41db8436000aa571785584170f4c18406",
    "requirements-external-validation.lock.txt": "6b9e91812da51c582d06f481ab953ea7aaaa681dbc8dfbd5aa471edbdf0668e0",
}
GIS_HASHES = {
    "water_fittings_nodes.geojson": "8fcf500853257f9221840fb0e784425cd37f6aa4f16e138078de702765a3e35e",
    "water_hydrants.geojson": "c3f959b9c8b6cde48d5a42382934f445ff5179f543094051192eb5c00b5a39a0",
    "water_pipes.geojson": "a73a8df25d5a3b43f1d6a86b1cfeffa72f20c1cf540f39e7de1b8ea9787b0e2d",
    "water_reservoirs_tanks.geojson": "56e089f65c72394fdad5da1a5514b4167a4ee72c09b01dcf2fed938065d25e25",
    "water_valves.geojson": "9556e4014197e6042f3999b91c087f7f9ab1404702b3f8825fbd092aaea76160",
}

FAILURE_TAXONOMY_ORDER = (
    "generation_failed",
    "topology_disconnected",
    "source_unreachable",
    "exception",
    "nonfinite_state",
    "optimizer_stagnation_status_4",
    "optimizer_stagnation_status_5",
    "maximum_evaluations_status_2",
    "step_tolerance_status_3",
    "continuity_residual_failed",
    "energy_residual_failed",
    "source_balance_failed",
    "success",
    "unresolved_backend_failure",
)

# Remaining full-campaign denominators, gated on this pilot's cost estimate.
REMAINING_DENSIFICATION_ATTEMPTS = 2_200 - 88
REMAINING_LARGE_SCALE_ATTEMPTS = 550 - 22
FULL_DENSIFICATION_NETWORKS = 100
FULL_LARGE_SCALE_NETWORKS = 25


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def stable_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=True)


def verify_frozen_sources() -> None:
    mismatches = []
    for relative, expected in SOURCE_HASHES.items():
        actual = sha256_file(ROOT / relative)
        if actual != expected:
            mismatches.append(f"{relative}: expected {expected}, found {actual}")
    for name, expected in GIS_HASHES.items():
        actual = sha256_file(GIS_SNAPSHOT / name)
        if actual != expected:
            mismatches.append(f"GIS {name}: expected {expected}, found {actual}")
    if mismatches:
        raise RuntimeError("Frozen Protocol A source mismatch:\n" + "\n".join(mismatches))


def write_protocol_snapshot(output: Path) -> None:
    lines = [
        f"protocol_id: {PROTOCOL_ID}",
        f"pilot_id: {PILOT_ID}",
        "baseline_commit: 3d79d1b2384824810047f796ba6efefa149c7897",
        f"protocol_document_sha256: {sha256_file(PROTOCOL_DOCUMENT)}",
        "primary_environment:",
        "  python: 3.12.10",
        "  numpy: 2.0.0",
        "  scipy: 1.14.0",
        "  pandas: 2.2.2",
        "  networkx: 3.6.1",
        "  matplotlib: 3.9.0",
        "  scikit_learn: 1.5.1",
        "densification_probe:",
        f"  sizes: {list(DENSIFICATION_SIZES)}",
        f"  seeds: {list(DENSIFICATION_SEEDS)}",
        "  initialization_policies: [zero_start, flow_derived]",
        "  cases_per_network: 11",
        "  primary_attempts: 88",
        "large_scale_probe:",
        f"  size: {LARGE_SCALE_SIZE}",
        f"  seed: {LARGE_SCALE_SEED}",
        "  initialization_policies: [zero_start, flow_derived]",
        "  cases_per_network: 11",
        "  primary_attempts: 22",
        "combined_pilot_primary_attempts: 110",
        "solver:",
        "  backend: scipy.optimize.root",
        "  method: hybr",
        f"  root_tolerance: {ROOT_TOLERANCE}",
        f"  maxfev: {MAXFEV}",
        f"  project_tolerance_m3s: {PROJECT_TOLERANCE_M3S}",
        f"  energy_tolerance_m: {ENERGY_TOLERANCE_M}",
        f"  balance_tolerance_m3s: {BALANCE_TOLERANCE_M3S}",
        f"  scaled_acceptance_tolerance: {SCALED_ACCEPTANCE_TOLERANCE}",
        f"sensitivity_epsilon_m3s: {SENSITIVITY_EPSILON_M3S}",
        "source_hashes:",
        *(f"  {relative}: {digest}" for relative, digest in SOURCE_HASHES.items()),
        "gis_hashes:",
        *(f"  {name}: {digest}" for name, digest in GIS_HASHES.items()),
    ]
    (output / "protocol_snapshot.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def normalize_generated_paths(folder: Path, output: Path) -> None:
    replacements = (
        (str(output.resolve()), "${NSDS_OUTPUT_DIR}"),
        (str(ROOT.resolve()), "${REPOSITORY_ROOT}"),
    )
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".json", ".md", ".csv"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        normalised = text
        for before, after in replacements:
            normalised = normalised.replace(before, after)
        if normalised != text:
            path.write_text(normalised, encoding="utf-8")


def generator_command(size: int, seed: int, folder: Path) -> list[str]:
    return [
        sys.executable,
        str(ROOT / "scripts" / "generate_realistic_map_network.py"),
        "--data-source", "local-gis-snapshot",
        "--gis-snapshot-dir", str(GIS_SNAPSHOT),
        "--no-allow-fallback",
        "--target-nodes", str(size),
        "--sensor-count", str(SENSOR_COUNT),
        "--seed", str(seed),
        "--population", str(POPULATION),
        "--days", str(DAYS),
        "--leak-candidate-count", str(CANDIDATE_COUNT),
        "--true-leak-count", str(TRUE_LEAK_COUNT),
        "--target-leakage-fraction", str(LEAKAGE_FRACTION),
        "--candidate-leak-rate-min-lps", str(RATE_MIN_LPS),
        "--candidate-leak-rate-median-lps", str(RATE_MEDIAN_LPS),
        "--candidate-leak-rate-max-lps", str(RATE_MAX_LPS),
        "--output-dir", str(folder),
    ]


def cell_tag(size: int, seed: int) -> str:
    return f"n{size}_s{seed}"


def generate_networks(output: Path) -> pd.DataFrame:
    generated_root = output / "generated_networks"
    generated_root.mkdir(parents=True, exist_ok=True)
    environment = os.environ.copy()
    environment.setdefault("MPLCONFIGDIR", "/tmp/p4p-nsds-pilot-mpl")
    environment.setdefault("XDG_CACHE_HOME", "/tmp/p4p-nsds-pilot-cache")
    rows: list[dict[str, Any]] = []
    for cell in PILOT_CELLS:
        size, seed, tier = cell["size"], cell["seed"], cell["tier"]
        tag = cell_tag(size, seed)
        folder = generated_root / tag
        command = generator_command(size, seed, folder)
        started = time.perf_counter()
        completed = subprocess.run(
            command, cwd=ROOT, env=environment, check=False, text=True, capture_output=True
        )
        elapsed = time.perf_counter() - started
        status = "generated" if completed.returncode == 0 else "generation_failed"
        rows.append(
            {
                "tier": tier,
                "network_size": size,
                "network_seed": seed,
                "cell_tag": tag,
                "generation_status": status,
                "generation_returncode": completed.returncode,
                "generation_elapsed_seconds": elapsed,
                "generation_stdout_tail": completed.stdout[-2000:],
                "generation_stderr_tail": completed.stderr[-2000:],
            }
        )
        if completed.returncode != 0:
            continue
        normalize_generated_paths(folder, output)
    generation_log = pd.DataFrame(rows)
    generation_log.to_csv(output / "generation_log.csv", index=False, lineterminator="\n")
    failed = generation_log[generation_log["generation_status"] != "generated"]
    if not failed.empty:
        raise RuntimeError(
            "Network generation failed for cell(s): "
            + ", ".join(failed["cell_tag"].tolist())
            + ". Failures are retained in generation_log.csv per the frozen protocol; "
            "the cell is not regenerated with a different seed."
        )
    return generation_log


def network_graph(data: dict[str, Any]) -> nx.Graph:
    graph = nx.Graph()
    graph.add_nodes_from(int(node["id"]) for node in data["nodes"])
    graph.add_edges_from((int(edge["source"]), int(edge["target"])) for edge in data["edges"])
    return graph


def quantile_nodes(graph: nx.Graph, source: int = 0) -> dict[str, int]:
    distances = nx.single_source_shortest_path_length(graph, source)
    ordered = sorted(
        (node for node in graph.nodes if int(node) != source),
        key=lambda node: (distances[node], int(node)),
    )
    if len(ordered) < len(QUANTILES):
        raise ValueError("At least five non-source nodes are required")
    return {
        label: int(ordered[math.floor(quantile * (len(ordered) - 1))])
        for label, quantile in QUANTILES
    }


def case_rows_for_cell(tier: str, size: int, seed: int, data: dict[str, Any]) -> list[dict[str, Any]]:
    graph = network_graph(data)
    source = int(data["metadata"]["source_node"])
    distances = nx.single_source_shortest_path_length(graph, source)
    selected = quantile_nodes(graph, source)
    tag = cell_tag(size, seed)
    rows: list[dict[str, Any]] = []

    def add(case_order: int, case_id: str, support: list[int], rates: list[float]) -> None:
        rows.append(
            {
                "attempt_id": f"{tag}:{case_id}",
                "tier": tier,
                "network_size": size,
                "network_seed": seed,
                "case_order": case_order,
                "case_id": case_id,
                "case_type": "baseline" if not support else "single" if len(support) == 1 else "pair",
                "support_nodes": ";".join(map(str, support)),
                "rates_m3s": ";".join(f"{rate:.17g}" for rate in rates),
                "total_leak_rate_m3s": float(sum(rates)),
                "source_distances_hops": ";".join(str(distances[node]) for node in support),
                "selection_rule": "source_hop_quantiles_then_node_id",
                "evidence_class": "pilot_controlled_scaling",
            }
        )

    add(0, "baseline", [], [])
    for offset, (label, _) in enumerate(QUANTILES, start=1):
        add(offset, f"single_{label}", [selected[label]], [SINGLE_RATE_M3S])
    for offset, (case_id, left, right) in enumerate(PAIR_CASES, start=6):
        add(offset, case_id, [selected[left], selected[right]], [PAIR_RATE_M3S, PAIR_RATE_M3S])
    return rows


def write_manifests(output: Path) -> pd.DataFrame:
    snapshot_rows: list[dict[str, Any]] = []
    for path in sorted(GIS_SNAPSHOT.glob("*")):
        snapshot_rows.append(
            {
                "record_type": "snapshot_file",
                "source_file": path.relative_to(ROOT).as_posix(),
                "sha256": sha256_file(path),
            }
        )

    network_rows: list[dict[str, Any]] = []
    case_rows: list[dict[str, Any]] = []
    for cell in PILOT_CELLS:
        size, seed, tier = cell["size"], cell["seed"], cell["tier"]
        tag = cell_tag(size, seed)
        folder = output / "generated_networks" / tag
        network_path = folder / "network.json"
        data = json.loads(network_path.read_text(encoding="utf-8"))
        validation = json.loads((folder / "validation_summary.json").read_text(encoding="utf-8"))
        graph = network_graph(data)
        source = int(data["metadata"]["source_node"])
        connected = nx.is_connected(graph)
        distances = nx.single_source_shortest_path_length(graph, source) if connected else nx.single_source_shortest_path_length(graph.subgraph(nx.node_connected_component(graph, source)), source)
        source_reachable = len(distances) == graph.number_of_nodes()
        demands = np.asarray([float(node["demand"]) for node in data["nodes"]], dtype=float)
        network_rows.append(
            {
                "record_type": "generated_network",
                "tier": tier,
                "network_size": size,
                "network_seed": seed,
                "cell_tag": tag,
                "source_file": str(network_path.relative_to(output)),
                "sha256": sha256_file(network_path),
                "node_count": graph.number_of_nodes(),
                "edge_count": graph.number_of_edges(),
                "cycle_rank": graph.number_of_edges() - graph.number_of_nodes() + nx.number_connected_components(graph),
                "bridge_count": len(list(nx.bridges(graph))) if connected else -1,
                "connected": connected,
                "source_reachable": source_reachable,
                "maximum_source_distance_hops": max(distances.values()) if distances else -1,
                "median_source_distance_hops": float(np.median(list(distances.values()))) if distances else float("nan"),
                "total_non_source_demand_m3s": float(demands[demands > 0].sum()),
                "demand_balance_m3s": float(demands.sum()),
                "generator_baseline_converged": bool(
                    validation["hydraulic_solver"]["strict_tolerance_1e-6"]["converged"]
                ),
                "generator_baseline_residual": float(
                    validation["hydraulic_solver"]["strict_tolerance_1e-6"]["residual"]
                ),
                "generator_baseline_nfev": int(
                    validation["hydraulic_solver"]["strict_tolerance_1e-6"]["iterations"]
                ),
                "artifact_count": sum(1 for path in folder.rglob("*") if path.is_file()),
            }
        )
        if not (connected and source_reachable):
            continue
        case_rows.extend(case_rows_for_cell(tier, size, seed, data))

    manifest = pd.DataFrame(snapshot_rows + network_rows)
    manifest.to_csv(output / "network_manifest.csv", index=False, lineterminator="\n")
    cases = pd.DataFrame(case_rows).sort_values(["tier", "network_size", "network_seed", "case_order"])
    cases.to_csv(output / "case_manifest.csv", index=False, lineterminator="\n")
    return cases


def classify_failure(
    *, status: int, backend_success: bool, finite_state: bool, continuity_ok: bool, energy_ok: bool, balance_ok: bool
) -> str:
    if not finite_state:
        return "nonfinite_state"
    if status == 4:
        return "optimizer_stagnation_status_4"
    if status == 5:
        return "optimizer_stagnation_status_5"
    if status == 2:
        return "maximum_evaluations_status_2"
    if status == 3:
        return "step_tolerance_status_3"
    if not continuity_ok:
        return "continuity_residual_failed"
    if not energy_ok:
        return "energy_residual_failed"
    if not balance_ok:
        return "source_balance_failed"
    if backend_success:
        return "success"
    return "unresolved_backend_failure"


def leak_vector_from_case(network, row: Any) -> np.ndarray:
    leaks = np.zeros(network.num_nodes, dtype=float)
    support = [int(item) for item in str(row.support_nodes).split(";") if item]
    rates = [float(item) for item in str(row.rates_m3s).split(";") if item]
    index_by_node = {int(node): index for index, node in enumerate(network.nodes)}
    for node, rate in zip(support, rates, strict=True):
        leaks[index_by_node[node]] = rate
    return leaks


def hydraulic_attempt(
    network,
    demands: np.ndarray,
    leaks: np.ndarray,
    *,
    initialization_policy: str,
    warm_start_heads: np.ndarray | None = None,
    record_history: bool = True,
) -> dict[str, Any]:
    """Solve one attempt under zero_start / flow_derived / warm_start_from_baseline."""
    solver = HydraulicSolver(
        network, max_iterations=MAX_ITERATIONS, tolerance=PROJECT_TOLERANCE_M3S,
        root_tolerance=ROOT_TOLERANCE, source_index=0,
    )
    base_demands = np.asarray(demands, dtype=float)
    leak_vector = np.asarray(leaks, dtype=float)
    balanced = (base_demands + leak_vector).astype(float, copy=True)
    imbalance = float(np.sum(balanced))
    if abs(imbalance) > 1e-12:
        balanced[solver.source_index] -= imbalance
    flow_scale = max(float(np.sum(np.abs(balanced[solver.unknown_indices]))), 1e-12)

    if initialization_policy == "zero_start":
        x0 = np.zeros(solver.num_nodes - 1, dtype=float)
        reference_heads = np.zeros(solver.num_nodes, dtype=float)
    elif initialization_policy == "flow_derived":
        reference_flows = solver._init_flows(balanced)
        reference_heads = solver._heads_from_flows(reference_flows)
        x0 = reference_heads[solver.unknown_indices]
    elif initialization_policy == "warm_start_from_baseline":
        if warm_start_heads is None:
            raise ValueError("warm_start_from_baseline requires warm_start_heads")
        reference_heads = np.asarray(warm_start_heads, dtype=float)
        x0 = reference_heads[solver.unknown_indices]
    else:
        raise ValueError(f"Unknown initialization policy: {initialization_policy}")

    initial_heads = np.zeros(solver.num_nodes, dtype=float)
    initial_heads[solver.unknown_indices] = x0
    initial_flows = solver._flows_from_heads(initial_heads)
    initial_continuity = np.asarray(solver.B @ initial_flows - balanced, dtype=float)

    history: list[dict[str, Any]] = []
    previous = None

    def continuity_residual(h_unknown: np.ndarray) -> np.ndarray:
        nonlocal previous
        heads = np.zeros(solver.num_nodes, dtype=float)
        heads[solver.unknown_indices] = h_unknown
        flows = solver._flows_from_heads(heads)
        continuity = np.asarray(solver.B @ flows - balanced, dtype=float)
        if record_history:
            step = np.zeros_like(h_unknown) if previous is None else np.asarray(h_unknown - previous, dtype=float)
            history.append(
                {
                    "evaluation_index": len(history),
                    "head_l2": float(np.linalg.norm(heads)),
                    "head_linf": float(np.max(np.abs(heads))),
                    "evaluation_step_l2": float(np.linalg.norm(step)),
                    "raw_continuity_linf": float(np.max(np.abs(continuity))),
                    "raw_continuity_l2": float(np.linalg.norm(continuity)),
                    "scaled_continuity_linf": float(np.max(np.abs(continuity)) / flow_scale),
                    "scaled_continuity_l2": float(np.linalg.norm(continuity) / flow_scale),
                }
            )
            previous = np.asarray(h_unknown, dtype=float).copy()
        return continuity[solver.unknown_indices] / flow_scale

    caught_warnings: list[str] = []
    started = time.perf_counter()
    with warnings.catch_warnings(record=True) as warning_records:
        warnings.simplefilter("always")
        result = root(
            continuity_residual, x0, method="hybr", tol=ROOT_TOLERANCE, options={"maxfev": MAXFEV},
        )
        caught_warnings = [str(item.message) for item in warning_records]
    elapsed = time.perf_counter() - started

    final_heads = np.zeros(solver.num_nodes, dtype=float)
    final_heads[solver.unknown_indices] = np.asarray(result.x, dtype=float)
    final_flows = solver._flows_from_heads(final_heads)
    final_continuity = np.asarray(solver.B @ final_flows - balanced, dtype=float)
    head_diff = final_heads[solver.edge_src_idx] - final_heads[solver.edge_tgt_idx]
    final_energy = np.asarray(head_diff - HeadLossModel.head_loss(final_flows, solver.r), dtype=float)
    raw_linf = float(np.max(np.abs(final_continuity)))
    raw_l2 = float(np.linalg.norm(final_continuity))
    energy_linf = float(np.max(np.abs(final_energy))) if final_energy.size else 0.0
    source_balance = abs(float(-balanced[solver.source_index] - np.sum(balanced[solver.unknown_indices])))
    finite_state = bool(
        np.all(np.isfinite(final_heads)) and np.all(np.isfinite(final_flows)) and np.all(np.isfinite(final_continuity))
    )
    continuity_ok = bool(raw_linf <= PROJECT_TOLERANCE_M3S)
    energy_ok = bool(energy_linf <= ENERGY_TOLERANCE_M)
    balance_ok = bool(source_balance <= BALANCE_TOLERANCE_M3S)
    backend_success = bool(result.success)
    status = int(getattr(result, "status", -1))
    primary_converged = bool(backend_success and finite_state and continuity_ok and energy_ok and balance_ok)
    classification = classify_failure(
        status=status, backend_success=backend_success, finite_state=finite_state,
        continuity_ok=continuity_ok, energy_ok=energy_ok, balance_ok=balance_ok,
    )
    return {
        "initialization_policy": initialization_policy,
        "backend_success": backend_success,
        "backend_status": status,
        "termination_message": str(result.message).replace("\n", " "),
        "nfev": int(getattr(result, "nfev", len(history))),
        "primary_converged": primary_converged,
        "failure_category": classification,
        "finite_state": finite_state,
        "initial_raw_continuity_linf": float(np.max(np.abs(initial_continuity))),
        "final_raw_continuity_linf": raw_linf,
        "final_raw_continuity_l2": raw_l2,
        "final_scaled_continuity_linf": raw_linf / flow_scale,
        "final_scaled_continuity_l2": raw_l2 / flow_scale,
        "scaled_residual_acceptable": bool(raw_linf / flow_scale <= SCALED_ACCEPTANCE_TOLERANCE),
        "final_energy_linf": energy_linf,
        "flow_scale": flow_scale,
        "source_balance_abs_m3s": source_balance,
        "head_abs_max": float(np.max(np.abs(final_heads))),
        "flow_abs_max": float(np.max(np.abs(final_flows))) if final_flows.size else 0.0,
        "reference_head_abs_max": float(np.max(np.abs(reference_heads))),
        "elapsed_seconds": float(elapsed),
        "warnings_json": stable_json(caught_warnings),
        "warm_start": "disabled" if initialization_policy != "warm_start_from_baseline" else "flow_derived_baseline",
        "continuation_status": "disabled",
        "retry_status": "disabled",
        "residual_scaling": "global_non_source_absolute_demand_sum",
        "initial_heads": initial_heads,
        "initial_flows": initial_flows,
        "initial_continuity": initial_continuity,
        "final_heads": final_heads,
        "final_flows": final_flows,
        "final_continuity": final_continuity,
        "history": history,
        "solver": solver,
        "balanced_demands": balanced,
    }


def run_primary_solves(output: Path) -> None:
    cases = pd.read_csv(output / "case_manifest.csv", keep_default_na=False)
    attempt_rows: list[dict[str, Any]] = []
    history_rows: list[dict[str, Any]] = []
    node_rows: list[dict[str, Any]] = []
    pipe_rows: list[dict[str, Any]] = []
    baseline_heads_cache: dict[str, np.ndarray] = {}

    for cell in PILOT_CELLS:
        size, seed, tier = cell["size"], cell["seed"], cell["tier"]
        tag = cell_tag(size, seed)
        network_path = output / "generated_networks" / tag / "network.json"
        if not network_path.exists():
            continue
        network = load_network_from_json(str(network_path))
        data = json.loads(network_path.read_text(encoding="utf-8"))
        graph = network_graph(data)
        connected = nx.is_connected(graph)
        distances = (
            nx.single_source_shortest_path_length(graph, 0)
            if connected
            else nx.single_source_shortest_path_length(graph.subgraph(nx.node_connected_component(graph, 0)), 0)
        )
        bridges = {frozenset(edge) for edge in nx.bridges(graph)} if connected else set()
        cell_cases = cases[(cases["network_size"] == size) & (cases["network_seed"] == seed)].sort_values("case_order")

        for policy in INITIALIZATION_POLICIES:
            for case in cell_cases.itertuples(index=False):
                leaks = leak_vector_from_case(network, case)
                result = hydraulic_attempt(
                    network, np.asarray(network.demands, dtype=float), leaks,
                    initialization_policy=policy,
                )
                if policy == "flow_derived" and case.case_id == "baseline" and result["primary_converged"]:
                    baseline_heads_cache[tag] = result["final_heads"].copy()

                attempt = {
                    key: value
                    for key, value in result.items()
                    if key not in {
                        "initial_heads", "initial_flows", "initial_continuity",
                        "final_heads", "final_flows", "final_continuity", "history", "solver", "balanced_demands",
                    }
                }
                attempt.update(
                    {
                        "attempt_id": case.attempt_id,
                        "tier": tier,
                        "network_size": size,
                        "network_seed": seed,
                        "case_order": case.case_order,
                        "case_id": case.case_id,
                        "case_type": case.case_type,
                        "support_nodes": case.support_nodes,
                        "rates_m3s": case.rates_m3s,
                        "total_leak_rate_m3s": case.total_leak_rate_m3s,
                        "evidence_class": "pilot_controlled_scaling",
                        "network_sha256": sha256_file(network_path),
                        "exception_type": "",
                        "exception_message": "",
                    }
                )
                attempt_rows.append(attempt)
                for history in result["history"]:
                    history_rows.append(
                        {
                            "attempt_id": case.attempt_id, "tier": tier, "network_size": size,
                            "network_seed": seed, "initialization_policy": policy, "case_id": case.case_id, **history,
                        }
                    )
                support = {int(item) for item in str(case.support_nodes).split(";") if item}
                leak_rates = {
                    int(node): float(rate)
                    for node, rate in zip(
                        [item for item in str(case.support_nodes).split(";") if item],
                        [item for item in str(case.rates_m3s).split(";") if item],
                        strict=True,
                    )
                }
                for index, node in enumerate(network.nodes):
                    node_id = int(node)
                    node_rows.append(
                        {
                            "attempt_id": case.attempt_id, "tier": tier, "network_size": size,
                            "network_seed": seed, "initialization_policy": policy, "case_id": case.case_id,
                            "node_id": node_id,
                            "source_distance_hops": int(distances.get(node_id, -1)),
                            "is_source": node_id == 0,
                            "is_leak": node_id in support,
                            "leak_rate_m3s": leak_rates.get(node_id, 0.0),
                            "balanced_demand_m3s": float(result["balanced_demands"][index]),
                            "initial_head": float(result["initial_heads"][index]),
                            "final_head": float(result["final_heads"][index]),
                            "final_continuity_residual": float(result["final_continuity"][index]),
                            "finite": bool(np.isfinite(result["final_heads"][index])),
                        }
                    )
                solver = result["solver"]
                for index, edge in enumerate(data["edges"]):
                    source = int(edge["source"])
                    target = int(edge["target"])
                    pipe_rows.append(
                        {
                            "attempt_id": case.attempt_id, "tier": tier, "network_size": size,
                            "network_seed": seed, "initialization_policy": policy, "case_id": case.case_id,
                            "pipe_index": index,
                            "pipe_id": str(edge.get("pipe_id") or f"P{index}"),
                            "source": source, "target": target,
                            "is_bridge": frozenset((source, target)) in bridges,
                            "final_flow": float(result["final_flows"][index]),
                            "finite": bool(np.isfinite(result["final_flows"][index])),
                        }
                    )

    attempts = pd.DataFrame(attempt_rows).sort_values(["tier", "network_size", "network_seed", "initialization_policy", "case_order"])
    history = pd.DataFrame(history_rows)
    nodes = pd.DataFrame(node_rows)
    pipes = pd.DataFrame(pipe_rows)
    attempts.to_csv(output / "attempt_diagnostics.csv", index=False, lineterminator="\n")
    history.to_csv(output / "function_evaluation_history.csv", index=False, lineterminator="\n")
    nodes.to_csv(output / "node_states.csv", index=False, lineterminator="\n")
    pipes.to_csv(output / "pipe_states.csv", index=False, lineterminator="\n")

    np.savez(
        output / "flow_derived_baseline_heads.npz",
        **{tag: heads for tag, heads in baseline_heads_cache.items()},
    )
    with (output / "flow_derived_baseline_eligible_cells.json").open("w", encoding="utf-8") as handle:
        json.dump(sorted(baseline_heads_cache.keys()), handle, indent=2)

    write_rescue_analysis(output, attempts)
    write_failure_taxonomy(output, attempts)


def write_rescue_analysis(output: Path, attempts: pd.DataFrame) -> None:
    rows = []
    for (tier, size, seed), group in attempts.groupby(["tier", "network_size", "network_seed"], sort=True):
        zero = group[group["initialization_policy"] == "zero_start"].set_index("case_id")["primary_converged"]
        flow = group[group["initialization_policy"] == "flow_derived"].set_index("case_id")["primary_converged"]
        joined = pd.DataFrame({"zero_start": zero, "flow_derived": flow})
        zero_failures = joined[~joined["zero_start"]]
        recovered = int((zero_failures["flow_derived"]).sum())
        lost = int((joined["zero_start"] & ~joined["flow_derived"]).sum())
        rows.append(
            {
                "tier": tier,
                "network_size": int(size),
                "network_seed": int(seed),
                "zero_start_failures": int(len(zero_failures)),
                "recovered_by_flow_derived": recovered,
                "flow_derived_only_failures_lost_vs_zero_start": lost,
            }
        )
    for tier, tier_group in attempts.groupby("tier", sort=True):
        for size, group in tier_group.groupby("network_size", sort=True):
            zero = group[group["initialization_policy"] == "zero_start"]
            flow = group[group["initialization_policy"] == "flow_derived"]
            merged = zero.merge(flow, on=["network_seed", "case_id"], suffixes=("_zero", "_flow"))
            zero_failures = merged[~merged["primary_converged_zero"]]
            recovered = int(zero_failures["primary_converged_flow"].sum())
            lost = int((merged["primary_converged_zero"] & ~merged["primary_converged_flow"]).sum())
            rows.append(
                {
                    "tier": tier,
                    "network_size": int(size),
                    "network_seed": "all",
                    "zero_start_failures": int(len(zero_failures)),
                    "recovered_by_flow_derived": recovered,
                    "flow_derived_only_failures_lost_vs_zero_start": lost,
                }
            )
    pd.DataFrame(rows).sort_values(["tier", "network_size", "network_seed"], key=lambda s: s.astype(str)).to_csv(
        output / "rescue_analysis.csv", index=False, lineterminator="\n"
    )


def write_failure_taxonomy(output: Path, attempts: pd.DataFrame) -> None:
    taxonomy = (
        attempts.groupby(["tier", "network_size", "network_seed", "initialization_policy", "failure_category"], dropna=False)
        .size()
        .rename("attempt_count")
        .reset_index()
    )
    taxonomy.to_csv(output / "failure_taxonomy.csv", index=False, lineterminator="\n")


def run_sensitivity_eligibility(output: Path) -> None:
    eligible_cells = json.loads((output / "flow_derived_baseline_eligible_cells.json").read_text(encoding="utf-8"))
    baseline_heads_archive = np.load(output / "flow_derived_baseline_heads.npz")
    rows: list[dict[str, Any]] = []
    b_eligibility_rows: list[dict[str, Any]] = []
    network_manifest = pd.read_csv(output / "network_manifest.csv")
    network_manifest = network_manifest[network_manifest["record_type"] == "generated_network"]

    for cell in PILOT_CELLS:
        size, seed, tier = cell["size"], cell["seed"], cell["tier"]
        tag = cell_tag(size, seed)
        manifest_row = network_manifest[network_manifest["cell_tag"] == tag]
        generation_ok = bool(manifest_row.iloc[0]["connected"]) and bool(manifest_row.iloc[0]["source_reachable"]) if not manifest_row.empty else False
        baseline_converged = tag in eligible_cells
        if not baseline_converged:
            b_eligibility_rows.append(
                {
                    "tier": tier, "network_size": size, "network_seed": seed, "cell_tag": tag,
                    "generation_ok": generation_ok,
                    "flow_derived_baseline_converged": False,
                    "all_columns_converged": False,
                    "columns_attempted": 0,
                    "columns_converged": 0,
                    "b_eligible": False,
                    "b_eligibility_status": "hydraulic_generation_failed" if generation_ok else "generation_failed",
                }
            )
            continue

        network_path = output / "generated_networks" / tag / "network.json"
        network = load_network_from_json(str(network_path))
        baseline_heads = np.asarray(baseline_heads_archive[tag], dtype=float)
        demands = np.asarray(network.demands, dtype=float)
        columns_converged = 0
        for node_index in range(network.num_nodes):
            if node_index == 0:
                continue
            leaks = np.zeros(network.num_nodes, dtype=float)
            leaks[node_index] = SENSITIVITY_EPSILON_M3S
            result = hydraulic_attempt(
                network, demands, leaks,
                initialization_policy="warm_start_from_baseline",
                warm_start_heads=baseline_heads,
                record_history=False,
            )
            converged = bool(result["primary_converged"])
            columns_converged += int(converged)
            rows.append(
                {
                    "tier": tier, "network_size": size, "network_seed": seed, "cell_tag": tag,
                    "column_node": node_index,
                    "primary_converged": converged,
                    "failure_category": result["failure_category"],
                    "nfev": result["nfev"],
                    "final_raw_continuity_linf": result["final_raw_continuity_linf"],
                    "final_scaled_continuity_linf": result["final_scaled_continuity_linf"],
                    "final_energy_linf": result["final_energy_linf"],
                    "source_balance_abs_m3s": result["source_balance_abs_m3s"],
                    "elapsed_seconds": result["elapsed_seconds"],
                }
            )
        columns_attempted = network.num_nodes - 1
        all_columns_converged = columns_converged == columns_attempted
        b_eligibility_rows.append(
            {
                "tier": tier, "network_size": size, "network_seed": seed, "cell_tag": tag,
                "generation_ok": generation_ok,
                "flow_derived_baseline_converged": True,
                "all_columns_converged": all_columns_converged,
                "columns_attempted": columns_attempted,
                "columns_converged": columns_converged,
                "b_eligible": bool(generation_ok and all_columns_converged),
                "b_eligibility_status": "b_eligible" if (generation_ok and all_columns_converged) else "hydraulic_generation_failed",
            }
        )

    pd.DataFrame(rows).to_csv(output / "sensitivity_eligibility.csv", index=False, lineterminator="\n")
    pd.DataFrame(b_eligibility_rows).to_csv(output / "b_eligibility_manifest.csv", index=False, lineterminator="\n")


def write_artifact_manifest(output: Path) -> None:
    manifest_path = output / "artifact_manifest.json"
    rows = []
    for path in sorted(output.rglob("*")):
        if not path.is_file() or path == manifest_path:
            continue
        rows.append(
            {"path": str(path.relative_to(output)), "sha256": sha256_file(path), "bytes": path.stat().st_size}
        )
    payload = {"pilot_id": PILOT_ID, "artifact_count_excluding_manifest": len(rows), "artifacts": rows}
    manifest_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument(
        "--stage",
        choices=("generate", "solve", "sensitivity", "manifest", "all"),
        default="all",
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = args.output_dir.resolve()
    verify_frozen_sources()
    if args.stage in {"generate", "all"}:
        output.mkdir(parents=True, exist_ok=True)
        if not (output / "protocol_snapshot.yaml").exists():
            write_protocol_snapshot(output)
        generate_networks(output)
        write_manifests(output)
    if args.stage in {"solve", "all"}:
        run_primary_solves(output)
    if args.stage in {"sensitivity", "all"}:
        run_sensitivity_eligibility(output)
    if args.stage in {"manifest", "all"}:
        write_artifact_manifest(output)


if __name__ == "__main__":
    main()
