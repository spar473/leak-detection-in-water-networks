"""Run the full physics-based leak localisation research pipeline.

Example:
    python scripts/run_full_experiment.py \
        --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
        --n_trials 50 \
        --sensor_counts 5 10 20 \
        --noise_levels 0.0 0.01 0.05
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import add_project_paths

add_project_paths(include_root=False)

from metrics import LeakLocalizationMetrics  # noqa: E402
from research_pipeline.diagnostics import matrix_diagnostics, plot_l_curve, plot_singular_values
from research_pipeline.benchmark import evaluate_localisation, mean_confidence_interval
from research_pipeline.effective_network import (
    geographic_clusters,
    plot_clusters,
    run_effective_network_case,
    save_cluster_map,
    topology_clusters,
)
from research_pipeline.inverse_solvers import SolverResult, ridge_l_curve, solve_all_methods
from research_pipeline.maintenance_strategy import build_maintenance_recommendations
from research_pipeline.node_importance import compute_node_importance, save_node_importance_outputs
from research_pipeline.regional_search import plot_regional_search, regional_search
from research_pipeline.common import (
    build_measurements,
    choose_sensor_nodes,
    compute_or_load_full_sensitivity,
    documented_leak_range,
    ensure_dirs,
    euclidean_distance,
    graph_distance,
    load_network_data,
    leak_candidate_indices,
    simulate_leaks,
    stable_case_hash,
)
from research_pipeline.visualisation import (
    plot_error_heatmap,
    plot_metric_distributions,
    plot_model_comparison,
    plot_prediction_overlay,
    plot_success_curves,
    write_prediction_html,
)


@dataclass(frozen=True)
class CasePayload:
    x_true: np.ndarray
    predictions: dict[str, np.ndarray]
    sensors: list[int]
    sensor_count: int
    noise_level: float
    leak_count: int


def dataframe_records(df: pd.DataFrame) -> list[dict[str, object]]:
    columns = [str(column) for column in df.columns]
    return [dict(zip(columns, row)) for row in df.itertuples(index=False, name=None)]


def select_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    return df.loc[:, columns].copy()


def rows_matching(df: pd.DataFrame, column: str, value: str) -> pd.DataFrame:
    mask = np.asarray(df[column].astype(str) == value, dtype=bool)
    return df.loc[mask, :].copy()


def as_int(value: object) -> int:
    return int(cast(Any, value))


def as_float(value: object) -> float:
    return float(cast(Any, value))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", required=True, help="Path to network.json")
    parser.add_argument("--n_trials", type=int, default=50)
    parser.add_argument("--sensor_counts", type=int, nargs="+", default=[5, 10, 20])
    parser.add_argument("--noise_levels", type=float, nargs="+", default=[0.0, 0.01, 0.05])
    parser.add_argument("--leak_counts", type=int, nargs="+", default=[1, 2])
    parser.add_argument("--n_clusters", type=int, default=8)
    parser.add_argument("--top_k_regions", type=int, default=2)
    parser.add_argument("--max_recursion_depth", type=int, default=2)
    parser.add_argument("--min_region_size", type=int, default=4)
    parser.add_argument("--within_cluster_max_leaks", type=int, default=2)
    parser.add_argument("--within_cluster_shortlist_size", type=int, default=12)
    parser.add_argument("--within_cluster_resamples", type=int, default=50)
    parser.add_argument("--within_cluster_noise_fraction", type=float, default=0.01)
    parser.add_argument("--ridge_alpha", type=float, default=1e-3)
    parser.add_argument("--lasso_alpha", type=float, default=1e-4)
    parser.add_argument("--leak_min", type=float, default=None, help="Minimum leak rate in m^3/s; defaults to network metadata")
    parser.add_argument("--leak_max", type=float, default=None, help="Maximum leak rate in m^3/s; defaults to network metadata")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--results_dir", default="results/current/manual_full_experiment/tables")
    parser.add_argument("--figures_dir", default="results/current/manual_full_experiment/figures")
    parser.add_argument("--html_dir", default="results/current/manual_full_experiment/html")
    parser.add_argument("--cache_dir", default="results/current/manual_full_experiment/cache")
    return parser.parse_args()


def evaluate_solution(
    network,
    case_id: str,
    trial: int,
    leak_count: int,
    sensor_count: int,
    noise_level: float,
    method: str,
    x_true: np.ndarray,
    y: np.ndarray,
    A: np.ndarray,
    solver_result: SolverResult,
) -> dict[str, object]:
    """Convert one solver result into reportable metrics."""
    x_hat = solver_result.x_hat
    true_indices = np.where(x_true > 1e-12)[0].astype(int).tolist()
    ranked_indices = LeakLocalizationMetrics.ranked_indices(x_hat)[0].astype(int).tolist()
    true_idx = int(true_indices[0]) if true_indices else int(np.argmax(x_true))
    pred_idx = int(ranked_indices[0]) if ranked_indices else int(np.argmax(np.abs(x_hat)))
    true_node = int(network.nodes[true_idx])
    pred_node = int(network.nodes[pred_idx])
    predicted_top_nodes = [int(network.nodes[i]) for i in ranked_indices[:10]]
    true_magnitude = float(x_true[true_idx])
    predicted_magnitude = float(x_hat[pred_idx])
    localisation = evaluate_localisation(network, x_true, x_hat, eligible_indices=range(len(x_hat)))
    metric_values = LeakLocalizationMetrics.engineering_metrics(
        x_true,
        x_hat,
        graph=network.graph,
        coordinates=network.xy,
        geographic_coordinates=network.lonlat,
        node_ids=network.nodes,
        configurable_k=5,
        threshold=1e-12,
    )
    return {
        "case_id": case_id,
        "trial": int(trial),
        "leak_count": int(leak_count),
        "sensor_count": int(sensor_count),
        "noise_level": float(noise_level),
        "method": method,
        "true_leak_node": true_node,
        **localisation,
        "predicted_top_nodes": ";".join(map(str, predicted_top_nodes)),
        "graph_distance_error": metric_values["graph_distance_top1"],
        "euclidean_distance_error": euclidean_distance(network, true_node, pred_node),
        "geographic_distance_error_m": metric_values["geographic_distance_top1_m"],
        "true_magnitude": true_magnitude,
        "predicted_magnitude": predicted_magnitude,
        "magnitude_error": abs(float(np.sum(x_hat)) - float(np.sum(x_true))),
        "top_node_magnitude_error": abs(predicted_magnitude - true_magnitude),
        "residual_norm": float(solver_result.residual_norm),
        "sparsity": int(solver_result.sparsity),
        "rank_A": int(np.linalg.matrix_rank(A)),
        "condition_number_A": float(np.linalg.cond(A)),
        "lambda_value": solver_result.lambda_value,
        **metric_values,
    }


def save_summary(results_df: pd.DataFrame, out_path: Path) -> dict[str, object]:
    """Save aggregate JSON summary and return the payload."""
    results_df = results_df.copy()
    fallback_columns = {
        "mean_graph_distance": "graph_distance_error",
        "median_graph_distance": "graph_distance_error",
        "mean_geographic_error_m": "geographic_distance_error_m",
        "median_geographic_error_m": "geographic_distance_error_m",
        "top_1_accuracy": "top_1_hit",
        "top_3_accuracy": "top_3_hit",
        "top_5_accuracy": "top_5_hit",
    }
    for target, source in fallback_columns.items():
        if target not in results_df.columns and source in results_df.columns:
            results_df[target] = results_df[source]
    optional_metric_columns = [
        "within_1_hop_accuracy",
        "within_2_hop_accuracy",
        "within_3_hop_accuracy",
        "average_inspection_nodes_until_hit",
        "inspection_success_at_3_nodes",
        "inspection_success_at_5_nodes",
        "inspection_success_at_10_nodes",
        "mean_matched_graph_distance_top5",
        "mean_matched_geographic_distance_top5_m",
        "leak_level_recall_at_5",
        "scenario_level_success_at_5",
    ]
    for column in optional_metric_columns:
        if column not in results_df.columns:
            results_df[column] = np.nan

    grouped = (
        results_df.groupby("method")
        .agg(
            mean_graph_distance=("mean_graph_distance", "mean"),
            median_graph_distance=("median_graph_distance", "median"),
            mean_geographic_error_m=("mean_geographic_error_m", "mean"),
            median_geographic_error_m=("median_geographic_error_m", "median"),
            within_1_hop_accuracy=("within_1_hop_accuracy", "mean"),
            within_2_hop_accuracy=("within_2_hop_accuracy", "mean"),
            within_3_hop_accuracy=("within_3_hop_accuracy", "mean"),
            top_1_accuracy=("top_1_accuracy", "mean"),
            top_3_accuracy=("top_3_accuracy", "mean"),
            top_5_accuracy=("top_5_accuracy", "mean"),
            average_inspection_nodes_until_hit=("average_inspection_nodes_until_hit", "mean"),
            inspection_success_at_3_nodes=("inspection_success_at_3_nodes", "mean"),
            inspection_success_at_5_nodes=("inspection_success_at_5_nodes", "mean"),
            inspection_success_at_10_nodes=("inspection_success_at_10_nodes", "mean"),
            mean_matched_graph_distance_top5=("mean_matched_graph_distance_top5", "mean"),
            mean_matched_geographic_distance_top5_m=("mean_matched_geographic_distance_top5_m", "mean"),
            leak_level_recall_at_5=("leak_level_recall_at_5", "mean"),
            scenario_level_success_at_5=("scenario_level_success_at_5", "mean"),
            top_1_hit_rate=("top_1_hit", "mean"),
            top_3_hit_rate=("top_3_hit", "mean"),
            top_5_hit_rate=("top_5_hit", "mean"),
            exact_leak_set_hit_rate=("exact_leak_set_hit", "mean"),
            mean_magnitude_error=("magnitude_error", "mean"),
            mean_residual_norm=("residual_norm", "mean"),
            mean_sparsity=("sparsity", "mean"),
        )
        .reset_index()
        .sort_values(
            ["mean_graph_distance", "mean_geographic_error_m", "within_2_hop_accuracy", "top_5_accuracy", "mean_residual_norm"],
            ascending=[True, True, False, False, True],
        )
    )
    ci_metrics = {
        "mean_graph_distance": "mean_graph_distance",
        "mean_geographic_error_m": "mean_geographic_error_m",
        "top_1_hit": "top_1_hit_rate",
        "top_3_hit": "top_3_hit_rate",
        "exact_leak_set_hit": "exact_leak_set_hit_rate",
    }
    for row_index, row in grouped.iterrows():
        method_rows = rows_matching(results_df, "method", str(row["method"]))
        for source, target in ci_metrics.items():
            if source not in method_rows.columns:
                continue
            _, low, high = mean_confidence_interval(
                method_rows[source].to_numpy(dtype=float),
                n_resamples=2_000,
                seed=42 + int(row_index) * 101 + len(target),
            )
            grouped.loc[row_index, f"{target}_ci95_low"] = low
            grouped.loc[row_index, f"{target}_ci95_high"] = high
    best = grouped.iloc[0].to_dict() if not grouped.empty else {}
    worst_cases = dataframe_records(
        select_columns(
            results_df.sort_values("residual_norm", ascending=False)
            .sort_values("mean_graph_distance", ascending=False)
            .head(10),
            ["case_id", "method", "true_leak_node", "predicted_top_node", "mean_graph_distance", "mean_geographic_error_m", "top_5_accuracy", "residual_norm"],
        )
    )
    ols_rows = rows_matching(results_df, "method", "OLS")
    ols_condition = np.asarray(ols_rows["condition_number_A"], dtype=float)
    ols_condition = np.where(np.isfinite(ols_condition), ols_condition, np.nan)
    ols_sparsity = np.asarray(ols_rows["sparsity"], dtype=float)
    sensor_counts = np.asarray(results_df["sensor_count"], dtype=float)
    median_condition = float(np.nanmedian(ols_condition)) if ols_condition.size else 0.0
    median_sparsity = float(np.nanmedian(ols_sparsity)) if ols_sparsity.size else 0.0
    median_sensor_count = float(np.nanmedian(sensor_counts)) if sensor_counts.size else 0.0
    ols_unstable = bool(median_condition > 1e8 or median_sparsity > max(5.0, median_sensor_count))
    payload = {
        "by_method": dataframe_records(grouped),
        "best_performing_method": best,
        "worst_failure_cases": worst_cases,
        "ols_unstable": ols_unstable,
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def identify_lasso_failures(results_df: pd.DataFrame, cluster_map: dict[int, int], out_path: Path) -> pd.DataFrame:
    """Classify LASSO failure cases for visual review."""
    lasso = rows_matching(results_df, "method", "LASSO")
    rows = []
    for item in dataframe_records(lasso):
        true_node = as_int(item["true_leak_node"])
        pred_node = as_int(item["predicted_top_node"])
        graph_error = as_float(item["graph_distance_error"])
        predicted_magnitude = as_float(item["predicted_magnitude"])
        true_cluster = cluster_map.get(true_node, -1)
        pred_cluster = cluster_map.get(pred_node, -2)
        if int(graph_error) == 0:
            failure_type = "correct"
        elif true_cluster == pred_cluster:
            failure_type = "right_region_wrong_node"
        elif predicted_magnitude <= 1e-10:
            failure_type = "missed_leak"
        else:
            failure_type = "wrong_region"
        item["failure_type"] = failure_type
        rows.append(item)
    failure_df = pd.DataFrame(rows)
    if not failure_df.empty:
        incorrect_mask = np.asarray(failure_df["failure_type"].astype(str) != "correct", dtype=bool)
        failure_df = failure_df.loc[incorrect_mask, :].copy()
        failure_df = failure_df.sort_values("residual_norm", ascending=False).sort_values("graph_distance_error", ascending=False)
    failure_df.to_csv(out_path, index=False)
    return failure_df


def main() -> None:
    args = parse_args()
    root = Path.cwd()
    results_dir = root / args.results_dir
    figures_dir = root / args.figures_dir
    html_dir = root / args.html_dir
    cache_dir = root / args.cache_dir
    ensure_dirs(results_dir, figures_dir, html_dir, cache_dir)

    network = load_network_data(args.network)
    A_all = compute_or_load_full_sensitivity(args.network, cache_dir)
    rng = np.random.default_rng(args.seed)
    candidate_indices = leak_candidate_indices(network)
    documented_min, documented_max = documented_leak_range(network)
    leak_min = documented_min if args.leak_min is None else args.leak_min
    leak_max = documented_max if args.leak_max is None else args.leak_max

    node_importance_df = compute_node_importance(network, A_all=A_all)
    save_node_importance_outputs(node_importance_df, network, results_dir, figures_dir)

    cluster_maps = {
        "geographic": geographic_clusters(network, args.n_clusters, args.seed),
        "topology": topology_clusters(network, args.n_clusters, args.seed),
    }
    save_cluster_map(network, cluster_maps, results_dir)
    plot_clusters(network, cluster_maps["geographic"], figures_dir / "effective_network_clusters.png", "Effective Network Geographic Clusters")

    result_rows: list[dict[str, object]] = []
    diagnostic_rows: list[dict[str, object]] = []
    effective_rows: list[dict[str, object]] = []
    regional_rows: list[dict[str, object]] = []
    within_cluster_rows: list[dict[str, object]] = []
    case_payloads: dict[str, CasePayload] = {}
    first_case_id: str | None = None
    first_sensors: list[int] | None = None

    for sensor_count in args.sensor_counts:
        sensors = choose_sensor_nodes(network, sensor_count, args.seed)
        sensor_idx = [network.id_to_index[node] for node in sensors]
        A = A_all[sensor_idx, :]

        for noise_level in args.noise_levels:
            diag_case_id = f"sensors{sensor_count}_noise{noise_level:g}"
            diag = matrix_diagnostics(A, diag_case_id, sensor_count, noise_level)
            diagnostic_rows.append({k: v for k, v in diag.items() if k != "singular_values"})
            plot_singular_values(
                np.asarray(diag["singular_values"]),
                figures_dir / f"singular_values_{diag_case_id}.png",
                f"Singular Value Decay ({diag_case_id})",
            )

            l_curve_lambdas = np.logspace(-8, 1, 32)
            sample_x = simulate_leaks(
                1,
                network.num_nodes,
                1,
                rng,
                leak_min,
                leak_max,
                candidate_indices,
            )[0]
            sample_y, _ = build_measurements(sample_x.reshape(1, -1), A, noise_level, rng)
            l_curve_df = pd.DataFrame(ridge_l_curve(A, sample_y[0], l_curve_lambdas))
            plot_l_curve(l_curve_df, figures_dir / f"l_curve_{diag_case_id}.png", f"Ridge L-curve ({diag_case_id})")

            for leak_count in args.leak_counts:
                x_cases = simulate_leaks(
                    args.n_trials,
                    network.num_nodes,
                    leak_count,
                    rng,
                    leak_min,
                    leak_max,
                    candidate_indices,
                )
                y_cases, _ = build_measurements(x_cases, A, noise_level, rng)

                for trial in range(args.n_trials):
                    case_id = stable_case_hash([sensor_count, noise_level, leak_count, trial, args.seed])
                    if first_case_id is None:
                        first_case_id = case_id
                        first_sensors = sensors

                    solver_results = solve_all_methods(A, y_cases[trial], args.ridge_alpha, args.lasso_alpha)
                    predictions = {method: result.x_hat for method, result in solver_results.items()}
                    case_payloads[case_id] = CasePayload(
                        x_true=x_cases[trial],
                        predictions=predictions,
                        sensors=sensors,
                        sensor_count=sensor_count,
                        noise_level=noise_level,
                        leak_count=leak_count,
                    )
                    for method, solver_result in solver_results.items():
                        result_rows.append(
                            evaluate_solution(
                                network,
                                case_id,
                                trial,
                                leak_count,
                                sensor_count,
                                noise_level,
                                method,
                                x_cases[trial],
                                y_cases[trial],
                                A,
                                solver_result,
                            )
                        )

                    if trial == 0:
                        plot_prediction_overlay(
                            network,
                            x_cases[trial],
                            predictions,
                            sensors,
                            figures_dir / f"model_comparison_{case_id}.png",
                            f"Model Comparison {case_id}: sensors={sensor_count}, noise={noise_level:g}, leaks={leak_count}",
                        )
                        plot_prediction_overlay(
                            network,
                            x_cases[trial],
                            predictions,
                            sensors,
                            figures_dir / f"network_topology_enhanced_{case_id}.png",
                            f"Enhanced Topology {case_id}: sensors={sensor_count}, noise={noise_level:g}",
                            importance=node_importance_df,
                        )
                        plot_prediction_overlay(
                            network,
                            x_cases[trial],
                            predictions,
                            sensors,
                            figures_dir / f"map_backed_prediction_{case_id}.png",
                            f"Map-backed Prediction {case_id}",
                            map_backed=True,
                        )
                        write_prediction_html(
                            network,
                            x_cases[trial],
                            predictions,
                            sensors,
                            html_dir / f"map_backed_prediction_{case_id}.html",
                            f"Map-backed Prediction {case_id}",
                        )

                    if trial < min(5, args.n_trials):
                        for cluster_method, mapping in cluster_maps.items():
                            eff = run_effective_network_case(network, A, y_cases[trial], x_cases[trial], mapping, method="Ridge")
                            effective_rows.append(
                                {
                                    "case_id": case_id,
                                    "cluster_method": cluster_method,
                                    "sensor_count": sensor_count,
                                    "noise_level": noise_level,
                                    "leak_count": leak_count,
                                    **{k: v for k, v in eff.items() if k not in {"cluster_solution", "full_solution", "candidate_nodes"}},
                                }
                            )
                            if cluster_method == "geographic" and trial == 0:
                                plot_prediction_overlay(
                                    network,
                                    x_cases[trial],
                                    {"Full Ridge": cast(np.ndarray, eff["full_solution"])},
                                    sensors,
                                    figures_dir / f"effective_network_prediction_{case_id}.png",
                                    f"Effective Network Refinement {case_id}: cluster={eff['top_cluster']}",
                                )

                        regional = regional_search(
                            network,
                            A,
                            y_cases[trial],
                            n_clusters=args.n_clusters,
                            top_k=args.top_k_regions,
                            max_depth=args.max_recursion_depth,
                            min_region_size=args.min_region_size,
                            solver_type="Ridge",
                            within_cluster_max_leaks=args.within_cluster_max_leaks,
                            within_cluster_shortlist_size=args.within_cluster_shortlist_size,
                            resample_repeats=args.within_cluster_resamples,
                            resample_noise_fraction=args.within_cluster_noise_fraction,
                            seed=args.seed,
                        )
                        true_node = int(network.nodes[int(np.argmax(x_cases[trial]))])
                        pred_node = as_int(regional["pred_node"])
                        within_cluster = cast(dict[str, object], regional["within_cluster"])
                        local_pred_node = as_int(within_cluster["local_pred_node"])
                        combo_pred_node = as_int(within_cluster["combo_pred_node"])
                        resample_pred_node = as_int(within_cluster["resample_pred_node"])
                        regional_rows.append(
                            {
                                "case_id": case_id,
                                "sensor_count": sensor_count,
                                "noise_level": noise_level,
                                "leak_count": leak_count,
                                "true_node": true_node,
                                "pred_node": pred_node,
                                "local_pred_node": local_pred_node,
                                "combo_pred_node": combo_pred_node,
                                "resample_pred_node": resample_pred_node,
                                "resample_confidence": float(cast(float, within_cluster["resample_confidence"])),
                                "candidate_count": len(cast(list[int], within_cluster["candidate_nodes"])),
                                "shortlist_nodes": ";".join(map(str, cast(list[int], within_cluster["shortlist_nodes"]))),
                                "graph_distance_error": graph_distance(network, true_node, pred_node),
                                "local_graph_distance_error": graph_distance(network, true_node, local_pred_node),
                                "combo_graph_distance_error": graph_distance(network, true_node, combo_pred_node),
                                "resample_graph_distance_error": graph_distance(network, true_node, resample_pred_node),
                                "euclidean_distance_error": euclidean_distance(network, true_node, pred_node),
                                "steps_json": json.dumps(regional["steps"]),
                            }
                        )
                        for row in cast(list[dict[str, object]], within_cluster["trial_rows"]):
                            within_cluster_rows.append(
                                {
                                    "case_id": case_id,
                                    "sensor_count": sensor_count,
                                    "noise_level": noise_level,
                                    "leak_count": leak_count,
                                    "true_node": true_node,
                                    "regional_pred_node": pred_node,
                                    **row,
                                }
                            )
                        if trial == 0:
                            plot_regional_search(
                                network,
                                regional,
                                true_node,
                                figures_dir / f"regional_search_steps_{case_id}.png",
                                f"Regional Search Steps {case_id}",
                            )
                            plot_regional_search(
                                network,
                                regional,
                                true_node,
                                figures_dir / f"regional_search_final_{case_id}.png",
                                f"Regional Search Final {case_id}",
                            )

    results_df = pd.DataFrame(result_rows)
    results_df.to_csv(results_dir / "ols_ridge_lasso_comparison.csv", index=False)
    summary = save_summary(results_df, results_dir / "ols_ridge_lasso_summary.json")
    plot_model_comparison(results_df, figures_dir / "model_comparison_all_cases.png")
    plot_metric_distributions(results_df, figures_dir)
    plot_success_curves(results_df, figures_dir)

    diagnostics_df = pd.DataFrame(diagnostic_rows)
    diagnostics_df.to_csv(results_dir / "ill_posedness_diagnostics.csv", index=False)

    effective_df = pd.DataFrame(effective_rows)
    effective_df.to_csv(results_dir / "effective_network_results.csv", index=False)
    regional_df = pd.DataFrame(regional_rows)
    regional_df.to_csv(results_dir / "regional_search_results.csv", index=False)
    within_cluster_df = pd.DataFrame(within_cluster_rows)
    within_cluster_df.to_csv(results_dir / "within_cluster_search_trials.csv", index=False)

    lasso_failures = identify_lasso_failures(results_df, cluster_maps["geographic"], results_dir / "lasso_failure_cases.csv")
    for idx, row in enumerate(dataframe_records(lasso_failures.head(5))):
        case_id = str(row["case_id"])
        payload = case_payloads.get(case_id)
        if payload is None:
            continue
        failure_type = str(row["failure_type"])
        graph_error = as_float(row["graph_distance_error"])
        plot_prediction_overlay(
            network,
            payload.x_true,
            payload.predictions,
            payload.sensors,
            figures_dir / f"lasso_failure_case_{idx}.png",
            f"LASSO Failure {idx}: {failure_type}, graph error={graph_error:g}",
        )
        plot_prediction_overlay(
            network,
            payload.x_true,
            payload.predictions,
            payload.sensors,
            figures_dir / f"model_prediction_overlay_{idx}.png",
            f"Prediction Overlay {idx}: case {case_id}",
        )

    if first_case_id is not None:
        first = case_payloads[first_case_id]
        plot_prediction_overlay(
            network,
            first.x_true,
            first.predictions,
            first.sensors,
            figures_dir / "network_topology_enhanced.png",
            f"Enhanced Topology {first_case_id}: sensors={first.sensor_count}, noise={first.noise_level:g}",
            importance=node_importance_df,
        )
        hotspot_scores = pd.Series(results_df.groupby("predicted_top_node").size())
        plot_error_heatmap(
            network,
            hotspot_scores,
            figures_dir / f"map_backed_error_heatmap_{first_case_id}.png",
            f"Map-backed Error/Hotspot Heatmap {first_case_id}",
            map_backed=True,
        )

    maintenance_df = build_maintenance_recommendations(
        network,
        results_df,
        node_importance_df,
        first_sensors or choose_sensor_nodes(network, args.sensor_counts[0], args.seed),
        figures_dir,
        results_dir,
        regional_df=regional_df,
    )
    effective_improvement = None
    if not effective_df.empty:
        effective_improvement = float((effective_df["full_graph_error"] - effective_df["refined_graph_error"]).mean())

    worst_failure_cases = summary.get("worst_failure_cases", [])
    if not isinstance(worst_failure_cases, list):
        worst_failure_cases = []
    run_summary = {
        "network": str(Path(args.network).resolve()),
        "num_nodes": network.num_nodes,
        "num_edges": network.num_edges,
        "sensor_counts": args.sensor_counts,
        "noise_levels": args.noise_levels,
        "leak_counts": args.leak_counts,
        "n_trials": args.n_trials,
        "candidate_nodes": [int(network.nodes[index]) for index in candidate_indices],
        "leak_rate_range_m3s": [leak_min, leak_max],
        "best_performing_method": summary.get("best_performing_method", {}),
        "worst_failure_cases": worst_failure_cases[:5],
        "most_important_nodes": node_importance_df.head(5)["node_id"].astype(int).tolist(),
        "ols_unstable": summary.get("ols_unstable"),
        "effective_network_mean_graph_error_improvement": effective_improvement,
        "within_cluster_mean_graph_error": float(regional_df["graph_distance_error"].mean()) if not regional_df.empty else None,
        "within_cluster_mean_resample_confidence": float(regional_df["resample_confidence"].mean()) if not regional_df.empty else None,
        "top_maintenance_nodes": dataframe_records(
            select_columns(maintenance_df.head(5), ["node_id", "recommended_action", "maintenance_score", "recommendation_reason"])
        ),
    }
    (results_dir / "research_pipeline_run_summary.json").write_text(json.dumps(run_summary, indent=2), encoding="utf-8")
    print(json.dumps(run_summary, indent=2))


if __name__ == "__main__":
    main()
