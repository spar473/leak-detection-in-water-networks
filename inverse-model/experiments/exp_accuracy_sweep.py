#!/usr/bin/env python3
"""
Decision-aware accuracy sweep for leak localization.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Dict, List, Tuple

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import networkx as nx

ROOT = Path(__file__).resolve().parents[2]
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
INVERSE_MODEL_DIR = ROOT / "inverse-model"

for path in (FORWARD_MODEL_DIR, INVERSE_MODEL_DIR, ROOT):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from metrics import (  # noqa: E402
    LeakLocalizationMetrics,
    compute_precision_recall_curve,
    compute_risk_curve,
    compute_roc_curve,
)
from solvers import LassoSolver  # noqa: E402
from solvers.lasso import compute_l_curve  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def _network_graph(network) -> nx.Graph:
    graph = nx.Graph()
    graph.add_nodes_from(range(network.num_nodes))
    node_map = {int(node_id): idx for idx, node_id in enumerate(network.nodes)}
    for src, tgt in network.edges:
        graph.add_edge(node_map[int(src)], node_map[int(tgt)])
    return graph


def choose_sensor_nodes(network, sensor_count: int, strategy: str, seed: int) -> List[int]:
    if sensor_count <= 0 or sensor_count >= network.num_nodes:
        return list(range(network.num_nodes))

    rng = np.random.RandomState(seed)
    graph = _network_graph(network)

    if strategy == "random":
        return sorted(rng.choice(network.num_nodes, size=sensor_count, replace=False).tolist())
    if strategy == "high-degree":
        degree_sorted = sorted(graph.degree, key=lambda item: item[1], reverse=True)
        return sorted([node for node, _ in degree_sorted[:sensor_count]])
    if strategy == "centrality":
        centrality = nx.betweenness_centrality(graph, normalized=True)
        nodes_sorted = sorted(centrality.items(), key=lambda item: item[1], reverse=True)
        return sorted([node for node, _ in nodes_sorted[:sensor_count]])
    if strategy == "clustered":
        degree_sorted = sorted(graph.degree, key=lambda item: item[1], reverse=True)
        seed_node = degree_sorted[0][0] if degree_sorted else 0
        distances = nx.single_source_shortest_path_length(graph, seed_node)
        nodes_sorted = sorted(distances.items(), key=lambda item: item[1])
        return sorted([node for node, _ in nodes_sorted[:sensor_count]])

    raise ValueError(f"Unknown sensor strategy: {strategy}")


def build_synthetic_leaks(
    rng: np.random.RandomState,
    num_samples: int,
    num_nodes: int,
    num_leaks: int,
    min_leak_rate: float,
    max_leak_rate: float,
) -> np.ndarray:
    x = np.zeros((num_samples, num_nodes), dtype=float)
    if num_leaks <= 0:
        return x

    for i in range(num_samples):
        leak_nodes = rng.choice(num_nodes, size=min(num_leaks, num_nodes), replace=False)
        leak_rates = rng.uniform(min_leak_rate, max_leak_rate, size=len(leak_nodes))
        x[i, leak_nodes] = leak_rates
    return x


def make_measurements(
    x_true: np.ndarray,
    A: np.ndarray,
    sigma_abs: float,
    sigma_rel: float,
    sensor_noise_std: float,
    rng: np.random.RandomState,
) -> Tuple[np.ndarray, np.ndarray]:
    y_clean = x_true @ A.T
    sensor_scales = np.ones(y_clean.shape[1])
    if sensor_noise_std > 0.0:
        sensor_scales = rng.normal(1.0, sensor_noise_std, size=y_clean.shape[1])
        sensor_scales = np.clip(sensor_scales, 0.0, None)
    noise_scale = (sigma_abs + sigma_rel * np.abs(y_clean)) * sensor_scales
    noise = rng.normal(0.0, noise_scale, size=y_clean.shape)
    return y_clean + noise, y_clean


def compute_linearization_error(
    solver: HydraulicSolver,
    demands: np.ndarray,
    A: np.ndarray,
    sensor_nodes: List[int],
    leak_cases: np.ndarray,
    max_cases: int,
) -> float:
    baseline = solver.solve(demands, leaks=None)
    baseline_heads = baseline["heads"]
    errors = []
    for idx, leaks in enumerate(leak_cases):
        if idx >= max_cases:
            break
        result = solver.solve(demands, leaks=leaks)
        if not result["converged"]:
            continue
        actual = result["heads"][sensor_nodes] - baseline_heads[sensor_nodes]
        predicted = A @ leaks
        denom = np.linalg.norm(actual, ord=2) + 1e-12
        errors.append(float(np.linalg.norm(predicted - actual, ord=2) / denom))
    return float(np.mean(errors)) if errors else 0.0


def save_curve_csv(curve: Dict[str, np.ndarray], out_file: Path, columns: List[str]) -> None:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame({col: curve[col] for col in columns})
    df.to_csv(out_file, index=False)


def plot_l_curve(rows: List[Dict[str, float]], out_file: Path, title: str) -> None:
    if not rows:
        return
    residuals = np.array([row["residual_norm"] for row in rows])
    solutions = np.array([row["solution_norm"] for row in rows])
    plt.figure(figsize=(6, 5))
    plt.plot(residuals, solutions, "-o", markersize=3)
    plt.xscale("log")
    plt.yscale("log")
    plt.xlabel("Residual norm ||Ax - y||2")
    plt.ylabel("Solution norm ||x||1")
    plt.title(title)
    plt.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(out_file, dpi=180)
    plt.close()


def plot_metric_vs_noise(summary: pd.DataFrame, metric: str, out_file: Path) -> None:
    plt.figure(figsize=(7, 5))
    for sensors in sorted(summary["sensors"].unique()):
        subset = summary[summary["sensors"] == sensors]
        grouped = subset.groupby("noise")[metric].mean().reset_index()
        plt.plot(grouped["noise"], grouped[metric], "-o", label=f"{sensors} sensors")
    plt.xlabel("Noise (sigma_rel)")
    plt.ylabel(metric)
    plt.title(f"{metric} vs noise")
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_file, dpi=180)
    plt.close()


def plot_metric_vs_sensors(summary: pd.DataFrame, metric: str, out_file: Path) -> None:
    plt.figure(figsize=(7, 5))
    for noise in sorted(summary["noise"].unique()):
        subset = summary[summary["noise"] == noise]
        grouped = subset.groupby("sensors")[metric].mean().reset_index()
        plt.plot(grouped["sensors"], grouped[metric], "-o", label=f"noise={noise:.3f}")
    plt.xlabel("Sensor count")
    plt.ylabel(metric)
    plt.title(f"{metric} vs sensors")
    plt.grid(alpha=0.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_file, dpi=180)
    plt.close()


def run_case(
    network_path: Path,
    sensor_count: int,
    noise_level: float,
    num_leaks: int,
    max_leak_rate: float,
    min_leak_rate: float,
    train_samples: int,
    test_samples: int,
    sigma_abs: float,
    sigma_rel: float,
    sensor_noise_std: float,
    cost_fp: float,
    cost_fn: float,
    sensor_strategy: str,
    l_curve_dir: Path,
    roc_dir: Path,
    pr_dir: Path,
    linearization_samples: int,
    seed: int,
) -> Dict[str, float]:
    network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)
    sensor_nodes = choose_sensor_nodes(network, sensor_count, sensor_strategy, seed)

    analyzer = SensitivityAnalyzer(solver, epsilon=1e-4)
    A_result = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)
    A = A_result["A"]

    rng = np.random.RandomState(seed)
    x_train = build_synthetic_leaks(
        rng, train_samples, network.num_nodes, num_leaks, min_leak_rate, max_leak_rate
    )
    x_test = build_synthetic_leaks(
        rng, test_samples, network.num_nodes, num_leaks, min_leak_rate, max_leak_rate
    )

    y_train, _ = make_measurements(x_train, A, sigma_abs, sigma_rel, sensor_noise_std, rng)
    y_test, y_test_clean = make_measurements(x_test, A, sigma_abs, sigma_rel, sensor_noise_std, rng)

    lasso = LassoSolver(
        lambda_range=(1e-4, 1e-1),
        cv_folds=5,
        verbose=0,
        normalize_grid=[True, False],
        max_iter_grid=[10000, 50000],
    )
    lasso.fit(A, y_train, x_train=x_train)
    x_pred = lasso.solve(A, y_test)

    l_curve_rows = compute_l_curve(
        A,
        y_train,
        lasso.lambdas_tested,
        normalize_columns=lasso.normalize_columns,
        max_iter=lasso.max_iter,
        non_negative=lasso.non_negative,
    )
    stem = f"{network_path.stem}_n{sensor_count}_noise{noise_level:.3f}_leaks{num_leaks}_rate{max_leak_rate:.3f}"
    l_curve_csv = l_curve_dir / f"{stem}_lasso_l_curve.csv"
    l_curve_png = l_curve_dir / f"{stem}_lasso_l_curve.png"
    pd.DataFrame(l_curve_rows).to_csv(l_curve_csv, index=False)
    plot_l_curve(l_curve_rows, l_curve_png, f"LASSO L-Curve: {network_path.stem}")

    metrics = LeakLocalizationMetrics.all_metrics(x_test, x_pred, A, y_true=y_test_clean)
    linearization_error = compute_linearization_error(
        solver, network.demands, A, sensor_nodes, x_test, linearization_samples
    )

    risk_curve = compute_risk_curve(x_test, x_pred, c_fp=cost_fp, c_fn=cost_fn)
    thresholds = risk_curve["thresholds"]
    roc_curve = compute_roc_curve(x_test, x_pred, thresholds=thresholds)
    pr_curve = compute_precision_recall_curve(x_test, x_pred, thresholds=thresholds)

    best_idx = int(np.argmin(risk_curve["risk"]))
    precision = float(risk_curve["precision"][best_idx])
    recall = float(risk_curve["recall"][best_idx])
    f1 = 2.0 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    save_curve_csv(
        roc_curve,
        roc_dir / f"{stem}_lasso_roc.csv",
        ["thresholds", "fpr", "tpr"],
    )
    pr_payload = {
        "thresholds": pr_curve["thresholds"],
        "precision": pr_curve["precision"],
        "recall": pr_curve["recall"],
        "fpr": roc_curve["fpr"],
        "fnr": risk_curve["fnr"],
        "risk": risk_curve["risk"],
    }
    save_curve_csv(
        pr_payload,
        pr_dir / f"{stem}_lasso_pr.csv",
        ["thresholds", "precision", "recall", "fpr", "fnr", "risk"],
    )

    return {
        "network": network_path.stem,
        "noise": noise_level,
        "sensors": sensor_count,
        "leak_rate": max_leak_rate,
        "num_leaks": num_leaks,
        "model": "LASSO",
        "lambda": float(lasso.lambda_),
        "f1": f1,
        "fpr": float(risk_curve["fpr"][best_idx]),
        "fnr": float(risk_curve["fnr"][best_idx]),
        "risk": float(risk_curve["min_risk"]),
        "nrmse": float(metrics["nrmse"]),
        "l2_error": float(metrics["l2_error"]),
        "linearization_error": linearization_error,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Decision-aware accuracy sweep experiment")
    parser.add_argument("--networks-dir", type=str, default=str(ROOT / "data" / "networks_generated"))
    parser.add_argument("--max-networks", type=int, default=0, help="0 means all")
    parser.add_argument("--output-dir", type=str, default=str(ROOT / "results" / "accuracy_sweep"))
    parser.add_argument(
        "--sensor-strategy",
        type=str,
        choices=["random", "high-degree", "centrality", "clustered"],
        default="random",
    )

    parser.add_argument("--noise-levels", type=str, default="0.0,0.01,0.02,0.05")
    parser.add_argument("--sensor-counts", type=str, default="0,4,6,8")
    parser.add_argument("--leak-rates", type=str, default="0.01,0.05,0.1,0.2")
    parser.add_argument("--num-leaks", type=str, default="1,2,3")
    parser.add_argument("--min-leak-rate", type=float, default=0.001)
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=60)

    parser.add_argument("--sigma-abs", type=float, default=0.0)
    parser.add_argument("--sigma-rel", type=float, default=0.02)
    parser.add_argument("--sensor-noise-std", type=float, default=0.0)
    parser.add_argument("--cost-fp", type=float, default=1.0)
    parser.add_argument("--cost-fn", type=float, default=5.0)
    parser.add_argument("--linearization-samples", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    return parser.parse_args()


def parse_list(values: str) -> List[float]:
    return [float(val.strip()) for val in values.split(",") if val.strip()]


def parse_int_list(values: str) -> List[int]:
    return [int(val.strip()) for val in values.split(",") if val.strip()]


def main() -> None:
    args = parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results_dirs = {
        "roc_curves": output_dir / "roc_curves",
        "pr_curves": output_dir / "pr_curves",
        "l_curves": output_dir / "l_curves",
        "sensitivity_plots": output_dir / "sensitivity_plots",
    }
    for path in results_dirs.values():
        path.mkdir(parents=True, exist_ok=True)

    networks_dir = Path(args.networks_dir)
    network_files = sorted(networks_dir.glob("*.json"))
    if args.max_networks > 0:
        network_files = network_files[: args.max_networks]
    if not network_files:
        raise FileNotFoundError(f"No network JSON files found in {networks_dir}")

    noise_levels = parse_list(args.noise_levels)
    sensor_counts = parse_int_list(args.sensor_counts)
    leak_rates = parse_list(args.leak_rates)
    num_leaks_list = parse_int_list(args.num_leaks)

    rows = []
    case_seed = args.seed
    for network_path in network_files:
        for noise_level in noise_levels:
            for sensor_count in sensor_counts:
                for leak_rate in leak_rates:
                    for num_leaks in num_leaks_list:
                        case_seed += 1
                        row = run_case(
                            network_path=network_path,
                            sensor_count=sensor_count,
                            noise_level=noise_level,
                            num_leaks=num_leaks,
                            max_leak_rate=leak_rate,
                            min_leak_rate=args.min_leak_rate,
                            train_samples=args.train_samples,
                            test_samples=args.test_samples,
                            sigma_abs=args.sigma_abs,
                            sigma_rel=noise_level,
                            sensor_noise_std=args.sensor_noise_std,
                            cost_fp=args.cost_fp,
                            cost_fn=args.cost_fn,
                            sensor_strategy=args.sensor_strategy,
                            l_curve_dir=results_dirs["l_curves"],
                            roc_dir=results_dirs["roc_curves"],
                            pr_dir=results_dirs["pr_curves"],
                            linearization_samples=args.linearization_samples,
                            seed=case_seed,
                        )
                        rows.append(row)

    summary = pd.DataFrame(rows)
    summary_path = output_dir / "summary.csv"
    summary.to_csv(summary_path, index=False)

    if not summary.empty:
        plot_metric_vs_noise(summary, "f1", results_dirs["sensitivity_plots"] / "f1_vs_noise.png")
        plot_metric_vs_sensors(summary, "f1", results_dirs["sensitivity_plots"] / "f1_vs_sensors.png")
        plot_metric_vs_noise(summary, "nrmse", results_dirs["sensitivity_plots"] / "nrmse_vs_noise.png")
        plot_metric_vs_sensors(summary, "nrmse", results_dirs["sensitivity_plots"] / "nrmse_vs_sensors.png")

    print(f"Summary saved: {summary_path}")
    print(f"Outputs stored under: {output_dir}")


if __name__ == "__main__":
    main()
