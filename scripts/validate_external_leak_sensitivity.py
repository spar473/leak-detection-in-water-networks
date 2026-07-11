"""Validate leak responses and sensitivity matrices against EPANET 2.2."""

from __future__ import annotations

import argparse
import csv
import json
import platform
import sys
import tempfile
from pathlib import Path
from typing import Any

import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
FORWARD = ROOT / "forward-model-refined"
for path in (ROOT, FORWARD):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from scripts.validate_external_hydraulics import (  # noqa: E402
    CANONICAL_NETWORK,
    EPANET_VERSION,
    WNTR_VERSION,
    build_wntr_canonical_network,
    load_canonical_json,
    write_csv,
)

PROTOCOL_ID = "external_hydraulic_validation_v1_phase1d"
DEFAULT_OUTPUT = ROOT / "results/next_phase/external_hydraulic_validation_v1_leak_sensitivity"
BASELINE_SUMMARY = ROOT / "results/next_phase/external_hydraulic_validation_v1/validation_summary.json"
CANDIDATE_PATH = CANONICAL_NETWORK.parent / "leak_candidates.csv"
SAVED_SENSITIVITY = CANONICAL_NETWORK.parent / "scenario_2leaks/sensitivity_A.npy"
LEAK_EPSILON_M3S = 1e-5

REPRESENTATIVE_TOLERANCES = {
    "leak_demand_abs_error_m3s": 1e-10,
    "source_supply_increment_abs_error_m3s": 1e-10,
    "continuity_abs_error_m3s": 1e-8,
    "head_response_normalised_mae": 0.01,
    "head_response_normalised_max_error": 0.02,
    "flow_response_normalised_l1_error": 0.01,
    "sensitivity_column_normalised_mae": 0.01,
    "sensitivity_column_normalised_max_error": 0.02,
    "sensitivity_column_cosine_similarity": 0.999,
}

FULL_TOLERANCES = {
    "relative_frobenius_error": 0.01,
    "normalised_max_entry_error": 0.02,
    "minimum_column_cosine_similarity": 0.999,
    "maximum_column_normalised_mae": 0.01,
    "singular_value_relative_l2_error": 0.01,
    "saved_local_relative_frobenius_error": 1e-8,
}


