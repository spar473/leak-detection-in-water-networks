"""Instrumented construction of the canonical parent network from frozen GIS.

Two responsibilities, deliberately separated:

1. ``extract_source_records`` replays the canonical generator's raw-graph
   construction **losslessly**. It reproduces the generator's endpoint snapping,
   attribute extraction and random-imputation draw order exactly (so the raw
   statistics still match ``data/current/.../metadata.json``), but instead of
   silently dropping records it keeps every raw water-main line-part with an
   explicit status and, where excluded, an exclusion reason. Nothing here
   applies a cleaning policy -- it only observes.

2. ``canonical_component_and_source`` selects the study component and applies
   the generator's canonical relabelling, so the parent stays directly usable by
   the unchanged map-reduction algorithm.

Why the generator's own functions are imported rather than re-implemented: the
attribute derivation (diameter/material/age imputation, roughness sampling, leak
propensity) is scientific behaviour that must not drift between the current
map-reduced baseline and the parent it will later be compared against.
"""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable

import networkx as nx
import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = SCRIPT_DIR.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import generate_realistic_map_network as gen  # noqa: E402

# Canonical construction parameters, matching the generator defaults that
# produced the recorded raw statistics (4547 nodes / 2710 edges / 770-node LCC).
CANONICAL_SEED = 20260606
CANONICAL_BBOX = gen.DEFAULT_BBOX
CANONICAL_SNAP_TOLERANCE_M = 1.0
CANONICAL_SOURCE_DMA_KEYWORDS = ("Titahi_Bay", "Gloaming_Hill")

STATUS_RETAINED = "retained"
STATUS_EXCLUDED = "excluded"

EXCLUSION_DEGENERATE_GEOMETRY = "degenerate_geometry_fewer_than_two_vertices"
EXCLUSION_SNAPPED_SELF_LOOP = "snapped_self_loop_within_snap_tolerance"
EXCLUSION_NON_POSITIVE_LENGTH = "non_positive_declared_length"
EXCLUSION_OUTSIDE_STUDY_COMPONENT = "outside_selected_study_component"


@dataclass
class SourceRecord:
    """One raw water-main line-part, retained or excluded, always accounted for."""

    record_index: int
    feature_index: int
    part_index: int
    source_asset_id: str
    base_asset_id: str
    asset_id_source_field: str
    vertex_count: int
    geometry_length_m: float
    declared_length_m: float | None
    length_source: str
    raw_diameter_mm: float | None
    raw_diameter_field: str | None
    raw_material: str | None
    raw_material_field: str | None
    raw_install_year: int | None
    raw_install_year_field: str | None
    u_raw: int | None = None
    v_raw: int | None = None
    status: str = STATUS_RETAINED
    exclusion_reason: str = ""
    # Resolved attributes only exist for records that survived the generator's
    # gates, because the generator only draws imputations for those records.
    resolved: dict = field(default_factory=dict)
    geometry: list = field(default_factory=list)
    source_properties: dict = field(default_factory=dict)


@dataclass
class SourceExtraction:
    raw_graph: nx.Graph
    records: list
    attribute_sources: dict
    # endpoint pair (sorted raw ids) -> record indices, in encounter order
    pair_records: dict
    # endpoint pair -> record index the "keep the shorter" rule picks
    pair_representative: dict


