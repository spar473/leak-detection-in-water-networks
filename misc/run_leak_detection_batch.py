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

ROOT = Path(__file__).resolve().parents[1]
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
from metrics import (  # noqa: E402
    LeakLocalizationMetrics,
    compute_precision_recall_curve,
    compute_risk_curve,
    compute_roc_curve,
)
from experiments.full_experiment import ExperimentConfig, run_full_experiment  # noqa: E402
from solvers import LassoSolver, RidgeSolver  # noqa: E402
from solvers.lasso import compute_l_curve  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def ensure_connected(network) -> None:
    """Raise a clear error when a network is disconnected."""
    graph = nx.Graph()
    graph.add_nodes_from(network.nodes.tolist())
    graph.add_edges_from(network.edges.tolist())
    if not nx.is_connected(graph):
        raise ValueError("Network is disconnected; skipping invalid fixture.")


def _network_graph(network) -> nx.Graph:
    """Build a NetworkX graph in index space."""
    graph = nx.Graph()
    node_indices = list(range(network.num_nodes))
    graph.add_nodes_from(node_indices)
    node_map = {int(node_id): idx for idx, node_id in enumerate(network.nodes)}
    for src, tgt in network.edges:
        graph.add_edge(node_map[int(src)], node_map[int(tgt)])
    return graph


def choose_sensor_nodes(
    network,
    sensor_count: int | None,
    strategy: str,
    seed: int,
) -> List[int]:
    """Pick sensor nodes using a selection strategy."""
    num_nodes = network.num_nodes
    if sensor_count is None or sensor_count >= num_nodes:
        return list(range(num_nodes))

    rng = np.random.RandomState(seed)
    graph = _network_graph(network)

    if strategy == "random":
        return sorted(rng.choice(num_nodes, size=sensor_count, replace=False).tolist())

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
    sigma_abs: float,
    sigma_rel: float,
    sensor_noise_std: float,
    rng: np.random.RandomState,
) -> Tuple[np.ndarray, np.ndarray]:
    """Compute y = A x + noise and return both noisy and clean measurements."""
    y_clean = x_true @ A.T
    sensor_scales = np.ones(y_clean.shape[1])
    if sensor_noise_std > 0.0:
        sensor_scales = rng.normal(1.0, sensor_noise_std, size=y_clean.shape[1])
        sensor_scales = np.clip(sensor_scales, 0.0, None)

    noise_scale = (sigma_abs + sigma_rel * np.abs(y_clean)) * sensor_scales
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


def save_curve_csv(curve: Dict[str, np.ndarray], out_file: Path, columns: List[str]) -> None:
    out_file.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame({col: curve[col] for col in columns})
    df.to_csv(out_file, index=False)


def plot_roc_curve(curve: Dict[str, np.ndarray], out_file: Path, title: str) -> None:
    plt.figure(figsize=(6, 5))
    plt.plot(curve["fpr"], curve["tpr"], "-o", markersize=3)
    plt.plot([0, 1], [0, 1], "--", color="gray", alpha=0.5)
    plt.xlabel("False Positive Rate")
    plt.ylabel("True Positive Rate")
    plt.title(title)
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_file, dpi=180)
    plt.close()


def plot_pr_curve(curve: Dict[str, np.ndarray], out_file: Path, title: str) -> None:
    plt.figure(figsize=(6, 5))
    plt.plot(curve["recall"], curve["precision"], "-o", markersize=3)
    plt.xlabel("Recall")
    plt.ylabel("Precision")
    plt.title(title)
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out_file, dpi=180)
    plt.close()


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


