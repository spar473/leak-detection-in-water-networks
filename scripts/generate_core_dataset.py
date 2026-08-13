#!/usr/bin/env python3
"""Generate the bare-bones nodal-leak dataset for the core project.

This intentionally leaves out realism extensions such as pipe leak events,
materials, hydrants, valve assets, and leakage-fraction calibration. The goal is
to produce the simplest dataset needed to test the inverse problem:

    pressure residual at sensors ~= sensitivity matrix @ nodal leak vector

Outputs:
  - network/network.json
  - scenario/train.csv
  - scenario/test.csv
  - scenario/sensor_nodes.csv
  - scenario/baseline_heads.csv
  - scenario/metadata.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
INVERSE_MODEL_DIR = ROOT / "inverse-model"
SCRIPTS_DIR = ROOT / "scripts"

for path in (SCRIPTS_DIR, FORWARD_MODEL_DIR, INVERSE_MODEL_DIR):
    path_str = str(path)
    if path_str not in sys.path:
        sys.path.insert(0, path_str)

from core.sensitivity import SensitivityAnalyzer  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402
from network_generator import DemandProfileGenerator, NetworkExporter, NetworkTopologyGenerator  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def choose_sensor_nodes(
    num_nodes: int,
    sensor_count: int,
    placement: str,
    rng: np.random.Generator,
    allow_source_sensor: bool,
) -> list[int]:
    """Choose sensor nodes for the generated scenarios."""
    candidate_nodes = np.arange(0 if allow_source_sensor else 1, num_nodes)
    if sensor_count <= 0:
        return candidate_nodes.astype(int).tolist()
    if sensor_count > len(candidate_nodes):
        raise ValueError("--sensor-count is larger than the number of available sensor candidate nodes")
    if sensor_count == len(candidate_nodes):
        return candidate_nodes.astype(int).tolist()

    if placement == "even":
        indices = np.linspace(0, len(candidate_nodes) - 1, sensor_count, dtype=int)
        return sorted(candidate_nodes[indices].astype(int).tolist())

    if placement == "random":
        return sorted(rng.choice(candidate_nodes, size=sensor_count, replace=False).astype(int).tolist())

    raise ValueError(f"Unknown sensor placement: {placement}")


def generate_leak_vectors(
    rng: np.random.Generator,
    sample_count: int,
    num_nodes: int,
    leak_count: int,
    leak_min: float,
    leak_max: float,
    allow_source_leak: bool,
) -> np.ndarray:
    """Generate sparse nodal leak vectors with known leak locations."""
    candidate_nodes = np.arange(num_nodes if allow_source_leak else 1, num_nodes)
    if allow_source_leak:
        candidate_nodes = np.arange(num_nodes)
    if len(candidate_nodes) == 0:
        raise ValueError("No candidate leak nodes are available")

    active_count = max(1, min(leak_count, len(candidate_nodes)))
    leaks = np.zeros((sample_count, num_nodes), dtype=float)
    for row_idx in range(sample_count):
        leak_nodes = rng.choice(candidate_nodes, size=active_count, replace=False)
        leak_rates = rng.uniform(leak_min, leak_max, size=active_count)
        leaks[row_idx, leak_nodes] = leak_rates
    return leaks


def build_rows(
    demands: np.ndarray,
    leak_vectors: np.ndarray,
    sensor_nodes: list[int],
    A: np.ndarray,
    noise_scale: float,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Build scenario rows with clean and noisy sensor residuals."""
    rows = []
    num_nodes = len(demands)

    for leak_vector in leak_vectors:
        residual_clean = A @ leak_vector
        noise_std = 0.0 if noise_scale <= 0 else max(1e-12, noise_scale * float(np.std(residual_clean)))
        residual_noisy = residual_clean + rng.normal(0.0, noise_std, size=residual_clean.shape)

        row: dict[str, float] = {}
        for node in range(num_nodes):
            row[f"demand_{node}"] = float(demands[node])
        for node in range(num_nodes):
            row[f"leak_{node}"] = float(leak_vector[node])
        for sensor_idx, node in enumerate(sensor_nodes):
            row[f"head_{node}"] = float(residual_clean[sensor_idx])
        for sensor_idx, node in enumerate(sensor_nodes):
            row[f"head_noisy_{node}"] = float(residual_noisy[sensor_idx])
        rows.append(row)

    return pd.DataFrame(rows)