def extract_source_records(
    layers: dict,
    bbox: tuple = CANONICAL_BBOX,
    snap_tolerance_m: float = CANONICAL_SNAP_TOLERANCE_M,
    seed: int = CANONICAL_SEED,
) -> SourceExtraction:
    """Replay the canonical raw-graph build, keeping every source record.

    The control flow below mirrors ``generate_realistic_map_network
    .build_graph_from_water_mains`` statement for statement, including the exact
    points at which the RNG is consumed, so the resulting raw graph, attribute
    values and ``attribute_sources`` counts are identical to the generator's.
    """
    rng = np.random.default_rng(seed)
    south, _west, north, _east = bbox
    lat0 = (south + north) / 2.0

    raw_graph = nx.Graph()
    next_node_id = [0]
    records = []
    pair_records = {}
    pair_representative = {}

    attribute_sources = {
        "length_m": {"real": 0, "computed": 0},
        "diameter_mm": {"real": 0, "imputed": 0},
        "material": {"real": 0, "imputed": 0},
        "install_year": {"real": 0, "imputed": 0},
        "geometry": {"real": 0, "imputed": 0},
    }

    record_index = 0
    for feature_index, feature in enumerate(layers.get("water_pipes", {}).get("features", []), start=1):
        props = gen.feature_properties(feature)
        asset_key, raw_asset_id = gen.first_present(
            props, ("Asset_ID", "AssetID", "OBJECTID", "GlobalID", "uid")
        )
        base_asset_id = str(raw_asset_id) if raw_asset_id not in (None, "") else f"WW_PIPE_{feature_index}"

        for part_index, coords in enumerate(gen.line_parts_from_feature(feature), start=1):
            record_index += 1
            source_asset_id = base_asset_id if part_index == 1 else f"{base_asset_id}_{part_index}"

            # Attributes readable straight from GIS never consume the RNG, so they
            # are safe to record even for line-parts the generator drops.
            raw_diameter_mm, raw_diameter_field = gen.extract_diameter_mm(props)
            raw_material, raw_material_field = gen.extract_material(props)
            install_key, install_value = gen.first_present(
                props,
                ("Install_Year", "Year_Installed", "Date_Installed", "Install_Date", "Construction_Date"),
            )
            raw_install_year = gen.parse_year(install_value)
            geometry_length_m = gen.line_length_local_m(coords)

            record = SourceRecord(
                record_index=record_index,
                feature_index=feature_index,
                part_index=part_index,
                source_asset_id=source_asset_id,
                base_asset_id=base_asset_id,
                asset_id_source_field=asset_key or "",
                vertex_count=len(coords),
                geometry_length_m=float(geometry_length_m),
                declared_length_m=None,
                length_source="",
                raw_diameter_mm=raw_diameter_mm,
                raw_diameter_field=raw_diameter_field,
                raw_material=raw_material,
                raw_material_field=raw_material_field,
                raw_install_year=raw_install_year,
                raw_install_year_field=install_key,
                geometry=[(float(lon), float(lat)) for lon, lat in coords],
                source_properties=props,
            )
            records.append(record)

            if len(coords) < 2:
                record.status = STATUS_EXCLUDED
                record.exclusion_reason = EXCLUSION_DEGENERATE_GEOMETRY
                continue

            u = gen.snap_endpoint(raw_graph, coords[0], snap_tolerance_m, lat0, next_node_id)
            v = gen.snap_endpoint(raw_graph, coords[-1], snap_tolerance_m, lat0, next_node_id)
            record.u_raw = int(u)
            record.v_raw = int(v)

            if u == v:
                record.status = STATUS_EXCLUDED
                record.exclusion_reason = EXCLUSION_SNAPPED_SELF_LOOP
                continue

            length_m, length_source = gen.extract_length_m(props, coords)
            record.declared_length_m = float(length_m)
            record.length_source = length_source
            if length_m <= 0:
                record.status = STATUS_EXCLUDED
                record.exclusion_reason = EXCLUSION_NON_POSITIVE_LENGTH
                continue

            diameter_mm = raw_diameter_mm
            diameter_source = raw_diameter_field
            material = raw_material
            material_source = raw_material_field
            install_year = raw_install_year

            real_diameter = diameter_mm is not None
            if diameter_mm is None:
                diameter_mm = float(rng.choice((80, 100, 150)))
            role = gen.role_from_diameter(float(diameter_mm))
            if not real_diameter:
                diameter_mm = float(gen.impute_diameter_for_role(role, rng))
            real_material = material is not None
            if material is None:
                material = gen.material_for_role(role, rng)
            roughness = gen.roughness_for_material(material, rng)
            real_install = install_year is not None
            if install_year is None:
                profile = gen.MATERIALS[gen.material_profile_name(material)]
                age = int(rng.integers(profile.age_range_years[0], profile.age_range_years[1] + 1))
                install_year = 2026 - age
            age_years = max(0, 2026 - int(install_year))
            profile = gen.MATERIALS[gen.material_profile_name(material)]
            leak_propensity = (
                profile.base_leak_weight
                * (1.0 + age_years / 100.0)
                * (120.0 / max(float(diameter_mm), 50.0))
            )

            record.resolved = {
                "asset_id": source_asset_id,
                "asset_id_source_field": asset_key or "",
                "length": float(length_m),
                "length_source": length_source,
                "diameter": float(diameter_mm),
                "diameter_source": diameter_source or "imputed_by_role",
                "diameter_is_real": bool(real_diameter),
                "material": str(material),
                "material_source": material_source or "imputed_by_role",
                "material_is_real": bool(real_material),
                "install_year": int(install_year),
                "install_year_source": install_key or "imputed_by_material_age",
                "install_year_is_real": bool(real_install),
                "age_years": int(age_years),
                "roughness": float(roughness),
                "role": role,
                "leak_propensity": float(leak_propensity),
                "source_data": "wellington_water_pcc_gis",
            }

            attribute_sources["length_m"]["real" if length_source != "computed_geometry" else "computed"] += 1
            attribute_sources["diameter_mm"]["real" if real_diameter else "imputed"] += 1
            attribute_sources["material"]["real" if real_material else "imputed"] += 1
            attribute_sources["install_year"]["real" if real_install else "imputed"] += 1
            attribute_sources["geometry"]["real"] += 1

            key = (int(min(u, v)), int(max(u, v)))
            pair_records.setdefault(key, []).append(record_index)

            edge_attrs = {k: val for k, val in record.resolved.items() if not k.endswith("_is_real")}
            edge_attrs["geometry"] = record.geometry
            edge_attrs["source_properties"] = props
            edge_attrs["record_index"] = record_index
            if raw_graph.has_edge(u, v):
                # Generator behaviour: one hydraulic edge per endpoint pair,
                # preferring the strictly shorter duplicate (first wins on ties).
                if length_m < raw_graph[u][v]["length"]:
                    raw_graph[u][v].update(edge_attrs)
                    pair_representative[key] = record_index
            else:
                raw_graph.add_edge(u, v, **edge_attrs)
                pair_representative[key] = record_index

    if raw_graph.number_of_edges() == 0:
        raise RuntimeError("No usable water-main polylines were found in the frozen GIS snapshot")

    return SourceExtraction(
        raw_graph=raw_graph,
        records=records,
        attribute_sources=attribute_sources,
        pair_records=pair_records,
        pair_representative=pair_representative,
    )


