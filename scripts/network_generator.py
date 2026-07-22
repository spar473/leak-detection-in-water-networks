#!/usr/bin/env python3
"""
Comprehensive network generator for water distribution systems.

Generates diverse network topologies with customizable parameters.
Replaces static network files, enables reproducible experiments.

Supports:
- Ring networks (series loops)
- Random networks (spatially-embedded planar graphs — realistic WDN layout)
- Grid networks (2D mesh)
- Scale-free networks (power-law degree distribution)

Output: JSON files compatible with forward model loaders

Realism notes for 'random' topology
------------------------------------
The original Erdős-Rényi generator produced long-range, crossing edges that do
not occur in real water distribution networks (WDNs).  Real WDNs are:
  • Spatially embedded  — nodes have (x, y) coordinates; pipes follow streets.
  • Near-planar         — pipes don't cross underground without special junctions.
  • Locally connected   — edges join only nearby nodes (geodesic constraint).
  • Low degree          — most junctions connect to ≤ 4 pipes.
  • Loop-redundant      — some cycles exist for resilience, but sparingly.
  • Length-proportional — pipe length ≈ Euclidean node distance (±routing slack).

The updated 'random' generator implements these constraints via:
  1. Poisson-disk sampling  — minimum spacing between nodes avoids clustering.
  2. Delaunay triangulation — candidate edges are guaranteed non-crossing and
     connect only geometrically adjacent nodes.
  3. MST backbone          — ensures full connectivity with the minimum edge set.
  4. Controlled loop addition — shortest Delaunay edges added until the target
     meshedness coefficient is reached; degree cap of MAX_DEGREE enforced.
  5. Length = Euclidean distance × routing slack — realistic pipe lengths.
  6. Diameter scales with node degree — main lines (higher degree) are wider.

References
----------
Yazdani & Jeffrey (2011) "Applying network theory to quantify the redundancy
  and structural robustness of water distribution systems."
Giudicianni et al. (2018) "Topological taxonomy of water distribution networks."
Chauhan (2019) "Planar Graph Generation with Application to Water Distribution
  Networks." Clemson University.
"""

import numpy as np
import json
import argparse
import sys
from pathlib import Path
from typing import Tuple, List, Dict, Optional
import networkx as nx

# scipy is used only in the realistic random generator; imported lazily so the
# rest of the module works even without it.
try:
    from scipy.spatial import Delaunay
    _SCIPY_AVAILABLE = True
except ImportError:
    _SCIPY_AVAILABLE = False

from project_paths import GENERATED_NETWORK_DIR

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


# ---------------------------------------------------------------------------
# Constants that define realistic WDN structure
# ---------------------------------------------------------------------------
MAX_NODE_DEGREE = 4          # Real junctions rarely exceed 4 pipes
ROUTING_SLACK_MIN = 1.05     # Pipes route around buildings; never perfectly straight
ROUTING_SLACK_MAX = 1.20
DEFAULT_AREA_SIZE = 5000.0   # metres — roughly a 5 km × 5 km urban district


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _poisson_disk_nodes(
    num_nodes: int,
    area_size: float,
    min_spacing: float,
    rng: np.random.Generator,
    max_attempts: int = 50,
) -> np.ndarray:
    """
    Place *num_nodes* points in [0, area_size]² with a minimum distance of
    *min_spacing* between any pair (Bridson-style rejection sampling).

    Falls back to random placement if the density is too high for strict
    Poisson-disk constraints.

    Returns
    -------
    np.ndarray of shape (num_nodes, 2)
    """
    positions: List[np.ndarray] = []

    for _ in range(num_nodes * max_attempts):
        if len(positions) == num_nodes:
            break
        candidate = rng.uniform(0, area_size, size=2)
        if all(np.linalg.norm(candidate - p) >= min_spacing for p in positions):
            positions.append(candidate)

    # If we couldn't fit all nodes with strict spacing, relax and fill randomly
    if len(positions) < num_nodes:
        while len(positions) < num_nodes:
            positions.append(rng.uniform(0, area_size, size=2))

    return np.array(positions)


