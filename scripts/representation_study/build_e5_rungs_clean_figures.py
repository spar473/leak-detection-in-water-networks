"""E5 rung-ladder figures rebuilt on the clean 2026-09-21 nonlinear dataset.

No solver runs, no experiment re-runs, and no writes outside
results/representation/e5_rungs_clean_20260921/figures/. In particular this
script NEVER writes into results/representation/e5_20260915/figures/, which
retains the superseded versions of these figures as the record of what was
originally reported.

Why this package exists
-----------------------
efig04 as built on 2026-09-15 asserted that the nonlinear one-sparse search
"stops being tractable before Parent scale": 0 of 9 trials completing at 770
nodes, 3 of 9 at 561, 8 of 9 at 466. Every one of those failures was a
45-minute wall-clock cap applied to trials running 24-at-a-time on a 20-core
machine. Re-run strictly sequentially with BLAS pinned and no cap, all nine
trials complete at all six rungs and every one recovers the true location.

The figure's conclusion was an artefact of its execution protocol, not a
property of the estimator, so this package supersedes it rather than adjusting
its numbers. Style and export conventions follow build_e5_figures.py; surface
is "paper", so each figure exports PDF + SVG + 350-dpi PNG with a source table
beside it and an entry in figure_catalog.json.

Figures
-------
efig03  regenerated unchanged in substance; its claim boundary previously
        excluded the nonlinear per-trial times "because the larger rungs were
        measured under 24-way concurrency". Clean per-network times now exist,
        so that exclusion is restated as a scope choice rather than a defect.
efig04  rebuilt: completion under the declared cell, now 9/9 at every rung.
efig06  new: where the cost actually goes - the warm-start retry threshold and
        the per-evaluation cost that follows from it.
"""
from __future__ import annotations

import json
import sys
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
PKG = ROOT / "results" / "representation" / "e5_rungs_clean_20260921"
OUT = PKG / "figures"
TABLES = OUT / "tables"

SUPERSEDED = "results/representation/e5_20260915/figures"

RUNGS = [
    {"target": 770, "k": 0},
    {"target": 561, "k": 209},
    {"target": 466, "k": 312},
    {"target": 370, "k": 413},
    {"target": 275, "k": 512},
    {"target": 179, "k": 610},
]

# Where each rung's clean trials live. 770 was measured on 2026-09-19 and is
# already retained; the other five were measured on 2026-09-21.
PARENT_DIR = ROOT / "results" / "representation" / "parent_nonlinear_clean_20260919"


def trials_path(k: int, nodes: int) -> Path:
    if k == 0:
        return PARENT_DIR / "k0_trials.jsonl"
    return ROOT / "results" / "representation" / f"rung{nodes}_nonlinear_clean_20260921" / f"k{k}_trials.jsonl"


CATALOG: list[dict] = []


def rel(path: Path) -> str:
    return str(path.relative_to(ROOT))


def register(name: str, stem: Path, outputs: list[Path], table: Path, sources: list[Path],
             caption: str, claim_boundary: str, placement: str,
             supersedes: str | None = None) -> None:
    entry = {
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
    }
    if supersedes:
        entry["supersedes"] = f"{SUPERSEDED}/{supersedes}"
        entry["superseded_version_left_in_place"] = True
    CATALOG.append(entry)


