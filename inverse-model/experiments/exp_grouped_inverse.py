#!/usr/bin/env python3
"""Run inverse solvers at group (zone) level using coherence-based node groups."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/p4p-matplotlib-cache")

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import add_project_paths  # noqa: E402

add_project_paths()

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from metrics import LeakClassificationMetrics, LeakLocalizationMetrics  # noqa: E402
from solvers import LassoSolver, RidgeSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def load_case_info(results_dir: Path) -> dict:
    info_path = results_dir / "result_info.json"
    if not info_path.exists():
        raise FileNotFoundError(f"result_info.json not found under {results_dir}")
    with info_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def load_split(split_path: Path) -> pd.DataFrame:
    df = pd.read_csv(split_path)
    if df.empty:
        raise ValueError(f"Empty split file: {split_path}")
    return df


def extract_vectors(df: pd.DataFrame, prefix: str) -> np.ndarray:
    cols = [col for col in df.columns if col.startswith(f"{prefix}_")]
    if not cols:
        raise ValueError(f"No columns found for prefix {prefix!r}")
    cols = sorted(cols, key=lambda col: int(col.split("_")[-1]))
    return df[cols].to_numpy(dtype=float)


def select_sensor_columns(values: np.ndarray, sensor_nodes: List[int]) -> np.ndarray:
    if values.shape[1] <= max(sensor_nodes, default=-1):
        raise ValueError(
            f"Requested sensor node {max(sensor_nodes)} but data only has {values.shape[1]} head columns"
        )
    return values[:, sensor_nodes]


def load_group_map(group_csv: Path, num_nodes: int) -> List[List[int]]:
    mapping = pd.read_csv(group_csv)
    required = {"node_index", "group_id"}
    if not required.issubset(mapping.columns):
        raise ValueError(f"group map missing required columns {required}")

    groups: Dict[int, List[int]] = {}
    for row in mapping.itertuples(index=False):
        node_index = int(row.node_index)
        group_id = int(row.group_id)
        groups.setdefault(group_id, []).append(node_index)

    all_nodes = sorted({idx for nodes in groups.values() for idx in nodes})
    if all_nodes != list(range(num_nodes)):
        raise ValueError("group map does not cover all node indices")

    return [sorted(groups[group_id]) for group_id in sorted(groups.keys())]


def group_matrix(A: np.ndarray, groups: List[List[int]], mode: str) -> np.ndarray:
    if mode == "sum":
        cols = [np.sum(A[:, group], axis=1) for group in groups]
    else:
        cols = [np.mean(A[:, group], axis=1) for group in groups]
    return np.stack(cols, axis=1) if cols else np.empty((A.shape[0], 0))


def group_leaks(x: np.ndarray, groups: List[List[int]]) -> np.ndarray:
    if x.ndim == 1:
        x = x.reshape(1, -1)
    grouped = np.zeros((x.shape[0], len(groups)), dtype=float)
    for idx, group in enumerate(groups):
        grouped[:, idx] = np.sum(x[:, group], axis=1)
    return grouped


def prefixed_metrics(prefix: str, metrics: Dict[str, float]) -> Dict[str, float]:
    return {f"{prefix}_{key}": float(value) for key, value in metrics.items()}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run grouped (zone) inverse evaluation.")
    parser.add_argument("--results_dir", type=str, required=True)
    parser.add_argument("--group_map", type=str, required=True, help="Path to node_groups.csv")
    parser.add_argument("--output_dir", type=str, required=True)
    parser.add_argument("--group_A_mode", type=str, choices=["mean", "sum"], default="mean")
    parser.add_argument("--epsilon", type=float, default=1e-4)
    parser.add_argument("--fd-mode", type=str, choices=["forward", "central"], default="central")
    parser.add_argument("--fd-allow-negative", action="store_true")
    parser.add_argument("--lambda-min", type=float, default=1e-8)
    parser.add_argument("--lambda-max", type=float, default=1e1)
    parser.add_argument("--n-lambdas", type=int, default=41)
    parser.add_argument("--cv-folds", type=int, default=5)
    parser.add_argument("--threshold-method", type=str, choices=["f1", "youden", "risk"], default="f1")
    parser.add_argument("--true-leak-threshold", type=float, default=1e-6)
    parser.add_argument("--non-negative", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    results_dir = Path(args.results_dir).expanduser().resolve()
    group_map = Path(args.group_map).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    info = load_case_info(results_dir)
    network_path = Path(info["network_path"]).expanduser()
    scenario_dir = Path(info["scenario_dir"]).expanduser()
    sensor_nodes = [int(node) for node in info["network"]["sensor_nodes"]]

    network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)

    analyzer = SensitivityAnalyzer(
        solver,
        epsilon=args.epsilon,
        method=args.fd_mode,
        one_sided_if_negative=not args.fd_allow_negative,
    )
    A = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]

    groups = load_group_map(group_map, network.num_nodes)
    A_group = group_matrix(A, groups, args.group_A_mode)

    train_df = load_split(scenario_dir / "train.csv")
    test_df = load_split(scenario_dir / "test.csv")

    x_train = extract_vectors(train_df, "leak")
    x_test = extract_vectors(test_df, "leak")
    y_train_all = extract_vectors(train_df, "head_noisy")
    y_test_all = extract_vectors(test_df, "head_noisy")
    y_test_clean_all = extract_vectors(test_df, "head")

    y_train = select_sensor_columns(y_train_all, sensor_nodes)
    y_test = select_sensor_columns(y_test_all, sensor_nodes)
    y_test_clean = select_sensor_columns(y_test_clean_all, sensor_nodes)

    x_train_group = group_leaks(x_train, groups)
    x_test_group = group_leaks(x_test, groups)

    lambda_range = (args.lambda_min, args.lambda_max)

    lasso = LassoSolver(
        lambda_range=lambda_range,
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=args.non_negative,
        verbose=0,
    )
    lasso.fit(A_group, y_train)
    x_lasso_train = lasso.solve(A_group, y_train)
    x_lasso_test = lasso.solve(A_group, y_test)

    ridge = RidgeSolver(
        lambda_range=lambda_range,
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=args.non_negative,
        use_closed_form=True,
        verbose=0,
    )
    ridge.fit(A_group, y_train)
    x_ridge_train = ridge.solve(A_group, y_train)
    x_ridge_test = ridge.solve(A_group, y_test)

    lasso_threshold, _ = LeakClassificationMetrics.select_threshold(
        x_train_group,
        x_lasso_train,
        method=args.threshold_method,
        true_threshold=args.true_leak_threshold,
    )
    ridge_threshold, _ = LeakClassificationMetrics.select_threshold(
        x_train_group,
        x_ridge_train,
        method=args.threshold_method,
        true_threshold=args.true_leak_threshold,
    )

    lasso_classification = LeakClassificationMetrics.all_metrics(
        x_test_group,
        x_lasso_test,
        score_threshold=lasso_threshold,
        true_threshold=args.true_leak_threshold,
    )
    ridge_classification = LeakClassificationMetrics.all_metrics(
        x_test_group,
        x_ridge_test,
        score_threshold=ridge_threshold,
        true_threshold=args.true_leak_threshold,
    )

    lasso_metrics = LeakLocalizationMetrics.all_metrics(x_test_group, x_lasso_test, A_group, y_true=y_test_clean)
    ridge_metrics = LeakLocalizationMetrics.all_metrics(x_test_group, x_ridge_test, A_group, y_true=y_test_clean)

    singular_values = np.linalg.svd(A_group, compute_uv=False)
    if singular_values.size:
        max_sv = float(singular_values[0])
        min_sv = float(singular_values[-1])
        cond = float(max_sv / max(min_sv, 1e-16))
        rank = int(np.sum(singular_values > 1e-10 * singular_values[0]))
    else:
        max_sv = 0.0
        min_sv = 0.0
        cond = float("inf")
        rank = 0

    A_norm = A_group / (np.linalg.norm(A_group, axis=0, keepdims=True) + 1e-12)
    gram = np.abs(A_norm.T @ A_norm)
    np.fill_diagonal(gram, 0.0)
    max_coherence = float(np.max(gram)) if gram.size else 0.0

    row: Dict[str, float | int | str] = {
        "network": info["network"]["name"],
        "scenario": info["data"]["scenario"],
        "num_nodes": int(network.num_nodes),
        "num_sensors": int(len(sensor_nodes)),
        "num_groups": int(len(groups)),
        "group_A_mode": args.group_A_mode,
        "epsilon": float(args.epsilon),
        "fd_mode": args.fd_mode,
        "A_condition_number": cond,
        "A_rank": int(rank),
        "A_min_singular": float(min_sv),
        "A_max_singular": float(max_sv),
        "A_max_coherence": float(max_coherence),
        "lasso_lambda": float(lasso.lambda_),
        "ridge_lambda": float(ridge.lambda_),
        "lasso_classification_threshold": float(lasso_threshold),
        "ridge_classification_threshold": float(ridge_threshold),
    }

    row.update(prefixed_metrics("lasso", lasso_metrics))
    row.update(prefixed_metrics("ridge", ridge_metrics))
    row.update(prefixed_metrics("lasso_classification", lasso_classification))
    row.update(prefixed_metrics("ridge_classification", ridge_classification))

    summary = pd.DataFrame([row])
    summary.to_csv(output_dir / "grouped_summary.csv", index=False)
    with (output_dir / "grouped_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(row, handle, indent=2)

    group_sizes = pd.DataFrame({
        "group_id": list(range(len(groups))),
        "group_size": [len(group) for group in groups],
    })
    group_sizes.to_csv(output_dir / "group_sizes.csv", index=False)


if __name__ == "__main__":
    main()
