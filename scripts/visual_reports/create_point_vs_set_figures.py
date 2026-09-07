#!/usr/bin/env python3
"""Figures for the point-versus-set estimation section.

Five artefacts, in the order the section argues them:

1. ``point_error_ecdf`` -- the full error distribution, not a summary statistic.
   With ambiguity structure the error distribution is bimodal (right region or
   wrong region) and a mean describes nobody, so the ECDF *is* the result.
2. ``cmc_curves`` -- top-k accuracy against k at hop tolerance 0, 1 and 2. The
   vertical gap between the tolerance-0 and tolerance-2 curve is the near-miss
   structure, quantified.
3. ``coverage_burden`` -- the headline. Coverage against metres of survey, with
   the point estimate marked as the k=1 endpoint of every curve. This is the one
   figure that makes point and set estimation commensurable.
4. ``error_decomposition`` -- exact / confusable / genuine-failure shares, with
   the ambiguity-construction sensitivity beside it.
5. ``summary_table`` -- the headline numbers with bootstrap intervals.

Style is inherited from the repository's existing figure module rather than
copied, so this section's figures match every other figure in the project.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from visual_reports.create_rejection_pilot_figures import (  # noqa: E402
    BLUE,
    CORAL,
    GREY_NAVY,
    MAHINA,
    NAVY,
    PIPE_GREY,
    PLUM,
    WHITE,
    clean_axis,
    configure_style,
    figure_title,
    save_pair,
)

# Fixed hue per estimator, assigned once in this order and never cycled. Chosen
# from the repository palette and checked for colour-vision separation: the worst
# all-pairs deuteranope/protanope separation is dE 11.6 against a target of 8, and
# the worst normal-vision separation is 19.3 against a floor of 15. Azure and
# mahina are deliberately not used for lines here -- both fall below 3:1 contrast
# on white, which is legible as a fill but not as a 2px stroke.
METHOD_COLOUR = {
    "nnls_bvls": NAVY,
    "nearest_signature": CORAL,
    "ridge": BLUE,
    "lasso": PLUM,
    "oracle_ml": GREY_NAVY,
}
METHOD_ORDER = ["nnls_bvls", "nearest_signature", "ridge", "lasso", "oracle_ml"]
METHOD_LABEL = {
    "nnls_bvls": "NNLS / BVLS",
    "nearest_signature": "Nearest signature",
    "ridge": "Ridge",
    "lasso": "LASSO (non-negative)",
    "oracle_ml": "Known-magnitude matched filter",
}
# The matched filter is a reference, not a competitor: it consumes the true leak
# magnitude and is drawn dashed in a neutral ink so it never reads as one more
# method the reader could deploy.
#: Short forms for axis ticks, where the full label does not fit without collision.
METHOD_SHORT = {
    "nnls_bvls": "NNLS",
    "nearest_signature": "Nearest sig.",
    "ridge": "Ridge",
    "lasso": "LASSO",
    "oracle_ml": "Matched filter",
}
METHOD_STYLE = {method: "-" for method in METHOD_ORDER}
METHOD_STYLE["oracle_ml"] = (0, (5, 2))
TOLERANCE_STYLE = {0: "-", 1: "--", 2: ":"}


def present_methods(frame: pd.DataFrame) -> list[str]:
    available = set(frame["method"].unique())
    return [method for method in METHOD_ORDER if method in available]


def method_legend(methods: list[str]) -> list[Line2D]:
    return [
        Line2D([], [], color=METHOD_COLOUR[m], linewidth=2.0, linestyle=METHOD_STYLE[m], label=METHOD_LABEL[m])
        for m in methods
    ]


# --- figure 1 ----------------------------------------------------------------


def figure_point_error_ecdf(trials: pd.DataFrame, output: Path) -> None:
    """ECDF of point-estimate hop error, faceted by leak magnitude."""
    fractions = sorted(trials["magnitude_fraction"].unique())
    figure, axes = plt.subplots(1, len(fractions), figsize=(4.1 * len(fractions), 4.0), sharey=True)
    axes = np.atleast_1d(axes)
    methods = present_methods(trials)

    for axis, fraction in zip(axes, fractions):
        panel = trials[trials["magnitude_fraction"] == fraction]
        for method in methods:
            errors = np.sort(panel[panel["method"] == method]["point_error_hop"].to_numpy(dtype=float))
            if errors.size == 0:
                continue
            cumulative = np.arange(1, errors.size + 1) / errors.size
            axis.step(errors, cumulative, where="post", color=METHOD_COLOUR[method],
                      linestyle=METHOD_STYLE[method], linewidth=2.0)
        axis.axvline(0.0, color=PIPE_GREY, linewidth=1.0, zorder=0)
        axis.set_xlim(-0.4, 12)
        axis.set_ylim(0.0, 1.0)
        axis.set_xlabel("Point-estimate error (pipes)")
        axis.set_title(f"leak = {fraction:.0%} of total demand", fontsize=10, color=GREY_NAVY)
        clean_axis(axis)
    axes[0].set_ylabel("Fraction of scenarios at or below")
    axes[-1].legend(handles=method_legend(methods), loc="lower right")

    figure_title(
        figure,
        "Point-estimate error is bimodal, not merely large",
        "Locked-test partition. A step at 0 is an exact hit; the long flat stretch is the wrong-region mode.",
    )
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    save_pair(figure, output, "fig1_point_error_ecdf")


# --- figure 2 ----------------------------------------------------------------


def figure_cmc(cmc: pd.DataFrame, output: Path) -> None:
    """Cumulative match characteristic at three hop tolerances."""
    methods = present_methods(cmc)
    figure, axes = plt.subplots(1, len(methods), figsize=(3.4 * len(methods), 3.8), sharey=True)
    axes = np.atleast_1d(axes)

    for axis, method in zip(axes, methods):
        panel = cmc[cmc["method"] == method]
        for tolerance in (0, 1, 2):
            curve = panel[panel["tolerance_hops"] == tolerance].sort_values("k")
            axis.plot(
                curve["k"],
                curve["match_rate"],
                color=METHOD_COLOUR[method],
                linestyle=TOLERANCE_STYLE[tolerance],
                linewidth=2.0,
            )
        axis.set_xlim(1, 20)
        axis.set_ylim(0.0, 1.02)
        axis.set_xlabel("Candidates examined (k)")
        axis.set_title(METHOD_LABEL[method], fontsize=10, color=GREY_NAVY)
        clean_axis(axis)
    axes[0].set_ylabel("Fraction matched by rank k")
    axes[-1].legend(
        handles=[
            Line2D([], [], color=GREY_NAVY, linestyle=TOLERANCE_STYLE[t], linewidth=2.0, label=label)
            for t, label in ((0, "exact node"), (1, "within 1 pipe"), (2, "within 2 pipes"))
        ],
        loc="lower right",
    )

    figure_title(
        figure,
        "The true node is usually near the top of the ranking",
        "Locked-test partition. The gap between the solid and dotted curve is near-miss structure the exact metric hides.",
    )
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    save_pair(figure, output, "fig2_cmc_curves")


# --- figure 3 ----------------------------------------------------------------


def figure_coverage_burden(curve: pd.DataFrame, output: Path) -> None:
    """The headline: coverage against survey burden, k=1 marked as the point estimate."""
    locked = curve[curve["partition"] == "locked_test"]
    methods = present_methods(locked)

    figure, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.4))

    for method in methods:
        panel = locked[locked["method"] == method].sort_values("k")
        left.plot(
            panel["mean_survey_length_m"],
            panel["coverage"],
            color=METHOD_COLOUR[method],
            linestyle=METHOD_STYLE[method],
            linewidth=2.0,
        )
        first = panel.iloc[0]
        left.scatter(
            [first["mean_survey_length_m"]],
            [first["coverage"]],
            s=64,
            facecolor=WHITE,
            edgecolor=METHOD_COLOUR[method],
            linewidth=2.0,
            zorder=5,
        )
        right.plot(panel["k"], panel["coverage"], color=METHOD_COLOUR[method],
                   linestyle=METHOD_STYLE[method], linewidth=2.0)

    left.set_xlabel("Mean survey burden (metres of pipe)")
    left.set_ylabel("Coverage (leak inside the reported set)")
    left.set_ylim(0.0, 1.02)
    left.annotate(
        "k = 1: the point estimate",
        xy=(locked[locked["k"] == 1]["mean_survey_length_m"].min(), locked[locked["k"] == 1]["coverage"].max()),
        xytext=(0.30, 0.22),
        textcoords="axes fraction",
        color=GREY_NAVY,
        fontsize=9.5,
        arrowprops={"arrowstyle": "->", "color": GREY_NAVY, "linewidth": 1.0},
    )
    clean_axis(left)

    right.set_xlabel("Candidates reported (k)")
    right.set_ylabel("Coverage")
    right.set_xlim(1, 20)
    right.set_ylim(0.0, 1.02)
    right.legend(handles=method_legend(methods), loc="lower right")
    clean_axis(right)

    figure_title(
        figure,
        "Reporting a region recovers most of what the point estimate loses",
        "Locked-test partition. Left: coverage against the metres of pipe a crew would survey. Right: the same curve against set size.",
    )
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    save_pair(figure, output, "fig3_coverage_burden")


# --- figure 4 ----------------------------------------------------------------


def figure_error_decomposition(decomposition: pd.DataFrame, output: Path) -> None:
    """Exact / confusable / genuine-failure shares, plus construction sensitivity.

    Deliberately carries no reference line. The obvious candidate -- the
    known-magnitude matched filter -- is not an upper bound on this data, and
    drawing it as one would assert something the numbers contradict.
    """
    figure, (left, right) = plt.subplots(1, 2, figsize=(11.6, 5.2))

    primary = decomposition[decomposition["construction"] == "sep"]
    methods = present_methods(primary)
    positions = np.arange(len(methods))
    exact = [float(primary[primary["method"] == m]["exact"].iloc[0]) for m in methods]
    confusable = [float(primary[primary["method"] == m]["right_group_wrong_member"].iloc[0]) for m in methods]
    failure = [float(primary[primary["method"] == m]["wrong_group"].iloc[0]) for m in methods]

    # A 2px surface gap between stacked segments keeps the boundaries readable.
    bars = [
        left.bar(positions, exact, color=NAVY, width=0.62, label="Exact node"),
        left.bar(positions, confusable, bottom=exact, color=BLUE, width=0.62, linewidth=2.0,
                 edgecolor=WHITE, label="Inside the truth's confusable set"),
        left.bar(positions, failure, bottom=np.add(exact, confusable), color=PIPE_GREY, width=0.62,
                 linewidth=2.0, edgecolor=WHITE, label="Outside it (genuine failure)"),
    ]
    # Each segment carries its own share. The combined "exact or confusable" figure
    # lives in the report table; stacking it on top of a segment label here reads as
    # if it were that segment's value.
    for position, (bottom, middle, top) in enumerate(zip(exact, confusable, failure)):
        if bottom > 0.06:
            left.text(position, bottom / 2, f"{bottom:.0%}", ha="center", va="center", color=WHITE, fontsize=9.5)
        if middle > 0.06:
            left.text(position, bottom + middle / 2, f"{middle:.0%}", ha="center", va="center",
                      color=WHITE, fontsize=9.5)
        if top > 0.06:
            left.text(position, bottom + middle + top / 2, f"{top:.0%}", ha="center", va="center",
                      color=GREY_NAVY, fontsize=9.5)

    left.set_xticks(positions)
    left.set_xticklabels([METHOD_SHORT[m] for m in methods], rotation=20, ha="right")
    left.set_ylabel("Share of locked-test scenarios")
    left.set_ylim(0.0, 1.0)
    clean_axis(left)

    sensitivity = decomposition[decomposition["construction"] != "sep"]
    constructions = sorted(sensitivity["construction"].unique())
    for method in methods:
        panel = sensitivity[sensitivity["method"] == method]
        values = [
            float(panel[panel["construction"] == c]["collapsed_accuracy"].iloc[0])
            if not panel[panel["construction"] == c].empty
            else np.nan
            for c in constructions
        ]
        right.plot(range(len(constructions)), values, color=METHOD_COLOUR[method],
                   linestyle=METHOD_STYLE[method], linewidth=2.0, marker="o", markersize=6)
    right.set_xticks(range(len(constructions)))
    right.set_xticklabels(constructions, rotation=30, ha="right")
    right.set_ylabel("Share in the truth's group")
    right.set_ylim(0.0, 1.05)
    right.set_title("Sensitivity to the ambiguity construction", fontsize=10, color=GREY_NAVY)
    clean_axis(right)

    # One legend for the whole figure, below both panels: the left panel's segments
    # and the right panel's series are different encodings and must not be merged.
    figure.legend(
        handles=[b for b in bars],
        loc="lower left",
        bbox_to_anchor=(0.06, 0.005),
        frameon=False,
        fontsize=9,
    )
    figure.legend(
        handles=method_legend(methods),
        loc="lower right",
        bbox_to_anchor=(0.98, 0.005),
        frameon=False,
        ncol=2,
        fontsize=9,
    )

    figure_title(
        figure,
        "Most of the residual error is structural, not algorithmic",
        "Left: decomposition against the magnitude-aware separability sets. Right: the same share under cosine constructions.",
    )
    figure.tight_layout(rect=(0, 0.20, 1, 0.91))
    save_pair(figure, output, "fig4_error_decomposition")


# --- figure 6 ----------------------------------------------------------------


def figure_conditioning(conditioning: pd.DataFrame, output: Path) -> None:
    """Exact accuracy against leak size and against model mismatch.

    This is where the linearisation cost becomes visible. Every deployable
    estimator improves as the leak grows, because the signal grows. The
    known-magnitude matched filter gets *worse*, because a larger leak means a
    larger departure from the linear model whose amplitude it has been told to
    assume. The same asymmetry appears under model mismatch. The gap is not a
    ranking of methods, it is a measurement of how far the real forward model sits
    from the linearisation the inverse methods are built on.
    """
    figure, (left, right) = plt.subplots(1, 2, figsize=(10.4, 4.2))

    magnitude = conditioning[conditioning["axis"] == "magnitude_fraction"]
    methods = present_methods(magnitude)
    levels = sorted(float(x) for x in magnitude["level"].unique())
    for method in methods:
        panel = magnitude[magnitude["method"] == method]
        values = [
            float(panel[panel["level"].astype(float) == level]["exact_accuracy"].iloc[0])
            if not panel[panel["level"].astype(float) == level].empty
            else np.nan
            for level in levels
        ]
        left.plot(levels, values, color=METHOD_COLOUR[method], linestyle=METHOD_STYLE[method],
                  linewidth=2.0, marker="o", markersize=7)
    left.set_xticks(levels)
    left.set_xticklabels([f"{level:.0%}" for level in levels])
    left.set_xlabel("Leak size (fraction of total demand)")
    left.set_ylabel("Exact-node accuracy")
    left.set_ylim(0.0, None)
    clean_axis(left)

    mismatch = conditioning[conditioning["axis"] == "is_model_mismatch"]
    order_levels = ["False", "True"]
    positions = np.arange(len(order_levels))
    width = 0.8 / max(len(methods), 1)
    for index, method in enumerate(methods):
        panel = mismatch[mismatch["method"] == method]
        values = [
            float(panel[panel["level"] == level]["exact_accuracy"].iloc[0])
            if not panel[panel["level"] == level].empty
            else np.nan
            for level in order_levels
        ]
        right.bar(
            positions + index * width - 0.4 + width / 2,
            values,
            width=width * 0.88,
            color=METHOD_COLOUR[method],
            edgecolor=WHITE,
            linewidth=1.5,
        )
    right.set_xticks(positions)
    right.set_xticklabels(["Matched parameters", "Model mismatch"])
    right.set_ylabel("Exact-node accuracy")
    right.legend(handles=method_legend(methods), loc="upper right", fontsize=9)
    clean_axis(right)

    figure_title(
        figure,
        "The matched filter degrades where every real estimator improves",
        "Locked-test partition. Its decline with leak size and under mismatch measures linearisation error, not estimator quality.",
    )
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    save_pair(figure, output, "fig6_conditioning")


# --- figure 5 ----------------------------------------------------------------


def figure_summary_table(summary: pd.DataFrame, output: Path) -> None:
    """Render the headline table as a figure so it can drop straight into the report."""
    columns = [
        ("method", "Estimator"),
        ("exact_accuracy", "Exact %"),
        ("within_2_hop", "Within 2 %"),
        ("median_hop_error", "Median hops"),
        ("p90_hop_error", "p90 hops"),
        ("median_true_rank", "Median rank"),
        ("top5_coverage", "Top-5 cov. %"),
        ("top5_burden_m", "Top-5 burden (m)"),
        ("collapsed_accuracy", "Ceiling %"),
    ]
    methods = present_methods(summary)
    body = []
    for method in methods:
        row = summary[summary["method"] == method].iloc[0]
        cells = [METHOD_LABEL[method]]
        for key, _ in columns[1:]:
            value = row.get(key, np.nan)
            if key.endswith("_m"):
                cells.append(f"{value:,.0f}")
            elif "accuracy" in key or "coverage" in key or key == "within_2_hop":
                cells.append(f"{value:.1%}")
            else:
                cells.append(f"{value:.1f}")
        body.append(cells)

    figure, axis = plt.subplots(figsize=(11.2, 1.0 + 0.42 * len(body)))
    axis.axis("off")
    table = axis.table(
        cellText=body,
        colLabels=[label for _, label in columns],
        cellLoc="center",
        loc="center",
    )
    table.auto_set_font_size(False)
    table.set_fontsize(9.5)
    table.scale(1.0, 1.5)
    for (row, _), cell in table.get_celld().items():
        cell.set_edgecolor(PIPE_GREY)
        cell.set_linewidth(0.8)
        if row == 0:
            cell.set_facecolor(NAVY)
            cell.set_text_props(color=WHITE, weight="bold")
        else:
            cell.set_text_props(color=GREY_NAVY)

    figure_title(
        figure,
        "Point, ranked, and set estimation on one locked-test partition",
        "Ceiling is the magnitude-aware separability bound: the share no estimator could improve on with this sensor set.",
        y=0.99,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.86))
    save_pair(figure, output, "fig5_summary_table")


# --- figure 7: error-source decomposition ------------------------------------


def figure_error_source_decomposition(decomposition: pd.DataFrame, output: Path) -> None:
    """Stacked shares of ambiguity, linearisation+mismatch, and noise, per estimator.

    The stack sums to ``1 - accuracy(N1)``: the total shortfall the deployed
    configuration actually experiences. Reading it bottom-up answers the question
    the section needs -- of everything that goes wrong, how much would a quieter
    sensor fix, how much a better forward model, and how much is the sensor
    geometry telling you it cannot distinguish these nodes at all.

    Ambiguity is drawn at the base and in the darkest ink deliberately: it is the
    floor, the part no estimator and no instrument removes, and putting it on top
    would invite reading it as the marginal term.
    """
    panel = decomposition[decomposition["metric"] == "exact_accuracy"]
    methods = [m for m in METHOD_ORDER if m in set(panel["method"])]
    if not methods:
        return

    figure, (left, right) = plt.subplots(1, 2, figsize=(11.6, 5.2), gridspec_kw={"width_ratios": [1.15, 1.0]})
    positions = np.arange(len(methods))
    ambiguity = [float(panel[panel["method"] == m]["ambiguity"].iloc[0]) for m in methods]
    linearisation = [float(panel[panel["method"] == m]["linearisation_and_mismatch"].iloc[0]) for m in methods]
    noise = [float(panel[panel["method"] == m]["noise"].iloc[0]) for m in methods]
    achieved = [float(panel[panel["method"] == m]["n1_all_sources"].iloc[0]) for m in methods]

    # Labelled by what the segment *is* rather than by what it is usually assumed to
    # be. `1 - N3` is everything the estimator fails to recover from the exact linear
    # model with no noise: structural ambiguity for an unbiased estimator, but
    # ambiguity plus shrinkage bias for a penalised one, and the bars for Ridge and
    # LASSO are mostly the second. Calling this segment "structural ambiguity" would
    # attribute those estimators' own regularisation to the sensor geometry.
    left.bar(positions, ambiguity, color=NAVY, width=0.62, label="Unrecovered from the exact linear model")
    left.bar(
        positions, linearisation, bottom=ambiguity, color=BLUE, width=0.62,
        linewidth=2.0, edgecolor=WHITE, label="Linearisation + model mismatch",
    )
    left.bar(
        positions, noise, bottom=np.add(ambiguity, linearisation), color=MAHINA, width=0.62,
        linewidth=2.0, edgecolor=WHITE, label="Sensor noise",
    )
    left.bar(
        positions, achieved, bottom=np.add(np.add(ambiguity, linearisation), noise), color=PIPE_GREY,
        width=0.62, linewidth=2.0, edgecolor=WHITE, label="Exact hits (N1)",
    )

    for position, (base, middle, top) in enumerate(zip(ambiguity, linearisation, noise)):
        if base > 0.06:
            left.text(position, base / 2, f"{base:.0%}", ha="center", va="center", color=WHITE, fontsize=9.5)
        if abs(middle) > 0.06:
            left.text(position, base + middle / 2, f"{middle:.0%}", ha="center", va="center", color=WHITE, fontsize=9.5)
        if abs(top) > 0.06:
            left.text(
                position, base + middle + top / 2, f"{top:.0%}", ha="center", va="center",
                color=GREY_NAVY, fontsize=9.5,
            )

    left.set_xticks(positions)
    left.set_xticklabels([METHOD_SHORT[m] for m in methods], rotation=20, ha="right")
    left.set_ylabel("Share of locked-test scenarios")
    left.set_ylim(0.0, 1.02)
    left.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2)
    clean_axis(left)

    # Right panel: the three arm levels, so the reader can see the stack is a
    # difference of measured quantities rather than a modelled allocation.
    arms = ["n3_ambiguity_only", "n2_no_noise", "n1_all_sources"]
    arm_labels = [
        "Perfect linear model (no noise) N3",
        "Noise removed (nonlinear) N2",
        "As measured (nonlinear + noise) N1",
    ]
    width = 0.26
    for index, (arm, colour, label) in enumerate(zip(arms, (NAVY, BLUE, MAHINA), arm_labels)):
        values = [float(panel[panel["method"] == m][arm].iloc[0]) for m in methods]
        right.bar(positions + (index - 1) * width, values, width=width, color=colour, label=label)

    right.set_xticks(positions)
    right.set_xticklabels([METHOD_SHORT[m] for m in methods], rotation=20, ha="right")
    right.set_ylabel("Exact-node accuracy")
    right.set_ylim(0.0, 1.02)
    right.legend(loc="upper left")
    clean_axis(right)

    figure_title(
        figure,
        "Linearisation and model mismatch dominate, not sensor ambiguity",
        "Locked test. Given the exact linear model and no noise, NNLS recovers the true node in 88% of scenarios "
        "-- Ridge and LASSO's tall dark bars are their own shrinkage, not the network's.",
    )
    figure.tight_layout(rect=(0, 0, 1, 0.90))
    save_pair(figure, output, "fig7_error_source_decomposition")


# --- figure 8: weak-column conditional ---------------------------------------


def figure_weak_column_conditional(conditional: pd.DataFrame, output: Path) -> None:
    """Exact accuracy split by weak-column status, four estimators across four arms.

    One panel per scoring arm, grouped bars per estimator, so the eye compares the
    two strata within an estimator first and the arms second. That is the reading
    order the result needs: the aggregate is the weighted average of the two bars
    beside it, and an estimator whose weak-column bar is on the floor is scoring a
    base rate however tall its aggregate is.
    """
    arm_label = {
        "A0_raw_fit_magnitude_readout": "A0  raw fit, |q| readout",
        "C1_raw_fit_contribution_readout": "C1  raw fit, contribution",
        "C2a_unit_fit_magnitude_readout": "C2a  unit fit, |q| readout",
        "C2b_unit_fit_contribution_readout": "C2b  unit fit, contribution",
    }
    arms = [a for a in arm_label if a in set(conditional["arm"])]
    methods = [m for m in METHOD_ORDER if m in set(conditional["method"]) and m != "oracle_ml"]
    if not arms or not methods:
        return

    figure, axes = plt.subplots(1, len(arms), figsize=(3.3 * len(arms), 4.6), sharey=True)
    axes = np.atleast_1d(axes)
    positions = np.arange(len(methods))
    width = 0.27

    for axis, arm in zip(axes, arms):
        panel = conditional[conditional["arm"] == arm]
        for index, (stratum, colour, label) in enumerate(
            (
                ("strong_column_truth", BLUE, "Strong-column truth"),
                ("weak_column_truth", NAVY, "Weak-column truth"),
            )
        ):
            values = []
            for method in methods:
                match = panel[(panel["method"] == method) & (panel["stratum"] == stratum)]
                values.append(float(match["exact_accuracy"].iloc[0]) if not match.empty else np.nan)
            axis.bar(positions + (index - 0.5) * width, values, width=width, color=colour, label=label)

        # The aggregate is drawn as a tick rather than a third bar: it is not a
        # third measurement, it is the average of the two beside it, and giving it
        # equal visual weight would invite reading it as independent evidence.
        aggregate = []
        for method in methods:
            match = panel[(panel["method"] == method) & (panel["stratum"] == "all")]
            aggregate.append(float(match["exact_accuracy"].iloc[0]) if not match.empty else np.nan)
        axis.scatter(positions, aggregate, marker="_", s=340, color=CORAL, zorder=5, linewidths=2.0,
                     label="Aggregate")

        axis.set_xticks(positions)
        axis.set_xticklabels([METHOD_SHORT[m] for m in methods], rotation=25, ha="right")
        axis.set_title(arm_label[arm], fontsize=10, color=GREY_NAVY)
        axis.set_ylim(0.0, 0.42)
        clean_axis(axis)

    axes[0].set_ylabel("Exact-node accuracy")
    axes[-1].legend(loc="upper right")

    figure_title(
        figure,
        "An aggregate accuracy hides which candidates an estimator can reach",
        "Locked test. Weak-column candidates are 7 of 44 and carry ~16% of scenarios; Ridge's split moves violently between arms.",
    )
    figure.tight_layout(rect=(0, 0, 1, 0.89))
    save_pair(figure, output, "fig8_weak_column_conditional")


def build_summary(points: pd.DataFrame, ranks: pd.DataFrame, curve: pd.DataFrame, decomposition: pd.DataFrame) -> pd.DataFrame:
    """Join the per-method headline numbers used by the table figure."""
    locked_points = points[points["partition"] == "locked_test"]
    locked_ranks = ranks[ranks["partition"] == "locked_test"]
    top5 = curve[(curve["partition"] == "locked_test") & (curve["k"] == 5)]
    ceiling = decomposition[decomposition["construction"] == "sep"]

    summary = locked_points.merge(
        locked_ranks[["method", "median_true_rank", "mrr"]], on="method", how="left"
    )
    summary = summary.merge(
        top5[["method", "coverage", "mean_survey_length_m"]].rename(
            columns={"coverage": "top5_coverage", "mean_survey_length_m": "top5_burden_m"}
        ),
        on="method",
        how="left",
    )
    summary = summary.merge(ceiling[["method", "collapsed_accuracy"]], on="method", how="left")
    return summary


def build(
    package: Path,
    output: Path,
    errsplit_analysis: Path | None = None,
    scoring_confound: Path | None = None,
) -> None:
    configure_style()
    analysis = package / "analysis"
    trials = pd.read_csv(package / "trials.csv.gz")
    locked = trials[trials["partition"] == "locked_test"]

    points = pd.read_csv(analysis / "point_estimation_summary.csv")
    ranks = pd.read_csv(analysis / "rank_estimation_summary.csv")
    cmc = pd.read_csv(analysis / "cmc_curves.csv")
    curve = pd.read_csv(analysis / "coverage_burden_curve.csv")
    decomposition = pd.read_csv(analysis / "error_decomposition.csv")
    conditioning = pd.read_csv(analysis / "conditioning_slices.csv")

    summary = build_summary(points, ranks, curve, decomposition)
    summary.to_csv(analysis / "headline_summary_table.csv", index=False)

    figure_point_error_ecdf(locked, output)
    figure_cmc(cmc, output)
    figure_coverage_burden(curve, output)
    figure_error_decomposition(decomposition, output)
    figure_conditioning(conditioning, output)
    figure_summary_table(summary, output)

    # The two follow-up figures are drawn only when their tables exist, so this
    # script still regenerates the original six from a package that predates them.
    if errsplit_analysis is not None and (errsplit_analysis / "error_decomposition.csv").exists():
        figure_error_source_decomposition(pd.read_csv(errsplit_analysis / "error_decomposition.csv"), output)
    else:
        print("  skipped fig7: no error-decomposition table")
    if scoring_confound is not None and (scoring_confound / "weak_column_conditional.csv").exists():
        figure_weak_column_conditional(pd.read_csv(scoring_confound / "weak_column_conditional.csv"), output)
    else:
        print("  skipped fig8: no weak-column conditional table")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    workstreams = ROOT / "results" / "workstreams"
    default_package = workstreams / "point_vs_set_estimation_v1" / "titahi_bay_gloaming_hill_n45_sensors12"
    parser.add_argument("--package", default=str(default_package))
    parser.add_argument("--output", default=None, help="figure directory; defaults to <package>/figures")
    parser.add_argument(
        "--errsplit-analysis",
        default=str(
            workstreams
            / "point_vs_set_estimation_v1_errsplit"
            / "titahi_bay_gloaming_hill_n45_sensors12__repaired"
            / "analysis"
        ),
    )
    parser.add_argument(
        "--scoring-confound", default=str(workstreams / "point_vs_set_estimation_v1" / "scoring_confound")
    )
    args = parser.parse_args()

    package = Path(args.package)
    output = Path(args.output) if args.output else package / "figures"
    build(package, output, Path(args.errsplit_analysis), Path(args.scoring_confound))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
