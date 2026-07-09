#!/usr/bin/env python3
"""Export a generated network JSON as a lightweight SVG topology map."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def load_sensor_nodes(path: Path | None) -> set[int]:
    if path is None or not path.exists():
        return set()
    with path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return {int(row["sensor_node"]) for row in reader if row.get("sensor_node") not in (None, "")}


def scale(value: float, minimum: float, maximum: float, out_min: float, out_max: float) -> float:
    if abs(maximum - minimum) < 1e-12:
        return (out_min + out_max) / 2.0
    return out_min + (value - minimum) / (maximum - minimum) * (out_max - out_min)


def export_svg(network_path: Path, sensor_path: Path | None, output_path: Path) -> None:
    data = json.loads(network_path.read_text(encoding="utf-8"))
    nodes = []
    for index, node in enumerate(data.get("nodes", [])):
        nodes.append(
            {
                "id": int(node.get("id", index)),
                "x": float(node.get("x", index)),
                "y": float(node.get("y", 0.0)),
                "demand": float(node.get("demand", 0.0)),
            }
        )
    edges = [
        {"source": int(edge["source"]), "target": int(edge["target"])}
        for edge in data.get("edges", [])
    ]
    sensors = load_sensor_nodes(sensor_path)
    if not sensors:
        sensors = {node["id"] for node in nodes}

    width, height, pad = 1100, 820, 70
    min_x = min(node["x"] for node in nodes)
    max_x = max(node["x"] for node in nodes)
    min_y = min(node["y"] for node in nodes)
    max_y = max(node["y"] for node in nodes)

    def sx(x: float) -> float:
        return scale(x, min_x, max_x, pad, width - pad)

    def sy(y: float) -> float:
        return height - scale(y, min_y, max_y, pad, height - pad)

    node_by_id = {node["id"]: node for node in nodes}
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{pad}" y="34" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="#111827">Network topology</text>',
        f'<text x="{pad}" y="58" font-family="Arial, sans-serif" font-size="13" fill="#4b5563">{len(nodes)} nodes, {len(edges)} pipes, {len(sensors)} sensor nodes. Red rings mark sensors; node 0 is the source.</text>',
    ]

    for edge in edges:
        source = node_by_id.get(edge["source"])
        target = node_by_id.get(edge["target"])
        if source is None or target is None:
            continue
        lines.append(
            f'<line x1="{sx(source["x"]):.2f}" y1="{sy(source["y"]):.2f}" '
            f'x2="{sx(target["x"]):.2f}" y2="{sy(target["y"]):.2f}" '
            'stroke="#9ca3af" stroke-width="3" stroke-linecap="round"/>'
        )

    for node in nodes:
        x = sx(node["x"])
        y = sy(node["y"])
        is_sensor = node["id"] in sensors
        is_source = node["id"] == 0 or node["demand"] < 0
        if is_sensor:
            lines.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="17" fill="none" stroke="#dc2626" stroke-width="4"/>'
            )
        fill = "#111827" if is_source else "#93c5fd"
        text_fill = "#ffffff" if is_source else "#111827"
        lines.append(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="11" fill="{fill}" stroke="#1f2937" stroke-width="1.5"/>'
        )
        lines.append(
            f'<text x="{x:.2f}" y="{y + 4:.2f}" text-anchor="middle" '
            f'font-family="Arial, sans-serif" font-size="10" font-weight="700" fill="{text_fill}">{node["id"]}</text>'
        )

    legend_y = height - 42
    lines.extend(
        [
            f'<g font-family="Arial, sans-serif" font-size="13" fill="#374151">',
            f'<circle cx="{pad}" cy="{legend_y}" r="9" fill="#93c5fd" stroke="#1f2937" stroke-width="1.5"/><text x="{pad + 18}" y="{legend_y + 4}">junction</text>',
            f'<circle cx="{pad + 110}" cy="{legend_y}" r="9" fill="#111827" stroke="#1f2937" stroke-width="1.5"/><text x="{pad + 128}" y="{legend_y + 4}">source</text>',
            f'<circle cx="{pad + 215}" cy="{legend_y}" r="14" fill="none" stroke="#dc2626" stroke-width="4"/><text x="{pad + 236}" y="{legend_y + 4}">sensor</text>',
            "</g>",
            "</svg>",
        ]
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export a generated network topology map as SVG")
    parser.add_argument("--network", type=Path, default=ROOT / "data" / "core_nodal" / "network" / "network.json")
    parser.add_argument("--sensors", type=Path, default=ROOT / "data" / "core_nodal" / "scenario" / "sensor_nodes.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "results" / "core_nodal_lasso_ridge" / "network_topology.svg")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    export_svg(args.network, args.sensors, args.output)
    print(f"Wrote topology map: {args.output}")
