"""Build the A4 final-report figure suite (v3, 2026-10-10) from retained evidence only.

Every figure is drawn on a fixed 144 mm canvas (0.9 \\textwidth on A4 with 25 mm margins) at
one of two standard heights (62 mm row, 118 mm tall) with the P4P / University of Auckland
style of docs/FIGURE_GUIDE.md (see p4p_style.py).

Main text: fig01, fig02, fig04, fig05, fig07, fig08, fig09.  Appendix D: fig06, sfig07.
fig04-fig08 are re-rendered from the exact plotted-value CSVs of the 29 Sep report_support suite
(values unchanged); fig01, fig02, fig09 and sfig07 read retained packages directly.
No hydraulic solve, inverse fit, bootstrap or tuning is run.

Usage:  python build_figures.py <repo_root> <package_dir> [figure ...]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, FixedLocator, LogLocator, NullFormatter, NullLocator

sys.path.insert(0, str(Path(__file__).parent))
from p4p_style import (EST, METRIC, P4P, ROW_MM, TALL_MM, TRUTH, apply_style, export, figure,  # noqa: E402
                       finish, heading, legend_top, percent_axis, sha256)

ROOT = Path(sys.argv[1])
PKG = Path(sys.argv[2])
FIG, SRC = PKG / "figures", PKG / "source"
NET = ROOT / "data/network_design/titahi_bay_gloaming_hill"
RS = ROOT / "results/report_support_20260928"
RSP = RS / "figures/paper/source"
F7 = ROOT / "results/final_report_figures_20261007_v1"
MANIFEST: dict = {"profile": {}, "figures": {}}
LIN, NL = "linear_nearest_signature", "nonlinear_one_sparse"


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def record(fig_id, inputs, outputs, source_csv, extra=None):
    MANIFEST["figures"][fig_id] = {
        "inputs": [{"path": str(Path(p).relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(Path(p))} for p in inputs],
        "outputs": outputs,
        "plotted_values": {"path": f"source/{source_csv.name}", "sha256": sha256(source_csv)},
        **(extra or {}),
    }


def save_src(df: pd.DataFrame, name: str) -> Path:
    p = SRC / f"{name}.csv"
    df.to_csv(p, index=False)
    return p


def line(color, ls="-", marker=None, mfc=None, lw=1.25, label=None, ms=4.2):
    return Line2D([], [], color=color, ls=ls, lw=lw, marker=marker, ms=ms,
                  mfc=color if mfc is None else mfc, mec=P4P["navy"] if marker not in (None, "x") else color,
                  mew=0.6, label=label)


def log_axis_pool(ax):
    ax.set_xscale("log")
    ax.set_xlim(0.9, 200)
    ax.xaxis.set_major_locator(FixedLocator([1, 3, 9, 20, 45, 90, 178]))
    ax.xaxis.set_major_formatter(matplotlib_fmt())
    ax.xaxis.set_minor_locator(NullLocator())


def matplotlib_fmt():
    from matplotlib.ticker import FuncFormatter
    return FuncFormatter(lambda v, _: f"{v:g}")


# =========================================================================== fig01
def provenance_pipes(tree):
    if tree.get("op") == "parent_pipe":
        return [tree["parent_pipe_id"]]
    return [p for m in tree.get("members", []) for p in provenance_pipes(m)]


def scale_bar(ax, x0, y0, length_km=0.5):
    ax.plot([x0, x0 + length_km], [y0, y0], color=P4P["navy"], lw=1.5, solid_capstyle="butt", zorder=6)
    ax.text(x0 + length_km / 2, y0 - 0.05, f"{int(length_km * 1000)} m", ha="center", va="top", fontsize=7.5)


def fig01():
    p = dict(nodes=NET / "parent/parent_nodes.csv", pipes=NET / "parent/parent_pipes.csv",
             exact=NET / "exact_reduced/exact_reduced_nodes.csv",
             prov=NET / "exact_reduced/exact_reduced_edge_provenance.json",
             ops=NET / "exact_reduced/exact_reduction_operations.json",
             stats=NET / "exact_reduced/reduction_statistics.json",
             curve=ROOT / "results/representation/e5_20260915/figures/tables/head_error_curve.csv",
             map_nodes=NET / "map_reduced/map_reduced_node_parent_crosswalk.csv",
             map_edges=NET / "map_reduced/map_reduced_edge_parent_paths.csv")
    nodes = pd.read_csv(p["nodes"]).set_index("parent_node_id")
    pipes = pd.read_csv(p["pipes"])
    exact = pd.read_csv(p["exact"])
    prov = json.loads(p["prov"].read_text(encoding="utf-8"))
    ops = json.loads(p["ops"].read_text(encoding="utf-8"))
    stats = json.loads(p["stats"].read_text(encoding="utf-8"))
    curve = pd.read_csv(p["curve"]).sort_values("prefix")
    map_nodes, map_edges = pd.read_csv(p["map_nodes"]), pd.read_csv(p["map_edges"])
    require(len(nodes) == 770 and len(pipes) == 869 and len(exact) == 179, "network sizes")
    require(len(map_nodes) == 45 and len(map_edges) == 61, "map sizes")
    sensors = sorted(exact.loc[exact.is_sensor, "parent_node_id"])
    truths = sorted(exact.loc[exact.is_leak_candidate, "parent_node_id"])
    source = exact.loc[exact.is_source_boundary, "parent_node_id"].tolist()
    require(len(sensors) == 12 and len(truths) == 9 and len(source) == 1, "roles")
    represented = {q for e in prov for q in provenance_pipes(e["provenance_tree"])}
    require(len(represented) == 608, "608 represented parent pipes")
    kinds = [o["operation"] for o in sorted(ops, key=lambda o: o["sequence"])]
    dn = {"prune_dead_end": 1, "contract_series": 1, "merge_parallel": 0}
    de = {"prune_dead_end": 1, "contract_series": 1, "merge_parallel": 1}
    node_count = 770 - np.concatenate([[0], np.cumsum([dn[k] for k in kinds])])
    edge_count = 869 - np.concatenate([[0], np.cumsum([de[k] for k in kinds])])
    require(np.array_equal(node_count, curve.node_count.to_numpy()), "staircase = stored prefix curve")
    require(np.array_equal(edge_count, curve.edge_count.to_numpy()), "edge staircase = stored prefix curve")
    st = stats["final_node_status_counts"]
    require(st["retained_protected"] == 45 and st["retained_unprotected_junction_degree_3_plus"] == 134, "stop counts")
    A = np.c_[nodes.longitude, nodes.latitude, np.ones(len(nodes))]
    cx = np.linalg.lstsq(A, nodes.x_m, rcond=None)[0]
    cy = np.linalg.lstsq(A, nodes.y_m, rcond=None)[0]
    fit_err = float(max(np.abs(A @ cx - nodes.x_m).max(), np.abs(A @ cy - nodes.y_m).max()))
    require(fit_err < 0.5, "projection fit")

    def poly(g):
        ll = np.array(json.loads(g))
        return np.c_[ll @ cx[:2] + cx[2], ll @ cy[:2] + cy[2]] / 1000

    kept = [poly(g) for q, g in zip(pipes.parent_pipe_id, pipes.geometry_lonlat) if q in represented]
    removed = [poly(g) for q, g in zip(pipes.parent_pipe_id, pipes.geometry_lonlat) if q not in represented]
    xy = nodes[["x_m", "y_m"]] / 1000
    rows = []
    fig = figure(TALL_MM + 6)
    gs = fig.add_gridspec(2, 2, height_ratios=[2.6, 1.0])
    axa, axb, axc = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
    axa.add_collection(LineCollection(removed, colors=P4P["mahina"], linewidths=0.5, zorder=1))
    axa.add_collection(LineCollection(kept, colors=P4P["grey_navy"], linewidths=0.55, zorder=2))
    ex = xy.loc[exact.parent_node_id]
    axa.scatter(ex.x_m, ex.y_m, s=1.6, color=P4P["navy"], linewidths=0, zorder=3)
    rows.append(pd.DataFrame(dict(series="a:retained_exact_node", node_id=exact.parent_node_id, x_km=ex.x_m.values, y_km=ex.y_m.values)))
    chords = [[[xy.loc[a].x_m, xy.loc[a].y_m], [xy.loc[b].x_m, xy.loc[b].y_m]]
              for a, b in zip(map_edges.from_parent_node_id, map_edges.to_parent_node_id)]
    axb.add_collection(LineCollection(chords, colors=P4P["grey_navy"], linewidths=0.65, zorder=2))
    mp = xy.loc[map_nodes.parent_node_id]
    axb.scatter(mp.x_m, mp.y_m, s=3.2, color=P4P["navy"], linewidths=0, zorder=3)
    rows.append(pd.DataFrame(dict(series="b:map_node", node_id=map_nodes.parent_node_id, x_km=mp.x_m.values, y_km=mp.y_m.values)))
    sym = (("sensor", sensors, dict(marker="s", s=22, facecolor=P4P["azure"], edgecolor=P4P["navy"], linewidths=0.65, zorder=5)),
           ("truth", truths, dict(marker="o", s=13, facecolor=P4P["coral"], edgecolor=P4P["navy"], linewidths=0.65, zorder=6)),
           ("source", source, dict(marker="^", s=30, facecolor=P4P["mahina"], edgecolor=P4P["navy"], linewidths=0.75, zorder=7)))
    for ax, letter, title in ((axa, "a", "Parent and exact-reduced"), (axb, "b", "Map-reduced (approximate)")):
        for name, ids, kw in sym:
            q = xy.loc[ids]
            ax.scatter(q.x_m, q.y_m, **kw)
            rows.append(pd.DataFrame(dict(series=f"{letter}:{name}", node_id=ids, x_km=q.x_m.values, y_km=q.y_m.values)))
        ax.set_aspect("equal")
        ax.set_xlim(-0.08, 2.88)
        ax.set_ylim(-0.22, 2.92)
        ax.axis("off")
        scale_bar(ax, 0.0, -0.08)
        heading(ax, letter, title)
    axa.text(2.88, 0.02, "770 → 179 nodes\n869 pipes → 259 edges", ha="right", va="bottom", fontsize=7.5, color=P4P["grey_navy"])
    axb.text(2.88, 0.02, "45 nodes, 61 edges\n(straight chords)", ha="right", va="bottom", fontsize=7.5, color=P4P["grey_navy"])
    legend_top(fig, [
        line(P4P["grey_navy"], lw=1.0, label="Pipe inside an exact edge (608)"),
        line(P4P["mahina"], lw=1.0, label="Pipe removed, zero flow (261)"),
        Line2D([], [], ls="none", marker="s", ms=5, mfc=P4P["azure"], mec=P4P["navy"], mew=0.65, label="Pressure sensor (12)"),
        Line2D([], [], ls="none", marker="o", ms=4.2, mfc=P4P["coral"], mec=P4P["navy"], mew=0.65, label="Original truth site (9)"),
        Line2D([], [], ls="none", marker="^", ms=5.4, mfc=P4P["mahina"], mec=P4P["navy"], mew=0.75, label="Fixed-head source"),
        Line2D([], [], ls="none", marker="o", ms=2.0, color=P4P["navy"], label="Retained node"),
    ], ncol=3)
    steps = np.arange(len(node_count))
    axc.plot(steps, node_count, color=P4P["navy"], lw=1.1, drawstyle="steps-post", zorder=3)
    rows.append(pd.DataFrame(dict(series="c:node_count", operations_applied=steps, nodes=node_count, edges=edge_count, operation=["none", *kinds])))
    rug = {"prune_dead_end": (P4P["azure"], 45, "Dead-end prune"), "contract_series": (P4P["blue"], 45, "Series contraction"),
           "merge_parallel": (P4P["coral"], 80, "Parallel merge")}
    rh = []
    for kind, (col, top, lab) in rug.items():
        where = np.flatnonzero(np.array(kinds) == kind) + 1
        axc.vlines(where, 0, top, color=col, lw=0.45 if kind != "merge_parallel" else 0.9, zorder=2)
        rh.append(line(col, lw=1.6, label=f"{lab} ({len(where)})"))
    rungs = [770, 561, 466, 370, 275, 179]
    at = [int(np.flatnonzero(node_count == r)[-1]) for r in rungs]
    axc.plot(at, rungs, ls="none", marker="o", ms=4.0, mfc="white", mec=P4P["navy"], mew=0.8, zorder=4)
    rows.append(pd.DataFrame(dict(series="c:e5_rung", operations_applied=at, nodes=rungs)))
    for x_, r in zip(at, rungs):
        axc.annotate(str(r), (x_, r), xytext=(-3, -10) if r == 179 else (3, 3), textcoords="offset points",
                     fontsize=7.5, ha="right" if r == 179 else "left")
    axc.text(612, 745, "Stops at 179 = 45 protected nodes + 134 junctions of degree ≥ 3", ha="right", va="top",
             fontsize=7.5, color=P4P["grey_navy"])
    axc.set_xlim(-6, 616)
    axc.set_ylim(0, 880)
    axc.set_yticks([0, 200, 400, 600, 800])
    axc.set_xlabel("Exact operations applied")
    axc.set_ylabel("Nodes")
    finish(axc)
    axc.legend(handles=rh, loc="lower left", bbox_to_anchor=(0.0, 0.10), ncol=3, fontsize=7.5, handlelength=1.0)
    heading(axc, "c", "Exact reduction sequence; E5 rungs circled")
    src = save_src(pd.concat(rows, ignore_index=True), "fig01_network_and_reduction")
    record("fig01_network_and_reduction", p.values(), export(fig, FIG / "fig01_network_and_reduction"), src,
           {"checks": {"represented_parent_pipes": 608, "removed_parent_pipes": 261, "staircase_matches_e5_prefix_curve": True,
                       "projection_fit_max_error_m": fit_err}})


# =========================================================================== fig02
def fig02():
    p = dict(curve=ROOT / "results/representation/e5_20260915/figures/tables/head_error_curve.csv",
             gate=ROOT / "results/representation/e5_20260915/e5_forward_map_gate.json",
             exact_states=NET / "hydraulic_comparison/parent_vs_exact_reduced_state_errors.csv",
             map_states=NET / "hydraulic_comparison/parent_vs_map_reduced_state_errors.csv",
             hsum=NET / "hydraulic_comparison/hydraulic_comparison_summary.json",
             nonlin=ROOT / "results/representation/e5_rungs_clean_20260921/figures/tables/nonlinear_tractability.csv",
             linear=ROOT / "results/representation/e5_rerun_noisebank_20260916/1F_linear/1F_linear_summary.json",
             forward=NET / "phase9_decision/runtime_summary.csv",
             old=RSP / "fig02_exactness_and_cost.csv")
    curve = pd.read_csv(p["curve"]).sort_values("prefix")
    gate = json.loads(p["gate"].read_text())
    es, ms = pd.read_csv(p["exact_states"]), pd.read_csv(p["map_states"])
    hsum = json.loads(p["hsum"].read_text())
    nl, lin, fw, old = pd.read_csv(p["nonlin"]), json.loads(p["linear"].read_text()), pd.read_csv(p["forward"]), pd.read_csv(p["old"])
    require(len(es) == 336 and len(ms) == 336, "336 states")
    require(es.anchor_max_abs_head_diff_m.max() == 2.6020852139652106e-18, "2.602e-18")
    require(np.isclose(ms.max_abs_head_error_m.max(), hsum["parent_vs_map_reduced"]["head_errors"]["common_comparison_anchors"]["max"]), "map max")
    thr = hsum["parent_vs_exact_reduced"]["acceptance"]["threshold_m"]
    c = curve[curve.prefix > 0]
    require((c.max_head_error_state0_m > 0).all() and (c.max_head_error_state114_m > 0).all(), "no zero after prefix 0")
    gr = [g for g in gate["per_rung"] if g["target"] != 179]
    for g in gr:
        v = old[(old.series_id == "a:sensor_dh") & (old.node_count == g["target"])].value_m.item()
        require(abs(v - g["max_abs_diff_m"]) <= 1e-12 * g["max_abs_diff_m"], "gate matches report_support")
    rows = []
    fig = figure(ROW_MM + 4)
    ax, bx = fig.subplots(1, 2)
    xt = [770, 561, 370, 179, 45]
    for col, ls, key, lab in ((P4P["navy"], "-", "max_head_error_state0_m", "state0"), (P4P["blue"], "--", "max_head_error_state114_m", "state114")):
        ax.plot(c.node_count, c[key], color=col, ls=ls, lw=0.6, zorder=3)
        rows.append(pd.DataFrame(dict(series=f"a:exact_prefix_{lab}", nodes=c.node_count, prefix=c.prefix, value_m=c[key])))
    gx, gy = [g["target"] for g in gr], [g["max_abs_diff_m"] for g in gr]
    ax.plot(gx, gy, ls="none", marker="D", ms=3.8, mfc="white", mec=P4P["navy"], mew=0.8, zorder=4)
    rows.append(pd.DataFrame(dict(series="a:e5_sensor_gate", nodes=gx, value_m=gy, n_values=1296)))
    rng = np.random.default_rng(20261010)  # display jitter only
    jx, jm = 179 + rng.uniform(-8, 8, 336), 45 + rng.uniform(-8, 8, 336)
    ax.scatter(jx, es.anchor_max_abs_head_diff_m, s=2.5, color=P4P["mahina"], edgecolor="none", alpha=0.85, zorder=2)
    ax.scatter(jm, ms.max_abs_head_error_m, s=2.5, color=P4P["coral"], edgecolor="none", alpha=0.8, zorder=2)
    rows.append(pd.DataFrame(dict(series="a:exact_336_states", nodes=179, state=es.state, value_m=es.anchor_max_abs_head_diff_m, display_x=jx)))
    rows.append(pd.DataFrame(dict(series="a:map_336_states", nodes=45, state=ms.state, value_m=ms.max_abs_head_error_m, display_x=jm)))
    ax.axhline(1e-9, color=P4P["grey_navy"], ls=":", lw=0.8)
    ax.text(785, 1.8e-9, "E5 identity gate (10⁻⁹ m)", fontsize=7.5, color=P4P["grey_navy"], va="bottom")
    ax.axhline(thr, color=P4P["grey_navy"], ls=(0, (4, 2)), lw=0.6)
    ax.text(785, thr * 1.8, "Phase-8 precision bound (1.4 × 10⁻¹⁵ m)", fontsize=7.5, color=P4P["grey_navy"], va="bottom")
    ax.text(60, 1e-6, "Map-reduced, 336 states ↑", fontsize=7.5, ha="right", va="center", color=P4P["navy"])
    ax.annotate("Exact-reduced\n(336 states)", (168, 3e-18), xytext=(150, 1e-17), fontsize=7.5, va="center")
    ax.set_yscale("log")
    ax.set_ylim(1e-21, 30)
    ax.set_yticks([1e-20, 1e-15, 1e-10, 1e-5, 1])
    ax.yaxis.set_minor_locator(LogLocator(base=10, numticks=40))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlim(800, 18)
    ax.set_xticks(xt)
    ax.set_xticks([466, 275], minor=True)
    ax.set_xlabel("Nodes in representation")
    ax.set_ylabel("Max. head difference from Parent (m)")
    finish(ax)
    ax.legend(handles=[line(P4P["navy"], lw=0.9, label="Exact, state 0"),
                       line(P4P["blue"], ls="--", lw=0.9, label="Exact, state 114"),
                       Line2D([], [], ls="none", marker="D", ms=3.8, mfc="white", mec=P4P["navy"], label="Sensors, E5 rungs")],
              loc="upper left", bbox_to_anchor=(0.0, 1.0), fontsize=7.5, handlelength=1.6, labelspacing=0.2)
    heading(ax, "a", "Head difference from Parent")
    nlt = nl.set_index("n_nodes").mean_estimator_seconds
    lt = {r["n_nodes"]: r["timing_seconds"]["total"] for r in lin["rungs"]}
    suite = fw[fw.task == "selected_40_solve_suite"].set_index("arm").median_s
    n6 = [770, 561, 466, 370, 275, 179]
    for n in n6:
        require(np.isclose(old[(old.series_id == "b:nonlinear_per_trial") & (old.node_count == n)].seconds.item(), nlt[n]), "nl")
        require(np.isclose(old[(old.series_id == "b:linear_sequential_sweep") & (old.node_count == n)].seconds.item(), lt[n]), "lin")
    fx, fy = [770, 179, 45], [suite["parent"], suite["exact_reduced"], suite["map_reduced"]]
    bx.plot(n6, [nlt[n] for n in n6], color=P4P["blue"], ls="--", marker="s", ms=3.8, mec=P4P["navy"], mew=0.5)
    bx.plot(n6, [lt[n] for n in n6], color=P4P["navy"], ls="-", marker="o", ms=3.8)
    bx.plot(fx, fy, color=P4P["grey_navy"], ls=":", marker="^", ms=4.2, mfc=P4P["mahina"], mec=P4P["navy"], mew=0.6, lw=1.0)
    r_nl, r_lin = nlt[770] / nlt[179], lt[770] / lt[179]
    require(round(r_lin, 1) == 90.7 and round(r_nl) == 140, "ratios")
    bx.text(160, nlt[179] * 1.3, f"Nonlinear one-sparse,\nper trial ({r_nl:.0f}×)", color=P4P["blue"], fontsize=7.5, va="bottom")
    bx.text(160, lt[179] * 0.55, f"Linear full sweep,\n1,728 trials ({r_lin:.1f}×)", color=P4P["navy"], fontsize=7.5, va="top")
    bx.text(785, 0.13, f"Forward 40-solve suite, median of 3\n(Parent ÷ Exact {suite['parent'] / suite['exact_reduced']:.0f}×, "
            f"÷ Map {suite['parent'] / suite['map_reduced']:.0f}×)", color=P4P["grey_navy"], fontsize=7.5, va="top")
    rows += [pd.DataFrame(dict(series="b:nonlinear_per_trial", nodes=n6, seconds=[nlt[n] for n in n6], n_trials=9)),
             pd.DataFrame(dict(series="b:linear_full_sweep", nodes=n6, seconds=[lt[n] for n in n6], n_trials=1728)),
             pd.DataFrame(dict(series="b:forward_40_solve_suite_median", nodes=fx, seconds=fy, n_trials=3))]
    bx.set_yscale("log")
    bx.set_ylim(0.01, 4000)
    bx.set_xlim(800, 18)
    bx.set_xticks(xt)
    bx.set_xticks([466, 275], minor=True)
    bx.set_xlabel("Nodes in representation")
    bx.set_ylabel("Wall time (s)")
    finish(bx)
    heading(bx, "b", "Wall time, three separate workloads")
    src = save_src(pd.concat(rows, ignore_index=True), "fig02_exactness_and_cost")
    record("fig02_exactness_and_cost", p.values(), export(fig, FIG / "fig02_exactness_and_cost"), src,
           {"checks": {"exact_max_336_states_m": float(es.anchor_max_abs_head_diff_m.max()),
                       "map_max_336_states_m": float(ms.max_abs_head_error_m.max()),
                       "ratios": {"nonlinear_per_trial": r_nl, "linear_full_sweep": r_lin,
                                  "forward_parent_exact": float(suite["parent"] / suite["exact_reduced"]),
                                  "forward_parent_map": float(suite["parent"] / suite["map_reduced"])}}})


# =========================================================================== fig04
def sigma_axis(ax, noiseless_x=0.024):
    ax.set_xscale("log")
    ax.set_xlim(0.017, 1.45)
    ax.xaxis.set_major_locator(FixedLocator([noiseless_x, 0.05, 0.1, 0.2, 0.5, 1.0]))
    ax.set_xticklabels(["0", "0.05", "0.1", "0.2", "0.5", "1"])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.axvline(0.034, color=P4P["pipe_grey"], lw=0.8, ls=":", zorder=1)


def fig04():
    src_in = RSP / "fig04_accuracy_by_truth_group.csv"
    d = pd.read_csv(src_in)
    require(len(d) == 72, "fig04 rows")
    groups = {"original_sensor_node": ("sensor_node", 0.88), "original_non_sensor": ("non_sensor", 1.0), "new_retained": ("new_retained", 1.12)}
    fig = figure(TALL_MM)
    axs = fig.subplots(2, 2, sharex=True, sharey=True)
    out = []
    for r, metric in enumerate(["top1_seeded", "within500_seeded"]):
        for c, est in enumerate([LIN, NL]):
            ax = axs[r, c]
            for g, (tkey, dodge) in groups.items():
                t = TRUTH[tkey]
                for mode in ("noisy", "noiseless"):
                    s = d[d.series_id == f"{metric}:{est}:{g}:{mode}"].sort_values("sigma_mm")
                    x = np.where(s.sigma_mm > 0, s.sigma_mm, 0.024) * dodge
                    yerr = [s.plot_y - s.ci_low, s.ci_high - s.plot_y]
                    ax.errorbar(x, s.plot_y, yerr=yerr, color=t["color"], ls="-" if mode == "noisy" else "none", lw=1.1,
                                marker=t["marker"], ms=4.0, mfc=t["color"], mec=P4P["navy"], mew=0.55,
                                elinewidth=0.7, capsize=1.6, zorder=3)
                    out.append(s.assign(display_x=x))
            sigma_axis(ax)
            percent_axis(ax, ("Top-1" if r == 0 else "Within 500 m") + " (%)" if c == 0 else "")
            finish(ax)
            heading(ax, "abcd"[2 * r + c], ("Top-1" if r == 0 else "Within 500 m") + ", " + ("nearest signature" if est == LIN else "nonlinear one-sparse"))
            if r == 1:
                ax.set_xlabel("Noise σ (mm)")
    for ax in axs[:, 1]:
        ax.tick_params(labelleft=False)
    legend_top(fig, [Line2D([], [], color=TRUTH[k]["color"], marker=TRUTH[k]["marker"], ms=4.2, mec=P4P["navy"], mew=0.55,
                            label=lab) for k, lab in (("sensor_node", "Original sensor-node truths (4)"),
                                                     ("non_sensor", "Original non-sensor truths (5)"),
                                                     ("new_retained", "Newly sampled truths (12)"))], ncol=3)
    src = save_src(pd.concat(out, ignore_index=True), "fig04_accuracy_by_truth_group")
    record("fig04_accuracy_by_truth_group", [src_in], export(fig, FIG / "fig04_accuracy_by_truth_group"), src,
           {"values": "re-rendered from report_support source; plot_y/ci unchanged; display_x is a dodge for legibility"})


# =========================================================================== fig05
def fig05():
    src_in = RSP / "fig05_candidate_density.csv"
    d = pd.read_csv(src_in)
    fig = figure(ROW_MM + 6)
    axs = fig.subplots(1, 2, sharey=True)
    for ax, panel, est in ((axs[0], "a", LIN), (axs[1], "b", NL)):
        col = EST[est]["color"]
        t = d[d.series_id == f"{panel}:top1:random177"].sort_values("P")
        w = d[d.series_id == f"{panel}:within500:random177"].sort_values("P")
        f9 = d[d.series_id == f"{panel}:top1:fixed9"].sort_values("P")
        ch = d[d.series_id == f"{panel}:top1:retained_chains"].sort_values("P")
        P = np.arange(1, 179)
        ax.plot(P, 1 / P, color=P4P["pipe_grey"], lw=1.0, zorder=1)
        ax.text(150, 1 / 150 + 0.035, "chance 1/P", fontsize=7.5, color=P4P["grey_navy"], ha="right")
        ax.fill_between(t.P, t.ci_low, t.ci_high, color=col, alpha=0.08, lw=0, zorder=1)
        ax.fill_between(t.P, t.plot_y, t.tie_high, color=col, alpha=0.28, lw=0, zorder=2)
        ax.plot(t.P, t.plot_y, color=col, lw=1.3, zorder=3)
        ax.plot(w.P, w.plot_y, color=P4P["grey_navy"], lw=1.2, ls=METRIC["within500"]["ls"], zorder=3)
        ax.plot(f9.P, f9.plot_y, color=P4P["mahina"], lw=0.9, zorder=3)
        ax.errorbar(ch.P, ch.plot_y, yerr=[ch.plot_y - ch.chain_p5, ch.chain_p95 - ch.plot_y], ls="none", marker="s", ms=4.0,
                    mfc="white", mec=col, mew=0.9, ecolor=col, elinewidth=0.8, capsize=1.8, zorder=4)
        log_axis_pool(ax)
        ax.set_xlabel("Candidate pool size P")
        percent_axis(ax, "Accuracy (%)" if panel == "a" else "")
        finish(ax)
        heading(ax, panel, EST[est]["label"])
    axs[1].tick_params(labelleft=False)
    legend_top(fig, [line(P4P["grey_navy"], lw=1.3, label="Top-1, random pool"),
                     Patch(facecolor=P4P["grey_navy"], alpha=0.40, lw=0, label="Tie interval"),
                     line(P4P["grey_navy"], ls=METRIC["within500"]["ls"], label="Within 500 m, random pool"),
                     Patch(facecolor=P4P["grey_navy"], alpha=0.12, lw=0, label="95% CI (Top-1)"),
                     line(P4P["mahina"], lw=0.9, label="Top-1, nine truths + random"),
                     Line2D([], [], ls="none", marker="s", ms=4.0, mfc="white", mec=P4P["grey_navy"], mew=0.9, label="Nested chains (mean, p5–p95)")], ncol=3)
    src = save_src(d.assign(chance_1_over_P=1 / d.P), "fig05_candidate_density")
    record("fig05_candidate_density", [src_in], export(fig, FIG / "fig05_candidate_density"), src,
           {"values": "re-rendered from report_support source; adds chance 1/P (arithmetic, D-022)"})


# =========================================================================== fig06 (appendix)
def fig06():
    src_in = RSP / "fig06_coverage_burden.csv"
    d = pd.read_csv(src_in)
    seq = {9: (P4P["azure"], "o"), 20: ("#5FA9E6", "s"), 45: ("#3E6CDC", "^"), 90: (P4P["blue"], "D"), 178: (P4P["navy"], "v")}
    fig = figure(ROW_MM + 6)
    axs = fig.subplots(1, 2, sharey=True)
    for ax, panel, est in ((axs[0], "a", LIN), (axs[1], "b", NL)):
        for P, (col, mk) in seq.items():
            s = d[d.series_id == f"{est}:P{P}"].sort_values("k")
            if P in (9, 178):
                ax.fill_between(s.mean_burden_m, s.band_low, s.band_high, color=col, alpha=0.12, lw=0, zorder=1)
            else:
                ax.errorbar(s.mean_burden_m, s.coverage, yerr=[s.coverage - s.band_low, s.band_high - s.coverage],
                            xerr=[s.mean_burden_m - s.burden_p5_m, s.burden_p95_m - s.mean_burden_m], ls="none",
                            ecolor=P4P["pipe_grey"], elinewidth=0.6, zorder=1)
            ax.plot(s.mean_burden_m, s.coverage, color=col, lw=1.1, marker=mk, ms=3.6, mec=P4P["navy"], mew=0.5, zorder=3)
        ax.set_xlim(0, 2000)
        ax.set_xlabel("Mean incident pipe length (m)")
        percent_axis(ax, "Top-k coverage (%)" if panel == "a" else "")
        finish(ax)
        heading(ax, panel, EST[est]["label"])
    axs[1].tick_params(labelleft=False)
    legend_top(fig, [line(col, marker=mk, lw=1.1, ms=3.6, label=f"P = {P}" + (" (chain mean)" if P in (20, 45, 90) else ""))
                     for P, (col, mk) in seq.items()], ncol=5)
    src = save_src(d, "fig06_coverage_burden")
    record("fig06_coverage_burden", [src_in], export(fig, FIG / "fig06_coverage_burden"), src, {"values": "re-rendered; unchanged"})


# =========================================================================== fig07
def fig07():
    src_in = RSP / "fig07_magnitude_error.csv"
    d = pd.read_csv(src_in)
    fig = figure(ROW_MM + 6)
    axs = fig.subplots(1, 2, sharey=True)
    n = {}
    for ax, panel, xlab in ((axs[0], "a", "Relative magnitude error |q̂ − q| / q"), (axs[1], "b", "Absolute magnitude error (L/s)")):
        for est in (LIN, NL):
            col = EST[est]["color"]
            for split, ls, lw in (("correct_location", "-", 1.4), ("incorrect_location", (0, (1.2, 1.2)), 1.2)):
                s = d[d.series_id == f"{panel}:{est}:{split}"].sort_values("plot_y")
                n[(est, split)] = len(s)
                ax.step(s.plot_x, s.plot_y, where="post", color=col, ls=ls, lw=lw, zorder=3)
                for q, mk in (("p90", "o"), ("p95", "x")):
                    m = d[d.series_id == f"{panel}:{est}:{split}:{q}"]
                    ax.plot(m.plot_x, m.plot_y, ls="none", marker=mk, ms=3.6, mfc="white" if mk == "o" else col,
                            mec=col, mew=0.8, zorder=4)
        if panel == "a":
            ax.axvline(1.0, color=P4P["grey_navy"], ls=(0, (4, 2)), lw=0.7, zorder=1)
            ax.text(1.12, 0.06, "q̂ ≈ 0\n(collapsed fit)", fontsize=7.5, color=P4P["grey_navy"], va="bottom")
        ax.set_xscale("log")
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_xlabel(xlab)
        percent_axis(ax, "Cumulative share of trials (%)" if panel == "a" else "")
        finish(ax, "both")
        heading(ax, panel, "Relative error" if panel == "a" else "Absolute error")
    axs[0].set_xlim(5e-5, 30)
    axs[1].set_xlim(5e-6, 2)
    axs[1].tick_params(labelleft=False)
    legend_top(fig, [line(P4P["navy"], lw=1.4, label=f"Nearest signature, Top-1 correct (n = {n[(LIN, 'correct_location')]})"),
                     line(P4P["blue"], lw=1.4, label=f"Nonlinear one-sparse, Top-1 correct (n = {n[(NL, 'correct_location')]})"),
                     line(P4P["navy"], ls=(0, (1.2, 1.2)), label=f"Nearest signature, Top-1 wrong (n = {n[(LIN, 'incorrect_location')]})"),
                     line(P4P["blue"], ls=(0, (1.2, 1.2)), label=f"Nonlinear one-sparse, Top-1 wrong (n = {n[(NL, 'incorrect_location')]})")], ncol=2)
    axs[1].legend(handles=[Line2D([], [], ls="none", marker="o", ms=3.6, mfc="white", mec=P4P["grey_navy"], mew=0.8, label="90th percentile"),
                           Line2D([], [], ls="none", marker="x", ms=3.6, mec=P4P["grey_navy"], mew=0.8, label="95th percentile")],
                  loc="lower right", fontsize=7.5, handlelength=1.0, borderaxespad=0.6)
    src = save_src(d, "fig07_magnitude_error")
    record("fig07_magnitude_error", [src_in], export(fig, FIG / "fig07_magnitude_error"), src, {"values": "re-rendered; unchanged"})


# =========================================================================== fig08
def snr_axis(ax, inf_x=12000, show_labels=True):
    ax.set_xscale("log")
    ax.set_xlim(1.2e-3, 2.4e4)
    ax.xaxis.set_major_locator(FixedLocator([1e-2, 1, 1e2, inf_x]))
    ax.set_xticklabels(["0.01", "1", "100", "∞"] if show_labels else [])
    ax.xaxis.set_minor_locator(FixedLocator([1e-3, 1e-1, 10, 1e3]))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.axvline(4500, color=P4P["pipe_grey"], lw=0.8, ls=":", zorder=1)


def fig08():
    src_in = RSP / "fig08_snr_accuracy.csv"
    d = pd.read_csv(src_in)
    sa, sb = d[d.series_id == "a:support"].reset_index(drop=True), d[d.series_id == "b:support"].reset_index(drop=True)
    require(np.allclose(sa.plot_y, sb.plot_y) and int(sa.plot_y.sum()) == 4536, "support identical, 4,536 noisy trials")
    fig = figure(TALL_MM + 10)
    gs = fig.add_gridspec(3, 2, height_ratios=[1.0, 0.26, 1.05])
    axa, axb = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    sta, stb = fig.add_subplot(gs[1, 0], sharex=axa), fig.add_subplot(gs[1, 1], sharex=axb)
    axc = fig.add_subplot(gs[2, :])
    centres = sa.plot_x.to_numpy()
    edges = np.r_[centres[0] / (centres[1] / centres[0]) ** 0.5, np.sqrt(centres[:-1] * centres[1:]),
                  centres[-1] * (centres[-1] / centres[-2]) ** 0.5]
    for ax, st, panel, metric, title in ((axa, sta, "a", "top1", "Top-1"), (axb, stb, "b", "within500", "Within 500 m")):
        for est, pnl in ((LIN, "a"), (NL, "b")):
            col = EST[est]["color"]
            s = d[d.series_id == f"{pnl}:{metric}:low"].sort_values("plot_x")
            z = d[d.series_id == f"{pnl}:{metric}:noiseless"]
            ax.fill_between(s.plot_x, s.ci_low, s.ci_high, color=col, alpha=0.07, lw=0, zorder=1)
            ax.fill_between(s.plot_x, s.plot_y, s.tie_high, color=col, alpha=0.25, lw=0, zorder=2)
            ax.plot(s.plot_x, s.plot_y, color=col, ls=EST[est]["ls"], marker=EST[est]["marker"], ms=3.0, mec=P4P["navy"], mew=0.4, lw=1.2, zorder=3)
            ax.errorbar(z.plot_x * (0.85 if est == LIN else 1.18), z.plot_y, yerr=[z.plot_y - z.ci_low, z.ci_high - z.plot_y], ls="none",
                        marker=EST[est]["marker"], ms=4.0, color=col, mec=P4P["navy"], mew=0.5, elinewidth=0.8, capsize=1.6, zorder=4)
        snr_axis(ax)
        ax.tick_params(labelbottom=False)
        percent_axis(ax, "Accuracy (%)" if panel == "a" else "")
        finish(ax)
        heading(ax, panel, f"{title} against sensor SNR")
        st.bar(edges[:-1], sa.plot_y, width=np.diff(edges), align="edge", color=P4P["pipe_grey"], edgecolor="white", lw=0.4)
        st.set_yscale("log")
        st.set_ylim(5, 1500)
        st.set_yticks([10, 100, 1000])
        st.set_yticklabels(["10", "100", "1000"])
        st.yaxis.set_minor_locator(NullLocator())
        snr_axis(st)
        st.set_ylabel("Trials" if panel == "a" else "", fontsize=7.5)
        st.set_xlabel("Sensor SNR")
        finish(st, None)
    axb.tick_params(labelleft=False)
    stb.tick_params(labelleft=False)
    for est in (LIN, NL):
        for tt in ("sensor_node", "non_sensor"):
            s = d[d.series_id == f"c:{est}:{tt}"].sort_values("plot_x")
            t = TRUTH[tt]
            filled = est == LIN
            axc.errorbar(s.plot_x * (0.94 if est == LIN else 1.06), s.plot_y, yerr=[s.plot_y - s.ci_low, s.ci_high - s.plot_y],
                         color=t["color"], ls=EST[est]["ls"], lw=1.1, marker=t["marker"], ms=3.8,
                         mfc=t["color"] if filled else "white", mec=P4P["navy"] if filled else t["color"], mew=0.7,
                         elinewidth=0.6, capsize=1.4, zorder=3)
    axc.set_xscale("log")
    axc.set_xlim(1.5e-3, 3e3)
    axc.xaxis.set_major_locator(FixedLocator([1e-2, 1e-1, 1, 10, 100, 1000]))
    axc.set_xticklabels(["0.01", "0.1", "1", "10", "100", "1000"])
    axc.xaxis.set_minor_locator(NullLocator())
    axc.set_xlabel("Sensor SNR (geometric mean within bin and truth type)")
    percent_axis(axc, "Top-1 (%)")
    finish(axc)
    heading(axc, "c", "Top-1 by truth type")
    axc.legend(handles=[Line2D([], [], color=P4P["navy"], marker="o", ms=3.8, mec=P4P["navy"], label="Sensor-node truths, nearest signature"),
                        Line2D([], [], color=P4P["navy"], ls="--", marker="o", ms=3.8, mfc="white", mec=P4P["navy"], label="Sensor-node truths, nonlinear"),
                        Line2D([], [], color=P4P["azure"], marker="s", ms=3.8, mec=P4P["navy"], label="Non-sensor truths, nearest signature"),
                        Line2D([], [], color=P4P["azure"], ls="--", marker="s", ms=3.8, mfc="white", mec=P4P["azure"], label="Non-sensor truths, nonlinear")],
               loc="upper left", fontsize=7.5, ncol=1, labelspacing=0.3)
    legend_top(fig, [line(EST[LIN]["color"], ls=EST[LIN]["ls"], marker="o", ms=3.4, label=EST[LIN]["label"]),
                     line(EST[NL]["color"], ls=EST[NL]["ls"], marker="s", ms=3.4, label=EST[NL]["label"]),
                     Patch(color=P4P["navy"], alpha=0.25, lw=0, label="Tie interval"),
                     Patch(color=P4P["navy"], alpha=0.07, lw=0, label="95% CI envelope")], ncol=4)
    src = save_src(d, "fig08_snr_accuracy")
    record("fig08_snr_accuracy", [src_in], export(fig, FIG / "fig08_snr_accuracy"), src,
           {"values": "re-rendered; unchanged; estimators overlaid per metric instead of per panel"})


# =========================================================================== fig09
def fig09():
    p = dict(src=RSP / "fig09_sensor_count.csv", tab=RS / "tables/sensor_count_mechanism.csv")
    d = pd.read_csv(p["src"])
    require(len(d) == 76, "fig09 rows")
    fig = figure(ROW_MM + 6)
    axs = fig.subplots(1, 2, sharey=True)
    side = {"on_active": "sensor_node", "off_active": "non_sensor"}
    for ax, panel, title in ((axs[0], "a", "Top-1"), (axs[1], "b", "Within 500 m")):
        ax.axvspan(11.3, 12.7, color=P4P["pale_cyan"], zorder=0)
        for sd, tk in side.items():
            t = TRUTH[tk]
            q = d[d.series_id == f"{panel}:{sd}:pooled"].sort_values("sensor_count")
            ax.errorbar(q.plot_x, q.plot_y, yerr=[q.plot_y - q.ci_low, q.ci_high - q.plot_y], color=t["color"], lw=1.2,
                        marker=t["marker"], ms=4.4, mec=P4P["navy"], mew=0.6, capsize=1.8, elinewidth=0.8, zorder=4)
            s = d[d.series_id == f"{panel}:{sd}:subsets"]
            ax.scatter(s.plot_x, s.plot_y, s=7, color=P4P["grey_navy"] if sd == "on_active" else t["color"], alpha=0.7, edgecolor="none", zorder=3)
        ax.set_xticks([12, 9, 6, 3])
        ax.set_xticklabels(["12\n(reference)", "9", "6", "3"])
        ax.set_xlim(13.3, 1.7)
        ax.set_xlabel("Active sensors")
        percent_axis(ax, "Accuracy (%)" if panel == "a" else "")
        finish(ax)
        heading(ax, panel, title)
    axs[1].tick_params(labelleft=False)
    legend_top(fig, [Line2D([], [], color=P4P["navy"], marker="o", ms=4.4, mec=P4P["navy"], label="Truth on an active sensor"),
                     Line2D([], [], color=P4P["azure"], marker="s", ms=4.4, mec=P4P["navy"], label="Truth off the active sensors"),
                     Line2D([], [], ls="none", marker="o", ms=3, color=P4P["grey_navy"], alpha=0.7, label="Individual sensor subsets")], ncol=3)
    src = save_src(d, "fig09_sensor_count")
    record("fig09_sensor_count", p.values(), export(fig, FIG / "fig09_sensor_count"), src,
           {"change": "tick '12 (designed)' -> '12 (reference)' (CORRECTIONS 2026-10-04); values byte-identical"})


# =========================================================================== sfig07 (appendix)
SFIG_STYLE = {
    "nearest_signature": dict(label="Nearest signature", color=P4P["navy"], ls="-", marker="o", mfc=P4P["navy"], lw=1.4),
    "ridge": dict(label="Ridge", color=P4P["mahina"], ls="--", marker="^", mfc=P4P["mahina"], lw=1.2),
    "lasso": dict(label="LASSO (support only)", color=P4P["azure"], ls="-.", marker="D", mfc=P4P["azure"], lw=1.1),
    "nnls_bvls": dict(label="NNLS/BVLS (support only)", color=P4P["grey_navy"], ls=(0, (1, 1.2)), marker="v", mfc="white", lw=1.1),
    "oracle_ml": dict(label="Oracle MF (diagnostic)", color=P4P["grey_navy"], ls=(0, (5, 1.5, 1, 1.5)), marker="x", mfc=P4P["grey_navy"], lw=0.9),
}
OPS = [1, 3, 5, 10]


def sfig07():
    cp, rp = SRC / "sfig07_method_shortlist_curves.csv", SRC / "sfig07_snr_grid_rank_intervals.csv"
    require(cp.exists() and rp.exists(), "run derive_sfig07_curves.py first")
    cur, rk = pd.read_csv(cp), pd.read_csv(rp)
    r45, r178 = pd.read_csv(F7 / "05_plotted_data/shortlist_coverage_45.csv"), pd.read_csv(F7 / "05_plotted_data/shortlist_coverage_179.csv")
    for scope, ref in (("historical_n45", r45), ("exact_p178", r178)):
        for _, r in ref.iterrows():
            c = cur[(cur.scope == scope) & (cur.method == r.method) & (cur.k == r.k)].iloc[0]
            require(int(c.retained_topk_hits_incl_tiefill) == int(r.hits), "hits")
            require(abs(c.retained_mean_burden_m - r.mean_burden_m) < 1e-6, "burden")
    nl = rk[rk.estimator == NL].set_index("k")
    ln = rk[rk.estimator == LIN].set_index("k")
    for k in OPS:
        require(int(ln.loc[k, "seeded_hits"]) == int(r178[(r178.method == "nearest_signature") & (r178.k == k)].hits.item()), "SNR linear = NS")
    fig = figure(TALL_MM + 8)
    axs = fig.subplots(2, 2)
    rows = []
    for col, (scope, title, P) in enumerate((("historical_n45", "Historical 45-node, P = 44", 44),
                                             ("exact_p178", "Exact-reduced 179-node, P = 178", 178))):
        ax, bx = axs[0, col], axs[1, col]
        kk = np.arange(1, 11)
        ax.plot(kk, kk / P, color=P4P["pipe_grey"], lw=1.0, zorder=1)
        ax.text(10, 10 / P + (-0.03 if P == 44 else 0.015), "random k/P", fontsize=7.5, color=P4P["grey_navy"], ha="right",
                va="top" if P == 44 else "bottom")
        rows.append(pd.DataFrame(dict(panel="ab"[col], scope=scope, series="random_k_over_P", k=kk, coverage=kk / P)))
        for m, s in SFIG_STYLE.items():
            dd = cur[(cur.scope == scope) & (cur.method == m) & (cur.k <= 10)].sort_values("k")
            o = dd[dd.k.isin(OPS)]
            mec = P4P["navy"] if s["marker"] != "x" else s["color"]
            for a, x, xo in ((ax, dd.k, o.k), (bx, dd.mean_burden_m / 1000, o.mean_burden_m / 1000)):
                a.plot(x, dd.coverage, color=s["color"], ls=s["ls"], lw=s["lw"], zorder=3)
                a.plot(xo, o.coverage, ls="none", marker=s["marker"], ms=3.8, mfc=s["mfc"], mec=mec, mew=0.6, zorder=4)
            rows.append(dd.assign(panel="ab"[col] + "cd"[col])[["panel", "scope", "method", "k", "n", "hits", "coverage", "mean_returned",
                                                                 "mean_burden_m", "retained_topk_hits_incl_tiefill"]].rename(columns={"method": "series"}))
        if scope == "exact_p178":
            lo, hi, sd = (nl.loc[OPS, c] / 243 for c in ("hits_tie_low", "hits_tie_high", "seeded_hits"))
            xo = np.array(OPS) + 0.2
            ax.errorbar(xo, sd, yerr=[sd - lo, hi - sd], ls="none", marker="s", ms=4.0, mfc=P4P["blue"], mec=P4P["navy"], mew=0.6,
                        ecolor=P4P["blue"], elinewidth=0.9, capsize=2.0, zorder=5)
            lo_l, hi_l = ln.loc[OPS, "hits_tie_low"] / 243, ln.loc[OPS, "hits_tie_high"] / 243
            ax.errorbar(np.array(OPS) - 0.2, (lo_l + hi_l) / 2, yerr=(hi_l - lo_l) / 2, ls="none", ecolor=P4P["navy"],
                        elinewidth=0.9, capsize=2.0, zorder=4)
            ax.legend(handles=[Line2D([], [], color=P4P["blue"], lw=0.9, marker="s", ms=4.0, mfc=P4P["blue"], mec=P4P["navy"],
                                      label="Nonlinear one-sparse (243 trials)"),
                               Line2D([], [], color=P4P["grey_navy"], lw=0.9, marker="_", ms=5, mew=0.9, ls="-",
                                      label="Tie range, k = 1, 3, 5, 10")],
                      loc="upper left", fontsize=7.5, handlelength=1.4)
            rows.append(pd.DataFrame(dict(panel="b", scope=scope, series="nonlinear_one_sparse_seeded", k=OPS, n=243,
                                          hits=nl.loc[OPS, "seeded_hits"].astype(int).values, coverage=sd.values,
                                          tie_low=lo.values, tie_high=hi.values, display_x=xo)))
            rows.append(pd.DataFrame(dict(panel="b", scope=scope, series="nearest_signature_tie_interval", k=OPS, n=243,
                                          tie_low=lo_l.values, tie_high=hi_l.values, display_x=np.array(OPS) - 0.2)))
        ax.set_xlim(0.5, 10.7)
        ax.set_xticks(OPS)
        ax.xaxis.set_minor_locator(FixedLocator(range(1, 11)))
        ax.set_xlabel("Shortlist size k")
        bx.set_xlabel("Mean incident pipe length (km)")
        for a in (ax, bx):
            percent_axis(a, "Truth in shortlist (%)" if col == 0 else "")
            finish(a)
            if col == 1:
                a.tick_params(labelleft=False)
        heading(ax, "ab"[col], title)
        heading(bx, "cd"[col], ("Historical 45-node" if col == 0 else "Exact-reduced 179-node") + ": burden")
    axs[1, 0].set_xlim(0, 5.3)
    axs[1, 1].set_xlim(0, 1.75)
    axs[1, 1].set_xticks([0, 0.5, 1.0, 1.5])
    for a in axs[1]:
        a.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    handles = [Line2D([], [], color=s["color"], ls=s["ls"], lw=s["lw"], marker=s["marker"], ms=3.8, mfc=s["mfc"],
                      mec=P4P["navy"] if s["marker"] != "x" else s["color"], mew=0.6, label=s["label"]) for s in SFIG_STYLE.values()]
    legend_top(fig, handles, ncol=3)
    src = save_src(pd.concat(rows, ignore_index=True), "sfig07_method_shortlist")
    inputs = [F7 / "05_plotted_data/shortlist_coverage_45.csv", F7 / "05_plotted_data/shortlist_coverage_179.csv",
              F7 / "computations/shortlist_179/rankings.npy", F7 / "computations/shortlist_179/scores.npy",
              F7 / "computations/shortlist_179/observation_index.csv", F7 / "computations/historical_45/repair_common_seed_order.npy",
              F7 / "computations/historical_45/locked_trial_index.csv.gz",
              ROOT / "results/workstreams/point_vs_set_estimation_v1_repaired/titahi_bay_gloaming_hill_n45_sensors12__repaired/scores.npy",
              ROOT / "results/candidate_density/snr_detectability_20260926_v2/05_analysis/trial_rows.csv",
              ROOT / "data/current/titahi_bay_gloaming_hill_n45_sensors12/pipes.csv", NET / "parent/parent_pipes.csv"]
    record("sfig07_method_shortlist", inputs, export(fig, FIG / "sfig07_method_shortlist"), src,
           {"checks": {"retained_hits_and_burden_reconciled_80_values": True, "snr_grid_linear_equals_five_method_nearest_signature": True},
            "derived_tables": ["source/sfig07_method_shortlist_curves.csv", "source/sfig07_snr_grid_rank_intervals.csv"]})


ALL = {"fig01": fig01, "fig02": fig02, "fig04": fig04, "fig05": fig05, "fig06": fig06, "fig07": fig07,
       "fig08": fig08, "fig09": fig09, "sfig07": sfig07}


def main():
    family = apply_style()
    MANIFEST["profile"] = {"page": "A4, 25 mm margins, \\textwidth 160 mm", "canvas_width_mm": 144.0,
                           "insert_as": "\\includegraphics[width=0.9\\textwidth]{...}", "font": family,
                           "sizes_pt": {"base": 8.5, "axis_label": 8.5, "tick": 7.5, "legend": 7.5, "panel_heading": 9.0},
                           "png_dpi": 400, "palette": "FIGURE_GUIDE core colour system (UoA / P4P)"}
    FIG.mkdir(parents=True, exist_ok=True)
    SRC.mkdir(parents=True, exist_ok=True)
    for name in (sys.argv[3:] or ALL):
        ALL[name]()
    (PKG / "generator" / "build_manifest.json").write_text(json.dumps(MANIFEST, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