def canonical_component_and_source(
    extraction: SourceExtraction,
    layers: dict,
    bbox: tuple = CANONICAL_BBOX,
    preferred_source_dma_keywords: Iterable = CANONICAL_SOURCE_DMA_KEYWORDS,
):
    """Select the study component and relabel it exactly as the generator does.

    Returns ``(component_graph, raw_to_parent_index, source_raw_node,
    asset_points_df)``. ``component_graph`` uses the generator's canonical
    integer labels (source = 0, remaining sorted by latitude then longitude),
    which is what keeps the existing map-reduction algorithm runnable against the
    parent without modification.
    """
    raw_graph = extraction.raw_graph
    largest = max(nx.connected_components(raw_graph), key=len)
    graph = raw_graph.subgraph(largest).copy()
    for node in graph.nodes:
        graph.nodes[node].pop("x_local", None)
        graph.nodes[node].pop("y_local", None)

    asset_points = gen.build_asset_points_dataframe(layers)
    source_raw = gen.choose_asset_source_node(graph, asset_points, bbox, preferred_source_dma_keywords)

    mapping = {source_raw: 0}
    remaining = [node for node in graph.nodes if node != source_raw]
    remaining.sort(key=lambda n: (graph.nodes[n]["lat"], graph.nodes[n]["lon"]))
    mapping.update({node: idx for idx, node in enumerate(remaining, start=1)})
    relabelled = nx.relabel_nodes(graph, mapping, copy=True)
    return relabelled, {int(k): int(v) for k, v in mapping.items()}, source_raw, asset_points


def parent_node_id(index: int) -> str:
    """Stable parent node identity for the frozen snapshot: ``PN0000``..``PN0769``."""
    return f"PN{int(index):04d}"


def parent_pipe_id(index: int) -> str:
    """Stable parent pipe identity for the frozen snapshot: ``PP0001``.."""
    return f"PP{int(index):04d}"


def coordinate_key(lon: float, lat: float) -> str:
    """Secondary, numbering-independent node key from the snapped GIS coordinate.

    Seven decimal places is ~1 cm, well inside the 1 m snapping tolerance, so this
    is a stable cross-check that a parent node still refers to the same physical
    location even if an index ordering were ever revisited.
    """
    return f"{lat:.7f}_{lon:.7f}"


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = gen.EARTH_RADIUS_M
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


