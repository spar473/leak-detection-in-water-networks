"""Source-backed SNR characterisation figures with separate surface manifests."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import to_hex  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import PercentFormatter, ScalarFormatter  # noqa: E402
from visual_reports.p4p_figure_style import (  # noqa: E402
    P4P,
    P4P_SEQUENTIAL,
    apply_p4p_style,
    export_figure,
    finish_axis,
)

from representation_study.candidate_density.snr_detectability import OUT  # noqa: E402
from representation_study.candidate_density.snr_inference import FRACTIONS, SIGMAS  # noqa: E402
from representation_study.candidate_density.wrapup_density import METHODS, METRICS, rel, sha256, write_json  # noqa: E402
from representation_study.candidate_density.wrapup_figures import METRIC_STYLE, STYLE  # noqa: E402

MAGNITUDE_STYLE = {f: {"colour": to_hex(P4P_SEQUENTIAL(v)), "marker": marker, "label": f"{100*f:g}%"}
                   for f, v, marker in zip(FRACTIONS, np.linspace(.35, 1, 8), "os^DvPX*", strict=True)}
SIGMA_STYLE = {s: {"colour": P4P["grey_navy"] if s == 0 else to_hex(P4P_SEQUENTIAL(.35 + .65*i/7)),
                  "marker": "os^DvPX*"[i], "label": "Noiseless" if s == 0 else f"{s:g} mm"}
               for i, s in enumerate(SIGMAS)}
FOOTER = "Parent truth; nine selected sites; three states; descriptive\nTie intervals; pale bands: endpoint hierarchical 95% CI envelope"


def axis_accuracy(axis, *, surface, xkind):
    axis.set_ylim(0, 1.025)
    axis.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    if xkind == "snr":
        axis.set_xscale("log")
        axis.set_xlabel("Sensor SNR" if surface == "presentation" else "Sensor SNR (noiseless cells separate)")
    elif xkind == "P":
        axis.set_xscale("log")
        axis.set_xlim(1, 178)
        axis.set_xticks([1, 3, 9, 20, 45, 90, 178])
        axis.xaxis.set_major_formatter(ScalarFormatter())
        axis.set_xlabel("Candidate pool size P")
    else:
        axis.set_xscale("symlog", linthresh=.01)
        axis.set_xticks([0, .01, .1, 1])
        axis.xaxis.set_major_formatter(ScalarFormatter())
        axis.set_xlabel("Sensor noise sigma (mm)")
    finish_axis(axis, surface=surface, grid_axis="y")


def interval_line(axis, group, xcolumn, colour, *, marker=None):
    group = group.sort_values(xcolumn)
    if xcolumn == "snr" and len(group):
        # Explicitly missing bins break lines and bands; no inferred accuracy
        # is drawn across unsupported SNR ranges.
        group = group.set_index("snr_bin", drop=False).reindex(
            range(int(group.snr_bin.min()), int(group.snr_bin.max()) + 1))
    axis.fill_between(group[xcolumn], group.low_ci_low, group.high_ci_high, color=colour, alpha=.045, linewidth=0)
    axis.fill_between(group[xcolumn], group.low, group.high, facecolor="none", edgecolor=colour,
                      hatch="///", alpha=.2, linewidth=0)
    for endpoint, style in (("low", "-"), ("high", "--")):
        axis.plot(group[xcolumn], group[endpoint], color=colour, linestyle=style, marker=marker,
                  markersize=3 if marker else 0, linewidth=1)


def panel_snr(axis, evidence, *, surface, estimator):
    data = evidence["snr"]
    data = data[data.estimator.eq(estimator)]
    for metric in METRICS:
        interval_line(axis, data[data.metric.eq(metric)], "snr", METRIC_STYLE[metric][0], marker=STYLE[estimator]["marker"])
    axis_accuracy(axis, surface=surface, xkind="snr")


def panel_collapse(axis, evidence, *, surface, estimator, metric):
    data = evidence["collapse"]
    data = data[data.estimator.eq(estimator) & data.metric.eq(metric)]
    for fraction, group in data.groupby("magnitude_fraction"):
        style = MAGNITUDE_STYLE[fraction]
        interval_line(axis, group, "snr", style["colour"], marker=style["marker"])
    axis_accuracy(axis, surface=surface, xkind="snr")


def panel_sigma(axis, evidence, *, surface, estimator, fraction):
    data = evidence["cells"]
    data = data[data.estimator.eq(estimator) & data.magnitude_fraction.eq(fraction)]
    for metric in METRICS:
        interval_line(axis, data[data.metric.eq(metric)], "sigma_mm", METRIC_STYLE[metric][0], marker="o")
    axis_accuracy(axis, surface=surface, xkind="sigma")


def panel_density(axis, evidence, *, surface, estimator, fraction):
    data = evidence["density"]
    data = data[data.estimator.eq(estimator) & data.magnitude_fraction.eq(fraction) & data.metric.eq("top1")]
    for sigma, group in data.groupby("sigma_mm"):
        style = SIGMA_STYLE[sigma]
        interval_line(axis, group, "P", style["colour"])
        marked = group[group.P.isin([9, 178])]
        axis.scatter(marked.P, marked.low, color=style["colour"], marker=style["marker"], s=9, zorder=4)
        axis.scatter(marked.P, marked.high, color=style["colour"], marker=style["marker"], s=9, zorder=4)
    axis_accuracy(axis, surface=surface, xkind="P")


def handles(kind):
    if kind == "metrics":
        return [Line2D([], [], color=METRIC_STYLE[m][0], label=METRIC_STYLE[m][2]) for m in METRICS]
    mapping = MAGNITUDE_STYLE if kind == "magnitudes" else SIGMA_STYLE
    return [Line2D([], [], color=s["colour"], marker=s["marker"], label=s["label"]) for s in mapping.values()]


def build_snr(evidence, *, surface):
    figure, axes = plt.subplots(1, 2, figsize=(9, 4.7) if surface == "presentation" else (7.09, 4.7), sharey=True)
    for axis, method in zip(axes, METHODS, strict=True):
        panel_snr(axis, evidence, surface=surface, estimator=method)
        axis.set_title(STYLE[method]["label"], loc="left")
    axes[0].set_ylabel("Accuracy interval")
    figure.legend(handles=handles("metrics"), ncol=3, loc="lower center", bbox_to_anchor=(.5, .12), frameon=False)
    figure.text(.5, .02, FOOTER, ha="center", fontsize=9 if surface == "presentation" else 7)
    figure.subplots_adjust(left=.10, right=.98, top=.90, bottom=.39, wspace=.14)
    return figure


def build_grid(evidence, *, surface, kind, selected=None):
    entries = METRICS if kind == "collapse" else FRACTIONS
    if selected is not None:
        entries = (selected,)
    figure, axes = plt.subplots(len(entries), 2, squeeze=False, sharey=True,
                               figsize=(9, 4.7) if surface == "presentation" else
                               (7.09, 9.8 if kind == "collapse" else 13.5))
    for i, entry in enumerate(entries):
        for j, method in enumerate(METHODS):
            axis = axes[i, j]
            if kind == "collapse":
                panel_collapse(axis, evidence, surface=surface, estimator=method, metric=entry)
                label = METRIC_STYLE[entry][2]
            elif kind == "sigma":
                panel_sigma(axis, evidence, surface=surface, estimator=method, fraction=entry)
                label = f"{100*entry:g}% leak"
            else:
                panel_density(axis, evidence, surface=surface, estimator=method, fraction=entry)
                label = f"{100*entry:g}% leak; top-1"
            if i == 0:
                axis.set_title(STYLE[method]["label"], loc="left")
            if j == 0:
                axis.set_ylabel(label)
            if i < len(entries) - 1:
                axis.set_xlabel("")
    legend_kind = "magnitudes" if kind == "collapse" else ("metrics" if kind == "sigma" else "sigmas")
    footer_bottom = .36 if surface == "presentation" else (.15 if kind == "collapse" else .11)
    figure.legend(handles=handles(legend_kind), ncol=4 if legend_kind != "metrics" else 3,
                  loc="lower center", bbox_to_anchor=(.5, .10 if surface == "presentation" else .035), frameon=False)
    figure.text(.5, .01, FOOTER, ha="center", fontsize=9 if surface == "presentation" else 7)
    figure.subplots_adjust(left=.13 if surface == "presentation" else .10, right=.98,
                           top=.92 if surface == "presentation" else .96, bottom=footer_bottom,
                           hspace=.25 if surface == "presentation" else .15, wspace=.14)
    return figure


SURFACE_BUILDERS = {
    "paper": {"F_snr": build_snr, "F_snr_collapse": ("collapse", None),
              "F_sigma": ("sigma", None), "F_dens_snr": ("density", None)},
    "presentation": {"F_snr": build_snr,
                     **{f"F_collapse_{m}": ("collapse", m) for m in METRICS},
                     **{f"F_sigma_{format(100*f, 'g').replace('.', 'p')}pct": ("sigma", f) for f in FRACTIONS},
                     **{f"F_dens_snr_{format(100*f, 'g').replace('.', 'p')}pct": ("density", f) for f in FRACTIONS}},
}


def build_manifest(out, surface, figures, sources):
    return {"surface": surface, "evidence_status": "approved prospective descriptive characterisation",
            "STYLE": STYLE, "magnitude_style": MAGNITUDE_STYLE, "sigma_style": SIGMA_STYLE,
            "input_sha256": {rel(p): sha256(p) for p in sources},
            "generator": {"path": rel(Path(__file__)), "sha256": sha256(Path(__file__))},
            "analysis_manifest_sha256": sha256(out / "05_analysis/manifest.json"),
            "bootstrap": "2000 draws, seed20260802, state/case/(sigma,repeat), paired across estimators and density",
            "manual_values_used": False, "noiseless_in_finite_snr_bins": False,
            "tie_interval": "solid low, dashed high; hatched span; pale endpoint CI envelope",
            "figures": figures}


def render(out):
    source_names = {"snr": "accuracy_by_snr.csv", "collapse": "snr_collapse.csv",
                    "cells": "accuracy_by_cell.csv", "density": "density_curves.csv"}
    sources = [out / "05_analysis" / name for name in source_names.values()]
    evidence = {key: pd.read_csv(out / "05_analysis" / name) for key, name in source_names.items()}
    support = evidence["collapse"][["estimator", "magnitude_fraction", "snr_bin", "n_trials", "n_sites", "n_states"]].drop_duplicates()
    destination = out / "06_figures_v3"
    destination.mkdir()
    support.to_csv(destination / "snr_bin_support.csv", index=False)
    captions = {
        "snr": "P178 Parent-truth accuracy against geometric mean SNR in the predeclared nonempty bins; "
               "all five metrics and both estimators. Sigma0 is excluded and tabulated separately.",
        "collapse": "Characterisation of SNR collapse: identical fixed SNR bins, all eight magnitudes distinguished "
                    "by colour and marker. No fitted collapse law or hypothesis threshold. "
                    "Bin counts and participating sites/states are in snr_bin_support.csv.",
        "sigma": "Accuracy against sensor sigma, conditional on leak magnitude; all five metrics and both estimators. "
                 "A symlog axis includes the separately labelled zero-noise condition.",
        "density": "Top1 random177 analytic density curves, conditional on magnitude and sigma; truth plus P-1 "
                   "random candidates. P9/P178 markers sit on their own sigma curves. Noiseless is a distinct reference.",
    }
    for surface, builders in SURFACE_BUILDERS.items():
        apply_p4p_style(surface)
        records = []
        for name, builder in builders.items():
            if callable(builder):
                kind = "snr"
                figure = builder(evidence, surface=surface)
            else:
                kind, selected = builder
                figure = build_grid(evidence, surface=surface, kind=kind, selected=selected)
            paths = export_figure(figure, destination / surface / name, surface=surface,
                                  expected_canvas=(9, 4.7) if surface == "presentation" else None)
            records.append({"figure_id": name, "caption": captions[kind] + " " + FOOTER.replace("\n", ". "),
                            "denominators": "4752 trials/estimator overall; 27 noiseless or81 positive-noise/cell; SNR counts saved",
                            "outputs": [{"path": rel(p), "sha256": sha256(p)} for p in paths]})
            plt.close(figure)
        write_json(destination / surface / "manifest.json", build_manifest(out, surface, records, sources))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    render(args.out.resolve())
