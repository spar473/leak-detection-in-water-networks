#!/usr/bin/env python3
"""Compare LASSO vs Ridge as leak/no-leak classifiers.

This script treats the inverse-model output as a node-level classification
score. It fits LASSO and Ridge on the same scenario data, sweeps decision
thresholds over predicted leak magnitudes, and reports false-positive /
false-negative tradeoffs.
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
INVERSE_MODEL_DIR = ROOT / "inverse-model"

for path in (FORWARD_MODEL_DIR, INVERSE_MODEL_DIR):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)


DEFAULT_NETWORK = ROOT / "data" / "real_life_like" / "network.json"
DEFAULT_SCENARIO_DIR = ROOT / "data" / "real_life_like" / "scenario_n40_2leaks"
DEFAULT_OUTPUT_DIR = ROOT / "results" / "lasso_ridge_classification"


def load_runtime_dependencies() -> None:
    """Import scientific/model packages only when the experiment is run."""
    global matplotlib, plt, np, pd
    global SensitivityAnalyzer, HydraulicSolver, LeakLocalizationMetrics
    global LassoSolver, RidgeSolver, ElasticNet, ConvergenceWarning, warnings, load_network_from_json

    import matplotlib
    import warnings

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    from core.sensitivity import SensitivityAnalyzer
    from core.solver import HydraulicSolver
    from metrics import LeakLocalizationMetrics
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.linear_model import ElasticNet
    from solvers import LassoSolver, RidgeSolver
    from utils.loaders import load_network_from_json


def extract_vectors_with_node_ids(df: pd.DataFrame, prefix: str) -> tuple[np.ndarray, list[int]]:
    """Extract columns named `<prefix>_<node_id>` in node-id order."""
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)$")
    columns = sorted(
        [column for column in df.columns if pattern.match(column)],
        key=lambda column: int(pattern.match(column).group(1)),
    )
    if not columns:
        raise ValueError(f"No columns found with prefix {prefix!r}")
    node_ids = [int(pattern.match(column).group(1)) for column in columns]
    return df[columns].to_numpy(dtype=float), node_ids


def load_scenario(scenario_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    train_path = scenario_dir / "train.csv"
    test_path = scenario_dir / "test.csv"
    if not train_path.exists() or not test_path.exists():
        raise FileNotFoundError(
            f"Expected train.csv and test.csv in {scenario_dir}. "
            "Generate them first with generate_dataset_sweep.py."
        )
    return pd.read_csv(train_path), pd.read_csv(test_path)


def load_scenario_metadata(scenario_dir: Path) -> dict:
    metadata_path = scenario_dir / "metadata.json"
    if not metadata_path.exists():
        return {}
    return json.loads(metadata_path.read_text(encoding="utf-8"))


def load_or_compute_sensitivity(
    scenario_dir: Path,
    network,
    sensor_nodes: list[int],
    args: argparse.Namespace,
    epsilon: float,
) -> np.ndarray:
    """Use saved generation-time A when available, otherwise recompute it."""
    saved_a = scenario_dir / "sensitivity_A.npy"
    if saved_a.exists() and not args.recompute_sensitivity:
        A = np.load(saved_a)
        if A.shape == (len(sensor_nodes), network.num_nodes):
            return A
        print(f"Ignoring saved sensitivity_A.npy with unexpected shape {A.shape}")

    solver = HydraulicSolver(network, tolerance=args.hydraulic_tolerance, relax=args.relax)
    analyzer = SensitivityAnalyzer(solver, epsilon=epsilon)
    return analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]


def preprocess_sensor_space(
    A: np.ndarray,
    y_train: np.ndarray,
    y_test: np.ndarray,
    y_test_clean: np.ndarray,
    method: str,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Apply the same sensor-space transformation to A and observed residuals."""
    if method == "none":
        return A, y_train, y_test, y_test_clean
    if method != "demean":
        raise ValueError(f"Unknown sensor preprocessing method: {method}")

    A_processed = A - A.mean(axis=0, keepdims=True)
    y_train_processed = y_train - y_train.mean(axis=1, keepdims=True)
    y_test_processed = y_test - y_test.mean(axis=1, keepdims=True)
    y_test_clean_processed = y_test_clean - y_test_clean.mean(axis=1, keepdims=True)
    return A_processed, y_train_processed, y_test_processed, y_test_clean_processed


def build_thresholds(scores: np.ndarray, n_thresholds: int) -> np.ndarray:
    """Create a compact threshold grid from predicted score magnitudes."""
    score_values = np.abs(scores).ravel()
    positive = score_values[score_values > 0]
    if positive.size == 0:
        return np.array([0.0], dtype=float)

    quantiles = np.linspace(0.0, 1.0, max(2, n_thresholds))
    thresholds = np.quantile(positive, quantiles)
    thresholds = np.unique(np.concatenate([[0.0], thresholds]))
    return thresholds.astype(float)


