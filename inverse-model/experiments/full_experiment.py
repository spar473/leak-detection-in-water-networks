"""Research-grade end-to-end inverse experiment runner."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List
import shutil

import networkx as nx
import numpy as np
import pandas as pd

from analysis import LambdaSweepRunner, ModelEvaluator, TopologyDiagnostics, generate_leak_matrix
from analysis.model_evaluator import ModelSpec
from core.sensitivity import SensitivityAnalyzer
from core.solver import HydraulicSolver
from utils.loaders import load_network_from_json
from utils.plotting_research import (
    plot_lambda_metrics,
    plot_lcurve,
    plot_model_comparison,
    plot_reconstruction_heatmaps,
    plot_topology_diagnostics,
)


@dataclass
class ExperimentConfig:
    experiment_name: str
    network_path: str
    output_root: str
    sensor_count: int
    sensor_strategy: str = "random"
    train_samples: int = 256
    val_samples: int = 128
    test_samples: int = 128
    noise_sigma_abs: float = 0.0
    noise_sigma_rel: float = 0.02
    sensor_noise_std: float = 0.0
    leak_sampling: str = "random"
    min_leaks: int = 1
    max_leaks: int = 5
    min_leak_rate: float = 0.001
    max_leak_rate: float = 0.05
    models: List[str] = None
    lambda_grid: List[float] = None
    seed: int = 42
    lasso_non_negative: bool = False
    ridge_non_negative: bool = False
    ols_method: str = "lstsq"

    def __post_init__(self):
        if self.models is None:
            self.models = ["lasso", "ridge", "ols"]
        if self.lambda_grid is None:
            self.lambda_grid = np.logspace(-6, 2, 41).tolist()


def _network_graph(network) -> nx.Graph:
    graph = nx.Graph()
    graph.add_nodes_from(range(network.num_nodes))
    node_map = {int(node_id): idx for idx, node_id in enumerate(network.nodes)}
    for src, tgt in network.edges:
        graph.add_edge(node_map[int(src)], node_map[int(tgt)])
    return graph


def choose_sensor_nodes(network, sensor_count: int, strategy: str, seed: int) -> List[int]:
    if sensor_count <= 0 or sensor_count >= network.num_nodes:
        return list(range(network.num_nodes))

    rng = np.random.RandomState(seed)
    graph = _network_graph(network)

    if strategy == "random":
        return sorted(rng.choice(network.num_nodes, size=sensor_count, replace=False).tolist())
    if strategy == "high-degree":
        return sorted([node for node, _ in sorted(graph.degree, key=lambda item: item[1], reverse=True)[:sensor_count]])
    if strategy == "centrality":
        centrality = nx.betweenness_centrality(graph, normalized=True)
        return sorted([node for node, _ in sorted(centrality.items(), key=lambda item: item[1], reverse=True)[:sensor_count]])
    if strategy == "clustered":
        degree_sorted = sorted(graph.degree, key=lambda item: item[1], reverse=True)
        seed_node = degree_sorted[0][0] if degree_sorted else 0
        distances = nx.single_source_shortest_path_length(graph, seed_node)
        return sorted([node for node, _ in sorted(distances.items(), key=lambda item: item[1])[:sensor_count]])

    raise ValueError(f"Unknown sensor strategy: {strategy}")


def make_measurements(
    x_true: np.ndarray,
    A: np.ndarray,
    sigma_abs: float,
    sigma_rel: float,
    sensor_noise_std: float,
    rng: np.random.RandomState,
) -> tuple[np.ndarray, np.ndarray]:
    y_clean = x_true @ A.T
    sensor_scales = np.ones(y_clean.shape[1])
    if sensor_noise_std > 0.0:
        sensor_scales = rng.normal(1.0, sensor_noise_std, size=y_clean.shape[1])
        sensor_scales = np.clip(sensor_scales, 0.0, None)
    noise_scale = (sigma_abs + sigma_rel * np.abs(y_clean)) * sensor_scales
    y_noisy = y_clean + rng.normal(0.0, noise_scale, size=y_clean.shape)
    return y_noisy, y_clean


def _build_schema_dirs(root: Path, experiment_name: str, models: List[str]) -> Dict[str, Path]:
    base = root / experiment_name
    dirs = {
        "base": base,
        "plots": base / "plots",
        "models": base / "models",
    }
    for model in models:
        dirs[f"model_{model}"] = base / "models" / model
        dirs[f"model_{model}_plots"] = base / "models" / model / "plots"

    for path in dirs.values():
        path.mkdir(parents=True, exist_ok=True)
    return dirs


def run_full_experiment(config: ExperimentConfig | Dict[str, Any]) -> Dict[str, Any]:
    """Run full fair-comparison inverse experiment and emit standardized artifacts."""
    cfg = config if isinstance(config, ExperimentConfig) else ExperimentConfig(**config)
    rng = np.random.RandomState(cfg.seed)

    output_dirs = _build_schema_dirs(Path(cfg.output_root), cfg.experiment_name, [m.lower() for m in cfg.models])

    network = load_network_from_json(cfg.network_path)
    sensor_nodes = choose_sensor_nodes(network, cfg.sensor_count, cfg.sensor_strategy, cfg.seed)

    hydraulic_solver = HydraulicSolver(network, tolerance=1e-3, relax=0.4)
    baseline = hydraulic_solver.solve(network.demands, leaks=None)
    if (not baseline["converged"]) or baseline["residual"] > 1e-2:
        raise RuntimeError("Baseline hydraulic solve is unstable; aborting experiment.")

    analyzer = SensitivityAnalyzer(hydraulic_solver, epsilon=1e-4)
    A = analyzer.compute_A(network.demands, sensor_nodes=sensor_nodes)["A"]

    graph = _network_graph(network)

    x_train = generate_leak_matrix(
        num_samples=cfg.train_samples,
        num_nodes=network.num_nodes,
        min_leaks=cfg.min_leaks,
        max_leaks=cfg.max_leaks,
        min_leak_rate=cfg.min_leak_rate,
        max_leak_rate=cfg.max_leak_rate,
        rng=rng,
        sampling=cfg.leak_sampling,
        graph=graph,
    )
    x_val = generate_leak_matrix(
        num_samples=cfg.val_samples,
        num_nodes=network.num_nodes,
        min_leaks=cfg.min_leaks,
        max_leaks=cfg.max_leaks,
        min_leak_rate=cfg.min_leak_rate,
        max_leak_rate=cfg.max_leak_rate,
        rng=rng,
        sampling=cfg.leak_sampling,
        graph=graph,
    )
    x_test = generate_leak_matrix(
        num_samples=cfg.test_samples,
        num_nodes=network.num_nodes,
        min_leaks=cfg.min_leaks,
        max_leaks=cfg.max_leaks,
        min_leak_rate=cfg.min_leak_rate,
        max_leak_rate=cfg.max_leak_rate,
        rng=rng,
        sampling=cfg.leak_sampling,
        graph=graph,
    )

    y_train, _ = make_measurements(x_train, A, cfg.noise_sigma_abs, cfg.noise_sigma_rel, cfg.sensor_noise_std, rng)
    y_val, _ = make_measurements(x_val, A, cfg.noise_sigma_abs, cfg.noise_sigma_rel, cfg.sensor_noise_std, rng)
    y_test, y_test_clean = make_measurements(x_test, A, cfg.noise_sigma_abs, cfg.noise_sigma_rel, cfg.sensor_noise_std, rng)

    lambda_grid = np.asarray(cfg.lambda_grid, dtype=float)
    specs = []
    for model in [m.lower() for m in cfg.models]:
        if model == "lasso":
            specs.append(ModelSpec(name="lasso", lambda_grid=lambda_grid, params={"non_negative": cfg.lasso_non_negative}))
        elif model == "ridge":
            specs.append(ModelSpec(name="ridge", lambda_grid=lambda_grid, params={"non_negative": cfg.ridge_non_negative, "use_closed_form": True}))
        elif model == "ols":
            specs.append(ModelSpec(name="ols", params={"method": cfg.ols_method}))
        else:
            raise ValueError(f"Unsupported model: {model}")

    evaluator = ModelEvaluator(specs, selection_metric="nrmse")
    eval_result = evaluator.evaluate(A, x_train, y_train, x_val, y_val, x_test, y_test, y_test_clean=y_test_clean)

    summary_rows = []
    prediction_map = {}
    leak_counts_test = np.sum(x_test > 1e-6, axis=1)
    sparsity_test = leak_counts_test / float(x_test.shape[1])
    breakdown_rows = []

    for model_name, payload in eval_result["models"].items():
        model_dir = output_dirs[f"model_{model_name}"]
        model_plot_dir = output_dirs[f"model_{model_name}_plots"]

        metrics = payload["metrics"]
        diagnostics = payload["diagnostics"]
        x_hat = payload["x_test_hat"]
        prediction_map[model_name] = x_hat

        metrics_payload = {
            "model": model_name,
            "lambda_selected": payload["lambda_selected"],
            "metrics": metrics,
            "diagnostics": diagnostics,
        }
        (model_dir / "metrics.json").write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

        if payload["validation"]:
            pd.DataFrame(payload["validation"]).to_csv(model_dir / "validation_scores.csv", index=False)

        summary_rows.append(
            {
                "model": model_name,
                "lambda_selected": payload["lambda_selected"],
                **{k: float(v) for k, v in metrics.items()},
                **{k: float(v) for k, v in diagnostics.items()},
            }
        )

        abs_error = np.linalg.norm(x_test - x_hat, axis=1)
        residual_norm = np.linalg.norm(y_test - x_hat @ A.T, axis=1)
        for idx in range(x_test.shape[0]):
            breakdown_rows.append(
                {
                    "model": model_name,
                    "leak_count": int(leak_counts_test[idx]),
                    "sparsity": float(sparsity_test[idx]),
                    "abs_error": float(abs_error[idx]),
                    "residual_norm": float(residual_norm[idx]),
                }
            )

        if model_name in {"lasso", "ridge"}:
            sweep = LambdaSweepRunner(lambda_grid=lambda_grid)
            sweep_df, predictions = sweep.run(
                model_name=model_name,
                A=A,
                y_train=y_train,
                x_eval=x_test,
                y_eval=y_test,
                true_measurements=y_test_clean,
            )
            lambda_opt = float(payload["lambda_selected"]) if payload["lambda_selected"] is not None else None
            sweep_df.to_csv(model_dir / "lambda_sweep.csv", index=False)
            sweep.plot_lcurve(sweep_df, model_plot_dir / "lcurve.png", lambda_opt=lambda_opt)
            sweep.plot_metrics_vs_lambda(sweep_df, model_plot_dir / "lambda_metrics.png")
            sweep.save_animation(predictions, model_plot_dir / "lambda_sweep.gif")

    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(output_dirs["base"] / "summary.csv", index=False)

    breakdown_df = pd.DataFrame(breakdown_rows)
    if not breakdown_df.empty:
        by_leaks = (
            breakdown_df.groupby(["model", "leak_count"])[["abs_error", "residual_norm"]]
            .mean()
            .reset_index()
            .sort_values(["model", "leak_count"])
        )
        by_leaks.to_csv(output_dirs["plots"] / "performance_by_leak_count.csv", index=False)

        bins = [-1e-9, 0.02, 0.05, 0.1, 1.0]
        labels = ["very_sparse", "sparse", "moderate", "dense"]
        breakdown_df["sparsity_band"] = pd.cut(breakdown_df["sparsity"], bins=bins, labels=labels)
        by_sparsity = (
            breakdown_df.groupby(["model", "sparsity_band"], observed=False)[["abs_error", "residual_norm"]]
            .mean()
            .reset_index()
            .sort_values(["model", "sparsity_band"])
        )
        by_sparsity.to_csv(output_dirs["plots"] / "performance_by_sparsity.csv", index=False)

    topology = TopologyDiagnostics()
    ridge_lambda = 0.0
    if "ridge" in eval_result["models"] and eval_result["models"]["ridge"]["lambda_selected"] is not None:
        ridge_lambda = float(eval_result["models"]["ridge"]["lambda_selected"])
    topo = topology.compute(A, ridge_lambda=ridge_lambda)

    rank_inputs = {}
    sensor_counts = sorted(set(np.linspace(2, len(sensor_nodes), min(len(sensor_nodes), 10), dtype=int).tolist()))
    for count in sensor_counts:
        rank_inputs[count] = A[:count, :]
    rank_df = topology.rank_vs_sensors(rank_inputs)
    rank_df.to_csv(output_dirs["plots"] / "rank_vs_sensors.csv", index=False)

    corr_df = pd.DataFrame(topo["column_correlation"])
    corr_df.to_csv(output_dirs["plots"] / "column_correlation.csv", index=False)
    pd.DataFrame({"singular_value": topo["singular_values"]}).to_csv(output_dirs["plots"] / "singular_values.csv", index=False)
    topology.indistinguishable_pairs(topo["column_correlation"]).to_csv(
        output_dirs["plots"] / "indistinguishable_pairs.csv", index=False
    )

    plot_model_comparison(summary_df, output_dirs["plots"] / "metrics_comparison.png")
    plot_reconstruction_heatmaps(x_test, prediction_map, output_dirs["plots"] / "reconstruction_examples.png")
    plot_topology_diagnostics(
        np.asarray(topo["singular_values"]),
        np.asarray(topo["column_correlation"]),
        rank_df,
        output_dirs["plots"] / "topology_diagnostics.png",
    )

    if "lasso" in cfg.models:
        lasso_curve = output_dirs["models"] / "lasso" / "lambda_sweep.csv"
        lasso_gif = output_dirs["models"] / "lasso" / "plots" / "lambda_sweep.gif"
        if lasso_curve.exists():
            lasso_df = pd.read_csv(lasso_curve)
            lasso_lambda_opt = (
                float(eval_result["models"]["lasso"]["lambda_selected"])
                if eval_result["models"].get("lasso", {}).get("lambda_selected") is not None
                else None
            )
            plot_lcurve(lasso_df, output_dirs["plots"] / "lcurve.png", lambda_opt=lasso_lambda_opt)
            plot_lambda_metrics(lasso_df, output_dirs["plots"] / "lambda_metrics.png")
        if lasso_gif.exists():
            shutil.copy2(lasso_gif, output_dirs["plots"] / "lambda_sweep.gif")

    config_path = output_dirs["base"] / "config.json"
    config_path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")

    result = {
        "output_dir": str(output_dirs["base"]),
        "summary_csv": str(output_dirs["base"] / "summary.csv"),
        "config_json": str(config_path),
        "models": list(eval_result["models"].keys()),
        "topology": {
            "rank": int(topo["rank"]),
            "condition_number": float(topo["condition_number"]),
            "effective_degrees_of_freedom": float(topo["effective_degrees_of_freedom"]),
        },
    }
    return result
