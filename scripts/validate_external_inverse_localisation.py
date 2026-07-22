"""Run the preregistered Phase 1E external-truth inverse comparison."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
import shutil
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

import networkx as nx
import numpy as np
from scipy.optimize import nnls

ROOT = Path(__file__).resolve().parents[1]
PHASE1D = ROOT / "results/next_phase/external_hydraulic_validation_v1_leak_sensitivity"
NETWORK_PATH = ROOT / "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"
CANDIDATE_PATH = NETWORK_PATH.parent / "leak_candidates.csv"
LEGACY_MATRIX_PATH = NETWORK_PATH.parent / "scenario_2leaks/sensitivity_A.npy"
CANONICAL_SUMMARY = (
    ROOT / "results/current/titahi_bay_gloaming_hill_n45_sensors12/canonical_benchmark/benchmark_run_summary.json"
)
DEFAULT_OUTPUT = ROOT / "results/next_phase/external_hydraulic_validation_v1_inverse"
PROTOCOL_ID = "external_hydraulic_validation_v1_phase1e"
LEAK_RATE_M3S = 1e-5
RIDGE_ALPHA = 1e-12
EXPECTED_ROWS = 216
EXPECTED_OUTPUTS = (
    "validation_config.yaml",
    "current_solver_sensitivity_A.npy",
    "epanet_sensitivity_A.npy",
    "external_measurements.npy",
    "matrix_provenance.json",
    "per_case_localisation.csv",
    "aggregate_localisation.csv",
    "comparison_summary.json",
    "PHASE1E_READOUT.md",
    "figures/topk_accuracy.png",
    "figures/graph_error.png",
    "figures/paired_top1_changes.png",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"Cannot write empty CSV: {path}")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def load_phase1d_context() -> dict[str, Any]:
    summary_path = PHASE1D / "validation_summary.json"
    if not summary_path.exists():
        raise RuntimeError("Phase 1D validation summary is missing")
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    full = summary.get("full_matrix") or {}
    checks = full.get("checks") or {}
    physics_checks = {key: bool(value) for key, value in checks.items() if key != "saved_local_cache"}
    if full.get("failure_classification") != "saved_cache_provenance_mismatch":
        raise RuntimeError("Phase 1E requires the cache-only Phase 1D failure classification")
    if not physics_checks or not all(physics_checks.values()) or checks.get("saved_local_cache") is not False:
        raise RuntimeError("Phase 1D physics checks or cache-only boundary changed")

    local_path = PHASE1D / "full_sensitivity_local.npy"
    epanet_path = PHASE1D / "full_sensitivity_epanet.npy"
    local = np.asarray(np.load(local_path), dtype=float)
    epanet = np.asarray(np.load(epanet_path), dtype=float)
    node_ids = [int(node) for node in full.get("node_ids", [])]
    if local.shape != (12, 44) or epanet.shape != local.shape or len(node_ids) != 44:
        raise RuntimeError("Phase 1D matrices are not aligned 12 x 44 arrays")
    if not np.all(np.isfinite(local)) or not np.all(np.isfinite(epanet)):
        raise RuntimeError("Phase 1D matrices contain non-finite values")
    return {
        "summary": summary,
        "local": local,
        "epanet": epanet,
        "node_ids": node_ids,
        "local_path": local_path,
        "epanet_path": epanet_path,
    }


def load_network_context(node_ids: list[int]) -> dict[str, Any]:
    data = json.loads(NETWORK_PATH.read_text(encoding="utf-8"))
    sensor_nodes = [int(node) for node in data["metadata"]["sensor_nodes"]]
    graph = nx.Graph()
    graph.add_nodes_from(int(node["id"]) for node in data["nodes"])
    graph.add_edges_from((int(edge["source"]), int(edge["target"])) for edge in data["edges"])
    with CANDIDATE_PATH.open(newline="", encoding="utf-8") as handle:
        candidate_nodes = sorted({int(row["node_index"]) for row in csv.DictReader(handle)})
    if set(candidate_nodes) - set(node_ids):
        raise RuntimeError("A candidate node is absent from the non-source sensitivity columns")
    return {"graph": graph, "sensor_nodes": sensor_nodes, "candidate_nodes": candidate_nodes}


def solve_nonnegative(matrix: np.ndarray, observation: np.ndarray, method: str) -> np.ndarray:
    matrix = np.asarray(matrix, dtype=float)
    observation = np.asarray(observation, dtype=float)
    if method == "nnls":
        return np.asarray(nnls(matrix, observation, maxiter=10000)[0], dtype=float)
    if method == "positive_ridge":
        augmented_matrix = np.vstack([matrix, np.sqrt(RIDGE_ALPHA) * np.eye(matrix.shape[1])])
        augmented_observation = np.concatenate([observation, np.zeros(matrix.shape[1], dtype=float)])
        return np.asarray(nnls(augmented_matrix, augmented_observation, maxiter=10000)[0], dtype=float)
    raise ValueError(f"Unknown method: {method}")


def deterministic_ranking(scores: np.ndarray, node_ids: list[int]) -> list[int]:
    scores = np.asarray(scores, dtype=float)
    nodes = np.asarray(node_ids, dtype=int)
    order = np.lexsort((nodes, -scores))
    return [int(nodes[index]) for index in order]


def evaluate_case(
    *,
    graph: nx.Graph,
    scope: str,
    true_node: int,
    matrix_name: str,
    method: str,
    matrix: np.ndarray,
    observation: np.ndarray,
    column_nodes: list[int],
) -> dict[str, Any]:
    solution = solve_nonnegative(matrix, observation, method)
    ranking = deterministic_ranking(solution, column_nodes)
    residual = matrix @ solution - observation
    residual_norm = float(np.linalg.norm(residual))
    observation_norm = max(float(np.linalg.norm(observation)), 1e-30)
    true_index = column_nodes.index(int(true_node))
    predicted_node = int(ranking[0])
    return {
        "scope": scope,
        "true_node": int(true_node),
        "matrix": matrix_name,
        "method": method,
        "column_count": len(column_nodes),
        "top1_node": predicted_node,
        "top3_nodes": "|".join(str(node) for node in ranking[:3]),
        "top5_nodes": "|".join(str(node) for node in ranking[:5]),
        "top1_hit": int(true_node in ranking[:1]),
        "top3_hit": int(true_node in ranking[:3]),
        "top5_hit": int(true_node in ranking[:5]),
        "top1_graph_distance": int(nx.shortest_path_length(graph, predicted_node, int(true_node))),
        "residual_norm": residual_norm,
        "relative_residual_norm": residual_norm / observation_norm,
        "estimated_true_rate_m3s": float(solution[true_index]),
        "true_rate_relative_error": abs(float(solution[true_index]) - LEAK_RATE_M3S) / LEAK_RATE_M3S,
        "solution_l1_m3s": float(np.linalg.norm(solution, ord=1)),
        "nonzero_count": int(np.sum(solution > 1e-12)),
    }


def make_rows(
    local: np.ndarray,
    epanet: np.ndarray,
    measurements: np.ndarray,
    node_ids: list[int],
    candidate_nodes: list[int],
    graph: nx.Graph,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    matrices = {"current_local": local, "epanet": epanet}
    methods = ("nnls", "positive_ridge")
    scopes = (("all_node", node_ids, node_ids), ("candidate_constrained", candidate_nodes, candidate_nodes))
    node_to_index = {node: index for index, node in enumerate(node_ids)}
    for scope, case_nodes, column_nodes in scopes:
        column_indices = [node_to_index[node] for node in column_nodes]
        for true_node in case_nodes:
            observation = measurements[:, node_to_index[true_node]]
            for matrix_name, full_matrix in matrices.items():
                matrix = full_matrix[:, column_indices]
                for method in methods:
                    rows.append(
                        evaluate_case(
                            graph=graph,
                            scope=scope,
                            true_node=true_node,
                            matrix_name=matrix_name,
                            method=method,
                            matrix=matrix,
                            observation=observation,
                            column_nodes=column_nodes,
                        )
                    )
    return rows


def aggregate_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(str(row["scope"]), str(row["matrix"]), str(row["method"]))].append(row)
    aggregates = []
    for key in sorted(grouped):
        group = grouped[key]
        aggregates.append(
            {
                "scope": key[0],
                "matrix": key[1],
                "method": key[2],
                "case_count": len(group),
                "top1_rate": float(np.mean([row["top1_hit"] for row in group])),
                "top3_rate": float(np.mean([row["top3_hit"] for row in group])),
                "top5_rate": float(np.mean([row["top5_hit"] for row in group])),
                "mean_top1_graph_distance": float(np.mean([row["top1_graph_distance"] for row in group])),
                "median_top1_graph_distance": float(np.median([row["top1_graph_distance"] for row in group])),
                "mean_relative_residual_norm": float(np.mean([row["relative_residual_norm"] for row in group])),
                "maximum_relative_residual_norm": float(np.max([row["relative_residual_norm"] for row in group])),
                "mean_true_rate_relative_error": float(np.mean([row["true_rate_relative_error"] for row in group])),
            }
        )
    return aggregates


def paired_comparisons(rows: list[dict[str, Any]], aggregates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    aggregate_lookup = {
        (row["scope"], row["matrix"], row["method"]): row
        for row in aggregates
    }
    case_lookup = {
        (row["scope"], row["method"], int(row["true_node"]), row["matrix"]): row
        for row in rows
    }
    comparisons = []
    for scope in ("all_node", "candidate_constrained"):
        for method in ("nnls", "positive_ridge"):
            local = aggregate_lookup[(scope, "current_local", method)]
            external = aggregate_lookup[(scope, "epanet", method)]
            case_nodes = sorted(
                key[2] for key in case_lookup if key[0] == scope and key[1] == method and key[3] == "epanet"
            )
            wins = losses = ties = 0
            graph_better = graph_worse = graph_equal = 0
            for node in case_nodes:
                local_case = case_lookup[(scope, method, node, "current_local")]
                external_case = case_lookup[(scope, method, node, "epanet")]
                hit_delta = int(local_case["top1_hit"]) - int(external_case["top1_hit"])
                wins += int(hit_delta > 0)
                losses += int(hit_delta < 0)
                ties += int(hit_delta == 0)
                graph_delta = int(local_case["top1_graph_distance"]) - int(external_case["top1_graph_distance"])
                graph_better += int(graph_delta < 0)
                graph_worse += int(graph_delta > 0)
                graph_equal += int(graph_delta == 0)
            comparisons.append(
                {
                    "scope": scope,
                    "method": method,
                    "case_count": len(case_nodes),
                    "local_minus_epanet_top1_rate": float(local["top1_rate"] - external["top1_rate"]),
                    "local_minus_epanet_top3_rate": float(local["top3_rate"] - external["top3_rate"]),
                    "local_minus_epanet_top5_rate": float(local["top5_rate"] - external["top5_rate"]),
                    "local_minus_epanet_mean_graph_distance": float(
                        local["mean_top1_graph_distance"] - external["mean_top1_graph_distance"]
                    ),
                    "local_top1_wins": wins,
                    "local_top1_losses": losses,
                    "top1_ties": ties,
                    "local_graph_better": graph_better,
                    "local_graph_worse": graph_worse,
                    "graph_ties": graph_equal,
                }
            )
    return comparisons


def all_numeric_finite(rows: Iterable[dict[str, Any]]) -> bool:
    numeric_fields = (
        "top1_graph_distance",
        "residual_norm",
        "relative_residual_norm",
        "estimated_true_rate_m3s",
        "true_rate_relative_error",
        "solution_l1_m3s",
    )
    return all(np.isfinite(float(row[field])) for row in rows for field in numeric_fields)


def write_config(output: Path, node_ids: list[int], candidate_nodes: list[int], sensor_nodes: list[int]) -> None:
    lines = [
        f"protocol_id: {PROTOCOL_ID}",
        f"python_version: {platform.python_version()}",
        f"leak_rate_m3s: {LEAK_RATE_M3S}",
        "observation_source: epanet_2_2_toolkit_double_phase1d",
        "noise_added: false",
        "source_column_excluded: true",
        f"matrix_shape: [12, {len(node_ids)}]",
        f"sensor_nodes: [{', '.join(str(node) for node in sensor_nodes)}]",
        f"all_node_cases: [{', '.join(str(node) for node in node_ids)}]",
        f"candidate_cases: [{', '.join(str(node) for node in candidate_nodes)}]",
        "methods: [nnls, positive_ridge]",
        f"positive_ridge_alpha: {RIDGE_ALPHA}",
        "parameter_selection: frozen_canonical_benchmark",
        "ranking_tie_break: descending_score_then_ascending_node_id",
        f"expected_inverse_rows: {EXPECTED_ROWS}",
        "localisation_accuracy_threshold: null",
    ]
    (output / "validation_config.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def make_figures(output: Path, aggregates: list[dict[str, Any]], comparisons: list[dict[str, Any]]) -> None:
    import matplotlib.pyplot as plt

    figures = output / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    matrix_labels = ("current_local", "epanet")
    methods = ("nnls", "positive_ridge")
    colors = {"current_local": "#d97706", "epanet": "#2563eb"}

    lookup = {(row["scope"], row["matrix"], row["method"]): row for row in aggregates}
    figure, axes = plt.subplots(1, 2, figsize=(12.0, 4.8), sharey=True)
    for axis, scope in zip(axes, ("all_node", "candidate_constrained"), strict=True):
        positions = np.arange(len(methods), dtype=float)
        width = 0.36
        for offset, matrix_name in zip((-width / 2, width / 2), matrix_labels, strict=True):
            values = [lookup[(scope, matrix_name, method)]["top1_rate"] for method in methods]
            axis.bar(positions + offset, values, width, label=matrix_name.replace("_", " "), color=colors[matrix_name])
        axis.set_xticks(positions, [method.replace("_", " ").title() for method in methods])
        axis.set_ylim(0.0, 1.05)
        axis.set_title(scope.replace("_", " ").title())
        axis.set_ylabel("Top-1 rate")
        axis.grid(axis="y", alpha=0.2)
    axes[1].legend()
    figure.suptitle("External-truth Top-1 localisation")
    figure.tight_layout()
    figure.savefig(figures / "topk_accuracy.png", dpi=180)
    plt.close(figure)

    figure, axes = plt.subplots(1, 2, figsize=(12.0, 4.8), sharey=True)
    for axis, scope in zip(axes, ("all_node", "candidate_constrained"), strict=True):
        positions = np.arange(len(methods), dtype=float)
        width = 0.36
        for offset, matrix_name in zip((-width / 2, width / 2), matrix_labels, strict=True):
            values = [lookup[(scope, matrix_name, method)]["mean_top1_graph_distance"] for method in methods]
            axis.bar(positions + offset, values, width, label=matrix_name.replace("_", " "), color=colors[matrix_name])
        axis.set_xticks(positions, [method.replace("_", " ").title() for method in methods])
        axis.set_title(scope.replace("_", " ").title())
        axis.set_ylabel("Mean Top-1 graph distance (hops)")
        axis.grid(axis="y", alpha=0.2)
    axes[1].legend()
    figure.suptitle("External-truth spatial error")
    figure.tight_layout()
    figure.savefig(figures / "graph_error.png", dpi=180)
    plt.close(figure)

    labels = [f"{row['scope']}\n{row['method']}".replace("_", " ") for row in comparisons]
    losses = [int(row["local_top1_losses"]) for row in comparisons]
    ties = [int(row["top1_ties"]) for row in comparisons]
    wins = [int(row["local_top1_wins"]) for row in comparisons]
    positions = np.arange(len(labels))
    figure, axis = plt.subplots(figsize=(10.0, 5.2))
    axis.bar(positions, losses, label="Local loses", color="#dc2626")
    axis.bar(positions, ties, bottom=losses, label="Same Top-1 outcome", color="#9ca3af")
    axis.bar(positions, wins, bottom=np.asarray(losses) + np.asarray(ties), label="Local wins", color="#16a34a")
    axis.set_xticks(positions, labels)
    axis.set_ylabel("Cases")
    axis.set_title("Paired local-matrix versus EPANET-matrix Top-1 outcomes")
    axis.legend()
    axis.grid(axis="y", alpha=0.2)
    figure.tight_layout()
    figure.savefig(figures / "paired_top1_changes.png", dpi=180)
    plt.close(figure)


def write_readout(output: Path, summary: dict[str, Any]) -> None:
    aggregate_lines = []
    for row in summary["aggregate_results"]:
        aggregate_lines.append(
            f"- {row['scope']} / {row['matrix']} / {row['method']}: "
            f"Top-1 {row['top1_rate']:.1%}, Top-3 {row['top3_rate']:.1%}, "
            f"mean graph error {row['mean_top1_graph_distance']:.3f} hops."
        )
    comparison_lines = []
    for row in summary["paired_comparisons"]:
        comparison_lines.append(
            f"- {row['scope']} / {row['method']}: local-minus-EPANET Top-1 "
            f"{row['local_minus_epanet_top1_rate']:+.1%}; local losses/wins/ties "
            f"{row['local_top1_losses']}/{row['local_top1_wins']}/{row['top1_ties']}."
        )
    lines = [
        "# Phase 1E External-Truth Inverse Readout",
        "",
        f"Completion: **{'PASS' if summary['completion_gate_passed'] else 'FAIL'}**.",
        "",
        "The historical sensitivity cache was not overwritten. This comparison uses the separate Phase 1 current-solver matrix.",
        "",
        "## Aggregate results",
        "",
        *aggregate_lines,
        "",
        "## Paired matrix comparison",
        "",
        *comparison_lines,
        "",
        "## Claim boundary",
        "",
        (
            "This is noiseless, single-leak, zero-elevation model-form evidence. It is not field, SCADA, "
            "absolute-pressure, multiple-leak, or pressure-dependent leak validation."
        ),
    ]
    (output / "PHASE1E_READOUT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_validation(output: Path) -> dict[str, Any]:
    context = load_phase1d_context()
    node_ids = context["node_ids"]
    network = load_network_context(node_ids)
    local = context["local"]
    epanet = context["epanet"]
    measurements = epanet * LEAK_RATE_M3S
    output.mkdir(parents=True, exist_ok=True)
    (output / "figures").mkdir(parents=True, exist_ok=True)

    shutil.copyfile(context["local_path"], output / "current_solver_sensitivity_A.npy")
    shutil.copyfile(context["epanet_path"], output / "epanet_sensitivity_A.npy")
    np.save(output / "external_measurements.npy", measurements)
    write_config(output, node_ids, network["candidate_nodes"], network["sensor_nodes"])

    benchmark_summary = json.loads(CANONICAL_SUMMARY.read_text(encoding="utf-8"))
    if float(benchmark_summary["selected_alphas"]["Ridge"]) != RIDGE_ALPHA:
        raise RuntimeError("Canonical Ridge alpha changed from the preregistered value")
    provenance = {
        "protocol_id": PROTOCOL_ID,
        "historical_cache_policy": "preserved_unchanged_not_used_for_phase1e",
        "source_paths": {
            "local": context["local_path"].relative_to(ROOT).as_posix(),
            "epanet": context["epanet_path"].relative_to(ROOT).as_posix(),
            "legacy": LEGACY_MATRIX_PATH.relative_to(ROOT).as_posix(),
        },
        "sha256": {
            "source_local": sha256(context["local_path"]),
            "copied_local": sha256(output / "current_solver_sensitivity_A.npy"),
            "source_epanet": sha256(context["epanet_path"]),
            "copied_epanet": sha256(output / "epanet_sensitivity_A.npy"),
            "legacy": sha256(LEGACY_MATRIX_PATH),
            "network": sha256(NETWORK_PATH),
            "local_solver_source": sha256(ROOT / "forward-model-refined/core/solver.py"),
            "local_sensitivity_source": sha256(ROOT / "forward-model-refined/core/sensitivity.py"),
        },
        "node_ids": node_ids,
        "sensor_nodes": network["sensor_nodes"],
        "candidate_nodes": network["candidate_nodes"],
        "phase1d_failure_classification": context["summary"]["full_matrix"]["failure_classification"],
        "phase1d_saved_local_relative_frobenius_error": context["summary"]["full_matrix"]["metrics"][
            "saved_local_relative_frobenius_error"
        ],
        "canonical_ridge_alpha": RIDGE_ALPHA,
    }
    (output / "matrix_provenance.json").write_text(json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    rows = make_rows(local, epanet, measurements, node_ids, network["candidate_nodes"], network["graph"])
    aggregates = aggregate_rows(rows)
    comparisons = paired_comparisons(rows, aggregates)
    external_nnls = [row for row in rows if row["matrix"] == "epanet" and row["method"] == "nnls"]
    checks = {
        "finite_matrices_and_observations": bool(
            np.all(np.isfinite(local)) and np.all(np.isfinite(epanet)) and np.all(np.isfinite(measurements))
        ),
        "expected_inverse_rows": len(rows) == EXPECTED_ROWS,
        "finite_inverse_rows": all_numeric_finite(rows),
        "expected_aggregate_rows": len(aggregates) == 8,
        "epanet_nnls_alignment": max(float(row["relative_residual_norm"]) for row in external_nnls) <= 1e-8,
        "source_and_copy_hashes_match": (
            provenance["sha256"]["source_local"] == provenance["sha256"]["copied_local"]
            and provenance["sha256"]["source_epanet"] == provenance["sha256"]["copied_epanet"]
        ),
    }
    completion = all(checks.values())
    summary = {
        "protocol_id": PROTOCOL_ID,
        "completion_gate_passed": completion,
        "checks": checks,
        "case_counts": {"all_node": 44, "candidate_constrained": 10, "inverse_rows": len(rows)},
        "aggregate_results": aggregates,
        "paired_comparisons": comparisons,
        "maximum_epanet_nnls_relative_residual": max(
            float(row["relative_residual_norm"]) for row in external_nnls
        ),
        "claim_boundary": (
            "Noiseless single-leak zero-elevation model-form comparison; not field, SCADA, absolute-pressure, "
            "multiple-leak, or pressure-dependent leak validation."
        ),
    }
    write_csv(output / "per_case_localisation.csv", rows)
    write_csv(output / "aggregate_localisation.csv", aggregates)
    (output / "comparison_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    make_figures(output, aggregates, comparisons)
    write_readout(output, summary)
    actual_outputs = sorted(path.relative_to(output).as_posix() for path in output.rglob("*") if path.is_file())
    if actual_outputs != sorted(EXPECTED_OUTPUTS):
        raise RuntimeError(f"Phase 1E output inventory mismatch: {actual_outputs}")
    if not completion:
        raise RuntimeError("Phase 1E completion gate failed")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    summary = run_validation(output)
    print(
        json.dumps(
            {
                "completion_gate_passed": summary["completion_gate_passed"],
                "inverse_rows": summary["case_counts"]["inverse_rows"],
                "output_dir": str(output),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
