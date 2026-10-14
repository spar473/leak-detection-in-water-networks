#!/usr/bin/env python3
"""Pass 02A retained-data figure export. No hydraulic or inverse code is used.

Artifact reproduction snapshot; all writes stay below a new output directory.
Requires Python 3.12, numpy, pandas, matplotlib and Pillow. Run with -B.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def project(lonlat):
    """EPSG:4326 longitude/latitude to spherical Web Mercator EPSG:3857."""
    a = np.asarray(lonlat, dtype=float)
    r = 6378137.0
    return np.column_stack([r * np.deg2rad(a[:, 0]), r * np.log(np.tan(np.pi / 4 + np.deg2rad(a[:, 1]) / 2))])


def connected(ids, edges):
    adjacency = {i: set() for i in ids}
    for a, b in edges:
        assert a in adjacency and b in adjacency
        adjacency[a].add(b)
        adjacency[b].add(a)
    reached, stack = set(), [next(iter(adjacency))]
    while stack:
        a = stack.pop()
        if a not in reached:
            reached.add(a)
            stack.extend(adjacency[a] - reached)
    return len(reached) == len(ids)


def parent_leaves(tree):
    if tree["op"] == "parent_pipe":
        return [tree["parent_pipe_id"]]
    return [leaf for member in tree["members"] for leaf in parent_leaves(member)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    repo, out = args.repo.resolve(), args.out.resolve()
    if not out.is_relative_to(repo / "results"):
        raise ValueError("Output must be a new directory under this repository's results/")
    if out.exists() and any(p.name not in {"generator", "figures", "tables", "qa"} for p in out.iterdir()):
        raise FileExistsError(f"Refusing to overwrite existing output: {out}")
    if any((out / d).exists() and any((out / d).iterdir()) for d in ("figures", "tables")):
        raise FileExistsError(f"Refusing to overwrite figures/tables: {out}")
    out.mkdir(parents=True, exist_ok=True)
    for directory in ("figures", "tables", "qa"):
        (out / directory).mkdir(exist_ok=True)
    os.environ["MPLCONFIGDIR"] = str(out / "qa" / "matplotlib_config")
    sys.path.insert(0, str(repo))
    import matplotlib
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    from matplotlib.collections import LineCollection
    from matplotlib.legend_handler import HandlerTuple
    from matplotlib.lines import Line2D
    from PIL import Image, ImageOps

    from scripts.visual_reports.p4p_figure_style import P4P, apply_p4p_style

    apply_p4p_style("paper")
    plt.rcParams.update({"font.sans-serif": ["DejaVu Sans"], "svg.hashsalt": "p4p-pass02a"})
    font_path = Path(font_manager.findfont("DejaVu Sans"))
    base = repo / "data/network_design/titahi_bay_gloaming_hill"

    def git(*a):
        return subprocess.check_output(["git", *a], cwd=repo, text=True).strip()

    branch, commit = git("branch", "--show-current"), git("rev-parse", "HEAD")
    input_files = {}

    def register(path, role):
        key = str(path.relative_to(repo)).replace("\\", "/") if path.is_relative_to(repo) else str(path)
        input_files[key] = {"sha256": digest(path), "bytes": path.stat().st_size, "role": role}

    register(Path(__file__).resolve(), "artifact generator; retained-data export only")

    manifest_checks = {}
    for folder in (
        "parent",
        "parent_hydraulic",
        "parent_experiment",
        "exact_reduced",
        "map_reduced",
        "hydraulic_comparison",
        "sensitivity_validation",
    ):
        manifest = base / folder / "MANIFEST.json"
        register(manifest, "retained package authority")
        entries = json.loads(manifest.read_text(encoding="utf-8"))["files"]
        for filename, entry in entries.items():
            path = manifest.parent / filename
            assert digest(path) == entry["sha256"], f"Frozen input hash mismatch: {path}"
            register(path, "retained evidence; manifest-verified")
        manifest_checks[folder] = {"checked": len(entries), "failed": 0}
    for name in (
        "AGENTS.md",
        "docs/REPOSITORY_MAINTENANCE.md",
        "docs/CORRECTIONS.md",
        "docs/FIGURE_GUIDE.md",
        "scripts/visual_reports/p4p_figure_style.py",
    ):
        register(repo / name, "repository instruction/style; not numerical authority")
    for name in ("main-9.pdf", "P4P_PASS02_CODE_AGENT_PROMPT.md"):
        register(Path.home() / "Downloads" / name, "user-specified manuscript snapshot / task scope")
    old_assets = [
        "results/final_report_figures_20261010_v3/figures/fig01_network_and_reduction.png",
        "results/report_support_20260928/figures/paper/fig01_network_and_reduction.png",
        "results/final_report_figures_20261007_v1/raw_networks/network_770_raw.png",
        "results/final_report_figures_20261011_stage2_final_v1/FREEZE.json",
    ]
    for name in old_assets:
        register(repo / name, "existing asset inspected; preserved, not reused")

    nodes = pd.read_csv(base / "parent/parent_nodes.csv").set_index("parent_node_id", drop=False)
    pipes = pd.read_csv(base / "parent/parent_pipes.csv").set_index("parent_pipe_id", drop=False)
    exact = pd.read_csv(base / "exact_reduced/exact_reduced_nodes.csv")
    exact_xw = pd.read_csv(base / "exact_reduced/exact_reduced_node_parent_crosswalk.csv")
    exact_edges = pd.read_csv(base / "exact_reduced/exact_reduced_pipes.csv")
    exact_provenance = json.loads((base / "exact_reduced/exact_reduced_edge_provenance.json").read_text())
    map_nodes = pd.read_csv(base / "map_reduced/map_reduced_node_parent_crosswalk.csv")
    map_edges = pd.read_csv(base / "map_reduced/map_reduced_edge_parent_paths.csv")
    map_pipes = pd.read_csv(base / "map_reduced/pipes.csv")
    sensors = pd.read_csv(base / "exact_reduced/sensor_nodes.csv")
    candidates = pd.read_csv(base / "exact_reduced/leak_candidate_records.csv").rename(columns={"leak_candidate_id": "candidate_id"})
    source_ids = nodes.loc[nodes.is_source_boundary, "parent_node_id"].tolist()
    sensor_ids, truth_ids = set(sensors.parent_node_id), set(candidates.parent_node_id)
    overlaps = sorted(sensor_ids & truth_ids)
    map_sensor_records = pd.read_csv(base / "map_reduced/sensor_nodes.csv")
    map_candidate_records = pd.read_csv(base / "map_reduced/leak_candidates.csv")
    map_lookup = map_nodes.set_index("map_reduced_node_index")
    assert list(map_lookup.loc[map_sensor_records.sensor_node, "parent_node_id"]) == list(sensors.parent_node_id)
    assert list(map_lookup.loc[map_candidate_records.node_index, "parent_node_id"]) == list(candidates.parent_node_id)
    roles = pd.read_csv(base / "parent_experiment/parent_experimental_roles.csv")
    assert set(roles.loc[roles.is_sensor, "parent_node_id"]) == sensor_ids
    assert set(roles.loc[roles.is_leak_candidate, "parent_node_id"]) == truth_ids
    assert list(roles.loc[roles.is_source_boundary, "parent_node_id"]) == source_ids
    assert (len(nodes), len(pipes), len(exact), len(exact_edges), len(map_nodes), len(map_edges)) == (770, 869, 179, 259, 45, 61)
    assert len(source_ids) == 1 and source_ids[0] == "PN0000"
    assert len(sensor_ids) == 12 and len(candidates) == 10 and len(truth_ids) == 9
    assert overlaps == ["PN0019", "PN0048", "PN0466", "PN0520"]
    duplicated = candidates.groupby("parent_node_id").candidate_id.agg(list)
    assert duplicated[duplicated.map(len) > 1].to_dict() == {"PN0466": ["C6", "C9"]}
    assert nodes.index.is_unique and pipes.index.is_unique
    assert set(exact.parent_node_id) == set(exact_xw.parent_node_id)

    xy_absolute = project(nodes[["longitude", "latitude"]].to_numpy())
    origin = xy_absolute.min(axis=0)
    xy = (xy_absolute - origin) / 1000
    positions = dict(zip(nodes.index, xy, strict=True))
    projection_error = float(np.abs(xy_absolute - nodes[["x_web_mercator", "y_web_mercator"]].to_numpy()).max())
    assert projection_error < 0.002
    arms = {"Parent": nodes, "Exact": exact, "Map": map_nodes}
    crosswalk_checks = {}
    for name, table in arms.items():
        assert table.parent_node_id.is_unique
        assert set(table.parent_node_id) <= set(nodes.index)
        assert sensor_ids | truth_ids | set(source_ids) <= set(table.parent_node_id)
        error = float(
            np.abs(
                table[["latitude", "longitude"]].to_numpy() - nodes.loc[table.parent_node_id, ["latitude", "longitude"]].to_numpy()
            ).max()
        )
        assert error == 0
        if name != "Parent":
            assert np.array_equal(table.parent_node_index, nodes.loc[table.parent_node_id, "node_index"])
        crosswalk_checks[name] = {
            "unique_nodes": len(table),
            "max_coordinate_difference_degrees": error,
            "sensors": 12,
            "physical_truths": 9,
            "overlaps": 4,
            "source": source_ids,
        }
    assert np.array_equal(exact_xw.parent_node_index, nodes.loc[exact_xw.parent_node_id, "node_index"])

    parent_lines, endpoint_errors = {}, []
    vertices = []
    for row in pipes.itertuples():
        absolute = project(json.loads(row.geometry_lonlat))
        ends = np.array([positions[row.from_parent_node_id], positions[row.to_parent_node_id]])
        line = (absolute - origin) / 1000
        error = min(np.linalg.norm(line[[0, -1]] - ends, axis=1).max(), np.linalg.norm(line[[-1, 0]] - ends, axis=1).max()) * 1000
        endpoint_errors.append(float(error))
        assert np.isfinite(line).all() and len(line) >= 2 and error < 1.5
        parent_lines[row.parent_pipe_id] = line
        vertices.extend(
            {"parent_pipe_id": row.parent_pipe_id, "vertex_index": i, "easting_offset_km": float(v[0]), "northing_offset_km": float(v[1])}
            for i, v in enumerate(line)
        )
    pd.DataFrame(vertices).to_csv(out / "tables/parent_route_vertices.csv", index=False)
    exact_lines = [
        np.array([positions[a], positions[b]]) for a, b in zip(exact_edges.from_parent_node_id, exact_edges.to_parent_node_id, strict=True)
    ]
    assert len(exact_provenance) == len(exact_edges)
    provenance_by_id = {p["exact_reduced_pipe_id"]: p for p in exact_provenance}
    exact_rows = []
    for row in exact_edges.itertuples():
        provenance = provenance_by_id[row.exact_reduced_pipe_id]
        leaves = parent_leaves(provenance["provenance_tree"])
        assert set(leaves) <= set(pipes.index)
        assert (provenance["from_parent_node_id"], provenance["to_parent_node_id"]) == (row.from_parent_node_id, row.to_parent_node_id)
        exact_rows.append(
            {
                "edge_id": row.exact_reduced_pipe_id,
                "from_parent_node_id": row.from_parent_node_id,
                "to_parent_node_id": row.to_parent_node_id,
                "geometry": "schematic straight line; equivalent hydraulic link",
                "parent_pipe_ids": "|".join(leaves),
            }
        )
    pd.DataFrame(exact_rows).to_csv(out / "tables/exact_schematic_links.csv", index=False)
    map_lines, used_parent_pipes, map_rows = [], set(), []
    assert set(map_edges.pipe_id) == set(map_pipes.pipe_id)
    assert map_edges.pipe_id.is_unique and exact_edges.exact_reduced_pipe_id.is_unique
    map_length_error = 0.0
    for row in map_edges.itertuples():
        path_nodes, path_pipes = row.parent_path_node_ids.split("|"), row.parent_path_pipe_ids.split("|")
        assert (path_nodes[0], path_nodes[-1]) == (row.from_parent_node_id, row.to_parent_node_id)
        assert len(path_nodes) == row.parent_path_length_nodes == len(path_pipes) + 1
        assert len(path_pipes) == row.parent_path_length_pipes
        assert list(nodes.loc[path_nodes, "node_index"]) == json.loads(row.parent_path_node_indices)
        assert map_nodes.set_index("map_reduced_node_index").loc[row.map_reduced_from_node_index, "parent_node_id"] == path_nodes[0]
        assert map_nodes.set_index("map_reduced_node_index").loc[row.map_reduced_to_node_index, "parent_node_id"] == path_nodes[-1]
        for a, b, pipe_id in zip(path_nodes[:-1], path_nodes[1:], path_pipes, strict=True):
            pipe = pipes.loc[pipe_id]
            assert {a, b} == {pipe.from_parent_node_id, pipe.to_parent_node_id}
            map_lines.append(parent_lines[pipe_id])
            used_parent_pipes.add(pipe_id)
        path_length = float(pipes.loc[path_pipes, "length_m"].sum())
        map_length_error = max(
            map_length_error, abs(path_length - row.parent_path_length_check_m), abs(path_length - row.aggregated_length_m)
        )
        assert map_length_error < 1e-8
        map_rows.append(
            {
                "edge_id": row.pipe_id,
                "from_parent_node_id": row.from_parent_node_id,
                "to_parent_node_id": row.to_parent_node_id,
                "geometry": "approximate route-derived link; retained Parent polyline segments",
                "parent_node_path": row.parent_path_node_ids,
                "parent_pipe_path": row.parent_path_pipe_ids,
            }
        )
    assert len(used_parent_pipes) == 282
    pd.DataFrame(map_rows).to_csv(out / "tables/map_route_links.csv", index=False)
    graph_checks = {
        "Parent": connected(nodes.index, zip(pipes.from_parent_node_id, pipes.to_parent_node_id, strict=True)),
        "Exact": connected(exact.parent_node_id, zip(exact_edges.from_parent_node_id, exact_edges.to_parent_node_id, strict=True)),
        "Map": connected(map_nodes.parent_node_id, zip(map_edges.from_parent_node_id, map_edges.to_parent_node_id, strict=True)),
    }
    assert all(graph_checks.values())
    marked_rows = []
    for node_id in sorted(sensor_ids | truth_ids | set(source_ids)):
        marked_rows.append(
            {
                "parent_node_id": node_id,
                "sensor_ids": "|".join(sensors.loc[sensors.parent_node_id == node_id, "sensor_id"]),
                "candidate_records": "|".join(candidates.loc[candidates.parent_node_id == node_id, "candidate_id"]),
                "is_source": node_id in source_ids,
                "is_sensor": node_id in sensor_ids,
                "is_physical_truth": node_id in truth_ids,
                "easting_offset_km": positions[node_id][0],
                "northing_offset_km": positions[node_id][1],
                "exact_node_index": int(exact.set_index("parent_node_id").loc[node_id, "exact_reduced_node_index"]),
                "map_node_index": int(map_nodes.set_index("parent_node_id").loc[node_id, "map_reduced_node_index"]),
            }
        )
    pd.DataFrame(marked_rows).to_csv(out / "tables/marked_parent_sites.csv", index=False)

    def save(figure, stem):
        figure.canvas.draw()
        renderer = figure.canvas.get_renderer()
        canvas = figure.bbox
        clipped = []
        for text in figure.findobj(matplotlib.text.Text):
            if (
                not text.get_visible()
                or not text.get_text()
                or text.axes
                and text not in text.axes.texts
                and text not in [text.axes.title, text.axes.xaxis.label, text.axes.yaxis.label]
                and text not in text.axes.get_xticklabels()
                and text not in text.axes.get_yticklabels()
            ):
                continue
            box = text.get_window_extent(renderer)
            if box.width and box.height and (box.x0 < -1 or box.y0 < -1 or box.x1 > canvas.width + 1 or box.y1 > canvas.height + 1):
                clipped.append(text.get_text())
        assert not clipped, f"Text outside export canvas: {clipped}"
        for suffix in ("pdf", "svg", "png"):
            target = out / "figures" / f"{stem}.{suffix}"
            assert not target.exists()
            options = {"dpi": 350} if suffix == "png" else {}
            figure.savefig(target, facecolor="white", **options)
        with Image.open(out / "figures" / f"{stem}.png") as preview:
            ImageOps.grayscale(preview).save(out / "qa" / f"{stem}_grayscale.png")
        plt.close(figure)

    # Fixed canvas preserves exactly 160 mm insertion width; no tight cropping.
    figure, axes = plt.subplots(1, 3, figsize=(160 / 25.4, 91 / 25.4))
    figure.subplots_adjust(left=0.075, right=0.985, bottom=0.31, top=0.86, wspace=0.105)
    all_vertices = np.vstack(list(parent_lines.values()))
    low = np.minimum(xy.min(0), all_vertices.min(0)) - 0.12
    high = np.maximum(xy.max(0), all_vertices.max(0)) + 0.12
    specs = [
        ("Parent", "770 / 869", "physical model pipes", list(parent_lines.values()), P4P["pipe_grey"], 0.48, "solid"),
        ("Exact", "179 / 259", "equivalent links · schematic", exact_lines, P4P["grey_navy"], 0.48, (0, (3, 1.6))),
        ("Map", "45 / 61", "approximate route-derived links", map_lines, P4P["grey_navy"], 0.70, (0, (1, 1.6))),
    ]
    for index, (axis, spec) in enumerate(zip(axes, specs, strict=True)):
        name, count, subtitle, lines, color, width, linestyle = spec
        axis.add_collection(LineCollection(lines, colors=color, linewidths=width, linestyles=linestyle, zorder=1))
        unmarked = set(arms[name].parent_node_id) - sensor_ids - truth_ids - set(source_ids)
        regular_xy = np.array([positions[i] for i in sorted(unmarked)])
        axis.scatter(
            regular_xy[:, 0],
            regular_xy[:, 1],
            s=2.3 if name == "Parent" else 4.2,
            facecolors="white",
            edgecolors=P4P["grey_navy"],
            linewidths=0.28,
            zorder=2,
        )
        # Hollow squares + central truth discs distinguish all four co-locations.
        for node_id in sorted(sensor_ids):
            x, y = positions[node_id]
            axis.plot(x, y, "s", markersize=4.4, markerfacecolor=P4P["azure"], markeredgecolor="white", markeredgewidth=1.0, zorder=5)
            axis.plot(x, y, "s", markersize=4.4, markerfacecolor=P4P["azure"], markeredgecolor=P4P["navy"], markeredgewidth=0.5, zorder=6)
        for node_id in sorted(truth_ids):
            x, y = positions[node_id]
            size = 2.6 if node_id in sensor_ids else 3.0
            axis.plot(x, y, "o", markersize=size + 1, markerfacecolor="white", markeredgecolor="white", markeredgewidth=0.3, zorder=7)
            axis.plot(x, y, "o", markersize=size, markerfacecolor=P4P["coral"], markeredgecolor=P4P["navy"], markeredgewidth=0.4, zorder=8)
        x, y = positions[source_ids[0]]
        axis.plot(x, y, "^", markersize=3.2, markerfacecolor=P4P["mahina"], markeredgecolor="white", markeredgewidth=0.6, zorder=9)
        axis.plot(x, y, "^", markersize=3.2, markerfacecolor=P4P["mahina"], markeredgecolor=P4P["navy"], markeredgewidth=0.5, zorder=10)
        axis.set(xlim=(low[0], high[0]), ylim=(low[1], high[1]), aspect="equal")
        axis.set_xticks([0, 1, 2])
        axis.set_yticks([0, 1, 2])
        axis.tick_params(labelsize=7.5, length=2, pad=2)
        axis.spines[["top", "right"]].set_visible(False)
        if index:
            axis.tick_params(axis="y", labelleft=False)
        axis.text(0, 1.22, f"({chr(97 + index)}) {name}", transform=axis.transAxes, weight="bold", fontsize=9.5)
        axis.text(0, 1.10, f"{count}  nodes / links", transform=axis.transAxes, fontsize=8)
        # Caption explains edge semantics; avoid a third crowded title row.
    axes[0].set_ylabel("Northing offset (km)", fontsize=8)
    figure.text(0.54, 0.245, "Easting offset (km) · shared Web Mercator reference", ha="center", fontsize=7.8)

    def marker(shape, face, size=4.5):
        return Line2D(
            [], [], color="none", marker=shape, markersize=size, markerfacecolor=face, markeredgecolor=P4P["navy"], markeredgewidth=0.5
        )

    overlap_handle = (marker("s", P4P["azure"]), marker("o", P4P["coral"], 2.6))
    figure.legend(
        [marker("^", P4P["mahina"], 3.2), marker("s", P4P["azure"]), marker("o", P4P["coral"], 3.0), overlap_handle],
        ["Source (1)", "Sensors (12)", "Physical truth sites (9)", "Sensor + truth (4)"],
        handler_map={tuple: HandlerTuple(ndivide=1)},
        ncol=2,
        loc="lower center",
        bbox_to_anchor=(0.52, 0.075),
        columnspacing=2.5,
        handletextpad=0.5,
        labelspacing=0.65,
        fontsize=7.8,
    )
    figure.text(
        0.52,
        0.035,
        "Parent: solid routes   ·   Exact: dashed chords   ·   Map: dotted routes",
        ha="center",
        fontsize=7.5,
        color=P4P["grey_navy"],
    )
    save(figure, "fig01_parent_exact_map")

    # Optional appendix diagnostic: retained reference-state secants only.
    sensitivity = base / "sensitivity_validation"
    tensor = np.load(sensitivity / "A_parent.npy", allow_pickle=False)
    columns = pd.read_csv(sensitivity / "candidate_columns.csv")
    sensor_rows = pd.read_csv(sensitivity / "sensor_rows.csv")
    states = pd.read_csv(sensitivity / "state_index.csv")
    reference = pd.read_csv(sensitivity / "A_parent_reference_state.csv")
    ambiguity = np.load(sensitivity / "ambiguity_parent.npy", allow_pickle=False)
    definition = json.loads((sensitivity / "validation_summary.json").read_text())["sensitivity_definition"]
    assert tensor.shape == (337, 12, 10) and np.isfinite(tensor).all()
    assert states.iloc[0]["state"] == "base" and states.iloc[0].tensor_index == 0
    assert definition["epsilon_m3s"] == 1e-5 and definition["finite_difference_method"] == "forward"
    assert list(columns.parent_node_id) == list(candidates.parent_node_id)
    assert list(sensor_rows.parent_node_id) == list(sensors.parent_node_id)
    assert np.allclose(tensor[0], reference.iloc[:, 2:].to_numpy(), rtol=0, atol=1e-12)
    assert np.array_equal(tensor[:, :, 5], tensor[:, :, 8])
    dedup = columns.drop_duplicates("parent_node_id", keep="first")
    assert len(dedup) == 9
    assert columns.set_index("candidate_id").loc["C4", "parent_node_id"] == "PN0192"
    assert columns.set_index("candidate_id").loc["C5", "parent_node_id"] == "PN0520"
    raw = tensor[0, :, [3, 4]].T
    unit = raw / np.linalg.norm(raw, axis=0)
    cosine = float(unit[:, 0] @ unit[:, 1])
    difference = unit[:, 0] - unit[:, 1]
    assert abs(cosine - 0.997963578386818) < 1e-15
    assert abs(cosine - float(ambiguity[3, 4])) < 1e-15
    pd.DataFrame(
        {
            "sensor_id": sensor_rows.sensor_id,
            "parent_node_id": sensor_rows.parent_node_id,
            "C4_raw_m_per_m3s": raw[:, 0],
            "C5_raw_m_per_m3s": raw[:, 1],
            "C4_unit_norm": unit[:, 0],
            "C5_unit_norm": unit[:, 1],
            "C4_minus_C5_unit_norm": difference,
        }
    ).to_csv(out / "tables/reference_signature_profiles.csv", index=False, float_format="%.17g")
    dedup_matrix = tensor[0][:, dedup.column_index.to_numpy()]
    dedup_unit = dedup_matrix / np.linalg.norm(dedup_matrix, axis=0)
    pd.DataFrame(dedup_unit.T @ dedup_unit, index=dedup.parent_node_id, columns=dedup.parent_node_id).to_csv(
        out / "tables/reference_cosine_nine_physical_sites.csv", float_format="%.17g"
    )
    figure, (top, bottom) = plt.subplots(2, 1, sharex=True, figsize=(140 / 25.4, 89 / 25.4), gridspec_kw={"height_ratios": [2, 1]})
    figure.subplots_adjust(left=0.13, right=0.98, bottom=0.17, top=0.78, hspace=0.25)
    xs = np.arange(1, 13)
    top.plot(xs, unit[:, 0], "o-", color=P4P["navy"], markersize=3.5, linewidth=1, label="C4 / PN0192")
    top.plot(xs, unit[:, 1], "s--", color=P4P["coral"], markerfacecolor="white", markersize=3.5, linewidth=1, label="C5 / PN0520")
    top.set_ylabel("Unit-norm signature", fontsize=8)
    handles, labels = top.get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.55, 0.79), ncol=2, fontsize=7.8)
    bottom.axhline(0, color=P4P["grey_navy"], linewidth=0.55)
    bottom.plot(xs, difference, "D-", color=P4P["blue"], markersize=3, linewidth=0.9)
    limit = max(abs(difference)) * 1.3
    bottom.set(ylim=(-limit, limit), xticks=xs, xticklabels=[f"S{i}" for i in xs])
    bottom.set_ylabel("C4 − C5", fontsize=8)
    bottom.set_xlabel("Sensor", fontsize=8)
    for axis in (top, bottom):
        axis.spines[["top", "right"]].set_visible(False)
        axis.tick_params(labelsize=7.5)
        axis.grid(axis="y", color=P4P["pipe_grey"], linewidth=0.5, alpha=0.6)
    figure.text(0.13, 0.93, "Reference-state sensor signatures", weight="bold", fontsize=9.5)
    figure.text(0.13, 0.865, f"Parent base demand · forward step 10⁻⁵ m³/s · cosine {cosine:.15f}", fontsize=7.8)
    save(figure, "sfig01_reference_signature_alignment")

    captions = {
        "fig01_parent_exact_map": (
            "Controlled network representations of the synthetic, uncalibrated GIS-informed Titahi Bay/Gloaming "
            "Hill model: (a) Parent, 770 nodes and 869 physical model pipes; (b) Exact, 179 retained nodes and "
            "259 equivalent hydraulic links, shown schematically as straight lines rather than physical pipe "
            "routes; and (c) Map, 45 nodes and 61 approximate route-derived links, drawn using their retained "
            "Parent-path crosswalks. All panels share the same Web Mercator projection, extent and orientation. "
            "Symbols identify the common source, 12 sensors and nine distinct physical truth sites; the four "
            "sensor/truth co-locations use combined square-and-disc symbols. Candidate records C6 and C9 share "
            "PN0466, which is displayed once. The controlled Map is distinct from the historical Semester 1 "
            "45-node benchmark."
        ),
        "sfig01_reference_signature_alignment": (
            "Finite-step sensor-signature alignment for two distinct physical sites in the retained Parent "
            "reference base demand profile (tensor index 0; total base demand 0.721273 L/s). Columns C4/PN0192 "
            "and C5/PN0520 are forward secants of model head drop with an added-demand step of 10⁻⁵ m³/s, each "
            "divided by its Euclidean norm across the same 12 sensors. The upper panel shows the unit-norm "
            "signatures; the lower panel shows C4 minus C5 on the same normalisation. Their cosine is "
            "0.997963578386818. This describes alignment at this state and finite perturbation; it does not "
            "establish structural non-identifiability or explain localisation failures. The duplicate records "
            "C6/C9 are excluded as a pair of locations."
        ),
    }
    for stem, caption in captions.items():
        (out / f"{stem}_caption.txt").write_text(caption + "\n", encoding="utf-8")
    manifest = {
        "package": "P4P Pass 02A, 2026-10-13",
        "branch": branch,
        "commit": commit,
        "manuscript": "main-9.pdf; user-specified working snapshot; not modified",
        "scientific_status": "retained-data visualisation, not fresh numerical reproduction",
        "projection": {
            "input": "EPSG:4326 longitude/latitude",
            "output": "EPSG:3857",
            "earth_radius_m": 6378137.0,
            "common_origin_easting_northing_m": origin.tolist(),
            "axes": "projected offsets in km; not ground distances",
            "projection_check_max_component_difference_m": projection_error,
        },
        "font": {
            "family": "DejaVu Sans",
            "path": str(font_path),
            "sha256": digest(font_path),
            "pdf": "embedded TrueType; pdf.fonttype=42",
            "svg": "selectable/editable text; DejaVu Sans needed for identical rendering",
        },
        "figures": [
            {
                "id": "fig01_parent_exact_map",
                "size_mm": [160, 91],
                "placement": "MAIN: Section 3.2; cross-reference from Section 3.6",
                "evidence_class": "design fact",
                "caption": captions["fig01_parent_exact_map"],
                "alt_text": (
                    "Three aligned geographic panels compare dense Parent pipes, retained Exact equivalent-link chords "
                    "and sparse controlled Map routes; the same source, 12 sensors and nine physical truth sites appear "
                    "in each."
                ),
                "long_description": (
                    "Common north-up Web Mercator offsets preserve all Parent identities through Exact and Map "
                    "crosswalks. Parent has 770 nodes/869 pipes; Exact 179/259; Map 45/61. Sensor squares and truth discs"
                    " combine at PN0019, PN0048, PN0466 and PN0520. C6 and C9 are a single physical site PN0466. Solid, "
                    "dashed and dotted edges distinguish physical model pipes, schematic equivalent links and approximate"
                    " route-derived links respectively."
                ),
                "uncertainty": "not applicable: design geometry, not an estimated effect",
            },
            {
                "id": "sfig01_reference_signature_alignment",
                "size_mm": [140, 89],
                "placement": "APPENDIX; optional cross-reference from Section 3.4.2",
                "evidence_class": "retained reference-state descriptive diagnostic",
                "caption": captions["sfig01_reference_signature_alignment"],
                "alt_text": (
                    "Two nearly aligned unit-norm profiles across sensors S1 to S12, with a separate signed-difference "
                    "panel, illustrate a cosine of 0.997963578386818 for distinct sites PN0192 and PN0520."
                ),
                "long_description": (
                    "Reference Parent tensor index zero, base demand 0.721273 L/s, positive added-demand forward step "
                    "1e-5 m3/s. Columns C4 and C5 are independently divided by their 12-sensor Euclidean norm; the bottom"
                    " panel shows their signed difference. The small difference is descriptive and gives no structural or"
                    " causal inference."
                ),
                "uncertainty": "not applicable: one retained deterministic state, no sample/interval claim",
            },
        ],
        "software": {
            "python": sys.version.split()[0],
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "matplotlib": matplotlib.__version__,
        },
    }
    verification = {
        "input_manifest_checks": manifest_checks,
        "crosswalk_checks": crosswalk_checks,
        "connected_graphs": graph_checks,
        "counts": {
            "Parent": [770, 869],
            "Exact": [179, 259],
            "Map": [45, 61],
            "sensors_each_panel": 12,
            "truth_sites_each_panel": 9,
            "candidate_records": 10,
            "sensor_truth_overlap": 4,
            "distinct_marked_nodes_including_source": 18,
        },
        "overlap_parent_ids": overlaps,
        "duplicate_candidate_records": {"PN0466": ["C6", "C9"]},
        "parent_polyline_endpoint_check": {
            "max_offset_m_projected": max(endpoint_errors),
            "count_above_0_1m": sum(e > 0.1 for e in endpoint_errors),
            "handling": "retained vertices preserved; no snap/edit; node coordinates come from verified Parent identity",
            "print_max_offset_mm_at_160mm_triptych": max(endpoint_errors) / ((high[0] - low[0]) * 1000) * 48,
        },
        "map_path_checks": {
            "contiguous_paths": 61,
            "unique_parent_pipes_referenced": len(used_parent_pipes),
            "max_length_check_difference_m": map_length_error,
            "handling": (
                "each approximate link preserves its Parent-path pipe segments; path sharing is not a partition of all Parent pipes"
            ),
        },
        "exact_edge_checks": {
            "verified_provenance_trees": 259,
            "geometry": "straight-line schematic; never interpreted as physical routes",
        },
        "signature": {
            "matrix_shape": list(tensor.shape),
            "state": "base",
            "tensor_index": 0,
            "base_demand_m3s": float(states.iloc[0].total_consumption_m3s),
            "finite_entries": int(np.isfinite(tensor).sum()),
            "total_entries": int(tensor.size),
            "candidate_records": 10,
            "deduplicated_physical_sites": 9,
            "C6_C9_identical_states": 337,
            "columns": ["C4/PN0192", "C5/PN0520"],
            "cosine_recomputed": cosine,
            "cosine_retained_ambiguity_matrix": float(ambiguity[3, 4]),
            "normalisation": "each column L2 norm across 12 sensors",
            "epsilon_m3s": 1e-5,
            "max_abs_unit_norm_difference": float(abs(difference).max()),
            "decision": "APPENDIX",
            "rationale": (
                "The profile/difference makes finite-step alignment interpretable, but the methods main text already "
                "describes sensitivity and has a tight page budget. Appendix placement prevents a descriptive example"
                " from becoming a headline causal result."
            ),
        },
        "artifact_checks": {
            "canvas_text_bounds": "PASS before export",
            "raster": "350 dpi, white opaque background",
            "exported_pdf_visual_review": "PENDING",
            "grayscale_review": "PENDING",
            "colour_vision_redundancy_review": "PENDING; shapes and line patterns encode roles without hue",
            "placed_manuscript_review": "PENDING; integration explicitly outside scope",
        },
        "scope": "No solves, inverse runs, accuracy recomputation, manuscript edits, frozen-evidence edits, branch switch or commits.",
    }
    for key, entry in input_files.items():
        path = repo / key if not Path(key).is_absolute() else Path(key)
        assert digest(path) == entry["sha256"], f"Input changed during generation: {path}"
    verification["all_registered_inputs_unchanged_after_generation"] = True
    json_write(out / "source_manifest.json", {"branch": branch, "commit": commit, "files": input_files})
    json_write(out / "figure_manifest_paper.json", manifest)
    json_write(out / "VERIFICATION.json", verification)
    print(
        json.dumps(
            {
                "output": str(out),
                "branch": branch,
                "commit": commit,
                "counts": verification["counts"],
                "cosine": cosine,
                "files": len(list(out.rglob("*"))),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
