"""Report-support figures from stored rows and the Stage 1 tables (brief 2026-09-28).

Paper/technical-report profile of ``docs/FIGURE_GUIDE.md`` at the final printed
width (0.9 x 16 cm = 14.4 cm, A4). Every figure writes PDF, SVG and a 350 dpi
PNG, a source CSV (the exact plotted values) and a caption JSON. Plotted values
are re-read from the drawn artists and compared with the source CSV.

Originals are never modified. Fixed versions are new files in
``results/additional_report_figures/report_support_20260928/figures/``. Run after ``report_support.py``::

    python scripts/representation_study/candidate_density/report_support_figures.py
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
for _path in (ROOT / "scripts", ROOT / "scripts/visual_reports"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter, PercentFormatter  # noqa: E402
from p4p_figure_style import P4P, P4P_SEQUENTIAL, apply_p4p_style, export_figure, finish_axis  # noqa: E402

from representation_study.candidate_density import report_support as rs  # noqa: E402

OUT = rs.OUT
FIGURES = OUT / "figures"
SOURCE = FIGURES / "source"
WRAPUP = rs.WRAPUP
WIDTH_IN = 0.9 * 16.0 / 2.54  # final printed width, A4 text width 16 cm
SURFACE = "paper"
LIN, NL = rs.METHODS
EST = {
    LIN: {"colour": P4P["navy"], "marker": "o", "linestyle": "-", "label": "Linear nearest signature", "short": "Linear"},
    NL: {"colour": P4P["blue"], "marker": "s", "linestyle": "--", "label": "Nonlinear one-sparse", "short": "Nonlinear"},
}
METRIC_STYLE = {
    "top1": {"colour": P4P["navy"], "marker": "o", "label": "Top-1"},
    "top3": {"colour": P4P["blue"], "marker": "s", "label": "Top-3"},
    "top5": {"colour": P4P["azure"], "marker": "^", "label": "Top-5"},
    "top10": {"colour": P4P["mahina"], "marker": "D", "label": "Top-10"},
    "within500": {"colour": P4P["grey_navy"], "marker": "v", "label": "Within 500 m"},
}
GROUP_STYLE = {
    "original_sensor_node": {"colour": P4P["navy"], "marker": "o", "label": "Original sensor-node truths (4)"},
    "original_non_sensor": {"colour": P4P["azure"], "marker": "s", "label": "Original non-sensor truths (5)"},
    "new_retained": {"colour": P4P["mahina"], "marker": "^", "label": "New retained truths (12)"},
}
BOOT = "hierarchical 95% percentile bootstrap, B=2,000, seed 20260802, state -> case -> (sigma, repeat)"
REGISTRY: list[dict] = []


# --------------------------------------------------------------------------- infrastructure
def source_record(path: Path) -> dict:
    return {"path": rs.rel(path), "sha256": rs.sha256(path)}


def gid(axis, artist, series: str):
    artist.set_gid(series)
    return artist


def plotted_values(figure) -> dict[str, np.ndarray]:
    values = {}
    for axis in figure.axes:
        for artist in axis.get_children():
            name = artist.get_gid()
            if not name:
                continue
            if isinstance(artist, Line2D):
                data = np.asarray(artist.get_xydata(), dtype=float)
            elif hasattr(artist, "get_offsets"):
                data = np.asarray(artist.get_offsets(), dtype=float)
            else:
                continue
            values[name] = data
    return values


def reconcile(figure, source: pd.DataFrame) -> float:
    """Every gid-tagged artist must equal the source CSV rows of that series (plot_x, plot_y)."""
    drawn = plotted_values(figure)
    rs.require(drawn, "figure_has_tagged_series")
    worst = 0.0
    for series, data in drawn.items():
        rows = source[source.series_id.eq(series)]
        expected = rows[["plot_x", "plot_y"]].to_numpy(float)
        rs.require(expected.shape == data.shape, "plotted_shape_matches_source", series=series,
                   drawn=data.shape, source=expected.shape)
        finite = np.isfinite(expected) & np.isfinite(data)
        rs.require((np.isfinite(expected) == np.isfinite(data)).all(), "plotted_nan_pattern", series=series)
        if finite.any():
            worst = max(worst, float(np.max(np.abs(expected[finite] - data[finite]))))
    rs.require(worst < 1e-9, "plotted_values_reproduce_source", max_abs_difference=worst)
    return worst


def save(figure, stem: str, source: pd.DataFrame, caption: dict, inputs: list[Path], slot: str) -> None:
    worst = reconcile(figure, source)
    SOURCE.mkdir(parents=True, exist_ok=True)
    source_path = SOURCE / f"{stem}.csv"
    source.to_csv(source_path, index=False, lineterminator="\n")
    outputs = export_figure(figure, FIGURES / stem, SURFACE)
    records = []
    for path in outputs:
        record = {"path": rs.rel(path), "format": path.suffix[1:], "sha256": rs.sha256(path)}
        if path.suffix == ".png":
            from PIL import Image

            with Image.open(path) as image:
                record["pixel_dimensions"] = list(image.size)
                record["placed_width_in_at_350dpi"] = image.size[0] / 350
            record["dpi"] = 350
        records.append(record)
    plt.close(figure)
    payload = {"figure_id": stem, "report_slot": slot, "surface": SURFACE,
               "target_placed_width_mm": round(WIDTH_IN * 25.4, 1), **caption,
               "evidence_status": caption.get("evidence_status", rs.POSTHOC),
               "sources": [source_record(p) for p in inputs], "plotted_values": source_record(source_path),
               "plotted_values_max_abs_difference": worst, "manual_values_used": False,
               "outputs": records, "generator": source_record(Path(__file__))}
    caption_path = FIGURES / f"{stem}.caption.json"
    rs.write_json(caption_path, payload)
    REGISTRY.append({"figure_id": stem, "slot": slot, "caption_json": source_record(caption_path),
                     "source_csv": source_record(source_path), "outputs": records,
                     "plotted_values_max_abs_difference": worst})


def rows(series_id: str, panel: str, x, y, **columns) -> pd.DataFrame:
    frame = pd.DataFrame({"series_id": series_id, "panel": panel, "plot_x": np.asarray(x, float),
                          "plot_y": np.asarray(y, float)})
    for key, value in columns.items():
        frame[key] = value if np.isscalar(value) or value is None else np.asarray(value)
    return frame


def panel_label(axis, letter: str, title: str) -> None:
    axis.set_title(f"({letter}) {title}", loc="left", color=P4P["navy"], fontsize=9, fontweight="bold")


def probability_axis(axis, label: str = "Accuracy") -> None:
    axis.set_ylim(-0.02, 1.02)
    axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    axis.set_ylabel(label)


# --------------------------------------------------------------------------- data access
def tables() -> dict[str, pd.DataFrame]:
    return {key: pd.read_csv(OUT / "tables" / name) for key, name in rs.TABLE_FILES.items()}


def paired_mean_ci(frame: pd.DataFrame, columns: list[str]) -> dict:
    blocks = rs.paired_blocks(frame)
    indices = rs.bootstrap_indices(blocks[LIN])
    result = {}
    for method in rs.METHODS:
        w = rs.weights(indices, len(blocks[method]))
        for column in columns:
            result[(method, column)] = rs.mean_with_ci(w, blocks[method][column].to_numpy(float))
        result[(method, "n")] = len(blocks[method])
    return result


# --------------------------------------------------------------------------- F2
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
    floor = 1e-21  # display position for an exact zero on the log axis (labelled)
    figure, (left, right) = plt.subplots(1, 2, figsize=(WIDTH_IN, 3.35), constrained_layout=True)
    frames = []
    dh = pd.DataFrame(gate["per_rung"]).sort_values("target")
    heads = curve[curve.node_count.isin(rungs)].sort_values("node_count")
    series = [("sensor_dh", dh.target, dh.max_abs_diff_m, "Max sensor |ΔH| vs 179-node rung", "o", P4P["navy"]),
              ("head_state0", heads.node_count, heads.max_head_error_state0_m, "Max head error, state 0", "s", P4P["blue"]),
              ("head_state114", heads.node_count, heads.max_head_error_state114_m, "Max head error, state 114", "^", P4P["azure"])]
    for name, x, y, label, marker, colour in series:
        y = np.asarray(y, float)
        shown = np.where(y > 0, y, floor)
        line = left.plot(x, shown, marker=marker, color=colour, markeredgecolor=P4P["navy"], markersize=4.2,
                         linewidth=1.0, label=label)[0]
        gid(left, line, f"a:{name}")
        frames.append(rows(f"a:{name}", "a", x, shown, node_count=np.asarray(x), value_m=y,
                           exact_zero_shown_at_floor=(y == 0), gate_m=gate["tolerance_m"]))
    left.axhline(gate["tolerance_m"], color=P4P["coral"], linestyle=(0, (4, 2)), linewidth=1.0)
    left.text(rungs[0], gate["tolerance_m"] * 3, f"gate {gate['tolerance_m']:g} m", ha="left", va="bottom",
              color=P4P["coral"], fontsize=7.5)
    left.axhline(floor, color=P4P["pipe_grey"], linewidth=0.5)
    left.text(rungs[0], floor * 3, "exact 0 (plotted at floor)", fontsize=7.5, color=P4P["grey_navy"], va="bottom")
    left.set_yscale("log")
    left.set_ylim(floor / 5, 1e-6)
    left.set_ylabel("Error (m)")
    left.set_xlabel("Rung node count")
    left.set_xticks(rungs)
    left.tick_params(axis="x", labelrotation=45, labelsize=7.5)
    left.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), fontsize=7.5, handlelength=1.6, frameon=False)
    finish_axis(left, surface=SURFACE, grid_axis="y")
    panel_label(left, "a", "Exactness per rung")
    nonlinear = tract.mean_estimator_seconds.to_numpy(float)
    sweep = linear.timing_seconds.apply(lambda t: t["total"]).to_numpy(float)
    for name, y, label, style in (
            ("nonlinear_per_trial", nonlinear, "Nonlinear: mean per trial (9 trials)", EST[NL]),
            ("linear_sequential_sweep", sweep, "Linear: sequential full sweep\n(matrix + truth generation + 1,728 trials)", EST[LIN])):
        line = right.plot(rungs, y, marker=style["marker"], color=style["colour"], linestyle=style["linestyle"],
                          markeredgecolor=P4P["navy"], markersize=4.2, label=label)[0]
        gid(right, line, f"b:{name}")
        frames.append(rows(f"b:{name}", "b", rungs, y, node_count=rungs, seconds=y,
                           workload=label.replace("\n", " "),
                           source=(rs.rel(tract_path) if name.startswith("nonlinear")
                                   else rs.rel(linear_path) + " rungs[].timing_seconds.total")))
    ratio_nl, ratio_lin = nonlinear[-1] / nonlinear[0], sweep[-1] / sweep[0]
    right.annotate(f"{ratio_nl:.0f}×", (rungs[-1], nonlinear[-1]), xytext=(-4, 4), textcoords="offset points",
                   ha="right", fontsize=7.5, color=EST[NL]["colour"])
    right.annotate(f"{ratio_lin:.1f}×", (rungs[-1], sweep[-1]), xytext=(-4, -10), textcoords="offset points",
                   ha="right", fontsize=7.5, color=EST[LIN]["colour"])
    right.set_yscale("log")
    right.set_ylabel("Wall time (s)")
    right.set_xlabel("Rung node count")
    right.set_xticks(rungs)
    right.tick_params(axis="x", labelrotation=45, labelsize=7.5)
    right.legend(loc="upper center", bbox_to_anchor=(0.5, -0.24), fontsize=7.5, handlelength=1.8, frameon=False)
    right.set_ylim(1, 2e4)
    finish_axis(right, surface=SURFACE, grid_axis="y")
    panel_label(right, "b", "Runtime (two workloads)")
    source = pd.concat(frames, ignore_index=True)
    caption = {
        "caption": ("Exact reduction preserves the forward map at every rung, while cost grows with node count. "
                    "(a) Maximum sensor head difference against the 179-node rung (forward-map identity gate, 1,296 "
                    "values per rung) and maximum retained-node head error of the operation-prefix curve at the rung "
                    "node counts (states 0 and 114); exact zeros are drawn at the labelled floor; the dashed line is the "
                    f"{gate['tolerance_m']:g} m gate. (b) Two different workloads on a log axis: nonlinear one-sparse mean "
                    f"wall time per trial (9 clean trials per rung; {nonlinear[0]:.2f} s to {nonlinear[-1]:,.1f} s, "
                    f"{ratio_nl:.0f}×) and the 16 Sep 2026 sequential linear sweep (matrix build, clean-truth "
                    f"generation and 1,728 scored trials; {sweep[0]:.1f} s to {sweep[-1]:.1f} s, {ratio_lin:.1f}×). "
                    "The linear total is dominated by forward solves for clean-truth generation, not by inversion. "
                    "Runtimes are single-machine wall times and are not comparable between the two series."),
        "alt_text": ("Two-panel log-scale chart. Left: head and sensor-difference errors at six rungs from 179 to 770 "
                     "nodes, all between zero and about 4e-17 m, far below a 1e-9 m gate line. Right: runtime rising "
                     "with node count for a nonlinear per-trial series and a linear full-sweep series."),
        "denominators": {"exactness": "1,296 sensor values per rung; 611 prefixes x 2 states for the head curve",
                         "runtime": "9 nonlinear trials per rung; one sequential linear sweep per rung"},
        "uncertainty": "none (deterministic maxima; single timing runs)",
        "qualifications": ["efig03 (e5_rungs_clean_20260921) is superseded: it plotted withdrawn 658.2 s / 0.46875",
                           "speed_vs_accuracy.csv was not read", "runtime workloads differ; never merge the two ratios"],
        "evidence_status": "validation gate (a); post-hoc descriptive runtime (b)",
    }
    save(figure, "F2_exactness_and_cost", source, caption, [gate_path, curve_path, tract_path, linear_path], "F2")


# --------------------------------------------------------------------------- F4
SIGMA_NOISELESS_X = 0.02  # display slot for sigma = 0 on the log axis (not joined)


def f4_frame() -> pd.DataFrame:
    cases = rs.p178_tie_intervals(pd.read_csv(rs.INPUTS["p178_cases"]))
    cases = cases[cases.magnitude_fraction.round(6).isin(rs.HEADLINE)]
    snr = rs.load_snr()
    check = snr[snr.sigma_mm.eq(0.1) & snr.magnitude_fraction.round(6).isin(rs.HEADLINE)].groupby("estimator")[
        ["top1_low", "top1_high"]].sum()
    derived = cases[cases.sigma_mm.eq(0.1)].groupby("estimator")[["top1_low", "top1_high"]].sum()
    rs.require(np.allclose(check.to_numpy(), derived.to_numpy()), "p178_tie_intervals_match_snr_grid")
    cases["within500_seeded"] = cases.graph_distance_m.le(500).astype(float)
    cases["group"] = np.where(cases.true_parent_node_id.isin(rs.SENSOR_TRUTHS), "original_sensor_node", "original_non_sensor")
    follow = rs.followup_tie_intervals(pd.read_csv(rs.INPUTS["followup_trials"]))
    follow = follow[follow.stratum.eq("R") & follow.magnitude_fraction.round(6).isin(rs.HEADLINE)].copy()
    rs.require(follow.true_parent_node_id.nunique() == 12, "followup_R_has_12_truths")
    follow["group"] = "new_retained"
    keep = ["group", "estimator", "state_id", "case_id", "sigma_mm", "replicate", "true_parent_node_id",
            "top1_seeded", "top1_low", "top1_high", "within500_seeded"]
    return pd.concat([cases[keep], follow[keep]], ignore_index=True)


def figure_f4() -> None:
    frame = f4_frame()
    figure, axes = plt.subplots(2, 2, figsize=(WIDTH_IN, 4.1), sharex=True, sharey=True, constrained_layout=True)
    frames = []
    sigmas = sorted(frame.sigma_mm.unique())
    for (group, sigma), block in frame.groupby(["group", "sigma_mm"]):
        stats = paired_mean_ci(block, ["top1_seeded", "top1_low", "top1_high", "within500_seeded"])
        for method in rs.METHODS:
            for metric in ("top1_seeded", "within500_seeded"):
                point, low, high = stats[(method, metric)]
                frames.append({"group": group, "sigma_mm": sigma, "estimator": method, "metric": metric,
                               "value": point, "ci_low": low, "ci_high": high, "n_trials": stats[(method, "n")],
                               "n_sites": block.true_parent_node_id.nunique(),
                               "top1_tie_low": stats[(method, "top1_low")][0] if metric == "top1_seeded" else np.nan,
                               "top1_tie_high": stats[(method, "top1_high")][0] if metric == "top1_seeded" else np.nan})
    summary = pd.DataFrame(frames)
    summary["plot_x"] = np.where(summary.sigma_mm.eq(0), SIGMA_NOISELESS_X, summary.sigma_mm)
    series_frames = []
    for row_index, metric in enumerate(("top1_seeded", "within500_seeded")):
        for col_index, method in enumerate(rs.METHODS):
            axis = axes[row_index, col_index]
            for offset, (group, style) in zip((-0.06, 0.0, 0.06), GROUP_STYLE.items(), strict=True):
                part = summary[(summary.group == group) & (summary.estimator == method) & (summary.metric == metric)]
                part = part.sort_values("sigma_mm")
                noisy, clean = part[part.sigma_mm.gt(0)], part[part.sigma_mm.eq(0)]
                shift = 10 ** offset
                for label, block, joined in (("noisy", noisy, True), ("noiseless", clean, False)):
                    x = block.plot_x.to_numpy() * shift
                    handle = axis.errorbar(x, block.value, yerr=[block.value - block.ci_low, block.ci_high - block.value],
                                           color=style["colour"], marker=style["marker"], markeredgecolor=P4P["navy"],
                                           markersize=4, linewidth=1.1 if joined else 0, elinewidth=0.7, capsize=1.5,
                                           linestyle="-" if joined else "none", label=style["label"] if label == "noisy" else None)
                    series = f"{metric}:{method}:{group}:{label}"
                    gid(axis, handle.lines[0], series)
                    series_frames.append(rows(series, f"{row_index}{col_index}", x, block.value, group=group,
                                              estimator=method, metric=metric, sigma_mm=block.sigma_mm.to_numpy(),
                                              ci_low=block.ci_low.to_numpy(), ci_high=block.ci_high.to_numpy(),
                                              n_trials=block.n_trials.to_numpy(), n_sites=block.n_sites.to_numpy(),
                                              top1_tie_low=block.top1_tie_low.to_numpy(),
                                              top1_tie_high=block.top1_tie_high.to_numpy()))
            axis.set_xscale("log")
            axis.axvline(0.032, color=P4P["pipe_grey"], linewidth=0.8, linestyle=":")
            axis.xaxis.set_major_locator(FixedLocator([SIGMA_NOISELESS_X, *[s for s in sigmas if s > 0]]))
            axis.xaxis.set_minor_formatter(NullFormatter())
            axis.set_xticklabels(["0", *[f"{s:g}" for s in sigmas if s > 0]], fontsize=7.5)
            axis.set_xlim(0.014, 1.5)
            probability_axis(axis, "Top-1" if metric == "top1_seeded" else "Within 500 m")
            if col_index:
                axis.set_ylabel("")
            if row_index:
                axis.set_xlabel("Noise σ (mm); 0 = noiseless, not joined")
            finish_axis(axis, surface=SURFACE, grid_axis="y")
            panel_label(axis, "abcd"[row_index * 2 + col_index], EST[method]["short"])
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5, frameon=False)
    source = pd.concat(series_frames, ignore_index=True)
    width = (summary.top1_tie_high - summary.top1_tie_low).max()
    on_sensor = sorted(set(frame[frame.group.eq("new_retained")].true_parent_node_id) & set(rs.load_sensor_set()))
    caption = {
        "caption": ("Accuracy by noise level for the four original sensor-node truths, the five original non-sensor "
                    "truths and the 12 new retained truths (follow-up stratum R), P=178, headline magnitudes 5/10/20%. "
                    "Points are seeded values with hierarchical 95% CIs (B=2,000, seed 20260802, state → case → "
                    "(σ, repeat)), computed within each group, σ and estimator. The noiseless condition is a separate "
                    "marker and is not joined to the log-σ axis. Original truths have three repeats per noisy "
                    "condition; the follow-up has one. Top-1 tie intervals (from the retained wrap-up tie file) are in "
                    f"the source CSV; their largest width is {width:.3f}. Within 500 m uses the seeded winner "
                    "(pipe-path metres). The new retained group contains one sensor node (" + ", ".join(on_sensor) +
                    "); the original groups follow the fixed four-site sensor-node definition."),
        "alt_text": ("Four-panel chart of top-1 and within-500-m accuracy against noise sigma for linear and nonlinear "
                     "estimators. Sensor-node truths stay well above non-sensor and new truths at every noise level; "
                     "all groups fall as sigma grows."),
        "denominators": {"original": "per sigma: sensor-node 108 and non-sensor 135 trials (noiseless 36/45)",
                         "new_retained": "per sigma: 108 trials (12 truths x 3 states x 3 magnitudes, one repeat)"},
        "uncertainty": BOOT, "qualifications": ["post-hoc stratification", "different sites and repeats; not a matched causal comparison"],
    }
    save(figure, "F4_truth_groups_vs_sigma", source, caption,
         [rs.INPUTS["p178_cases"], rs.INPUTS["followup_trials"], rs.INPUTS["wrapup_tie_intervals"], rs.INPUTS["snr_trials"]], "F4")


# --------------------------------------------------------------------------- F6
SLICES = ROOT / "results/candidate_density/candidate_density_20260921/05_rung_slices/slices_long.csv.gz"


def load_slices() -> pd.DataFrame:
    frame = pd.read_csv(SLICES, low_memory=False)
    return frame[frame.magnitude_fraction.round(6).isin(rs.HEADLINE)].copy()


def figure_f6(slices: pd.DataFrame) -> None:
    curve_path = rs.INPUTS["coverage_burden_curve"]
    curve = pd.read_csv(curve_path)
    sorted(curve.k.unique())
    pool_style = {9: ("o", P4P["azure"], "-"), 20: ("s", P4P["mahina"], (0, (5, 2))), 45: ("^", P4P["mahina"], (0, (2, 1.5))),
                  90: ("D", P4P["mahina"], (0, (5, 1.5, 1, 1.5))), 178: ("v", P4P["navy"], "-")}
    figure, axes = plt.subplots(1, 2, figsize=(WIDTH_IN, 3.2), sharey=True, constrained_layout=True)
    frames = []
    for axis, method, letter in zip(axes, rs.METHODS, "ab", strict=True):
        for pool, (marker, colour, style) in pool_style.items():
            part = curve[(curve.pool_size == pool) & (curve.estimator == method)].sort_values("k")
            extra = {}
            if pool in (9, 178):
                block = slices[(slices.pool_size == pool) & (slices.estimator == method)]
                blocks = rs.paired_blocks(slices[slices.pool_size.eq(pool)])
                indices = rs.bootstrap_indices(blocks[LIN])
                w = rs.weights(indices, len(blocks[method]))
                cis = [rs.mean_with_ci(w, blocks[method][f"covered_curve_k{k}"].astype(float).to_numpy()) for k in part.k]
                rs.require(np.allclose([c[0] for c in cis], part.coverage.to_numpy()), "f6_coverage_matches_curve", pool=pool)
                rs.require(len(block) == 1296, "f6_headline_denominator", pool=pool)
                low = np.array([c[1] for c in cis])
                high = np.array([c[2] for c in cis])
                axis.fill_between(part.burden_m, low, high, color=colour, alpha=0.16, linewidth=0)
                extra = {"band_low": low, "band_high": high, "band_kind": "hierarchical 95% CI (1,296 trials)"}
            else:
                axis.errorbar(part.burden_m, part.coverage,
                              yerr=[part.coverage - part.coverage_p5, part.coverage_p95 - part.coverage],
                              xerr=[part.burden_m - part.burden_m_p5, part.burden_m_p95 - part.burden_m],
                              fmt="none", ecolor=P4P["pipe_grey"], elinewidth=0.6, capsize=0)
                extra = {"band_low": part.coverage_p5.to_numpy(), "band_high": part.coverage_p95.to_numpy(),
                         "band_kind": "chain p5-p95 (50 chains), not a CI",
                         "burden_p5_m": part.burden_m_p5.to_numpy(), "burden_p95_m": part.burden_m_p95.to_numpy()}
            line = axis.plot(part.burden_m, part.coverage, marker=marker, color=colour, linestyle=style,
                             markeredgecolor=P4P["navy"], markersize=3.8, linewidth=1.1,
                             label=f"P={pool}" + (" (chain mean)" if pool in (20, 45, 90) else ""))[0]
            gid(axis, line, f"{method}:P{pool}")
            frames.append(rows(f"{method}:P{pool}", letter, part.burden_m, part.coverage, estimator=method, pool_size=pool,
                               k=part.k.to_numpy(), coverage=part.coverage.to_numpy(), mean_burden_m=part.burden_m.to_numpy(),
                               **extra))
            first = part.iloc[0]
            if pool in (9, 178):
                axis.annotate("k=1", (first.burden_m, first.coverage), xytext=(3, -8), textcoords="offset points",
                              fontsize=7.5, color=P4P["grey_navy"])
        axis.set_xlabel("Mean inspection-burden proxy (m)")
        probability_axis(axis, "Top-k coverage")
        if letter == "b":
            axis.set_ylabel("")
        finish_axis(axis, surface=SURFACE, grid_axis="y")
        panel_label(axis, letter, EST[method]["label"])
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=7.5, frameon=False)
    source = pd.concat(frames, ignore_index=True)
    caption = {
        "caption": ("Top-k coverage against the mean inspection-burden proxy for k = 1 to 10, P=178 headline trials "
                    "(1,296 per estimator; 5/10/20% leaks, all noise conditions). The burden proxy is the total Parent "
                    "pipe length with at least one endpoint in the shortlisted set (incident-pipe length; not crew "
                    "travel, excavation cost or a connected search zone). P=9 and P=178 carry hierarchical 95% CIs on "
                    "coverage (shaded); P=20/45/90 are means over 50 random nested chains with grey chain p5–p95 "
                    "ranges in both coverage and burden, which are not CIs. Coverage uses the seeded tie order stored "
                    "in the retained ranking (true_location_rank); tie-order sensitivity is recorded in the wrap-up "
                    "tie-order audit. P=9 is a closed world that always contains the truth."),
        "alt_text": ("Two panels of coverage versus mean burden, one per estimator, with a curve per pool size. Smaller "
                     "pools reach higher coverage at a given burden; the P=178 curve is lowest."),
        "denominators": {"per_point": "1,296 headline trials per estimator", "chains": 50},
        "uncertainty": BOOT + " for P=9 and P=178; chain p5-p95 otherwise",
        "qualifications": ["burden is a proxy (D-018)", "P=9 closed-world",
                           "duplicate density panel and empty legend quadrant of the original F4 dropped"],
    }
    save(figure, "F6_coverage_burden", source, caption, [curve_path, SLICES], "F6")


# --------------------------------------------------------------------------- F7
def figure_f7(t: dict[str, pd.DataFrame]) -> None:
    frames = rs.magnitude_frames()["snr"]
    block = frames[frames.sigma_mm.eq(rs.HEADLINE_SIGMA_MM) & frames.magnitude_fraction.round(6).isin(rs.HEADLINE)]
    table = t["T-f"]
    figure, axes = plt.subplots(1, 2, figsize=(WIDTH_IN, 3.0), sharey=True, constrained_layout=True)
    out = []
    for axis, column, letter, xlabel in ((axes[0], "relative_error", "a", "Relative magnitude error |q̂ − q| / q"),
                                         (axes[1], "absolute_error_ls", "b", "Absolute magnitude error (L/s)")):
        for method in rs.METHODS:
            for split, dash in (("correct_location", "-"), ("incorrect_location", ":")):
                part = block[(block.estimator == method) & (block.correct == (split == "correct_location"))]
                values = np.sort(part[column].to_numpy())
                fraction = np.arange(1, len(values) + 1) / len(values)
                line = axis.step(values, fraction, where="post", color=EST[method]["colour"], linestyle=dash,
                                 linewidth=1.2, label=f"{EST[method]['short']}, {split.split('_')[0]} (n={len(values)})")[0]
                gid(axis, line, f"{letter}:{method}:{split}")
                out.append(rows(f"{letter}:{method}:{split}", letter, values, fraction, estimator=method, split=split,
                                quantity=column))
                summary = table[(table.grid == "snr_detectability_20260926_v2") & (table.magnitude_band == "headline_5_10_20pct")
                                & (table.sigma_scope == "sigma_0.1mm") & (table.split == split) & (table.estimator == method)].iloc[0]
                prefix = "rel_err" if column == "relative_error" else "abs_err_ls"
                for q_label, level in (("p90", 0.9), ("p95", 0.95)):
                    x = summary[f"{prefix}_{q_label}"]
                    marker = axis.plot([x], [level], marker="o" if q_label == "p90" else "x", color=EST[method]["colour"],
                                       markerfacecolor="white" if q_label == "p90" else EST[method]["colour"],
                                       markersize=4.5, linestyle="none")[0]
                    gid(axis, marker, f"{letter}:{method}:{split}:{q_label}")
                    out.append(rows(f"{letter}:{method}:{split}:{q_label}", letter, [x], [level], estimator=method,
                                    split=split, quantity=f"{column}_{q_label}"))
        axis.set_xscale("log")
        axis.set_xlabel(xlabel)
        axis.axhline(0.9, color=P4P["pipe_grey"], linewidth=0.5)
        axis.axhline(0.95, color=P4P["pipe_grey"], linewidth=0.5, linestyle=":")
        probability_axis(axis, "Cumulative fraction of trials")
        finish_axis(axis, surface=SURFACE, grid_axis="x")
    axes[0].axvline(1.0, color=P4P["coral"], linewidth=0.8, linestyle=(0, (3, 2)))
    rates = table[(table.grid == "snr_detectability_20260926_v2") & (table.magnitude_band == "headline_5_10_20pct")
                  & (table.split == "all")].set_index(["sigma_scope", "estimator"]).collapse_rate
    note = "Collapsed fits (q̂ < 1e-9 m³/s; relative error = 1, dashed line):\n" + "; ".join(
        f"{EST[m]['short'].lower()} {rates[('sigma_0.1mm', m)]:.1%} at 0.1 mm, {rates[('all_noisy_sigma', m)]:.1%} over all noisy σ"
        for m in rs.METHODS)
    figure.supxlabel(note, fontsize=7.5, color=P4P["navy"])
    axes[1].set_ylabel("")
    panel_label(axes[0], "a", "Relative error")
    panel_label(axes[1], "b", "Absolute error")
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5, frameon=False)
    source = pd.concat(out, ignore_index=True)
    caption = {
        "caption": ("Leak-magnitude error at the headline slice (σ = 0.1 mm; 5/10/20% leaks; P=178; 243 trials per "
                    "estimator), as empirical CDFs split by whether the seeded top-1 location was correct. Markers show "
                    "p90 (open circle) and p95 (x). Nonlinear magnitude is accurate once the location is right (median relative "
                    "error 0.014, n=87); linear magnitude is not (0.67, n=72). The dashed line at relative error 1 is "
                    "where collapsed fits (q̂ < 1e-9 m³/s) sit; collapse rates are annotated for the 0.1 mm slice and for "
                    "all noisy σ pooled. Hierarchical CIs for every quantile are in magnitude_tables.csv."),
        "alt_text": ("Two cumulative-distribution panels of magnitude error, relative and in litres per second, for two "
                     "estimators split by correct and incorrect location. The nonlinear correct-location curve rises "
                     "earliest; linear curves sit to the right."),
        "denominators": {"linear": "72 correct / 171 incorrect", "nonlinear": "87 correct / 156 incorrect"},
        "uncertainty": "descriptive ECDF; quantile CIs in tables/magnitude_tables.csv (" + BOOT + ")",
        "qualifications": ["post-hoc descriptive", "correct = seeded top-1"],
    }
    save(figure, "F7_magnitude_error", source, caption, [rs.INPUTS["snr_trials"], OUT / "tables/magnitude_tables.csv"], "F7")


# --------------------------------------------------------------------------- F8
NOISELESS_SNR_X = 1.2e4


def figure_f8(t: dict[str, pd.DataFrame]) -> None:
    stored_path = rs.INPUTS["snr_accuracy_by_snr"]
    stored = pd.read_csv(stored_path)
    snr = rs.load_snr()
    support = t["T-c"]
    split = t["T-b"]
    figure = plt.figure(figsize=(WIDTH_IN, 6.1), constrained_layout=True)
    grid = figure.add_gridspec(3, 2, height_ratios=[2.2, 0.62, 1.9])
    top = [figure.add_subplot(grid[0, 0]), None]
    top[1] = figure.add_subplot(grid[0, 1], sharey=top[0])
    strips = [figure.add_subplot(grid[1, 0], sharex=top[0]), None]
    strips[1] = figure.add_subplot(grid[1, 1], sharex=top[1], sharey=strips[0])
    bottom = figure.add_subplot(grid[2, :])
    out = []
    noiseless = snr[snr.snr_bin.eq(-1)]
    clean_stats = paired_mean_ci(noiseless, [f"{m}_{e}" for m in rs.METRICS for e in ("low", "high")])
    for axis, strip, method, letter in zip(top, strips, rs.METHODS, "ab", strict=True):
        for metric, style in METRIC_STYLE.items():
            part = stored[(stored.estimator == method) & (stored.metric == metric)].sort_values("snr_bin")
            if metric in ("top1", "within500"):
                axis.fill_between(part.snr, part.low_ci_low, part.high_ci_high, color=style["colour"], alpha=0.12, linewidth=0)
            for end, dash in (("low", "-"), ("high", (0, (3, 1.6)))):
                line = axis.plot(part.snr, part[end], color=style["colour"], linestyle=dash, linewidth=1.0,
                                 marker=style["marker"] if end == "low" else None, markersize=2.6,
                                 markeredgecolor=P4P["navy"], markeredgewidth=0.4)[0]
                series = f"{letter}:{metric}:{end}"
                gid(axis, line, series)
                out.append(rows(series, letter, part.snr, part[end], estimator=method, metric=metric, endpoint=end,
                                snr_bin=part.snr_bin.to_numpy(), n_trials=part.n_trials.to_numpy(),
                                ci_low=part[f"{end}_ci_low"].to_numpy(), ci_high=part[f"{end}_ci_high"].to_numpy(),
                                source="accuracy_by_snr.csv (stored)"))
            for end, face in (("low", style["colour"]), ("high", "white")):
                value, ci_low, ci_high = clean_stats[(method, f"{metric}_{end}")]
                marker = axis.plot([NOISELESS_SNR_X], [value], marker=style["marker"], color=style["colour"],
                                   markerfacecolor=face, markeredgecolor=P4P["navy"], markersize=3.6, linestyle="none")[0]
                series = f"{letter}:{metric}:noiseless_{end}"
                gid(axis, marker, series)
                out.append(rows(series, letter, [NOISELESS_SNR_X], [value], estimator=method, metric=metric, endpoint=end,
                                snr_bin=-1, n_trials=clean_stats[(method, "n")], ci_low=ci_low, ci_high=ci_high,
                                source="trial_rows.csv noiseless rows, pooled over 8 magnitudes"))
        axis.axvline(4.5e3, color=P4P["pipe_grey"], linewidth=0.8, linestyle=":")
        axis.set_xscale("log")
        probability_axis(axis, "Accuracy" if letter == "a" else "")
        finish_axis(axis, surface=SURFACE, grid_axis="y")
        plt.setp(axis.get_xticklabels(), visible=False)
        panel_label(axis, letter, EST[method]["label"])
        bins = support[support.group_kind.eq("pooled_bin")]
        lower = bins.snr_lower.clip(lower=3e-5).to_numpy()
        widths = bins.snr_upper.replace(np.inf, 3e3).to_numpy() - lower
        strip.bar(lower, bins.n_trials_per_estimator, width=widths * 0.9, align="edge", color=P4P["mahina"],
                         edgecolor=P4P["navy"], linewidth=0.4)
        centres = np.sqrt(lower * (lower + widths * 0.9))
        strip_series = f"{letter}:support"
        dots = strip.scatter(centres, bins.n_trials_per_estimator, s=0)
        gid(strip, dots, strip_series)
        out.append(rows(strip_series, f"{letter}_strip", centres, bins.n_trials_per_estimator, snr_bin=bins.snr_group.to_numpy(),
                        n_sites=bins.n_sites.to_numpy(), source="tables/snr_support.csv"))
        strip.set_yscale("log")
        strip.set_ylim(3, 5000)
        strip.set_ylabel("Trials\nper bin" if letter == "a" else "")
        strip.set_xscale("log")
        strip.set_xlim(1e-3 / 2, 2.5e4)
        strip.set_xticks([1e-2, 1e0, 1e2, NOISELESS_SNR_X])
        strip.set_xticklabels(["10⁻²", "1", "10²", "noise-\nless"], fontsize=7.5)
        strip.set_xlabel("Sensor SNR (bin geometric mean)")
        finish_axis(strip, surface=SURFACE)
    top[0].set_xlim(1e-3 / 2, 2.5e4)
    # (c) top-1 by truth type.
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
                                     markeredgecolor=P4P["navy"], markersize=3.6, linestyle=EST[method]["linestyle"],
                                     linewidth=1.0, elinewidth=0.5, capsize=1.2, alpha=0.95,
                                     label=(f"{'Sensor-node' if truth == 'sensor_node' else 'Non-sensor'} truths, "
                                            f"{EST[method]['short'].lower()}"))
            series = f"c:{method}:{truth}"
            gid(bottom, handle.lines[0], series)
            out.append(rows(series, "c", part.x, part.top1_seeded, estimator=method, truth_type=truth,
                            snr_bin=part.snr_group.to_numpy(), ci_low=part.top1_seeded_ci_low.to_numpy(),
                            ci_high=part.top1_seeded_ci_high.to_numpy(), n_trials=part.n_trials.to_numpy(),
                            n_sites=part.n_sites.to_numpy(), source="tables/sensor_split_snr.csv"))
    bottom.set_xscale("log")
    bottom.set_xlabel("Sensor SNR (geometric mean within bin and truth type)")
    probability_axis(bottom, "Top-1 (seeded)")
    bottom.legend(loc="upper left", fontsize=7.5, ncol=1, frameon=False)
    finish_axis(bottom, surface=SURFACE, grid_axis="y")
    panel_label(bottom, "c", "Top-1 by truth type")
    metric_handles = [Line2D([], [], color=s["colour"], marker=s["marker"], markersize=3.5, markeredgecolor=P4P["navy"],
                             label=s["label"]) for s in METRIC_STYLE.values()]
    key_handles = [Line2D([], [], color=P4P["grey_navy"], linestyle="-", label="Pessimistic tie endpoint"),
                   Line2D([], [], color=P4P["grey_navy"], linestyle=(0, (3, 1.6)), label="Optimistic tie endpoint"),
                   Patch(color=P4P["grey_navy"], alpha=0.2, label="95% CI envelope (top-1, within 500 m)"),
                   Line2D([], [], color=P4P["grey_navy"], marker="o", markerfacecolor="white", linestyle="none",
                          label="Noiseless (filled low, open high)")]
    figure.legend(handles=metric_handles + key_handles, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3,
                  fontsize=7.5, frameon=False)
    source = pd.concat(out, ignore_index=True)
    tail_bins = support[support.group_kind.eq("pooled_bin")].tail(4)
    tail = ", ".join(f"{n} trials/{k} sites" for n, k in zip(tail_bins.n_trials_per_estimator, tail_bins.n_sites, strict=True))
    caption = {
        "caption": ("Accuracy against sensor SNR on the completed SNR grid (P=178; 8 magnitudes × 9 truths × 3 "
                    "states × [noiseless + 7 noise levels × 3 repeats] = 4,752 trials per estimator). "
                    "(a, b) Tie intervals for five metrics in the "
                    "fixed SNR bins: solid lines are the pessimistic and dashed lines the optimistic tie endpoint; "
                    "shaded envelopes span the endpoint hierarchical 95% CIs for top-1 and within 500 m (all CIs are in "
                    "accuracy_by_snr.csv). Noiseless trials (σ = 0, SNR infinite, 216 per estimator pooled over "
                    "magnitudes) are separate markers at the right and are not joined. The strips give trials per bin "
                    "(tables/snr_support.csv); the four highest-SNR bins hold " + tail + ". (c) Seeded top-1 by truth type "
                    "with hierarchical 95% CIs computed within each bin and truth type: much of the pooled curve comes "
                    "from the four sensor-node truths, and only nonlinear inversion approaches 1 for non-sensor truths "
                    "at high SNR. No detection threshold is implied; high-SNR bins rest on few sites."),
        "alt_text": ("Two-panel SNR accuracy chart per estimator with a bin-count strip, plus a third panel splitting "
                     "top-1 by truth type. Accuracy is flat and low below SNR about 0.5, rises steeply between 1 and 10, "
                     "and sensor-node truths score higher than non-sensor truths throughout."),
        "denominators": "4,752 trials per estimator; 9-678 per bin",
        "uncertainty": BOOT, "qualifications": ["descriptive characterisation", "high-SNR bins from 2-6 sites",
                                                 "y-label changed from 'Accuracy interval' to 'Accuracy'"],
        "evidence_status": "approved prospective descriptive characterisation (a, b); post-hoc descriptive split (c)",
    }
    save(figure, "F8_snr_accuracy", source, caption,
         [stored_path, rs.INPUTS["snr_trials"], OUT / "tables/snr_support.csv", OUT / "tables/sensor_split_snr.csv"], "F8")


# --------------------------------------------------------------------------- F9
def figure_f9(t: dict[str, pd.DataFrame]) -> None:
    table = t["T-e"]
    table = table.assign(subset=table.subset.astype(str))
    counts = [12, 9, 6, 3]
    figure, axes = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.9), sharey=True, constrained_layout=True)
    out = []
    for axis, metric, letter, title in ((axes[0], "top1", "a", "Top-1"), (axes[1], "within500", "b", "Within 500 m")):
        for side, colour, marker, label in (("on_active", P4P["navy"], "o", "Truth on an active sensor"),
                                            ("off_active", P4P["azure"], "s", "Truth not on an active sensor")):
            pooled = table[table.subset.isin(["pooled"]) | table.sensor_count.eq(12)].set_index("sensor_count").loc[counts]
            y = pooled[f"{side}_{metric}_seeded"].to_numpy()
            low, high = pooled[f"{side}_{metric}_seeded_ci_low"].to_numpy(), pooled[f"{side}_{metric}_seeded_ci_high"].to_numpy()
            offset = -0.18 if side == "on_active" else 0.18
            x = np.array(counts, float) + offset
            handle = axis.errorbar(x, y, yerr=[y - low, high - y], color=colour, marker=marker, markeredgecolor=P4P["navy"],
                                   markersize=4.5, linewidth=1.2, elinewidth=0.7, capsize=1.8, label=label + " (pooled)")
            gid(axis, handle.lines[0], f"{letter}:{side}:pooled")
            out.append(rows(f"{letter}:{side}:pooled", letter, x, y, sensor_count=counts, side=side, metric=metric,
                            ci_low=low, ci_high=high, n=pooled[f"n_{side}"].to_numpy()))
            subsets = table[table.subset.ne("pooled") & table.sensor_count.ne(12)].sort_values(["sensor_count", "subset"])
            xs = subsets.sensor_count.to_numpy(float) + offset + (subsets.subset.astype(int).to_numpy() - 2) * 0.07
            ys = subsets[f"{side}_{metric}_seeded"].to_numpy()
            dots = axis.scatter(xs, ys, s=7, color=colour, alpha=0.55, edgecolor="none", zorder=2)
            gid(axis, dots, f"{letter}:{side}:subsets")
            out.append(rows(f"{letter}:{side}:subsets", letter, xs, ys, sensor_count=subsets.sensor_count.to_numpy(),
                            subset=subsets.subset.to_numpy(), side=side, metric=metric, n=subsets[f"n_{side}"].to_numpy()))
        axis.set_xticks(counts)
        axis.set_xticklabels(["12\n(designed)", "9", "6", "3"])
        axis.set_xlim(13, 2)
        axis.axvspan(11.5, 12.5, color=P4P["pale_cyan"], zorder=0)
        axis.set_xlabel("Active sensors")
        probability_axis(axis, title if letter == "a" else "")
        if letter == "b":
            axis.set_ylabel("")
        finish_axis(axis, surface=SURFACE, grid_axis="y")
        panel_label(axis, letter, title)
    share = table[table.subset.isin(["pooled"]) | table.sensor_count.eq(12)].set_index("sensor_count").loc[counts]
    shares = ", ".join(f"{v:.1%} ({c})" for c, v in zip(counts, share.share_truth_on_active_sensor, strict=True))
    handles, labels = axes[0].get_legend_handles_labels()
    handles.append(Line2D([], [], marker="o", color=P4P["grey_navy"], alpha=0.55, linestyle="none", markersize=3))
    labels.append("Individual sampled subsets")
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5, frameon=False)
    source = pd.concat(out, ignore_index=True)
    caption = {
        "caption": ("Sensor-count mechanism, linear nearest signature, P=178, σ = 0.1 mm, headline magnitudes. The share "
                    "of trials whose truth is on an active sensor is " + shares + ". Each count is split by whether "
                    "the truth sits on one of that subset's active sensors. Lines are pooled "
                    "over the five sampled subsets (9/6/3 sensors) with hierarchical 95% CIs from common trial "
                    "resamples; dots are individual subsets. The 12-sensor point is the designed layout (243 trials); "
                    "9/6/3 are seeded random subsets (1,215 trials each). Top-1 for truths off an active sensor is low "
                    "and nearly flat, so the pooled top-1 curve mainly tracks how many truth-site sensors survive "
                    "subsetting (PN0019 is in 0/5 nine-sensor and 4/5 six-sensor subsets). Within 500 m for off-sensor "
                    "truths is the cleaner count effect."),
        "alt_text": ("Two panels of accuracy against 12, 9, 6 and 3 sensors, split by truth on or off an active sensor. "
                     "On-sensor accuracy is high and variable; off-sensor top-1 stays near zero, and off-sensor "
                     "within-500-m falls from about 47% to about 22-24%."),
        "denominators": "243 trials per subset; 5 subsets per count below 12",
        "uncertainty": BOOT + "; common trial resamples across subsets",
        "qualifications": ["count confounded with placement (designed 12 vs random subsets)", "linear only", "post-hoc descriptive"],
    }
    save(figure, "F9_sensor_count_mechanism", source, caption,
         [rs.INPUTS["sensor_trials"], rs.INPUTS["sensor_subsets"], OUT / "tables/sensor_count_mechanism.csv"], "F9")


# --------------------------------------------------------------------------- appendix fixes
def luminance(rgba) -> float:
    channel = np.asarray(rgba[:3], float)
    linear = np.where(channel <= 0.03928, channel / 12.92, ((channel + 0.055) / 1.055) ** 2.4)
    return float(0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2])


def figure_s2(slices: pd.DataFrame) -> None:
    pools = [9, 20, 45, 90, 178]
    positions = {p: i for i, p in enumerate(pools)}
    site = slices.groupby(["estimator", "pool_size", "true_parent_node_id"]).correct.mean().rename("top1").reset_index()
    macro = site.groupby(["estimator", "pool_size"]).top1.mean()
    reference = pd.read_csv(ROOT / "results/candidate_density/candidate_density_20260921/06_tables/point_top1_per_chain.csv")
    reference = reference[reference.chain.eq("none") & reference.magnitude_band.eq("headline")].set_index(["estimator", "pool_size"])
    for method in rs.METHODS:
        for pool in (9, 178):
            rs.require(abs(macro[(method, pool)] - reference.loc[(method, pool), "top1_accuracy"]) < 1e-12, "s2_macro_matches", pool=pool)
    figure, axes = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.9), sharey=True, constrained_layout=True)
    out = []
    for axis, method, letter in zip(axes, rs.METHODS, "ab", strict=True):
        part = site[site.estimator.eq(method)]
        end = part[part.pool_size.eq(178)].set_index("true_parent_node_id").top1
        labelled = {"PN0019", "PN0048", end.idxmin()}
        for node, block in part.groupby("true_parent_node_id"):
            block = block.sort_values("pool_size")
            x = block.pool_size.map(positions).to_numpy()
            sensor = node in rs.SENSOR_TRUTHS
            line = axis.plot(x, block.top1, color=P4P["grey_navy"] if sensor else P4P["pipe_grey"], linewidth=0.8,
                             linestyle="-" if sensor else "--", zorder=1)[0]
            gid(axis, line, f"{letter}:{node}")
            out.append(rows(f"{letter}:{node}", letter, x, block.top1, estimator=method, site=node, pool_size=block.pool_size.to_numpy(),
                            sensor_node_truth=sensor))
            if node in labelled:
                nudge = {"PN0048": 4, "PN0019": -4}.get(node, 0)
                axis.annotate(node, (x[-1], block.top1.iloc[-1]), xytext=(4, nudge), textcoords="offset points", fontsize=7.5,
                              va="center", color=P4P["navy"])
        mean = macro[method].reindex(pools)
        line = axis.plot(range(len(pools)), mean, color=EST[method]["colour"], marker=EST[method]["marker"], linewidth=2.0,
                         markersize=4.5, zorder=3, label="Macro mean over nine sites")[0]
        gid(axis, line, f"{letter}:macro")
        out.append(rows(f"{letter}:macro", letter, range(len(pools)), mean, estimator=method, site="macro", pool_size=pools,
                        sensor_node_truth=np.nan))
        axis.set_xticks(range(len(pools)))
        axis.set_xticklabels([str(p) for p in pools])
        axis.set_xlim(-0.3, len(pools) - 0.3)
        axis.set_xlabel("Candidate pool size P")
        axis.set_ylim(0, 1.0)
        axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        axis.set_ylabel("Top-1 accuracy" if letter == "a" else "")
        finish_axis(axis, surface=SURFACE, grid_axis="y")
        panel_label(axis, letter, EST[method]["label"])
    handles = [Line2D([], [], color=P4P["grey_navy"], linewidth=0.8, label="Sensor-node truth site"),
               Line2D([], [], color=P4P["pipe_grey"], linewidth=0.8, linestyle="--", label="Non-sensor truth site"),
               Line2D([], [], color=P4P["navy"], linewidth=2.0, marker="o", label="Macro mean (bold)")]
    figure.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=7.5, frameon=False)
    caption = {
        "caption": ("Top-1 accuracy by truth site against candidate pool size, headline magnitudes (5/10/20%), all noise "
                    "conditions; intermediate pools average over 50 nested chains. The y-axis runs to 100% so the two "
                    "high-performing sensor-node sites PN0019 and PN0048 are visible; the lowest P=178 site is also "
                    "labelled. Solid grey lines are sensor-node truths, dashed lines non-sensor truths; the bold line is "
                    "the macro mean over the nine sites."),
        "alt_text": "Two panels of per-site top-1 lines falling with pool size, with PN0019 and PN0048 staying near 90-100%.",
        "denominators": "per site: 144 headline trials per pool (chains pooled at 20/45/90)",
        "uncertainty": "descriptive trajectories", "qualifications": ["fix of S2_location_heterogeneity: y-limit and labels"],
        "evidence_status": "declared diagnostic",
    }
    save(figure, "S2_location_heterogeneity_fixed", pd.concat(out, ignore_index=True), caption,
         [SLICES, rs.INPUTS["p178_cases"]], "appendix")


def figure_conditions(all_slices: pd.DataFrame) -> None:
    pools = [9, 20, 45, 90, 178]
    figure = plt.figure(figsize=(WIDTH_IN, 5.3), constrained_layout=True)
    grid = figure.add_gridspec(2, 2, height_ratios=[1.0, 1.35])
    out = []
    magnitudes = [0.01, 0.05, 0.10, 0.20]
    top_grid = grid[0, :].subgridspec(1, 4)
    for column, magnitude in enumerate(magnitudes):
        axis = figure.add_subplot(top_grid[0, column])
        block = all_slices[all_slices.magnitude_fraction.round(6).eq(magnitude)]
        for method in rs.METHODS:
            curve = block[block.estimator.eq(method)].groupby("pool_size").correct.mean().reindex(pools)
            line = axis.plot(range(len(pools)), curve, color=EST[method]["colour"], marker=EST[method]["marker"],
                             linestyle=EST[method]["linestyle"], markersize=3.2, alpha=0.55 if magnitude == 0.01 else 1.0,
                             label=EST[method]["short"])[0]
            gid(axis, line, f"top:{magnitude}:{method}")
            out.append(rows(f"top:{magnitude}:{method}", f"top{column}", range(len(pools)), curve, estimator=method,
                            magnitude_fraction=magnitude, pool_size=pools))
        axis.set_xticks(range(len(pools)))
        axis.set_xticklabels([str(p) for p in pools], fontsize=7.5)
        axis.set_ylim(0, 0.75)
        axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        if column:
            axis.tick_params(labelleft=False)
        else:
            axis.set_ylabel("Top-1")
        axis.set_title(f"{magnitude:.0%}" + (" (exploratory)" if magnitude == 0.01 else ""), fontsize=8,
                       color=P4P["grey_navy"] if magnitude == 0.01 else P4P["navy"])
        finish_axis(axis, surface=SURFACE, grid_axis="y")
        if column == 0:
            axis.legend(fontsize=7.5, loc="upper right", frameon=False)
    headline = all_slices[all_slices.magnitude_fraction.round(6).isin(rs.HEADLINE)]
    sigmas = sorted(headline.sigma_mm.unique())
    for index, method in enumerate(rs.METHODS):
        axis = figure.add_subplot(grid[1, index])
        matrix = headline[headline.estimator.eq(method)].groupby(["sigma_mm", "pool_size"]).correct.mean().unstack().reindex(
            index=sigmas, columns=pools)
        image = axis.imshow(matrix.to_numpy(), cmap=P4P_SEQUENTIAL, vmin=0, vmax=1, aspect="auto")
        for i, sigma in enumerate(sigmas):
            for j, pool in enumerate(pools):
                value = matrix.loc[sigma, pool]
                colour = "white" if luminance(image.cmap(image.norm(value))) < 0.36 else P4P["navy"]
                axis.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=7.5, color=colour)
        grid_x, grid_y = np.meshgrid(range(len(pools)), range(len(sigmas)))
        dots = axis.scatter(grid_x.ravel(), grid_y.ravel(), s=0)
        gid(axis, dots, f"heat:{method}")
        out.append(rows(f"heat:{method}", f"heat{index}", grid_x.ravel(), matrix.to_numpy().ravel(), estimator=method,
                        pool_size=np.array(pools)[grid_x.ravel()], sigma_mm=np.array(sigmas)[grid_y.ravel()]))
        axis.set_xticks(range(len(pools)))
        axis.set_xticklabels([str(p) for p in pools])
        axis.set_yticks(range(len(sigmas)))
        axis.set_yticklabels(["0 (noiseless)" if s == 0 else f"{s:g}" for s in sigmas])
        axis.set_xlabel("Candidate pool size P")
        axis.set_ylabel("Noise σ (mm)" if index == 0 else "")
        axis.set_title(EST[method]["label"], fontsize=8.5, color=P4P["navy"])
    source = pd.concat(out, ignore_index=True)
    # heatmap series: plot_x is the column index, plot_y is the cell value; reconciliation uses the drawn offsets (x, y index)
    source.loc[source.series_id.str.startswith("heat:"), "plot_y"] = np.tile(
        np.repeat(np.arange(len(sigmas)), len(pools)), 2).astype(float)
    source["cell_value"] = np.nan
    for method in rs.METHODS:
        mask = source.series_id.eq(f"heat:{method}")
        matrix = headline[headline.estimator.eq(method)].groupby(["sigma_mm", "pool_size"]).correct.mean().unstack().reindex(
            index=sigmas, columns=pools)
        source.loc[mask, "cell_value"] = matrix.to_numpy().ravel()
    source.loc[~source.series_id.str.startswith("heat:"), "cell_value"] = source.loc[~source.series_id.str.startswith("heat:"), "plot_y"]
    caption = {
        "caption": ("Top-1 accuracy by pool size across leak magnitudes (top; 1% is exploratory and greyed) and across "
                    "noise σ with headline magnitudes pooled (heatmaps). Cells are retained-row means; intermediate pools "
                    "average 50 chains. Cell text switches between white and navy by cell luminance, and the noiseless "
                    "row now carries its values."),
        "alt_text": "Four small line panels by magnitude and two heatmaps of top-1 by pool size and noise level.",
        "denominators": "all retained slice rows per cell", "uncertainty": "descriptive cell and line means",
        "qualifications": ["fix of F6_conditions_report: text contrast and noiseless numbers"],
        "evidence_status": "declared; 0.01 exploratory",
    }
    save(figure, "F6_conditions_fixed", source, caption, [SLICES], "appendix")


def figure_map() -> None:
    nodes_path = ROOT / "data/network_design/titahi_bay_gloaming_hill/parent/parent_nodes.csv"
    pipes_path = ROOT / "data/network_design/titahi_bay_gloaming_hill/parent/parent_pipes.csv"
    map_path = WRAPUP / "site_map.csv"
    nodes = pd.read_csv(nodes_path).set_index("parent_node_id")
    pipes = pd.read_csv(pipes_path)
    data = pd.read_csv(map_path)
    sensors = rs.load_sensor_set()
    figure, axis = plt.subplots(figsize=(WIDTH_IN, 4.9), constrained_layout=True)
    segments = [[[nodes.loc[r.from_parent_node_id, "x_m"] / 1000, nodes.loc[r.from_parent_node_id, "y_m"] / 1000],
                 [nodes.loc[r.to_parent_node_id, "x_m"] / 1000, nodes.loc[r.to_parent_node_id, "y_m"] / 1000]]
                for r in pipes.itertuples()]
    axis.add_collection(LineCollection(segments, colors=P4P["pipe_grey"], linewidths=0.4, zorder=0))
    xy = nodes.loc[sensors]
    squares = axis.scatter(xy.x_m / 1000, xy.y_m / 1000, marker="s", s=70, facecolor="none", edgecolor=P4P["coral"],
                           linewidth=1.2, zorder=4)
    gid(axis, squares, "sensors")
    out = [rows("sensors", "map", xy.x_m / 1000, xy.y_m / 1000, node_id=list(xy.index), role="pressure sensor")]
    part = data[data.estimator.eq(NL)]
    strata = {"O": ("o", 46, "Original nine truths"), "R": ("o", 16, "Retained follow-up truths"),
              "D": ("^", 18, "Pruned dead-end truths"), "S": ("D", 14, "Series-interior truths")}
    for stratum, (marker, size, label) in strata.items():
        block = part[part.stratum.eq(stratum)]
        pos = nodes.loc[block.node_id]
        dots = axis.scatter(pos.x_m / 1000, pos.y_m / 1000, c=block.within500, cmap=P4P_SEQUENTIAL, vmin=0, vmax=1,
                            marker=marker, s=size, edgecolor=P4P["navy"], linewidth=0.9 if stratum == "O" else 0.5, zorder=5)
        gid(axis, dots, f"sites:{stratum}")
        linear = data[data.estimator.eq(LIN)].set_index("node_id").within500.reindex(block.node_id)
        out.append(rows(f"sites:{stratum}", "map", pos.x_m / 1000, pos.y_m / 1000, node_id=block.node_id.to_numpy(),
                        stratum=stratum, within500_nonlinear=block.within500.to_numpy(), ci_low=block.ci_low.to_numpy(),
                        ci_high=block.ci_high.to_numpy(), within500_linear=linear.to_numpy(), n=block.n.to_numpy()))
    axis.set_aspect("equal")
    axis.autoscale()
    axis.set_xlabel("Projected east (km)")
    axis.set_ylabel("Projected north (km)")
    finish_axis(axis, surface=SURFACE)
    colourbar = figure.colorbar(plt.cm.ScalarMappable(norm=plt.Normalize(0, 1), cmap=P4P_SEQUENTIAL), ax=axis, shrink=0.7)
    colourbar.set_label("Within 500 m (nonlinear)")
    colourbar.ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    handles = [Line2D([], [], marker=m, markersize=np.sqrt(s), linestyle="none", markerfacecolor=P4P["azure"],
                      markeredgecolor=P4P["navy"], label=label) for m, s, label in strata.values()]
    handles.append(Line2D([], [], marker="s", markersize=8, linestyle="none", markerfacecolor="none",
                          markeredgecolor=P4P["coral"], label="Pressure sensor (12)"))
    axis.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=2, fontsize=7.5, frameon=False)
    caption = {
        "caption": ("Within-500 m accuracy of the nonlinear estimator at 45 truth sites on projected Parent geometry "
                    "(P=178; 54 trials per site: three states, three headline magnitudes, six noise conditions with "
                    "replicate 0). Large circles are the original nine truths, small circles the 12 retained follow-up "
                    "truths, triangles pruned dead ends and diamonds series interiors. Coral squares mark the 12 "
                    "pressure sensors; four original truths and one retained follow-up truth (PN0082) sit on sensors. "
                    "Linear values and site CIs are in the source "
                    "CSV (the two estimators' maps are nearly identical)."),
        "alt_text": "Network map with pipes in grey, 45 coloured truth markers and 12 sensor squares.",
        "denominators": "54 trials per site and estimator", "uncertainty": BOOT + " (site CIs in source CSV)",
        "qualifications": ["fix of F_map_report: sensors marked, markers defined, one estimator"],
    }
    save(figure, "F_map_fixed", pd.concat(out, ignore_index=True), caption, [map_path, nodes_path, pipes_path, rs.INPUTS["sensor_subsets"]],
         "appendix")


def figure_warm_start() -> None:
    path = ROOT / "results/representation/e5_rungs_clean_20260921/figures/tables/warm_start_threshold.csv"
    table = pd.read_csv(path).sort_values("n_nodes")
    rungs = table.n_nodes.to_numpy()
    figure, axes = plt.subplots(1, 3, figsize=(WIDTH_IN, 2.5), constrained_layout=True)
    out = []
    specs = (("warm_start_retry_rate", "Warm-start retry rate", "{:.0%}", False, P4P["coral"], "o",
              [(0, 6), (8, -10), (0, 6), None, None, None]),
             ("solver_calls_per_eval", "Solver calls per evaluation", "{:.2f}×", False, P4P["navy"], "s",
              [(0, 6), (4, -11), (0, 6), (0, -11), (0, 6), (-8, 0)]),
             ("seconds_per_eval", "Seconds per evaluation (log)", "{:.2g} s", True, P4P["blue"], "o",
              [(4, -11), (-12, 6), (-10, 6), (8, -10), (-10, 6), (-8, 0)]))
    for axis, (column, label, fmt, log, colour, marker, offsets), letter in zip(axes, specs, "abc", strict=True):
        values = table[column].to_numpy(float)
        line = axis.plot(rungs, values, color=colour, marker=marker, markersize=3.8, markeredgecolor=P4P["navy"])[0]
        gid(axis, line, f"{letter}:{column}")
        out.append(rows(f"{letter}:{column}", letter, rungs, values, n_nodes=rungs, quantity=column))
        axis.axvspan(rungs[1], rungs[2], color=P4P["coral"], alpha=0.10, linewidth=0)
        for x, y, offset in zip(rungs, values, offsets, strict=True):
            if offset is None:
                continue
            text = fmt.format(y) + (" (all rungs ≥ 370)" if column == "warm_start_retry_rate" and x == rungs[2] else "")
            axis.annotate(text, (x, y), xytext=offset, textcoords="offset points",
                          ha="right" if offset[0] < 0 else ("left" if offset[0] > 0 else "center"), fontsize=7.5,
                          color=P4P["navy"])
        if log:
            axis.set_yscale("log")
        axis.set_xticks(rungs)
        axis.set_xticklabels([str(r) for r in rungs], rotation=90, fontsize=7.5)
        axis.set_xlabel("Nodes retained")
        axis.set_ylabel(label, fontsize=7.5)
        axis.margins(y=0.18)
        finish_axis(axis, surface=SURFACE, grid_axis="y")
        panel_label(axis, letter, "")
    caption = {
        "caption": ("Warm-start mechanism across the six rungs (ticks at every rung: 179, 275, 370, 466, 561, 770 nodes). "
                    "(a) Probe warm-start retry rate; (b) solver calls per kept evaluation from the production runs; "
                    "(c) estimator seconds per kept evaluation. The shaded band marks the threshold between 275 and 370 "
                    "nodes. Synthetic network, 9 trials per rung."),
        "alt_text": "Three small panels showing a jump between 275 and 370 nodes in retry rate, calls per evaluation and cost.",
        "denominators": "9 trials per rung; probe grid 9 candidates x 5 magnitudes", "uncertainty": "none",
        "qualifications": ["fix of efig06: every rung labelled, label overlap removed, super-title moved to caption"],
    }
    save(figure, "efig06_warm_start_threshold_fixed", pd.concat(out, ignore_index=True), caption, [path], "appendix")


APPENDIX_MAGNITUDES = (0.001, 0.05, 0.20)
APPENDIX_SIGMAS = (0.0, 0.1, 1.0)


def figure_sigma_trimmed() -> None:
    path = rs.SNR / "05_analysis/accuracy_by_cell.csv"
    cells = pd.read_csv(path)
    figure, axes = plt.subplots(1, 3, figsize=(WIDTH_IN, 2.6), sharey=True, constrained_layout=True)
    out = []
    for axis, magnitude, letter in zip(axes, APPENDIX_MAGNITUDES, "abc", strict=True):
        for method in rs.METHODS:
            for metric, style in (("top1", "-"), ("within500", ":")):
                part = cells[(cells.magnitude_fraction.round(6) == magnitude) & (cells.estimator == method)
                             & (cells.metric == metric)].sort_values("sigma_mm")
                noisy, clean = part[part.sigma_mm.gt(0)], part[part.sigma_mm.eq(0)]
                axis.fill_between(noisy.sigma_mm, noisy.low, noisy.high, color=EST[method]["colour"], alpha=0.14, linewidth=0)
                line = axis.plot(noisy.sigma_mm, noisy.value, color=EST[method]["colour"], linestyle=style,
                                 marker=EST[method]["marker"], markersize=2.8, linewidth=1.0,
                                 label=f"{EST[method]['short']}, {'top-1' if metric == 'top1' else 'within 500 m'}")[0]
                gid(axis, line, f"{letter}:{method}:{metric}:noisy")
                dot = axis.plot([0.004], clean.value, color=EST[method]["colour"], marker=EST[method]["marker"],
                                markerfacecolor="white" if metric == "within500" else EST[method]["colour"],
                                markeredgecolor=P4P["navy"], markersize=3.8, linestyle="none")[0]
                gid(axis, dot, f"{letter}:{method}:{metric}:noiseless")
                for label, block, x in (("noisy", noisy, noisy.sigma_mm), ("noiseless", clean, [0.004])):
                    out.append(rows(f"{letter}:{method}:{metric}:{label}", letter, x, block.value, estimator=method, metric=metric,
                                    magnitude_fraction=magnitude, sigma_mm=block.sigma_mm.to_numpy(), tie_low=block.low.to_numpy(),
                                    tie_high=block.high.to_numpy(), ci_low=block.value_ci_low.to_numpy(),
                                    ci_high=block.value_ci_high.to_numpy(), n_trials=block.n_trials.to_numpy()))
        axis.set_xscale("log")
        axis.axvline(0.007, color=P4P["pipe_grey"], linestyle=":", linewidth=0.8)
        axis.xaxis.set_major_locator(FixedLocator([0.004, 0.01, 0.1, 1.0]))
        axis.xaxis.set_minor_formatter(NullFormatter())
        axis.set_xticklabels(["0", "0.01", "0.1", "1"])
        axis.set_xlim(0.003, 1.3)
        axis.set_xlabel("Noise σ (mm)")
        probability_axis(axis, "Accuracy" if letter == "a" else "")
        finish_axis(axis, surface=SURFACE, grid_axis="y")
        panel_label(axis, letter, f"{magnitude:.1%} leak" if magnitude < 0.01 else f"{magnitude:.0%} leak")
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5, frameon=False)
    caption = {
        "caption": ("Accuracy against sensor noise for three leak sizes (0.1%, 5%, 20%), P=178, 27 noiseless or 81 noisy "
                    "trials per cell. Lines are seeded values; shading is the tie interval. The noiseless condition is a "
                    "separate marker at σ = 0 and is not joined to the log-σ axis. Hierarchical CIs are in the source CSV."),
        "alt_text": "Three panels of top-1 and within-500-m accuracy falling with noise for 0.1%, 5% and 20% leaks.",
        "denominators": "27 noiseless / 81 noisy trials per cell and estimator", "uncertainty": "tie interval shaded; CIs in CSV",
        "qualifications": ["trimmed version of F_sigma: 3 magnitudes, top-1 and within 500 m only, noiseless not joined"],
        "evidence_status": "approved prospective descriptive characterisation",
    }
    save(figure, "F_sigma_trimmed", pd.concat(out, ignore_index=True), caption, [path], "appendix")


def figure_density_trimmed() -> None:
    path = rs.SNR / "05_analysis/density_curves.csv"
    curves = pd.read_csv(path)
    curves = curves[curves.magnitude_fraction.round(6).isin(APPENDIX_MAGNITUDES) & curves.sigma_mm.isin(APPENDIX_SIGMAS)
                    & curves.metric.isin(["top1", "within500"])]
    figure, axes = plt.subplots(3, 3, figsize=(WIDTH_IN, 5.2), sharex=True, sharey=True, constrained_layout=True)
    out = []
    for i, magnitude in enumerate(APPENDIX_MAGNITUDES):
        for j, sigma in enumerate(APPENDIX_SIGMAS):
            axis = axes[i, j]
            for method in rs.METHODS:
                for metric, style in (("top1", "-"), ("within500", ":")):
                    part = curves[(curves.magnitude_fraction.round(6) == magnitude) & (curves.sigma_mm == sigma)
                                  & (curves.estimator == method) & (curves.metric == metric)].sort_values("P")
                    axis.fill_between(part.P, part.low, part.high, color=EST[method]["colour"], alpha=0.14, linewidth=0)
                    line = axis.plot(part.P, part.low, color=EST[method]["colour"], linestyle=style, linewidth=0.9,
                                     label=f"{EST[method]['short']}, {'top-1' if metric == 'top1' else 'within 500 m'}")[0]
                    series = f"{i}{j}:{method}:{metric}"
                    gid(axis, line, series)
                    out.append(rows(series, f"{i}{j}", part.P, part.low, estimator=method, metric=metric,
                                    magnitude_fraction=magnitude, sigma_mm=sigma, P=part.P.to_numpy(), tie_high=part.high.to_numpy(),
                                    low_ci_low=part.low_ci_low.to_numpy(), high_ci_high=part.high_ci_high.to_numpy()))
            axis.set_xscale("log")
            axis.set_xticks([1, 10, 178])
            axis.xaxis.set_minor_formatter(NullFormatter())
            axis.set_xticklabels(["1", "10", "178"], fontsize=7.5)
            axis.set_ylim(-0.02, 1.02)
            axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
            finish_axis(axis, surface=SURFACE, grid_axis="y")
            label = "noiseless" if sigma == 0 else f"σ = {sigma:g} mm"
            axis.set_title(f"{magnitude:.1%} leak, {label}" if magnitude < 0.01 else f"{magnitude:.0%} leak, {label}",
                           fontsize=7.5, color=P4P["navy"], loc="left")
            if i == 2:
                axis.set_xlabel("Random pool size P")
            if j == 0:
                axis.set_ylabel("Accuracy")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=7.5, frameon=False)
    caption = {
        "caption": ("Accuracy against random candidate-pool size (truth plus P−1 of 177 others; exact combinatorial tie "
                    "bounds) for three leak sizes and three noise levels. Lines are the pessimistic tie endpoint and "
                    "shading spans to the optimistic endpoint; 27 noiseless or 81 noisy trials per panel and estimator."),
        "alt_text": "Nine small panels of accuracy falling with pool size; noise lowers every curve.",
        "denominators": "27 noiseless / 81 noisy trials per panel and estimator",
        "uncertainty": "tie interval shaded; endpoint CIs in source CSV",
        "qualifications": ["trimmed version of F_dens_snr: 3 magnitudes x sigma in {0, 0.1, 1.0}, no hatching"],
        "evidence_status": "approved prospective descriptive characterisation",
    }
    save(figure, "F_dens_snr_trimmed", pd.concat(out, ignore_index=True), caption, [path], "appendix")


def copy_snr_collapse() -> None:
    """Caption-only fix: byte copies of the original figure plus a corrected caption record."""
    origin = rs.SNR / "06_figures_v3/paper"
    records = []
    for suffix in (".pdf", ".svg", ".png"):
        source = origin / f"F_snr_collapse{suffix}"
        target = FIGURES / f"F_snr_collapse_copy{suffix}"
        rs.require(not target.exists(), "no_overwrite", path=str(target))
        shutil.copyfile(source, target)
        rs.require(rs.sha256(source) == rs.sha256(target), "byte_copy")
        records.append({"path": rs.rel(target), "format": suffix[1:], "sha256": rs.sha256(target), "copied_from": rs.rel(source)})
    support = OUT / "tables/snr_support.csv"
    caption = {
        "figure_id": "F_snr_collapse_copy", "report_slot": "appendix", "surface": SURFACE,
        "caption": ("Accuracy against sensor SNR for all eight leak magnitudes in the fixed SNR bins (byte copy of the "
                    "retained figure). Caution: the magnitude ordering in this figure is a site-composition artefact, "
                    "not a magnitude law. At small magnitudes only sensor-node truths reach high SNR, so high-SNR bins at "
                    "those magnitudes contain one to three sites (see tables/snr_support.csv and tables/sensor_split_snr.csv). "
                    "Do not read the curves as collapsing onto, or separating by, magnitude."),
        "alt_text": "Multi-panel SNR accuracy chart with one line per leak magnitude.",
        "qualifications": ["caption-only fix; plotted values unchanged", "no fitted collapse law or threshold"],
        "evidence_status": "approved prospective descriptive characterisation",
        "sources": [source_record(rs.SNR / "05_analysis/snr_collapse.csv"), source_record(support)],
        "outputs": records, "generator": source_record(Path(__file__)),
    }
    caption_path = FIGURES / "F_snr_collapse_copy.caption.json"
    rs.write_json(caption_path, caption)
    REGISTRY.append({"figure_id": "F_snr_collapse_copy", "slot": "appendix", "caption_json": source_record(caption_path),
                     "source_csv": source_record(rs.SNR / "05_analysis/snr_collapse.csv"), "outputs": records,
                     "plotted_values_max_abs_difference": "not re-plotted (byte copy)"})


# --------------------------------------------------------------------------- run
def run() -> dict:
    rs.environment_gate()
    manifest_path = OUT / "manifest.json"
    rs.require(manifest_path.exists() and (OUT / "tables").exists(), "tables_before_figures")
    rs.require(not FIGURES.exists(), "new_figures_directory_required", path=str(FIGURES))
    FIGURES.mkdir(parents=True)
    apply_p4p_style(SURFACE)
    t = tables()
    all_slices = pd.read_csv(SLICES, low_memory=False)
    headline_slices = all_slices[all_slices.magnitude_fraction.round(6).isin(rs.HEADLINE)]
    figure_f2()
    figure_f4()
    figure_f6(headline_slices)
    figure_f7(t)
    figure_f8(t)
    figure_f9(t)
    figure_s2(headline_slices)
    figure_conditions(all_slices)
    figure_map()
    figure_warm_start()
    copy_snr_collapse()
    figure_sigma_trimmed()
    figure_density_trimmed()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["generators"][rs.rel(Path(__file__))] = rs.sha256(Path(__file__))
    manifest["generators"]["scripts/visual_reports/p4p_figure_style.py"] = rs.sha256(ROOT / "scripts/visual_reports/p4p_figure_style.py")
    manifest["figures"] = {
        "surface": SURFACE, "profile": "docs/FIGURE_GUIDE.md paper and technical report",
        "final_printed_width_mm": round(WIDTH_IN * 25.4, 1), "expected_formats": ["pdf", "svg", "png"], "png_dpi": 350,
        "bbox_policy": "tight_with_0.06_in_pad", "originals_byte_preserved": True,
        "no_rerun_of_locked_tests": True, "no_modification_of_retained_evidence": True,
        "records": REGISTRY,
    }
    for record in REGISTRY:
        for item in (record["caption_json"], record["source_csv"], *record["outputs"]):
            manifest["outputs_sha256"][item["path"]] = item["sha256"]
    rs.write_json(manifest_path, manifest)
    return manifest


def main() -> None:
    global OUT, FIGURES, SOURCE
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT, help="package written by report_support.py")
    args = parser.parse_args()
    OUT, FIGURES, SOURCE = args.out, args.out / "figures", args.out / "figures/source"
    manifest = run()
    print(json.dumps([{"figure": r["figure_id"], "max_abs_difference": r["plotted_values_max_abs_difference"]}
                      for r in manifest["figures"]["records"]], indent=1))


if __name__ == "__main__":
    main()