def _meshedness_coefficient(G: nx.Graph) -> float:
    """
    m = (|E| - |V| + 1) / (2·|V| - 5)   [Eq. from Giudicianni et al. 2018]

    Returns a value in [0, 1]:
      0 → pure tree (no loops)
      1 → fully planar triangulation
    """
    V, E = G.number_of_nodes(), G.number_of_edges()
    denom = 2 * V - 5
    if denom <= 0:
        return 0.0
    return max(0.0, (E - V + 1) / denom)


# ---------------------------------------------------------------------------
# Topology generators
# ---------------------------------------------------------------------------

class NetworkTopologyGenerator:
    """Generate diverse water network topologies."""

    # ------------------------------------------------------------------
    # 1. Ring
    # ------------------------------------------------------------------
    @staticmethod
    def ring_network(
        num_nodes: int,
        pipe_length: float = 1000.0,
        pipe_diameter: float = 250.0,
        roughness: float = 130.0,
        seed: Optional[int] = None,
    ) -> nx.Graph:
        """
        Ring topology: nodes connected in a single loop (0-1-2-…-n-1-0).

        Args:
            num_nodes (int): Number of nodes.
            pipe_length (float): Nominal pipe length [m].
            pipe_diameter (float): Pipe diameter [mm].
            roughness (float): Hazen-Williams roughness coefficient.
            seed (int, optional): Random seed.

        Returns:
            nx.Graph: Ring network.
        """
        rng = np.random.default_rng(seed)
        G = nx.Graph()

        for i in range(num_nodes):
            G.add_node(i, demand=0.0)

        for i in range(num_nodes):
            j = (i + 1) % num_nodes
            G.add_edge(
                i, j,
                length=float(pipe_length * rng.uniform(0.90, 1.10)),
                diameter=float(pipe_diameter * rng.uniform(0.95, 1.05)),
                roughness=roughness,
            )

        return G

    # ------------------------------------------------------------------
    # 2. Realistic random (spatial + planar)   ← main update
    # ------------------------------------------------------------------
    @staticmethod
    def random_network(
        num_nodes: int,
        edge_probability: float = 0.3,       # repurposed as meshedness target
        pipe_length_range: Tuple[float, float] = (800.0, 1200.0),
        pipe_diameter_range: Tuple[float, float] = (200.0, 300.0),
        roughness: float = 130.0,
        seed: Optional[int] = None,
        area_size: float = DEFAULT_AREA_SIZE,
    ) -> nx.Graph:
        """
        Spatially-embedded, near-planar random WDN topology.

        Node positions are drawn with Poisson-disk sampling so that nodes are
        spread realistically across the service area.  Candidate edges come from
        the Delaunay triangulation of those positions (guaranteed non-crossing).
        A minimum spanning tree provides the backbone; additional Delaunay edges
        are added in order of increasing length until the target meshedness
        coefficient (controlled by *edge_probability*) is reached or the max-
        degree cap of 4 is hit.

        The resulting network exhibits:
          • No edge crossings (planar).
          • Local connectivity — no long-range pipes.
          • Node degree ≤ 4 (realistic junction count).
          • Pipe length proportional to Euclidean distance + routing slack.
          • Diameter scales with node degree (main lines are wider).

        Args:
            num_nodes (int): Number of junction nodes.
            edge_probability (float): Target meshedness coefficient in [0, 1].
                0   → tree-like (no loops).
                0.3 → moderate loop redundancy (recommended).
                1   → maximally triangulated planar graph.
            pipe_length_range (tuple): Kept for API compatibility; actual pipe
                lengths are derived from node coordinates × routing slack.  The
                range is used only as a fallback when Scipy is unavailable.
            pipe_diameter_range (tuple): (min_diameter, max_diameter) [mm].
                Wider pipes are assigned to higher-degree nodes (main lines).
            roughness (float): Hazen-Williams roughness coefficient.
            seed (int, optional): Random seed for full reproducibility.
            area_size (float): Side length of the square service area [m].

        Returns:
            nx.Graph: Realistic random WDN graph with node (x, y) attributes
                and edge (length, diameter, roughness) attributes.

        Notes:
            Falls back to the legacy Erdős-Rényi generator with a warning if
            Scipy is not installed.
        """
        if not _SCIPY_AVAILABLE:
            print(
                "⚠  scipy not found — falling back to Erdős-Rényi random network.\n"
                "   Install scipy for realistic planar generation: pip install scipy"
            )
            return NetworkTopologyGenerator._erdos_renyi_fallback(
                num_nodes, edge_probability, pipe_length_range,
                pipe_diameter_range, roughness, seed,
            )

        if num_nodes < 3:
            raise ValueError("random_network requires at least 3 nodes.")

        rng = np.random.default_rng(seed)
        meshedness_target = float(np.clip(edge_probability, 0.0, 1.0))

        # ── 1. Place nodes with Poisson-disk sampling ──────────────────────
        # Minimum spacing: heuristic so nodes aren't too crowded
        min_spacing = area_size / (2.5 * np.sqrt(num_nodes))
        positions = _poisson_disk_nodes(num_nodes, area_size, min_spacing, rng)

        # ── 2. Delaunay triangulation → candidate edges ─────────────────────
        tri = Delaunay(positions)
        candidate_edges: set = set()
        for simplex in tri.simplices:
            for a, b in [(0, 1), (1, 2), (0, 2)]:
                u, v = int(simplex[a]), int(simplex[b])
                candidate_edges.add((min(u, v), max(u, v)))

        # Sort by Euclidean length (shortest first — prefer local connections)
        def edge_len(e):
            return float(np.linalg.norm(positions[e[0]] - positions[e[1]]))

        candidate_edges_sorted = sorted(candidate_edges, key=edge_len)

        # ── 3. MST backbone — minimum connectivity ───────────────────────────
        G_full = nx.Graph()
        for u, v in candidate_edges:
            G_full.add_edge(u, v, weight=edge_len((u, v)))
        mst_edges = set(nx.minimum_spanning_edges(G_full, data=False))
        mst_edges = {(min(u, v), max(u, v)) for u, v in mst_edges}

        G = nx.Graph()
        for i in range(num_nodes):
            G.add_node(i, x=float(positions[i, 0]), y=float(positions[i, 1]), demand=0.0)

        for u, v in mst_edges:
            G.add_edge(u, v)

        # ── 4. Add extra Delaunay edges for loops ────────────────────────────
        non_mst = [e for e in candidate_edges_sorted if e not in mst_edges]

        for u, v in non_mst:
            if _meshedness_coefficient(G) >= meshedness_target:
                break
            if G.degree(u) >= MAX_NODE_DEGREE or G.degree(v) >= MAX_NODE_DEGREE:
                continue
            G.add_edge(u, v)

        # ── 5. Assign realistic pipe attributes ──────────────────────────────
        d_min, d_max = pipe_diameter_range
        max_deg = max(dict(G.degree()).values(), default=1)

        for u, v in G.edges():
            euclidean = edge_len((u, v))
            slack = rng.uniform(ROUTING_SLACK_MIN, ROUTING_SLACK_MAX)
            pipe_length = euclidean * slack

            # Higher-degree nodes → main transmission line → larger diameter
            avg_deg = (G.degree(u) + G.degree(v)) / 2.0
            deg_frac = (avg_deg - 1) / max(max_deg - 1, 1)
            diameter = d_min + deg_frac * (d_max - d_min)
            diameter *= rng.uniform(0.97, 1.03)   # small manufacturing variation

            G[u][v]['length'] = float(pipe_length)
            G[u][v]['diameter'] = float(np.clip(diameter, d_min, d_max))
            G[u][v]['roughness'] = float(roughness)

        print(
            f"  Spatial random: {G.number_of_nodes()} nodes, "
            f"{G.number_of_edges()} edges, "
            f"meshedness={_meshedness_coefficient(G):.3f}, "
            f"max_degree={max(dict(G.degree()).values())}"
        )
        return G

    # ------------------------------------------------------------------
    # Legacy Erdős-Rényi (kept as private fallback)
    # ------------------------------------------------------------------
    @staticmethod
    def _erdos_renyi_fallback(
        num_nodes: int,
        edge_probability: float,
        pipe_length_range: Tuple[float, float],
        pipe_diameter_range: Tuple[float, float],
        roughness: float,
        seed: Optional[int],
    ) -> nx.Graph:
        """Original Erdős-Rényi generator (non-planar, kept for compatibility)."""
        rng = np.random.default_rng(seed)
        G = nx.erdos_renyi_graph(num_nodes, edge_probability, seed=seed)
        for node in G.nodes():
            G.nodes[node]['demand'] = 0.0
        for i, j in G.edges():
            G[i][j]['length'] = float(rng.uniform(*pipe_length_range))
            G[i][j]['diameter'] = float(rng.uniform(*pipe_diameter_range))
            G[i][j]['roughness'] = float(roughness)
        return G

    # ------------------------------------------------------------------
    # 3. Grid
    # ------------------------------------------------------------------
    @staticmethod
    def grid_network(
        rows: int,
        cols: int,
        grid_spacing: float = 1000.0,
        pipe_diameter: float = 250.0,
        roughness: float = 130.0,
        seed: Optional[int] = None,
    ) -> nx.Graph:
        """
        2-D grid mesh network (rows × cols nodes on a regular lattice).

        Args:
            rows (int): Number of rows.
            cols (int): Number of columns.
            grid_spacing (float): Distance between adjacent nodes [m].
            pipe_diameter (float): Nominal pipe diameter [mm].
            roughness (float): Hazen-Williams roughness coefficient.
            seed (int, optional): Random seed.

        Returns:
            nx.Graph: Grid network.
        """
        rng = np.random.default_rng(seed)
        G = nx.grid_2d_graph(rows, cols)
        mapping = {node: i for i, node in enumerate(G.nodes())}
        G = nx.relabel_nodes(G, mapping)

        for node in G.nodes():
            G.nodes[node]['demand'] = 0.0

        for i, j in G.edges():
            G[i][j]['length'] = float(grid_spacing * rng.uniform(0.95, 1.05))
            G[i][j]['diameter'] = float(pipe_diameter * rng.uniform(0.95, 1.05))
            G[i][j]['roughness'] = float(roughness)

        return G

    # ------------------------------------------------------------------
    # 4. Scale-free (Barabási-Albert)
    # ------------------------------------------------------------------
    @staticmethod
    def scale_free_network(
        num_nodes: int,
        attachment_edges: int = 2,
        pipe_length_range: Tuple[float, float] = (800.0, 1200.0),
        pipe_diameter_range: Tuple[float, float] = (200.0, 300.0),
        roughness: float = 130.0,
        seed: Optional[int] = None,
    ) -> nx.Graph:
        """
        Scale-free topology via Barabási-Albert preferential attachment.

        Args:
            num_nodes (int): Number of nodes.
            attachment_edges (int): Edges added per new node.
            pipe_length_range (tuple): (min, max) pipe length [m].
            pipe_diameter_range (tuple): (min, max) pipe diameter [mm].
            roughness (float): Hazen-Williams roughness coefficient.
            seed (int, optional): Random seed.

        Returns:
            nx.Graph: Scale-free network.
        """
        rng = np.random.default_rng(seed)
        G = nx.barabasi_albert_graph(num_nodes, attachment_edges, seed=seed)

        for node in G.nodes():
            G.nodes[node]['demand'] = 0.0

        for i, j in G.edges():
            G[i][j]['length'] = float(rng.uniform(*pipe_length_range))
            G[i][j]['diameter'] = float(rng.uniform(*pipe_diameter_range))
            G[i][j]['roughness'] = float(roughness)

        return G


