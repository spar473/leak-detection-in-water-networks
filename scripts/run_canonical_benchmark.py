"""Run the canonical statistical benchmark without generating per-case plots."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd
from research_pipeline.benchmark import evaluate_localisation, mean_confidence_interval
from research_pipeline.common import (
    build_measurements,
    choose_sensor_nodes,
    compute_or_load_full_sensitivity,
    documented_leak_range,
    ensure_dirs,
    leak_candidate_indices,
    load_network_data,
    simulate_leaks,
    stable_case_hash,
)
from research_pipeline.inverse_solvers import solve_all_methods, solve_elastic_net, solve_lasso, solve_ridge

DEFAULT_NETWORK = "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"
DEFAULT_OUTPUT = "results/current/titahi_bay_gloaming_hill_n45_sensors12/canonical_benchmark"
GROUP_COLUMNS = ["method", "sensor_count", "noise_level", "leak_count"]
METRICS = [
    "top_1_hit",
    "top_3_hit",
    "top_5_hit",
    "exact_leak_set_hit",
    "graph_distance_error",
    "geographic_distance_error_m",
    "magnitude_l2_error",
    "residual_norm",
    "candidate_top_1_hit",
    "candidate_top_3_hit",
    "candidate_top_5_hit",
    "candidate_exact_leak_set_hit",
    "candidate_graph_distance_error",
    "candidate_geographic_distance_error_m",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", default=DEFAULT_NETWORK)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT)
    parser.add_argument("--seeds", type=int, nargs="+", default=[42, 314, 2026])
    parser.add_argument("--trials-per-condition", type=int, default=100)
    parser.add_argument("--sensor-count", type=int, default=12)
    parser.add_argument("--sensor-seed", type=int, default=42)
    parser.add_argument("--noise-levels", type=float, nargs="+", default=[0.0, 0.01, 0.05])
    parser.add_argument("--leak-counts", type=int, nargs="+", default=[1, 2])
    parser.add_argument("--ridge-alpha", type=float, default=4.294487988789272e-8)
    parser.add_argument("--lasso-alpha", type=float, default=1e-10)
    parser.add_argument("--elastic-net-alpha", type=float, default=1e-10)
    parser.add_argument("--skip-hyperparameter-tuning", action="store_true")
    parser.add_argument("--validation-seed", type=int, default=8675309)
    parser.add_argument("--validation-trials-per-condition", type=int, default=25)
    parser.add_argument("--alpha-candidates", type=int, default=9)
    parser.add_argument("--ridge-alpha-min", type=float, default=1e-12)
    parser.add_argument("--ridge-alpha-max", type=float, default=1e-2)
    parser.add_argument("--sparse-alpha-min", type=float, default=1e-12)
    parser.add_argument("--sparse-alpha-max", type=float, default=1e-4)
    parser.add_argument("--leak-min", type=float, default=None, help="Minimum leak rate in m^3/s; defaults to network metadata")
    parser.add_argument("--leak-max", type=float, default=None, help="Maximum leak rate in m^3/s; defaults to network metadata")
    parser.add_argument("--bootstrap-resamples", type=int, default=2_000)
    return parser.parse_args()


def select_hyperparameters(
    A: np.ndarray,
    network,
    candidate_indices: list[int],
    leak_min: float,
    leak_max: float,
    args: argparse.Namespace,
) -> tuple[dict[str, float], pd.DataFrame]:
    """Select regularisation using validation cases disjoint from benchmark seeds."""
    rng = np.random.default_rng(args.validation_seed)
    validation_cases: list[tuple[np.ndarray, np.ndarray]] = []
    for noise_level in args.noise_levels:
        for leak_count in args.leak_counts:
            x_cases = simulate_leaks(
                args.validation_trials_per_condition,
                network.num_nodes,
                leak_count,
                rng,
                min_magnitude=leak_min,
                max_magnitude=leak_max,
                candidate_indices=candidate_indices,
            )
            y_cases, _ = build_measurements(x_cases, A, noise_level, rng)
            validation_cases.extend(zip(x_cases, y_cases, strict=True))

    grids = {
        "Ridge": np.logspace(
            np.log10(args.ridge_alpha_min),
            np.log10(args.ridge_alpha_max),
            args.alpha_candidates,
        ),
        "LASSO": np.logspace(
            np.log10(args.sparse_alpha_min),
            np.log10(args.sparse_alpha_max),
            args.alpha_candidates,
        ),
        "ElasticNet": np.logspace(
            np.log10(args.sparse_alpha_min),
            np.log10(args.sparse_alpha_max),
            args.alpha_candidates,
        ),
    }
    rows: list[dict[str, object]] = []
    for model, alphas in grids.items():
        for alpha in alphas:
            metrics: list[dict[str, object]] = []
            for x_true, y in validation_cases:
                if model == "Ridge":
                    prediction = solve_ridge(A, y, float(alpha), non_negative=True)
                elif model == "LASSO":
                    prediction = solve_lasso(A, y, float(alpha), non_negative=True)
                else:
                    prediction = solve_elastic_net(A, y, float(alpha), non_negative=True)
                metrics.append(evaluate_localisation(network, x_true, prediction, candidate_indices))
            frame = pd.DataFrame(metrics)
            rows.append(
                {
                    "model": model,
                    "alpha": float(alpha),
                    "validation_cases": len(frame),
                    "candidate_graph_distance_error": float(
                        np.mean(np.asarray(frame["graph_distance_error"], dtype=float))
                    ),
                    "candidate_top_1_hit": float(np.mean(np.asarray(frame["top_1_hit"], dtype=float))),
                    "candidate_top_3_hit": float(np.mean(np.asarray(frame["top_3_hit"], dtype=float))),
                    "candidate_exact_leak_set_hit": float(
                        np.mean(np.asarray(frame["exact_leak_set_hit"], dtype=float))
                    ),
                }
            )
    selection = pd.DataFrame(rows)
    selected: dict[str, float] = {}
    for model in grids:
        candidates = selection.loc[selection["model"] == model, :].sort_values(
            ["candidate_graph_distance_error", "candidate_top_3_hit", "candidate_top_1_hit", "alpha"],
            ascending=[True, False, False, True],
        )
        selected[model] = float(candidates.iloc[0]["alpha"])
    selection["selected"] = selection.apply(
        lambda row: bool(np.isclose(float(row["alpha"]), selected[str(row["model"])], rtol=1e-12, atol=0.0)),
        axis=1,
    )
    return selected, selection


def aggregate_results(trials: pd.DataFrame, bootstrap_resamples: int) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    grouped = trials.groupby(GROUP_COLUMNS, sort=True, dropna=False)
    for group_number, (keys, frame) in enumerate(grouped):
        key_values = cast(tuple[object, ...], keys)
        row: dict[str, object] = {
            column: value for column, value in zip(GROUP_COLUMNS, key_values, strict=True)
        }
        row["n"] = int(len(frame))
        for metric_number, metric in enumerate(METRICS):
            mean, low, high = mean_confidence_interval(
                frame[metric].to_numpy(dtype=float),
                n_resamples=bootstrap_resamples,
                seed=42 + 1009 * group_number + metric_number,
                clusters=frame["seed"].to_numpy(),
            )
            row[f"{metric}_mean"] = mean
            row[f"{metric}_ci95_low"] = low
            row[f"{metric}_ci95_high"] = high
        rows.append(row)
    return pd.DataFrame(rows).sort_values(GROUP_COLUMNS).reset_index(drop=True)


def main() -> None:
    args = parse_args()
    root = Path.cwd()
    network_path = root / args.network
    output_dir = root / args.output_dir
    cache_dir = output_dir / "cache"
    ensure_dirs(output_dir, cache_dir)

    network = load_network_data(network_path)
    A_all = compute_or_load_full_sensitivity(network_path, cache_dir)
    documented_sensors = [int(node) for node in network.raw.get("metadata", {}).get("sensor_nodes", [])]
    sensors = (
        documented_sensors
        if len(documented_sensors) == args.sensor_count
        else choose_sensor_nodes(network, args.sensor_count, args.sensor_seed)
    )
    sensor_indices = [network.id_to_index[node] for node in sensors]
    A = A_all[sensor_indices, :]
    candidate_indices = leak_candidate_indices(network)
    documented_min, documented_max = documented_leak_range(network)
    leak_min = documented_min if args.leak_min is None else args.leak_min
    leak_max = documented_max if args.leak_max is None else args.leak_max
    if not 0.0 < leak_min <= leak_max:
        raise ValueError("Leak range must satisfy 0 < leak_min <= leak_max")
    if args.skip_hyperparameter_tuning:
        selected_alphas = {
            "Ridge": args.ridge_alpha,
            "LASSO": args.lasso_alpha,
            "ElasticNet": args.elastic_net_alpha,
        }
        selection = pd.DataFrame()
    else:
        selected_alphas, selection = select_hyperparameters(
            A,
            network,
            candidate_indices,
            leak_min,
            leak_max,
            args,
        )
        selection.to_csv(output_dir / "hyperparameter_selection.csv", index=False)
    rows: list[dict[str, object]] = []

    for seed in args.seeds:
        rng = np.random.default_rng(seed)
        for noise_level in args.noise_levels:
            for leak_count in args.leak_counts:
                x_cases = simulate_leaks(
                    args.trials_per_condition,
                    network.num_nodes,
                    leak_count,
                    rng,
                    min_magnitude=leak_min,
                    max_magnitude=leak_max,
                    candidate_indices=candidate_indices,
                )
                y_cases, _ = build_measurements(x_cases, A, noise_level, rng)
                for trial, (x_true, y) in enumerate(zip(x_cases, y_cases, strict=True)):
                    case_id = stable_case_hash([args.sensor_count, noise_level, leak_count, seed, trial])
                    for method, result in solve_all_methods(
                        A,
                        y,
                        selected_alphas["Ridge"],
                        selected_alphas["LASSO"],
                        selected_alphas["ElasticNet"],
                    ).items():
                        localisation = evaluate_localisation(network, x_true, result.x_hat)
                        candidate_localisation = evaluate_localisation(network, x_true, result.x_hat, candidate_indices)
                        rows.append(
                            {
                                "case_id": case_id,
                                "seed": seed,
                                "trial": trial,
                                "sensor_count": args.sensor_count,
                                "noise_level": noise_level,
                                "leak_count": leak_count,
                                "method": method,
                                **localisation,
                                **{
                                    f"candidate_{key}": value
                                    for key, value in candidate_localisation.items()
                                    if key not in {"true_leak_nodes", "nearest_true_node"}
                                },
                                "magnitude_l2_error": float(np.linalg.norm(result.x_hat - x_true)),
                                "residual_norm": result.residual_norm,
                                "sparsity": result.sparsity,
                                "lambda_value": result.lambda_value,
                            }
                        )

    trials = pd.DataFrame(rows)
    summary = aggregate_results(trials, args.bootstrap_resamples)
    trials.to_csv(output_dir / "benchmark_trials.csv", index=False)
    summary.to_csv(output_dir / "benchmark_summary.csv", index=False)

    overall_trials = trials.assign(sensor_count=args.sensor_count, noise_level="all", leak_count="all")
    overall = aggregate_results(overall_trials, args.bootstrap_resamples)
    overall.to_csv(output_dir / "benchmark_overall.csv", index=False)
    best = overall.sort_values(
        ["candidate_graph_distance_error_mean", "candidate_top_3_hit_mean", "candidate_top_1_hit_mean"],
        ascending=[True, False, False],
    ).iloc[0]
    payload = {
        "network": str(network_path.resolve()),
        "num_nodes": network.num_nodes,
        "num_edges": network.num_edges,
        "sensor_nodes": sensors,
        "candidate_nodes": [int(network.nodes[index]) for index in candidate_indices],
        "leak_rate_range_m3s": [leak_min, leak_max],
        "seeds": args.seeds,
        "trials_per_condition_per_seed": args.trials_per_condition,
        "noise_levels": args.noise_levels,
        "leak_counts": args.leak_counts,
        "total_cases": int(len(trials) // trials["method"].nunique()),
        "bootstrap_resamples": args.bootstrap_resamples,
        "hyperparameter_tuning": not args.skip_hyperparameter_tuning,
        "validation_seed": None if args.skip_hyperparameter_tuning else args.validation_seed,
        "validation_trials_per_condition": 0 if args.skip_hyperparameter_tuning else args.validation_trials_per_condition,
        "selected_alphas": selected_alphas,
        "primary_outcome": "candidate-constrained nearest-true-leak graph distance",
        "best_overall_method": str(best["method"]),
        "best_overall_mean_graph_distance": float(best["candidate_graph_distance_error_mean"]),
        "best_overall_top_3_hit_rate": float(best["candidate_top_3_hit_mean"]),
    }
    (output_dir / "benchmark_run_summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
