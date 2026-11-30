"""Port pass02 retained-route map logic; no network or hydraulic computation."""

import json

import numpy as np
from inputs import frame
from matplotlib.collections import LineCollection
from matplotlib.legend_handler import HandlerTuple
from matplotlib.lines import Line2D
from style import C, canvas, save

STEM = "f03_networks"


def project(lonlat):
    lonlat = np.asarray(lonlat)
    r = 6378137.0
    return np.column_stack((r * np.deg2rad(lonlat[:, 0]), r * np.log(np.tan(np.pi / 4 + np.deg2rad(lonlat[:, 1]) / 2))))


def build(out_dir):
    nodes, pipes = frame("nodes").set_index("parent_node_id", drop=False), frame("pipes")
    exact, links = frame("exact_nodes"), frame("exact_pipes")
    mapped, paths = frame("map_nodes"), frame("map_paths")
    sensors, truths = frame("sensors"), frame("truths")
    xy_abs = project(nodes[["longitude", "latitude"]].to_numpy())
    origin = xy_abs.min(0)
    xy = (xy_abs - origin) / 1000
    pos = dict(zip(nodes.index, xy, strict=True))
    routes = {r.parent_pipe_id: (project(json.loads(r.geometry_lonlat)) - origin) / 1000 for r in pipes.itertuples()}
    exact_lines = [np.array([pos[a], pos[b]]) for a, b in zip(links.from_parent_node_id, links.to_parent_node_id, strict=True)]
    map_lines = [routes[p] for row in paths.itertuples() for p in row.parent_path_pipe_ids.split("|")]
    sensor_ids, truth_ids = set(sensors.parent_node_id), set(truths.parent_node_id)
    source = nodes[nodes.is_source_boundary].parent_node_id.item()
    fig = canvas(70)
    axes = fig.subplots(1, 3, sharex=True, sharey=True)
    fig.subplots_adjust(left=0.075, right=0.985, bottom=0.27, top=0.83, wspace=0.11)
    vertices = np.vstack(list(routes.values()))
    low, high = np.minimum(xy.min(0), vertices.min(0)) - 0.12, np.maximum(xy.max(0), vertices.max(0)) + 0.12
    specs = [("Parent", nodes, list(routes.values()), "-"), ("Exact", exact, exact_lines, "--"), ("Map", mapped, map_lines, ":")]
    for i, (ax, (name, table, lines, ls)) in enumerate(zip(axes, specs, strict=True)):
        ax.add_collection(LineCollection(lines, colors=C["pipe"] if i == 0 else C["grey"], linewidths=0.45, linestyles=ls))
        unmarked = set(table.parent_node_id) - sensor_ids - truth_ids - {source}
        regular = np.array([pos[n] for n in sorted(unmarked)])
        ax.scatter(regular[:, 0], regular[:, 1], s=2.5, facecolor="white", edgecolor=C["grey"], lw=0.25, zorder=2)
        for n in sorted(sensor_ids):
            ax.plot(*pos[n], marker="s", ms=4.5, mfc=C["azure"], mec=C["navy"], mew=0.5, zorder=4)
        for n in sorted(truth_ids):
            ax.plot(*pos[n], marker="o", ms=2.7 if n in sensor_ids else 3.3, mfc=C["coral"], mec=C["navy"], mew=0.4, zorder=5)
        ax.plot(*pos[source], marker="^", ms=4, mfc=C["lavender"], mec=C["navy"], mew=0.4, zorder=6)
        ax.set(xlim=(low[0], high[0]), ylim=(low[1], high[1]), aspect="equal")
        ax.set_xticks([0, 1, 2])
        ax.set_yticks([0, 1, 2])
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_title(f"({'abc'[i]})  {name}", loc="left", fontsize=9, weight="bold", y=1.14)
        ax.text(
            0,
            1.01,
            f"{len(table)} nodes / {len(pipes) if i == 0 else len(links) if i == 1 else len(paths)} links",
            transform=ax.transAxes,
            fontsize=8,
            va="bottom",
        )
    axes[0].set_ylabel("Northing offset (km)")
    fig.text(0.54, 0.145, "Easting offset (km)", ha="center", fontsize=9)

    def marker(shape, color, ms=4):
        return Line2D([], [], ls="none", marker=shape, mfc=color, mec=C["navy"], mew=0.5, ms=ms)

    overlap = (marker("s", C["azure"]), marker("o", C["coral"], 2.4))
    fig.legend(
        [marker("^", C["lavender"]), marker("s", C["azure"]), marker("o", C["coral"]), overlap],
        ["Source", "Sensors (12)", "Truth sites (9)", "Truth at a sensor (4 of 9)"],
        handler_map={tuple: HandlerTuple(ndivide=1)},
        loc="lower center",
        bbox_to_anchor=(0.53, 0.045),
        ncol=4,
        columnspacing=1,
    )
    fig.text(0.53, 0.02, "Parent: solid routes · Exact: dashed chords · Map: dotted routes", ha="center", fontsize=8)
    return save(fig, out_dir, STEM)