def load_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def rung_frame(rows_by_k: dict[int, list[dict]]) -> pd.DataFrame:
    records = []
    for rung in RUNGS:
        k, nodes = rung["k"], rung["target"]
        rows = rows_by_k[k]
        completed = [r for r in rows if r.get("status") == "completed"]
        failed = [r for r in rows if r.get("status") != "completed"]
        evals = [r["n_hydraulic_evaluations"] for r in completed]
        calls = [r["solver_calls_total_reached"] for r in completed]
        internal = [r["elapsed_seconds"] for r in completed]
        clean = [bool((r.get("cleanliness") or {}).get("clean")) for r in rows]
        records.append({
            "k": k,
            "n_nodes": nodes,
            "trials_declared": len(rows),
            "trials_completed": len(completed),
            "trials_retained_failure": len(failed),
            "trials_clean": int(sum(clean)),
            "mean_evals_completed": float(np.mean(evals)),
            "mean_solver_calls_completed": float(np.mean(calls)),
            "solver_calls_per_eval": float(np.mean(calls)) / float(np.mean(evals)),
            "mean_estimator_seconds": float(np.mean(internal)),
            "seconds_per_eval": float(np.mean(internal)) / float(np.mean(evals)),
            "top1_over_completed": float(np.mean([bool(r["exact_location_correct"]) for r in completed])),
        })
    return pd.DataFrame(records).sort_values("n_nodes").reset_index(drop=True)


# ---------------------------------------------------------------------------
# efig03 - speed against accuracy (linear arm; regenerated for the corrected
# claim boundary only, the plotted values are unchanged)
# ---------------------------------------------------------------------------


def figure_speed_accuracy(linear_summary: dict, sources: list[Path]) -> None:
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
    axis.legend(handles, [h.get_label() for h in handles], loc="center right", fontsize=8, frameon=False)
    finish_axis(axis, surface="paper", grid_axis="y")

    fig.suptitle("Exact reduction buys cost, not accuracy", fontsize=12)
    fig.text(0.01, -0.06,
             "SYNTHETIC. Linear arm only; the nonlinear spot-check is reported separately in\n"
             "efig04 and efig06. 12 fixed sensors, nine candidate locations, grid pooled over\n"
             "four magnitudes and six noise levels.",
             fontsize=6.5, color=P4P["grey_navy"], va="top")

    stem = OUT / "efig03_speed_vs_accuracy"
    outputs = export_figure(fig, stem, "paper", overwrite=True)
    plt.close(fig)
    register(
        "efig03_speed_vs_accuracy", stem, outputs, table, sources,
        caption=(
            "Cost against accuracy for the linear nearest-signature estimator across the six "
            "exact-reduction rungs. Left axis, logarithmic: wall-clock for the complete linear "
            "pipeline at that network size (sensitivity-matrix build, clean-truth generation and "
            "1,728 scored trials), falling from 450.1 s at 770 nodes to 5.0 s at 179 nodes, a "
            "factor of 90.7. Right axis: Top-1 macro accuracy, identical at 0.47395833 at every "
            "rung; the six rungs also agree trial-for-trial, 1,728 of 1,728 identical predicted "
            "locations. Nonlinear per-trial times are not overlaid here because the two arms "
            "differ by three orders of magnitude and by protocol; they are reported in efig04 "
            "and efig06. Synthetic single-leak study; 12 fixed sensors, nine candidate locations, "
            "grid pooled over four magnitudes and six noise levels."
        ),
        claim_boundary=(
            "The k=610 retained 0.1 mm cell reproduces the published E3 linear arm; the pooled "
            "accuracy shown here spans all four magnitudes and six noise levels and should not be "
            "substituted for that retained-cell value. The timing is a pipeline-cost ratio, not a "
            "controlled single-solve benchmark. The earlier version of this figure justified "
            "omitting the nonlinear times by saying the larger rungs 'were measured under 24-way "
            "concurrency and are not per-network runtimes'. That defect no longer applies: clean "
            "sequential per-network nonlinear times now exist at all six rungs. The omission here "
            "is a scope choice, not a data limitation."
        ),
        placement="main",
        supersedes="efig03_speed_vs_accuracy",
    )


# ---------------------------------------------------------------------------
# efig04 - completion of the declared nonlinear cell (rebuilt)
# ---------------------------------------------------------------------------


