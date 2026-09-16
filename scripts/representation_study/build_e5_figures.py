"""E5 figures, built only from artifacts already on disk.

No solver runs, no experiment re-runs, no writes outside
results/representation/e5_20260915/figures/. Style and export conventions
follow scripts/representation_study/build_execution_figures.py and
scripts/visual_reports/p4p_figure_style.py; surface is "paper", so each
figure exports PDF + SVG + 350-dpi PNG with a source table beside it and an
entry in figure_catalog.json.
"""
from __future__ import annotations

import json
import sys
from argparse import ArgumentParser
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for extra in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from visual_reports.p4p_figure_style import P4P, apply_p4p_style, export_figure, finish_axis  # noqa: E402

from representation_study.config import CONFIG  # noqa: E402
from representation_study.noise import sha256_of  # noqa: E402

E5 = ROOT / "results" / "representation" / "e5_20260915"
OUT = E5 / "figures"
TABLES = OUT / "tables"

RUNGS = [
    {"target": 770, "k": 0},
    {"target": 561, "k": 209},
    {"target": 466, "k": 312},
    {"target": 370, "k": 413},
    {"target": 275, "k": 512},
    {"target": 179, "k": 610},
]

GATE_THRESHOLD_M = 1e-9
FLOAT64_EPS = float(np.finfo(float).eps)

CATALOG: list[dict] = []


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def register(name: str, stem: Path, outputs: list[Path], table: Path, sources: list[Path],
             caption: str, claim_boundary: str, placement: str) -> None:
    CATALOG.append({
        "name": name,
        "surface": "paper",
        "status": "candidate, not journal-final",
        "suggested_placement": placement,
        "caption": caption,
        "claim_boundary": claim_boundary,
        "generator": rel(Path(__file__)),
        "generator_sha256": sha256_of(Path(__file__)),
        "predeclaration_sha256": CONFIG.predeclaration_sha256,
        "plotted_table": rel(table),
        "no_solver_runs": True,
        "manual_values_used": False,
        "no_retained_evidence_modifications": True,
        "outputs": {p.name: sha256_of(p) for p in outputs},
        "source_sha256": {rel(p): sha256_of(p) for p in sources},
    })


def mark_rungs(axis, xs: dict[int, float], ys: dict[int, float] | None = None, *, label_y: float | None = None) -> None:
    """Mark the six rungs on an axis keyed by k."""
    for rung in RUNGS:
        k = rung["k"]
        x = xs[k]
        if ys is not None:
            axis.plot([x], [ys[k]], marker="o", markersize=6, color=P4P["navy"], zorder=6,
                      markerfacecolor=P4P["white"], markeredgewidth=1.4)
        else:
            axis.axvline(x, color=P4P["grey_navy"], linewidth=0.7, linestyle=":", alpha=0.7, zorder=1)
        if label_y is not None:
            axis.annotate(f"k={k}", (x, label_y), textcoords="offset points", xytext=(0, 4),
                          ha="center", fontsize=7, color=P4P["grey_navy"])


# ---------------------------------------------------------------------------
# figure 1 - head error across all 611 prefixes
# ---------------------------------------------------------------------------


