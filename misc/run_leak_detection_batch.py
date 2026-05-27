#!/usr/bin/env python3
"""
End-to-end batch pipeline for leak detection experiments.

What this script does:
1. Optionally generate more network JSON files.
2. Run forward sensitivity analysis (A matrix) per network.
3. Generate synthetic leak measurements.
4. Fit inverse solvers (LASSO + Ridge) and evaluate metrics.
5. Save per-network visualizations and an overall summary CSV/plots.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import networkx as nx

ROOT = Path(__file__).resolve().parent
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
INVERSE_MODEL_DIR = ROOT / "inverse-model"

if str(FORWARD_MODEL_DIR) not in sys.path:
    sys.path.insert(0, str(FORWARD_MODEL_DIR))
if str(INVERSE_MODEL_DIR) not in sys.path:
    sys.path.insert(0, str(INVERSE_MODEL_DIR))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from network_generator import (  # noqa: E402
    DemandProfileGenerator,
    NetworkExporter,
    NetworkTopologyGenerator,
)
from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from metrics import LeakLocalizationMetrics  # noqa: E402
from solvers import LassoSolver, RidgeSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def ensure_connected(network) -> None:
    """Raise a clear error when a network is disconnected."""
    graph = nx.Graph()
    graph.add_nodes_from(network.nodes.tolist())
    graph.add_edges_from(network.edges.tolist())
    if not nx.is_connected(graph):
        raise ValueError("Network is disconnected; skipping invalid fixture.")


def choose_sensor_nodes(num_nodes: int, sensor_count: int | None) -> List[int]:
    """Pick sensor nodes uniformly across node index space."""
    if sensor_count is None or sensor_count >= num_nodes:
        return list(range(num_nodes))

    idx = np.linspace(0, num_nodes - 1, sensor_count, dtype=int)
    return sorted(set(idx.tolist()))


def generate_networks(
    output_dir: Path,
    count: int,
    num_nodes: int,
    num_edges: int,
    num_sources: int,
    num_demand_nodes: int,
    demand_type: str,
    demand_per_node: float,
    demand_min: float,
    demand_max: float,
    seed: int,
    topology: str,
) -> List[Path]:
    """Generate network files and return their paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    created = []

    for i in range(count):
        run_seed = seed + i

        graph = None
        for attempt in range(20):
            local_seed = run_seed + attempt
            if topology == "scale-free":
                graph_candidate = NetworkTopologyGenerator.scale_free_network(
                    num_nodes=num_nodes,
                    num_edges=num_edges,
                    attachment_edges=max(1, min(3, num_nodes - 1)),
                    seed=local_seed,
                )
            else:
                graph_candidate = NetworkTopologyGenerator.random_network(
                    num_nodes=num_nodes,
                    num_edges=num_edges,
                    seed=local_seed,
                )

            if graph_candidate.number_of_edges() == 0:
                continue
            if nx.is_connected(graph_candidate):
                graph = graph_candidate
                break

        if graph is None:
            raise RuntimeError(
                f"Could not generate a connected {topology} graph after retries (seed={run_seed})"
            )

        source_nodes, demand_nodes = DemandProfileGenerator.choose_source_and_demand_nodes(
            num_nodes=num_nodes,
            num_sources=num_sources,
            num_demand_nodes=num_demand_nodes,
            seed=run_seed,
        )
        demands = DemandProfileGenerator.generate_demands(
            num_nodes=num_nodes,
            source_nodes=source_nodes,
            demand_nodes=demand_nodes,
            demand_type=demand_type,
            demand_per_node=demand_per_node,
            demand_range=(demand_min, demand_max),
            seed=run_seed,
        )

        filename = f"network_n{num_nodes}_rand_seed{run_seed}.json"
        NetworkExporter.to_json(
            G=graph,
            demands=demands,
            filename=filename,
            output_dir=str(output_dir),
            source_nodes=source_nodes,
            demand_nodes=demand_nodes,
        )
        created.append(output_dir / filename)

    return created


