#!/usr/bin/env python3
"""Run inverse solvers on generated scenario CSVs and render result plots.

The script supports two modes:
- single case: pass --network and --scenario-dir
- full sweep: pass --run-sweep to process data/synthetic/sweep/n*/leaks_*

Each case writes consistent plots, metrics, and confusion matrices for both
single-leak and multi-leak scenarios.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/p4p-matplotlib-cache")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from project_paths import add_project_paths  # noqa: E402

add_project_paths()

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from metrics import LeakLocalizationMetrics  # noqa: E402
from solvers import LassoSolver, RidgeSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

SOLVER_COLORS = {"lasso": "#2E86AB", "ridge": "#F18F01"}


@dataclass(frozen=True)
class CaseResult:
    row: dict[str, float | int | str]
    lasso_confusion: np.ndarray
    ridge_confusion: np.ndarray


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


def extract_vectors(df: pd.DataFrame, prefix: str) -> np.ndarray:
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)$")
    cols = sorted(
        [col for col in df.columns if pattern.match(col)],
        key=lambda col: int(pattern.match(col).group(1)),
    )
    if not cols:
        raise ValueError(f"No columns found for prefix {prefix!r}")
    return df[cols].to_numpy(dtype=float)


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


def plot_confusion_matrix(cm: np.ndarray, out_file: Path, title: str, normalize: bool = True) -> None:
    plot_cm = cm.copy()
    if normalize:
        row_sums = plot_cm.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1.0
        plot_cm = plot_cm / row_sums

    n_classes = plot_cm.shape[0]
    fig_size = max(6.0, min(11.0, n_classes * 0.28))
    fig, ax = plt.subplots(figsize=(fig_size, fig_size * 0.86))
    image = ax.imshow(plot_cm, interpolation="nearest", cmap="Blues", vmin=0.0, vmax=1.0 if normalize else None)
    cbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("Row-normalized count" if normalize else "Count")

    tick_step = max(1, n_classes // 12)
    ticks = np.arange(0, n_classes, tick_step)
    ax.set_xticks(ticks)
    ax.set_yticks(ticks)
    ax.set_xticklabels(ticks)
    ax.set_yticklabels(ticks)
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

    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_sensitivity_heatmap(A: np.ndarray, out_file: Path, title: str) -> None:
    fig, ax = plt.subplots(figsize=(10, 5.8))
    image = ax.imshow(A, aspect="auto", cmap="coolwarm")
    cbar = fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)
    cbar.set_label("d(head) / d(leak)")
    ax.set_title(title)
    ax.set_xlabel("Leak node index")
    ax.set_ylabel("Sensor index")
    ax.grid(False)
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_metrics_comparison(metrics_lasso: dict[str, float], metrics_ridge: dict[str, float], out_file: Path) -> None:
    accuracy_keys = ["top_1_accuracy", "top_3_accuracy", "top_5_accuracy"]
    error_keys = ["l2_error", "localization_error", "nrmse"]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for ax, keys, labels, title in [
        (axes[0], accuracy_keys, ["Top-1", "Top-3", "Top-5"], "Localization accuracy"),
        (axes[1], error_keys, ["L2", "Loc. error", "NRMSE"], "Error metrics"),
    ]:
        x = np.arange(len(keys))
        width = 0.36
        ax.bar(x - width / 2, [float(metrics_lasso[k]) for k in keys], width, label="LASSO", color=SOLVER_COLORS["lasso"])
        ax.bar(x + width / 2, [float(metrics_ridge[k]) for k in keys], width, label="Ridge", color=SOLVER_COLORS["ridge"])
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_title(title)
        ax.set_ylabel("Metric value")
        ax.legend()
        ax.grid(axis="y")
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_multi_metrics_comparison(
    metrics_lasso: dict[str, float],
    metrics_ridge: dict[str, float],
    out_file: Path,
    k: int,
) -> None:
    k_label = str(k)
    keys = [f"recall@{k_label}", f"precision@{k_label}", f"f1@{k_label}", f"jaccard@{k_label}", "exact_set_accuracy"]
    labels = ["Recall", "Precision", "F1", "Jaccard", "Exact set"]

    x = np.arange(len(keys))
    width = 0.36
    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    ax.bar(x - width / 2, [float(metrics_lasso[k]) for k in keys], width, label="LASSO", color=SOLVER_COLORS["lasso"])
    ax.bar(x + width / 2, [float(metrics_ridge[k]) for k in keys], width, label="Ridge", color=SOLVER_COLORS["ridge"])
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, 1)
    ax.set_ylabel("Score")
    ax.set_title(f"Multi-leak localization metrics at k={k_label}")
    ax.legend()
    ax.grid(axis="y")
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_recall_curve(x_true: np.ndarray, predictions: dict[str, np.ndarray], out_file: Path, max_k: int = 8) -> None:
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
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def plot_example_reconstruction(
    x_true: np.ndarray,
    x_lasso: np.ndarray,
    x_ridge: np.ndarray,
    out_file: Path,
    sample_idx: int = 0,
) -> None:
    idx = min(sample_idx, x_true.shape[0] - 1)
    nodes = np.arange(x_true.shape[1])
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.plot(nodes, x_true[idx], "-o", linewidth=2.2, markersize=4, label="True", color="#222222")
    ax.plot(nodes, x_lasso[idx], "--s", linewidth=1.5, markersize=3, label="LASSO", color=SOLVER_COLORS["lasso"])
    ax.plot(nodes, x_ridge[idx], "--^", linewidth=1.5, markersize=3, label="Ridge", color=SOLVER_COLORS["ridge"])
    ax.set_xlabel("Node index")
    ax.set_ylabel("Leak rate")
    ax.set_title(f"Leak reconstruction, sample {idx}")
    ax.legend()
    fig.tight_layout()
    fig.savefig(out_file, dpi=220)
    plt.close(fig)


def fit_and_predict(A: np.ndarray, y_train: np.ndarray, y_test: np.ndarray, args: argparse.Namespace) -> tuple:
    lasso = LassoSolver(
        lambda_range=(args.lambda_min, args.lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=True,
        verbose=0,
    )
    lasso.fit(A, y_train)
    x_lasso = lasso.solve(A, y_test)

    ridge = RidgeSolver(
        lambda_range=(args.lambda_min, args.lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=True,
        verbose=0,
        use_closed_form=True,
    )
    ridge.fit(A, y_train)
    x_ridge = ridge.solve(A, y_test)

    return lasso, ridge, x_lasso, x_ridge


def run_case(network_path: Path, scenario_dir: Path, out_dir: Path, args: argparse.Namespace) -> CaseResult:
    network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)
    baseline = solver.solve(network.demands, leaks=None)
    if not baseline["converged"]:
        raise RuntimeError(f"Baseline hydraulic solve did not converge for {network_path.name}")

    train_df = load_split(scenario_dir / "train.csv")
    test_df = load_split(scenario_dir / "test.csv")
    if args.train_samples and len(train_df) > args.train_samples:
        train_df = train_df.iloc[: args.train_samples].reset_index(drop=True)
    if args.test_samples and len(test_df) > args.test_samples:
        test_df = test_df.iloc[: args.test_samples].reset_index(drop=True)

    x_train = extract_vectors(train_df, "leak")
    x_test = extract_vectors(test_df, "leak")
    y_train = extract_vectors(train_df, "head_noisy")
    y_test = extract_vectors(test_df, "head_noisy")
    y_test_clean = extract_vectors(test_df, "head")

    analyzer = SensitivityAnalyzer(solver, epsilon=args.epsilon)
    A = analyzer.compute_A(network.demands, sensor_nodes=list(range(network.num_nodes)))["A"]

    lasso, ridge, x_lasso, x_ridge = fit_and_predict(A, y_train, y_test, args)

    metrics_lasso = LeakLocalizationMetrics.all_metrics(x_test, x_lasso, A, y_true=y_test_clean)
    metrics_ridge = LeakLocalizationMetrics.all_metrics(x_test, x_ridge, A, y_true=y_test_clean)

    leak_count = infer_leak_count(x_test)
    if leak_count > 1:
        add_multi_leak_metrics(metrics_lasso, x_test, x_lasso, leak_count)
        add_multi_leak_metrics(metrics_ridge, x_test, x_ridge, leak_count)

    out_dir.mkdir(parents=True, exist_ok=True)
    case_label = f"n{network.num_nodes}, {leak_count} leak{'s' if leak_count != 1 else ''}"
    plot_sensitivity_heatmap(A, out_dir / "sensitivity_heatmap.png", f"Sensitivity matrix ({case_label})")
    plot_metrics_comparison(metrics_lasso, metrics_ridge, out_dir / "metrics_comparison.png")
    plot_example_reconstruction(x_test, x_lasso, x_ridge, out_dir / "example_reconstruction.png")
    plot_recall_curve(x_test, {"lasso": x_lasso, "ridge": x_ridge}, out_dir / "recall_curve.png", max_k=max(8, leak_count))

    if leak_count > 1:
        plot_multi_metrics_comparison(metrics_lasso, metrics_ridge, out_dir / "multi_leak_metrics.png", leak_count)

    lasso_cm = build_localization_confusion(x_test, x_lasso, network.num_nodes)
    ridge_cm = build_localization_confusion(x_test, x_ridge, network.num_nodes)
    plot_confusion_matrix(lasso_cm, out_dir / "confusion_matrix_lasso.png", f"LASSO localization confusion ({case_label})")
    plot_confusion_matrix(ridge_cm, out_dir / "confusion_matrix_ridge.png", f"Ridge localization confusion ({case_label})")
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
        "A_condition_number": float(np.linalg.cond(A)),
        "lasso_lambda": float(lasso.lambda_),
        "ridge_lambda": float(ridge.lambda_),
    }
    row.update({f"lasso_{key}": float(value) for key, value in metrics_lasso.items()})
    row.update({f"ridge_{key}": float(value) for key, value in metrics_ridge.items()})

    pd.DataFrame([row]).to_csv(out_dir / "summary.csv", index=False)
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
    image = ax.imshow(pivot.to_numpy(), aspect="auto", cmap="viridis")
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

    values = pivot.to_numpy()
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
    parser = argparse.ArgumentParser(description="Evaluate inverse models and generate consistent visualizations")
    parser.add_argument("--network", type=str, default=str(ROOT / "data" / "networks_generated_sweep" / "network_n15.json"))
    parser.add_argument("--scenario-dir", type=str, default=str(ROOT / "data" / "synthetic" / "sweep" / "n15" / "leaks_1"))
    parser.add_argument("--output-dir", type=str, default=str(ROOT / "results" / "single_leak_viz"))
    parser.add_argument("--run-sweep", action="store_true", help="Process all matching n*/leaks_* scenario directories")
    parser.add_argument("--sweep-root", type=str, default=str(ROOT / "data" / "synthetic" / "sweep"))
    parser.add_argument("--network-dir", type=str, default=str(ROOT / "data" / "networks_generated_sweep"))
    parser.add_argument("--node-counts", type=str, default=None, help="Comma-separated node counts, or omit for all")
    parser.add_argument("--leak-counts", type=str, default=None, help="Comma-separated leak counts, or omit for all")
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--cv-folds", type=int, default=3)
    parser.add_argument("--n-lambdas", type=int, default=10)
    parser.add_argument("--lambda-min", type=float, default=1e-4)
    parser.add_argument("--lambda-max", type=float, default=1e-1)
    parser.add_argument("--epsilon", type=float, default=1e-4)
    return parser


def main() -> None:
    configure_plot_style()
    args = build_parser().parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.run_sweep:
        rows = []
        cases = list(iter_sweep_cases(args))
        for index, (network_path, scenario_dir, case_out) in enumerate(cases, start=1):
            print(f"[{index}/{len(cases)}] {network_path.name} / {scenario_dir.parent.name}/{scenario_dir.name}")
            result = run_case(network_path, scenario_dir, case_out, args)
            rows.append(result.row)
        summary = pd.DataFrame(rows)
        plot_overall_summary(summary, output_dir)
        print(f"\nSaved sweep visualizations to: {output_dir}")
        print(f"Summary: {output_dir / 'summary_all.csv'}")
        if not summary.empty:
            print(summary[["num_nodes", "leak_count", "lasso_top_1_accuracy", "ridge_top_1_accuracy", "lasso_nrmse", "ridge_nrmse"]].to_string(index=False))
        return

    result = run_case(Path(args.network), Path(args.scenario_dir), output_dir, args)
    print(f"Saved visualizations to: {output_dir}")
    print(pd.DataFrame([result.row]).to_string(index=False))


if __name__ == "__main__":
    main()
