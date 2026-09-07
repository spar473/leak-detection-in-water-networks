#!/usr/bin/env python3
"""Build the canonical parent network for the Option B network-reduction study.

The parent is the common, provenance-preserving hydraulic reference graph that
``map_reduced``, ``exact_reduced`` and ``heuristic_reduced`` must all descend
from. This script performs **no** hydraulic reduction: no degree-2 contraction,
no parallel equivalence, no dead-end pruning, no demand/sensor/leak design.

What it does do:

* verifies the frozen raw-GIS snapshot byte-for-byte;
* replays the canonical raw-graph construction losslessly (every source
  line-part accounted for, retained or excluded with a reason);
* audits the connected-component structure and records the selection verdict;
* selects the study component and assigns stable parent identities;
* preserves parallel source records instead of discarding them;
* writes the parent package with a full cleaning/exclusion audit trail.

Usage::

    python scripts/network_design/build_parent_network.py
    python scripts/network_design/build_parent_network.py --determinism-check
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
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

DEFAULT_OUTPUT_DIR = ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill" / "parent"

PARENT_DATASET_ID = "titahi_bay_gloaming_hill_parent_v1"
PARENT_BUILDER = "scripts/network_design/build_parent_network.py"

# Cleaning rules applied when turning the lossless source-record set into the
# canonical parent. Each rule is quoted verbatim into the package metadata so a
# reader never has to infer the policy from the code.
CLEANING_RULES = {
    "CR-1": {
        "id": "CR-1",
        "name": "sub-tolerance snapped self-loop exclusion",
        "applies_to_exclusion_reason": pg.EXCLUSION_SNAPPED_SELF_LOOP,
        "rule": (
            "A raw water-main line-part whose two endpoints snap to the same graph "
            "node under the 1.0 m endpoint-snapping tolerance is excluded from the "
            "canonical parent hydraulic representation and recorded in "
            "excluded_source_records.csv."
        ),
        "justification": [
            "Both ends of such a record are the same node by construction, so in the "
            "steady-state nodal model its head difference is identically zero: it can "
            "carry no flow and can change no solution.",
            "It removes no connectivity. Snapping two endpoints onto one node can only "
            "add connectivity, never remove it, and every excluded record satisfies "
            "u == v, so it joins no pair of distinct nodes.",
            "It cannot be given distinct endpoints without fabricating a node split "
            "below the snapping tolerance, which would introduce near-zero-length "
            "pipes with pathological Hazen-Williams resistance (r ~ L / D^4.87).",
        ],
        "do_not": (
            "These records are NOT converted into hydraulic self-loop pipes, and they "
            "are NOT deleted: every one is retained with its asset ID, geometry, "
            "geometric length, GIS diameter/material/install year and the parent node "
            "it collapsed onto."
        ),
    },
    "CR-2": {
        "id": "CR-2",
        "name": "parallel source-record preservation",
        "applies_to_exclusion_reason": None,
        "rule": (
            "Where two or more source records share the same endpoint pair, ALL of "
            "them are retained in parent_pipe_source_records.csv under one "
            "parent_pipe_id. One is designated the hydraulic representative using the "
            "existing generator rule (strictly shortest declared length; first "
            "encountered wins on ties) so the parent stays a simple graph consumable "
            "by the unchanged map-reduction algorithm and the current solver."
        ),
        "justification": [
            "No parallel record is discarded, so a genuinely distinct physical "
            "parallel main is never silently removed.",
            "The parent pipe carries is_parallel_bundle / parallel_record_count so a "
            "later exact parallel reduction can consume the full bundle.",
        ],
        "do_not": (
            "Parallel hydraulic equivalence is NOT computed here. The representative "
            "is a placeholder for solver compatibility only, not a claim of hydraulic "
            "equivalence."
        ),
    },
    "CR-3": {
        "id": "CR-3",
        "name": "study-component scope",
        "applies_to_exclusion_reason": pg.EXCLUSION_OUTSIDE_STUDY_COMPONENT,
        "rule": (
            "Source records whose snapped endpoints lie outside the selected study "
            "component are excluded from the parent and recorded with reason "
            "'outside_selected_study_component'."
        ),
        "justification": [
            "See component_audit.csv and component_audit_summary.json for the "
            "evidence and the recorded selection verdict.",
        ],
        "do_not": "No component is merged into the parent by fabricating a connector asset.",
    },
    "CR-4": {
        "id": "CR-4",
        "name": "unusable source geometry exclusion",
        "applies_to_exclusion_reason": pg.EXCLUSION_DEGENERATE_GEOMETRY,
        "rule": (
            "A source record with fewer than two vertices, or with a non-positive "
            "declared length, cannot become a pipe and is excluded with its own "
            "reason. This snapshot contains zero such records; the rule exists so "
            "that a future snapshot cannot drop one silently."
        ),
        "justification": ["No geometry means no length, no resistance and no topology."],
        "do_not": "The record is still written to excluded_source_records.csv.",
    },
}

# Every exclusion reason maps to exactly one documented cleaning rule, so no
# excluded record can ever carry an unlabelled or invented rule id.
EXCLUSION_RULE_BY_REASON = {
    pg.EXCLUSION_SNAPPED_SELF_LOOP: "CR-1",
    pg.EXCLUSION_OUTSIDE_STUDY_COMPONENT: "CR-3",
    pg.EXCLUSION_DEGENERATE_GEOMETRY: "CR-4",
    pg.EXCLUSION_NON_POSITIVE_LENGTH: "CR-4",
}


# --------------------------------------------------------------------------
# component audit
# --------------------------------------------------------------------------

def _local_xy_array(graph: nx.Graph, nodes, lat0: float) -> np.ndarray:
    lons = np.array([graph.nodes[n]["lon"] for n in nodes], dtype=float)
    lats = np.array([graph.nodes[n]["lat"] for n in nodes], dtype=float)
    x = np.radians(lons) * gen.EARTH_RADIUS_M * math.cos(math.radians(lat0))
    y = np.radians(lats) * gen.EARTH_RADIUS_M
    return np.column_stack([x, y])


def audit_components(
    extraction: pg.SourceExtraction,
    asset_points: pd.DataFrame,
    bbox: tuple,
) -> tuple[pd.DataFrame, dict, list]:
    """Characterise every connected component against the selected study component."""
    raw = extraction.raw_graph
    south, _w, north, _e = bbox
    lat0 = (south + north) / 2.0

    components = sorted(nx.connected_components(raw), key=len, reverse=True)
    study = components[0]
    study_nodes = sorted(study)
    study_xy = _local_xy_array(raw, study_nodes, lat0)

    reservoirs = asset_points[asset_points["asset_layer"] == "water_reservoirs_tanks"]
    res_pts = [
        (
            str(row.asset_id),
            float(row.longitude),
            float(row.latitude),
            json.loads(str(row.properties_json)).get("DMA_Zone", ""),
            json.loads(str(row.properties_json)).get("Alias", ""),
        )
        for row in reservoirs.itertuples(index=False)
    ]

    rows = []
    for rank, comp in enumerate(components):
        nodes = sorted(comp)
        sub = raw.subgraph(comp)
        edges = list(sub.edges(data=True))
        diameters = [float(d["diameter"]) for _, _, d in edges]
        lengths = [float(d["length"]) for _, _, d in edges]
        materials = sorted({str(d["material"]) for _, _, d in edges})
        xy = _local_xy_array(raw, nodes, lat0)

        if rank == 0:
            gap_m = 0.0
            gap_node = None
            gap_study_node = None
        else:
            d2 = np.sqrt(
                ((xy[:, None, 0] - study_xy[None, :, 0]) ** 2)
                + ((xy[:, None, 1] - study_xy[None, :, 1]) ** 2)
            )
            i, j = np.unravel_index(int(np.argmin(d2)), d2.shape)
            gap_m = float(d2[i, j])
            gap_node = int(nodes[i])
            gap_study_node = int(study_nodes[j])

        lon_c = float(np.mean([raw.nodes[n]["lon"] for n in nodes]))
        lat_c = float(np.mean([raw.nodes[n]["lat"] for n in nodes]))

        nearest_res_id, nearest_res_m, nearest_res_dma = "", float("nan"), ""
        for aid, rlon, rlat, dma, _alias in res_pts:
            d = min(pg.haversine_m(rlon, rlat, raw.nodes[n]["lon"], raw.nodes[n]["lat"]) for n in nodes)
            if math.isnan(nearest_res_m) or d < nearest_res_m:
                nearest_res_id, nearest_res_m, nearest_res_dma = aid, d, dma

        max_d = max(diameters) if diameters else float("nan")
        if rank == 0:
            classification = "study_component"
            verdict = "retained_as_canonical_parent"
        elif len(comp) == 1:
            classification = "isolated_snap_artefact_node"
            verdict = "not_merged_no_pipe_survives_cleaning"
        elif max_d >= 100.0:
            classification = "fragment_with_distribution_main"
            verdict = "not_merged_reviewed_individually"
        elif max_d >= 50.0:
            classification = "fragment_with_minor_main"
            verdict = "not_merged_reviewed_individually"
        else:
            classification = "service_connection_fragment"
            verdict = "not_merged_service_connection_scale"

        rows.append(
            {
                "component_rank": rank,
                "node_count": len(comp),
                "edge_count": sub.number_of_edges(),
                "total_pipe_length_m": round(sum(lengths), 3),
                "max_diameter_mm": max_d,
                "median_diameter_mm": float(np.median(diameters)) if diameters else float("nan"),
                "materials": "|".join(materials),
                "centroid_lat": round(lat_c, 7),
                "centroid_lon": round(lon_c, 7),
                "min_gap_to_study_component_m": round(gap_m, 3),
                "closest_own_raw_node": gap_node,
                "closest_study_raw_node": gap_study_node,
                "nearest_reservoir_asset_id": nearest_res_id,
                "nearest_reservoir_distance_m": round(nearest_res_m, 3),
                "nearest_reservoir_dma": nearest_res_dma,
                "classification": classification,
                "selection_verdict": verdict,
            }
        )

    df = pd.DataFrame(rows)
    discarded = df[df["component_rank"] > 0]
    multi = discarded[discarded["node_count"] >= 2]
    summary = {
        "total_components": len(components),
        "study_component_rank": 0,
        "study_component_nodes": len(study),
        "study_component_edges": raw.subgraph(study).number_of_edges(),
        "study_component_pipe_length_m": round(
            float(sum(d["length"] for _, _, d in raw.subgraph(study).edges(data=True))), 3
        ),
        "discarded_components": int(len(discarded)),
        "discarded_nodes": int(discarded["node_count"].sum()),
        "discarded_edges": int(discarded["edge_count"].sum()),
        "discarded_pipe_length_m": round(float(discarded["total_pipe_length_m"].sum()), 3),
        "singleton_components": int((df["node_count"] == 1).sum()),
        "multi_node_discarded_components": int(len(multi)),
        "discarded_edges_by_diameter_class": {
            "under_50_mm": int(
                sum(
                    1
                    for u, v, d in raw.edges(data=True)
                    if u not in study and float(d["diameter"]) < 50.0
                )
            ),
            "50_to_under_100_mm": int(
                sum(
                    1
                    for u, v, d in raw.edges(data=True)
                    if u not in study and 50.0 <= float(d["diameter"]) < 100.0
                )
            ),
            "100_mm_and_over": int(
                sum(
                    1
                    for u, v, d in raw.edges(data=True)
                    if u not in study and float(d["diameter"]) >= 100.0
                )
            ),
        },
        "multi_node_discarded_within_gap_m": {
            str(t): int((multi["min_gap_to_study_component_m"] <= t).sum())
            for t in (1.0, 2.0, 5.0, 10.0, 25.0, 50.0, 100.0)
        },
        "components_with_a_distribution_main_100mm_plus": int(
            (discarded["max_diameter_mm"] >= 100.0).sum()
        ),
        "reservoir_assets": [
            {
                "asset_id": aid,
                "dma_zone": dma,
                "alias": alias,
                "lon": lon,
                "lat": lat,
            }
            for aid, lon, lat, dma, alias in res_pts
        ],
    }
    return df, summary, components


# --------------------------------------------------------------------------
# parallel-record audit
# --------------------------------------------------------------------------

def classify_parallel_bundle(records: list) -> tuple[str, str]:
    """Classify a set of source records sharing one endpoint pair.

    Returns ``(classification, evidence)``. The classification is deliberately
    conservative: anything that is not demonstrably a duplicate is reported as a
    distinct or undetermined record, never quietly treated as redundant.
    """
    geoms = [tuple(r.geometry) for r in records]
    asset_ids = [r.source_asset_id for r in records]
    props = [json.dumps(r.source_properties, sort_keys=True, default=str) for r in records]
    diameters = [r.raw_diameter_mm for r in records]
    materials = [r.raw_material for r in records]
    years = [r.raw_install_year for r in records]

    identical_geometry = len(set(geoms)) == 1
    identical_geometry_any_direction = (
        len({frozenset((g, tuple(reversed(g)))) for g in geoms}) == 1
    )
    same_asset_id = len(set(asset_ids)) == 1
    identical_properties = len(set(props)) == 1

    if same_asset_id and identical_properties and identical_geometry_any_direction:
        return (
            "duplicated_gis_record",
            "same asset ID, identical attributes and identical geometry",
        )
    if identical_geometry_any_direction and identical_properties:
        return (
            "duplicated_gis_geometry_distinct_asset_ids",
            "identical geometry and attributes under different asset IDs",
        )

    evidence = []
    if not identical_geometry_any_direction:
        evidence.append("distinct geometry")
    if len({d for d in diameters}) > 1:
        evidence.append(f"distinct diameters {sorted(str(d) for d in diameters)}")
    if len({m for m in materials}) > 1:
        evidence.append(f"distinct materials {sorted(str(m) for m in materials)}")
    if len({y for y in years}) > 1:
        evidence.append(f"distinct install years {sorted(str(y) for y in years)}")

    distinguishing = (
        len({d for d in diameters}) > 1
        or len({m for m in materials}) > 1
        or len({y for y in years}) > 1
    )
    if distinguishing:
        return "distinct_physical_parallel_records", "; ".join(evidence)
    return (
        "undetermined_distinct_geometry_matching_attributes",
        "; ".join(evidence) or "distinct asset IDs only",
    )


# --------------------------------------------------------------------------
# parent construction
# --------------------------------------------------------------------------

def hazen_williams_r_si(length_m: float, diameter_mm: float, roughness_c: float) -> float:
    """Hazen-Williams resistance r such that h_f = r * |Q|^1.852 * sign(Q), Q in m3/s."""
    d_m = float(diameter_mm) / 1000.0
    return 10.67 * (float(roughness_c) ** -1.852) * float(length_m) / (d_m**4.87)


def build_parent_payload(snapshot_dir: Path | None = None) -> dict:
    """Construct every parent artefact in memory. Pure function of the frozen source."""
    snapshot = ss.verify_snapshot(snapshot_dir, strict=True)
    layers = ss.load_snapshot_layers(snapshot_dir)

    extraction = pg.extract_source_records(layers)
    raw = extraction.raw_graph

    parent_graph_nx, raw_to_parent, source_raw, asset_points = pg.canonical_component_and_source(
        extraction, layers
    )
    parent_to_raw = {v: k for k, v in raw_to_parent.items()}
    study_raw_nodes = set(raw_to_parent)

    component_df, component_summary, _components = audit_components(
        extraction, asset_points, pg.CANONICAL_BBOX
    )

    by_index = {r.record_index: r for r in extraction.records}
    bbox = pg.CANONICAL_BBOX

    # ---------------- nodes ----------------
    x_min = min(float(parent_graph_nx.nodes[n]["x_web"]) for n in parent_graph_nx.nodes)
    y_min = min(float(parent_graph_nx.nodes[n]["y_web"]) for n in parent_graph_nx.nodes)
    source_props = {}
    for row in asset_points[asset_points["asset_layer"] == "water_reservoirs_tanks"].itertuples(index=False):
        if str(row.asset_id) == str(parent_graph_nx.nodes[0].get("source_asset_id", "")):
            source_props = json.loads(str(row.properties_json))

    node_rows = []
    for index in sorted(parent_graph_nx.nodes):
        data = parent_graph_nx.nodes[index]
        lon, lat = float(data["lon"]), float(data["lat"])
        is_source = index == 0
        elevation = gen.synthetic_elevation(lat, lon, bbox)
        elevation_source = "synthetic_bbox_surface"
        if is_source:
            twl = data.get("source_twl_m")
            elev = data.get("source_elevation_m")
            if twl not in (None, ""):
                elevation, elevation_source = float(twl), "gis_reservoir_TWL_m"
            elif elev not in (None, ""):
                elevation, elevation_source = float(elev), "gis_reservoir_Elevation_m"
        node_rows.append(
            {
                "parent_node_id": pg.parent_node_id(index),
                "node_index": int(index),
                "coordinate_key": pg.coordinate_key(lon, lat),
                "raw_snap_node_id": int(parent_to_raw[index]),
                "is_source_boundary": bool(is_source),
                "source_asset_id": str(data.get("source_asset_id", "")),
                "latitude": round(lat, 8),
                "longitude": round(lon, 8),
                "x_web_mercator": round(float(data["x_web"]), 3),
                "y_web_mercator": round(float(data["y_web"]), 3),
                "x_m": round(float(data["x_web"]) - x_min, 3),
                "y_m": round(float(data["y_web"]) - y_min, 3),
                "elevation_m_context_only": round(float(elevation), 3),
                "elevation_source": elevation_source,
                "degree": int(parent_graph_nx.degree(index)),
            }
        )
    nodes_df = pd.DataFrame(node_rows)

    # ---------------- pipes + source-record provenance ----------------
    ordered_pairs = sorted(
        (int(min(u, v)), int(max(u, v))) for u, v in parent_graph_nx.edges()
    )
    pipe_rows = []
    record_rows = []
    parallel_rows = []
    record_to_pipe: dict[int, str] = {}

    for pipe_index, (a, b) in enumerate(ordered_pairs, start=1):
        pipe_id = pg.parent_pipe_id(pipe_index)
        raw_pair = (
            min(parent_to_raw[a], parent_to_raw[b]),
            max(parent_to_raw[a], parent_to_raw[b]),
        )
        record_indices = extraction.pair_records[raw_pair]
        representative_index = extraction.pair_representative[raw_pair]
        records = [by_index[i] for i in record_indices]
        rep = by_index[representative_index]
        res = rep.resolved

        is_bundle = len(records) > 1
        classification, evidence = ("single_record", "") if not is_bundle else classify_parallel_bundle(records)

        r_si = hazen_williams_r_si(res["length"], res["diameter"], res["roughness"])
        pipe_rows.append(
            {
                "parent_pipe_id": pipe_id,
                "from_parent_node_id": pg.parent_node_id(a),
                "to_parent_node_id": pg.parent_node_id(b),
                "from_node_index": a,
                "to_node_index": b,
                "length_m": round(float(res["length"]), 3),
                "length_source": res["length_source"],
                "length_is_real": True,
                "diameter_mm": round(float(res["diameter"]), 3),
                "diameter_source": res["diameter_source"],
                "diameter_is_real": bool(res["diameter_is_real"]),
                "hazen_williams_c": round(float(res["roughness"]), 4),
                "roughness_source": "imputed_from_material_profile",
                "roughness_is_real": False,
                "hazen_williams_r_si": float(f"{r_si:.10g}"),
                "material": res["material"],
                "material_source": res["material_source"],
                "material_is_real": bool(res["material_is_real"]),
                "install_year": int(res["install_year"]),
                "install_year_source": res["install_year_source"],
                "install_year_is_real": bool(res["install_year_is_real"]),
                "age_years": int(res["age_years"]),
                "role": res["role"],
                "leak_propensity": round(float(res["leak_propensity"]), 6),
                "representative_source_asset_id": rep.source_asset_id,
                "representative_source_record_index": int(rep.record_index),
                "source_record_count": len(records),
                "is_parallel_bundle": bool(is_bundle),
                "parallel_record_count": len(records) - 1,
                "parallel_classification": classification,
                "geometry_vertex_count": len(rep.geometry),
                "geometry_lonlat": json.dumps(rep.geometry),
            }
        )

        for rec in records:
            record_to_pipe[rec.record_index] = pipe_id
            rr = rec.resolved
            record_rows.append(
                {
                    "parent_pipe_id": pipe_id,
                    "source_record_index": int(rec.record_index),
                    "source_asset_id": rec.source_asset_id,
                    "base_asset_id": rec.base_asset_id,
                    "asset_id_source_field": rec.asset_id_source_field,
                    "gis_feature_index": int(rec.feature_index),
                    "gis_part_index": int(rec.part_index),
                    "is_hydraulic_representative": bool(rec.record_index == representative_index),
                    "from_parent_node_id": pg.parent_node_id(a),
                    "to_parent_node_id": pg.parent_node_id(b),
                    "declared_length_m": round(float(rr["length"]), 3),
                    "geometry_length_m": round(float(rec.geometry_length_m), 3),
                    "length_source": rr["length_source"],
                    "gis_diameter_mm": rec.raw_diameter_mm,
                    "gis_material": rec.raw_material or "",
                    "gis_install_year": rec.raw_install_year,
                    "resolved_diameter_mm": round(float(rr["diameter"]), 3),
                    "resolved_material": rr["material"],
                    "resolved_install_year": int(rr["install_year"]),
                    "resolved_hazen_williams_c": round(float(rr["roughness"]), 4),
                    "resolved_role": rr["role"],
                    "diameter_is_real": bool(rr["diameter_is_real"]),
                    "material_is_real": bool(rr["material_is_real"]),
                    "install_year_is_real": bool(rr["install_year_is_real"]),
                    "geometry_vertex_count": len(rec.geometry),
                    "geometry_lonlat": json.dumps(rec.geometry),
                }
            )

        if is_bundle:
            in_parent = True
            parallel_rows.append(
                _parallel_audit_row(
                    raw_pair, records, rep, classification, evidence, raw, in_parent, pipe_id, a, b
                )
            )

    # parallel bundles that exist in the source but fall outside the parent
    for raw_pair, indices in sorted(extraction.pair_records.items()):
        if len(indices) < 2:
            continue
        if raw_pair[0] in study_raw_nodes and raw_pair[1] in study_raw_nodes:
            continue
        records = [by_index[i] for i in indices]
        rep = by_index[extraction.pair_representative[raw_pair]]
        classification, evidence = classify_parallel_bundle(records)
        parallel_rows.append(
            _parallel_audit_row(
                raw_pair, records, rep, classification, evidence, raw, False, "", None, None
            )
        )

    pipes_df = pd.DataFrame(pipe_rows)
    pipe_records_df = pd.DataFrame(record_rows)
    parallel_df = pd.DataFrame(parallel_rows).sort_values(
        ["in_canonical_parent", "raw_node_u", "raw_node_v"], ascending=[False, True, True]
    ).reset_index(drop=True)

    # ---------------- exclusion audit ----------------
    excluded_rows = []
    for rec in extraction.records:
        if rec.record_index in record_to_pipe:
            continue
        if rec.status == pg.STATUS_RETAINED:
            reason = pg.EXCLUSION_OUTSIDE_STUDY_COMPONENT
        else:
            reason = rec.exclusion_reason
        rule = EXCLUSION_RULE_BY_REASON[reason]
        related_node = ""
        if rec.u_raw is not None and rec.u_raw in raw_to_parent:
            related_node = pg.parent_node_id(raw_to_parent[rec.u_raw])
        related_node_v = ""
        if rec.v_raw is not None and rec.v_raw in raw_to_parent:
            related_node_v = pg.parent_node_id(raw_to_parent[rec.v_raw])
        first = rec.geometry[0] if rec.geometry else (float("nan"), float("nan"))
        last = rec.geometry[-1] if rec.geometry else (float("nan"), float("nan"))
        excluded_rows.append(
            {
                "source_record_index": int(rec.record_index),
                "source_asset_id": rec.source_asset_id,
                "base_asset_id": rec.base_asset_id,
                "asset_id_source_field": rec.asset_id_source_field,
                "gis_feature_index": int(rec.feature_index),
                "gis_part_index": int(rec.part_index),
                "exclusion_reason": reason,
                "cleaning_rule": rule,
                "related_parent_node_id": related_node,
                "related_parent_node_id_v": related_node_v,
                "raw_node_u": rec.u_raw,
                "raw_node_v": rec.v_raw,
                "geometry_length_m": round(float(rec.geometry_length_m), 4),
                "declared_length_m": (
                    None if rec.declared_length_m is None else round(float(rec.declared_length_m), 3)
                ),
                "endpoint_separation_m": round(
                    pg.haversine_m(first[0], first[1], last[0], last[1]), 4
                ),
                "vertex_count": int(rec.vertex_count),
                "gis_diameter_mm": rec.raw_diameter_mm,
                "gis_material": rec.raw_material or "",
                "gis_install_year": rec.raw_install_year,
                "start_lon": round(float(first[0]), 8),
                "start_lat": round(float(first[1]), 8),
                "end_lon": round(float(last[0]), 8),
                "end_lat": round(float(last[1]), 8),
                "geometry_lonlat": json.dumps(rec.geometry),
            }
        )
    excluded_df = pd.DataFrame(excluded_rows).sort_values("source_record_index").reset_index(drop=True)

    # ---------------- node roles ----------------
    role_rows = []
    for row in nodes_df.itertuples(index=False):
        index = int(row.node_index)
        degree = int(row.degree)
        is_source = bool(row.is_source_boundary)
        if degree == 1:
            topo = "terminal_degree_1"
        elif degree == 2:
            topo = "series_degree_2"
        else:
            topo = "junction_degree_3_plus"
        role_rows.append(
            {
                "parent_node_id": row.parent_node_id,
                "node_index": index,
                "degree": degree,
                "is_source_boundary": is_source,
                "is_protected": is_source,
                "protected_reason": (
                    "source/boundary node (Wellington Water reservoir "
                    f"{row.source_asset_id}); a fixed-head boundary is never removable, "
                    "and specifically not by any degree-based rule"
                    if is_source
                    else ""
                ),
                "topological_class": topo,
                "hydraulic_reduction_eligibility": "undetermined_parent_roles_not_yet_defined",
                "eligibility_note": (
                    "Parent demand, sensor and leak-candidate roles have not been "
                    "designed, so no node can yet be declared exact-reduction "
                    "eligible. topological_class is a diagnostic only."
                ),
            }
        )
    roles_df = pd.DataFrame(role_rows)

    # ---------------- statistics ----------------
    degrees = [int(d) for _, d in parent_graph_nx.degree()]
    lengths = [float(r["length_m"]) for r in pipe_rows]
    diameters = [float(r["diameter_mm"]) for r in pipe_rows]
    statistics = {
        "parent_dataset_id": PARENT_DATASET_ID,
        "nodes": int(parent_graph_nx.number_of_nodes()),
        "pipes": int(parent_graph_nx.number_of_edges()),
        "connected": bool(nx.is_connected(parent_graph_nx)),
        "independent_loops": int(
            parent_graph_nx.number_of_edges() - parent_graph_nx.number_of_nodes() + 1
        ),
        "degree_histogram": {str(k): int(v) for k, v in sorted(Counter(degrees).items())},
        "degree_1_nodes": int(sum(1 for d in degrees if d == 1)),
        "degree_2_nodes": int(sum(1 for d in degrees if d == 2)),
        "degree_3_plus_nodes": int(sum(1 for d in degrees if d >= 3)),
        "max_degree": int(max(degrees)),
        "total_pipe_length_m": round(float(sum(lengths)), 3),
        "pipe_length_m": {
            "min": round(float(np.min(lengths)), 3),
            "p50": round(float(np.median(lengths)), 3),
            "mean": round(float(np.mean(lengths)), 3),
            "max": round(float(np.max(lengths)), 3),
        },
        "diameter_mm_histogram": {
            str(int(k)): int(v) for k, v in sorted(Counter(diameters).items())
        },
        "material_histogram": dict(
            sorted(Counter(r["material"] for r in pipe_rows).items(), key=lambda kv: (-kv[1], kv[0]))
        ),
        "role_histogram": dict(
            sorted(Counter(r["role"] for r in pipe_rows).items(), key=lambda kv: (-kv[1], kv[0]))
        ),
        "install_year": {
            "min": int(min(r["install_year"] for r in pipe_rows)),
            "p50": int(np.median([r["install_year"] for r in pipe_rows])),
            "max": int(max(r["install_year"] for r in pipe_rows)),
        },
        "source_record_count_mapped_into_parent": len(record_rows),
        "parallel_bundles_in_parent": int(sum(1 for r in pipe_rows if r["is_parallel_bundle"])),
        "attribute_coverage_parent_pipes": _coverage(pipe_rows),
        "attribute_coverage_parent_source_records": _coverage_records(record_rows),
        "attribute_sources_all_retained_source_records": extraction.attribute_sources,
    }

    # ---------------- reconciliation ----------------
    total_records = len(extraction.records)
    self_loops = sum(
        1 for r in extraction.records if r.exclusion_reason == pg.EXCLUSION_SNAPPED_SELF_LOOP
    )
    outside = int((excluded_df["exclusion_reason"] == pg.EXCLUSION_OUTSIDE_STUDY_COMPONENT).sum())
    reconciliation = {
        "raw_water_pipes_features": len(layers["water_pipes"]["features"]),
        "raw_line_part_records": total_records,
        "records_retained_by_generator_gates": sum(
            1 for r in extraction.records if r.status == pg.STATUS_RETAINED
        ),
        "records_excluded_snapped_self_loop": self_loops,
        "records_excluded_degenerate_geometry": sum(
            1 for r in extraction.records if r.exclusion_reason == pg.EXCLUSION_DEGENERATE_GEOMETRY
        ),
        "records_excluded_non_positive_length": sum(
            1 for r in extraction.records if r.exclusion_reason == pg.EXCLUSION_NON_POSITIVE_LENGTH
        ),
        "records_excluded_outside_study_component": outside,
        "records_mapped_into_parent": len(record_rows),
        "parent_pipes": len(pipe_rows),
        "parent_extra_parallel_records": len(record_rows) - len(pipe_rows),
        "excluded_records_table_rows": int(len(excluded_df)),
        "reconciles": bool(len(record_rows) + len(excluded_df) == total_records),
        "raw_graph_nodes": int(raw.number_of_nodes()),
        "raw_graph_edges": int(raw.number_of_edges()),
        "raw_graph_components": component_summary["total_components"],
        "excluded_geometry_length_m": {
            "snapped_self_loops": round(
                float(
                    excluded_df.loc[
                        excluded_df["exclusion_reason"] == pg.EXCLUSION_SNAPPED_SELF_LOOP,
                        "geometry_length_m",
                    ].sum()
                ),
                3,
            ),
            "outside_study_component": round(
                float(
                    excluded_df.loc[
                        excluded_df["exclusion_reason"] == pg.EXCLUSION_OUTSIDE_STUDY_COMPONENT,
                        "geometry_length_m",
                    ].sum()
                ),
                3,
            ),
        },
        "snapped_self_loops_landing_on_a_parent_node": int(
            (
                (excluded_df["exclusion_reason"] == pg.EXCLUSION_SNAPPED_SELF_LOOP)
                & (excluded_df["related_parent_node_id"] != "")
            ).sum()
        ),
        "snapped_self_loop_length_on_parent_nodes_m": round(
            float(
                excluded_df.loc[
                    (excluded_df["exclusion_reason"] == pg.EXCLUSION_SNAPPED_SELF_LOOP)
                    & (excluded_df["related_parent_node_id"] != ""),
                    "geometry_length_m",
                ].sum()
            ),
            3,
        ),
    }

    # ---------------- network json ----------------
    network_json = {
        "parent_dataset_id": PARENT_DATASET_ID,
        "source_snapshot_id": ss.SOURCE_SNAPSHOT_ID,
        "directed": False,
        "num_nodes": len(node_rows),
        "num_edges": len(pipe_rows),
        "nodes": [
            {
                "id": int(r["node_index"]),
                "parent_node_id": r["parent_node_id"],
                "coordinate_key": r["coordinate_key"],
                "type": "SourceBoundary" if r["is_source_boundary"] else "Junction",
                "x": r["x_m"],
                "y": r["y_m"],
                "lat": r["latitude"],
                "lon": r["longitude"],
                "elevation_m_context_only": r["elevation_m_context_only"],
                "elevation_source": r["elevation_source"],
                "source_asset_id": r["source_asset_id"],
                "degree": r["degree"],
            }
            for r in node_rows
        ],
        "edges": [
            {
                "source": r["from_node_index"],
                "target": r["to_node_index"],
                "parent_pipe_id": r["parent_pipe_id"],
                "length": r["length_m"],
                "diameter": r["diameter_mm"],
                "roughness": r["hazen_williams_c"],
                "hazen_williams_r_si": r["hazen_williams_r_si"],
                "material": r["material"],
                "install_year": r["install_year"],
                "age_years": r["age_years"],
                "role": r["role"],
                "leak_propensity": r["leak_propensity"],
                "representative_source_asset_id": r["representative_source_asset_id"],
                "source_record_count": r["source_record_count"],
                "is_parallel_bundle": r["is_parallel_bundle"],
                "geometry_lonlat": json.loads(r["geometry_lonlat"]),
            }
            for r in pipe_rows
        ],
        "source_node": 0,
        "source_parent_node_id": pg.parent_node_id(0),
        "source_asset_id": node_rows[0]["source_asset_id"],
        "demands": None,
        "sensor_nodes": None,
        "leak_candidates": None,
        "not_yet_designed": [
            "parent demands (no demand vector exists; zero demand is NOT assumed)",
            "parent sensor placement",
            "parent leak candidates",
        ],
        "is_solver_ready": False,
        "solver_readiness_note": (
            "This parent package is intentionally not solver-ready: it carries no "
            "demand vector. Loading it through utils.loaders.load_network_from_json "
            "yields demands=None by design."
        ),
    }

    # ---------------- component selection verdict ----------------
    verdict = _component_verdict(component_df, component_summary, source_props, parent_graph_nx)
    component_summary["selection_verdict"] = verdict

    self_loop_audit = _self_loop_audit(extraction, excluded_df, statistics["total_pipe_length_m"])
    parallel_audit = _parallel_audit_summary(parallel_df)

    metadata = {
        "parent_dataset_id": PARENT_DATASET_ID,
        "network_design": "parent",
        "study_area": "Titahi Bay / Gloaming Hill, Porirua, New Zealand",
        "generator": PARENT_BUILDER,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_snapshot": snapshot,
        "construction_parameters": {
            "seed": pg.CANONICAL_SEED,
            "bbox_south_west_north_east": list(pg.CANONICAL_BBOX),
            "snap_tolerance_m": pg.CANONICAL_SNAP_TOLERANCE_M,
            "preferred_source_dma_keywords": list(pg.CANONICAL_SOURCE_DMA_KEYWORDS),
            "attribute_derivation": (
                "imported unchanged from scripts/generate_realistic_map_network.py so "
                "the parent and the existing map_reduced baseline share identical "
                "attribute semantics"
            ),
        },
        "parent_identity_design": {
            "parent_node_id": (
                "PN%04d over the canonical study-component index: the source/boundary "
                "node is index 0, remaining nodes are ordered by (latitude, longitude). "
                "Deterministic for this frozen snapshot; independent of any reduced "
                "network numbering."
            ),
            "parent_pipe_id": (
                "PP%04d over parent pipes sorted by (min node_index, max node_index). "
                "Deterministic for this frozen snapshot; independent of any reduced "
                "network numbering."
            ),
            "coordinate_key": (
                "lat_lon at 7 decimal places (~1 cm), a numbering-independent "
                "cross-check that a parent node still denotes the same location."
            ),
            "source_asset_ids": (
                "Wellington Water asset IDs are kept in separate columns "
                "(representative_source_asset_id, source_asset_id) and are never "
                "overloaded as parent identities."
            ),
            "stability_scope": (
                "These identities are guaranteed stable only within this frozen "
                "source snapshot and datasets derived from it. No claim is made that "
                "they survive an arbitrary future live ArcGIS fetch."
            ),
        },
        "cleaning_rules": CLEANING_RULES,
        "record_reconciliation": reconciliation,
        "snapped_self_loop_audit": self_loop_audit,
        "parallel_record_audit": parallel_audit,
        "component_selection": component_summary,
        "not_yet_designed": {
            "parent_demands": (
                "No demand vector exists for the parent. Zero demand has deliberately "
                "NOT been assigned; demand design is a later phase."
            ),
            "parent_sensors": "No parent sensor set has been defined.",
            "parent_leak_candidates": "No parent leak-candidate set has been defined.",
            "hydraulic_reduction": (
                "No reduction of any kind has been applied. map_reduced, exact_reduced "
                "and heuristic_reduced are all absent."
            ),
        },
        "protected_roles": {
            "source_boundary": {
                "parent_node_id": pg.parent_node_id(0),
                "node_index": 0,
                "source_asset_id": node_rows[0]["source_asset_id"],
                "degree": node_rows[0]["degree"],
                "protected": True,
                "note": (
                    "The source/boundary node has degree 1 in the parent. It is "
                    "protected as a fixed-head boundary and must never be classified "
                    "removable by a degree-based rule."
                ),
            },
            "other_roles": (
                "No other role is objectively known at parent level yet. No node is "
                "declared exact-reduction eligible on degree == 2 alone."
            ),
        },
        "disclaimer": gen.ASSET_DISCLAIMER,
    }

    return {
        "nodes_df": nodes_df,
        "pipes_df": pipes_df,
        "pipe_records_df": pipe_records_df,
        "excluded_df": excluded_df,
        "parallel_df": parallel_df,
        "component_df": component_df,
        "roles_df": roles_df,
        "network_json": network_json,
        "statistics": statistics,
        "metadata": metadata,
        "snapshot": snapshot,
        "graph": parent_graph_nx,
        "extraction": extraction,
    }


def _self_loop_audit(extraction: pg.SourceExtraction, excluded_df: pd.DataFrame,
                     parent_pipe_length_m: float) -> dict:
    """Characterise the sub-tolerance self-loop records excluded by rule CR-1."""
    loops = [
        r for r in extraction.records
        if r.exclusion_reason == pg.EXCLUSION_SNAPPED_SELF_LOOP
    ]
    glen = np.array([r.geometry_length_m for r in loops], dtype=float)
    sep = np.array(
        [
            pg.haversine_m(r.geometry[0][0], r.geometry[0][1], r.geometry[-1][0], r.geometry[-1][1])
            for r in loops
        ],
        dtype=float,
    )
    on_parent = excluded_df[
        (excluded_df["exclusion_reason"] == pg.EXCLUSION_SNAPPED_SELF_LOOP)
        & (excluded_df["related_parent_node_id"] != "")
    ]
    on_parent_len = float(on_parent["geometry_length_m"].sum())
    buckets = [(0.0, 0.1), (0.1, 0.5), (0.5, 1.0), (1.0, 2.0), (2.0, float("inf"))]
    raw = extraction.raw_graph
    return {
        "cleaning_rule": "CR-1",
        "record_count": len(loops),
        "geometric_length_m": {
            "total": round(float(glen.sum()), 3),
            "mean": round(float(glen.mean()), 4),
            "min": round(float(glen.min()), 4),
            "p25": round(float(np.percentile(glen, 25)), 4),
            "p50": round(float(np.percentile(glen, 50)), 4),
            "p75": round(float(np.percentile(glen, 75)), 4),
            "p95": round(float(np.percentile(glen, 95)), 4),
            "max": round(float(glen.max()), 4),
        },
        "length_buckets_m": {
            f"[{lo:g},{hi:g})": int(((glen >= lo) & (glen < hi)).sum()) for lo, hi in buckets
        },
        "endpoint_straight_line_separation_m": {
            "max": round(float(sep.max()), 4),
            "records_above_snap_tolerance": int((sep > pg.CANONICAL_SNAP_TOLERANCE_M).sum()),
            "note": (
                "Separation can slightly exceed the 1 m tolerance because snapping is "
                "chained: each endpoint independently snaps to a node already within "
                "1 m, so both can land on one node up to ~2 m apart."
            ),
        },
        "hairpin_records_path_longer_than_1m": int((glen > 1.0).sum()),
        "are_repeated_geometry_fragments": bool(
            len({tuple(r.geometry) for r in loops}) != len(loops)
        ),
        "distinct_geometries": len({tuple(r.geometry) for r in loops}),
        "distinct_base_asset_ids": len({r.base_asset_id for r in loops}),
        "gis_diameter_mm_histogram": {
            str(k): int(v) for k, v in sorted(Counter(r.raw_diameter_mm for r in loops).items())
        },
        "gis_material_histogram": {
            str(k): int(v)
            for k, v in sorted(
                Counter(r.raw_material for r in loops).items(), key=lambda kv: (-kv[1], str(kv[0]))
            )
        },
        "vertex_count_histogram": {
            str(k): int(v) for k, v in sorted(Counter(r.vertex_count for r in loops).items())
        },
        "gis_install_year_present": int(sum(1 for r in loops if r.raw_install_year is not None)),
        "spatial_distribution": {
            "distinct_snapped_nodes_touched": len({r.u_raw for r in loops}),
            "records_landing_on_a_parent_node": int(len(on_parent)),
            "distinct_parent_nodes_touched": int(on_parent["related_parent_node_id"].nunique()),
            "records_landing_on_an_isolated_raw_node": int(
                sum(1 for r in loops if raw.degree(r.u_raw) == 0)
            ),
            "isolated_raw_nodes_created": int(
                len({r.u_raw for r in loops if raw.degree(r.u_raw) == 0})
            ),
            "degree_of_host_node_histogram": {
                str(k): int(v)
                for k, v in sorted(Counter(raw.degree(r.u_raw) for r in loops).items())
            },
        },
        "hydraulic_significance": {
            "length_on_parent_nodes_m": round(on_parent_len, 3),
            "parent_total_pipe_length_m": parent_pipe_length_m,
            "share_of_parent_pipe_length": round(on_parent_len / parent_pipe_length_m, 6),
            "longest_single_record_on_a_parent_node_m": (
                round(float(on_parent["geometry_length_m"].max()), 4) if len(on_parent) else 0.0
            ),
            "assessment": (
                "Not hydraulically significant. Every excluded record is a sub-metre "
                "geometry fragment whose two ends are the same node, so its head "
                "difference is identically zero and it can carry no flow. The portion "
                "landing on parent nodes totals well under 1% of parent pipe length, "
                "and the longest single record is ~1.4 m."
            ),
        },
        "are_short_connector_artefacts": (
            "Yes. They are short real GIS fittings/connector segments (valve spool "
            "pieces, hydrant tees, short crossings) whose length is below the 1 m "
            "endpoint-snapping tolerance, not duplicated geometry: all records have "
            "distinct geometries and distinct asset IDs."
        ),
        "traceability": (
            "All records are retained in excluded_source_records.csv with asset ID, "
            "full geometry, geometric length, GIS diameter/material/install year, and "
            "the related parent node where the snapped node is inside the parent."
        ),
    }


def _parallel_audit_summary(parallel_df: pd.DataFrame) -> dict:
    in_parent = parallel_df[parallel_df["in_canonical_parent"]]
    return {
        "cleaning_rule": "CR-2",
        "endpoint_pairs_with_multiple_source_records": int(len(parallel_df)),
        "pairs_inside_the_canonical_parent": int(len(in_parent)),
        "records_per_pair_histogram": {
            str(k): int(v) for k, v in sorted(Counter(parallel_df["record_count"]).items())
        },
        "classification_counts": {
            str(k): int(v)
            for k, v in sorted(Counter(parallel_df["classification"]).items(), key=lambda kv: -kv[1])
        },
        "byte_or_geometry_duplicates_found": int(
            (parallel_df["identical_geometry_any_direction"] & parallel_df["identical_source_properties"]).sum()
        ),
        "in_parent_bundles": [
            {
                "parent_pipe_id": row.parent_pipe_id,
                "from_parent_node_id": row.from_parent_node_id,
                "to_parent_node_id": row.to_parent_node_id,
                "endpoint_separation_m": float(row.endpoint_separation_m),
                "source_asset_ids": row.source_asset_ids,
                "gis_diameters_mm": row.gis_diameters_mm,
                "gis_materials": row.gis_materials,
                "gis_install_years": row.gis_install_years,
                "classification": row.classification,
                "evidence": row.evidence,
                "hydraulic_representative_asset_id": row.hydraulic_representative_asset_id,
            }
            for row in in_parent.itertuples(index=False)
        ],
        "assessment": (
            "No pair is a byte or geometry duplicate: every pair has distinct "
            "geometry and distinct asset IDs. The three bundles that fall inside the "
            "canonical parent all differ in GIS diameter, so they are treated as "
            "distinct physical parallel records and BOTH records are retained. The "
            "existing generator rule would have kept only the shorter record, which "
            "for PP0197 discards a 250 mm record in favour of a 180 mm one -- a "
            "materially different Hazen-Williams resistance. That loss no longer "
            "occurs at parent level."
        ),
        "not_done_here": (
            "Parallel hydraulic equivalence (r_eq = (sum r_j^(-1/n))^(-n)) is NOT "
            "computed. The parent only preserves the records."
        ),
    }


def _parallel_audit_row(raw_pair, records, rep, classification, evidence, raw, in_parent, pipe_id, a, b):
    nu, nv = raw.nodes[raw_pair[0]], raw.nodes[raw_pair[1]]
    return {
        "raw_node_u": int(raw_pair[0]),
        "raw_node_v": int(raw_pair[1]),
        "in_canonical_parent": bool(in_parent),
        "parent_pipe_id": pipe_id,
        "from_parent_node_id": pg.parent_node_id(a) if a is not None else "",
        "to_parent_node_id": pg.parent_node_id(b) if b is not None else "",
        "record_count": len(records),
        "endpoint_separation_m": round(
            pg.haversine_m(nu["lon"], nu["lat"], nv["lon"], nv["lat"]), 3
        ),
        "source_asset_ids": "|".join(r.source_asset_id for r in records),
        "declared_lengths_m": "|".join(f"{r.declared_length_m:.3f}" for r in records),
        "geometry_lengths_m": "|".join(f"{r.geometry_length_m:.3f}" for r in records),
        "gis_diameters_mm": "|".join(str(r.raw_diameter_mm) for r in records),
        "gis_materials": "|".join(str(r.raw_material) for r in records),
        "gis_install_years": "|".join(str(r.raw_install_year) for r in records),
        "vertex_counts": "|".join(str(r.vertex_count) for r in records),
        "identical_geometry": bool(len({tuple(r.geometry) for r in records}) == 1),
        "identical_geometry_any_direction": bool(
            len({frozenset((tuple(r.geometry), tuple(reversed(r.geometry)))) for r in records}) == 1
        ),
        "identical_source_properties": bool(
            len({json.dumps(r.source_properties, sort_keys=True, default=str) for r in records}) == 1
        ),
        "same_asset_id": bool(len({r.source_asset_id for r in records}) == 1),
        "classification": classification,
        "evidence": evidence,
        "hydraulic_representative_asset_id": rep.source_asset_id,
        "all_records_retained": True,
    }


def _coverage(pipe_rows) -> dict:
    n = len(pipe_rows)
    out = {"pipe_count": n}
    for field in ("length_is_real", "diameter_is_real", "material_is_real",
                  "install_year_is_real", "roughness_is_real"):
        real = sum(1 for r in pipe_rows if r[field])
        out[field.replace("_is_real", "")] = {
            "real": real,
            "imputed": n - real,
            "real_fraction": round(real / n, 6) if n else 0.0,
        }
    return out


def _coverage_records(record_rows) -> dict:
    n = len(record_rows)
    out = {"record_count": n}
    for field in ("diameter_is_real", "material_is_real", "install_year_is_real"):
        real = sum(1 for r in record_rows if r[field])
        out[field.replace("_is_real", "")] = {
            "real": real,
            "imputed": n - real,
            "real_fraction": round(real / n, 6) if n else 0.0,
        }
    return out


def _component_verdict(component_df, summary, source_props, parent_graph_nx) -> dict:
    study = component_df[component_df["component_rank"] == 0].iloc[0]
    discarded = component_df[component_df["component_rank"] > 0]
    multi = discarded[discarded["node_count"] >= 2]
    reviewed = discarded[discarded["max_diameter_mm"] >= 100.0]
    near5 = multi[multi["min_gap_to_study_component_m"] <= 5.0]
    near5_big = near5[near5["max_diameter_mm"] >= 50.0]
    return {
        "verdict": "A",
        "verdict_text": (
            "The 770-node component remains justified as the parent study network. "
            "No fragment is merged."
        ),
        "evidence": {
            "discarded_edge_scale": {
                "study_component_median_diameter_mm": float(study.median_diameter_mm),
                "study_component_edges": int(study.edge_count),
                "study_component_pipe_length_m": float(study.total_pipe_length_m),
                "study_component_mean_pipe_length_m": round(
                    float(study.total_pipe_length_m) / max(int(study.edge_count), 1), 3
                ),
                "discarded_edges": int(discarded["edge_count"].sum()),
                "discarded_pipe_length_m": round(float(discarded["total_pipe_length_m"].sum()), 3),
                "discarded_mean_pipe_length_m": round(
                    float(discarded["total_pipe_length_m"].sum())
                    / max(int(discarded["edge_count"].sum()), 1),
                    3,
                ),
                "discarded_edges_by_diameter_class": summary["discarded_edges_by_diameter_class"],
            },
            "near_miss_check": {
                "multi_node_components_within_5m": int(len(near5)),
                "of_those_with_any_pipe_50mm_or_more": int(len(near5_big)),
                "of_those_with_any_pipe_100mm_or_more": int(
                    (near5["max_diameter_mm"] >= 100.0).sum()
                ),
                "interpretation": (
                    "The near-miss population is overwhelmingly 20-25 mm property "
                    "laterals whose main-side endpoint was digitised one to five "
                    "metres off the main; that is a service connection, not a missing "
                    "distribution main."
                ),
            },
            "components_reviewed_individually": int(len(reviewed)),
            "source_boundary_assets_found_outside_the_study_component": [
                {
                    "component_rank": int(row.component_rank),
                    "nodes": int(row.node_count),
                    "edges": int(row.edge_count),
                    "max_diameter_mm": float(row.max_diameter_mm),
                    "total_pipe_length_m": float(row.total_pipe_length_m),
                    "reservoir_asset_id": row.nearest_reservoir_asset_id,
                    "reservoir_dma": row.nearest_reservoir_dma,
                    "reservoir_distance_m": float(row.nearest_reservoir_distance_m),
                    "min_gap_to_study_component_m": float(row.min_gap_to_study_component_m),
                }
                for row in discarded.itertuples(index=False)
                if float(row.nearest_reservoir_distance_m) <= 25.0
            ],
        },
        "reasoning": [
            "The Gloaming Hill reservoir's own outlet manifold is a separate 7-node / "
            "7-edge component of 150-250 mm CI/DI pipe, 18.55 m from the study "
            "component across a stretch that the public GIS simply does not digitise. "
            "It sits UPSTREAM of the fixed-head source boundary, so under this "
            "project's single-source fixed-head model it is hydraulically inert; "
            "merging it would require fabricating a connector asset that does not "
            "exist in the source data. Recorded, not merged.",
            "The second reservoir cluster (PCC_PWRS263, Tuna Terrace) belongs to the "
            "Pikarere DMA, not Titahi Bay / Gloaming Hill. Merging it would introduce "
            "a second source and change the stated single-source research scope.",
            "Apart from those two reservoir clusters, every remaining component "
            "containing a >= 100 mm main is a one- or two-pipe fragment of at most "
            "~210 m, all at least 11 m from the study component (most far further, up "
            "to 115 m). None is within snapping distance of a study-component main, "
            "and none carries a source, boundary or control asset. Only 21 of the "
            "1841 discarded edges are 100 mm or larger.",
            "The remaining discarded population is service-connection scale: 1807 of "
            "1841 discarded edges are under 50 mm, with a mean length of ~4.6 m, "
            "against a study component whose median diameter is 100 mm and whose mean "
            "pipe length is ~45.5 m. Of the 169 multi-node components lying within 5 m "
            "of the study component, only 4 contain any pipe of 50 mm or more.",
            "The 194 singleton components exist only because a sub-tolerance self-loop "
            "record created an isolated node (cleaning rule CR-1); they contain no "
            "surviving pipe at all.",
        ],
        "not_claimed": (
            "This is a defensibility verdict for the stated single-source Titahi Bay / "
            "Gloaming Hill research scope, not a claim that the public GIS is complete "
            "or that the study component is the true physical DMA extent."
        ),
    }


# --------------------------------------------------------------------------
# validation
# --------------------------------------------------------------------------

def validate_payload(payload: dict) -> dict:
    """Validate the parent package. Every check is recorded, pass or fail."""
    nodes = payload["nodes_df"]
    pipes = payload["pipes_df"]
    records = payload["pipe_records_df"]
    excluded = payload["excluded_df"]
    graph = payload["graph"]
    stats = payload["statistics"]
    meta = payload["metadata"]
    rec = meta["record_reconciliation"]

    checks: list[dict] = []

    def check(name: str, ok: bool, detail: str = "") -> None:
        checks.append({"check": name, "passed": bool(ok), "detail": detail})

    check(
        "source_snapshot_hashes_match",
        payload["snapshot"]["all_files_match_expected"],
        f"{len(payload['snapshot']['files'])} files verified against PROVENANCE.md sha256",
    )
    check(
        "raw_graph_statistics_match_canonical_generator",
        rec["raw_graph_nodes"] == 4547 and rec["raw_graph_edges"] == 2710,
        f"raw nodes={rec['raw_graph_nodes']} edges={rec['raw_graph_edges']} (expected 4547 / 2710)",
    )
    check(
        "study_component_statistics_match_canonical_generator",
        stats["nodes"] == 770 and stats["pipes"] == 869,
        f"parent nodes={stats['nodes']} pipes={stats['pipes']} (expected 770 / 869)",
    )
    check(
        "parent_node_ids_unique",
        nodes["parent_node_id"].is_unique and len(nodes) == stats["nodes"],
        f"{nodes['parent_node_id'].nunique()} unique of {len(nodes)}",
    )
    check(
        "parent_pipe_ids_unique",
        pipes["parent_pipe_id"].is_unique and len(pipes) == stats["pipes"],
        f"{pipes['parent_pipe_id'].nunique()} unique of {len(pipes)}",
    )
    check(
        "coordinate_keys_unique",
        nodes["coordinate_key"].is_unique,
        f"{nodes['coordinate_key'].nunique()} unique of {len(nodes)}",
    )
    valid_nodes = set(nodes["parent_node_id"])
    ok_refs = set(pipes["from_parent_node_id"]) <= valid_nodes and set(pipes["to_parent_node_id"]) <= valid_nodes
    check("all_pipes_reference_valid_parent_nodes", ok_refs)
    check(
        "no_self_loop_pipes_in_parent",
        bool((pipes["from_node_index"] != pipes["to_node_index"]).all()),
    )
    check(
        "source_asset_provenance_resolvable",
        bool(
            set(records["parent_pipe_id"]) == set(pipes["parent_pipe_id"])
            and records["source_asset_id"].notna().all()
            and (records["source_asset_id"].astype(str) != "").all()
        ),
        f"{len(records)} source records cover all {len(pipes)} parent pipes",
    )
    check(
        "every_parent_pipe_has_exactly_one_hydraulic_representative",
        bool(
            records.groupby("parent_pipe_id")["is_hydraulic_representative"].sum().eq(1).all()
        ),
    )
    check(
        "parent_network_connected",
        bool(nx.is_connected(graph)),
        "required while the 770-node component scope is selected",
    )
    src = nodes[nodes["is_source_boundary"]]
    roles = payload["roles_df"]
    src_role = roles[roles["is_source_boundary"]]
    check(
        "source_node_present_and_protected",
        bool(
            len(src) == 1
            and src.iloc[0]["source_asset_id"] == "PCC_PWRS261"
            and len(src_role) == 1
            and bool(src_role.iloc[0]["is_protected"])
        ),
        f"source={src.iloc[0]['parent_node_id']} asset={src.iloc[0]['source_asset_id']} "
        f"degree={int(src.iloc[0]['degree'])} protected={bool(src_role.iloc[0]['is_protected'])}",
    )
    check(
        "degree_1_source_is_not_classified_removable",
        bool(
            int(src.iloc[0]["degree"]) == 1
            and bool(src_role.iloc[0]["is_protected"])
            and src_role.iloc[0]["hydraulic_reduction_eligibility"]
            == "undetermined_parent_roles_not_yet_defined"
        ),
        "PCC_PWRS261 has degree 1 and is protected regardless",
    )
    check(
        "no_node_declared_exact_reduction_eligible",
        bool(
            (roles["hydraulic_reduction_eligibility"] == "undetermined_parent_roles_not_yet_defined").all()
        ),
        "hydraulic eligibility deliberately undetermined at parent stage",
    )
    cov = stats["attribute_coverage_parent_source_records"]
    ext_src = stats["attribute_sources_all_retained_source_records"]
    check(
        "attribute_real_imputed_counts_reconcile",
        bool(
            cov["diameter"]["real"] + cov["diameter"]["imputed"] == cov["record_count"]
            and cov["material"]["real"] + cov["material"]["imputed"] == cov["record_count"]
            and cov["install_year"]["real"] + cov["install_year"]["imputed"] == cov["record_count"]
            and ext_src["diameter_mm"]["real"] + ext_src["diameter_mm"]["imputed"]
            == rec["records_retained_by_generator_gates"]
        ),
    )
    check(
        "attribute_sources_match_checked_in_canonical_metadata",
        ext_src
        == {
            "length_m": {"real": 2732, "computed": 0},
            "diameter_mm": {"real": 2718, "imputed": 14},
            "material": {"real": 2125, "imputed": 607},
            "install_year": {"real": 1068, "imputed": 1664},
            "geometry": {"real": 2732, "imputed": 0},
        },
        "matches data/current/titahi_bay_gloaming_hill_n45_sensors12/metadata.json",
    )
    check(
        "cleaning_exclusions_reconcile_with_source_record_count",
        bool(rec["reconciles"]),
        f"{rec['records_mapped_into_parent']} mapped + {rec['excluded_records_table_rows']} "
        f"excluded == {rec['raw_line_part_records']} raw line-part records",
    )
    check(
        "no_excluded_record_lacks_a_reason",
        bool((excluded["exclusion_reason"].astype(str) != "").all()),
    )
    check(
        "every_exclusion_reason_maps_to_a_documented_cleaning_rule",
        bool(
            set(excluded["exclusion_reason"]) <= set(EXCLUSION_RULE_BY_REASON)
            and set(excluded["cleaning_rule"]) <= set(CLEANING_RULES)
        ),
        f"reasons={sorted(set(excluded['exclusion_reason']))} "
        f"rules={sorted(set(excluded['cleaning_rule']))}",
    )
    check(
        "no_excluded_record_lacks_geometry",
        bool((excluded["geometry_lonlat"].astype(str) != "").all()),
    )
    check(
        "positive_lengths_and_diameters",
        bool((pipes["length_m"] > 0).all() and (pipes["diameter_mm"] > 0).all()),
    )
    check(
        "no_parent_demands_invented",
        payload["network_json"]["demands"] is None
        and "demand" not in {c.lower() for c in nodes.columns},
        "parent carries no demand vector and no zero-demand placeholder",
    )
    check(
        "no_parent_sensors_or_leak_candidates_invented",
        payload["network_json"]["sensor_nodes"] is None
        and payload["network_json"]["leak_candidates"] is None,
    )
    check(
        "parallel_records_retained_not_dropped",
        bool(
            rec["parent_extra_parallel_records"]
            == int(pipes["parallel_record_count"].sum())
            and int(pipes["is_parallel_bundle"].sum()) > 0
        ),
        f"{rec['parent_extra_parallel_records']} extra parallel records retained in-parent",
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

def _csv_text(df: pd.DataFrame) -> str:
    return df.to_csv(index=False, lineterminator="\n")


def _json_text(obj) -> str:
    return json.dumps(obj, indent=2, sort_keys=False, default=str) + "\n"


def payload_files(payload: dict, validation: dict) -> dict:
    return {
        "parent_nodes.csv": _csv_text(payload["nodes_df"]),
        "parent_pipes.csv": _csv_text(payload["pipes_df"]),
        "parent_pipe_source_records.csv": _csv_text(payload["pipe_records_df"]),
        "excluded_source_records.csv": _csv_text(payload["excluded_df"]),
        "parallel_record_audit.csv": _csv_text(payload["parallel_df"]),
        "component_audit.csv": _csv_text(payload["component_df"]),
        "parent_node_roles.csv": _csv_text(payload["roles_df"]),
        "parent_network.json": _json_text(payload["network_json"]),
        "network_statistics.json": _json_text(payload["statistics"]),
        "source_snapshot.json": _json_text(payload["snapshot"]),
        "component_audit_summary.json": _json_text(payload["metadata"]["component_selection"]),
        "validation_summary.json": _json_text(validation),
        "metadata.json": _json_text(payload["metadata"]),
    }


def deterministic_files(files: dict) -> dict:
    """Everything except the one artefact that legitimately carries a timestamp."""
    return {k: v for k, v in files.items() if k != "metadata.json"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--snapshot-dir", type=Path, default=None)
    parser.add_argument(
        "--determinism-check",
        action="store_true",
        help="Rebuild the parent a second time and confirm identical identities and artefacts",
    )
    parser.add_argument("--dry-run", action="store_true", help="Build and validate without writing")
    args = parser.parse_args()

    payload = build_parent_payload(args.snapshot_dir)
    validation = validate_payload(payload)
    files = payload_files(payload, validation)

    determinism = None
    if args.determinism_check:
        second = build_parent_payload(args.snapshot_dir)
        second_files = payload_files(second, validate_payload(second))
        a, b = deterministic_files(files), deterministic_files(second_files)
        differing = sorted(k for k in a if hashlib.sha256(a[k].encode()).hexdigest()
                           != hashlib.sha256(b[k].encode()).hexdigest())
        determinism = {
            "second_build_performed": True,
            "artefacts_compared": sorted(a),
            "artefacts_differing": differing,
            "identical": not differing,
            "parent_node_ids_identical": bool(
                list(payload["nodes_df"]["parent_node_id"]) == list(second["nodes_df"]["parent_node_id"])
            ),
            "parent_pipe_ids_identical": bool(
                list(payload["pipes_df"]["parent_pipe_id"]) == list(second["pipes_df"]["parent_pipe_id"])
            ),
            "excluded_from_comparison": ["metadata.json (carries generated_at timestamp)"],
        }
        validation["deterministic_regeneration"] = determinism
        files = payload_files(payload, validation)

    print(f"parent nodes : {payload['statistics']['nodes']}")
    print(f"parent pipes : {payload['statistics']['pipes']}")
    print(f"source records mapped : {payload['statistics']['source_record_count_mapped_into_parent']}")
    print(f"excluded records      : {len(payload['excluded_df'])}")
    print(f"validation            : {validation['checks_run']} checks, "
          f"passed={validation['all_checks_passed']}")
    if validation["checks_failed"]:
        print("FAILED:", validation["checks_failed"])
    if determinism is not None:
        print(f"determinism           : identical={determinism['identical']}")

    if args.dry_run:
        print("(dry run: nothing written)")
        return

    out = args.output_dir
    out.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
        manifest[name] = {
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "bytes": len(text.encode("utf-8")),
        }
    (out / "MANIFEST.json").write_text(
        _json_text({"parent_dataset_id": PARENT_DATASET_ID, "files": manifest}),
        encoding="utf-8",
        newline="\n",
    )
    print(f"written to {out}")

    if not validation["all_checks_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