# Node and edge attributes that the existing, unchanged map-reduction algorithm
# (generate_realistic_map_network.reduce_asset_graph_if_needed and its
# attrs_from_path helper) reads off the parent graph. Keeping this list explicit
# is what guarantees the controlled map_reduced comparator can be produced later
# without touching the reduction code.
MAP_REDUCTION_NODE_ATTRIBUTES = ("lat", "lon", "x_web", "y_web")
MAP_REDUCTION_EDGE_ATTRIBUTES = (
    "asset_id",
    "length",
    "diameter",
    "material",
    "roughness",
    "install_year",
    "leak_propensity",
    "geometry",
)


def load_parent_graph(parent_dir) -> nx.Graph:
    """Rebuild the generator-shaped parent graph from a written parent package.

    Returns a graph labelled 0..N-1 with the source at 0 and carrying every
    attribute in ``MAP_REDUCTION_NODE_ATTRIBUTES`` /
    ``MAP_REDUCTION_EDGE_ATTRIBUTES``, so the existing map-reduction algorithm can
    be run against it unchanged. This function performs no reduction.
    """
    import json

    parent_dir = Path(parent_dir)
    payload = json.loads((parent_dir / "parent_network.json").read_text(encoding="utf-8"))

    graph = nx.Graph()
    for node in payload["nodes"]:
        attributes = dict(
            lat=float(node["lat"]),
            lon=float(node["lon"]),
            x_web=float(gen.lonlat_to_web_mercator(node["lon"], node["lat"])[0]),
            y_web=float(gen.lonlat_to_web_mercator(node["lon"], node["lat"])[1]),
            parent_node_id=node["parent_node_id"],
            coordinate_key=node["coordinate_key"],
            source_asset_id=node.get("source_asset_id", ""),
        )
        # build_nodes_dataframe reads these to prefer the reservoir's real GIS
        # level over the synthetic surface for the source node, exactly as the
        # GIS-fed path does. Only the source node carries them.
        if node.get("elevation_source") == "gis_reservoir_TWL_m":
            attributes["source_twl_m"] = float(node["elevation_m_context_only"])
        elif node.get("elevation_source") == "gis_reservoir_Elevation_m":
            attributes["source_elevation_m"] = float(node["elevation_m_context_only"])
        graph.add_node(int(node["id"]), **attributes)
    for edge in payload["edges"]:
        graph.add_edge(
            int(edge["source"]),
            int(edge["target"]),
            asset_id=edge["representative_source_asset_id"],
            parent_pipe_id=edge["parent_pipe_id"],
            length=float(edge["length"]),
            diameter=float(edge["diameter"]),
            roughness=float(edge["roughness"]),
            material=str(edge["material"]),
            install_year=int(edge["install_year"]),
            age_years=int(edge["age_years"]),
            role=str(edge["role"]),
            leak_propensity=float(edge["leak_propensity"]),
            geometry=[(float(lon), float(lat)) for lon, lat in edge["geometry_lonlat"]],
            source_data="canonical_parent_network",
        )
    return graph


def records_dataframe(records) -> pd.DataFrame:
    """Flatten source records into a table for auditing and export."""
    rows = []
    for record in records:
        resolved = record.resolved
        rows.append(
            {
                "record_index": record.record_index,
                "feature_index": record.feature_index,
                "part_index": record.part_index,
                "source_asset_id": record.source_asset_id,
                "base_asset_id": record.base_asset_id,
                "status": record.status,
                "exclusion_reason": record.exclusion_reason,
                "u_raw": record.u_raw,
                "v_raw": record.v_raw,
                "vertex_count": record.vertex_count,
                "geometry_length_m": round(record.geometry_length_m, 4),
                "declared_length_m": (
                    None if record.declared_length_m is None else round(record.declared_length_m, 4)
                ),
                "length_source": record.length_source,
                "gis_diameter_mm": record.raw_diameter_mm,
                "gis_diameter_field": record.raw_diameter_field or "",
                "gis_material": record.raw_material or "",
                "gis_material_field": record.raw_material_field or "",
                "gis_install_year": record.raw_install_year,
                "gis_install_year_field": record.raw_install_year_field or "",
                "resolved_diameter_mm": resolved.get("diameter"),
                "resolved_material": resolved.get("material", ""),
                "resolved_install_year": resolved.get("install_year"),
                "resolved_roughness_c": resolved.get("roughness"),
                "resolved_role": resolved.get("role", ""),
                "diameter_is_real": resolved.get("diameter_is_real"),
                "material_is_real": resolved.get("material_is_real"),
                "install_year_is_real": resolved.get("install_year_is_real"),
            }
        )
    return pd.DataFrame(rows)