def figure_head_error(curve: pd.DataFrame, map_point: dict, sources: list[Path]) -> None:
    # Prefix 0 is the reference: its error is identically 0 and cannot be drawn
    # on a log axis. It is excluded from the plotted series and stated in the
    # caption, rather than being floored at an invented value.
    plotted = curve[curve.prefix > 0]

    table = TABLES / "head_error_curve.csv"
    curve[["prefix", "node_count", "edge_count",
           "max_head_error_state0_m", "max_head_error_state114_m"]].to_csv(table, index=False)

    apply_p4p_style("paper")
    fig, axis = plt.subplots(figsize=(7.4, 4.6))

    axis.plot(plotted.node_count, plotted.max_head_error_state0_m, color=P4P["blue"],
              linewidth=1.0, label="Exact reduction, state 0")
    axis.plot(plotted.node_count, plotted.max_head_error_state114_m, color=P4P["azure"],
              linewidth=1.0, label="Exact reduction, state 114")

    axis.scatter([map_point["num_nodes"]], [map_point["worst_state_max_abs_head_error_m"]],
                 marker="^", s=110, color=P4P["coral"], edgecolors=P4P["navy"], zorder=7,
                 label="map_reduced (approximate, off-staircase)")
    axis.annotate(f"map_reduced\n{map_point['num_nodes']} nodes, "
                  f"{map_point['worst_state_max_abs_head_error_m']:.3f} m",
                  (map_point["num_nodes"], map_point["worst_state_max_abs_head_error_m"]),
                  textcoords="offset points", xytext=(6, -26), fontsize=8, color=P4P["coral"])

    axis.axhline(GATE_THRESHOLD_M, color=P4P["navy"], linewidth=1.0, linestyle="--", zorder=2)
    axis.annotate("predeclared gate, 1e-9 m", (120, GATE_THRESHOLD_M), textcoords="offset points",
                  xytext=(0, 6), fontsize=8, color=P4P["navy"], ha="right")
    axis.axhline(FLOAT64_EPS, color=P4P["grey_navy"], linewidth=0.9, linestyle=":", zorder=2)
    axis.annotate("float64 epsilon", (120, FLOAT64_EPS), textcoords="offset points",
                  xytext=(0, 6), fontsize=8, color=P4P["grey_navy"], ha="right")

    rung_x = {r["k"]: r["target"] for r in RUNGS}
    rung_y = {int(row.prefix): float(row.max_head_error_state114_m)
              for row in curve.itertuples() if int(row.prefix) in rung_x}
    for rung in RUNGS[1:]:  # k=0 has zero error and is not on the log axis
        k = rung["k"]
        axis.plot([rung_x[k]], [rung_y[k]], marker="o", markersize=6, color=P4P["navy"],
                  markerfacecolor=P4P["white"], markeredgewidth=1.4, zorder=6)
        axis.annotate(f"k={k}", (rung_x[k], rung_y[k]), textcoords="offset points",
                      xytext=(0, 7), ha="center", fontsize=7, color=P4P["grey_navy"])

    axis.set_yscale("log")
    axis.set_xlim(790, 20)  # inverted: reduction proceeds left to right
    axis.set_ylim(1e-20, 10)
    axis.set_xlabel("Nodes retained (reduction proceeds left to right)")
    axis.set_ylabel("Max retained-node head error vs Parent (m, log)")
    axis.legend(loc="upper left", fontsize=8, framealpha=0.95)
    finish_axis(axis, surface="paper", grid_axis="y")

    axis.annotate("~17 orders of magnitude", xy=(60, 3e-1), xytext=(340, 1e-5),
                  fontsize=9, color=P4P["coral"], ha="center",
                  arrowprops={"arrowstyle": "->", "color": P4P["coral"], "linewidth": 1.1})
    axis.annotate("", xy=(340, 3e-18), xytext=(340, 4e-6),
                  arrowprops={"arrowstyle": "->", "color": P4P["coral"], "linewidth": 1.1})

    fig.suptitle("Exact reduction holds at every prefix; approximate reduction does not", fontsize=12)
    fig.text(0.01, -0.02,
             "SYNTHETIC. 611 exact prefixes, demand states 0 and 114. Prefix 0 is the\n"
             "reference (error identically zero, not plottable on a log axis). The\n"
             "map_reduced point is its worst-state maximum over comparison anchors,\n"
             "read from existing locked evidence and not recomputed.",
             fontsize=6.5, color=P4P["grey_navy"], va="top")

    stem = OUT / "efig01_head_error_staircase"
    outputs = export_figure(fig, stem, "paper", overwrite=True)
    plt.close(fig)
    register(
        "efig01_head_error_staircase", stem, outputs, table, sources,
        caption=(
            "Maximum retained-node head error against the 770-node Parent, across all 611 prefixes of the "
            "exact reduction sequence, at demand states 0 and 114, on a logarithmic axis. Every exact prefix "
            "lies at or below 3.47e-18 m, roughly nine orders of magnitude inside the predeclared 1e-9 m "
            "forward-map identity gate and about four orders below one ULP of the head values being compared. "
            "The approximate map_reduced arm (45 nodes) is plotted on the same axes as an off-staircase point "
            "at 0.382 m, about seventeen orders of magnitude higher; its value is the worst-state maximum over "
            "common comparison anchors, read from the existing locked hydraulic comparison and not recomputed "
            "here. The six declared localisation rungs are marked on the state-114 series. Prefix 0 is the "
            "reference and has identically zero error, so it is excluded from the logarithmic series rather "
            "than floored at an invented value. Synthetic single-leak study; 12 fixed sensors."
        ),
        claim_boundary=(
            "Supports exactness of the reduction path only. Says nothing about localisation performance, and "
            "the map_reduced point is existing E4-era evidence quoted for contrast, not an E5 measurement."
        ),
        placement="main",
    )


