#!/usr/bin/env python3
"""Generate train/test scenario CSVs from a real-life-like dataset.

Produces `train.csv` and `test.csv` with the same column layout as the
synthetic scenarios used by `visualize_single_leak_results.py`.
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


def build_sample_row(num_nodes: int, demands_vec: np.ndarray, leak_nodes: list[int], leak_rates: list[float], baseline_heads: np.ndarray, A: np.ndarray, noise_scale: float = 1e-3):
    x = np.zeros(num_nodes, dtype=float)
    for node, rate in zip(leak_nodes, leak_rates):
        x[int(node)] += float(rate)

    head_clean = baseline_heads + A @ x
    rng = np.random.default_rng()
    noise = rng.normal(scale=max(1e-6, noise_scale * np.std(head_clean)), size=head_clean.shape)
    head_noisy = head_clean + noise

    row = {}
    for i in range(num_nodes):
        row[f"demand_{i}"] = float(demands_vec[i])
    for i in range(num_nodes):
        row[f"leak_{i}"] = float(x[i])
    for i in range(num_nodes):
        row[f"head_{i}"] = float(head_clean[i])
    for i in range(num_nodes):
        row[f"head_noisy_{i}"] = float(head_noisy[i])

    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--real-folder", type=str, default=str(ROOT / "data" / "real_life_like"))
    parser.add_argument("--out-dir", type=str, default=None)
    parser.add_argument("--train-samples", type=int, default=150)
    parser.add_argument("--test-samples", type=int, default=25)
    parser.add_argument("--leak-count", type=int, default=2)
    parser.add_argument("--noise-scale", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=20260507)
    args = parser.parse_args()

    real_folder = resolve_real_folder(Path(args.real_folder))

    # Load network and auxiliary data
    network_json = real_folder / "network.json"
    demand_ts = load_demand_timeseries(real_folder / "demand_timeseries.csv")
    leaks = load_leak_events(real_folder / "leak_events.csv")

    # Build mapping from pipe_id -> target node
    pipe_to_target = map_pipe_to_target_node(network_json)

    # Create network object and solver
    network = load_network_from_json(str(network_json))
    solver = HydraulicSolver(network, tolerance=1e-6)
    analyzer = SensitivityAnalyzer(solver, epsilon=1e-5)

    num_nodes = int(network.num_nodes)

    if args.out_dir:
        out_dir = Path(args.out_dir)
    else:
        out_dir = real_folder / f"scenario_n{num_nodes}_{args.leak_count}leaks"
    out_dir.mkdir(parents=True, exist_ok=True)

    # Use average daily demand profile as nodal demands for scenario generation
    # demand_timeseries.csv columns are N0..N{n-1}
    demand_cols = [f"N{i}" for i in range(num_nodes) if f"N{i}" in demand_ts.columns]
    if demand_cols:
        avg_profile = demand_ts[demand_cols].astype(float).mean(axis=0).to_numpy(dtype=float)
        # ensure ordering by node index
        if len(avg_profile) != num_nodes:
            avg_profile = np.array(network.demands, dtype=float)
    else:
        avg_profile = np.array(network.demands, dtype=float)

    # Compute sensitivity matrix A and baseline heads (use full-node sensors)
    A_res = analyzer.compute_A(avg_profile, baseline_leaks=None, sensor_nodes=list(range(num_nodes)))
    A = A_res["A"]
    baseline_heads = A_res["baseline_heads"]

    rng = np.random.default_rng(args.seed)

    rows = []
    total = args.train_samples + args.test_samples

    # Prepare candidate leak nodes (map pipe ids to nodes)
    candidate_nodes = []
    candidate_rates = []
    for _, r in leaks.iterrows():
        pid = str(r.get("pipe_id"))
        node = pipe_to_target.get(pid)
        if node is None:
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

        row = build_sample_row(num_nodes, avg_profile, leak_nodes, leak_rates, baseline_heads, A, noise_scale=args.noise_scale)
        rows.append(row)

    df = pd.DataFrame(rows)
    # split into train/test
    train = df.iloc[: args.train_samples].reset_index(drop=True)
    test = df.iloc[args.train_samples : args.train_samples + args.test_samples].reset_index(drop=True)

    train.to_csv(out_dir / "train.csv", index=False)
    test.to_csv(out_dir / "test.csv", index=False)

    print(f"Wrote scenario to: {out_dir}")


if __name__ == "__main__":
    main()
