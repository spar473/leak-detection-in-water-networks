#!/usr/bin/env python3
"""Evaluate generated scenario CSVs and render result plots.

The script supports two modes:
- single case: pass --network and --scenario-dir
- full sweep: pass --run-sweep to process data/synthetic/sweep/n*/leaks_*

Each case writes consistent plots, metrics, and confusion matrices for both
single-leak and multi-leak scenarios.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import gettempdir
from typing import Iterable

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("MPLCONFIGDIR", str(Path(gettempdir()) / "p4p-matplotlib-cache"))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import networkx as nx  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from project_paths import add_project_paths  # noqa: E402

add_project_paths(include_root=False)

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from metrics import LeakLocalizationMetrics  # noqa: E402
from refinement import candidate_trials_to_rows, preprocess_sensor_space, refine_prediction_dict  # noqa: E402
from solvers import LassoSolver, RidgeSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

SOLVER_COLORS = {"lasso": "#2E86AB", "ridge": "#F18F01"}


def progress_log(args: argparse.Namespace, message: str) -> None:
    if getattr(args, "quiet_progress", False):
        return
    print(f"[progress] {message}", flush=True)


def metric_or_nan(metrics: dict[str, float], key: str) -> float:
    value = metrics.get(key)
    if value is None:
        return float("nan")
    try:
        return float(value)
    except (TypeError, ValueError):
        return float("nan")


def metric_context_from_network(network_path: Path, candidate_node_ids: list[int]) -> dict:
    raw = json.loads(network_path.read_text(encoding="utf-8"))
    graph = nx.Graph()
    node_records = raw.get("nodes", [])
    by_id: dict[int, dict] = {}
    for idx, rec in enumerate(node_records):
        if isinstance(rec, dict):
            node = int(rec.get("id", idx))
            by_id[node] = rec
        else:
            node = int(rec)
        graph.add_node(node)
    for edge in raw.get("edges", []):
        if isinstance(edge, dict):
            src, tgt = int(edge["source"]), int(edge["target"])
            weight = float(edge.get("length", 1.0))
        else:
            src, tgt = int(edge[0]), int(edge[1])
            weight = 1.0
        graph.add_edge(src, tgt, weight=max(weight, 1e-9))

    xy = np.full((len(candidate_node_ids), 2), np.nan, dtype=float)
    lonlat = np.full((len(candidate_node_ids), 2), np.nan, dtype=float)
    has_xy = False
    has_lonlat = False
    for idx, node in enumerate(candidate_node_ids):
        rec = by_id.get(int(node))
        if rec is None:
            continue
        x = rec.get("x", rec.get("lon"))
        y = rec.get("y", rec.get("lat"))
        lon = rec.get("lon")
        lat = rec.get("lat")
        if x is not None and y is not None:
            xy[idx] = (float(x), float(y))
            has_xy = True
        if lon is not None and lat is not None:
            lonlat[idx] = (float(lon), float(lat))
            has_lonlat = True
    return {
        "graph": graph,
        "coordinates": xy if has_xy else None,
        "geographic_coordinates": lonlat if has_lonlat else None,
        "node_ids": candidate_node_ids,
    }


def refined_prediction_name(model: str, k: int, leak_count: int) -> str:
    return f"{model}_refined_k{max(1, int(k))}_m{max(1, int(leak_count))}"


def select_representative_sample(x_true: np.ndarray, *predictions: np.ndarray) -> int:
    """Pick the sample with the strongest average set overlap across predictions."""
    if x_true.ndim != 2 or not predictions:
        return 0

    true_sets = [set(np.where(np.abs(row) > 1e-8)[0]) for row in x_true]
    best_idx = 0
    best_score = float("-inf")

    for sample_idx, true_set in enumerate(true_sets):
        if not true_set:
            continue

        overlaps = []
        for prediction in predictions:
            pred_set = set(np.where(np.abs(prediction[sample_idx]) > 1e-8)[0])
            union = true_set | pred_set
            overlaps.append(0.0 if not union else len(true_set & pred_set) / float(len(union)))

        score = float(np.mean(overlaps)) if overlaps else float("-inf")
        if score > best_score:
            best_score = score
            best_idx = sample_idx

    return best_idx


@dataclass(frozen=True)
class CaseResult:
    row: dict[str, float | int | str]
    lasso_confusion: np.ndarray
    ridge_confusion: np.ndarray


@dataclass(frozen=True)
class CaseInfo:
    network_name: str
    scenario_name: str
    num_nodes: int
    num_pipes: int
    leak_count: int
    sensor_nodes: list[int]
    train_samples: int
    test_samples: int
    lambda_min: float
    lambda_max: float
    n_lambdas: int
    cv_folds: int


def configure_plot_style() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#333333",
            "axes.labelcolor": "#222222",
            "axes.titleweight": "bold",
            "axes.grid": True,
            "grid.color": "#D6D6D6",
            "grid.alpha": 0.45,
            "legend.frameon": False,
            "savefig.bbox": "tight",
            "font.size": 10,
        }
    )


def parse_int_list(value: str | None) -> list[int] | None:
    if value is None or value.strip().lower() in {"", "all"}:
        return None
    return [int(item.strip()) for item in value.split(",") if item.strip()]


def choose_sensor_nodes(
    num_nodes: int,
    sensor_nodes_arg: str | None,
    sensor_count: int | None,
    network_path: Path | None = None,
    random_sensors: int | None = None,
    rng: np.random.Generator | None = None,
) -> list[int]:
    explicit_nodes = parse_int_list(sensor_nodes_arg)
    if explicit_nodes is not None:
        invalid = [node for node in explicit_nodes if node < 0 or node >= num_nodes]
        if invalid:
            raise ValueError(f"Sensor node(s) out of range for n={num_nodes}: {invalid}")
        return explicit_nodes

    if random_sensors is not None and random_sensors > 0:
        if rng is None:
            raise ValueError("Random sensor selection requires an RNG instance.")
        return _choose_random_dispersed_sensors(num_nodes, random_sensors, network_path, rng)

    if sensor_count is None or sensor_count <= 0 or sensor_count >= num_nodes:
        return list(range(num_nodes))

    return np.linspace(0, num_nodes - 1, sensor_count, dtype=int).tolist()


def _choose_random_dispersed_sensors(
    num_nodes: int,
    count: int,
    network_path: Path | None = None,
    rng: np.random.Generator | None = None,
) -> list[int]:
    """Select random sensors ensuring spatial dispersion."""
    if rng is None:
        raise ValueError("Random sensor selection requires an RNG instance.")
    if count >= num_nodes:
        return list(range(num_nodes))
    
    # Try to use network positions for spatial awareness
    positions = {}
    if network_path and network_path.exists():
        try:
            data = read_network_json_file(network_path)
            for index, node_data in enumerate(data.get("nodes", [])):
                if isinstance(node_data, dict) and "x" in node_data and "y" in node_data:
                    node_id = int(node_data.get("id", index))
                    positions[node_id] = (float(node_data["x"]), float(node_data["y"]))
        except Exception:
            pass
    
    if len(positions) == num_nodes:
        # Use spatial dispersion via farthest-point sampling
        selected = []
        remaining = set(range(num_nodes))
        
        # Start with a random node
        first = int(rng.choice(np.array(sorted(remaining), dtype=int)))
        selected.append(first)
        remaining.remove(first)
        
        # Greedily add nodes that are farthest from selected set
        while len(selected) < count and remaining:
            max_dist = -1
            farthest = None
            for candidate in remaining:
                min_dist_to_selected = min(
                    np.hypot(positions[candidate][0] - positions[sel][0],
                             positions[candidate][1] - positions[sel][1])
                    for sel in selected
                )
                if min_dist_to_selected > max_dist:
                    max_dist = min_dist_to_selected
                    farthest = candidate
            if farthest is not None:
                selected.append(farthest)
                remaining.remove(farthest)
        
        return sorted(selected)
    else:
        # No position data, just random selection ensuring spread
        selected = sorted(rng.choice(num_nodes, size=count, replace=False).tolist())
        return selected


def natural_int(path: Path, prefix: str) -> int:
    match = re.search(rf"{re.escape(prefix)}(\d+)", path.name)
    if not match:
        raise ValueError(f"Could not parse {prefix}<int> from {path}")
    return int(match.group(1))


def load_split(split_path: Path) -> pd.DataFrame:
    df = pd.read_csv(split_path)
    if df.empty:
        raise ValueError(f"Empty split file: {split_path}")
    return df


def load_scenario_metadata(scenario_dir: Path) -> dict:
    metadata_path = scenario_dir / "metadata.json"
    if not metadata_path.exists():
        return {}
    return json.loads(metadata_path.read_text(encoding="utf-8"))


def extract_vectors(df: pd.DataFrame, prefix: str) -> np.ndarray:
    values, _ = extract_vectors_with_ids(df, prefix)
    return values


def extract_vectors_with_ids(df: pd.DataFrame, prefix: str) -> tuple[np.ndarray, list[int]]:
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)$")
    cols = sorted(
        [col for col in df.columns if pattern.match(col)],
        key=lambda col: int(pattern.match(col).group(1)),
    )
    if not cols:
        raise ValueError(f"No columns found for prefix {prefix!r}")
    node_ids = [int(pattern.match(col).group(1)) for col in cols]
    return np.asarray(df.loc[:, cols], dtype=float), node_ids


def infer_leak_nodes_from_data(train_df: pd.DataFrame, test_df: pd.DataFrame) -> list[int]:
    pattern = re.compile(r"^leak_(\d+)$")
    leak_cols = sorted(
        [col for col in train_df.columns if pattern.match(col)],
        key=lambda col: int(pattern.match(col).group(1)),
    )
    if not leak_cols:
        return []

    combined = pd.concat([train_df[leak_cols], test_df[leak_cols]], axis=0, ignore_index=True)
    active_mask = (np.asarray(combined, dtype=float) != 0).any(axis=0)
    return [int(pattern.match(col).group(1)) for col, is_active in zip(leak_cols, active_mask) if is_active]


def select_sensor_columns(values: np.ndarray, sensor_nodes: list[int]) -> np.ndarray:
    if values.shape[1] <= max(sensor_nodes, default=-1):
        raise ValueError(
            f"Requested sensor node {max(sensor_nodes)} but data only has {values.shape[1]} head columns"
        )
    return values[:, sensor_nodes]


def select_sensor_columns_by_ids(
    values: np.ndarray,
    available_nodes: list[int],
    sensor_nodes: list[int],
) -> np.ndarray:
    """Select sensor columns when scenario CSVs contain sparse head node IDs."""
    if available_nodes == list(range(len(available_nodes))):
        return select_sensor_columns(values, sensor_nodes)

    column_by_node = {node: idx for idx, node in enumerate(available_nodes)}
    missing = [node for node in sensor_nodes if node not in column_by_node]
    if missing:
        raise ValueError(
            "Requested sensor nodes are not present in scenario head columns: "
            + ",".join(str(node) for node in missing)
        )
    return values[:, [column_by_node[node] for node in sensor_nodes]]


def resolve_sensor_nodes_for_case(
    network_nodes: int,
    available_head_nodes: list[int],
    scenario_metadata: dict,
    args: argparse.Namespace,
    network_path: Path,
    rng: np.random.Generator,
) -> list[int]:
    """Resolve sensor nodes from CLI, scenario metadata, sparse columns, or legacy defaults."""
    if args.sensor_nodes is not None or args.random_sensors is not None or args.sensor_count is not None:
        if available_head_nodes != list(range(len(available_head_nodes))) and args.sensor_nodes is None and args.random_sensors is None:
            if args.sensor_count is None or args.sensor_count <= 0 or args.sensor_count >= len(available_head_nodes):
                return available_head_nodes
            return [
                available_head_nodes[idx]
                for idx in np.linspace(0, len(available_head_nodes) - 1, args.sensor_count, dtype=int)
            ]
        return choose_sensor_nodes(
            network_nodes,
            args.sensor_nodes,
            args.sensor_count,
            network_path,
            args.random_sensors,
            rng,
        )

    metadata_nodes = scenario_metadata.get("sensor_nodes")
    if metadata_nodes:
        return [int(node) for node in metadata_nodes]

    if available_head_nodes != list(range(len(available_head_nodes))):
        return available_head_nodes

    return list(range(network_nodes))


def load_or_compute_case_sensitivity(
    scenario_dir: Path,
    network,
    sensor_nodes: list[int],
    solver: HydraulicSolver,
    epsilon: float,
    recompute: bool,
    scenario_metadata: dict,
) -> np.ndarray:
    """Use generation-time A when available, otherwise recompute it."""
    saved_a = scenario_dir / "sensitivity_A.npy"
    if saved_a.exists() and not recompute:
        A = np.load(saved_a)
        metadata_nodes = [int(node) for node in scenario_metadata.get("sensor_nodes", [])]
        if A.shape == (len(sensor_nodes), network.num_nodes) and (not metadata_nodes or metadata_nodes == sensor_nodes):
            return A
        if metadata_nodes and A.shape == (len(metadata_nodes), network.num_nodes):
            row_by_node = {node: idx for idx, node in enumerate(metadata_nodes)}
            if all(node in row_by_node for node in sensor_nodes):
                return A[[row_by_node[node] for node in sensor_nodes], :]
        print(f"Ignoring saved sensitivity_A.npy with unexpected shape {A.shape}")

    analyzer = SensitivityAnalyzer(solver, epsilon=epsilon)
    return analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]


def compact_int_list(values: list[int], max_items: int = 12) -> str:
    if len(values) <= max_items:
        return ",".join(str(value) for value in values)
    head_count = max_items // 2
    tail_count = max_items - head_count
    head = ",".join(str(value) for value in values[:head_count])
    tail = ",".join(str(value) for value in values[-tail_count:])
    return f"{head},...,{tail}"


def format_case_context(case_info: CaseInfo) -> str:
    sensors = compact_int_list(case_info.sensor_nodes)
    return (
        f"{case_info.network_name}/{case_info.scenario_name} | "
        f"nodes={case_info.num_nodes}, pipes={case_info.num_pipes}, leaks={case_info.leak_count}, "
        f"sensors={len(case_info.sensor_nodes)} [{sensors}] | "
        f"train={case_info.train_samples}, test={case_info.test_samples}, "
        f"lambda={case_info.lambda_min:.1e}-{case_info.lambda_max:.1e} ({case_info.n_lambdas}), "
        f"cv={case_info.cv_folds}"
    )


def add_plot_context(fig, context: str) -> None:
    fig.text(0.01, 0.01, context, ha="left", va="bottom", fontsize=7.5, color="#444444")


def symlog_linthresh(values: np.ndarray | pd.Series | list[float], fallback: float = 1e-12) -> float:
    """Choose a small linear band so zero-valued diagnostics stay visible."""
    arr = np.asarray(values, dtype=float)
    positive = np.abs(arr[np.isfinite(arr) & (arr != 0)])
    if positive.size == 0:
        return fallback
    return max(float(np.min(positive)) * 0.5, fallback)


def read_network_json_file(network_path: Path) -> dict:
    with open(network_path, "r") as file:
        return json.load(file)


def extract_node_positions(network_path: Path, network) -> dict[int, tuple[float, float]]:
    data = read_network_json_file(network_path)
    positions: dict[int, tuple[float, float]] = {}
    for index, node_data in enumerate(data.get("nodes", [])):
        if isinstance(node_data, dict) and "x" in node_data and "y" in node_data:
            node_id = int(node_data.get("id", index))
            positions[node_id] = (float(node_data["x"]), float(node_data["y"]))

    if len(positions) == network.num_nodes:
        return positions

    angles = np.linspace(0, 2 * np.pi, network.num_nodes, endpoint=False)
    return {
        int(node): (float(np.cos(angle)), float(np.sin(angle)))
        for node, angle in zip(network.nodes.tolist(), angles)
    }


def build_nodes_dataframe(network_path: Path, network, sensor_nodes: list[int]) -> pd.DataFrame:
    positions = extract_node_positions(network_path, network)
    sensor_set = set(sensor_nodes)
    rows = []
    for index, node in enumerate([int(node) for node in network.nodes.tolist()]):
        x, y = positions[node]
        rows.append(
            {
                "node_id": node,
                "demand": float(network.demands[index]),
                "x": x,
                "y": y,
                "is_sensor": bool(node in sensor_set),
            }
        )
    return pd.DataFrame(rows)


def build_pipes_dataframe(network) -> pd.DataFrame:
    rows = []
    lengths = network.params.get("length", np.zeros(network.num_edges))
    diameters = network.params.get("diameter", np.zeros(network.num_edges))
    roughnesses = network.params.get("roughness", np.zeros(network.num_edges))
    for pipe_id, (src, tgt) in enumerate(network.edges):
        rows.append(
            {
                "pipe_id": int(pipe_id),
                "source": int(src),
                "target": int(tgt),
                "length": float(lengths[pipe_id]),
                "diameter": float(diameters[pipe_id]),
                "roughness": float(roughnesses[pipe_id]),
            }
        )
    return pd.DataFrame(rows)


def write_case_information(
    out_dir: Path,
    network_path: Path,
    scenario_dir: Path,
    network,
    sensor_nodes: list[int],
    case_info: CaseInfo,
    baseline: dict,
    row: dict[str, float | int | str],
) -> None:
    nodes_df = build_nodes_dataframe(network_path, network, sensor_nodes)
    pipes_df = build_pipes_dataframe(network)
    sensors_df = nodes_df[nodes_df["is_sensor"]].copy()

    nodes_df.to_csv(out_dir / "nodes.csv", index=False)
    pipes_df.to_csv(out_dir / "pipes.csv", index=False)
    sensors_df.to_csv(out_dir / "sensor_nodes.csv", index=False)

    report = {
        "network_path": str(network_path),
        "scenario_dir": str(scenario_dir),
        "network": {
            "name": case_info.network_name,
            "num_nodes": int(case_info.num_nodes),
            "num_pipes": int(case_info.num_pipes),
            "node_ids": [int(node) for node in network.nodes.tolist()],
            "sensor_nodes": [int(node) for node in sensor_nodes],
        },
        "data": {
            "scenario": case_info.scenario_name,
            "leak_count": int(case_info.leak_count),
            "train_samples": int(case_info.train_samples),
            "test_samples": int(case_info.test_samples),
        },
        "solver": {
            "lambda_min": float(case_info.lambda_min),
            "lambda_max": float(case_info.lambda_max),
            "n_lambdas": int(case_info.n_lambdas),
            "cv_folds": int(case_info.cv_folds),
            "lasso_lambda": float(row["lasso_lambda"]),
            "ridge_lambda": float(row["ridge_lambda"]),
            "A_condition_number": float(row["A_condition_number"]),
        },
        "baseline": {
            "converged": bool(baseline.get("converged", False)),
            "iterations": int(baseline.get("iterations", 0)),
        },
    }
    (out_dir / "result_info.json").write_text(json.dumps(report, indent=2) + "\n")

    lines = [
        "Result information",
        "==================",
        f"Network: {case_info.network_name}",
        f"Scenario: {case_info.scenario_name}",
        f"Network path: {network_path}",
        f"Scenario path: {scenario_dir}",
        f"Nodes: {case_info.num_nodes}",
        f"Pipes: {case_info.num_pipes}",
        f"Leak count: {case_info.leak_count}",
        f"Sensor nodes ({len(sensor_nodes)}): {','.join(str(node) for node in sensor_nodes)}",
        f"Train/test samples: {case_info.train_samples}/{case_info.test_samples}",
        f"Lambda grid: {case_info.lambda_min:.6g} to {case_info.lambda_max:.6g}, n={case_info.n_lambdas}",
        f"CV folds: {case_info.cv_folds}",
        f"LASSO lambda: {float(row['lasso_lambda']):.6g}",
        f"Ridge lambda: {float(row['ridge_lambda']):.6g}",
        f"A condition number: {float(row['A_condition_number']):.6g}",
        "",
        "Files",
        "-----",
        "nodes.csv: node_id, demand, x, y, is_sensor",
        "pipes.csv: pipe_id, source, target, length, diameter, roughness",
        "sensor_nodes.csv: selected sensor node rows",
        "result_info.json: machine-readable case metadata",
    ]
    (out_dir / "result_info.txt").write_text("\n".join(lines) + "\n")

    print("\n".join(lines[:17]))


def infer_leak_count(x_true: np.ndarray, threshold: float = 1e-8) -> int:
    counts = (np.abs(x_true) > threshold).sum(axis=1)
    if len(counts) == 0:
        return 1
    unique_counts = np.unique(counts)
    if len(unique_counts) == 1:
        return int(max(1, unique_counts[0]))
    return int(max(1, round(float(np.mean(counts)))))


def add_multi_leak_metrics(metrics: dict[str, float], x_true: np.ndarray, x_pred: np.ndarray, k: int) -> None:
    k_label = str(k)
    metrics[f"recall@{k_label}"] = LeakLocalizationMetrics.recall_at_k(x_true, x_pred, k=k)
    metrics[f"precision@{k_label}"] = LeakLocalizationMetrics.precision_at_k(x_true, x_pred, k=k)
    metrics[f"f1@{k_label}"] = LeakLocalizationMetrics.f1_at_k(x_true, x_pred, k=k)
    metrics[f"jaccard@{k_label}"] = LeakLocalizationMetrics.jaccard_at_k(x_true, x_pred, k=k)
    metrics["exact_set_accuracy"] = LeakLocalizationMetrics.exact_set_accuracy(x_true, x_pred)


def build_localization_confusion(
    x_true: np.ndarray,
    x_pred_scores: np.ndarray,
    num_nodes: int,
    threshold: float = 1e-8,
) -> np.ndarray:
    """Build a node-localization confusion matrix for single or multi-leak cases.

    For each sample, predictions are the top-k nodes where k equals the number
    of true leaks. Correct hits are placed on the diagonal. Missed true leaks
    are paired with the remaining predicted nodes in score order.
    """
    cm = np.zeros((num_nodes, num_nodes), dtype=float)

    for true_row, pred_row in zip(x_true, x_pred_scores):
        true_nodes = np.where(np.abs(true_row) > threshold)[0].tolist()
        if not true_nodes:
            continue

        pred_ranked = np.argsort(-np.abs(pred_row)).tolist()
        pred_nodes = pred_ranked[: len(true_nodes)]
        pred_node_set = set(pred_nodes)

        hits = sorted(set(true_nodes) & pred_node_set)
        for node in hits:
            cm[node, node] += 1.0

        missed_true = [node for node in sorted(true_nodes) if node not in hits]
        false_pred = [node for node in pred_nodes if node not in hits]
        for true_node, pred_node in zip(missed_true, false_pred):
            cm[true_node, pred_node] += 1.0

    return cm


def save_confusion_csv(cm: np.ndarray, out_file: Path) -> None:
    labels = [f"node_{idx}" for idx in range(cm.shape[0])]
    pd.DataFrame(cm, index=labels, columns=labels).to_csv(out_file)


def plot_confusion_matrix(
    cm: np.ndarray,
    out_file: Path,
    title: str,
    sensor_nodes: list[int],
    context: str,
    normalize: bool = True,
) -> None:
    display_nodes = np.arange(cm.shape[0])
    active_mask = (cm.sum(axis=0) + cm.sum(axis=1)) > 0
    active_nodes = np.where(active_mask)[0]
    cropped = 0 < len(active_nodes) < cm.shape[0]
    if cropped:
        display_nodes = active_nodes
        cm = cm[np.ix_(display_nodes, display_nodes)]

    plot_cm = cm.copy()
    if normalize:
        row_sums = plot_cm.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1.0
        plot_cm = plot_cm / row_sums

    n_classes = plot_cm.shape[0]
    fig_size = max(6.0, min(11.0, n_classes * 0.34))
    fig, ax = plt.subplots(figsize=(fig_size, fig_size * 0.86))
    image = ax.imshow(plot_cm, interpolation="nearest", cmap="Blues", vmin=0.0, vmax=1.0 if normalize else None)
    cbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Row-normalized count" if normalize else "Count")

    tick_step = max(1, n_classes // 12)
    ticks = np.arange(0, n_classes, tick_step)
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    ax.set_xticklabels([str(int(display_nodes[idx])) for idx in ticks])
    ax.set_yticklabels([str(int(display_nodes[idx])) for idx in ticks])
    sensor_set = set(sensor_nodes)
    for label in ax.get_xticklabels():
        if int(label.get_text()) in sensor_set:
            label.set_color("#D62728")
            label.set_fontweight("bold")
    for label in ax.get_yticklabels():
        if int(label.get_text()) in sensor_set:
            label.set_color("#D62728")
            label.set_fontweight("bold")
    ax.set_xlabel("Predicted leak node")
    ax.set_ylabel("True leak node")
    ax.set_title(title)
    ax.grid(False)

    if n_classes <= 30:
        threshold = float(plot_cm.max()) / 2.0 if plot_cm.size else 0.0
        for i in range(n_classes):
            for j in range(n_classes):
                value = plot_cm[i, j]
                if value <= 0:
                    continue
                label = f"{value:.2f}" if normalize else f"{int(value)}"
                ax.text(
                    j,
                    i,
                    label,
                    ha="center",
                    va="center",
                    color="white" if value > threshold else "#1A1A1A",
                    fontsize=7,
                )
    ax.text(
        0.0,
        -0.12,
        "Shown nodes have non-zero confusion counts. Red tick labels are fixed sensor nodes."
        if cropped
        else "Red tick labels are fixed sensor nodes.",
        transform=ax.transAxes,
        ha="left",
        va="top",
        fontsize=8,
        color="#555555",
    )
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_sensitivity_heatmap(A: np.ndarray, sensor_nodes: list[int], out_file: Path, title: str, context: str) -> None:
    fig, ax = plt.subplots(figsize=(10, 5.8))
    image = ax.imshow(A, aspect="auto", cmap="coolwarm")
    cbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("d(head) / d(leak)")
    ax.set_title(title)
    ax.set_xlabel("Leak node index")
    ax.set_ylabel("Sensor node")
    if len(sensor_nodes) <= 30:
        ax.set_yticks(np.arange(len(sensor_nodes)))
        ax.set_yticklabels([str(node) for node in sensor_nodes])
    ax.grid(False)
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_network_topology(
    network_path: Path,
    network,
    sensor_nodes: list[int],
    leak_nodes: list[int],
    out_file: Path,
    title: str,
    context: str,
) -> None:
    positions = extract_node_positions(network_path, network)

    fig, ax = plt.subplots(figsize=(9.5, 7.2))
    lengths = network.params.get("length", np.ones(network.num_edges))
    diameters = network.params.get("diameter", np.ones(network.num_edges))
    diameter_span = float(np.ptp(diameters))
    if diameter_span <= 1e-12:
        edge_widths = np.full(network.num_edges, 1.8)
    else:
        edge_widths = 1.0 + 3.0 * (diameters - float(np.min(diameters))) / diameter_span

    edge_lines = []
    edge_colors = []
    for edge_idx, (src, tgt) in enumerate(network.edges):
        src_id = int(src)
        tgt_id = int(tgt)
        edge_lines.append([positions[src_id], positions[tgt_id]])
        edge_colors.append(float(lengths[edge_idx]))

    length_norm = plt.Normalize(vmin=min(edge_colors), vmax=max(edge_colors)) if edge_colors else None
    for line, color_value, width in zip(edge_lines, edge_colors, edge_widths):
        (x0, y0), (x1, y1) = line
        edge_color = plt.cm.Greys(length_norm(color_value)) if length_norm is not None else "#7A8793"
        ax.plot([x0, x1], [y0, y1], color=edge_color, linewidth=width, alpha=0.72, zorder=1)

    node_ids = [int(node) for node in network.nodes.tolist()]
    xs = [positions[node][0] for node in node_ids]
    ys = [positions[node][1] for node in node_ids]
    demands = np.asarray(network.demands, dtype=float)
    demand_by_node = {node: float(demands[index]) for index, node in enumerate(node_ids)}
    node_colors = ["#111827" if demand_by_node[node] < 0 else "#9ECAE1" for node in node_ids]
    ax.scatter(xs, ys, s=190, c=node_colors, edgecolors="#1F2937", linewidths=1.3, zorder=3, label="Demand node")

    sensor_set = set(sensor_nodes)
    sensor_xs = [positions[node][0] for node in sensor_nodes]
    sensor_ys = [positions[node][1] for node in sensor_nodes]
    ax.scatter(
        sensor_xs,
        sensor_ys,
        s=310,
        facecolors="none",
        edgecolors="#D62728",
        linewidths=2.2,
        zorder=4,
        label="Fixed sensor",
    )

    if leak_nodes:
        leak_xs = [positions[node][0] for node in leak_nodes]
        leak_ys = [positions[node][1] for node in leak_nodes]
        ax.scatter(
            leak_xs,
            leak_ys,
            s=250,
            marker="*",
            c="#F59E0B",
            edgecolors="#7C2D12",
            linewidths=1.3,
            zorder=5,
            label="Leak node",
        )

    for node in node_ids:
        ax.text(
            positions[node][0],
            positions[node][1],
            str(node),
            ha="center",
            va="center",
            fontsize=8,
            fontweight="bold" if node in sensor_set else "normal",
            color="white" if demand_by_node[node] < 0 else "#111827",
            zorder=5,
        )

    if length_norm is not None:
        sm = plt.cm.ScalarMappable(norm=length_norm, cmap="Greys")
        sm.set_array([])
        cbar = fig.colorbar(sm, ax=ax, fraction=0.046, pad=0.03)
        cbar.set_label("Pipe length")

    ax.set_title(title)
    ax.set_xlabel("x coordinate")
    ax.set_ylabel("y coordinate")
    ax.set_aspect("equal", adjustable="datalim")
    ax.legend(loc="upper right")
    ax.grid(False)
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_metrics_comparison(
    metrics_lasso: dict[str, float],
    metrics_ridge: dict[str, float],
    out_file: Path,
    context: str,
) -> None:
    primary_keys = ["mean_graph_distance", "mean_geographic_error_m", "within_2_hop_accuracy", "top_5_accuracy"]
    support_keys = ["residual_norm", "l2_error", "nrmse", "top_1_accuracy"]

    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.5))
    for ax, keys, labels, title in [
        (axes[0], primary_keys, ["Graph dist.", "Geo error", "Within 2 hops", "Top-5"], "Engineering localization"),
        (axes[1], support_keys, ["Residual", "L2", "NRMSE", "Top-1"], "Supporting diagnostics"),
    ]:
        x = np.arange(len(keys))
        width = 0.36
        ax.bar(
            x - width / 2,
            [metric_or_nan(metrics_lasso, k) for k in keys],
            width,
            label="LASSO",
            color=SOLVER_COLORS["lasso"],
        )
        ax.bar(
            x + width / 2,
            [metric_or_nan(metrics_ridge, k) for k in keys],
            width,
            label="Ridge",
            color=SOLVER_COLORS["ridge"],
        )
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_title(title)
        ax.set_ylabel("Metric value")
        ax.legend()
        ax.grid(axis="y")
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_multi_metrics_comparison(
    metrics_lasso: dict[str, float],
    metrics_ridge: dict[str, float],
    out_file: Path,
    k: int,
    context: str,
) -> None:
    k_label = str(k)
    keys = [f"recall@{k_label}", f"precision@{k_label}", f"f1@{k_label}", f"jaccard@{k_label}", "exact_set_accuracy"]
    labels = ["Recall", "Precision", "F1", "Jaccard", "Exact set"]

    x = np.arange(len(keys))
    width = 0.36
    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    ax.bar(
        x - width / 2,
        [metric_or_nan(metrics_lasso, k) for k in keys],
        width,
        label="LASSO",
        color=SOLVER_COLORS["lasso"],
    )
    ax.bar(
        x + width / 2,
        [metric_or_nan(metrics_ridge, k) for k in keys],
        width,
        label="Ridge",
        color=SOLVER_COLORS["ridge"],
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Score")
    ax.set_title(f"Multi-leak localization metrics at k={k_label}")
    ax.legend()
    ax.grid(axis="y")
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_recall_curve(
    x_true: np.ndarray,
    predictions: dict[str, np.ndarray],
    out_file: Path,
    context: str,
    max_k: int = 8,
) -> None:
    ks = list(range(1, min(max_k, x_true.shape[1]) + 1))
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    for solver_name, x_pred in predictions.items():
        recalls = [LeakLocalizationMetrics.recall_at_k(x_true, x_pred, k=k) for k in ks]
        ax.plot(ks, recalls, marker="o", linewidth=2, label=solver_name.upper(), color=SOLVER_COLORS[solver_name])
    ax.set_ylim(0, 1)
    ax.set_xlabel("k")
    ax.set_ylabel("Mean recall@k")
    ax.set_title("Recall curve")
    ax.legend()
    ax.grid(True)
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))



def plot_topology_diagnostics(
    A: np.ndarray,
    sensor_nodes: list[int],
    out_dir: Path,
    context: str,
) -> None:
    """Save topology-aware diagnostics for the current sensitivity matrix."""
    singular_values = np.linalg.svd(A, compute_uv=False)
    eps = np.finfo(float).eps
    rank_tol = max(A.shape) * (singular_values[0] * eps if singular_values.size else eps)
    rank = int(np.sum(singular_values > rank_tol)) if singular_values.size else 0

    norm_cols = np.linalg.norm(A, axis=0, keepdims=True)
    norm_cols = np.where(norm_cols > 1e-12, norm_cols, 1.0)
    corr = (A / norm_cols).T @ (A / norm_cols)

    diagnostics = {
        "num_sensors": int(A.shape[0]),
        "num_nodes": int(A.shape[1]),
        "sensor_nodes": [int(node) for node in sensor_nodes],
        "rank": rank,
        "rank_tolerance": float(rank_tol),
        "condition_number": float(np.linalg.cond(A)),
        "max_singular_value": float(singular_values[0]) if singular_values.size else 0.0,
        "min_singular_value": float(singular_values[-1]) if singular_values.size else 0.0,
    }
    (out_dir / "topology_diagnostics.json").write_text(json.dumps(diagnostics, indent=2) + "\n", encoding="utf-8")
    pd.DataFrame({"index": np.arange(1, len(singular_values) + 1), "singular_value": singular_values}).to_csv(
        out_dir / "topology_singular_values.csv", index=False
    )

    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    if singular_values.size:
        ax.plot(np.arange(1, len(singular_values) + 1), singular_values, "-o", linewidth=2, markersize=4)
    ax.set_yscale("symlog", linthresh=symlog_linthresh(singular_values))
    ax.set_xlabel("Singular index")
    ax.set_ylabel("Singular value")
    ax.set_title("Singular value decay")
    ax.grid(True, which="both", alpha=0.3)
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_dir / "topology_singular_values.png", dpi=220)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.0, 5.8))
    image = ax.imshow(corr, cmap="coolwarm", vmin=-1.0, vmax=1.0)
    cbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Column correlation")
    ax.set_xlabel("Leak node index")
    ax.set_ylabel("Leak node index")
    ax.set_title("Sensitivity column correlation")
    ax.grid(False)
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_dir / "topology_column_correlation.png", dpi=220)
    plt.close(fig)

def plot_regularization_fit(
    A: np.ndarray,
    y_train: np.ndarray,
    y_test: np.ndarray,
    y_test_clean: np.ndarray,
    x_test: np.ndarray,
    sensor_nodes: list[int],
    out_dir: Path,
    args: argparse.Namespace,
    context: str,
    metric_context: dict | None = None,
) -> pd.DataFrame:
    """Plot data-fit and localization metrics over fixed regularization values."""
    lambdas = np.logspace(np.log10(args.lambda_min), np.log10(args.lambda_max), args.n_lambdas)

    lasso = LassoSolver(
        lambda_range=(args.lambda_min, args.lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=False,
        verbose=0,
    )
    # Fit once so LASSO uses the same column scaling as the main run.
    lasso.fit(A, y_train)

    ridge = RidgeSolver(
        lambda_range=(args.lambda_min, args.lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=False,
        verbose=0,
        use_closed_form=True,
    )

    leak_count = infer_leak_count(x_test)
    rows: list[dict[str, float | str]] = []
    predictions_by_solver: dict[str, dict[float, np.ndarray]] = {"lasso": {}, "ridge": {}}

    for lambda_ in lambdas:
        for solver_name, solver in [("lasso", lasso), ("ridge", ridge)]:
            x_pred = solver.solve_with_lambda(A, y_test, float(lambda_))
            y_fit = x_pred @ A.T
            metrics = LeakLocalizationMetrics.all_metrics(x_test, x_pred, A, y_true=y_test_clean, **(metric_context or {}))
            residual_norm = float(np.mean(np.linalg.norm(y_test - y_fit, axis=1)))
            if solver_name == "lasso":
                solution_norm = float(np.mean(np.sum(np.abs(x_pred), axis=1)))
            else:
                solution_norm = float(np.mean(np.linalg.norm(x_pred, axis=1)))
            sparsity_pred = float(np.mean(np.sum(np.abs(x_pred) > 1e-8, axis=1) / x_pred.shape[1]))
            recall_k = LeakLocalizationMetrics.recall_at_k(x_test, x_pred, k=leak_count)
            precision_k = LeakLocalizationMetrics.precision_at_k(x_test, x_pred, k=leak_count)
            rows.append(
                {
                    "solver": solver_name,
                    "lambda": float(lambda_),
                    "fit_rmse_noisy": rmse(y_test, y_fit),
                    "fit_rmse_clean": rmse(y_test_clean, y_fit),
                    "residual_norm": residual_norm,
                    "solution_norm": solution_norm,
                    "sparsity_pred": sparsity_pred,
                    "top_1_accuracy": metric_or_nan(metrics, "top_1_accuracy"),
                    "top_3_accuracy": metric_or_nan(metrics, "top_3_accuracy"),
                    "top_5_accuracy": metric_or_nan(metrics, "top_5_accuracy"),
                    "mean_graph_distance": metric_or_nan(metrics, "mean_graph_distance"),
                    "mean_geographic_error_m": metric_or_nan(metrics, "mean_geographic_error_m"),
                    "within_2_hop_accuracy": metric_or_nan(metrics, "within_2_hop_accuracy"),
                    "average_inspection_nodes_until_hit": metric_or_nan(metrics, "average_inspection_nodes_until_hit"),
                    "inspection_success_at_3_nodes": metric_or_nan(metrics, "inspection_success_at_3_nodes"),
                    "inspection_success_at_5_nodes": metric_or_nan(metrics, "inspection_success_at_5_nodes"),
                    f"recall@{leak_count}": float(recall_k),
                    f"precision@{leak_count}": float(precision_k),
                    "nrmse": metric_or_nan(metrics, "nrmse"),
                }
            )
            predictions_by_solver[solver_name][float(lambda_)] = y_fit

    sweep = pd.DataFrame(rows)
    sweep.to_csv(out_dir / "regularization_fit.csv", index=False)
    for solver_name, group in sweep.groupby("solver"):
        group.to_csv(out_dir / f"lambda_sweep_{solver_name}.csv", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.7))
    for solver_name, group in sweep.groupby("solver"):
        color = SOLVER_COLORS[solver_name]
        label = solver_name.upper()
        axes[0].plot(group["lambda"], group["fit_rmse_noisy"], marker="o", linewidth=2, label=label, color=color)
        axes[1].plot(group["lambda"], group["mean_graph_distance"], marker="o", linewidth=2, label=label, color=color)

    axes[0].set_xscale("log")
    axes[0].set_xlabel("Regularization lambda")
    axes[0].set_ylabel("RMSE against noisy sensor heads")
    axes[0].set_title("Data fit across regularization")
    axes[0].legend()

    axes[1].set_xscale("log")
    axes[1].set_ylim(0, 1)
    axes[1].set_xlabel("Regularization lambda")
    axes[1].set_ylabel("Mean graph distance")
    axes[1].set_title("Engineering localization across regularization")
    axes[1].legend()

    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_dir / "regularization_fit.png", dpi=220)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(12.2, 8.4))
    for solver_name, group in sweep.groupby("solver"):
        color = SOLVER_COLORS[solver_name]
        label = solver_name.upper()
        axes[0, 0].plot(group["lambda"], group["residual_norm"], marker="o", linewidth=1.8, label=label, color=color)
        axes[0, 1].plot(group["lambda"], group["solution_norm"], marker="o", linewidth=1.8, label=label, color=color)
        axes[1, 0].plot(group["lambda"], group["sparsity_pred"], marker="o", linewidth=1.8, label=label, color=color)
        axes[1, 1].plot(group["lambda"], group["top_3_accuracy"], marker="o", linewidth=1.8, label=f"{label} Top-3", color=color)
        axes[1, 1].plot(
            group["lambda"],
            group["top_5_accuracy"],
            marker="s",
            linestyle="--",
            linewidth=1.4,
            label=f"{label} Top-5",
            color=color,
            alpha=0.9,
        )

    axes[0, 0].set_xscale("log")
    axes[0, 0].set_yscale("symlog", linthresh=symlog_linthresh(sweep["residual_norm"]))
    axes[0, 0].set_title("Residual norm vs lambda")
    axes[0, 0].set_xlabel("Lambda")
    axes[0, 0].set_ylabel("Mean ||y - Ax||2")

    axes[0, 1].set_xscale("log")
    axes[0, 1].set_yscale("symlog", linthresh=symlog_linthresh(sweep["solution_norm"]))
    axes[0, 1].set_title("Solution norm vs lambda")
    axes[0, 1].set_xlabel("Lambda")
    axes[0, 1].set_ylabel("Mean solution norm")

    axes[1, 0].set_xscale("log")
    axes[1, 0].set_ylim(0, 1)
    axes[1, 0].set_title("Predicted sparsity vs lambda")
    axes[1, 0].set_xlabel("Lambda")
    axes[1, 0].set_ylabel("Non-zero fraction")

    axes[1, 1].set_xscale("log")
    axes[1, 1].set_ylim(0, 1)
    axes[1, 1].set_title("Localization (Top-k) vs lambda")
    axes[1, 1].set_xlabel("Lambda")
    axes[1, 1].set_ylabel("Accuracy")

    for ax in axes.ravel():
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)

    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_dir / "regularization_diagnostics.png", dpi=220)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.6, 5.4))
    for solver_name, group in sweep.groupby("solver"):
        color = SOLVER_COLORS[solver_name]
        label = solver_name.upper()
        ax.plot(group["solution_norm"], group["residual_norm"], "-o", linewidth=2, markersize=4, color=color, label=label)
        best_idx = int(group["fit_rmse_noisy"].idxmin())
        best_row = sweep.loc[best_idx]
        ax.scatter(
            [float(best_row["solution_norm"])],
            [float(best_row["residual_norm"])],
            s=80,
            marker="*",
            color=color,
            edgecolors="black",
            linewidths=0.6,
            zorder=5,
        )
    ax.set_xscale("symlog", linthresh=symlog_linthresh(sweep["solution_norm"]))
    ax.set_yscale("symlog", linthresh=symlog_linthresh(sweep["residual_norm"]))
    ax.set_xlabel("Solution norm")
    ax.set_ylabel("Residual norm")
    ax.set_title("L-curve by model")
    ax.legend()
    ax.grid(True, which="both", alpha=0.3)
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_dir / "regularization_lcurve.png", dpi=220)
    plt.close(fig)

    sample_idx = max(0, min(args.example_sample, y_test.shape[0] - 1))
    sensor_axis = np.arange(y_test.shape[1])
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.7), sharey=True)
    for ax, solver_name in zip(axes, ["lasso", "ridge"]):
        group = sweep[sweep["solver"] == solver_name]
        selected_lambdas = sorted(
            {
                float(group.loc[group["fit_rmse_noisy"].idxmin(), "lambda"]),
                float(group["lambda"].iloc[0]),
                float(group["lambda"].iloc[-1]),
            }
        )
        ax.plot(sensor_axis, y_test[sample_idx], "-o", color="#222222", linewidth=2.2, markersize=4, label="Measured")
        for lambda_ in selected_lambdas:
            y_fit = predictions_by_solver[solver_name][lambda_][sample_idx]
            ax.plot(sensor_axis, y_fit, "--", linewidth=1.6, label=f"lambda={lambda_:.1e}")
        ax.set_title(f"{solver_name.upper()} sample fit")
        ax.set_xlabel("Sensor node")
        if len(sensor_nodes) <= 20:
            ax.set_xticks(sensor_axis)
            ax.set_xticklabels([str(node) for node in sensor_nodes], rotation=45, ha="right")
        ax.legend(fontsize=8)
    axes[0].set_ylabel("Head change")
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_dir / "regularization_sample_fit.png", dpi=220)
    plt.close(fig)

    return sweep


def plot_refinement_comparison(
    base_metrics: dict[str, dict[str, float]],
    refined_metrics: dict[str, dict[str, float]],
    out_file: Path,
    context: str,
) -> None:
    """Compare base and refined localisation metrics."""
    models = ["lasso", "ridge"]
    refined_names = [name for name in refined_metrics.keys() if name not in models]
    models.extend(sorted(refined_names))

    metric_keys = ["top_1_accuracy", "top_3_accuracy"]
    if any("exact_set_accuracy" in metrics for metrics in base_metrics.values()) or any(
        "exact_set_accuracy" in metrics for metrics in refined_metrics.values()
    ):
        metric_keys.append("exact_set_accuracy")

    labels = ["Top-1", "Top-3", "Exact set"] if len(metric_keys) == 3 else ["Top-1", "Top-3"]
    x = np.arange(len(metric_keys))
    width = 0.18 if len(models) > 2 else 0.28

    fig, ax = plt.subplots(figsize=(10.0, 4.8))
    offsets = np.linspace(-(len(models) - 1) / 2.0, (len(models) - 1) / 2.0, len(models)) * width
    palette = [SOLVER_COLORS["lasso"], SOLVER_COLORS["ridge"], "#6C757D", "#8A5A44", "#2A9D8F"]

    for model_idx, model_name in enumerate(models):
        metrics = base_metrics.get(model_name, refined_metrics.get(model_name, {}))
        values = [metric_or_nan(metrics, key) for key in metric_keys]
        ax.bar(
            x + offsets[model_idx],
            values,
            width=width,
            label=model_name.replace("_", " "),
            color=palette[model_idx % len(palette)],
        )

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Score")
    ax.set_title("Base vs refined localisation metrics")
    ax.legend(ncol=2, fontsize=8)
    ax.grid(axis="y")
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_candidate_refinement_residuals(trials: list[dict[str, object]], out_file: Path, context: str) -> None:
    """Show how residuals distribute across candidate refinement source models."""
    if not trials:
        return
    df = pd.DataFrame(trials)
    if df.empty or "residual_norm" not in df.columns:
        return

    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    order = sorted(df["source_model"].dropna().unique().tolist())
    grouped = [np.asarray(df.loc[df["source_model"] == name, "residual_norm"], dtype=float) for name in order]
    ax.boxplot(grouped, labels=order, showfliers=False)
    ax.set_yscale("log")
    ax.set_xlabel("Source model")
    ax.set_ylabel("Candidate residual norm")
    ax.set_title("Residuals evaluated during candidate refinement")
    ax.grid(axis="y", alpha=0.3)
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_example_reconstruction(
    x_true: np.ndarray,
    x_lasso: np.ndarray,
    x_ridge: np.ndarray,
    sensor_nodes: list[int],
    out_file: Path,
    context: str,
    sample_idx: int = 0,
    title_suffix: str = "",
) -> None:
    idx = max(0, min(sample_idx, x_true.shape[0] - 1))
    nodes = np.arange(x_true.shape[1])
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(nodes, x_true[idx], "-o", linewidth=2.2, markersize=4, label="True", color="#222222")
    ax.plot(nodes, x_lasso[idx], "--s", linewidth=1.5, markersize=3, label="LASSO", color=SOLVER_COLORS["lasso"])
    ax.plot(nodes, x_ridge[idx], "--^", linewidth=1.5, markersize=3, label="Ridge", color=SOLVER_COLORS["ridge"])
    for sensor_node in sensor_nodes:
        ax.axvline(sensor_node, color="#D62728", linewidth=0.8, alpha=0.16, zorder=0)
    ax.scatter(
        sensor_nodes,
        np.zeros(len(sensor_nodes)),
        marker="v",
        s=48,
        color="#D62728",
        label="Sensor node",
        zorder=4,
    )
    ax.set_xlabel("Node index")
    ax.set_ylabel("Leak rate")
    title = f"Leak reconstruction, sample {idx}"
    if title_suffix:
        title = f"{title} ({title_suffix})"
    ax.set_title(title)
    ax.legend()
    add_plot_context(fig, context)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def fit_and_predict(A: np.ndarray, y_train: np.ndarray, y_test: np.ndarray, args: argparse.Namespace) -> tuple:
    lasso = LassoSolver(
        lambda_range=(args.lambda_min, args.lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=False,
        verbose=0,
    )
    lasso.fit(A, y_train)
    x_lasso = lasso.solve(A, y_test)

    ridge = RidgeSolver(
        lambda_range=(args.lambda_min, args.lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=False,
        verbose=0,
        use_closed_form=True,
    )
    ridge.fit(A, y_train)
    x_ridge = ridge.solve(A, y_test)

    return lasso, ridge, x_lasso, x_ridge


def run_case(
    network_path: Path,
    scenario_dir: Path,
    out_dir: Path,
    args: argparse.Namespace,
    rng: np.random.Generator,
) -> CaseResult:
    progress_log(args, f"Loading network: {network_path.name}")
    network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)
    progress_log(args, "Running baseline hydraulic solve")
    baseline = solver.solve(network.demands, leaks=None)
    if not baseline["converged"]:
        raise RuntimeError(f"Baseline hydraulic solve did not converge for {network_path.name}")

    progress_log(args, f"Loading scenario splits: {scenario_dir.name}")
    scenario_metadata = load_scenario_metadata(scenario_dir)
    train_df = load_split(scenario_dir / "train.csv")
    test_df = load_split(scenario_dir / "test.csv")
    if args.train_samples and len(train_df) > args.train_samples:
        train_df = train_df.iloc[: args.train_samples].reset_index(drop=True)
    if args.test_samples and len(test_df) > args.test_samples:
        test_df = test_df.iloc[: args.test_samples].reset_index(drop=True)

    x_train, candidate_node_ids_train = extract_vectors_with_ids(train_df, "leak")
    x_test, candidate_node_ids = extract_vectors_with_ids(test_df, "leak")
    if candidate_node_ids_train != candidate_node_ids:
        raise ValueError("Train/test leak columns do not describe the same candidate nodes")
    metric_context = metric_context_from_network(network_path, candidate_node_ids)
    leak_nodes = infer_leak_nodes_from_data(train_df, test_df)
    y_train_all, train_head_nodes = extract_vectors_with_ids(train_df, "head_noisy")
    y_test_all, test_head_nodes = extract_vectors_with_ids(test_df, "head_noisy")
    y_test_clean_all, clean_head_nodes = extract_vectors_with_ids(test_df, "head")
    if train_head_nodes != test_head_nodes or train_head_nodes != clean_head_nodes:
        raise ValueError("Train/test head columns do not describe the same sensor nodes")

    sensor_nodes = resolve_sensor_nodes_for_case(
        network.num_nodes,
        train_head_nodes,
        scenario_metadata,
        args,
        network_path,
        rng,
    )
    y_train = select_sensor_columns_by_ids(y_train_all, train_head_nodes, sensor_nodes)
    y_test = select_sensor_columns_by_ids(y_test_all, train_head_nodes, sensor_nodes)
    y_test_clean = select_sensor_columns_by_ids(y_test_clean_all, train_head_nodes, sensor_nodes)

    progress_log(args, "Building/reading sensitivity matrix")
    A = load_or_compute_case_sensitivity(
        scenario_dir,
        network,
        sensor_nodes,
        solver,
        args.epsilon,
        args.recompute_sensitivity,
        scenario_metadata,
    )
    A, y_train, y_test, y_test_clean = preprocess_sensor_space(
        A,
        y_train,
        y_test,
        y_test_clean,
        method=args.sensor_preprocess,
    )

    progress_log(args, "Fitting LASSO and Ridge models")
    lasso, ridge, x_lasso, x_ridge = fit_and_predict(A, y_train, y_test, args)

    metrics_lasso = LeakLocalizationMetrics.all_metrics(x_test, x_lasso, A, y_true=y_test_clean, **metric_context)
    metrics_ridge = LeakLocalizationMetrics.all_metrics(x_test, x_ridge, A, y_true=y_test_clean, **metric_context)

    leak_count = infer_leak_count(x_test)
    if leak_count > 1:
        add_multi_leak_metrics(metrics_lasso, x_test, x_lasso, leak_count)
        add_multi_leak_metrics(metrics_ridge, x_test, x_ridge, leak_count)

    progress_log(args, "Running candidate refinement")
    refined_metrics: dict[str, dict[str, float]] = {}
    refined_predictions, candidate_trials = refine_prediction_dict(
        A,
        y_test,
        {"lasso": x_lasso, "ridge": x_ridge},
        k=args.candidate_refine_k,
        leak_count=args.candidate_refine_leaks,
        non_negative=not args.allow_negative_refinement,
    )
    for refined_name, refined_x in refined_predictions.items():
        if refined_name in {"lasso", "ridge"}:
            continue
        metrics = LeakLocalizationMetrics.all_metrics(x_test, refined_x, A, y_true=y_test_clean, **metric_context)
        if leak_count > 1:
            add_multi_leak_metrics(metrics, x_test, refined_x, leak_count)
        refined_metrics[refined_name] = metrics

    progress_log(args, f"Rendering plots and tables to {out_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)
    case_info = CaseInfo(
        network_name=network_path.stem,
        scenario_name=scenario_dir.name,
        num_nodes=int(network.num_nodes),
        num_pipes=int(network.num_edges),
        leak_count=int(leak_count),
        sensor_nodes=[int(node) for node in sensor_nodes],
        train_samples=int(len(train_df)),
        test_samples=int(len(test_df)),
        lambda_min=float(args.lambda_min),
        lambda_max=float(args.lambda_max),
        n_lambdas=int(args.n_lambdas),
        cv_folds=int(args.cv_folds),
    )
    plot_context = format_case_context(case_info)
    case_label = f"n{network.num_nodes}, {leak_count} leak{'s' if leak_count != 1 else ''}"
    sensor_label = "all sensors" if len(sensor_nodes) == network.num_nodes else f"{len(sensor_nodes)} fixed sensors"
    plot_network_topology(
        network_path,
        network,
        sensor_nodes,
        leak_nodes,
        out_dir / "network_topology.png",
        f"Network topology ({case_label}, {sensor_label})",
        plot_context,
    )
    plot_sensitivity_heatmap(
        A,
        sensor_nodes,
        out_dir / "sensitivity_heatmap.png",
        f"Sensitivity matrix ({case_label}, {sensor_label})",
        plot_context,
    )
    plot_topology_diagnostics(A, sensor_nodes, out_dir, plot_context)
    plot_metrics_comparison(metrics_lasso, metrics_ridge, out_dir / "metrics_comparison.png", plot_context)
    refined_lasso = refined_predictions.get(refined_prediction_name("lasso", args.candidate_refine_k, args.candidate_refine_leaks), x_lasso)
    refined_ridge = refined_predictions.get(refined_prediction_name("ridge", args.candidate_refine_k, args.candidate_refine_leaks), x_ridge)
    example_sample = args.example_sample
    if refined_metrics:
        example_sample = select_representative_sample(x_test, refined_lasso, refined_ridge)
    plot_example_reconstruction(
        x_test,
        refined_lasso,
        refined_ridge,
        sensor_nodes,
        out_dir / "example_reconstruction.png",
        plot_context,
        sample_idx=example_sample,
        title_suffix="refined" if refined_metrics else "base",
    )
    plot_recall_curve(
        x_test,
        {"lasso": x_lasso, "ridge": x_ridge},
        out_dir / "recall_curve.png",
        plot_context,
        max_k=max(8, leak_count),
    )
    plot_regularization_fit(
        A,
        y_train,
        y_test,
        y_test_clean,
        x_test,
        sensor_nodes,
        out_dir,
        args,
        plot_context,
        metric_context=metric_context,
    )

    if refined_metrics:
        plot_refinement_comparison(
            {"lasso": metrics_lasso, "ridge": metrics_ridge},
            refined_metrics,
            out_dir / "refinement_comparison.png",
            plot_context,
        )

    if candidate_trials:
        plot_candidate_refinement_residuals(
            candidate_trials_to_rows(candidate_trials),
            out_dir / "candidate_refinement_residuals.png",
            plot_context,
        )

    if leak_count > 1:
        plot_multi_metrics_comparison(
            metrics_lasso,
            metrics_ridge,
            out_dir / "multi_leak_metrics.png",
            leak_count,
            plot_context,
        )

    lasso_cm = build_localization_confusion(x_test, refined_lasso, network.num_nodes)
    ridge_cm = build_localization_confusion(x_test, refined_ridge, network.num_nodes)
    plot_confusion_matrix(
        lasso_cm,
        out_dir / "confusion_matrix_lasso.png",
        f"LASSO localization confusion ({case_label}, {sensor_label})",
        sensor_nodes,
        plot_context,
    )
    plot_confusion_matrix(
        ridge_cm,
        out_dir / "confusion_matrix_ridge.png",
        f"Ridge localization confusion ({case_label}, {sensor_label})",
        sensor_nodes,
        plot_context,
    )
    save_confusion_csv(lasso_cm, out_dir / "confusion_matrix_lasso.csv")
    save_confusion_csv(ridge_cm, out_dir / "confusion_matrix_ridge.csv")

    row: dict[str, float | int | str] = {
        "network": network_path.stem,
        "scenario": scenario_dir.name,
        "num_nodes": int(network.num_nodes),
        "num_edges": int(network.num_edges),
        "leak_count": int(leak_count),
        "train_samples": int(len(train_df)),
        "test_samples": int(len(test_df)),
        "num_sensors": int(len(sensor_nodes)),
        "sensor_nodes": ",".join(str(node) for node in sensor_nodes),
        "measurement_type": str(scenario_metadata.get("measurement_type", "unknown")),
        "sensor_preprocess": args.sensor_preprocess,
        "candidate_refine_k": int(args.candidate_refine_k),
        "candidate_refine_leaks": int(args.candidate_refine_leaks),
        "A_condition_number": float(np.linalg.cond(A)),
        "lasso_lambda": float(lasso.lambda_),
        "ridge_lambda": float(ridge.lambda_),
    }
    row.update({f"lasso_{key}": float(value) for key, value in metrics_lasso.items()})
    row.update({f"ridge_{key}": float(value) for key, value in metrics_ridge.items()})
    for refined_name, metrics in refined_metrics.items():
        row.update({f"{refined_name}_{key}": float(value) for key, value in metrics.items()})

    pd.DataFrame([row]).to_csv(out_dir / "summary.csv", index=False)
    if candidate_trials:
        pd.DataFrame(candidate_trials_to_rows(candidate_trials)).to_csv(out_dir / "candidate_refinement.csv", index=False)
    write_case_information(out_dir, network_path, scenario_dir, network, sensor_nodes, case_info, baseline, row)
    progress_log(args, "Case complete")
    return CaseResult(row=row, lasso_confusion=lasso_cm, ridge_confusion=ridge_cm)


def iter_sweep_cases(args: argparse.Namespace) -> Iterable[tuple[Path, Path, Path]]:
    sweep_root = Path(args.sweep_root)
    network_dir = Path(args.network_dir)
    output_root = Path(args.output_dir)
    node_filter = parse_int_list(args.node_counts)
    leak_filter = parse_int_list(args.leak_counts)

    for node_dir in sorted(sweep_root.glob("n*"), key=lambda path: natural_int(path, "n")):
        node_count = natural_int(node_dir, "n")
        if node_filter is not None and node_count not in node_filter:
            continue
        network_path = network_dir / f"network_n{node_count}.json"
        if not network_path.exists():
            raise FileNotFoundError(f"Missing network for n{node_count}: {network_path}")

        for scenario_dir in sorted(node_dir.glob("leaks_*"), key=lambda path: natural_int(path, "leaks_")):
            leak_count = natural_int(scenario_dir, "leaks_")
            if leak_filter is not None and leak_count not in leak_filter:
                continue
            case_out = output_root / f"n{node_count}_leaks_{leak_count}"
            yield network_path, scenario_dir, case_out


def plot_summary_heatmap(summary: pd.DataFrame, metric: str, out_file: Path, title: str) -> None:
    if summary.empty or metric not in summary.columns:
        return
    pivot = summary.pivot_table(index="leak_count", columns="num_nodes", values=metric, aggfunc="mean")
    fig, ax = plt.subplots(figsize=(9.5, 5.8))
    image = ax.imshow(np.asarray(pivot, dtype=float), aspect="auto", cmap="viridis")
    cbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label(metric)
    ax.set_xticks(np.arange(len(pivot.columns)))
    ax.set_xticklabels([str(col) for col in pivot.columns])
    ax.set_yticks(np.arange(len(pivot.index)))
    ax.set_yticklabels([str(idx) for idx in pivot.index])
    ax.set_xlabel("Number of nodes")
    ax.set_ylabel("Leak count")
    ax.set_title(title)
    ax.grid(False)
    if "num_sensors" in summary.columns:
        sensor_values = sorted(summary["num_sensors"].dropna().unique().tolist())
        if len(sensor_values) == 1:
            context = f"Summary over {len(summary)} cases | fixed sensors={int(sensor_values[0])}"
        else:
            context = f"Summary over {len(summary)} cases | sensors={','.join(str(int(value)) for value in sensor_values)}"
        add_plot_context(fig, context)

    values = np.asarray(pivot, dtype=float)
    if values.size:
        threshold = np.nanmin(values) + (np.nanmax(values) - np.nanmin(values)) * 0.55
        for i in range(values.shape[0]):
            for j in range(values.shape[1]):
                if np.isnan(values[i, j]):
                    continue
                ax.text(
                    j,
                    i,
                    f"{values[i, j]:.2f}",
                    ha="center",
                    va="center",
                    color="white" if values[i, j] > threshold else "#111111",
                    fontsize=8,
                )

    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_overall_summary(summary: pd.DataFrame, output_dir: Path) -> None:
    if summary.empty:
        return
    summary.to_csv(output_dir / "summary_all.csv", index=False)
    plot_summary_heatmap(summary, "lasso_top_1_accuracy", output_dir / "overall_lasso_top1_heatmap.png", "LASSO top-1 accuracy")
    plot_summary_heatmap(summary, "ridge_top_1_accuracy", output_dir / "overall_ridge_top1_heatmap.png", "Ridge top-1 accuracy")
    plot_summary_heatmap(summary, "lasso_top_3_accuracy", output_dir / "overall_lasso_top3_heatmap.png", "LASSO top-3 accuracy")
    plot_summary_heatmap(summary, "ridge_top_3_accuracy", output_dir / "overall_ridge_top3_heatmap.png", "Ridge top-3 accuracy")
    plot_summary_heatmap(summary, "lasso_nrmse", output_dir / "overall_lasso_nrmse_heatmap.png", "LASSO NRMSE")
    plot_summary_heatmap(summary, "ridge_nrmse", output_dir / "overall_ridge_nrmse_heatmap.png", "Ridge NRMSE")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Evaluate generated scenario CSVs and render diagnostic plots")
    parser.add_argument("--network", type=str, default=str(ROOT / "data" / "networks_generated_sweep" / "network_n15.json"))
    parser.add_argument("--scenario-dir", type=str, default=str(ROOT / "data" / "synthetic" / "sweep" / "n15" / "leaks_1"))
    parser.add_argument("--output-dir", type=str, default=str(ROOT / "results" / "generated_scenario_evaluation"))
    parser.add_argument("--run-sweep", action="store_true", help="Process all matching n*/leaks_* scenario directories")
    parser.add_argument("--sweep-root", type=str, default=str(ROOT / "data" / "synthetic" / "sweep"))
    parser.add_argument("--network-dir", type=str, default=str(ROOT / "data" / "networks_generated_sweep"))
    parser.add_argument("--node-counts", type=str, default=None, help="Comma-separated node counts, or omit for all")
    parser.add_argument("--leak-counts", type=str, default=None, help="Comma-separated leak counts, or omit for all")
    parser.add_argument(
        "--sensor-nodes",
        type=str,
        default=None,
        help="Comma-separated fixed sensor node indices. Overrides scenario metadata.",
    )
    parser.add_argument(
        "--sensor-count",
        type=int,
        default=None,
        help="Fixed number of uniformly spaced sensors. Uses scenario metadata when omitted.",
    )
    parser.add_argument(
        "--random-sensors",
        type=int,
        default=None,
        help="Random number of spatially-dispersed sensors. Ensures sensors are spread out, not clustered.",
    )
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--cv-folds", type=int, default=3)
    parser.add_argument("--n-lambdas", type=int, default=31)
    parser.add_argument("--lambda-min", type=float, default=1e-12)
    parser.add_argument("--lambda-max", type=float, default=1e12)
    parser.add_argument("--example-sample", type=int, default=0, help="Test sample index used in example fit plots")
    parser.add_argument("--epsilon", type=float, default=1e-4)
    parser.add_argument(
        "--recompute-sensitivity",
        action="store_true",
        help="Ignore scenario/sensitivity_A.npy and recompute A from the network.",
    )
    parser.add_argument(
        "--sensor-preprocess",
        choices=["none", "demean"],
        default="none",
        help="Transform sensor residuals before fitting. 'demean' removes the common pressure-drop mode.",
    )
    parser.add_argument(
        "--candidate-refine-k",
        type=int,
        default=10,
        help="If >0, add refined LASSO/Ridge metrics by testing top-k candidate nodes against A.",
    )
    parser.add_argument(
        "--candidate-refine-leaks",
        type=int,
        default=2,
        help="Number of leak nodes selected during candidate refinement.",
    )
    parser.add_argument(
        "--allow-negative-refinement",
        action="store_true",
        help="Allow negative rates in candidate-refinement least-squares fits.",
    )
    parser.add_argument(
        "--quiet-progress",
        action="store_true",
        help="Suppress stage-by-stage progress messages.",
    )
    parser.add_argument("--seed", type=int, default=20260521, help="Random seed for reproducible sensor selection")
    return parser


def main() -> None:
    configure_plot_style()
    args = build_parser().parse_args()
    rng = np.random.default_rng(args.seed)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.run_sweep:
        rows = []
        cases = list(iter_sweep_cases(args))
        for index, (network_path, scenario_dir, case_out) in enumerate(cases, start=1):
            print(f"[{index}/{len(cases)}] {network_path.name} / {scenario_dir.parent.name}/{scenario_dir.name}")
            result = run_case(network_path, scenario_dir, case_out, args, rng)
            rows.append(result.row)
        summary = pd.DataFrame(rows)
        plot_overall_summary(summary, output_dir)
        print(f"\nSaved sweep visualizations to: {output_dir}")
        print(f"Summary: {output_dir / 'summary_all.csv'}")
        if not summary.empty:
            print(
                summary[
                    [
                        "num_nodes",
                        "leak_count",
                        "num_sensors",
                        "lasso_top_1_accuracy",
                        "ridge_top_1_accuracy",
                        "lasso_nrmse",
                        "ridge_nrmse",
                    ]
                ].to_string(index=False)
            )
        return

    result = run_case(Path(args.network), Path(args.scenario_dir), output_dir, args, rng)
    print(f"Saved visualizations to: {output_dir}")
    print(pd.DataFrame([result.row]).to_string(index=False))


if __name__ == "__main__":
    main()