def classification_rows(
    model_name: str,
    x_true: np.ndarray,
    x_pred: np.ndarray,
    thresholds: np.ndarray,
    true_threshold: float,
    false_positive_cost: float,
    false_negative_cost: float,
) -> list[dict[str, float | str]]:
    """Compute node-level classification metrics for each threshold."""
    true_label = x_true > true_threshold
    pred_score = np.abs(x_pred)
    rows: list[dict[str, float | str]] = []

    for threshold in thresholds:
        pred_label = pred_score > threshold

        tp = int(np.logical_and(true_label, pred_label).sum())
        tn = int(np.logical_and(~true_label, ~pred_label).sum())
        fp = int(np.logical_and(~true_label, pred_label).sum())
        fn = int(np.logical_and(true_label, ~pred_label).sum())

        precision = tp / max(tp + fp, 1)
        recall = tp / max(tp + fn, 1)
        specificity = tn / max(tn + fp, 1)
        fpr = fp / max(fp + tn, 1)
        fnr = fn / max(fn + tp, 1)
        f1 = 0.0 if precision + recall == 0 else 2.0 * precision * recall / (precision + recall)
        accuracy = (tp + tn) / max(tp + tn + fp + fn, 1)
        balanced_accuracy = 0.5 * (recall + specificity)
        expected_cost = false_positive_cost * fp + false_negative_cost * fn

        rows.append(
            {
                "model": model_name,
                "threshold": float(threshold),
                "tp": tp,
                "tn": tn,
                "fp": fp,
                "fn": fn,
                "precision": float(precision),
                "recall": float(recall),
                "specificity": float(specificity),
                "false_positive_rate": float(fpr),
                "false_negative_rate": float(fnr),
                "f1": float(f1),
                "accuracy": float(accuracy),
                "balanced_accuracy": float(balanced_accuracy),
                "expected_cost": float(expected_cost),
            }
        )

    return rows


def topk_accuracy_for_predictions(x_true: np.ndarray, x_pred: np.ndarray, k: int, true_threshold: float) -> float:
    """Fraction of samples whose true leak nodes are all in the top-k scores."""
    if x_true.ndim == 1:
        x_true = x_true.reshape(1, -1)
        x_pred = x_pred.reshape(1, -1)

    successes = []
    for true_row, pred_row in zip(x_true, x_pred):
        true_nodes = np.where(true_row > true_threshold)[0]
        if len(true_nodes) == 0:
            continue
        ranked = np.argsort(-np.abs(pred_row))[: max(k, len(true_nodes))]
        successes.append(bool(np.all(np.isin(true_nodes, ranked))))
    return float(np.mean(successes)) if successes else 0.0


def score_rows_for_lambda(
    model_name: str,
    lambda_: float,
    x_true: np.ndarray,
    x_pred: np.ndarray,
    args: argparse.Namespace,
    l1_ratio: float | None = None,
) -> list[dict[str, float | str]]:
    thresholds = build_thresholds(x_pred, args.n_thresholds)
    rows = classification_rows(
        model_name,
        x_true,
        x_pred,
        thresholds,
        args.true_threshold,
        args.false_positive_cost,
        args.false_negative_cost,
    )
    for row in rows:
        row["lambda"] = float(lambda_)
        row["l1_ratio"] = float(l1_ratio) if l1_ratio is not None else np.nan
        row["top_1_accuracy"] = topk_accuracy_for_predictions(x_true, x_pred, 1, args.true_threshold)
        row["top_3_accuracy"] = topk_accuracy_for_predictions(x_true, x_pred, 3, args.true_threshold)
    return rows


def choose_best_lambda(validation_scores: pd.DataFrame, metric: str) -> pd.Series:
    """Choose lambda/threshold using validation leak-classification performance."""
    if metric == "expected_cost":
        ordered = validation_scores.sort_values(
            ["model", "expected_cost", "false_negative_rate", "false_positive_rate"]
        )
    elif metric == "recall":
        ordered = validation_scores.sort_values(
            ["model", "recall", "precision", "false_positive_rate"],
            ascending=[True, False, False, True],
        )
    elif metric == "precision":
        ordered = validation_scores.sort_values(
            ["model", "precision", "recall", "false_negative_rate"],
            ascending=[True, False, False, True],
        )
    elif metric == "top1":
        ordered = validation_scores.sort_values(
            ["model", "top_1_accuracy", "top_3_accuracy", "f1"],
            ascending=[True, False, False, False],
        )
    elif metric == "top3":
        ordered = validation_scores.sort_values(
            ["model", "top_3_accuracy", "top_1_accuracy", "f1"],
            ascending=[True, False, False, False],
        )
    else:
        ordered = validation_scores.sort_values(
            ["model", "f1", "recall", "precision"],
            ascending=[True, False, False, False],
        )
    return ordered.groupby("model").head(1).set_index("model")


def parse_l1_ratios(text: str) -> list[float]:
    ratios = [float(item.strip()) for item in text.split(",") if item.strip()]
    if not ratios:
        raise ValueError("--elastic-net-l1-ratios must include at least one value")
    for ratio in ratios:
        if not 0.0 < ratio <= 1.0:
            raise ValueError("Elastic Net l1_ratio values must be in (0, 1]")
    return ratios


def solve_elastic_net(A: np.ndarray, y: np.ndarray, alpha: float, l1_ratio: float, non_negative: bool) -> np.ndarray:
    """Solve Elastic Net independently for each scenario."""
    single_scenario = y.ndim == 1
    if single_scenario:
        y = y.reshape(1, -1)

    x_solutions = np.zeros((y.shape[0], A.shape[1]), dtype=float)
    for scenario_idx, y_scenario in enumerate(y):
        model = ElasticNet(
            alpha=alpha,
            l1_ratio=l1_ratio,
            fit_intercept=False,
            positive=non_negative,
            max_iter=50000,
            selection="cyclic",
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=ConvergenceWarning)
            model.fit(A, y_scenario)
        x_solutions[scenario_idx] = model.coef_

    return x_solutions[0] if single_scenario else x_solutions