# ---------------------------------------------------------------------------
# Demand profile generators
# ---------------------------------------------------------------------------

class DemandProfileGenerator:
    """Generate diverse demand profiles for networks."""

    @staticmethod
    def uniform_demands(
        num_nodes: int,
        demand_per_node: float = 0.05,
    ) -> np.ndarray:
        """
        Uniform demand at all consumer nodes; node 0 is the source.

        Args:
            num_nodes (int): Total number of nodes.
            demand_per_node (float): Demand at each consumer node [m³/s].

        Returns:
            np.ndarray: Balanced demand vector (sums to ~0).
        """
        demands = np.full(num_nodes, demand_per_node)
        demands[0] = -(num_nodes - 1) * demand_per_node
        return demands

    @staticmethod
    def random_demands(
        num_nodes: int,
        demand_range: Tuple[float, float] = (0.01, 0.1),
        seed: Optional[int] = None,
    ) -> np.ndarray:
        """
        Random demands at each consumer node; node 0 is the source.

        Args:
            num_nodes (int): Total number of nodes.
            demand_range (tuple): (min, max) demand per consumer [m³/s].
            seed (int, optional): Random seed.

        Returns:
            np.ndarray: Balanced demand vector (sums to ~0).
        """
        rng = np.random.default_rng(seed)
        demands = rng.uniform(*demand_range, size=num_nodes - 1)
        demands = np.concatenate([[-np.sum(demands)], demands])
        return demands

    @staticmethod
    def peak_valley_demands(
        num_nodes: int,
        peak_demand: float = 0.1,
        valley_demand: float = 0.02,
        ratio: float = 0.5,
        seed: Optional[int] = None,
    ) -> np.ndarray:
        """
        High demand at a fraction of nodes, low demand elsewhere.

        Args:
            num_nodes (int): Total number of nodes.
            peak_demand (float): Demand at peak nodes [m³/s].
            valley_demand (float): Demand at valley nodes [m³/s].
            ratio (float): Fraction of consumer nodes that are peak nodes.
            seed (int, optional): Random seed.

        Returns:
            np.ndarray: Balanced demand vector (sums to ~0).
        """
        rng = np.random.default_rng(seed)
        num_consumers = num_nodes - 1
        num_peaks = max(1, int(num_consumers * ratio))

        demands = np.full(num_consumers, valley_demand)
        peak_idx = rng.choice(num_consumers, size=num_peaks, replace=False)
        demands[peak_idx] = peak_demand

        demands = np.concatenate([[-np.sum(demands)], demands])
        return demands


