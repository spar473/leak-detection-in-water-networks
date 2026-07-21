"""Datum-shift and numerical-observation fragility validation for EPANET v2.

This module deliberately consumes the retained v2 matrix package read-only.  It
does not alter the frozen Phase 3 inputs or either closure workstream.
"""

from __future__ import annotations

import argparse
import json
import math
import tempfile
import time
import xml.etree.ElementTree as element_tree
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from scipy.optimize import nnls

from scripts.epanet_large_network_closure import (
    EPSILON,
    PHASE3_ROOT,
    ROOT,
    atomic_write_csv,
    atomic_write_json,
    atomic_write_text,
    graph_from_data,
    repository_relative,
    sha256_file,
)
from scripts.epanet_large_network_closure_v2 import deterministic_noise_seed
from scripts.validate_external_hydraulics import build_wntr_canonical_network

WORKSTREAM_ID = "epanet_datum_and_fragility_validation_v1"
OUTPUT = ROOT / "results" / "workstreams" / WORKSTREAM_ID
V1_ROOT = ROOT / "results" / "workstreams" / "epanet_large_network_closure_v1"
V2_ROOT = ROOT / "results" / "workstreams" / "epanet_large_network_closure_v2"
SIZES = (45, 60, 75, 100, 150)
SEEDS = (20260721, 20260722, 20260723, 20260724, 20260725)
REPRESENTATIVE_SEED = 20260721
OFFSETS_M = (0.0, 25.0, 50.0, 75.0, 100.0)
SAFETY_MARGIN_M = 1e-6
PERTURBATION_GRID_M = (0.0, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2)
NONZERO_REPEATS = 3
FLOW_L1_TOLERANCE = 0.01  # Phase 1 canonical flow-comparison convention.
SENSITIVITY_FRO_TOLERANCE = 0.01  # Phase 1 full-matrix convention.
MIN_COLUMN_COSINE_TOLERANCE = 0.999  # Phase 1 full-matrix convention.
HEAD_SHIFT_ABS_TOLERANCE_M = 1e-6
MATERIAL_TOP1_DECLINE = 0.10
MEDIAN_FLIP_RATE = 0.50
PLATEAU_ABS_TOLERANCE = 0.02


def _atomic_tree(output: Path) -> None:
    for name in (
        "config",
        "manifests",
        "datum_shift",
        "fragility",
        "summaries",
        "figures",
        "tables",
        "logs",
        "scratch",
    ):
        (output / name).mkdir(parents=True, exist_ok=True)


