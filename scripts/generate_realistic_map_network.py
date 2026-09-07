#!/usr/bin/env python3
"""Generate a map-backed research water network for Titahi Bay / Porirua.

The preferred workflow uses public Wellington Water / Porirua City Council
3-waters GIS asset layers for drinking-water pipe geometry and asset markers.
OpenStreetMap is used only as a basemap for plotting unless the water asset
service is unavailable and a road-proxy fallback is explicitly needed.

Outputs:
  - network_topology.png: report-ready static topology over a map/road basemap
  - network_topology.html: optional interactive Folium map
  - network.json: compatible with forward-model-refined/utils/loaders.py
  - nodes.csv, pipes.csv, sensor_nodes.csv, demand_timeseries.csv
  - leak_candidates.csv, leak_events.csv, metadata.json
  - validation_summary.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
import time
import textwrap
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

os.environ.setdefault(
    "MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "p4p-matplotlib-cache")
)

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
import requests
from matplotlib.lines import Line2D
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent if SCRIPT_DIR.name == "scripts" else SCRIPT_DIR
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from project_paths import add_project_paths

add_project_paths(include_root=True)

DEFAULT_OUTPUT_DIR = ROOT / "data" / "current" / "titahi_bay_gloaming_hill_n45_sensors12"

# Network-design identity: distinguishes the existing Titahi Bay / Gloaming
# Hill n45/s12 network (the current map/topology-driven reduction
# methodology every downstream workstream is validated against) from a
# future redesigned network, so outputs from the two designs cannot
# silently collide or overwrite one another. "map_reduced" preserves
# DEFAULT_OUTPUT_DIR exactly so every existing caller that omits
# --network-design/--output-dir is unaffected. "redesigned" is a
# structural placeholder only; it is not yet one of the eventual
# exact_reduced/heuristic_reduced scientific identities.
#
# The placeholder's output directory now lives under data/network_design/,
# which replaced the former data/redesigned/ scaffold. This is a path change
# only: no scientific behaviour of this generator changed, and "map_reduced"
# still resolves to DEFAULT_OUTPUT_DIR exactly as before. It deliberately does
# NOT point at data/network_design/titahi_bay_gloaming_hill/map_reduced/,
# because that slot is reserved for the controlled comparator produced by
# running this algorithm against the canonical parent
# (data/network_design/titahi_bay_gloaming_hill/parent/), not by a fresh
# GIS fetch.
NETWORK_DESIGN_CHOICES = ("map_reduced", "redesigned")
DEFAULT_NETWORK_DESIGN = "map_reduced"
NETWORK_DESIGN_OUTPUT_DIRS = {
    "map_reduced": DEFAULT_OUTPUT_DIR,
    # No size suffix: the redesigned network may change node/sensor counts.
    "redesigned": ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill" / "redesigned",
}
DEFAULT_PLACE = "Titahi Bay, Porirua, New Zealand"
# south, west, north, east; compact Titahi Bay / western Porirua extent.
DEFAULT_BBOX = (-41.1152, 174.8270, -41.0890, 174.8555)
EARTH_RADIUS_M = 6_378_137.0
USER_AGENT = "P4P-map-backed-network-generator/1.0 (research synthetic network)"
OSM_TILE_URL = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
WELLINGTON_WATER_MAPSERVER = (
    "https://gis.wellingtonwater.co.nz/server1/rest/services/"
    "Councils/PCC_3_Waters_Underground_Services/MapServer"
)
WELLINGTON_WATER_LAYERS = {
    "water_pipes": 13,
    "water_hydrants": 6,
    "water_valves": 7,
    "water_reservoirs_tanks": 8,
    "water_fittings_nodes": 12,
}
ASSET_DISCLAIMER = (
    "Research network from public PCC/Wellington Water GIS where available. "
    "Public GIS shows expected asset locations only and is not suitable for "
    "construction or operational use without field verification."
)
ROAD_PROXY_DISCLAIMER = (
    "Synthetic research network. Pipe alignments follow public road centrelines "
    "as a fallback proxy, not real utility assets."
)
PUBLIC_PROPERTY_EXCLUDE_KEYS = {
    "historic_id",
    "key",
    "location",
    "notes",
    "service_address",
    "tag_id",
}
PUBLIC_PROPERTY_EXCLUDE_FRAGMENTS = ("scada", "telemetry")


def sanitize_public_properties(props: dict) -> dict:
    """Drop operational/privacy-leaning public fields from derived research CSVs."""
    sanitized = {}
    for key, value in props.items():
        normalized = str(key).strip().lower().replace(" ", "_")
        if normalized in PUBLIC_PROPERTY_EXCLUDE_KEYS:
            continue
        if any(fragment in normalized for fragment in PUBLIC_PROPERTY_EXCLUDE_FRAGMENTS):
            continue
        sanitized[key] = value
    return sanitized


@dataclass(frozen=True)
class RoadLine:
    """A road centreline represented as (lon, lat) coordinates."""

    coords: tuple[tuple[float, float], ...]
    name: str = ""
    highway: str = ""


@dataclass(frozen=True)
class MaterialProfile:
    """Pipe material defaults for plausible synthetic attributes."""

    diameter_choices_mm: tuple[int, ...]
    age_range_years: tuple[int, int]
    hazen_williams_c: tuple[float, float]
    base_leak_weight: float


MATERIALS: dict[str, MaterialProfile] = {
    "CI": MaterialProfile((80, 100, 150, 200, 250), (65, 95), (95, 115), 4.0),
    "DI": MaterialProfile((100, 150, 200, 250, 300), (30, 65), (115, 130), 2.0),
    "AC": MaterialProfile((80, 100, 150, 200), (45, 75), (105, 120), 2.6),
    "PVC": MaterialProfile((50, 80, 100, 150, 200), (10, 35), (130, 145), 0.7),
    "HDPE": MaterialProfile((50, 80, 100, 150), (3, 20), (135, 150), 0.4),
    "Steel": MaterialProfile((150, 200, 250, 300, 400), (35, 80), (105, 125), 2.4),
}


def parse_bbox(raw: str | None) -> tuple[float, float, float, float]:
    if not raw:
        return DEFAULT_BBOX
    values = [float(part.strip()) for part in raw.split(",")]
    if len(values) != 4:
        raise ValueError("--bbox must be 'south,west,north,east'")
    south, west, north, east = values
    if south >= north or west >= east:
        raise ValueError("--bbox values must satisfy south<north and west<east")
    return south, west, north, east


def parse_keyword_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [part.strip() for part in raw.split(",") if part.strip()]


def lonlat_to_web_mercator(lon: float, lat: float) -> tuple[float, float]:
    lat = min(max(lat, -85.05112878), 85.05112878)
    x = EARTH_RADIUS_M * math.radians(lon)
    y = EARTH_RADIUS_M * math.log(math.tan(math.pi / 4.0 + math.radians(lat) / 2.0))
    return x, y


def web_mercator_to_lonlat(x: float, y: float) -> tuple[float, float]:
    lon = math.degrees(x / EARTH_RADIUS_M)
    lat = math.degrees(2.0 * math.atan(math.exp(y / EARTH_RADIUS_M)) - math.pi / 2.0)
    return lon, lat


def segment_length_m(coords: Iterable[tuple[float, float]]) -> float:
    points = list(coords)
    total = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(points[:-1], points[1:]):
        x1, y1 = lonlat_to_web_mercator(lon1, lat1)
        x2, y2 = lonlat_to_web_mercator(lon2, lat2)
        total += math.hypot(x2 - x1, y2 - y1)
    return total


def geocode_place(place: str) -> tuple[float, float, float, float] | None:
    """Resolve a place name through Nominatim when a custom place is supplied."""
    if place == DEFAULT_PLACE:
        return DEFAULT_BBOX

    query = urllib.parse.urlencode({"q": place, "format": "json", "limit": "1"})
    url = f"https://nominatim.openstreetmap.org/search?{query}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception:
        return None
    if not payload:
        return None
    south, north, west, east = [float(v) for v in payload[0]["boundingbox"]]
    return south, west, north, east


def fetch_overpass_roads(
    bbox: tuple[float, float, float, float],
    overpass_url: str,
    timeout: int,
) -> list[RoadLine]:
    """Download OSM highways inside the bounding box via Overpass JSON."""
    south, west, north, east = bbox
    query = f"""
    [out:json][timeout:{timeout}];
    (
      way["highway"]["highway"!~"motorway|trunk"]({south},{west},{north},{east});
    );
    (._;>;);
    out body;
    """
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    req = urllib.request.Request(
        overpass_url,
        data=data,
        headers={"User-Agent": USER_AGENT, "Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=timeout + 10) as response:
        payload = json.loads(response.read().decode("utf-8"))

    node_lookup: dict[int, tuple[float, float]] = {}
    ways: list[dict] = []
    for element in payload.get("elements", []):
        if element.get("type") == "node":
            node_lookup[int(element["id"])] = (float(element["lon"]), float(element["lat"]))
        elif element.get("type") == "way":
            ways.append(element)

    road_lines: list[RoadLine] = []
    for way in ways:
        coords = [node_lookup[node_id] for node_id in way.get("nodes", []) if node_id in node_lookup]
        if len(coords) < 2:
            continue
        tags = way.get("tags", {})
        highway = str(tags.get("highway", ""))
        if highway in {"footway", "cycleway", "path", "steps"}:
            continue
        road_lines.append(
            RoadLine(
                coords=tuple(coords),
                name=str(tags.get("name", "")),
                highway=highway,
            )
        )
    return road_lines


def normalize_service_url(service_url: str) -> str:
    return service_url.rstrip("/")


def arcgis_query_layer_geojson(
    service_url: str,
    layer_id: int,
    bbox: tuple[float, float, float, float],
    timeout: int,
    page_size: int = 2000,
) -> dict:
    """Query an ArcGIS layer as GeoJSON using a WGS84 envelope.

    ArcGIS MapServer layers advertise GeoJSON support for this PCC service.
    The function pages defensively even though the Titahi Bay bbox is usually
    small enough to fit in one response.
    """
    south, west, north, east = bbox
    url = f"{normalize_service_url(service_url)}/{layer_id}/query"
    headers = {"User-Agent": USER_AGENT}
    features: list[dict] = []
    offset = 0
    layer_crs: dict | None = None

    while True:
        params = {
            "f": "geojson",
            "where": "1=1",
            "outFields": "*",
            "returnGeometry": "true",
            "geometry": f"{west},{south},{east},{north}",
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4326",
            "spatialRel": "esriSpatialRelIntersects",
            "outSR": "4326",
            "resultOffset": offset,
            "resultRecordCount": page_size,
        }
        response = requests.get(url, params=params, headers=headers, timeout=timeout)
        if response.status_code >= 400:
            raise RuntimeError(
                f"ArcGIS layer {layer_id} GeoJSON query failed with HTTP {response.status_code}: "
                f"{response.text[:220]}"
            )
        payload = response.json()
        if "error" in payload:
            raise RuntimeError(f"ArcGIS layer {layer_id} GeoJSON query error: {payload['error']}")
        batch = payload.get("features", [])
        features.extend(batch)
        layer_crs = layer_crs or payload.get("crs")
        if len(batch) < page_size:
            break
        offset += page_size

    return {"type": "FeatureCollection", "features": features, "crs": layer_crs}


def arcgis_feature_to_geojson_feature(feature: dict) -> dict | None:
    """Convert a small subset of ArcGIS REST JSON features into GeoJSON."""
    geometry = feature.get("geometry") or {}
    properties = feature.get("attributes") or {}
    if "paths" in geometry:
        paths = geometry.get("paths") or []
        if len(paths) == 1:
            geo_geometry = {
                "type": "LineString",
                "coordinates": [[float(x), float(y)] for x, y, *_ in paths[0]],
            }
        else:
            geo_geometry = {
                "type": "MultiLineString",
                "coordinates": [
                    [[float(x), float(y)] for x, y, *_ in path]
                    for path in paths
                    if len(path) >= 2
                ],
            }
    elif "x" in geometry and "y" in geometry:
        geo_geometry = {"type": "Point", "coordinates": [float(geometry["x"]), float(geometry["y"])]}
    else:
        return None
    return {"type": "Feature", "properties": properties, "geometry": geo_geometry}


def arcgis_query_layer_json_as_geojson(
    service_url: str,
    layer_id: int,
    bbox: tuple[float, float, float, float],
    timeout: int,
    page_size: int = 2000,
) -> dict:
    """Query ArcGIS as Esri JSON and convert to GeoJSON.

    Some Wellington Water MapServer layers intermittently return HTTP 500 for
    ``f=geojson`` while still answering the standard ``f=json`` query shape.
    Keeping this fallback preserves the public GIS-first workflow.
    """
    south, west, north, east = bbox
    url = f"{normalize_service_url(service_url)}/{layer_id}/query"
    headers = {"User-Agent": USER_AGENT}
    features: list[dict] = []
    offset = 0

    while True:
        params = {
            "f": "json",
            "where": "1=1",
            "outFields": "*",
            "returnGeometry": "true",
            "geometry": f"{west},{south},{east},{north}",
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4326",
            "spatialRel": "esriSpatialRelIntersects",
            "outSR": "4326",
            "resultOffset": offset,
            "resultRecordCount": page_size,
        }
        response = requests.get(url, params=params, headers=headers, timeout=timeout)
        if response.status_code >= 400:
            raise RuntimeError(
                f"ArcGIS layer {layer_id} JSON query failed with HTTP {response.status_code}: "
                f"{response.text[:220]}"
            )
        payload = response.json()
        if "error" in payload:
            raise RuntimeError(f"ArcGIS layer {layer_id} JSON query error: {payload['error']}")
        batch = payload.get("features", [])
        for feature in batch:
            converted = arcgis_feature_to_geojson_feature(feature)
            if converted is not None:
                features.append(converted)
        if len(batch) < page_size:
            break
        offset += page_size

    return {"type": "FeatureCollection", "features": features, "crs": {"properties": {"name": "EPSG:4326"}}}


def query_arcgis_layer(
    service_url: str,
    layer_id: int,
    bbox: tuple[float, float, float, float],
    timeout: int,
) -> tuple[dict, str]:
    try:
        return arcgis_query_layer_geojson(service_url, layer_id, bbox, timeout=timeout), "geojson"
    except Exception as geojson_exc:
        try:
            payload = arcgis_query_layer_json_as_geojson(service_url, layer_id, bbox, timeout=timeout)
        except Exception as json_exc:
            raise RuntimeError(f"{geojson_exc}; JSON fallback also failed: {json_exc}") from json_exc
        payload["__query_warning__"] = f"GeoJSON query failed; used JSON fallback: {geojson_exc}"
        return payload, "json_fallback"


def fetch_wellington_water_layers(
    bbox: tuple[float, float, float, float],
    output_dir: Path,
    service_url: str,
    timeout: int,
) -> dict[str, dict]:
    """Fetch PCC drinking-water asset layers and save raw GeoJSON snapshots."""
    raw_dir = output_dir / "raw_gis"
    raw_dir.mkdir(parents=True, exist_ok=True)
    layers: dict[str, dict] = {}
    query_warnings: list[str] = []
    for layer_name, layer_id in WELLINGTON_WATER_LAYERS.items():
        try:
            payload, query_format = query_arcgis_layer(service_url, layer_id, bbox, timeout=timeout)
        except Exception as exc:
            if layer_name == "water_pipes":
                raise
            query_warnings.append(f"Optional ArcGIS layer {layer_name} ({layer_id}) query failed: {exc}")
            payload = {"type": "FeatureCollection", "features": []}
            query_format = "failed"
        warning = payload.pop("__query_warning__", None)
        if warning:
            query_warnings.append(f"{layer_name} ({layer_id}): {warning}")
        payload.setdefault("metadata", {})["query_format"] = query_format
        layers[layer_name] = payload
        with open(raw_dir / f"{layer_name}.geojson", "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
    layers["__query_warnings__"] = {"warnings": query_warnings}
    return layers


def load_local_gis_snapshot(snapshot_dir: Path, output_dir: Path) -> dict[str, dict]:
    """Load a previously captured public-GIS snapshot for reproducible offline runs."""
    snapshot_dir = Path(snapshot_dir)
    if not snapshot_dir.exists():
        raise FileNotFoundError(f"GIS snapshot directory does not exist: {snapshot_dir}")

    raw_dir = output_dir / "raw_gis"
    raw_dir.mkdir(parents=True, exist_ok=True)
    layers: dict[str, dict] = {}
    warnings: list[str] = [
        f"Using local public-GIS snapshot from {snapshot_dir}; no live ArcGIS query was made."
    ]
    for layer_name in WELLINGTON_WATER_LAYERS:
        path = snapshot_dir / f"{layer_name}.geojson"
        if not path.exists():
            if layer_name == "water_pipes":
                raise FileNotFoundError(f"Required water-main snapshot missing: {path}")
            warnings.append(f"Optional GIS snapshot layer missing: {path}")
            payload = {"type": "FeatureCollection", "features": []}
        else:
            with open(path, "r", encoding="utf-8") as handle:
                payload = json.load(handle)
        payload.setdefault("metadata", {})["query_format"] = "local_snapshot"
        layers[layer_name] = payload
        with open(raw_dir / f"{layer_name}.geojson", "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)
    layers["__query_warnings__"] = {"warnings": warnings}
    return layers


def feature_properties(feature: dict) -> dict:
    props = feature.get("properties") or {}
    return props if isinstance(props, dict) else {}


def geometry_type(feature: dict) -> str:
    geometry = feature.get("geometry") or {}
    return str(geometry.get("type") or "")


def line_parts_from_feature(feature: dict) -> list[list[tuple[float, float]]]:
    geometry = feature.get("geometry") or {}
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "LineString":
        return [[(float(lon), float(lat)) for lon, lat, *_ in coords]]
    if gtype == "MultiLineString":
        return [[(float(lon), float(lat)) for lon, lat, *_ in part] for part in coords]
    return []


def point_from_feature(feature: dict) -> tuple[float, float] | None:
    geometry = feature.get("geometry") or {}
    gtype = geometry.get("type")
    coords = geometry.get("coordinates") or []
    if gtype == "Point" and len(coords) >= 2:
        return float(coords[0]), float(coords[1])
    if gtype == "MultiPoint" and coords and len(coords[0]) >= 2:
        return float(coords[0][0]), float(coords[0][1])
    return None


def local_xy(lon: float, lat: float, lat0: float) -> tuple[float, float]:
    """Fast local metric coordinates suitable for snapping inside one suburb."""
    x = math.radians(lon) * EARTH_RADIUS_M * math.cos(math.radians(lat0))
    y = math.radians(lat) * EARTH_RADIUS_M
    return x, y


def line_length_local_m(coords: Iterable[tuple[float, float]]) -> float:
    points = list(coords)
    if len(points) < 2:
        return 0.0
    lat0 = float(np.mean([lat for _lon, lat in points]))
    total = 0.0
    for (lon1, lat1), (lon2, lat2) in zip(points[:-1], points[1:]):
        x1, y1 = local_xy(lon1, lat1, lat0)
        x2, y2 = local_xy(lon2, lat2, lat0)
        total += math.hypot(x2 - x1, y2 - y1)
    return total


def parse_float(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if math.isfinite(float(value)):
            return float(value)
        return None
    text = str(value).strip()
    if not text:
        return None
    cleaned = "".join(ch for ch in text if ch.isdigit() or ch in ".-")
    if cleaned in {"", "-", ".", "-."}:
        return None
    try:
        number = float(cleaned)
    except ValueError:
        return None
    return number if math.isfinite(number) else None


def parse_year(value: object) -> int | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)) and float(value) > 10_000_000_000:
        return time.gmtime(float(value) / 1000.0).tm_year
    text = str(value)
    for token in text.replace("/", "-").split("-"):
        if token.isdigit() and len(token) == 4:
            year = int(token)
            if 1850 <= year <= 2026:
                return year
    number = parse_float(value)
    if number is not None:
        year = int(number)
        if 1850 <= year <= 2026:
            return year
    return None


def first_present(props: dict, candidates: Iterable[str]) -> tuple[str | None, object | None]:
    lower_lookup = {key.lower(): key for key in props}
    for candidate in candidates:
        key = lower_lookup.get(candidate.lower())
        if key is not None and props.get(key) not in (None, ""):
            return key, props.get(key)
    return None, None


def extract_diameter_mm(props: dict) -> tuple[float | None, str | None]:
    key, value = first_present(
        props,
        (
            "Diameter_mm",
            "Nominal_Diameter",
            "Nominal_Diameter_mm",
            "Diameter",
            "DN",
            "Size",
            "Pipe_Diameter",
        ),
    )
    number = parse_float(value)
    if number is None or number <= 0:
        return None, None
    # If a service stores metres, convert to mm; most PCC fields are expected in mm.
    if number < 5:
        number *= 1000.0
    return float(number), key


def extract_length_m(props: dict, coords: list[tuple[float, float]]) -> tuple[float, str]:
    key, value = first_present(
        props,
        (
            "Length_m",
            "Shape__Length",
            "Shape_Length",
            "Measured_Length",
            "GIS_Length",
            "Length",
        ),
    )
    number = parse_float(value)
    if number is not None and number > 0:
        return float(number), str(key)
    return line_length_local_m(coords), "computed_geometry"


def extract_material(props: dict) -> tuple[str | None, str | None]:
    key, value = first_present(
        props,
        ("Material", "Pipe_Material", "Construction_Material", "PipeMaterial"),
    )
    if value is None:
        return None, None
    material = str(value).strip()
    return (material or None), key


def material_profile_name(material: str | None) -> str:
    text = (material or "").upper()
    if "HDPE" in text or "PE" in text or "POLY" in text:
        return "HDPE"
    if "PVC" in text or "UPVC" in text:
        return "PVC"
    if "DUCTILE" in text or text == "DI":
        return "DI"
    if "STEEL" in text:
        return "Steel"
    if "AC" in text or "ASBESTOS" in text:
        return "AC"
    if "CAST" in text or text == "CI":
        return "CI"
    return "PVC"


def roughness_for_material(material: str | None, rng: np.random.Generator) -> float:
    profile = MATERIALS[material_profile_name(material)]
    return float(rng.uniform(*profile.hazen_williams_c))


def impute_diameter_for_role(role: str, rng: np.random.Generator) -> int:
    if role == "trunk":
        return int(rng.choice((200, 250, 300, 400)))
    if role == "distribution":
        return int(rng.choice((100, 150, 200)))
    return int(rng.choice((50, 80, 100)))


def role_from_diameter(diameter_mm: float) -> str:
    if diameter_mm >= 250:
        return "trunk"
    if diameter_mm >= 100:
        return "distribution"
    return "local_service_proxy"


def build_asset_points_dataframe(layers: dict[str, dict]) -> pd.DataFrame:
    rows = []
    for layer_name in ("water_hydrants", "water_valves", "water_reservoirs_tanks", "water_fittings_nodes"):
        for feature in layers.get(layer_name, {}).get("features", []):
            point = point_from_feature(feature)
            if point is None:
                continue
            props = feature_properties(feature)
            public_props = sanitize_public_properties(props)
            asset_key, asset_id = first_present(props, ("Asset_ID", "AssetID", "OBJECTID", "GlobalID", "uid"))
            type_key, asset_type = first_present(props, ("Type", "Asset_Type", "System_Type", "Valve_Type"))
            rows.append(
                {
                    "asset_id": str(asset_id) if asset_id is not None else f"{layer_name}_{len(rows) + 1}",
                    "asset_layer": layer_name,
                    "asset_type": str(asset_type) if asset_type is not None else layer_name,
                    "longitude": point[0],
                    "latitude": point[1],
                    "source_field_asset_id": asset_key or "",
                    "properties_json": json.dumps(public_props, default=str),
                }
            )
    return pd.DataFrame(rows)


def nearest_graph_node(graph: nx.Graph, lon: float, lat: float) -> tuple[int | object, float]:
    x, y = lonlat_to_web_mercator(lon, lat)
    best_node = None
    best_distance = float("inf")
    for node, data in graph.nodes(data=True):
        distance = math.hypot(float(data["x_web"]) - x, float(data["y_web"]) - y)
        if distance < best_distance:
            best_node = node
            best_distance = distance
    return best_node, best_distance


def choose_asset_source_node(
    graph: nx.Graph,
    asset_points_df: pd.DataFrame,
    bbox: tuple[float, float, float, float],
    preferred_dma_keywords: Iterable[str] | None = None,
) -> object:
    if not asset_points_df.empty:
        reservoirs = asset_points_df[asset_points_df["asset_layer"] == "water_reservoirs_tanks"]
        if not reservoirs.empty:
            preferred_keywords = [keyword.lower() for keyword in (preferred_dma_keywords or []) if keyword]
            if preferred_keywords:
                preferred_rows = []
                for row in reservoirs.itertuples(index=False):
                    try:
                        props = json.loads(str(row.properties_json))
                    except json.JSONDecodeError:
                        props = {}
                    dma = str(props.get("DMA_Zone", "")).lower()
                    notes = str(props.get("Notes", "")).lower()
                    if any(keyword in dma or keyword in notes for keyword in preferred_keywords):
                        preferred_rows.append(row._asdict())
                if preferred_rows:
                    reservoirs = pd.DataFrame(preferred_rows)
            best = None
            best_score = float("inf")
            best_asset_id = ""
            best_props: dict = {}
            for row in reservoirs.itertuples(index=False):
                node, dist = nearest_graph_node(graph, float(row.longitude), float(row.latitude))
                if dist < best_score:
                    best = node
                    best_score = dist
                    best_asset_id = str(row.asset_id)
                    try:
                        best_props = json.loads(str(row.properties_json))
                    except json.JSONDecodeError:
                        best_props = {}
            if best is not None:
                graph.nodes[best]["source_asset_id"] = best_asset_id
                for field in ("TWL_m", "Elevation_m", "DMA_Zone", "Alias"):
                    value = best_props.get(field)
                    if value not in (None, ""):
                        graph.nodes[best][f"source_{field.lower()}"] = value
                return best
    return choose_source_node(graph, bbox)


def snap_endpoint(
    graph: nx.Graph,
    coord: tuple[float, float],
    snap_tolerance_m: float,
    lat0: float,
    next_node_id: list[int],
) -> int:
    lon, lat = coord
    x_local, y_local = local_xy(lon, lat, lat0)
    for node, data in graph.nodes(data=True):
        distance = math.hypot(float(data["x_local"]) - x_local, float(data["y_local"]) - y_local)
        if distance <= snap_tolerance_m:
            return int(node)

    node_id = next_node_id[0]
    next_node_id[0] += 1
    x_web, y_web = lonlat_to_web_mercator(lon, lat)
    graph.add_node(
        node_id,
        lon=float(lon),
        lat=float(lat),
        x_web=float(x_web),
        y_web=float(y_web),
        x_local=float(x_local),
        y_local=float(y_local),
    )
    return node_id


def build_graph_from_water_mains(
    layers: dict[str, dict],
    bbox: tuple[float, float, float, float],
    snap_tolerance_m: float,
    rng: np.random.Generator,
    preferred_source_dma_keywords: Iterable[str] | None = None,
) -> tuple[nx.Graph, pd.DataFrame, dict]:
    """Build an endpoint-snapped graph from public water-main polylines."""
    south, _west, north, _east = bbox
    lat0 = (south + north) / 2.0
    raw_graph = nx.Graph()
    next_node_id = [0]
    attribute_sources = {
        "length_m": {"real": 0, "computed": 0},
        "diameter_mm": {"real": 0, "imputed": 0},
        "material": {"real": 0, "imputed": 0},
        "install_year": {"real": 0, "imputed": 0},
        "geometry": {"real": 0, "imputed": 0},
    }

    for feature_index, feature in enumerate(layers.get("water_pipes", {}).get("features", []), start=1):
        props = feature_properties(feature)
        asset_key, raw_asset_id = first_present(props, ("Asset_ID", "AssetID", "OBJECTID", "GlobalID", "uid"))
        asset_id = str(raw_asset_id) if raw_asset_id not in (None, "") else f"WW_PIPE_{feature_index}"
        for part_index, coords in enumerate(line_parts_from_feature(feature), start=1):
            if len(coords) < 2:
                continue
            u = snap_endpoint(raw_graph, coords[0], snap_tolerance_m, lat0, next_node_id)
            v = snap_endpoint(raw_graph, coords[-1], snap_tolerance_m, lat0, next_node_id)
            if u == v:
                continue
            length_m, length_source = extract_length_m(props, coords)
            if length_m <= 0:
                continue
            diameter_mm, diameter_source = extract_diameter_mm(props)
            material, material_source = extract_material(props)
            install_key, install_value = first_present(
                props,
                ("Install_Year", "Year_Installed", "Date_Installed", "Install_Date", "Construction_Date"),
            )
            install_year = parse_year(install_value)

            real_diameter = diameter_mm is not None
            if diameter_mm is None:
                # Use a conservative local/distribution default until role is known.
                diameter_mm = float(rng.choice((80, 100, 150)))
            role = role_from_diameter(float(diameter_mm))
            if not real_diameter:
                diameter_mm = float(impute_diameter_for_role(role, rng))
            real_material = material is not None
            if material is None:
                material = material_for_role(role, rng)
            roughness = roughness_for_material(material, rng)
            real_install = install_year is not None
            if install_year is None:
                profile = MATERIALS[material_profile_name(material)]
                age = int(rng.integers(profile.age_range_years[0], profile.age_range_years[1] + 1))
                install_year = 2026 - age
            age_years = max(0, 2026 - int(install_year))
            profile = MATERIALS[material_profile_name(material)]
            leak_propensity = profile.base_leak_weight * (1.0 + age_years / 100.0) * (120.0 / max(float(diameter_mm), 50.0))

            edge_attrs = {
                "asset_id": asset_id if part_index == 1 else f"{asset_id}_{part_index}",
                "asset_id_source_field": asset_key or "",
                "length": float(length_m),
                "length_source": length_source,
                "diameter": float(diameter_mm),
                "diameter_source": diameter_source or "imputed_by_role",
                "material": str(material),
                "material_source": material_source or "imputed_by_role",
                "install_year": int(install_year),
                "install_year_source": install_key or "imputed_by_material_age",
                "age_years": int(age_years),
                "roughness": float(roughness),
                "role": role,
                "leak_propensity": float(leak_propensity),
                "geometry": coords,
                "source_properties": props,
                "source_data": "wellington_water_pcc_gis",
            }

            attribute_sources["length_m"]["real" if length_source != "computed_geometry" else "computed"] += 1
            attribute_sources["diameter_mm"]["real" if real_diameter else "imputed"] += 1
            attribute_sources["material"]["real" if real_material else "imputed"] += 1
            attribute_sources["install_year"]["real" if real_install else "imputed"] += 1
            attribute_sources["geometry"]["real"] += 1

            if raw_graph.has_edge(u, v):
                # Preserve a single hydraulic edge; prefer the shorter duplicate.
                if length_m < raw_graph[u][v]["length"]:
                    raw_graph[u][v].update(edge_attrs)
            else:
                raw_graph.add_edge(u, v, **edge_attrs)

    if raw_graph.number_of_edges() == 0:
        raise RuntimeError("No usable water-main polylines were returned by the public GIS service")

    largest = max(nx.connected_components(raw_graph), key=len)
    graph = raw_graph.subgraph(largest).copy()
    for node in graph.nodes:
        graph.nodes[node].pop("x_local", None)
        graph.nodes[node].pop("y_local", None)

    asset_points = build_asset_points_dataframe(layers)
    source = choose_asset_source_node(graph, asset_points, bbox, preferred_source_dma_keywords)
    mapping = {source: 0}
    remaining = [node for node in graph.nodes if node != source]
    remaining.sort(key=lambda n: (graph.nodes[n]["lat"], graph.nodes[n]["lon"]))
    mapping.update({node: idx for idx, node in enumerate(remaining, start=1)})
    graph = nx.relabel_nodes(graph, mapping, copy=True)
    metadata = {
        "raw_water_graph_nodes": raw_graph.number_of_nodes(),
        "raw_water_graph_edges": raw_graph.number_of_edges(),
        "largest_component_nodes": graph.number_of_nodes(),
        "largest_component_edges": graph.number_of_edges(),
        "snap_tolerance_m": snap_tolerance_m,
        "attribute_sources": attribute_sources,
    }
    return graph, asset_points, metadata


def reduce_asset_graph_if_needed(
    graph: nx.Graph,
    target_nodes: int,
    target_pipes: int | None,
    seed: int,
) -> nx.Graph:
    """Reduce a large real-asset graph while preserving paths along water mains."""
    if graph.number_of_nodes() <= target_nodes:
        return graph
    selected = farthest_point_nodes(graph, 0, target_nodes, seed)
    if 0 not in selected:
        selected.insert(0, 0)
    target_pipes = target_pipes or int(round(len(selected) * 1.35))
    target_pipes = max(len(selected) - 1, target_pipes)

    complete = nx.Graph()
    shortest_paths: dict[tuple[int, int], list[int]] = {}
    for u in selected:
        lengths, paths = nx.single_source_dijkstra(graph, u, weight="length")
        for v in selected:
            if u == v or v not in lengths:
                continue
            key = tuple(sorted((int(u), int(v))))
            if key in shortest_paths:
                continue
            complete.add_edge(int(u), int(v), weight=float(lengths[v]))
            shortest_paths[key] = [int(p) for p in paths[v]]

    reduced = nx.Graph()
    for node in selected:
        reduced.add_node(int(node), **graph.nodes[node])

    def attrs_from_path(path: list[int]) -> dict:
        geometry: list[tuple[float, float]] = []
        asset_ids = []
        lengths = []
        diameters = []
        materials = []
        roughnesses = []
        install_years = []
        leak_scores = []
        for a, b in zip(path[:-1], path[1:]):
            data = graph[a][b]
            part = list(data["geometry"])
            if geometry and part and geometry[-1] == part[0]:
                geometry.extend(part[1:])
            else:
                geometry.extend(part)
            asset_ids.append(str(data.get("asset_id", "")))
            lengths.append(float(data.get("length", line_length_local_m(part))))
            diameters.append(float(data.get("diameter", 100.0)))
            materials.append(str(data.get("material", "")))
            roughnesses.append(float(data.get("roughness", 130.0)))
            install_years.append(int(data.get("install_year", 2026)))
            leak_scores.append(float(data.get("leak_propensity", 1.0)))
        diameter = float(np.median(diameters)) if diameters else 100.0
        material = max(set(materials), key=materials.count) if materials else "Unknown"
        return {
            "asset_id": "+".join(asset_ids[:4]) + ("+..." if len(asset_ids) > 4 else ""),
            "aggregated_asset_ids": asset_ids,
            # Additive provenance only -- no aggregated value above or below is
            # affected. Recording the ordered path here is what lets a reduced
            # edge be traced back to the exact contiguous chain of input-graph
            # nodes/edges it was collapsed from, instead of being re-derived
            # geometrically afterwards. When the input graph is the canonical
            # parent, path_parent_node_ids/path_parent_pipe_ids resolve to
            # PN####/PP#### identities; for any other input graph they are
            # empty strings and the integer path_node_indices still apply.
            "path_node_indices": [int(p) for p in path],
            "path_parent_node_ids": [
                str(graph.nodes[p].get("parent_node_id", "")) for p in path
            ],
            "path_parent_pipe_ids": [
                str(graph[a][b].get("parent_pipe_id", ""))
                for a, b in zip(path[:-1], path[1:])
            ],
            "length": float(sum(lengths)),
            "length_source": "aggregated_real_pipe_lengths",
            "diameter": diameter,
            "diameter_source": "aggregated_median_real_or_imputed",
            "material": material,
            "material_source": "aggregated_mode_real_or_imputed",
            "install_year": int(np.median(install_years)) if install_years else 2026,
            "install_year_source": "aggregated_median_real_or_imputed",
            "age_years": max(0, 2026 - int(np.median(install_years))) if install_years else 0,
            "roughness": float(np.mean(roughnesses)) if roughnesses else 130.0,
            "role": role_from_diameter(diameter),
            "leak_propensity": float(np.mean(leak_scores)) if leak_scores else 1.0,
            "geometry": geometry,
            "source_data": "wellington_water_pcc_gis_reduced_path",
        }

    edge_pairs: set[tuple[int, int]] = set()

    def add_path_edge(u: int, v: int) -> None:
        key = tuple(sorted((int(u), int(v))))
        if key in edge_pairs:
            return
        path = shortest_paths.get(key)
        if not path or len(path) < 2:
            return
        reduced.add_edge(int(u), int(v), **attrs_from_path(path))
        edge_pairs.add(key)

    mst = nx.minimum_spanning_tree(complete, weight="weight")
    for u, v in mst.edges:
        add_path_edge(int(u), int(v))

    extras = sorted(
        (
            (float(data["weight"]), int(u), int(v))
            for u, v, data in complete.edges(data=True)
            if tuple(sorted((int(u), int(v)))) not in edge_pairs
        ),
        key=lambda item: item[0],
    )
    for _length, u, v in extras:
        if reduced.number_of_edges() >= target_pipes:
            break
        add_path_edge(u, v)

    remap = {0: 0}
    remaining = [node for node in reduced.nodes if node != 0]
    remaining.sort(key=lambda n: (reduced.nodes[n]["lat"], reduced.nodes[n]["lon"]))
    remap.update({node: idx for idx, node in enumerate(remaining, start=1)})
    return nx.relabel_nodes(reduced, remap, copy=True)


def fallback_road_proxy(bbox: tuple[float, float, float, float]) -> list[RoadLine]:
    """Small deterministic road proxy in real Titahi Bay coordinates.

    This is only used when Overpass is unavailable. It keeps the workflow
    reproducible offline, but metadata records that the geometry was not
    downloaded from OSM for that run.
    """
    south, west, north, east = bbox

    def pt(u: float, v: float) -> tuple[float, float]:
        return west + u * (east - west), south + v * (north - south)

    lines = [
        ("Main Road", [(0.15, 0.13), (0.25, 0.24), (0.34, 0.40), (0.43, 0.58), (0.55, 0.76), (0.70, 0.92)]),
        ("Dimock Street", [(0.30, 0.20), (0.42, 0.29), (0.54, 0.35), (0.70, 0.43), (0.88, 0.50)]),
        ("Te Pene Avenue", [(0.16, 0.42), (0.28, 0.45), (0.42, 0.48), (0.58, 0.50), (0.78, 0.57)]),
        ("Whitehouse Road", [(0.48, 0.12), (0.52, 0.26), (0.54, 0.42), (0.57, 0.61), (0.62, 0.80)]),
        ("Bay Drive", [(0.06, 0.20), (0.11, 0.31), (0.13, 0.47), (0.18, 0.64), (0.28, 0.82)]),
        ("Terrace Road", [(0.39, 0.66), (0.50, 0.68), (0.63, 0.70), (0.77, 0.75)]),
        ("South Crescent", [(0.21, 0.12), (0.31, 0.15), (0.42, 0.19), (0.49, 0.28)]),
        ("North Crescent", [(0.34, 0.83), (0.45, 0.78), (0.56, 0.75), (0.68, 0.76)]),
        ("Connector A", [(0.25, 0.24), (0.30, 0.33), (0.34, 0.40)]),
        ("Connector B", [(0.34, 0.40), (0.46, 0.38), (0.54, 0.35)]),
        ("Connector C", [(0.43, 0.58), (0.51, 0.55), (0.58, 0.50)]),
        ("Connector D", [(0.55, 0.76), (0.59, 0.68), (0.62, 0.80)]),
        ("Local 1", [(0.28, 0.45), (0.25, 0.55), (0.20, 0.68)]),
        ("Local 2", [(0.42, 0.48), (0.39, 0.58), (0.39, 0.66)]),
        ("Local 3", [(0.70, 0.43), (0.68, 0.54), (0.63, 0.70)]),
        ("Local 4", [(0.52, 0.26), (0.62, 0.22), (0.74, 0.21)]),
    ]
    return [RoadLine(tuple(pt(u, v) for u, v in coords), name=name, highway="residential") for name, coords in lines]


def build_road_graph(road_lines: list[RoadLine]) -> nx.Graph:
    """Build an undirected graph from road centreline vertices."""
    graph = nx.Graph()
    for line_idx, line in enumerate(road_lines):
        dense_coords: list[tuple[float, float]] = []
        for a, b in zip(line.coords[:-1], line.coords[1:]):
            segment_len = segment_length_m([a, b])
            steps = max(1, int(math.ceil(segment_len / 120.0)))
            for step in range(steps):
                t = step / steps
                point = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
                if not dense_coords or dense_coords[-1] != point:
                    dense_coords.append(point)
        if line.coords:
            dense_coords.append(line.coords[-1])

        for a, b in zip(dense_coords[:-1], dense_coords[1:]):
            u = (round(a[0], 7), round(a[1], 7))
            v = (round(b[0], 7), round(b[1], 7))
            length = segment_length_m([u, v])
            if length <= 0.0:
                continue
            for node, coord in ((u, a), (v, b)):
                x, y = lonlat_to_web_mercator(coord[0], coord[1])
                graph.add_node(node, lon=coord[0], lat=coord[1], x_web=x, y_web=y)
            attrs = {
                "length": length,
                "geometry": (u, v),
                "road_name": line.name,
                "highway": line.highway,
                "line_index": line_idx,
            }
            if graph.has_edge(u, v):
                if length < graph[u][v]["length"]:
                    graph[u][v].update(attrs)
            else:
                graph.add_edge(u, v, **attrs)
    if graph.number_of_nodes() == 0:
        raise RuntimeError("No usable road graph could be built")
    largest = max(nx.connected_components(graph), key=len)
    return graph.subgraph(largest).copy()


def synthetic_elevation(lat: float, lon: float, bbox: tuple[float, float, float, float]) -> float:
    """Fallback elevation model: coast lower west/south, hills higher east/north."""
    south, west, north, east = bbox
    eastness = (lon - west) / max(east - west, 1e-12)
    northness = (lat - south) / max(north - south, 1e-12)
    ridge = 8.0 + 42.0 * (0.62 * eastness + 0.38 * northness)
    local = 3.0 * math.sin(2.7 * math.pi * eastness) * math.cos(1.8 * math.pi * northness)
    return float(np.clip(ridge + local, 2.0, 62.0))


def choose_source_node(graph: nx.Graph, bbox: tuple[float, float, float, float]) -> object:
    xs = np.array([graph.nodes[n]["x_web"] for n in graph.nodes], dtype=float)
    ys = np.array([graph.nodes[n]["y_web"] for n in graph.nodes], dtype=float)
    cx, cy = float(xs.mean()), float(ys.mean())
    diag = max(float(np.hypot(xs.max() - xs.min(), ys.max() - ys.min())), 1.0)

    def score(node: object) -> float:
        data = graph.nodes[node]
        elev = synthetic_elevation(data["lat"], data["lon"], bbox)
        centrality_penalty = 10.0 * math.hypot(data["x_web"] - cx, data["y_web"] - cy) / diag
        return elev - centrality_penalty

    return max(graph.nodes, key=score)


def farthest_point_nodes(
    graph: nx.Graph,
    source: object,
    target_nodes: int,
    seed: int,
) -> list[object]:
    """Select spatially distributed road nodes, favouring intersections."""
    rng = np.random.default_rng(seed)
    all_nodes = list(graph.nodes)
    intersections = [n for n in all_nodes if graph.degree(n) != 2]
    candidates = intersections if len(intersections) >= target_nodes else all_nodes
    target_nodes = min(target_nodes, len(candidates))

    selected = [source]
    if source not in candidates:
        candidates.append(source)

    coords = {n: np.array([graph.nodes[n]["x_web"], graph.nodes[n]["y_web"]], dtype=float) for n in candidates}
    diagonal = max(
        float(
            np.hypot(
                max(v[0] for v in coords.values()) - min(v[0] for v in coords.values()),
                max(v[1] for v in coords.values()) - min(v[1] for v in coords.values()),
            )
        ),
        1.0,
    )

    while len(selected) < target_nodes:
        best_node = None
        best_score = -1.0
        for node in candidates:
            if node in selected:
                continue
            min_dist = min(float(np.linalg.norm(coords[node] - coords[s])) for s in selected)
            degree_bonus = 0.06 * graph.degree(node) * diagonal
            jitter = float(rng.uniform(0.0, 0.002 * diagonal))
            score = min_dist + degree_bonus + jitter
            if score > best_score:
                best_node = node
                best_score = score
        if best_node is None:
            break
        selected.append(best_node)
    return selected


def path_geometry(graph: nx.Graph, path: list[object]) -> list[tuple[float, float]]:
    coords: list[tuple[float, float]] = []
    for node in path:
        point = (float(graph.nodes[node]["lon"]), float(graph.nodes[node]["lat"]))
        if not coords or coords[-1] != point:
            coords.append(point)
    return coords


def reduce_to_water_graph(
    road_graph: nx.Graph,
    bbox: tuple[float, float, float, float],
    target_nodes: int,
    target_pipes: int | None,
    seed: int,
) -> tuple[nx.Graph, dict[object, int]]:
    """Build a connected reduced graph whose edges follow road shortest paths."""
    if target_nodes < 8:
        raise ValueError("--target-nodes must be at least 8")

    source = choose_source_node(road_graph, bbox)
    selected = farthest_point_nodes(road_graph, source, target_nodes, seed)
    if len(selected) < 3:
        raise RuntimeError("Not enough road nodes to build a reduced graph")

    target_pipes = target_pipes or int(round(len(selected) * 1.35))
    target_pipes = max(len(selected) - 1, target_pipes)

    complete = nx.Graph()
    shortest_paths: dict[tuple[object, object], list[object]] = {}
    for u in selected:
        lengths, paths = nx.single_source_dijkstra(road_graph, u, weight="length")
        for v in selected:
            if u == v or v not in lengths:
                continue
            key = tuple(sorted((u, v), key=repr))
            if key in shortest_paths:
                continue
            complete.add_edge(u, v, weight=float(lengths[v]))
            shortest_paths[key] = paths[v]

    if not nx.is_connected(complete):
        component = max(nx.connected_components(complete), key=len)
        selected = [n for n in selected if n in component]
        complete = complete.subgraph(component).copy()

    reduced = nx.Graph()
    for node in selected:
        data = road_graph.nodes[node]
        reduced.add_node(
            node,
            lon=float(data["lon"]),
            lat=float(data["lat"]),
            x_web=float(data["x_web"]),
            y_web=float(data["y_web"]),
        )

    mst = nx.minimum_spanning_tree(complete, weight="weight")
    edge_pairs: set[tuple[object, object]] = set()

    def add_reduced_edge(u: object, v: object) -> None:
        key = tuple(sorted((u, v), key=repr))
        if key in edge_pairs:
            return
        path = shortest_paths.get(key)
        if not path:
            return
        geom = path_geometry(road_graph, path)
        reduced.add_edge(u, v, length=segment_length_m(geom), geometry=geom)
        edge_pairs.add(key)

    for u, v in mst.edges:
        add_reduced_edge(u, v)

    extras = sorted(
        (
            (float(data["weight"]), u, v)
            for u, v, data in complete.edges(data=True)
            if tuple(sorted((u, v), key=repr)) not in edge_pairs
        ),
        key=lambda item: item[0],
    )
    for _length, u, v in extras:
        if reduced.number_of_edges() >= target_pipes:
            break
        if reduced.degree(u) >= 4 or reduced.degree(v) >= 4:
            continue
        add_reduced_edge(u, v)

    for _length, u, v in extras:
        if reduced.number_of_edges() >= target_pipes:
            break
        add_reduced_edge(u, v)

    if not nx.is_connected(reduced):
        raise RuntimeError("Reduced water graph is not connected")

    # Stable integer IDs: selected source is always node 0.
    source_in_reduced = source if source in reduced else max(reduced.nodes, key=lambda n: synthetic_elevation(reduced.nodes[n]["lat"], reduced.nodes[n]["lon"], bbox))
    remaining = [n for n in reduced.nodes if n != source_in_reduced]
    remaining.sort(key=lambda n: (reduced.nodes[n]["lat"], reduced.nodes[n]["lon"]))
    mapping = {source_in_reduced: 0}
    mapping.update({node: idx for idx, node in enumerate(remaining, start=1)})
    return nx.relabel_nodes(reduced, mapping, copy=True), mapping


def choose_sensor_nodes(graph: nx.Graph, count: int, seed: int) -> list[int]:
    """Topology-aware sensor placement: high betweenness plus spatial spread."""
    candidates = [n for n in sorted(graph.nodes) if n != 0]
    if count <= 0 or count >= len(candidates):
        return candidates

    bet = nx.betweenness_centrality(graph, weight="length", normalized=True)
    first = max(candidates, key=lambda n: (bet.get(n, 0.0), graph.degree(n), -n))
    selected = [first]
    rng = np.random.default_rng(seed + 17)
    coords = {n: np.array([graph.nodes[n]["x_web"], graph.nodes[n]["y_web"]], dtype=float) for n in candidates}
    while len(selected) < count:
        best_node = None
        best_score = -1.0
        for node in candidates:
            if node in selected:
                continue
            min_dist = min(float(np.linalg.norm(coords[node] - coords[s])) for s in selected)
            score = min_dist * (1.0 + bet.get(node, 0.0)) + float(rng.uniform(0.0, 1e-6))
            if score > best_score:
                best_node = node
                best_score = score
        if best_node is None:
            break
        selected.append(best_node)
    return sorted(selected)


def material_for_role(role: str, rng: np.random.Generator) -> str:
    if role == "trunk":
        return str(rng.choice(("CI", "DI", "Steel", "AC"), p=(0.24, 0.34, 0.28, 0.14)))
    if role == "distribution":
        return str(rng.choice(("CI", "DI", "AC", "PVC"), p=(0.26, 0.26, 0.22, 0.26)))
    return str(rng.choice(("CI", "AC", "PVC", "HDPE"), p=(0.16, 0.18, 0.46, 0.20)))


def nz_residential_diurnal_pattern() -> np.ndarray:
    pattern = np.array(
        [0.50, 0.45, 0.42, 0.40, 0.45, 0.70, 1.35, 1.85, 1.55, 1.15, 0.95, 0.90,
         0.95, 0.98, 1.00, 1.08, 1.28, 1.75, 1.95, 1.55, 1.15, 0.90, 0.72, 0.58],
        dtype=float,
    )
    return pattern / pattern.mean()


def build_nodes_dataframe(
    graph: nx.Graph,
    bbox: tuple[float, float, float, float],
    sensor_nodes: list[int],
    population: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    x_min = min(float(graph.nodes[n]["x_web"]) for n in graph.nodes)
    y_min = min(float(graph.nodes[n]["y_web"]) for n in graph.nodes)
    consumers = [n for n in sorted(graph.nodes) if n != 0]
    weights = rng.lognormal(mean=0.0, sigma=0.40, size=len(consumers))
    people_by_node = np.maximum(1, np.rint(weights / weights.sum() * population).astype(int))
    people_by_node[-1] += population - int(people_by_node.sum())
    people_lookup = dict(zip(consumers, people_by_node))

    rows = []
    total_lps = 0.0
    for node in sorted(graph.nodes):
        data = graph.nodes[node]
        elev = synthetic_elevation(float(data["lat"]), float(data["lon"]), bbox)
        if node == 0:
            node_type = "source"
            people = 0
            base_lps = 0.0
            source_twl = data.get("source_twl_m")
            source_elev = data.get("source_elevation_m")
            if source_twl not in (None, ""):
                elev = float(source_twl)
            elif source_elev not in (None, ""):
                elev = float(source_elev)
            else:
                elev = max(elev, 58.0)
        else:
            node_type = "sensor" if node in sensor_nodes else "demand"
            people = int(people_lookup[node])
            base_lps = max(0.0001, people * float(rng.normal(225.0, 18.0)) / 86400.0)
            total_lps += base_lps
        rows.append(
            {
                "node_id": f"N{node}",
                "node_index": int(node),
                "node_type": node_type,
                "is_source": bool(node == 0),
                "is_sensor": bool(node in sensor_nodes),
                "latitude": round(float(data["lat"]), 8),
                "longitude": round(float(data["lon"]), 8),
                "x_web_mercator": round(float(data["x_web"]), 3),
                "y_web_mercator": round(float(data["y_web"]), 3),
                "x_m": round(float(data["x_web"]) - x_min, 3),
                "y_m": round(float(data["y_web"]) - y_min, 3),
                "elevation_m": round(float(elev), 3),
                "population_equivalent": people,
                "base_demand_lps": round(float(base_lps), 6),
                "base_demand_m3s": round(float(base_lps) / 1000.0, 9),
                "source_asset_id": str(data.get("source_asset_id", "")),
            }
        )

    rows[0]["base_demand_lps"] = round(-total_lps, 6)
    rows[0]["base_demand_m3s"] = round(-total_lps / 1000.0, 9)
    return pd.DataFrame(rows)


def build_pipes_dataframe(graph: nx.Graph, rng: np.random.Generator) -> pd.DataFrame:
    centrality = nx.edge_betweenness_centrality(graph, weight="length", normalized=True)
    max_centrality = max(centrality.values(), default=1.0)
    rows = []
    for pipe_index, (u, v, data) in enumerate(sorted(graph.edges(data=True)), start=1):
        raw_cent = centrality.get((u, v), centrality.get((v, u), 0.0))
        edge_cent = raw_cent / max(max_centrality, 1e-12)
        role = data.get("role")
        if role is None:
            if u == 0 or v == 0 or edge_cent > 0.70:
                role = "trunk"
            elif edge_cent > 0.35:
                role = "distribution"
            else:
                role = "local_service_proxy"

        diameter_mm = parse_float(data.get("diameter"))
        diameter_source = str(data.get("diameter_source", ""))
        if diameter_mm is None or diameter_mm <= 0:
            diameter_mm = float(impute_diameter_for_role(str(role), rng))
            diameter_source = "imputed_by_role"

        material = data.get("material")
        material_source = str(data.get("material_source", ""))
        if material in (None, ""):
            material = material_for_role(str(role), rng)
            material_source = "imputed_by_role"

        install_year = parse_year(data.get("install_year"))
        install_year_source = str(data.get("install_year_source", ""))
        if install_year is None:
            profile = MATERIALS[material_profile_name(str(material))]
            age_years = int(rng.integers(profile.age_range_years[0], profile.age_range_years[1] + 1))
            install_year = 2026 - age_years
            install_year_source = "imputed_by_material_age"
        age_years = max(0, 2026 - int(install_year))

        roughness = parse_float(data.get("roughness"))
        if roughness is None or roughness <= 0:
            roughness = roughness_for_material(str(material), rng)
        profile = MATERIALS[material_profile_name(str(material))]
        leak_propensity = parse_float(data.get("leak_propensity"))
        if leak_propensity is None or leak_propensity <= 0:
            leak_propensity = profile.base_leak_weight * (1.0 + age_years / 100.0) * (120.0 / max(diameter_mm, 50.0))
        geometry = data.get("geometry")
        if not geometry:
            geometry = [
                (float(graph.nodes[u]["lon"]), float(graph.nodes[u]["lat"])),
                (float(graph.nodes[v]["lon"]), float(graph.nodes[v]["lat"])),
            ]
        source_asset_id = str(data.get("asset_id", f"P{pipe_index}"))
        graph[u][v].update(
            pipe_id=f"P{pipe_index}",
            role=role,
            diameter=diameter_mm,
            roughness=roughness,
            material=material,
            install_year=install_year,
            age_years=age_years,
            leak_propensity=leak_propensity,
        )
        rows.append(
            {
                "pipe_id": f"P{pipe_index}",
                "source_asset_id": source_asset_id,
                "source": int(u),
                "target": int(v),
                "from_node": f"N{u}",
                "to_node": f"N{v}",
                "role": role,
                "length_m": round(float(data["length"]), 3),
                "diameter_mm": round(float(diameter_mm), 3),
                "diameter_source": diameter_source or "synthetic",
                "hazen_williams_c": round(roughness, 3),
                "material": material,
                "material_source": material_source or "synthetic",
                "age_years": age_years,
                "install_year": install_year,
                "install_year_source": install_year_source or "synthetic",
                "leak_propensity": round(float(leak_propensity), 5),
                "length_source": str(data.get("length_source", "computed_geometry")),
                "source_data": str(data.get("source_data", "synthetic")),
                "aggregated_asset_ids": json.dumps(data.get("aggregated_asset_ids", [source_asset_id])),
                "geometry_lonlat": json.dumps(geometry),
            }
        )
    return pd.DataFrame(rows)


def generate_demand_timeseries(nodes_df: pd.DataFrame, days: int, rng: np.random.Generator) -> pd.DataFrame:
    pattern = nz_residential_diurnal_pattern()
    records = []
    for hour in range(days * 24):
        multiplier = pattern[hour % 24] * float(rng.normal(1.0, 0.035))
        row = {"hour": hour, "clock_time": f"{hour % 24:02d}:00"}
        total = 0.0
        for item in nodes_df.sort_values("node_index").itertuples(index=False):
            col = f"N{int(item.node_index)}"
            if item.is_source:
                continue
            value = max(0.0, float(item.base_demand_lps) * multiplier)
            row[col] = round(value, 6)
            total += value
        row["N0"] = round(-total, 6)
        records.append(row)
    columns = ["hour", "clock_time"] + [f"N{i}" for i in sorted(nodes_df["node_index"].astype(int))]
    return pd.DataFrame(records)[columns]


def generate_leak_tables(
    graph: nx.Graph,
    pipes_df: pd.DataFrame,
    days: int,
    candidate_count: int,
    true_leak_count: int,
    rng: np.random.Generator,
    total_demand_lps: float,
    target_leakage_fraction: float = 0.22,
    candidate_leak_rate_min_lps: float = 0.002,
    candidate_leak_rate_max_lps: float = 0.08,
    candidate_leak_rate_median_lps: float = 0.018,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if candidate_leak_rate_min_lps <= 0.0:
        raise ValueError("--candidate-leak-rate-min-lps must be positive")
    if candidate_leak_rate_max_lps <= candidate_leak_rate_min_lps:
        raise ValueError("--candidate-leak-rate-max-lps must be greater than --candidate-leak-rate-min-lps")
    if not (candidate_leak_rate_min_lps <= candidate_leak_rate_median_lps <= candidate_leak_rate_max_lps):
        raise ValueError("--candidate-leak-rate-median-lps must sit within the configured min/max bounds")

    weights = np.asarray(pipes_df["leak_propensity"], dtype=float)
    weights = weights / weights.sum()
    candidate_count = min(candidate_count, len(pipes_df))
    candidate_idxs = rng.choice(np.arange(len(pipes_df)), size=candidate_count, replace=False, p=weights)

    candidate_rows = []
    for idx in candidate_idxs:
        pipe = pipes_df.iloc[int(idx)]
        rate_lps = float(
            np.clip(
                rng.lognormal(mean=np.log(candidate_leak_rate_median_lps), sigma=0.55),
                candidate_leak_rate_min_lps,
                candidate_leak_rate_max_lps,
            )
        )
        candidate_rows.append(
            {
                "candidate_id": f"C{len(candidate_rows) + 1}",
                "pipe_id": pipe.pipe_id,
                "node_id": pipe.to_node,
                "node_index": int(pipe.target),
                "nominal_leak_rate_lps": round(rate_lps, 5),
                "nominal_leak_rate_m3s": round(rate_lps / 1000.0, 9),
            }
        )
    candidates_df = pd.DataFrame(candidate_rows)

    true_leak_count = min(true_leak_count, len(candidates_df))
    true_idxs = rng.choice(np.arange(len(candidates_df)), size=true_leak_count, replace=False)
    events = []
    for idx in true_idxs:
        candidate = candidates_df.iloc[int(idx)]
        leak_type = "Burst" if len(events) == 0 else "SlowLeak"
        nominal_lps = float(candidate.nominal_leak_rate_lps)
        if leak_type == "Burst":
            duration_h = float(rng.uniform(1.0, min(18.0, days * 24.0)))
            stress_floor_lps = min(candidate_leak_rate_max_lps, max(0.03, nominal_lps * 1.5))
            if stress_floor_lps >= candidate_leak_rate_max_lps:
                flow_lps = float(candidate_leak_rate_max_lps)
            else:
                flow_lps = float(rng.uniform(stress_floor_lps, candidate_leak_rate_max_lps))
        else:
            duration_h = float(rng.uniform(days * 8.0, days * 24.0))
            moderate_upper_lps = min(candidate_leak_rate_max_lps, 0.03)
            flow_lps = float(
                np.clip(
                    nominal_lps * rng.uniform(0.6, 1.4),
                    candidate_leak_rate_min_lps,
                    moderate_upper_lps,
                )
            )
        start_h = float(rng.uniform(0.0, max(1.0, days * 24.0 - duration_h)))
        events.append(
            {
                "leak_id": f"L{len(events) + 1}",
                "candidate_id": candidate.candidate_id,
                "pipe_id": candidate.pipe_id,
                "node_id": candidate.node_id,
                "node_index": int(candidate.node_index),
                "start_time_h": round(start_h, 3),
                "end_time_h": round(start_h + duration_h, 3),
                "flow_rate_lps": round(flow_lps, 5),
                "flow_rate_m3s": round(flow_lps / 1000.0, 9),
                "leak_type": leak_type,
            }
        )
    events_df = pd.DataFrame(events)
    if not events_df.empty and total_demand_lps > 0.0:
        demand_volume_l = float(total_demand_lps) * 3600.0 * 24.0 * float(days)
        target_leak_volume_l = demand_volume_l * target_leakage_fraction / max(1e-9, 1.0 - target_leakage_fraction)
        durations_h = events_df["end_time_h"].astype(float) - events_df["start_time_h"].astype(float)
        raw_leak_volume_l = float((events_df["flow_rate_lps"].astype(float) * durations_h * 3600.0).sum())
        if raw_leak_volume_l > 0.0:
            scale = float(np.clip(target_leak_volume_l / raw_leak_volume_l, 0.05, 2.5))
            events_df["flow_rate_lps"] = (
                events_df["flow_rate_lps"].astype(float) * scale
            ).clip(candidate_leak_rate_min_lps, candidate_leak_rate_max_lps).round(5)
            events_df["flow_rate_m3s"] = (events_df["flow_rate_lps"].astype(float) / 1000.0).round(9)
            events_df["calibration_scale"] = round(scale, 5)
            events_df["calibration_clipped_to_lps_bounds"] = bool(
                (events_df["flow_rate_lps"].astype(float) <= candidate_leak_rate_min_lps).any()
                or (events_df["flow_rate_lps"].astype(float) >= candidate_leak_rate_max_lps).any()
            )
            durations_h = events_df["end_time_h"].astype(float) - events_df["start_time_h"].astype(float)
            calibrated_volume_l = float((events_df["flow_rate_lps"].astype(float) * durations_h * 3600.0).sum())
            events_df["target_leakage_fraction"] = round(target_leakage_fraction, 5)
            events_df["calibrated_event_leakage_fraction"] = round(
                calibrated_volume_l / max(demand_volume_l + calibrated_volume_l, 1e-9),
                5,
            )
    return candidates_df, events_df


def build_network_json(
    graph: nx.Graph,
    nodes_df: pd.DataFrame,
    pipes_df: pd.DataFrame,
    sensor_nodes: list[int],
    bbox: tuple[float, float, float, float],
    metadata: dict,
) -> dict:
    demands = np.zeros(len(nodes_df), dtype=float)
    node_rows = {}
    for row in nodes_df.itertuples(index=False):
        demands[int(row.node_index)] = float(row.base_demand_m3s)
        node_rows[int(row.node_index)] = row

    nodes = []
    for node in sorted(graph.nodes):
        row = node_rows[int(node)]
        nodes.append(
            {
                "id": int(node),
                "type": "Reservoir" if node == 0 else ("Sensor" if node in sensor_nodes else "Junction"),
                "demand": float(demands[int(node)]),
                "x": float(row.x_m),
                "y": float(row.y_m),
                "lat": float(row.latitude),
                "lon": float(row.longitude),
                "elevation_m": float(row.elevation_m),
                "source_asset_id": str(getattr(row, "source_asset_id", "")),
            }
        )

    edges = []
    for pipe in pipes_df.sort_values("pipe_id").itertuples(index=False):
        edges.append(
            {
                "source": int(pipe.source),
                "target": int(pipe.target),
                "length": float(pipe.length_m),
                "diameter": float(pipe.diameter_mm),
                "roughness": float(pipe.hazen_williams_c),
                "pipe_id": pipe.pipe_id,
                "role": pipe.role,
                "material": pipe.material,
                "age_years": int(pipe.age_years),
                "geometry_lonlat": json.loads(pipe.geometry_lonlat),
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
            "generator": "scripts/generate_realistic_map_network.py",
            "disclaimer": metadata.get("disclaimer", ASSET_DISCLAIMER),
            "bbox_south_west_north_east": list(bbox),
            "crs": {"geographic": "EPSG:4326", "plot": "EPSG:3857"},
            "source_node": 0,
            "sensor_nodes": [int(n) for n in sensor_nodes],
            "demands": demands.tolist(),
        },
    }


def deg2num(lat_deg: float, lon_deg: float, zoom: int) -> tuple[int, int]:
    lat_rad = math.radians(lat_deg)
    n = 2.0 ** zoom
    xtile = int((lon_deg + 180.0) / 360.0 * n)
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    return xtile, ytile


def num2deg(xtile: int, ytile: int, zoom: int) -> tuple[float, float]:
    n = 2.0 ** zoom
    lon_deg = xtile / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(math.pi * (1.0 - 2.0 * ytile / n)))
    return math.degrees(lat_rad), lon_deg


def fetch_osm_tile(x: int, y: int, z: int, cache_dir: Path) -> Image.Image | None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    tile_path = cache_dir / str(z) / str(x) / f"{y}.png"
    if tile_path.exists():
        return Image.open(tile_path).convert("RGBA")
    url = OSM_TILE_URL.format(z=z, x=x, y=y)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=20) as response:
            content = response.read()
    except Exception:
        return None
    tile_path.parent.mkdir(parents=True, exist_ok=True)
    tile_path.write_bytes(content)
    time.sleep(0.08)
    return Image.open(tile_path).convert("RGBA")


def build_osm_basemap(
    bbox: tuple[float, float, float, float],
    zoom: int,
    cache_dir: Path,
) -> tuple[np.ndarray, tuple[float, float, float, float]] | None:
    south, west, north, east = bbox
    x_min, y_max = deg2num(north, west, zoom)
    x_max, y_min = deg2num(south, east, zoom)
    xs = list(range(x_min, x_max + 1))
    ys = list(range(y_max, y_min + 1))
    if len(xs) * len(ys) > 80:
        return None

    canvas = Image.new("RGBA", (256 * len(xs), 256 * len(ys)), (255, 255, 255, 255))
    for ix, x in enumerate(xs):
        for iy, y in enumerate(ys):
            tile = fetch_osm_tile(x, y, zoom, cache_dir)
            if tile is None:
                return None
            canvas.paste(tile, (ix * 256, iy * 256))

    top_lat, left_lon = num2deg(x_min, y_max, zoom)
    bottom_lat, right_lon = num2deg(x_max + 1, y_min + 1, zoom)
    left_x, bottom_y = lonlat_to_web_mercator(left_lon, bottom_lat)
    right_x, top_y = lonlat_to_web_mercator(right_lon, top_lat)
    return np.asarray(canvas), (left_x, right_x, bottom_y, top_y)


def add_scale_bar(ax: plt.Axes, extent: tuple[float, float, float, float]) -> None:
    x0, x1, y0, y1 = extent
    width = x1 - x0
    length = 500.0 if width > 1600 else 250.0
    sx = x0 + width * 0.06
    sy = y0 + (y1 - y0) * 0.06
    ax.plot([sx, sx + length], [sy, sy], color="black", linewidth=4, solid_capstyle="butt")
    ax.text(sx + length / 2.0, sy + (y1 - y0) * 0.018, f"{int(length)} m", ha="center", va="bottom", fontsize=9)


def padded_square_extent(
    xs: Iterable[float],
    ys: Iterable[float],
    min_padding_m: float = 180.0,
    padding_fraction: float = 0.11,
) -> tuple[float, float, float, float]:
    x_arr = np.asarray(list(xs), dtype=float)
    y_arr = np.asarray(list(ys), dtype=float)
    if x_arr.size == 0 or y_arr.size == 0:
        raise ValueError("Cannot build plot extent without coordinates")
    x_min, x_max = float(np.nanmin(x_arr)), float(np.nanmax(x_arr))
    y_min, y_max = float(np.nanmin(y_arr)), float(np.nanmax(y_arr))
    span = max(x_max - x_min, y_max - y_min, 500.0)
    padding = max(min_padding_m, span * padding_fraction)
    half_span = span / 2.0 + padding
    cx = (x_min + x_max) / 2.0
    cy = (y_min + y_max) / 2.0
    return cx - half_span, cx + half_span, cy - half_span, cy + half_span


def extent_to_bbox(extent: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
    left_x, right_x, bottom_y, top_y = extent
    west, south = web_mercator_to_lonlat(left_x, bottom_y)
    east, north = web_mercator_to_lonlat(right_x, top_y)
    return south, west, north, east


def plot_network_topology(
    graph: nx.Graph,
    road_lines: list[RoadLine],
    nodes_df: pd.DataFrame,
    pipes_df: pd.DataFrame,
    sensor_nodes: list[int],
    leak_candidates: pd.DataFrame,
    leak_events: pd.DataFrame,
    asset_points_df: pd.DataFrame | None,
    bbox: tuple[float, float, float, float],
    output_png: Path,
    tile_zoom: int,
    cache_dir: Path,
    title: str,
    disclaimer: str,
) -> tuple[bool, str | None]:
    output_png.parent.mkdir(parents=True, exist_ok=True)
    network_xs = nodes_df["x_web_mercator"].astype(float).tolist()
    network_ys = nodes_df["y_web_mercator"].astype(float).tolist()
    for _u, _v, data in graph.edges(data=True):
        for lon, lat in data.get("geometry", []):
            x, y = lonlat_to_web_mercator(lon, lat)
            network_xs.append(x)
            network_ys.append(y)
    focused_extent = padded_square_extent(network_xs, network_ys)

    fig, ax = plt.subplots(figsize=(11.4, 10.2), constrained_layout=True)
    basemap_status = "osm_tiles"
    basemap = build_osm_basemap(extent_to_bbox(focused_extent), tile_zoom, cache_dir)
    if basemap is None:
        basemap = build_osm_basemap(bbox, tile_zoom, cache_dir)
    if basemap is not None:
        image, image_extent = basemap
        ax.imshow(image, extent=image_extent, origin="upper", alpha=0.73, zorder=0)
        plot_extent = (
            max(focused_extent[0], image_extent[0]),
            min(focused_extent[1], image_extent[1]),
            max(focused_extent[2], image_extent[2]),
            min(focused_extent[3], image_extent[3]),
        )
        if plot_extent[0] >= plot_extent[1] or plot_extent[2] >= plot_extent[3]:
            plot_extent = image_extent
    else:
        basemap_status = "road_lines_only"
        ax.set_facecolor("#f2f2ef")
        plot_extent = focused_extent

    left_x, right_x, bottom_y, top_y = plot_extent

    if basemap is None:
        for line in road_lines:
            xy = [lonlat_to_web_mercator(lon, lat) for lon, lat in line.coords]
            ax.plot([p[0] for p in xy], [p[1] for p in xy], color="#9d9d9d", linewidth=0.7, alpha=0.50, zorder=1)

    role_style = {
        "trunk": ("#0037b3", 4.6),
        "distribution": ("#0b57d0", 3.5),
        "local_service_proxy": ("#3f8cff", 2.2),
    }
    edge_lookup = {row.pipe_id: row for row in pipes_df.itertuples(index=False)}
    for _u, _v, data in graph.edges(data=True):
        pipe = edge_lookup[data["pipe_id"]]
        color, width = role_style.get(pipe.role, ("#064ee4", 2.5))
        xy = [lonlat_to_web_mercator(lon, lat) for lon, lat in data["geometry"]]
        ax.plot(
            [p[0] for p in xy],
            [p[1] for p in xy],
            color="white",
            linewidth=width + 2.2,
            alpha=0.78,
            solid_capstyle="round",
            zorder=2,
        )
        ax.plot([p[0] for p in xy], [p[1] for p in xy], color=color, linewidth=width, alpha=0.96, zorder=3)

    x_by_node = {int(row.node_index): float(row.x_web_mercator) for row in nodes_df.itertuples(index=False)}
    y_by_node = {int(row.node_index): float(row.y_web_mercator) for row in nodes_df.itertuples(index=False)}
    node_ids = [int(n) for n in graph.nodes]
    demand_nodes = [n for n in node_ids if n != 0 and n not in sensor_nodes]
    ax.scatter(
        [x_by_node[n] for n in demand_nodes],
        [y_by_node[n] for n in demand_nodes],
        s=22,
        c="#111111",
        edgecolors="white",
        linewidths=0.35,
        alpha=0.86,
        zorder=5,
    )
    ax.scatter([x_by_node[0]], [y_by_node[0]], s=190, c="#ff4fd8", edgecolors="black", linewidths=0.9, zorder=7)
    if sensor_nodes:
        ax.scatter(
            [x_by_node[n] for n in sensor_nodes],
            [y_by_node[n] for n in sensor_nodes],
            s=96,
            c="#1fbf75",
            edgecolors="black",
            linewidths=0.8,
            zorder=8,
        )

    candidate_nodes = sorted(set(int(n) for n in leak_candidates.get("node_index", pd.Series(dtype=int)).tolist()))
    if candidate_nodes:
        ax.scatter(
            [x_by_node[n] for n in candidate_nodes],
            [y_by_node[n] for n in candidate_nodes],
            s=116,
            facecolors="none",
            edgecolors="#e30000",
            linewidths=1.8,
            zorder=9,
        )
    true_nodes = sorted(set(int(n) for n in leak_events.get("node_index", pd.Series(dtype=int)).tolist()))
    if true_nodes:
        ax.scatter(
            [x_by_node[n] for n in true_nodes],
            [y_by_node[n] for n in true_nodes],
            s=118,
            c="#e30000",
            marker="x",
            linewidths=2.4,
            zorder=10,
        )

    if asset_points_df is not None and not asset_points_df.empty:
        asset_styles = {
            "water_hydrants": ("^", "#d97706", 18, 0.48, "Hydrant"),
            "water_valves": ("s", "#6b7280", 10, 0.26, "Valve"),
            "water_reservoirs_tanks": ("D", "#ff4fd8", 54, 0.84, "Reservoir/tank asset"),
        }
        for layer_name, (marker, color, size, alpha, _label) in asset_styles.items():
            subset = asset_points_df[asset_points_df["asset_layer"] == layer_name]
            if subset.empty:
                continue
            xs = []
            ys = []
            for row in subset.itertuples(index=False):
                x, y = lonlat_to_web_mercator(float(row.longitude), float(row.latitude))
                if left_x <= x <= right_x and bottom_y <= y <= top_y:
                    xs.append(x)
                    ys.append(y)
            if xs:
                ax.scatter(xs, ys, s=size, marker=marker, c=color, edgecolors="black", linewidths=0.25, alpha=alpha, zorder=4)

    ax.set_xlim(left_x, right_x)
    ax.set_ylim(bottom_y, top_y)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title(title, fontsize=16, pad=10)
    asset_count = 0 if asset_points_df is None else int(len(asset_points_df))
    source_summary = (
        "Road-centreline proxy reduced to research graph"
        if "road centrelines" in disclaimer.lower()
        else "Public GIS water mains reduced to research graph"
    )
    summary_lines = [
        source_summary,
        f"{len(node_ids)} generated nodes / {graph.number_of_edges()} pipes",
        f"{len(sensor_nodes)} pressure sensors; {len(candidate_nodes)} leak candidates",
        f"{asset_count:,} public GIS asset markers retained as context",
    ]
    ax.text(
        0.99,
        0.99,
        "\n".join(summary_lines),
        transform=ax.transAxes,
        fontsize=8.8,
        color="#111827",
        ha="right",
        va="top",
        linespacing=1.25,
        bbox={"facecolor": "white", "edgecolor": "#666666", "alpha": 0.86, "pad": 5},
        zorder=21,
    )
    wrapped_disclaimer = textwrap.fill(disclaimer, width=116)
    ax.text(
        0.01,
        0.012,
        wrapped_disclaimer,
        transform=ax.transAxes,
        fontsize=7.9,
        color="#2f2f2f",
        ha="left",
        va="bottom",
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.72, "pad": 3},
        zorder=20,
    )
    add_scale_bar(ax, plot_extent)

    legend_items = [
        Line2D([0], [0], color="#0037b3", lw=4.6, label="Trunk/backbone pipe"),
        Line2D([0], [0], color="#0b57d0", lw=3.5, label="Distribution pipe"),
        Line2D([0], [0], color="#3f8cff", lw=2.2, label="Local/service proxy"),
        Line2D([0], [0], marker="o", color="black", lw=0, markersize=6, label="Junction/demand node"),
        Line2D([0], [0], marker="o", color="#ff4fd8", markeredgecolor="black", lw=0, markersize=10, label="Source/reservoir"),
        Line2D([0], [0], marker="o", color="#1fbf75", markeredgecolor="black", lw=0, markersize=8, label="Pressure sensor"),
        Line2D([0], [0], marker="o", color="#e30000", markerfacecolor="none", lw=0, markersize=8, label="Leak candidate"),
        Line2D([0], [0], marker="x", color="#e30000", lw=0, markersize=8, label="True leak event"),
    ]
    if asset_points_df is not None and not asset_points_df.empty:
        if not asset_points_df[asset_points_df["asset_layer"] == "water_hydrants"].empty:
            legend_items.append(Line2D([0], [0], marker="^", color="#f39c12", markeredgecolor="black", lw=0, markersize=6, label="Public GIS hydrant"))
        if not asset_points_df[asset_points_df["asset_layer"] == "water_valves"].empty:
            legend_items.append(Line2D([0], [0], marker="s", color="#777777", markeredgecolor="black", lw=0, markersize=5, label="Public GIS valve"))
    ax.legend(handles=legend_items, loc="upper left", fontsize=8.5, framealpha=0.88)
    fig.savefig(output_png, dpi=260)
    plt.close(fig)
    return basemap_status == "osm_tiles", basemap_status


def graph_from_network_json(network_json: dict) -> nx.Graph:
    graph = nx.Graph()
    node_lonlat = {
        int(node["id"]): (float(node["lon"]), float(node["lat"]))
        for node in network_json.get("nodes", [])
    }
    graph.add_nodes_from(node_lonlat)
    for edge in network_json.get("edges", []):
        source = int(edge["source"])
        target = int(edge["target"])
        geometry = edge.get("geometry_lonlat") or [node_lonlat[source], node_lonlat[target]]
        geometry = [(float(lon), float(lat)) for lon, lat in geometry]
        graph.add_edge(source, target, pipe_id=edge.get("pipe_id"), geometry=geometry)
    return graph


def read_existing_sensor_nodes(output_dir: Path, network_json: dict) -> list[int]:
    sensor_path = output_dir / "sensor_nodes.csv"
    if sensor_path.exists():
        sensor_df = pd.read_csv(sensor_path)
        if "sensor_node" in sensor_df.columns:
            return [int(node) for node in sensor_df["sensor_node"].dropna().tolist()]
    return [int(node) for node in network_json.get("metadata", {}).get("sensor_nodes", [])]


def refresh_existing_topology(output_dir: Path, tile_zoom: int, place: str) -> dict:
    network_path = output_dir / "network.json"
    if not network_path.exists():
        raise FileNotFoundError(f"Cannot refresh topology; missing {network_path}")
    with open(network_path, "r", encoding="utf-8") as handle:
        network_json = json.load(handle)

    nodes_df = pd.read_csv(output_dir / "nodes.csv")
    pipes_df = pd.read_csv(output_dir / "pipes.csv")
    leak_candidates = pd.read_csv(output_dir / "leak_candidates.csv") if (output_dir / "leak_candidates.csv").exists() else pd.DataFrame()
    leak_events = pd.read_csv(output_dir / "leak_events.csv") if (output_dir / "leak_events.csv").exists() else pd.DataFrame()
    asset_points_df = pd.read_csv(output_dir / "asset_markers.csv") if (output_dir / "asset_markers.csv").exists() else None

    metadata = network_json.get("metadata", {})
    bbox = tuple(metadata.get("bbox_south_west_north_east", DEFAULT_BBOX))
    graph = graph_from_network_json(network_json)
    sensor_nodes = read_existing_sensor_nodes(output_dir, network_json)
    title = f"Titahi Bay / Gloaming Hill research network - {len(graph.nodes)} nodes, {len(sensor_nodes)} sensors"
    basemap_ok, basemap_status = plot_network_topology(
        graph,
        [],
        nodes_df,
        pipes_df,
        sensor_nodes,
        leak_candidates,
        leak_events,
        asset_points_df,
        bbox,
        output_dir / "network_topology.png",
        tile_zoom,
        output_dir / ".tile_cache",
        title=title,
        disclaimer=metadata.get("disclaimer", ASSET_DISCLAIMER),
    )

    validation_path = output_dir / "validation_summary.json"
    if validation_path.exists():
        with open(validation_path, "r", encoding="utf-8") as handle:
            validation = json.load(handle)
    else:
        validation = {}
    validation["basemap"] = {"osm_tiles": basemap_ok, "status": basemap_status}
    validation["topology_plot"] = {
        "style": "focused_map_backed_presentation",
        "refreshed_from_existing_artifacts": True,
        "title": title,
        "png": "network_topology.png",
        "notes": [
            "Plot extent is cropped to the generated network footprint with padding.",
            "Public GIS asset markers are retained as subdued context.",
            "Generated research pipes, pressure sensors, and leak markers are drawn as the foreground data.",
        ],
    }
    with open(validation_path, "w", encoding="utf-8") as handle:
        json.dump(validation, handle, indent=2)
        handle.write("\n")
    return validation


def write_html_map(
    graph: nx.Graph,
    nodes_df: pd.DataFrame,
    pipes_df: pd.DataFrame,
    sensor_nodes: list[int],
    leak_candidates: pd.DataFrame,
    leak_events: pd.DataFrame,
    asset_points_df: pd.DataFrame | None,
    disclaimer: str,
    output_html: Path,
) -> bool:
    try:
        import folium
    except Exception:
        return False

    lat0 = float(nodes_df["latitude"].mean())
    lon0 = float(nodes_df["longitude"].mean())
    fmap = folium.Map(location=[lat0, lon0], zoom_start=15, tiles="OpenStreetMap", control_scale=True)

    role_style = {
        "trunk": ("#0037b3", 6),
        "distribution": ("#064ee4", 5),
        "local_service_proxy": ("#5aa2ff", 3),
    }
    pipe_lookup = {row.pipe_id: row for row in pipes_df.itertuples(index=False)}
    for _u, _v, data in graph.edges(data=True):
        pipe = pipe_lookup[data["pipe_id"]]
        color, weight = role_style.get(pipe.role, ("#064ee4", 4))
        coords = [(lat, lon) for lon, lat in data["geometry"]]
        tooltip = (
            f"{pipe.pipe_id}: {pipe.role}; source_asset={getattr(pipe, 'source_asset_id', '')}; "
            f"diameter={pipe.diameter_mm} mm; material={pipe.material}"
        )
        folium.PolyLine(coords, color=color, weight=weight, opacity=0.90, tooltip=tooltip).add_to(fmap)

    if asset_points_df is not None and not asset_points_df.empty:
        marker_style = {
            "water_hydrants": ("orange", "tint"),
            "water_valves": ("gray", "cog"),
            "water_reservoirs_tanks": ("pink", "home"),
            "water_fittings_nodes": ("cadetblue", "record"),
        }
        for row in asset_points_df.itertuples(index=False):
            color, icon = marker_style.get(row.asset_layer, ("blue", "info-sign"))
            folium.Marker(
                [float(row.latitude), float(row.longitude)],
                tooltip=f"{row.asset_layer}: {row.asset_id}",
                icon=folium.Icon(color=color, icon=icon),
            ).add_to(fmap)

    leak_candidate_nodes = set(int(n) for n in leak_candidates.get("node_index", pd.Series(dtype=int)).tolist())
    true_leak_nodes = set(int(n) for n in leak_events.get("node_index", pd.Series(dtype=int)).tolist())
    for row in nodes_df.itertuples(index=False):
        node = int(row.node_index)
        color = "black"
        radius = 4
        fill = True
        if node == 0:
            color = "#ff4fd8"
            radius = 8
        elif node in sensor_nodes:
            color = "#1fbf75"
            radius = 6
        elif node in true_leak_nodes:
            color = "#e30000"
            radius = 7
        elif node in leak_candidate_nodes:
            color = "#e30000"
            radius = 6
            fill = False
        folium.CircleMarker(
            location=[float(row.latitude), float(row.longitude)],
            radius=radius,
            color=color,
            fill=fill,
            fill_color=color,
            fill_opacity=0.95,
            weight=2,
            tooltip=f"N{node} {row.node_type}",
        ).add_to(fmap)

    folium.Marker(
        [lat0, lon0],
        popup=disclaimer,
        icon=folium.Icon(color="blue", icon="info-sign"),
    ).add_to(fmap)
    output_html.parent.mkdir(parents=True, exist_ok=True)
    fmap.save(str(output_html))
    return True


def validate_outputs(network_json: dict, output_dir: Path) -> dict:
    """Run structural checks and the current hydraulic solver when possible."""
    warnings: list[str] = []
    graph = nx.Graph()
    graph.add_nodes_from(node["id"] for node in network_json["nodes"])
    graph.add_edges_from((edge["source"], edge["target"]) for edge in network_json["edges"])

    demands = np.asarray(network_json["metadata"]["demands"], dtype=float)
    lengths = np.asarray([edge["length"] for edge in network_json["edges"]], dtype=float)
    diameters = np.asarray([edge["diameter"] for edge in network_json["edges"]], dtype=float)

    solver_summary = {
        "strict_tolerance_1e-6": {"attempted": False, "converged": None, "residual": None, "iterations": None},
        "project_tolerance_1e-3": {"attempted": False, "converged": None, "residual": None, "iterations": None},
    }
    try:
        from utils.loaders import load_network_from_json
        from core.solver import HydraulicSolver

        network = load_network_from_json(str(output_dir / "network.json"))
        for label, tolerance in (("strict_tolerance_1e-6", 1e-6), ("project_tolerance_1e-3", 1e-3)):
            solver = HydraulicSolver(network, tolerance=tolerance)
            result = solver.solve(network.demands, leaks=None)
            solver_summary[label] = {
                "attempted": True,
                "tolerance": tolerance,
                "converged": bool(result["converged"]),
                "residual": float(result["residual"]),
                "iterations": int(result["iterations"]),
            }
        if not solver_summary["strict_tolerance_1e-6"]["converged"]:
            warnings.append("Hydraulic solver ran but did not meet strict tolerance 1e-6")
        if not solver_summary["project_tolerance_1e-3"]["converged"]:
            warnings.append("Hydraulic solver ran but did not meet project tolerance 1e-3")
    except Exception as exc:
        warnings.append(f"Hydraulic validation skipped: {exc}")

    summary = {
        "connected": bool(nx.is_connected(graph)),
        "num_nodes": int(graph.number_of_nodes()),
        "num_edges": int(graph.number_of_edges()),
        "source_node": int(network_json["metadata"]["source_node"]),
        "sensor_nodes": [int(n) for n in network_json["metadata"]["sensor_nodes"]],
        "positive_lengths": bool(np.all(lengths > 0.0)),
        "positive_diameters": bool(np.all(diameters > 0.0)),
        "total_demand_m3s": float(demands[demands > 0.0].sum()),
        "demand_balance_m3s": float(demands.sum()),
        "hydraulic_solver": solver_summary,
        "warnings": warnings,
    }
    return summary


def write_outputs(
    output_dir: Path,
    graph: nx.Graph,
    nodes_df: pd.DataFrame,
    pipes_df: pd.DataFrame,
    sensor_nodes: list[int],
    demand_df: pd.DataFrame,
    leak_candidates: pd.DataFrame,
    leak_events: pd.DataFrame,
    asset_points_df: pd.DataFrame,
    network_json: dict,
    metadata: dict,
) -> dict:
    output_dir.mkdir(parents=True, exist_ok=True)
    nodes_df.to_csv(output_dir / "nodes.csv", index=False)
    pipes_df.to_csv(output_dir / "pipes.csv", index=False)
    pd.DataFrame({"sensor_node": sensor_nodes}).to_csv(output_dir / "sensor_nodes.csv", index=False)
    demand_df.to_csv(output_dir / "demand_timeseries.csv", index=False)
    leak_candidates.to_csv(output_dir / "leak_candidates.csv", index=False)
    leak_events.to_csv(output_dir / "leak_events.csv", index=False)
    asset_points_df.to_csv(output_dir / "asset_markers.csv", index=False)
    if not asset_points_df.empty:
        valves_hydrants = asset_points_df[
            asset_points_df["asset_layer"].isin(["water_valves", "water_hydrants", "water_reservoirs_tanks"])
        ].copy()
    else:
        valves_hydrants = pd.DataFrame(
            columns=["asset_id", "asset_layer", "asset_type", "longitude", "latitude", "source_field_asset_id", "properties_json"]
        )
    valves_hydrants.to_csv(output_dir / "valves_hydrants.csv", index=False)
    with open(output_dir / "network.json", "w", encoding="utf-8") as handle:
        json.dump(network_json, handle, indent=2)
    with open(output_dir / "metadata.json", "w", encoding="utf-8") as handle:
        json.dump(metadata, handle, indent=2)

    validation = validate_outputs(network_json, output_dir)
    with open(output_dir / "validation_summary.json", "w", encoding="utf-8") as handle:
        json.dump(validation, handle, indent=2)
    return validation


def build_road_proxy_network(
    args: argparse.Namespace,
    bbox: tuple[float, float, float, float],
    rng: np.random.Generator,
    force_offline: bool,
) -> tuple[nx.Graph, list[RoadLine], pd.DataFrame, pd.DataFrame, dict]:
    data_source = "osm-road-proxy"
    warnings: list[str] = []
    if force_offline:
        road_lines = fallback_road_proxy(bbox)
        data_source = "offline"
        warnings.append("Using offline fallback road proxy")
    else:
        try:
            road_lines = fetch_overpass_roads(bbox, args.overpass_url, args.overpass_timeout)
            if len(road_lines) < 5:
                raise RuntimeError(f"Overpass returned only {len(road_lines)} usable road lines")
        except Exception as exc:
            road_lines = fallback_road_proxy(bbox)
            data_source = "offline"
            warnings.append(f"OSM Overpass fetch failed; used offline fallback road proxy: {exc}")

    road_graph = build_road_graph(road_lines)
    water_graph, _mapping = reduce_to_water_graph(road_graph, bbox, args.target_nodes, args.target_pipes, args.seed)
    edge_source_data = "osm_road_proxy" if data_source == "osm-road-proxy" else "offline_road_proxy"
    for edge_idx, (_u, _v, data) in enumerate(water_graph.edges(data=True), start=1):
        data.setdefault("asset_id", f"P{edge_idx}")
        data.setdefault("length_source", "computed_from_proxy_geometry")
        data.setdefault("source_data", edge_source_data)
    asset_points_df = pd.DataFrame(
        columns=["asset_id", "asset_layer", "asset_type", "longitude", "latitude", "source_field_asset_id", "properties_json"]
    )
    source_metadata = {
        "data_source_mode": data_source,
        "pipe_geometry_source": "osm_road_centrelines_proxy" if data_source == "osm-road-proxy" else "offline_synthetic_road_proxy",
        "road_line_count": len(road_lines),
        "warnings": warnings,
        "attribute_sources": {
            "geometry": {"road_proxy": int(water_graph.number_of_edges())},
            "length_m": {"computed": int(water_graph.number_of_edges())},
            "diameter_mm": {"imputed": int(water_graph.number_of_edges())},
            "material": {"imputed": int(water_graph.number_of_edges())},
            "install_year": {"imputed": int(water_graph.number_of_edges())},
        },
        "disclaimer": ROAD_PROXY_DISCLAIMER,
    }
    return water_graph, road_lines, asset_points_df, pd.DataFrame(), source_metadata


def generate_map_network(args: argparse.Namespace) -> dict:
    if args.output_dir is None:
        args.output_dir = NETWORK_DESIGN_OUTPUT_DIRS[args.network_design]
    rng = np.random.default_rng(args.seed)
    bbox = parse_bbox(args.bbox)
    if args.bbox is None and args.place != DEFAULT_PLACE:
        geocoded = geocode_place(args.place)
        if geocoded is not None:
            bbox = geocoded

    if args.offline:
        args.data_source = "offline"

    source_metadata: dict
    road_lines: list[RoadLine] = []
    asset_points_df = pd.DataFrame(
        columns=["asset_id", "asset_layer", "asset_type", "longitude", "latitude", "source_field_asset_id", "properties_json"]
    )
    if args.data_source == "wellington-water":
        try:
            layers = fetch_wellington_water_layers(
                bbox,
                args.output_dir,
                args.arcgis_service_url,
                timeout=args.arcgis_timeout,
            )
            query_warnings = list(layers.pop("__query_warnings__", {}).get("warnings", []))
            water_graph, asset_points_df, gis_metadata = build_graph_from_water_mains(
                layers,
                bbox,
                args.snap_tolerance_m,
                rng,
                preferred_source_dma_keywords=parse_keyword_list(args.preferred_source_dma),
            )
            source_metadata = {
                "data_source_mode": "wellington-water",
                "pipe_geometry_source": "wellington_water_pcc_3_waters_gis_water_pipes",
                "arcgis_service_url": args.arcgis_service_url,
                "arcgis_layers": WELLINGTON_WATER_LAYERS,
                "warnings": query_warnings,
                "disclaimer": ASSET_DISCLAIMER,
                **gis_metadata,
            }
            if water_graph.number_of_nodes() > args.target_nodes:
                source_metadata["pre_reduction_nodes"] = water_graph.number_of_nodes()
                source_metadata["pre_reduction_edges"] = water_graph.number_of_edges()
                water_graph = reduce_asset_graph_if_needed(water_graph, args.target_nodes, args.target_pipes, args.seed)
                source_metadata["reduced_to_target_nodes"] = True
            else:
                source_metadata["reduced_to_target_nodes"] = False
        except Exception as exc:
            if not args.allow_fallback:
                raise
            raw_dir = args.output_dir / "raw_gis"
            raw_dir.mkdir(parents=True, exist_ok=True)
            with open(raw_dir / "wellington_water_query_error.json", "w", encoding="utf-8") as handle:
                json.dump(
                    {
                        "service_url": args.arcgis_service_url,
                        "bbox_south_west_north_east": list(bbox),
                        "error": str(exc),
                        "note": "No raw water-main GeoJSON snapshot was available because the public ArcGIS query failed before a usable layer response.",
                    },
                    handle,
                    indent=2,
                )
            water_graph, road_lines, asset_points_df, _unused, source_metadata = build_road_proxy_network(
                args,
                bbox,
                rng,
                force_offline=False,
            )
            source_metadata["fallback_from"] = "wellington-water"
            source_metadata["warnings"].insert(0, f"Wellington Water/PCC GIS unavailable or unusable; fell back to road proxy: {exc}")
    elif args.data_source == "local-gis-snapshot":
        try:
            layers = load_local_gis_snapshot(args.gis_snapshot_dir, args.output_dir)
            query_warnings = list(layers.pop("__query_warnings__", {}).get("warnings", []))
            water_graph, asset_points_df, gis_metadata = build_graph_from_water_mains(
                layers,
                bbox,
                args.snap_tolerance_m,
                rng,
                preferred_source_dma_keywords=parse_keyword_list(args.preferred_source_dma),
            )
            source_metadata = {
                "data_source_mode": "local-gis-snapshot",
                "pipe_geometry_source": "local_snapshot_of_wellington_water_pcc_3_waters_gis_water_pipes",
                "gis_snapshot_dir": str(args.gis_snapshot_dir),
                "arcgis_service_url": args.arcgis_service_url,
                "arcgis_layers": WELLINGTON_WATER_LAYERS,
                "warnings": query_warnings,
                "disclaimer": ASSET_DISCLAIMER,
                **gis_metadata,
            }
            if water_graph.number_of_nodes() > args.target_nodes:
                source_metadata["pre_reduction_nodes"] = water_graph.number_of_nodes()
                source_metadata["pre_reduction_edges"] = water_graph.number_of_edges()
                water_graph = reduce_asset_graph_if_needed(water_graph, args.target_nodes, args.target_pipes, args.seed)
                source_metadata["reduced_to_target_nodes"] = True
            else:
                source_metadata["reduced_to_target_nodes"] = False
        except Exception as exc:
            if not args.allow_fallback:
                raise
            water_graph, road_lines, asset_points_df, _unused, source_metadata = build_road_proxy_network(
                args,
                bbox,
                rng,
                force_offline=True,
            )
            source_metadata["fallback_from"] = "local-gis-snapshot"
            source_metadata["warnings"].insert(0, f"Local GIS snapshot unavailable or unusable; fell back to offline road proxy: {exc}")
    elif args.data_source == "osm-road-proxy":
        water_graph, road_lines, asset_points_df, _unused, source_metadata = build_road_proxy_network(
            args,
            bbox,
            rng,
            force_offline=False,
        )
    elif args.data_source == "offline":
        water_graph, road_lines, asset_points_df, _unused, source_metadata = build_road_proxy_network(
            args,
            bbox,
            rng,
            force_offline=True,
        )
    else:
        raise ValueError(f"Unsupported --data-source: {args.data_source}")

    sensor_nodes = choose_sensor_nodes(water_graph, args.sensor_count, args.seed)
    nodes_df = build_nodes_dataframe(water_graph, bbox, sensor_nodes, args.population, rng)
    pipes_df = build_pipes_dataframe(water_graph, rng)
    demand_df = generate_demand_timeseries(nodes_df, args.days, rng)
    leak_candidates, leak_events = generate_leak_tables(
        water_graph,
        pipes_df,
        args.days,
        args.leak_candidate_count,
        args.true_leak_count,
        rng,
        total_demand_lps=float(nodes_df.loc[~nodes_df["is_source"], "base_demand_lps"].sum()),
        target_leakage_fraction=args.target_leakage_fraction,
        candidate_leak_rate_min_lps=args.candidate_leak_rate_min_lps,
        candidate_leak_rate_max_lps=args.candidate_leak_rate_max_lps,
        candidate_leak_rate_median_lps=args.candidate_leak_rate_median_lps,
    )
    source_rows = nodes_df[nodes_df["is_source"]]
    source_row = source_rows.iloc[0] if not source_rows.empty else nodes_df.iloc[0]

    metadata = {
        "network_design": args.network_design,
        "place": args.place,
        "seed": args.seed,
        "target_nodes": args.target_nodes,
        "target_pipes": args.target_pipes,
        "sensor_count": args.sensor_count,
        "preferred_source_dma": args.preferred_source_dma,
        "population_equivalent": args.population,
        "days": args.days,
        "source_node": int(source_row.node_index),
        "source_asset_id": str(source_row.source_asset_id),
        "source_latitude": float(source_row.latitude),
        "source_longitude": float(source_row.longitude),
        "source_elevation_m": float(source_row.elevation_m),
        "candidate_leak_rate_min_lps": args.candidate_leak_rate_min_lps,
        "candidate_leak_rate_max_lps": args.candidate_leak_rate_max_lps,
        "candidate_leak_rate_median_lps": args.candidate_leak_rate_median_lps,
        "source_model_scope": "single-source Titahi Bay/Gloaming Hill pressure-zone research graph",
        "alternative_source_note": (
            "PCC_PWRS263 Tuna Terrace/Pikarere is treated as a separate pressure-zone scenario "
            "or future multi-boundary extension, not as the default source for this graph."
        ),
        **source_metadata,
        "assumptions": {
            "pipe_alignment": (
                "Public PCC/Wellington Water water-main GIS geometry is used when data_source_mode is wellington-water; "
                "road centrelines are used only as a recorded fallback/proxy."
            ),
            "elevation": "Public reservoir/tank elevation is used where exported; otherwise a fallback coastal-to-hill synthetic elevation model is used for model nodes.",
            "demand": "Residential baseline demand uses 225 L/person/day with stochastic node allocation.",
            "sensors": "Pressure sensors are hypothetical topology-aware logger placements, not claimed real deployed field sensors.",
            "leaks": (
                "Leak candidates/events are synthetic and sampled from pipe age/material propensity, "
                "with rates bounded for a small local graph."
            ),
            "leakage_fraction_target": f"{args.target_leakage_fraction:.2f} event-volume fraction over the generated window.",
            "public_data_hygiene": (
                "Derived asset marker CSVs omit SCADA-like tags and exact address/location/notes fields; "
                "raw public GIS snapshots, when present, are retained only as provenance."
            ),
        },
    }
    network_json = build_network_json(water_graph, nodes_df, pipes_df, sensor_nodes, bbox, metadata)
    validation = write_outputs(
        args.output_dir,
        water_graph,
        nodes_df,
        pipes_df,
        sensor_nodes,
        demand_df,
        leak_candidates,
        leak_events,
        asset_points_df,
        network_json,
        metadata,
    )
    source_warnings = list(metadata.get("warnings", []))
    if source_warnings:
        validation["warnings"] = source_warnings + [warning for warning in validation.get("warnings", []) if warning not in source_warnings]

    basemap_ok, basemap_status = plot_network_topology(
        water_graph,
        road_lines,
        nodes_df,
        pipes_df,
        sensor_nodes,
        leak_candidates,
        leak_events,
        asset_points_df,
        bbox,
        args.output_dir / "network_topology.png",
        args.tile_zoom,
        args.output_dir / ".tile_cache",
        title=f"Titahi Bay / Gloaming Hill research network - {len(water_graph.nodes)} nodes, {len(sensor_nodes)} sensors",
        disclaimer=metadata["disclaimer"],
    )
    validation["basemap"] = {"osm_tiles": basemap_ok, "status": basemap_status}

    html_written = False
    if args.make_html:
        html_written = write_html_map(
            water_graph,
            nodes_df,
            pipes_df,
            sensor_nodes,
            leak_candidates,
            leak_events,
            asset_points_df,
            metadata["disclaimer"],
            args.output_dir / "network_topology.html",
        )
    validation["html_written"] = bool(html_written)
    with open(args.output_dir / "validation_summary.json", "w", encoding="utf-8") as handle:
        json.dump(validation, handle, indent=2)
    return validation


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a map-backed research water network from public PCC/Wellington Water GIS data where available",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("--place", default=DEFAULT_PLACE, help="Place label; custom values are geocoded unless --bbox is supplied")
    parser.add_argument("--bbox", default=None, help="Optional override as 'south,west,north,east'")
    parser.add_argument(
        "--data-source",
        choices=["wellington-water", "local-gis-snapshot", "osm-road-proxy", "offline"],
        default="wellington-water",
        help="Primary geometry source. OSM roads are only pipe proxy geometry in osm-road-proxy/offline modes or fallback.",
    )
    parser.add_argument(
        "--gis-snapshot-dir",
        type=Path,
        default=ROOT / "data" / "previous_generated" / "map_backed_titahi_bay_20260613" / "raw_gis",
        help="Directory containing cached water_*.geojson files for --data-source local-gis-snapshot.",
    )
    parser.add_argument("--target-nodes", type=int, default=45, help="Reduced network node count target")
    parser.add_argument("--target-pipes", type=int, default=None, help="Reduced pipe count target; default is about 1.35x nodes")
    parser.add_argument("--sensor-count", type=int, default=12, help="Number of pressure sensor nodes")
    parser.add_argument("--seed", type=int, default=20260606, help="Deterministic random seed")
    parser.add_argument(
        "--network-design",
        choices=NETWORK_DESIGN_CHOICES,
        default=DEFAULT_NETWORK_DESIGN,
        help=(
            "Network-design identity recorded in metadata.json and used to pick the default "
            "--output-dir when --output-dir is not given, so legacy and redesigned outputs "
            "cannot collide. 'map_reduced' keeps the existing n45/s12 default path."
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Output directory (default: chosen from --network-design)",
    )
    parser.add_argument("--make-html", action="store_true", help="Also write network_topology.html with Folium")
    parser.add_argument(
        "--refresh-topology-only",
        action="store_true",
        help="Redraw network_topology.png from existing output-dir artifacts without regenerating the dataset",
    )
    parser.add_argument("--offline", action="store_true", help="Compatibility shortcut for --data-source offline")
    parser.add_argument("--allow-fallback", action=argparse.BooleanOptionalAction, default=True, help="Allow fallback from Wellington Water GIS to OSM/offline proxy if public GIS is unavailable")
    parser.add_argument("--arcgis-service-url", default=WELLINGTON_WATER_MAPSERVER, help="ArcGIS MapServer URL for PCC 3 Waters Underground Services")
    parser.add_argument("--arcgis-timeout", type=int, default=90, help="ArcGIS query timeout in seconds")
    parser.add_argument("--preferred-source-dma", default="Titahi_Bay,Gloaming_Hill", help="Comma-separated DMA/notes keywords used to prefer a reservoir/tank source in public GIS mode")
    parser.add_argument("--snap-tolerance-m", type=float, default=1.0, help="Endpoint snapping tolerance for water-main endpoints")
    parser.add_argument("--overpass-url", default="https://overpass-api.de/api/interpreter", help="Overpass API endpoint")
    parser.add_argument("--overpass-timeout", type=int, default=90, help="Overpass timeout in seconds")
    parser.add_argument("--tile-zoom", type=int, default=15, help="OSM tile zoom for network_topology.png")
    parser.add_argument("--population", type=int, default=180, help="Scaled population equivalent for demand allocation")
    parser.add_argument("--days", type=int, default=14, help="Demand/leak event window length")
    parser.add_argument("--leak-candidate-count", type=int, default=10, help="Number of leak candidate markers")
    parser.add_argument("--true-leak-count", type=int, default=2, help="Number of synthetic true leak events")
    parser.add_argument("--target-leakage-fraction", type=float, default=0.08, help="Target event leakage volume fraction used to scale generated true leak events")
    parser.add_argument("--candidate-leak-rate-min-lps", type=float, default=0.002, help="Minimum candidate leak rate in L/s for local small-leak training data")
    parser.add_argument("--candidate-leak-rate-max-lps", type=float, default=0.08, help="Maximum candidate leak rate in L/s; values near the cap are burst-like stress examples")
    parser.add_argument("--candidate-leak-rate-median-lps", type=float, default=0.018, help="Median of the lognormal candidate leak-rate sampler in L/s")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.output_dir is None:
        args.output_dir = NETWORK_DESIGN_OUTPUT_DIRS[args.network_design]
    if args.refresh_topology_only:
        validation = refresh_existing_topology(args.output_dir, args.tile_zoom, args.place)
        print(f"Refreshed map-backed topology plot in: {args.output_dir}")
        if validation.get("basemap", {}).get("status") != "osm_tiles":
            print(f"Basemap status: {validation.get('basemap', {}).get('status')}")
        return

    validation = generate_map_network(args)
    print(f"Saved map-backed network artifacts to: {args.output_dir}")
    print(
        "Summary: "
        f"{validation['num_nodes']} nodes, {validation['num_edges']} pipes, "
        f"connected={validation['connected']}, "
        f"demand_balance={validation['demand_balance_m3s']:.3e} m3/s, "
        f"solver_strict={validation['hydraulic_solver']['strict_tolerance_1e-6']['converged']}, "
        f"solver_project={validation['hydraulic_solver']['project_tolerance_1e-3']['converged']}"
    )
    if validation.get("warnings"):
        print("Warnings:")
        for warning in validation["warnings"]:
            print(f"  - {warning}")
    if validation.get("basemap", {}).get("status") != "osm_tiles":
        print(f"Basemap status: {validation.get('basemap', {}).get('status')}")


if __name__ == "__main__":
    main()