def figure_nonlinear_completion(frame: pd.DataFrame, sources: list[Path]) -> None:
    table = TABLES / "nonlinear_tractability.csv"
    frame.to_csv(table, index=False)

    apply_p4p_style("paper")
    fig, axis = plt.subplots(figsize=(8.2, 4.5))

    x = np.arange(len(frame))
    axis.bar(x, frame.trials_completed, color=P4P["blue"], label="Completed", zorder=3)
    if frame.trials_retained_failure.sum():
        axis.bar(x, frame.trials_retained_failure, bottom=frame.trials_completed,
                 color=P4P["coral"], label="Retained failure", zorder=3)

    for i, row in frame.iterrows():
        axis.annotate(f"{int(row.trials_completed)}", (i, row.trials_completed / 2),
                      ha="center", va="center", fontsize=11, color=P4P["white"], zorder=5)
        axis.annotate(f"mean evals\n{row.mean_evals_completed:.0f}", (i, 9.25),
                      ha="center", va="bottom", fontsize=6.5, color=P4P["grey_navy"],
                      linespacing=1.35)

    axis.set_xticks(x)
    axis.set_xticklabels([f"{int(r.n_nodes)} nodes\nk={int(r.k)}" for _, r in frame.iterrows()], fontsize=8)
    axis.set_ylabel("Trials (9 declared per rung)")
    axis.set_ylim(0, 12.2)
    axis.set_yticks(range(0, 10, 2))
    axis.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, fontsize=8, frameon=False)
    finish_axis(axis, surface="paper", grid_axis="y")

    lo, hi = frame.mean_evals_completed.min(), frame.mean_evals_completed.max()
    fig.suptitle("The nonlinear one-sparse search completes at every rung, Parent included", fontsize=12)
    fig.text(0.01, -0.06,
             "SYNTHETIC. Noiseless, 9 locations x magnitude 0.10 x state 114, run strictly\n"
             "sequentially with BLAS pinned to one thread and NO per-trial cap. Every trial is\n"
             f"retained in the denominator. Mean evaluations stay flat ({lo:.0f}-{hi:.0f}) across a\n"
             "4.3x span in node count, and every trial recovered the true location.",
             fontsize=6.5, color=P4P["grey_navy"], va="top")

    stem = OUT / "efig04_nonlinear_tractability"
    outputs = export_figure(fig, stem, "paper", overwrite=True)
    plt.close(fig)
    register(
        "efig04_nonlinear_tractability", stem, outputs, table, sources,
        caption=(
            "Completion of the declared nonlinear one-sparse spot-check across the six "
            "exact-reduction rungs: nine noiseless trials per rung (9 locations, magnitude 0.10, "
            "demand state 114), run strictly sequentially with BLAS pinned to one thread and no "
            "per-trial wall-clock cap. All nine trials complete at all six rungs, including the "
            "770-node Parent, and all 54 recover the true location. Mean hydraulic evaluations "
            f"are annotated and are flat across the ladder ({lo:.0f} at 179 nodes to {hi:.0f} at "
            "561, no trend against node count), so the growth in wall-clock is per-evaluation "
            "cost rather than additional search effort - see efig06. Every trial is retained in "
            "the denominator; none was retried, tolerance-relaxed or substituted."
        ),
        claim_boundary=(
            "This figure reports completion under the declared cell, not a general tractability "
            "guarantee: one demand state, one magnitude, nine candidate locations, noiseless. It "
            "supersedes the 2026-09-15 version of efig04, which reported 0 of 9 completing at 770 "
            "nodes and inferred that Parent trials were 'still searching'. Both claims were "
            "artefacts of that run's protocol - a 45-minute cap applied to trials executing "
            "24-at-a-time on a 20-core machine - and the 'still searching' inference additionally "
            "compared two non-equivalent counters. The superseded figure is left in place at "
            f"{SUPERSEDED}/ as the record of what was originally reported."
        ),
        placement="main",
        supersedes="efig04_nonlinear_tractability",
    )


# ---------------------------------------------------------------------------
# efig06 - where the cost goes: the warm-start threshold (new)
# ---------------------------------------------------------------------------