# ---------------------------------------------------------------------------
# figure 2 - structural staircase with the six rungs
# ---------------------------------------------------------------------------


def figure_structural(curve: pd.DataFrame, sources: list[Path]) -> None:
    table = TABLES / "structural_staircase.csv"
    curve[["prefix", "node_count", "edge_count"]].to_csv(table, index=False)

    apply_p4p_style("paper")
    fig, axis = plt.subplots(figsize=(7.4, 4.0))

    axis.step(curve.prefix, curve.node_count, where="post", color=P4P["blue"], linewidth=1.2, label="Nodes")
    axis.step(curve.prefix, curve.edge_count, where="post", color=P4P["grey_navy"], linewidth=1.2,
              linestyle="--", label="Edges")

    by_prefix = curve.set_index("prefix")
    for rung in RUNGS:
        k = rung["k"]
        n = int(by_prefix.loc[k, "node_count"])
        e = int(by_prefix.loc[k, "edge_count"])
        axis.plot([k], [n], marker="o", markersize=6, color=P4P["navy"],
                  markerfacecolor=P4P["white"], markeredgewidth=1.4, zorder=6)
        axis.annotate(f"k={k}\n{n}n / {e}e", (k, n), textcoords="offset points", xytext=(0, 9),
                      ha="center", fontsize=7, color=P4P["navy"])

    axis.axvspan(0, 209, color=P4P["pale_cyan"], alpha=0.55, zorder=0)
    axis.annotate("operations 1-209:\n209 consecutive dead-end prunes", (104, 300),
                  ha="center", fontsize=7.5, color=P4P["grey_navy"])

    axis.set_xlabel("Exact operation prefix k")
    axis.set_ylabel("Graph size")
    axis.set_xlim(-8, 640)
    axis.set_ylim(0, 980)
    axis.legend(loc="upper right", fontsize=8)
    finish_axis(axis, surface="paper", grid_axis="y")

    fig.suptitle("Exact reduction staircase, with the six E5 localisation rungs", fontsize=12)
    fig.text(0.01, -0.02,
             "SYNTHETIC. Counts derived from the retained 610-operation log; no solver runs.\n"
             "Overlaps dfig01_reduction_staircase from the 2026-09-12 brief; the addition\n"
             "here is the six rung positions. Use one or the other, not both.",
             fontsize=6.5, color=P4P["grey_navy"], va="top")

    stem = OUT / "efig02_structural_staircase"
    outputs = export_figure(fig, stem, "paper", overwrite=True)
    plt.close(fig)
    register(
        "efig02_structural_staircase", stem, outputs, table, sources,
        caption=(
            "Node and edge count against exact-operation prefix, for all 611 prefixes of the 610-operation "
            "reduction, with the six declared E5 localisation rungs marked and labelled by their prefix k and "
            "graph size. Node count falls 770 to 179 and edge count 869 to 259, both monotonically "
            "non-increasing. Operations 1-209 are 209 consecutive dead-end prunes (shaded), which is why the "
            "561-node rung is described as the end of the pure-prune block; thereafter the four exact "
            "operations interleave, with 50 maximal same-type runs across the log, so no later phase boundary "
            "exists to snapshot at. Counts come from the retained operation log with no re-run. This figure "
            "overlaps dfig01_reduction_staircase from the 2026-09-12 execution brief, which plots the same "
            "staircase with three checkpoints; the addition here is the six rung positions. Use one or the "
            "other in a given document, not both."
        ),
        claim_boundary=(
            "Structural only. Carries no hydraulic or localisation claim. Near-duplicate of an existing "
            "figure in a locked evidence package, which could not be extended in place."
        ),
        placement="supplementary",
    )


