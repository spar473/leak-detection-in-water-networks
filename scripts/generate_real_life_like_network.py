#!/usr/bin/env python3
"""Generate a scaled-down, real-life-like synthetic water network.

The defaults are based on the Titahi Bay / Porirua profile described in
``deep-research-report.md``: coastal-to-hill elevation, aging mixed-material
pipe stock, moderate loop redundancy, residential diurnal demand, hydrants,
isolation valves, and stochastic leak events calibrated to a realistic leakage
fraction.

Outputs:
  - network.json: compatible with the existing forward model loader
  - nodes.csv: richer node table
  - pipes.csv: richer pipe/asset table
  - valves_hydrants.csv: synthetic isolation valve and hydrant assets
  - demand_timeseries.csv: hourly nodal demand in L/s
  - leak_events.csv: stochastic leak event table
  - metadata.json: generation settings and validation summary
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path


def explain_generation_plan(args: argparse.Namespace) -> None:
    """Print the generation pipeline and key settings without writing files."""
    print("Real-life-like network generation plan")
    print("=" * 44)
    print("Pipeline:")
    print("  1. Build a connected spatial graph")
    print("     - Poisson-spaced node coordinates")
    print("     - Delaunay candidate edges")
    print("     - Minimum-spanning-tree backbone")
    print("     - Extra local edges until target meshedness")
    print("  2. Choose source node 0 from the high north-west area")
    print("  3. Assign node elevation, pressure zone, population, and base demand")
    print("  4. Assign pipe material, diameter, age, roughness, soil, and leak-risk weight")
    print("  5. Place synthetic isolation valves and hydrants")
    print("  6. Generate hourly residential demand")
    print("  7. Generate slow leaks and bursts, scaled to target leakage fraction")
    print("  8. Write network.json, CSV asset tables, leak_events.csv, and metadata.json")
    print()
    print("Settings:")
    print(f"  nodes: {args.nodes}")
    print(f"  population: {args.population}")
    print(f"  area_size_m: {args.area_size}")
    print(f"  meshedness: {args.meshedness}")
    print(f"  days: {args.days}")
    print(f"  target_leakage_fraction: {args.target_leakage_fraction}")
    print(f"  seed: {args.seed}")
    print(f"  output: {args.output}")
    print()
    print("Outputs:")
    for name in (
        "network.json",
        "nodes.csv",
        "pipes.csv",
        "valves_hydrants.csv",
        "demand_timeseries.csv",
        "leak_events.csv",
        "metadata.json",
    ):
        print(f"  - {name}")


def build_explain_parser() -> argparse.ArgumentParser:
    """Small parser used before importing optional modelling dependencies."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--nodes", type=int, default=40)
    parser.add_argument("--population", type=int, default=180)
    parser.add_argument("--area-size", type=float, default=500.0)
    parser.add_argument("--meshedness", type=float, default=0.28)
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--target-leakage-fraction", type=float, default=0.22)
    parser.add_argument("--seed", type=int, default=20260507)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "data" / "real_life_like")
    parser.add_argument("--explain", action="store_true")
    return parser


if "--explain" in sys.argv:
    explain_args, _unknown = build_explain_parser().parse_known_args()
    explain_generation_plan(explain_args)
    raise SystemExit(0)

import networkx as nx
import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent if SCRIPT_DIR.name == "scripts" else SCRIPT_DIR
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import add_project_paths

add_project_paths(include_root=True)

from network_generator import NetworkTopologyGenerator, _meshedness_coefficient

DEFAULT_OUTPUT_DIR = ROOT / "data" / "real_life_like"


@dataclass(frozen=True)
class MaterialProfile:
    """Synthetic pipe material attributes used by the generator."""

    diameter_choices_mm: tuple[int, ...]
    age_range_years: tuple[int, int]
    hazen_williams_c: tuple[float, float]
    roughness_mm: tuple[float, float]
    base_leak_weight: float


