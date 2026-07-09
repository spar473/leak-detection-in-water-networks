"""Shared utilities for the leak-localisation research pipeline."""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import networkx as nx
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
FORWARD_MODEL = ROOT / "forward-model-refined"
if str(FORWARD_MODEL) not in sys.path:
    sys.path.insert(0, str(FORWARD_MODEL))


@dataclass
class NetworkData:
    """Parsed network data with graph and coordinate lookup tables."""

    path: Path
    raw: dict
    nodes: list[int]
    id_to_index: dict[int, int]
    edges: list[tuple[int, int]]
    graph: nx.Graph
    xy: np.ndarray
    lonlat: np.ndarray

    @property
    def num_nodes(self) -> int:
        return len(self.nodes)

    @property
    def num_edges(self) -> int:
        return len(self.edges)

    def node_xy(self, node_id: int) -> tuple[float, float]:
        return tuple(self.xy[self.id_to_index[int(node_id)]])

    def node_lonlat(self, node_id: int) -> tuple[float, float]:
        return tuple(self.lonlat[self.id_to_index[int(node_id)]])


def ensure_dirs(*paths: Path) -> None:
    """Create output directories if needed."""
    for path in paths:
        path.mkdir(parents=True, exist_ok=True)


def load_network_data(network_path: str | Path) -> NetworkData:
    """Load the project network JSON into a NetworkX graph and arrays."""
    path = Path(network_path)
    raw = json.loads(path.read_text(encoding="utf-8"))
    node_records = raw.get("nodes", [])
    if not node_records:
        raise ValueError(f"No nodes found in {path}")

    nodes = [int(n["id"]) if isinstance(n, dict) else int(n) for n in node_records]
    id_to_index = {node_id: idx for idx, node_id in enumerate(nodes)}
    xy = np.zeros((len(nodes), 2), dtype=float)
    lonlat = np.zeros((len(nodes), 2), dtype=float)

    for idx, rec in enumerate(node_records):
        if isinstance(rec, dict):
            xy[idx, 0] = float(rec.get("x", rec.get("lon", idx)))
            xy[idx, 1] = float(rec.get("y", rec.get("lat", 0.0)))
            lonlat[idx, 0] = float(rec.get("lon", xy[idx, 0]))
            lonlat[idx, 1] = float(rec.get("lat", xy[idx, 1]))
        else:
            xy[idx] = (float(idx), 0.0)
            lonlat[idx] = xy[idx]

    graph = nx.Graph()
    for node_id in nodes:
        graph.add_node(node_id)

    edges: list[tuple[int, int]] = []
    for rec in raw.get("edges", []):
        if isinstance(rec, dict):
            src, tgt = int(rec["source"]), int(rec["target"])
            length = float(rec.get("length", np.linalg.norm(xy[id_to_index[src]] - xy[id_to_index[tgt]])))
            graph.add_edge(src, tgt, **rec, weight=max(length, 1e-9))
        else:
            src, tgt = int(rec[0]), int(rec[1])
            length = float(np.linalg.norm(xy[id_to_index[src]] - xy[id_to_index[tgt]]))
            graph.add_edge(src, tgt, weight=max(length, 1e-9))
        edges.append((src, tgt))

    return NetworkData(path=path, raw=raw, nodes=nodes, id_to_index=id_to_index, edges=edges, graph=graph, xy=xy, lonlat=lonlat)


def stable_case_hash(parts: Iterable[object]) -> str:
    """Build a short deterministic ID for filenames."""
    text = "|".join(str(p) for p in parts)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def choose_sensor_nodes(network: NetworkData, sensor_count: int, seed: int) -> list[int]:
    """Choose deterministic, reasonably spread sensors using farthest-first sampling."""
    sensor_count = min(max(int(sensor_count), 1), network.num_nodes)
    rng = np.random.default_rng(seed + sensor_count * 1009)
    degree = dict(network.graph.degree())
    first = max(network.nodes, key=lambda n: (degree.get(n, 0), -n))
    sensors = [first]

    while len(sensors) < sensor_count:
        best_node = None
        best_score = -np.inf
        for node in network.nodes:
            if node in sensors:
                continue
            distances = []
            for sensor in sensors:
                try:
                    distances.append(nx.shortest_path_length(network.graph, node, sensor))
                except nx.NetworkXNoPath:
                    distances.append(network.num_nodes)
            score = min(distances) + 0.05 * degree.get(node, 0) + float(rng.normal(0.0, 1e-6))
            if score > best_score:
                best_score = score
                best_node = node
        sensors.append(int(best_node))
    return sensors


