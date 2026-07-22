#!/usr/bin/env python3
"""Sweep identifiability metrics across many 40-node networks.

The question this answers is:

    "How many independent leak parameters are actually visible to the sensors?"

For each generated network and sensor layout, the script computes the
sensitivity matrix A and reports rank/effective-rank diagnostics. This is not a
leak-localisation accuracy experiment; it is an identifiability experiment.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS_DIR = ROOT / "scripts"
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"

for path in (SCRIPTS_DIR, FORWARD_MODEL_DIR):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from core.network import WaterNetwork  # noqa: E402
from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from network_generator import DemandProfileGenerator, NetworkTopologyGenerator, _meshedness_coefficient  # noqa: E402


def parse_int_list(text: str) -> list[int]:
    values = [int(item.strip()) for item in text.split(",") if item.strip()]
    if not values:
        raise ValueError("Expected at least one comma-separated integer")
    if any(value <= 0 for value in values):
        raise ValueError("Values must be positive")
    return sorted(set(values))


def graph_to_water_network(graph, demands: np.ndarray) -> WaterNetwork:
    """Build a WaterNetwork directly from a generated NetworkX graph."""
    nodes = np.array(sorted(graph.nodes), dtype=int)
    edges = []
    lengths = []
    diameters = []
    roughnesses = []

    for u, v in sorted(graph.edges):
        edges.append([int(u), int(v)])
        lengths.append(float(graph[u][v].get("length", 1000.0)))
        diameters.append(float(graph[u][v].get("diameter", 250.0)))
        roughnesses.append(float(graph[u][v].get("roughness", 130.0)))

    params = {
        "length": np.array(lengths, dtype=float),
        "diameter": np.array(diameters, dtype=float),
        "roughness": np.array(roughnesses, dtype=float),
    }
    return WaterNetwork(nodes, np.array(edges, dtype=int), demands, params)


def choose_sensor_nodes(
    num_nodes: int,
    sensor_count: int,
    placement: str,
    rng: np.random.Generator,
    allow_source_sensor: bool,
) -> list[int]:
    """Choose all nodes or a sparse sensor subset."""
    candidate_nodes = np.arange(0 if allow_source_sensor else 1, num_nodes)
    if sensor_count <= 0:
        return candidate_nodes.astype(int).tolist()
    if sensor_count > len(candidate_nodes):
        raise ValueError("--sensor-count is larger than the available sensor candidate nodes")
    if sensor_count == len(candidate_nodes):
        return candidate_nodes.astype(int).tolist()

    if placement == "even":
        indices = np.linspace(0, len(candidate_nodes) - 1, sensor_count, dtype=int)
        return sorted(candidate_nodes[indices].astype(int).tolist())
    if placement == "random":
        return sorted(rng.choice(candidate_nodes, size=sensor_count, replace=False).astype(int).tolist())
    raise ValueError(f"Unknown sensor placement: {placement}")


def preprocess_sensitivity(A: np.ndarray, method: str) -> np.ndarray:
    if method == "none":
        return A
    if method == "demean":
        return A - A.mean(axis=0, keepdims=True)
    raise ValueError(f"Unknown preprocessing method: {method}")


def safe_column_correlation(A: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(A, axis=0)
    normalized = A / np.where(norms > 1e-20, norms, 1.0)
    corr = np.abs(normalized.T @ normalized)
    np.fill_diagonal(corr, 1.0)
    return corr


def energy_rank(singular_values: np.ndarray, fraction: float) -> int:
    energy = singular_values**2
    total = float(energy.sum())
    if total <= 0:
        return 0
    return int(np.searchsorted(np.cumsum(energy) / total, fraction) + 1)


def identifiability_metrics(A: np.ndarray, relative_cutoff: float) -> tuple[dict[str, float], np.ndarray]:
    """Compute hard and soft counts of identifiable parameters."""
    singular_values = np.linalg.svd(A, compute_uv=False)
    positive = singular_values[singular_values > 1e-12]

    rank = int(np.linalg.matrix_rank(A, tol=1e-12))
    largest = float(singular_values[0]) if singular_values.size else 0.0
    smallest = float(singular_values[-1]) if singular_values.size else 0.0
    condition = float("inf") if positive.size == 0 else float(largest / positive[-1])

    if positive.size == 0:
        entropy_effective_rank = 0.0
        stable_rank = 0.0
        participation_rank = 0.0
    else:
        weights = positive / positive.sum()
        entropy_effective_rank = float(np.exp(-np.sum(weights * np.log(weights))))
        stable_rank = float(np.sum(singular_values**2) / max(largest**2, 1e-20))
        participation_rank = float((np.sum(singular_values**2) ** 2) / max(np.sum(singular_values**4), 1e-20))

    numerical_rank_relative = int(np.sum(singular_values >= relative_cutoff * max(largest, 1e-20)))

    metrics = {
        "matrix_rank": rank,
        "nullity_candidate_space": int(A.shape[1] - rank),
        "rank_fraction_of_nodes": float(rank / A.shape[1]),
        "numerical_rank_relative": numerical_rank_relative,
        "relative_singular_cutoff": relative_cutoff,
        "entropy_effective_rank": entropy_effective_rank,
        "stable_rank": stable_rank,
        "participation_rank": participation_rank,
        "energy_rank_90": energy_rank(singular_values, 0.90),
        "energy_rank_95": energy_rank(singular_values, 0.95),
        "energy_rank_99": energy_rank(singular_values, 0.99),
        "condition_number_nonzero_singulars": condition,
        "largest_singular_value": largest,
        "smallest_singular_value": smallest,
    }
    return metrics, singular_values


def correlation_metrics(A: np.ndarray) -> dict[str, float]:
    corr = safe_column_correlation(A)
    off_diag = corr[~np.eye(corr.shape[0], dtype=bool)]
    per_node_max = np.max(corr - np.eye(corr.shape[0]), axis=1)
    return {
        "mean_abs_corr_offdiag": float(np.mean(off_diag)),
        "p95_abs_corr_offdiag": float(np.quantile(off_diag, 0.95)),
        "max_abs_corr_offdiag": float(np.max(off_diag)),
        "nodes_with_neighbor_corr_ge_0_99": int(np.sum(per_node_max >= 0.99)),
        "nodes_with_neighbor_corr_ge_0_999": int(np.sum(per_node_max >= 0.999)),
    }


def plot_metric_by_sensor_count(summary: pd.DataFrame, metric: str, output_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    sensor_counts = sorted(np.unique(summary["sensor_count"].to_numpy(dtype=int)).tolist())
    data = [
        summary.loc[summary["sensor_count"] == count, [metric]].to_numpy(dtype=float).ravel()
        for count in sensor_counts
    ]
    ax.boxplot(data, tick_labels=[str(count) for count in sensor_counts], showmeans=True)
    ax.set_xlabel("Sensor count")
    ax.set_ylabel(metric.replace("_", " "))
    ax.grid(axis="y", alpha=0.28)
    fig.tight_layout()
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def plot_singular_spectra(singular_values: pd.DataFrame, output_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8.8, 5.2))
    grouped = singular_values.groupby(["network_index", "sensor_count"])
    for _key, group in grouped:
        sensor_count = int(group["sensor_count"].iloc[0])
        ordered = group.sort_values("singular_index")
        ax.plot(
            ordered["singular_index"],
            ordered["singular_value"],
            linewidth=1.0,
            alpha=0.35,
            label=f"{sensor_count} sensors",
        )
    ax.set_yscale("log")
    ax.set_xlabel("Singular value index")
    ax.set_ylabel("Singular value")
    ax.grid(True, alpha=0.28)
    handles, labels = ax.get_legend_handles_labels()
    unique = {}
    for handle, label in zip(handles, labels):
        unique[label] = handle
    ax.legend(unique.values(), unique.keys(), title="Sensor count")
    fig.tight_layout()
    fig.savefig(output_path, dpi=220)
    plt.close(fig)


def run(args: argparse.Namespace) -> None:
    sensor_counts = parse_int_list(args.sensor_counts)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    singular_rows = []

    for network_index in range(args.networks):
        network_seed = args.seed + network_index
        graph = NetworkTopologyGenerator.random_network(
            num_nodes=args.nodes,
            edge_probability=args.meshedness,
            pipe_diameter_range=(args.diameter_min, args.diameter_max),
            roughness=args.roughness,
            seed=network_seed,
            area_size=args.area_size,
        )
        demands = DemandProfileGenerator.uniform_demands(
            num_nodes=args.nodes,
            demand_per_node=args.demand_per_node,
        )
        network = graph_to_water_network(graph, demands)
        solver = HydraulicSolver(network, tolerance=args.hydraulic_tolerance, relax=args.relax)
        analyzer = SensitivityAnalyzer(solver, epsilon=args.epsilon)

        for sensor_count in sensor_counts:
            sensor_seed = args.seed + 10000 * network_index + sensor_count
            rng = np.random.default_rng(sensor_seed)
            sensor_nodes = choose_sensor_nodes(
                network.num_nodes,
                sensor_count,
                args.sensor_placement,
                rng,
                args.allow_source_sensor,
            )
            sensitivity = analyzer.compute_A(network.demands, baseline_leaks=None, sensor_nodes=sensor_nodes)
            A = preprocess_sensitivity(sensitivity["A"], args.sensor_preprocess)
            rank_metrics, singular_values = identifiability_metrics(A, args.relative_singular_cutoff)
            corr_metrics = correlation_metrics(A)

            rows.append(
                {
                    "network_index": network_index,
                    "network_seed": network_seed,
                    "sensor_seed": sensor_seed,
                    "num_nodes": network.num_nodes,
                    "num_edges": network.num_edges,
                    "sensor_count": len(sensor_nodes),
                    "sensor_nodes": ",".join(str(node) for node in sensor_nodes),
                    "sensor_placement": args.sensor_placement,
                    "sensor_preprocess": args.sensor_preprocess,
                    "allow_source_sensor": args.allow_source_sensor,
                    "meshedness_target": args.meshedness,
                    "meshedness_actual": float(_meshedness_coefficient(graph)),
                    "average_degree": float(np.mean([degree for _node, degree in graph.degree()])),
                    "max_degree": int(max(degree for _node, degree in graph.degree())),
                    **rank_metrics,
                    **corr_metrics,
                }
            )
            for singular_index, singular_value in enumerate(singular_values, start=1):
                singular_rows.append(
                    {
                        "network_index": network_index,
                        "network_seed": network_seed,
                        "sensor_count": len(sensor_nodes),
                        "singular_index": singular_index,
                        "singular_value": float(singular_value),
                    }
                )

    summary = pd.DataFrame(rows)
    singular_df = pd.DataFrame(singular_rows)
    aggregate = (
        summary.groupby("sensor_count")
        .agg(
            networks=("network_index", "count"),
            rank_mean=("matrix_rank", "mean"),
            rank_std=("matrix_rank", "std"),
            numerical_rank_mean=("numerical_rank_relative", "mean"),
            entropy_effective_rank_mean=("entropy_effective_rank", "mean"),
            stable_rank_mean=("stable_rank", "mean"),
            participation_rank_mean=("participation_rank", "mean"),
            energy_rank_95_mean=("energy_rank_95", "mean"),
            nullity_mean=("nullity_candidate_space", "mean"),
            mean_corr_mean=("mean_abs_corr_offdiag", "mean"),
            p95_corr_mean=("p95_abs_corr_offdiag", "mean"),
        )
        .reset_index()
    )

    summary.to_csv(output_dir / "rank_sweep_summary.csv", index=False)
    aggregate.to_csv(output_dir / "rank_sweep_by_sensor_count.csv", index=False)
    singular_df.to_csv(output_dir / "rank_sweep_singular_values.csv", index=False)
    (output_dir / "rank_sweep_metadata.json").write_text(
        json.dumps(vars(args), indent=2) + "\n",
        encoding="utf-8",
    )

    for metric in (
        "matrix_rank",
        "numerical_rank_relative",
        "entropy_effective_rank",
        "stable_rank",
        "participation_rank",
        "energy_rank_95",
        "mean_abs_corr_offdiag",
    ):
        plot_metric_by_sensor_count(summary, metric, output_dir / f"{metric}_by_sensor_count.png")
    plot_singular_spectra(singular_df, output_dir / "singular_value_spectra.png")

    print("\nRank/effective-parameter sweep complete")
    print(f"  output_dir: {output_dir}")
    print("\nAggregate by sensor count:")
    print(
        aggregate[
            [
                "sensor_count",
                "rank_mean",
                "numerical_rank_mean",
                "entropy_effective_rank_mean",
                "stable_rank_mean",
                "energy_rank_95_mean",
                "nullity_mean",
                "p95_corr_mean",
            ]
        ].to_string(index=False)
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Sweep sensitivity-rank metrics across 40-node networks")
    parser.add_argument("--networks", type=int, default=20, help="Number of random network topologies")
    parser.add_argument("--nodes", type=int, default=40)
    parser.add_argument("--sensor-counts", type=str, default="5,10,20,39")
    parser.add_argument("--sensor-placement", choices=["random", "even"], default="random")
    parser.add_argument("--sensor-preprocess", choices=["none", "demean"], default="demean")
    parser.add_argument("--allow-source-sensor", action="store_true")
    parser.add_argument("--meshedness", type=float, default=0.28)
    parser.add_argument("--area-size", type=float, default=500.0)
    parser.add_argument("--diameter-min", type=float, default=80.0)
    parser.add_argument("--diameter-max", type=float, default=300.0)
    parser.add_argument("--roughness", type=float, default=130.0)
    parser.add_argument("--demand-per-node", type=float, default=5e-4)
    parser.add_argument("--epsilon", type=float, default=1e-5)
    parser.add_argument("--hydraulic-tolerance", type=float, default=1e-6)
    parser.add_argument("--relax", type=float, default=0.4)
    parser.add_argument("--relative-singular-cutoff", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=20260507)
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(ROOT / "results" / "rank_sweep_40node_networks"),
    )
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
