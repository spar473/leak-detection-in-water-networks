    #!/usr/bin/env python3
"""Generate a real-life-like network and run Ridge leak inversion.

Pipeline:
1. Generate a real-life-like network folder.
2. Generate train/test leak scenarios from that network.
3. Fit `RidgeSolver` over a configurable lambda range.
4. Solve the inverse problem on the test set and write a compact summary.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parent
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
INVERSE_MODEL_DIR = ROOT / "inverse-model"

for path in (FORWARD_MODEL_DIR, INVERSE_MODEL_DIR):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from metrics import LeakLocalizationMetrics  # noqa: E402
from solvers import RidgeSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def run_command(command: list[str]) -> None:
    """Run a child script and stream output directly to the terminal."""
    print("\n$ " + " ".join(command))
    subprocess.run(command, check=True)


def extract_vectors(df: pd.DataFrame, prefix: str) -> np.ndarray:
    """Extract columns named `<prefix>_0`, `<prefix>_1`, ... as an array."""
    values, _node_ids = extract_vectors_with_node_ids(df, prefix)
    return values


def extract_vectors_with_node_ids(df: pd.DataFrame, prefix: str) -> tuple[np.ndarray, list[int]]:
    """Extract `<prefix>_<node_id>` columns and return values plus node IDs."""
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)$")
    columns = sorted(
        [column for column in df.columns if pattern.match(column)],
        key=lambda column: int(pattern.match(column).group(1)),
    )
    if not columns:
        raise ValueError(f"No columns found with prefix {prefix!r}")
    node_ids = [int(pattern.match(column).group(1)) for column in columns]
    return df[columns].to_numpy(dtype=float), node_ids


def choose_sensor_nodes(num_nodes: int, sensor_count: int) -> list[int]:
    """Use all nodes by default, or uniformly spaced fixed sensors."""
    if sensor_count <= 0 or sensor_count >= num_nodes:
        return list(range(num_nodes))
    return np.linspace(0, num_nodes - 1, sensor_count, dtype=int).tolist()


def select_sensor_columns(values: np.ndarray, sensor_nodes: list[int]) -> np.ndarray:
    """Select measurement columns for the requested sensor nodes."""
    if values.shape[1] <= max(sensor_nodes, default=-1):
        raise ValueError(
            f"Requested sensor node {max(sensor_nodes)} but data only has {values.shape[1]} columns"
        )
    return values[:, sensor_nodes]


def plot_ridge_reconstruction(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    sensor_nodes: list[int],
    lambda_: float,
    output_file: Path,
    sample_idx: int,
) -> None:
    """Plot true versus Ridge-reconstructed leak vector for one test scenario."""
    idx = max(0, min(sample_idx, x_true.shape[0] - 1))
    nodes = np.arange(x_true.shape[1])

    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.plot(nodes, x_true[idx], "-o", linewidth=2.2, markersize=4, color="#111827", label="True leak")
    ax.plot(nodes, x_pred[idx], "--s", linewidth=1.7, markersize=3.5, color="#2563eb", label="Ridge estimate")
    for sensor_node in sensor_nodes:
        ax.axvline(sensor_node, color="#dc2626", linewidth=0.75, alpha=0.12, zorder=0)
    ax.scatter(
        sensor_nodes,
        np.zeros(len(sensor_nodes)),
        marker="v",
        s=42,
        color="#dc2626",
        label="Sensor node",
        zorder=4,
    )
    ax.set_xlabel("Node index")
    ax.set_ylabel("Leak rate")
    ax.set_title(f"Ridge leak reconstruction, sample {idx}, lambda={lambda_:.3e}")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_file, dpi=220)
    plt.close(fig)


def run_ridge_inverse(args: argparse.Namespace, network_dir: Path, scenario_dir: Path) -> dict[str, float | int | str]:
    """Fit Ridge on generated training scenarios and evaluate on test scenarios."""
    network_path = network_dir / "network.json"
    network = load_network_from_json(str(network_path))

    train_df = pd.read_csv(scenario_dir / "train.csv")
    test_df = pd.read_csv(scenario_dir / "test.csv")

    x_test = extract_vectors(test_df, "leak")
    y_train_all, train_head_nodes = extract_vectors_with_node_ids(train_df, "head_noisy")
    y_test_all, test_head_nodes = extract_vectors_with_node_ids(test_df, "head_noisy")
    y_test_clean_all, clean_head_nodes = extract_vectors_with_node_ids(test_df, "head")

    if train_head_nodes != test_head_nodes or train_head_nodes != clean_head_nodes:
        raise ValueError("Train/test head columns do not describe the same sensor nodes")

    if train_head_nodes == list(range(network.num_nodes)):
        sensor_nodes = choose_sensor_nodes(network.num_nodes, args.sensor_count)
        y_train = select_sensor_columns(y_train_all, sensor_nodes)
        y_test = select_sensor_columns(y_test_all, sensor_nodes)
        y_test_clean = select_sensor_columns(y_test_clean_all, sensor_nodes)
    else:
        sensor_nodes = train_head_nodes
        y_train = y_train_all
        y_test = y_test_all
        y_test_clean = y_test_clean_all

    solver = HydraulicSolver(network, tolerance=args.hydraulic_tolerance, relax=args.relax)
    analyzer = SensitivityAnalyzer(solver, epsilon=args.epsilon)
    A = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]

    ridge = RidgeSolver(
        lambda_range=(args.lambda_min, args.lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=args.non_negative,
        use_closed_form=True,
        verbose=1,
    )
    fit_info = ridge.fit(A, y_train)
    x_pred = ridge.solve(A, y_test)

    y_fit = x_pred @ A.T
    metrics = LeakLocalizationMetrics.all_metrics(x_test, x_pred, A, y_true=y_test_clean)

    summary: dict[str, float | int | str] = {
        "network": str(network_path),
        "scenario_dir": str(scenario_dir),
        "num_nodes": int(network.num_nodes),
        "num_edges": int(network.num_edges),
        "num_sensors": int(len(sensor_nodes)),
        "sensor_nodes": ",".join(str(node) for node in sensor_nodes),
        "train_samples": int(len(train_df)),
        "test_samples": int(len(test_df)),
        "lambda_min": float(args.lambda_min),
        "lambda_max": float(args.lambda_max),
        "n_lambdas": int(args.n_lambdas),
        "cv_folds": int(args.cv_folds),
        "ridge_lambda": float(fit_info["lambda_selected"]),
        "A_condition_number": float(np.linalg.cond(A)),
        "fit_rmse_noisy": float(np.sqrt(np.mean((y_test - y_fit) ** 2))),
    }
    summary.update({f"ridge_{key}": float(value) for key, value in metrics.items()})

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    plot_ridge_reconstruction(
        x_true=x_test,
        x_pred=x_pred,
        sensor_nodes=sensor_nodes,
        lambda_=float(fit_info["lambda_selected"]),
        output_file=output_dir / "ridge_reconstruction.png",
        sample_idx=args.example_sample,
    )
    pd.DataFrame([summary]).to_csv(output_dir / "ridge_summary.csv", index=False)
    pd.DataFrame(fit_info["cv_scores"], columns=["lambda", "cv_score"]).to_csv(
        output_dir / "ridge_cv_scores.csv",
        index=False,
    )

    print("\nRidge inverse summary")
    print(f"  selected lambda: {summary['ridge_lambda']:.6e}")
    print(f"  top-1 accuracy:  {summary['ridge_top_1_accuracy']:.6f}")
    print(f"  top-3 accuracy:  {summary['ridge_top_3_accuracy']:.6f}")
    print(f"  nrmse:           {summary['ridge_nrmse']:.6f}")
    print(f"  reconstruction:  {output_dir / 'ridge_reconstruction.png'}")
    print(f"  summary CSV:     {output_dir / 'ridge_summary.csv'}")
    print(f"  CV scores CSV:   {output_dir / 'ridge_cv_scores.csv'}")

    return summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate real-life-like data and run Ridge inverse model")
    parser.add_argument("--output-dir", type=str, default=str(ROOT / "results" / "real_life_ridge_pipeline"))
    parser.add_argument("--nodes", type=int, default=40)
    parser.add_argument("--population", type=int, default=180)
    parser.add_argument("--area-size", type=float, default=500.0)
    parser.add_argument("--meshedness", type=float, default=0.28)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--target-leakage-fraction", type=float, default=0.22)
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--leak-count", type=int, default=2)
    parser.add_argument("--noise-scale", type=float, default=1e-3)
    parser.add_argument("--lambda-min", type=float, default=1e-4)
    parser.add_argument("--lambda-max", type=float, default=1e4)
    parser.add_argument("--n-lambdas", type=int, default=25)
    parser.add_argument("--cv-folds", type=int, default=5)
    parser.add_argument("--sensor-count", type=int, default=0, help="0 means use all nodes as sensors")
    parser.add_argument("--example-sample", type=int, default=0, help="Test scenario index to plot")
    parser.add_argument("--epsilon", type=float, default=1e-4)
    parser.add_argument("--hydraulic-tolerance", type=float, default=1e-3)
    parser.add_argument("--relax", type=float, default=0.4)
    parser.add_argument("--seed", type=int, default=20260507)
    parser.add_argument("--non-negative", action="store_true", help="Clip Ridge leak estimates to be non-negative")
    return parser


def main() -> None:
    args = build_parser().parse_args()

    output_dir = Path(args.output_dir)
    network_dir = output_dir / "network"
    scenario_dir = output_dir / "scenario"

    run_command(
        [
            sys.executable,
            str(ROOT / "generate_real_life_like_network.py"),
            "--nodes",
            str(args.nodes),
            "--population",
            str(max(args.population, args.nodes - 1)),
            "--area-size",
            str(args.area_size),
            "--meshedness",
            str(args.meshedness),
            "--days",
            str(args.days),
            "--target-leakage-fraction",
            str(args.target_leakage_fraction),
            "--seed",
            str(args.seed),
            "--output",
            str(network_dir),
        ]
    )

    run_command(
        [
            sys.executable,
            str(ROOT / "data" / "real_life_like" / "generate_scenario_from_real.py"),
            "--real-folder",
            str(network_dir),
            "--out-dir",
            str(scenario_dir),
            "--train-samples",
            str(args.train_samples),
            "--test-samples",
            str(args.test_samples),
            "--leak-count",
            str(args.leak_count),
            "--noise-scale",
            str(args.noise_scale),
            "--sensor-count",
            str(args.sensor_count),
            "--seed",
            str(args.seed),
        ]
    )

    run_ridge_inverse(args, network_dir, scenario_dir)


if __name__ == "__main__":
    main()