MATERIALS: dict[str, MaterialProfile] = {
    "CI": MaterialProfile((80, 100, 150, 200, 250), (70, 95), (95, 115), (1.0, 1.8), 4.0),
    "DI": MaterialProfile((100, 150, 200, 250, 300), (35, 65), (115, 130), (0.6, 1.2), 2.0),
    "AC": MaterialProfile((80, 100, 150, 200), (45, 75), (105, 120), (0.8, 1.4), 2.6),
    "PVC": MaterialProfile((50, 80, 100, 150, 200), (10, 35), (130, 145), (0.2, 0.6), 0.7),
    "HDPE": MaterialProfile((50, 80, 100, 150), (3, 20), (135, 150), (0.1, 0.4), 0.4),
    "Steel": MaterialProfile((150, 200, 250, 300, 400), (40, 80), (105, 125), (0.7, 1.6), 2.4),
}

SOIL_TYPES = ("sandy_clay", "marine_sand", "weathered_greywacke", "urban_fill")
JOINT_TYPES = {
    "CI": ("lead", "mechanical_coupling"),
    "DI": ("mechanical_coupling", "flanged"),
    "AC": ("rubber_ring", "mechanical_coupling"),
    "PVC": ("solvent_weld", "rubber_ring"),
    "HDPE": ("electrofusion", "butt_welded"),
    "Steel": ("welded", "flanged"),
}


def nz_residential_diurnal_pattern() -> np.ndarray:
    """Hourly demand multipliers with morning and evening residential peaks."""
    pattern = np.array(
        [
            0.50,
            0.45,
            0.42,
            0.40,
            0.45,
            0.70,
            1.35,
            1.85,
            1.55,
            1.15,
            0.95,
            0.90,
            0.95,
            0.98,
            1.00,
            1.08,
            1.28,
            1.75,
            1.95,
            1.55,
            1.15,
            0.90,
            0.72,
            0.58,
        ],
        dtype=float,
    )
    return pattern / pattern.mean()


def build_spatial_network(
    num_nodes: int,
    edge_probability: float,
    area_size_m: float,
    seed: int,
) -> nx.Graph:
    """Build a connected, near-planar graph and orient source as node 0."""
    graph = NetworkTopologyGenerator.random_network(
        num_nodes=num_nodes,
        edge_probability=edge_probability,
        pipe_diameter_range=(80.0, 300.0),
        roughness=130.0,
        seed=seed,
        area_size=area_size_m,
    )

    # Treat the highest north-western point as the reservoir / source.
    source = max(
        graph.nodes,
        key=lambda n: 0.65 * graph.nodes[n]["y"] + 0.35 * (area_size_m - graph.nodes[n]["x"]),
    )
    if source != 0:
        mapping = {source: 0, 0: source}
        graph = nx.relabel_nodes(graph, mapping, copy=True)
    return graph


def node_elevation(x: float, y: float, area_size_m: float, rng: np.random.Generator) -> float:
    """Synthetic Titahi-Bay-like elevation: low coast east/south, hills west/north."""
    x_norm = x / area_size_m
    y_norm = y / area_size_m
    hill = 8.0 + 34.0 * y_norm + 12.0 * (1.0 - x_norm)
    coastal_dip = 12.0 * np.exp(-((x_norm - 0.82) ** 2 + (y_norm - 0.20) ** 2) / 0.08)
    return float(np.clip(hill - coastal_dip + rng.normal(0.0, 1.5), 2.0, 58.0))