# ---------------------------------------------------------------------------
# figure 3 - speed vs accuracy
# ---------------------------------------------------------------------------


def figure_speed_accuracy(
    linear_summary: dict, sources: list[Path], *, reproduces_e3: bool = False
) -> None:
    rows = sorted(linear_summary["rungs"], key=lambda r: r["n_nodes"])
    frame = pd.DataFrame([{
        "k": r["k"], "n_nodes": r["n_nodes"],
        "linear_pipeline_seconds_sequential": r["timing_seconds"]["total"],
        "location_equivalence_top1_macro": r["location_equivalence_top1_macro"],
        "top3_recall": r["top3_recall"],
    } for r in rows])
    table = TABLES / "speed_vs_accuracy.csv"
    frame.to_csv(table, index=False)

    apply_p4p_style("paper")
    fig, axis = plt.subplots(figsize=(7.0, 4.2))
    right = axis.twinx()

    axis.plot(frame.n_nodes, frame.linear_pipeline_seconds_sequential, marker="o", color=P4P["blue"],
              linewidth=1.6, label="Linear pipeline wall-clock (sequential)")
    axis.set_yscale("log")
    axis.set_xlabel("Nodes retained")
    axis.set_ylabel("Linear pipeline wall-clock (s, log)", color=P4P["blue"])
    axis.tick_params(axis="y", labelcolor=P4P["blue"])

    right.plot(frame.n_nodes, frame.location_equivalence_top1_macro, marker="s", color=P4P["coral"],
               linewidth=1.6, linestyle="--", label="Top-1 macro accuracy")
    right.set_ylabel("Top-1 macro accuracy", color=P4P["coral"])
    right.tick_params(axis="y", labelcolor=P4P["coral"])
    right.set_ylim(0, 1)
    right.spines["top"].set_visible(False)

    for _, row in frame.iterrows():
        axis.annotate(f"{row.linear_pipeline_seconds_sequential:.1f}s",
                      (row.n_nodes, row.linear_pipeline_seconds_sequential),
                      textcoords="offset points", xytext=(0, 8), ha="center", fontsize=7,
                      color=P4P["blue"])
    right.annotate(f"flat at {frame.location_equivalence_top1_macro.iloc[0]:.5f}",
                   (frame.n_nodes.iloc[len(frame) // 2], frame.location_equivalence_top1_macro.iloc[0]),
                   textcoords="offset points", xytext=(0, -16), ha="center", fontsize=8,
                   color=P4P["coral"])

    handles = axis.get_lines() + right.get_lines()
    axis.legend(handles, [h.get_label() for h in handles], loc="lower right", fontsize=8, framealpha=0.95)
    finish_axis(axis, surface="paper", grid_axis="y")

    parent = frame.loc[frame.n_nodes.idxmax()]
    exact = frame.loc[frame.n_nodes.idxmin()]
    speedup = (
        parent.linear_pipeline_seconds_sequential
        / exact.linear_pipeline_seconds_sequential
    )
    accuracy = float(frame.location_equivalence_top1_macro.iloc[0])
    fig.suptitle(
        f"Reduction buys {speedup:.0f}x on cost and changes no answer", fontsize=12
    )
    fig.text(0.01, -0.02,
             "SYNTHETIC. Sequential linear timings only; nonlinear per-trial times are excluded\n"
             "because the larger rungs were measured under 24-way concurrency. Accuracy is\n"
             "pooled over four magnitudes and six noise levels.",
             fontsize=6.5, color=P4P["grey_navy"], va="top")

    stem = OUT / "efig03_speed_vs_accuracy"
    outputs = export_figure(fig, stem, "paper", overwrite=True)
    plt.close(fig)
    register(
        "efig03_speed_vs_accuracy", stem, outputs, table, sources,
        caption=(
            "Cost against accuracy for the linear nearest-signature estimator across the six exact-reduction "
            "rungs. Left axis, logarithmic: wall-clock for the complete linear pipeline at that network size "
            "(sensitivity-matrix build, clean-truth generation and 1,728 scored trials), falling from "
            f"{parent.linear_pipeline_seconds_sequential:.1f} s at 770 nodes to "
            f"{exact.linear_pipeline_seconds_sequential:.1f} s at 179 nodes, a factor of {speedup:.1f}. "
            f"Right axis: Top-1 macro accuracy, identical at {accuracy:.8f} at every rung; the six rungs "
            "also agree trial-for-trial, 1,728 of 1,728 identical "
            "predicted locations. Only sequential timings are plotted; the nonlinear spot-check per-trial "
            "times are excluded because the larger rungs were measured under 24-way concurrency and are not "
            "per-network runtimes. Synthetic single-leak study; 12 fixed sensors, nine candidate locations, "
            "grid pooled over four magnitudes and six noise levels."
        ),
        claim_boundary=(
            (
                "The k=610 retained 0.1 mm cell reproduces the published E3 linear arm; the pooled accuracy "
                "shown here spans all four magnitudes and six noise levels and should not be substituted for "
                "that retained-cell value. "
            )
            if reproduces_e3
            else (
                "The accuracy level is conditional on this grid and on E5's own noise realisation, which "
                "differs from the retained Phase-8 bank used by E2/E3/E4; it must not be differenced against "
                "those arms. "
            )
        )
        + "The timing is a pipeline-cost ratio, not a controlled single-solve benchmark.",
        placement="main",
    )


# ---------------------------------------------------------------------------
# figure 4 - nonlinear tractability
# ---------------------------------------------------------------------------


def figure_nonlinear(nonlinear_rows: dict[int, list[dict]], sources: list[Path]) -> None:
    records = []
    for rung in RUNGS:
        k = rung["k"]
        rows = nonlinear_rows[k]
        completed = [r for r in rows if r.get("status") == "completed"]
        timed_out = [r for r in rows if str(r.get("status", "")).startswith("retained_failure")]
        records.append({
            "k": k,
            "n_nodes": rung["target"],
            "trials_declared": len(rows),
            "trials_completed": len(completed),
            "trials_timed_out": len(timed_out),
            "mean_evals_completed": float(np.mean([r["n_hydraulic_evaluations"] for r in completed])) if completed else np.nan,
            "mean_evals_reached_timed_out": (
                float(
                    np.mean(
                        [r["n_hydraulic_evaluations_reached"] for r in timed_out]
                    )
                )
                if timed_out
                else np.nan
            ),
        })
    frame = pd.DataFrame(records).sort_values("n_nodes").reset_index(drop=True)
    table = TABLES / "nonlinear_tractability.csv"
    frame.to_csv(table, index=False)

    apply_p4p_style("paper")
    fig, axis = plt.subplots(figsize=(8.2, 4.5))

    x = np.arange(len(frame))
    axis.bar(x, frame.trials_completed, color=P4P["blue"], label="Completed", zorder=3)
    axis.bar(x, frame.trials_timed_out, bottom=frame.trials_completed, color=P4P["coral"],
             label="Timed out at 45 min (retained in denominator)", zorder=3)

    for i, row in frame.iterrows():
        if row.trials_completed:
            axis.annotate(f"{int(row.trials_completed)}", (i, row.trials_completed / 2),
                          ha="center", va="center", fontsize=11, color=P4P["white"], zorder=5)
        if row.trials_timed_out:
            axis.annotate(f"{int(row.trials_timed_out)}",
                          (i, row.trials_completed + row.trials_timed_out / 2), ha="center",
                          va="center", fontsize=11, color=P4P["white"], zorder=5)
        parts = []
        if row.trials_completed:
            parts.append(f"done {row.mean_evals_completed:.0f}")
        if row.trials_timed_out:
            parts.append(f"reached {row.mean_evals_reached_timed_out:.0f}")
        axis.annotate("mean evals\n" + "\n".join(parts), (i, 9.25), ha="center", va="bottom",
                      fontsize=6.5, color=P4P["grey_navy"], linespacing=1.35)

    axis.set_xticks(x)
    axis.set_xticklabels([f"{int(r.n_nodes)} nodes\nk={int(r.k)}" for _, r in frame.iterrows()], fontsize=8)
    axis.set_ylabel("Trials (9 declared per rung)")
    axis.set_ylim(0, 12.2)
    axis.set_yticks(range(0, 10, 2))
    axis.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, fontsize=8, frameon=False)
    finish_axis(axis, surface="paper", grid_axis="y")

    fig.suptitle("Nonlinear one-sparse search stops being tractable before Parent scale", fontsize=12)
    fig.text(0.01, -0.06,
             "SYNTHETIC. Noiseless, 9 locations x magnitude 0.10 x state 114, under a declared\n"
             "45-minute per-trial cap. Timed-out trials are retained, never retried or substituted.\n"
             "Every trial that returned a prediction recovered the true location.",
             fontsize=6.5, color=P4P["grey_navy"], va="top")

    stem = OUT / "efig04_nonlinear_tractability"
    outputs = export_figure(fig, stem, "paper", overwrite=True)
    plt.close(fig)
    register(
        "efig04_nonlinear_tractability", stem, outputs, table, sources,
        caption=(
            "Completion of the declared nonlinear one-sparse spot-check across the six exact-reduction rungs: "
            "nine noiseless trials per rung (9 locations, magnitude 0.10, demand state 114) under a declared "
            "45-minute per-trial wall-clock cap. All nine complete at 179 and 275 and 370 nodes, eight of nine "
            "at 466, three of nine at 561, and none of nine at the 770-node Parent, where every trial hit the "
            "cap. Timed-out trials are retained in the denominator with the evaluation count they reached and "
            "were never retried, tolerance-relaxed or substituted. Mean hydraulic evaluations are annotated: "
            "170 for a completed 179-node trial against 238 reached by a capped Parent-scale trial, so the "
            "Parent trials were still searching, not merely slower per evaluation. Every trial that returned a "
            "prediction recovered the true location."
        ),
        claim_boundary=(
            "Bounds tractability under the 45-minute budget actually tested; it is not a claim that the search "
            "fails to converge in principle. Trial counts are the result; per-trial durations are not plotted "
            "because the larger rungs ran under concurrency."
        ),
        placement="main",
    )


# ---------------------------------------------------------------------------
# figure 5 - forward-solve runtime vs node count
# ---------------------------------------------------------------------------


def figure_runtime(curve: pd.DataFrame, sources: list[Path]) -> None:
    table = TABLES / "forward_solve_runtime.csv"
    curve[["prefix", "node_count", "runtime_seconds_state0", "runtime_seconds_state114"]].to_csv(table, index=False)

    apply_p4p_style("paper")
    fig, axis = plt.subplots(figsize=(7.0, 4.2))

    axis.scatter(curve.node_count, curve.runtime_seconds_state0, s=8, color=P4P["blue"], alpha=0.55,
                 edgecolors="none", label="State 0")
    axis.scatter(curve.node_count, curve.runtime_seconds_state114, s=8, color=P4P["azure"], alpha=0.55,
                 edgecolors="none", label="State 114")

    for rung in RUNGS:
        axis.axvline(rung["target"], color=P4P["grey_navy"], linewidth=0.7, linestyle=":", alpha=0.75, zorder=1)
    axis.annotate("rungs", (RUNGS[1]["target"], 2.18), fontsize=7, color=P4P["grey_navy"], ha="center")

    axis.set_xlabel("Nodes retained")
    axis.set_ylabel("Forward-solve wall-clock (s)")
    axis.set_xlim(150, 800)
    axis.legend(loc="upper left", fontsize=8)
    finish_axis(axis, surface="paper", grid_axis="y")

    fig.suptitle("Forward-solve cost against network size, all 611 prefixes", fontsize=12)
    fig.text(0.01, -0.02,
             "SYNTHETIC. One baseline (no-leak) solve per prefix per state at operational\n"
             "tolerance (1e-6 / 1e-12). Measured with one other CPU-bound process running\n"
             "on a 28-core machine, so indicative rather than benchmark timings.",
             fontsize=6.5, color=P4P["grey_navy"], va="top")

    stem = OUT / "efig05_forward_solve_runtime"
    outputs = export_figure(fig, stem, "paper", overwrite=True)
    plt.close(fig)
    register(
        "efig05_forward_solve_runtime", stem, outputs, table, sources,
        caption=(
            "Wall-clock for a single baseline (no-leak) forward solve at operational tolerance, for every one "
            "of the 611 exact-reduction prefixes, at demand states 0 and 114, against retained node count. "
            "Cost rises with network size from about 0.015 s at 179 nodes to about 2.0 s at 770 nodes, with "
            "the two states essentially indistinguishable (means 0.491 s and 0.490 s). The rise is not smooth: "
            "two step discontinuities are visible, near 325 and near 525 nodes, where cost jumps abruptly "
            "rather than following the local trend. These steps are reported as observed and are not "
            "explained here; they plausibly reflect a change in the solver's iteration count on a stiffer "
            "graph, but that was not investigated. The six declared rung positions are marked. Scatter within "
            "a node count reflects ordinary timing variation and the fact that several prefixes share a node "
            "count, since a parallel merge removes edges but no node. Measured with one other CPU-bound "
            "process running on a 28-core machine, so these are indicative rather than controlled benchmark "
            "timings."
        ),
        claim_boundary=(
            "Indicative timings from a machine that was not otherwise idle. Single-solve cost only; it does "
            "not describe estimator cost, which is dominated by the number of solves an estimator needs."
        ),
        placement="supplementary",
    )


def write_catalog(evidence_root: Path) -> None:
    catalog = {
        "figures": CATALOG,
        "surface": "paper",
        "exports": "PDF + SVG + 350-dpi PNG per figure, with the plotted table beside it",
        "publication_limit": "Candidate assets for the E5 write-up; not journal-final and not new pre-registered claims.",
        "provenance": {
            "evidence_root": rel(evidence_root),
            "execution_record": "docs/E5_CLOSEOUT.md",
            "interpretation_note": "docs/E5_INTERPRETATION_NOTE.md",
            "predeclaration_sha256": CONFIG.predeclaration_sha256,
            "no_solver_runs": True,
            "no_retained_evidence_modifications": True,
        },
    }
    (OUT / "figure_catalog.json").write_text(
        json.dumps(catalog, indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def main() -> None:
    global E5, OUT, TABLES
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--linear-only", action="store_true")
    parser.add_argument("--evidence-root", type=Path, default=E5)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--reproduces-e3", action="store_true")
    args = parser.parse_args()

    E5 = args.evidence_root.resolve()
    OUT = (args.output_dir or (E5 / "figures")).resolve()
    TABLES = OUT / "tables"
    CATALOG.clear()
    OUT.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)

    curve_path = E5 / "1G_continuous_curve" / "prefix_curve.csv"
    map_path = E5 / "1G_continuous_curve" / "map_reduced_point.json"
    linear_path = E5 / "1F_linear" / "1F_linear_summary.json"
    if args.linear_only:
        linear_summary = json.loads(linear_path.read_text(encoding="utf-8"))
        figure_speed_accuracy(
            linear_summary, [linear_path], reproduces_e3=args.reproduces_e3
        )
        write_catalog(E5)
        for entry in CATALOG:
            print(f"wrote {entry['name']}: {', '.join(sorted(entry['outputs']))}")
        return

    nonlinear_paths = {r["k"]: E5 / "1F_nonlinear" / f"k{r['k']}_trials.jsonl" for r in RUNGS}

    curve = pd.read_csv(curve_path)
    map_point = json.loads(map_path.read_text(encoding="utf-8"))
    linear_summary = json.loads(linear_path.read_text(encoding="utf-8"))
    nonlinear_rows = {
        k: [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        for k, path in nonlinear_paths.items()
    }

    figure_head_error(curve, map_point, [curve_path, map_path])
    figure_structural(curve, [curve_path])
    figure_speed_accuracy(linear_summary, [linear_path])
    figure_nonlinear(nonlinear_rows, list(nonlinear_paths.values()))
    figure_runtime(curve, [curve_path])

    write_catalog(E5)
    for entry in CATALOG:
        print(f"wrote {entry['name']}: {', '.join(sorted(entry['outputs']))}")


if __name__ == "__main__":
    main()
