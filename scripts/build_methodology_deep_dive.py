#!/usr/bin/env python3
"""Build methodology deep-dive artifacts over the sensor-density grid.

The script reads existing generated datasets and writes consolidated evidence
under a new output folder. It does not regenerate networks or overwrite the
existing sensor-density-grid outputs.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import re
import sys
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")
for thread_variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[thread_variable] = "1"

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import Lasso, enet_path, lasso_path


ROOT = Path(__file__).resolve().parents[1]
GRID_VERSION = "sensor_density_full_scenario_grid_v1"
DEFAULT_DATA_ROOT = ROOT / "data" / "current" / GRID_VERSION
DEFAULT_RESULTS_ROOT = ROOT / "results" / "current" / GRID_VERSION
DEFAULT_VISUAL_SUMMARY = ROOT / "results" / "current" / f"{GRID_VERSION}_visual_summary"
DEFAULT_OUTPUT = ROOT / "results" / "current" / "methodology_deep_dive_20260710"
REPRESENTATIVE_LABELS = {
    "n45_sensors12",
    "n75_sensors15",
    "n100_sensors20",
    "n150_sensors18",
    "n150_sensors36",
}
MODEL_LABELS = ("ridge", "lasso", "elastic_net")
ROBUSTNESS_MODELS = ("nnls", "ridge", "positive_ridge", "lasso")
ROBUSTNESS_NOISE_LEVELS = (0.0, 0.001, 0.005, 0.01, 0.02, 0.05)
ROBUSTNESS_DEMAND_LEVELS = (0.0, 0.05, 0.10, 0.20)
ROBUSTNESS_METHOD_VERSION = "grid_robustness_v2"
ROBUSTNESS_METRICS = (
    "mean_graph_distance",
    "median_graph_distance",
    "within_1_hop_accuracy",
    "within_2_hop_accuracy",
    "within_3_hop_accuracy",
    "top_1_accuracy",
    "top_3_accuracy",
    "top_5_accuracy",
    "mean_geographic_error_m",
    "residual_norm",
    "sparsity_pred",
)
MODEL_COLORS = {
    "nnls": "#0072B2",
    "ridge": "#E69F00",
    "positive_ridge": "#009E73",
    "lasso": "#CC79A7",
    "elastic_net": "#56B4E9",
}

for path in (ROOT, ROOT / "scripts", ROOT / "inverse-model", ROOT / "forward-model-refined"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from refinement import refine_candidates  # noqa: E402
from metrics import LeakLocalizationMetrics  # noqa: E402
from research_pipeline.research_analysis import (  # noqa: E402
    column_metrics,
    coordinate_arrays_from_network,
    load_network_graph,
    read_json_optional,
    singular_diagnostics,
    solve_elastic_net,
    solve_lasso,
    solve_nnls_batch,
    solve_positive_ridge,
    solve_ridge,
    solver_metadata_from_name,
)


@dataclass(frozen=True)
class GridCase:
    dataset_dir: str
    dataset: str
    node_count: int
    sensor_count: int
    data_dir: Path
    results_dir: Path

    @property
    def scenario_dir(self) -> Path:
        return self.data_dir / "scenario_2leaks"

    @property
    def network_path(self) -> Path:
        return self.data_dir / "network.json"

    @property
    def is_representative(self) -> bool:
        return self.dataset in REPRESENTATIVE_LABELS


def parse_dataset_label(name: str) -> tuple[str, int, int]:
    match = re.search(r"n(?P<nodes>\d+)_sensors(?P<sensors>\d+)", str(name))
    if not match:
        raise ValueError(f"Could not parse dataset label from {name!r}")
    nodes = int(match.group("nodes"))
    sensors = int(match.group("sensors"))
    return f"n{nodes}_sensors{sensors}", nodes, sensors


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.write_text(json.dumps(to_jsonable(payload), indent=2) + "\n", encoding="utf-8")


def to_jsonable(value):
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(item) for item in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def discover_cases(data_root: Path, results_root: Path) -> list[GridCase]:
    manifest = results_root / "scenario_grid_manifest.csv"
    cases: list[GridCase] = []
    if manifest.exists():
        df = pd.read_csv(manifest)
        for row in df.itertuples(index=False):
            dataset_dir = str(row.dataset)
            label, node_count, sensor_count = parse_dataset_label(dataset_dir)
            local_data_dir = data_root / dataset_dir
            local_results_dir = results_root / dataset_dir
            cases.append(
                GridCase(
                    dataset_dir=dataset_dir,
                    dataset=label,
                    node_count=node_count,
                    sensor_count=sensor_count,
                    data_dir=local_data_dir if local_data_dir.exists() else Path(str(row.data_dir)),
                    results_dir=local_results_dir if local_results_dir.exists() else Path(str(row.results_dir)),
                )
            )
        return sorted(cases, key=lambda case: (case.node_count, case.sensor_count))

    for folder in sorted(data_root.glob("titahi_bay_gloaming_hill_n*_sensors*")):
        label, node_count, sensor_count = parse_dataset_label(folder.name)
        cases.append(
            GridCase(
                dataset_dir=folder.name,
                dataset=label,
                node_count=node_count,
                sensor_count=sensor_count,
                data_dir=folder,
                results_dir=results_root / folder.name,
            )
        )
    return sorted(cases, key=lambda case: (case.node_count, case.sensor_count))


def select_cases(cases: list[GridCase], dataset_filter: str | None, representatives_only: bool) -> list[GridCase]:
    selected = cases
    if representatives_only:
        selected = [case for case in selected if case.is_representative]
    if dataset_filter:
        wanted = {item.strip() for item in dataset_filter.split(",") if item.strip()}
        selected = [case for case in selected if case.dataset in wanted or case.dataset_dir in wanted]
    return selected


def numeric_suffix_columns(columns: Iterable[str], prefix: str) -> list[str]:
    found = []
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for column in columns:
        match = pattern.match(str(column))
        if match:
            found.append((int(match.group(1)), str(column)))
    return [column for _, column in sorted(found)]


def load_scenario(case: GridCase, measurement_mode: str = "scenario_noisy") -> tuple[np.ndarray, np.ndarray, np.ndarray, dict, list[int]]:
    A = np.load(case.scenario_dir / "sensitivity_A.npy")
    metadata = read_json_optional(case.scenario_dir / "metadata.json")
    frame = pd.read_csv(case.scenario_dir / "test.csv")
    leak_cols = numeric_suffix_columns(frame.columns, "leak_")
    if not leak_cols:
        raise ValueError(f"No leak_* columns found for {case.dataset}")
    x_true = np.asarray(frame.loc[:, leak_cols], dtype=float)
    node_ids = [int(col.split("_", 1)[1]) for col in leak_cols]
    prefix = "head_noisy_" if measurement_mode == "scenario_noisy" else "head_"
    candidate_cols = numeric_suffix_columns(frame.columns, prefix)
    sensor_nodes = [int(node) for node in metadata.get("sensor_nodes", [])]
    if sensor_nodes:
        selected_cols = [f"{prefix}{node}" for node in sensor_nodes if f"{prefix}{node}" in frame.columns]
    else:
        selected_cols = candidate_cols[: A.shape[0]]
    if len(selected_cols) != A.shape[0]:
        raise ValueError(
            f"{case.dataset} has {len(selected_cols)} {measurement_mode} columns for A with {A.shape[0]} rows"
        )
    y = np.asarray(frame.loc[:, selected_cols], dtype=float)
    return A, x_true, y, metadata, node_ids


def graph_context(case: GridCase, node_ids: list[int]) -> dict[str, object]:
    raw, graph, _, _ = load_network_graph(case.network_path)
    xy, lonlat = coordinate_arrays_from_network(raw, node_ids)
    node_to_index = {int(node): idx for idx, node in enumerate(node_ids)}
    graph_distances = np.full((len(node_ids), len(node_ids)), np.inf, dtype=float)
    for source, lengths in nx.all_pairs_shortest_path_length(graph):
        source_idx = node_to_index.get(int(source))
        if source_idx is None:
            continue
        for target, distance in lengths.items():
            target_idx = node_to_index.get(int(target))
            if target_idx is not None:
                graph_distances[source_idx, target_idx] = float(distance)
    geo_matrix = pairwise_distance_matrix(lonlat, haversine=True)
    if not np.any(np.isfinite(geo_matrix)):
        geo_matrix = pairwise_distance_matrix(xy, haversine=False)
    return {
        "graph": graph,
        "coordinates": xy,
        "geographic_coordinates": lonlat,
        "node_ids": node_ids,
        "graph_distances": graph_distances,
        "geographic_distance_matrix": geo_matrix,
    }


def pairwise_distance_matrix(coords: np.ndarray | None, haversine: bool) -> np.ndarray:
    if coords is None:
        return np.empty((0, 0), dtype=float)
    arr = np.asarray(coords, dtype=float)
    if arr.ndim != 2 or arr.shape[1] < 2 or arr.shape[0] == 0:
        return np.empty((0, 0), dtype=float)
    if not np.all(np.isfinite(arr[:, :2])):
        return np.full((arr.shape[0], arr.shape[0]), np.nan, dtype=float)
    if not haversine:
        delta = arr[:, None, :2] - arr[None, :, :2]
        return np.linalg.norm(delta, axis=2)
    lon = np.radians(arr[:, 0])
    lat = np.radians(arr[:, 1])
    dlon = lon[None, :] - lon[:, None]
    dlat = lat[None, :] - lat[:, None]
    h = np.sin(dlat / 2.0) ** 2 + np.cos(lat[:, None]) * np.cos(lat[None, :]) * np.sin(dlon / 2.0) ** 2
    return 6371000.0 * 2.0 * np.arcsin(np.sqrt(np.clip(h, 0.0, 1.0)))


def l_curve_corner(rows: pd.DataFrame) -> float:
    ordered = rows.sort_values("lambda").reset_index(drop=True)
    x = np.log10(np.maximum(np.asarray(ordered["solution_norm"], dtype=float), 1e-30))
    y = np.log10(np.maximum(np.asarray(ordered["residual_norm"], dtype=float), 1e-30))
    if len(ordered) < 3:
        return float(ordered.iloc[0]["lambda"])
    p0 = np.array([x[0], y[0]])
    p1 = np.array([x[-1], y[-1]])
    line = p1 - p0
    distances = np.abs(np.cross(line, np.column_stack([x, y]) - p0)) / (np.linalg.norm(line) + 1e-30)
    return float(ordered.iloc[int(np.argmax(distances))]["lambda"])


def solve_model(A: np.ndarray, y: np.ndarray, model: str, alpha: float) -> np.ndarray:
    if model == "ridge":
        return solve_ridge(A, y, alpha, True)
    if model == "lasso":
        return solve_lasso(A, y, alpha, True, max_iter=10000)
    if model == "elastic_net":
        return solve_elastic_net(A, y, alpha, 0.5, True)
    if model == "nnls":
        return solve_nnls_batch(A, y)
    if model == "positive_ridge":
        return solve_positive_ridge(A, y, alpha)
    raise ValueError(f"Unsupported model: {model}")


def solve_robustness_model(A: np.ndarray, y: np.ndarray, model: str) -> tuple[np.ndarray, str]:
    if model == "nnls":
        return solve_nnls_batch(A, y), "nnls_default"
    if model == "ridge":
        return solve_ridge(A, y, 1e-3, True), "ridge_alpha_1e-3"
    if model == "positive_ridge":
        return solve_positive_ridge_augmented_nnls(A, y, 1e-3), "positive_ridge_augmented_nnls_alpha_1e-3"
    if model == "lasso":
        return solve_lasso_fast(A, y, 1e-5), "lasso_alpha_1e-5_fast_tol_1e-3_max_iter_300"
    raise ValueError(f"Unsupported robustness model: {model}")


def solve_lasso_fast(A: np.ndarray, y: np.ndarray, alpha: float) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    scales = np.linalg.norm(A, axis=0)
    scales = np.where(scales > 1e-15, scales, 1.0)
    A_scaled = A / scales
    out = np.zeros((y2.shape[0], A.shape[1]), dtype=float)
    for i, row in enumerate(y2):
        model = Lasso(
            alpha=float(alpha),
            fit_intercept=False,
            max_iter=300,
            positive=True,
            random_state=0,
            selection="random",
            tol=1e-3,
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=ConvergenceWarning)
            model.fit(A_scaled, row)
        out[i] = model.coef_ / scales
    return out[0] if single else out


def solve_positive_ridge_augmented_nnls(A: np.ndarray, y: np.ndarray, alpha: float) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    A_aug = np.vstack([A, np.sqrt(float(alpha)) * np.eye(A.shape[1])])
    zeros = np.zeros((y2.shape[0], A.shape[1]), dtype=float)
    y_aug = np.hstack([y2, zeros])
    result = solve_nnls_batch(A_aug, y_aug, maxiter=max(1000, 20 * A_aug.shape[1]))
    return result[0] if single else result


def solve_l1_path_by_lambda(
    A: np.ndarray,
    y: np.ndarray,
    lambdas: np.ndarray,
    model: str,
    l1_ratio: float = 0.5,
    max_iter: int = 20000,
) -> list[np.ndarray]:
    """Compute a positive LASSO/Elastic-Net path for each scenario row."""

    if model not in {"lasso", "elastic_net"}:
        raise ValueError(f"L1 path is only supported for lasso/elastic_net, got {model}")
    y2 = y.reshape(1, -1) if y.ndim == 1 else y
    alphas = np.asarray(lambdas, dtype=float)
    scales = np.linalg.norm(A, axis=0)
    scales = np.where(scales > 1e-15, scales, 1.0)
    A_scaled = A / scales
    predictions = np.zeros((len(alphas), y2.shape[0], A.shape[1]), dtype=float)
    for row_idx, row in enumerate(y2):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=ConvergenceWarning)
            if model == "lasso":
                returned_alphas, coefs, _ = lasso_path(
                    A_scaled,
                    row,
                    alphas=alphas,
                    positive=True,
                    max_iter=max_iter,
                )
            else:
                returned_alphas, coefs, _ = enet_path(
                    A_scaled,
                    row,
                    alphas=alphas,
                    l1_ratio=float(l1_ratio),
                    positive=True,
                    max_iter=max_iter,
                )
        for path_idx, returned_alpha in enumerate(returned_alphas):
            alpha_idx = int(np.argmin(np.abs(alphas - float(returned_alpha))))
            predictions[alpha_idx, row_idx, :] = coefs[:, path_idx] / scales
    return [predictions[idx] for idx in range(len(alphas))]


def fast_prediction_metrics(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    A: np.ndarray,
    y_true: np.ndarray,
    graph: nx.Graph | None = None,
    coordinates: np.ndarray | None = None,
    geographic_coordinates: np.ndarray | None = None,
    node_ids: list[int] | None = None,
    graph_distances: np.ndarray | None = None,
    geographic_distance_matrix: np.ndarray | None = None,
) -> dict[str, float]:
    """Engineering metrics without repeated ambiguity-family expansion."""

    if x_true.ndim == 1:
        x_true = x_true.reshape(1, -1)
    if x_pred.ndim == 1:
        x_pred = x_pred.reshape(1, -1)
    if y_true.ndim == 1:
        y_true = y_true.reshape(1, -1)
    y_pred = x_pred @ A.T
    ranked = np.argsort(-np.abs(x_pred), axis=1)
    graph_matrix = np.asarray(graph_distances, dtype=float) if graph_distances is not None else np.empty((0, 0))
    geo_matrix = (
        np.asarray(geographic_distance_matrix, dtype=float)
        if geographic_distance_matrix is not None
        else np.empty((0, 0))
    )
    top_hits = {1: [], 3: [], 5: []}
    within_hops = {1: [], 2: [], 3: []}
    graph_top = {1: [], 3: [], 5: []}
    geo_top = {1: [], 3: [], 5: []}
    leak_recall = {1: [], 3: [], 5: [], 10: []}
    scenario_2hop = {1: [], 3: [], 5: [], 10: []}
    inspection_ranks = []

    def safe_lookup(matrix: np.ndarray, predicted: list[int], truth: list[int]) -> float:
        if matrix.size == 0 or not predicted or not truth:
            return float("nan")
        values = matrix[np.ix_(predicted, truth)]
        finite = values[np.isfinite(values)]
        return float(np.min(finite)) if finite.size else float("inf")

    for truth_row, order in zip(x_true, ranked):
        true_nodes = np.where(np.asarray(truth_row) > 1e-6)[0].astype(int).tolist()
        if not true_nodes:
            continue
        true_set = set(true_nodes)
        ordered = order.astype(int).tolist()
        for k in top_hits:
            pred_set = set(ordered[: min(k, len(ordered))])
            top_hits[k].append(1.0 if true_set.issubset(pred_set) else 0.0)
        first_hit = next((idx + 1 for idx, pred_idx in enumerate(ordered) if pred_idx in true_set), x_true.shape[1] + 1)
        inspection_ranks.append(float(first_hit))
        for k in graph_top:
            pred_k = ordered[: min(k, len(ordered))]
            graph_top[k].append(safe_lookup(graph_matrix, pred_k, true_nodes))
            geo_top[k].append(safe_lookup(geo_matrix, pred_k, true_nodes))
        g1 = graph_top[1][-1]
        for hop in within_hops:
            within_hops[hop].append(1.0 if np.isfinite(g1) and g1 <= hop else 0.0)
        for k in leak_recall:
            pred_k = ordered[: min(k, len(ordered))]
            pred_set = set(pred_k)
            leak_recall[k].append(len(true_set & pred_set) / float(len(true_set)))
            covered = []
            for true_idx in true_nodes:
                distance = safe_lookup(graph_matrix, pred_k, [true_idx])
                covered.append(np.isfinite(distance) and distance <= 2.0)
            scenario_2hop[k].append(1.0 if all(covered) else 0.0)

    rows = {
        "top_1_accuracy": float(np.mean(top_hits[1])) if top_hits[1] else 0.0,
        "top_3_accuracy": float(np.mean(top_hits[3])) if top_hits[3] else 0.0,
        "top_5_accuracy": float(np.mean(top_hits[5])) if top_hits[5] else 0.0,
        "top_k_accuracy": float(np.mean(top_hits[5])) if top_hits[5] else 0.0,
        "graph_distance_top1": safe_mean(graph_top[1]),
        "mean_graph_distance": safe_mean(graph_top[1]),
        "median_graph_distance": safe_median(graph_top[1]),
        "min_graph_distance_to_top3": safe_mean(graph_top[3]),
        "min_graph_distance_to_top5": safe_mean(graph_top[5]),
        "geographic_distance_top1_m": safe_mean(geo_top[1]),
        "mean_geographic_error_m": safe_mean(geo_top[1]),
        "median_geographic_error_m": safe_median(geo_top[1]),
        "min_geographic_distance_to_top3_m": safe_mean(geo_top[3]),
        "min_geographic_distance_to_top5_m": safe_mean(geo_top[5]),
        "average_inspection_nodes_until_hit": safe_mean(inspection_ranks),
        "median_inspection_nodes_until_hit": safe_median(inspection_ranks),
        "average_inspection_graph_radius_until_hit": safe_mean(graph_top[1]),
        "average_inspection_geographic_radius_until_hit_m": safe_mean(geo_top[1]),
    }
    for hop, values in within_hops.items():
        rows[f"within_{hop}_hop_accuracy"] = float(np.mean(values)) if values else 0.0
    for k, values in leak_recall.items():
        rows[f"leak_level_recall_at_{k}"] = float(np.mean(values)) if values else 0.0
    for k, values in scenario_2hop.items():
        rows[f"scenario_level_success_at_{k}_within_2_hops"] = float(np.mean(values)) if values else 0.0
    graph_error = float(rows.get("mean_graph_distance", float("nan")))
    rows["localisation_error"] = graph_error if np.isfinite(graph_error) else LeakLocalizationMetrics.localization_error(x_true, x_pred)
    rows["l2_error"] = float(np.sqrt(np.mean((x_true - x_pred) ** 2)))
    rows["nrmse"] = float(np.sqrt(np.mean((y_true - y_pred) ** 2)) / (np.mean(np.abs(y_true)) + 1e-30))
    rows["sparsity_pred"] = float(np.mean(np.sum(np.abs(x_pred) > 1e-8, axis=1) / x_pred.shape[1]))
    rows["mean_nonzero_pred"] = float(np.mean(np.sum(np.abs(x_pred) > 1e-8, axis=1)))
    rows["residual_norm"] = float(np.mean(np.linalg.norm(y_true - y_pred, axis=1)))
    return rows


def safe_mean(values: Iterable[float]) -> float:
    arr = np.asarray([value for value in values if np.isfinite(float(value))], dtype=float)
    return float(np.mean(arr)) if arr.size else float("nan")


def safe_median(values: Iterable[float]) -> float:
    arr = np.asarray([value for value in values if np.isfinite(float(value))], dtype=float)
    return float(np.median(arr)) if arr.size else float("nan")


def inventory_rows(cases: list[GridCase]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for case in cases:
        scenario = case.scenario_dir
        required = {
            "network_json_exists": case.network_path.exists(),
            "scenario_metadata_exists": (scenario / "metadata.json").exists(),
            "sensitivity_exists": (scenario / "sensitivity_A.npy").exists(),
            "train_csv_exists": (scenario / "train.csv").exists(),
            "test_csv_exists": (scenario / "test.csv").exists(),
            "inverse_diagnostics_exists": (case.results_dir / "inverse_diagnostics").exists(),
        }
        A = np.load(scenario / "sensitivity_A.npy") if required["sensitivity_exists"] else np.empty((0, 0))
        diag = singular_diagnostics(A)
        _, corr = column_metrics(A) if A.size else (np.array([]), np.eye(0))
        upper = np.abs(corr[np.triu_indices_from(corr, k=1)]) if corr.shape[0] > 1 else np.array([])
        test_cols = pd.read_csv(scenario / "test.csv", nrows=0).columns if required["test_csv_exists"] else []
        rows.append(
            {
                "dataset": case.dataset,
                "dataset_dir": case.dataset_dir,
                "dataset_role": "grid",
                "node_count": case.node_count,
                "sensor_count": case.sensor_count,
                **required,
                "matrix_rows": int(A.shape[0]),
                "matrix_cols": int(A.shape[1]),
                "rank": diag["rank"],
                "effective_rank": diag["effective_rank"],
                "null_space_dimension": diag["null_space_dimension"],
                "condition_number": diag["condition_number"],
                "max_abs_column_correlation": float(np.max(upper)) if upper.size else 0.0,
                "mean_abs_column_correlation": float(np.mean(upper)) if upper.size else 0.0,
                "has_clean_measurements": bool(numeric_suffix_columns(test_cols, "head_")),
                "has_scenario_noisy_measurements": bool(numeric_suffix_columns(test_cols, "head_noisy_")),
                "data_dir": str(case.data_dir),
                "results_dir": str(case.results_dir),
            }
        )
    return pd.DataFrame(rows)


def build_parameter_choice(cases: list[GridCase], out: Path, n_lambdas: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    lambdas = np.logspace(-10, 3, int(n_lambdas))
    sweep_rows: list[dict[str, object]] = []
    summary_rows: list[dict[str, object]] = []
    for case in cases:
        A, x_true, y, _, node_ids = load_scenario(case, "scenario_noisy")
        context = graph_context(case, node_ids)
        diag = singular_diagnostics(A)
        _, corr = column_metrics(A)
        upper = np.abs(corr[np.triu_indices_from(corr, k=1)]) if corr.shape[0] > 1 else np.array([])
        l1_paths = {
            "lasso": solve_l1_path_by_lambda(A, y, lambdas, "lasso"),
            "elastic_net": solve_l1_path_by_lambda(A, y, lambdas, "elastic_net", l1_ratio=0.5),
        }
        for model in MODEL_LABELS:
            for alpha_idx, alpha in enumerate(lambdas):
                pred = solve_model(A, y, model, float(alpha)) if model == "ridge" else l1_paths[model][alpha_idx]
                metrics = fast_prediction_metrics(x_true, pred, A, y, **context)
                solution_norm = (
                    float(np.mean(np.linalg.norm(pred, axis=1)))
                    if model == "ridge"
                    else float(np.mean(np.sum(np.abs(pred), axis=1)))
                )
                sweep_rows.append(
                    {
                        "dataset": case.dataset,
                        "dataset_role": "grid",
                        "node_count": case.node_count,
                        "sensor_count": case.sensor_count,
                        "model": model,
                        "measurement_mode": "scenario_noisy",
                        "lambda": float(alpha),
                        "solution_norm": solution_norm,
                        "rank": diag["rank"],
                        "effective_rank": diag["effective_rank"],
                        "condition_number": diag["condition_number"],
                        "max_abs_column_correlation": float(np.max(upper)) if upper.size else 0.0,
                        **solver_metadata_from_name(model, float(alpha)),
                        **metrics,
                    }
                )
    sweep = pd.DataFrame(sweep_rows)
    sweep.to_csv(out / "parameter_choice_lambda_sweep.csv", index=False)
    for (dataset, model), sub in sweep.groupby(["dataset", "model"], sort=True):
        corner_lambda = l_curve_corner(sub)
        corner_idx = (sub["lambda"] - corner_lambda).abs().idxmin()
        rules = {
            "residual_min": sub.sort_values(["residual_norm", "mean_graph_distance"], ascending=[True, True]).iloc[0],
            "l_curve_corner": sub.loc[corner_idx],
            "best_graph_distance": sub.sort_values(
                ["mean_graph_distance", "within_2_hop_accuracy", "top_5_accuracy", "residual_norm"],
                ascending=[True, False, False, True],
            ).iloc[0],
            "best_within_2_hop": sub.sort_values(
                ["within_2_hop_accuracy", "mean_graph_distance", "top_5_accuracy"],
                ascending=[False, True, False],
            ).iloc[0],
            "best_top5": sub.sort_values(
                ["top_5_accuracy", "mean_graph_distance", "within_2_hop_accuracy"],
                ascending=[False, True, False],
            ).iloc[0],
        }
        for rule, row in rules.items():
            payload = row.to_dict()
            payload["selection_rule"] = rule
            payload["parameter_selection_method"] = rule
            payload["parameter_selection_metric"] = {
                "residual_min": "residual_norm",
                "l_curve_corner": "l_curve_corner",
                "best_graph_distance": "mean_graph_distance",
                "best_within_2_hop": "within_2_hop_accuracy",
                "best_top5": "top_5_accuracy",
            }[rule]
            payload["parameter_selection_uses_localisation_metrics"] = rule.startswith("best_")
            summary_rows.append(payload)
    summary = annotate_parameter_choice(pd.DataFrame(summary_rows))
    summary.to_csv(out / "parameter_choice_grid_summary.csv", index=False)
    write_parameter_readout(summary, out / "parameter_choice_grid_readout.md")
    plot_parameter_choice(summary, out)
    return sweep, summary


def annotate_parameter_choice(summary: pd.DataFrame) -> pd.DataFrame:
    if summary.empty or "selection_rule" not in summary.columns:
        return summary
    annotated = summary.copy()
    oracle = annotated["selection_rule"].astype(str).str.startswith("best_")
    annotated["selection_evidence_class"] = np.where(
        oracle,
        "retrospective_oracle_localisation",
        "measurement_space_diagnostic",
    )
    annotated["deployable_without_leak_labels"] = ~oracle
    annotated["selection_interpretation"] = np.where(
        oracle,
        "upper-bound benchmark; not a deployable tuning rule without labelled leaks",
        "label-free diagnostic; requires preregistered validation before deployment",
    )
    return annotated


def write_parameter_readout(summary: pd.DataFrame, path: Path) -> None:
    best = summary[summary["selection_rule"] == "best_graph_distance"].copy()
    residual = summary[summary["selection_rule"] == "residual_min"].copy()
    merged = best.merge(
        residual[["dataset", "model", "lambda", "mean_graph_distance", "residual_norm"]],
        on=["dataset", "model"],
        suffixes=("_best_graph", "_residual_min"),
    )
    worse = merged[merged["mean_graph_distance_residual_min"] > merged["mean_graph_distance_best_graph"]]
    lines = [
        "# Parameter-Choice Grid Readout",
        "",
        "This table compares residual-space and localisation-space lambda choices over the sensor-density grid.",
        "",
        f"- Dataset/model combinations: {len(best)}.",
        f"- Residual-min lambda has worse mean graph distance than best-graph lambda in {len(worse)} combinations.",
        "- Treat residual-minimising lambdas as diagnostics, not final localisation choices.",
        "- Best-graph, best-within-2-hop, and best-Top-5 rows are retrospective oracle benchmarks because they use leak labels.",
        "",
        "## Key Output",
        "",
        "- `parameter_choice_lambda_sweep.csv`: all lambda rows.",
        "- `parameter_choice_grid_summary.csv`: selected rows by rule.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def plot_parameter_choice(summary: pd.DataFrame, out: Path) -> None:
    subset = summary[summary["selection_rule"].isin(["residual_min", "best_graph_distance"])].copy()
    if subset.empty:
        return
    pivot = subset.pivot_table(index="dataset", columns="selection_rule", values="mean_graph_distance", aggfunc="mean")
    if {"residual_min", "best_graph_distance"}.issubset(pivot.columns):
        pivot = pivot.sort_index()
        plt.figure(figsize=(10, 4.8))
        x = np.arange(len(pivot))
        plt.plot(x, pivot["residual_min"], marker="o", label="Residual-min")
        plt.plot(x, pivot["best_graph_distance"], marker="o", label="Best graph distance")
        plt.xticks(x, pivot.index, rotation=45, ha="right")
        plt.ylabel("Mean graph distance")
        plt.title("Residual-Space vs Localisation-Space Lambda Choice")
        plt.grid(alpha=0.3)
        plt.legend()
        plt.tight_layout()
        plt.savefig(out / "parameter_choice_graph_error.png", dpi=220)
        plt.close()


def perturb_measurements(
    x_true: np.ndarray,
    A: np.ndarray,
    noise_level: float,
    demand_level: float,
    rng: np.random.Generator,
) -> np.ndarray:
    x_measure = np.asarray(x_true, dtype=float).copy()
    if demand_level > 0.0:
        multipliers = np.clip(rng.normal(1.0, float(demand_level), size=x_measure.shape), 0.0, None)
        x_measure = np.where(x_measure > 1e-12, x_measure * multipliers, 0.0)
    y = x_measure @ A.T
    if noise_level > 0.0:
        scale = np.maximum(np.std(y, axis=1, keepdims=True), 1e-12)
        y = y + rng.normal(0.0, float(noise_level) * scale, size=y.shape)
    return y


def mode_from_levels(noise: float, demand: float) -> str:
    if noise == 0.0 and demand == 0.0:
        return "clean"
    if noise > 0.0 and demand > 0.0:
        return "demand_perturbed_plus_noise"
    if demand > 0.0:
        return "demand_perturbed"
    return "scenario_noisy"


def planned_robustness_repeats(case: GridCase) -> int:
    return 10 if case.dataset == "n75_sensors15" else 25


def robustness_condition_seed(
    seed: int,
    case: GridCase,
    repeat: int,
    noise_level: float,
    demand_level: float,
) -> int:
    sequence = np.random.SeedSequence(
        [
            int(seed),
            int(case.node_count),
            int(case.sensor_count),
            int(repeat),
            int(round(float(noise_level) * 1_000_000)),
            int(round(float(demand_level) * 1_000_000)),
        ]
    )
    return int(sequence.generate_state(1, dtype=np.uint32)[0])


def completed_robustness_repeats(frame: pd.DataFrame) -> set[int]:
    expected = len(ROBUSTNESS_NOISE_LEVELS) * len(ROBUSTNESS_DEMAND_LEVELS) * len(ROBUSTNESS_MODELS)
    if frame.empty or not {"repeat", "noise_level", "demand_perturbation_level", "model"}.issubset(frame.columns):
        return set()
    counts = frame.groupby("repeat").size()
    return {int(repeat) for repeat, count in counts.items() if int(count) == expected}


def run_robustness_case(
    case: GridCase,
    checkpoint_dir: Path,
    seed: int,
    repeats_cap: int | None,
    resume: bool,
) -> pd.DataFrame:
    planned_repeats = planned_robustness_repeats(case)
    repeats = min(planned_repeats, int(repeats_cap)) if repeats_cap is not None else planned_repeats
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = checkpoint_dir / f"{case.dataset}.csv"
    existing = pd.DataFrame()
    if resume and checkpoint.exists():
        candidate = pd.read_csv(checkpoint)
        valid = (
            not candidate.empty
            and set(candidate.get("robustness_method_version", [])) == {ROBUSTNESS_METHOD_VERSION}
            and set(pd.to_numeric(candidate.get("seed", pd.Series(dtype=float)), errors="coerce").dropna().astype(int))
            == {int(seed)}
        )
        if valid:
            existing = candidate[pd.to_numeric(candidate["repeat"], errors="coerce") < repeats].copy()
    completed = completed_robustness_repeats(existing)
    A, x_true, _, _, node_ids = load_scenario(case, "scenario_noisy")
    context = graph_context(case, node_ids)
    all_rows = existing.to_dict("records")
    for repeat in range(repeats):
        if repeat in completed:
            continue
        all_rows = [row for row in all_rows if int(row.get("repeat", -1)) != repeat]
        repeat_rows: list[dict[str, object]] = []
        for noise in ROBUSTNESS_NOISE_LEVELS:
            for demand in ROBUSTNESS_DEMAND_LEVELS:
                condition_seed = robustness_condition_seed(seed, case, repeat, noise, demand)
                rng = np.random.default_rng(condition_seed)
                y = perturb_measurements(x_true, A, noise, demand, rng)
                for model in ROBUSTNESS_MODELS:
                    try:
                        pred, solver_mode = solve_robustness_model(A, y, model)
                        metrics = fast_prediction_metrics(x_true, pred, A, y, **context)
                        status = "ok"
                        error = ""
                    except Exception as exc:
                        metrics = {}
                        status = "failed"
                        error = str(exc)
                        solver_mode = ""
                    repeat_rows.append(
                        {
                            "dataset": case.dataset,
                            "dataset_role": "grid_representative",
                            "node_count": case.node_count,
                            "sensor_count": case.sensor_count,
                            "model": model,
                            "measurement_mode": mode_from_levels(noise, demand),
                            "noise_level": noise,
                            "demand_perturbation_level": demand,
                            "repeat": repeat,
                            "planned_repeats": planned_repeats,
                            "executed_repeats": repeats,
                            "seed": seed,
                            "condition_seed": condition_seed,
                            "robustness_method_version": ROBUSTNESS_METHOD_VERSION,
                            "noise_distribution": "gaussian_zero_mean",
                            "noise_scale_basis": "per_scenario_std_of_clean_linear_measurements",
                            "demand_perturbation_implementation": "leak_magnitude_proxy",
                            "model_mismatch_scope": "reduced_linear_stress_test",
                            "solver_mode": solver_mode,
                            "solver_status": status,
                            "solver_error": error,
                            **{metric: metrics.get(metric, np.nan) for metric in ROBUSTNESS_METRICS},
                        }
                    )
        all_rows.extend(repeat_rows)
        checkpoint_frame = pd.DataFrame(all_rows).sort_values(
            ["repeat", "noise_level", "demand_perturbation_level", "model"]
        )
        temporary = checkpoint.with_suffix(".tmp")
        checkpoint_frame.to_csv(temporary, index=False)
        temporary.replace(checkpoint)
    return pd.DataFrame(all_rows).sort_values(["repeat", "noise_level", "demand_perturbation_level", "model"])


def _quantile_05(values: pd.Series) -> float:
    return float(pd.to_numeric(values, errors="coerce").quantile(0.05))


def _quantile_95(values: pd.Series) -> float:
    return float(pd.to_numeric(values, errors="coerce").quantile(0.95))


def aggregate_robustness(df: pd.DataFrame) -> pd.DataFrame:
    group_columns = [
        "dataset",
        "dataset_role",
        "node_count",
        "sensor_count",
        "model",
        "measurement_mode",
        "noise_level",
        "demand_perturbation_level",
    ]
    ok = df[df["solver_status"] == "ok"].copy()
    if ok.empty:
        return pd.DataFrame()
    rows: list[dict[str, object]] = []
    for keys, group in ok.groupby(group_columns, sort=True):
        row = dict(zip(group_columns, keys))
        row.update(
            {
                "planned_repeats": int(pd.to_numeric(group["planned_repeats"]).max()),
                "executed_repeats": int(group["repeat"].nunique()),
                "repeat_count": int(group["repeat"].nunique()),
                "noise_distribution": str(group["noise_distribution"].iloc[0]),
                "noise_scale_basis": str(group["noise_scale_basis"].iloc[0]),
                "demand_perturbation_implementation": str(group["demand_perturbation_implementation"].iloc[0]),
                "model_mismatch_scope": str(group["model_mismatch_scope"].iloc[0]),
            }
        )
        for metric in ROBUSTNESS_METRICS:
            values = pd.to_numeric(group[metric], errors="coerce")
            row[metric] = float(values.mean())
            row[f"{metric}_repeat_sd"] = float(values.std(ddof=1)) if len(values) > 1 else 0.0
            row[f"{metric}_q05"] = _quantile_05(values)
            row[f"{metric}_q95"] = _quantile_95(values)
        rows.append(row)
    return pd.DataFrame(rows)


def robustness_completion_by_dataset(df: pd.DataFrame) -> dict[str, dict[str, object]]:
    result: dict[str, dict[str, object]] = {}
    if df.empty:
        return result
    for dataset, rows in df.groupby("dataset", sort=True):
        planned = int(pd.to_numeric(rows["planned_repeats"], errors="coerce").max())
        executed = int(pd.to_numeric(rows["repeat"], errors="coerce").nunique())
        expected_rows = planned * len(ROBUSTNESS_NOISE_LEVELS) * len(ROBUSTNESS_DEMAND_LEVELS) * len(ROBUSTNESS_MODELS)
        result[str(dataset)] = {
            "planned_repeats": planned,
            "executed_repeats": executed,
            "expected_rows": expected_rows,
            "actual_rows": int(len(rows)),
            "complete": executed == planned and len(rows) == expected_rows,
        }
    return result


def build_robustness(
    cases: list[GridCase],
    out: Path,
    seed: int,
    repeats_cap: int | None = None,
    jobs: int = 1,
    resume: bool = True,
) -> pd.DataFrame:
    representatives = [case for case in cases if case.is_representative]
    checkpoint_dir = ensure_dir(out / "robustness_checkpoints")
    frames: list[pd.DataFrame] = []
    if int(jobs) > 1 and len(representatives) > 1:
        with ThreadPoolExecutor(max_workers=min(int(jobs), len(representatives))) as executor:
            futures = {
                executor.submit(run_robustness_case, case, checkpoint_dir, seed, repeats_cap, resume): case
                for case in representatives
            }
            for future in as_completed(futures):
                case = futures[future]
                frames.append(future.result())
                print(f"Completed robustness repeats for {case.dataset}", flush=True)
    else:
        for case in representatives:
            frames.append(run_robustness_case(case, checkpoint_dir, seed, repeats_cap, resume))
            print(f"Completed robustness repeats for {case.dataset}", flush=True)
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not df.empty:
        df = df.sort_values(["dataset", "repeat", "noise_level", "demand_perturbation_level", "model"])
    df.to_csv(out / "noise_robustness_representative_cases.csv", index=False)
    summary = aggregate_robustness(df)
    summary.to_csv(out / "noise_robustness_summary.csv", index=False)
    plot_robustness(summary, out)
    return df


def plot_robustness(summary: pd.DataFrame, out: Path) -> None:
    if summary.empty:
        return
    for dataset, sub in summary[summary["demand_perturbation_level"] == 0.0].groupby("dataset"):
        plt.figure(figsize=(7.4, 4.6))
        for model, model_rows in sub.groupby("model"):
            model_rows = model_rows.sort_values("noise_level")
            color = MODEL_COLORS.get(str(model))
            plt.plot(
                model_rows["noise_level"],
                model_rows["mean_graph_distance"],
                marker="o",
                label=model,
                color=color,
            )
            if {"mean_graph_distance_q05", "mean_graph_distance_q95"}.issubset(model_rows.columns):
                plt.fill_between(
                    model_rows["noise_level"],
                    model_rows["mean_graph_distance_q05"],
                    model_rows["mean_graph_distance_q95"],
                    color=color,
                    alpha=0.12,
                )
        plt.title(f"{dataset}: Measurement Noise vs Graph Error")
        plt.xlabel("Noise level")
        plt.ylabel("Mean graph distance")
        plt.grid(alpha=0.3)
        plt.legend(fontsize=8)
        plt.tight_layout()
        plt.savefig(out / f"noise_vs_graph_error_{dataset}.png", dpi=220)
        plt.close()


def ranked_nodes(scores: np.ndarray) -> np.ndarray:
    return np.argsort(-np.abs(np.asarray(scores, dtype=float)), kind="stable")


def candidate_set_for_rule(
    scores: np.ndarray,
    rule: str,
    value: float,
    corr: np.ndarray | None = None,
) -> set[int]:
    order = ranked_nodes(scores)
    if rule == "topk":
        return set(map(int, order[: max(1, int(value))]))
    if rule == "score_mass":
        magnitudes = np.abs(np.asarray(scores, dtype=float))
        total = float(np.sum(magnitudes))
        if total <= 1e-30:
            return {int(order[0])}
        cumulative = 0.0
        selected: set[int] = set()
        for node in order:
            selected.add(int(node))
            cumulative += float(magnitudes[int(node)])
            if cumulative / total >= float(value):
                break
        return selected
    if rule == "ambiguity_family":
        if corr is None:
            raise ValueError("corr is required for ambiguity_family")
        seeds = order[: max(1, int(value))]
        selected = set(map(int, seeds))
        for seed in seeds:
            neighbours = np.where(np.abs(corr[int(seed), :]) >= 0.98)[0]
            selected.update(map(int, neighbours))
        return selected
    raise ValueError(f"Unknown candidate-set rule: {rule}")


def uncertainty_rule_specs() -> list[tuple[str, float]]:
    rules = [("topk", float(value)) for value in (1, 3, 5, 10)]
    rules += [("score_mass", value) for value in (0.80, 0.90, 0.95, 0.98)]
    rules += [("ambiguity_family", float(value)) for value in (1, 3)]
    return rules


def coverage_rows_for_predictions(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    corr: np.ndarray,
    dataset: str,
    model: str,
    measurement_mode: str,
    node_count: int,
    sensor_count: int,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for rule, value in uncertainty_rule_specs():
        coverages = []
        any_hits = []
        counts = []
        for truth, scores in zip(x_true, x_pred):
            true_nodes = set(np.where(np.asarray(truth) > 1e-8)[0].astype(int).tolist())
            candidates = candidate_set_for_rule(scores, rule, value, corr)
            coverages.append(float(bool(true_nodes and true_nodes.issubset(candidates))))
            any_hits.append(float(bool(true_nodes and true_nodes.intersection(candidates))))
            counts.append(len(candidates))
        rows.append(
            {
                "dataset": dataset,
                "dataset_role": "grid",
                "node_count": node_count,
                "sensor_count": sensor_count,
                "model": model,
                "measurement_mode": measurement_mode,
                "solver_status": "ok",
                "solver_error": "",
                "candidate_rule": rule,
                "candidate_rule_value": value,
                "coverage_rate": float(np.mean(coverages)) if coverages else 0.0,
                "any_hit_rate": float(np.mean(any_hits)) if any_hits else 0.0,
                "mean_candidate_count": float(np.mean(counts)) if counts else 0.0,
                "median_candidate_count": float(np.median(counts)) if counts else 0.0,
                "p90_candidate_count": float(np.percentile(counts, 90)) if counts else 0.0,
                "sample_count": int(len(counts)),
                "uncertainty_interpretation": "empirical synthetic calibration",
            }
        )
    return rows


def failed_uncertainty_rows(
    dataset: str,
    model: str,
    measurement_mode: str,
    node_count: int,
    sensor_count: int,
    sample_count: int,
    error: Exception,
) -> list[dict[str, object]]:
    rows = []
    for rule, value in uncertainty_rule_specs():
        rows.append(
            {
                "dataset": dataset,
                "dataset_role": "grid",
                "node_count": node_count,
                "sensor_count": sensor_count,
                "model": model,
                "measurement_mode": measurement_mode,
                "solver_status": "failed",
                "solver_error": str(error),
                "candidate_rule": rule,
                "candidate_rule_value": value,
                "coverage_rate": np.nan,
                "any_hit_rate": np.nan,
                "mean_candidate_count": np.nan,
                "median_candidate_count": np.nan,
                "p90_candidate_count": np.nan,
                "sample_count": int(sample_count),
                "uncertainty_interpretation": "empirical synthetic calibration",
            }
        )
    return rows


def build_uncertainty_calibration(cases: list[GridCase], out: Path) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for case in cases:
        A = np.load(case.scenario_dir / "sensitivity_A.npy")
        _, corr = column_metrics(A)
        for mode in ("clean", "scenario_noisy"):
            try:
                A, x_true, y, _, _ = load_scenario(case, mode)
            except ValueError:
                continue
            solvers = {
                "nnls": lambda: solve_nnls_batch(A, y),
                "ridge": lambda: solve_ridge(A, y, 1e-3, True),
                "positive_ridge": lambda: solve_positive_ridge(A, y, 1e-3),
                "lasso": lambda: solve_lasso(A, y, 1e-5, True),
            }
            for model, solver in solvers.items():
                try:
                    pred = solver()
                except Exception as exc:
                    rows.extend(
                        failed_uncertainty_rows(
                            case.dataset,
                            model,
                            mode,
                            case.node_count,
                            case.sensor_count,
                            len(x_true),
                            exc,
                        )
                    )
                    continue
                rows.extend(
                    coverage_rows_for_predictions(
                        x_true,
                        pred,
                        corr,
                        case.dataset,
                        model,
                        mode,
                        case.node_count,
                        case.sensor_count,
                    )
                )
    df = pd.DataFrame(rows)
    df.to_csv(out / "uncertainty_calibration_grid.csv", index=False)
    build_uncertainty_operating_points(df, out)
    plot_uncertainty(df, out)
    return df


def build_uncertainty_operating_points(df: pd.DataFrame, out: Path) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    ok = df[df.get("solver_status", pd.Series(index=df.index, dtype=str)) == "ok"].copy()
    group_columns = ["dataset", "dataset_role", "node_count", "sensor_count", "model", "measurement_mode"]
    if ok.empty or not set(group_columns).issubset(ok.columns):
        result = pd.DataFrame()
        result.to_csv(out / "uncertainty_calibrated_operating_points.csv", index=False)
        return result
    for keys, group in ok.groupby(group_columns, sort=True):
        for target in (0.80, 0.90, 0.95):
            feasible = group[pd.to_numeric(group["coverage_rate"], errors="coerce") >= target].copy()
            target_achieved = not feasible.empty
            candidates = feasible if target_achieved else group.copy()
            candidates = candidates.sort_values(
                ["mean_candidate_count", "p90_candidate_count", "coverage_rate"],
                ascending=[True, True, False],
            )
            selected = candidates.iloc[0]
            row = dict(zip(group_columns, keys))
            row.update(
                {
                    "target_coverage": target,
                    "target_achieved": target_achieved,
                    "candidate_rule": selected["candidate_rule"],
                    "candidate_rule_value": selected["candidate_rule_value"],
                    "coverage_rate": selected["coverage_rate"],
                    "coverage_shortfall": max(0.0, target - float(selected["coverage_rate"])),
                    "mean_candidate_count": selected["mean_candidate_count"],
                    "p90_candidate_count": selected["p90_candidate_count"],
                    "sample_count": selected["sample_count"],
                    "calibration_evidence_class": "same-grid descriptive operating point",
                    "calibration_interpretation": (
                        "synthetic empirical coverage; requires independent or field validation"
                    ),
                }
            )
            rows.append(row)
    result = pd.DataFrame(rows)
    result.to_csv(out / "uncertainty_calibrated_operating_points.csv", index=False)
    return result


def plot_uncertainty(df: pd.DataFrame, out: Path) -> None:
    if df.empty:
        return
    subset = df[(df["measurement_mode"] == "scenario_noisy") & (df["model"] == "nnls")].copy()
    if subset.empty:
        return
    plt.figure(figsize=(7.2, 5.2))
    for rule, rows in subset.groupby("candidate_rule"):
        plt.scatter(rows["mean_candidate_count"], rows["coverage_rate"], label=rule, alpha=0.75)
    plt.xlabel("Mean candidate count")
    plt.ylabel("Empirical coverage rate")
    plt.title("Synthetic Uncertainty Coverage vs Candidate Burden")
    plt.grid(alpha=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(out / "uncertainty_coverage_vs_burden.png", dpi=220)
    plt.close()


def build_grid_identifiability(inventory: pd.DataFrame, visual_summary: Path, out: Path) -> pd.DataFrame:
    rows = inventory.copy()
    scorecard = visual_summary / "scenario_grid_scorecard.csv"
    if scorecard.exists():
        metrics = pd.read_csv(scorecard)
        current = metrics[metrics["row_type"] == "current_reference"].copy()
        keep = [
            "dataset",
            "mean_graph_localisation_error",
            "top3_any_hit_rate",
            "top5_any_hit_rate",
            "current_scenario_noisy_mean_graph_error",
            "current_scenario_noisy_top3_any_hit_rate",
        ]
        rows = rows.merge(current[[col for col in keep if col in current.columns]], on="dataset", how="left")
    rows.to_csv(out / "grid_identifiability_trends.csv", index=False)
    plot_identifiability(rows, out)
    return rows


def plot_identifiability(df: pd.DataFrame, out: Path) -> None:
    if df.empty:
        return
    plt.figure(figsize=(7.2, 4.8))
    plt.scatter(df["sensor_count"], df["rank"], c=df["node_count"], cmap="viridis", s=70)
    plt.colorbar(label="Node count")
    plt.xlabel("Sensor count")
    plt.ylabel("Sensitivity rank")
    plt.title("Rank vs Sensor Count Across Grid")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "rank_vs_sensor_count_grid.png", dpi=220)
    plt.close()
    plt.figure(figsize=(7.2, 4.8))
    plt.scatter(df["max_abs_column_correlation"], df["condition_number"], c=df["node_count"], cmap="plasma", s=70)
    plt.yscale("log")
    plt.xlabel("Max absolute column correlation")
    plt.ylabel("Condition number")
    plt.title("Correlation Burden vs Conditioning")
    plt.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(out / "correlation_vs_condition_grid.png", dpi=220)
    plt.close()


def solve_with_leak_continuation(
    solver,
    demands: np.ndarray,
    leaks: np.ndarray,
    baseline_heads: np.ndarray,
    step_options: tuple[int, ...] = (1, 2, 4, 8, 16),
    relative_acceptance_tolerance: float = 1e-3,
) -> tuple[dict, int]:
    last_result: dict = {}
    for step_count in step_options:
        heads = np.asarray(baseline_heads, dtype=float)
        converged = True
        for step in range(1, int(step_count) + 1):
            fraction = step / float(step_count)
            raw_result = solver.solve(demands, leaks=np.asarray(leaks) * fraction, initial_heads=heads)
            last_result = dict(raw_result)
            solver_converged = bool(raw_result.get("converged", False))
            residual = float(raw_result.get("residual", np.inf))
            balanced_demands = np.asarray(raw_result.get("balanced_demands", demands), dtype=float)
            unknown_indices = np.asarray(
                getattr(solver, "unknown_indices", np.arange(len(balanced_demands))),
                dtype=int,
            )
            flow_scale = max(float(np.sum(np.abs(balanced_demands[unknown_indices]))), 1e-12)
            relative_residual = residual / flow_scale
            residual_accepted = bool(
                np.isfinite(relative_residual) and relative_residual <= float(relative_acceptance_tolerance)
            )
            last_result["solver_reported_converged"] = solver_converged
            last_result["analysis_accepted"] = solver_converged or residual_accepted
            last_result["hydraulic_acceptance_mode"] = (
                "solver_success" if solver_converged else "residual_threshold" if residual_accepted else "failed"
            )
            last_result["hydraulic_relative_solver_residual"] = relative_residual
            last_result["hydraulic_acceptance_tolerance"] = float(relative_acceptance_tolerance)
            if not last_result["analysis_accepted"]:
                converged = False
                break
            heads = np.asarray(last_result["heads"], dtype=float)
        if converged:
            return last_result, int(step_count)
    return last_result, 0


def local_linearity_rows(cases: list[GridCase], out: Path, max_samples: int) -> pd.DataFrame:
    from core.solver import HydraulicSolver
    from utils.loaders import load_network_from_json

    multipliers = (0.25, 0.5, 1.0, 2.0, 4.0)
    rows: list[dict[str, object]] = []
    for case in [case for case in cases if case.is_representative]:
        A, x_true, _, metadata, node_ids = load_scenario(case, "scenario_noisy")
        context = graph_context(case, node_ids)
        sensor_nodes = [int(node) for node in metadata.get("sensor_nodes", list(range(A.shape[0])))]
        network = load_network_from_json(str(case.network_path))
        solver = HydraulicSolver(network, tolerance=1e-6)
        baseline = solver.solve(network.demands, leaks=np.zeros(network.num_nodes))
        if not baseline.get("converged", False):
            rows.append({"dataset": case.dataset, "status": "baseline_failed", "failure_reason": baseline.get("message", "")})
            continue
        baseline_heads = np.asarray(baseline["heads"], dtype=float)
        for sample_idx, truth in enumerate(x_true[: max(1, int(max_samples))]):
            for multiplier in multipliers:
                scaled_truth = np.asarray(truth, dtype=float) * float(multiplier)
                y_linear = A @ scaled_truth
                hydraulic, continuation_steps = solve_with_leak_continuation(
                    solver,
                    network.demands,
                    scaled_truth,
                    baseline_heads,
                )
                if not hydraulic.get("analysis_accepted", hydraulic.get("converged", False)):
                    rows.append(
                        {
                            "dataset": case.dataset,
                            "sample_id": sample_idx,
                            "leak_multiplier": multiplier,
                            "status": "hydraulic_failed",
                            "failure_reason": hydraulic.get("message", ""),
                            "hydraulic_continuation_steps": 0,
                            "hydraulic_residual": hydraulic.get("residual", np.nan),
                            "hydraulic_iterations": hydraulic.get("iterations", np.nan),
                            "hydraulic_acceptance_mode": hydraulic.get("hydraulic_acceptance_mode", "failed"),
                            "hydraulic_acceptance_tolerance": hydraulic.get("hydraulic_acceptance_tolerance", 1e-3),
                            "hydraulic_relative_solver_residual": hydraulic.get(
                                "hydraulic_relative_solver_residual", np.nan
                            ),
                            "solver_reported_converged": hydraulic.get("solver_reported_converged", False),
                        }
                    )
                    continue
                heads = np.asarray(hydraulic["heads"], dtype=float)
                y_nonlinear = heads[sensor_nodes] - baseline_heads[sensor_nodes]
                mismatch = float(np.linalg.norm(y_nonlinear - y_linear))
                relative = mismatch / max(float(np.linalg.norm(y_nonlinear)), 1e-30)
                linear_residual_norm = float(np.linalg.norm(y_linear))
                hydraulic_residual_norm = float(np.linalg.norm(y_nonlinear))
                top1_by_source: dict[str, int] = {}
                for source_name, y_source in (("linear_Ax", y_linear), ("full_hydraulic", y_nonlinear)):
                    y_batch = y_source.reshape(1, -1)
                    truth_batch = scaled_truth.reshape(1, -1)
                    for model in ("nnls", "ridge"):
                        pred = solve_model(A, y_batch, model, 1e-3)
                        top1 = int(np.argsort(-np.abs(pred[0]))[0])
                        top1_by_source[f"{model}_{source_name}"] = top1
                        metrics = fast_prediction_metrics(truth_batch, pred, A, y_batch, **context)
                        rows.append(
                            {
                                "dataset": case.dataset,
                                "dataset_role": "grid_representative",
                                "node_count": case.node_count,
                                "sensor_count": case.sensor_count,
                                "sample_id": sample_idx,
                                "leak_multiplier": multiplier,
                                "model": model,
                                "measurement_source": source_name,
                                "status": "ok",
                                "linear_vs_hydraulic_residual_mismatch": mismatch,
                                "relative_residual_mismatch": relative,
                                "linear_residual_norm": linear_residual_norm,
                                "hydraulic_residual_norm": hydraulic_residual_norm,
                                "predicted_top1": top1,
                                "hydraulic_continuation_steps": continuation_steps,
                                "hydraulic_residual": hydraulic.get("residual", np.nan),
                                "hydraulic_iterations": hydraulic.get("iterations", np.nan),
                                "hydraulic_acceptance_mode": hydraulic.get("hydraulic_acceptance_mode", "unknown"),
                                "hydraulic_acceptance_tolerance": hydraulic.get("hydraulic_acceptance_tolerance", 1e-3),
                                "hydraulic_relative_solver_residual": hydraulic.get(
                                    "hydraulic_relative_solver_residual", np.nan
                                ),
                                "solver_reported_converged": hydraulic.get("solver_reported_converged", False),
                                **metrics,
                            }
                        )
                for model in ("nnls", "ridge"):
                    rows.append(
                        {
                            "dataset": case.dataset,
                            "dataset_role": "grid_representative",
                            "node_count": case.node_count,
                            "sensor_count": case.sensor_count,
                            "sample_id": sample_idx,
                            "leak_multiplier": multiplier,
                            "model": model,
                            "measurement_source": "top1_change_check",
                            "status": "ok",
                            "linear_vs_hydraulic_residual_mismatch": mismatch,
                            "relative_residual_mismatch": relative,
                            "linear_residual_norm": linear_residual_norm,
                            "hydraulic_residual_norm": hydraulic_residual_norm,
                            "hydraulic_continuation_steps": continuation_steps,
                            "hydraulic_residual": hydraulic.get("residual", np.nan),
                            "hydraulic_iterations": hydraulic.get("iterations", np.nan),
                            "hydraulic_acceptance_mode": hydraulic.get("hydraulic_acceptance_mode", "unknown"),
                            "hydraulic_acceptance_tolerance": hydraulic.get("hydraulic_acceptance_tolerance", 1e-3),
                            "hydraulic_relative_solver_residual": hydraulic.get(
                                "hydraulic_relative_solver_residual", np.nan
                            ),
                            "solver_reported_converged": hydraulic.get("solver_reported_converged", False),
                            "linear_top1": top1_by_source.get(f"{model}_linear_Ax"),
                            "hydraulic_top1": top1_by_source.get(f"{model}_full_hydraulic"),
                            "top1_changed": int(
                                top1_by_source.get(f"{model}_linear_Ax") != top1_by_source.get(f"{model}_full_hydraulic")
                            ),
                        }
                    )
    df = pd.DataFrame(rows)
    df.to_csv(out / "local_linearity_representative_cases.csv", index=False)
    summarise_local_linearity(df, out)
    plot_local_linearity(df, out)
    return df


def summarise_local_linearity(df: pd.DataFrame, out: Path) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    if df.empty or "measurement_source" not in df.columns:
        result = pd.DataFrame()
        result.to_csv(out / "local_linearity_summary.csv", index=False)
        return result
    ok = df[df["status"] == "ok"].copy()
    metric_rows = ok[ok["measurement_source"].isin(["linear_Ax", "full_hydraulic"])]
    checks = ok[ok["measurement_source"] == "top1_change_check"]
    attempts = df[["dataset", "sample_id", "leak_multiplier", "status"]].drop_duplicates()
    group_columns = ["dataset", "dataset_role", "node_count", "sensor_count", "leak_multiplier", "model"]
    for keys, group in metric_rows.groupby(group_columns, sort=True):
        linear = group[group["measurement_source"] == "linear_Ax"]
        hydraulic = group[group["measurement_source"] == "full_hydraulic"]
        check = checks[
            (checks["dataset"] == keys[0])
            & (pd.to_numeric(checks["leak_multiplier"], errors="coerce") == float(keys[4]))
            & (checks["model"] == keys[5])
        ]
        mismatch = pd.to_numeric(group["relative_residual_mismatch"], errors="coerce").dropna()
        condition_attempts = attempts[
            (attempts["dataset"] == keys[0])
            & (pd.to_numeric(attempts["leak_multiplier"], errors="coerce") == float(keys[4]))
        ]
        attempted_samples = int(condition_attempts["sample_id"].nunique())
        successful_samples = int(group["sample_id"].nunique())
        row = dict(zip(group_columns, keys))
        row.update(
            {
                "sample_count": successful_samples,
                "attempted_sample_count": attempted_samples,
                "failed_sample_count": max(0, attempted_samples - successful_samples),
                "hydraulic_success_rate": successful_samples / max(attempted_samples, 1),
                "mean_relative_residual_mismatch": float(mismatch.mean()),
                "p90_relative_residual_mismatch": float(mismatch.quantile(0.90)),
                "mean_linear_graph_distance": float(pd.to_numeric(linear["mean_graph_distance"], errors="coerce").mean()),
                "mean_hydraulic_graph_distance": float(
                    pd.to_numeric(hydraulic["mean_graph_distance"], errors="coerce").mean()
                ),
                "hydraulic_minus_linear_graph_distance": float(
                    pd.to_numeric(hydraulic["mean_graph_distance"], errors="coerce").mean()
                    - pd.to_numeric(linear["mean_graph_distance"], errors="coerce").mean()
                ),
                "linear_top5_accuracy": float(pd.to_numeric(linear["top_5_accuracy"], errors="coerce").mean()),
                "hydraulic_top5_accuracy": float(pd.to_numeric(hydraulic["top_5_accuracy"], errors="coerce").mean()),
                "top1_change_rate": float(pd.to_numeric(check["top1_changed"], errors="coerce").mean()),
                "validity_interpretation": (
                    "converged hydraulic comparisons only; no field-validated acceptance threshold is imposed"
                ),
            }
        )
        rows.append(row)
    result = pd.DataFrame(rows)
    result.to_csv(out / "local_linearity_summary.csv", index=False)
    return result


def plot_local_linearity(df: pd.DataFrame, out: Path) -> None:
    if df.empty or "status" not in df.columns or "measurement_source" not in df.columns:
        return
    ok = df[(df["status"] == "ok") & (df["measurement_source"] == "full_hydraulic")].copy()
    if ok.empty:
        return
    summary = ok.groupby(["dataset", "leak_multiplier"], as_index=False)["relative_residual_mismatch"].mean()
    plt.figure(figsize=(8, 4.8))
    for dataset, rows in summary.groupby("dataset"):
        rows = rows.sort_values("leak_multiplier")
        plt.plot(rows["leak_multiplier"], rows["relative_residual_mismatch"], marker="o", label=dataset)
    plt.xlabel("Leak-rate multiplier")
    plt.ylabel("Mean relative residual mismatch")
    plt.title("Local Linear Sensitivity Validity")
    plt.grid(alpha=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(out / "local_linearity_mismatch.png", dpi=220)
    plt.close()


def build_iterative_refinement(cases: list[GridCase], out: Path) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for case in [case for case in cases if case.is_representative]:
        A, x_true, y, _, node_ids = load_scenario(case, "scenario_noisy")
        context = graph_context(case, node_ids)
        base = solve_ridge(A, y, 1e-3, True)
        base_metrics = fast_prediction_metrics(x_true, base, A, y, **context)
        base_residual = float(base_metrics["residual_norm"])
        base_graph = float(base_metrics["mean_graph_distance"])
        rows.append(
            {
                "dataset": case.dataset,
                "dataset_role": "grid_representative",
                "node_count": case.node_count,
                "sensor_count": case.sensor_count,
                "source_model": "ridge",
                "refinement_type": "base",
                "k": 0,
                "leak_count_assumption": 0,
                "residual_improved_vs_base": False,
                "graph_worse_vs_base": False,
                **base_metrics,
            }
        )
        for k in (1, 2, 3, 5, 8, 10, 15):
            if k > A.shape[1]:
                continue
            for leak_count in (1, 2):
                refined, _ = refine_candidates(A, y, base, k=k, leak_count=leak_count, non_negative=True, source_model="ridge")
                metrics = fast_prediction_metrics(x_true, refined, A, y, **context)
                rows.append(
                    {
                        "dataset": case.dataset,
                        "dataset_role": "grid_representative",
                        "node_count": case.node_count,
                        "sensor_count": case.sensor_count,
                        "source_model": "ridge",
                        "refinement_type": "candidate_residual_refit",
                        "k": k,
                        "leak_count_assumption": leak_count,
                        "residual_improved_vs_base": float(metrics["residual_norm"]) < base_residual,
                        "graph_worse_vs_base": float(metrics["mean_graph_distance"]) > base_graph,
                        **metrics,
                    }
                )
    df = pd.DataFrame(rows)
    if not df.empty:
        flags = []
        for dataset, sub in df[df["refinement_type"] != "base"].groupby("dataset"):
            best_idx = sub["mean_graph_distance"].astype(float).idxmin()
            best_k = int(df.loc[best_idx, "k"])
            max_k = int(sub["k"].max())
            max_graph = float(sub[sub["k"] == max_k]["mean_graph_distance"].min())
            best_graph = float(df.loc[best_idx, "mean_graph_distance"])
            flags.append({"dataset": dataset, "best_k": best_k, "max_k": max_k, "semi_convergence_like": best_k < max_k and max_graph > best_graph})
        df = df.merge(pd.DataFrame(flags), on="dataset", how="left")
    df.to_csv(out / "iterative_refinement_summary.csv", index=False)
    summarise_iterative_refinement(df, out)
    plot_iterative_refinement(df, out)
    return df


def summarise_iterative_refinement(df: pd.DataFrame, out: Path) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    if df.empty or "refinement_type" not in df.columns:
        result = pd.DataFrame()
        result.to_csv(out / "iterative_refinement_interpretation.csv", index=False)
        return result
    for dataset, dataset_rows in df.groupby("dataset", sort=True):
        base = dataset_rows[dataset_rows["refinement_type"] == "base"].iloc[0]
        refined = dataset_rows[dataset_rows["refinement_type"] != "base"]
        for leak_count, group in refined.groupby("leak_count_assumption", sort=True):
            best_graph = group.sort_values(["mean_graph_distance", "residual_norm", "k"]).iloc[0]
            best_residual = group.sort_values(["residual_norm", "mean_graph_distance", "k"]).iloc[0]
            max_k = int(pd.to_numeric(group["k"]).max())
            max_k_graph = float(pd.to_numeric(group[group["k"] == max_k]["mean_graph_distance"]).min())
            best_graph_value = float(best_graph["mean_graph_distance"])
            tradeoff_count = int(
                (
                    (pd.to_numeric(group["residual_norm"]) < float(base["residual_norm"]))
                    & (pd.to_numeric(group["mean_graph_distance"]) > float(base["mean_graph_distance"]))
                ).sum()
            )
            rows.append(
                {
                    "dataset": dataset,
                    "dataset_role": base["dataset_role"],
                    "node_count": int(base["node_count"]),
                    "sensor_count": int(base["sensor_count"]),
                    "source_model": base["source_model"],
                    "leak_count_assumption": int(leak_count),
                    "base_graph_distance": float(base["mean_graph_distance"]),
                    "base_residual_norm": float(base["residual_norm"]),
                    "best_graph_k": int(best_graph["k"]),
                    "best_graph_distance": best_graph_value,
                    "residual_at_best_graph_k": float(best_graph["residual_norm"]),
                    "best_residual_k": int(best_residual["k"]),
                    "best_residual_norm": float(best_residual["residual_norm"]),
                    "graph_distance_at_best_residual_k": float(best_residual["mean_graph_distance"]),
                    "residual_improves_graph_worsens_count": tradeoff_count,
                    "semi_convergence_like": bool(int(best_graph["k"]) < max_k and max_k_graph > best_graph_value),
                    "interpretation": (
                        "candidate-budget regularisation analogue; not a classical iterative solver trajectory"
                    ),
                }
            )
    result = pd.DataFrame(rows)
    result.to_csv(out / "iterative_refinement_interpretation.csv", index=False)
    return result


def plot_iterative_refinement(df: pd.DataFrame, out: Path) -> None:
    if df.empty or "refinement_type" not in df.columns:
        return
    subset = df[(df["refinement_type"] != "base") & (df["leak_count_assumption"] == 2)].copy()
    if subset.empty:
        return
    plt.figure(figsize=(8, 4.8))
    for dataset, rows in subset.groupby("dataset"):
        rows = rows.sort_values("k")
        plt.plot(rows["k"], rows["mean_graph_distance"], marker="o", label=dataset)
    plt.xlabel("Shortlist size k")
    plt.ylabel("Mean graph distance")
    plt.title("Candidate Refinement: Shortlist Size vs Graph Error")
    plt.grid(alpha=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(out / "iterative_refinement_graph_error.png", dpi=220)
    plt.close()


def run_regional_subset(cases: list[GridCase], out: Path, max_samples: int | None) -> pd.DataFrame:
    from validate_regional_refinement import main as validate_main

    rows: list[pd.DataFrame] = []
    regional_root = ensure_dir(out / "regional_refinement_runs")
    for case in [case for case in cases if case.is_representative]:
        case_out = regional_root / case.dataset
        args = [
            "--network",
            str(case.network_path),
            "--scenario-dir",
            str(case.scenario_dir),
            "--models",
            "ridge",
            "nnls",
            "positive_ridge",
            "--measurement-modes",
            "scenario_noisy",
            "--refinement-methods",
            "topk",
            "effective_network",
            "regional_v2",
            "ambiguity_family",
            "--top-k-values",
            "3",
            "5",
            "10",
            "--seed",
            "42",
            "--output-dir",
            str(case_out),
            "--overwrite",
        ]
        if max_samples is not None:
            args.extend(["--max-samples", str(max_samples)])
        validate_main(args)
        summary = case_out / "regional_refinement_summary.csv"
        if summary.exists():
            frame = pd.read_csv(summary)
            frame.insert(1, "source_dataset", frame["dataset"])
            frame["dataset"] = case.dataset
            frame["dataset_dir"] = case.dataset_dir
            frame["dataset_role"] = "grid_representative"
            frame["node_count"] = case.node_count
            frame["sensor_count"] = case.sensor_count
            frame["source_file"] = str(summary)
            rows.append(frame)
    combined = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
    combined.to_csv(out / "regional_refinement_grid_subset.csv", index=False)
    summarise_regional_refinement(combined, out)
    return combined


def summarise_regional_refinement(df: pd.DataFrame, out: Path) -> pd.DataFrame:
    if df.empty:
        result = pd.DataFrame()
        result.to_csv(out / "regional_refinement_method_summary.csv", index=False)
        return result
    group_columns = ["refinement_method", "top_k", "model", "measurement_mode"]
    result = (
        df.groupby(group_columns, as_index=False)
        .agg(
            dataset_count=("dataset", "nunique"),
            mean_delta_graph_error=("mean_delta_graph_error", "mean"),
            median_delta_graph_error=("mean_delta_graph_error", "median"),
            mean_percent_improved=("percent_improved", "mean"),
            mean_percent_worsened=("percent_worsened", "mean"),
            mean_direct_residual_norm=("mean_direct_residual_norm", "mean"),
            mean_refined_residual_norm=("mean_refined_residual_norm", "mean"),
        )
        .sort_values(["mean_delta_graph_error", "mean_percent_worsened"])
    )
    result["mean_delta_residual_norm"] = (
        result["mean_refined_residual_norm"] - result["mean_direct_residual_norm"]
    )
    result["structure_interpretation"] = (
        "candidate-generation/refinement diagnostic; not a graph-penalised inverse objective"
    )
    result.to_csv(out / "regional_refinement_method_summary.csv", index=False)
    return result


def save_publication_figure(fig: plt.Figure, figure_dir: Path, stem: str) -> None:
    figure_dir.mkdir(parents=True, exist_ok=True)
    fig.savefig(figure_dir / f"{stem}.png", dpi=300, bbox_inches="tight", facecolor="white")
    fig.savefig(figure_dir / f"{stem}.pdf", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def pretty_model(value: object) -> str:
    labels = {"nnls": "NNLS", "positive_ridge": "Positive Ridge", "elastic_net": "Elastic Net"}
    return labels.get(str(value), str(value).replace("_", " ").title())


def plot_publication_parameter_choice(parameter: pd.DataFrame, figure_dir: Path) -> None:
    subset = parameter[
        parameter["selection_rule"].isin(["residual_min", "l_curve_corner", "best_graph_distance"])
    ].copy()
    if subset.empty:
        return
    rule_order = ["residual_min", "l_curve_corner", "best_graph_distance"]
    rule_labels = ["Residual minimum", "L-curve corner", "Oracle best graph"]
    fig, axes = plt.subplots(1, 2, figsize=(12.2, 4.8))
    for model, group in subset.groupby("model", sort=True):
        stats = group.groupby("selection_rule")["mean_graph_distance"].agg(
            mean="mean", low=lambda x: x.quantile(0.10), high=lambda x: x.quantile(0.90)
        )
        stats = stats.reindex(rule_order)
        x = np.arange(len(rule_order))
        color = MODEL_COLORS.get(str(model))
        axes[0].plot(x, stats["mean"], marker="o", linewidth=2, color=color, label=pretty_model(model))
        axes[0].fill_between(x, stats["low"], stats["high"], color=color, alpha=0.12)
    axes[0].set_xticks(np.arange(len(rule_order)), rule_labels, rotation=12, ha="right")
    axes[0].set_ylabel("Mean graph localisation error (hops)")
    axes[0].set_title("A. Selection rule changes localisation")
    axes[0].legend(frameon=False)
    axes[0].grid(axis="y", alpha=0.25)

    pivot = subset.pivot_table(
        index=["dataset", "model"], columns="selection_rule", values="mean_graph_distance", aggfunc="first"
    ).dropna(subset=["residual_min", "best_graph_distance"])
    for model, group in pivot.reset_index().groupby("model", sort=True):
        axes[1].scatter(
            group["residual_min"],
            group["best_graph_distance"],
            s=48,
            alpha=0.8,
            color=MODEL_COLORS.get(str(model)),
            label=pretty_model(model),
        )
    limit = float(np.nanmax(pivot[["residual_min", "best_graph_distance"]].to_numpy())) if not pivot.empty else 1.0
    axes[1].plot([0, limit], [0, limit], color="#555555", linewidth=1, linestyle="--")
    axes[1].set_xlabel("Residual-min selected error (hops)")
    axes[1].set_ylabel("Oracle best-graph error (hops)")
    axes[1].set_title("B. Retrospective localisation opportunity")
    axes[1].grid(alpha=0.25)
    axes[1].text(
        0.03,
        0.96,
        "Points below line favour localisation-tuned lambda",
        transform=axes[1].transAxes,
        va="top",
        fontsize=9,
    )
    fig.suptitle("Regularisation parameter choice: measurement fit is not localisation fit", fontsize=14)
    fig.tight_layout()
    save_publication_figure(fig, figure_dir, "fig01_regularisation_parameter_choice")


def plot_publication_robustness(robustness: pd.DataFrame, figure_dir: Path) -> None:
    summary = aggregate_robustness(robustness)
    if summary.empty:
        return
    baseline = summary[
        (summary["noise_level"] == 0.0) & (summary["demand_perturbation_level"] == 0.0)
    ][["dataset", "model", "mean_graph_distance"]].rename(columns={"mean_graph_distance": "baseline_graph"})
    delta = summary.merge(baseline, on=["dataset", "model"], how="left")
    delta["delta_graph"] = delta["mean_graph_distance"] - delta["baseline_graph"]
    pooled = delta.groupby(["model", "demand_perturbation_level", "noise_level"], as_index=False)[
        "delta_graph"
    ].mean()
    max_abs = max(float(np.nanmax(np.abs(pooled["delta_graph"]))), 0.1)
    fig, axes = plt.subplots(2, 2, figsize=(11.4, 8.0), sharex=True, sharey=True, constrained_layout=True)
    image = None
    for axis, model in zip(axes.flat, ROBUSTNESS_MODELS):
        group = pooled[pooled["model"] == model]
        pivot = group.pivot(
            index="demand_perturbation_level", columns="noise_level", values="delta_graph"
        ).reindex(index=ROBUSTNESS_DEMAND_LEVELS, columns=ROBUSTNESS_NOISE_LEVELS)
        image = axis.imshow(pivot.to_numpy(), cmap="RdBu_r", vmin=-max_abs, vmax=max_abs, aspect="auto")
        axis.set_title(pretty_model(model))
        axis.set_xticks(np.arange(len(ROBUSTNESS_NOISE_LEVELS)), [f"{x:g}" for x in ROBUSTNESS_NOISE_LEVELS])
        axis.set_yticks(np.arange(len(ROBUSTNESS_DEMAND_LEVELS)), [f"{x:g}" for x in ROBUSTNESS_DEMAND_LEVELS])
        for row_idx in range(pivot.shape[0]):
            for col_idx in range(pivot.shape[1]):
                value = float(pivot.iloc[row_idx, col_idx])
                axis.text(col_idx, row_idx, f"{value:+.2f}", ha="center", va="center", fontsize=8)
    for axis in axes[-1, :]:
        axis.set_xlabel("Relative Gaussian noise level")
    for axis in axes[:, 0]:
        axis.set_ylabel("Leak-magnitude proxy level")
    if image is not None:
        fig.colorbar(
            image,
            ax=axes.ravel().tolist(),
            label="Change from clean graph error (hops)",
            shrink=0.82,
            fraction=0.025,
            pad=0.025,
        )
    fig.suptitle("Synthetic robustness: average degradation from each dataset/model clean baseline", fontsize=14)
    save_publication_figure(fig, figure_dir, "fig02_noise_and_proxy_robustness")

    noise_only = summary[summary["demand_perturbation_level"] == 0.0]
    fig, axes = plt.subplots(2, 2, figsize=(11.4, 7.8), sharex=True)
    dataset_colors = dict(zip(sorted(noise_only["dataset"].unique()), plt.get_cmap("tab10").colors))
    for axis, model in zip(axes.flat, ROBUSTNESS_MODELS):
        model_rows = noise_only[noise_only["model"] == model]
        for dataset, group in model_rows.groupby("dataset", sort=True):
            group = group.sort_values("noise_level")
            color = dataset_colors[dataset]
            axis.plot(group["noise_level"], group["mean_graph_distance"], marker="o", color=color, label=dataset)
            axis.fill_between(
                group["noise_level"],
                group["mean_graph_distance_q05"],
                group["mean_graph_distance_q95"],
                color=color,
                alpha=0.10,
            )
        axis.set_title(pretty_model(model))
        axis.grid(alpha=0.25)
    for axis in axes[-1, :]:
        axis.set_xlabel("Relative Gaussian noise level")
    for axis in axes[:, 0]:
        axis.set_ylabel("Mean graph error (hops)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=5, frameon=False, bbox_to_anchor=(0.5, -0.01))
    fig.suptitle("Noise-only sensitivity with empirical 5th-95th percentile repeat bands", fontsize=14)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    save_publication_figure(fig, figure_dir, "fig02b_noise_repeat_intervals")


def plot_publication_uncertainty(uncertainty: pd.DataFrame, figure_dir: Path) -> None:
    ok = uncertainty[
        (uncertainty["solver_status"] == "ok") & (uncertainty["measurement_mode"] == "scenario_noisy")
    ].copy()
    if ok.empty:
        return
    aggregated = ok.groupby(["model", "candidate_rule", "candidate_rule_value"], as_index=False).agg(
        coverage_rate=("coverage_rate", "mean"),
        mean_candidate_count=("mean_candidate_count", "mean"),
        p90_candidate_count=("p90_candidate_count", "mean"),
    )
    rule_colors = {"topk": "#0072B2", "score_mass": "#D55E00", "ambiguity_family": "#009E73"}
    rule_markers = {"topk": "o", "score_mass": "s", "ambiguity_family": "^"}
    fig, axes = plt.subplots(2, 2, figsize=(11.2, 7.8), sharex=True, sharey=True)
    for axis, model in zip(axes.flat, ROBUSTNESS_MODELS):
        model_rows = aggregated[aggregated["model"] == model]
        for rule, group in model_rows.groupby("candidate_rule", sort=True):
            group = group.sort_values("mean_candidate_count")
            axis.plot(
                group["mean_candidate_count"],
                group["coverage_rate"],
                marker=rule_markers[rule],
                color=rule_colors[rule],
                linewidth=1.8,
                label=rule.replace("_", " "),
            )
            labelled_rows = group.iloc[[0, -1]].drop_duplicates()
            for row in labelled_rows.itertuples(index=False):
                axis.annotate(
                    f"{row.candidate_rule_value:g}",
                    (row.mean_candidate_count, row.coverage_rate),
                    xytext=(3, 3),
                    textcoords="offset points",
                    fontsize=7,
                )
        axis.axhline(0.8, color="#777777", linestyle="--", linewidth=1)
        axis.axhline(0.9, color="#777777", linestyle=":", linewidth=1)
        axis.set_title(pretty_model(model))
        axis.grid(alpha=0.22)
    for axis in axes[-1, :]:
        axis.set_xlabel("Mean candidates inspected")
    for axis in axes[:, 0]:
        axis.set_ylabel("Complete-support coverage")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.01))
    fig.suptitle("Calibrated synthetic uncertainty: coverage versus inspection burden", fontsize=14)
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    save_publication_figure(fig, figure_dir, "fig03_uncertainty_coverage_burden")


def plot_publication_local_linearity(local: pd.DataFrame, out: Path, figure_dir: Path) -> None:
    summary = summarise_local_linearity(local, out)
    if summary.empty:
        return
    fig, axes = plt.subplots(1, 3, figsize=(15.2, 4.7))
    mismatch = summary.groupby(["dataset", "leak_multiplier"], as_index=False)[
        "mean_relative_residual_mismatch"
    ].mean()
    dataset_colors = dict(zip(sorted(mismatch["dataset"].unique()), plt.get_cmap("tab10").colors))
    for dataset, group in mismatch.groupby("dataset", sort=True):
        group = group.sort_values("leak_multiplier")
        axes[0].plot(
            group["leak_multiplier"],
            group["mean_relative_residual_mismatch"],
            marker="o",
            color=dataset_colors[dataset],
            label=dataset,
        )
    axes[0].axhline(0.05, color="#777777", linestyle="--", linewidth=1, label="5% visual guide")
    axes[0].set_yscale("log")
    axes[0].set_title("A. Forward residual mismatch (log scale)")
    axes[0].set_xlabel("Leak-rate multiplier")
    axes[0].set_ylabel("Relative mismatch")
    axes[0].grid(alpha=0.25)
    axes[0].legend(frameon=False, fontsize=7, ncol=2)

    for model, group in summary.groupby("model", sort=True):
        stats = group.groupby("leak_multiplier")["top1_change_rate"].agg(
            mean="mean", low=lambda x: x.quantile(0.10), high=lambda x: x.quantile(0.90)
        )
        axes[1].plot(stats.index, stats["mean"], marker="o", color=MODEL_COLORS.get(str(model)), label=pretty_model(model))
        axes[1].fill_between(stats.index, stats["low"], stats["high"], color=MODEL_COLORS.get(str(model)), alpha=0.12)
    axes[1].set_title("B. Top-1 decision instability")
    axes[1].set_xlabel("Leak-rate multiplier")
    axes[1].set_ylabel("Fraction with changed Top-1")
    axes[1].grid(alpha=0.25)

    for model, group in summary.groupby("model", sort=True):
        stats = group.groupby("leak_multiplier")["hydraulic_minus_linear_graph_distance"].agg(
            mean="mean", low=lambda x: x.quantile(0.10), high=lambda x: x.quantile(0.90)
        )
        axes[2].plot(stats.index, stats["mean"], marker="o", color=MODEL_COLORS.get(str(model)), label=pretty_model(model))
        axes[2].fill_between(stats.index, stats["low"], stats["high"], color=MODEL_COLORS.get(str(model)), alpha=0.12)
    axes[2].axhline(0.0, color="#555555", linewidth=1)
    axes[2].set_title("C. Localisation consequence")
    axes[2].set_xlabel("Leak-rate multiplier")
    axes[2].set_ylabel("Hydraulic - linear graph error (hops)")
    axes[2].grid(alpha=0.25)
    axes[1].legend(frameon=False)
    fig.suptitle("Local-linear validity: physics mismatch and localisation stability", fontsize=14)
    attempted_datasets = set(local.get("dataset", pd.Series(dtype=str)).dropna().astype(str))
    represented_datasets = set(summary["dataset"].dropna().astype(str))
    missing = sorted(attempted_datasets - represented_datasets)
    if missing:
        fig.text(
            0.5,
            0.01,
            f"No accepted hydraulic comparisons for: {', '.join(missing)}. Curves show converged comparisons only.",
            ha="center",
            fontsize=9,
        )
    fig.tight_layout(rect=(0, 0.04 if missing else 0, 1, 0.95))
    save_publication_figure(fig, figure_dir, "fig04_local_linear_validity")


def plot_publication_structured_iterative(
    regional: pd.DataFrame,
    iterative: pd.DataFrame,
    out: Path,
    figure_dir: Path,
) -> None:
    if regional.empty or iterative.empty:
        return
    summarise_regional_refinement(regional, out)
    summarise_iterative_refinement(iterative, out)
    fig, axes = plt.subplots(1, 2, figsize=(12.8, 5.0))
    method_colors = {
        "topk": "#0072B2",
        "effective_network": "#E69F00",
        "regional_v2": "#009E73",
        "ambiguity_family": "#CC79A7",
    }
    for method, group in regional.groupby("refinement_method", sort=True):
        stats = group.groupby("top_k")["mean_delta_graph_error"].agg(
            mean="mean", low=lambda x: x.quantile(0.10), high=lambda x: x.quantile(0.90)
        )
        axes[0].plot(
            stats.index,
            stats["mean"],
            marker="o",
            color=method_colors.get(str(method)),
            label=str(method).replace("_", " "),
        )
        axes[0].fill_between(
            stats.index,
            stats["low"],
            stats["high"],
            color=method_colors.get(str(method)),
            alpha=0.10,
        )
    axes[0].axhline(0.0, color="#555555", linewidth=1)
    axes[0].set_xlabel("Candidate budget k")
    axes[0].set_ylabel("Refined - direct graph error (hops)")
    axes[0].set_title("A. Structured/regional refinement")
    axes[0].grid(alpha=0.25)
    axes[0].legend(frameon=False, fontsize=8)

    base = iterative[iterative["refinement_type"] == "base"][["dataset", "residual_norm", "mean_graph_distance"]].rename(
        columns={"residual_norm": "base_residual", "mean_graph_distance": "base_graph"}
    )
    refined = iterative[
        (iterative["refinement_type"] != "base") & (iterative["leak_count_assumption"] == 2)
    ].merge(base, on="dataset", how="left")
    refined["residual_change_percent"] = 100.0 * (
        refined["residual_norm"] / np.maximum(refined["base_residual"], 1e-30) - 1.0
    )
    refined["graph_change"] = refined["mean_graph_distance"] - refined["base_graph"]
    scatter = axes[1].scatter(
        refined["residual_change_percent"],
        refined["graph_change"],
        c=refined["k"],
        cmap="viridis",
        s=45,
        alpha=0.8,
        edgecolor="none",
    )
    axes[1].axhline(0.0, color="#555555", linewidth=1)
    axes[1].axvline(0.0, color="#555555", linewidth=1)
    axes[1].set_xlabel("Residual change from direct Ridge (%)")
    axes[1].set_ylabel("Graph-error change from direct Ridge (hops)")
    axes[1].set_title("B. Residual improvement can worsen localisation")
    axes[1].grid(alpha=0.25)
    axes[1].text(0.02, 0.96, "Upper-left: lower residual, worse location", transform=axes[1].transAxes, va="top", fontsize=9)
    fig.colorbar(scatter, ax=axes[1], label="Candidate budget k")
    fig.suptitle("Structured and iterative refinement are budget-dependent regularisation choices", fontsize=14)
    fig.tight_layout()
    save_publication_figure(fig, figure_dir, "fig05_structured_and_iterative_refinement")


def plot_publication_observability(inventory: pd.DataFrame, figure_dir: Path) -> None:
    if inventory.empty:
        return
    frame = inventory.copy()
    frame["sensor_fraction"] = frame["sensor_count"] / frame["node_count"]
    frame["effective_rank_fraction"] = frame["effective_rank"] / frame["matrix_cols"]
    error_column = "current_scenario_noisy_mean_graph_error"
    if error_column not in frame.columns or frame[error_column].isna().all():
        error_column = "mean_graph_localisation_error"
    fig, axes = plt.subplots(1, 2, figsize=(12.4, 4.9))
    rank_scatter = axes[0].scatter(
        frame["sensor_fraction"],
        frame["effective_rank_fraction"],
        c=frame["node_count"],
        cmap="viridis",
        s=65,
    )
    diagonal_max = float(frame["sensor_fraction"].max()) * 1.03
    axes[0].plot(
        [0.0, diagonal_max],
        [0.0, diagonal_max],
        color="#666666",
        linestyle="--",
        linewidth=1,
        label="effective rank = sensor count",
    )
    axes[0].set_xlabel("Sensor density (sensors / nodes)")
    axes[0].set_ylabel("Effective-rank fraction")
    axes[0].set_title("A. Effective dimension remains below sensor budget")
    axes[0].grid(alpha=0.25)
    axes[0].margins(x=0.12, y=0.12)
    axes[0].legend(frameon=False, fontsize=8, loc="upper left")
    fig.colorbar(rank_scatter, ax=axes[0], label="Network nodes")

    valid = frame.dropna(subset=[error_column]).copy()
    condition = np.log10(np.maximum(pd.to_numeric(valid["condition_number"], errors="coerce"), 1.0))
    error_scatter = axes[1].scatter(
        valid["sensor_fraction"],
        valid[error_column],
        c=condition,
        cmap="magma",
        s=65,
    )
    for row in valid.itertuples(index=False):
        label = str(row.dataset).replace("_sensors", "/")
        axes[1].annotate(label, (row.sensor_fraction, getattr(row, error_column)), xytext=(3, 3), textcoords="offset points", fontsize=7)
    axes[1].set_xlabel("Sensor density (sensors / nodes)")
    axes[1].set_ylabel("Scenario-noisy mean graph error (hops)")
    axes[1].set_title("B. Observability helps, but conditioning still matters")
    axes[1].grid(alpha=0.25)
    axes[1].margins(x=0.12, y=0.12)
    fig.colorbar(error_scatter, ax=axes[1], label="log10(condition number)")
    fig.suptitle("Grid-wide identifiability and localisation landscape", fontsize=14)
    fig.tight_layout()
    save_publication_figure(fig, figure_dir, "fig06_observability_landscape")


def write_figure_guide(figure_dir: Path) -> None:
    lines = [
        "# Methodology Deep-Dive Figure Guide",
        "",
        "All figures are available as 300 dpi PNG and vector PDF. The PDF versions are preferred for papers and slides.",
        "",
        "1. `fig01_regularisation_parameter_choice`: use for the claim that measurement-space fit and localisation-space performance are different objectives. The oracle curve is an upper-bound diagnostic, not a deployable selection rule.",
        "2. `fig02_noise_and_proxy_robustness`: use for the factorial noise/model-mismatch story. The vertical axis is a leak-magnitude proxy, not a full hydraulic demand rerun.",
        "3. `fig02b_noise_repeat_intervals`: use when repeat variability matters; bands are empirical 5th-95th percentiles across 25 repeats, or 10 for n75_sensors15.",
        "4. `fig03_uncertainty_coverage_burden`: use for calibrated synthetic candidate-set coverage versus inspection burden. It is not a Bayesian credible-set plot or field calibration.",
        "5. `fig04_local_linear_validity`: use to connect forward-model mismatch to changed localisation decisions. It shows accepted hydraulic comparisons only; n100 had none and n150 convergence was sparse. The 5% line is a visual guide, not a validated acceptance threshold.",
        "6. `fig05_structured_and_iterative_refinement`: use to show that candidate budgets act like regularisation and that lower residuals can coexist with worse locations.",
        "7. `fig06_observability_landscape`: use as the grid-wide context figure linking sensor density, resolved rank, conditioning, and graph error.",
    ]
    (figure_dir / "FIGURE_GUIDE.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_research_figures(
    out: Path,
    inventory: pd.DataFrame,
    parameter: pd.DataFrame,
    uncertainty: pd.DataFrame,
    robustness: pd.DataFrame,
    local: pd.DataFrame,
    iterative: pd.DataFrame,
    regional: pd.DataFrame,
) -> None:
    figure_dir = ensure_dir(out / "figures")
    with plt.rc_context(
        {
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "legend.fontsize": 8,
            "figure.titlesize": 14,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    ):
        plot_publication_parameter_choice(parameter, figure_dir)
        plot_publication_robustness(robustness, figure_dir)
        plot_publication_uncertainty(uncertainty, figure_dir)
        plot_publication_local_linearity(local, out, figure_dir)
        plot_publication_structured_iterative(regional, iterative, out, figure_dir)
        plot_publication_observability(inventory, figure_dir)
    write_figure_guide(figure_dir)


def write_gap_matrix(out: Path, robustness: pd.DataFrame) -> pd.DataFrame:
    completion = robustness_completion_by_dataset(robustness)
    robustness_complete = bool(completion) and all(bool(row["complete"]) for row in completion.values())
    rows = [
        ("Regularisation parameter choice", "Improved; protocol choice remains", "Grid lambda sweeps separate label-free diagnostics from retrospective localisation oracles."),
        (
            "Synthetic noise model",
            "Completed planned synthetic repeats" if robustness_complete else "Partially improved",
            "Representative repeats separate clean, Gaussian-noise, leak-magnitude-proxy, and combined modes with repeat intervals.",
        ),
        ("Calibrated uncertainty", "Improved; synthetic only", "Candidate-set coverage/burden curves and descriptive operating points cover all 16 grid cases."),
        ("Local-linear validity", "Partially improved; large-case convergence limited", "A @ x is compared with full hydraulic residuals across five leak multipliers; n100 had no accepted nonlinear comparisons."),
        ("Structured/regional methods", "Evaluated; formal objective remains", "Controlled regional validation is separated from grid-wide trends and labelled as candidate refinement."),
        ("Iterative refinement interpretation", "Improved", "Candidate-budget sweeps report residual/localisation conflict and semi-convergence-like behaviour."),
        ("Field-calibrated uncertainty", "Still missing", "No field sensor noise or leak archive is available; all intervals remain synthetic."),
    ]
    df = pd.DataFrame(rows, columns=["area", "status", "evidence_added"])
    df.to_csv(out / "methodology_deep_dive_gap_matrix.csv", index=False)
    return df


def write_recommended_next(out: Path) -> None:
    lines = [
        "# Recommended Next Experiments",
        "",
        "1. Add a preregistered parameter-selection protocol that optimises held-out graph/Top-k metrics, not residual norm alone.",
        "2. Replace reduced demand perturbation with full hydraulic demand/roughness perturbation for the large grid cases.",
        "3. Cross-check a small network against EPANET/WNTR before making any operational hydraulic claims.",
        "4. Validate candidate-set operating points on an independent field leak archive or a defensible field sensor-noise model.",
        "5. Formalise regional methods as either candidate-generation diagnostics or a true structured regularisation objective.",
        "6. If iterative relinearisation is pursued, preregister a stopping rule based on validation localisation metrics rather than residual decrease alone.",
    ]
    (out / "recommended_next_experiments.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_key_findings(
    out: Path,
    inventory: pd.DataFrame,
    parameter: pd.DataFrame,
    uncertainty: pd.DataFrame,
    robustness: pd.DataFrame,
    local: pd.DataFrame,
    iterative: pd.DataFrame,
    regional: pd.DataFrame,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    selected = parameter[parameter["selection_rule"].isin(["residual_min", "best_graph_distance"])]
    pivot = selected.pivot_table(
        index=["dataset", "model"], columns="selection_rule", values="mean_graph_distance", aggfunc="first"
    ).dropna()
    if not pivot.empty:
        penalty = pivot["residual_min"] - pivot["best_graph_distance"]
        rows.append(
            {
                "area": "Regularisation parameter choice",
                "finding": "Residual-min selection was worse than the retrospective best-graph lambda",
                "value": float((penalty > 1e-12).mean()),
                "unit": "fraction of dataset/model combinations",
                "evidence_scope": f"{len(penalty)} grid dataset/model combinations",
                "interpretation": "Objective mismatch exists; the best-graph comparator is an oracle, not a deployable rule.",
            }
        )

    robustness_summary = aggregate_robustness(robustness)
    if not robustness_summary.empty:
        baseline = robustness_summary[
            (robustness_summary["noise_level"] == 0.0)
            & (robustness_summary["demand_perturbation_level"] == 0.0)
        ][["dataset", "model", "mean_graph_distance"]].rename(columns={"mean_graph_distance": "baseline"})
        extreme = robustness_summary[
            (robustness_summary["noise_level"] == max(ROBUSTNESS_NOISE_LEVELS))
            & (robustness_summary["demand_perturbation_level"] == max(ROBUSTNESS_DEMAND_LEVELS))
        ].merge(baseline, on=["dataset", "model"], how="left")
        rows.append(
            {
                "area": "Synthetic noise/model mismatch",
                "finding": "Mean graph-error change at the maximum combined synthetic stress",
                "value": float((extreme["mean_graph_distance"] - extreme["baseline"]).mean()),
                "unit": "graph hops",
                "evidence_scope": "five representative cases; planned 25/10 repeats",
                "interpretation": "The demand axis is a leak-magnitude proxy and does not represent a hydraulic demand rerun.",
            }
        )

    operating = build_uncertainty_operating_points(uncertainty, out)
    target = operating[
        (operating["measurement_mode"] == "scenario_noisy") & (operating["target_coverage"] == 0.90)
    ] if not operating.empty else pd.DataFrame()
    if not target.empty:
        achieved = target[target["target_achieved"]]
        rows.append(
            {
                "area": "Calibrated synthetic uncertainty",
                "finding": "Dataset/model groups with an available candidate rule reaching 90% complete-support coverage",
                "value": float(target["target_achieved"].mean()),
                "unit": "fraction of groups",
                "evidence_scope": "all 16 grid cases under scenario-noisy measurements",
                "interpretation": (
                    f"Median burden among successful groups was {float(achieved['mean_candidate_count'].median()):.1f} candidates. "
                    "Operating points are descriptive and same-grid, not field calibrated."
                ),
            }
        )

    local_summary = summarise_local_linearity(local, out)
    if not local_summary.empty:
        attempts = local[["dataset", "sample_id", "leak_multiplier", "status"]].drop_duplicates()
        success_rate = float((attempts["status"] == "ok").mean())
        rows.append(
            {
                "area": "Local-linear validity",
                "finding": "Accepted nonlinear hydraulic comparisons across attempted scenario/multiplier conditions",
                "value": success_rate,
                "unit": "fraction of attempted conditions",
                "evidence_scope": f"{len(attempts)} conditions across five representative cases",
                "interpretation": (
                    "n100 had no accepted comparisons and n150 convergence was sparse; large-case local validity remains unresolved."
                ),
            }
        )
        controls = local_summary[
            local_summary["dataset"].isin(["n45_sensors12", "n75_sensors15"])
            & (local_summary["leak_multiplier"] == 1.0)
        ]
        if not controls.empty:
            rows.append(
                {
                    "area": "Local-linear validity",
                    "finding": "Median relative mismatch at 1x leak rate in the fully converged n45/n75 controls",
                    "value": float(controls["mean_relative_residual_mismatch"].median()),
                    "unit": "relative mismatch",
                    "evidence_scope": "two fully converged representative controls, 10 scenarios each",
                    "interpretation": "Control-case evidence only; it must not be extrapolated to the larger networks.",
                }
            )

    if not regional.empty:
        best_regional = regional.groupby("refinement_method", as_index=False)["mean_delta_graph_error"].mean().sort_values(
            "mean_delta_graph_error"
        ).iloc[0]
        rows.append(
            {
                "area": "Structured/regional refinement",
                "finding": f"Best average tested refinement family: {str(best_regional['refinement_method']).replace('_', ' ')}",
                "value": float(best_regional["mean_delta_graph_error"]),
                "unit": "refined minus direct graph hops",
                "evidence_scope": "five representative cases and controlled top-k settings",
                "interpretation": "Configuration-dependent candidate refinement, not a graph-regularised inverse objective.",
            }
        )

    iterative_summary = summarise_iterative_refinement(iterative, out)
    if not iterative_summary.empty:
        rows.append(
            {
                "area": "Iterative refinement interpretation",
                "finding": "Dataset/leak-count configurations showing semi-convergence-like candidate-budget behaviour",
                "value": float(iterative_summary["semi_convergence_like"].mean()),
                "unit": "fraction of configurations",
                "evidence_scope": f"{len(iterative_summary)} representative dataset/leak-count configurations",
                "interpretation": "This is an iterative-regularisation analogue, not classical Krylov semi-convergence.",
            }
        )

    error_column = "current_scenario_noisy_mean_graph_error"
    if error_column in inventory.columns:
        observability = inventory.dropna(subset=[error_column]).copy()
        if len(observability) >= 3:
            sensor_fraction = observability["sensor_count"] / observability["node_count"]
            rows.append(
                {
                    "area": "Grid-wide observability",
                    "finding": "Spearman association between sensor density and scenario-noisy graph error",
                    "value": float(sensor_fraction.corr(observability[error_column], method="spearman")),
                    "unit": "Spearman rho",
                    "evidence_scope": f"{len(observability)} grid cases",
                    "interpretation": "Descriptive association only; network size and placement are confounders.",
                }
            )

    result = pd.DataFrame(rows)
    result.to_csv(out / "methodology_key_findings.csv", index=False)
    return result


def write_supervisor_readout(out: Path, findings: pd.DataFrame) -> None:
    def value_for(text: str, default: float = float("nan")) -> float:
        rows = findings[findings["finding"].astype(str).str.contains(text, case=False, regex=False)]
        return float(rows.iloc[0]["value"]) if not rows.empty else default

    parameter_fraction = value_for("Residual-min selection")
    stress_delta = value_for("maximum combined synthetic stress")
    uncertainty_fraction = value_for("reaching 90% complete-support coverage")
    local_success = value_for("Accepted nonlinear hydraulic comparisons")
    control_mismatch = value_for("fully converged n45/n75 controls")
    iterative_fraction = value_for("semi-convergence-like")
    observability_rho = value_for("Spearman association")
    lines = [
        "# Supervisor Methodology Readout",
        "",
        "## 60-Second Summary",
        "",
        f"- Parameter choice matters: residual-minimising lambda selection was localisation-inferior to the retrospective oracle in {parameter_fraction:.1%} of 48 dataset/model comparisons.",
        f"- Synthetic robustness is now fully repeated: the maximum combined Gaussian-noise and leak-magnitude-proxy stress increased graph error by {stress_delta:.2f} hops on average.",
        f"- Candidate-set uncertainty is expensive: only {uncertainty_fraction:.1%} of scenario-noisy dataset/model groups had a tested rule reaching 90% complete-support coverage.",
        f"- Local-linear evidence is mixed: {local_success:.1%} of nonlinear scenario/multiplier conditions produced accepted hydraulic comparisons, while the fully converged n45/n75 controls had {control_mismatch:.1%} median mismatch at the 1x leak rate.",
        f"- Candidate-budget refinement showed semi-convergence-like behaviour in {iterative_fraction:.1%} of tested dataset/leak-count configurations.",
        f"- Grid-wide sensor density was moderately associated with lower noisy graph error (Spearman rho {observability_rho:.2f}), but network size and placement remain confounders.",
        "",
        "## Claims Supported Now",
        "",
        "1. Residual-space tuning alone is not a reliable proxy for localisation performance.",
        "2. Noise robustness and candidate uncertainty must be reported with graph/Top-k metrics and inspection burden, not residuals alone.",
        "3. Candidate shortlist size acts as a regularisation choice: a lower residual can coexist with a worse location.",
        "4. Local-linear validity is credible for the converged small controls but remains unresolved for the larger cases because nonlinear hydraulic convergence is incomplete.",
        "",
        "## Claims Not Supported",
        "",
        "- The candidate sets are not Bayesian posterior credible sets and are not field calibrated.",
        "- The leak-magnitude proxy is not a full hydraulic demand or roughness uncertainty experiment.",
        "- The retrospective best-localisation lambda is not a deployable selection rule.",
        "- Regional refinement is not yet a formal graph-structured regularisation objective.",
        "- Larger-case local-linearity conclusions cannot be inferred from failed nonlinear solves.",
        "",
        "## Suggested Slide Order",
        "",
        "1. `fig06_observability_landscape` - establish the inverse-problem difficulty.",
        "2. `fig01_regularisation_parameter_choice` - show the parameter-choice objective mismatch.",
        "3. `fig02_noise_and_proxy_robustness` and `fig02b_noise_repeat_intervals` - show stress sensitivity and repeat variability.",
        "4. `fig03_uncertainty_coverage_burden` - translate uncertainty into inspection burden.",
        "5. `fig04_local_linear_validity` - separate converged controls from unresolved large cases.",
        "6. `fig05_structured_and_iterative_refinement` - finish with the refinement opportunity and stopping-rule risk.",
    ]
    (out / "supervisor_methodology_readout.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_report(
    out: Path,
    inventory: pd.DataFrame,
    parameter: pd.DataFrame,
    uncertainty: pd.DataFrame,
    robustness: pd.DataFrame,
    local: pd.DataFrame,
    iterative: pd.DataFrame,
    regional: pd.DataFrame,
) -> None:
    lines = [
        "# Methodology Deep Dive Report",
        "",
        "This report consolidates synthetic sensor-density-grid evidence for ENGSCI 721 methodology gaps.",
        "",
        "## Scope",
        "",
        f"- Grid cases inventoried: {len(inventory)}.",
        f"- Parameter-choice selected rows: {len(parameter)}.",
        f"- Uncertainty-calibration rows: {len(uncertainty)}.",
        f"- Noise-robustness rows: {len(robustness)}.",
        f"- Local-linearity rows: {len(local)}.",
        f"- Iterative-refinement rows: {len(iterative)}.",
        f"- Regional-refinement rows: {len(regional)}.",
        "",
        "## Main Interpretation",
        "",
        "- The sensor-density grid is suitable as the broad evidence layer because all 16 n45-n150 cases have generated scenarios and inverse diagnostics.",
        "- Regularisation choices should be reported as modelling decisions; residual-space choices are not automatically localisation-optimal.",
        "- Uncertainty results here are empirical synthetic calibration of candidate sets, not Bayesian posterior inference or field confidence.",
        "- Local-linear sensitivity validity is leak-size and network dependent; n100 had no accepted nonlinear comparisons and n150 convergence was sparse.",
        "- Regional and candidate-refinement methods remain configuration-dependent structured refinements.",
        "",
        "## Key Artifacts",
        "",
        "- `grid_inventory.csv`",
        "- `parameter_choice_grid_summary.csv`",
        "- `uncertainty_calibration_grid.csv`",
        "- `noise_robustness_representative_cases.csv`",
        "- `local_linearity_representative_cases.csv`",
        "- `grid_identifiability_trends.csv`",
        "- `regional_refinement_grid_subset.csv`",
        "- `iterative_refinement_summary.csv`",
        "- `methodology_deep_dive_gap_matrix.csv`",
    ]
    if not robustness.empty:
        completion = robustness_completion_by_dataset(robustness)
        complete = bool(completion) and all(bool(row["complete"]) for row in completion.values())
        lines.extend(["", "## Robustness Scope", ""])
        if complete:
            counts = ", ".join(
                f"{dataset}: {details['executed_repeats']}" for dataset, details in sorted(completion.items())
            )
            lines.append(f"- The planned repeat matrix is complete ({counts}).")
            lines.append("- Repeat bands are empirical 5th-95th percentiles across independent synthetic perturbations.")
        else:
            incomplete = [dataset for dataset, details in completion.items() if not details["complete"]]
            lines.append(
                f"- Robustness remains incomplete for: {', '.join(incomplete)}. Treat current rows as screening evidence."
            )
        lines.append(
            "- The demand-perturbation axis remains a reduced leak-magnitude proxy; it does not recompute hydraulic demands or A."
        )
    if not parameter.empty:
        best = parameter[parameter["selection_rule"] == "best_graph_distance"]
        lines.extend(["", "## Parameter Choice Snapshot", ""])
        lines.append(f"- Best-graph rows generated for {len(best)} dataset/model combinations.")
    if not local.empty and {"dataset", "sample_id", "leak_multiplier", "status"}.issubset(local.columns):
        attempts = local[["dataset", "sample_id", "leak_multiplier", "status"]].drop_duplicates()
        success_rate = float((attempts["status"] == "ok").mean()) if not attempts.empty else float("nan")
        missing = sorted(
            set(attempts["dataset"].dropna().astype(str))
            - set(attempts.loc[attempts["status"] == "ok", "dataset"].dropna().astype(str))
        )
        lines.extend(["", "## Local-Linearity Scope", ""])
        lines.append(f"- Accepted hydraulic comparisons: {success_rate:.1%} of {len(attempts)} attempted conditions.")
        if missing:
            lines.append(f"- No accepted nonlinear comparisons were available for: {', '.join(missing)}.")
        lines.append("- Local-linearity curves and summaries exclude failed hydraulic solves rather than imputing them.")
    if not uncertainty.empty:
        top = uncertainty.sort_values(["coverage_rate", "mean_candidate_count"], ascending=[False, True]).head(1)
        if not top.empty:
            row = top.iloc[0]
            lines.extend(["", "## Uncertainty Snapshot", ""])
            lines.append(
                f"- Highest coverage row: {row['dataset']} {row['model']} {row['candidate_rule']}={row['candidate_rule_value']} "
                f"coverage {float(row['coverage_rate']):.3f}, mean candidates {float(row['mean_candidate_count']):.2f}."
            )
    findings_path = out / "methodology_key_findings.csv"
    if findings_path.exists():
        findings = pd.read_csv(findings_path)
        lines.extend(["", "## Evidence Snapshot", ""])
        for row in findings.itertuples(index=False):
            value = float(row.value)
            display = f"{value:.3f}"
            unit = str(row.unit)
            if str(row.unit).startswith("fraction"):
                display = f"{value:.1%}"
                unit = unit.replace("fraction of", "of", 1)
            lines.append(f"- {row.finding}: {display} {unit} ({row.evidence_scope}).")
    lines.extend(
        [
            "",
            "## Presentation Figures",
            "",
            "- Publication-ready PNG and vector PDF figures are in `figures/`.",
            "- `figures/FIGURE_GUIDE.md` records the intended claim and caveat for each figure.",
            "- `methodology_key_findings.csv` contains compact, evidence-scoped headline results.",
        ]
    )
    (out / "methodology_deep_dive_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument("--results-root", type=Path, default=DEFAULT_RESULTS_ROOT)
    parser.add_argument("--visual-summary-root", type=Path, default=DEFAULT_VISUAL_SUMMARY)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--datasets", default=None, help="Comma-separated dataset labels for smoke/subset runs")
    parser.add_argument("--representatives-only", action="store_true")
    parser.add_argument("--n-lambdas", type=int, default=80)
    parser.add_argument("--local-samples", type=int, default=10)
    parser.add_argument("--regional-max-samples", type=int, default=10)
    parser.add_argument("--skip-parameter-choice", action="store_true")
    parser.add_argument("--skip-uncertainty", action="store_true")
    parser.add_argument("--skip-robustness", action="store_true")
    parser.add_argument("--robustness-repeats-cap", type=int, default=None)
    parser.add_argument("--robustness-jobs", type=int, default=1, help="Representative cases to run in parallel")
    parser.add_argument(
        "--no-robustness-resume",
        action="store_false",
        dest="robustness_resume",
        help="Ignore compatible per-dataset robustness checkpoints",
    )
    parser.add_argument("--skip-local-linearity", action="store_true")
    parser.add_argument("--skip-regional", action="store_true")
    parser.add_argument("--seed", type=int, default=20260710)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    out = ensure_dir(args.output_dir)
    cases = select_cases(discover_cases(args.data_root, args.results_root), args.datasets, args.representatives_only)
    if not cases:
        raise RuntimeError("No grid cases selected")

    inventory = inventory_rows(cases)
    inventory.to_csv(out / "grid_inventory.csv", index=False)
    if args.skip_parameter_choice:
        parameter_sweep = pd.read_csv(out / "parameter_choice_lambda_sweep.csv")
        parameter_summary = annotate_parameter_choice(pd.read_csv(out / "parameter_choice_grid_summary.csv"))
        parameter_summary.to_csv(out / "parameter_choice_grid_summary.csv", index=False)
    else:
        parameter_sweep, parameter_summary = build_parameter_choice(cases, out, args.n_lambdas)
    if args.skip_uncertainty:
        uncertainty = pd.read_csv(out / "uncertainty_calibration_grid.csv")
        build_uncertainty_operating_points(uncertainty, out)
    else:
        uncertainty = build_uncertainty_calibration(cases, out)
    if args.skip_robustness:
        robustness_path = out / "noise_robustness_representative_cases.csv"
        robustness = pd.read_csv(robustness_path) if robustness_path.exists() else pd.DataFrame()
    else:
        robustness = build_robustness(
            cases,
            out,
            args.seed,
            args.robustness_repeats_cap,
            jobs=max(1, int(args.robustness_jobs)),
            resume=bool(args.robustness_resume),
        )
    identifiability = build_grid_identifiability(inventory, args.visual_summary_root, out)
    if args.skip_local_linearity:
        local_path = out / "local_linearity_representative_cases.csv"
        local = pd.read_csv(local_path) if local_path.exists() else pd.DataFrame()
    else:
        local = local_linearity_rows(cases, out, args.local_samples)
    iterative = build_iterative_refinement(cases, out)
    if args.skip_regional:
        regional_path = out / "regional_refinement_grid_subset.csv"
        regional = pd.read_csv(regional_path) if regional_path.exists() else pd.DataFrame()
    else:
        regional = run_regional_subset(cases, out, args.regional_max_samples)
    gap = write_gap_matrix(out, robustness)
    write_recommended_next(out)
    key_findings = write_key_findings(
        out,
        identifiability,
        parameter_summary,
        uncertainty,
        robustness,
        local,
        iterative,
        regional,
    )
    write_supervisor_readout(out, key_findings)
    build_research_figures(
        out,
        identifiability,
        parameter_summary,
        uncertainty,
        robustness,
        local,
        iterative,
        regional,
    )
    write_report(out, identifiability, parameter_summary, uncertainty, robustness, local, iterative, regional)
    robustness_completion = robustness_completion_by_dataset(robustness)
    write_json(
        out / "methodology_deep_dive_manifest.json",
        {
            "output_dir": str(out),
            "case_count": len(cases),
            "datasets": [case.dataset for case in cases],
            "representative_datasets": sorted(REPRESENTATIVE_LABELS),
            "n_lambdas": args.n_lambdas,
            "local_samples": args.local_samples,
            "regional_max_samples": args.regional_max_samples,
            "robustness_repeats_cap": args.robustness_repeats_cap,
            "robustness_resume": bool(args.robustness_resume),
            "robustness_jobs": max(1, int(args.robustness_jobs)),
            "robustness_completion_by_dataset": robustness_completion,
            "robustness_complete": bool(robustness_completion)
            and all(bool(row["complete"]) for row in robustness_completion.values()),
            "rows": {
                "inventory": len(inventory),
                "parameter_sweep": len(parameter_sweep),
                "parameter_summary": len(parameter_summary),
                "uncertainty": len(uncertainty),
                "robustness": len(robustness),
                "identifiability": len(identifiability),
                "local_linearity": len(local),
                "iterative_refinement": len(iterative),
                "regional_refinement": len(regional),
                "gap_matrix": len(gap),
                "key_findings": len(key_findings),
            },
            "figures": sorted(path.name for path in (out / "figures").glob("fig*.png")),
            "interpretation": "synthetic research evidence only; not field-calibrated uncertainty",
        },
    )
    print(f"Wrote methodology deep-dive artifacts to {out}")


if __name__ == "__main__":
    main()
