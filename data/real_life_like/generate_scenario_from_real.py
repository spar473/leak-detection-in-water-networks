#!/usr/bin/env python3
"""Generate train/test scenario CSVs from a real-life-like dataset.

The inverse model consumes pressure residuals at selected sensor nodes:

    head_noisy ~= A @ leak + noise

Full-node measurements are available only when ``--sensor-count 0`` is used.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("MPLCONFIGDIR", "/private/tmp/p4p-matplotlib-cache")

import sys
# Ensure repo root is on sys.path so local modules import correctly
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "forward-model-refined"))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "inverse-model"))

from utils.loaders import load_network_from_json
from core.sensitivity import SensitivityAnalyzer
from core.solver import HydraulicSolver


def load_leak_events(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


def load_demand_timeseries(path: Path) -> pd.DataFrame:
    return pd.read_csv(path)


def average_demand_profile_m3s(demand_ts: pd.DataFrame, network_demands: np.ndarray, num_nodes: int):
    """Return mean demand profile in m3/s from demand_timeseries.csv values stored in L/s."""
    demand_cols = [f"N{i}" for i in range(num_nodes) if f"N{i}" in demand_ts.columns]
    if demand_cols:
        avg_profile_lps = np.asarray(demand_ts.loc[:, demand_cols].astype(float).mean(axis=0), dtype=float)
        if len(avg_profile_lps) == num_nodes:
            return avg_profile_lps / 1000.0, "demand_timeseries_mean_lps_converted_to_m3s"
    return np.asarray(network_demands, dtype=float), "network_json_demands_m3s"


def resolve_real_folder(path: Path) -> Path:
    """Resolve either a direct run folder or the newest generated run under a root folder."""
    path = Path(path)
    if (path / "network.json").exists():
        return path

    latest = path / "latest"
    if (latest / "network.json").exists():
        return latest

    runs_dir = path / "runs"
    if runs_dir.exists():
        candidates = sorted(
            (candidate for candidate in runs_dir.iterdir() if (candidate / "network.json").exists()),
            key=lambda candidate: candidate.stat().st_mtime,
            reverse=True,
        )
        if candidates:
            return candidates[0]

    raise FileNotFoundError(
        f"Could not find a network.json in {path} or any run directory under {runs_dir}"
    )


def map_pipe_to_target_node(network_json: Path) -> dict[str, int]:
    with open(network_json, "r") as f:
        data = json.load(f)
    mapping = {}
    for edge in data.get("edges", []):
        pid = edge.get("pipe_id") or edge.get("id")
        if pid is None:
            continue
        mapping[str(pid)] = int(edge.get("target"))
    return mapping


def load_network_sensor_nodes(network_json: Path) -> list[int]:
    with open(network_json, "r", encoding="utf-8") as f:
        data = json.load(f)
    metadata_nodes = data.get("metadata", {}).get("sensor_nodes", [])
    return [int(node) for node in metadata_nodes]


def choose_sensor_nodes(
    num_nodes: int,
    sensor_count: int,
    placement: str,
    rng: np.random.Generator,
    exclude_nodes: set[int] | None = None,
    network_sensor_nodes: list[int] | None = None,
) -> list[int]:
    """Choose all, network-defined, evenly spaced, or random sensor nodes."""
    candidates = [node for node in range(num_nodes) if not exclude_nodes or node not in exclude_nodes]
    if not candidates:
        raise ValueError("No candidate sensor nodes are available")
    if placement == "network":
        selected = [
            int(node)
            for node in (network_sensor_nodes or [])
            if int(node) in candidates
        ]
        if sensor_count > 0:
            selected = selected[:sensor_count]
        if selected:
            return sorted(selected)
        placement = "even"
    if sensor_count <= 0 or sensor_count >= len(candidates):
        return candidates
    if placement == "even":
        idxs = np.linspace(0, len(candidates) - 1, sensor_count, dtype=int).tolist()
        return sorted({candidates[idx] for idx in idxs})
    if placement == "random":
        return sorted(rng.choice(np.asarray(candidates), size=sensor_count, replace=False).astype(int).tolist())
    raise ValueError(f"Unknown sensor placement: {placement}")


def build_sample_row(
    num_nodes: int,
    demands_vec: np.ndarray,
    leak_nodes: list[int],
    leak_rates: list[float],
    sensor_nodes: list[int],
    baseline_sensor_heads: np.ndarray,
    A: np.ndarray,
    noise_scale: float,
    measurement_type: str,
    rng: np.random.Generator,
):
    x = np.zeros(num_nodes, dtype=float)
    for node, rate in zip(leak_nodes, leak_rates):
        x[int(node)] += float(rate)

    residual_clean = A @ x
    if measurement_type == "absolute":
        head_clean = baseline_sensor_heads + residual_clean
    else:
        head_clean = residual_clean
    noise = rng.normal(scale=max(1e-12, noise_scale * max(float(np.std(head_clean)), 1e-12)), size=head_clean.shape)
    head_noisy = head_clean + noise

    row = {}
    for i in range(num_nodes):
        row[f"demand_{i}"] = float(demands_vec[i])
    for i in range(num_nodes):
        row[f"leak_{i}"] = float(x[i])
    for col_idx, node in enumerate(sensor_nodes):
        row[f"head_{node}"] = float(head_clean[col_idx])
    for col_idx, node in enumerate(sensor_nodes):
        row[f"head_noisy_{node}"] = float(head_noisy[col_idx])

    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--real-folder",
        type=str,
        default=str(ROOT / "data" / "current" / "titahi_bay_gloaming_hill_n45_sensors12"),
    )
    parser.add_argument("--out-dir", type=str, default=None)
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--leak-count", type=int, default=2)
    parser.add_argument("--noise-scale", type=float, default=1e-3)
    parser.add_argument("--sensor-count", type=int, default=10, help="0 means use all nodes as sensors")
    parser.add_argument("--sensor-placement", choices=["network", "random", "even"], default="network")
    parser.add_argument(
        "--leak-source",
        choices=["events", "candidates"],
        default="candidates",
        help="Use mapped true leak events or broader generated leak candidates as scenario locations.",
    )
    parser.add_argument(
        "--exclude-source",
        action="store_true",
        help="Exclude fixed source node 0 from sensor placement and leak candidates.",
    )
    parser.add_argument(
        "--measurement-type",
        choices=["residual", "absolute"],
        default="residual",
        help="Write pressure residuals by default. Use absolute only for legacy experiments.",
    )
    parser.add_argument("--epsilon", type=float, default=1e-5)
    parser.add_argument("--seed", type=int, default=20260507)
    args = parser.parse_args()

    real_folder = resolve_real_folder(Path(args.real_folder))
    rng = np.random.default_rng(args.seed)

    # Load network and auxiliary data
    network_json = real_folder / "network.json"
    demand_ts = load_demand_timeseries(real_folder / "demand_timeseries.csv")
    leaks = load_leak_events(real_folder / "leak_events.csv")
    leak_candidates_path = real_folder / "leak_candidates.csv"
    leak_candidates = pd.read_csv(leak_candidates_path) if leak_candidates_path.exists() else pd.DataFrame()

    # Build mapping from pipe_id -> target node
    pipe_to_target = map_pipe_to_target_node(network_json)

    # Create network object and solver
    network = load_network_from_json(str(network_json))
    solver = HydraulicSolver(network, tolerance=1e-6)
    analyzer = SensitivityAnalyzer(solver, epsilon=args.epsilon)

    num_nodes = int(network.num_nodes)
    excluded_nodes = {0} if args.exclude_source else set()
    network_sensor_nodes = load_network_sensor_nodes(network_json)
    sensor_nodes = choose_sensor_nodes(
        num_nodes,
        args.sensor_count,
        args.sensor_placement,
        rng,
        exclude_nodes=excluded_nodes,
        network_sensor_nodes=network_sensor_nodes,
    )

    if args.out_dir:
        out_dir = Path(args.out_dir)
    else:
        out_dir = real_folder / f"scenario_n{num_nodes}_{args.leak_count}leaks"
    out_dir.mkdir(parents=True, exist_ok=True)

    # demand_timeseries.csv columns are N0..N{n-1} and are generated in L/s.
    # The hydraulic solver and sensitivity matrix use m3/s.
    avg_profile, demand_source = average_demand_profile_m3s(demand_ts, network.demands, num_nodes)

    # Compute sensitivity matrix A for the selected sensor nodes only.
    A_res = analyzer.compute_A(avg_profile, baseline_leaks=None, sensor_nodes=sensor_nodes)
    A = A_res["A"]
    baseline_heads = np.asarray(A_res["baseline_heads"], dtype=float)
    baseline_sensor_heads = baseline_heads[sensor_nodes] if baseline_heads.shape[0] == num_nodes else baseline_heads

    rows = []
    total = args.train_samples + args.test_samples

    # Prepare candidate leak nodes. The map-backed network generator writes both
    # true leak events for visualization and a broader leak-candidate table from
    # pipe age/material propensity. The latter is usually a better train/test
    # distribution because it avoids learning only the few marked event rows.
    candidate_nodes = []
    candidate_rates = []
    if args.leak_source == "candidates" and not leak_candidates.empty:
        for _, r in leak_candidates.iterrows():
            node = r.get("node_index")
            if pd.isna(node):
                pid = str(r.get("pipe_id"))
                node = pipe_to_target.get(pid)
            if node is None or int(node) in excluded_nodes:
                continue
            rate_m3s = r.get("nominal_leak_rate_m3s")
            if pd.isna(rate_m3s):
                rate_m3s = float(r.get("nominal_leak_rate_lps", 0.0)) / 1000.0
            candidate_nodes.append(int(node))
            candidate_rates.append(float(rate_m3s))
    else:
        for _, r in leaks.iterrows():
            pid = str(r.get("pipe_id"))
            node = pipe_to_target.get(pid)
            if node is None:
                node = r.get("node_index")
            if node is None or int(node) in excluded_nodes:
                continue
            candidate_nodes.append(int(node))
            # leak_events.csv stores rates in L/s (liters per second).
            # Convert to m^3/s for the hydraulic solver (1 L/s = 1e-3 m^3/s).
            candidate_rates.append(float(r.get("flow_rate_lps", 0.0)) / 1000.0)

    if len(candidate_nodes) == 0:
        raise RuntimeError("No leak events could be mapped to network edges (pipe_id mapping missing)")

    for _ in range(total):
        # choose leak_count distinct candidates
        idxs = rng.choice(len(candidate_nodes), size=min(args.leak_count, len(candidate_nodes)), replace=False)
        leak_nodes = [candidate_nodes[i] for i in idxs]
        # jitter rates around event rate
        leak_rates = [max(0.0, candidate_rates[i] * float(rng.normal(1.0, 0.08))) for i in idxs]

        row = build_sample_row(
            num_nodes=num_nodes,
            demands_vec=avg_profile,
            leak_nodes=leak_nodes,
            leak_rates=leak_rates,
            sensor_nodes=sensor_nodes,
            baseline_sensor_heads=baseline_sensor_heads,
            A=A,
            noise_scale=args.noise_scale,
            measurement_type=args.measurement_type,
            rng=rng,
        )
        rows.append(row)

    df = pd.DataFrame(rows)
    # split into train/test
    train = df.iloc[: args.train_samples].reset_index(drop=True)
    test = df.iloc[args.train_samples : args.train_samples + args.test_samples].reset_index(drop=True)

    train.to_csv(out_dir / "train.csv", index=False)
    test.to_csv(out_dir / "test.csv", index=False)
    pd.DataFrame({"sensor_node": sensor_nodes}).to_csv(out_dir / "sensor_nodes.csv", index=False)
    pd.DataFrame(
        {
            "node": np.arange(num_nodes),
            "baseline_head": baseline_heads if baseline_heads.shape[0] == num_nodes else np.nan,
            "is_sensor": [node in set(sensor_nodes) for node in range(num_nodes)],
        }
    ).to_csv(out_dir / "baseline_heads.csv", index=False)
    np.save(out_dir / "sensitivity_A.npy", A)
    pd.DataFrame(
        A,
        index=[f"sensor_{node}" for node in sensor_nodes],
        columns=[f"leak_{node}" for node in range(num_nodes)],
    ).to_csv(out_dir / "sensitivity_A.csv")
    metadata = {
        "generator": "data/real_life_like/generate_scenario_from_real.py",
        "measurement_type": args.measurement_type,
        "measurement_equation": (
            "head_noisy ~= A @ leak + noise"
            if args.measurement_type == "residual"
            else "head_noisy ~= baseline_head + A @ leak + noise"
        ),
        "num_nodes": num_nodes,
        "num_sensors": len(sensor_nodes),
        "sensor_nodes": sensor_nodes,
        "sensor_selection": "all" if len(sensor_nodes) == num_nodes else args.sensor_placement,
        "excluded_nodes": sorted(excluded_nodes),
        "leak_model": (
            "leak_candidates_mapped_to_target_nodes"
            if args.leak_source == "candidates" and not leak_candidates.empty
            else "pipe_events_mapped_to_target_nodes"
        ),
        "leak_source": args.leak_source,
        "candidate_node_count": len(set(candidate_nodes)),
        "candidate_sample_count": len(candidate_nodes),
        "leak_count": args.leak_count,
        "noise_scale": args.noise_scale,
        "epsilon": args.epsilon,
        "demand_source": demand_source,
        "demand_units": "m3/s",
        "train_samples": args.train_samples,
        "test_samples": args.test_samples,
        "seed": args.seed,
        "real_folder": str(real_folder),
        "network_path": str(network_json),
    }
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    print(f"Wrote scenario to: {out_dir}")
    print(f"Sensor nodes ({len(sensor_nodes)}/{num_nodes}): {','.join(str(node) for node in sensor_nodes)}")
    print(f"Measurement type: {args.measurement_type}")


if __name__ == "__main__":
    main()
