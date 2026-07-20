"""Stress-test linear leak localisation and evaluate stronger linear baselines."""

from __future__ import annotations

import argparse
import itertools
import json
import sys
from pathlib import Path
from typing import TypedDict

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FORWARD = ROOT / "forward-model-refined"
for path in (ROOT / "scripts", FORWARD):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from core.network import WaterNetwork  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from research_pipeline.benchmark_realism import (  # noqa: E402
    perturb_demands,
    perturb_positive_parameters,
)
from research_pipeline.common import (  # noqa: E402
    compute_or_load_full_sensitivity,
    documented_leak_range,
    ensure_dirs,
    leak_candidate_indices,
    load_network_data,
)
from research_pipeline.inverse_solvers import solve_ridge  # noqa: E402
from research_pipeline.linear_limitations import (  # noqa: E402
    calibration_metrics,
    fit_error_calibrator,
    incidence_difference_matrix,
    oracle_linear_fit,
    oracle_nonlinear_fit,
    ranking_confidence,
    solve_graph_fused_lasso,
    solve_huber_ridge,
)
from research_pipeline.nonlinear_refinement import NonlinearHydraulicRefiner  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

DEFAULT_NETWORK = "data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json"
DEFAULT_OUTPUT = "results/current/titahi_bay_gloaming_hill_n45_sensors12/linear_limitations"


class StressCondition(TypedDict):
    condition: str
    dropout: float
    outliers: int
    drift: float
    demand: float
    roughness: float
    topology: int


class GeneratedCase(TypedDict):
    seed: int
    condition: str
    leak_count: int
    trial: int
    support: tuple[int, ...]
    rates: np.ndarray
    observed: np.ndarray
    keep: np.ndarray


class ExperimentHydraulicSolver(HydraulicSolver):
    """Hydraulic solver that retries difficult leak solves by continuation."""

    def solve(self, demands, leaks=None, initial_heads=None):
        result = super().solve(demands, leaks=leaks, initial_heads=initial_heads)
        if result.get("converged", False):
            return result
        leak_vector = np.zeros(self.num_nodes, dtype=float) if leaks is None else np.asarray(leaks, dtype=float)
        if np.any(leak_vector > 0.0):
            baseline = super().solve(demands, leaks=np.zeros(self.num_nodes), initial_heads=initial_heads)
            if baseline.get("converged", False):
                last_heads = np.asarray(baseline["heads"], dtype=float)
                continuation_result = result
                for fraction in np.linspace(0.125, 1.0, 8):
                    continuation_result = super().solve(
                        demands,
                        leaks=leak_vector * fraction,
                        initial_heads=last_heads,
                    )
                    if not continuation_result.get("converged", False):
                        break
                    last_heads = np.asarray(continuation_result["heads"], dtype=float)
                if continuation_result.get("converged", False):
                    return continuation_result
        return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", default=DEFAULT_NETWORK)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=773)
    parser.add_argument("--support-samples", type=int, default=4)
    parser.add_argument("--magnitude-count", type=int, default=6)
    parser.add_argument("--demand-cvs", type=float, nargs="+", default=[0.0, 0.10, 0.20])
    parser.add_argument("--roughness-cvs", type=float, nargs="+", default=[0.0, 0.10])
    parser.add_argument("--topology-states", type=int, nargs="+", default=[0, 1])
    parser.add_argument("--calibration-seeds", type=int, nargs="+", default=[1101, 1102, 1103])
    parser.add_argument("--test-seeds", type=int, nargs="+", default=[2101, 2102, 2103, 2104, 2105])
    parser.add_argument("--trials-per-condition", type=int, default=12)
    parser.add_argument("--bootstrap-noise-std", type=float, default=1e-4)
    parser.add_argument("--ridge-alphas", type=float, nargs="+", default=[1e-14, 1e-12, 1e-10, 1e-8])
    parser.add_argument("--fused-alphas", type=float, nargs="+", default=[1e-4, 1e-3, 1e-2])
    parser.add_argument("--fused-gammas", type=float, nargs="+", default=[1e-4, 1e-3, 1e-2])
    parser.add_argument("--huber-deltas", type=float, nargs="+", default=[1.0, 1.5, 2.0])
    parser.add_argument("--huber-alpha", type=float, default=1e-10)
    return parser.parse_args()


