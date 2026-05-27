#!/usr/bin/env python3
"""
Sweep sensor count and noise level for leak-localization accuracy.

This is a quick robustness/accuracy diagnostic:
- load one or more network JSON files
- compute a sensitivity matrix for each sensor-count setting
- generate shared train/test leak scenarios
- evaluate LASSO and Ridge across noise levels
- write a summary CSV and simple plots
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/p4p-matplotlib-cache")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import RESULTS_DIR, add_project_paths, default_network_dir

add_project_paths()

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from metrics import LeakClassificationMetrics, LeakLocalizationMetrics  # noqa: E402
from solvers import LassoSolver, RidgeSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def parse_csv_floats(value: str) -> List[float]:
    return [float(item.strip()) for item in value.split(",") if item.strip()]


def parse_leak_rate_bins_lps(value: str) -> List[Tuple[str, float, float]]:
    """Parse L/s leak-rate bins and convert them to m3/s for the solvers."""
    bins: List[Tuple[str, float, float]] = []
    for item in value.split(","):
        item = item.strip()
        if not item:
            continue
        low_lps, high_lps = [float(part.strip()) for part in item.split(":")]
        label = f"{low_lps:g}-{high_lps:g}_Lps"
        bins.append((label, low_lps / 1000.0, high_lps / 1000.0))
    return bins


def parse_sensor_counts(value: str) -> List[int | None]:
    counts: List[int | None] = []
    for item in value.split(","):
        item = item.strip().lower()
        if not item:
            continue
        counts.append(None if item in {"all", "full", "0"} else int(item))
    return counts


def sensor_count_label(sensor_count: int | None, num_nodes: int) -> str:
    return "all" if sensor_count is None or sensor_count >= num_nodes else str(sensor_count)


def load_node_positions(network_path: Path, num_nodes: int) -> dict[int, tuple[float, float]]:
    try:
        with open(network_path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        positions = {}
        for index, node in enumerate(data.get("nodes", [])):
            if isinstance(node, dict) and "x" in node and "y" in node:
                positions[int(node.get("id", index))] = (float(node["x"]), float(node["y"]))
        if len(positions) == num_nodes:
            return positions
    except Exception:
        pass
    angles = np.linspace(0, 2 * np.pi, num_nodes, endpoint=False)
    return {idx: (float(np.cos(angle)), float(np.sin(angle))) for idx, angle in enumerate(angles)}


def choose_sensor_nodes(
    num_nodes: int,
    sensor_count: int | None,
    mode: str,
    rng: np.random.RandomState,
    network_path: Path,
) -> List[int]:
    if sensor_count is None or sensor_count >= num_nodes:
        return list(range(num_nodes))
    if sensor_count <= 0:
        raise ValueError("sensor_count must be positive, or use 'all'")

    mode = mode.lower()
    if mode == "random":
        return sorted(rng.choice(num_nodes, size=sensor_count, replace=False).tolist())

    if mode in {"spatial", "spatial_dispersed"}:
        positions = load_node_positions(network_path, num_nodes)
        selected = [0]
        remaining = set(range(num_nodes)) - set(selected)
        while len(selected) < sensor_count and remaining:
            farthest = max(
                remaining,
                key=lambda candidate: min(
                    np.hypot(
                        positions[candidate][0] - positions[chosen][0],
                        positions[candidate][1] - positions[chosen][1],
                    )
                    for chosen in selected
                ),
            )
            selected.append(int(farthest))
            remaining.remove(farthest)
        return sorted(selected)

    idx = np.linspace(0, num_nodes - 1, sensor_count, dtype=int)
    return sorted(set(idx.tolist()))


def ensure_connected(network) -> None:
    graph = nx.Graph()
    graph.add_nodes_from(network.nodes.tolist())
    graph.add_edges_from(network.edges.tolist())
    if not nx.is_connected(graph):
        raise ValueError("Network is disconnected.")


def build_synthetic_leaks(
    rng: np.random.RandomState,
    num_samples: int,
    num_nodes: int,
    max_leaks: int,
    min_leak_rate: float,
    max_leak_rate: float,
) -> np.ndarray:
    x = np.zeros((num_samples, num_nodes), dtype=float)

    for i in range(num_samples):
        num_active = int(rng.randint(1, max(2, max_leaks + 1)))
        num_active = min(num_active, num_nodes)
        leak_nodes = rng.choice(num_nodes, size=num_active, replace=False)
        leak_rates = rng.uniform(min_leak_rate, max_leak_rate, size=num_active)
        x[i, leak_nodes] = leak_rates

    return x


def make_measurements(
    x_true: np.ndarray,
    A: np.ndarray,
    noise_level: float,
    rng: np.random.RandomState,
    noise_mode: str = "relative",
    absolute_noise_std: float = 0.0,
) -> Tuple[np.ndarray, np.ndarray]:
    y_clean = x_true @ A.T
    noise_mode = noise_mode.lower()
    relative_scale = noise_level * np.maximum(np.abs(y_clean), 1e-10)
    absolute_scale = np.full_like(y_clean, absolute_noise_std, dtype=float)
    if noise_mode == "absolute":
        noise_scale = absolute_scale
    elif noise_mode == "mixed":
        noise_scale = np.sqrt(relative_scale**2 + absolute_scale**2)
    else:
        noise_scale = relative_scale
    noise = rng.normal(0.0, noise_scale, size=y_clean.shape)
    return y_clean + noise, y_clean


def prefixed_metrics(prefix: str, metrics: Dict[str, float]) -> Dict[str, float]:
    return {f"{prefix}_{key}": float(value) for key, value in metrics.items()}


def run_case(
    network_path: Path,
    sensor_count: int | None,
    sensor_mode: str,
    noise_level: float,
    noise_mode: str,
    absolute_noise_std: float,
    leak_bin_label: str,
    train_samples: int,
    test_samples: int,
    max_leaks: int,
    min_leak_rate: float,
    max_leak_rate: float,
    lambda_range: Tuple[float, float],
    n_lambdas: int,
    cv_folds: int,
    threshold_method: str,
    true_leak_threshold: float,
    epsilon: float,
    fd_mode: str,
    fd_allow_negative: bool,
    rank_tol: float,
    seed: int,
) -> Dict[str, float | int | str]:
    network = load_network_from_json(str(network_path))
    ensure_connected(network)

    solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)
    baseline = solver.solve(network.demands, leaks=None)
    if (not baseline["converged"]) or baseline["residual"] > 1e-2:
        raise RuntimeError(
            f"Unstable baseline solve: converged={baseline['converged']} residual={baseline['residual']:.2e}"
        )

    rng = np.random.RandomState(seed)
    sensor_nodes = choose_sensor_nodes(network.num_nodes, sensor_count, sensor_mode, rng, network_path)
    analyzer = SensitivityAnalyzer(
        solver,
        epsilon=epsilon,
        method=fd_mode,
        one_sided_if_negative=not fd_allow_negative,
    )
    A = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]

    x_train = build_synthetic_leaks(
        rng,
        num_samples=train_samples,
        num_nodes=network.num_nodes,
        max_leaks=max_leaks,
        min_leak_rate=min_leak_rate,
        max_leak_rate=max_leak_rate,
    )
    x_test = build_synthetic_leaks(
        rng,
        num_samples=test_samples,
        num_nodes=network.num_nodes,
        max_leaks=max_leaks,
        min_leak_rate=min_leak_rate,
        max_leak_rate=max_leak_rate,
    )

    y_train, _ = make_measurements(
        x_train, A, noise_level, rng, noise_mode=noise_mode, absolute_noise_std=absolute_noise_std
    )
    y_test, y_test_clean = make_measurements(
        x_test, A, noise_level, rng, noise_mode=noise_mode, absolute_noise_std=absolute_noise_std
    )

    lasso = LassoSolver(
        lambda_range=lambda_range,
        cv_folds=cv_folds,
        n_lambdas=n_lambdas,
        non_negative=True,
        verbose=0,
    )
    lasso.fit(A, y_train)
    x_lasso_train = lasso.solve(A, y_train)
    x_lasso = lasso.solve(A, y_test)

    ridge = RidgeSolver(
        lambda_range=lambda_range,
        cv_folds=cv_folds,
        n_lambdas=n_lambdas,
        non_negative=True,
        use_closed_form=True,
        verbose=0,
    )
    ridge.fit(A, y_train)
    x_ridge_train = ridge.solve(A, y_train)
    x_ridge = ridge.solve(A, y_test)

    lasso_threshold, _ = LeakClassificationMetrics.select_threshold(
        x_train, x_lasso_train, method=threshold_method, true_threshold=true_leak_threshold
    )
    ridge_threshold, _ = LeakClassificationMetrics.select_threshold(
        x_train, x_ridge_train, method=threshold_method, true_threshold=true_leak_threshold
    )
    lasso_classification = LeakClassificationMetrics.all_metrics(
        x_test, x_lasso, score_threshold=lasso_threshold, true_threshold=true_leak_threshold
    )
    ridge_classification = LeakClassificationMetrics.all_metrics(
        x_test, x_ridge, score_threshold=ridge_threshold, true_threshold=true_leak_threshold
    )

    singular_values = np.linalg.svd(A, compute_uv=False)
    if singular_values.size:
        max_sv = float(singular_values[0])
        min_sv = float(singular_values[-1])
        rank = int(np.sum(singular_values > rank_tol * singular_values[0]))
    else:
        max_sv = 0.0
        min_sv = 0.0
        rank = 0

    A_norm = A / (np.linalg.norm(A, axis=0, keepdims=True) + 1e-12)
    gram = np.abs(A_norm.T @ A_norm)
    np.fill_diagonal(gram, 0.0)
    max_coherence = float(np.max(gram)) if gram.size else 0.0

    row: Dict[str, float | int | str] = {
        "network": network_path.stem,
        "num_nodes": int(network.num_nodes),
        "num_edges": int(network.num_edges),
        "sensor_count": sensor_count_label(sensor_count, network.num_nodes),
        "sensor_mode": sensor_mode,
        "num_sensors": int(len(sensor_nodes)),
        "noise_level": float(noise_level),
        "noise_mode": noise_mode,
        "absolute_noise_std": float(absolute_noise_std),
        "leak_rate_bin": leak_bin_label,
        "min_leak_rate_lps": float(min_leak_rate * 1000.0),
        "max_leak_rate_lps": float(max_leak_rate * 1000.0),
        "train_samples": int(train_samples),
        "test_samples": int(test_samples),
        "max_leaks": int(max_leaks),
        "A_condition_number": float(np.linalg.cond(A)),
        "A_rank": int(rank),
        "A_min_singular": float(min_sv),
        "A_max_singular": float(max_sv),
        "A_max_coherence": float(max_coherence),
        "lasso_lambda": float(lasso.lambda_),
        "ridge_lambda": float(ridge.lambda_),
    }
    row.update(
        prefixed_metrics(
            "lasso",
            LeakLocalizationMetrics.all_metrics(x_test, x_lasso, A, y_true=y_test_clean),
        )
    )
    row.update(
        prefixed_metrics(
            "ridge",
            LeakLocalizationMetrics.all_metrics(x_test, x_ridge, A, y_true=y_test_clean),
        )
    )
    row.update(prefixed_metrics("lasso_classification", lasso_classification))
    row.update(prefixed_metrics("ridge_classification", ridge_classification))
    row["lasso_classification_threshold"] = float(lasso_threshold)
    row["ridge_classification_threshold"] = float(ridge_threshold)
    return row


def plot_metric_grid(summary: pd.DataFrame, out_dir: Path, metric: str, title: str) -> None:
    if summary.empty or metric not in summary.columns:
        return

    grouped = (
        summary.groupby(["num_sensors", "noise_level"], as_index=False)[metric]
        .mean()
        .sort_values(["noise_level", "num_sensors"])
    )

    plt.figure(figsize=(8, 5))
    for noise_level, group in grouped.groupby("noise_level"):
        plt.plot(
            group["num_sensors"],
            group[metric],
            marker="o",
            linewidth=1.8,
            label=f"noise={noise_level:g}",
        )

    plt.xlabel("Number of sensors")
    plt.ylabel(metric.replace("_", " "))
    plt.title(title)
    plt.grid(alpha=0.25)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_dir / f"{metric}.png", dpi=180)
    plt.close()


def plot_outputs(summary: pd.DataFrame, out_dir: Path) -> None:
    plot_metric_grid(summary, out_dir, "lasso_top_1_accuracy", "LASSO Top-1 Accuracy")
    plot_metric_grid(summary, out_dir, "lasso_top_3_accuracy", "LASSO Top-3 Accuracy")
    plot_metric_grid(summary, out_dir, "lasso_nrmse", "LASSO Measurement NRMSE")
    plot_metric_grid(summary, out_dir, "ridge_top_1_accuracy", "Ridge Top-1 Accuracy")
    plot_metric_grid(summary, out_dir, "lasso_classification_false_positive_rate", "LASSO False Positive Rate")
    plot_metric_grid(summary, out_dir, "lasso_classification_false_negative_rate", "LASSO False Negative Rate")


def iter_network_files(networks_dir: Path, max_networks: int) -> Iterable[Path]:
    direct_network = networks_dir / "network.json"
    if direct_network.exists():
        files = [direct_network]
    else:
        files = sorted(
            path
            for path in networks_dir.glob("*.json")
            if path.name.startswith("network") or path.name == "network.json"
        )
    if max_networks > 0:
        files = files[:max_networks]
    return files


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sweep inverse-model accuracy settings.")
    parser.add_argument("--networks-dir", type=str, default=str(default_network_dir()))
    parser.add_argument("--max-networks", type=int, default=0, help="0 means all networks")
    parser.add_argument("--sensor-counts", type=str, default="4,8,all")
    parser.add_argument(
        "--sensor-modes",
        type=str,
        default="uniform_index",
        help="Comma-separated sensor placement modes: uniform_index, random, spatial",
    )
    parser.add_argument("--noise-levels", type=str, default="0,0.01,0.02,0.05")
    parser.add_argument(
        "--noise-mode",
        type=str,
        choices=["relative", "absolute", "mixed"],
        default="relative",
        help="Measurement noise model",
    )
    parser.add_argument(
        "--absolute-noise-std",
        type=float,
        default=0.0,
        help="Absolute head-delta noise standard deviation used by absolute/mixed noise modes",
    )
    parser.add_argument("--train-samples", type=int, default=80)
    parser.add_argument("--test-samples", type=int, default=30)
    parser.add_argument("--max-leaks", type=int, default=3)
    parser.add_argument("--min-leak-rate", type=float, default=0.001)
    parser.add_argument("--max-leak-rate", type=float, default=0.05)
    parser.add_argument(
        "--leak-rate-bins-lps",
        type=str,
        default="0.005:0.05,0.05:0.5,0.5:5,5:50",
        help="Comma-separated real-world leak-rate bins in L/s; converted internally to m3/s",
    )
    parser.add_argument("--lambda-min", type=float, default=1e-8)
    parser.add_argument("--lambda-max", type=float, default=1e1)
    parser.add_argument("--n-lambdas", type=int, default=41)
    parser.add_argument("--cv-folds", type=int, default=5)
    parser.add_argument(
        "--threshold-method",
        type=str,
        choices=["f1", "youden", "risk"],
        default="f1",
        help="Training-set method for selecting node-wise 0/1 classification thresholds",
    )
    parser.add_argument("--true-leak-threshold", type=float, default=1e-6)
    parser.add_argument(
        "--epsilon",
        type=float,
        default=1e-4,
        help="Finite-difference step for sensitivity computation",
    )
    parser.add_argument(
        "--fd-mode",
        type=str,
        choices=["forward", "central"],
        default="forward",
        help="Finite-difference mode for sensitivity computation",
    )
    parser.add_argument(
        "--fd-allow-negative",
        action="store_true",
        help="Allow negative leaks for central differences (disables one-sided fallback)",
    )
    parser.add_argument(
        "--rank-tol",
        type=float,
        default=1e-10,
        help="Relative tolerance for numerical rank (fraction of max singular value)",
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(RESULTS_DIR / "accuracy_sweep"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    networks_dir = Path(args.networks_dir)
    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    network_files = list(iter_network_files(networks_dir, args.max_networks))
    if not network_files:
        raise FileNotFoundError(f"No network JSON files found in {networks_dir}")

    sensor_counts = parse_sensor_counts(args.sensor_counts)
    sensor_modes = [item.strip() for item in args.sensor_modes.split(",") if item.strip()]
    noise_levels = parse_csv_floats(args.noise_levels)
    leak_rate_bins = parse_leak_rate_bins_lps(args.leak_rate_bins_lps)
    lambda_range = (args.lambda_min, args.lambda_max)

    rows = []
    total = len(network_files) * len(sensor_counts) * len(sensor_modes) * len(noise_levels) * len(leak_rate_bins)
    completed = 0

    for network_idx, network_path in enumerate(network_files):
        for sensor_count in sensor_counts:
            for sensor_mode in sensor_modes:
                for noise_level in noise_levels:
                    for leak_bin_label, min_leak_rate, max_leak_rate in leak_rate_bins:
                        completed += 1
                        label = "all" if sensor_count is None else str(sensor_count)
                        print(
                            f"[{completed}/{total}] {network_path.name} "
                            f"sensors={label}/{sensor_mode} noise={noise_level:g} leak={leak_bin_label}"
                        )
                        try:
                            rows.append(
                                run_case(
                                    network_path=network_path,
                                    sensor_count=sensor_count,
                                    sensor_mode=sensor_mode,
                                    noise_level=noise_level,
                                    noise_mode=args.noise_mode,
                                    absolute_noise_std=args.absolute_noise_std,
                                    leak_bin_label=leak_bin_label,
                                    train_samples=args.train_samples,
                                    test_samples=args.test_samples,
                                    max_leaks=args.max_leaks,
                                    min_leak_rate=min_leak_rate,
                                    max_leak_rate=max_leak_rate,
                                    lambda_range=lambda_range,
                                    n_lambdas=args.n_lambdas,
                                    cv_folds=args.cv_folds,
                                    threshold_method=args.threshold_method,
                                    true_leak_threshold=args.true_leak_threshold,
                                    epsilon=args.epsilon,
                                    fd_mode=args.fd_mode,
                                    fd_allow_negative=args.fd_allow_negative,
                                    rank_tol=args.rank_tol,
                                    seed=args.seed + network_idx * 1000 + completed,
                                )
                            )
                        except Exception as exc:
                            print(f"  Skipped: {exc}")

    summary = pd.DataFrame(rows)
    summary_path = out_dir / "summary.csv"
    summary.to_csv(summary_path, index=False)
    plot_outputs(summary, out_dir)

    print("\nAccuracy sweep complete.")
    print(f"Summary saved: {summary_path}")
    print(f"Plots saved under: {out_dir}")
    if not summary.empty:
        print("\nMean LASSO metrics by sensor count and noise:")
        cols = [
            "lasso_top_1_accuracy",
            "lasso_top_3_accuracy",
            "lasso_nrmse",
            "lasso_classification_false_positive_rate",
            "lasso_classification_false_negative_rate",
        ]
        print(summary.groupby(["num_sensors", "noise_level", "leak_rate_bin"])[cols].mean().round(3))


if __name__ == "__main__":
    main()