def build_synthetic_leaks(
    rng: np.random.RandomState,
    num_samples: int,
    num_nodes: int,
    max_leaks: int,
    min_leak_rate: float,
    max_leak_rate: float,
) -> np.ndarray:
    """Generate sparse leak vectors."""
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
    """Compute y = A x + noise and return both noisy and clean measurements."""
    y_clean = x_true @ A.T
    noise_scale = noise_level * np.maximum(np.abs(y_clean), 1e-10)
    noise = rng.normal(0.0, noise_scale, size=y_clean.shape)
    y_noisy = y_clean + noise
    return y_noisy, y_clean


def plot_sensitivity_heatmap(A: np.ndarray, out_file: Path, title: str):
    plt.figure(figsize=(8, 5))
    plt.imshow(A, aspect="auto", cmap="coolwarm")
    plt.colorbar(label="d(head)/d(leak)")
    plt.title(title)
    plt.xlabel("Leak Node Index")
    plt.ylabel("Sensor Index")
    plt.tight_layout()
    plt.savefig(out_file, dpi=180)
    plt.close()


def plot_metrics_comparison(metrics_lasso: Dict[str, float], metrics_ridge: Dict[str, float], out_file: Path):
    keys = [
        "top_1_accuracy",
        "top_3_accuracy",
        "l2_error",
        "localization_error",
        "nrmse",
    ]
    labels = ["Top-1", "Top-3", "L2", "LocErr", "NRMSE"]

    lasso_vals = [float(metrics_lasso[k]) for k in keys]
    ridge_vals = [float(metrics_ridge[k]) for k in keys]

    x = np.arange(len(keys))
    width = 0.36

    plt.figure(figsize=(8, 5))
    plt.bar(x - width / 2, lasso_vals, width=width, label="LASSO", color="#2E86AB")
    plt.bar(x + width / 2, ridge_vals, width=width, label="Ridge", color="#F18F01")
    plt.xticks(x, labels)
    plt.ylabel("Metric Value")
    plt.title("Inverse Model Metrics")
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_file, dpi=180)
    plt.close()


def plot_example_reconstruction(
    x_true: np.ndarray,
    x_lasso: np.ndarray,
    x_ridge: np.ndarray,
    out_file: Path,
    sample_idx: int = 0,
):
    """Plot one scenario's true vs predicted leak vectors."""
    sample_idx = min(sample_idx, x_true.shape[0] - 1)
    node_idx = np.arange(x_true.shape[1])

    plt.figure(figsize=(10, 5))
    plt.plot(node_idx, x_true[sample_idx], "-o", label="True", linewidth=2)
    plt.plot(node_idx, x_lasso[sample_idx], "--s", label="LASSO", linewidth=1.6)
    plt.plot(node_idx, x_ridge[sample_idx], "--^", label="Ridge", linewidth=1.6)
    plt.xlabel("Node Index")
    plt.ylabel("Leak Rate")
    plt.title(f"Leak Reconstruction (sample {sample_idx})")
    plt.legend()
    plt.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(out_file, dpi=180)
    plt.close()


