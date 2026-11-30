"""Port retained operation counts and head-prefix curves, without reductions."""

from collections import Counter

import numpy as np
from inputs import FigureStopped, frame, read_json
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.ticker import NullLocator
from style import C, canvas, finish, heading, points, save

STEM = "f12_reduction_sequence"


def describe():
    ops = sorted(read_json("reduction_operations"), key=lambda r: r["sequence"])
    stats = read_json("reduction_statistics")
    curve = frame("reduction_curve").sort_values("prefix")
    counts = Counter(o["operation"] for o in ops)
    expected = dict(prune_dead_end=230, contract_series=361, merge_parallel=19)
    remaining = 770 - np.r_[0, np.cumsum([o["operation"] != "merge_parallel" for o in ops])]
    if counts != expected or counts != stats["operations_by_type"] or not np.array_equal(remaining, curve.node_count):
        raise FigureStopped("Operation counts or node sequence disagree with retained head-prefix table")
    final = stats["final_node_status_counts"]
    if final["retained_protected"] != 45 or final["retained_unprotected_junction_degree_3_plus"] != 134:
        raise FigureStopped("Protected/junction stop counts differ")
    nodes, pipes = frame("exact_nodes"), frame("exact_pipes")
    degrees = Counter(pipes.from_parent_node_id.tolist() + pipes.to_parent_node_id.tolist())
    unprotected = nodes.loc[~nodes.is_protected, "parent_node_id"]
    if nodes.is_protected.sum() != 45 or len(unprotected) != 134 or any(degrees[node] < 3 for node in unprotected):
        raise FigureStopped("Retained graph does not verify the protected/junction stop counts")
    gate = read_json("reduction_gate")
    selected = [r["k"] for r in gate["per_rung"]]
    if curve.set_index("prefix").loc[selected, "node_count"].tolist() != [770, 561, 466, 370, 275, 179]:
        raise FigureStopped("Intermediate node counts differ")
    bound = read_json("hydraulic_summary")["parent_vs_exact_reduced"]["acceptance"]["threshold_m"]
    return ops, stats, curve, selected, bound, gate["tolerance_m"]


def build(out_dir):
    ops, stats, curve, selected, bound, tolerance = describe()
    fig = canvas(70)
    axes = fig.subplots(1, 2)
    fig.subplots_adjust(left=0.10, right=0.985, bottom=0.20, top=0.81, wspace=0.38)
    ax, bx = axes
    xy = np.c_[curve.prefix, curve.node_count]
    encodings = [
        ("prune_dead_end", C["navy"], "Dead-end prune (230)"),
        ("contract_series", C["blue"], "Series contraction (361)"),
        ("merge_parallel", C["coral"], "Parallel merge (19)"),
    ]
    colors = {key: color for key, color, _ in encodings}
    ax.add_collection(
        LineCollection(
            np.stack([xy[:-1], xy[1:]], axis=1),
            colors=[colors[o["operation"]] for o in ops],
            linestyles=["--" if o["operation"] == "contract_series" else "-" for o in ops],
            linewidths=1.2,
        )
    )
    parallel = [i + 1 for i, o in enumerate(ops) if o["operation"] == "merge_parallel"]
    ax.scatter(curve.iloc[parallel].prefix, curve.iloc[parallel].node_count, s=8, color=C["coral"], marker="s", zorder=3)
    circles = curve[curve.prefix.isin(selected)]
    ax.plot(circles.prefix, circles.node_count, ls="none", marker="o", ms=5, mfc="white", mec=C["navy"], zorder=4)
    for i, r in enumerate(circles.itertuples()):
        ax.annotate(str(r.node_count), (r.prefix, r.node_count), xytext=(4, 5 if i < 5 else 9), textcoords="offset points", fontsize=8)
    ax.set(xlim=(-20, 660), ylim=(140, 830), xlabel="Exact operations applied", ylabel="Nodes remaining")
    ax.set_xticks([0, 200, 400, 600])
    heading(ax, "a", "Reduction sequence")
    finish(ax)
    ax.text(0.03, 0.05, "179 = 45 protected + 134 junctions\nJunction degree ≥ 3", transform=ax.transAxes, fontsize=8)
    fig.legend(
        handles=[Line2D([], [], color=color, ls="--" if key == "contract_series" else "-", label=label) for key, color, label in encodings],
        loc="upper center",
        bbox_to_anchor=(0.52, 1),
        ncol=3,
        handlelength=1.3,
        columnspacing=0.7,
    )
    for column, color, ls, label in [
        ("max_head_error_state0_m", C["navy"], "-", "Demand state 0"),
        ("max_head_error_state114_m", C["blue"], "--", "Demand state 114"),
    ]:
        positive = curve[curve.prefix > 0]
        points(bx, positive, x="prefix", y=column, color=color, ls=ls, lw=0.7, label=label)
        s = positive[positive.prefix.isin(selected)]
        bx.plot(s.prefix, s[column], ls="none", marker="o", mfc="white", mec=color, ms=4)
    bx.axhline(bound, color=C["grey"], ls="--", lw=0.8)
    bx.axhline(tolerance, color=C["grey"], ls=":", lw=0.8)
    bx.text(0.02, 0.91, "Identity tolerance", transform=bx.transAxes, fontsize=8)
    bx.text(0.02, 0.43, "Numerical precision bound", transform=bx.transAxes, fontsize=8)
    bx.set(yscale="log", xlim=(-20, 660), ylim=(3e-20, 1e-8), xlabel="Exact operations applied", ylabel="Maximum head difference (m)")
    bx.set_xticks([0, 200, 400, 600])
    bx.set_yticks([1e-18, 1e-15, 1e-12, 1e-9], [r"$10^{-18}$", r"$10^{-15}$", r"$10^{-12}$", r"$10^{-9}$"], fontsize=10)
    bx.yaxis.set_minor_locator(NullLocator())
    bx.legend(loc="center right", bbox_to_anchor=(1, 0.68), fontsize=8, handlelength=1.3)
    heading(bx, "b", "Head agreement with Parent")
    finish(bx)
    fig._data_plot = dict(sequence=[segment.tolist() for segment in ax.collections[0].get_segments()])
    return save(fig, out_dir, STEM, "reduction_curve")