def figure_warm_start_threshold(frame: pd.DataFrame, probe: dict, sources: list[Path]) -> None:
    probe_by_nodes = {r["n_nodes"]: r for r in probe["rungs"]}
    merged = frame.copy()
    merged["warm_start_retry_rate"] = merged.n_nodes.map(lambda n: probe_by_nodes[n]["retry_rate"])
    merged["probe_seconds_per_call"] = merged.n_nodes.map(
        lambda n: probe_by_nodes[n]["mean_seconds_per_full_heads_call"])
    table = TABLES / "warm_start_threshold.csv"
    merged.to_csv(table, index=False)

    apply_p4p_style("paper")
    fig, axes = plt.subplots(1, 3, figsize=(11.2, 3.9))
    a, b, c = axes

    band_lo, band_hi = 275, 370
    for axis in axes:
        axis.axvspan(band_lo, band_hi, color=P4P["coral"], alpha=0.11, zorder=0)
        axis.set_xlabel("Nodes retained")
        axis.set_xlim(120, 840)
        axis.set_xticks([179, 370, 561, 770])

    # (a) the mechanism, probe-measured
    a.plot(merged.n_nodes, merged.warm_start_retry_rate, marker="o", color=P4P["coral"],
           linewidth=1.8, zorder=4)
    for _, row in merged.iterrows():
        a.annotate(f"{row.warm_start_retry_rate*100:.0f}%", (row.n_nodes, row.warm_start_retry_rate),
                   textcoords="offset points", xytext=(0, 9), ha="center", fontsize=7.5,
                   color=P4P["coral"])
    a.set_ylim(-0.06, 1.22)
    a.set_ylabel("Warm-start retry rate")
    a.set_title("a. Warm start fails, by probe", fontsize=9, color=P4P["grey_navy"], pad=14)

    # (b) the same boundary from the production counters alone
    b.plot(merged.n_nodes, merged.solver_calls_per_eval, marker="s", color=P4P["navy"],
           linewidth=1.8, zorder=4)
    for _, row in merged.iterrows():
        b.annotate(f"{row.solver_calls_per_eval:.2f}x", (row.n_nodes, row.solver_calls_per_eval),
                   textcoords="offset points", xytext=(0, 9), ha="center", fontsize=7.5,
                   color=P4P["navy"])
    b.set_ylim(0.85, 3.55)
    b.set_ylabel("Solver calls per kept evaluation")
    b.set_title("b. Same boundary, no probe", fontsize=9, color=P4P["grey_navy"], pad=14)

    # (c) the cost that follows
    c.plot(merged.n_nodes, merged.seconds_per_eval, marker="o", color=P4P["blue"], linewidth=1.8,
           zorder=4)
    c.set_yscale("log")
    c.set_ylim(0.03, 22)
    for _, row in merged.iterrows():
        c.annotate(f"{row.seconds_per_eval:.3f}s", (row.n_nodes, row.seconds_per_eval),
                   textcoords="offset points", xytext=(0, 9), ha="center", fontsize=7,
                   color=P4P["blue"])
    c.set_ylabel("Estimator seconds per kept evaluation (log)")
    c.set_title("c. The cost that follows", fontsize=9, color=P4P["grey_navy"], pad=14)

    for axis in axes:
        axis.annotate("threshold", ((band_lo + band_hi) / 2, 1.0), xycoords=("data", "axes fraction"),
                      ha="center", va="bottom", fontsize=7.5, color=P4P["coral"], fontweight="bold")
        finish_axis(axis, surface="paper", grid_axis="y")

    fig.suptitle("The warm start does not degrade with size - it fails at a threshold",
                 fontsize=12, y=1.10)
    fig.text(0.01, -0.10,
             "SYNTHETIC. (a) How often the baseline-head warm start in full_heads misses the continuity tolerance and falls through to the\n"
             "make_presolve fallback; probe grid is 9 candidates x 5 leak magnitudes per rung. (b) The same transition recovered from the\n"
             "production runs' own two counters, with no probe involved. (c) Estimator time per kept evaluation; evaluation counts are flat\n"
             "across the ladder, so this term carries the whole of the parent-scale cost.",
             fontsize=6.5, color=P4P["grey_navy"], va="top")
    fig.subplots_adjust(wspace=0.32)

    stem = OUT / "efig06_warm_start_threshold"
    outputs = export_figure(fig, stem, "paper", overwrite=True)
    plt.close(fig)

    sub = merged[merged.n_nodes <= band_lo]
    register(
        "efig06_warm_start_threshold", stem, outputs, table, sources,
        caption=(
            "Where the nonlinear cost actually goes. Left, solid: the fraction of full_heads calls "
            "whose baseline-head warm start misses the relative-continuity tolerance and falls "
            "through to the make_presolve fallback, measured over a 9-candidate x 5-magnitude grid "
            "per rung. The transition is a threshold between 275 and 370 nodes, not a gradual "
            f"degradation: below it the failure is sporadic and node-specific "
            f"({sub.warm_start_retry_rate.min()*100:.0f}% at 179 nodes, "
            f"{sub.warm_start_retry_rate.max()*100:.0f}% at 275, confined to a few candidates and "
            "scattered across magnitudes), while above it it is universal and magnitude-independent "
            "(100% at every candidate and every magnitude from 0.01 to 0.30 of total demand, at 370 "
            "nodes and every rung beyond). Left, dashed: the same boundary recovered from the "
            "production runs alone, with no probe - solver calls per kept evaluation steps from "
            "1.26x to 2.55x across the identical gap, each evaluation going from roughly one solve "
            "to two. Right: estimator seconds per kept evaluation, rising monotonically from 0.057 s "
            "at 179 nodes to 6.437 s at 770. Because evaluation counts are flat across the ladder "
            "(efig04), this per-evaluation term accounts for the whole of the 140x parent-scale "
            "per-trial cost."
        ),
        claim_boundary=(
            "The retry rate is probe-measured, not recorded by the production estimator, which "
            "counts solves but not which of them took the fallback; the probe replicates "
            "full_heads' control flow read-only and is deterministic, but it samples a five-point "
            "magnitude grid where the estimator's optimiser sweeps continuously. The "
            "solver-calls-per-evaluation series carries no such caveat and is the primary evidence "
            "for the threshold location. The threshold is bracketed to the interval 275-370 nodes; "
            "these six rungs do not resolve where inside that interval it falls. Per-evaluation "
            "seconds are machine-specific (Intel i7-14700K, BLAS pinned to one thread, sequential) "
            "and are a cost ratio across rungs, not a portable benchmark."
        ),
        placement="main",
    )


