"""Build the 2026-10-10 v3 final-report figures from retained evidence only.

New / refined figures (paper surface, 144 mm placed width):
  fig01_network_and_reduction  refined from report_support fig01 (GIS polylines, FIGURE_GUIDE symbols)
  fig02_exactness_and_cost     refined: adds Map-reduced distortion and the matched forward workload
  sfig07_method_shortlist      new (appendix D): Top-k coverage and burden proxy, five linear methods (+ nonlinear points)
  fig09_sensor_count           label fix: "reference layout" (CORRECTIONS 2026-10-04), otherwise as report_support

No hydraulic solve, inverse fit, bootstrap or tuning is run. Every plotted value is written to
source/<figure>.csv. Usage:
    python build_figures.py <repo_root> <package_dir>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator, LogLocator, NullFormatter, PercentFormatter

sys.path.insert(0, str(Path(__file__).parent))
from p4p_style import P4P, WIDTH_IN, apply_style, export, finish, panel_title, sha256  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(sys.argv[1])
PKG = Path(sys.argv[2])
FIG = PKG / "figures"
SRC = PKG / "source"
NET = ROOT / "data/network_design/titahi_bay_gloaming_hill"
RS = ROOT / "results/report_support_20260928"
F7 = ROOT / "results/final_report_figures_20261007_v1"
MANIFEST: dict = {"figures": {}}


def require(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


def record(fig_id: str, inputs: list[Path], outputs: list[dict], source_csv: Path, extra: dict) -> None:
    MANIFEST["figures"][fig_id] = {
        "inputs": [{"path": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": sha256(p)} for p in inputs],
        "outputs": outputs,
        "plotted_values": {"path": f"source/{source_csv.name}", "sha256": sha256(source_csv)},
        **extra,
    }


# --------------------------------------------------------------------------- fig01
def provenance_pipes(tree: dict) -> list[str]:
    if tree.get("op") == "parent_pipe":
        return [tree["parent_pipe_id"]]
    return [p for m in tree.get("members", []) for p in provenance_pipes(m)]


def scale_bar(ax, x0: float, y0: float, length_km: float = 0.5) -> None:
    ax.plot([x0, x0 + length_km], [y0, y0], color=P4P["navy"], lw=1.6, solid_capstyle="butt", zorder=6)
    ax.text(x0 + length_km / 2, y0 - 0.06, f"{int(length_km * 1000)} m", ha="center", va="top",
            fontsize=7.0, color=P4P["navy"])


def fig01() -> None:
    paths = dict(
        nodes=NET / "parent/parent_nodes.csv",
        pipes=NET / "parent/parent_pipes.csv",
        exact=NET / "exact_reduced/exact_reduced_nodes.csv",
        prov=NET / "exact_reduced/exact_reduced_edge_provenance.json",
        ops=NET / "exact_reduced/exact_reduction_operations.json",
        stats=NET / "exact_reduced/reduction_statistics.json",
        curve=ROOT / "results/representation/e5_20260915/figures/tables/head_error_curve.csv",
        map_nodes=NET / "map_reduced/map_reduced_node_parent_crosswalk.csv",
        map_edges=NET / "map_reduced/map_reduced_edge_parent_paths.csv",
    )
    nodes = pd.read_csv(paths["nodes"]).set_index("parent_node_id")
    pipes = pd.read_csv(paths["pipes"])
    exact = pd.read_csv(paths["exact"])
    prov = json.loads(paths["prov"].read_text(encoding="utf-8"))
    ops = json.loads(paths["ops"].read_text(encoding="utf-8"))
    stats = json.loads(paths["stats"].read_text(encoding="utf-8"))
    curve = pd.read_csv(paths["curve"]).sort_values("prefix")
    map_nodes = pd.read_csv(paths["map_nodes"])
    map_edges = pd.read_csv(paths["map_edges"])
    require(len(nodes) == 770 and len(pipes) == 869 and len(exact) == 179, "network sizes")
    require(len(map_nodes) == 45 and len(map_edges) == 61, "map sizes")
    sensors = sorted(exact.loc[exact.is_sensor, "parent_node_id"])
    truths = sorted(exact.loc[exact.is_leak_candidate, "parent_node_id"])
    source = exact.loc[exact.is_source_boundary, "parent_node_id"].tolist()
    require(len(sensors) == 12 and len(truths) == 9 and len(source) == 1, "roles")
    require(set(sensors) | set(truths) <= set(map_nodes.parent_node_id), "map carries roles")
    represented = {p for e in prov for p in provenance_pipes(e["provenance_tree"])}
    require(len(represented) == 608, "608 represented parent pipes")
    require(stats["parent_pipe_conservation"]["removed_as_provably_zero_flow"] == 261, "261 removed")
    # staircase replay must equal the stored E5 prefix curve
    kinds = [o["operation"] for o in sorted(ops, key=lambda o: o["sequence"])]
    dn = {"prune_dead_end": 1, "contract_series": 1, "merge_parallel": 0}
    de = {"prune_dead_end": 1, "contract_series": 1, "merge_parallel": 1}
    node_count = 770 - np.concatenate([[0], np.cumsum([dn[k] for k in kinds])])
    edge_count = 869 - np.concatenate([[0], np.cumsum([de[k] for k in kinds])])
    require(np.array_equal(node_count, curve.node_count.to_numpy()), "staircase = stored prefix curve")
    require(np.array_equal(edge_count, curve.edge_count.to_numpy()), "edge staircase = stored prefix curve")
    # GIS polylines: lon/lat -> local metres by an affine fit on the 770 node coordinates
    A = np.c_[nodes.longitude, nodes.latitude, np.ones(len(nodes))]
    cx = np.linalg.lstsq(A, nodes.x_m, rcond=None)[0]
    cy = np.linalg.lstsq(A, nodes.y_m, rcond=None)[0]
    fit_err = max(np.abs(A @ cx - nodes.x_m).max(), np.abs(A @ cy - nodes.y_m).max())
    require(fit_err < 0.5, f"projection fit error {fit_err} m")

    def poly(geom: str) -> np.ndarray:
        ll = np.array(json.loads(geom))
        return np.c_[ll[:, 0] * cx[0] + ll[:, 1] * cx[1] + cx[2], ll[:, 0] * cy[0] + ll[:, 1] * cy[1] + cy[2]] / 1000

    kept = [poly(g) for p, g in zip(pipes.parent_pipe_id, pipes.geometry_lonlat) if p in represented]
    removed = [poly(g) for p, g in zip(pipes.parent_pipe_id, pipes.geometry_lonlat) if p not in represented]
    xy = nodes[["x_m", "y_m"]] / 1000
    rows = []

    fig = plt.figure(figsize=(WIDTH_IN, 5.25), layout="constrained")
    fig.get_layout_engine().set(h_pad=0.03, w_pad=0.02, hspace=0.04, wspace=0.02)
    gs = fig.add_gridspec(2, 2, height_ratios=[2.45, 1.0])
    axa, axb, axc = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, :])
    axa.add_collection(LineCollection(removed, colors=P4P["mahina"], linewidths=0.55, zorder=1))
    axa.add_collection(LineCollection(kept, colors=P4P["grey_navy"], linewidths=0.6, zorder=2))
    ex = xy.loc[exact.parent_node_id]
    axa.scatter(ex.x_m, ex.y_m, s=2.0, color=P4P["navy"], linewidths=0, zorder=3)
    rows.append(pd.DataFrame(dict(series="a:retained_exact_node", node_id=exact.parent_node_id, x_km=ex.x_m.values, y_km=ex.y_m.values)))
    chords = [[[xy.loc[a].x_m, xy.loc[a].y_m], [xy.loc[b].x_m, xy.loc[b].y_m]]
              for a, b in zip(map_edges.from_parent_node_id, map_edges.to_parent_node_id)]
    axb.add_collection(LineCollection(chords, colors=P4P["grey_navy"], linewidths=0.7, zorder=2))
    mp = xy.loc[map_nodes.parent_node_id]
    axb.scatter(mp.x_m, mp.y_m, s=4.0, color=P4P["navy"], linewidths=0, zorder=3)
    rows.append(pd.DataFrame(dict(series="b:map_node", node_id=map_nodes.parent_node_id, x_km=mp.x_m.values, y_km=mp.y_m.values)))
    for ax, letter in ((axa, "a"), (axb, "b")):
        for name, ids, kw in (
            ("sensor", sensors, dict(marker="s", s=26, facecolor=P4P["azure"], edgecolor=P4P["navy"], linewidths=0.7, zorder=5)),
            ("truth", truths, dict(marker="o", s=15, facecolor=P4P["coral"], edgecolor=P4P["navy"], linewidths=0.7, zorder=6)),
            ("source", source, dict(marker="^", s=34, facecolor=P4P["mahina"], edgecolor=P4P["navy"], linewidths=0.8, zorder=7)),
        ):
            p = xy.loc[ids]
            ax.scatter(p.x_m, p.y_m, **kw)
            rows.append(pd.DataFrame(dict(series=f"{letter}:{name}", node_id=ids, x_km=p.x_m.values, y_km=p.y_m.values)))
        ax.set_aspect("equal")
        ax.set_xlim(-0.10, 2.90)
        ax.set_ylim(-0.25, 2.95)
        ax.axis("off")
        scale_bar(ax, 0.0, -0.10)
    axa.set_title(r"$\mathbf{(a)}$ Parent and exact-reduced" "\n"
                  r"770 $\rightarrow$ 179 nodes; 869 pipes $\rightarrow$ 259 edges", loc="left", fontsize=8.0,
                  color=P4P["navy"], linespacing=1.25)
    axb.set_title(r"$\mathbf{(b)}$ Map-reduced (approximate)" "\n"
                  "45 nodes; 61 edges (straight chords)", loc="left", fontsize=8.0,
                  color=P4P["navy"], linespacing=1.25)
    handles = [
        Line2D([], [], color=P4P["grey_navy"], lw=0.9, label="Parent pipe inside an exact edge (608)"),
        Line2D([], [], color=P4P["mahina"], lw=0.9, label="Parent pipe removed, zero flow (261)"),
        Line2D([], [], marker="o", ls="none", ms=2.2, color=P4P["navy"], label="Retained node"),
        Line2D([], [], marker="s", ls="none", ms=5, mfc=P4P["azure"], mec=P4P["navy"], mew=0.7, label="Pressure sensor (12)"),
        Line2D([], [], marker="o", ls="none", ms=4.2, mfc=P4P["coral"], mec=P4P["navy"], mew=0.7, label="Original truth site (9)"),
        Line2D([], [], marker="^", ls="none", ms=5.5, mfc=P4P["mahina"], mec=P4P["navy"], mew=0.8, label="Fixed-head source"),
    ]
    fig.legend(handles=handles, loc="outside upper center", ncol=3, fontsize=7.2,
               handlelength=1.6, columnspacing=1.2, frameon=False)
    # (c) staircase
    steps = np.arange(len(node_count))
    axc.plot(steps, node_count, color=P4P["navy"], lw=1.1, drawstyle="steps-post", zorder=3)
    rows.append(pd.DataFrame(dict(series="c:node_count", operations_applied=steps, nodes=node_count, edges=edge_count,
                                  operation=["none", *kinds])))
    rug = {"prune_dead_end": (P4P["azure"], 0, 40, "dead-end prune"),
           "contract_series": (P4P["blue"], 0, 40, "series contraction"),
           "merge_parallel": (P4P["navy"], 0, 70, "parallel merge")}
    rug_handles = []
    for kind, (col, y0, y1, lab) in rug.items():
        where = np.flatnonzero(np.array(kinds) == kind) + 1
        axc.vlines(where, y0, y1, color=col, lw=0.45 if kind != "merge_parallel" else 0.8, zorder=2)
        rug_handles.append(Line2D([], [], color=col, lw=1.4, label=f"{lab} ({len(where)})"))
    rungs = [770, 561, 466, 370, 275, 179]
    at = [int(np.flatnonzero(node_count == r)[-1]) for r in rungs]
    axc.plot(at, rungs, ls="none", marker="o", ms=3.8, mfc="white", mec=P4P["navy"], mew=0.8, zorder=4)
    rows.append(pd.DataFrame(dict(series="c:e5_rung", operations_applied=at, nodes=rungs)))
    for x_, r in zip(at, rungs):
        axc.annotate(str(r), (x_, r), xytext=(-3, -10) if r == 179 else (3, 3), textcoords="offset points",
                     fontsize=7.2, color=P4P["navy"], ha="right" if r == 179 else "left")
    stop = stats["final_node_status_counts"]
    require(stop["retained_protected"] == 45 and stop["retained_unprotected_junction_degree_3_plus"] == 134, "stop counts")
    axc.text(612, 845, "Stops at 179: 45 protected nodes\n+ 134 junctions of degree $\\geq$ 3\n(star-mesh is not exact for n = 1.852)",
             ha="right", va="top", fontsize=7.0, color=P4P["grey_navy"], linespacing=1.2)
    axc.set_xlim(-6, 616)
    axc.set_ylim(0, 860)
    axc.set_yticks([0, 200, 400, 600, 800])
    axc.set_xlabel("Exact operations applied")
    axc.set_ylabel("Nodes")
    finish(axc, "y")
    axc.legend(handles=rug_handles, loc="lower left", bbox_to_anchor=(0.0, 1.0), ncol=3, fontsize=7.2,
               handlelength=1.0, columnspacing=1.0, borderaxespad=0.1)
    axc.set_title(r"$\mathbf{(c)}$ Exact reduction sequence (610 operations; E5 rungs circled)", loc="left",
                  fontsize=8.6, color=P4P["navy"], pad=17)
    src = pd.concat(rows, ignore_index=True)
    src_path = SRC / "fig01_network_and_reduction.csv"
    src.to_csv(src_path, index=False)
    outs = export(fig, FIG / "fig01_network_and_reduction")
    record("fig01_network_and_reduction", list(paths.values()), outs, src_path,
           {"checks": {"represented_parent_pipes": 608, "removed_parent_pipes": 261,
                       "staircase_matches_e5_prefix_curve": True, "projection_fit_max_error_m": float(fit_err)}})


# --------------------------------------------------------------------------- fig02
def fig02() -> None:
    paths = dict(
        curve=ROOT / "results/representation/e5_20260915/figures/tables/head_error_curve.csv",
        gate=ROOT / "results/representation/e5_20260915/e5_forward_map_gate.json",
        exact_states=NET / "hydraulic_comparison/parent_vs_exact_reduced_state_errors.csv",
        map_states=NET / "hydraulic_comparison/parent_vs_map_reduced_state_errors.csv",
        hsum=NET / "hydraulic_comparison/hydraulic_comparison_summary.json",
        nonlin=ROOT / "results/representation/e5_rungs_clean_20260921/figures/tables/nonlinear_tractability.csv",
        linear=ROOT / "results/representation/e5_rerun_noisebank_20260916/1F_linear/1F_linear_summary.json",
        forward=NET / "phase9_decision/runtime_summary.csv",
        old_src=RS / "figures/paper/source/fig02_exactness_and_cost.csv",
    )
    curve = pd.read_csv(paths["curve"]).sort_values("prefix")
    gate = json.loads(paths["gate"].read_text())
    es = pd.read_csv(paths["exact_states"])
    ms = pd.read_csv(paths["map_states"])
    hsum = json.loads(paths["hsum"].read_text())
    nl = pd.read_csv(paths["nonlin"])
    lin = json.loads(paths["linear"].read_text())
    fw = pd.read_csv(paths["forward"])
    old = pd.read_csv(paths["old_src"])
    require(len(es) == 336 and len(ms) == 336, "336 states each")
    require(np.isclose(es.anchor_max_abs_head_diff_m.max(), 2.6020852139652106e-18, rtol=0, atol=1e-30), "2.602e-18")
    require(np.isclose(ms.max_abs_head_error_m.max(), hsum["parent_vs_map_reduced"]["head_errors"]["common_comparison_anchors"]["max"]), "map max")
    thr = hsum["parent_vs_exact_reduced"]["acceptance"]["threshold_m"]
    c = curve[curve.prefix > 0]  # prefix 0 is the Parent compared with itself (identically zero)
    require((c.max_head_error_state0_m > 0).all() and (c.max_head_error_state114_m > 0).all(), "no zero after prefix 0")
    gate_rows = [g for g in gate["per_rung"] if g["target"] != 179]  # 179 is the reference rung itself
    # cross-check against the reused report_support source
    for g in gate_rows:
        v = old[(old.series_id == "a:sensor_dh") & (old.node_count == g["target"])].value_m.item()
        require(abs(v - g["max_abs_diff_m"]) <= 1e-12 * g["max_abs_diff_m"], "sensor gate value matches report_support")
    rows = []
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.75), layout="constrained")
    fig.get_layout_engine().set(wspace=0.06)
    xlim = (800, 20)
    for col, lab, ls, st in ((P4P["navy"], "state 0", "-", "max_head_error_state0_m"),
                             (P4P["blue"], "state 114", "--", "max_head_error_state114_m")):
        ax.plot(c.node_count, c[st], color=col, ls=ls, lw=0.6, zorder=3)
        rows.append(pd.DataFrame(dict(series=f"a:exact_prefix_{lab.replace(' ', '')}", nodes=c.node_count, prefix=c.prefix, value_m=c[st])))
    gx = [g["target"] for g in gate_rows]
    gy = [g["max_abs_diff_m"] for g in gate_rows]
    ax.plot(gx, gy, ls="none", marker="D", ms=3.6, mfc="white", mec=P4P["navy"], mew=0.8, zorder=4)
    rows.append(pd.DataFrame(dict(series="a:e5_sensor_gate", nodes=gx, value_m=gy, n_values=1296)))
    rng = np.random.default_rng(20261010)  # display jitter only
    jx = 179 + rng.uniform(-9, 9, len(es))
    ax.scatter(jx, es.anchor_max_abs_head_diff_m, s=3, color=P4P["mahina"], edgecolor="none", alpha=0.8, zorder=2)
    jm = 45 + rng.uniform(-9, 9, len(ms))
    ax.scatter(jm, ms.max_abs_head_error_m, s=3, color=P4P["coral"], edgecolor="none", alpha=0.75, zorder=2)
    for st, mk, col in ((0, "o", P4P["navy"]), (114, "s", P4P["blue"])):
        v = ms.loc[ms.state == st, "max_abs_head_error_m"].item()
        ax.plot([45], [v], marker=mk, ms=3.6, mfc=col, mec=P4P["navy"], mew=0.6, ls="none", zorder=5)
        rows.append(pd.DataFrame(dict(series=f"a:map_state{st}", nodes=[45], value_m=[v])))
    rows.append(pd.DataFrame(dict(series="a:exact_336_states", nodes=179, state=es.state, value_m=es.anchor_max_abs_head_diff_m, display_x=jx)))
    rows.append(pd.DataFrame(dict(series="a:map_336_states", nodes=45, state=ms.state, value_m=ms.max_abs_head_error_m, display_x=jm)))
    ax.axhline(1e-9, color=P4P["grey_navy"], ls=":", lw=0.8)
    ax.text(790, 1.6e-9, "E5 identity gate, $10^{-9}$ m", fontsize=7.0, color=P4P["grey_navy"], va="bottom")
    ax.axhline(thr, color=P4P["grey_navy"], ls=(0, (4, 2)), lw=0.6)
    ax.text(790, thr * 1.7, "Phase-8 precision bound, 1.4×$10^{-15}$ m", fontsize=7.0, color=P4P["grey_navy"], va="bottom")
    ax.annotate("Map-reduced,\n336 states", (58, 0.02), xytext=(420, 2e-3), textcoords="data", fontsize=7.0,
                color=P4P["navy"], ha="left", va="center", arrowprops=dict(arrowstyle="-", lw=0.5, color=P4P["grey_navy"]))
    ax.annotate("Exact-reduced,\n336 states", (170, 3e-18), xytext=(150, 2e-17), textcoords="data", fontsize=7.0,
                color=P4P["navy"], ha="left", va="center", arrowprops=dict(arrowstyle="-", lw=0.5, color=P4P["grey_navy"]))
    ax.set_yscale("log")
    ax.set_ylim(1e-21, 30)
    ax.yaxis.set_major_locator(LogLocator(base=10, numticks=30))
    ax.set_yticks([1e-20, 1e-15, 1e-10, 1e-5, 1])
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlim(*xlim)
    ax.set_xticks([770, 561, 370, 179, 45])
    ax.set_xticks([466, 275], minor=True)
    ax.tick_params(axis="x", labelsize=7.0)
    ax.set_xlabel("Nodes in representation")
    ax.set_ylabel("Max. head difference vs Parent (m)")
    finish(ax, "y")
    panel_title(ax, "a", "Hydraulic exactness")
    leg = [Line2D([], [], color=P4P["navy"], lw=0.9, label="Retained nodes, state 0"),
           Line2D([], [], color=P4P["blue"], lw=0.9, ls="--", label="Retained nodes, state 114"),
           Line2D([], [], marker="D", ls="none", ms=3.6, mfc="white", mec=P4P["navy"], label="Sensors vs 179 rung")]
    ax.legend(handles=leg, loc="center left", bbox_to_anchor=(0.0, 0.425), fontsize=7.0, handlelength=1.6, labelspacing=0.25)
    # (b) cost: three workloads, never merged
    nlt = nl.set_index("n_nodes").mean_estimator_seconds
    lt = {r["n_nodes"]: r["timing_seconds"]["total"] for r in lin["rungs"]}
    suite = fw[fw.task == "selected_40_solve_suite"].set_index("arm").median_s
    fx = [770, 179, 45]
    fy = [suite["parent"], suite["exact_reduced"], suite["map_reduced"]]
    nodes6 = [770, 561, 466, 370, 275, 179]
    for v, n in zip(nodes6, nodes6):
        require(np.isclose(old[(old.series_id == "b:nonlinear_per_trial") & (old.node_count == n)].seconds.item(), nlt[n]), "nl matches")
        require(np.isclose(old[(old.series_id == "b:linear_sequential_sweep") & (old.node_count == n)].seconds.item(), lt[n]), "lin matches")
    bx.plot(nodes6, [nlt[n] for n in nodes6], color=P4P["blue"], ls="--", marker="s", ms=3.4, mfc=P4P["blue"], mec=P4P["navy"], mew=0.5, lw=1.1)
    bx.plot(nodes6, [lt[n] for n in nodes6], color=P4P["navy"], ls="-", marker="o", ms=3.4, mfc=P4P["navy"], mec=P4P["navy"], lw=1.1)
    bx.plot(fx, fy, color=P4P["grey_navy"], ls=":", marker="^", ms=3.8, mfc=P4P["mahina"], mec=P4P["navy"], mew=0.6, lw=1.0)
    r_nl = nlt[770] / nlt[179]
    r_lin = lt[770] / lt[179]
    require(round(r_lin, 1) == 90.7 and round(r_nl) == 140, "ratios")
    bx.text(150, nlt[179] * 1.25, f"Nonlinear one-sparse,\nper trial ({r_nl:.0f}×)", color=P4P["blue"], fontsize=7.0, va="bottom", ha="left")
    bx.text(150, lt[179] * 0.52, f"Linear full sweep,\n1,728 trials ({r_lin:.1f}×)", color=P4P["navy"], fontsize=7.0, va="top", ha="left")
    bx.text(775, 0.42, "Forward 40-solve suite\n(median of 3 runs):\n"
            f"Parent/Exact {suite['parent'] / suite['exact_reduced']:.2f}×\nParent/Map {suite['parent'] / suite['map_reduced']:.2f}×",
            color=P4P["grey_navy"], fontsize=7.0, va="top", ha="left")
    rows.append(pd.DataFrame(dict(series="b:nonlinear_per_trial", nodes=nodes6, seconds=[nlt[n] for n in nodes6], n_trials=9)))
    rows.append(pd.DataFrame(dict(series="b:linear_full_sweep", nodes=nodes6, seconds=[lt[n] for n in nodes6], n_trials=1728)))
    rows.append(pd.DataFrame(dict(series="b:forward_40_solve_suite_median", nodes=fx, seconds=fy, n_trials=3)))
    bx.set_yscale("log")
    bx.set_ylim(0.02, 4000)
    bx.set_xlim(*xlim)
    bx.set_xticks([770, 561, 370, 179, 45])
    bx.set_xticks([466, 275], minor=True)
    bx.tick_params(axis="x", labelsize=7.0)
    bx.set_xlabel("Nodes in representation")
    bx.set_ylabel("Wall time (s)")
    finish(bx, "y")
    panel_title(bx, "b", "Cost: three workloads, not merged")
    src = pd.concat(rows, ignore_index=True)
    src_path = SRC / "fig02_exactness_and_cost.csv"
    src.to_csv(src_path, index=False)
    outs = export(fig, FIG / "fig02_exactness_and_cost")
    record("fig02_exactness_and_cost", list(paths.values()), outs, src_path,
           {"checks": {"sensor_gate_matches_report_support": True, "runtime_matches_report_support": True,
                       "exact_max_336_states_m": float(es.anchor_max_abs_head_diff_m.max()),
                       "map_max_336_states_m": float(ms.max_abs_head_error_m.max()),
                       "ratios": {"nonlinear_per_trial": r_nl, "linear_full_sweep": r_lin,
                                  "forward_parent_exact": float(suite['parent'] / suite['exact_reduced']),
                                  "forward_parent_map": float(suite['parent'] / suite['map_reduced'])}}})


# --------------------------------------------------------------------------- fig03
METHOD_STYLE = {
    "nearest_signature": dict(label="Nearest signature", color=P4P["navy"], ls="-", marker="o", mfc=P4P["navy"], lw=1.4),
    "ridge": dict(label="Ridge", color=P4P["mahina"], ls="--", marker="^", mfc=P4P["mahina"], lw=1.2),
    "lasso": dict(label="LASSO (support only)", color=P4P["azure"], ls="-.", marker="D", mfc=P4P["azure"], lw=1.1),
    "nnls_bvls": dict(label="NNLS/BVLS (support only)", color=P4P["grey_navy"], ls=(0, (1, 1.2)), marker="v", mfc="white", lw=1.1),
    "oracle_ml": dict(label="Oracle MF (diagnostic)", color=P4P["grey_navy"], ls=(0, (5, 1.5, 1, 1.5)), marker="x", mfc=P4P["grey_navy"], lw=0.9),
}
OPS = [1, 3, 5, 10]


def fig03() -> None:
    curves_path = SRC / "sfig07_method_shortlist_curves.csv"
    ranks_path = SRC / "sfig07_snr_grid_rank_intervals.csv"
    require(curves_path.exists() and ranks_path.exists(), "run derive_sfig07_curves.py first")
    cur = pd.read_csv(curves_path)
    rk = pd.read_csv(ranks_path)
    ref45 = pd.read_csv(F7 / "05_plotted_data/shortlist_coverage_45.csv")
    ref178 = pd.read_csv(F7 / "05_plotted_data/shortlist_coverage_179.csv")
    # reconciliation: retained Top-k and burden (incl. tie-fill) must equal the 7 Oct plotted data exactly
    for scope, ref in (("historical_n45", ref45), ("exact_p178", ref178)):
        for _, r in ref.iterrows():
            c = cur[(cur.scope == scope) & (cur.method == r.method) & (cur.k == r.k)].iloc[0]
            require(int(c.retained_topk_hits_incl_tiefill) == int(r.hits), f"hits {scope} {r.method} {r.k}")
            require(abs(c.retained_mean_burden_m - r.mean_burden_m) < 1e-6, f"burden {scope} {r.method} {r.k}")
            if r.method not in ("lasso", "nnls_bvls"):
                require(int(c.hits) == int(r.hits), "dense methods unchanged")
    nl = rk[rk.estimator == "nonlinear_one_sparse"].set_index("k")
    ln = rk[rk.estimator == "linear_nearest_signature"].set_index("k")
    for k in OPS:
        require(int(ln.loc[k, "seeded_hits"]) == int(ref178[(ref178.method == "nearest_signature") & (ref178.k == k)].hits.item()),
                "SNR-grid linear seeded = five-method nearest signature")
    rows = []
    fig, axs = plt.subplots(2, 2, figsize=(WIDTH_IN, 5.15), layout="constrained")
    fig.get_layout_engine().set(hspace=0.06, wspace=0.03)
    scopes = [("historical_n45", "Historical 45-node benchmark", "P = 44; 42,840 trials per method"),
              ("exact_p178", "Exact-reduced 179-node network", "P = 178; 243 observations per method")]
    for col, (scope, title, sub) in enumerate(scopes):
        ax, bx = axs[0, col], axs[1, col]
        P = 44 if scope == "historical_n45" else 178
        kk = np.arange(1, 11)
        ax.plot(kk, kk / P, color=P4P["pipe_grey"], lw=0.9, ls="-", zorder=1)
        ax.text(10, 10 / P + (-0.025 if P == 44 else 0.012), "random k/P", fontsize=7.0, color=P4P["grey_navy"], ha="right",
                va="top" if P == 44 else "bottom")
        rows.append(pd.DataFrame(dict(panel="ab"[col], scope=scope, series="random_k_over_P", k=kk, coverage=kk / P)))
        for m, st in METHOD_STYLE.items():
            d = cur[(cur.scope == scope) & (cur.method == m) & (cur.k <= 10)].sort_values("k")
            ax.plot(d.k, d.coverage, color=st["color"], ls=st["ls"], lw=st["lw"], zorder=3)
            o = d[d.k.isin(OPS)]
            ax.plot(o.k, o.coverage, ls="none", marker=st["marker"], ms=3.6, mfc=st["mfc"], mec=P4P["navy"] if st["marker"] != "x" else st["color"], mew=0.6, zorder=4)
            bx.plot(d.mean_burden_m / 1000, d.coverage, color=st["color"], ls=st["ls"], lw=st["lw"], zorder=3)
            bx.plot(o.mean_burden_m / 1000, o.coverage, ls="none", marker=st["marker"], ms=3.6, mfc=st["mfc"], mec=P4P["navy"] if st["marker"] != "x" else st["color"], mew=0.6, zorder=4)
            rows.append(d.assign(panel="ab"[col] + "cd"[col])[["panel", "scope", "method", "k", "n", "hits", "coverage", "mean_returned", "mean_burden_m", "retained_topk_hits_incl_tiefill"]].rename(columns={"method": "series"}))
        if scope == "exact_p178":
            lo = nl.loc[OPS, "hits_tie_low"] / 243
            hi = nl.loc[OPS, "hits_tie_high"] / 243
            sd = nl.loc[OPS, "seeded_hits"] / 243
            xo = np.array(OPS) + 0.18
            ax.vlines(xo, lo, hi, color=P4P["blue"], lw=1.0, zorder=4)
            ax.plot(xo, sd, ls="none", marker="s", ms=3.8, mfc=P4P["blue"], mec=P4P["navy"], mew=0.6, zorder=5)
            lo_l = ln.loc[OPS, "hits_tie_low"] / 243
            hi_l = ln.loc[OPS, "hits_tie_high"] / 243
            ax.vlines(np.array(OPS) - 0.18, lo_l, hi_l, color=P4P["navy"], lw=1.0, zorder=4)
            rows.append(pd.DataFrame(dict(panel="b", scope=scope, series="nonlinear_one_sparse_seeded", k=OPS, n=243,
                                          hits=nl.loc[OPS, "seeded_hits"].astype(int).values, coverage=sd.values,
                                          tie_low=lo.values, tie_high=hi.values, display_x=xo)))
            rows.append(pd.DataFrame(dict(panel="b", scope=scope, series="nearest_signature_tie_interval", k=OPS, n=243,
                                          tie_low=lo_l.values, tie_high=hi_l.values, display_x=np.array(OPS) - 0.18)))
        ax.set_xlim(0.5, 10.6)
        ax.set_xticks(OPS)
        ax.xaxis.set_minor_locator(FixedLocator(range(1, 11)))
        ax.set_xlabel("Shortlist size k (locations returned)")
        bx.set_xlabel("Mean incident pipe length (km)")
        for a in (ax, bx):
            a.set_ylim(0, 1.0)
            a.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
            finish(a, "y")
        if col == 0:
            ax.set_ylabel("Truth in shortlist")
            bx.set_ylabel("Truth in shortlist")
        else:
            ax.tick_params(labelleft=False)
            bx.tick_params(labelleft=False)
        ax.set_title(r"$\mathbf{(" + "ab"[col] + r")}$ " + title + "\n" + sub, loc="left", fontsize=8.0,
                     color=P4P["navy"], linespacing=1.3)
        bx.set_title(r"$\mathbf{(" + "cd"[col] + r")}$ " + ("Historical 45-node" if col == 0 else "Exact-reduced 179-node")
                     + "\ncoverage against burden proxy", loc="left", fontsize=8.0, color=P4P["navy"], linespacing=1.3)
    axs[1, 0].set_xlim(0, 5.3)
    axs[1, 1].set_xlim(0, 1.75)
    handles = [Line2D([], [], color=st["color"], ls=st["ls"], lw=st["lw"], marker=st["marker"], ms=3.6, mfc=st["mfc"],
                      mec=P4P["navy"] if st["marker"] != "x" else st["color"], mew=0.6, label=st["label"]) for st in METHOD_STYLE.values()]
    handles.append(Line2D([], [], color=P4P["blue"], lw=1.0, marker="s", ms=3.8, mfc=P4P["blue"], mec=P4P["navy"],
                          label="Nonlinear one-sparse (b only)"))
    fig.legend(handles=handles, loc="outside upper center", ncol=3, fontsize=7.0,
               handlelength=2.4, columnspacing=1.1, frameon=False)
    src = pd.concat(rows, ignore_index=True)
    src_path = SRC / "sfig07_method_shortlist.csv"
    src.to_csv(src_path, index=False)
    outs = export(fig, FIG / "sfig07_method_shortlist")
    inputs = [F7 / "05_plotted_data/shortlist_coverage_45.csv", F7 / "05_plotted_data/shortlist_coverage_179.csv",
              F7 / "computations/shortlist_179/rankings.npy", F7 / "computations/shortlist_179/scores.npy",
              F7 / "computations/shortlist_179/observation_index.csv", F7 / "computations/shortlist_179/run_config.json",
              F7 / "computations/historical_45/repair_common_seed_order.npy", F7 / "computations/historical_45/locked_trial_index.csv.gz",
              ROOT / "results/workstreams/point_vs_set_estimation_v1_repaired/titahi_bay_gloaming_hill_n45_sensors12__repaired/scores.npy",
              ROOT / "results/candidate_density/snr_detectability_20260926_v2/05_analysis/trial_rows.csv",
              ROOT / "data/current/titahi_bay_gloaming_hill_n45_sensors12/pipes.csv", NET / "parent/parent_pipes.csv"]
    record("sfig07_method_shortlist", inputs, outs, src_path,
           {"checks": {"retained_hits_and_burden_reconciled_80_values": True,
                       "snr_grid_linear_equals_five_method_nearest_signature": True},
            "derived_tables": ["source/sfig07_method_shortlist_curves.csv", "source/sfig07_snr_grid_rank_intervals.csv"]})


# --------------------------------------------------------------------------- fig09
def fig09() -> None:
    paths = dict(src=RS / "figures/paper/source/fig09_sensor_count.csv",
                 tab=RS / "tables/sensor_count_mechanism.csv",
                 cap=RS / "figures/paper/fig09_sensor_count.caption.json")
    d = pd.read_csv(paths["src"])
    require(len(d) == 76, "fig09 source rows")
    fig, axs = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.95), sharey=True, layout="constrained")
    style = {"on_active": (P4P["navy"], "o", "-", "Truth on an active sensor (pooled)"),
             "off_active": (P4P["azure"], "s", "-", "Truth not on an active sensor (pooled)")}
    for ax, panel, title in ((axs[0], "a", "Top-1"), (axs[1], "b", "Within 500 m")):
        ax.axvspan(11.25, 12.75, color=P4P["pale_cyan"], zorder=0)
        for side, (col, mk, ls, lab) in style.items():
            p = d[d.series_id == f"{panel}:{side}:pooled"].sort_values("sensor_count")
            ax.errorbar(p.plot_x, p.plot_y, yerr=[p.plot_y - p.ci_low, p.ci_high - p.plot_y], color=col, ls=ls, lw=1.2,
                        marker=mk, ms=4.2, mfc=col, mec=P4P["navy"], mew=0.6, capsize=1.8, elinewidth=0.8, zorder=4)
            s = d[d.series_id == f"{panel}:{side}:subsets"]
            ax.scatter(s.plot_x, s.plot_y, s=7, color=col if side == "off_active" else P4P["grey_navy"], alpha=0.7,
                       edgecolor="none", zorder=3)
        ax.set_xticks([12, 9, 6, 3])
        ax.set_xticklabels(["12\n(reference)", "9", "6", "3"])
        ax.set_xlim(13.2, 1.8)
        ax.set_ylim(-0.02, 1.02)
        ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
        ax.set_xlabel("Active sensors")
        finish(ax, "y")
        panel_title(ax, panel, title)
    axs[0].set_ylabel("Accuracy")
    handles = [Line2D([], [], color=c, marker=m, ms=4.2, mfc=c, mec=P4P["navy"], label=lab) for c, m, _, lab in style.values()]
    handles.append(Line2D([], [], ls="none", marker="o", ms=3, color=P4P["grey_navy"], alpha=0.7, label="Individual sampled subsets"))
    fig.legend(handles=handles, loc="outside upper center", ncol=2, fontsize=7.0, columnspacing=1.0)
    src_path = SRC / "fig09_sensor_count.csv"
    d.to_csv(src_path, index=False)  # identical plotted values to the reused source
    outs = export(fig, FIG / "fig09_sensor_count")
    record("fig09_sensor_count", list(paths.values()), outs, src_path,
           {"change_from_report_support": "x tick '12 (designed)' -> '12 (reference)' per docs/CORRECTIONS.md 2026-10-04; "
                                          "legend moved above panels; plotted values byte-identical to report_support source"})


def main() -> None:
    apply_style()
    FIG.mkdir(parents=True, exist_ok=True)
    SRC.mkdir(parents=True, exist_ok=True)
    only = set(sys.argv[3:])
    for name, fn in (("fig01", fig01), ("fig02", fig02), ("fig03", fig03), ("fig09", fig09)):
        if not only or name in only:
            fn()
    (PKG / "generator" / "build_manifest.json").write_text(json.dumps(MANIFEST, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