def validate_sensitivity_matrix(
    A: np.ndarray,
    baseline_heads: np.ndarray,
    leak_max: float,
    leak_count: int,
    max_abs_residual: float,
    max_column_norm_ratio: float,
) -> dict[str, float]:
    """Reject non-finite or numerically implausible sensitivity matrices."""
    if not np.all(np.isfinite(A)) or not np.all(np.isfinite(baseline_heads)):
        raise RuntimeError("Hydraulic sensitivity analysis produced non-finite values")

    column_norms = np.linalg.norm(A, axis=0)
    positive_norms = column_norms[column_norms > 1e-12]
    if positive_norms.size == 0:
        raise RuntimeError("Hydraulic sensitivity matrix has no observable leak columns")

    median_norm = float(np.median(positive_norms))
    max_norm = float(np.max(positive_norms))
    norm_ratio = max_norm / max(median_norm, 1e-20)
    if norm_ratio > max_column_norm_ratio:
        raise RuntimeError(
            "Hydraulic sensitivity matrix contains an extreme column: "
            f"max/median norm={norm_ratio:.3g} exceeds {max_column_norm_ratio:.3g}"
        )

    active_count = max(1, min(int(leak_count), A.shape[1]))
    per_column_effect = np.max(np.abs(A), axis=0) * float(leak_max)
    worst_case_residual = float(np.sum(np.sort(per_column_effect)[-active_count:]))
    if worst_case_residual > max_abs_residual:
        raise RuntimeError(
            "Hydraulic sensitivity implies an implausible pressure residual: "
            f"worst-case bound={worst_case_residual:.3g} exceeds {max_abs_residual:.3g}"
        )

    return {
        "max_abs_sensitivity": float(np.max(np.abs(A))),
        "median_nonzero_column_norm": median_norm,
        "max_column_norm_ratio": norm_ratio,
        "worst_case_abs_residual_bound": worst_case_residual,
    }