def run_one_network(
    network_path: Path,
    out_dir: Path,
    sensor_count: int | None,
    train_samples: int,
    test_samples: int,
    noise_level: float,
    max_leaks: int,
    min_leak_rate: float,
    max_leak_rate: float,
    seed: int,
) -> Dict[str, float]:
    """Run forward+inverse leak detection benchmark on one network."""
    network = load_network_from_json(str(network_path))
    ensure_connected(network)
    solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)

    # Quick stability gate before expensive sensitivity analysis.
    baseline = solver.solve(network.demands, leaks=None)
    if (not baseline["converged"]) or baseline["residual"] > 1e-2:
        raise RuntimeError(
            f"Unstable baseline solve (converged={baseline['converged']}, residual={baseline['residual']:.2e})"
        )

    sensor_nodes = choose_sensor_nodes(network.num_nodes, sensor_count)
    analyzer = SensitivityAnalyzer(solver, epsilon=1e-4)
    A_result = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)
    A = A_result["A"]

    rng = np.random.RandomState(seed)
    x_train = build_synthetic_leaks(
        rng=rng,
        num_samples=train_samples,
        num_nodes=network.num_nodes,
        max_leaks=max_leaks,
        min_leak_rate=min_leak_rate,
        max_leak_rate=max_leak_rate,
    )
    x_test = build_synthetic_leaks(
        rng=rng,
        num_samples=test_samples,
        num_nodes=network.num_nodes,
        max_leaks=max_leaks,
        min_leak_rate=min_leak_rate,
        max_leak_rate=max_leak_rate,
    )

    y_train, _ = make_measurements(x_train, A, noise_level, rng)
    y_test, y_test_clean = make_measurements(x_test, A, noise_level, rng)

    lasso = LassoSolver(lambda_range=(1e-8, 1e1), cv_folds=5, n_lambdas=41, verbose=0)
    lasso.fit(A, y_train)
    x_lasso = lasso.solve(A, y_test)

    ridge = RidgeSolver(lambda_range=(1e-8, 1e1), cv_folds=5, n_lambdas=41, verbose=0, use_closed_form=True)
    ridge.fit(A, y_train)
    x_ridge = ridge.solve(A, y_test)

    metrics_lasso = LeakLocalizationMetrics.all_metrics(x_test, x_lasso, A, y_true=y_test_clean)
    metrics_ridge = LeakLocalizationMetrics.all_metrics(x_test, x_ridge, A, y_true=y_test_clean)

    case_dir = out_dir / network_path.stem
    case_dir.mkdir(parents=True, exist_ok=True)

    plot_sensitivity_heatmap(A, case_dir / "sensitivity_heatmap.png", f"Sensitivity Matrix: {network_path.stem}")
    plot_metrics_comparison(metrics_lasso, metrics_ridge, case_dir / "metrics_comparison.png")
    plot_example_reconstruction(x_test, x_lasso, x_ridge, case_dir / "example_reconstruction.png")

    row = {
        "network": network_path.stem,
        "num_nodes": int(network.num_nodes),
        "num_edges": int(network.num_edges),
        "num_sensors": int(len(sensor_nodes)),
        "A_condition_number": float(np.linalg.cond(A)),
        "lasso_lambda": float(lasso.lambda_),
        "ridge_lambda": float(ridge.lambda_),
    }

    for key, value in metrics_lasso.items():
        row[f"lasso_{key}"] = float(value)
    for key, value in metrics_ridge.items():
        row[f"ridge_{key}"] = float(value)

    return row


def plot_overall_summary(summary_df: pd.DataFrame, out_dir: Path):
    """Create overall comparison plots across all networks."""
    if summary_df.empty:
        return

    x = np.arange(len(summary_df))
    labels = summary_df["network"].tolist()

    # Top-1 comparison
    plt.figure(figsize=(12, 5))
    plt.plot(x, summary_df["lasso_top_1_accuracy"], "-o", label="LASSO Top-1")
    plt.plot(x, summary_df["ridge_top_1_accuracy"], "-s", label="Ridge Top-1")
    plt.xticks(x, labels, rotation=25, ha="right")
    plt.ylabel("Top-1 Accuracy")
    plt.title("Top-1 Accuracy Across Networks")
    plt.grid(alpha=0.25)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_dir / "overall_top1_accuracy.png", dpi=180)
    plt.close()

    # NRMSE comparison
    plt.figure(figsize=(12, 5))
    plt.plot(x, summary_df["lasso_nrmse"], "-o", label="LASSO NRMSE")
    plt.plot(x, summary_df["ridge_nrmse"], "-s", label="Ridge NRMSE")
    plt.xticks(x, labels, rotation=25, ha="right")
    plt.ylabel("NRMSE")
    plt.title("Measurement NRMSE Across Networks")
    plt.grid(alpha=0.25)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out_dir / "overall_nrmse.png", dpi=180)
    plt.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Batch forward+inverse leak detection runner")

    parser.add_argument("--networks-dir", type=str, default=str(ROOT / "data" / "networks_generated"))
    parser.add_argument("--generate-networks", type=int, default=0, help="How many new networks to create")
    parser.add_argument("--topology", type=str, choices=["random", "scale-free"], default="random")
    parser.add_argument("--num-nodes", type=int, default=12)
    parser.add_argument("--edges", type=int, default=18, help="Exact number of pipes/edges for generated networks")
    parser.add_argument("--sources", type=int, default=1, help="Number of source nodes for generated networks")
    parser.add_argument(
        "--demand-nodes",
        type=int,
        default=0,
        help="Number of demand nodes for generated networks; 0 means all non-source nodes",
    )
    parser.add_argument(
        "--demand-type",
        type=str,
        choices=["uniform", "random", "peak-valley"],
        default="random",
        help="Demand profile type for generated networks",
    )
    parser.add_argument("--demand-per-node", type=float, default=0.05)
    parser.add_argument("--demand-min", type=float, default=0.01)
    parser.add_argument("--demand-max", type=float, default=0.1)

    parser.add_argument("--max-networks", type=int, default=0, help="0 means use all available")
    parser.add_argument("--sensor-count", type=int, default=0, help="0 means all nodes")
    parser.add_argument("--train-samples", type=int, default=160)
    parser.add_argument("--test-samples", type=int, default=60)
    parser.add_argument("--max-leaks", type=int, default=3)
    parser.add_argument("--min-leak-rate", type=float, default=0.001)
    parser.add_argument("--max-leak-rate", type=float, default=0.05)
    parser.add_argument("--noise-level", type=float, default=0.02)

    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=str, default=str(ROOT / "plots" / "batch_leak_detection"))

    return parser.parse_args()


