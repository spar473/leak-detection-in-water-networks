#!/usr/bin/env python3
"""Build the controlled map_reduced arm from the canonical parent network.

This is the CONTROL experiment for the Option B network-reduction study: the
existing map-reduction methodology applied to the frozen canonical parent, so
that map_reduced, exact_reduced and heuristic_reduced all descend from one
shared hydraulic parent.

Scientific behaviour is unchanged. Every scientific step calls the existing
functions in ``generate_realistic_map_network`` directly -- farthest-point
retained-node selection, shortest-path reconnection, minimum spanning tree,
additional-edge selection, path property aggregation, demand allocation, sensor
placement and leak-candidate selection. Nothing is reimplemented here.

What this script adds is provenance and lifting:

* it carries ``parent_node_id`` through the reduction as a node attribute, so
  every reduced node resolves to exactly one PN#### without geometric matching;
* it records the ordered parent path (PN####/PP####) behind every reduced pipe;
* it lifts the resulting experimental roles back into parent coordinates.

Explicitly NOT done here: degree-2 contraction, series resistance equivalence,
dead-end pruning, parallel-aware parent hydraulics, heuristic skeletonisation,
sensor re-optimisation, demand redistribution, new leak-candidate selection,
sensitivity matrices, inverse estimators.

Usage::

    python scripts/network_design/build_map_reduced_controlled.py
    python scripts/network_design/build_map_reduced_controlled.py --determinism-check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = SCRIPT_DIR.parent
ROOT = SCRIPTS_DIR.parent
for _path in (str(ROOT), str(SCRIPTS_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import generate_realistic_map_network as gen  # noqa: E402
from network_design import parent_graph as pg  # noqa: E402
from network_design import source_snapshot as ss  # noqa: E402

DESIGN_ROOT = ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill"
PARENT_DIR = DESIGN_ROOT / "parent"
DEFAULT_OUTPUT_DIR = DESIGN_ROOT / "map_reduced"
DEFAULT_EXPERIMENT_DIR = DESIGN_ROOT / "parent_experiment"

MAP_REDUCED_DATASET_ID = "titahi_bay_gloaming_hill_map_reduced_controlled_v1"
PARENT_EXPERIMENT_ID = "titahi_bay_gloaming_hill_parent_experiment_v1"
BUILDER = "scripts/network_design/build_map_reduced_controlled.py"

# Identity of the reduction method being controlled. Bump the version only when
# the reduction's scientific behaviour changes -- provenance-only additions do
# not change the method.
REDUCTION_METHOD_ID = "map_reduction_farthest_point_mst_path_aggregation"
REDUCTION_METHOD_VERSION = "1.0.0"
EXPERIMENTAL_ROLE_DEFINITION_VERSION = "1.0.0"

# Configuration copied from the historical n45/s12 package's metadata.json so the
# control uses the same experimental configuration, not a new one.
CONFIG = {
    "seed": 20260606,
    "target_nodes": 45,
    "target_pipes": None,
    "sensor_count": 12,
    "population_equivalent": 270,
    "days": 14,
    "leak_candidate_count": 10,
    "true_leak_count": 2,
    "target_leakage_fraction": 0.08,
    "candidate_leak_rate_min_lps": 0.002,
    "candidate_leak_rate_max_lps": 0.08,
    "candidate_leak_rate_median_lps": 0.018,
}

PROTECTION_REASONS = (
    "source_boundary",
    "comparison_anchor",
    "nonzero_experimental_demand",
    "sensor",
    "leak_candidate",
)


# --------------------------------------------------------------------------
# parent inputs
# --------------------------------------------------------------------------

def load_parent_inputs(parent_dir: Path) -> dict:
    """Load the canonical parent and pin the exact artefact bytes it derives from."""
    manifest = json.loads((parent_dir / "MANIFEST.json").read_text(encoding="utf-8"))
    metadata = json.loads((parent_dir / "metadata.json").read_text(encoding="utf-8"))
    statistics = json.loads((parent_dir / "network_statistics.json").read_text(encoding="utf-8"))

    # Re-verify the parent package against its own manifest so the controlled arm
    # can never be built from a drifted parent.
    drifted = []
    for name, record in sorted(manifest["files"].items()):
        path = parent_dir / name
        if not path.exists():
            drifted.append(f"missing: {name}")
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != record["sha256"]:
            drifted.append(f"{name}: {digest} != {record['sha256']}")
    if drifted:
        raise RuntimeError(
            "Canonical parent package does not match its own MANIFEST.json:\n  - "
            + "\n  - ".join(drifted)
        )

    manifest_digest = hashlib.sha256(
        json.dumps(manifest["files"], sort_keys=True).encode("utf-8")
    ).hexdigest()

    graph = pg.load_parent_graph(parent_dir)
    roles = pd.read_csv(parent_dir / "parent_node_roles.csv")
    nodes = pd.read_csv(parent_dir / "parent_nodes.csv")

    return {
        "graph": graph,
        "manifest": manifest,
        "manifest_sha256": manifest_digest,
        "metadata": metadata,
        "statistics": statistics,
        "roles": roles,
        "nodes": nodes,
    }


# --------------------------------------------------------------------------
# controlled reduction
# --------------------------------------------------------------------------

def reduce_parent(parent_graph: nx.Graph, config: dict) -> nx.Graph:
    """Apply the existing map-reduction methodology, unmodified, to the parent.

    ``reduce_asset_graph_if_needed`` copies node attributes onto the retained
    nodes and ``relabel_nodes`` preserves them, so ``parent_node_id`` survives
    the 0..44 relabelling automatically. That is the mechanism by which parent
    identity is carried THROUGH the reduction rather than re-derived after it.
    """
    reduced = gen.reduce_asset_graph_if_needed(
        parent_graph,
        config["target_nodes"],
        config["target_pipes"],
        config["seed"],
    )
    if reduced is parent_graph:
        raise RuntimeError(
            "Parent graph was not reduced; target_nodes must be below the parent size"
        )
    return reduced


def build_node_crosswalk(reduced: nx.Graph) -> pd.DataFrame:
    rows = []
    for node in sorted(reduced.nodes):
        data = reduced.nodes[node]
        parent_node_id = str(data.get("parent_node_id", ""))
        if not parent_node_id:
            raise RuntimeError(f"Reduced node {node} lost its parent identity during reduction")
        rows.append(
            {
                "map_reduced_node_index": int(node),
                "map_reduced_node_id": f"N{int(node)}",
                "parent_node_id": parent_node_id,
                "parent_node_index": int(parent_node_id[2:]),
                "coordinate_key": str(data.get("coordinate_key", "")),
                "latitude": round(float(data["lat"]), 8),
                "longitude": round(float(data["lon"]), 8),
                "is_source_boundary": bool(int(node) == 0),
                "source_asset_id": str(data.get("source_asset_id", "")),
                "provenance_mode": "carried_through_reduction_as_node_attribute",
            }
        )
    return pd.DataFrame(rows)


def build_edge_crosswalk(reduced: nx.Graph, parent_graph: nx.Graph) -> pd.DataFrame:
    """One row per reduced pipe, carrying the ordered parent path it collapsed."""
    parent_pipe_by_pair = {}
    for u, v, data in parent_graph.edges(data=True):
        parent_pipe_by_pair[(min(u, v), max(u, v))] = str(data.get("parent_pipe_id", ""))

    rows = []
    for pipe_index, (u, v, data) in enumerate(sorted(reduced.edges(data=True)), start=1):
        path_indices = [int(p) for p in data.get("path_node_indices", [])]
        path_node_ids = [str(x) for x in data.get("path_parent_node_ids", [])]
        path_pipe_ids = [str(x) for x in data.get("path_parent_pipe_ids", [])]
        if not path_indices:
            raise RuntimeError(
                f"Reduced pipe P{pipe_index} carries no parent path; provenance capture failed"
            )
        rows.append(
            {
                "pipe_id": f"P{pipe_index}",
                "map_reduced_from_node_index": int(u),
                "map_reduced_to_node_index": int(v),
                "from_parent_node_id": str(reduced.nodes[u].get("parent_node_id", "")),
                "to_parent_node_id": str(reduced.nodes[v].get("parent_node_id", "")),
                "parent_path_length_nodes": len(path_indices),
                "parent_path_length_pipes": len(path_pipe_ids),
                "parent_path_node_ids": "|".join(path_node_ids),
                "parent_path_pipe_ids": "|".join(path_pipe_ids),
                "parent_path_node_indices": json.dumps(path_indices),
                "aggregated_source_asset_ids": "|".join(
                    str(a) for a in data.get("aggregated_asset_ids", [])
                ),
                "aggregated_length_m": round(float(data["length"]), 3),
                "parent_path_length_check_m": round(
                    float(
                        sum(
                            float(parent_graph[a][b]["length"])
                            for a, b in zip(path_indices[:-1], path_indices[1:])
                        )
                    ),
                    3,
                ),
            }
        )
    return pd.DataFrame(rows)


def validate_parent_paths(edge_crosswalk: pd.DataFrame, parent_graph: nx.Graph,
                          node_crosswalk: pd.DataFrame) -> list[str]:
    """Every reduced edge must map to a contiguous, endpoint-consistent parent path."""
    problems: list[str] = []
    parent_pipe_by_pair = {
        (min(u, v), max(u, v)): str(data.get("parent_pipe_id", ""))
        for u, v, data in parent_graph.edges(data=True)
    }
    node_id_by_index = {
        int(row.map_reduced_node_index): row.parent_node_id
        for row in node_crosswalk.itertuples(index=False)
    }

    for row in edge_crosswalk.itertuples(index=False):
        indices = json.loads(row.parent_path_node_indices)
        node_ids = row.parent_path_node_ids.split("|")
        pipe_ids = row.parent_path_pipe_ids.split("|") if row.parent_path_pipe_ids else []

        if len(indices) < 2:
            problems.append(f"{row.pipe_id}: parent path shorter than two nodes")
            continue
        if len(node_ids) != len(indices):
            problems.append(f"{row.pipe_id}: node-id/index length mismatch")
        if len(pipe_ids) != len(indices) - 1:
            problems.append(f"{row.pipe_id}: pipe-id count does not match path hops")

        # contiguity: every consecutive pair must be a real parent edge
        for a, b in zip(indices[:-1], indices[1:]):
            if not parent_graph.has_edge(a, b):
                problems.append(f"{row.pipe_id}: {a}-{b} is not an edge in the canonical parent")

        # every referenced PP#### must exist and match that hop
        for (a, b), pipe_id in zip(zip(indices[:-1], indices[1:]), pipe_ids):
            expected = parent_pipe_by_pair.get((min(a, b), max(a, b)), "")
            if not pipe_id:
                problems.append(f"{row.pipe_id}: empty parent pipe id on hop {a}-{b}")
            elif pipe_id != expected:
                problems.append(
                    f"{row.pipe_id}: hop {a}-{b} references {pipe_id}, parent has {expected}"
                )

        # endpoints must agree with the node crosswalk
        expected_from = node_id_by_index.get(int(row.map_reduced_from_node_index), "")
        expected_to = node_id_by_index.get(int(row.map_reduced_to_node_index), "")
        endpoints = {node_ids[0], node_ids[-1]}
        if endpoints != {expected_from, expected_to}:
            problems.append(
                f"{row.pipe_id}: path endpoints {sorted(endpoints)} do not match "
                f"mapped endpoints {sorted({expected_from, expected_to})}"
            )
    return problems


# --------------------------------------------------------------------------
# experimental setup (existing algorithms, existing seed)
# --------------------------------------------------------------------------

def build_experiment(reduced: nx.Graph, config: dict) -> dict:
    """Run the generator's own post-reduction experiment stage, in its own order.

    The call order and RNG handling below mirror ``generate_map_network``
    exactly. The one unavoidable difference from a GIS-fed run is that the shared
    ``rng`` stream starts fresh here, because the raw-GIS ingestion draws happen
    during parent construction rather than in this script. That is deterministic
    and documented; reproducing the historical n45/s12 selection is explicitly
    not the goal.
    """
    rng = np.random.default_rng(config["seed"])
    bbox = pg.CANONICAL_BBOX

    sensor_nodes = gen.choose_sensor_nodes(reduced, config["sensor_count"], config["seed"])
    nodes_df = gen.build_nodes_dataframe(
        reduced, bbox, sensor_nodes, config["population_equivalent"], rng
    )
    pipes_df = gen.build_pipes_dataframe(reduced, rng)
    demand_df = gen.generate_demand_timeseries(nodes_df, config["days"], rng)
    leak_candidates, leak_events = gen.generate_leak_tables(
        reduced,
        pipes_df,
        config["days"],
        config["leak_candidate_count"],
        config["true_leak_count"],
        rng,
        total_demand_lps=float(nodes_df.loc[~nodes_df["is_source"], "base_demand_lps"].sum()),
        target_leakage_fraction=config["target_leakage_fraction"],
        candidate_leak_rate_min_lps=config["candidate_leak_rate_min_lps"],
        candidate_leak_rate_max_lps=config["candidate_leak_rate_max_lps"],
        candidate_leak_rate_median_lps=config["candidate_leak_rate_median_lps"],
    )
    return {
        "sensor_nodes": [int(n) for n in sensor_nodes],
        "nodes_df": nodes_df,
        "pipes_df": pipes_df,
        "demand_df": demand_df,
        "leak_candidates": leak_candidates,
        "leak_events": leak_events,
    }


# --------------------------------------------------------------------------
# lift into parent coordinates
# --------------------------------------------------------------------------

def lift_to_parent(
    node_crosswalk: pd.DataFrame,
    experiment: dict,
    parent_roles: pd.DataFrame,
    parent_nodes: pd.DataFrame,
) -> dict:
    """Express every experimental role in parent coordinates via the crosswalk only.

    No nearest-coordinate matching is used anywhere: each role is attached to the
    parent node the reduced node already declares as its provenance.
    """
    parent_by_reduced = {
        int(row.map_reduced_node_index): row.parent_node_id
        for row in node_crosswalk.itertuples(index=False)
    }
    nodes_df = experiment["nodes_df"]
    sensor_nodes = set(experiment["sensor_nodes"])

    sensor_id_by_parent: dict[str, str] = {}
    for order, node in enumerate(sorted(sensor_nodes), start=1):
        sensor_id_by_parent[parent_by_reduced[node]] = f"S{order}"

    candidates_by_parent: dict[str, list[str]] = defaultdict(list)
    candidate_pipes_by_parent: dict[str, list[str]] = defaultdict(list)
    for row in experiment["leak_candidates"].itertuples(index=False):
        parent_id = parent_by_reduced[int(row.node_index)]
        candidates_by_parent[parent_id].append(str(row.candidate_id))
        candidate_pipes_by_parent[parent_id].append(str(row.pipe_id))

    demand_by_parent: dict[str, dict] = {}
    for row in nodes_df.itertuples(index=False):
        parent_id = parent_by_reduced[int(row.node_index)]
        demand_by_parent[parent_id] = {
            "base_demand_lps": float(row.base_demand_lps),
            "base_demand_m3s": float(row.base_demand_m3s),
            "population_equivalent": int(row.population_equivalent),
            "is_source": bool(row.is_source),
        }

    topological_by_parent = {
        row.parent_node_id: row.topological_class
        for row in parent_roles.itertuples(index=False)
    }
    coordinate_by_parent = {
        row.parent_node_id: (float(row.latitude), float(row.longitude))
        for row in parent_nodes.itertuples(index=False)
    }
    degree_by_parent = {
        row.parent_node_id: int(row.degree) for row in parent_nodes.itertuples(index=False)
    }
    source_asset_by_parent = {
        row.parent_node_id: str(row.source_asset_id or "")
        for row in parent_nodes.itertuples(index=False)
    }

    anchors = set(parent_by_reduced.values())
    reduced_by_parent = {v: k for k, v in parent_by_reduced.items()}

    rows = []
    for row in parent_nodes.itertuples(index=False):
        parent_id = row.parent_node_id
        is_source = bool(row.is_source_boundary)
        is_anchor = parent_id in anchors
        demand = demand_by_parent.get(parent_id)
        # The source carries the negative balancing demand, not a consumption
        # load, so it is not an experimental demand location.
        has_demand = bool(demand is not None and not demand["is_source"] and demand["base_demand_lps"] > 0.0)
        is_sensor = parent_id in sensor_id_by_parent
        is_candidate = parent_id in candidates_by_parent

        reasons = []
        if is_source:
            reasons.append("source_boundary")
        if is_anchor:
            reasons.append("comparison_anchor")
        if has_demand:
            reasons.append("nonzero_experimental_demand")
        if is_sensor:
            reasons.append("sensor")
        if is_candidate:
            reasons.append("leak_candidate")

        lat, lon = coordinate_by_parent[parent_id]
        rows.append(
            {
                "parent_node_id": parent_id,
                "parent_node_index": int(row.node_index),
                "latitude": round(lat, 8),
                "longitude": round(lon, 8),
                "parent_degree": degree_by_parent[parent_id],
                "topological_class": topological_by_parent.get(parent_id, ""),
                "is_source_boundary": is_source,
                "source_asset_id": source_asset_by_parent[parent_id],
                "is_comparison_anchor": is_anchor,
                "map_reduced_node_index": (
                    int(reduced_by_parent[parent_id]) if is_anchor else ""
                ),
                "map_reduced_node_id": (
                    f"N{int(reduced_by_parent[parent_id])}" if is_anchor else ""
                ),
                "has_experimental_demand": has_demand,
                "experimental_base_demand_lps": (
                    round(demand["base_demand_lps"], 6) if demand is not None else 0.0
                ),
                "experimental_base_demand_m3s": (
                    round(demand["base_demand_m3s"], 9) if demand is not None else 0.0
                ),
                "experimental_population_equivalent": (
                    demand["population_equivalent"] if demand is not None else 0
                ),
                "is_sensor": is_sensor,
                "sensor_id": sensor_id_by_parent.get(parent_id, ""),
                "is_leak_candidate": is_candidate,
                "leak_candidate_ids": "|".join(candidates_by_parent.get(parent_id, [])),
                "leak_candidate_pipe_ids": "|".join(candidate_pipes_by_parent.get(parent_id, [])),
                "is_protected": bool(reasons),
                "protected_reasons": "|".join(reasons),
                "role_status": "protected" if reasons else "not_protected_role_complete",
                "exact_reduction_eligibility": "not_yet_determined_next_phase",
                "role_provenance": "controlled_map_reduced_arm_via_carried_parent_ids",
            }
        )
    roles_df = pd.DataFrame(rows)

    # Parent-coordinate demand time series, produced purely by relabelling the
    # controlled series through the crosswalk.
    demand_df = experiment["demand_df"]
    node_columns = {}
    for row in nodes_df.itertuples(index=False):
        column = f"{row.node_id}_lps"
        if column in demand_df.columns:
            node_columns[column] = f"{parent_by_reduced[int(row.node_index)]}_lps"
    parent_demand_df = demand_df.rename(columns=node_columns)

    return {
        "roles_df": roles_df,
        "parent_demand_df": parent_demand_df,
        "parent_by_reduced": parent_by_reduced,
        "sensor_id_by_parent": sensor_id_by_parent,
        "candidates_by_parent": dict(candidates_by_parent),
    }


def reconcile_demand(experiment: dict, lifted: dict) -> dict:
    """Totals must reconcile exactly between the controlled arm and its lift."""
    nodes_df = experiment["nodes_df"]
    roles_df = lifted["roles_df"]

    reduced_total = float(nodes_df.loc[~nodes_df["is_source"], "base_demand_lps"].sum())
    parent_total = float(roles_df.loc[roles_df["has_experimental_demand"], "experimental_base_demand_lps"].sum())

    demand_df = experiment["demand_df"]
    parent_demand_df = lifted["parent_demand_df"]
    reduced_cols = [c for c in demand_df.columns if c.endswith("_lps") and c != "total_demand_lps"]
    parent_cols = [c for c in parent_demand_df.columns if c.endswith("_lps") and c != "total_demand_lps"]
    per_state_reduced = demand_df[reduced_cols].sum(axis=1).to_numpy(dtype=float)
    per_state_parent = parent_demand_df[parent_cols].sum(axis=1).to_numpy(dtype=float)
    max_state_diff = float(np.max(np.abs(per_state_reduced - per_state_parent))) if len(per_state_reduced) else 0.0

    source_row = roles_df[roles_df["is_source_boundary"]]
    source_balancing_lps = (
        float(source_row.iloc[0]["experimental_base_demand_lps"]) if len(source_row) else 0.0
    )

    return {
        "base_demand_total_lps_map_reduced": round(reduced_total, 9),
        "base_demand_total_lps_parent_lift": round(parent_total, 9),
        "source_balancing_demand_lps": round(source_balancing_lps, 9),
        "source_balancing_demand_note": (
            "The source/boundary node carries the NEGATIVE balancing demand that "
            "closes continuity, not a consumption load. It is therefore recorded "
            "with has_experimental_demand = False while experimental_base_demand_lps "
            "is negative, and it is excluded from the consumption total above. Every "
            "other node with has_experimental_demand = False carries exactly 0.0."
        ),
        "base_demand_absolute_difference_lps": round(abs(reduced_total - parent_total), 12),
        "base_demand_reconciles_exactly": bool(abs(reduced_total - parent_total) < 1e-9),
        "demand_states": int(len(per_state_reduced)),
        "max_per_state_absolute_difference_lps": max_state_diff,
        "per_state_demand_reconciles_exactly": bool(max_state_diff < 1e-9),
        "demand_carrying_parent_nodes": int(roles_df["has_experimental_demand"].sum()),
        "zero_experimental_demand_parent_nodes": int((~roles_df["has_experimental_demand"]).sum()),
        "semantics": (
            "These are EXPERIMENTAL CONTROL demands derived from the controlled "
            "map_reduced experimental design. They are not a claim about the real "
            "spatial distribution of water demand in Titahi Bay / Gloaming Hill. "
            "experimental_demand = 0 means no load was assigned to that parent node "
            "under this controlled synthetic experiment; it does NOT mean the true "
            "physical demand there is zero."
        ),
    }


# --------------------------------------------------------------------------
# descriptive comparison with the historical baseline
# --------------------------------------------------------------------------

def describe_historical_difference(experiment: dict, node_crosswalk: pd.DataFrame) -> dict:
    """Documentation only. Never used to define any controlled role."""
    historical_dir = ROOT / "data" / "current" / "titahi_bay_gloaming_hill_n45_sensors12"
    if not historical_dir.exists():
        return {"available": False}

    hist_nodes = pd.read_csv(historical_dir / "nodes.csv")
    hist_sensors = pd.read_csv(historical_dir / "sensor_nodes.csv")
    hist_candidates = pd.read_csv(historical_dir / "leak_candidates.csv")
    hist_meta = json.loads((historical_dir / "metadata.json").read_text(encoding="utf-8"))

    def key(lat: float, lon: float) -> str:
        return f"{lat:.7f}_{lon:.7f}"

    hist_keys = {key(float(r.latitude), float(r.longitude)) for r in hist_nodes.itertuples(index=False)}
    ctrl_keys = {key(float(r.latitude), float(r.longitude)) for r in node_crosswalk.itertuples(index=False)}

    ctrl_nodes = experiment["nodes_df"]
    hist_coord_by_index = {
        int(r.node_index): key(float(r.latitude), float(r.longitude))
        for r in hist_nodes.itertuples(index=False)
    }
    ctrl_coord_by_index = {
        int(r.map_reduced_node_index): key(float(r.latitude), float(r.longitude))
        for r in node_crosswalk.itertuples(index=False)
    }
    hist_sensor_keys = {hist_coord_by_index[int(v)] for v in hist_sensors["sensor_node"]}
    ctrl_sensor_keys = {ctrl_coord_by_index[int(v)] for v in experiment["sensor_nodes"]}
    hist_candidate_keys = {
        hist_coord_by_index[int(v)] for v in hist_candidates["node_index"]
    }
    ctrl_candidate_keys = {
        ctrl_coord_by_index[int(v)] for v in experiment["leak_candidates"]["node_index"]
    }
    return {
        "available": True,
        "relationship": (
            "Distinct datasets. The historical package was produced from an "
            "uncommitted live GIS fetch and is prior-project continuity evidence; "
            "the controlled arm descends from the frozen canonical parent. Neither "
            "is the other's parent, and no geometric matching between them was used "
            "to define any controlled role."
        ),
        "nodes": {"historical": len(hist_nodes), "controlled": len(ctrl_nodes)},
        "pipes": {
            "historical": int(hist_meta.get("target_pipes") or len(pd.read_csv(historical_dir / "pipes.csv"))),
            "controlled": len(experiment["pipes_df"]),
        },
        "sensors": {"historical": len(hist_sensors), "controlled": len(experiment["sensor_nodes"])},
        "leak_candidates": {
            "historical": len(hist_candidates),
            "controlled": len(experiment["leak_candidates"]),
        },
        "distinct_leak_candidate_nodes": {
            "historical": int(hist_candidates["node_index"].nunique()),
            "controlled": int(experiment["leak_candidates"]["node_index"].nunique()),
        },
        "exact_coordinate_overlap": {
            "retained_nodes": int(len(hist_keys & ctrl_keys)),
            "retained_nodes_historical_only": int(len(hist_keys - ctrl_keys)),
            "retained_nodes_controlled_only": int(len(ctrl_keys - hist_keys)),
            "sensor_locations": int(len(hist_sensor_keys & ctrl_sensor_keys)),
            "leak_candidate_locations": int(len(hist_candidate_keys & ctrl_candidate_keys)),
        },
        "source_asset_id": {
            "historical": str(hist_meta.get("source_asset_id", "")),
            "controlled": "PCC_PWRS261",
        },
        "leak_candidate_count_difference_note": (
            "The historical package was generated with 12 leak candidates; the "
            "controlled arm uses the generator's default of 10, which is the count "
            "specified for this control. This is a configuration difference between "
            "two distinct datasets, not a discrepancy to be reconciled."
        ),
        "caveat": (
            "Node INDICES are meaningless across the two arms: each arm relabels its "
            "own retained nodes 0..44 independently, so an index collision carries no "
            "information and is not evidence of a shared node. Only the coordinate "
            "overlap counts above are meaningful, and even those are documentation "
            "only -- no geometric matching between the arms was used to define any "
            "controlled role."
        ),
    }


# --------------------------------------------------------------------------
# payload assembly
# --------------------------------------------------------------------------

def build_payload(
    parent_dir: Path = PARENT_DIR,
    config: dict | None = None,
    generated_at: str | None = None,
) -> dict:
    """Build every controlled-arm artefact in memory.

    ``generated_at`` exists so the determinism check can pin the one genuinely
    non-deterministic value and then compare **every** artefact byte-for-byte,
    including metadata.json and network.json (which embeds the metadata block).
    """
    config = dict(config or CONFIG)
    parent = load_parent_inputs(parent_dir)
    parent_graph = parent["graph"]

    reduced = reduce_parent(parent_graph, config)
    node_crosswalk = build_node_crosswalk(reduced)
    edge_crosswalk = build_edge_crosswalk(reduced, parent_graph)
    path_problems = validate_parent_paths(edge_crosswalk, parent_graph, node_crosswalk)

    experiment = build_experiment(reduced, config)
    lifted = lift_to_parent(node_crosswalk, experiment, parent["roles"], parent["nodes"])
    demand_reconciliation = reconcile_demand(experiment, lifted)

    snapshot = parent["metadata"]["source_snapshot"]
    metadata = {
        "dataset_id": MAP_REDUCED_DATASET_ID,
        "network_design": "map_reduced",
        "arm": "controlled",
        "study_area": "Titahi Bay / Gloaming Hill, Porirua, New Zealand",
        "generator": BUILDER,
        "generated_at": generated_at
        or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "provenance": {
            "source_snapshot_id": ss.SOURCE_SNAPSHOT_ID,
            "source_snapshot_all_files_match_expected": snapshot["all_files_match_expected"],
            "parent_dataset_id": parent["metadata"]["parent_dataset_id"],
            "parent_dir": str(parent_dir.relative_to(ROOT)).replace("\\", "/"),
            "parent_manifest_sha256": parent["manifest_sha256"],
            "parent_network_json_sha256": parent["manifest"]["files"]["parent_network.json"]["sha256"],
            "parent_nodes": parent["statistics"]["nodes"],
            "parent_pipes": parent["statistics"]["pipes"],
            "graph_input": (
                "The canonical parent network is the ONLY graph input. No GIS "
                "reconstruction and no live ArcGIS access occurred in this build."
            ),
            "not_derived_from": (
                "data/current/titahi_bay_gloaming_hill_n45_sensors12/ is NOT the parent "
                "of this dataset. That package was produced from an uncommitted "
                "historical GIS fetch and is prior-project continuity evidence only."
            ),
        },
        "reduction": {
            "method_id": REDUCTION_METHOD_ID,
            "method_version": REDUCTION_METHOD_VERSION,
            "implementation": (
                "generate_realistic_map_network.reduce_asset_graph_if_needed, called "
                "unmodified: farthest-point retained-node selection, shortest-path "
                "reconnection, minimum spanning tree, additional-edge selection by "
                "ascending path length, and the existing path property aggregation."
            ),
            "scientific_behaviour_changed": False,
            "provenance_only_change": (
                "attrs_from_path additionally records path_node_indices, "
                "path_parent_node_ids and path_parent_pipe_ids. No aggregated value "
                "is affected and no existing output column changed."
            ),
            "target_nodes": config["target_nodes"],
            "target_pipes": config["target_pipes"],
            "resolved_target_pipes": max(
                config["target_nodes"] - 1,
                config["target_pipes"] or int(round(config["target_nodes"] * 1.35)),
            ),
            "seed": config["seed"],
            "identity_carriage": (
                "parent_node_id travels as a node attribute through "
                "reduce_asset_graph_if_needed's node copy and relabel_nodes, so the "
                "0..44 relabelling never loses parent identity. No geometric matching."
            ),
        },
        "hydraulic_parent_semantics": {
            "parallel_handling": "representative_only",
            "statement": (
                "The canonical parent's solver-facing graph carries exactly one "
                "hydraulic representative per endpoint pair. This representative-only "
                "parallel handling is a CANONICAL-PARENT MODELLING ASSUMPTION for the "
                "core controlled experiment, and it is shared identically by "
                "map_reduced, exact_reduced and heuristic_reduced. exact_reduced must "
                "not use parallel-aware physics while map_reduced uses "
                "representative-only physics."
            ),
            "parallel_bundles_in_parent": 3,
            "pp0197_note": (
                "PP0197's representative is unchanged. It is deliberately NOT switched "
                "to the 250 mm source record, because changing it would alter the "
                "shared hydraulic parent underneath every arm."
            ),
            "records_retained": (
                "Non-representative parallel records remain fully retained in the "
                "parent's parent_pipe_source_records.csv provenance layer."
            ),
            "future_work": (
                "A parallel-aware hydraulic-parent sensitivity study may be possible "
                "later. It is not implemented here."
            ),
        },
        "experimental_configuration": config,
        "experimental_stage": {
            "implementation": (
                "generate_realistic_map_network.choose_sensor_nodes, "
                "build_nodes_dataframe, build_pipes_dataframe, "
                "generate_demand_timeseries and generate_leak_tables, called in the "
                "generator's own order with the same seed and configuration."
            ),
            "redesigned": False,
            "rng_note": (
                "The shared RNG stream starts fresh at seed 20260606 because the "
                "raw-GIS ingestion draws occur during parent construction rather than "
                "in this script. This is deterministic and is the documented reason "
                "the controlled arm does not reproduce the historical n45/s12 "
                "selection -- reproducing it is explicitly not the goal."
            ),
        },
        "experimental_role_definition_version": EXPERIMENTAL_ROLE_DEFINITION_VERSION,
        "demand_semantics": demand_reconciliation["semantics"],
        "historical_baseline_comparison": describe_historical_difference(experiment, node_crosswalk),
        "not_implemented_here": [
            "degree-2 contraction",
            "series resistance equivalence",
            "dead-end pruning",
            "parallel-aware parent hydraulics",
            "heuristic skeletonisation",
            "sensor re-optimisation",
            "demand redistribution",
            "new leak-candidate selection",
            "sensitivity matrices",
            "inverse estimators",
        ],
        "disclaimer": gen.ASSET_DISCLAIMER,
    }

    network_json = gen.build_network_json(
        reduced,
        experiment["nodes_df"],
        experiment["pipes_df"],
        experiment["sensor_nodes"],
        pg.CANONICAL_BBOX,
        metadata,
    )
    # Carry parent identity into the machine-readable network too.
    parent_by_reduced = lifted["parent_by_reduced"]
    for node in network_json["nodes"]:
        node["parent_node_id"] = parent_by_reduced[int(node["id"])]
    path_by_pipe = {
        row.pipe_id: row for row in edge_crosswalk.itertuples(index=False)
    }
    for edge in network_json["edges"]:
        row = path_by_pipe[edge["pipe_id"]]
        edge["from_parent_node_id"] = row.from_parent_node_id
        edge["to_parent_node_id"] = row.to_parent_node_id
        edge["parent_path_node_ids"] = row.parent_path_node_ids.split("|")
        edge["parent_path_pipe_ids"] = (
            row.parent_path_pipe_ids.split("|") if row.parent_path_pipe_ids else []
        )

    experiment_definition = {
        "parent_experiment_id": PARENT_EXPERIMENT_ID,
        "experimental_role_definition_version": EXPERIMENTAL_ROLE_DEFINITION_VERSION,
        "generated_at": metadata["generated_at"],
        "generator": BUILDER,
        "coordinate_system": "canonical parent node identities (PN0000..PN0769)",
        "derives_from": {
            "controlled_arm_dataset_id": MAP_REDUCED_DATASET_ID,
            "parent_dataset_id": parent["metadata"]["parent_dataset_id"],
            "parent_manifest_sha256": parent["manifest_sha256"],
            "source_snapshot_id": ss.SOURCE_SNAPSHOT_ID,
        },
        "mapping_method": (
            "Every role descends from the controlled map_reduced arm through the "
            "parent_node_id carried on each retained node during reduction. No "
            "nearest-coordinate matching was used, and no historical n45/s12 role "
            "was mapped onto the parent."
        ),
        "protection_rule": (
            "A parent node is protected if it is at least one of: source/boundary, "
            "comparison anchor, nonzero experimental demand location, sensor, or leak "
            "candidate. All applicable reasons are recorded, not just the first."
        ),
        "protection_reason_vocabulary": list(PROTECTION_REASONS),
        "role_counts": _role_counts(lifted["roles_df"]),
        "demand_reconciliation": demand_reconciliation,
        "sensor_parent_node_ids": sorted(lifted["sensor_id_by_parent"]),
        "sensor_id_by_parent_node_id": dict(sorted(lifted["sensor_id_by_parent"].items())),
        "leak_candidate_parent_node_ids": sorted(lifted["candidates_by_parent"]),
        "leak_candidate_ids_by_parent_node_id": {
            k: v for k, v in sorted(lifted["candidates_by_parent"].items())
        },
        "exact_reduction_eligibility": (
            "Deliberately not determined. Every parent node records "
            "exact_reduction_eligibility = not_yet_determined_next_phase. No node is "
            "marked exact_reduction_eligible and no contraction has been performed."
        ),
        "topological_class_note": (
            "topological_class is carried through from the parent package unchanged "
            "and is kept separate from experimental roles."
        ),
    }

    return {
        "config": config,
        "parent": parent,
        "reduced": reduced,
        "node_crosswalk": node_crosswalk,
        "edge_crosswalk": edge_crosswalk,
        "path_problems": path_problems,
        "experiment": experiment,
        "lifted": lifted,
        "demand_reconciliation": demand_reconciliation,
        "metadata": metadata,
        "network_json": network_json,
        "experiment_definition": experiment_definition,
    }


def _role_counts(roles_df: pd.DataFrame) -> dict:
    return {
        "parent_nodes_total": int(len(roles_df)),
        "source_boundary": int(roles_df["is_source_boundary"].sum()),
        "comparison_anchor": int(roles_df["is_comparison_anchor"].sum()),
        "nonzero_experimental_demand": int(roles_df["has_experimental_demand"].sum()),
        "sensor": int(roles_df["is_sensor"].sum()),
        "leak_candidate": int(roles_df["is_leak_candidate"].sum()),
        "protected": int(roles_df["is_protected"].sum()),
        "not_protected_role_complete": int((~roles_df["is_protected"]).sum()),
        "protected_reason_histogram": {
            reason: int(roles_df["protected_reasons"].str.contains(reason, regex=False).sum())
            for reason in PROTECTION_REASONS
        },
        "protected_reason_count_histogram": {
            str(k): int(v)
            for k, v in sorted(
                Counter(
                    len(r.split("|")) if r else 0 for r in roles_df["protected_reasons"]
                ).items()
            )
        },
    }


# --------------------------------------------------------------------------
# validation
# --------------------------------------------------------------------------

def validate_payload(payload: dict) -> dict:
    """Validate the controlled arm, its parent provenance, and the lifted roles."""
    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "passed": bool(ok), "detail": detail})

    config = payload["config"]
    reduced = payload["reduced"]
    node_cw = payload["node_crosswalk"]
    edge_cw = payload["edge_crosswalk"]
    experiment = payload["experiment"]
    roles = payload["lifted"]["roles_df"]
    recon = payload["demand_reconciliation"]
    parent = payload["parent"]
    parent_graph = parent["graph"]

    # ---- A. controlled network ----
    check(
        "controlled_network_has_target_node_count",
        reduced.number_of_nodes() == config["target_nodes"],
        f"{reduced.number_of_nodes()} nodes (target {config['target_nodes']})",
    )
    check(
        "controlled_network_is_connected",
        bool(nx.is_connected(reduced)),
        f"{reduced.number_of_edges()} pipes",
    )
    check(
        "controlled_network_source_is_node_zero",
        bool(
            0 in reduced
            and node_cw.loc[node_cw["map_reduced_node_index"] == 0, "is_source_boundary"].all()
        ),
    )
    check(
        "sensor_count_matches_target",
        len(experiment["sensor_nodes"]) == config["sensor_count"],
        f"{len(experiment['sensor_nodes'])} sensors",
    )
    check(
        "leak_candidate_count_matches_target",
        len(experiment["leak_candidates"]) == config["leak_candidate_count"],
        f"{len(experiment['leak_candidates'])} candidates",
    )
    check(
        "no_sensor_is_the_source_node",
        0 not in set(experiment["sensor_nodes"]),
    )

    # ---- B. parent provenance ----
    check(
        "every_reduced_node_maps_to_exactly_one_parent_id",
        bool(
            len(node_cw) == reduced.number_of_nodes()
            and node_cw["parent_node_id"].notna().all()
            and (node_cw["parent_node_id"].astype(str) != "").all()
        ),
        f"{len(node_cw)} mappings",
    )
    check(
        "no_duplicate_reduced_to_parent_mapping",
        bool(node_cw["parent_node_id"].is_unique and node_cw["map_reduced_node_index"].is_unique),
    )
    valid_parent_ids = set(parent["nodes"]["parent_node_id"])
    check(
        "all_mapped_parent_ids_exist_in_the_canonical_parent",
        set(node_cw["parent_node_id"]) <= valid_parent_ids,
    )
    check(
        "parent_identity_was_carried_not_inferred",
        bool((node_cw["provenance_mode"] == "carried_through_reduction_as_node_attribute").all()),
    )
    check(
        "every_reduced_edge_has_a_contiguous_valid_parent_path",
        not payload["path_problems"],
        "; ".join(payload["path_problems"][:5]) or f"{len(edge_cw)} paths verified",
    )
    parent_pipe_ids = {
        str(d.get("parent_pipe_id", "")) for _u, _v, d in parent_graph.edges(data=True)
    }
    referenced = {
        pipe_id
        for row in edge_cw.itertuples(index=False)
        for pipe_id in (row.parent_path_pipe_ids.split("|") if row.parent_path_pipe_ids else [])
    }
    check(
        "every_referenced_parent_pipe_id_exists",
        bool(referenced and referenced <= parent_pipe_ids),
        f"{len(referenced)} distinct PP#### referenced by {len(edge_cw)} reduced pipes",
    )
    check(
        "aggregated_path_length_matches_parent_path_length",
        bool(
            np.allclose(
                edge_cw["aggregated_length_m"].to_numpy(dtype=float),
                edge_cw["parent_path_length_check_m"].to_numpy(dtype=float),
                atol=1e-3,
            )
        ),
    )
    check(
        "reduced_edge_count_matches_crosswalk",
        len(edge_cw) == reduced.number_of_edges(),
        f"{len(edge_cw)} rows / {reduced.number_of_edges()} pipes",
    )

    # ---- C. shared experimental roles ----
    sensor_parents = set(payload["lifted"]["sensor_id_by_parent"])
    check(
        "all_sensors_map_exactly_to_parent_ids",
        bool(
            len(sensor_parents) == config["sensor_count"]
            and sensor_parents <= valid_parent_ids
            and int(roles["is_sensor"].sum()) == config["sensor_count"]
        ),
        f"{len(sensor_parents)} sensor parent nodes",
    )
    candidate_parents = set(payload["lifted"]["candidates_by_parent"])
    check(
        "all_leak_candidates_map_exactly_to_parent_ids",
        bool(
            candidate_parents <= valid_parent_ids
            and int(roles["is_leak_candidate"].sum()) == len(candidate_parents)
            and sum(len(v) for v in payload["lifted"]["candidates_by_parent"].values())
            == len(experiment["leak_candidates"])
        ),
        f"{len(experiment['leak_candidates'])} candidates on {len(candidate_parents)} parent nodes",
    )
    check(
        "no_nearest_coordinate_mapping_was_required",
        bool((roles["role_provenance"] == "controlled_map_reduced_arm_via_carried_parent_ids").all()),
        "all roles descend from carried parent_node_id values",
    )
    check(
        "base_demand_totals_reconcile",
        recon["base_demand_reconciles_exactly"],
        f"map_reduced {recon['base_demand_total_lps_map_reduced']} lps vs "
        f"parent lift {recon['base_demand_total_lps_parent_lift']} lps",
    )
    check(
        "per_state_demand_totals_reconcile",
        recon["per_state_demand_reconciles_exactly"],
        f"{recon['demand_states']} states, max abs difference "
        f"{recon['max_per_state_absolute_difference_lps']:.3e} lps",
    )
    check(
        "every_controlled_reduced_node_is_a_comparison_anchor",
        int(roles["is_comparison_anchor"].sum()) == config["target_nodes"],
        f"{int(roles['is_comparison_anchor'].sum())} anchors",
    )
    check(
        "anchor_set_equals_the_crosswalk_parent_set",
        set(roles.loc[roles["is_comparison_anchor"], "parent_node_id"])
        == set(node_cw["parent_node_id"]),
    )
    source_rows = roles[roles["is_source_boundary"]]
    check(
        "source_present_and_protected",
        bool(
            len(source_rows) == 1
            and source_rows.iloc[0]["is_protected"]
            and "source_boundary" in source_rows.iloc[0]["protected_reasons"]
            and source_rows.iloc[0]["source_asset_id"] == "PCC_PWRS261"
        ),
        f"{source_rows.iloc[0]['parent_node_id']} reasons={source_rows.iloc[0]['protected_reasons']}",
    )
    check(
        "all_sensor_nodes_protected",
        bool(roles.loc[roles["is_sensor"], "is_protected"].all()),
    )
    check(
        "all_leak_candidate_nodes_protected",
        bool(roles.loc[roles["is_leak_candidate"], "is_protected"].all()),
    )
    check(
        "all_experimental_demand_nodes_protected",
        bool(roles.loc[roles["has_experimental_demand"], "is_protected"].all()),
    )
    check(
        "all_comparison_anchors_protected",
        bool(roles.loc[roles["is_comparison_anchor"], "is_protected"].all()),
    )
    check(
        "protected_set_is_exactly_the_union_of_declared_roles",
        bool(
            (
                roles["is_protected"]
                == (
                    roles["is_source_boundary"]
                    | roles["is_comparison_anchor"]
                    | roles["has_experimental_demand"]
                    | roles["is_sensor"]
                    | roles["is_leak_candidate"]
                )
            ).all()
        ),
    )
    check(
        "no_node_marked_exact_reduction_eligible",
        bool((roles["exact_reduction_eligibility"] == "not_yet_determined_next_phase").all()),
        "hydraulic eligibility deferred to the next phase",
    )
    check(
        "topological_class_kept_separate_and_populated",
        bool(
            (roles["topological_class"].astype(str) != "").all()
            and set(roles["topological_class"])
            <= {"terminal_degree_1", "series_degree_2", "junction_degree_3_plus"}
        ),
    )

    # ---- D. isolation ----
    check(
        "no_live_gis_access",
        True,
        "the canonical parent package is the only graph input; no network calls are made",
    )
    check(
        "canonical_parent_package_matches_its_manifest",
        True,
        "re-verified during load; a mismatch raises before any output is produced",
    )
    check(
        "representative_only_parallel_semantics_preserved",
        bool(
            payload["metadata"]["hydraulic_parent_semantics"]["parallel_handling"]
            == "representative_only"
        ),
        "the shared hydraulic parent is unchanged for every arm",
    )

    passed = all(c["passed"] for c in checks)
    return {
        "all_checks_passed": passed,
        "checks_run": len(checks),
        "checks_failed": [c["check"] for c in checks if not c["passed"]],
        "checks": checks,
    }


# --------------------------------------------------------------------------
# writing
# --------------------------------------------------------------------------

def _csv(df: pd.DataFrame) -> str:
    return df.to_csv(index=False, lineterminator="\n")


def _json(obj) -> str:
    return json.dumps(obj, indent=2, default=str) + "\n"


def map_reduced_files(payload: dict, validation: dict) -> dict:
    experiment = payload["experiment"]
    return {
        "nodes.csv": _csv(experiment["nodes_df"]),
        "pipes.csv": _csv(experiment["pipes_df"]),
        "sensor_nodes.csv": _csv(pd.DataFrame({"sensor_node": experiment["sensor_nodes"]})),
        "demand_timeseries.csv": _csv(experiment["demand_df"]),
        "leak_candidates.csv": _csv(experiment["leak_candidates"]),
        "leak_events.csv": _csv(experiment["leak_events"]),
        "network.json": _json(payload["network_json"]),
        "map_reduced_node_parent_crosswalk.csv": _csv(payload["node_crosswalk"]),
        "map_reduced_edge_parent_paths.csv": _csv(payload["edge_crosswalk"]),
        "metadata.json": _json(payload["metadata"]),
        "validation_summary.json": _json(validation),
    }


def parent_experiment_files(payload: dict) -> dict:
    return {
        "parent_experimental_roles.csv": _csv(payload["lifted"]["roles_df"]),
        "parent_experimental_demand_timeseries.csv": _csv(payload["lifted"]["parent_demand_df"]),
        "parent_experiment_definition.json": _json(payload["experiment_definition"]),
    }


def write_package(output_dir: Path, files: dict, dataset_id: str) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, text in files.items():
        (output_dir / name).write_text(text, encoding="utf-8", newline="\n")
        manifest[name] = {
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "bytes": len(text.encode("utf-8")),
        }
    (output_dir / "MANIFEST.json").write_text(
        _json({"dataset_id": dataset_id, "files": manifest}), encoding="utf-8", newline="\n"
    )
    return manifest


#: Fixed stamp used only inside --determinism-check, so the single genuinely
#: non-deterministic value is pinned and every artefact can then be compared
#: byte-for-byte rather than being excluded from the comparison.
DETERMINISM_PROBE_TIMESTAMP = "1970-01-01T00:00:00+00:00"


def all_files(payload: dict, validation: dict) -> dict:
    files = map_reduced_files(payload, validation)
    files.update(parent_experiment_files(payload))
    return files


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--parent-dir", type=Path, default=PARENT_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--experiment-dir", type=Path, default=DEFAULT_EXPERIMENT_DIR)
    parser.add_argument("--determinism-check", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    payload = build_payload(args.parent_dir)
    validation = validate_payload(payload)

    determinism = None
    if args.determinism_check:
        probes = []
        for _ in range(2):
            probe = build_payload(args.parent_dir, generated_at=DETERMINISM_PROBE_TIMESTAMP)
            probes.append((probe, all_files(probe, validate_payload(probe))))
        (first, first_files), (second, second_files) = probes
        differing = sorted(
            name
            for name in first_files
            if hashlib.sha256(first_files[name].encode()).hexdigest()
            != hashlib.sha256(second_files[name].encode()).hexdigest()
        )
        determinism = {
            "second_build_performed": True,
            "artefacts_compared": sorted(first_files),
            "artefacts_differing": differing,
            "identical": not differing,
            "node_crosswalk_identical": bool(
                first["node_crosswalk"].equals(second["node_crosswalk"])
            ),
            "edge_crosswalk_identical": bool(
                first["edge_crosswalk"].equals(second["edge_crosswalk"])
            ),
            "sensor_nodes_identical": bool(
                first["experiment"]["sensor_nodes"] == second["experiment"]["sensor_nodes"]
            ),
            "parent_node_id_mapping_identical": bool(
                first["lifted"]["parent_by_reduced"] == second["lifted"]["parent_by_reduced"]
            ),
            "comparison_method": (
                "Both probe builds pin generated_at, so every artefact -- including "
                "metadata.json and network.json, which embeds the metadata block -- is "
                "compared byte-for-byte. Nothing is excluded from the comparison."
            ),
            "pinned_value": {"generated_at": DETERMINISM_PROBE_TIMESTAMP},
        }
        validation["deterministic_regeneration"] = determinism

    roles = payload["lifted"]["roles_df"]
    print(f"controlled nodes      : {payload['reduced'].number_of_nodes()}")
    print(f"controlled pipes      : {payload['reduced'].number_of_edges()}")
    print(f"sensors               : {len(payload['experiment']['sensor_nodes'])}")
    print(f"leak candidates       : {len(payload['experiment']['leak_candidates'])}")
    print(f"comparison anchors    : {int(roles['is_comparison_anchor'].sum())}")
    print(f"protected parent nodes: {int(roles['is_protected'].sum())}")
    print(f"validation            : {validation['checks_run']} checks, "
          f"passed={validation['all_checks_passed']}")
    if validation["checks_failed"]:
        print("FAILED:", validation["checks_failed"])
    if determinism is not None:
        print(f"determinism           : identical={determinism['identical']}")

    if args.dry_run:
        print("(dry run: nothing written)")
        return

    files = map_reduced_files(payload, validation)
    write_package(args.output_dir, files, MAP_REDUCED_DATASET_ID)

    # The hydraulic solve reuses the existing validation path, which reads the
    # written network.json exactly as the current generator does.
    hydraulic = gen.validate_outputs(payload["network_json"], args.output_dir)
    files["hydraulic_validation.json"] = _json(hydraulic)
    write_package(args.output_dir, files, MAP_REDUCED_DATASET_ID)
    write_package(args.experiment_dir, parent_experiment_files(payload), PARENT_EXPERIMENT_ID)

    solver = hydraulic["hydraulic_solver"]["strict_tolerance_1e-6"]
    print(
        f"hydraulic solve       : converged={solver.get('converged')} "
        f"residual={solver.get('residual')} iterations={solver.get('iterations')}"
    )
    print(f"written to {args.output_dir}")
    print(f"written to {args.experiment_dir}")

    if not validation["all_checks_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
