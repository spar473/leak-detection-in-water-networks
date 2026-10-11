"""Export undecorated network assets from the saved network CSVs."""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .common import DESIGN, ROOT, sha256, write_json
from .render import network, style


def draw_raw(csv, size, roles=False):
    table = pd.read_csv(csv, float_precision="round_trip")
    display_table = table.copy()
    display_table["truth"] = False
    if not roles:
        display_table["sensor"] = False
        display_table["source"] = False
    fig = network(display_table, size, style("poster"))
    ax = fig.axes[0]
    for artist in list(fig.texts) + list(fig.legends) + list(ax.texts) + list(ax.lines):
        artist.remove()
    nodes = table[table.kind.eq("node")]
    ax.set_position([0.02, 0.02, 0.96, 0.96])
    for column, setter in (("x", ax.set_xlim), ("y", ax.set_ylim)):
        low, high = nodes[column].min(), nodes[column].max()
        margin = 0.045 * (high - low)
        setter(low - margin, high + margin)
    np.testing.assert_array_equal(
        ax.collections[0].get_segments(),
        np.stack(
            [
                table.loc[table.kind.eq("edge"), ["x", "y"]].to_numpy(),
                table.loc[table.kind.eq("edge"), ["x2", "y2"]].to_numpy(),
            ],
            axis=1,
        ),
    )
    np.testing.assert_array_equal(ax.collections[1].get_offsets(), nodes[["x", "y"]].to_numpy())
    assert not fig.texts and not fig.legends and not ax.texts and not ax.lines
    assert ax.get_aspect() == 1.0
    return fig


def parent_table(output):
    sources = [DESIGN / "parent" / filename for filename in ("parent_nodes.csv", "parent_pipes.csv", "parent_network.json")]
    nodes = pd.read_csv(sources[0], float_precision="round_trip")
    pipes = pd.read_csv(sources[1], float_precision="round_trip")
    assert len(nodes) == 770 and len(pipes) == 869
    lookup = nodes.set_index("parent_node_id")
    records = [
        {
            "kind": "node",
            "identity": r.parent_node_id,
            "x": r.x_m,
            "y": r.y_m,
            "source": bool(r.is_source_boundary),
            "sensor": False,
            "truth": False,
        }
        for r in nodes.itertuples()
    ]
    for r in pipes.itertuples():
        start, end = lookup.loc[r.from_parent_node_id], lookup.loc[r.to_parent_node_id]
        records.append(
            {
                "kind": "edge",
                "identity": r.parent_pipe_id,
                "source_id": r.from_parent_node_id,
                "target_id": r.to_parent_node_id,
                "x": start.x_m,
                "y": start.y_m,
                "x2": end.x_m,
                "y2": end.y_m,
            }
        )
    # The shared annotated renderer expects a scale record; all decorations are
    # removed by draw_raw before export. The authoritative node/edge rows remain.
    records.append(
        {
            "kind": "scale_bar",
            "identity": "unused_scale",
            "x": nodes.x_m.min(),
            "y": nodes.y_m.min(),
            "x2": nodes.x_m.min() + 500,
            "y2": nodes.y_m.min(),
            "length_m": 500,
        }
    )
    csv = output / "network_770_plotted_data.csv"
    pd.DataFrame(records).to_csv(csv, index=False, float_format="%.17g")
    return csv, {p.relative_to(ROOT).as_posix(): sha256(p) for p in sources}


def export(package):
    output = package / "raw_networks"
    output.mkdir(exist_ok=True)
    records = []
    lines = [
        "# Raw network assets",
        "",
        "Retained coordinates and topology, matching the main diagrams. No headings, legends, "
        "scale bars or truth-site highlights. PNG, SVG and PDF backgrounds are transparent.",
        "",
        "Plain versions contain only nodes and pipes. Sensor versions also show 12 sensor squares "
        "and the supply triangle. Historical n45 is distinct from the controlled Map reduction.",
        "",
        "| Network | Variant | PNG | PDF | SVG |",
        "|---|---|---|---|---|",
    ]
    for size in (45, 179, 770):
        if size == 770:
            csv, sources = parent_table(output)
        else:
            csv = package / "05_plotted_data" / f"network_{size}.csv"
            sources = {}
        table = pd.read_csv(csv, float_precision="round_trip")
        assert table.kind.eq("node").sum() == size
        assert table.kind.eq("edge").sum() == {45: 61, 179: 259, 770: 869}[size]
        for roles in (False,) if size == 770 else (False, True):
            name = f"network_{size}_raw" + ("_sensors" if roles else "")
            fig = draw_raw(csv, size, roles)
            files = {}
            for ext in ("png", "pdf", "svg"):
                path = output / f"{name}.{ext}"
                fig.savefig(path, dpi=450, transparent=True, bbox_inches="tight", pad_inches=0.02)
                files[ext] = path.relative_to(package).as_posix()
            plt.close(fig)
            links = " | ".join(f"[{ext.upper()}]({(output / f'{name}.{ext}').as_posix()})" for ext in ("png", "pdf", "svg"))
            lines.append(f"| {size} nodes | {'Sensors and source' if roles else 'Topology only'} | {links} |")
            records.append(
                {
                    "name": name,
                    "nodes": size,
                    "links": int(table.kind.eq("edge").sum()),
                    "sensor_source_overlay": roles,
                    "tested_truth_overlay": False,
                    "source_csv": csv.relative_to(ROOT).as_posix(),
                    "source_sha256": sha256(csv),
                    "sources": sources,
                    "edge_geometry": "Straight endpoint segments in retained projected coordinates; no new pipe routes inferred.",
                    "topology_and_coordinates_checked": True,
                    "equal_aspect": True,
                    "files": files,
                }
            )
    lines += [
        "",
        "Regenerate from repository root (no experiments):",
        "",
        "```powershell",
        f"python -m scripts.visual_reports.legacy_poster_package.raw_networks --package {package.relative_to(ROOT).as_posix()}",
        "```",
        "",
    ]
    (output / "README.md").write_text("\n".join(lines), encoding="utf-8")
    write_json(output / "metadata.json", {"variants": records, "experiment_calls": 0, "transparent_background": True})
    if (package / "MANIFEST.json").exists():
        from .delivery import finalize

        finalize(package)
    print(f"Exported {len(records)} raw network variants", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    args = parser.parse_args()
    package = args.package.resolve()
    if not package.is_relative_to(ROOT / "results") or not (package / "05_plotted_data").is_dir():
        parser.error("package must be an existing plotted-data package under repository results")
    export(package)
