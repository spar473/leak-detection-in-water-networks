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
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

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
from metrics import LeakLocalizationMetrics  # noqa: E402
from solvers import LassoSolver, RidgeSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def parse_csv_floats(value: str) -> List[float]:
    return [float(item.strip()) for item in value.split(",") if item.strip()]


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


def choose_sensor_nodes(num_nodes: int, sensor_count: int | None) -> List[int]:
    if sensor_count is None or sensor_count >= num_nodes:
        return list(range(num_nodes))
    if sensor_count <= 0:
        raise ValueError("sensor_count must be positive, or use 'all'")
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
) -> Tuple[np.ndarray, np.ndarray]:
    y_clean = x_true @ A.T
    noise_scale = noise_level * np.maximum(np.abs(y_clean), 1e-10)
    noise = rng.normal(0.0, noise_scale, size=y_clean.shape)
    return y_clean + noise, y_clean


def prefixed_metrics(prefix: str, metrics: Dict[str, float]) -> Dict[str, float]:
    return {f"{prefix}_{key}": float(value) for key, value in metrics.items()}


def run_case(
    network_path: Path,
    sensor_count: int | None,
    noise_level: float,
    train_samples: int,
    test_samples: int,
    max_leaks: int,
    min_leak_rate: float,
    max_leak_rate: float,
    lambda_range: Tuple[float, float],
    n_lambdas: int,
    cv_folds: int,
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

    sensor_nodes = choose_sensor_nodes(network.num_nodes, sensor_count)
    analyzer = SensitivityAnalyzer(solver, epsilon=1e-4)
    A = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]

    rng = np.random.RandomState(seed)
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

    y_train, _ = make_measurements(x_train, A, noise_level, rng)
    y_test, y_test_clean = make_measurements(x_test, A, noise_level, rng)

    lasso = LassoSolver(
        lambda_range=lambda_range,
        cv_folds=cv_folds,
        n_lambdas=n_lambdas,
        non_negative=True,
        verbose=0,
    )
    lasso.fit(A, y_train)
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
    x_ridge = ridge.solve(A, y_test)

    row: Dict[str, float | int | str] = {
        "network": network_path.stem,
        "num_nodes": int(network.num_nodes),
        "num_edges": int(network.num_edges),
        "sensor_count": sensor_count_label(sensor_count, network.num_nodes),
        "num_sensors": int(len(sensor_nodes)),
        "noise_level": float(noise_level),
        "train_samples": int(train_samples),
        "test_samples": int(test_samples),
        "max_leaks": int(max_leaks),
        "A_condition_number": float(np.linalg.cond(A)),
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


def iter_network_files(networks_dir: Path, max_networks: int) -> Iterable[Path]:
    files = sorted(networks_dir.glob("*.json"))
    if max_networks > 0:
        files = files[:max_networks]
    return files


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sweep inverse-model accuracy settings.")
    parser.add_argument("--networks-dir", type=str, default=str(default_network_dir()))
    parser.add_argument("--max-networks", type=int, default=0, help="0 means all networks")
    parser.add_argument("--sensor-counts", type=str, default="4,8,all")
    parser.add_argument("--noise-levels", type=str, default="0,0.01,0.02,0.05")
    parser.add_argument("--train-samples", type=int, default=80)
    parser.add_argument("--test-samples", type=int, default=30)
    parser.add_argument("--max-leaks", type=int, default=3)
    parser.add_argument("--min-leak-rate", type=float, default=0.001)
    parser.add_argument("--max-leak-rate", type=float, default=0.05)
    parser.add_argument("--lambda-min", type=float, default=1e-5)
    parser.add_argument("--lambda-max", type=float, default=1e-1)
    parser.add_argument("--n-lambdas", type=int, default=15)
    parser.add_argument("--cv-folds", type=int, default=5)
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
    noise_levels = parse_csv_floats(args.noise_levels)
    lambda_range = (args.lambda_min, args.lambda_max)

    rows = []
    total = len(network_files) * len(sensor_counts) * len(noise_levels)
    completed = 0

    for network_idx, network_path in enumerate(network_files):
        for sensor_count in sensor_counts:
            for noise_level in noise_levels:
                completed += 1
                label = "all" if sensor_count is None else str(sensor_count)
                print(
                    f"[{completed}/{total}] {network_path.name} "
                    f"sensors={label} noise={noise_level:g}"
                )
                try:
                    rows.append(
                        run_case(
                            network_path=network_path,
                            sensor_count=sensor_count,
                            noise_level=noise_level,
                            train_samples=args.train_samples,
                            test_samples=args.test_samples,
                            max_leaks=args.max_leaks,
                            min_leak_rate=args.min_leak_rate,
                            max_leak_rate=args.max_leak_rate,
                            lambda_range=lambda_range,
                            n_lambdas=args.n_lambdas,
                            cv_folds=args.cv_folds,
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
        cols = ["lasso_top_1_accuracy", "lasso_top_3_accuracy", "lasso_nrmse"]
        print(summary.groupby(["num_sensors", "noise_level"])[cols].mean().round(3))


if __name__ == "__main__":
    main()