def solve_small_nonnegative_least_squares(A_subset: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Solve a tiny non-negative least-squares problem by active-set enumeration."""
    n_columns = A_subset.shape[1]
    best_rates = np.zeros(n_columns, dtype=float)
    best_residual = float(np.linalg.norm(y))

    for active_size in range(1, n_columns + 1):
        for active in itertools.combinations(range(n_columns), active_size):
            active = tuple(active)
            active_rates, *_ = np.linalg.lstsq(A_subset[:, active], y, rcond=None)
            if np.any(active_rates < -1e-12):
                continue
            rates = np.zeros(n_columns, dtype=float)
            rates[list(active)] = np.maximum(active_rates, 0.0)
            residual = float(np.linalg.norm(y - A_subset @ rates))
            if residual < best_residual:
                best_rates = rates
                best_residual = residual

    return best_rates


def refine_predictions_with_candidate_residuals(
    A: np.ndarray,
    y: np.ndarray,
    predictions: dict[str, np.ndarray],
    fit_info: dict[str, dict],
    candidate_k: int,
    non_negative: bool,
    output_dir: Path,
    refine_leaks: int,
) -> tuple[dict[str, np.ndarray], dict[str, dict]]:
    """Use model top-k nodes as candidates, then pick the best residual fit."""
    if candidate_k <= 0:
        return predictions, fit_info
    if refine_leaks <= 0:
        raise ValueError("--candidate-refine-leaks must be positive")

    refined_predictions = dict(predictions)
    refined_fit_info = {model: dict(info) for model, info in fit_info.items()}
    candidate_rows = []
    column_denoms = np.sum(A * A, axis=0)

    for model_name, x_pred in predictions.items():
        refined_name = f"{model_name}_refined_k{candidate_k}_m{refine_leaks}"
        refined = np.zeros_like(x_pred)

        for sample_idx, (prediction_row, y_row) in enumerate(zip(x_pred, y)):
            candidate_nodes = np.argsort(-np.abs(prediction_row))[:candidate_k]
            combo_size = min(refine_leaks, len(candidate_nodes))
            candidate_sets = itertools.combinations([int(node) for node in candidate_nodes], combo_size)
            best_nodes: tuple[int, ...] = (int(candidate_nodes[0]),)
            best_rates = np.array([0.0], dtype=float)
            best_residual = float("inf")

            for rank, nodes in enumerate(candidate_sets, start=1):
                A_subset = A[:, nodes]
                if combo_size == 1:
                    denom = float(column_denoms[nodes[0]])
                    rates = np.array([0.0 if denom <= 1e-20 else float((A[:, nodes[0]] @ y_row) / denom)])
                    if non_negative:
                        rates = np.maximum(rates, 0.0)
                elif non_negative:
                    rates = solve_small_nonnegative_least_squares(A_subset, y_row)
                else:
                    rates, *_ = np.linalg.lstsq(A_subset, y_row, rcond=None)
                residual = float(np.linalg.norm(y_row - A_subset @ rates))
                candidate_rows.append(
                    {
                        "sample": sample_idx,
                        "source_model": model_name,
                        "refined_model": refined_name,
                        "candidate_set_rank": rank,
                        "candidate_nodes": ",".join(str(node) for node in nodes),
                        "source_scores": ",".join(f"{abs(prediction_row[node]):.12g}" for node in nodes),
                        "candidate_leak_rates": ",".join(f"{rate:.12g}" for rate in rates),
                        "residual_norm": residual,
                    }
                )
                if residual < best_residual:
                    best_nodes = nodes
                    best_rates = rates
                    best_residual = residual

            for node, rate in zip(best_nodes, best_rates):
                refined[sample_idx, node] = rate

        refined_predictions[refined_name] = refined
        refined_fit_info[refined_name] = {
            **refined_fit_info[model_name],
            "source_model": model_name,
            "candidate_refine_k": candidate_k,
            "candidate_refine_leaks": refine_leaks,
            "selection_metric": f"{fit_info[model_name]['selection_metric']} + candidate residual refinement",
        }

    pd.DataFrame(candidate_rows).to_csv(output_dir / "candidate_refinement.csv", index=False)
    return refined_predictions, refined_fit_info


def predict_with_selected_lambdas(
    A: np.ndarray,
    x_validation: np.ndarray,
    y_validation: np.ndarray,
    y_test: np.ndarray,
    args: argparse.Namespace,
) -> tuple[dict[str, np.ndarray], dict[str, dict], pd.DataFrame]:
    non_negative = not args.allow_negative
    lambda_grids = {
        "lasso": np.logspace(np.log10(args.lasso_lambda_min), np.log10(args.lasso_lambda_max), args.n_lambdas),
        "ridge": np.logspace(np.log10(args.ridge_lambda_min), np.log10(args.ridge_lambda_max), args.n_lambdas),
        "elastic_net": np.logspace(
            np.log10(args.elastic_net_lambda_min),
            np.log10(args.elastic_net_lambda_max),
            args.n_lambdas,
        ),
    }
    elastic_l1_ratios = parse_l1_ratios(args.elastic_net_l1_ratios)

    lasso = LassoSolver(
        lambda_range=(args.lasso_lambda_min, args.lasso_lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=non_negative,
        normalize_columns=not args.disable_lasso_normalization,
        verbose=1,
    )
    ridge = RidgeSolver(
        lambda_range=(args.ridge_lambda_min, args.ridge_lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=non_negative,
        use_closed_form=True,
        verbose=1,
    )

    # LASSO needs its column-scaling state initialised before solve_with_lambda.
    lasso._scale_A(A, fit=True)

    validation_rows = []
    validation_predictions = {}
    for model_name, solver in [("lasso", lasso), ("ridge", ridge)]:
        for lambda_ in lambda_grids[model_name]:
            x_pred = solver.solve_with_lambda(A, y_validation, float(lambda_))
            validation_predictions[(model_name, float(lambda_))] = x_pred
            validation_rows.extend(score_rows_for_lambda(model_name, float(lambda_), x_validation, x_pred, args))

    if not args.skip_elastic_net:
        for lambda_ in lambda_grids["elastic_net"]:
            for l1_ratio in elastic_l1_ratios:
                x_pred = solve_elastic_net(
                    A,
                    y_validation,
                    alpha=float(lambda_),
                    l1_ratio=float(l1_ratio),
                    non_negative=non_negative,
                )
                validation_predictions[("elastic_net", float(lambda_), float(l1_ratio))] = x_pred
                validation_rows.extend(
                    score_rows_for_lambda(
                        "elastic_net",
                        float(lambda_),
                        x_validation,
                        x_pred,
                        args,
                        l1_ratio=float(l1_ratio),
                    )
                )

    validation_scores = pd.DataFrame(validation_rows)
    best_by_model = choose_best_lambda(validation_scores, args.lambda_selection_metric)

    selected_lasso_lambda = float(best_by_model.loc["lasso", "lambda"])
    selected_ridge_lambda = float(best_by_model.loc["ridge", "lambda"])
    predictions = {
        "lasso": lasso.solve_with_lambda(A, y_test, selected_lasso_lambda),
        "ridge": ridge.solve_with_lambda(A, y_test, selected_ridge_lambda),
    }
    fit_info = {
        "lasso": {
            "lambda_selected": selected_lasso_lambda,
            "threshold_selected": float(best_by_model.loc["lasso", "threshold"]),
            "selection_metric": args.lambda_selection_metric,
            "lambda_range": (args.lasso_lambda_min, args.lasso_lambda_max),
            "n_lambdas": args.n_lambdas,
            "validation_f1": float(best_by_model.loc["lasso", "f1"]),
            "validation_recall": float(best_by_model.loc["lasso", "recall"]),
            "validation_precision": float(best_by_model.loc["lasso", "precision"]),
            "validation_expected_cost": float(best_by_model.loc["lasso", "expected_cost"]),
            "validation_top_1_accuracy": float(best_by_model.loc["lasso", "top_1_accuracy"]),
            "validation_top_3_accuracy": float(best_by_model.loc["lasso", "top_3_accuracy"]),
        },
        "ridge": {
            "lambda_selected": selected_ridge_lambda,
            "threshold_selected": float(best_by_model.loc["ridge", "threshold"]),
            "selection_metric": args.lambda_selection_metric,
            "lambda_range": (args.ridge_lambda_min, args.ridge_lambda_max),
            "n_lambdas": args.n_lambdas,
            "validation_f1": float(best_by_model.loc["ridge", "f1"]),
            "validation_recall": float(best_by_model.loc["ridge", "recall"]),
            "validation_precision": float(best_by_model.loc["ridge", "precision"]),
            "validation_expected_cost": float(best_by_model.loc["ridge", "expected_cost"]),
            "validation_top_1_accuracy": float(best_by_model.loc["ridge", "top_1_accuracy"]),
            "validation_top_3_accuracy": float(best_by_model.loc["ridge", "top_3_accuracy"]),
        },
    }
    if not args.skip_elastic_net:
        selected_en_lambda = float(best_by_model.loc["elastic_net", "lambda"])
        selected_en_l1_ratio = float(best_by_model.loc["elastic_net", "l1_ratio"])
        predictions["elastic_net"] = solve_elastic_net(
            A,
            y_test,
            alpha=selected_en_lambda,
            l1_ratio=selected_en_l1_ratio,
            non_negative=non_negative,
        )
        fit_info["elastic_net"] = {
            "lambda_selected": selected_en_lambda,
            "threshold_selected": float(best_by_model.loc["elastic_net", "threshold"]),
            "l1_ratio_selected": selected_en_l1_ratio,
            "selection_metric": args.lambda_selection_metric,
            "lambda_range": (args.elastic_net_lambda_min, args.elastic_net_lambda_max),
            "l1_ratio_grid": elastic_l1_ratios,
            "n_lambdas": args.n_lambdas,
            "validation_f1": float(best_by_model.loc["elastic_net", "f1"]),
            "validation_recall": float(best_by_model.loc["elastic_net", "recall"]),
            "validation_precision": float(best_by_model.loc["elastic_net", "precision"]),
            "validation_expected_cost": float(best_by_model.loc["elastic_net", "expected_cost"]),
            "validation_top_1_accuracy": float(best_by_model.loc["elastic_net", "top_1_accuracy"]),
            "validation_top_3_accuracy": float(best_by_model.loc["elastic_net", "top_3_accuracy"]),
        }
    return predictions, fit_info, validation_scores


def reconstruction_summary(
    x_true: np.ndarray,
    predictions: dict[str, np.ndarray],
    A: np.ndarray,
    y_test_clean: np.ndarray,
    fit_info: dict[str, dict],
    true_threshold: float,
) -> pd.DataFrame:
    rows = []
    for model_name, x_pred in predictions.items():
        metrics = LeakLocalizationMetrics.all_metrics(x_true, x_pred, A, y_true=y_test_clean)
        exact_support_hits = []
        partial_support_hits = []
        for true_row, pred_row in zip(x_true, x_pred):
            true_nodes = set(np.where(true_row > true_threshold)[0])
            if not true_nodes:
                continue
            predicted_nodes = set(np.argsort(-np.abs(pred_row))[: len(true_nodes)])
            exact_support_hits.append(predicted_nodes == true_nodes)
            partial_support_hits.append(bool(predicted_nodes & true_nodes))
        rows.append(
            {
                "model": model_name,
                "lambda_selected": float(fit_info[model_name]["lambda_selected"]),
                "l1_ratio_selected": (
                    float(fit_info[model_name]["l1_ratio_selected"])
                    if "l1_ratio_selected" in fit_info[model_name]
                    else np.nan
                ),
                "top_1_accuracy": float(metrics["top_1_accuracy"]),
                "top_3_accuracy": float(metrics["top_3_accuracy"]),
                "exact_support_accuracy": float(np.mean(exact_support_hits)) if exact_support_hits else 0.0,
                "partial_support_accuracy": float(np.mean(partial_support_hits)) if partial_support_hits else 0.0,
                "l2_error": float(metrics["l2_error"]),
                "nrmse": float(metrics["nrmse"]),
                "sparsity_true": float(metrics["sparsity_true"]),
                "sparsity_pred": float(metrics["sparsity_pred"]),
            }
        )
    return pd.DataFrame(rows)


def write_predictions(output_dir: Path, x_true: np.ndarray, predictions: dict[str, np.ndarray]) -> None:
    rows = []
    for sample_idx in range(x_true.shape[0]):
        for node_idx in range(x_true.shape[1]):
            row = {
                "sample": sample_idx,
                "node": node_idx,
                "true_leak": float(x_true[sample_idx, node_idx]),
            }
            for model_name, x_pred in predictions.items():
                row[f"{model_name}_pred"] = float(x_pred[sample_idx, node_idx])
                row[f"{model_name}_score"] = float(abs(x_pred[sample_idx, node_idx]))
            rows.append(row)
    pd.DataFrame(rows).to_csv(output_dir / "node_predictions.csv", index=False)


def plot_threshold_tradeoff(results: pd.DataFrame, output_dir: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11.2, 4.8))

    for model_name, group in results.groupby("model"):
        ordered = group.sort_values("threshold")
        axes[0].plot(
            ordered["threshold"],
            ordered["false_positive_rate"],
            marker="o",
            linewidth=1.8,
            label=f"{model_name} FPR",
        )
        axes[0].plot(
            ordered["threshold"],
            ordered["false_negative_rate"],
            marker="s",
            linewidth=1.8,
            linestyle="--",
            label=f"{model_name} FNR",
        )
        axes[1].plot(
            ordered["recall"],
            ordered["precision"],
            marker="o",
            linewidth=1.8,
            label=model_name,
        )

    axes[0].set_xscale("symlog", linthresh=1e-12)
    axes[0].set_xlabel("Classification threshold on predicted leak magnitude")
    axes[0].set_ylabel("Rate")
    axes[0].set_title("False-positive / false-negative tradeoff")
    axes[0].legend(fontsize=8)
    axes[0].grid(alpha=0.25)

    axes[1].set_xlabel("Recall")
    axes[1].set_ylabel("Precision")
    axes[1].set_xlim(0, 1.02)
    axes[1].set_ylim(0, 1.02)
    axes[1].set_title("Precision-recall curve")
    axes[1].legend()
    axes[1].grid(alpha=0.25)

    fig.tight_layout()
    fig.savefig(output_dir / "classification_threshold_tradeoff.png", dpi=220)
    plt.close(fig)


def plot_best_confusion(results: pd.DataFrame, output_dir: Path) -> None:
    best = results.sort_values(["model", "expected_cost", "false_negative_rate"]).groupby("model").head(1)
    labels = ["TN", "FP", "FN", "TP"]
    fig, axes = plt.subplots(1, len(best), figsize=(5.2 * len(best), 4.2))
    if len(best) == 1:
        axes = [axes]

    for ax, row in zip(axes, best.itertuples(index=False)):
        matrix = np.array([[row.tn, row.fp], [row.fn, row.tp]], dtype=float)
        image = ax.imshow(matrix, cmap="Blues")
        ax.set_xticks([0, 1])
        ax.set_yticks([0, 1])
        ax.set_xticklabels(["Pred no leak", "Pred leak"])
        ax.set_yticklabels(["True no leak", "True leak"])
        ax.set_title(f"{row.model}: threshold={row.threshold:.3e}")
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{int(matrix[i, j])}", ha="center", va="center", color="#111827")
        fig.colorbar(image, ax=ax, fraction=0.046, pad=0.04)

    fig.tight_layout()
    fig.savefig(output_dir / "best_threshold_confusion.png", dpi=220)
    plt.close(fig)


def plot_reconstruction(
    x_true: np.ndarray,
    predictions: dict[str, np.ndarray],
    output_dir: Path,
    sample_idx: int,
    selected_info: dict[str, dict],
    plot_models: set[str] | None = None,
    sensor_nodes: list[int] | None = None,
) -> None:
    """Plot true and estimated leak vectors for one test scenario."""
    idx = max(0, min(sample_idx, x_true.shape[0] - 1))
    nodes = np.arange(x_true.shape[1])

    fig, ax = plt.subplots(figsize=(10.5, 4.8))
    ax.plot(nodes, x_true[idx], "-o", linewidth=2.2, markersize=4, color="#111827", label="True leak")
    colors = {
        "lasso": "#2563eb",
        "ridge": "#dc2626",
        "elastic_net": "#7c3aed",
        "lasso_refined": "#0891b2",
        "ridge_refined": "#f97316",
        "elastic_net_refined": "#9333ea",
    }
    markers = {
        "lasso": "s",
        "ridge": "^",
        "elastic_net": "P",
        "lasso_refined": "D",
        "ridge_refined": "X",
        "elastic_net_refined": "P",
    }
    for model_name, x_pred in predictions.items():
        if plot_models is not None and model_name not in plot_models:
            continue
        style_key = model_name
        if model_name.startswith("lasso_refined"):
            style_key = "lasso_refined"
        elif model_name.startswith("ridge_refined"):
            style_key = "ridge_refined"
        elif model_name.startswith("elastic_net_refined"):
            style_key = "elastic_net_refined"
        lambda_ = float(selected_info[model_name]["lambda_selected"])
        if model_name == "elastic_net":
            label = f"ELASTIC NET alpha={lambda_:.1e}, l1={float(selected_info[model_name]['l1_ratio_selected']):.2f}"
        elif lambda_ > 0:
            label = f"{model_name.upper()} lambda={lambda_:.1e}"
        else:
            label = model_name.upper()
        ax.plot(
            nodes,
            x_pred[idx],
            "--",
            marker=markers.get(style_key, "o"),
            linewidth=1.7,
            markersize=3.5,
            color=colors.get(style_key, "#059669"),
            label=label,
        )

    if sensor_nodes:
        sensor_y = np.full(len(sensor_nodes), -0.00005)
        ax.scatter(
            sensor_nodes,
            sensor_y,
            marker="v",
            s=42,
            color="#475569",
            label="Sensor node",
            zorder=4,
        )
        for sensor_node in sensor_nodes:
            ax.axvline(sensor_node, color="#94a3b8", linewidth=0.7, alpha=0.22)

    ax.axhline(0.0, color="#6b7280", linewidth=0.9)
    ax.set_xlabel("Node index")
    ax.set_ylabel("Leak rate estimate")
    ax.set_title(f"Leak reconstruction, test sample {idx}")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(output_dir / "leak_reconstruction.png", dpi=220)
    plt.close(fig)


def write_example_ranking(
    x_true: np.ndarray,
    predictions: dict[str, np.ndarray],
    output_dir: Path,
    sample_idx: int,
    top_k: int = 10,
) -> None:
    """Write top predicted leak nodes for the reconstruction example."""
    idx = max(0, min(sample_idx, x_true.shape[0] - 1))
    true_nodes = np.where(x_true[idx] > 1e-12)[0].tolist()
    rows = []
    for model_name, x_pred in predictions.items():
        ranked_nodes = np.argsort(-np.abs(x_pred[idx]))[:top_k]
        for rank, node in enumerate(ranked_nodes, start=1):
            rows.append(
                {
                    "sample": idx,
                    "model": model_name,
                    "rank": rank,
                    "node": int(node),
                    "score": float(abs(x_pred[idx, node])),
                    "estimate": float(x_pred[idx, node]),
                    "true_leak": float(x_true[idx, node]),
                    "is_true_leak": bool(node in true_nodes),
                    "true_leak_nodes": ",".join(str(node_id) for node_id in true_nodes),
                }
            )
    pd.DataFrame(rows).to_csv(output_dir / "example_reconstruction_ranking.csv", index=False)


def write_sensitivity_match_diagnostic(
    A: np.ndarray,
    x_true: np.ndarray,
    y_test: np.ndarray,
    output_dir: Path,
    sample_idx: int,
    top_k: int = 10,
) -> None:
    """Rank nodes by how well one scaled sensitivity column explains one sample."""
    idx = max(0, min(sample_idx, x_true.shape[0] - 1))
    y = y_test[idx]
    true_nodes = np.where(x_true[idx] > 1e-12)[0].tolist()
    rows = []
    y_norm = float(np.linalg.norm(y))

    for node in range(A.shape[1]):
        column = A[:, node]
        denom = float(column @ column)
        scale = 0.0 if denom <= 1e-20 else float((column @ y) / denom)
        y_hat = column * scale
        residual_norm = float(np.linalg.norm(y - y_hat))
        cosine = 0.0
        column_norm = float(np.linalg.norm(column))
        if column_norm > 1e-20 and y_norm > 1e-20:
            cosine = float((column @ y) / (column_norm * y_norm))
        rows.append(
            {
                "sample": idx,
                "node": node,
                "best_single_node_leak_rate": scale,
                "residual_norm": residual_norm,
                "relative_residual_norm": residual_norm / max(y_norm, 1e-20),
                "cosine_similarity": cosine,
                "true_leak": float(x_true[idx, node]),
                "is_true_leak": bool(node in true_nodes),
                "true_leak_nodes": ",".join(str(node_id) for node_id in true_nodes),
            }
        )

    ranked = pd.DataFrame(rows).sort_values(["residual_norm", "node"]).head(top_k)
    ranked.to_csv(output_dir / "example_sensitivity_match.csv", index=False)


def run(args: argparse.Namespace) -> None:
    if not 0.0 < args.validation_fraction <= 1.0:
        raise ValueError("--validation-fraction must be in (0, 1]")
    for name in ("lasso", "ridge", "elastic_net"):
        lambda_min = getattr(args, f"{name}_lambda_min")
        lambda_max = getattr(args, f"{name}_lambda_max")
        if lambda_min <= 0 or lambda_max <= 0:
            raise ValueError(f"--{name}-lambda-min and --{name}-lambda-max must be positive")
        if lambda_min >= lambda_max:
            raise ValueError(f"--{name}-lambda-min must be smaller than --{name}-lambda-max")

    network_path = Path(args.network)
    scenario_dir = Path(args.scenario_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    train_df, test_df = load_scenario(scenario_dir)
    scenario_metadata = load_scenario_metadata(scenario_dir)
    epsilon = args.epsilon
    if epsilon is None and "epsilon" in scenario_metadata:
        epsilon = float(scenario_metadata["epsilon"])
    elif epsilon is None:
        epsilon = 1e-5

    x_train, train_leak_node_ids = extract_vectors_with_node_ids(train_df, "leak")
    x_true, leak_node_ids = extract_vectors_with_node_ids(test_df, "leak")
    y_train, train_sensor_nodes = extract_vectors_with_node_ids(train_df, "head_noisy")
    y_test, test_sensor_nodes = extract_vectors_with_node_ids(test_df, "head_noisy")
    y_test_clean, clean_sensor_nodes = extract_vectors_with_node_ids(test_df, "head")

    if train_leak_node_ids != leak_node_ids:
        raise ValueError("Train/test leak columns do not describe the same network nodes")
    if leak_node_ids != list(range(len(leak_node_ids))):
        raise ValueError("Leak columns must cover contiguous network node IDs from 0")
    if train_sensor_nodes != test_sensor_nodes or train_sensor_nodes != clean_sensor_nodes:
        raise ValueError("Train/test head columns do not describe the same sensor nodes")

    network = load_network_from_json(str(network_path))
    A = load_or_compute_sensitivity(scenario_dir, network, train_sensor_nodes, args, epsilon)
    A, y_train, y_test, y_test_clean = preprocess_sensor_space(
        A,
        y_train,
        y_test,
        y_test_clean,
        args.sensor_preprocess,
    )

    validation_count = max(1, int(round(len(y_train) * args.validation_fraction)))
    validation_count = min(validation_count, len(y_train))
    x_validation = x_train[-validation_count:]
    y_validation = y_train[-validation_count:]

    predictions, fit_info, validation_scores = predict_with_selected_lambdas(
        A,
        x_validation,
        y_validation,
        y_test,
        args,
    )
    predictions, fit_info = refine_predictions_with_candidate_residuals(
        A,
        y_test,
        predictions,
        fit_info,
        args.candidate_refine_k,
        non_negative=not args.allow_negative,
        output_dir=output_dir,
        refine_leaks=args.candidate_refine_leaks,
    )

    threshold_rows = []
    for model_name, x_pred in predictions.items():
        thresholds = build_thresholds(x_pred, args.n_thresholds)
        threshold_rows.extend(
            classification_rows(
                model_name,
                x_true,
                x_pred,
                thresholds,
                args.true_threshold,
                args.false_positive_cost,
                args.false_negative_cost,
            )
        )

    results = pd.DataFrame(threshold_rows)
    reconstruction = reconstruction_summary(x_true, predictions, A, y_test_clean, fit_info, args.true_threshold)

    validation_scores.to_csv(output_dir / "lambda_selection.csv", index=False)
    results.to_csv(output_dir / "classification_thresholds.csv", index=False)
    reconstruction.to_csv(output_dir / "reconstruction_summary.csv", index=False)
    write_predictions(output_dir, x_true, predictions)
    plot_threshold_tradeoff(results, output_dir)
    plot_best_confusion(results, output_dir)
    plot_models = None
    if args.plot_models:
        plot_models = {model.strip() for model in args.plot_models.split(",") if model.strip()}
    plot_reconstruction(
        x_true,
        predictions,
        output_dir,
        args.example_sample,
        fit_info,
        plot_models=plot_models,
        sensor_nodes=train_sensor_nodes,
    )
    write_example_ranking(x_true, predictions, output_dir, args.example_sample)
    write_sensitivity_match_diagnostic(A, x_true, y_test, output_dir, args.example_sample)

    best = results.sort_values(["model", "expected_cost", "false_negative_rate"]).groupby("model").head(1)
    metadata = {
        "network": str(network_path),
        "scenario_dir": str(scenario_dir),
        "num_nodes": int(network.num_nodes),
        "num_sensors": len(train_sensor_nodes),
        "sensor_nodes": train_sensor_nodes,
        "true_threshold": args.true_threshold,
        "false_positive_cost": args.false_positive_cost,
        "false_negative_cost": args.false_negative_cost,
        "lambda_selection_metric": args.lambda_selection_metric,
        "sensor_preprocess": args.sensor_preprocess,
        "candidate_refine_k": args.candidate_refine_k,
        "candidate_refine_leaks": args.candidate_refine_leaks,
        "plot_models": sorted(plot_models) if plot_models is not None else None,
        "validation_fraction": args.validation_fraction,
        "validation_samples": int(validation_count),
        "epsilon": epsilon,
        "fit_info": {
            model: {
                "lambda_selected": float(info["lambda_selected"]),
                "threshold_selected": float(info["threshold_selected"]),
                "l1_ratio_selected": float(info["l1_ratio_selected"]) if "l1_ratio_selected" in info else None,
                "selection_metric": info["selection_metric"],
                "lambda_range": list(info["lambda_range"]),
                "l1_ratio_grid": info.get("l1_ratio_grid"),
                "source_model": info.get("source_model"),
                "candidate_refine_k": info.get("candidate_refine_k"),
                "candidate_refine_leaks": info.get("candidate_refine_leaks"),
                "n_lambdas": int(info["n_lambdas"]),
                "validation_f1": float(info["validation_f1"]),
                "validation_recall": float(info["validation_recall"]),
                "validation_precision": float(info["validation_precision"]),
                "validation_expected_cost": float(info["validation_expected_cost"]),
                "validation_top_1_accuracy": float(info["validation_top_1_accuracy"]),
                "validation_top_3_accuracy": float(info["validation_top_3_accuracy"]),
                "lasso_normalization": not args.disable_lasso_normalization if model == "lasso" else None,
            }
            for model, info in fit_info.items()
        },
    }
    (output_dir / "classification_metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    print("\nClassification comparison complete")
    print(f"  network:       {network_path}")
    print(f"  scenario_dir:  {scenario_dir}")
    print(f"  sensors:       {len(train_sensor_nodes)}/{network.num_nodes}")
    print(f"  lambda metric: {args.lambda_selection_metric}")
    print(f"  validation:    {validation_count} training scenarios")
    print(f"  output_dir:    {output_dir}")
    print("\nSelected lambdas from validation:")
    for model_name, info in fit_info.items():
        l1_text = (
            f", l1_ratio={float(info['l1_ratio_selected']):.2f}"
            if "l1_ratio_selected" in info
            else ""
        )
        print(
            f"  {model_name}: lambda={info['lambda_selected']:.6e}, "
            f"{l1_text}"
            f"threshold={info['threshold_selected']:.6e}, "
            f"validation F1={info['validation_f1']:.3f}, "
            f"top1={info['validation_top_1_accuracy']:.3f}, "
            f"top3={info['validation_top_3_accuracy']:.3f}, "
            f"recall={info['validation_recall']:.3f}, "
            f"precision={info['validation_precision']:.3f}"
        )
    print("\nBest threshold by expected cost:")
    for row in best.itertuples(index=False):
        print(
            f"  {row.model}: threshold={row.threshold:.6e}, "
            f"FP={int(row.fp)}, FN={int(row.fn)}, "
            f"precision={row.precision:.3f}, recall={row.recall:.3f}, "
            f"F1={row.f1:.3f}, cost={row.expected_cost:.3f}"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare LASSO and Ridge for leak/no-leak classification")
    parser.add_argument("--network", type=str, default=str(DEFAULT_NETWORK))
    parser.add_argument("--scenario-dir", type=str, default=str(DEFAULT_SCENARIO_DIR))
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--lambda-min", type=float, default=None, help="Legacy shared lambda minimum if model-specific values are omitted")
    parser.add_argument("--lambda-max", type=float, default=None, help="Legacy shared lambda maximum if model-specific values are omitted")
    parser.add_argument("--lasso-lambda-min", type=float, default=1e-10)
    parser.add_argument("--lasso-lambda-max", type=float, default=1e0)
    parser.add_argument("--ridge-lambda-min", type=float, default=1e-8)
    parser.add_argument("--ridge-lambda-max", type=float, default=1e2)
    parser.add_argument("--elastic-net-lambda-min", type=float, default=1e-10)
    parser.add_argument("--elastic-net-lambda-max", type=float, default=1e0)
    parser.add_argument(
        "--elastic-net-l1-ratios",
        type=str,
        default="0.1,0.3,0.5,0.7,0.9",
        help="Comma-separated Elastic Net l1_ratio grid. 1.0 is LASSO-like; lower values are more Ridge-like.",
    )
    parser.add_argument("--skip-elastic-net", action="store_true", help="Only run LASSO/Ridge baselines")
    parser.add_argument("--n-lambdas", type=int, default=30)
    parser.add_argument("--cv-folds", type=int, default=5)
    parser.add_argument("--n-thresholds", type=int, default=80)
    parser.add_argument("--example-sample", type=int, default=0, help="Test scenario index to plot in leak_reconstruction.png")
    parser.add_argument(
        "--lambda-selection-metric",
        choices=["f1", "expected_cost", "recall", "precision", "top1", "top3"],
        default="f1",
        help="Validation metric used to choose lambda and its paired classification threshold",
    )
    parser.add_argument(
        "--validation-fraction",
        type=float,
        default=0.25,
        help="Fraction of training scenarios reserved for lambda/threshold selection",
    )
    parser.add_argument("--true-threshold", type=float, default=1e-12)
    parser.add_argument("--false-positive-cost", type=float, default=1.0)
    parser.add_argument("--false-negative-cost", type=float, default=5.0)
    parser.add_argument("--epsilon", type=float, default=None, help="Sensitivity perturbation. Defaults to scenario metadata, then 1e-5.")
    parser.add_argument("--hydraulic-tolerance", type=float, default=1e-3)
    parser.add_argument("--relax", type=float, default=0.4)
    parser.add_argument("--recompute-sensitivity", action="store_true", help="Ignore scenario/sensitivity_A.npy and recompute A")
    parser.add_argument("--allow-negative", action="store_true", help="Do not clip predicted leak rates to be non-negative")
    parser.add_argument(
        "--sensor-preprocess",
        choices=["none", "demean"],
        default="none",
        help="Transform sensor residuals before fitting. 'demean' removes each scenario's mean sensor residual and each A column mean.",
    )
    parser.add_argument(
        "--candidate-refine-k",
        type=int,
        default=0,
        help="If >0, refine each model by testing combinations from its top-k candidate nodes.",
    )
    parser.add_argument(
        "--candidate-refine-leaks",
        type=int,
        default=1,
        help="Number of leak nodes to select during candidate refinement.",
    )
    parser.add_argument(
        "--plot-models",
        type=str,
        default="",
        help="Comma-separated model names to include in leak_reconstruction.png. Defaults to all models.",
    )
    parser.add_argument(
        "--disable-lasso-normalization",
        action="store_true",
        help="Use physical A columns directly instead of normalizing columns inside LASSO",
    )
    args = parser.parse_args()
    if args.lambda_min is not None:
        args.lasso_lambda_min = args.lambda_min
        args.ridge_lambda_min = args.lambda_min
        args.elastic_net_lambda_min = args.lambda_min
    if args.lambda_max is not None:
        args.lasso_lambda_max = args.lambda_max
        args.ridge_lambda_max = args.lambda_max
        args.elastic_net_lambda_max = args.lambda_max
    return args


if __name__ == "__main__":
    parsed_args = parse_args()
    load_runtime_dependencies()
    run(parsed_args)