def assign_node_attributes(
    graph: nx.Graph,
    rng: np.random.Generator,
    area_size_m: float,
    model_population: int,
) -> pd.DataFrame:
    """Attach elevation, zone, and base demand attributes to graph nodes."""
    consumer_nodes = [n for n in sorted(graph.nodes) if n != 0]
    weights = rng.lognormal(mean=0.0, sigma=0.35, size=len(consumer_nodes))
    people_by_node = np.maximum(1, np.rint(weights / weights.sum() * model_population).astype(int))
    people_by_node[-1] += model_population - int(people_by_node.sum())

    rows = []
    total_demand_m3s = 0.0
    for i, node in enumerate(sorted(graph.nodes)):
        x = float(graph.nodes[node]["x"])
        y = float(graph.nodes[node]["y"])
        elev = node_elevation(x, y, area_size_m, rng)
        zone = 1 if elev < 28.0 else 2

        if node == 0:
            people = 0
            base_lps = 0.0
            node_type = "Reservoir"
            elev = max(elev, 55.0)
        else:
            people = int(people_by_node[consumer_nodes.index(node)])
            litres_per_person_day = rng.normal(225.0, 18.0)
            base_lps = people * litres_per_person_day / 86400.0
            node_type = "Junction"
            total_demand_m3s += base_lps / 1000.0

        graph.nodes[node].update(
            elevation_m=elev,
            zone=zone,
            population=people,
            base_demand_lps=base_lps,
            type=node_type,
        )

        rows.append(
            {
                "node_id": f"N{node}",
                "node_index": node,
                "type": node_type,
                "x_m": round(x, 3),
                "y_m": round(y, 3),
                "elevation_m": round(elev, 3),
                "pressure_zone": zone,
                "population_equivalent": people,
                "base_demand_lps": round(base_lps, 5),
            }
        )

    graph.nodes[0]["base_demand_lps"] = -total_demand_m3s * 1000.0
    rows[0]["base_demand_lps"] = round(graph.nodes[0]["base_demand_lps"], 5)
    return pd.DataFrame(rows)


def choose_material(edge_centrality: float, rng: np.random.Generator) -> str:
    """Choose material with older stock more likely on peripheral pipes."""
    if edge_centrality > 0.70:
        choices = ("CI", "DI", "Steel", "AC")
        probs = (0.25, 0.35, 0.25, 0.15)
    elif edge_centrality > 0.35:
        choices = ("CI", "DI", "AC", "PVC")
        probs = (0.30, 0.25, 0.20, 0.25)
    else:
        choices = ("CI", "AC", "PVC", "HDPE")
        probs = (0.25, 0.20, 0.40, 0.15)
    return str(rng.choice(choices, p=probs))


def assign_pipe_attributes(graph: nx.Graph, rng: np.random.Generator) -> pd.DataFrame:
    """Attach pipe material, diameter, age, soil, and roughness attributes."""
    centrality = nx.edge_betweenness_centrality(graph, normalized=True)
    max_centrality = max(centrality.values(), default=1.0)
    rows = []

    for pipe_index, (u, v) in enumerate(sorted(graph.edges), start=1):
        edge_cent = centrality.get((u, v), centrality.get((v, u), 0.0)) / max(max_centrality, 1e-9)
        material = choose_material(edge_cent, rng)
        profile = MATERIALS[material]

        diameter_mm = int(rng.choice(profile.diameter_choices_mm))
        if edge_cent > 0.70:
            diameter_mm = max(diameter_mm, int(rng.choice((200, 250, 300, 400))))
        elif edge_cent > 0.35:
            diameter_mm = max(diameter_mm, int(rng.choice((100, 150, 200))))

        age_years = int(rng.integers(profile.age_range_years[0], profile.age_range_years[1] + 1))
        roughness = float(rng.uniform(*profile.hazen_williams_c))
        external_roughness_mm = float(rng.uniform(*profile.roughness_mm))
        soil = str(rng.choice(SOIL_TYPES, p=(0.42, 0.20, 0.18, 0.20)))
        soil_factor = {"sandy_clay": 1.15, "marine_sand": 0.90, "weathered_greywacke": 0.75, "urban_fill": 1.25}[soil]

        graph[u][v].update(
            pipe_id=f"P{pipe_index}",
            diameter=diameter_mm,
            roughness=roughness,
            material=material,
            age_years=age_years,
            external_roughness_mm=external_roughness_mm,
            joint_type=str(rng.choice(JOINT_TYPES[material])),
            soil_type=soil,
            leak_weight=profile.base_leak_weight * soil_factor * (1.0 + age_years / 100.0),
        )

        rows.append(
            {
                "pipe_id": f"P{pipe_index}",
                "from_node": f"N{u}",
                "to_node": f"N{v}",
                "length_m": round(float(graph[u][v]["length"]), 3),
                "diameter_mm": diameter_mm,
                "material": material,
                "age_years": age_years,
                "joint_type": graph[u][v]["joint_type"],
                "hazen_williams_c": round(roughness, 3),
                "roughness_mm": round(external_roughness_mm, 3),
                "soil_type": soil,
                "leak_risk_weight": round(float(graph[u][v]["leak_weight"]), 4),
            }
        )

    return pd.DataFrame(rows)


