#!/usr/bin/env python3
"""Compare inverse solvers using leak-localisation classification metrics."""

from __future__ import annotations

import argparse
import json
import re
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import ElasticNet


ROOT = Path(__file__).resolve().parent
for path in (ROOT / "forward-model-refined", ROOT / "inverse-model"):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from metrics import LeakLocalizationMetrics  # noqa: E402
from refinement import candidate_trials_to_rows, preprocess_sensor_space, refine_prediction_dict  # noqa: E402
from solvers import LassoSolver, RidgeSolver  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


DEFAULT_NETWORK = ROOT / "data" / "core_nodal" / "network" / "network.json"
DEFAULT_SCENARIO_DIR = ROOT / "data" / "core_nodal" / "scenario"
DEFAULT_OUTPUT_DIR = ROOT / "results" / "core_nodal_lasso_ridge"


def extract_vectors_with_node_ids(df: pd.DataFrame, prefix: str) -> tuple[np.ndarray, list[int]]:
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)$")
    columns = sorted(
        [column for column in df.columns if pattern.match(column)],
        key=lambda column: int(pattern.match(column).group(1)),
    )
    if not columns:
        raise ValueError(f"No columns found with prefix {prefix!r}")
    return df[columns].to_numpy(dtype=float), [int(pattern.match(column).group(1)) for column in columns]


def load_metadata(path: Path) -> dict:
    metadata_path = path / "metadata.json"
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
    saved = scenario_dir / "sensitivity_A.npy"
    if saved.exists() and not args.recompute_sensitivity:
        A = np.load(saved)
        if A.shape == (len(sensor_nodes), network.num_nodes):
            return A
        print(f"Ignoring saved sensitivity_A.npy with unexpected shape {A.shape}")

    solver = HydraulicSolver(network, tolerance=args.hydraulic_tolerance, relax=args.relax)
    analyzer = SensitivityAnalyzer(solver, epsilon=epsilon)
    return analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]


def build_thresholds(scores: np.ndarray, n_thresholds: int) -> np.ndarray:
    values = np.abs(scores).ravel()
    positive = values[values > 0]
    if positive.size == 0:
        return np.array([0.0], dtype=float)
    thresholds = np.quantile(positive, np.linspace(0.0, 1.0, max(2, n_thresholds)))
    return np.unique(np.concatenate([[0.0], thresholds])).astype(float)


def classification_rows(
    model: str,
    x_true: np.ndarray,
    x_pred: np.ndarray,
    thresholds: np.ndarray,
    true_threshold: float,
    false_positive_cost: float,
    false_negative_cost: float,
) -> list[dict[str, float | str]]:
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
        f1 = 0.0 if precision + recall == 0 else 2.0 * precision * recall / (precision + recall)
        rows.append(
            {
                "model": model,
                "threshold": float(threshold),
                "tp": tp,
                "tn": tn,
                "fp": fp,
                "fn": fn,
                "precision": float(precision),
                "recall": float(recall),
                "specificity": float(specificity),
                "false_positive_rate": float(fp / max(fp + tn, 1)),
                "false_negative_rate": float(fn / max(fn + tp, 1)),
                "f1": float(f1),
                "accuracy": float((tp + tn) / max(tp + tn + fp + fn, 1)),
                "balanced_accuracy": float(0.5 * (recall + specificity)),
                "expected_cost": float(false_positive_cost * fp + false_negative_cost * fn),
            }
        )
    return rows


def topk_accuracy(x_true: np.ndarray, x_pred: np.ndarray, k: int, true_threshold: float) -> float:
    successes = []
    for true_row, pred_row in zip(x_true, x_pred):
        true_nodes = np.where(true_row > true_threshold)[0]
        if true_nodes.size == 0:
            continue
        ranked = np.argsort(-np.abs(pred_row))[: max(k, true_nodes.size)]
        successes.append(bool(np.all(np.isin(true_nodes, ranked))))
    return float(np.mean(successes)) if successes else 0.0


