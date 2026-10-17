"""Compare linear and nonlinear top-k refinement on nonlinear hydraulic data."""

from __future__ import annotations

import argparse
import itertools
import json
import time
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd
from research_pipeline.benchmark import evaluate_localisation, mean_confidence_interval
from research_pipeline.benchmark_realism import (
    perturb_demands,
    perturb_positive_parameters,
    simulate_sensor_observation,
)
from research_pipeline.common import (
    compute_or_load_full_sensitivity,
    documented_leak_range,
    ensure_dirs,
    leak_candidate_indices,
    load_network_data,
    simulate_leaks,
    stable_case_hash,
)
from research_pipeline.inverse_solvers import solve_ridge
from research_pipeline.nonlinear_refinement import NonlinearHydraulicRefiner, candidate_model_score
from research_pipeline.stacked_reranker import candidate_feature_rows
from scipy.optimize import nnls

DEFAULT_NETWORK = "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"
DEFAULT_OUTPUT = "results/current/titahi_bay_gloaming_hill_n45_sensors12/nonlinear_refinement_benchmark"
METHODS = ("Ridge", "Linear refinement", "Nonlinear refinement")
METRICS = (
    "top_1_hit",
    "top_3_hit",
    "top_5_hit",
    "exact_leak_set_hit",
    "support_exact_leak_set_hit",
    "leak_count_correct",
    "graph_distance_error",
    "geographic_distance_error_m",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", default=DEFAULT_NETWORK)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT)
    parser.add_argument("--seeds", type=int, nargs="+", default=[101, 202, 303, 404, 505])
    parser.add_argument("--trials-per-condition", type=int, default=20)
    parser.add_argument("--noise-levels", type=float, nargs="+", default=[0.0, 0.01, 0.05])
    parser.add_argument("--leak-counts", type=int, nargs="+", default=[1, 2])
    parser.add_argument("--candidate-k", type=int, default=5)
    parser.add_argument("--ridge-alpha", type=float, default=1e-12)
    parser.add_argument("--max-nfev", type=int, default=30)
    parser.add_argument("--fit-pressure-bias", action="store_true")
    parser.add_argument("--oracle-leak-count", action="store_true", help="Supply true leak count to refinement (diagnostic only)")
    parser.add_argument("--max-inferred-leaks", type=int, default=2)
    parser.add_argument("--complexity-penalty", type=float, default=1.0, help="Multiplier on the BIC parameter-count penalty")
    parser.add_argument("--ridge-prior-strength", type=float, default=0.5, help="Weight assigned to Ridge rank during candidate reranking")
    parser.add_argument("--demand-cv", type=float, default=0.10, help="Per-case demand coefficient of variation in truth model")
    parser.add_argument("--roughness-cv", type=float, default=0.05, help="Per-seed pipe roughness coefficient of variation in truth model")
    parser.add_argument("--absolute-noise-std", type=float, default=1e-4, help="Absolute pressure-response noise standard deviation")
    parser.add_argument("--pressure-bias-std", type=float, default=1e-4, help="Per-case common sensor drift standard deviation")
    parser.add_argument(
        "--truth-max-attempts",
        type=int,
        default=5,
        help="Demand perturbation attempts before skipping a non-convergent truth case",
    )
    parser.add_argument("--bootstrap-resamples", type=int, default=2_000)
    return parser.parse_args()


def candidate_shortlist(source: np.ndarray, eligible: list[int], k: int) -> tuple[int, ...]:
    indices = np.asarray(sorted(set(map(int, eligible))), dtype=int)
    order = np.argsort(-np.abs(source[indices]), kind="stable")
    return tuple(map(int, indices[order[: min(int(k), len(indices))]]))


def linear_refine(
    A: np.ndarray,
    observed: np.ndarray,
    source: np.ndarray,
    eligible: list[int],
    k: int,
    leak_count: int | None,
    sigma: np.ndarray,
    max_leak_count: int = 2,
    complexity_penalty: float = 1.0,
    ridge_prior_strength: float = 0.0,
) -> tuple[np.ndarray, tuple[int, ...], float, float]:
    if leak_count is None:
        leak_counts = tuple(range(1, min(max_leak_count, len(eligible)) + 1))
    else:
        leak_counts = (int(leak_count),)
    shortlist = candidate_shortlist(source, eligible, max(k, max(leak_counts)))
    weighted_A = A / sigma[:, None]
    weighted_y = observed / sigma
    best_nodes: tuple[int, ...] | None = None
    best_rates: np.ndarray | None = None
    best_residual = float("inf")
    best_score = float("inf")
    for candidate_leak_count in leak_counts:
        for nodes in itertools.combinations(shortlist, candidate_leak_count):
            rates = nnls(weighted_A[:, nodes], weighted_y)[0]
            residual = float(np.linalg.norm((A[:, nodes] @ rates - observed) / sigma))
            score = candidate_model_score(
                residual,
                observation_count=observed.size,
                parameter_count=len(nodes),
                nodes=tuple(map(int, nodes)),
                source_prediction=source,
                shortlist=shortlist,
                complexity_penalty=complexity_penalty,
                ridge_prior_strength=ridge_prior_strength,
            )
            if (score, residual, nodes) < (best_score, best_residual, best_nodes or tuple()):
                best_nodes = tuple(map(int, nodes))
                best_rates = rates
                best_residual = residual
                best_score = score
    if best_nodes is None or best_rates is None:
        raise RuntimeError("No linear candidate combination was available")
    prediction = np.zeros(A.shape[1], dtype=float)
    prediction[list(best_nodes)] = np.maximum(best_rates, np.finfo(float).eps)
    return prediction, shortlist, best_residual, best_score


def summarise(trials: pd.DataFrame, bootstrap_resamples: int) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    groups = trials.groupby(["method", "noise_level", "leak_count"], sort=True)
    for group_index, (keys, frame) in enumerate(groups):
        method, noise_level, leak_count = cast(tuple[object, object, object], keys)
        row: dict[str, object] = {
            "method": method,
            "noise_level": noise_level,
            "leak_count": leak_count,
            "n": len(frame),
        }
        for metric_index, metric in enumerate(METRICS):
            mean, low, high = mean_confidence_interval(
                np.asarray(frame[metric], dtype=float),
                n_resamples=bootstrap_resamples,
                seed=1701 + group_index * 101 + metric_index,
                clusters=np.asarray(frame["seed"]),
            )
            row[f"{metric}_mean"] = mean
            row[f"{metric}_ci95_low"] = low
            row[f"{metric}_ci95_high"] = high
        row["mean_runtime_s"] = float(np.mean(np.asarray(frame["runtime_s"], dtype=float)))
        row["all_true_shortlisted_rate"] = float(np.mean(np.asarray(frame["all_true_shortlisted"], dtype=float)))
        rows.append(row)
    return pd.DataFrame(rows).sort_values(["noise_level", "leak_count", "method"]).reset_index(drop=True)


def paired_refinement_comparison(trials: pd.DataFrame, bootstrap_resamples: int) -> pd.DataFrame:
    """Compare nonlinear and linear refinement on the same simulated cases."""
    subset = trials.loc[trials["method"].isin(["Linear refinement", "Nonlinear refinement"]), :]
    exact = subset.pivot(
        index=["case_id", "seed", "noise_level", "leak_count"],
        columns="method",
        values="support_exact_leak_set_hit",
    )
    graph = subset.pivot(index=["case_id", "seed", "noise_level", "leak_count"], columns="method", values="graph_distance_error")
    paired = pd.DataFrame(
        {
            "exact_difference": np.asarray(exact["Nonlinear refinement"] - exact["Linear refinement"], dtype=float),
            "graph_error_reduction": np.asarray(graph["Linear refinement"] - graph["Nonlinear refinement"], dtype=float),
        },
        index=exact.index,
    ).reset_index()

    rows: list[dict[str, object]] = []
    groups: list[tuple[object, object, pd.DataFrame]] = [("all", "all", paired)]
    for keys, frame in paired.groupby(["noise_level", "leak_count"]):
        noise, leaks = cast(tuple[object, object], keys)
        groups.append((noise, leaks, frame))
    for index, (noise_level, leak_count, frame) in enumerate(groups):
        exact_mean, exact_low, exact_high = mean_confidence_interval(
            np.asarray(frame["exact_difference"], dtype=float),
            n_resamples=bootstrap_resamples,
            seed=8101 + index * 17,
            clusters=np.asarray(frame["seed"]),
        )
        graph_mean, graph_low, graph_high = mean_confidence_interval(
            np.asarray(frame["graph_error_reduction"], dtype=float),
            n_resamples=bootstrap_resamples,
            seed=9101 + index * 17,
            clusters=np.asarray(frame["seed"]),
        )
        exact_values = np.asarray(frame["exact_difference"], dtype=float)
        rows.append(
            {
                "noise_level": noise_level,
                "leak_count": leak_count,
                "n": len(frame),
                "exact_rate_difference": exact_mean,
                "exact_rate_difference_ci95_low": exact_low,
                "exact_rate_difference_ci95_high": exact_high,
                "nonlinear_exact_wins": int(np.sum(exact_values > 0.0)),
                "nonlinear_exact_losses": int(np.sum(exact_values < 0.0)),
                "graph_error_reduction": graph_mean,
                "graph_error_reduction_ci95_low": graph_low,
                "graph_error_reduction_ci95_high": graph_high,
            }
        )
    return pd.DataFrame(rows)


def run_benchmark(
    args: argparse.Namespace,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, object]]:
    """Evaluate one configuration and return all benchmark artifacts."""
    from core.network import WaterNetwork
    from core.solver import HydraulicSolver
    from utils.loaders import load_network_from_json

    root = Path.cwd()
    network_path = root / args.network
    output_dir = root / args.output_dir
    cache_dir = output_dir / "cache"
    ensure_dirs(output_dir, cache_dir)

    if len(set(args.seeds)) != len(args.seeds):
        raise ValueError("seeds must be unique")
    if args.trials_per_condition < 1 or args.candidate_k < 1 or args.max_nfev < 2 or args.truth_max_attempts < 1:
        raise ValueError("trials-per-condition and candidate-k must be positive; max-nfev must be at least 2")
    if args.max_inferred_leaks < 1 or args.complexity_penalty < 0.0 or args.ridge_prior_strength < 0.0:
        raise ValueError("model-selection limits and penalties must be valid and non-negative")
    if any(value < 0.0 for value in [args.demand_cv, args.roughness_cv, args.absolute_noise_std, args.pressure_bias_std]):
        raise ValueError("realism uncertainty settings must be non-negative")
    if any(value < 0.0 for value in args.noise_levels):
        raise ValueError("noise levels must be non-negative")
    if any(value < 1 for value in args.leak_counts):
        raise ValueError("leak counts must be positive")

    network = load_network_data(network_path)
    hydraulic_network = load_network_from_json(str(network_path))
    solver = HydraulicSolver(hydraulic_network, tolerance=1e-8, root_tolerance=1e-10)
    documented_sensors = [int(node) for node in network.raw.get("metadata", {}).get("sensor_nodes", [])]
    if not documented_sensors:
        raise ValueError("The network metadata does not define sensor_nodes")
    sensor_indices = [network.id_to_index[node] for node in documented_sensors]
    candidate_indices = leak_candidate_indices(network)
    leak_bounds = documented_leak_range(network)

    A_all = compute_or_load_full_sensitivity(network_path, cache_dir, epsilon=1e-5)
    A = A_all[sensor_indices, :]
    refiner = NonlinearHydraulicRefiner(
        solver,
        hydraulic_network.demands,
        sensor_indices,
        leak_bounds,
        max_nfev=args.max_nfev,
        fit_pressure_bias=args.fit_pressure_bias,
    )
    rows: list[dict[str, object]] = []
    stacked_candidate_rows: list[dict[str, object]] = []
    collect_candidate_features = bool(getattr(args, "collect_candidate_features", False))
    truth_failed_cases = 0
    nonlinear_failed_cases = 0

    for seed in args.seeds:
        rng = np.random.default_rng(seed)
        truth_rng = np.random.default_rng(np.random.SeedSequence([seed, 918_273]))
        truth_params = {name: np.asarray(values, dtype=float).copy() for name, values in hydraulic_network.params.items()}
        truth_params["roughness"] = perturb_positive_parameters(
            truth_params["roughness"],
            args.roughness_cv,
            truth_rng,
        )
        truth_network = WaterNetwork(
            hydraulic_network.nodes.copy(),
            hydraulic_network.edges.copy(),
            hydraulic_network.demands.copy(),
            truth_params,
        )
        truth_solver = HydraulicSolver(truth_network, tolerance=1e-8, root_tolerance=1e-10)
        for noise_level in args.noise_levels:
            for leak_count in args.leak_counts:
                x_cases = simulate_leaks(
                    args.trials_per_condition,
                    network.num_nodes,
                    leak_count,
                    rng,
                    min_magnitude=leak_bounds[0],
                    max_magnitude=leak_bounds[1],
                    candidate_indices=candidate_indices,
                )
                for trial, x_true in enumerate(x_cases):
                    case_rng = np.random.default_rng(
                        np.random.SeedSequence([seed, int(round(noise_level * 1_000_000)), leak_count, trial, 771_337])
                    )
                    true_indices = tuple(map(int, np.flatnonzero(x_true > 1e-12)))
                    clean: np.ndarray | None = None
                    truth_attempt = 0
                    for truth_attempt in range(1, args.truth_max_attempts + 1):
                        truth_demands = perturb_demands(
                            hydraulic_network.demands,
                            args.demand_cv,
                            case_rng,
                            source_index=solver.source_index,
                        )
                        try:
                            truth_refiner = NonlinearHydraulicRefiner(
                                truth_solver,
                                truth_demands,
                                sensor_indices,
                                leak_bounds,
                                max_nfev=2,
                                baseline_initial_heads=refiner.baseline_heads,
                            )
                        except RuntimeError:
                            continue
                        candidate_clean, truth_hydraulic = truth_refiner.simulate(
                            true_indices,
                            x_true[list(true_indices)],
                        )
                        if truth_hydraulic.get("converged", False):
                            clean = candidate_clean
                            break
                    if clean is None:
                        truth_failed_cases += 1
                        continue
                    observation = simulate_sensor_observation(
                        clean,
                        noise_level,
                        args.absolute_noise_std,
                        args.pressure_bias_std,
                        case_rng,
                    )
                    observed = observation.observed
                    sigma = observation.assumed_sigma
                    case_id = stable_case_hash(["nonlinear", seed, noise_level, leak_count, trial])

                    start = time.perf_counter()
                    ridge = solve_ridge(A, observed, args.ridge_alpha, non_negative=True)
                    ridge_runtime = time.perf_counter() - start
                    shortlist = candidate_shortlist(ridge, candidate_indices, args.candidate_k)
                    inferred_count = leak_count if args.oracle_leak_count else None

                    start = time.perf_counter()
                    linear, linear_shortlist, linear_residual, linear_score = linear_refine(
                        A,
                        observed,
                        ridge,
                        candidate_indices,
                        args.candidate_k,
                        inferred_count,
                        sigma,
                        max_leak_count=args.max_inferred_leaks,
                        complexity_penalty=args.complexity_penalty,
                        ridge_prior_strength=args.ridge_prior_strength,
                    )
                    linear_runtime = time.perf_counter() - start

                    start = time.perf_counter()
                    try:
                        nonlinear = refiner.refine(
                            observed,
                            ridge,
                            candidate_indices,
                            k=args.candidate_k,
                            leak_count=inferred_count,
                            max_leak_count=args.max_inferred_leaks,
                            complexity_penalty=args.complexity_penalty,
                            ridge_prior_strength=args.ridge_prior_strength,
                            sensitivity_A=A,
                            sensor_sigma=sigma,
                        )
                        nonlinear_prediction = nonlinear.prediction
                        nonlinear_residual = nonlinear.best_fit.residual_norm
                        nonlinear_score = nonlinear.best_fit.selection_score
                        nonlinear_converged = 1
                        if collect_candidate_features:
                            stacked_candidate_rows.extend(
                                candidate_feature_rows(
                                    case_id=case_id,
                                    seed=seed,
                                    trial=trial,
                                    noise_level=noise_level,
                                    true_indices=true_indices,
                                    nonlinear_result=nonlinear,
                                    A=A,
                                    observed=observed,
                                    sigma=sigma,
                                    ridge=ridge,
                                    network=network,
                                    leak_bounds=leak_bounds,
                                    ridge_candidate_indices=candidate_indices,
                                )
                            )
                    except RuntimeError:
                        nonlinear_failed_cases += 1
                        nonlinear_prediction = ridge.copy()
                        nonlinear_residual = float("inf")
                        nonlinear_score = float("inf")
                        nonlinear_converged = 0
                    nonlinear_runtime = time.perf_counter() - start
                    all_true_shortlisted = int(set(true_indices).issubset(shortlist))

                    method_payloads = {
                        "Ridge": (ridge, ridge_runtime, float(np.linalg.norm((A @ ridge - observed) / sigma)), float("nan"), 1),
                        "Linear refinement": (linear, linear_runtime, linear_residual, linear_score, 1),
                        "Nonlinear refinement": (
                            nonlinear_prediction,
                            nonlinear_runtime,
                            nonlinear_residual,
                            nonlinear_score,
                            nonlinear_converged,
                        ),
                    }
                    for method, (prediction, runtime, residual_norm, selection_score, method_converged) in method_payloads.items():
                        metrics = evaluate_localisation(network, x_true, prediction, candidate_indices)
                        rows.append(
                            {
                                "case_id": case_id,
                                "seed": seed,
                                "trial": trial,
                                "noise_level": noise_level,
                                "leak_count": leak_count,
                                "method": method,
                                **metrics,
                                "runtime_s": runtime,
                                "weighted_residual_norm": residual_norm,
                                "selection_score": selection_score,
                                "shortlist_nodes": ";".join(str(network.nodes[index]) for index in linear_shortlist),
                                "all_true_shortlisted": all_true_shortlisted,
                                "truth_generation_attempts": truth_attempt,
                                "method_converged": method_converged,
                                "common_pressure_bias": observation.common_bias,
                                "mean_actual_sensor_sigma": float(np.mean(observation.actual_sigma)),
                                "assumed_sensor_sigma": float(observation.assumed_sigma[0]),
                            }
                        )

    trials = pd.DataFrame(rows)
    if trials.empty:
        raise RuntimeError("No truth cases converged under the requested realism settings")
    if collect_candidate_features:
        trials.attrs["candidate_features"] = pd.DataFrame(stacked_candidate_rows)
    summary = summarise(trials, args.bootstrap_resamples)
    paired = paired_refinement_comparison(trials, args.bootstrap_resamples)
    overall = cast(
        pd.DataFrame,
        (
            trials.groupby("method", as_index=False)
            .agg(
                top_1_hit_rate=("top_1_hit", "mean"),
                top_3_hit_rate=("top_3_hit", "mean"),
                oracle_rank_exact_leak_set_hit_rate=("exact_leak_set_hit", "mean"),
                exact_leak_set_hit_rate=("support_exact_leak_set_hit", "mean"),
                leak_count_accuracy=("leak_count_correct", "mean"),
                mean_graph_distance=("graph_distance_error", "mean"),
                mean_runtime_s=("runtime_s", "mean"),
                all_true_shortlisted_rate=("all_true_shortlisted", "mean"),
                method_convergence_rate=("method_converged", "mean"),
            )
        )
    )
    best_order = np.lexsort(
        (
            np.asarray(overall["mean_graph_distance"], dtype=float),
            -np.asarray(overall["exact_leak_set_hit_rate"], dtype=float),
        )
    )
    best = overall.iloc[int(best_order[0])].to_dict()
    payload = {
        "network": str(network_path.resolve()),
        "seeds": args.seeds,
        "trials_per_condition_per_seed": args.trials_per_condition,
        "noise_levels": args.noise_levels,
        "leak_counts": args.leak_counts,
        "candidate_k": args.candidate_k,
        "ridge_alpha": args.ridge_alpha,
        "max_nfev": args.max_nfev,
        "fit_pressure_bias": args.fit_pressure_bias,
        "truth_model_mismatch": {
            "demand_cv": args.demand_cv,
            "roughness_cv": args.roughness_cv,
        },
        "sensor_error_model": {
            "absolute_noise_std": args.absolute_noise_std,
            "pressure_bias_std": args.pressure_bias_std,
            "relative_noise_levels": args.noise_levels,
            "inference_uses_oracle_per_sensor_sigma": False,
        },
        "oracle_leak_count": args.oracle_leak_count,
        "max_inferred_leaks": args.max_inferred_leaks,
        "complexity_penalty": args.complexity_penalty,
        "ridge_prior_strength": args.ridge_prior_strength,
        "confidence_interval_resampling_unit": "seed",
        "requested_cases": len(args.seeds) * len(args.noise_levels) * len(args.leak_counts) * args.trials_per_condition,
        "total_cases": len(np.unique(np.asarray(trials["case_id"], dtype=str))),
        "truth_failed_cases": truth_failed_cases,
        "nonlinear_failed_cases": nonlinear_failed_cases,
        "truth_max_attempts": args.truth_max_attempts,
        "best_method": str(best["method"]),
        "best_exact_leak_set_hit_rate": float(best["exact_leak_set_hit_rate"]),
        "best_mean_graph_distance": float(best["mean_graph_distance"]),
    }
    return trials, summary, paired, overall, payload


def write_benchmark_outputs(
    output_dir: Path,
    trials: pd.DataFrame,
    summary: pd.DataFrame,
    paired: pd.DataFrame,
    overall: pd.DataFrame,
    payload: dict[str, object],
) -> None:
    ensure_dirs(output_dir)
    trials.to_csv(output_dir / "nonlinear_refinement_trials.csv", index=False)
    summary.to_csv(output_dir / "nonlinear_refinement_summary.csv", index=False)
    paired.to_csv(output_dir / "nonlinear_vs_linear_paired.csv", index=False)
    overall.to_csv(output_dir / "nonlinear_refinement_overall.csv", index=False)
    (output_dir / "nonlinear_refinement_run_summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main() -> None:
    args = parse_args()
    trials, summary, paired, overall, payload = run_benchmark(args)
    write_benchmark_outputs(Path.cwd() / args.output_dir, trials, summary, paired, overall, payload)
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