def generate_valves_and_hydrants(graph: nx.Graph, rng: np.random.Generator) -> pd.DataFrame:
    """Place valves near intersections and hydrants roughly every 100-150 m."""
    rows = []
    valve_index = 1
    hydrant_index = 1

    for node in sorted(graph.nodes):
        if node == 0:
            rows.append({"asset_id": "V0", "at_node": "N0", "asset_type": "ReservoirIsolationValve"})
            continue
        if graph.degree(node) >= 3 or rng.random() < 0.45:
            valve_type = "PRV" if graph.nodes[node]["zone"] == 2 and rng.random() < 0.15 else "GateValve"
            rows.append({"asset_id": f"V{valve_index}", "at_node": f"N{node}", "asset_type": valve_type})
            valve_index += 1

    for _u, _v, data in sorted(graph.edges(data=True), key=lambda e: e[2]["pipe_id"]):
        count = max(1, int(round(float(data["length"]) / rng.uniform(110.0, 150.0))))
        for hydrant_pos in range(count):
            rows.append(
                {
                    "asset_id": f"H{hydrant_index}",
                    "at_node": "",
                    "asset_type": "Hydrant",
                    "pipe_id": data["pipe_id"],
                    "fraction_along_pipe": round((hydrant_pos + 1) / (count + 1), 3),
                }
            )
            hydrant_index += 1

    return pd.DataFrame(rows).fillna("")


def generate_demand_timeseries(nodes_df: pd.DataFrame, days: int, rng: np.random.Generator) -> pd.DataFrame:
    """Create an hourly nodal demand table in L/s."""
    pattern = nz_residential_diurnal_pattern()
    records = []
    for hour in range(days * 24):
        multiplier = pattern[hour % 24] * rng.normal(1.0, 0.035)
        row = {"hour": hour, "clock_time": f"{hour % 24:02d}:00"}
        total = 0.0
        for item in nodes_df.itertuples(index=False):
            if item.node_index == 0:
                continue
            value = max(0.0, item.base_demand_lps * multiplier)
            row[item.node_id] = round(value, 5)
            total += value
        row["N0"] = round(-total, 5)
        records.append(row)
    node_indexes = sorted({int(node_index) for node_index in nodes_df["node_index"].tolist()})
    columns = ["hour", "clock_time", "N0"] + [f"N{i}" for i in node_indexes if i != 0]
    return pd.DataFrame(records)[columns]


def weighted_pipe_ids(pipes_df: pd.DataFrame, rng: np.random.Generator, size: int) -> np.ndarray:
    """Sample pipe IDs using leak risk weights."""
    weights = np.asarray(pipes_df["leak_risk_weight"], dtype=float)
    weights = weights / weights.sum()
    return rng.choice(np.asarray(pipes_df["pipe_id"]), size=size, replace=True, p=weights)