def main():
    args = parse_args()

    networks_dir = Path(args.networks_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.generate_networks > 0:
        print(f"Generating {args.generate_networks} new network(s) in {networks_dir}...")
        demand_nodes = args.demand_nodes if args.demand_nodes > 0 else args.num_nodes - args.sources
        generate_networks(
            output_dir=networks_dir,
            count=args.generate_networks,
            num_nodes=args.num_nodes,
            num_edges=args.edges,
            num_sources=args.sources,
            num_demand_nodes=demand_nodes,
            demand_type=args.demand_type,
            demand_per_node=args.demand_per_node,
            demand_min=args.demand_min,
            demand_max=args.demand_max,
            seed=args.seed,
            topology=args.topology,
        )

    network_files = sorted(networks_dir.glob("*.json"))
    if args.max_networks > 0:
        network_files = network_files[: args.max_networks]

    if not network_files:
        raise FileNotFoundError(f"No network JSON files found in {networks_dir}")

    sensor_count = None if args.sensor_count <= 0 else args.sensor_count

    rows = []
    for i, network_path in enumerate(network_files, start=1):
        print(f"[{i}/{len(network_files)}] Running {network_path.name}")
        try:
            row = run_one_network(
                network_path=network_path,
                out_dir=output_dir,
                sensor_count=sensor_count,
                train_samples=args.train_samples,
                test_samples=args.test_samples,
                noise_level=args.noise_level,
                max_leaks=args.max_leaks,
                min_leak_rate=args.min_leak_rate,
                max_leak_rate=args.max_leak_rate,
                seed=args.seed + i,
            )
            rows.append(row)
        except Exception as exc:
            print(f"  Skipped {network_path.name}: {exc}")

    summary_df = pd.DataFrame(rows)
    summary_path = output_dir / "summary.csv"
    summary_df.to_csv(summary_path, index=False)
    plot_overall_summary(summary_df, output_dir)

    print("\nBatch run complete.")
    print(f"Summary saved: {summary_path}")
    print(f"Per-network plots saved under: {output_dir}")

    if not summary_df.empty:
        print("\nMean metrics:")
        print(f"  LASSO top-1: {summary_df['lasso_top_1_accuracy'].mean():.3f}")
        print(f"  Ridge top-1: {summary_df['ridge_top_1_accuracy'].mean():.3f}")
        print(f"  LASSO nrmse: {summary_df['lasso_nrmse'].mean():.3f}")
        print(f"  Ridge nrmse: {summary_df['ridge_nrmse'].mean():.3f}")


if __name__ == "__main__":
    main()
