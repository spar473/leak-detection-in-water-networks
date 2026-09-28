"""Final paper figure suite for the report (``figNN`` / ``sfigNN``), from stored rows only.

This is the journal-style suite of ``docs/FIGURE_GUIDE.md`` (paper profile, final
printed width 0.9 x 16 cm): neutral panel headings with bold ``(a)`` labels, at
most four legend entries, thin lines and small markers, and one claim per
figure. It builds on the verified report-support package:

- figures whose content was already reviewed are rebuilt by the same builders in
  ``report_support_figures.py`` and then restyled (data unchanged);
- F2 and F8 are redrawn with less clutter (F8 keeps top-1 and within 500 m);
- F1 (network and exact-reduction staircase) and F5 (candidate-density curves)
  are new, from retained network files and the wrap-up curves.

Every figure reconciles its drawn values with its source CSV and writes PDF,
SVG, a 350 dpi PNG and a caption JSON into ``<package>/figures/paper/``. File
numbers follow the report's figure register (fig01 = F1, ...); the compiled
report renumbers them in order of appearance. Run after the two report-support
scripts::

    python scripts/representation_study/candidate_density/report_paper_figures.py --out <package>
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from representation_study.candidate_density import report_support as rs
from representation_study.candidate_density import report_support_figures as rsf

plt = rsf.plt
P4P = rsf.P4P
LIN, NL = rs.METHODS
EST = rsf.EST
ROOT = rs.ROOT
NETWORK = rs.NETWORK
SURFACE = "paper"
WIDTH_IN = rsf.WIDTH_IN
OUT = rs.OUT
PAPER = OUT / "figures/paper"
SOURCE = PAPER / "source"
REGISTRY: list[dict] = []

#: working-set stem -> (paper stem, register slot, neutral title)
NAMES = {
    "F1": ("fig01_network_and_reduction", "F1", "Study network and exact reduction"),
    "F2_exactness_and_cost": ("fig02_exactness_and_cost", "F2", "Exactness and cost of the reduction ladder"),
    "F4_truth_groups_vs_sigma": ("fig04_accuracy_by_truth_group", "F4", "Accuracy by noise level and truth group"),
    "F5": ("fig05_candidate_density", "F5", "Accuracy against candidate-pool size"),
    "F6_coverage_burden": ("fig06_coverage_burden", "F6", "Shortlist coverage against inspection burden"),
    "F7_magnitude_error": ("fig07_magnitude_error", "F7", "Leak-magnitude error"),
    "F8_snr_accuracy": ("fig08_snr_accuracy", "F8", "Accuracy against sensor signal-to-noise ratio"),
    "F9_sensor_count_mechanism": ("fig09_sensor_count", "F9", "Accuracy against sensor count"),
    "F_map_fixed": ("sfig01_site_map", "appendix D", "Within-500 m accuracy by truth site"),
    "S2_location_heterogeneity_fixed": ("sfig02_site_heterogeneity", "appendix D", "Top-1 by truth site and pool size"),
    "F6_conditions_fixed": ("sfig03_pool_conditions", "appendix D", "Top-1 by pool size, leak size and noise"),
    "efig06_warm_start_threshold_fixed": ("sfig04_warm_start", "appendix D", "Warm-start threshold across rungs"),
    "F_sigma_trimmed": ("sfig05_accuracy_by_noise", "appendix D", "Accuracy against noise for three leak sizes"),
    "F_dens_snr_trimmed": ("sfig06_density_by_noise", "appendix D", "Accuracy against pool size by leak size and noise"),
}
TITLE = re.compile(r"^\((?P<letter>[a-z])\)\s*(?P<heading>.*)$")
DONE = re.compile(r"^\$\\mathbf\{\([a-z]\)\}\$")


# --------------------------------------------------------------------------- style
def panel_label(axis, letter: str, title: str) -> None:
    """Bold (a) label and a regular-weight neutral heading, top left."""
    title = SHORT_HEADINGS.get(title, title)
    heading = f" {title}" if title else ""
    axis.set_title(rf"$\mathbf{{({letter})}}${heading}", loc="left", color=P4P["navy"], fontsize=8.7,
                   fontweight="normal", pad=4)


SHORT_HEADINGS = {"Linear nearest signature": "Linear", "Nonlinear one-sparse": "Nonlinear", "1% (exploratory)": "1% (expl.)"}
LABEL_REWRITES = {"Noise σ (mm); 0 = noiseless, not joined": "Noise σ (mm)"}
STEM_LABEL_REWRITES = {"F9_sensor_count_mechanism": {"Top-1": "Accuracy"}}


def main_axes(figure) -> list:
    return [axis for axis in figure.axes if axis.get_label() != "<colorbar>"]


def polish(figure, stem: str) -> None:
    """Journal restyle that never changes plotted data."""
    axes = main_axes(figure)
    lettered = any(TITLE.match(axis.get_title(loc="left")) or DONE.match(axis.get_title(loc="left")) for axis in axes)
    letters = iter("abcdefghijklmnop")
    for axis in axes:
        match = TITLE.match(axis.get_title(loc="left"))
        if DONE.match(axis.get_title(loc="left")):
            pass
        elif match:
            panel_label(axis, match["letter"], SHORT_HEADINGS.get(match["heading"], match["heading"]))
        elif not lettered and len(axes) > 1:
            heading = axis.get_title(loc="center") or axis.get_title(loc="left")
            axis.set_title("", loc="center")
            panel_label(axis, next(letters), SHORT_HEADINGS.get(heading, heading))
        for loc in ("center", "right"):
            title = axis.title if loc == "center" else axis._right_title
            title.set_fontweight("normal")
        rewrites = {**LABEL_REWRITES, **STEM_LABEL_REWRITES.get(stem, {})}
        for getter, setter in ((axis.get_xlabel, axis.set_xlabel), (axis.get_ylabel, axis.set_ylabel)):
            if getter() in rewrites:
                setter(rewrites[getter()])
        if stem == "efig06_warm_start_threshold_fixed":
            axis.tick_params(axis="x", labelrotation=45, labelsize=7.5)
            for label in axis.get_xticklabels():
                label.set_horizontalalignment("right")
                label.set_rotation_mode("anchor")
        for line in axis.get_lines():
            marker = line.get_marker()
            if marker not in (None, "None", "", " ", "_", "|"):
                line.set_markersize(min(line.get_markersize(), 3.8))
                line.set_markeredgewidth(0.5)
            if line.get_linewidth() > 1.3:
                line.set_linewidth(1.3)
        for collection in axis.collections:
            if type(collection).__name__ == "LineCollection" and collection.get_label().startswith("_"):
                widths = collection.get_linewidths()
                if len(widths) and max(widths) > 0.6 and len(collection.get_segments()) < 400:
                    collection.set_linewidths(0.6)
        for spine in ("left", "bottom"):
            axis.spines[spine].set_linewidth(0.65)


def move_note_to_caption(figure, caption: dict) -> dict:
    """A figure-level note (supxlabel) belongs in the manuscript caption."""
    note = figure._supxlabel.get_text() if figure._supxlabel is not None else ""
    if not note:
        return caption
    figure._supxlabel.remove()
    figure._supxlabel = None
    caption = dict(caption)
    phrase = "collapse rates are annotated for the 0.1 mm slice and for all noisy σ pooled"
    rs.require(phrase in caption["caption"], "paper_caption_note_phrase")
    detail = note.split(":\n", 1)[1]
    caption["caption"] = caption["caption"].replace(phrase, "collapse rates are " + detail)
    return caption


def caption_record(caption: dict, stem: str, title: str) -> dict:
    record = dict(caption)
    qualifications = record.get("qualifications", [])
    record["qualifications"] = [q for q in qualifications if not q.startswith(("fix of", "trimmed version"))]
    derived = [q for q in qualifications if q.startswith(("fix of", "trimmed version"))]
    if derived:
        record["derived_from_working_figure"] = derived
    record["title"] = title
    return record


def save(figure, stem: str, source: pd.DataFrame, caption: dict, inputs: list[Path], slot: str) -> None:
    paper_stem, register_slot, title = NAMES[stem]
    caption = move_note_to_caption(figure, caption)
    polish(figure, stem)
    worst = rsf.reconcile(figure, source)
    SOURCE.mkdir(parents=True, exist_ok=True)
    source_path = SOURCE / f"{paper_stem}.csv"
    source.to_csv(source_path, index=False, lineterminator="\n")
    outputs = rsf.export_figure(figure, PAPER / paper_stem, SURFACE)
    records = []
    for path in outputs:
        record = {"path": rs.rel(path), "format": path.suffix[1:], "sha256": rs.sha256(path)}
        if path.suffix == ".png":
            from PIL import Image

            with Image.open(path) as image:
                record["pixel_dimensions"] = list(image.size)
                record["placed_width_in_at_350dpi"] = round(image.size[0] / 350, 3)
            record["dpi"] = 350
        records.append(record)
    plt.close(figure)
    payload = {"figure_id": paper_stem, "report_slot": register_slot, "surface": SURFACE,
               "target_placed_width_mm": round(WIDTH_IN * 25.4, 1), **caption_record(caption, paper_stem, title),
               "evidence_status": caption.get("evidence_status", rs.POSTHOC),
               "sources": [rsf.source_record(p) for p in inputs], "plotted_values": rsf.source_record(source_path),
               "plotted_values_max_abs_difference": worst, "manual_values_used": False,
               "outputs": records, "generator": rsf.source_record(Path(__file__)),
               "builder": rsf.source_record(Path(rsf.__file__))}
    caption_path = PAPER / f"{paper_stem}.caption.json"
    rs.write_json(caption_path, payload)
    REGISTRY.append({"figure_id": paper_stem, "slot": register_slot, "title": title,
                     "caption_json": rsf.source_record(caption_path), "source_csv": rsf.source_record(source_path),
                     "outputs": records, "plotted_values_max_abs_difference": worst})


rows = rsf.rows
gid = rsf.gid
probability_axis = rsf.probability_axis
finish_axis = rsf.finish_axis


# --------------------------------------------------------------------------- F1 (new)
def km(frame: pd.DataFrame, ids) -> tuple[np.ndarray, np.ndarray]:
    xy = frame.loc[list(ids)]
    return xy.x_m.to_numpy() / 1000, xy.y_m.to_numpy() / 1000


def provenance_pipes(tree: dict) -> list[str]:
    if tree.get("op") == "parent_pipe":
        return [tree["parent_pipe_id"]]
    return [pipe for member in tree.get("members", []) for pipe in provenance_pipes(member)]


def figure_f1() -> None:
    nodes_path = NETWORK / "parent/parent_nodes.csv"
    pipes_path = NETWORK / "parent/parent_pipes.csv"
    exact_nodes_path = NETWORK / "exact_reduced/exact_reduced_nodes.csv"
    provenance_path = NETWORK / "exact_reduced/exact_reduced_edge_provenance.json"
    operations_path = NETWORK / "exact_reduced/exact_reduction_operations.json"
    curve_path = ROOT / "results/representation/e5_20260915/figures/tables/head_error_curve.csv"
    map_nodes_path = NETWORK / "map_reduced/map_reduced_node_parent_crosswalk.csv"
    map_edges_path = NETWORK / "map_reduced/map_reduced_edge_parent_paths.csv"
    nodes = pd.read_csv(nodes_path).set_index("parent_node_id")
    pipes = pd.read_csv(pipes_path)
    exact = pd.read_csv(exact_nodes_path)
    provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    operations = json.loads(operations_path.read_text(encoding="utf-8"))
    curve = pd.read_csv(curve_path).sort_values("prefix")
    map_nodes = pd.read_csv(map_nodes_path)
    map_edges = pd.read_csv(map_edges_path)
    sensors = rs.load_sensor_set()
    truths = sorted(exact[exact.is_leak_candidate].parent_node_id)
    source_id = exact.loc[exact.is_source_boundary, "parent_node_id"].tolist()
    rs.require(len(nodes) == 770 and len(pipes) == 869 and len(exact) == 179, "f1_network_sizes")
    rs.require(sorted(exact[exact.is_sensor].parent_node_id) == sorted(sensors), "f1_sensor_set_matches")
    rs.require(len(truths) == 9 and len(source_id) == 1, "f1_truths_and_source")
    rs.require(len(map_nodes) == 45 and len(map_edges) == 61, "f1_map_sizes")
    rs.require(set(sensors) <= set(map_nodes.parent_node_id) and set(truths) <= set(map_nodes.parent_node_id),
               "f1_map_carries_roles")
    represented = {pipe for edge in provenance for pipe in provenance_pipes(edge["provenance_tree"])}
    rs.require(len(represented) == 608, "f1_represented_parent_pipes", n=len(represented))
    # Staircase: replay node and edge counts over the 610 operations; must equal the stored prefix curve.
    removes_node = {"prune_dead_end": 1, "contract_series": 1, "merge_parallel": 0}
    removes_edge = {"prune_dead_end": 1, "contract_series": 1, "merge_parallel": 1}
    kinds = [op["operation"] for op in sorted(operations, key=lambda o: o["sequence"])]
    node_count = 770 - np.concatenate([[0], np.cumsum([removes_node[k] for k in kinds])])
    edge_count = 869 - np.concatenate([[0], np.cumsum([removes_edge[k] for k in kinds])])
    rs.require(np.array_equal(node_count, curve.node_count.to_numpy()), "f1_staircase_matches_prefix_curve")
    rs.require(np.array_equal(edge_count, curve.edge_count.to_numpy()), "f1_edge_staircase_matches_prefix_curve")

    figure = plt.figure(figsize=(WIDTH_IN, 4.55), constrained_layout=True)
    grid = figure.add_gridspec(2, 2, height_ratios=[2.35, 1.0])
    left, right = figure.add_subplot(grid[0, 0]), figure.add_subplot(grid[0, 1])
    stair = figure.add_subplot(grid[1, :])
    out = []
    lookup = nodes[["x_m", "y_m"]] / 1000
    segments = {pid: [[lookup.loc[a].x_m, lookup.loc[a].y_m], [lookup.loc[b].x_m, lookup.loc[b].y_m]]
                for pid, a, b in pipes[["parent_pipe_id", "from_parent_node_id", "to_parent_node_id"]].itertuples(index=False)}
    removed = [segments[p] for p in pipes.parent_pipe_id if p not in represented]
    kept = [segments[p] for p in pipes.parent_pipe_id if p in represented]
    left.add_collection(rsf.LineCollection(removed, colors=P4P["mahina"], linewidths=0.6, zorder=1, label="removed"))
    left.add_collection(rsf.LineCollection(kept, colors=P4P["grey_navy"], linewidths=0.55, zorder=2, label="kept"))
    x, y = km(nodes, exact.parent_node_id)
    dots = left.scatter(x, y, s=2.2, color=P4P["navy"], linewidths=0, zorder=3)
    gid(left, dots, "a:retained_nodes")
    out.append(rows("a:retained_nodes", "a", x, y, node_id=exact.parent_node_id.to_numpy(), role="retained exact-reduced node"))
    map_segments = [[[lookup.loc[a].x_m, lookup.loc[a].y_m], [lookup.loc[b].x_m, lookup.loc[b].y_m]]
                    for a, b in map_edges[["from_parent_node_id", "to_parent_node_id"]].itertuples(index=False)]
    right.add_collection(rsf.LineCollection(map_segments, colors=P4P["grey_navy"], linewidths=0.7, zorder=2, label="map"))
    x, y = km(nodes, map_nodes.parent_node_id)
    dots = right.scatter(x, y, s=5, color=P4P["navy"], linewidths=0, zorder=3)
    gid(right, dots, "b:map_nodes")
    out.append(rows("b:map_nodes", "b", x, y, node_id=map_nodes.parent_node_id.to_numpy(), role="map-reduced node"))
    for axis, letter in ((left, "a"), (right, "b")):
        for name, ids, marker, size, face, edge in (
                ("sensors", sensors, "s", 22, "none", P4P["coral"]),
                ("truths", truths, "o", 13, P4P["azure"], P4P["navy"]),
                ("source", source_id, "^", 30, P4P["navy"], P4P["navy"])):
            x, y = km(nodes, ids)
            points = axis.scatter(x, y, marker=marker, s=size, facecolor=face, edgecolor=edge, linewidths=0.8, zorder=5)
            gid(axis, points, f"{letter}:{name}")
            out.append(rows(f"{letter}:{name}", letter, x, y, node_id=list(ids), role=name))
        axis.set_aspect("equal")
        axis.set_xlim(-0.08, 2.87)
        axis.set_ylim(-0.08, 2.97)
        axis.set_xticks([0, 1, 2])
        axis.set_yticks([0, 1, 2])
        axis.set_xlabel("East (km)")
        finish_axis(axis, surface=SURFACE)
    left.set_ylabel("North (km)")
    right.tick_params(labelleft=False)
    panel_label(left, "a", "Parent and exact-reduced")
    panel_label(right, "b", "Map-reduced (approximate)")
    legend = [rsf.Line2D([], [], color=P4P["grey_navy"], linewidth=0.8, label="Pipe kept in an exact-reduced edge"),
              rsf.Line2D([], [], color=P4P["mahina"], linewidth=0.8, label="Pipe removed (zero flow)"),
              rsf.Line2D([], [], marker="s", markersize=4.5, linestyle="none", markerfacecolor="none",
                         markeredgecolor=P4P["coral"], label="Pressure sensor (12)"),
              rsf.Line2D([], [], marker="o", markersize=3.8, linestyle="none", markerfacecolor=P4P["azure"],
                         markeredgecolor=P4P["navy"], label="Original truth site (9)")]
    figure.legend(handles=legend, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5, frameon=False)
    steps = np.arange(len(node_count))
    line = stair.plot(steps, node_count, color=P4P["navy"], linewidth=1.1, drawstyle="steps-post")[0]
    gid(stair, line, "c:nodes")
    out.append(rows("c:nodes", "c", steps, node_count, operations_applied=steps, node_count=node_count,
                    edge_count=edge_count, operation=["none", *kinds]))
    colours = {"prune_dead_end": P4P["azure"], "contract_series": P4P["blue"], "merge_parallel": P4P["coral"]}
    for kind, label in (("prune_dead_end", "dead-end prune"), ("contract_series", "series contraction"),
                        ("merge_parallel", "parallel merge")):
        where = np.flatnonzero(np.array(kinds) == kind) + 1
        stair.vlines(where, 0, 32, color=colours[kind], linewidth=0.45, label=f"{label} ({len(where)})")
    rungs = [770, 561, 466, 370, 275, 179]
    at = [int(np.flatnonzero(node_count == r)[-1]) for r in rungs]
    marks = stair.plot(at, rungs, linestyle="none", marker="o", markersize=3.6, markerfacecolor="white",
                       markeredgecolor=P4P["navy"])[0]
    gid(stair, marks, "c:rungs")
    out.append(rows("c:rungs", "c", at, rungs, operations_applied=at, node_count=rungs, role="E5 rung"))
    for x_, r in zip(at, rungs, strict=True):
        offset = (5, 1) if r == 770 else (-3, -11) if r == 179 else (3, 3)
        stair.annotate(str(r), (x_, r), xytext=offset, textcoords="offset points", fontsize=7.5, color=P4P["navy"],
                       ha="right" if r == 179 else "left")
    stair.set_xlim(-5, steps[-1] + 5)
    stair.set_ylim(0, 900)
    stair.set_yticks([0, 200, 400, 600, 800])
    stair.set_xlabel("Exact operations applied")
    stair.set_ylabel("Nodes")
    stair.legend(loc="lower left", fontsize=7.5, frameon=False, ncol=3, handlelength=0.8, bbox_to_anchor=(0.01, 0.07))
    finish_axis(stair, surface=SURFACE, grid_axis="y")
    panel_label(stair, "c", "Exact reduction sequence")
    caption = {
        "caption": ("(a) The Parent network built from public GIS geometry (770 nodes, 869 pipes) with the 179 nodes "
                    "retained by exact reduction (dots). Dark pipes are represented inside one of the 259 exact-reduced "
                    "edges (608 pipes); light pipes are removed as provably zero-flow dead ends (261 pipes). Coral squares "
                    "are the 12 pressure sensors, blue circles the nine original truth sites (four of them sensor nodes) "
                    "and the triangle the fixed-head source. (b) The map-reduced network (45 nodes, 61 pipes), an "
                    "approximate topology heuristic on the same Parent, with the same sensors and truth sites; its pipes "
                    "are drawn as straight chords. (c) Node count over the 610 exact operations (230 dead-end prunes, "
                    "361 series contractions, 19 reduction-created parallel merges, ticks at the bottom); open circles "
                    "mark the six E5 rungs; the map-reduced network (45 nodes) is not on this sequence. "
                    "Reduction stops at 179 because star-mesh elimination is not exact for the "
                    "Hazen-Williams exponent 1.852. Exactness holds for the stated demand and role assignments."),
        "alt_text": ("Two maps of the same water network, one with the full and exact-reduced pipes and one with a "
                     "45-node approximate network, plus a staircase showing node count falling from 770 to 179."),
        "denominators": "770/869 Parent; 179/259 exact-reduced; 45/61 map-reduced; 610 operations",
        "uncertainty": "none (network definition)",
        "qualifications": ["representative public-GIS geometry, not a calibrated utility model",
                           "straight chords in (b) are not pipe routes"],
        "evidence_status": "design fact",
    }
    save(figure, "F1", pd.concat(out, ignore_index=True), caption,
         [nodes_path, pipes_path, exact_nodes_path, provenance_path, operations_path, curve_path, map_nodes_path,
          map_edges_path, rs.INPUTS["sensor_subsets"]], "F1")


# --------------------------------------------------------------------------- F2 (redrawn)
def figure_f2() -> None:
    gate_path = rs.INPUTS["e5_forward_map_gate"]
    curve_path = ROOT / "results/representation/e5_20260915/figures/tables/head_error_curve.csv"
    tract_path = rs.INPUTS["e5_nonlinear_tractability"]
    linear_path = rs.INPUTS["e5_linear_rerun_summary"]
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    curve = pd.read_csv(curve_path)
    tract = pd.read_csv(tract_path).sort_values("n_nodes")
    linear = pd.DataFrame(json.loads(linear_path.read_text(encoding="utf-8"))["rungs"]).sort_values("n_nodes")
    rs.require(sorted(tract.n_nodes) == sorted(linear.n_nodes), "f2_same_rungs")
    rungs = sorted(tract.n_nodes)
    floor = 1e-21
    figure, (left, right) = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.75), constrained_layout=True)
    out = []
    dh = pd.DataFrame(gate["per_rung"]).sort_values("target")
    heads = curve[curve.node_count.isin(rungs)].sort_values("node_count")
    series = (("sensor_dh", dh.target, dh.max_abs_diff_m, "Sensor head vs 179-node rung", "o", P4P["navy"]),
              ("head_state0", heads.node_count, heads.max_head_error_state0_m, "Retained heads, state 0", "s", P4P["blue"]),
              ("head_state114", heads.node_count, heads.max_head_error_state114_m, "Retained heads, state 114", "^",
               P4P["azure"]))
    for name, x, y, label, marker, colour in series:
        y = np.asarray(y, float)
        shown = np.where(y > 0, y, floor)
        line = left.plot(x, shown, marker=marker, color=colour, markeredgecolor=P4P["navy"], markersize=3.6,
                         linewidth=1.0, label=label)[0]
        gid(left, line, f"a:{name}")
        out.append(rows(f"a:{name}", "a", x, shown, node_count=np.asarray(x), value_m=y,
                        exact_zero_shown_at_floor=(y == 0), gate_m=gate["tolerance_m"]))
    left.axhline(gate["tolerance_m"], color=P4P["coral"], linestyle=(0, (4, 2)), linewidth=0.9)
    exponent = int(round(np.log10(gate["tolerance_m"])))
    rs.require(np.isclose(gate["tolerance_m"], 10.0 ** exponent), "f2_gate_is_power_of_ten")
    left.text(rungs[-1], gate["tolerance_m"] * 2.5, f"gate 10$^{{{exponent}}}$ m", ha="right", va="bottom",
              color=P4P["coral"], fontsize=7.5)
    left.set_yscale("log")
    left.set_ylim(floor / 4, 1e-5)
    left.set_yticks([floor, 1e-18, 1e-15, 1e-12, 1e-9, 1e-6])
    left.set_yticklabels(["0", "10$^{-18}$", "10$^{-15}$", "10$^{-12}$", "10$^{-9}$", "10$^{-6}$"])
    left.yaxis.set_minor_locator(rsf.FixedLocator([]))
    left.set_ylabel("Maximum head difference (m)")
    left.set_xlabel("Nodes in rung")
    left.set_xticks(rungs)
    left.set_xticklabels([str(r) for r in rungs], fontsize=7.5)
    left.set_xlim(140, 810)
    left.legend(loc="upper left", fontsize=7.5, frameon=False, handlelength=1.4, bbox_to_anchor=(0.02, 0.72))
    for y_axes in (0.10, 0.12):  # axis-break marks between the exact-zero row and 10^-18
        left.plot([-0.018, 0.018], [y_axes - 0.008, y_axes + 0.008], transform=left.transAxes, color=P4P["grey_navy"],
                  linewidth=0.7, clip_on=False)
    finish_axis(left, surface=SURFACE, grid_axis="y")
    panel_label(left, "a", "Exactness")
    nonlinear = tract.mean_estimator_seconds.to_numpy(float)
    sweep = linear.timing_seconds.apply(lambda t: t["total"]).to_numpy(float)
    for name, y, label, style, offset in (
            ("nonlinear_per_trial", nonlinear, "nonlinear, per trial", EST[NL], (0, 7)),
            ("linear_sequential_sweep", sweep, "linear, full sweep", EST[LIN], (0, -11))):
        line = right.plot(rungs, y, marker=style["marker"], color=style["colour"], linestyle=style["linestyle"],
                          markeredgecolor=P4P["navy"], markersize=3.6, linewidth=1.1)[0]
        gid(right, line, f"b:{name}")
        out.append(rows(f"b:{name}", "b", rungs, y, node_count=rungs, seconds=y, workload=label,
                        source=(rs.rel(tract_path) if name.startswith("nonlinear")
                                else rs.rel(linear_path) + " rungs[].timing_seconds.total")))
        ratio = y[-1] / y[0]
        text = f"{label}\n{ratio:.0f}×" if ratio >= 100 else f"{label}\n{ratio:.1f}×"
        right.annotate(text, (rungs[-1], y[-1]), xytext=(-6, offset[1]), textcoords="offset points", ha="right",
                       va="bottom" if offset[1] > 0 else "top", fontsize=7.5, color=style["colour"])
    right.set_yscale("log")
    right.set_ylim(1, 3e4)
    right.set_ylabel("Wall time (s)")
    right.set_xlabel("Nodes in rung")
    right.set_xticks(rungs)
    right.set_xticklabels([str(r) for r in rungs], fontsize=7.5)
    right.set_xlim(140, 810)
    finish_axis(right, surface=SURFACE, grid_axis="y")
    panel_label(right, "b", "Cost (two workloads)")
    caption = {
        "caption": ("(a) Maximum sensor-head difference against the 179-node rung (forward-map identity gate over "
                    "1,296 values per rung) and maximum retained-node head error at each rung for demand states 0 and "
                    f"114; exact zeros are plotted on the axis break marked 0, and the dashed line is the "
                    f"{gate['tolerance_m']:g} m gate. (b) Two different workloads on a log axis: mean nonlinear one-sparse "
                    f"wall time per trial (nine clean trials per rung; {nonlinear[0]:.2f} s to {nonlinear[-1]:,.1f} s) and "
                    f"the sequential linear sweep of 16 Sep 2026 (matrix build, clean-truth generation and 1,728 scored "
                    f"trials; {sweep[0]:.1f} s to {sweep[-1]:.1f} s). Ratios are 770-node over 179-node times. The "
                    "linear total is dominated by forward solves for clean-truth generation. Single-machine wall times; "
                    "the two series are not comparable with each other."),
        "alt_text": ("Two log-scale panels. Left: head differences at six rungs from 179 to 770 nodes are zero or about "
                     "1e-16 m, far below a 1e-9 m gate. Right: runtime rising with node count for two workloads, 140x "
                     "and 90.7x."),
        "denominators": {"exactness": "1,296 sensor values per rung; prefix curve at rung node counts, 2 states",
                         "runtime": "9 nonlinear trials per rung; one sequential linear sweep per rung"},
        "uncertainty": "none (deterministic maxima; single timing runs)",
        "qualifications": ["efig03 (e5_rungs_clean_20260921) is superseded and not used",
                           "speed_vs_accuracy.csv was not read", "runtime workloads differ; never merge the two ratios"],
        "evidence_status": "validation gate (a); post-hoc descriptive runtime (b)",
    }
    save(figure, "F2_exactness_and_cost", pd.concat(out, ignore_index=True), caption,
         [gate_path, curve_path, tract_path, linear_path], "F2")


# --------------------------------------------------------------------------- F5 (new)
def figure_f5() -> None:
    curves_path = rs.WRAPUP / "curves.csv"
    chains_path = rs.P178 / "06_tables/point_top1_per_chain.csv"
    curves = pd.read_csv(curves_path)
    curves = curves[curves.magnitude_band.eq("headline") & curves.metric.isin(["top1", "within500"])]
    chains = pd.read_csv(chains_path)
    chains = chains[chains.magnitude_band.eq("headline")]
    figure, axes = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.85), sharey=True, constrained_layout=True)
    out = []
    styles = {"top1": (P4P["navy"], "-", "Top-1, random pool"),
              "within500": (P4P["grey_navy"], (0, (3, 1.5)), "Within 500 m, random pool")}
    for axis, method, letter in zip(axes, rs.METHODS, "ab", strict=True):
        for metric, (colour, dash, label) in styles.items():
            part = curves[(curves.pool_type == "random177") & (curves.estimator == method) & (curves.metric == metric)]
            part = part.sort_values("x")
            rs.require(len(part) == 178 and part.n.eq(1296).all(), "f5_random_curve_complete", metric=metric)
            if metric == "top1":
                axis.fill_between(part.x, part.low_ci_low, part.high_ci_high, color=colour, alpha=0.08, linewidth=0)
            else:
                for edge in (part.low_ci_low, part.high_ci_high):
                    axis.plot(part.x, edge, color=colour, linewidth=0.5, linestyle=(0, (1, 1.5)), alpha=0.8)
            axis.fill_between(part.x, part.low, part.high, color=colour, alpha=0.30, linewidth=0)
            line = axis.plot(part.x, part.low, color=colour, linestyle=dash, linewidth=1.1, label=label)[0]
            gid(axis, line, f"{letter}:{metric}:random177")
            out.append(rows(f"{letter}:{metric}:random177", letter, part.x, part.low, estimator=method, metric=metric,
                            pool_type="random177", P=part.x.to_numpy(), tie_high=part.high.to_numpy(),
                            ci_low=part.low_ci_low.to_numpy(), ci_high=part.high_ci_high.to_numpy(), n=part.n.to_numpy()))
        fixed = curves[(curves.pool_type == "fixed9_random169") & (curves.estimator == method)
                       & (curves.metric == "top1")].sort_values("x")
        line = axis.plot(fixed.x, fixed.low, color=P4P["mahina"], linewidth=1.0, label="Top-1, fixed nine + random")[0]
        gid(axis, line, f"{letter}:top1:fixed9")
        out.append(rows(f"{letter}:top1:fixed9", letter, fixed.x, fixed.low, estimator=method, metric="top1",
                        pool_type="fixed9_random169", P=fixed.x.to_numpy(), tie_high=fixed.high.to_numpy(),
                        n=fixed.n.to_numpy()))
        chain = chains[chains.estimator.eq(method)].groupby("pool_size").top1_accuracy
        summary = pd.DataFrame({"mean": chain.mean(), "p5": chain.quantile(0.05), "p95": chain.quantile(0.95),
                                "n_chains": chain.count()}).sort_index()
        handle = axis.errorbar(summary.index, summary["mean"], yerr=[summary["mean"] - summary.p5, summary.p95 - summary["mean"]],
                               fmt="s", color=P4P["mahina"], markeredgecolor=P4P["navy"], markersize=3.6, elinewidth=0.6,
                               capsize=1.2, label="Top-1, retained nested chains")
        gid(axis, handle.lines[0], f"{letter}:top1:retained_chains")
        out.append(rows(f"{letter}:top1:retained_chains", letter, summary.index, summary["mean"], estimator=method,
                        metric="top1", pool_type="retained nested chains", P=summary.index.to_numpy(),
                        chain_p5=summary.p5.to_numpy(), chain_p95=summary.p95.to_numpy(),
                        n_chains=summary.n_chains.to_numpy()))
        axis.set_xscale("log")
        axis.set_xticks([1, 3, 9, 20, 45, 90, 178])
        axis.set_xticklabels(["1", "3", "9", "20", "45", "90", "178"])
        axis.xaxis.set_minor_formatter(rsf.NullFormatter())
        axis.set_xlim(0.9, 200)
        axis.set_xlabel("Candidate pool size P")
        probability_axis(axis, "Accuracy" if letter == "a" else "")
        finish_axis(axis, surface=SURFACE, grid_axis="y")
        panel_label(axis, letter, EST[method]["short"])
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5, frameon=False)
    at178 = curves[(curves.pool_type == "random177") & (curves.x == 178) & (curves.metric == "top1")].set_index("estimator")
    caption = {
        "caption": ("Accuracy against candidate-pool size P for the 1,296 headline trials per estimator (9 truth sites, "
                    "3 states, 5/10/20% leaks, all noise conditions). Random pools hold the truth plus P−1 candidates "
                    "drawn uniformly from the other 177 retained nodes; curves are exact expectations over draws "
                    "(hypergeometric, validated against 50 sampled chains). Lines are the pessimistic tie endpoint and "
                    "the darker band spans to the optimistic endpoint. The hierarchical 95% CI envelope of both "
                    "endpoints (B=2,000, seed 20260802, state → case → (σ, repeat)) is the light band for top-1 and the "
                    "thin dotted lines for within 500 m. The thin lilac line "
                    "is the fixed-nine pool (the nine truths plus P−9 random others), which is the design of the "
                    "retained nested chains (squares: chain means; bars: 5th–95th chain percentiles over 50 chains, not "
                    "CIs; P=9 and P=178 are single pools). At P=178 top-1 is "
                    f"{at178.loc[LIN, 'low']:.3f}–{at178.loc[LIN, 'high']:.3f} (linear) and "
                    f"{at178.loc[NL, 'low']:.3f}–{at178.loc[NL, 'high']:.3f} (nonlinear)."),
        "alt_text": ("Two panels of accuracy falling as candidate-pool size grows from 1 to 178, for top-1 and "
                     "within 500 m, with markers for the retained nested chains."),
        "denominators": "1,296 headline trials per estimator and pool size; 50 chains at P=20/45/90",
        "uncertainty": rsf.BOOT + " for the curves; chain p5-p95 for the markers",
        "qualifications": ["post-hoc descriptive curves; H1 (P=9 vs 178) is the pre-declared contrast",
                           "top-3/5/10 and per-site curves omitted (in curves.csv / per_site_curves.csv)"],
        "evidence_status": "post-hoc descriptive (curves); pre-declared (chain markers at P=9 and 178)",
    }
    save(figure, "F5", pd.concat(out, ignore_index=True), caption, [curves_path, chains_path], "F5")


# --------------------------------------------------------------------------- F8 (simplified)
def figure_f8(t: dict[str, pd.DataFrame]) -> None:
    stored_path = rs.INPUTS["snr_accuracy_by_snr"]
    stored = pd.read_csv(stored_path)
    snr = rs.load_snr()
    support = t["T-c"]
    split = t["T-b"]
    figure = plt.figure(figsize=(WIDTH_IN, 5.0), constrained_layout=True)
    grid = figure.add_gridspec(3, 2, height_ratios=[2.0, 0.55, 1.75])
    top = [figure.add_subplot(grid[0, 0]), None]
    top[1] = figure.add_subplot(grid[0, 1], sharey=top[0])
    strips = [figure.add_subplot(grid[1, 0], sharex=top[0]), None]
    strips[1] = figure.add_subplot(grid[1, 1], sharex=top[1], sharey=strips[0])
    bottom = figure.add_subplot(grid[2, :])
    out = []
    noiseless = snr[snr.snr_bin.eq(-1)]
    clean = rsf.paired_mean_ci(noiseless, ["top1_low", "top1_high", "within500_low", "within500_high"])
    styles = {"top1": (P4P["navy"], "o", "-", "Top-1"), "within500": (P4P["azure"], "v", "-", "Within 500 m")}
    x_noiseless = rsf.NOISELESS_SNR_X
    for axis, strip, method, letter in zip(top, strips, rs.METHODS, "ab", strict=True):
        for metric, (colour, marker, dash, label) in styles.items():
            part = stored[(stored.estimator == method) & (stored.metric == metric)].sort_values("snr_bin")
            axis.fill_between(part.snr, part.low_ci_low, part.high_ci_high, color=colour, alpha=0.10, linewidth=0)
            axis.fill_between(part.snr, part.low, part.high, color=colour, alpha=0.30, linewidth=0)
            line = axis.plot(part.snr, part.low, color=colour, linestyle=dash, linewidth=1.1, marker=marker,
                             markersize=2.8, markeredgecolor=P4P["navy"], label=label)[0]
            gid(axis, line, f"{letter}:{metric}:low")
            out.append(rows(f"{letter}:{metric}:low", letter, part.snr, part.low, estimator=method, metric=metric,
                            endpoint="low", tie_high=part.high.to_numpy(), snr_bin=part.snr_bin.to_numpy(),
                            n_trials=part.n_trials.to_numpy(), ci_low=part.low_ci_low.to_numpy(),
                            ci_high=part.high_ci_high.to_numpy(), source="accuracy_by_snr.csv (stored)"))
            value, ci_low, ci_high = clean[(method, f"{metric}_low")]
            high = clean[(method, f"{metric}_high")][0]
            dot = axis.errorbar([x_noiseless], [value], yerr=[[value - ci_low], [ci_high - value]], fmt=marker,
                                color=colour, markeredgecolor=P4P["navy"], markersize=3.4, elinewidth=0.6, capsize=1.2)
            gid(axis, dot.lines[0], f"{letter}:{metric}:noiseless")
            out.append(rows(f"{letter}:{metric}:noiseless", letter, [x_noiseless], [value], estimator=method, metric=metric,
                            endpoint="low", tie_high=high, snr_bin=-1, n_trials=clean[(method, "n")], ci_low=ci_low,
                            ci_high=ci_high, source="trial_rows.csv noiseless rows, pooled over 8 magnitudes"))
        axis.axvline(4.5e3, color=P4P["pipe_grey"], linewidth=0.7, linestyle=":")
        axis.set_xscale("log")
        probability_axis(axis, "Accuracy" if letter == "a" else "")
        finish_axis(axis, surface=SURFACE, grid_axis="y")
        plt.setp(axis.get_xticklabels(), visible=False)
        panel_label(axis, letter, EST[method]["short"])
        bins = support[support.group_kind.eq("pooled_bin")]
        lower = bins.snr_lower.clip(lower=3e-5).to_numpy()
        widths = bins.snr_upper.replace(np.inf, 3e3).to_numpy() - lower
        strip.bar(lower, bins.n_trials_per_estimator, width=widths * 0.9, align="edge", color=P4P["pipe_grey"],
                  edgecolor=P4P["grey_navy"], linewidth=0.35)
        centres = np.sqrt(lower * (lower + widths * 0.9))
        dots = strip.scatter(centres, bins.n_trials_per_estimator, s=0)
        gid(strip, dots, f"{letter}:support")
        out.append(rows(f"{letter}:support", f"{letter}_strip", centres, bins.n_trials_per_estimator,
                        snr_bin=bins.snr_group.to_numpy(), n_sites=bins.n_sites.to_numpy(), source="tables/snr_support.csv"))
        strip.set_yscale("log")
        strip.set_ylim(3, 3000)
        strip.set_yticks([10, 100, 1000])
        strip.set_yticklabels(["10", "100", "1000"])
        strip.set_ylabel("Trials" if letter == "a" else "")
        strip.set_xscale("log")
        strip.set_xlim(5e-4, 2.5e4)
        strip.set_xticks([1e-2, 1e0, 1e2, x_noiseless])
        strip.set_xticklabels(["0.01", "1", "100", "∞"])
        strip.set_xlabel("Sensor SNR")
        finish_axis(strip, surface=SURFACE)
    finite = snr[snr.snr_bin.ge(0)]
    for method in rs.METHODS:
        for truth, colour, marker in (("sensor_node", P4P["navy"], "o"), ("non_sensor", P4P["azure"], "s")):
            part = split[(split.group_kind == "pooled_bin") & (split.truth_type == truth) & (split.estimator == method)].copy()
            index = part.snr_group.str.split("_").str[1].astype(int)
            gm = finite[finite.truth_type.eq(truth) & finite.estimator.eq(method)].groupby("snr_bin").snr.apply(
                lambda s: float(np.exp(np.log(s).mean())))
            part["x"] = gm.reindex(index).to_numpy()
            handle = bottom.errorbar(part.x, part.top1_seeded, yerr=[part.top1_seeded - part.top1_seeded_ci_low,
                                                                     part.top1_seeded_ci_high - part.top1_seeded],
                                     color=colour, marker=marker, markerfacecolor=colour if method == LIN else "white",
                                     markeredgecolor=P4P["navy"], markersize=3.4, linestyle=EST[method]["linestyle"],
                                     linewidth=1.0, elinewidth=0.5, capsize=1.0,
                                     label=(f"{'Sensor-node' if truth == 'sensor_node' else 'Non-sensor'} truths, "
                                            f"{EST[method]['short'].lower()}"))
            gid(bottom, handle.lines[0], f"c:{method}:{truth}")
            out.append(rows(f"c:{method}:{truth}", "c", part.x, part.top1_seeded, estimator=method, truth_type=truth,
                            snr_bin=part.snr_group.to_numpy(), ci_low=part.top1_seeded_ci_low.to_numpy(),
                            ci_high=part.top1_seeded_ci_high.to_numpy(), n_trials=part.n_trials.to_numpy(),
                            n_sites=part.n_sites.to_numpy(), source="tables/sensor_split_snr.csv"))
    bottom.set_xscale("log")
    bottom.set_xlim(1e-3, 4e3)
    bottom.set_xticks([1e-2, 1e-1, 1e0, 1e1, 1e2, 1e3])
    bottom.set_xticklabels(["0.01", "0.1", "1", "10", "100", "1000"])
    bottom.xaxis.set_minor_formatter(rsf.NullFormatter())
    bottom.set_xlabel("Sensor SNR (geometric mean within bin and truth type)")
    probability_axis(bottom, "Top-1")
    bottom.legend(loc="upper left", fontsize=7.5, ncol=1, frameon=False)
    finish_axis(bottom, surface=SURFACE, grid_axis="y")
    panel_label(bottom, "c", "Top-1 by truth type")
    handles, labels = top[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5, frameon=False)
    tail_bins = support[support.group_kind.eq("pooled_bin")].tail(4)
    tail = ", ".join(f"{n} trials/{k} sites" for n, k in zip(tail_bins.n_trials_per_estimator, tail_bins.n_sites, strict=True))
    caption = {
        "caption": ("Accuracy against sensor SNR (RMS clean head signal over the 12 sensors divided by σ) on the SNR grid "
                    "(P=178; 8 leak sizes × 9 truths × 3 states × [noiseless + 7 noise levels × 3 repeats] = 4,752 trials "
                    "per estimator). (a, b) Pooled accuracy in fixed SNR bins: lines are the pessimistic tie endpoint, "
                    "the darker band spans to the optimistic endpoint and the light band is the hierarchical 95% CI "
                    "envelope (B=2,000, seed 20260802, state → case → (σ, repeat)). Noiseless trials (216 per estimator) "
                    "are the separate markers at ∞. Strips give trials per bin; the four highest-SNR bins hold " + tail +
                    ". (c) Seeded top-1 by truth type with hierarchical 95% CIs within each bin and type: the pooled curve "
                    "is carried by the four sensor-node truths, and only the nonlinear estimator approaches 1 for "
                    "non-sensor truths at high SNR. No detection threshold is implied. Top-3/5/10 are in "
                    "accuracy_by_snr.csv."),
        "alt_text": ("Accuracy against SNR for two estimators with bin counts, and a lower panel splitting top-1 by truth "
                     "type. Accuracy is low below SNR 0.5, rises steeply between 1 and 10, and sensor-node truths score "
                     "higher than non-sensor truths."),
        "denominators": "4,752 trials per estimator; 9-678 per bin",
        "uncertainty": rsf.BOOT,
        "qualifications": ["descriptive characterisation", "high-SNR bins from 2-6 sites"],
        "evidence_status": "approved prospective descriptive characterisation (a, b); post-hoc descriptive split (c)",
    }
    save(figure, "F8_snr_accuracy", pd.concat(out, ignore_index=True), caption,
         [stored_path, rs.INPUTS["snr_trials"], OUT / "tables/snr_support.csv", OUT / "tables/sensor_split_snr.csv"], "F8")


# --------------------------------------------------------------------------- run
def run() -> dict:
    rs.environment_gate()
    manifest_path = OUT / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    rs.require("figures" in manifest, "working_figures_before_paper_suite")
    rs.require(not PAPER.exists(), "new_paper_directory_required", path=str(PAPER))
    PAPER.mkdir(parents=True)
    rsf.apply_p4p_style(SURFACE)
    # DejaVu Sans (the guide's deterministic fallback): embeds as TrueType on every platform and
    # matches the working set; an OpenType-CFF Inter embeds with PDF font-type warnings.
    plt.rcParams.update({"font.sans-serif": ["DejaVu Sans"], "mathtext.fontset": "dejavusans",
                         "legend.handlelength": 1.6, "legend.columnspacing": 1.2})
    # Reused builders write through this module's save() and panel_label().
    rsf.save = save
    rsf.panel_label = panel_label
    t = rsf.tables()
    all_slices = pd.read_csv(rsf.SLICES, low_memory=False)
    headline = all_slices[all_slices.magnitude_fraction.round(6).isin(rs.HEADLINE)]
    figure_f1()
    figure_f2()
    rsf.figure_f4()
    figure_f5()
    rsf.figure_f6(headline)
    rsf.figure_f7(t)
    figure_f8(t)
    rsf.figure_f9(t)
    rsf.figure_map()
    rsf.figure_s2(headline)
    rsf.figure_conditions(all_slices)
    rsf.figure_warm_start()
    rsf.figure_sigma_trimmed()
    rsf.figure_density_trimmed()
    manifest["generators"][rs.rel(Path(__file__))] = rs.sha256(Path(__file__))
    manifest["figures_paper"] = {
        "surface": SURFACE, "profile": "docs/FIGURE_GUIDE.md final paper and report standard",
        "directory": rs.rel(PAPER), "naming": "figNN = report register FNN; sfigNN = appendix D; renumbered on compile",
        "final_printed_width_mm": round(WIDTH_IN * 25.4, 1), "expected_formats": ["pdf", "svg", "png"], "png_dpi": 350,
        "font": "DejaVu Sans, TrueType (type 42) in PDF", "bbox_policy": "tight_with_0.06_in_pad",
        "no_rerun_of_locked_tests": True,
        "no_modification_of_retained_evidence": True, "records": REGISTRY,
    }
    for record in REGISTRY:
        for item in (record["caption_json"], record["source_csv"], *record["outputs"]):
            manifest["outputs_sha256"][item["path"]] = item["sha256"]
    rs.write_json(manifest_path, manifest)
    return manifest


def main() -> None:
    global OUT, PAPER, SOURCE
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT, help="package written by the two report-support scripts")
    args = parser.parse_args()
    OUT, PAPER, SOURCE = args.out, args.out / "figures/paper", args.out / "figures/paper/source"
    rsf.OUT, rsf.FIGURES, rsf.SOURCE = args.out, args.out / "figures", args.out / "figures/source"
    manifest = run()
    print(json.dumps([{"figure": r["figure_id"], "max_abs_difference": r["plotted_values_max_abs_difference"]}
                      for r in manifest["figures_paper"]["records"]], indent=1))


if __name__ == "__main__":
    main()