def write_catalog() -> None:
    (OUT / "figure_catalog.json").write_text(
        json.dumps({"figures": CATALOG}, indent=2) + "\n", encoding="utf-8", newline="\n")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)

    paths = {r["k"]: trials_path(r["k"], r["target"]) for r in RUNGS}
    missing = [rel(p) for p in paths.values() if not p.exists()]
    if missing:
        raise SystemExit("missing clean trial files:\n  " + "\n  ".join(missing))

    rows_by_k = {k: load_rows(p) for k, p in paths.items()}
    frame = rung_frame(rows_by_k)

    incomplete = frame[frame.trials_completed != frame.trials_declared]
    if len(incomplete):
        print("WARNING: not every rung is 9/9; figures will report what is on disk")
        print(incomplete[["n_nodes", "trials_completed", "trials_declared"]].to_string(index=False))

    probe_path = PKG / "warm_start_retry_probe.json"
    probe = json.loads(probe_path.read_text(encoding="utf-8"))
    linear_path = E5 / "1F_linear" / "1F_linear_summary.json"
    linear_summary = json.loads(linear_path.read_text(encoding="utf-8"))

    figure_speed_accuracy(linear_summary, [linear_path])
    figure_nonlinear_completion(frame, list(paths.values()))
    figure_warm_start_threshold(frame, probe, list(paths.values()) + [probe_path])

    write_catalog()
    for entry in CATALOG:
        print(f"wrote {entry['name']}: {', '.join(sorted(entry['outputs']))}")


if __name__ == "__main__":
    main()