def _hash_tree(root: Path) -> dict[str, dict[str, Any]]:
    return {
        repository_relative(path): {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _metadata(network_id: str) -> dict[str, Any]:
    candidates = []
    for path in sorted((V2_ROOT / "matrices" / "metadata").glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if payload.get("network_id") == network_id and payload.get("engine") == "epanet_matched":
            candidates.append(payload)
    if len(candidates) != 1:
        raise RuntimeError(f"Expected one EPANET metadata record for {network_id}, found {len(candidates)}")
    return candidates[0]


def _network_data(seed: int, size: int) -> tuple[Path, dict[str, Any]]:
    path = PHASE3_ROOT / "networks" / f"seed_{seed}" / f"n{size}" / "network.json"
    return path, json.loads(path.read_text(encoding="utf-8"))


def _representative_nodes(data: dict[str, Any]) -> list[int]:
    """Choose first, lower-middle, and last non-source nodes in frozen order."""
    source = int(data["metadata"].get("source_node", 0))
    nodes = [int(item["id"]) for item in data["nodes"] if int(item["id"]) != source]
    return [nodes[0], nodes[(len(nodes) - 1) // 2], nodes[-1]]


def _minimum_pressure_clearing_offset(minimum_pressure_m: float, safety_margin_m: float = SAFETY_MARGIN_M) -> float:
    """Return the smallest non-negative datum increment that makes pressure positive."""
    if safety_margin_m <= 0:
        raise ValueError("The predeclared safety margin must be positive")
    return max(0.0, -float(minimum_pressure_m) + safety_margin_m)


def _direction_agreement(original: np.ndarray, shifted: np.ndarray) -> float:
    active = np.maximum(np.abs(original), np.abs(shifted)) > 1e-12
    return float(np.mean(np.signbit(original[active]) == np.signbit(shifted[active]))) if np.any(active) else 1.0


def _column_cosines(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    denominator = np.linalg.norm(left, axis=0) * np.linalg.norm(right, axis=0)
    return np.divide(np.sum(left * right, axis=0), denominator, out=np.ones(left.shape[1]), where=denominator > 0)


def _run_state(data: dict[str, Any], scratch: Path, offset_m: float, leak_node: int | None = None) -> dict[str, Any]:
    """Run the frozen DD/zero-elevation EPANET model at a shifted reservoir datum."""
    import wntr
    from wntr.epanet.toolkit import ENepanet
    from wntr.epanet.util import EN

    model = build_wntr_canonical_network(data)
    source = int(data["metadata"].get("source_node", 0))
    source_node = model.get_node(f"N{source}")
    if source_node is None:
        raise RuntimeError(f"Missing source N{source}")
    source_node.base_head = float(offset_m)
    if leak_node is not None:
        node = model.get_node(f"N{int(leak_node)}")
        if node is None:
            raise RuntimeError(f"Missing leak node N{leak_node}")
        node.demand_timeseries_list[0].base_value = float(node.base_demand) + EPSILON
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="datum_shift_", dir=scratch) as temp:
        prefix = str(Path(temp) / "state")
        inp, rpt, binary = prefix + ".inp", prefix + ".rpt", prefix + ".bin"
        wntr.network.write_inpfile(model, inp, units="LPS", version=2.2, force_coordinates=True)
        toolkit = ENepanet(version=2.2)
        started = time.perf_counter()
        try:
            toolkit.ENopen(inp, rpt, binary)
            toolkit.ENsolveH()
            elapsed = time.perf_counter() - started
            code = int(toolkit.errcode)
            heads = {name: float(toolkit.ENgetnodevalue(toolkit.ENgetnodeindex(name), EN.HEAD)) for name in model.node_name_list}
            pressures = {
                name: float(toolkit.ENgetnodevalue(toolkit.ENgetnodeindex(name), EN.PRESSURE)) for name in model.junction_name_list
            }
            flows = {name: float(toolkit.ENgetlinkvalue(toolkit.ENgetlinkindex(name), EN.FLOW)) / 1000.0 for name in model.link_name_list}
        finally:
            if toolkit.isOpen():
                toolkit.ENclose()
    return {
        "heads": heads,
        "pressures": pressures,
        "flows": flows,
        "warning_code": code if 0 < code < 100 else 0,
        "runtime_seconds": elapsed,
    }


def _state_arrays(data: dict[str, Any], state: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray, list[int], list[str]]:
    node_ids = [int(item["id"]) for item in data["nodes"]]
    pipes = [str(edge.get("pipe_id") or f"P{i}") for i, edge in enumerate(data["edges"])]
    source = int(data["metadata"].get("source_node", 0))
    heads = np.asarray([state["heads"][f"N{node}"] for node in node_ids], dtype=float)
    pressures = np.asarray([state["pressures"][f"N{node}"] for node in node_ids if node != source], dtype=float)
    flows = np.asarray([state["flows"][pipe] for pipe in pipes], dtype=float)
    return heads, pressures, flows, node_ids, pipes


def _continuity_linf(data: dict[str, Any], flows: np.ndarray, leak_node: int | None = None) -> float:

    path, _ = _network_data(int(data["metadata"]["seed"]), int(data["metadata"]["target_nodes"])) if False else (None, None)
    # The passed JSON has the canonical node order, so form the incidence matrix directly.
    node_ids = [int(item["id"]) for item in data["nodes"]]
    lookup = {node: index for index, node in enumerate(node_ids)}
    balance = np.asarray([float(item["demand"]) for item in data["nodes"]], dtype=float)
    if leak_node is not None:
        balance[lookup[int(leak_node)]] += EPSILON
        balance[lookup[int(data["metadata"].get("source_node", 0))]] -= EPSILON
    incidence = np.zeros((len(node_ids), len(data["edges"])), dtype=float)
    for index, edge in enumerate(data["edges"]):
        incidence[lookup[int(edge["source"])], index] = 1.0
        incidence[lookup[int(edge["target"])], index] = -1.0
    # EPANET link direction uses positive from start to end, hence B q + demand = 0.
    return float(np.max(np.abs(incidence @ flows + balance)))


def _invariance(original: dict[str, Any], shifted: dict[str, Any], offset_m: float, data: dict[str, Any]) -> dict[str, float]:
    heads0, _, flows0, node_ids, _ = _state_arrays(data, original)
    heads1, _, flows1, _, _ = _state_arrays(data, shifted)
    source_index = node_ids.index(int(data["metadata"].get("source_node", 0)))
    source_relative_error = float(np.max(np.abs((heads1 - heads1[source_index]) - (heads0 - heads0[source_index]))))
    return {
        "maximum_head_shift_error_m": float(np.max(np.abs((heads1 - heads0) - offset_m))),
        "flow_normalised_l1_difference": float(np.sum(np.abs(flows1 - flows0)) / max(np.sum(np.abs(flows0)), np.finfo(float).tiny)),
        "flow_direction_agreement": _direction_agreement(flows0, flows1),
        "source_referenced_head_max_abs_error_m": source_relative_error,
    }


def _first_level(values: pd.DataFrame, predicate: Iterable[bool]) -> float | None:
    for level, passed in zip(values.perturbation_m.tolist(), predicate, strict=True):
        if passed:
            return float(level)
    return None


def _write_protocol(output: Path) -> None:
    config = {
        "workstream_id": WORKSTREAM_ID,
        "scientific_label": "numerical_observation_perturbation_stress",
        "representative_seed": REPRESENTATIVE_SEED,
        "representative_sizes": list(SIZES),
        "source_head_offsets_m": list(OFFSETS_M),
        "pressure_clearing_safety_margin_m": SAFETY_MARGIN_M,
        "representative_perturbation_rule": "first_lower_middle_last non-source node in frozen node order",
        "full_family_perturbation_rule": "first_lower_middle_last non-source node in frozen node order",
        "invariance_tolerances": {
            "maximum_head_shift_error_m": HEAD_SHIFT_ABS_TOLERANCE_M,
            "flow_normalised_l1_difference": FLOW_L1_TOLERANCE,
            "flow_direction_agreement": 1.0,
            "sensitivity_relative_frobenius_difference": SENSITIVITY_FRO_TOLERANCE,
            "minimum_matched_column_cosine": MIN_COLUMN_COSINE_TOLERANCE,
        },
        "perturbation_grid_m": list(PERTURBATION_GRID_M),
        "nonzero_repeat_count": NONZERO_REPEATS,
        "fragility_thresholds_predeclared": {
            "material_top1_decline_absolute": MATERIAL_TOP1_DECLINE,
            "median_ranking_flip_rate": MEDIAN_FLIP_RATE,
            "plateau_absolute_distance_from_1e-2_top1": PLATEAU_ABS_TOLERANCE,
        },
        "ranking_flip_definition": "the deterministic top-ranked NNLS candidate differs from the clean top-ranked candidate",
        "analytic_margin_criterion": "non-negative single-column residual ranking at highest sensor count",
    }
    atomic_write_json(output / "config/validation_config.json", config)
    atomic_write_text(
        output / "PROTOCOL.md",
        """# EPANET datum and fragility validation v1 protocol

The matched v2 DD, zero-elevation, Hazen-Williams model is reused without
changing topology, demands, candidates, perturbation size, or solver settings.
Only the reservoir/reference head is incremented.  A positive `1e-6 m` margin
is added to the deterministic offset `max(0, -minimum_pressure + margin)`.

The numerical-observation perturbation stress uses the frozen absolute grid and
three deterministic repeats at non-zero levels.  It is not a sensor-noise or
operational model.  Material Top-1 decline is predeclared as >=0.10 absolute,
median flipping as >=0.50, and plateau proximity as <=0.02 absolute from the
`1e-2 m` Top-1 rate.
""",
    )
    atomic_write_text(
        output / "README.md",
        "# EPANET datum and fragility validation v1\n\n"
        "This isolated workstream tests whether code 6 is a pure artificial-datum "
        "warning and maps numerical observation fragility of retained exact matrices.\n",
    )
    atomic_write_text(
        output / "RESULT_INDEX.md",
        "# Result index\n\n"
        "- `datum_shift/`: raw representative and family datum tests.\n"
        "- `fragility/`: seed-level perturbation stress and analytic margins.\n"
        "- `summaries/`, `tables/`, `figures/`: derived evidence from retained sources.\n",
    )


def verify_existing_evidence(output: Path) -> None:
    status = json.loads((V2_ROOT / "summaries" / "workstream_status.json").read_text())
    warning = pd.read_csv(V2_ROOT / "hydraulics" / "warnings_and_failures.csv")
    clean = pd.read_csv(V2_ROOT / "inverse" / "clean" / "case_results.csv")
    noisy = pd.read_csv(V2_ROOT / "inverse" / "noise_stress" / "case_results.csv")
    from wntr.epanet.exceptions import EN_ERROR_CODES

    rows = []
    for path in sorted((V2_ROOT / "matrices" / "epanet").glob("*_baseline_heads.npy")):
        array = np.load(path, allow_pickle=False)
        stem = path.name.replace("_epanet_matched_baseline_heads.npy", "")
        seed = int(stem.split("_seed_")[1].split("_")[0])
        size = int(stem.split("_seed_")[0].removeprefix("n"))
        rows.append(
            {
                "network_id": f"seed_{seed}:n{size}",
                "seed": seed,
                "network_size": size,
                "minimum_source_referenced_head_m": float(np.min(array)),
                "maximum_source_referenced_head_m": float(np.max(array)),
            }
        )
    baseline = pd.DataFrame(rows).sort_values(["seed", "network_size"])
    atomic_write_csv(output / "datum_shift/v2_retained_baseline_pressure_range.csv", baseline)
    payload = {
        "v2_status": status,
        "warning_row_count": int(len(warning)),
        "warning_code_counts": {str(k): int(v) for k, v in warning.warning_code.value_counts(dropna=False).items()},
        "warning_network_count": int(warning.network_id.nunique()),
        "clean_nnls_all_node_top1_by_size": {
            str(k): float(v)
            for k, v in clean[(clean.method == "nnls") & (clean.scope == "all_node")].groupby("network_size").top1_hit.mean().items()
        },
        "fixed_1e_4_noise_nnls_all_node_top1_by_size_condition": {
            f"{size}:{condition}": float(value)
            for (size, condition), value in noisy[(noisy.method == "nnls") & (noisy.scope == "all_node")]
            .groupby(["network_size", "condition"])
            .top1_hit.mean()
            .items()
        },
        "wntr_version": __import__("wntr").__version__,
        "epanet_warning_code_6_definition": EN_ERROR_CODES[6],
        "matched_contract": {"demand_model": "DD", "junction_elevation_m": 0.0, "reservoir_reference_head_m": 0.0},
    }
    atomic_write_json(output / "summaries/existing_evidence_verification.json", payload)


def datum_shift(output: Path) -> None:
    representative_rows: list[dict[str, Any]] = []
    sensitivity_rows: list[dict[str, Any]] = []
    for size in SIZES:
        _, data = _network_data(REPRESENTATIVE_SEED, size)
        nodes = _representative_nodes(data)
        states: dict[float, dict[int | None, dict[str, Any]]] = {}
        zero = _run_state(data, output / "scratch", 0.0)
        _, pressure0, _, _, _ = _state_arrays(data, zero)
        required = _minimum_pressure_clearing_offset(float(np.min(pressure0)))
        for offset in (*OFFSETS_M, required):
            if offset in states:
                continue
            states[offset] = {None: _run_state(data, output / "scratch", offset)}
            for node in nodes:
                states[offset][node] = _run_state(data, output / "scratch", offset, node)
        baseline_states = states[0.0]
        for offset, shifted in states.items():
            base = shifted[None]
            _, pressures, flows, _, _ = _state_arrays(data, base)
            inv = _invariance(baseline_states[None], base, offset, data)
            representative_rows.append(
                {
                    "network_id": f"seed_{REPRESENTATIVE_SEED}:n{size}",
                    "seed": REPRESENTATIVE_SEED,
                    "network_size": size,
                    "offset_kind": "pressure_clearing" if math.isclose(offset, required) else "fixed_grid",
                    "source_head_offset_m": offset,
                    "warning_code": base["warning_code"],
                    "minimum_junction_pressure_m": float(np.min(pressures)),
                    "maximum_junction_pressure_m": float(np.max(pressures)),
                    "continuity_linf_m3s": _continuity_linf(data, flows),
                    "runtime_seconds": base["runtime_seconds"],
                    "flow_direction_agreement": inv["flow_direction_agreement"],
                    "flow_normalised_l1_difference": inv["flow_normalised_l1_difference"],
                    "maximum_head_shift_error_m": inv["maximum_head_shift_error_m"],
                    "source_referenced_head_max_abs_error_m": inv["source_referenced_head_max_abs_error_m"],
                }
            )
            original_matrix = []
            shifted_matrix = []
            for node in nodes:
                h0, _, _, ids, _ = _state_arrays(data, baseline_states[node])
                hb, _, _, _, _ = _state_arrays(data, baseline_states[None])
                h1, _, _, _, _ = _state_arrays(data, shifted[node])
                hs, _, _, _, _ = _state_arrays(data, base)
                source = int(data["metadata"].get("source_node", 0))
                observations = [i for i, item in enumerate(ids) if item != source]
                original_matrix.append(((h0 - hb) / EPSILON)[observations])
                shifted_matrix.append(((h1 - hs) / EPSILON)[observations])
            left, right = np.asarray(original_matrix).T, np.asarray(shifted_matrix).T
            sensitivity_rows.append(
                {
                    "network_id": f"seed_{REPRESENTATIVE_SEED}:n{size}",
                    "network_size": size,
                    "source_head_offset_m": offset,
                    "selected_nodes": ";".join(map(str, nodes)),
                    "sensitivity_relative_frobenius_difference": float(
                        np.linalg.norm(right - left) / max(np.linalg.norm(left), np.finfo(float).tiny)
                    ),
                    "minimum_matched_column_cosine": float(np.min(_column_cosines(left, right))),
                    "warning_disappeared": int(offset > 0 and base["warning_code"] != 6),
                }
            )
    representative = pd.DataFrame(representative_rows)
    sensitivity = pd.DataFrame(sensitivity_rows)
    atomic_write_csv(output / "datum_shift/representative_offset_states.csv", representative)
    atomic_write_csv(output / "datum_shift/representative_sensitivity_invariance.csv", sensitivity)
    # Keep exactly the raw states used to support table values.
    atomic_write_json(
        output / "datum_shift/representative_state_manifest.json",
        {
            "representative_seed": REPRESENTATIVE_SEED,
            "offsets_m": [float(v) for v in sorted({row["source_head_offset_m"] for row in representative_rows})],
            "candidate_nodes_by_size": {str(size): _representative_nodes(_network_data(REPRESENTATIVE_SEED, size)[1]) for size in SIZES},
        },
    )


def full_family_datum_audit(output: Path) -> None:
    rows: list[dict[str, Any]] = []
    sens: list[dict[str, Any]] = []
    for seed in SEEDS:
        for size in SIZES:
            network_id = f"seed_{seed}:n{size}"
            _, data = _network_data(seed, size)
            state0 = _run_state(data, output / "scratch", 0.0)
            _, pressures0, flows0, node_ids, _ = _state_arrays(data, state0)
            required = _minimum_pressure_clearing_offset(float(np.min(pressures0)))
            shifted = _run_state(data, output / "scratch", required)
            _, pressures1, flows1, _, _ = _state_arrays(data, shifted)
            inv = _invariance(state0, shifted, required, data)
            nodes = _representative_nodes(data)
            metadata = _metadata(network_id)
            matrix = np.load(ROOT / metadata["all_junction_matrix_path"], allow_pickle=False)
            candidates = [int(x) for x in metadata["candidate_nodes"]]
            source = int(data["metadata"].get("source_node", 0))
            indexes = [candidates.index(node) for node in nodes]
            shifted_columns = []
            for node in nodes:
                leaked = _run_state(data, output / "scratch", required, node)
                h_leak, _, _, _, _ = _state_arrays(data, leaked)
                h_base, _, _, _, _ = _state_arrays(data, shifted)
                shifted_columns.append(((h_leak - h_base) / EPSILON)[[i for i, n in enumerate(node_ids) if n != source]])
            original = matrix[:, indexes]
            shifted_matrix = np.asarray(shifted_columns).T
            fro = float(np.linalg.norm(shifted_matrix - original) / max(np.linalg.norm(original), np.finfo(float).tiny))
            cosine = float(np.min(_column_cosines(original, shifted_matrix)))
            rows.append(
                {
                    "network_id": network_id,
                    "seed": seed,
                    "network_size": size,
                    "original_minimum_pressure_m": float(np.min(pressures0)),
                    "required_offset_m": required,
                    "applied_offset_m": required,
                    "shifted_minimum_pressure_m": float(np.min(pressures1)),
                    "original_warning_code": state0["warning_code"],
                    "shifted_warning_code": shifted["warning_code"],
                    "flow_normalised_l1_difference": inv["flow_normalised_l1_difference"],
                    "flow_direction_agreement": inv["flow_direction_agreement"],
                    "maximum_head_shift_error_m": inv["maximum_head_shift_error_m"],
                    "flow_invariance_passed": bool(
                        inv["flow_normalised_l1_difference"] <= FLOW_L1_TOLERANCE and inv["flow_direction_agreement"] == 1.0
                    ),
                    "sensitivity_invariance_passed": bool(fro <= SENSITIVITY_FRO_TOLERANCE and cosine >= MIN_COLUMN_COSINE_TOLERANCE),
                }
            )
            sens.append(
                {
                    "network_id": network_id,
                    "seed": seed,
                    "network_size": size,
                    "selected_nodes": ";".join(map(str, nodes)),
                    "sensitivity_relative_frobenius_difference": fro,
                    "minimum_matched_column_cosine": cosine,
                }
            )
    atomic_write_csv(output / "datum_shift/full_family_warning_audit.csv", pd.DataFrame(rows))
    atomic_write_csv(output / "datum_shift/full_family_sensitivity_invariance.csv", pd.DataFrame(sens))


def _rank(solution: np.ndarray, nodes: Sequence[int]) -> list[int]:
    return [int(nodes[i]) for i in sorted(range(len(nodes)), key=lambda i: (-float(solution[i]), int(nodes[i])))]


def _noise(signal: np.ndarray, seed: int, level: float) -> np.ndarray:
    return signal + np.random.default_rng(seed).normal(0.0, level, size=signal.shape)


def fragility(output: Path) -> None:
    rows: list[dict[str, Any]] = []
    analytic: list[dict[str, Any]] = []
    sensor_inventory = pd.read_csv(V2_ROOT / "inventory" / "sensor_configuration_inventory.csv", keep_default_na=False)
    for seed in SEEDS:
        for size in SIZES:
            network_id = f"seed_{seed}:n{size}"
            data_path, data = _network_data(seed, size)
            graph = graph_from_data(data)
            metadata = _metadata(network_id)
            sensor_record = max(metadata["sensor_matrices"], key=lambda item: int(item["sensor_count"]))
            matrix = np.load(ROOT / sensor_record["path"], allow_pickle=False)
            nodes = [int(v) for v in metadata["candidate_nodes"]]
            sensor_text = sensor_inventory.loc[
                (sensor_inventory["network_id"] == network_id) & (sensor_inventory["sensor_count"] == int(sensor_record["sensor_count"])),
                "sensor_nodes",
            ].iloc[0]
            sensor_nodes = {int(v) for v in str(sensor_text).split(";")}
            norms = np.linalg.norm(matrix, axis=0)
            unit = np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms > 0)
            for true_index, true_node in enumerate(nodes):
                signal = matrix[:, true_index] * EPSILON
                clean_solution = nnls(matrix, signal, maxiter=10000)[0]
                clean_rank = _rank(clean_solution, nodes)
                competitor_index = max(
                    (i for i in range(len(nodes)) if i != true_index), key=lambda i: (float(unit[:, true_index] @ unit[:, i]), -nodes[i])
                )
                cosine = float(np.clip(unit[:, true_index] @ unit[:, competitor_index], -1.0, 1.0))
                adversarial = float(np.linalg.norm(signal) * math.sqrt(max(0.0, (1.0 - cosine) / 2.0)))
                for level in PERTURBATION_GRID_M:
                    repeats = 1 if level == 0 else NONZERO_REPEATS
                    for repeat in range(repeats):
                        seed_value = deterministic_noise_seed(
                            seed,
                            int(sensor_record["sensor_count"]),
                            true_node,
                            "all_node_numerical_observation_perturbation_stress",
                            f"absolute_{level:.0e}",
                            repeat,
                        )
                        observation = _noise(signal, seed_value, level)
                        solution = nnls(matrix, observation, maxiter=10000)[0]
                        rank = _rank(solution, nodes)
                        top = rank[0]
                        distance = int(nx.shortest_path_length(graph, true_node, top))
                        competitor = solution.copy()
                        competitor[true_index] = -np.inf
                        margin = float(solution[true_index] - np.max(competitor))
                        rows.append(
                            {
                                "network_id": network_id,
                                "seed": seed,
                                "network_size": size,
                                "sensor_count": int(sensor_record["sensor_count"]),
                                "true_node": true_node,
                                "is_sensor_node": true_node in sensor_nodes,
                                "perturbation_m": level,
                                "repeat_index": repeat,
                                "random_seed": seed_value,
                                "top1_hit": int(top == true_node),
                                "within_1_hop": int(distance <= 1),
                                "within_2_hop": int(distance <= 2),
                                "top5_hit": int(true_node in rank[:5]),
                                "graph_distance_hops": distance,
                                "coefficient_margin": margin,
                                "relative_coefficient_margin": margin / max(abs(float(solution[true_index])), np.finfo(float).tiny),
                                "ranking_flip": int(top != clean_rank[0]),
                                "evidence_label": "numerical_observation_perturbation_stress",
                            }
                        )
                analytic.append(
                    {
                        "network_id": network_id,
                        "seed": seed,
                        "network_size": size,
                        "sensor_count": int(sensor_record["sensor_count"]),
                        "true_node": true_node,
                        "competing_node": nodes[competitor_index],
                        "graph_distance_hops": int(nx.shortest_path_length(graph, true_node, nodes[competitor_index])),
                        "signature_difference_norm": float(np.linalg.norm(matrix[:, true_index] - matrix[:, competitor_index])),
                        "estimated_minimum_adversarial_perturbation_m": adversarial,
                        "clean_coefficient_margin": float(clean_solution[true_index] - np.max(np.delete(clean_solution, true_index))),
                        "criterion": "nonnegative_single_column_residual_ranking",
                    }
                )
    cases = pd.DataFrame(rows)
    atomic_write_csv(output / "fragility/seed_level_case_results.csv", cases)
    atomic_write_csv(output / "fragility/analytic_stability_margin.csv", pd.DataFrame(analytic))
    group = ["network_id", "seed", "network_size", "sensor_count", "perturbation_m", "is_sensor_node"]
    summary = (
        cases.groupby(group, dropna=False)
        .agg(
            case_count=("true_node", "size"),
            exact_top1_rate=("top1_hit", "mean"),
            within_1_hop_rate=("within_1_hop", "mean"),
            within_2_hop_rate=("within_2_hop", "mean"),
            top5_rate=("top5_hit", "mean"),
            mean_graph_distance_hops=("graph_distance_hops", "mean"),
            median_graph_distance_hops=("graph_distance_hops", "median"),
            mean_coefficient_margin=("coefficient_margin", "mean"),
            mean_relative_coefficient_margin=("relative_coefficient_margin", "mean"),
            ranking_flip_rate=("ranking_flip", "mean"),
        )
        .reset_index()
    )
    atomic_write_csv(output / "fragility/seed_level_summary.csv", summary)
    all_summary = (
        summary.groupby(["network_size", "perturbation_m"], dropna=False)
        .agg(
            network_count=("network_id", "nunique"),
            exact_top1_rate=("exact_top1_rate", "mean"),
            within_1_hop_rate=("within_1_hop_rate", "mean"),
            within_2_hop_rate=("within_2_hop_rate", "mean"),
            top5_rate=("top5_rate", "mean"),
            mean_graph_distance_hops=("mean_graph_distance_hops", "mean"),
            mean_coefficient_margin=("mean_coefficient_margin", "mean"),
            mean_relative_coefficient_margin=("mean_relative_coefficient_margin", "mean"),
            ranking_flip_rate=("ranking_flip_rate", "mean"),
        )
        .reset_index()
    )
    atomic_write_csv(output / "fragility/size_summary.csv", all_summary)
    findings = []
    for size, frame in all_summary.groupby("network_size"):
        ordered = frame.sort_values("perturbation_m")
        clean = float(ordered.iloc[0].exact_top1_rate)
        plateau = float(ordered.iloc[-1].exact_top1_rate)
        findings.append(
            {
                "network_size": size,
                "clean_top1": clean,
                "first_material_top1_decline_m": _first_level(ordered, ordered.exact_top1_rate <= clean - MATERIAL_TOP1_DECLINE),
                "first_median_ranking_flip_m": _first_level(ordered, ordered.ranking_flip_rate >= MEDIAN_FLIP_RATE),
                "plateau_approach_m": _first_level(ordered, np.abs(ordered.exact_top1_rate - plateau) <= PLATEAU_ABS_TOLERANCE),
                "plateau_top1": plateau,
            }
        )
    atomic_write_csv(output / "fragility/fragility_threshold_findings.csv", pd.DataFrame(findings))
    empirical = (
        cases[cases.ranking_flip == 1]
        .groupby(["network_id", "seed", "network_size", "sensor_count", "true_node"], as_index=False)
        .perturbation_m.min()
        .rename(columns={"perturbation_m": "empirical_first_ranking_flip_m"})
    )
    analytic_frame = pd.DataFrame(analytic).merge(
        empirical, on=["network_id", "seed", "network_size", "sensor_count", "true_node"], how="left", validate="one_to_one"
    )
    atomic_write_csv(output / "fragility/empirical_vs_analytic_stability_margin.csv", analytic_frame)


def _plot(output: Path, name: str, frame: pd.DataFrame, x: str, y: str, hue: str, title: str) -> dict[str, Any]:
    if frame.empty:
        return {"figure": name, "status": "skipped", "reason": "no supported source data"}
    fig, axis = plt.subplots(figsize=(7.2, 4.2))
    for label, group in frame.groupby(hue, dropna=False):
        axis.plot(group[x], group[y], marker="o", label=str(label))
    axis.set_xscale("symlog", linthresh=1e-9) if x == "perturbation_m" else None
    axis.set_xlabel(x.replace("_", " "))
    axis.set_ylabel(y.replace("_", " "))
    axis.set_title(title)
    axis.legend(title=hue.replace("_", " "), fontsize=7)
    axis.grid(True, alpha=0.25)
    fig.tight_layout()
    source = output / "figures" / f"{name}_source_data.csv"
    atomic_write_csv(source, frame)
    outputs = []
    for variant in ("paper", "report", "presentation"):
        directory = output / "figures" / variant
        directory.mkdir(exist_ok=True)
        for suffix in ("svg", "pdf", "png") if variant == "paper" else ("png",):
            path = directory / f"{name}.{suffix}"
            fig.savefig(path, dpi=320 if suffix == "png" else None)
            outputs.append(repository_relative(path))
    plt.close(fig)
    return {"figure": name, "status": "generated", "source_data": repository_relative(source), "outputs": outputs}


def figures_and_tables(output: Path) -> None:
    rep = pd.read_csv(output / "datum_shift/representative_offset_states.csv")
    sens = pd.read_csv(output / "datum_shift/representative_sensitivity_invariance.csv")
    family = pd.read_csv(output / "datum_shift/full_family_warning_audit.csv")
    frag = pd.read_csv(output / "fragility/size_summary.csv")
    sensor = pd.read_csv(output / "fragility/seed_level_summary.csv")
    analytic = pd.read_csv(output / "fragility/empirical_vs_analytic_stability_margin.csv")
    manifests = [
        _plot(
            output,
            "figure_01_warning_status_by_source_head_offset",
            rep,
            "source_head_offset_m",
            "warning_code",
            "network_size",
            "EPANET warning code by source-head offset",
        ),
        _plot(
            output,
            "figure_02_minimum_pressure_by_source_head_offset",
            rep,
            "source_head_offset_m",
            "minimum_junction_pressure_m",
            "network_size",
            "Minimum junction pressure by datum shift",
        ),
        _plot(
            output,
            "figure_03_flow_invariance_under_datum_shift",
            rep,
            "source_head_offset_m",
            "flow_normalised_l1_difference",
            "network_size",
            "Flow invariance under datum shift",
        ),
        _plot(
            output,
            "figure_04_sensitivity_invariance_under_datum_shift",
            sens,
            "source_head_offset_m",
            "sensitivity_relative_frobenius_difference",
            "network_size",
            "Sensitivity invariance under datum shift",
        ),
        _plot(
            output,
            "figure_05_required_offset_by_network_size",
            family,
            "network_size",
            "required_offset_m",
            "seed",
            "Required pressure-clearing offset",
        ),
        _plot(output, "figure_06_top1_fragility_curve", frag, "perturbation_m", "exact_top1_rate", "network_size", "Exact Top-1 fragility"),
        _plot(
            output,
            "figure_07_within_hop_fragility_curve",
            frag,
            "perturbation_m",
            "within_1_hop_rate",
            "network_size",
            "Within-one-hop fragility",
        ),
        _plot(
            output,
            "figure_08_ranking_flip_rate_by_perturbation",
            frag,
            "perturbation_m",
            "ranking_flip_rate",
            "network_size",
            "Ranking flips under numerical perturbation",
        ),
        _plot(
            output,
            "figure_09_sensor_vs_non_sensor_fragility",
            sensor,
            "perturbation_m",
            "exact_top1_rate",
            "is_sensor_node",
            "Sensor versus non-sensor fragility",
        ),
        _plot(
            output,
            "figure_10_empirical_vs_analytic_stability_margin",
            analytic,
            "estimated_minimum_adversarial_perturbation_m",
            "empirical_first_ranking_flip_m",
            "network_size",
            "Empirical versus analytic stability margin",
        ),
    ]
    atomic_write_json(output / "figures/figure_manifest.json", manifests)
    for filename, frame in {
        "datum_shift_summary.csv": rep,
        "full_family_warning_audit.csv": family,
        "fragility_by_size.csv": frag,
        "analytic_stability_margin.csv": analytic,
    }.items():
        atomic_write_csv(output / "tables" / filename, frame)


def export_representative_state_vectors(output: Path) -> None:
    """Persist heads, flows, and directions for every representative offset."""
    requests = pd.read_csv(output / "datum_shift/representative_offset_states.csv")
    records: list[dict[str, Any]] = []
    for row in requests.to_dict(orient="records"):
        _, data = _network_data(int(row["seed"]), int(row["network_size"]))
        state = _run_state(data, output / "scratch", float(row["source_head_offset_m"]))
        heads, pressures, flows, node_ids, pipe_ids = _state_arrays(data, state)
        records.append(
            {
                "network_id": row["network_id"],
                "network_size": int(row["network_size"]),
                "source_head_offset_m": float(row["source_head_offset_m"]),
                "warning_code": state["warning_code"],
                "nodal_heads_m": json.dumps(dict(zip(node_ids, heads.tolist(), strict=True))),
                "junction_pressures_m": json.dumps(pressures.tolist()),
                "pipe_flows_m3s": json.dumps(dict(zip(pipe_ids, flows.tolist(), strict=True))),
                "pipe_flow_directions": json.dumps(dict(zip(pipe_ids, np.sign(flows).astype(int).tolist(), strict=True))),
            }
        )
    atomic_write_csv(output / "datum_shift/representative_state_vectors.csv", pd.DataFrame(records))


def refresh_output_hashes(output: Path) -> None:
    hashes = {
        repository_relative(path): {"bytes": path.stat().st_size, "sha256": sha256_file(path)}
        for path in sorted(output.rglob("*"))
        if path.is_file() and path.name != "output_hashes.json" and "scratch" not in path.parts
    }
    atomic_write_json(output / "manifests/output_hashes.json", hashes)


def validate_artifacts(output: Path) -> None:
    """Parse files and confirm figure source links and frozen-output preservation."""
    json_files = sorted(output.rglob("*.json"))
    csv_files = sorted(output.rglob("*.csv"))
    npy_files = sorted(output.rglob("*.npy"))
    for path in json_files:
        json.loads(path.read_text(encoding="utf-8"))
    for path in csv_files:
        pd.read_csv(path)
    for path in npy_files:
        np.load(path, allow_pickle=False)
    figures = json.loads((output / "figures/figure_manifest.json").read_text(encoding="utf-8"))
    vectors: list[str] = []
    missing_sources: list[str] = []
    for record in figures:
        if record["status"] != "generated":
            continue
        if not (ROOT / record["source_data"]).exists():
            missing_sources.append(record["figure"])
        for relative in record["outputs"]:
            path = ROOT / relative
            if path.suffix == ".svg":
                element_tree.parse(path)
                vectors.append(repository_relative(path))
            elif path.suffix == ".pdf":
                if not path.read_bytes().startswith(b"%PDF"):
                    raise RuntimeError(f"Invalid PDF header: {path}")
                vectors.append(repository_relative(path))
            elif path.suffix == ".png" and path.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
                raise RuntimeError(f"Invalid PNG header: {path}")
    preservation = json.loads((output / "manifests/frozen_workstream_preservation.json").read_text())
    report = {
        "json_validated": len(json_files),
        "csv_validated": len(csv_files),
        "npy_validated": len(npy_files),
        "hashes_validated": bool(preservation["unchanged"]),
        "vector_figures_validated": len(vectors),
        "figure_source_links_missing": missing_sources,
        "passed": bool(preservation["unchanged"] and not missing_sources),
    }
    atomic_write_json(output / "summaries/artifact_validation.json", report)
    if not report["passed"]:
        raise RuntimeError("Generated artifact validation failed")


def finalise(output: Path, before: dict[str, Any]) -> None:
    family = pd.read_csv(output / "datum_shift/full_family_warning_audit.csv")
    rep = pd.read_csv(output / "datum_shift/representative_offset_states.csv")
    sens = pd.read_csv(output / "datum_shift/representative_sensitivity_invariance.csv")
    pass_datum = bool(
        family.flow_invariance_passed.all()
        and family.sensitivity_invariance_passed.all()
        and (family.shifted_warning_code == 0).all()
        and (family.shifted_minimum_pressure_m > 0).all()
    )
    decision = "A. Datum-shift validation passed" if pass_datum else "B. Datum-shift validation failed"
    atomic_write_json(
        output / "summaries/closure_decision.json",
        {
            "decision": decision,
            "datum_shift_passed": pass_datum,
            "warning_code_6_attributable_to_artificial_datum_under_matched_dd_contract": pass_datum,
            "v2_closure": "formally closed for matched-equation algebraic evidence; absolute-pressure realism remains unvalidated"
            if pass_datum
            else "do not close v2",
            "representative_max_head_shift_error_m": float(rep.maximum_head_shift_error_m.max()),
            "representative_max_flow_l1": float(rep.flow_normalised_l1_difference.max()),
            "representative_max_sensitivity_fro": float(sens.sensitivity_relative_frobenius_difference.max()),
        },
    )
    after = {"v1": _hash_tree(V1_ROOT), "v2": _hash_tree(V2_ROOT)}
    atomic_write_json(
        output / "manifests/frozen_workstream_preservation.json", {"before": before, "after": after, "unchanged": before == after}
    )
    refresh_output_hashes(output)


def run(output: Path) -> None:
    output = output.resolve()
    if output != OUTPUT.resolve():
        raise ValueError("This validation only writes to its declared isolated workstream")
    if (output / "summaries" / "closure_decision.json").exists():
        raise FileExistsError(f"Refusing to overwrite completed workstream {output}")
    before = {"v1": _hash_tree(V1_ROOT), "v2": _hash_tree(V2_ROOT)}
    _atomic_tree(output)
    _write_protocol(output)
    verify_existing_evidence(output)
    datum_shift(output)
    full_family_datum_audit(output)
    fragility(output)
    figures_and_tables(output)
    finalise(output, before)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--postprocess", action="store_true")
    parser.add_argument("--refresh-fragility", action="store_true")
    args = parser.parse_args(argv)
    if args.refresh_fragility:
        output = args.output.resolve()
        before = {"v1": _hash_tree(V1_ROOT), "v2": _hash_tree(V2_ROOT)}
        _write_protocol(output)
        fragility(output)
        figures_and_tables(output)
        finalise(output, before)
        export_representative_state_vectors(output)
        validate_artifacts(output)
        refresh_output_hashes(output)
    elif args.postprocess:
        output = args.output.resolve()
        export_representative_state_vectors(output)
        validate_artifacts(output)
        refresh_output_hashes(output)
    else:
        run(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