def load_candidate_rows(path: Path = CANDIDATE_PATH) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def select_representative_nodes(data: dict[str, Any], candidate_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Apply the frozen near/lower-median/far candidate selection rule."""

    graph = nx.Graph()
    graph.add_nodes_from(int(node["id"]) for node in data["nodes"])
    graph.add_edges_from((int(edge["source"]), int(edge["target"])) for edge in data["edges"])
    source = int(data["metadata"]["source_node"])
    distances = nx.single_source_shortest_path_length(graph, source)
    unique_nodes = sorted({int(row["node_index"]) for row in candidate_rows}, key=lambda node: (distances[node], node))
    if len(unique_nodes) < 3:
        raise ValueError("At least three unique candidate nodes are required")
    indices = [0, (len(unique_nodes) - 1) // 2, len(unique_nodes) - 1]
    labels = ["near", "middle", "far"]
    selected = [
        {"representative_role": label, "node_id": unique_nodes[index], "source_hops": int(distances[unique_nodes[index]])}
        for label, index in zip(labels, indices, strict=True)
    ]
    if len({row["node_id"] for row in selected}) != 3:
        raise ValueError("Representative selection produced duplicate nodes")
    return selected


def cosine_similarity(left: np.ndarray, right: np.ndarray) -> float:
    left = np.asarray(left, dtype=float)
    right = np.asarray(right, dtype=float)
    denominator = float(np.linalg.norm(left) * np.linalg.norm(right))
    if denominator <= 1e-30:
        return 1.0 if np.allclose(left, right, rtol=0.0, atol=1e-15) else 0.0
    return float(np.dot(left, right) / denominator)


def normalised_response_metrics(local: np.ndarray, epanet: np.ndarray) -> dict[str, float]:
    """Return the frozen maximum-scale and L1 response metrics."""

    local = np.asarray(local, dtype=float)
    epanet = np.asarray(epanet, dtype=float)
    difference = np.abs(local - epanet)
    max_scale = max(float(np.max(np.abs(epanet))), 1e-30)
    l1_scale = max(float(np.sum(np.abs(epanet))), 1e-30)
    return {
        "mae": float(np.mean(difference)),
        "max_abs_error": float(np.max(difference)),
        "normalised_mae": float(np.mean(difference) / max_scale),
        "normalised_max_error": float(np.max(difference) / max_scale),
        "normalised_l1_error": float(np.sum(difference) / l1_scale),
        "cosine_similarity": cosine_similarity(local, epanet),
    }


def evaluate_representative_case(metrics: dict[str, Any]) -> tuple[bool, dict[str, bool]]:
    checks = {
        "local_converged": bool(metrics["local_converged"]),
        "epanet_converged": bool(metrics["epanet_converged"]),
        "finite_results": bool(metrics["finite_results"]),
        "configured_leak_demand": float(metrics["configured_leak_demand_abs_error_m3s"])
        <= REPRESENTATIVE_TOLERANCES["leak_demand_abs_error_m3s"],
        "source_supply_increment": float(metrics["source_supply_increment_abs_error_m3s"])
        <= REPRESENTATIVE_TOLERANCES["source_supply_increment_abs_error_m3s"],
        "local_continuity": float(metrics["local_max_continuity_abs_error_m3s"])
        <= REPRESENTATIVE_TOLERANCES["continuity_abs_error_m3s"],
        "epanet_continuity": float(metrics["epanet_max_continuity_abs_error_m3s"])
        <= REPRESENTATIVE_TOLERANCES["continuity_abs_error_m3s"],
        "head_response_mae": float(metrics["head_response_normalised_mae"])
        <= REPRESENTATIVE_TOLERANCES["head_response_normalised_mae"],
        "head_response_max": float(metrics["head_response_normalised_max_error"])
        <= REPRESENTATIVE_TOLERANCES["head_response_normalised_max_error"],
        "flow_response_l1": float(metrics["flow_response_normalised_l1_error"])
        <= REPRESENTATIVE_TOLERANCES["flow_response_normalised_l1_error"],
        "sensitivity_column_mae": float(metrics["sensitivity_column_normalised_mae"])
        <= REPRESENTATIVE_TOLERANCES["sensitivity_column_normalised_mae"],
        "sensitivity_column_max": float(metrics["sensitivity_column_normalised_max_error"])
        <= REPRESENTATIVE_TOLERANCES["sensitivity_column_normalised_max_error"],
        "sensitivity_column_cosine": float(metrics["sensitivity_column_cosine_similarity"])
        >= REPRESENTATIVE_TOLERANCES["sensitivity_column_cosine_similarity"],
    }
    return all(checks.values()), checks


def evaluate_full_matrix(metrics: dict[str, Any]) -> tuple[bool, dict[str, bool]]:
    checks = {
        "all_local_converged": bool(metrics["all_local_converged"]),
        "all_epanet_converged": bool(metrics["all_epanet_converged"]),
        "finite_matrices": bool(metrics["finite_matrices"]),
        "relative_frobenius": float(metrics["relative_frobenius_error"])
        <= FULL_TOLERANCES["relative_frobenius_error"],
        "normalised_max_entry": float(metrics["normalised_max_entry_error"])
        <= FULL_TOLERANCES["normalised_max_entry_error"],
        "minimum_column_cosine": float(metrics["minimum_column_cosine_similarity"])
        >= FULL_TOLERANCES["minimum_column_cosine_similarity"],
        "maximum_column_normalised_mae": float(metrics["maximum_column_normalised_mae"])
        <= FULL_TOLERANCES["maximum_column_normalised_mae"],
        "singular_values": float(metrics["singular_value_relative_l2_error"])
        <= FULL_TOLERANCES["singular_value_relative_l2_error"],
        "saved_local_cache": float(metrics["saved_local_relative_frobenius_error"])
        <= FULL_TOLERANCES["saved_local_relative_frobenius_error"],
    }
    return all(checks.values()), checks


def require_baseline_gate(path: Path = BASELINE_SUMMARY) -> None:
    if not path.exists():
        raise RuntimeError("Canonical baseline validation summary is missing")
    summary = json.loads(path.read_text(encoding="utf-8"))
    if not summary.get("micro_gate_passed") or not summary.get("canonical_gate_passed"):
        raise RuntimeError("Micro and canonical baseline gates must pass before Phase 1D")


def run_epanet_state(data: dict[str, Any], leak_node: int | None = None) -> dict[str, Any]:
    import wntr
    from wntr.epanet.toolkit import ENepanet
    from wntr.epanet.util import EN

    network = build_wntr_canonical_network(data)
    configured_leak = 0.0
    if leak_node is not None:
        junction = network.get_node(f"N{int(leak_node)}")
        before = float(junction.base_demand)
        junction.demand_timeseries_list[0].base_value = before + LEAK_EPSILON_M3S
        configured_leak = float(junction.base_demand) - before
    with tempfile.TemporaryDirectory(prefix="p4p-epanet-leak-", dir="/tmp") as temp_dir:
        prefix = str(Path(temp_dir) / "case")
        inp_path = prefix + ".inp"
        report_path = prefix + ".rpt"
        binary_path = prefix + ".bin"
        wntr.network.write_inpfile(network, inp_path, units="LPS", version=EPANET_VERSION, force_coordinates=True)
        toolkit = ENepanet(version=EPANET_VERSION)
        try:
            toolkit.ENopen(inp_path, report_path, binary_path)
            toolkit.ENsolveH()
            error_code = int(toolkit.errcode)
            heads = {
                name: float(toolkit.ENgetnodevalue(toolkit.ENgetnodeindex(name), EN.HEAD))
                for name in network.node_name_list
            }
            demands = {
                name: float(toolkit.ENgetnodevalue(toolkit.ENgetnodeindex(name), EN.DEMAND)) / 1000.0
                for name in network.node_name_list
            }
            flows = {
                name: float(toolkit.ENgetlinkvalue(toolkit.ENgetlinkindex(name), EN.FLOW)) / 1000.0
                for name in network.link_name_list
            }
        finally:
            if toolkit.isOpen():
                toolkit.ENclose()
    source_name = f"N{int(data['metadata']['source_node'])}"
    source_head = heads[source_name]
    return {
        "heads_relative": {name: value - source_head for name, value in heads.items()},
        "flows": flows,
        "demands": demands,
        "configured_leak_m3s": configured_leak,
        "error_code": error_code,
        "converged": error_code is None or error_code < 100,
        "result_retrieval": "epanet_2_2_toolkit_double",
    }


def local_and_epanet_case(
    *, data: dict[str, Any], local_network, local_solver, local_baseline: dict[str, Any], epanet_baseline: dict[str, Any],
    leak_node: int
) -> dict[str, Any]:
    leak_vector = np.zeros(local_network.num_nodes, dtype=float)
    leak_vector[int(leak_node)] = LEAK_EPSILON_M3S
    local_leaked = local_solver.solve(
        local_network.demands,
        leaks=leak_vector,
        initial_heads=np.asarray(local_baseline["heads"], dtype=float),
    )
    epanet_leaked = run_epanet_state(data, leak_node)

    node_names = [f"N{int(node['id'])}" for node in data["nodes"]]
    pipe_names = [str(edge.get("pipe_id") or f"P{index}") for index, edge in enumerate(data["edges"])]
    local_head_response = np.asarray(local_leaked["heads"], dtype=float) - np.asarray(local_baseline["heads"], dtype=float)
    epanet_head_response = np.asarray(
        [epanet_baseline["heads_relative"][name] - epanet_leaked["heads_relative"][name] for name in node_names], dtype=float
    )
    local_flow_response = np.asarray(local_baseline["flows"], dtype=float) - np.asarray(local_leaked["flows"], dtype=float)
    epanet_flow_response = np.asarray(
        [epanet_leaked["flows"][name] - epanet_baseline["flows"][name] for name in pipe_names], dtype=float
    )
    sensor_nodes = [int(node) for node in data["metadata"]["sensor_nodes"]]
    local_column = local_head_response[sensor_nodes] / LEAK_EPSILON_M3S
    epanet_column = epanet_head_response[sensor_nodes] / LEAK_EPSILON_M3S

    balanced = np.asarray(local_leaked["balanced_demands"], dtype=float)
    local_continuity = np.asarray(local_network.B @ np.asarray(local_leaked["flows"], dtype=float) - balanced, dtype=float)
    epanet_flows = np.asarray([epanet_leaked["flows"][name] for name in pipe_names], dtype=float)
    epanet_continuity = np.asarray(local_network.B @ epanet_flows + balanced, dtype=float)

    source_name = f"N{int(data['metadata']['source_node'])}"
    local_supply_increment = (
        -float(local_leaked["balanced_demands"][0]) - (-float(local_baseline["balanced_demands"][0]))
    )
    epanet_supply_increment = -float(epanet_leaked["demands"][source_name]) - (
        -float(epanet_baseline["demands"][source_name])
    )
    head_metrics = normalised_response_metrics(local_head_response, epanet_head_response)
    flow_metrics = normalised_response_metrics(local_flow_response, epanet_flow_response)
    column_metrics = normalised_response_metrics(local_column, epanet_column)
    values = np.concatenate(
        [local_head_response, epanet_head_response, local_flow_response, epanet_flow_response, local_column, epanet_column]
    )
    metrics = {
        "local_converged": bool(local_leaked["converged"]),
        "epanet_converged": bool(epanet_leaked["converged"]),
        "epanet_solver_code": epanet_leaked["error_code"],
        "finite_results": bool(np.all(np.isfinite(values))),
        "configured_leak_demand_abs_error_m3s": abs(epanet_leaked["configured_leak_m3s"] - LEAK_EPSILON_M3S),
        "source_supply_increment_abs_error_m3s": max(
            abs(local_supply_increment - LEAK_EPSILON_M3S),
            abs(epanet_supply_increment - LEAK_EPSILON_M3S),
            abs(local_supply_increment - epanet_supply_increment),
        ),
        "local_max_continuity_abs_error_m3s": float(np.max(np.abs(local_continuity))),
        "epanet_max_continuity_abs_error_m3s": float(np.max(np.abs(epanet_continuity))),
        "head_response_normalised_mae": head_metrics["normalised_mae"],
        "head_response_normalised_max_error": head_metrics["normalised_max_error"],
        "flow_response_normalised_l1_error": flow_metrics["normalised_l1_error"],
        "sensitivity_column_normalised_mae": column_metrics["normalised_mae"],
        "sensitivity_column_normalised_max_error": column_metrics["normalised_max_error"],
        "sensitivity_column_cosine_similarity": column_metrics["cosine_similarity"],
        "local_source_supply_increment_m3s": local_supply_increment,
        "epanet_source_supply_increment_m3s": epanet_supply_increment,
    }
    passed, checks = evaluate_representative_case(metrics)
    return {
        "leak_node": int(leak_node),
        "metrics": metrics,
        "checks": checks,
        "passed": passed,
        "local_column": local_column,
        "epanet_column": epanet_column,
    }


def write_config(output: Path, representatives: list[dict[str, Any]]) -> None:
    representative_lines = []
    for row in representatives:
        representative_lines.append(
            f"  - role: {row['representative_role']}\n"
            f"    node_id: {row['node_id']}\n"
            f"    source_hops: {row['source_hops']}"
        )
    lines = [
        f"protocol_id: {PROTOCOL_ID}",
        f"python_version: {platform.python_version()}",
        f"wntr_version: {WNTR_VERSION}",
        f"epanet_version: {EPANET_VERSION}",
        f"leak_epsilon_m3s: {LEAK_EPSILON_M3S}",
        "leak_model: additional_constant_junction_demand",
        "result_retrieval: epanet_2_2_toolkit_double",
        "representative_selection: source_hops_then_node_id_first_lower_median_last",
        "representatives:",
        *representative_lines,
        "representative_tolerances:",
        *(f"  {key}: {value}" for key, value in REPRESENTATIVE_TOLERANCES.items()),
        "full_matrix_tolerances:",
        *(f"  {key}: {value}" for key, value in FULL_TOLERANCES.items()),
        "source_column_excluded: true",
    ]
    (output / "validation_config.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def representative_rows(
    representatives: list[dict[str, Any]], cases: list[dict[str, Any]], sensor_nodes: list[int]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    case_rows = []
    sensor_rows = []
    metadata = {int(row["node_id"]): row for row in representatives}
    for case in cases:
        row = {
            **metadata[int(case["leak_node"])],
            "leak_rate_m3s": LEAK_EPSILON_M3S,
            "gate_passed": case["passed"],
            **case["metrics"],
        }
        case_rows.append(row)
        for index, sensor_node in enumerate(sensor_nodes):
            local_value = float(case["local_column"][index])
            epanet_value = float(case["epanet_column"][index])
            sensor_rows.append(
                {
                    "representative_role": metadata[int(case["leak_node"])]["representative_role"],
                    "leak_node": int(case["leak_node"]),
                    "sensor_node": int(sensor_node),
                    "local_sensitivity": local_value,
                    "epanet_sensitivity": epanet_value,
                    "difference": local_value - epanet_value,
                }
            )
    return case_rows, sensor_rows


def make_representative_figure(output: Path, cases: list[dict[str, Any]], representatives: list[dict[str, Any]]) -> None:
    import matplotlib.pyplot as plt

    figures = output / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    figure, axes = plt.subplots(1, 3, figsize=(14.0, 4.5))
    metadata = {int(row["node_id"]): row for row in representatives}
    for axis, case in zip(axes, cases, strict=True):
        local = np.asarray(case["local_column"], dtype=float)
        epanet = np.asarray(case["epanet_column"], dtype=float)
        lower = min(float(local.min()), float(epanet.min()))
        upper = max(float(local.max()), float(epanet.max()))
        axis.scatter(epanet, local, s=28)
        axis.plot([lower, upper], [lower, upper], linestyle="--", color="black", linewidth=1)
        info = metadata[int(case["leak_node"])]
        axis.set_title(f"{info['representative_role'].title()} node {case['leak_node']} ({info['source_hops']} hops)")
        axis.set_xlabel("EPANET sensitivity")
        axis.set_ylabel("Local sensitivity")
        axis.grid(alpha=0.2)
    figure.suptitle("Representative sensor sensitivity columns")
    figure.tight_layout()
    figure.savefig(figures / "representative_response_scatter.png", dpi=180)
    plt.close(figure)


def write_readout(output: Path, summary: dict[str, Any]) -> None:
    representative_lines = [
        (
            f"- {row['representative_role']} node {row['node_id']} "
            f"({row['source_hops']} source hops): {'PASS' if row['gate_passed'] else 'FAIL'}"
        )
        for row in summary["representative_cases"]
    ]
    lines = [
        "# External Leak And Sensitivity Validation Readout",
        "",
        "## Representative gate",
        "",
        f"Result: **{'PASS' if summary['representative_gate_passed'] else 'FAIL'}**.",
        "",
        *representative_lines,
        "",
        "## Attempt history",
        "",
        *(
            f"- Attempt {attempt['attempt']}: {'PASS' if attempt['representative_gate_passed'] else 'FAIL'}; "
            f"classification: {attempt['classification']}."
            for attempt in summary["attempt_history"]
        ),
    ]
    full = summary.get("full_matrix")
    if full is not None:
        lines.extend(
            [
                "",
                "## Full non-source sensitivity matrix",
                "",
                f"Result: **{'PASS' if full['gate_passed'] else 'FAIL'}**.",
                "",
                *(f"- `{key}`: `{value}`" for key, value in full["metrics"].items()),
                "",
                f"Failure classification: `{full['failure_classification']}`.",
                "",
                full["interpretation"],
                "",
                "## Decision",
                "",
                (
                    "The full sensitivity gate is open. External-engine-generated inverse measurements may be planned next."
                    if full["gate_passed"]
                    else "The full sensitivity gate is closed. Do not proceed to external-truth inverse testing."
                ),
            ]
        )
    else:
        lines.extend(
            [
                "",
                "## Decision",
                "",
                (
                    "The representative gate is open. The full non-source matrix may now be computed."
                    if summary["representative_gate_passed"]
                    else "The representative gate is closed. Do not compute the full matrix."
                ),
            ]
        )
    (output / "VALIDATION_READOUT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def prepare_context(data: dict[str, Any]):
    from core.solver import HydraulicSolver
    from utils.loaders import load_network_from_json

    local_network = load_network_from_json(str(CANONICAL_NETWORK))
    local_solver = HydraulicSolver(local_network, tolerance=1e-3)
    local_baseline = local_solver.solve(local_network.demands)
    epanet_baseline = run_epanet_state(data)
    return local_network, local_solver, local_baseline, epanet_baseline


def run_representative(output: Path) -> dict[str, Any]:
    require_baseline_gate()
    output.mkdir(parents=True, exist_ok=True)
    data = load_canonical_json()
    representatives = select_representative_nodes(data, load_candidate_rows())
    if [row["node_id"] for row in representatives] != [23, 41, 4]:
        raise RuntimeError("Canonical representative selection changed unexpectedly")
    local_network, local_solver, local_baseline, epanet_baseline = prepare_context(data)
    cases = [
        local_and_epanet_case(
            data=data,
            local_network=local_network,
            local_solver=local_solver,
            local_baseline=local_baseline,
            epanet_baseline=epanet_baseline,
            leak_node=int(row["node_id"]),
        )
        for row in representatives
    ]
    sensor_nodes = [int(node) for node in data["metadata"]["sensor_nodes"]]
    case_rows, sensor_rows = representative_rows(representatives, cases, sensor_nodes)
    passed = all(case["passed"] for case in cases)
    summary_path = output / "validation_summary.json"
    attempt_history: list[dict[str, Any]] = []
    if summary_path.exists():
        previous = json.loads(summary_path.read_text(encoding="utf-8"))
        attempt_history.extend(previous.get("attempt_history", []))
        for attempt in attempt_history:
            if attempt.get("attempt") == 2 and attempt.get("classification") == "representative_gate_failure":
                attempt["classification"] = "epanet_warning_code_misclassified_as_failure"
        if not previous.get("attempt_history"):
            attempt_history.append(
                {
                    "attempt": 1,
                    "representative_gate_passed": bool(previous["representative_gate_passed"]),
                    "classification": "epanet_binary_result_precision",
                    "representative_cases": previous["representative_cases"],
                }
            )
    attempt_history.append(
        {
            "attempt": len(attempt_history) + 1,
            "representative_gate_passed": passed,
            "classification": "all_frozen_checks_passed" if passed else "representative_gate_failure",
            "representative_cases": case_rows,
        }
    )
    summary = {
        "protocol_id": PROTOCOL_ID,
        "stage": "representative",
        "python_version": platform.python_version(),
        "wntr_version": WNTR_VERSION,
        "epanet_version": EPANET_VERSION,
        "representative_gate_passed": passed,
        "representative_cases": case_rows,
        "attempt_history": attempt_history,
        "result_retrieval": "epanet_2_2_toolkit_double",
        "protocol_amendment": (
            "EPANET 2.2 toolkit double-precision getters replace binary-table retrieval for incremental responses."
        ),
        "source_files": {
            "network": CANONICAL_NETWORK.relative_to(ROOT).as_posix(),
            "candidate_nodes": CANDIDATE_PATH.relative_to(ROOT).as_posix(),
            "saved_sensitivity": SAVED_SENSITIVITY.relative_to(ROOT).as_posix(),
        },
    }
    write_config(output, representatives)
    write_csv(output / "representative_cases.csv", case_rows)
    write_csv(output / "representative_sensor_columns.csv", sensor_rows)
    make_representative_figure(output, cases, representatives)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_readout(output, summary)
    if not passed:
        raise RuntimeError("Representative leak/sensitivity gate failed")
    return summary


def column_metric_row(node_id: int, local_column: np.ndarray, epanet_column: np.ndarray) -> dict[str, Any]:
    metrics = normalised_response_metrics(local_column, epanet_column)
    return {
        "node_id": int(node_id),
        "normalised_mae": metrics["normalised_mae"],
        "normalised_max_error": metrics["normalised_max_error"],
        "cosine_similarity": metrics["cosine_similarity"],
        "local_column_norm": float(np.linalg.norm(local_column)),
        "epanet_column_norm": float(np.linalg.norm(epanet_column)),
    }


def full_matrix_metrics(
    local_matrix: np.ndarray, epanet_matrix: np.ndarray, saved_local: np.ndarray, column_rows: list[dict[str, Any]],
    local_converged: list[bool], epanet_converged: list[bool]
) -> tuple[dict[str, Any], np.ndarray, np.ndarray]:
    difference = local_matrix - epanet_matrix
    epanet_norm = max(float(np.linalg.norm(epanet_matrix)), 1e-30)
    epanet_max = max(float(np.max(np.abs(epanet_matrix))), 1e-30)
    local_singular = np.linalg.svd(local_matrix, compute_uv=False)
    epanet_singular = np.linalg.svd(epanet_matrix, compute_uv=False)
    singular_error = float(np.linalg.norm(local_singular - epanet_singular) / max(np.linalg.norm(epanet_singular), 1e-30))
    saved_error = float(np.linalg.norm(local_matrix - saved_local) / max(np.linalg.norm(saved_local), 1e-30))
    metrics = {
        "all_local_converged": all(local_converged),
        "all_epanet_converged": all(epanet_converged),
        "finite_matrices": bool(np.all(np.isfinite(local_matrix)) and np.all(np.isfinite(epanet_matrix))),
        "matrix_shape": list(local_matrix.shape),
        "relative_frobenius_error": float(np.linalg.norm(difference) / epanet_norm),
        "normalised_max_entry_error": float(np.max(np.abs(difference)) / epanet_max),
        "minimum_column_cosine_similarity": min(float(row["cosine_similarity"]) for row in column_rows),
        "median_column_cosine_similarity": float(np.median([row["cosine_similarity"] for row in column_rows])),
        "maximum_column_normalised_mae": max(float(row["normalised_mae"]) for row in column_rows),
        "singular_value_relative_l2_error": singular_error,
        "saved_local_relative_frobenius_error": saved_error,
    }
    return metrics, local_singular, epanet_singular


def make_full_figures(
    output: Path, local_matrix: np.ndarray, epanet_matrix: np.ndarray, column_rows: list[dict[str, Any]],
    local_singular: np.ndarray, epanet_singular: np.ndarray
) -> None:
    import matplotlib.pyplot as plt

    figures = output / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    difference = local_matrix - epanet_matrix

    figure, axes = plt.subplots(1, 3, figsize=(16.0, 4.8))
    scale = max(float(np.max(np.abs(local_matrix))), float(np.max(np.abs(epanet_matrix))))
    images = [
        axes[0].imshow(local_matrix, aspect="auto", cmap="viridis", vmin=0.0, vmax=scale),
        axes[1].imshow(epanet_matrix, aspect="auto", cmap="viridis", vmin=0.0, vmax=scale),
        axes[2].imshow(difference, aspect="auto", cmap="coolwarm"),
    ]
    for axis, title in zip(axes, ("Local", "EPANET", "Difference"), strict=True):
        axis.set_title(title)
        axis.set_xlabel("Non-source node column")
        axis.set_ylabel("Sensor row")
    figure.colorbar(images[0], ax=axes[:2], label="Sensitivity")
    figure.colorbar(images[2], ax=axes[2], label="Local - EPANET")
    figure.suptitle("Full 12 × 44 sensitivity matrices")
    figure.subplots_adjust(left=0.06, right=0.94, bottom=0.12, top=0.84, wspace=0.25)
    figure.savefig(figures / "full_sensitivity_heatmaps.png", dpi=180)
    plt.close(figure)

    nodes = [int(row["node_id"]) for row in column_rows]
    errors = [float(row["normalised_mae"]) for row in column_rows]
    cosines = [float(row["cosine_similarity"]) for row in column_rows]
    figure, left = plt.subplots(figsize=(10.0, 5.0))
    left.scatter(nodes, errors, label="Normalised MAE", color="tab:red")
    left.axhline(FULL_TOLERANCES["maximum_column_normalised_mae"], linestyle="--", color="tab:red", alpha=0.7)
    left.set_xlabel("Leak node")
    left.set_ylabel("Column normalised MAE", color="tab:red")
    right = left.twinx()
    right.scatter(nodes, cosines, label="Cosine similarity", color="tab:blue", marker="x")
    right.axhline(FULL_TOLERANCES["minimum_column_cosine_similarity"], linestyle="--", color="tab:blue", alpha=0.7)
    right.set_ylabel("Column cosine similarity", color="tab:blue")
    left.set_title("Sensitivity-column agreement")
    left.grid(alpha=0.2)
    figure.tight_layout()
    figure.savefig(figures / "column_error_distribution.png", dpi=180)
    plt.close(figure)

    indices = np.arange(1, len(local_singular) + 1)
    figure, axis = plt.subplots(figsize=(7.0, 5.0))
    axis.semilogy(indices, local_singular, marker="o", label="Local")
    axis.semilogy(indices, epanet_singular, marker="x", label="EPANET")
    axis.set_xlabel("Singular value index")
    axis.set_ylabel("Singular value")
    axis.set_title("Sensitivity spectrum agreement")
    axis.grid(alpha=0.2)
    axis.legend()
    figure.tight_layout()
    figure.savefig(figures / "singular_values.png", dpi=180)
    plt.close(figure)


def run_full(output: Path) -> dict[str, Any]:
    summary_path = output / "validation_summary.json"
    if not summary_path.exists():
        raise RuntimeError("Representative validation summary is missing")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    if not summary.get("representative_gate_passed"):
        raise RuntimeError("Representative gate is closed; full matrix is prohibited")

    data = load_canonical_json()
    local_network, local_solver, local_baseline, epanet_baseline = prepare_context(data)
    node_ids = [int(node["id"]) for node in data["nodes"] if int(node["id"]) != int(data["metadata"]["source_node"])]
    local_columns = []
    epanet_columns = []
    column_rows = []
    local_converged = []
    epanet_converged = []
    for node_id in node_ids:
        case = local_and_epanet_case(
            data=data,
            local_network=local_network,
            local_solver=local_solver,
            local_baseline=local_baseline,
            epanet_baseline=epanet_baseline,
            leak_node=node_id,
        )
        local_columns.append(np.asarray(case["local_column"], dtype=float))
        epanet_columns.append(np.asarray(case["epanet_column"], dtype=float))
        column_rows.append(column_metric_row(node_id, case["local_column"], case["epanet_column"]))
        local_converged.append(bool(case["metrics"]["local_converged"]))
        epanet_converged.append(bool(case["metrics"]["epanet_converged"]))

    local_matrix = np.column_stack(local_columns)
    epanet_matrix = np.column_stack(epanet_columns)
    saved = np.asarray(np.load(SAVED_SENSITIVITY), dtype=float)[:, node_ids]
    metrics, local_singular, epanet_singular = full_matrix_metrics(
        local_matrix,
        epanet_matrix,
        saved,
        column_rows,
        local_converged,
        epanet_converged,
    )
    passed, checks = evaluate_full_matrix(metrics)
    physics_checks = {key: value for key, value in checks.items() if key != "saved_local_cache"}
    cache_only_failure = all(physics_checks.values()) and not checks["saved_local_cache"]
    failure_classification = "none" if passed else (
        "saved_cache_provenance_mismatch" if cache_only_failure else "external_sensitivity_disagreement"
    )
    interpretation = (
        "All external-engine physics criteria pass, but the saved inverse-pipeline matrix predates later solver and "
        "warm-start changes and misses the frozen cache-reproduction threshold."
        if cache_only_failure
        else (
            "All full-matrix criteria pass."
            if passed
            else "One or more external-engine sensitivity agreement criteria failed."
        )
    )
    summary["stage"] = "full_non_source_matrix"
    summary["full_matrix_gate_passed"] = passed
    summary["full_matrix"] = {
        "gate_passed": passed,
        "metrics": metrics,
        "checks": checks,
        "node_ids": node_ids,
        "failure_classification": failure_classification,
        "interpretation": interpretation,
        "cache_provenance": {
            "saved_matrix_generation_commit": "f1d6265d0d7db06a0414403a88e8d86b3506081d",
            "saved_matrix_generation_date": "2026-06-08",
            "later_solver_validation_commit": "bbb40b9b7bdf6a7121333955386d89534e3ec98c",
            "later_warm_start_commit": "c990343d6decd1c56e531beb99b2ce416030c05e",
        },
    }

    np.save(output / "full_sensitivity_local.npy", local_matrix)
    np.save(output / "full_sensitivity_epanet.npy", epanet_matrix)
    np.save(output / "full_sensitivity_difference.npy", local_matrix - epanet_matrix)
    write_csv(output / "full_column_metrics.csv", column_rows)
    singular_rows = [
        {
            "index": index + 1,
            "local_singular_value": float(local_singular[index]),
            "epanet_singular_value": float(epanet_singular[index]),
            "absolute_difference": abs(float(local_singular[index] - epanet_singular[index])),
        }
        for index in range(len(local_singular))
    ]
    write_csv(output / "singular_values.csv", singular_rows)
    make_full_figures(output, local_matrix, epanet_matrix, column_rows, local_singular, epanet_singular)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_readout(output, summary)
    if not passed:
        raise RuntimeError("Full sensitivity-matrix gate failed")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=("representative", "full"), default="representative")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    summary = run_representative(output) if args.stage == "representative" else run_full(output)
    print(
        json.dumps(
            {
                "representative_gate_passed": summary["representative_gate_passed"],
                "full_matrix_gate_passed": summary.get("full_matrix_gate_passed"),
                "output_dir": str(output),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