def compute_or_load_full_sensitivity(network_path: str | Path, cache_dir: Path, epsilon: float = 1e-4) -> np.ndarray:
    """Cache all-node sensitivity by network, epsilon, solver code, and metadata."""
    from core.sensitivity import (
        SensitivityAnalyzer,
        build_sensitivity_cache_metadata,
        validate_sensitivity_cache_metadata,
    )
    from core.solver import HydraulicSolver
    from utils.loaders import load_network_from_json

    network_path = Path(network_path)
    cache_dir.mkdir(parents=True, exist_ok=True)
    solver_source = (FORWARD_MODEL / "core" / "solver.py").read_bytes()
    sensitivity_source = (FORWARD_MODEL / "core" / "sensitivity.py").read_bytes()
    digest_input = network_path.read_bytes() + solver_source + sensitivity_source + repr(float(epsilon)).encode("ascii")
    digest = hashlib.sha1(digest_input).hexdigest()[:12]
    cache_file = cache_dir / f"sensitivity_all_nodes_{network_path.stem}_{digest}.npy"
    metadata_file = cache_file.with_name(cache_file.stem + ".metadata.json")
    water_network = load_network_from_json(str(network_path))
    sensor_nodes = list(range(water_network.num_nodes))

    if cache_file.exists():
        A_all = np.load(cache_file)
        if metadata_file.exists():
            metadata = json.loads(metadata_file.read_text(encoding="utf-8"))
            valid, _ = validate_sensitivity_cache_metadata(
                metadata,
                expected_network_path=network_path,
                expected_sensor_nodes=sensor_nodes,
                expected_epsilon=epsilon,
                expected_demands=water_network.demands,
                expected_source_node=0,
                expected_num_nodes=water_network.num_nodes,
                expected_num_sensors=water_network.num_nodes,
                expected_matrix_shape=A_all.shape,
            )
            if valid:
                return A_all
        elif A_all.shape == (water_network.num_nodes, water_network.num_nodes):
            metadata = build_sensitivity_cache_metadata(
                network_path=network_path,
                sensor_nodes=sensor_nodes,
                epsilon=epsilon,
                demands=water_network.demands,
                source_node=0,
                num_nodes=water_network.num_nodes,
                num_sensors=water_network.num_nodes,
                matrix_shape=A_all.shape,
            )
            metadata_file.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
            return A_all

    solver = HydraulicSolver(water_network, tolerance=1e-3, relax=0.4)
    baseline = solver.solve(water_network.demands, leaks=None)
    if not baseline.get("converged", False):
        raise RuntimeError("Hydraulic baseline did not converge; sensitivity matrix cannot be computed.")

    analyzer = SensitivityAnalyzer(solver, epsilon=epsilon)
    result = analyzer.compute_A(water_network.demands, sensor_nodes=sensor_nodes)
    A_all = np.asarray(result["A"], dtype=float)
    np.save(cache_file, A_all)
    metadata = build_sensitivity_cache_metadata(
        network_path=network_path,
        sensor_nodes=sensor_nodes,
        epsilon=epsilon,
        demands=water_network.demands,
        source_node=0,
        num_nodes=water_network.num_nodes,
        num_sensors=water_network.num_nodes,
        matrix_shape=A_all.shape,
    )
    metadata_file.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return A_all