# ---------------------------------------------------------------------------
# Network exporter
# ---------------------------------------------------------------------------

class NetworkExporter:
    """Export networks to JSON format compatible with the forward model."""

    @staticmethod
    def to_json(
        G: nx.Graph,
        demands: Optional[np.ndarray] = None,
        filename: Optional[str] = None,
        output_dir: str = str(GENERATED_NETWORK_DIR),
    ) -> Dict:
        """
        Serialize *G* to a JSON file and return the dict representation.

        Args:
            G (nx.Graph): Network graph (must have edge attributes length,
                diameter, roughness).
            demands (np.ndarray, optional): Demand vector aligned with node IDs.
            filename (str, optional): Output filename; auto-generated if None.
            output_dir (str): Directory to write the file.

        Returns:
            dict: JSON-serialisable network representation.
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        num_nodes = G.number_of_nodes()
        num_edges = G.number_of_edges()

        if filename is None:
            rng = np.random.default_rng()
            uid = int(rng.integers(1000, 9999))
            filename = f"network_n{num_nodes}_e{num_edges}_{uid}.json"

        # Nodes
        nodes_list = []
        for node in sorted(G.nodes()):
            ndata: Dict = {'id': node}
            if demands is not None and node < len(demands):
                ndata['demand'] = float(demands[node])
            elif 'demand' in G.nodes[node]:
                ndata['demand'] = float(G.nodes[node]['demand'])
            # Include spatial coordinates if present (useful for visualisation)
            if 'x' in G.nodes[node]:
                ndata['x'] = float(G.nodes[node]['x'])
                ndata['y'] = float(G.nodes[node]['y'])
            nodes_list.append(ndata)

        # Edges
        edges_list = []
        for u, v in G.edges():
            edges_list.append({
                'source': int(u),
                'target': int(v),
                'length':    float(G[u][v].get('length',    1000.0)),
                'diameter':  float(G[u][v].get('diameter',  250.0)),
                'roughness': float(G[u][v].get('roughness', 130.0)),
            })

        network_dict = {
            'nodes':     nodes_list,
            'edges':     edges_list,
            'directed':  False,
            'num_nodes': num_nodes,
            'num_edges': num_edges,
            'metadata':  {
                'generated': True,
                'demands': demands.tolist() if demands is not None else None,
            },
        }

        output_path = output_dir / filename
        with open(output_path, 'w') as f:
            json.dump(network_dict, f, indent=2)

        print(f"✓ Saved: {output_path}")
        print(f"  Nodes: {num_nodes}, Edges: {num_edges}")
        if demands is not None:
            print(f"  Demands: sum={np.sum(demands):.2e} (should be ~0)")

        return network_dict


# ---------------------------------------------------------------------------
# CLI helpers
# ---------------------------------------------------------------------------

def build_connected_topology(args, seed: Optional[int]) -> nx.Graph:
    """
    Dispatch to the correct generator and retry until the graph is connected.

    Ring and grid topologies are always connected by construction.
    The spatial random generator is also connected by construction (MST backbone).
    The legacy Erdős-Rényi fallback and scale-free may occasionally disconnect;
    those are retried up to 25 times.
    """
    if args.type == 'ring':
        return NetworkTopologyGenerator.ring_network(
            num_nodes=args.nodes,
            pipe_length=args.pipe_length,
            pipe_diameter=args.diameter,
            roughness=args.roughness,
            seed=seed,
        )

    if args.type == 'grid':
        return NetworkTopologyGenerator.grid_network(
            rows=args.rows,
            cols=args.cols,
            grid_spacing=args.pipe_length,
            pipe_diameter=args.diameter,
            roughness=args.roughness,
            seed=seed,
        )

    if args.type == 'scale-free':
        return NetworkTopologyGenerator.scale_free_network(
            num_nodes=args.nodes,
            attachment_edges=int(args.edges),
            pipe_length_range=(args.pipe_length, args.pipe_length_max),
            pipe_diameter_range=(args.diameter, args.diameter_max),
            roughness=args.roughness,
            seed=seed,
        )

    # 'random' — spatial planar generator (always connected via MST backbone)
    G = NetworkTopologyGenerator.random_network(
        num_nodes=args.nodes,
        edge_probability=args.edges,        # used as meshedness target
        pipe_length_range=(args.pipe_length, args.pipe_length_max),
        pipe_diameter_range=(args.diameter, args.diameter_max),
        roughness=args.roughness,
        seed=seed,
        area_size=getattr(args, 'area_size', DEFAULT_AREA_SIZE),
    )

    if G.number_of_edges() > 0 and nx.is_connected(G):
        return G

    # Fallback: shouldn't happen with MST backbone, but guard anyway
    for attempt in range(1, 26):
        local_seed = None if seed is None else seed + attempt
        G = NetworkTopologyGenerator.random_network(
            num_nodes=args.nodes,
            edge_probability=args.edges,
            pipe_length_range=(args.pipe_length, args.pipe_length_max),
            pipe_diameter_range=(args.diameter, args.diameter_max),
            roughness=args.roughness,
            seed=local_seed,
            area_size=getattr(args, 'area_size', DEFAULT_AREA_SIZE),
        )
        if G.number_of_edges() > 0 and nx.is_connected(G):
            return G

    raise RuntimeError(
        "Failed to generate a connected random network after 25 attempts."
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(
        description='Generate diverse water network topologies',
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )

    # ── Topology ────────────────────────────────────────────────────────────
    parser.add_argument(
        '--type', type=str,
        choices=['ring', 'random', 'grid', 'scale-free'],
        default='ring',
        help='Network topology type.',
    )

    # ── Size ────────────────────────────────────────────────────────────────
    parser.add_argument('--nodes', type=int, default=10,
                        help='Number of nodes (junction + source).')
    parser.add_argument(
        '--edges', type=float, default=0.3,
        help=(
            'random: target meshedness coefficient [0–1] '
            '(0=tree, 0.3=moderate loops, 1=max planar density). '
            'scale-free: number of attachment edges per new node.'
        ),
    )
    parser.add_argument('--rows', type=int, default=5,
                        help='Rows (grid only).')
    parser.add_argument('--cols', type=int, default=5,
                        help='Columns (grid only).')

    # ── Spatial layout (random topology) ────────────────────────────────────
    parser.add_argument(
        '--area-size', type=float, default=DEFAULT_AREA_SIZE,
        help='Side length of the square service area [m] (random topology).',
    )

    # ── Pipe parameters ─────────────────────────────────────────────────────
    parser.add_argument('--pipe-length', type=float, default=1000.0,
                        help='Nominal pipe length [m] (ring/grid) or range min.')
    parser.add_argument('--pipe-length-max', type=float, default=1200.0,
                        help='Max pipe length for range [m].')
    parser.add_argument('--diameter', type=float, default=250.0,
                        help='Pipe diameter [mm] or range min.')
    parser.add_argument('--diameter-max', type=float, default=300.0,
                        help='Max pipe diameter for range [mm].')
    parser.add_argument('--roughness', type=float, default=130.0,
                        help='Hazen-Williams roughness coefficient.')

    # ── Demand ──────────────────────────────────────────────────────────────
    parser.add_argument(
        '--demand-type', type=str,
        choices=['uniform', 'random', 'peak-valley'],
        default='uniform',
        help='Demand profile type.',
    )
    parser.add_argument('--demand-per-node', type=float, default=0.05,
                        help='Demand per consumer node [m³/s] (uniform).')
    parser.add_argument('--demand-min', type=float, default=0.01,
                        help='Min demand [m³/s] (random / peak-valley valley).')
    parser.add_argument('--demand-max', type=float, default=0.1,
                        help='Max demand [m³/s] (random / peak-valley peak).')

    # ── Output ──────────────────────────────────────────────────────────────
    parser.add_argument('--output', type=str, default=str(GENERATED_NETWORK_DIR),
                        help='Output directory.')
    parser.add_argument('--name', type=str, default=None,
                        help='Output filename (auto-generated if omitted).')
    parser.add_argument('--seed', type=int, default=None,
                        help='Random seed for reproducibility.')
    parser.add_argument('--count', type=int, default=1,
                        help='Number of networks to generate (uses seed+run).')

    args = parser.parse_args()

    print("\n" + "=" * 80)
    print("NETWORK GENERATOR")
    print("=" * 80)

    for run in range(args.count):
        print(f"\n[RUN {run + 1}/{args.count}]")

        seed = None if args.seed is None else args.seed + run

        # ── Topology ────────────────────────────────────────────────────────
        print(f"Generating {args.type} network...")
        G = build_connected_topology(args, seed)

        # ── Demands ─────────────────────────────────────────────────────────
        print(f"Generating {args.demand_type} demands...")
        if args.demand_type == 'uniform':
            demands = DemandProfileGenerator.uniform_demands(
                num_nodes=G.number_of_nodes(),
                demand_per_node=args.demand_per_node,
            )
        elif args.demand_type == 'random':
            demands = DemandProfileGenerator.random_demands(
                num_nodes=G.number_of_nodes(),
                demand_range=(args.demand_min, args.demand_max),
                seed=seed,
            )
        else:  # peak-valley
            demands = DemandProfileGenerator.peak_valley_demands(
                num_nodes=G.number_of_nodes(),
                peak_demand=args.demand_max,
                valley_demand=args.demand_min,
                seed=seed,
            )

        # ── Export ──────────────────────────────────────────────────────────
        filename = args.name
        if args.count > 1:
            base = args.name.replace('.json', '') if args.name else None
            filename = f"{base}_seed{seed}.json" if base else None

        NetworkExporter.to_json(
            G=G,
            demands=demands,
            filename=filename,
            output_dir=args.output,
        )

    print("\n" + "=" * 80)
    print(f"✓ GENERATION COMPLETE ({args.count} network(s))")
    print("=" * 80 + "\n")


if __name__ == '__main__':
    main()