def generate_core_dataset(args: argparse.Namespace) -> None:
    rng = np.random.default_rng(args.seed)
    output_root = Path(args.output_root)
    network_dir = output_root / "network"
    scenario_dir = output_root / "scenario"
    network_dir.mkdir(parents=True, exist_ok=True)
    scenario_dir.mkdir(parents=True, exist_ok=True)

    graph = NetworkTopologyGenerator.random_network(
        num_nodes=args.nodes,
        edge_probability=args.meshedness,
        pipe_diameter_range=(args.diameter_min, args.diameter_max),
        roughness=args.roughness,
        seed=args.seed,
        area_size=args.area_size,
    )
    demands = DemandProfileGenerator.uniform_demands(
        num_nodes=args.nodes,
        demand_per_node=args.demand_per_node,
    )
    NetworkExporter.to_json(
        G=graph,
        demands=demands,
        filename="network.json",
        output_dir=str(network_dir),
    )

    network_path = network_dir / "network.json"
    network = load_network_from_json(str(network_path))
    sensor_nodes = choose_sensor_nodes(
        network.num_nodes,
        args.sensor_count,
        args.sensor_placement,
        rng,
        args.allow_source_sensor,
    )

    solver = HydraulicSolver(network, tolerance=args.hydraulic_tolerance, relax=args.relax)
    analyzer = SensitivityAnalyzer(solver, epsilon=args.epsilon)
    sensitivity = analyzer.compute_A(network.demands, baseline_leaks=None, sensor_nodes=sensor_nodes)
    A = sensitivity["A"]
    baseline_heads = np.asarray(sensitivity["baseline_heads"], dtype=float)
    sensitivity_validation = validate_sensitivity_matrix(
        A,
        baseline_heads,
        leak_max=args.leak_max,
        leak_count=args.leak_count,
        max_abs_residual=args.max_abs_pressure_residual,
        max_column_norm_ratio=args.max_sensitivity_column_ratio,
    )

    total_samples = args.train_samples + args.test_samples
    leak_vectors = generate_leak_vectors(
        rng=rng,
        sample_count=total_samples,
        num_nodes=network.num_nodes,
        leak_count=args.leak_count,
        leak_min=args.leak_min,
        leak_max=args.leak_max,
        allow_source_leak=args.allow_source_leak,
    )
    all_rows = build_rows(
        demands=np.asarray(network.demands, dtype=float),
        leak_vectors=leak_vectors,
        sensor_nodes=sensor_nodes,
        A=A,
        noise_scale=args.noise_scale,
        rng=rng,
    )

    train = all_rows.iloc[: args.train_samples].reset_index(drop=True)
    test = all_rows.iloc[args.train_samples :].reset_index(drop=True)
    train.to_csv(scenario_dir / "train.csv", index=False)
    test.to_csv(scenario_dir / "test.csv", index=False)
    pd.DataFrame({"sensor_node": sensor_nodes}).to_csv(scenario_dir / "sensor_nodes.csv", index=False)
    pd.DataFrame(
        {
            "node": np.arange(network.num_nodes),
            "baseline_head": baseline_heads,
            "is_sensor": [node in set(sensor_nodes) for node in range(network.num_nodes)],
        }
    ).to_csv(scenario_dir / "baseline_heads.csv", index=False)

    metadata = {
        "generator": "scripts/generate_core_dataset.py",
        "measurement_type": "pressure_residual",
        "measurement_equation": "head_noisy ~= A @ leak + noise",
        "num_nodes": int(network.num_nodes),
        "num_edges": int(network.num_edges),
        "num_sensors": len(sensor_nodes),
        "sensor_nodes": sensor_nodes,
        "sensor_selection": "all" if len(sensor_nodes) == network.num_nodes else args.sensor_placement,
        "allow_source_sensor": args.allow_source_sensor,
        "leak_model": "direct_nodal_outflow",
        "leak_count": args.leak_count,
        "leak_min": args.leak_min,
        "leak_max": args.leak_max,
        "allow_source_leak": args.allow_source_leak,
        "noise_scale": args.noise_scale,
        "epsilon": args.epsilon,
        "hydraulic_tolerance": args.hydraulic_tolerance,
        "relax": args.relax,
        "train_samples": args.train_samples,
        "test_samples": args.test_samples,
        "seed": args.seed,
        "network_path": str(network_path),
        "sensitivity_validation": sensitivity_validation,
    }
    (scenario_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    np.save(scenario_dir / "sensitivity_A.npy", A)
    sensitivity_frame = pd.DataFrame(A)
    sensitivity_frame.index = pd.Index([f"sensor_{node}" for node in sensor_nodes])
    sensitivity_frame.columns = pd.Index([f"leak_{node}" for node in range(network.num_nodes)])
    sensitivity_frame.to_csv(scenario_dir / "sensitivity_A.csv")

    print("Core nodal-leak dataset generated")
    print(f"  network:       {network_path}")
    print(f"  scenario_dir:  {scenario_dir}")
    print(f"  nodes:         {network.num_nodes}")
    print(f"  sensors:       {len(sensor_nodes)} ({','.join(str(node) for node in sensor_nodes)})")
    print(f"  train/test:    {args.train_samples}/{args.test_samples}")
    print("  leak model:    direct nodal outflow")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a bare-bones nodal-leak inverse-modelling dataset")
    parser.add_argument("--nodes", type=int, default=40, help="Total network nodes including source node 0")
    parser.add_argument("--sensor-count", type=int, default=10, help="0 means use all eligible sensor nodes")
    parser.add_argument(
        "--sensor-placement",
        choices=["random", "even"],
        default="random",
        help="How to choose sensor nodes when sensor-count is less than nodes",
    )
    parser.add_argument("--leak-count", type=int, default=1, help="Active leaking nodes per scenario")
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--leak-min", type=float, default=0.001, help="Minimum nodal leak rate [m^3/s]")
    parser.add_argument("--leak-max", type=float, default=0.01, help="Maximum nodal leak rate [m^3/s]")
    parser.add_argument("--noise-scale", type=float, default=1e-3)
    parser.add_argument("--demand-per-node", type=float, default=5e-4, help="Uniform consumer demand [m^3/s]")
    parser.add_argument("--meshedness", type=float, default=0.28)
    parser.add_argument("--area-size", type=float, default=500.0)
    parser.add_argument("--diameter-min", type=float, default=80.0)
    parser.add_argument("--diameter-max", type=float, default=300.0)
    parser.add_argument("--roughness", type=float, default=130.0)
    parser.add_argument("--epsilon", type=float, default=1e-5)
    parser.add_argument("--hydraulic-tolerance", type=float, default=1e-6)
    parser.add_argument("--relax", type=float, default=0.4)
    parser.add_argument("--seed", type=int, default=20260507)
    parser.add_argument("--allow-source-leak", action="store_true", help="Allow leak scenarios at source node 0")
    parser.add_argument("--allow-source-sensor", action="store_true", help="Allow node 0 to be selected as a sensor")
    parser.add_argument(
        "--max-abs-pressure-residual",
        type=float,
        default=1000.0,
        help="Reject sensitivity matrices whose configured leaks imply a larger pressure-residual bound.",
    )
    parser.add_argument(
        "--max-sensitivity-column-ratio",
        type=float,
        default=100.0,
        help="Reject sensitivity matrices with a max/median nonzero column-norm ratio above this value.",
    )
    parser.add_argument(
        "--output-root",
        type=str,
        default=str(ROOT / "data" / "core_nodal"),
        help="Output folder containing network/ and scenario/ subfolders",
    )
    return parser.parse_args()


if __name__ == "__main__":
    generate_core_dataset(parse_args())
