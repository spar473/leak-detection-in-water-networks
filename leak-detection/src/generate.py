from __future__ import annotations

import json
"""Synthetic data generation utilities for leak classification experiments."""

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Hashable, Optional

import numpy as np
import pandas as pd
import networkx as nx

from .sensors import SensorConfig, pressure_feature_columns, flow_feature_columns


@dataclass(frozen=True)
class GenParams:
    # Base field
    P0: float = 60.0                 # base pressure level
    alpha: float = 1.2               # pressure drop per hop from source (toy)
    sigma_global: float = 0.8        # global drift (demand-like)
    # Leak nuisance
    A_min: float = 0.8
    A_max: float = 3.0
    ell: float = 2.0                 # distance decay length-scale
    # Sensor noise
    sigma_p: float = 0.35
    sigma_q: float = 0.25
    # Flow scaling
    q0: float = 2.0                  # nominal flow magnitude


def _distances_from_source(G: nx.Graph, source: Hashable, weight: Optional[str]) -> dict[Hashable, float]:
    """Shortest path distance from source to all nodes."""
    if weight:
        return nx.single_source_dijkstra_path_length(G, source, weight=weight)
    return dict(nx.single_source_shortest_path_length(G, source))


def _dist_to_leak_node(G: nx.Graph, leak: Hashable, weight: Optional[str]) -> dict[Hashable, float]:
    """Shortest path distance from the leak node to all nodes."""
    if weight:
        return nx.single_source_dijkstra_path_length(G, leak, weight=weight)
    return dict(nx.single_source_shortest_path_length(G, leak))


def _edge_distance_to_node(G: nx.Graph, u: Hashable, v: Hashable, leak: Hashable, weight: Optional[str]) -> float:
    """Proxy for edge-to-leak distance via nearest endpoint."""
    # cheap deterministic proxy: min distance from endpoints to leak
    d = _dist_to_leak_node(G, leak, weight)
    return min(d[u], d[v])


def generate_balanced_dataset(
    G: nx.Graph,
    cfg: SensorConfig,
    n_samples: int,
    params: GenParams,
    seed: int = 0,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Create a class-balanced synthetic dataset of leak measurements.

    Labels follow ``y=0`` for no leak and ``y=i+1`` for a leak at node ``i``.
    Pressure and flow features are randomized around graph-distance-based
    baselines with noise and exponential leak decay.
    """
    rng = np.random.default_rng(seed)

    nodes = sorted(list(G.nodes()), key=lambda x: str(x))
    N = len(nodes)
    n_classes = N + 1

    n_per = n_samples // n_classes
    rem = n_samples - n_per * n_classes

    # deterministically allocate remainder to first classes
    class_counts = [n_per + (1 if c < rem else 0) for c in range(n_classes)]

    # Precompute baseline distance-from-source for pressures/flows
    dsrc = _distances_from_source(G, cfg.source, cfg.weight)

    p_cols = pressure_feature_columns(cfg)
    q_cols = flow_feature_columns(cfg)
    cols = ["y"] + p_cols + q_cols

    rows = []
    for y, count in enumerate(class_counts):
        for _ in range(count):
            global_drift = rng.normal(0.0, params.sigma_global)

            # leak class => determine leak node & nuisance strength
            if y == 0:
                leak_node = None
                A = 0.0
            else:
                leak_node = nodes[y - 1]
                A = rng.uniform(params.A_min, params.A_max)

            # pressures at sensors
            p_feats = []
            if leak_node is not None:
                dleak = _dist_to_leak_node(G, leak_node, cfg.weight)
            else:
                dleak = None

            for n in cfg.p_nodes:
                base = params.P0 - params.alpha * dsrc[n] + global_drift
                if leak_node is None:
                    dp = 0.0
                else:
                    dp = -A * np.exp(-float(dleak[n]) / params.ell)
                p = base + dp + rng.normal(0.0, params.sigma_p)
                p_feats.append(p)

            # flows at sensors (toy: based on source-distance gradient + leak perturb)
            q_feats = []
            for (u, v) in cfg.q_edges:
                # baseline: flow from nearer-to-source -> farther-to-source
                du, dv = dsrc[u], dsrc[v]
                direction = 1.0 if du < dv else -1.0
                base_q = direction * params.q0 * (1.0 + 0.10 * (abs(du - dv)))

                if leak_node is None:
                    dq = 0.0
                else:
                    de = _edge_distance_to_node(G, u, v, leak_node, cfg.weight)
                    dq = (0.6 * A) * np.exp(-float(de) / params.ell) * direction

                q = base_q + dq + rng.normal(0.0, params.sigma_q)
                q_feats.append(q)

            rows.append([y, *p_feats, *q_feats])

    df = pd.DataFrame(rows, columns=cols)
    # shuffle deterministically
    df = df.sample(frac=1.0, random_state=seed).reset_index(drop=True)

    meta = {
        "balanced": True,
        "n_samples": int(n_samples),
        "n_nodes": int(N),
        "n_classes": int(n_classes),
        "class_counts": class_counts,
        "labeling": "y=0 no_leak; y=i+1 leak_at_node_i (node ids are 0..N-1)",
        "generator": "toy_graph_distance_decay_v1",
        "gen_params": asdict(params),
        "sensor_config": {
            "source": cfg.source,
            "p_nodes": list(cfg.p_nodes),
            "q_edges": [list(e) for e in cfg.q_edges],
            "weight": cfg.weight,
        },
        "columns": cols,
        "seed": int(seed),
    }
    return df, meta


def write_split(out_dir: str | Path, name: str, df: pd.DataFrame) -> None:
    """Save a split dataframe to ``<out_dir>/<name>.csv`` with directories created."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_dir / f"{name}.csv", index=False)


def write_meta(out_dir: str | Path, meta: dict[str, Any]) -> None:
    """Write generation metadata to ``meta.json`` inside ``out_dir``."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "meta.json").write_text(json.dumps(meta, indent=2))