def score_predictions(
    model: str,
    lambda_: float,
    x_true: np.ndarray,
    x_pred: np.ndarray,
    args: argparse.Namespace,
    l1_ratio: float | None = None,
) -> list[dict[str, float | str]]:
    rows = classification_rows(
        model,
        x_true,
        x_pred,
        build_thresholds(x_pred, args.n_thresholds),
        args.true_threshold,
        args.false_positive_cost,
        args.false_negative_cost,
    )
    top1 = topk_accuracy(x_true, x_pred, 1, args.true_threshold)
    top3 = topk_accuracy(x_true, x_pred, 3, args.true_threshold)
    for row in rows:
        row["lambda"] = float(lambda_)
        row["l1_ratio"] = float(l1_ratio) if l1_ratio is not None else np.nan
        row["top_1_accuracy"] = top1
        row["top_3_accuracy"] = top3
    return rows


def choose_best(validation_scores: pd.DataFrame, metric: str) -> pd.DataFrame:
    if metric == "expected_cost":
        ordered = validation_scores.sort_values(["model", "expected_cost", "false_negative_rate", "false_positive_rate"])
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
    return ratios


def solve_elastic_net(A: np.ndarray, y: np.ndarray, alpha: float, l1_ratio: float, non_negative: bool) -> np.ndarray:
    if y.ndim == 1:
        y = y.reshape(1, -1)
    x_solutions = np.zeros((y.shape[0], A.shape[1]), dtype=float)
    for idx, y_row in enumerate(y):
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
            model.fit(A, y_row)
        x_solutions[idx] = model.coef_
    return x_solutions