def generate_leak_events(
    pipes_df: pd.DataFrame,
    demand_ts: pd.DataFrame,
    days: int,
    target_leakage_fraction: float,
    rng: np.random.Generator,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Generate slow leaks and bursts calibrated to a target volume fraction."""
    demand_volume_l = float(demand_ts.drop(columns=["hour", "clock_time"]).clip(lower=0).sum().sum() * 3600.0)
    target_leak_volume_l = demand_volume_l * target_leakage_fraction

    slow_count = max(1, len(pipes_df) // 12)
    burst_count = max(1, int(days / 3))
    events = []

    for idx, pipe_id in enumerate(weighted_pipe_ids(pipes_df, rng, slow_count), start=1):
        duration_h = float(rng.uniform(days * 12.0, days * 24.0))
        start_h = float(rng.uniform(0.0, max(1.0, days * 24.0 - duration_h)))
        flow_lps = float(rng.lognormal(mean=np.log(0.12), sigma=0.55))
        events.append(
            {
                "leak_id": f"L{idx}",
                "pipe_id": pipe_id,
                "start_time_h": round(start_h, 2),
                "end_time_h": round(start_h + duration_h, 2),
                "flow_rate_lps": round(flow_lps, 4),
                "leak_type": "SlowLeak",
            }
        )

    for pipe_id in weighted_pipe_ids(pipes_df, rng, burst_count):
        duration_h = float(rng.uniform(1.0, 18.0))
        start_h = float(rng.uniform(0.0, max(1.0, days * 24.0 - duration_h)))
        flow_lps = float(rng.lognormal(mean=np.log(6.0), sigma=0.55))
        events.append(
            {
                "leak_id": f"L{len(events) + 1}",
                "pipe_id": pipe_id,
                "start_time_h": round(start_h, 2),
                "end_time_h": round(start_h + duration_h, 2),
                "flow_rate_lps": round(flow_lps, 4),
                "leak_type": "Burst",
            }
        )

    leak_df = pd.DataFrame(events)
    leak_volume_l = float(((leak_df["end_time_h"] - leak_df["start_time_h"]) * leak_df["flow_rate_lps"] * 3600.0).sum())
    if leak_volume_l > 0:
        scale = target_leak_volume_l / leak_volume_l
        leak_df["flow_rate_lps"] = (leak_df["flow_rate_lps"] * scale).round(4)

    final_leak_volume_l = float(((leak_df["end_time_h"] - leak_df["start_time_h"]) * leak_df["flow_rate_lps"] * 3600.0).sum())
    summary = {
        "demand_volume_l": demand_volume_l,
        "leak_volume_l": final_leak_volume_l,
        "leakage_fraction": final_leak_volume_l / max(demand_volume_l, 1e-9),
        "slow_leak_count": int((leak_df["leak_type"] == "SlowLeak").sum()),
        "burst_count": int((leak_df["leak_type"] == "Burst").sum()),
    }
    return leak_df, summary


def build_network_json(graph: nx.Graph, nodes_df: pd.DataFrame, pipes_df: pd.DataFrame, metadata: dict) -> dict:
    """Build forward-model-compatible network JSON with extra asset fields."""
    demands = np.zeros(len(nodes_df), dtype=float)
    for row in nodes_df.itertuples(index=False):
        demands[row.node_index] = row.base_demand_lps / 1000.0

    nodes = []
    for row in nodes_df.sort_values("node_index").itertuples(index=False):
        nodes.append(
            {
                "id": int(row.node_index),
                "type": row.type,
                "demand": float(demands[row.node_index]),
                "x": float(row.x_m),
                "y": float(row.y_m),
                "elevation_m": float(row.elevation_m),
                "zone": int(row.pressure_zone),
                "population_equivalent": int(row.population_equivalent),
            }
        )

    pipe_lookup = {row.pipe_id: row for row in pipes_df.itertuples(index=False)}
    edges = []
    for u, v, data in sorted(graph.edges(data=True), key=lambda e: e[2]["pipe_id"]):
        pipe = pipe_lookup[data["pipe_id"]]
        edges.append(
            {
                "source": int(u),
                "target": int(v),
                "length": float(pipe.length_m),
                "diameter": float(pipe.diameter_mm),
                "roughness": float(pipe.hazen_williams_c),
                "pipe_id": pipe.pipe_id,
                "material": pipe.material,
                "age_years": int(pipe.age_years),
                "joint_type": pipe.joint_type,
                "soil_type": pipe.soil_type,
            }
        )

    return {
        "nodes": nodes,
        "edges": edges,
        "directed": False,
        "num_nodes": len(nodes),
        "num_edges": len(edges),
        "metadata": {
            **metadata,
            "generated": True,
            "demands": demands.tolist(),
        },
    }


def write_outputs(
    output_dir: Path,
    network_json: dict,
    nodes_df: pd.DataFrame,
    pipes_df: pd.DataFrame,
    valves_df: pd.DataFrame,
    demand_df: pd.DataFrame,
    leak_df: pd.DataFrame,
    metadata: dict,
) -> None:
    """Write all generated artifacts."""
    output_dir.mkdir(parents=True, exist_ok=True)
    nodes_df.to_csv(output_dir / "nodes.csv", index=False)
    pipes_df.to_csv(output_dir / "pipes.csv", index=False)
    valves_df.to_csv(output_dir / "valves_hydrants.csv", index=False)
    demand_df.to_csv(output_dir / "demand_timeseries.csv", index=False)
    leak_df.to_csv(output_dir / "leak_events.csv", index=False)
    with open(output_dir / "network.json", "w", encoding="utf-8") as handle:
        json.dump(network_json, handle, indent=2)
    with open(output_dir / "metadata.json", "w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2)


def generate_real_life_like_network(args: argparse.Namespace) -> dict:
    """Generate the network and return a summary dictionary."""
    rng = np.random.default_rng(args.seed)
    edge_probability = args.edge_probability if args.edge_probability is not None else args.meshedness
    graph = build_spatial_network(args.nodes, edge_probability, args.area_size, args.seed)
    nodes_df = assign_node_attributes(graph, rng, args.area_size, args.population)
    pipes_df = assign_pipe_attributes(graph, rng)
    valves_df = generate_valves_and_hydrants(graph, rng)
    demand_df = generate_demand_timeseries(nodes_df, args.days, rng)
    leak_df, leak_summary = generate_leak_events(
        pipes_df,
        demand_df,
        args.days,
        args.target_leakage_fraction,
        rng,
    )

    metadata = {
        "generator": "generate_real_life_like_network.py",
        "region_archetype": "Porirua Titahi Bay scaled-down synthetic network",
        "seed": args.seed,
        "scale_notes": {
            "real_area_reference_m": 2000.0,
            "synthetic_area_m": args.area_size,
            "spatial_scale_factor": round(args.area_size / 2000.0, 4),
            "model_population": args.population,
            "hydraulic_clock": "24-hour demand profile retained",
        },
        "validation": {
            "num_nodes": graph.number_of_nodes(),
            "num_pipes": graph.number_of_edges(),
            "meshedness": round(_meshedness_coefficient(graph), 4),
            "edge_probability": round(float(edge_probability), 4),
            "max_degree": max(dict(graph.degree()).values()),
            **{k: round(v, 5) if isinstance(v, float) else v for k, v in leak_summary.items()},
        },
    }
    network_json = build_network_json(graph, nodes_df, pipes_df, metadata)
    write_outputs(args.output, network_json, nodes_df, pipes_df, valves_df, demand_df, leak_df, metadata)
    return metadata["validation"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a generic scaled-down real-life-like synthetic water network",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--nodes", type=int, default=40, help="Total nodes including reservoir/source")
    parser.add_argument("--population", type=int, default=180, help="Scaled model population equivalent")
    parser.add_argument("--area-size", type=float, default=500.0, help="Synthetic square area side length [m]")
    parser.add_argument("--meshedness", type=float, default=0.28, help="Target planar loop redundancy [0-1]")
    parser.add_argument(
        "--edge-probability",
        type=float,
        default=None,
        help="Underlying graph edge probability used by the generator [0-1]. Overrides --meshedness when set.",
    )
    parser.add_argument("--days", type=int, default=14, help="Length of demand/leak event window")
    parser.add_argument(
        "--target-leakage-fraction",
        type=float,
        default=0.22,
        help="Target leak volume divided by demand volume",
    )
    parser.add_argument("--seed", type=int, default=20260507, help="Random seed")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_DIR, help="Output directory")
    parser.add_argument(
        "--explain",
        action="store_true",
        help="Print the generation pipeline and settings, then exit without writing files",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.explain:
        explain_generation_plan(args)
        return

    if args.nodes < 8:
        raise ValueError("--nodes must be at least 8 for a meaningful distribution network")
    if not 0.0 <= args.meshedness <= 1.0:
        raise ValueError("--meshedness must be in [0, 1]")
    if args.edge_probability is not None and not 0.0 <= args.edge_probability <= 1.0:
        raise ValueError("--edge-probability must be in [0, 1]")
    if args.population < args.nodes - 1:
        raise ValueError("--population should be at least the number of consumer nodes")

    summary = generate_real_life_like_network(args)
    print(f"Saved real-life-like network artifacts to: {args.output}")
    print(
        "Summary: "
        f"{summary['num_nodes']} nodes, {summary['num_pipes']} pipes, "
        f"meshedness={summary['meshedness']}, "
        f"leakage_fraction={summary['leakage_fraction']:.3f}"
    )


if __name__ == "__main__":
    main()