def clone_network(
    base: WaterNetwork,
    *,
    demand_cv: float,
    roughness_cv: float,
    topology_change: bool,
    rng: np.random.Generator,
) -> WaterNetwork:
    demands = perturb_demands(base.demands, demand_cv, rng)
    params = {name: np.asarray(values, dtype=float).copy() for name, values in base.params.items()}
    params["roughness"] = perturb_positive_parameters(params["roughness"], roughness_cv, rng)
    edges = np.asarray(base.edges).copy()
    if topology_change:
        graph = nx.Graph()
        graph.add_edges_from((int(a), int(b)) for a, b in edges)
        bridges = {frozenset(edge) for edge in nx.bridges(graph)}
        removable = [index for index, edge in enumerate(edges) if frozenset((int(edge[0]), int(edge[1]))) not in bridges]
        if not removable:
            raise RuntimeError("No non-bridge pipe is available for the topology perturbation")
        removed = int(removable[int(rng.integers(0, len(removable)))])
        edges = np.delete(edges, removed, axis=0)
        params = {name: np.delete(values, removed) for name, values in params.items()}
    return WaterNetwork(base.nodes.copy(), edges, demands, params)


def solve_response(
    solver: HydraulicSolver,
    demands: np.ndarray,
    sensors: list[int],
    support: tuple[int, ...],
    rates: np.ndarray,
) -> np.ndarray:
    baseline = solver.solve(demands, leaks=np.zeros(solver.num_nodes))
    leaks = np.zeros(solver.num_nodes, dtype=float)
    leaks[list(support)] = rates
    leaked = solver.solve(demands, leaks=leaks, initial_heads=baseline["heads"])
    if not baseline.get("converged", False) or not leaked.get("converged", False):
        raise RuntimeError(
            "Hydraulic response did not converge "
            f"(baseline residual={baseline.get('residual')}, leaked residual={leaked.get('residual')}, "
            f"support={support}, rates={rates.tolist()})"
        )
    return np.asarray(leaked["heads"])[sensors] - np.asarray(baseline["heads"])[sensors]


def restricted_sensitivity(
    solver: HydraulicSolver,
    demands: np.ndarray,
    sensors: list[int],
    columns: list[int],
) -> np.ndarray:
    baseline_leaks = np.zeros(solver.num_nodes, dtype=float)
    baseline = solver.solve(demands, leaks=baseline_leaks)
    if not baseline.get("converged", False):
        raise RuntimeError("Regime baseline did not converge during restricted sensitivity analysis")
    baseline_heads = np.asarray(baseline["heads"], dtype=float)
    result = np.zeros((len(sensors), len(columns)), dtype=float)
    for output_column, node_index in enumerate(columns):
        solved = False
        for epsilon in (1e-5, 2e-5, 5e-5, 5e-6):
            leaks = baseline_leaks.copy()
            leaks[int(node_index)] = epsilon
            perturbed = solver.solve(demands, leaks=leaks, initial_heads=baseline_heads)
            heads = np.asarray(perturbed["heads"], dtype=float)
            if perturbed.get("converged", False):
                result[:, output_column] = (heads[sensors] - baseline_heads[sensors]) / epsilon
                solved = True
                break
        if not solved:
            raise RuntimeError(f"Regime sensitivity did not converge for selected node {node_index}")
    return result