def predict_with_validation(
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
    lasso = LassoSolver(
        lambda_range=(args.lasso_lambda_min, args.lasso_lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=non_negative,
        normalize_columns=not args.disable_lasso_normalization,
        verbose=0,
    )
    lasso._scale_A(A, fit=True)
    ridge = RidgeSolver(
        lambda_range=(args.ridge_lambda_min, args.ridge_lambda_max),
        cv_folds=args.cv_folds,
        n_lambdas=args.n_lambdas,
        non_negative=non_negative,
        use_closed_form=True,
        verbose=0,
    )

    rows: list[dict[str, float | str]] = []
    for lambda_ in lambda_grids["lasso"]:
        rows.extend(score_predictions("lasso", float(lambda_), x_validation, lasso.solve_with_lambda(A, y_validation, float(lambda_)), args))
    for lambda_ in lambda_grids["ridge"]:
        rows.extend(score_predictions("ridge", float(lambda_), x_validation, ridge.solve_with_lambda(A, y_validation, float(lambda_)), args))
    if not args.skip_elastic_net:
        for lambda_ in lambda_grids["elastic_net"]:
            for l1_ratio in parse_l1_ratios(args.elastic_net_l1_ratios):
                x_pred = solve_elastic_net(A, y_validation, float(lambda_), float(l1_ratio), non_negative)
                rows.extend(score_predictions("elastic_net", float(lambda_), x_validation, x_pred, args, l1_ratio=l1_ratio))

    validation_scores = pd.DataFrame(rows)
    best = choose_best(validation_scores, args.lambda_selection_metric)

    predictions = {
        "lasso": lasso.solve_with_lambda(A, y_test, float(best.loc["lasso", "lambda"])),
        "ridge": ridge.solve_with_lambda(A, y_test, float(best.loc["ridge", "lambda"])),
    }
    if "elastic_net" in best.index:
        predictions["elastic_net"] = solve_elastic_net(
            A,
            y_test,
            float(best.loc["elastic_net", "lambda"]),
            float(best.loc["elastic_net", "l1_ratio"]),
            non_negative,
        )

    fit_info = {}
    for model in predictions:
        row = best.loc[model]
        fit_info[model] = {
            "lambda_selected": float(row["lambda"]),
            "threshold_selected": float(row["threshold"]),
            "l1_ratio_selected": float(row["l1_ratio"]) if not pd.isna(row["l1_ratio"]) else None,
            "selection_metric": args.lambda_selection_metric,
            "validation_f1": float(row["f1"]),
            "validation_recall": float(row["recall"]),
            "validation_precision": float(row["precision"]),
            "validation_expected_cost": float(row["expected_cost"]),
            "validation_top_1_accuracy": float(row["top_1_accuracy"]),
            "validation_top_3_accuracy": float(row["top_3_accuracy"]),
        }
    return predictions, fit_info, validation_scores


def reconstruction_summary(
    x_true: np.ndarray,
    predictions: dict[str, np.ndarray],
    A: np.ndarray,
    y_true: np.ndarray,
    fit_info: dict[str, dict],
) -> pd.DataFrame:
    rows = []
    for model, x_pred in predictions.items():
        metrics = LeakLocalizationMetrics.all_metrics(x_true, x_pred, A, y_true=y_true)
        row = {"model": model, **metrics}
        if model in fit_info:
            row.update(fit_info[model])
        rows.append(row)
    return pd.DataFrame(rows)


def write_predictions(output_dir: Path, x_true: np.ndarray, predictions: dict[str, np.ndarray]) -> None:
    rows = []
    for sample_idx in range(x_true.shape[0]):
        for node in range(x_true.shape[1]):
            row = {"sample": sample_idx, "node": node, "true_leak": float(x_true[sample_idx, node])}
            for model, x_pred in predictions.items():
                row[f"{model}_score"] = float(x_pred[sample_idx, node])
            rows.append(row)
    pd.DataFrame(rows).to_csv(output_dir / "node_predictions.csv", index=False)


def run(args: argparse.Namespace) -> None:
    network_path = Path(args.network)
    scenario_dir = Path(args.scenario_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    train_df = pd.read_csv(scenario_dir / "train.csv")
    test_df = pd.read_csv(scenario_dir / "test.csv")
    metadata = load_metadata(scenario_dir)
    epsilon = args.epsilon if args.epsilon is not None else float(metadata.get("epsilon", 1e-5))

    x_train, train_leak_nodes = extract_vectors_with_node_ids(train_df, "leak")
    x_test, test_leak_nodes = extract_vectors_with_node_ids(test_df, "leak")
    y_train, train_sensor_nodes = extract_vectors_with_node_ids(train_df, "head_noisy")
    y_test, test_sensor_nodes = extract_vectors_with_node_ids(test_df, "head_noisy")
    y_test_clean, clean_sensor_nodes = extract_vectors_with_node_ids(test_df, "head")
    if train_leak_nodes != test_leak_nodes:
        raise ValueError("Train/test leak columns do not match")
    if train_sensor_nodes != test_sensor_nodes or train_sensor_nodes != clean_sensor_nodes:
        raise ValueError("Train/test sensor columns do not match")

    network = load_network_from_json(str(network_path))
    A = load_or_compute_sensitivity(scenario_dir, network, train_sensor_nodes, args, epsilon)
    A, y_train, y_test, y_test_clean = preprocess_sensor_space(
        A,
        y_train,
        y_test,
        y_test_clean,
        method=args.sensor_preprocess,
    )

    validation_count = max(1, min(len(y_train), int(round(len(y_train) * args.validation_fraction))))
    x_validation = x_train[-validation_count:]
    y_validation = y_train[-validation_count:]

    predictions, fit_info, validation_scores = predict_with_validation(A, x_validation, y_validation, y_test, args)
    base_predictions = dict(predictions)
    predictions, trials = refine_prediction_dict(
        A,
        y_test,
        predictions,
        k=args.candidate_refine_k,
        leak_count=args.candidate_refine_leaks,
        non_negative=not args.allow_negative,
    )
    for model in predictions:
        if model not in fit_info:
            source = model.split("_refined_", 1)[0]
            fit_info[model] = {**fit_info[source], "source_model": source}

    threshold_rows = []
    for model, x_pred in predictions.items():
        threshold_rows.extend(
            classification_rows(
                model,
                x_test,
                x_pred,
                build_thresholds(x_pred, args.n_thresholds),
                args.true_threshold,
                args.false_positive_cost,
                args.false_negative_cost,
            )
        )

    validation_scores.to_csv(output_dir / "lambda_selection.csv", index=False)
    pd.DataFrame(threshold_rows).to_csv(output_dir / "classification_thresholds.csv", index=False)
    reconstruction_summary(x_test, predictions, A, y_test_clean, fit_info).to_csv(
        output_dir / "reconstruction_summary.csv",
        index=False,
    )
    write_predictions(output_dir, x_test, predictions)
    if trials:
        pd.DataFrame(candidate_trials_to_rows(trials)).to_csv(output_dir / "candidate_refinement.csv", index=False)

    info = {
        "network": str(network_path),
        "scenario_dir": str(scenario_dir),
        "num_nodes": int(network.num_nodes),
        "num_sensors": len(train_sensor_nodes),
        "sensor_nodes": train_sensor_nodes,
        "sensor_preprocess": args.sensor_preprocess,
        "lambda_selection_metric": args.lambda_selection_metric,
        "candidate_refine_k": args.candidate_refine_k,
        "candidate_refine_leaks": args.candidate_refine_leaks,
        "validation_samples": validation_count,
        "epsilon": epsilon,
        "fit_info": fit_info,
        "base_models": sorted(base_predictions),
    }
    (output_dir / "classification_metadata.json").write_text(json.dumps(info, indent=2) + "\n", encoding="utf-8")

    summary = pd.read_csv(output_dir / "reconstruction_summary.csv")
    print("\nClassification comparison complete")
    print(f"  output_dir:    {output_dir}")
    print(f"  preprocess:    {args.sensor_preprocess}")
    print(f"  lambda metric: {args.lambda_selection_metric}")
    print(summary[["model", "top_1_accuracy", "top_3_accuracy", "nrmse"]].to_string(index=False))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Compare inverse models with validation-based classification tuning")
    parser.add_argument("--network", type=str, default=str(DEFAULT_NETWORK))
    parser.add_argument("--scenario-dir", type=str, default=str(DEFAULT_SCENARIO_DIR))
    parser.add_argument("--output-dir", type=str, default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--lambda-min", type=float, default=None)
    parser.add_argument("--lambda-max", type=float, default=None)
    parser.add_argument("--lasso-lambda-min", type=float, default=1e-10)
    parser.add_argument("--lasso-lambda-max", type=float, default=1e0)
    parser.add_argument("--ridge-lambda-min", type=float, default=1e-8)
    parser.add_argument("--ridge-lambda-max", type=float, default=1e2)
    parser.add_argument("--elastic-net-lambda-min", type=float, default=1e-10)
    parser.add_argument("--elastic-net-lambda-max", type=float, default=1e0)
    parser.add_argument("--elastic-net-l1-ratios", type=str, default="0.1,0.3,0.5,0.7,0.9")
    parser.add_argument("--skip-elastic-net", action="store_true")
    parser.add_argument("--n-lambdas", type=int, default=30)
    parser.add_argument("--cv-folds", type=int, default=5)
    parser.add_argument("--n-thresholds", type=int, default=80)
    parser.add_argument("--lambda-selection-metric", choices=["f1", "expected_cost", "recall", "precision", "top1", "top3"], default="f1")
    parser.add_argument("--validation-fraction", type=float, default=0.25)
    parser.add_argument("--true-threshold", type=float, default=1e-12)
    parser.add_argument("--false-positive-cost", type=float, default=1.0)
    parser.add_argument("--false-negative-cost", type=float, default=5.0)
    parser.add_argument("--epsilon", type=float, default=None)
    parser.add_argument("--hydraulic-tolerance", type=float, default=1e-3)
    parser.add_argument("--relax", type=float, default=0.4)
    parser.add_argument("--recompute-sensitivity", action="store_true")
    parser.add_argument("--allow-negative", action="store_true")
    parser.add_argument("--sensor-preprocess", choices=["none", "demean"], default="none")
    parser.add_argument("--candidate-refine-k", type=int, default=0)
    parser.add_argument("--candidate-refine-leaks", type=int, default=1)
    parser.add_argument("--disable-lasso-normalization", action="store_true")
    args = parser.parse_args()
    if args.lambda_min is not None:
        args.lasso_lambda_min = args.lambda_min
        args.ridge_lambda_min = args.lambda_min
        args.elastic_net_lambda_min = args.lambda_min
    if args.lambda_max is not None:
        args.lasso_lambda_max = args.lambda_max
        args.ridge_lambda_max = args.lambda_max
        args.elastic_net_lambda_max = args.lambda_max
    if not 0.0 < args.validation_fraction <= 1.0:
        raise ValueError("--validation-fraction must be in (0, 1]")
    return args


if __name__ == "__main__":
    run(parse_args())