def build_measurements(x_true: np.ndarray, A: np.ndarray, noise_level: float, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Return noisy and clean measurements for y = A x."""
    y_clean = x_true @ A.T
    scale = np.maximum(np.abs(y_clean), np.nanstd(y_clean) + 1e-12)
    noise = rng.normal(0.0, float(noise_level) * scale, size=y_clean.shape)
    return y_clean + noise, y_clean


def simulate_leaks(
    num_trials: int,
    num_nodes: int,
    leak_count: int,
    rng: np.random.Generator,
    min_magnitude: float = 0.001,
    max_magnitude: float = 0.05,
    candidate_indices: Iterable[int] | None = None,
) -> np.ndarray:
    """Simulate sparse leak vectors with a fixed leak count."""
    x = np.zeros((num_trials, num_nodes), dtype=float)
    candidates = np.asarray(
        sorted(set(map(int, candidate_indices))) if candidate_indices is not None else list(range(1, num_nodes)),
        dtype=int,
    )
    if candidates.size == 0 or np.any(candidates < 0) or np.any(candidates >= num_nodes):
        raise ValueError("candidate_indices must contain valid non-source node indices")
    leak_count = min(max(int(leak_count), 1), candidates.size)
    for i in range(num_trials):
        nodes = rng.choice(candidates, size=leak_count, replace=False)
        x[i, nodes] = rng.uniform(min_magnitude, max_magnitude, size=leak_count)
    return x


def leak_candidate_indices(network: NetworkData) -> list[int]:
    """Load candidate node indices beside a network, excluding its source node."""
    source_node = int(network.raw.get("metadata", {}).get("source_node", network.nodes[0]))
    source_index = network.id_to_index[source_node]
    candidate_file = network.path.parent / "leak_candidates.csv"
    if candidate_file.exists():
        frame = pd.read_csv(candidate_file)
        if "node_index" in frame:
            candidates = sorted(set(frame["node_index"].dropna().astype(int)))
        elif "node_id" in frame:
            node_ids = frame["node_id"].astype(str).str.extract(r"(\d+)$", expand=False).dropna().astype(int)
            candidates = sorted({network.id_to_index[node] for node in node_ids if node in network.id_to_index})
        else:
            candidates = []
        candidates = [index for index in candidates if index != source_index]
        if candidates:
            return candidates
    return [index for index in range(network.num_nodes) if index != source_index]


def documented_leak_range(network: NetworkData) -> tuple[float, float]:
    """Return the documented candidate leak-rate range in cubic metres/second."""
    metadata = network.raw.get("metadata", {})
    minimum_lps = metadata.get("candidate_leak_rate_min_lps")
    maximum_lps = metadata.get("candidate_leak_rate_max_lps")
    if minimum_lps is not None and maximum_lps is not None:
        return float(minimum_lps) / 1_000.0, float(maximum_lps) / 1_000.0
    candidate_file = network.path.parent / "leak_candidates.csv"
    if candidate_file.exists():
        frame = pd.read_csv(candidate_file)
        if "nominal_leak_rate_m3s" in frame and not frame.empty:
            values = frame["nominal_leak_rate_m3s"].dropna().astype(float)
            if not values.empty:
                return float(values.min()), float(values.max())
    return 0.001, 0.05


def graph_distance(network: NetworkData, source_id: int, target_id: int) -> float:
    """Shortest-path hop distance between two nodes, or inf if disconnected."""
    try:
        return float(nx.shortest_path_length(network.graph, int(source_id), int(target_id)))
    except nx.NetworkXNoPath:
        return float("inf")


def euclidean_distance(network: NetworkData, source_id: int, target_id: int) -> float:
    """Euclidean distance from stored projected coordinates."""
    a = network.xy[network.id_to_index[int(source_id)]]
    b = network.xy[network.id_to_index[int(target_id)]]
    return float(np.linalg.norm(a - b))


def haversine_m(network: NetworkData, source_id: int, target_id: int) -> float:
    """Approximate geographic distance in metres from lon/lat coordinates."""
    lon1, lat1 = np.radians(network.lonlat[network.id_to_index[int(source_id)]])
    lon2, lat2 = np.radians(network.lonlat[network.id_to_index[int(target_id)]])
    dlon, dlat = lon2 - lon1, lat2 - lat1
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2.0) ** 2
    return float(6371000.0 * 2.0 * np.arcsin(np.sqrt(a)))


def normalise_series(values: pd.Series) -> pd.Series:
    """Min-max normalise a numeric series, returning zeros for constants."""
    values = values.astype(float)
    spread = values.max() - values.min()
    if not np.isfinite(spread) or spread <= 1e-12:
        return pd.Series(np.zeros(len(values)), index=values.index)
    return (values - values.min()) / spread