def run_one_network(
    network_path: Path,
    results_dirs: Dict[str, Path],
    sensor_count: int | None,
    sensor_strategy: str,
    train_samples: int,
    test_samples: int,
    sigma_abs: float,
    sigma_rel: float,
    sensor_noise_std: float,
    max_leaks: int,
    min_leak_rate: float,
    max_leak_rate: float,
    cost_fp: float,
    cost_fn: float,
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

    sensor_nodes = choose_sensor_nodes(network, sensor_count, sensor_strategy, seed=seed)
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
    x_lasso = lasso.solve(A, y_test)

    ridge = RidgeSolver(lambda_range=(1e-4, 1e-1), cv_folds=5, verbose=0, use_closed_form=True)
    ridge.fit(A, y_train)
    x_ridge = ridge.solve(A, y_test)

    metrics_lasso = LeakLocalizationMetrics.all_metrics(x_test, x_lasso, A, y_true=y_test_clean)
    metrics_ridge = LeakLocalizationMetrics.all_metrics(x_test, x_ridge, A, y_true=y_test_clean)

    l_curve_rows = compute_l_curve(
        A,
        y_train,
        lasso.lambdas_tested,
        normalize_columns=lasso.normalize_columns,
        max_iter=lasso.max_iter,
        non_negative=lasso.non_negative,
    )
    l_curve_csv = results_dirs["l_curves"] / f"{network_path.stem}_lasso_l_curve.csv"
    l_curve_png = results_dirs["l_curves"] / f"{network_path.stem}_lasso_l_curve.png"
    pd.DataFrame(l_curve_rows).to_csv(l_curve_csv, index=False)
    plot_l_curve(l_curve_rows, l_curve_png, f"LASSO L-Curve: {network_path.stem}")

    case_dir = results_dirs["sensitivity_plots"] / network_path.stem
    case_dir.mkdir(parents=True, exist_ok=True)

    plot_sensitivity_heatmap(A, case_dir / "sensitivity_heatmap.png", f"Sensitivity Matrix: {network_path.stem}")
    plot_metrics_comparison(metrics_lasso, metrics_ridge, case_dir / "metrics_comparison.png")
    plot_example_reconstruction(x_test, x_lasso, x_ridge, case_dir / "example_reconstruction.png")

    decision_summary: Dict[str, Dict[str, float]] = {}
    for solver_name, x_pred in {"lasso": x_lasso, "ridge": x_ridge}.items():
        risk_curve = compute_risk_curve(x_test, x_pred, c_fp=cost_fp, c_fn=cost_fn)
        thresholds = risk_curve["thresholds"]
        roc_curve = compute_roc_curve(x_test, x_pred, thresholds=thresholds)
        pr_curve = compute_precision_recall_curve(x_test, x_pred, thresholds=thresholds)

        best_idx = int(np.argmin(risk_curve["risk"]))
        precision = float(risk_curve["precision"][best_idx])
        recall = float(risk_curve["recall"][best_idx])
        f1 = 2.0 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

        decision_summary[solver_name] = {
            "optimal_threshold": float(risk_curve["optimal_threshold"]),
            "risk": float(risk_curve["min_risk"]),
            "f1": f1,
            "fpr": float(risk_curve["fpr"][best_idx]),
            "fnr": float(risk_curve["fnr"][best_idx]),
        }

        roc_csv = results_dirs["roc_curves"] / f"{network_path.stem}_{solver_name}_roc.csv"
        roc_png = results_dirs["roc_curves"] / f"{network_path.stem}_{solver_name}_roc.png"
        save_curve_csv(roc_curve, roc_csv, ["thresholds", "fpr", "tpr"])
        plot_roc_curve(roc_curve, roc_png, f"ROC ({solver_name.upper()}): {network_path.stem}")

        pr_payload = {
            "thresholds": pr_curve["thresholds"],
            "precision": pr_curve["precision"],
            "recall": pr_curve["recall"],
            "fpr": roc_curve["fpr"],
            "fnr": risk_curve["fnr"],
            "risk": risk_curve["risk"],
        }
        pr_csv = results_dirs["pr_curves"] / f"{network_path.stem}_{solver_name}_pr.csv"
        pr_png = results_dirs["pr_curves"] / f"{network_path.stem}_{solver_name}_pr.png"
        save_curve_csv(pr_payload, pr_csv, ["thresholds", "precision", "recall", "fpr", "fnr", "risk"])
        plot_pr_curve(pr_curve, pr_png, f"PR ({solver_name.upper()}): {network_path.stem}")

    row = {
        "network": network_path.stem,
        "num_nodes": int(network.num_nodes),
        "num_edges": int(network.num_edges),
        "num_sensors": int(len(sensor_nodes)),
        "A_condition_number": float(np.linalg.cond(A)),
        "lasso_lambda": float(lasso.lambda_),
        "ridge_lambda": float(ridge.lambda_),
        "lasso_opt_threshold": decision_summary["lasso"]["optimal_threshold"],
        "ridge_opt_threshold": decision_summary["ridge"]["optimal_threshold"],
        "lasso_f1": decision_summary["lasso"]["f1"],
        "ridge_f1": decision_summary["ridge"]["f1"],
        "lasso_fpr": decision_summary["lasso"]["fpr"],
        "ridge_fpr": decision_summary["ridge"]["fpr"],
        "lasso_fnr": decision_summary["lasso"]["fnr"],
        "ridge_fnr": decision_summary["ridge"]["fnr"],
        "lasso_risk": decision_summary["lasso"]["risk"],
        "ridge_risk": decision_summary["ridge"]["risk"],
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
    parser.add_argument(
        "--sensor-strategy",
        type=str,
        choices=["random", "high-degree", "centrality", "clustered"],
        default="random",
        help="Sensor placement strategy",
    )
    parser.add_argument("--train-samples", type=int, default=160)
    parser.add_argument("--test-samples", type=int, default=60)
    parser.add_argument("--max-leaks", type=int, default=3)
    parser.add_argument("--min-leak-rate", type=float, default=0.001)
    parser.add_argument("--max-leak-rate", type=float, default=0.05)
    parser.add_argument("--noise-level", type=float, default=0.02, help="Legacy relative noise scale")
    parser.add_argument("--sigma-abs", type=float, default=0.0, help="Absolute noise floor")
    parser.add_argument("--sigma-rel", type=float, default=None, help="Relative noise scale")
    parser.add_argument("--sensor-noise-std", type=float, default=0.0, help="Per-sensor noise std")
    parser.add_argument("--cost-fp", type=float, default=1.0, help="False positive cost")
    parser.add_argument("--cost-fn", type=float, default=5.0, help="False negative cost")

    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=str, default=str(ROOT / "results"))
    parser.add_argument(
        "--research-pipeline",
        action="store_true",
        help="Use run_full_experiment with standardized schema and diagnostics",
    )
    parser.add_argument(
        "--experiment-name-prefix",
        type=str,
        default="batch_research",
        help="Prefix for research experiment folder names",
    )

    return parser.parse_args()


def main():
    args = parse_args()

    networks_dir = Path(args.networks_dir)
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
    sigma_rel = args.sigma_rel if args.sigma_rel is not None else args.noise_level

    rows = []
    if args.research_pipeline:
        for i, network_path in enumerate(network_files, start=1):
            print(f"[{i}/{len(network_files)}] Research pipeline: {network_path.name}")
            try:
                experiment_name = f"{args.experiment_name_prefix}_{network_path.stem}"
                cfg = ExperimentConfig(
                    experiment_name=experiment_name,
                    network_path=str(network_path),
                    output_root=str(output_dir),
                    sensor_count=args.sensor_count,
                    sensor_strategy=args.sensor_strategy,
                    train_samples=args.train_samples,
                    val_samples=max(16, args.train_samples // 2),
                    test_samples=args.test_samples,
                    noise_sigma_abs=args.sigma_abs,
                    noise_sigma_rel=sigma_rel,
                    sensor_noise_std=args.sensor_noise_std,
                    min_leaks=1,
                    max_leaks=args.max_leaks,
                    min_leak_rate=args.min_leak_rate,
                    max_leak_rate=args.max_leak_rate,
                    seed=args.seed + i,
                )
                result = run_full_experiment(cfg)
                rows.append(
                    {
                        "network": network_path.stem,
                        "experiment": experiment_name,
                        "summary_csv": result["summary_csv"],
                        "rank": result["topology"]["rank"],
                        "condition_number": result["topology"]["condition_number"],
                        "effective_degrees_of_freedom": result["topology"]["effective_degrees_of_freedom"],
                    }
                )
            except Exception as exc:
                print(f"  Research pipeline failed for {network_path.name}: {exc}")

        summary_df = pd.DataFrame(rows)
        summary_path = output_dir / "research_pipeline_summary.csv"
        summary_df.to_csv(summary_path, index=False)
        print("\nResearch batch run complete.")
        print(f"Research summary saved: {summary_path}")
        return

    for i, network_path in enumerate(network_files, start=1):
        print(f"[{i}/{len(network_files)}] Running {network_path.name}")
        try:
            row = run_one_network(
                network_path=network_path,
                results_dirs=results_dirs,
                sensor_count=sensor_count,
                sensor_strategy=args.sensor_strategy,
                train_samples=args.train_samples,
                test_samples=args.test_samples,
                sigma_abs=args.sigma_abs,
                sigma_rel=sigma_rel,
                sensor_noise_std=args.sensor_noise_std,
                max_leaks=args.max_leaks,
                min_leak_rate=args.min_leak_rate,
                max_leak_rate=args.max_leak_rate,
                cost_fp=args.cost_fp,
                cost_fn=args.cost_fn,
                seed=args.seed + i,
            )
            rows.append(row)
        except Exception as exc:
            print(f"  Skipped {network_path.name}: {exc}")

    summary_df = pd.DataFrame(rows)
    summary_path = output_dir / "summary.csv"
    summary_df.to_csv(summary_path, index=False)
    plot_overall_summary(summary_df, results_dirs["sensitivity_plots"])

    print("\nBatch run complete.")
    print(f"Summary saved: {summary_path}")
    print(f"Per-network plots saved under: {results_dirs['sensitivity_plots']}")

    if not summary_df.empty:
        print("\nMean metrics:")
        print(f"  LASSO top-1: {summary_df['lasso_top_1_accuracy'].mean():.3f}")
        print(f"  Ridge top-1: {summary_df['ridge_top_1_accuracy'].mean():.3f}")
        print(f"  LASSO nrmse: {summary_df['lasso_nrmse'].mean():.3f}")
        print(f"  Ridge nrmse: {summary_df['ridge_nrmse'].mean():.3f}")


if __name__ == "__main__":
    main()
