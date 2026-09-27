#!/usr/bin/env python3
"""Render the candidate-density study figure suite from retained evidence only.

The module performs no hydraulic solve or localisation inference.  It reads the
frozen candidate-density tables and rung slices, computes only display-level
aggregations, and writes report and slide surfaces plus provenance metadata.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
import scipy
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.hierarchical_bootstrap import (  # noqa: E402
    hierarchical_bootstrap,
    paired_contrast_bootstrap,
)
from visual_reports.create_e1_e5_cross_study_figures import (  # noqa: E402
    METHOD_LABELS,
)
from visual_reports.p4p_figure_style import (  # noqa: E402
    P4P,
    P4P_SEQUENTIAL,
    apply_p4p_style,
    finish_axis,
)

BASE = ROOT / "results/candidate_density/candidate_density_20260921"
TABLES = BASE / "06_tables"
SLICES = BASE / "05_rung_slices/slices_long.csv.gz"
CHAINS = BASE / "03_pilot/chains.json"
PARENT = ROOT / "data/network_design/titahi_bay_gloaming_hill/parent"
EXACT = ROOT / "data/network_design/titahi_bay_gloaming_hill/exact_reduced"
DEFAULT_OUT = BASE / "07_figures"

POOLS = [9, 20, 45, 90, 178]
ESTIMATORS = ["linear_nearest_signature", "nonlinear_one_sparse"]
METHOD_STYLE = {
    "linear_nearest_signature": (P4P["navy"], "o"),
    "nonlinear_one_sparse": (P4P["blue"], "s"),
}
POOL_MARKERS = {9: "o", 20: "s", 45: "^", 90: "D", 178: "v"}
POOL_DASHES = {
    9: "-",
    20: (0, (5, 2)),
    45: (0, (2, 1)),
    90: (0, (6, 2, 1, 2)),
    178: (0, (1, 1)),
}
POOL_RAMP_POSITIONS = dict(zip(POOLS, [0.50, 0.62, 0.74, 0.86, 1.00], strict=True))
POOL_COLOURS = {pool: matplotlib.colors.to_hex(P4P_SEQUENTIAL(position)) for pool, position in POOL_RAMP_POSITIONS.items()}
NEUTRAL = P4P["grey_navy"]
SURFACES = {"report": "paper", "slides": "presentation"}
SIZES = {"report": (7.2, 4.6), "slides": (9.0, 4.7)}
BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 20260802

SOURCES = {
    "top1": TABLES / "point_top1_accuracy.csv",
    "per_chain": TABLES / "point_top1_per_chain.csv",
    "distance": TABLES / "point_distance_error.csv",
    "magnitude": TABLES / "point_magnitude_error.csv",
    "set": TABLES / "set_coverage_burden.csv",
    "set_curve": TABLES / "set_coverage_burden_curve.csv",
    "separability": TABLES / "structural_separability_sets.csv",
    "ties": TABLES / "diagnostic_ties_and_gate_failures.csv",
    "unacceptable": TABLES / "diagnostic_unacceptable_fits.csv",
    "primary": TABLES / "primary_claim.json",
    "h2": TABLES / "h2_separability_spearman.json",
    "low_demand": TABLES / "diagnostic_low_demand_definition.json",
    "tables_manifest": TABLES / "manifest.json",
    "slices": SLICES,
    "slice_manifest": BASE / "05_rung_slices/manifest.json",
    "slice_summary": BASE / "05_rung_slices/slice_summary.json",
    "chains": CHAINS,
    "parent_nodes": PARENT / "parent_nodes.csv",
    "parent_pipes": PARENT / "parent_pipes.csv",
    "sensors": EXACT / "sensor_nodes.csv",
    "truth": EXACT / "leak_candidate_records.csv",
}

EXPECTED_ROWS = {
    "top1": 20,
    "per_chain": 608,
    "distance": 20,
    "magnitude": 20,
    "set": 38,
    "set_curve": 98,
    "separability": 540,
    "ties": 10,
    "unacceptable": 5,
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return str(path.resolve().relative_to(ROOT)).replace("\\", "/")


@dataclass
class Evidence:
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    jsons: dict[str, dict] = field(default_factory=dict)
    hashes: dict[str, str] = field(default_factory=dict)
    slices: pd.DataFrame | None = None
    derived: dict[str, pd.DataFrame] = field(default_factory=dict)

    def __getitem__(self, name: str) -> pd.DataFrame:
        return self.tables[name]


def _require_columns(frame: pd.DataFrame, names: set[str], source: str) -> None:
    missing = sorted(names.difference(frame.columns))
    if missing:
        raise ValueError(f"{source} is missing required columns: {missing}")


def load_evidence(*, include_spatial: bool = True) -> Evidence:
    """Load and validate the frozen plotting sources."""
    evidence = Evidence()
    required = dict(SOURCES)
    if not include_spatial:
        for key in ("chains", "parent_nodes", "parent_pipes", "sensors", "truth"):
            required.pop(key)
    missing = [str(path) for path in required.values() if not path.exists()]
    if missing:
        raise FileNotFoundError(f"Missing retained candidate-density evidence: {missing}")
    for key, path in required.items():
        evidence.hashes[key] = sha256(path)
        if path.suffix == ".csv":
            evidence.tables[key] = pd.read_csv(path, float_precision="round_trip")
        elif path.suffix == ".json":
            evidence.jsons[key] = json.loads(path.read_text(encoding="utf-8"))
    for key, rows in EXPECTED_ROWS.items():
        if len(evidence.tables[key]) != rows:
            raise ValueError(f"{key}: expected {rows} rows, found {len(evidence.tables[key])}")
    _require_columns(
        evidence["top1"],
        {"pool_size", "estimator", "magnitude_band", "top1_accuracy", "chance", "n_trials"},
        "point_top1_accuracy.csv",
    )
    source_chance = evidence["top1"]["chance"].copy()
    exact_chance = 1.0 / evidence["top1"]["pool_size"].astype(int)
    if not np.allclose(source_chance, exact_chance, rtol=0, atol=1e-15):
        raise ValueError("point_top1_accuracy.csv chance differs materially from protocol 1/P")
    evidence["top1"]["chance_source"] = source_chance
    evidence["top1"]["chance"] = exact_chance
    _require_columns(
        evidence["set"],
        {"pool_size", "estimator", "k", "coverage", "burden_m", "n_trials"},
        "set_coverage_burden.csv",
    )
    _require_columns(
        evidence["separability"],
        {"pool_size", "true_parent_node_id", "magnitude_band", "separability_set_size"},
        "structural_separability_sets.csv",
    )
    evidence.slices = pd.read_csv(SLICES, float_precision="round_trip")
    evidence.hashes["slices"] = sha256(SLICES)
    if len(evidence.slices) != 525_312:
        raise ValueError(f"slices_long.csv.gz: expected 525312 rows, found {len(evidence.slices)}")
    _require_columns(
        evidence.slices,
        {
            "pool_size",
            "chain",
            "estimator",
            "case_id",
            "state_id",
            "sigma_mm",
            "replicate",
            "magnitude_fraction",
            "true_parent_node_id",
            "correct",
            "graph_distance_m",
            "relative_magnitude_error",
            "tie_set_size",
            "top10",
        },
        "slices_long.csv.gz",
    )
    return evidence


def assert_environment() -> None:
    expected = ("3.12.10", "2.5.1", "1.18.1")
    actual = (platform.python_version(), np.__version__, scipy.__version__)
    if actual != expected:
        raise RuntimeError(f"Required Python/numpy/scipy {expected}; found {actual}")
    if ".venv" in str(Path(sys.executable)).lower():
        raise RuntimeError("Refusing to render from the repository .venv")


def headline(frame: pd.DataFrame) -> pd.DataFrame:
    return frame[frame["magnitude_band"].eq("headline")].copy()


def set_pool_axis(axis: plt.Axes) -> None:
    axis.set_xscale("log")
    axis.set_xlim(7.5, 210)
    axis.set_xticks(POOLS, labels=[str(p) for p in POOLS])
    axis.minorticks_off()
    axis.set_xlabel("Candidate pool size P")


def style_for(estimator: str) -> tuple[str, str]:
    return METHOD_STYLE[estimator]


def estimator_legend() -> list[Line2D]:
    return [
        Line2D([0], [0], color=style_for(est)[0], marker=style_for(est)[1], label=METHOD_LABELS[est], linewidth=1.8) for est in ESTIMATORS
    ]


def pool_legend() -> list[Line2D]:
    return [Line2D([0], [0], color=POOL_COLOURS[p], marker=POOL_MARKERS[p], linestyle=POOL_DASHES[p], label=f"P={p}") for p in POOLS]


def prepare_display_tables(evidence: Evidence, out: Path) -> None:
    """Create the retained-row aggregations used by post-hoc panels."""
    slices = evidence.slices
    assert slices is not None
    h = slices[slices["magnitude_fraction"].isin([0.05, 0.10, 0.20])].copy()
    bootstrap_rows = []
    for pool in POOLS:
        block = h[h["pool_size"].eq(pool)].copy()
        block["scenario_id"] = block["case_id"]
        block["replicate_id"] = block["sigma_mm"].astype(str) + "|" + block["replicate"].astype(str)
        result = paired_contrast_bootstrap(
            block,
            method_column="estimator",
            method_a="linear_nearest_signature",
            method_b="nonlinear_one_sparse",
            value_column="correct",
            n_resamples=BOOTSTRAP_B,
            seed=BOOTSTRAP_SEED,
        )
        bootstrap_rows.append(
            {
                "posthoc": True,
                "pool_size": pool,
                "contrast": "linear_nearest_signature - nonlinear_one_sparse",
                "difference": result.point_estimate,
                "ci_low": result.ci_low,
                "ci_high": result.ci_high,
                "confidence": result.confidence,
                "resamples_B": result.n_resamples,
                "seed": BOOTSTRAP_SEED,
                "n_states": result.n_states,
                "clustering": "state_id -> case_id -> (sigma_mm, replicate)",
            }
        )
    contrast = pd.DataFrame(bootstrap_rows)

    state = (
        h[h["pool_size"].isin([9, 178])]
        .groupby(["estimator", "state_id", "pool_size"], as_index=False)["correct"]
        .mean()
        .pivot(index=["estimator", "state_id"], columns="pool_size", values="correct")
        .reset_index()
    )
    state["posthoc"] = True
    state["delta_p178_minus_p9"] = state[178] - state[9]
    state = state.rename(columns={9: "top1_p9", 178: "top1_p178"})

    sep = headline(evidence["separability"])
    sep_points = sep.groupby(["pool_size", "true_parent_node_id"], as_index=False)["separability_set_size"].mean()
    acc_points = h.groupby(["pool_size", "estimator", "true_parent_node_id"], as_index=False)["correct"].mean()
    mechanism = acc_points.merge(sep_points, on=["pool_size", "true_parent_node_id"], validate="many_to_one")
    partial_rows = []
    for est, block in mechanism.groupby("estimator", sort=False):
        rx = stats.rankdata(block["separability_set_size"])
        ry = stats.rankdata(block["correct"])
        rz = stats.rankdata(np.log(block["pool_size"]))
        design = np.column_stack([np.ones(len(block)), rz])
        ex = rx - design @ np.linalg.lstsq(design, rx, rcond=None)[0]
        ey = ry - design @ np.linalg.lstsq(design, ry, rcond=None)[0]
        rho = float(np.corrcoef(ex, ey)[0, 1])
        dof = len(block) - 3
        t_value = rho * np.sqrt(dof / max(1e-15, 1.0 - rho**2))
        partial_rows.append(
            {
                "posthoc": True,
                "estimator": est,
                "partial_spearman_rho": rho,
                "p_value_two_sided": float(2 * stats.t.sf(abs(t_value), dof)),
                "n_points": len(block),
                "control": "rank(log(pool_size))",
                "method": "Pearson correlation of ranked-variable residuals",
            }
        )
    partial = pd.DataFrame(partial_rows)

    sep_fraction = sep.groupby("pool_size", as_index=False)["separability_set_size"].mean().sort_values("pool_size")
    sep_fraction["posthoc"] = True
    sep_fraction["fraction_of_pool"] = sep_fraction["separability_set_size"] / sep_fraction["pool_size"]
    c_value = float(
        np.dot(sep_fraction["pool_size"], sep_fraction["separability_set_size"])
        / np.dot(sep_fraction["pool_size"], sep_fraction["pool_size"])
    )
    sep_fraction["through_origin_c"] = c_value

    example = h.sort_values(["estimator", "case_id", "sigma_mm", "replicate", "pool_size", "chain"])
    first = example[example["estimator"].eq("linear_nearest_signature") & example["pool_size"].isin([9, 178])]
    key = first[["case_id", "sigma_mm", "replicate"]].iloc[0]
    chosen = first[
        first["case_id"].eq(key["case_id"]) & first["sigma_mm"].eq(key["sigma_mm"]) & first["replicate"].eq(key["replicate"])
    ].copy()
    chosen.insert(0, "posthoc", True)
    chosen = chosen[
        [
            "posthoc",
            "pool_size",
            "estimator",
            "case_id",
            "state_id",
            "sigma_mm",
            "replicate",
            "true_parent_node_id",
            "top10",
            "burden_k5_m",
            "covered_k5",
        ]
    ]

    posthoc = out / "posthoc_data"
    posthoc.mkdir(parents=True, exist_ok=True)
    payloads = {
        "linear_nonlinear_top1_contrast.csv": contrast,
        "per_state_endpoint_deltas.csv": state,
        "partial_spearman.csv": partial,
        "separability_fraction.csv": sep_fraction,
        "spatial_example_trial.csv": chosen,
    }
    for name, frame in payloads.items():
        frame.to_csv(posthoc / name, index=False, lineterminator="\n")
        evidence.derived[name] = frame
    evidence.derived["mechanism_points"] = mechanism


def endpoint_intervals(evidence: Evidence) -> pd.DataFrame:
    slices = evidence.slices
    assert slices is not None
    h = slices[slices["magnitude_fraction"].isin([0.05, 0.10, 0.20])].copy()
    rows = []
    for pool in [9, 178]:
        for estimator in ESTIMATORS:
            block = h[h["pool_size"].eq(pool) & h["estimator"].eq(estimator)].copy()
            block["scenario_id"] = block["case_id"]
            block["replicate_id"] = block["sigma_mm"].astype(str) + "|" + block["replicate"].astype(str)
            result = hierarchical_bootstrap(
                block,
                lambda x: float(x["correct"].mean()),
                n_resamples=BOOTSTRAP_B,
                seed=BOOTSTRAP_SEED,
            )
            rows.append(
                {
                    "pool_size": pool,
                    "estimator": estimator,
                    "top1_accuracy": result.point_estimate,
                    "ci_low": result.ci_low,
                    "ci_high": result.ci_high,
                }
            )
    return pd.DataFrame(rows)


def panel_accuracy(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    data = headline(evidence["top1"]).sort_values("pool_size")
    endpoints = evidence.derived["endpoint_intervals"]
    for est in ESTIMATORS:
        block = data[data["estimator"].eq(est)]
        colour, marker = style_for(est)
        axis.plot(block["pool_size"], block["top1_accuracy"], color=colour, marker=marker, label=METHOD_LABELS[est], zorder=3)
        middle = block[block["pool_size"].isin([20, 45, 90])]
        axis.fill_between(
            middle["pool_size"], middle["top1_accuracy_p5"], middle["top1_accuracy_p95"], color=colour, alpha=0.14, linewidth=0
        )
        ends = endpoints[endpoints["estimator"].eq(est)]
        axis.errorbar(
            ends["pool_size"],
            ends["top1_accuracy"],
            yerr=[ends["top1_accuracy"] - ends["ci_low"], ends["ci_high"] - ends["top1_accuracy"]],
            fmt="none",
            ecolor=colour,
            capsize=3,
            linewidth=1,
        )
    chance = data.drop_duplicates("pool_size").sort_values("pool_size")
    axis.plot(chance["pool_size"], chance["chance"], color=NEUTRAL, linestyle="--", linewidth=1.2, label="Chance (1/P)")
    set_pool_axis(axis)
    axis.set_ylim(0, 0.66)
    axis.set_ylabel("Top-1 accuracy")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_accuracy_over_chance(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    data = headline(evidence["top1"]).sort_values("pool_size")
    for est in ESTIMATORS:
        block = data[data["estimator"].eq(est)]
        colour, marker = style_for(est)
        ratio = block["top1_accuracy"] / block["chance"]
        axis.plot(block["pool_size"], ratio, color=colour, marker=marker, label=METHOD_LABELS[est])
    set_pool_axis(axis)
    axis.set_yscale("log")
    axis.set_ylabel("Top-1 / chance")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_primary_forest(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    claim = evidence.jsons["primary"]
    margin = float(claim["equivalence_margin"])
    axis.axvspan(-margin, margin, color=NEUTRAL, alpha=0.10)
    axis.axvline(0, color=NEUTRAL, linewidth=1)
    for y, est in enumerate(ESTIMATORS[::-1]):
        values = claim["per_estimator"][est]
        colour, marker = style_for(est)
        point = values["point_estimate"]
        axis.errorbar(
            point, y, xerr=[[point - values["ci_low"]], [values["ci_high"] - point]], fmt=marker, color=colour, capsize=4, markersize=7
        )
        axis.text(values["ci_high"] + 0.008, y + 0.10, "H1 supported", va="center", color=colour)
    axis.set_yticks([0, 1], labels=[METHOD_LABELS[e] for e in ESTIMATORS[::-1]])
    axis.set_xlabel("Δ top-1 accuracy (P=178 − P=9)")
    axis.set_xlim(-0.43, 0.09)
    axis.text(
        0.98,
        0.95,
        "Grey: +/-0.05 equivalence band",
        transform=axis.transAxes,
        ha="right",
        va="top",
        fontsize=plt.rcParams["legend.fontsize"] * 0.82,
    )
    finish_axis(axis, surface=surface, grid_axis="x")


def panel_separability_pool(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    sep = headline(evidence["separability"])
    data = sep.groupby("pool_size", as_index=False)["separability_set_size"].mean().sort_values("pool_size")
    fractions = evidence.derived["separability_fraction.csv"]
    c_value = float(fractions["through_origin_c"].iloc[0])
    axis.plot(data["pool_size"], data["separability_set_size"], color=P4P["navy"], marker="o", label="Mean true-node set")
    axis.plot(POOLS, POOLS, color=NEUTRAL, linestyle="--", label="y = P")
    axis.plot(POOLS, c_value * np.asarray(POOLS), color=P4P["coral"], linestyle=":", label=f"Post-hoc y = {c_value:.2f}P")
    set_pool_axis(axis)
    axis.set_ylabel("Separability-set size")
    axis.legend(loc="upper left")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_accuracy_separability(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    points = evidence.derived["mechanism_points"]
    for est in ESTIMATORS:
        block = points[points["estimator"].eq(est)]
        _, marker = style_for(est)
        for pool in POOLS:
            pblock = block[block["pool_size"].eq(pool)]
            axis.scatter(
                pblock["separability_set_size"],
                pblock["correct"],
                color=POOL_COLOURS[pool],
                marker=marker,
                s=25,
                alpha=0.82,
                edgecolor=P4P["white"],
                linewidth=0.35,
            )
    h2 = evidence.jsons["h2"]["per_estimator"]
    annotation = "\n".join(f"{METHOD_LABELS[e].split()[0]} ρ={h2[e]['spearman_rho']:.3f}" for e in ESTIMATORS)
    axis.text(
        0.03, 0.04, annotation + "\n(confounded with P)", transform=axis.transAxes, fontsize=plt.rcParams["legend.fontsize"], va="bottom"
    )
    axis.set_xlabel("Mean separability-set size")
    axis.set_ylabel("Top-1 accuracy")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_coverage_burden(axis: plt.Axes, evidence: Evidence, *, surface: str, estimator: str) -> None:
    data = evidence["set_curve"]
    for pool in POOLS:
        block = data[data["estimator"].eq(estimator) & data["pool_size"].eq(pool)].sort_values("k")
        axis.plot(
            block["burden_m"],
            block["coverage"],
            color=POOL_COLOURS[pool],
            marker=POOL_MARKERS[pool],
            markevery=max(1, len(block) // 4),
            linestyle=POOL_DASHES[pool],
            markersize=3.5,
        )
        for k in [1, 3, 5, 10]:
            row = block[block["k"].eq(k)]
            if not row.empty:
                axis.scatter(row["burden_m"], row["coverage"], color=POOL_COLOURS[pool], marker=POOL_MARKERS[pool], s=18, zorder=3)
    axis.set_title(METHOD_LABELS[estimator])
    axis.set_xlabel("Mean survey burden (m)")
    axis.set_ylabel("Top-k coverage")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_topk_pool(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    data = evidence["set"]
    dashes = {1: "-", 3: "--", 5: "-.", 10: ":"}
    for est in ESTIMATORS:
        colour, marker = style_for(est)
        for k in [1, 3, 5, 10]:
            block = data[data["estimator"].eq(est) & data["k"].eq(k)].sort_values("pool_size")
            axis.plot(
                block["pool_size"],
                block["coverage"],
                color=colour,
                marker=marker,
                linestyle=dashes[k],
                markersize=3.5,
                alpha=0.92,
                label=f"{METHOD_LABELS[est].split()[0]} k={k}",
            )
    set_pool_axis(axis)
    axis.set_ylabel("Top-k coverage")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_distance_ecdf(axis: plt.Axes, evidence: Evidence, *, surface: str, estimator: str) -> None:
    slices = evidence.slices
    assert slices is not None
    data = slices[slices["estimator"].eq(estimator) & slices["magnitude_fraction"].isin([0.05, 0.10, 0.20])]
    for pool in POOLS:
        values = np.sort(data.loc[data["pool_size"].eq(pool), "graph_distance_m"].dropna().to_numpy())
        y = np.arange(1, len(values) + 1) / len(values)
        axis.step(values, y, where="post", color=POOL_COLOURS[pool], linestyle=POOL_DASHES[pool], label=f"P={pool}")
        median, p90 = np.quantile(values, [0.5, 0.9])
        axis.scatter([median, p90], [0.5, 0.9], color=POOL_COLOURS[pool], marker=POOL_MARKERS[pool], s=18, zorder=3)
    endpoint_n = int(data[data["pool_size"].eq(9)].shape[0])
    chain_n = int(data[data["pool_size"].eq(20)].shape[0])
    axis.text(
        0.98,
        0.04,
        f"n={endpoint_n:,} endpoints\n{chain_n:,} chain-derived rows/rung",
        transform=axis.transAxes,
        ha="right",
        va="bottom",
        fontsize=plt.rcParams["legend.fontsize"] * 0.82,
    )
    axis.set_title(METHOD_LABELS[estimator])
    axis.set_xlabel("Parent pipe-path error (m)")
    axis.set_ylabel("Empirical cumulative probability")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_magnitude_condition(axis: plt.Axes, evidence: Evidence, *, surface: str, magnitude: float) -> None:
    slices = evidence.slices
    assert slices is not None
    data = slices[slices["magnitude_fraction"].eq(magnitude)]
    for est in ESTIMATORS:
        summary = data[data["estimator"].eq(est)].groupby("pool_size", as_index=False)["correct"].mean()
        colour, marker = style_for(est)
        alpha = 0.55 if np.isclose(magnitude, 0.01) else 1.0
        axis.plot(summary["pool_size"], summary["correct"], color=colour, marker=marker, alpha=alpha)
    set_pool_axis(axis)
    label = f"{magnitude:.0%}" + (" — exploratory" if np.isclose(magnitude, 0.01) else "")
    axis.set_title(label, color=NEUTRAL if np.isclose(magnitude, 0.01) else P4P["navy"])
    axis.set_ylim(0, 0.72)
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_noise_heatmap(axis: plt.Axes, evidence: Evidence, *, surface: str, estimator: str) -> None:
    slices = evidence.slices
    assert slices is not None
    data = slices[slices["estimator"].eq(estimator) & slices["magnitude_fraction"].isin([0.05, 0.10, 0.20])]
    matrix = data.pivot_table(index="sigma_mm", columns="pool_size", values="correct", aggfunc="mean")
    matrix = matrix.reindex(index=sorted(matrix.index), columns=POOLS)
    image = axis.imshow(matrix.to_numpy(), aspect="auto", cmap=P4P_SEQUENTIAL, vmin=0.15, vmax=0.70)
    for iy in range(matrix.shape[0]):
        for ix in range(matrix.shape[1]):
            value = matrix.iloc[iy, ix]
            axis.text(
                ix,
                iy,
                f"{value:.2f}",
                ha="center",
                va="center",
                color="white" if value < 0.39 else P4P["navy"],
                fontsize=plt.rcParams["xtick.labelsize"] * 0.78,
            )
    axis.set_xticks(range(len(POOLS)), labels=POOLS)
    axis.set_yticks(range(len(matrix.index)), labels=[f"{v:g}" for v in matrix.index])
    axis.set_xlabel("Candidate pool size P")
    axis.set_ylabel("Noise σ (mm)")
    axis.set_title(METHOD_LABELS[estimator])
    return image


def panel_magnitude_error(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    slices = evidence.slices
    assert slices is not None
    data = slices[slices["magnitude_fraction"].isin([0.05, 0.10, 0.20])]
    for est in ESTIMATORS:
        rows = []
        for pool in POOLS:
            values = data.loc[data["estimator"].eq(est) & data["pool_size"].eq(pool), "relative_magnitude_error"].dropna()
            q1, median, q3 = values.quantile([0.25, 0.5, 0.75])
            rows.append((pool, q1, median, q3))
        values = np.asarray(rows)
        colour, marker = style_for(est)
        axis.plot(values[:, 0], values[:, 2], color=colour, marker=marker, label=METHOD_LABELS[est])
        axis.fill_between(values[:, 0], values[:, 1], values[:, 3], color=colour, alpha=0.14)
    set_pool_axis(axis)
    axis.set_ylabel("Relative magnitude error")
    axis.legend()
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_chain_variability(axis: plt.Axes, evidence: Evidence, *, surface: str, estimator: str) -> None:
    data = headline(evidence["per_chain"])
    data = data[data["estimator"].eq(estimator) & data["pool_size"].isin([20, 45, 90])].copy()
    rng = np.random.default_rng(20260921)
    for xpos, pool in enumerate([20, 45, 90], start=1):
        values = data.loc[data["pool_size"].eq(pool), "top1_accuracy"].to_numpy()
        jitter = rng.uniform(-0.10, 0.10, size=len(values))
        axis.scatter(np.full(len(values), xpos) + jitter, values, color=POOL_COLOURS[pool], marker=POOL_MARKERS[pool], s=12, alpha=0.62)
        axis.boxplot(
            values,
            positions=[xpos],
            widths=0.42,
            showfliers=False,
            boxprops={"color": P4P["navy"]},
            whiskerprops={"color": P4P["navy"]},
            capprops={"color": P4P["navy"]},
            medianprops={"color": P4P["coral"], "linewidth": 1.5},
        )
    axis.set_xticks([1, 2, 3], labels=[20, 45, 90])
    axis.set_xlabel("Candidate pool size P")
    axis.set_ylabel("Chain-level top-1 accuracy")
    axis.set_title(METHOD_LABELS[estimator])
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_location_heterogeneity(axis: plt.Axes, evidence: Evidence, *, surface: str, estimator: str) -> None:
    slices = evidence.slices
    assert slices is not None
    data = slices[slices["estimator"].eq(estimator) & slices["magnitude_fraction"].isin([0.05, 0.10, 0.20])]
    by_location = data.groupby(["true_parent_node_id", "pool_size"], as_index=False)["correct"].mean()
    for _, block in by_location.groupby("true_parent_node_id"):
        block = block.sort_values("pool_size")
        axis.plot(block["pool_size"], block["correct"], color=NEUTRAL, alpha=0.35, linewidth=0.75)
    macro = data.groupby("pool_size", as_index=False)["correct"].mean().sort_values("pool_size")
    colour, marker = style_for(estimator)
    axis.plot(macro["pool_size"], macro["correct"], color=colour, marker=marker, linewidth=2.4, label="Macro mean")
    endpoints = by_location[by_location["pool_size"].eq(178)].sort_values("correct")
    for _, row in pd.concat([endpoints.head(1), endpoints.tail(1)]).iterrows():
        axis.annotate(
            row["true_parent_node_id"],
            (178, row["correct"]),
            xytext=(-5, 3),
            textcoords="offset points",
            ha="right",
            fontsize=plt.rcParams["xtick.labelsize"] * 0.85,
        )
    set_pool_axis(axis)
    axis.set_ylim(0, 0.86)
    axis.set_ylabel("Top-1 accuracy")
    axis.set_title(METHOD_LABELS[estimator])
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_unacceptable(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    data = evidence["unacceptable"].sort_values("pool_size")
    for column, label, colour, marker in [
        ("low_demand_rate", "Declared low-demand stratum", P4P["coral"], "s"),
        ("other_rate", "Other candidates", P4P["navy"], "o"),
    ]:
        axis.plot(data["pool_size"], 100 * data[column], label=label, color=colour, marker=marker)
    set_pool_axis(axis)
    axis.set_ylabel("Unacceptable non-winning fits (%)")
    axis.text(
        0.02,
        0.98,
        "Post-hoc diagnostic\n‘Low demand’ = 45/134 zero-demand nodes\n(ID tie-break)",
        transform=axis.transAxes,
        va="top",
        fontsize=plt.rcParams["legend.fontsize"] * 0.82,
        bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.82, "pad": 1.5},
    )
    axis.legend(loc="lower right")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_ties(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    data = evidence["ties"].sort_values("pool_size")
    for est in ESTIMATORS:
        block = data[data["estimator"].eq(est)]
        colour, marker = style_for(est)
        partial = block["tied_trials"] - block["all_tied_trials"]
        axis.plot(block["pool_size"], block["all_tied_trials"], color=colour, marker=marker, label=f"{METHOD_LABELS[est].split()[0]} full")
        axis.plot(
            block["pool_size"], partial, color=colour, marker=marker, linestyle="--", label=f"{METHOD_LABELS[est].split()[0]} partial"
        )
    set_pool_axis(axis)
    axis.set_ylabel("Tied trials")
    axis.text(0.02, 0.98, "Post-hoc tie taxonomy", transform=axis.transAxes, va="top")
    axis.legend(ncol=2, fontsize=plt.rcParams["legend.fontsize"] * 0.8)
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_posthoc_contrast(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    data = evidence.derived["linear_nonlinear_top1_contrast.csv"]
    axis.axhline(0, color=NEUTRAL, linewidth=1)
    axis.errorbar(
        data["pool_size"],
        data["difference"],
        yerr=[data["difference"] - data["ci_low"], data["ci_high"] - data["difference"]],
        color=P4P["coral"],
        marker="D",
        capsize=3,
    )
    set_pool_axis(axis)
    axis.set_ylabel("Linear − nonlinear top-1")
    axis.set_title("Contrast\n(post-hoc)")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_posthoc_state(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    data = evidence.derived["per_state_endpoint_deltas.csv"]
    axis.axhline(0, color=NEUTRAL, linewidth=1)
    x = np.arange(3)
    states = sorted(data["state_id"].unique())
    for offset, est in zip([-0.10, 0.10], ESTIMATORS, strict=True):
        block = data[data["estimator"].eq(est)].set_index("state_id").loc[states]
        colour, marker = style_for(est)
        axis.scatter(x + offset, block["delta_p178_minus_p9"], color=colour, marker=marker, label=METHOD_LABELS[est])
    axis.set_xticks(x, labels=[str(s) for s in states])
    axis.set_xlabel("Demand state")
    axis.set_ylabel("Endpoint delta")
    axis.set_title("By state\n(post-hoc)")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_posthoc_partial(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    data = evidence.derived["partial_spearman.csv"]
    axis.axvline(0, color=NEUTRAL, linewidth=1)
    for y, est in enumerate(ESTIMATORS[::-1]):
        row = data[data["estimator"].eq(est)].iloc[0]
        colour, marker = style_for(est)
        axis.scatter(row["partial_spearman_rho"], y, color=colour, marker=marker, s=55)
        axis.text(
            row["partial_spearman_rho"] + 0.03,
            y,
            f"ρ={row['partial_spearman_rho']:.2f}\np={row['p_value_two_sided']:.3f}",
            va="bottom" if y == 0 else "top",
        )
    axis.set_yticks([0, 1], labels=["Nonlinear", "Linear"])
    axis.set_xlim(-1, 1)
    axis.set_xlabel("Partial Spearman ρ | log P")
    axis.set_title("Partial rho | log P\n(post-hoc)")
    finish_axis(axis, surface=surface, grid_axis="x")


def _plot_parent_network(axis: plt.Axes, evidence: Evidence) -> pd.DataFrame:
    nodes = evidence["parent_nodes"].set_index("parent_node_id")
    pipes = evidence["parent_pipes"]
    for _, row in pipes.iterrows():
        a = nodes.loc[row["from_parent_node_id"]]
        b = nodes.loc[row["to_parent_node_id"]]
        axis.plot([a["x_m"], b["x_m"]], [a["y_m"], b["y_m"]], color=P4P["pipe_grey"], linewidth=0.35, zorder=0)
    axis.set_aspect("equal")
    axis.axis("off")
    return nodes


def panel_chain_map(axis: plt.Axes, evidence: Evidence, *, surface: str, pool: int) -> None:
    nodes = _plot_parent_network(axis, evidence)
    chains = evidence.jsons["chains"]
    chain0 = next(item for item in chains["chains"] if item["chain_index"] == 0)
    members = chain0["ordered_pools"][str(pool)]
    truth = evidence["truth"]["parent_node_id"].head(9).tolist()
    sensors = evidence["sensors"]["parent_node_id"].tolist()
    pts = nodes.loc[members]
    axis.scatter(
        pts["x_m"],
        pts["y_m"],
        s=14,
        facecolor=P4P["white"],
        edgecolor=P4P["navy"],
        marker="o",
        linewidth=0.7,
        label=f"Chain 0 candidates, P={pool}",
    )
    pts = nodes.loc[truth]
    axis.scatter(pts["x_m"], pts["y_m"], s=46, facecolor=P4P["white"], edgecolor=P4P["white"], marker="D", linewidth=1.4)
    axis.scatter(
        pts["x_m"],
        pts["y_m"],
        s=27,
        facecolor=P4P["coral"],
        edgecolor=P4P["navy"],
        marker="D",
        linewidth=0.8,
        label="9 truth sites",
    )
    pts = nodes.loc[sensors]
    axis.scatter(
        pts["x_m"],
        pts["y_m"],
        s=27,
        facecolor=P4P["azure"],
        edgecolor=P4P["navy"],
        marker="s",
        linewidth=0.8,
        label="12 sensors",
    )
    axis.set_title(f"Chain 0 pool, P={pool}")


def panel_example_top5(axis: plt.Axes, evidence: Evidence, *, surface: str, pool: int) -> None:
    nodes = _plot_parent_network(axis, evidence)
    row = evidence.derived["spatial_example_trial.csv"]
    row = row[row["pool_size"].eq(pool)].iloc[0]
    top5 = json.loads(row["top10"])[:5]
    pts = nodes.loc[top5]
    axis.scatter(
        pts["x_m"],
        pts["y_m"],
        s=30,
        facecolor=P4P["azure"],
        edgecolor=P4P["navy"],
        marker="o",
        linewidth=0.8,
        zorder=3,
    )
    true = nodes.loc[row["true_parent_node_id"]]
    axis.scatter([true["x_m"]], [true["y_m"]], s=84, facecolor=P4P["white"], edgecolor=P4P["white"], marker="D", linewidth=1.8, zorder=4)
    axis.scatter(
        [true["x_m"]],
        [true["y_m"]],
        s=54,
        facecolor=P4P["coral"],
        edgecolor=P4P["navy"],
        marker="D",
        linewidth=1.0,
        zorder=5,
    )
    axis.set_title(f"Illustrative top-5, P={pool}\n{row['burden_k5_m']:.0f} m burden")
    axis.text(0.01, 0.01, "POST-HOC EXAMPLE", transform=axis.transAxes, color=P4P["coral"], fontsize=7, fontweight="bold")


FIGURE_META = {
    "F1": {
        "stem": "F1_accuracy_vs_pool",
        "status": "declared",
        "title": "Accuracy falls with pool size, but far slower than chance",
        "sources": ["top1", "slices"],
        "filters": "headline magnitudes 0.05/0.10/0.20; macro top-1 over nine truth locations",
        "aggregation": (
            "declared table means; P20/45/90 p5-p95 across 50 chains; endpoint "
            "state/case/replicate bootstrap; chance canonicalised to protocol-exact 1/P after "
            "source validation within 1e-15"
        ),
        "uncertainty": "5th-95th chain percentiles at P20/45/90; 95% hierarchical bootstrap CIs at P9/P178 (B=2000, seed=20260802)",
        "n": "1296 trials per estimator at endpoint rungs; 50 chains at P20/P45/P90",
        "caption_draft": (
            "Top-1 accuracy decreases as the exact-reduced candidate pool expands, while its "
            "advantage over 1/P chance increases. Lines are the two fixed estimators; shading is "
            "the 5th-95th percentile across 50 nested chains and endpoint bars are 95% "
            "state-case-replicate bootstrap intervals. Headline magnitudes only; nine truth sites "
            "and 12 sensors are fixed."
        ),
    },
    "F2": {
        "stem": "F2_primary_claim",
        "status": "confirmatory",
        "title": "Both estimators support the pre-declared density effect",
        "sources": ["primary"],
        "filters": "headline magnitudes; paired P178 minus P9 contrast",
        "aggregation": "pre-declared paired hierarchical bootstrap",
        "uncertainty": "95% CI, B=2000, seed=20260802, clustered state→case→(sigma, replicate)",
        "n": "1296 paired trials per pool and estimator; 3 top-level state clusters",
        "caption_draft": (
            "Both estimators lose more than the pre-declared 0.05 margin when the pool expands "
            "from 9 to 178, so H1 is supported. Points are paired differences and bars are 95% "
            "hierarchical bootstrap intervals; the grey band is the +/-0.05 equivalence region. "
            "Inference has only three top-level demand-state clusters."
        ),
    },
    "F3": {
        "stem": "F3_mechanism",
        "status": "declared + labelled post-hoc overlay",
        "title": "The true node competes with a near-constant fraction of each pool",
        "sources": ["separability", "slices", "h2"],
        "filters": "headline magnitudes; 45 pool×truth-location points",
        "aggregation": "mean over states/magnitudes for separability and over retained trial rows for accuracy",
        "uncertainty": "descriptive; no inferential interval",
        "n": "45 points per estimator; nine truth locations at five pools",
        "caption_draft": (
            "Larger pools place more candidates inside the true node's separability set, and "
            "accuracy falls as that set grows. The pre-declared Spearman associations use 45 "
            "pool-by-location points and are confounded with P; the fitted y=cP overlay is "
            "explicitly post-hoc. Headline magnitudes only."
        ),
    },
    "F4": {
        "stem": "F4_set_estimation",
        "status": "declared metrics + post-hoc interpretation",
        "title": "Bigger pools yield cheaper but less reliable top-k surveys",
        "sources": ["set", "set_curve"],
        "filters": "headline magnitudes; k≤min(10,P)",
        "aggregation": "declared macro coverage and mean Parent incident-pipe burden",
        "uncertainty": "curves show declared means; chain uncertainty retained in source tables",
        "n": "1296 trials per endpoint point; 50-chain summaries at P20/P45/P90",
        "caption_draft": (
            "Top-k coverage declines with pool size even as mean survey burden at fixed k becomes "
            "smaller, a post-hoc sign that the selected nodes cluster more tightly in larger "
            "pools. Curves connect k=1-10 and symbols distinguish the five candidate pools. "
            "Burden is Parent incident-pipe length and the candidate universe is exact_reduced."
        ),
    },
    "F5": {
        "stem": "F5_distance_ecdf",
        "status": "declared",
        "title": "Larger search pools shift localisation errors farther away",
        "sources": ["slices", "distance"],
        "filters": "headline magnitudes; all retained rows with finite Parent pipe-path distance",
        "aggregation": "empirical CDF over retained endpoint rows or 50 chain-derived rows",
        "uncertainty": "distributional display; median and p90 markers",
        "n": "1296 rows per endpoint estimator; 64800 chain-derived rows per intermediate rung and estimator",
        "caption_draft": (
            "Distance-error distributions shift right as the candidate pool expands, with "
            "nonlinear one-sparse retaining a smaller upper tail at P=178. Symbols mark each "
            "curve's median and p90; the ECDF uses all retained headline rows. No winning fit "
            "failed its gate."
        ),
    },
    "F6": {
        "stem": "F6_conditions",
        "status": "declared; 0.01 exploratory",
        "title": "The density effect persists across magnitude and noise conditions",
        "sources": ["slices"],
        "filters": "magnitude-specific panels; heatmaps pool headline magnitudes and retain sigma levels",
        "aggregation": "mean correctness over retained rows at each condition",
        "uncertainty": "descriptive cell and line means",
        "n": "condition-dependent; all retained slice rows, 50 chains at intermediate pools",
        "caption_draft": (
            "Accuracy generally falls with pool size across retained magnitudes and noise levels "
            "rather than being driven by one condition. The 1% magnitude panel is greyed and "
            "labelled exploratory; heatmaps pool only the declared 5%, 10% and 20% magnitudes. "
            "Cells are retained-row means."
        ),
    },
    "F7": {
        "stem": "F7_magnitude_error",
        "status": "declared",
        "title": "Magnitude error remains broad as the search pool expands",
        "sources": ["slices", "magnitude"],
        "filters": "headline magnitudes; finite relative magnitude errors",
        "aggregation": "median and interquartile range over retained rows",
        "uncertainty": "IQR ribbon (Q1–Q3), not a confidence interval",
        "n": "1296 endpoint rows and 64800 chain-derived intermediate rows per estimator",
        "caption_draft": (
            "Relative magnitude-error medians change less systematically than localisation "
            "accuracy as the pool expands. Lines show retained-row medians and ribbons show "
            "Q1-Q3, not confidence intervals. Headline magnitudes only; intermediate rungs "
            "include 50 chain-derived versions of each trial."
        ),
    },
    "S1": {
        "stem": "S1_chain_variability",
        "status": "declared diagnostic",
        "title": "Pool size shifts accuracy more than chain composition does",
        "sources": ["per_chain"],
        "filters": "headline magnitudes; P20/P45/P90",
        "aggregation": "one top-1 value per chain and estimator",
        "uncertainty": "all 50 chains plus boxplot quartiles",
        "n": "50 chains per pool and estimator",
        "caption_draft": (
            "The distributions across 50 competitor chains are narrow relative to the "
            "systematic decline across P=20, 45 and 90. Each point is one pre-generated nested "
            "chain and boxes summarise its distribution. Headline magnitudes only."
        ),
    },
    "S2": {
        "stem": "S2_location_heterogeneity",
        "status": "declared diagnostic",
        "title": "All truth sites face the same density pressure, at different levels",
        "sources": ["slices"],
        "filters": "headline magnitudes; grouped by true Parent node",
        "aggregation": "retained-row mean per truth location and macro mean over locations",
        "uncertainty": "descriptive trajectories",
        "n": "nine truth-location trajectories per estimator",
        "caption_draft": (
            "Truth-location accuracy is heterogeneous, but the bold macro trajectory falls with "
            "P for both estimators. Thin lines are the nine fixed Parent truth nodes and labels "
            "identify the lowest and highest P=178 endpoints. Intermediate rungs average over "
            "50 chains."
        ),
    },
    "S3": {
        "stem": "S3_diagnostics",
        "status": "post-hoc diagnostic",
        "title": "Rare fit warnings never changed a winner; tie structure did change",
        "sources": ["unacceptable", "ties", "low_demand"],
        "filters": "all magnitudes for diagnostics; declared low-demand stratum intersected with each pool",
        "aggregation": "declared diagnostic counts/rates; partial ties=tied minus all-tied",
        "uncertainty": "means shown; source tables retain chain p5-p95",
        "n": "1728 nonlinear trials per rung; candidate fits vary with P",
        "caption_draft": (
            "Unacceptable nonlinear fits were rare, non-winning, and never affected a selected "
            "winner; the declared low-demand group is actually 45 of 134 zero-demand candidates "
            "chosen by node-ID tie-break. Partial ties appear at intermediate rungs whereas "
            "endpoint ties are full-pool ties. Both panels are labelled post-hoc diagnostics."
        ),
    },
    "S4": {
        "stem": "S4_posthoc",
        "status": "post-hoc",
        "title": "Nonlinear degrades less; the separability link persists after controlling P",
        "sources": ["slices", "separability"],
        "filters": "headline magnitudes; paired estimator rows; endpoint state splits; 45 mechanism points",
        "aggregation": "paired hierarchical bootstrap; per-state means; ranked residual partial correlation",
        "uncertainty": "contrast 95% CI, B=2000, seed=20260802; other panels descriptive",
        "n": "1296 trial identities per pool; three states; 45 mechanism points per estimator",
        "caption_draft": (
            "The nonlinear estimator increasingly outperforms linear as P grows, all "
            "state-specific endpoint changes remain negative, and the separability association "
            "persists after rank-based control for log P. Paired contrast bars use the same "
            "2,000-resample state-case-replicate bootstrap as H1. Every panel is post-hoc and "
            "does not alter the confirmatory claim."
        ),
    },
    "S5": {
        "stem": "S5_spatial",
        "status": "post-hoc illustrative",
        "title": "Larger pools add distributed competitors but can concentrate top-five surveys",
        "sources": ["chains", "parent_nodes", "parent_pipes", "sensors", "truth", "slices"],
        "filters": "chain 0 P20/P45; first stable-sorted linear headline trial at P9/P178",
        "aggregation": "none beyond deterministic example selection and top-five truncation",
        "uncertainty": "illustrative only; no interval",
        "n": "770 Parent nodes, 12 sensors, nine truth sites; one labelled post-hoc example trial",
        "caption_draft": (
            "Chain 0 spreads added competitors across the Parent network, while the deterministic "
            "illustrative trial's P=178 top-five set occupies less incident-pipe length than its "
            "P=9 counterpart. Sensors, truth sites and pool memberships come from retained "
            "network and chain files. The trial is the first stable-sorted linear headline row "
            "and is labelled post-hoc, not selected for effect size."
        ),
    },
}


def _new_figure(surface: str, nrows: int, ncols: int, *, height_scale: float = 1.0):
    apply_p4p_style(SURFACES[surface])
    width, height = SIZES[surface]
    fig, axes = plt.subplots(nrows, ncols, figsize=(width, height * height_scale), squeeze=False)
    return fig, axes


def _slide_title(fig: plt.Figure, surface: str, text: str) -> None:
    if surface == "slides":
        fig.suptitle(text, x=0.04, ha="left", fontsize=16, fontweight="bold", color=P4P["navy"])


def build_f1(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 1, 2)
    panel_accuracy(ax[0, 0], e, surface=SURFACES[surface])
    panel_accuracy_over_chance(ax[0, 1], e, surface=SURFACES[surface])
    ax[0, 0].legend(fontsize=plt.rcParams["legend.fontsize"] * 0.8)
    ax[0, 0].text(-0.15, 1.03, "(a)", transform=ax[0, 0].transAxes, fontweight="bold")
    ax[0, 1].text(-0.15, 1.03, "(b)", transform=ax[0, 1].transAxes, fontweight="bold")
    _slide_title(fig, surface, FIGURE_META["F1"]["title"])
    return fig


def build_f2(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 1, 1, height_scale=0.72)
    panel_primary_forest(ax[0, 0], e, surface=SURFACES[surface])
    _slide_title(fig, surface, FIGURE_META["F2"]["title"])
    return fig


def build_f3(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 1, 2)
    panel_separability_pool(ax[0, 0], e, surface=SURFACES[surface])
    panel_accuracy_separability(ax[0, 1], e, surface=SURFACES[surface])
    fig.legend(
        handles=pool_legend() + estimator_legend(),
        ncol=4,
        fontsize=plt.rcParams["legend.fontsize"] * 0.72,
        loc="lower center",
        bbox_to_anchor=(0.5, 0.01),
    )
    _slide_title(fig, surface, FIGURE_META["F3"]["title"])
    return fig


def build_f4(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 2, 2, height_scale=1.55)
    panel_coverage_burden(ax[0, 0], e, surface=SURFACES[surface], estimator=ESTIMATORS[0])
    panel_coverage_burden(ax[0, 1], e, surface=SURFACES[surface], estimator=ESTIMATORS[1])
    panel_topk_pool(ax[1, 0], e, surface=SURFACES[surface])
    ax[1, 1].axis("off")
    small = plt.rcParams["legend.fontsize"] * 0.68
    pool_key = ax[1, 1].legend(handles=pool_legend(), loc="upper center", ncol=3, title="Pool identity", fontsize=small)
    ax[1, 1].add_artist(pool_key)
    estimator_key = ax[1, 1].legend(handles=estimator_legend(), loc="center", ncol=1, title="Estimator identity", fontsize=small)
    ax[1, 1].add_artist(estimator_key)
    k_key = [Line2D([0], [0], color=NEUTRAL, linestyle=style, label=f"k={k}") for k, style in {1: "-", 3: "--", 5: "-.", 10: ":"}.items()]
    ax[1, 1].legend(handles=k_key, loc="lower center", ncol=2, title="Top-k line style", fontsize=small)
    _slide_title(fig, surface, FIGURE_META["F4"]["title"])
    return fig


def build_f5(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 1, 2)
    for index, est in enumerate(ESTIMATORS):
        panel_distance_ecdf(ax[0, index], e, surface=SURFACES[surface], estimator=est)
    ax[0, 1].legend(handles=pool_legend(), loc="upper left", fontsize=plt.rcParams["legend.fontsize"] * 0.78)
    _slide_title(fig, surface, FIGURE_META["F5"]["title"])
    return fig


def build_f6(e: Evidence, surface: str):
    apply_p4p_style(SURFACES[surface])
    width, height = SIZES[surface]
    fig = plt.figure(figsize=(width, height * 1.55))
    grid = fig.add_gridspec(2, 4)
    top_axes = [fig.add_subplot(grid[0, index]) for index in range(4)]
    for index, magnitude in enumerate([0.01, 0.05, 0.10, 0.20]):
        panel_magnitude_condition(top_axes[index], e, surface=SURFACES[surface], magnitude=magnitude)
        top_axes[index].set_xlabel("")
        if index:
            top_axes[index].set_ylabel("")
    heat_axes = [fig.add_subplot(grid[1, 0:2]), fig.add_subplot(grid[1, 2:4])]
    panel_noise_heatmap(heat_axes[0], e, surface=SURFACES[surface], estimator=ESTIMATORS[0])
    panel_noise_heatmap(heat_axes[1], e, surface=SURFACES[surface], estimator=ESTIMATORS[1])
    top_axes[0].legend(
        handles=estimator_legend(),
        loc="upper right",
        fontsize=plt.rcParams["legend.fontsize"] * 0.66,
    )
    _slide_title(fig, surface, FIGURE_META["F6"]["title"])
    return fig


def build_f7(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 1, 1, height_scale=0.82)
    panel_magnitude_error(ax[0, 0], e, surface=SURFACES[surface])
    _slide_title(fig, surface, FIGURE_META["F7"]["title"])
    return fig


def build_s1(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 1, 2)
    for index, est in enumerate(ESTIMATORS):
        panel_chain_variability(ax[0, index], e, surface=SURFACES[surface], estimator=est)
    _slide_title(fig, surface, FIGURE_META["S1"]["title"])
    return fig


def build_s2(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 1, 2)
    for index, est in enumerate(ESTIMATORS):
        panel_location_heterogeneity(ax[0, index], e, surface=SURFACES[surface], estimator=est)
    _slide_title(fig, surface, FIGURE_META["S2"]["title"])
    return fig


def build_s3(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 1, 2)
    panel_unacceptable(ax[0, 0], e, surface=SURFACES[surface])
    panel_ties(ax[0, 1], e, surface=SURFACES[surface])
    _slide_title(fig, surface, FIGURE_META["S3"]["title"])
    return fig


def build_s4(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 1, 3)
    panel_posthoc_contrast(ax[0, 0], e, surface=SURFACES[surface])
    panel_posthoc_state(ax[0, 1], e, surface=SURFACES[surface])
    panel_posthoc_partial(ax[0, 2], e, surface=SURFACES[surface])
    _slide_title(fig, surface, FIGURE_META["S4"]["title"])
    return fig


def build_s5(e: Evidence, surface: str):
    fig, ax = _new_figure(surface, 2, 2, height_scale=1.45)
    panel_chain_map(ax[0, 0], e, surface=SURFACES[surface], pool=20)
    panel_chain_map(ax[0, 1], e, surface=SURFACES[surface], pool=45)
    panel_example_top5(ax[1, 0], e, surface=SURFACES[surface], pool=9)
    panel_example_top5(ax[1, 1], e, surface=SURFACES[surface], pool=178)
    ax[0, 0].legend(loc="lower left", fontsize=plt.rcParams["legend.fontsize"] * 0.72)
    _slide_title(fig, surface, FIGURE_META["S5"]["title"])
    return fig


SURFACE_BUILDERS = {
    "report": {
        "F1": build_f1,
        "F2": build_f2,
        "F3": build_f3,
        "F4": build_f4,
        "F5": build_f5,
        "F6": build_f6,
        "F7": build_f7,
        "S1": build_s1,
        "S2": build_s2,
        "S3": build_s3,
        "S4": build_s4,
        "S5": build_s5,
    },
    "slides": {
        "F1": build_f1,
        "F2": build_f2,
        "F3": build_f3,
        "F4": build_f4,
        "F5": build_f5,
        "F6": build_f6,
        "F7": build_f7,
        "S1": build_s1,
        "S2": build_s2,
        "S3": build_s3,
        "S4": build_s4,
        "S5": build_s5,
    },
}


def export_figure(fig: plt.Figure, stem: Path) -> list[Path]:
    stem.parent.mkdir(parents=True, exist_ok=True)
    pdf = stem.with_suffix(".pdf")
    png = stem.with_suffix(".png")
    deterministic = datetime(2026, 9, 22, tzinfo=timezone.utc)
    fig.savefig(
        pdf,
        bbox_inches="tight",
        pad_inches=0.06,
        metadata={"CreationDate": deterministic, "ModDate": deterministic, "Creator": "P4P candidate-density figures.py"},
    )
    fig.savefig(png, dpi=300, bbox_inches="tight", pad_inches=0.06, metadata={"Software": "P4P candidate-density figures.py"})
    return [pdf, png]


def png_size(path: Path) -> list[int]:
    header = path.read_bytes()[16:24]
    return [int.from_bytes(header[:4], "big"), int.from_bytes(header[4:], "big")]


def build_manifest(out: Path, evidence: Evidence, figures: list[dict]) -> dict:
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    protocols = [
        ROOT / "docs/CANDIDATE_DENSITY_PREDECLARATION.md",
        ROOT / "docs/CANDIDATE_DENSITY_ADDENDUM_01.md",
        ROOT / "docs/CANDIDATE_DENSITY_ADDENDUM_02.md",
    ]
    return {
        "schema_version": 1,
        "suite": "candidate_density_20260921_figures",
        "generated_from_retained_evidence_only": True,
        "no_inference_or_hydraulic_rerun": True,
        "environment": {
            "python_executable": sys.executable,
            "python_version": platform.python_version(),
            "numpy": np.__version__,
            "scipy": scipy.__version__,
            "pandas": pd.__version__,
            "matplotlib": matplotlib.__version__,
        },
        "commit": commit,
        "protocol_documents": [{"path": relative(path), "sha256": sha256(path)} for path in protocols],
        "design_contract": {
            "surfaces": list(SURFACE_BUILDERS),
            "formats": ["pdf", "png"],
            "png_dpi": 300,
            "palette": "UoA/P4P tokens: Navy and Blue estimator identities; canonical White-Azure-Navy ordered pool ramp",
            "report_titles": "caption carries message; no figure-level supertitle",
            "slide_titles": "assertion-style figure title",
        },
        "posthoc_data": [
            {
                "path": relative(out / "posthoc_data" / name),
                "sha256": sha256(out / "posthoc_data" / name),
                "posthoc": True,
                "rows": len(frame),
            }
            for name, frame in evidence.derived.items()
            if name.endswith(".csv")
        ],
        "figures": figures,
    }


def write_metadata(out: Path, evidence: Evidence, figure_id: str, outputs: list[Path]) -> dict:
    meta = FIGURE_META[figure_id]
    record = {
        "figure_id": figure_id,
        "status": meta["status"],
        "sources": [{"path": relative(SOURCES[key]), "sha256": evidence.hashes[key]} for key in meta["sources"]],
        "filters": meta["filters"],
        "aggregation": meta["aggregation"],
        "uncertainty": meta["uncertainty"],
        "n_per_plotted_point": meta["n"],
        "caption_draft": meta["caption_draft"],
        "outputs": [
            {
                "path": relative(path),
                "format": path.suffix.lstrip("."),
                **({"dpi": 300, "pixel_dimensions": png_size(path)} if path.suffix == ".png" else {"vector": True}),
            }
            for path in outputs
        ],
        "generator": {"path": relative(Path(__file__)), "sha256": sha256(Path(__file__))},
    }
    path = out / f"{figure_id}.json"
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    record["metadata_path"] = relative(path)
    record["metadata_sha256"] = sha256(path)
    return record


def render(out: Path, surfaces: list[str]) -> None:
    assert_environment()
    evidence = load_evidence(include_spatial=True)
    out.mkdir(parents=True, exist_ok=True)
    prepare_display_tables(evidence, out)
    evidence.derived["endpoint_intervals"] = endpoint_intervals(evidence)
    records = []
    for figure_id in FIGURE_META:
        outputs = []
        for surface in surfaces:
            fig = SURFACE_BUILDERS[surface][figure_id](evidence, surface)
            top = 0.78 if surface == "slides" else 0.97
            bottom = 0.28 if figure_id == "F3" else 0.13
            wspace = 0.55 if figure_id == "S4" else 0.32
            fig.subplots_adjust(left=0.10, right=0.95, bottom=bottom, top=top, wspace=wspace, hspace=0.42)
            stem = out / f"{FIGURE_META[figure_id]['stem']}_{surface}"
            outputs.extend(export_figure(fig, stem))
            plt.close(fig)
        records.append(write_metadata(out, evidence, figure_id, outputs))
    manifest = build_manifest(out, evidence, records)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--surface", choices=["all", *SURFACE_BUILDERS], default="all")
    args = parser.parse_args()
    surfaces = list(SURFACE_BUILDERS) if args.surface == "all" else [args.surface]
    render(args.out.resolve(), surfaces)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