def controlled_experiment(
    args: argparse.Namespace,
    base: WaterNetwork,
    sensors: list[int],
    candidates: list[int],
    A: np.ndarray,
    leak_bounds: tuple[float, float],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(args.seed)
    single_nodes = tuple(map(int, rng.choice(candidates, size=min(args.support_samples, len(candidates)), replace=False)))
    all_pairs = list(itertools.combinations(candidates, 2))
    pair_indices = rng.choice(len(all_pairs), size=min(args.support_samples, len(all_pairs)), replace=False)
    pairs = tuple(tuple(map(int, all_pairs[int(index)])) for index in pair_indices)
    magnitudes = np.geomspace(leak_bounds[0], leak_bounds[1], args.magnitude_count)
    linear_rows: list[dict[str, object]] = []
    superposition_rows: list[dict[str, object]] = []
    oracle_rows: list[dict[str, object]] = []
    failure_rows: list[dict[str, object]] = []

    regimes = list(itertools.product(args.demand_cvs, args.roughness_cvs, args.topology_states))
    for regime_index, (demand_cv, roughness_cv, topology_state) in enumerate(regimes):
        regime_rng = np.random.default_rng(np.random.SeedSequence([args.seed, regime_index, 991]))
        truth_network = clone_network(
            base,
            demand_cv=float(demand_cv),
            roughness_cv=float(roughness_cv),
            topology_change=bool(topology_state),
            rng=regime_rng,
        )
        truth_solver = ExperimentHydraulicSolver(truth_network, tolerance=1e-8, root_tolerance=1e-10)
        active_columns = sorted(set(single_nodes).union(*[set(pair) for pair in pairs]))
        regime_name = f"d{demand_cv:g}_r{roughness_cv:g}_t{int(topology_state)}"
        try:
            A_regime_subset = restricted_sensitivity(truth_solver, truth_network.demands, sensors, active_columns)
        except RuntimeError as error:
            failure_rows.append(
                {
                    "stage": "regime_sensitivity",
                    "regime": regime_name,
                    "demand_cv": demand_cv,
                    "roughness_cv": roughness_cv,
                    "topology_change": int(topology_state),
                    "leak_count": np.nan,
                    "support": ";".join(map(str, active_columns)),
                    "magnitude_m3s_each": np.nan,
                    "affected_cases": args.magnitude_count * (len(single_nodes) + len(pairs)),
                    "error": str(error),
                }
            )
            continue
        A_regime = np.zeros_like(A)
        A_regime[:, active_columns] = A_regime_subset
        refiner = NonlinearHydraulicRefiner(
            truth_solver,
            truth_network.demands,
            sensors,
            leak_bounds,
            max_nfev=60,
        )

        for magnitude in magnitudes:
            supports = [(node,) for node in single_nodes] + list(pairs)
            for support in supports:
                rates = np.full(len(support), float(magnitude))
                try:
                    observed = solve_response(truth_solver, truth_network.demands, sensors, support, rates)
                except RuntimeError as error:
                    failure_rows.append(
                        {
                            "stage": "joint_response",
                            "regime": regime_name,
                            "demand_cv": demand_cv,
                            "roughness_cv": roughness_cv,
                            "topology_change": int(topology_state),
                            "leak_count": len(support),
                            "support": ";".join(map(str, support)),
                            "magnitude_m3s_each": magnitude,
                            "affected_cases": 1,
                            "error": str(error),
                        }
                    )
                    continue
                fixed_prediction = A[:, support] @ rates
                local_prediction = A_regime[:, support] @ rates
                denominator = max(float(np.linalg.norm(observed)), np.finfo(float).eps)
                linear_rows.append(
                    {
                        "regime": regime_name,
                        "demand_cv": demand_cv,
                        "roughness_cv": roughness_cv,
                        "topology_change": int(topology_state),
                        "leak_count": len(support),
                        "support": ";".join(map(str, support)),
                        "magnitude_m3s_each": magnitude,
                        "fixed_A_relative_error": float(np.linalg.norm(observed - fixed_prediction) / denominator),
                        "regime_A_relative_error": float(np.linalg.norm(observed - local_prediction) / denominator),
                        "response_norm": denominator,
                    }
                )
                fixed_fit = oracle_linear_fit(A, observed, support)
                local_fit = oracle_linear_fit(A_regime, observed, support)
                nonlinear_fit = oracle_nonlinear_fit(refiner, observed, support, local_fit.rates)
                for method, fit in (
                    ("Fixed-A oracle linear", fixed_fit),
                    ("Regime-A oracle linear", local_fit),
                    ("Matched oracle nonlinear", nonlinear_fit),
                ):
                    oracle_rows.append(
                        {
                            "regime": regime_name,
                            "demand_cv": demand_cv,
                            "roughness_cv": roughness_cv,
                            "topology_change": int(topology_state),
                            "leak_count": len(support),
                            "support": ";".join(map(str, support)),
                            "magnitude_m3s_each": magnitude,
                            "method": method,
                            "relative_residual": fit.residual_norm / denominator,
                            "relative_rate_error": float(np.linalg.norm(fit.rates - rates) / np.linalg.norm(rates)),
                            "converged": int(fit.converged),
                            "function_evaluations": fit.function_evaluations,
                        }
                    )
                if len(support) == 2:
                    try:
                        first = solve_response(truth_solver, truth_network.demands, sensors, (support[0],), np.asarray([magnitude]))
                        second = solve_response(truth_solver, truth_network.demands, sensors, (support[1],), np.asarray([magnitude]))
                    except RuntimeError as error:
                        failure_rows.append(
                            {
                                "stage": "single_response_for_superposition",
                                "regime": regime_name,
                                "demand_cv": demand_cv,
                                "roughness_cv": roughness_cv,
                                "topology_change": int(topology_state),
                                "leak_count": len(support),
                                "support": ";".join(map(str, support)),
                                "magnitude_m3s_each": magnitude,
                                "affected_cases": 1,
                                "error": str(error),
                            }
                        )
                        continue
                    interaction = observed - (first + second)
                    superposition_rows.append(
                        {
                            "regime": regime_name,
                            "demand_cv": demand_cv,
                            "roughness_cv": roughness_cv,
                            "topology_change": int(topology_state),
                            "support": ";".join(map(str, support)),
                            "magnitude_m3s_each": magnitude,
                            "superposition_error_norm": float(np.linalg.norm(interaction)),
                            "relative_superposition_error": float(np.linalg.norm(interaction) / denominator),
                        }
                    )
    return pd.DataFrame(linear_rows), pd.DataFrame(superposition_rows), pd.DataFrame(oracle_rows), pd.DataFrame(failure_rows)


def corruption_conditions() -> list[StressCondition]:
    return [
        {"condition": "clean", "dropout": 0.0, "outliers": 0, "drift": 0.0, "demand": 0.0, "roughness": 0.0, "topology": 0},
        {"condition": "sensor_dropout_25pct", "dropout": 0.25, "outliers": 0, "drift": 0.0, "demand": 0.0, "roughness": 0.0, "topology": 0},
        {"condition": "one_sensor_outlier", "dropout": 0.0, "outliers": 1, "drift": 0.0, "demand": 0.0, "roughness": 0.0, "topology": 0},
        {"condition": "calibration_drift", "dropout": 0.0, "outliers": 0, "drift": 5e-4, "demand": 0.0, "roughness": 0.0, "topology": 0},
        {"condition": "demand_ood_20pct", "dropout": 0.0, "outliers": 0, "drift": 0.0, "demand": 0.20, "roughness": 0.0, "topology": 0},
        {"condition": "roughness_ood_10pct", "dropout": 0.0, "outliers": 0, "drift": 0.0, "demand": 0.0, "roughness": 0.10, "topology": 0},
        {
            "condition": "topology_ood_pipe_closed",
            "dropout": 0.0,
            "outliers": 0,
            "drift": 0.0,
            "demand": 0.0,
            "roughness": 0.0,
            "topology": 1,
        },
        {"condition": "combined_ood", "dropout": 0.25, "outliers": 1, "drift": 5e-4, "demand": 0.20, "roughness": 0.10, "topology": 1},
    ]


def generate_cases(
    seeds: list[int],
    conditions: list[StressCondition],
    *,
    args: argparse.Namespace,
    base: WaterNetwork,
    sensors: list[int],
    candidates: list[int],
    leak_bounds: tuple[float, float],
) -> tuple[list[GeneratedCase], list[dict[str, object]]]:
    cases: list[GeneratedCase] = []
    failures: list[dict[str, object]] = []
    for seed in seeds:
        for condition_index, condition in enumerate(conditions):
            regime_rng = np.random.default_rng(np.random.SeedSequence([seed, condition_index, 303]))
            truth_network = clone_network(
                base,
                demand_cv=float(condition["demand"]),
                roughness_cv=float(condition["roughness"]),
                topology_change=bool(condition["topology"]),
                rng=regime_rng,
            )
            solver = ExperimentHydraulicSolver(truth_network, tolerance=1e-8, root_tolerance=1e-10)
            for leak_count in (1, 2):
                for trial in range(args.trials_per_condition):
                    rng = np.random.default_rng(np.random.SeedSequence([seed, condition_index, leak_count, trial, 707]))
                    support = tuple(sorted(map(int, rng.choice(candidates, size=leak_count, replace=False))))
                    rates = rng.uniform(leak_bounds[0], leak_bounds[1], size=leak_count)
                    try:
                        observed = solve_response(solver, truth_network.demands, sensors, support, rates)
                    except RuntimeError as error:
                        failures.append(
                            {
                                "seed": seed,
                                "condition": condition["condition"],
                                "leak_count": leak_count,
                                "trial": trial,
                                "support": ";".join(map(str, support)),
                                "rates": ";".join(map(str, rates)),
                                "error": str(error),
                            }
                        )
                        continue
                    observed += rng.normal(0.0, args.bootstrap_noise_std, size=len(sensors))
                    if float(condition["drift"]) > 0.0:
                        observed += float(rng.normal(0.0, float(condition["drift"])))
                    if int(condition["outliers"]) > 0:
                        selected = rng.choice(len(sensors), size=int(condition["outliers"]), replace=False)
                        scale = max(float(np.linalg.norm(observed) / np.sqrt(len(observed))), args.bootstrap_noise_std)
                        observed[selected] += rng.choice([-1.0, 1.0], size=len(selected)) * 8.0 * scale
                    keep = np.ones(len(sensors), dtype=bool)
                    remove_count = int(round(float(condition["dropout"]) * len(sensors)))
                    if remove_count:
                        keep[rng.choice(len(sensors), size=remove_count, replace=False)] = False
                    cases.append(
                        {
                            "seed": seed,
                            "condition": condition["condition"],
                            "leak_count": leak_count,
                            "trial": trial,
                            "support": support,
                            "rates": rates,
                            "observed": observed,
                            "keep": keep,
                        }
                    )
    return cases, failures


def method_prediction(
    method: str,
    A: np.ndarray,
    observed: np.ndarray,
    D: np.ndarray,
    parameters: dict[str, float],
) -> np.ndarray:
    if method == "Ridge":
        return solve_ridge(A, observed, parameters["alpha"], non_negative=True)
    if method == "Huber-Ridge":
        return solve_huber_ridge(A, observed, alpha=parameters["alpha"], delta=parameters["delta"])
    if method == "Graph-fused LASSO":
        return solve_graph_fused_lasso(
            A,
            observed,
            D,
            alpha=parameters["alpha"],
            gamma=parameters["gamma"],
        )
    raise ValueError(f"Unknown method: {method}")


def choose_hyperparameters(
    args: argparse.Namespace,
    cases: list[GeneratedCase],
    A: np.ndarray,
    D: np.ndarray,
    candidates: list[int],
) -> tuple[dict[str, dict[str, float]], pd.DataFrame]:
    grids = {
        "Ridge": [{"alpha": value} for value in args.ridge_alphas],
        "Huber-Ridge": [{"alpha": args.huber_alpha, "delta": value} for value in args.huber_deltas],
        "Graph-fused LASSO": [{"alpha": alpha, "gamma": gamma} for alpha, gamma in itertools.product(args.fused_alphas, args.fused_gammas)],
    }
    rows: list[dict[str, object]] = []
    chosen: dict[str, dict[str, float]] = {}
    for method, parameter_grid in grids.items():
        best_key = (-float("inf"), -float("inf"))
        best_parameters: dict[str, float] | None = None
        for parameters in parameter_grid:
            hits: list[int] = []
            residuals: list[float] = []
            for case in cases:
                keep = np.asarray(case["keep"], dtype=bool)
                observed = np.asarray(case["observed"], dtype=float)[keep]
                prediction = method_prediction(method, A[keep], observed, D, parameters)
                ranking = sorted(candidates, key=lambda index: (-abs(float(prediction[index])), index))
                hits.append(int(ranking[0] in set(case["support"])))
                residuals.append(float(np.linalg.norm(A[keep] @ prediction - observed)))
            hit_rate = float(np.mean(hits))
            mean_residual = float(np.mean(residuals))
            row = {"method": method, **parameters, "top_1_hit_rate": hit_rate, "mean_residual": mean_residual}
            rows.append(row)
            score = (hit_rate, -mean_residual)
            if score > best_key:
                best_key = score
                best_parameters = {key: float(value) for key, value in parameters.items()}
        if best_parameters is None:
            raise RuntimeError(f"No hyperparameter configuration was evaluated for {method}")
        chosen[method] = best_parameters
    return chosen, pd.DataFrame(rows)


def evaluate_cases(
    cases: list[GeneratedCase],
    A: np.ndarray,
    D: np.ndarray,
    candidates: list[int],
    parameters: dict[str, dict[str, float]],
    split: str,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for case in cases:
        keep = np.asarray(case["keep"], dtype=bool)
        observed = np.asarray(case["observed"], dtype=float)[keep]
        for method, settings in parameters.items():
            prediction = method_prediction(method, A[keep], observed, D, settings)
            ranking = sorted(candidates, key=lambda index: (-abs(float(prediction[index])), index))
            support = set(map(int, case["support"]))
            top_score, second_score, margin = ranking_confidence(prediction, candidates)
            residual_ratio = float(np.linalg.norm(A[keep] @ prediction - observed) / max(np.linalg.norm(observed), np.finfo(float).eps))
            rows.append(
                {
                    "split": split,
                    "seed": case["seed"],
                    "condition": case["condition"],
                    "leak_count": case["leak_count"],
                    "trial": case["trial"],
                    "method": method,
                    "true_support": ";".join(map(str, case["support"])),
                    "predicted_top": ranking[0],
                    "top_1_hit": int(ranking[0] in support),
                    "top_3_hit": int(bool(set(ranking[:3]).intersection(support))),
                    "exact_top_count_set": int(set(ranking[: int(case["leak_count"])]) == support),
                    "sensors_retained": int(np.sum(keep)),
                    "top_score": top_score,
                    "second_score": second_score,
                    "score_margin": margin,
                    "relative_residual": residual_ratio,
                }
            )
    return pd.DataFrame(rows)


def add_calibration(
    calibration: pd.DataFrame,
    test: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    test = test.copy()
    summaries: list[dict[str, object]] = []
    feature_names = ["score_margin", "relative_residual", "top_score"]
    for method in sorted(test["method"].unique()):
        calibration_method = calibration.loc[calibration["method"] == method]
        test_method = test.loc[test["method"] == method]
        probabilities, _ = fit_error_calibrator(
            calibration_method[feature_names].to_numpy(float),
            calibration_method["top_1_hit"].to_numpy(int),
            test_method[feature_names].to_numpy(float),
        )
        test.loc[test_method.index, "calibrated_hit_probability"] = probabilities
        for condition, frame in test.loc[test_method.index].groupby("condition"):
            metrics = calibration_metrics(
                frame["calibrated_hit_probability"].to_numpy(float),
                frame["top_1_hit"].to_numpy(int),
            )
            summaries.append({"method": method, "condition": condition, "n": len(frame), **metrics})
    return test, pd.DataFrame(summaries)


def make_plots(
    output: Path,
    linearisation: pd.DataFrame,
    robustness: pd.DataFrame,
    calibrated: pd.DataFrame,
) -> None:
    figure, axis = plt.subplots(figsize=(8, 5))
    grouped = linearisation.groupby(["magnitude_m3s_each", "leak_count"])[["fixed_A_relative_error", "regime_A_relative_error"]].median()
    for leak_count in sorted(linearisation["leak_count"].unique()):
        frame = grouped.xs(leak_count, level="leak_count")
        axis.plot(frame.index * 1_000, frame["fixed_A_relative_error"], marker="o", label=f"Fixed A, {leak_count} leak")
        axis.plot(frame.index * 1_000, frame["regime_A_relative_error"], marker="x", linestyle="--", label=f"Regime A, {leak_count} leak")
    axis.set_xscale("log")
    axis.set_yscale("log")
    axis.set_xlabel("Leak magnitude per node (L/s)")
    axis.set_ylabel("Median relative model error")
    axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(output / "linearisation_breakdown.png", dpi=180)
    plt.close(figure)

    summary = robustness.groupby(["condition", "method"])["top_1_hit"].mean().unstack()
    figure, axis = plt.subplots(figsize=(11, 5))
    summary.plot(kind="bar", ax=axis)
    axis.set_ylabel("Top-1 hit rate")
    axis.set_ylim(0, 1)
    axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(output / "robustness_comparison.png", dpi=180)
    plt.close(figure)

    figure, axis = plt.subplots(figsize=(6, 6))
    for method, frame in calibrated.groupby("method"):
        frame = frame.copy()
        frame["bin"] = pd.cut(frame["calibrated_hit_probability"], np.linspace(0, 1, 6), include_lowest=True)
        curve = frame.groupby("bin", observed=True).agg(confidence=("calibrated_hit_probability", "mean"), accuracy=("top_1_hit", "mean"))
        axis.plot(curve["confidence"], curve["accuracy"], marker="o", label=method)
    axis.plot([0, 1], [0, 1], color="black", linestyle="--")
    axis.set_xlabel("Predicted probability of a top-1 hit")
    axis.set_ylabel("Observed hit rate")
    axis.legend(fontsize=8)
    figure.tight_layout()
    figure.savefig(output / "confidence_calibration.png", dpi=180)
    plt.close(figure)


def main() -> None:
    args = parse_args()
    if set(args.calibration_seeds).intersection(args.test_seeds):
        raise ValueError("Calibration and test seeds must be disjoint")
    network_path = ROOT / args.network
    output = ROOT / args.output_dir
    cache = output / "cache"
    ensure_dirs(output, cache)
    network_data = load_network_data(network_path)
    base = load_network_from_json(str(network_path))
    sensors = [network_data.id_to_index[int(node)] for node in network_data.raw["metadata"]["sensor_nodes"]]
    candidates = leak_candidate_indices(network_data)
    leak_bounds = documented_leak_range(network_data)
    A = compute_or_load_full_sensitivity(network_path, cache, epsilon=1e-5)[sensors]
    index_edges = [(network_data.id_to_index[int(a)], network_data.id_to_index[int(b)]) for a, b in network_data.edges]
    D = incidence_difference_matrix(network_data.num_nodes, index_edges)

    linearisation, superposition, oracle, controlled_failures = controlled_experiment(args, base, sensors, candidates, A, leak_bounds)
    clean_condition = [corruption_conditions()[0]]
    calibration_cases, calibration_failures = generate_cases(
        args.calibration_seeds,
        clean_condition,
        args=args,
        base=base,
        sensors=sensors,
        candidates=candidates,
        leak_bounds=leak_bounds,
    )
    parameters, tuning = choose_hyperparameters(args, calibration_cases, A, D, candidates)
    calibration_trials = evaluate_cases(calibration_cases, A, D, candidates, parameters, "calibration")
    test_cases, test_failures = generate_cases(
        args.test_seeds,
        corruption_conditions(),
        args=args,
        base=base,
        sensors=sensors,
        candidates=candidates,
        leak_bounds=leak_bounds,
    )
    test_trials = evaluate_cases(test_cases, A, D, candidates, parameters, "test")
    calibrated_trials, calibration_summary = add_calibration(calibration_trials, test_trials)
    robustness_summary = pd.DataFrame(
        calibrated_trials.groupby(["condition", "method", "leak_count"])
        .agg(
            cases=("top_1_hit", "size"),
            top_1_hit_rate=("top_1_hit", "mean"),
            top_3_hit_rate=("top_3_hit", "mean"),
            exact_set_rate=("exact_top_count_set", "mean"),
            mean_relative_residual=("relative_residual", "mean"),
        )
        .reset_index()
    )
    failure_lookup: dict[tuple[str, int], int] = {}
    for failure in test_failures:
        key = (str(failure["condition"]), int(str(failure["leak_count"])))
        failure_lookup[key] = failure_lookup.get(key, 0) + 1
    summary_conditions = np.asarray(robustness_summary["condition"], dtype=str)
    summary_leak_counts = np.asarray(robustness_summary["leak_count"], dtype=int)
    robustness_summary["hydraulic_failures"] = [
        failure_lookup.get((str(condition), int(leak_count)), 0)
        for condition, leak_count in zip(summary_conditions, summary_leak_counts, strict=True)
    ]
    robustness_summary["attempted_cases"] = robustness_summary["cases"] + robustness_summary["hydraulic_failures"]
    robustness_summary["hydraulic_convergence_rate"] = robustness_summary["cases"] / robustness_summary["attempted_cases"]

    artifacts = {
        "linearisation_breakdown_trials.csv": linearisation,
        "superposition_trials.csv": superposition,
        "oracle_support_comparison.csv": oracle,
        "controlled_hydraulic_failures.csv": controlled_failures,
        "hyperparameter_selection.csv": tuning,
        "calibration_trials.csv": calibration_trials,
        "robustness_trials.csv": calibrated_trials,
        "robustness_summary.csv": robustness_summary,
        "calibration_summary.csv": calibration_summary,
        "robustness_hydraulic_failures.csv": pd.DataFrame(calibration_failures + test_failures),
    }
    for filename, frame in artifacts.items():
        frame.to_csv(output / filename, index=False)
    controlled_affected_cases = (
        int(np.sum(np.asarray(controlled_failures["affected_cases"], dtype=int))) if "affected_cases" in controlled_failures else 0
    )
    run_summary = {
        "network": str(network_path.relative_to(ROOT)),
        "sensor_count": len(sensors),
        "candidate_count": len(candidates),
        "leak_bounds_m3s": leak_bounds,
        "calibration_seeds": args.calibration_seeds,
        "test_seeds": args.test_seeds,
        "selected_hyperparameters": parameters,
        "controlled_cases": len(linearisation),
        "controlled_hydraulic_failures": len(controlled_failures),
        "controlled_affected_cases": controlled_affected_cases,
        "robustness_test_cases": len(test_cases),
        "robustness_hydraulic_failures": len(calibration_failures) + len(test_failures),
        "notes": {
            "fixed_A_error": "Includes local linearisation and operating-regime/topology mismatch.",
            "regime_A_error": "Uses a tangent recomputed in the truth regime and isolates finite-amplitude linearisation error.",
            "oracle_support": "True support and leak count are supplied; no shortlist or count error is possible.",
            "calibration": "Correctness calibrators are fitted only on disjoint clean calibration seeds.",
        },
    }
    (output / "run_summary.json").write_text(json.dumps(run_summary, indent=2), encoding="utf-8")
    make_plots(output, linearisation, calibrated_trials, calibrated_trials)
    print(f"Wrote linear-limitations benchmark to {output}")


if __name__ == "__main__":
    main()
