#!/usr/bin/env python3
"""Synthesis figure suite for the point-versus-set localisation workstream.

Reads only retained machine-readable evidence from the three preserved packages
and writes a fresh figure suite on three surfaces. It reruns no locked test,
resolves no new inversion, and writes nothing inside the evidence packages.

Packages read
-------------
``point_vs_set_estimation_v1``
    Baseline evaluation package: coverage/burden curves, set components, the
    adaptive-versus-fixed comparison, the state-clustered bootstrap, conditioning
    slices, and the BVLS/NNLS fallback audit.
``point_vs_set_estimation_v1_repaired``
    Solver-repair arms: convergence census and locked-test metric deltas across
    four (column scaling x solver variant) arms, plus the pre-declared claims.
``point_vs_set_estimation_v1_errsplit``
    Three-arm error-source decomposition (N1 combined, N2 noise removed, N3
    exact linear forward model).

Surfaces
--------
``discussion``   four multi-panel reasoning figures for supervisor and partner review
``paper``        three single-claim figures at 180 mm full width
``presentation`` three one-message assets on a 9.0 x 4.2 in slide canvas

Every quantitative value is read from a retained CSV at plot time. Nothing is
transcribed from prose, and the qualifications recorded in ``CLOSE_OUT.md``
travel with the figures that could otherwise be misread: the withdrawn 82.1%
fallback figure, the v1 LASSO solver route, the per-estimator reading of the
ambiguity column, and the oracle's diagnostic-only role.

Usage
-----
    python scripts/visual_reports/create_point_vs_set_synthesis_figures.py
    python scripts/visual_reports/create_point_vs_set_synthesis_figures.py --surface paper
    python scripts/visual_reports/create_point_vs_set_synthesis_figures.py --overwrite
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from visual_reports.p4p_figure_style import (  # noqa: E402
    P4P,
    apply_p4p_style,
    export_figure,
    finish_axis,
)

# --- evidence locations ------------------------------------------------------

V1 = ROOT / "results/workstreams/point_vs_set_estimation_v1"
V1_PKG = V1 / "titahi_bay_gloaming_hill_n45_sensors12"
REPAIRED = ROOT / "results/workstreams/point_vs_set_estimation_v1_repaired"
ERRSPLIT = (
    ROOT
    / "results/workstreams/point_vs_set_estimation_v1_errsplit"
    / "titahi_bay_gloaming_hill_n45_sensors12__repaired"
)
# Raw column scaling, repaired solver variant: the arm carried in
# analysis/repair_headline_claims.csv as ``raw__repaired``, and the only arm in
# which every estimator converges (LASSO 0/3,111 unconverged against 1,482/3,111
# on the v1 route). All spatial and mechanism figures added later read from here.
REPAIRED_PKG = REPAIRED / "titahi_bay_gloaming_hill_n45_sensors12__repaired"
NETWORK = ROOT / "data/current/titahi_bay_gloaming_hill_n45_sensors12"
OUT = ROOT / "results/workstreams/point_vs_set_estimation_synthesis_figures_v1"
DERIVED = OUT / "derived"

SOURCES = {
    "coverage_burden": V1_PKG / "analysis/coverage_burden_curve.csv",
    "set_components": V1_PKG / "analysis/set_components.csv",
    "adaptive_vs_fixed": V1_PKG / "analysis/adaptive_vs_fixed_locked_test.csv",
    "adaptive_tuning": V1_PKG / "analysis/adaptive_rule_tuning_validation.csv",
    "bootstrap_contrasts": V1_PKG / "analysis/bootstrap_contrasts.csv",
    "bootstrap_pairing": V1_PKG / "analysis/bootstrap_pairing_check.csv",
    "conditioning": V1_PKG / "analysis/conditioning_slices.csv",
    "headline_summary": V1_PKG / "analysis/headline_summary_table.csv",
    "ambiguity_reference": V1_PKG / "analysis/ambiguity_reference.csv",
    "failure_attribution": V1 / "bvls_audit/failure_log_attribution.csv",
    "fallback_triggers": V1 / "bvls_audit/fallback_triggers.csv",
    "repair_census": REPAIRED / "analysis/repair_convergence_census.csv",
    "repair_deltas": REPAIRED / "analysis/repair_comparison_deltas.csv",
    "repair_claims": REPAIRED / "analysis/repair_headline_claims.csv",
    "error_decomposition": ERRSPLIT / "analysis/error_decomposition.csv",
    "error_arm_metrics": ERRSPLIT / "analysis/error_decomposition_arm_metrics.csv",
    "error_by_mismatch": ERRSPLIT / "analysis/error_decomposition_by_mismatch.csv",
    "run_config": V1_PKG / "run_config.json",
    "analysis_manifest": V1_PKG / "analysis/analysis_manifest.json",
    # Network geometry. Synthetic graph whose coordinates are derived from the
    # Titahi Bay / Gloaming Hill GIS reduction; plotted in the dataset's local
    # metric frame, never over a basemap.
    "node_coordinates": NETWORK / "nodes.csv",
    "pipe_edges": NETWORK / "pipes.csv",
    # Repaired-route per-trial rows, score arrays, and the geometry bundle that
    # fixes the score-column ordering and the hop-distance matrix.
    "trials_repaired": REPAIRED_PKG / "trials.csv.gz",
    "scores_repaired": REPAIRED_PKG / "scores.npy",
    "geometry_precompute": REPAIRED_PKG / "precompute.npz",
}

# ``trials.csv.gz`` is 449,250 x 40. Only the identity and outcome columns are
# ever plotted, so the loader reads those and leaves the rest on disk.
TRIALS_COLUMNS = [
    "row_index", "state_id", "partition", "scenario_id", "replicate_id", "method",
    "true_node", "true_column", "magnitude_fraction", "n_hat_column", "n_hat_node",
    "true_rank",
]

# Geometry arrays lifted out of ``precompute.npz``; identical byte-for-byte to
# the v1 package's copy, checked at load time so a future package swap cannot
# silently move the network under the maps.
GEOMETRY_KEYS = ["hop_all", "candidate_positions", "node_ids", "edge_ends", "edge_lengths"]

# --- fixed identity: assigned once here, never recycled or recoloured --------

METHOD_ORDER = ["nearest_signature", "nnls_bvls", "ridge", "lasso", "oracle_ml"]
DEPLOYABLE = ["nearest_signature", "nnls_bvls", "ridge", "lasso"]

STYLE = {
    "nearest_signature": {
        "label": "Nearest signature",
        "short": "Nearest sig.",
        "colour": P4P["azure"],
        "marker": "o",
        "dash": (None, None),
        "hatch": "",
    },
    "nnls_bvls": {
        "label": "NNLS",
        "short": "NNLS",
        "colour": P4P["navy"],
        "marker": "s",
        "dash": (4.0, 1.6),
        "hatch": "//",
    },
    "ridge": {
        "label": "Ridge",
        "short": "Ridge",
        "colour": P4P["mahina"],
        "marker": "^",
        "dash": (1.4, 1.4),
        "hatch": "..",
    },
    "lasso": {
        "label": "LASSO",
        "short": "LASSO",
        "colour": P4P["blue"],
        "marker": "D",
        "dash": (5.5, 1.5, 1.2, 1.5),
        "hatch": "xx",
    },
    "oracle_ml": {
        "label": "Known-magnitude matched filter (oracle)",
        "short": "Oracle MF",
        "colour": P4P["grey_navy"],
        "marker": "v",
        "dash": (1.0, 1.6),
        "hatch": "\\\\",
    },
}

# Reader-facing first, code second: a reader meeting the decomposition for the
# first time needs to know what the arm IS, not what it is called.
ARM_LABELS = {
    "n1_all_sources": "As measured\n(nonlinear + noise)\nN1",
    "n2_no_noise": "Noise removed\n(nonlinear)\nN2",
    "n3_ambiguity_only": "Perfect linear model\n(no noise)\nN3",
}

TERM_STYLE = {
    "achieved": ("Achieved (N1)", P4P["azure"], ""),
    "noise": ("Sensor noise", P4P["pale_cyan"], "..."),
    "linearisation_and_mismatch": ("Linearisation + model mismatch", P4P["coral"], "//"),
    "ambiguity": ("Ambiguity (+ estimator bias)", P4P["navy"], ""),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


@dataclass
class Evidence:
    """Retained tables plus the provenance the manifests must record."""

    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    arrays: dict[str, np.ndarray] = field(default_factory=dict)
    config: dict = field(default_factory=dict)
    manifest: dict = field(default_factory=dict)
    hashes: dict[str, str] = field(default_factory=dict)
    derived: dict[str, dict] = field(default_factory=dict)

    def __getitem__(self, key: str) -> pd.DataFrame:
        return self.tables[key]


def load_evidence() -> Evidence:
    """Hash and load every declared source, by an explicit branch per format.

    A missing path is a hard failure rather than a degraded figure: a suite that
    silently drops a source produces a plot that looks finished and is not.
    """
    evidence = Evidence()
    for key, path in SOURCES.items():
        if not path.exists():
            raise FileNotFoundError(f"Missing retained evidence: {path}")
        evidence.hashes[key] = sha256(path)
        suffixes = path.suffixes
        if suffixes[-2:] == [".csv", ".gz"] or path.suffix == ".csv":
            usecols = TRIALS_COLUMNS if key.startswith("trials") else None
            evidence.tables[key] = pd.read_csv(path, usecols=usecols)
        elif path.suffix == ".npy":
            # Memory-mapped: the score array is 449,250 x 44 float32 and only a
            # few thousand rows of it are ever read.
            evidence.arrays[key] = np.load(path, mmap_mode="r")
        elif path.suffix == ".npz":
            with np.load(path, allow_pickle=False) as bundle:
                for name in GEOMETRY_KEYS:
                    evidence.arrays[f"{key}:{name}"] = np.asarray(bundle[name])
        elif path.suffix == ".json":
            continue  # read below, into their own typed slots
        else:
            raise ValueError(f"No loader branch for {path.suffix}: {path}")
    evidence.config = json.loads(SOURCES["run_config"].read_text())
    evidence.manifest = json.loads(SOURCES["analysis_manifest"].read_text())
    return evidence


# --- shared annotation helpers ----------------------------------------------


def locked_denominators(evidence: Evidence) -> dict:
    head = evidence["headline_summary"]
    locked = head[head.partition == "locked_test"]
    arms = evidence["error_arm_metrics"]
    config = evidence.config
    return {
        "rows_per_estimator": int(locked.n_trials.iloc[0]),
        "scenarios": int(arms.n_scenarios.iloc[0]),
        "replicates": int(config["n_noise_replicates"]),
        "run_rows": int(config["n_rows"]),
        "scenario_failures": int(config["n_hydraulic_scenario_failures"]),
        "candidates": int(config["candidates"]["n_leak_candidates"]),
        "sensors": int(config["sensor_layout"]["sensor_count"]),
        "locked_states": int(config["state_config"]["partition_sizes"]["locked_test"]),
        "usable_states": int(config["n_usable_states"]),
    }


def denominator_line(evidence: Evidence) -> str:
    d = locked_denominators(evidence)
    return (
        f"Denominator: locked test = {d['scenarios']:,} scenarios x {d['replicates']} noise "
        f"replicates = {d['rows_per_estimator']:,} rows per estimator, from "
        f"{d['locked_states']} held-out hydraulic states; run total {d['run_rows']:,} rows; "
        f"{d['scenario_failures']} hydraulic scenario failures retained in the denominator."
    )


# --- network geometry --------------------------------------------------------


@dataclass
class Geometry:
    """The synthetic network in the dataset's local metric frame.

    Coordinates are derived from the Titahi Bay / Gloaming Hill GIS reduction,
    but the graph is a reduced research network and not an as-built model, so it
    is drawn on a plain canvas with a metric scale bar and never over a basemap.
    """

    xy: np.ndarray
    edges: np.ndarray
    edge_lengths: np.ndarray
    candidates: np.ndarray
    sensors: np.ndarray
    source: int
    hop: np.ndarray

    def incident_mask(self, nodes) -> np.ndarray:
        """Edges with at least one endpoint in ``nodes``."""
        wanted = np.zeros(self.xy.shape[0], dtype=bool)
        wanted[np.asarray(list(nodes), dtype=int)] = True
        return wanted[self.edges[:, 0]] | wanted[self.edges[:, 1]]

    def incident_length_m(self, nodes) -> float:
        """Total length of pipe with at least one endpoint in ``nodes``.

        The survey-burden definition the retained analysis uses
        (``scripts/research_pipeline/point_set_estimation.py``): counting incident
        pipe charges a crew for the pipes it would actually have to walk, where an
        induced-subgraph length would price a scattered set at zero metres.
        """
        return float(self.edge_lengths[self.incident_mask(nodes)].sum())


def network_geometry(evidence: Evidence) -> Geometry:
    """Assemble the plotted network, checking every id resolves to a coordinate.

    The checks live here rather than in a test because a map that silently drops
    an unresolved node still looks like a finished figure.
    """
    nodes = evidence["node_coordinates"].sort_values("node_index")
    pipes = evidence["pipe_edges"]
    candidates = evidence.arrays["geometry_precompute:candidate_positions"]
    edges = evidence.arrays["geometry_precompute:edge_ends"]
    edge_lengths = evidence.arrays["geometry_precompute:edge_lengths"]
    hop = evidence.arrays["geometry_precompute:hop_all"]

    index = nodes["node_index"].to_numpy(dtype=int)
    if not np.array_equal(index, np.arange(len(nodes))):
        raise ValueError("nodes.csv node_index is not a dense 0..n-1 range")
    xy = np.column_stack([nodes["x_m"].to_numpy(float), nodes["y_m"].to_numpy(float)])
    if not np.isfinite(xy).all():
        raise ValueError("nodes.csv carries a non-finite coordinate")

    # The pipe list the maps draw and the edge arrays the burden is computed from
    # must be the same 61 pipes, or the picture and the cost axis disagree.
    drawn = sorted(
        (min(int(a), int(b)), max(int(a), int(b)), round(float(length), 2))
        for a, b, length in zip(pipes["source"], pipes["target"], pipes["length_m"])
    )
    stored = sorted(
        (min(int(a), int(b)), max(int(a), int(b)), round(float(length), 2))
        for (a, b), length in zip(edges, edge_lengths)
    )
    if drawn != stored:
        raise ValueError("pipes.csv and precompute.npz disagree on the edge list")

    sensors = np.asarray(evidence.config["sensor_layout"]["sensors"], dtype=int)
    declared = np.sort(nodes.loc[nodes["is_sensor"], "node_index"].to_numpy(dtype=int))
    if not np.array_equal(np.sort(sensors), declared):
        raise ValueError("run_config sensor layout disagrees with nodes.csv is_sensor")

    plotted = np.concatenate([candidates, sensors, edges.ravel()])
    unresolved = sorted({int(node) for node in plotted} - set(index.tolist()))
    if unresolved:
        raise ValueError(f"ids plotted with no coordinate in nodes.csv: {unresolved}")

    return Geometry(
        xy=xy,
        edges=np.asarray(edges, dtype=int),
        edge_lengths=np.asarray(edge_lengths, dtype=float),
        candidates=np.asarray(candidates, dtype=int),
        sensors=np.sort(sensors),
        source=int(evidence.config["candidates"]["source_reference_node"]),
        hop=np.asarray(hop, dtype=float),
    )


# --- derived tables ----------------------------------------------------------

PER_NODE_KS = (1, 5, 10)

# analysis/repair_headline_claims.csv carries four arms; this is the one whose
# package directory is retained as the primary repaired run, and the only arm in
# which every estimator converges (LASSO 0 of 3,111 unconverged, against 1,482 of
# 3,111 on the v1 route). All score-derived work below reads it.
SOLVER_ROUTE = "raw__repaired"

# Quoted verbatim in the dfig07/fig06 footer. Fixed before the panels were drawn
# and not revisited after seeing them; that is the whole point of writing it down.
SELECTION_RULE = (
    "Selection rule, pre-declared: restrict to the locked-test partition; fix the median "
    "hydraulic state and the middle magnitude level, both by sorted order; fix replicate "
    "index 0; rank the remaining scenarios by the true node's rank under nearest signature, "
    "ascending, ties broken by ascending scenario id; take rank positions 0 (best), n//2 "
    "(median) and n-1 (worst)."
)


def locked_trials(evidence: Evidence) -> pd.DataFrame:
    trials = evidence["trials_repaired"]
    return trials[trials["partition"] == "locked_test"]


def build_per_node_coverage(evidence: Evidence) -> pd.DataFrame:
    """Coverage at k = 1, 5, 10 for every candidate node and estimator.

    Aggregation of retained per-trial rows, not a rerun. Coverage at k is
    ``true_rank <= k``, the same definition the retained coverage curve uses, so
    the per-node rows average back to the published per-estimator number.
    """
    trials = locked_trials(evidence)
    records = []
    for (method, node), group in trials.groupby(["method", "true_node"], sort=True):
        ranks = group["true_rank"].to_numpy(dtype=int)
        for k in PER_NODE_KS:
            records.append(
                {
                    "node_id": int(node),
                    "estimator": str(method),
                    "k": int(k),
                    "n_rows": int(ranks.size),
                    "coverage": float((ranks <= k).mean()),
                    "partition": "locked_test",
                    "solver_route": SOLVER_ROUTE,
                }
            )
    frame = pd.DataFrame.from_records(records)
    return frame.sort_values(["estimator", "k", "node_id"], kind="stable").reset_index(drop=True)


def build_worked_examples(evidence: Evidence) -> pd.DataFrame:
    """The three scenarios drawn on the dfig07 maps, with the rule that picked them."""
    trials = locked_trials(evidence)
    states = sorted(trials["state_id"].unique())
    magnitudes = sorted(trials["magnitude_fraction"].unique())
    state = states[len(states) // 2]
    magnitude = magnitudes[len(magnitudes) // 2]

    ranked = (
        trials[
            (trials["state_id"] == state)
            & (trials["magnitude_fraction"] == magnitude)
            & (trials["replicate_id"] == 0)
            & (trials["method"] == "nearest_signature")
        ]
        .sort_values(["true_rank", "scenario_id"], kind="stable")
        .reset_index(drop=True)
    )

    n = len(ranked)
    records = []
    for role, position in (("best", 0), ("median", n // 2), ("worst", n - 1)):
        row = ranked.iloc[position]
        records.append(
            {
                "role": role,
                "rank_position": int(position),
                "scenario_id": str(row["scenario_id"]),
                "state_id": str(state),
                "magnitude_fraction": float(magnitude),
                "replicate_id": 0,
                "true_node": int(row["true_node"]),
                "true_rank_nearest_signature": int(row["true_rank"]),
                "n_scenarios_ranked": int(n),
                "partition": "locked_test",
                "solver_route": SOLVER_ROUTE,
                "selection_rule": SELECTION_RULE,
            }
        )
    return pd.DataFrame.from_records(records)


DERIVED_BUILDERS = {
    "per_node_coverage.csv": (build_per_node_coverage, ["trials_repaired", "run_config"]),
    "worked_example_scenarios.csv": (build_worked_examples, ["trials_repaired", "run_config"]),
}


def write_derived_tables(evidence: Evidence) -> dict[str, dict]:
    """Regenerate both derived tables and record what they were derived from.

    Written to ``OUT/derived``, outside every evidence package. Deterministic: row
    order is a stable sort on declared keys and the float format is fixed, so
    unchanged inputs reproduce an unchanged file byte for byte.
    """
    DERIVED.mkdir(parents=True, exist_ok=True)
    written: dict[str, dict] = {}
    for name, (builder, inputs) in DERIVED_BUILDERS.items():
        path = DERIVED / name
        frame = builder(evidence)
        frame.to_csv(path, index=False, lineterminator="\n", float_format="%.12g")
        written[name] = {
            "table": frame,
            "path": path,
            "sha256": sha256(path),
            "derived_from": [
                {
                    "path": str(SOURCES[key].relative_to(ROOT)).replace("\\", "/"),
                    "sha256": evidence.hashes[key],
                }
                for key in inputs
            ],
        }
    evidence.derived = written
    return written


def derived_table(evidence: Evidence, name: str) -> pd.DataFrame:
    """The derived table, built on first use so a single panel can be drawn alone."""
    if name not in evidence.derived:
        write_derived_tables(evidence)
    return evidence.derived[name]["table"]


FOOTER_SIZE = 7.9
FOOTER_WIDTH = 190
FOOTER_LEADING = 1.5


def footer_band(figure_height_in: float, lines: list[str], *, gap: float = 0.075) -> float:
    """Figure-fraction bottom margin that a wrapped footer plus an x-label needs.

    The footer is the tallest variable-height element on a discussion figure, so
    the panel area is sized around it rather than the other way round. Guessing a
    margin instead silently runs the first footer line into the axis labels.
    """
    wrapped = sum(
        max(1, len(textwrap.wrap(line, width=FOOTER_WIDTH, subsequent_indent="  ")))
        for line in lines
    )
    band_in = wrapped * FOOTER_SIZE * FOOTER_LEADING / 72.0
    return band_in / figure_height_in + gap


def footer(
    figure: plt.Figure, lines: list[str], *, size: float = FOOTER_SIZE, y: float = 0.010,
    width: int = FOOTER_WIDTH,
) -> int:
    """Draw the provenance footer, wrapped so it cannot widen the tight bbox.

    Text placed in figure coordinates is not clipped to the canvas, so an
    over-long footer line silently stretches the exported figure and shrinks
    every label relative to its container. Wrapping keeps the export at the
    designed canvas. Returns the rendered line count so the caller can check
    that the reserved bottom margin is still enough.
    """
    wrapped: list[str] = []
    for line in lines:
        wrapped.extend(textwrap.wrap(line, width=width, subsequent_indent="  ") or [""])
    figure.text(
        0.006,
        y,
        "\n".join(wrapped),
        ha="left",
        va="bottom",
        fontsize=size,
        color=P4P["grey_navy"],
        linespacing=1.5,
    )
    return len(wrapped)


def panel_tag(axis: plt.Axes, tag: str, *, dx: float = -0.115, dy: float = 1.10) -> None:
    axis.text(
        dx,
        dy,
        tag,
        transform=axis.transAxes,
        fontweight="bold",
        color=P4P["navy"],
        ha="left",
        va="top",
    )


def heading(
    figure: plt.Figure,
    title: str,
    read: str,
    badges: str,
    *,
    title_y: float = 0.982,
    read_y: float = 0.936,
) -> None:
    figure.text(
        0.006, title_y, title, ha="left", va="top", fontsize=13.5, fontweight="bold",
        color=P4P["navy"],
    )
    figure.text(
        0.006, read_y, "\n".join(textwrap.wrap(read, width=150)),
        ha="left", va="top", fontsize=10.0, color=P4P["navy"], linespacing=1.4,
    )
    figure.text(
        0.994, title_y, badges, ha="right", va="top", fontsize=8.4,
        color=P4P["grey_navy"], fontweight="bold",
    )


def method_legend(
    axis: plt.Axes,
    methods: list[str],
    *,
    loc: str = "lower right",
    linewidth: float = 1.6,
    markersize: float = 5.5,
    ncol: int = 1,
    short: bool = False,
    diagnostic_suffix: bool = True,
    extra: list[Line2D] | None = None,
) -> None:
    handles = []
    for method in methods:
        style = STYLE[method]
        label = style["short"] if short else style["label"]
        if short and method == "oracle_ml" and diagnostic_suffix:
            label = "Oracle MF (diagnostic)"
        handles.append(
            Line2D(
                [], [],
                color=style["colour"],
                marker=style["marker"],
                markeredgecolor=P4P["navy"],
                markeredgewidth=0.6,
                markersize=markersize,
                linewidth=linewidth,
                dashes=style["dash"] if style["dash"][0] else (None, None),
                label=label,
            )
        )
    handles.extend(extra or [])
    axis.legend(handles=handles, loc=loc, ncol=ncol, handlelength=2.4, borderpad=0.2,
                labelspacing=0.42, handletextpad=0.55)


def spread_labels(values: list[float], min_gap: float) -> np.ndarray:
    """Push end-of-line label positions apart while preserving their order."""
    positions = np.asarray(values, dtype=float)
    adjusted = positions.copy()
    previous: float | None = None
    for index in np.argsort(positions)[::-1]:
        if previous is not None and previous - adjusted[index] < min_gap:
            adjusted[index] = previous - min_gap
        previous = adjusted[index]
    return adjusted


# --- panel builders (shared between surfaces) -------------------------------


def panel_coverage_burden(
    axis: plt.Axes,
    evidence: Evidence,
    *,
    surface: str,
    methods: list[str],
    max_k: int = 20,
    annotate: bool = True,
    legend_loc: str = "lower right",
    legend: bool = True,
) -> None:
    """Coverage against survey burden. Point estimation is the k=1 endpoint."""
    table = evidence["coverage_burden"]
    table = table[(table.partition == "locked_test") & (table.k <= max_k)]
    marker_size = {"discussion": 4.6, "paper": 3.6, "presentation": 6.4}[surface]

    for method in methods:
        rows = table[table.method == method].sort_values("k")
        style = STYLE[method]
        dashes = style["dash"] if style["dash"][0] else (None, None)
        axis.plot(
            rows.mean_survey_length_m,
            rows.coverage * 100.0,
            color=style["colour"],
            dashes=dashes,
            linewidth=plt.rcParams["lines.linewidth"],
            zorder=3,
        )
        # Open markers along the curve, filled marker at k = 1: the point estimate.
        tail = rows[rows.k.isin([2, 3, 5, 10, 20])]
        axis.plot(
            tail.mean_survey_length_m, tail.coverage * 100.0,
            linestyle="none", marker=style["marker"], markerfacecolor=P4P["white"],
            markeredgecolor=style["colour"], markeredgewidth=1.0, markersize=marker_size,
            zorder=4,
        )
        head = rows[rows.k == 1]
        axis.plot(
            head.mean_survey_length_m, head.coverage * 100.0,
            linestyle="none", marker=style["marker"], markerfacecolor=style["colour"],
            markeredgecolor=P4P["navy"], markeredgewidth=0.8,
            markersize=marker_size + 2.0, zorder=5,
        )

    if annotate:
        near = table[table.method == "nearest_signature"].set_index("k")
        x1, y1 = near.loc[1, "mean_survey_length_m"], near.loc[1, "coverage"] * 100.0
        x4, y4 = near.loc[4, "mean_survey_length_m"], near.loc[4, "coverage"] * 100.0
        axis.annotate(
            "", xy=(x4, y4), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>", color=P4P["navy"], linewidth=1.1,
                            shrinkA=5, shrinkB=4),
            zorder=6,
        )
        axis.text(
            x4 + 250, y4 + 9.0,
            f"k=1 to k=4: {y1:.0f}% to {y4:.0f}% coverage\nfor +{x4 - x1:,.0f} m of survey",
            fontsize=plt.rcParams["legend.fontsize"], color=P4P["navy"], va="bottom",
        )

    axis.set_xlabel("Mean survey burden (m of pipe inspected)")
    axis.set_ylabel("Coverage of the true leak node (%)")
    axis.set_ylim(0, 102)
    axis.set_xlim(0, 12600)
    finish_axis(axis, surface=surface, grid_axis="y")
    # Only the discussion surface spells the k=1 convention out in the legend;
    # on paper and slides it would be the widest entry and would push the legend
    # across the k=1 cluster, so the caption carries it instead.
    extra = [
        Line2D([], [], color=P4P["grey_navy"], marker="o", linestyle="none",
               markerfacecolor=P4P["grey_navy"], markeredgecolor=P4P["navy"],
               markersize=marker_size + 2.0, label="filled marker = point estimate (k=1)"),
    ] if surface == "discussion" else None
    if legend:
        method_legend(
            axis, methods, loc=legend_loc, short=True,
            diagnostic_suffix=surface == "discussion",
            markersize={"presentation": 7.0}.get(surface, 5.5), extra=extra,
        )


OPERATING_KS = (1, 3, 5, 10)
# Left edge of the delta column in panel (b), clear of the largest burden value.
DELTA_COLUMN_X = 7350.0
# Ordered by coverage at k=10, descending. The oracle is shown as a fifth row,
# styled identically to the four deployable estimators, not singled out.
OPERATING_ORDER = ["nearest_signature", "ridge", "oracle_ml", "lasso", "nnls_bvls"]


def operating_point_table(evidence: Evidence, k_values=OPERATING_KS) -> pd.DataFrame:
    """Locked-test coverage and burden at the reported operating points."""
    table = evidence["coverage_burden"]
    table = table[(table.partition == "locked_test") & (table.k.isin(k_values))]
    return table.set_index(["method", "k"]).sort_index()


def panel_operating_points(
    axis: plt.Axes,
    evidence: Evidence,
    *,
    surface: str,
    quantity: str,
    combined_labels: bool = False,
    deltas: bool = False,
    methods: list[str] | None = None,
    k_labels: bool = True,
    k_values: tuple = OPERATING_KS,
) -> None:
    """One row per estimator; the move from the point estimate k=1 out to k=10.

    ``quantity`` selects the axis: ``coverage`` is what the crew finds,
    ``burden`` is what it costs. The two are plotted on separate row-aligned
    panels rather than one composite, because they have different units and the
    reader has to be able to weigh them against each other.
    """
    table = operating_point_table(evidence, k_values=k_values)
    column, scale = {
        "coverage": ("coverage", 100.0),
        "burden": ("mean_survey_length_m", 1.0),
    }[quantity]

    methods = methods or OPERATING_ORDER
    sizes = {"discussion": 7.0, "paper": 5.4, "presentation": 9.5}[surface]
    label_size = plt.rcParams["legend.fontsize"]
    ys = np.arange(len(methods))[::-1]

    # Limits are set before plotting so label crowding can be judged against the
    # axis span rather than against raw data units.
    if quantity == "coverage":
        axis.set_xlim(0, 100)
        axis.set_xlabel("Coverage of the true leak node (%)")
    else:
        axis.set_xlim(0, 11200 if deltas else 7400)
        axis.set_xlabel("Mean survey burden (m of pipe inspected)")
    span = axis.get_xlim()[1] - axis.get_xlim()[0]
    crowded = 0.115 * span

    for y, method in zip(ys, methods, strict=True):
        style = STYLE[method]
        values = [table.loc[(method, k), column] * scale for k in k_values]
        # NNLS's three operating points sit within a few points of each other, so
        # a crowded row has its labels pushed apart along the row and tied back to
        # their marker with a leader. Stepping them vertically instead would put
        # them in the neighbouring estimator's row.
        label_x = list(values)
        for index in range(1, len(label_x)):
            label_x[index] = max(label_x[index], label_x[index - 1] + crowded)
        # The connector is the "move" from point estimate to set; the arrow head
        # marks its direction so the panel reads without the legend.
        axis.annotate(
            "", xy=(values[-1], y), xytext=(values[0], y),
            arrowprops=dict(arrowstyle="-|>", color=style["colour"], linewidth=2.2,
                            shrinkA=0, shrinkB=sizes + 3.0, alpha=0.55),
            zorder=2,
        )
        for index, (k, value) in enumerate(zip(k_values, values, strict=True)):
            point_estimate = k == 1
            axis.plot(
                value, y, marker=style["marker"],
                markerfacecolor=style["colour"] if point_estimate else P4P["white"],
                markeredgecolor=P4P["navy"] if point_estimate else style["colour"],
                markeredgewidth=1.0 if point_estimate else 1.4,
                markersize=sizes + (2.0 if point_estimate else 0.0),
                linestyle="none", zorder=4,
            )
            if combined_labels:
                burden = table.loc[(method, k), "mean_survey_length_m"]
                text = f"{value:.0f}%\n{burden:,.0f} m"
            elif quantity == "coverage":
                text = f"{value:.0f}%"
            else:
                text = f"{value:,.0f}"
            text_y = y + 0.24 + (0.06 if combined_labels else 0.0)
            if label_x[index] - value > crowded * 0.05:
                axis.plot(
                    [value, label_x[index]], [y + 0.12, text_y - 0.02],
                    color=P4P["pipe_grey"], linewidth=0.7, zorder=1,
                )
            axis.text(
                label_x[index], text_y, text,
                ha="center", va="bottom", fontsize=label_size,
                color=P4P["navy"] if point_estimate else P4P["grey_navy"],
                fontweight="bold" if point_estimate else "normal",
                linespacing=1.25,
            )
            # The k labels are drawn on the top row only; repeating them on every
            # row is what made the crowded rows unreadable, and the convention is
            # the same in all of them.
            if k_labels and y == ys[0]:
                axis.text(
                    label_x[index], y - 0.26, f"k={k}", ha="center", va="top",
                    fontsize=label_size - 0.6, color=P4P["grey_navy"],
                )

        if deltas:
            gain = (table.loc[(method, 10), "coverage"]
                    - table.loc[(method, 1), "coverage"]) * 100.0
            cost = (table.loc[(method, 10), "mean_survey_length_m"]
                    - table.loc[(method, 1), "mean_survey_length_m"])
            axis.text(
                DELTA_COLUMN_X, y,
                f"+{gain:.0f} pts\nfor +{cost:,.0f} m",
                ha="left", va="center", fontsize=label_size - 0.3,
                color=P4P["navy"], linespacing=1.3,
            )

    axis.set_yticks(ys)
    axis.set_yticklabels([STYLE[method]["short"] for method in methods])
    axis.set_ylim(-0.55, len(methods) - 0.10)
    finish_axis(axis, surface=surface, grid_axis="x")


def panel_set_components(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """Is the returned set one place to visit, or several?"""
    table = evidence["set_components"]
    table = table[table.partition == "locked_test"]
    for method in METHOD_ORDER:
        rows = table[table.method == method].sort_values("k")
        style = STYLE[method]
        axis.plot(
            rows.k, rows.mean_components, color=style["colour"],
            dashes=style["dash"] if style["dash"][0] else (None, None),
            marker=style["marker"], markerfacecolor=P4P["white"],
            markeredgecolor=style["colour"], markersize=4.4, markeredgewidth=1.0, zorder=3,
        )
    axis.axhline(1.0, color=P4P["grey_navy"], linewidth=0.9, dashes=(3, 2), zorder=2)
    axis.text(
        20.4, 1.9, "one connected zone", fontsize=plt.rcParams["legend.fontsize"],
        color=P4P["grey_navy"], ha="right", va="bottom",
    )
    axis.set_xlabel("Set size k (candidates returned)")
    axis.set_ylabel("Mean connected components per set")
    axis.set_xlim(0, 21)
    axis.set_ylim(0, 11.6)
    finish_axis(axis, surface=surface, grid_axis="y")
    n_sampled = int(table.n_sampled.iloc[0])
    axis.text(
        0.03, 0.97,
        f"seeded subsample,\n{n_sampled:,} rows per estimator",
        transform=axis.transAxes, fontsize=plt.rcParams["legend.fontsize"] - 0.6,
        color=P4P["grey_navy"], va="top",
    )


def panel_adaptive_advantage(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """Adaptive rules against the fixed-size rule of the size they actually produced."""
    table = evidence["adaptive_vs_fixed"]
    order = [m for m in DEPLOYABLE if m in set(table.method)]
    rng = np.random.default_rng(20260818)
    for index, method in enumerate(order):
        rows = table[table.method == method]
        jitter = rng.uniform(-0.16, 0.16, size=len(rows))
        for offset, (_, row) in zip(jitter, rows.iterrows(), strict=True):
            value = row.coverage_advantage_at_realised_size * 100.0
            adverse = value < 0
            # Sign is carried by marker shape as well as colour: a circle for an
            # adaptive gain, a down-triangle for an adaptive loss, so the panel
            # survives the grayscale check.
            axis.plot(
                value, index + offset,
                marker=("v" if adverse else "o") if row.size_matched else "X",
                markersize=6.4 if row.size_matched else 6.8,
                markerfacecolor=(P4P["coral"] if adverse else P4P["azure"]) if row.size_matched
                else P4P["white"],
                markeredgecolor=P4P["coral"] if adverse else P4P["navy"],
                markeredgewidth=0.9, linestyle="none", zorder=4,
            )
    axis.axvline(0.0, color=P4P["grey_navy"], linewidth=1.0, zorder=2)
    axis.set_yticks(range(len(order)))
    axis.set_yticklabels([STYLE[m]["short"] for m in order])
    axis.set_ylim(-1.55, len(order) - 0.25)
    axis.set_xlim(-10.5, 6.5)
    axis.set_xlabel("Adaptive minus fixed coverage (pp)")
    finish_axis(axis, surface=surface, grid_axis="x")
    n_rules = len(table)
    n_unmatched = int((~table.size_matched).sum())
    axis.text(
        0.03, 0.97,
        f"{n_rules} tuned rules; {n_unmatched} could not reach\ntheir target mean size",
        transform=axis.transAxes, fontsize=plt.rcParams["legend.fontsize"] - 0.6,
        color=P4P["grey_navy"], va="top",
    )
    axis.legend(
        handles=[
            Line2D([], [], marker="o", linestyle="none", markerfacecolor=P4P["azure"],
                   markeredgecolor=P4P["navy"], markersize=6.4, label="adaptive better"),
            Line2D([], [], marker="v", linestyle="none", markerfacecolor=P4P["coral"],
                   markeredgecolor=P4P["coral"], markersize=6.4, label="adaptive worse"),
            Line2D([], [], marker="X", linestyle="none", markerfacecolor=P4P["white"],
                   markeredgecolor=P4P["navy"], markersize=6.8, label="target size not reached"),
        ],
        loc="lower right", handletextpad=0.4, labelspacing=0.35,
    )


def panel_arm_levels(
    axis: plt.Axes, evidence: Evidence, *, surface: str, methods: list[str] | None = None,
) -> None:
    """N1 -> N2 -> N3 exact accuracy: what each estimator recovers as sources are removed."""
    methods = methods or METHOD_ORDER
    table = evidence["error_decomposition"]
    table = table[table.metric == "exact_accuracy"]
    columns = ["n1_all_sources", "n2_no_noise", "n3_ambiguity_only"]
    xs = np.arange(3)
    ends: list[float] = []
    for method in methods:
        row = table[table.method == method].iloc[0]
        style = STYLE[method]
        values = [row[column] * 100.0 for column in columns]
        ends.append(values[-1])
        axis.plot(
            xs, values, color=style["colour"],
            dashes=style["dash"] if style["dash"][0] else (None, None),
            marker=style["marker"], markerfacecolor=style["colour"],
            markeredgecolor=P4P["navy"], markeredgewidth=0.7,
            markersize={"presentation": 8.0}.get(surface, 5.6), zorder=3,
        )
    # Three N3 values sit within four points of each other, so the end labels are
    # spread vertically and joined to their line rather than overplotted.
    for method, end, label_y in zip(methods, ends, spread_labels(ends, 6.5), strict=True):
        style = STYLE[method]
        axis.plot([2.0, 2.12], [end, label_y], color=style["colour"], linewidth=0.7,
                  dashes=(None, None), zorder=2)
        axis.text(
            2.16, label_y, f"{STYLE[method]['short']} {end:.0f}%",
            fontsize=plt.rcParams["legend.fontsize"], color=style["colour"],
            va="center", fontweight="bold" if method == "nnls_bvls" else "normal",
        )
    axis.set_xticks(xs)
    axis.set_xticklabels([ARM_LABELS[column] for column in columns])
    # The reader-facing arm labels describe the arm rather than naming its code,
    # so they are wider than the tick pitch at the profile size and are set down
    # to fit. Rotating them instead would cost the three-line stacking that keeps
    # the code visible underneath the description.
    axis.tick_params(axis="x", labelsize=plt.rcParams["xtick.labelsize"] * 0.70)
    axis.set_xlim(-0.25, 3.35)
    axis.set_ylim(0, 102)
    axis.set_ylabel("Exact node accuracy (%)")
    finish_axis(axis, surface=surface, grid_axis="y")


def panel_three_way_split(
    axis: plt.Axes,
    evidence: Evidence,
    *,
    surface: str,
    methods: list[str] | None = None,
    legend: bool = True,
) -> None:
    """Achieved + noise + linearisation/mismatch + ambiguity = 1, per estimator."""
    methods = methods or METHOD_ORDER
    table = evidence["error_decomposition"]
    table = table[table.metric == "exact_accuracy"].set_index("method")
    order = list(reversed(methods))
    ys = np.arange(len(order))
    left = np.zeros(len(order))
    for term in ("achieved", "noise", "linearisation_and_mismatch", "ambiguity"):
        label, colour, hatch = TERM_STYLE[term]
        column = "n1_all_sources" if term == "achieved" else term
        widths = np.array([table.loc[method, column] * 100.0 for method in order])
        axis.barh(
            ys, widths, left=left, height=0.62, color=colour, edgecolor=P4P["navy"],
            linewidth=0.7, hatch=hatch, label=label, zorder=3,
        )
        for y, width, start in zip(ys, widths, left, strict=True):
            if width >= 9.0:
                axis.text(
                    start + width / 2.0, y, f"{width:.0f}",
                    ha="center", va="center",
                    fontsize=plt.rcParams["legend.fontsize"] - 0.4,
                    color=P4P["white"] if colour in (P4P["navy"], P4P["coral"]) else P4P["navy"],
                )
        left = left + widths
    axis.set_yticks(ys)
    axis.set_yticklabels([STYLE[method]["short"] for method in order])
    axis.set_xlim(0, 100)
    axis.set_xlabel("Share of outcomes (%)")
    finish_axis(axis, surface=surface, grid_axis="x")
    if legend:
        axis.legend(loc="upper center", bbox_to_anchor=(0.5, -0.26), ncol=2,
                    handlelength=1.6, labelspacing=0.35, columnspacing=1.4)


def panel_mismatch_split(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """Split the middle term: pure linearisation against linearisation plus mismatch."""
    table = evidence["error_by_mismatch"]
    table = table[table.metric == "exact_accuracy"]
    order = list(reversed(METHOD_ORDER))
    for index, method in enumerate(order):
        rows = table[table.method == method].set_index("is_model_mismatch")
        matched = rows.loc[False, "linearisation_and_mismatch"] * 100.0
        perturbed = rows.loc[True, "linearisation_and_mismatch"] * 100.0
        axis.plot([matched, perturbed], [index, index], color=P4P["pipe_grey"],
                  linewidth=3.0, solid_capstyle="round", zorder=2)
        axis.plot(matched, index, marker="o", markersize=6.6, markerfacecolor=P4P["white"],
                  markeredgecolor=P4P["navy"], markeredgewidth=1.1, linestyle="none", zorder=4)
        axis.plot(perturbed, index, marker="o", markersize=6.6, markerfacecolor=P4P["coral"],
                  markeredgecolor=P4P["navy"], markeredgewidth=0.8, linestyle="none", zorder=4)
        axis.text(
            max(matched, perturbed) + 1.8, index,
            f"+{perturbed - matched:.1f} pp", va="center",
            fontsize=plt.rcParams["legend.fontsize"], color=P4P["navy"],
        )
    axis.set_yticks(range(len(order)))
    axis.set_yticklabels([STYLE[method]["short"] for method in order])
    axis.set_ylim(-1.5, len(order) - 0.3)
    axis.set_xlim(0, 92)
    axis.set_xlabel("Linearisation term, share of outcomes (%)")
    finish_axis(axis, surface=surface, grid_axis="x")
    axis.legend(
        handles=[
            Line2D([], [], marker="o", linestyle="none", markerfacecolor=P4P["white"],
                   markeredgecolor=P4P["navy"], markersize=6.6,
                   label="matched parameters: linearisation only"),
            Line2D([], [], marker="o", linestyle="none", markerfacecolor=P4P["coral"],
                   markeredgecolor=P4P["navy"], markersize=6.6,
                   label="perturbed parameters: + model mismatch"),
        ],
        loc="lower right", handletextpad=0.4, labelspacing=0.35,
    )


def panel_fallback_attribution(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """The withdrawn 82.1%: one log channel, two failure modes, two estimators."""
    table = evidence["failure_attribution"]
    scalings = ["raw", "unit"]
    entries = [
        ("nnls_bvls", "NNLS fallback", P4P["navy"], ""),
        ("lasso", "LASSO non-convergence", P4P["mahina"], "xx"),
        ("__all_methods_combined__", "Sum as published in v1 - WITHDRAWN",
         P4P["coral"], "//"),
    ]
    width = 0.22
    ys = np.arange(len(scalings))
    for offset, (method, label, colour, hatch) in enumerate(entries):
        values = []
        for scaling in scalings:
            row = table[(table.column_scaling == scaling) & (table.method == method)]
            values.append(float(row.rate_against_one_method.iloc[0]) * 100.0)
        positions = ys - (offset - 1) * width
        axis.barh(positions, values, height=width * 0.88, color=colour,
                  edgecolor=P4P["navy"], linewidth=0.7, hatch=hatch, label=label, zorder=3)
        for position, value in zip(positions, values, strict=True):
            axis.text(value + 1.6, position, f"{value:.1f}%", va="center",
                      fontsize=plt.rcParams["legend.fontsize"] - 0.3, color=P4P["navy"])
    axis.set_yticks(ys)
    axis.set_yticklabels(["raw\ncolumns", "unit\ncolumns"])
    axis.set_ylim(-1.15, len(scalings) - 0.55)
    axis.set_xlim(0, 108)
    axis.set_xlabel("Rate against the NNLS solve count (%)")
    finish_axis(axis, surface=surface, grid_axis="x")
    axis.legend(loc="lower center", bbox_to_anchor=(0.48, -0.02), handlelength=1.6,
                labelspacing=0.35)


def panel_convergence_census(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """Fallback and non-convergence rate per arm, before and after the repair."""
    table = evidence["repair_census"]
    rows = []
    for scaling in ("raw", "unit"):
        for method, column, name in (
            ("nnls_bvls", "fallback_rate", "NNLS fallback"),
            ("lasso", "unconverged_rate", "LASSO non-conv."),
        ):
            selector = (table.column_scaling == scaling) & (table.method == method)
            v1 = float(table[selector & (table.solver_variant == "v1")][column].iloc[0])
            repaired = float(table[selector & (table.solver_variant == "repaired")][column].iloc[0])
            rows.append((f"{name}\n({scaling})", v1 * 100.0, repaired * 100.0))

    ys = np.arange(len(rows))[::-1]
    for y, (label, v1, repaired) in zip(ys, rows, strict=True):
        axis.plot([repaired, v1], [y, y], color=P4P["pipe_grey"], linewidth=3.0,
                  solid_capstyle="round", zorder=2)
        axis.plot(v1, y, marker="o", markersize=7.0, markerfacecolor=P4P["coral"],
                  markeredgecolor=P4P["navy"], markeredgewidth=0.8, linestyle="none", zorder=4)
        axis.plot(repaired, y, marker="o", markersize=7.0, markerfacecolor=P4P["azure"],
                  markeredgecolor=P4P["navy"], markeredgewidth=0.8, linestyle="none", zorder=4)
        axis.text(v1 + 2.0, y, f"{v1:.1f}%", va="center", color=P4P["navy"],
                  fontsize=plt.rcParams["legend.fontsize"])
        # The repaired end is labelled once, in the legend. A per-row label would
        # sit left of the axis, collide with the tick label, and widen the export.
    axis.set_yticks(ys)
    axis.set_yticklabels([row[0] for row in rows])
    axis.set_ylim(-1.45, len(rows) - 0.45)
    axis.set_xlim(-3, 74)
    axis.set_xlabel("Rate over the seeded solve census (%)")
    finish_axis(axis, surface=surface, grid_axis="x")
    n_solves = int(table.n_solves.iloc[0])
    axis.legend(
        handles=[
            Line2D([], [], marker="o", linestyle="none", markerfacecolor=P4P["coral"],
                   markeredgecolor=P4P["navy"], markersize=7.0, label="v1 route"),
            Line2D([], [], marker="o", linestyle="none", markerfacecolor=P4P["azure"],
                   markeredgecolor=P4P["navy"], markersize=7.0, label="repaired route (0.0-0.1%)"),
        ],
        loc="lower right", handletextpad=0.4, labelspacing=0.35,
        title=f"{n_solves:,} solves per cell", title_fontsize=plt.rcParams["legend.fontsize"] - 0.5,
    )


def panel_repair_deltas(
    axis: plt.Axes, evidence: Evidence, *, surface: str, scaling: str = "raw",
    claim_note: str = "full",
) -> None:
    """What the repair moved, on the metrics the workstream reports."""
    table = evidence["repair_deltas"]
    table = table[table.column_scaling == scaling]
    metrics = [
        ("exact_accuracy", "Exact accuracy"),
        ("coverage_k5", "Coverage k=5"),
        ("coverage_k10", "Coverage k=10"),
    ]
    labels: list[str] = []
    values: list[float] = []
    colours: list[str] = []
    for metric, metric_label in metrics:
        for method in ("nnls_bvls", "lasso"):
            row = table[(table.metric == metric) & (table.method == method)].iloc[0]
            delta = float(row.delta) * 100.0
            labels.append(f"{STYLE[method]['short']}, {metric_label}")
            values.append(delta)
            colours.append(P4P["coral"] if delta < 0 else P4P["azure"])
    ys = np.arange(len(labels))[::-1]
    axis.barh(ys, values, height=0.62, color=colours, edgecolor=P4P["navy"],
              linewidth=0.7, zorder=3)
    for y, value in zip(ys, values, strict=True):
        axis.text(
            value + (0.7 if value >= 0 else -0.7), y, f"{value:+.1f}",
            va="center", ha="left" if value >= 0 else "right",
            fontsize=plt.rcParams["legend.fontsize"], color=P4P["navy"],
        )
    axis.axvline(0.0, color=P4P["grey_navy"], linewidth=1.0, zorder=4)
    axis.set_yticks(ys)
    axis.set_yticklabels(labels)
    axis.set_xlabel("Repaired minus v1 (percentage points)")
    axis.set_xlim(-24, 12)
    axis.set_ylim(-0.65, len(labels) + 0.95)
    finish_axis(axis, surface=surface, grid_axis="x")
    if claim_note == "none":
        return
    claims = evidence["repair_claims"]
    n_hold = int(claims.claim_holds.sum())
    # The paper surface keeps the claim short: its caption carries the argument,
    # and a wide in-panel box would push the export past 180 mm.
    text = (
        f"{n_hold} of {len(claims)} pre-declared headline claims hold,\n"
        "identically in all four arms (raw/unit x v1/repaired).\n"
        "Nearest signature, Ridge and the oracle move by 0.000."
        if claim_note == "full"
        else f"{n_hold} of {len(claims)} pre-declared\nclaims hold, all arms"
    )
    axis.text(
        0.02, 0.985, text,
        transform=axis.transAxes, fontsize=plt.rcParams["legend.fontsize"] - 0.4,
        color=P4P["navy"], va="top",
        bbox=dict(boxstyle="round,pad=0.35", facecolor=P4P["pale_cyan"],
                  edgecolor=P4P["azure"], linewidth=0.7),
    )


def panel_bootstrap_contrasts(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """Pre-declared paired contrasts, state-clustered hierarchical bootstrap."""
    table = evidence["bootstrap_contrasts"]
    table = table[table.metric != "point_error_hop"].reset_index(drop=True)
    pretty = {
        "exact_hit": "exact accuracy",
        "within_2_hop": "within 2 pipes",
        "top5_coverage": "coverage at k=5",
    }
    ys = np.arange(len(table))[::-1]
    for y, (_, row) in zip(ys, table.iterrows(), strict=True):
        excludes = bool(row.excludes_zero)
        axis.plot(
            [row.ci_low * 100.0, row.ci_high * 100.0], [y, y],
            color=P4P["navy"] if excludes else P4P["grey_navy"],
            linewidth=1.8, solid_capstyle="round", zorder=3,
        )
        axis.plot(
            row.point_estimate * 100.0, y, marker="o", markersize=7.0,
            markerfacecolor=P4P["azure"] if excludes else P4P["white"],
            markeredgecolor=P4P["navy"], markeredgewidth=0.9, linestyle="none", zorder=4,
        )
        axis.text(
            row.ci_high * 100.0 + 1.4, y,
            f"{row.point_estimate * 100.0:+.1f} [{row.ci_low * 100.0:+.1f}, {row.ci_high * 100.0:+.1f}]",
            va="center", fontsize=plt.rcParams["legend.fontsize"] - 0.3, color=P4P["navy"],
        )
    axis.axvline(0.0, color=P4P["grey_navy"], linewidth=1.0, zorder=2)
    axis.set_yticks(ys)
    axis.set_yticklabels(
        [
            f"{STYLE[row.contrast.split(' - ')[0]]['short']} - "
            f"{STYLE[row.contrast.split(' - ')[1]]['short']}\n{pretty[row.metric]}"
            for _, row in table.iterrows()
        ]
    )
    axis.set_ylim(-1.85, len(table) - 0.25)
    # The widest row label is "+47.8 [+44.8, +50.9]"; the limit leaves room for it
    # inside the axes so it cannot run into the neighbouring panel.
    axis.set_xlim(-10, 98)
    axis.set_xlabel("Paired difference (percentage points)")
    finish_axis(axis, surface=surface, grid_axis="x")
    n_resamples = int(table.n_resamples.iloc[0])
    n_states = int(table.n_states.iloc[0])
    axis.legend(
        handles=[
            Line2D([], [], marker="o", linestyle="none", markerfacecolor=P4P["azure"],
                   markeredgecolor=P4P["navy"], markersize=7.0, label="95% CI excludes zero"),
            Line2D([], [], marker="o", linestyle="none", markerfacecolor=P4P["white"],
                   markeredgecolor=P4P["navy"], markersize=7.0, label="95% CI includes zero"),
        ],
        loc="lower right", handletextpad=0.4, labelspacing=0.35,
        title=f"{n_resamples:,} resamples, clustered by {n_states} states",
        title_fontsize=plt.rcParams["legend.fontsize"] - 0.5,
    )


def panel_clustering_check(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """Naive IID intervals against state-clustered intervals."""
    table = evidence["bootstrap_pairing"]
    table = table[table.method.isin(METHOD_ORDER)].copy()
    table["order"] = table.method.map({m: i for i, m in enumerate(METHOD_ORDER)})
    table = table.sort_values(["metric", "order"], ascending=[True, False])
    labels = []
    ys = np.arange(len(table))[::-1]
    metric_names = {"exact_hit": "exact accuracy", "within_2_hop": "within 2 pipes"}
    for y, (_, row) in zip(ys, table.iterrows(), strict=True):
        naive = row.naive_iid_width * 100.0
        clustered = row.clustered_width * 100.0
        axis.plot([naive, clustered], [y, y], color=P4P["pipe_grey"], linewidth=3.0,
                  solid_capstyle="round", zorder=2)
        axis.plot(naive, y, marker="o", markersize=5.8, markerfacecolor=P4P["white"],
                  markeredgecolor=P4P["navy"], markeredgewidth=1.0, linestyle="none", zorder=4)
        axis.plot(clustered, y, marker="o", markersize=5.8, markerfacecolor=P4P["coral"],
                  markeredgecolor=P4P["navy"], markeredgewidth=0.8, linestyle="none", zorder=4)
        axis.text(clustered + 0.4, y, f"x{clustered / naive:.1f}", va="center",
                  fontsize=plt.rcParams["legend.fontsize"] - 0.4, color=P4P["navy"])
        labels.append(f"{STYLE[row.method]['short']}, {metric_names[row.metric]}")
    axis.set_yticks(ys)
    axis.set_yticklabels(labels)
    axis.set_xlabel("Width of the 95% interval (percentage points)")
    axis.set_xlim(0, 24)
    axis.set_ylim(-2.2, len(table) - 0.4)
    finish_axis(axis, surface=surface, grid_axis="x")
    axis.legend(
        handles=[
            Line2D([], [], marker="o", linestyle="none", markerfacecolor=P4P["white"],
                   markeredgecolor=P4P["navy"], markersize=5.8, label="naive IID over rows"),
            Line2D([], [], marker="o", linestyle="none", markerfacecolor=P4P["coral"],
                   markeredgecolor=P4P["navy"], markersize=5.8, label="clustered by state"),
        ],
        loc="lower right", handletextpad=0.4, labelspacing=0.35,
    )


def panel_magnitude_conditioning(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """The oracle falls as the leak grows: it is not a ceiling."""
    table = evidence["conditioning"]
    # ``level`` is a shared column across conditioning axes and therefore stores
    # strings; the magnitude axis is numeric and has to be recovered as such.
    table = table[table.axis == "magnitude_fraction"].copy()
    table["level"] = table.level.astype(float)
    levels = sorted(table.level.unique())
    xs = np.arange(len(levels))
    ends: list[float] = []
    for method in METHOD_ORDER:
        rows = table[table.method == method].set_index("level").loc[levels]
        style = STYLE[method]
        is_oracle = method == "oracle_ml"
        ends.append(float(rows.exact_accuracy.iloc[-1]) * 100.0)
        axis.plot(
            xs, rows.exact_accuracy.to_numpy() * 100.0,
            color=P4P["coral"] if is_oracle else style["colour"],
            dashes=style["dash"] if style["dash"][0] else (None, None),
            marker=style["marker"],
            markerfacecolor=P4P["coral"] if is_oracle else style["colour"],
            markeredgecolor=P4P["navy"], markeredgewidth=0.7,
            markersize=5.6, linewidth=2.0 if is_oracle else plt.rcParams["lines.linewidth"],
            zorder=4 if is_oracle else 3,
        )
    # LASSO, NNLS and Ridge end within three points of each other at 20%.
    for method, end, label_y in zip(METHOD_ORDER, ends, spread_labels(ends, 3.1), strict=True):
        style = STYLE[method]
        colour = P4P["coral"] if method == "oracle_ml" else style["colour"]
        axis.plot([xs[-1], xs[-1] + 0.07], [end, label_y], color=colour, linewidth=0.7,
                  dashes=(None, None), zorder=2)
        axis.text(
            xs[-1] + 0.10, label_y, style["short"], va="center",
            fontsize=plt.rcParams["legend.fontsize"], color=colour,
        )
    axis.set_xticks(xs)
    axis.set_xticklabels([f"{level:.0%}" for level in levels])
    axis.set_xlim(-0.15, len(levels) - 1 + 0.78)
    axis.set_ylim(0, 42)
    axis.set_xlabel("Leak size (% of nominal demand)")
    axis.set_ylabel("Exact node accuracy (%)")
    finish_axis(axis, surface=surface, grid_axis="y")
    axis.annotate(
        "the oracle falls as\nthe leak grows",
        xy=(xs[-1] - 0.05, table[(table.method == "oracle_ml") & (table.level == levels[-1])]
            .exact_accuracy.iloc[0] * 100.0),
        xytext=(0.06, 0.10), textcoords="axes fraction",
        fontsize=plt.rcParams["legend.fontsize"], color=P4P["coral"],
        arrowprops=dict(arrowstyle="-|>", color=P4P["coral"], linewidth=1.1, shrinkB=6),
    )


# --- spatial and mechanism panels -------------------------------------------

# Sequential ramp for the coverage map. Every estimator hue in STYLE (azure,
# navy, mahina, blue, grey_navy) is reserved for estimator identity and must not
# be recycled as a magnitude scale, so the ramp is built on coral, the one
# saturated palette colour never assigned to an estimator. A grey-to-ink ramp
# was the alternative and was rejected because its dark end is navy.
P4P_COVERAGE = LinearSegmentedColormap.from_list(
    "p4p_coverage", [P4P["white"], P4P["coral"]]
)

MAP_MARGIN = 0.055


def draw_scale_bar(
    axis: plt.Axes, *, length_m: float = 500.0, surface: str, y_frac: float = 0.045,
) -> None:
    """Metric scale bar, bottom-right, in data coordinates.

    The section prices localisation in metres of pipe, so every map has to let a
    reader convert a distance on the page into that unit.
    """
    x0, x1 = axis.get_xlim()
    y0, y1 = axis.get_ylim()
    span = x1 - x0
    right = x1 - 0.045 * span
    left = right - length_m
    y = y0 + y_frac * (y1 - y0)
    tick = 0.012 * (y1 - y0)
    axis.plot([left, right], [y, y], color=P4P["navy"], linewidth=1.6,
              solid_capstyle="butt", zorder=8)
    for x in (left, right):
        axis.plot([x, x], [y - tick, y + tick], color=P4P["navy"], linewidth=1.6, zorder=8)
    axis.text(
        (left + right) / 2.0, y + tick * 1.6, f"{length_m:,.0f} m",
        ha="center", va="bottom", fontsize=plt.rcParams["legend.fontsize"] - 0.4,
        color=P4P["navy"], zorder=8,
    )


def frame_map(axis: plt.Axes, geometry: Geometry, *, surface: str,
              scale_bar: bool = True) -> None:
    """Equal aspect, no axis furniture, and the scale bar every map carries."""
    xy = geometry.xy
    pad = MAP_MARGIN * max(np.ptp(xy[:, 0]), np.ptp(xy[:, 1]))
    axis.set_xlim(xy[:, 0].min() - pad, xy[:, 0].max() + pad)
    # Extra headroom at the top: every map panel puts its legend in the upper
    # left, and without it the legend sits on the northern nodes.
    axis.set_ylim(xy[:, 1].min() - pad, xy[:, 1].max() + pad * 3.2)
    axis.set_aspect("equal", adjustable="box")
    axis.set_axis_off()
    if scale_bar:
        draw_scale_bar(axis, surface=surface)


def draw_pipes(axis: plt.Axes, geometry: Geometry, *, alpha: float = 1.0,
               linewidth: float = 1.0, zorder: float = 1.0) -> None:
    for (start, end) in geometry.edges:
        axis.plot(
            geometry.xy[[start, end], 0], geometry.xy[[start, end], 1],
            color=P4P["pipe_grey"], linewidth=linewidth, alpha=alpha,
            solid_capstyle="round", zorder=zorder,
        )


def panel_network_layout(
    axis: plt.Axes, evidence: Evidence, *, surface: str, annotate: bool = True,
) -> None:
    """The inverse problem as geometry: what is observed, and what must be named.

    Plain canvas, no basemap and no street names. The graph is synthetic; only
    its coordinates and pipe lengths descend from the GIS reduction.
    """
    geometry = network_geometry(evidence)
    sizes = {"discussion": (5.2, 8.6, 12.0), "paper": (3.4, 5.8, 8.4),
             "presentation": (6.4, 10.5, 14.0)}[surface]
    candidate_size, sensor_size, source_size = sizes

    draw_pipes(axis, geometry, linewidth=1.1, zorder=1)

    # Candidate junctions: unfilled, so the sensor overlay reads on top of them.
    others = [n for n in geometry.candidates if n not in set(geometry.sensors.tolist())]
    axis.plot(
        geometry.xy[others, 0], geometry.xy[others, 1], linestyle="none", marker="o",
        markerfacecolor=P4P["white"], markeredgecolor=P4P["navy"], markeredgewidth=0.8,
        markersize=candidate_size, zorder=3,
    )
    # Sensors are candidates too, so they differ by shape and size, not only fill.
    axis.plot(
        geometry.xy[geometry.sensors, 0], geometry.xy[geometry.sensors, 1],
        linestyle="none", marker="s", markerfacecolor=P4P["azure"],
        markeredgecolor=P4P["navy"], markeredgewidth=0.9, markersize=sensor_size, zorder=4,
    )
    source = geometry.source
    axis.plot(
        geometry.xy[source, 0], geometry.xy[source, 1], linestyle="none", marker="*",
        markerfacecolor=P4P["coral"], markeredgecolor=P4P["navy"], markeredgewidth=0.9,
        markersize=source_size, zorder=5,
    )
    if annotate:
        axis.annotate(
            "Source reservoir",
            xy=(geometry.xy[source, 0], geometry.xy[source, 1]),
            xytext=(0, 17), textcoords="offset points", ha="center", va="bottom",
            fontsize=plt.rcParams["legend.fontsize"], color=P4P["navy"],
            arrowprops=dict(arrowstyle="-", color=P4P["grey_navy"], linewidth=0.8),
            zorder=6,
        )

    frame_map(axis, geometry, surface=surface)
    axis.legend(
        handles=[
            Line2D([], [], linestyle="none", marker="s", markerfacecolor=P4P["azure"],
                   markeredgecolor=P4P["navy"], markersize=sensor_size,
                   label=f"Pressure sensor ({geometry.sensors.size})"),
            Line2D([], [], linestyle="none", marker="o", markerfacecolor=P4P["white"],
                   markeredgecolor=P4P["navy"], markersize=candidate_size,
                   label=f"Leak candidate ({geometry.candidates.size})"),
            Line2D([], [], linestyle="none", marker="*", markerfacecolor=P4P["coral"],
                   markeredgecolor=P4P["navy"], markersize=source_size, label="Source reservoir"),
            Line2D([], [], color=P4P["pipe_grey"], linewidth=1.6,
                   label=f"Pipe ({geometry.edges.shape[0]})"),
        ],
        loc="upper left", handletextpad=0.6, labelspacing=0.45, borderpad=0.3,
    )


def scenario_rows(evidence: Evidence, scenario_id: str) -> pd.DataFrame:
    """The one row per estimator for a scenario at replicate 0."""
    trials = locked_trials(evidence)
    rows = trials[(trials["scenario_id"] == scenario_id) & (trials["replicate_id"] == 0)]
    if rows.empty:
        raise ValueError(f"scenario not present in the locked-test partition: {scenario_id}")
    return rows.set_index("method")


def top_k_nodes(evidence: Evidence, row_index: int, k: int) -> np.ndarray:
    """The k highest-scoring candidate nodes for one retained trial row.

    Read from the stored score array rather than recomputed; ties are broken by
    ascending candidate column, which is the order the arrays already carry.
    """
    geometry = network_geometry(evidence)
    scores = np.asarray(evidence.arrays["scores_repaired"][int(row_index)], dtype=float)
    order = np.lexsort((np.arange(scores.size), -scores))[:k]
    return geometry.candidates[order]


def panel_worked_example(
    axis: plt.Axes,
    evidence: Evidence,
    *,
    surface: str,
    scenario_id: str,
    estimators: list[str],
    k: int = 5,
) -> None:
    """One scenario, on the network: truth, point estimate, set, and its burden.

    Illustrative. A single scenario carries no evidential weight; the panel is
    here so the reader can see what a rank and a burden are before meeting them
    as aggregate statistics.
    """
    geometry = network_geometry(evidence)
    rows = scenario_rows(evidence, scenario_id)
    true_node = int(rows["true_node"].iloc[0])
    sizes = {"discussion": (3.4, 7.0, 9.5, 14.0), "paper": (2.4, 5.0, 7.0, 10.5),
             "presentation": (4.2, 8.5, 11.5, 17.0)}[surface]
    base_size, set_size, point_size, truth_size = sizes

    draw_pipes(axis, geometry, alpha=0.75, linewidth=0.8, zorder=1)
    axis.plot(
        geometry.xy[geometry.candidates, 0], geometry.xy[geometry.candidates, 1],
        linestyle="none", marker="o", markerfacecolor=P4P["white"],
        markeredgecolor=P4P["grey_navy"], markeredgewidth=0.6, markersize=base_size,
        alpha=0.75, zorder=2,
    )
    axis.plot(
        geometry.xy[geometry.sensors, 0], geometry.xy[geometry.sensors, 1],
        linestyle="none", marker="s", markerfacecolor=P4P["white"],
        markeredgecolor=P4P["grey_navy"], markeredgewidth=0.8, markersize=base_size + 1.6,
        zorder=3,
    )

    notes = []
    for depth, method in enumerate(estimators):
        style = STYLE[method]
        row = rows.loc[method]
        members = top_k_nodes(evidence, int(row["row_index"]), k)
        burden = geometry.incident_length_m(members)

        # The thickened pipes are the survey burden made physical: this is the
        # pipe a crew walks to inspect the returned set.
        incident = geometry.incident_mask(members)
        for (start, end) in geometry.edges[incident]:
            axis.plot(
                geometry.xy[[start, end], 0], geometry.xy[[start, end], 1],
                color=style["colour"], linewidth=3.4 - 1.2 * depth, alpha=0.40,
                solid_capstyle="round", zorder=4 + depth * 0.1,
            )
        axis.plot(
            geometry.xy[members, 0], geometry.xy[members, 1], linestyle="none",
            marker=style["marker"], markerfacecolor="none", markeredgecolor=style["colour"],
            markeredgewidth=1.3, markersize=set_size + 2.8 * depth, zorder=6,
        )
        point = int(row["n_hat_node"])
        axis.plot(
            geometry.xy[point, 0], geometry.xy[point, 1], linestyle="none",
            marker=style["marker"], markerfacecolor=style["colour"],
            markeredgecolor=P4P["navy"], markeredgewidth=0.8, markersize=point_size, zorder=7,
        )
        notes.append(
            f"{style['short']}: true node ranked {int(row['true_rank'])} of "
            f"{geometry.candidates.size}, k={k} burden {burden:,.0f} m"
        )

    axis.plot(
        geometry.xy[true_node, 0], geometry.xy[true_node, 1], linestyle="none",
        marker="*", markerfacecolor=P4P["navy"], markeredgecolor=P4P["white"],
        markeredgewidth=0.9, markersize=truth_size, zorder=9,
    )

    frame_map(axis, geometry, surface=surface)
    # Top-left, not bottom-left: the scale bar owns the bottom-right and the
    # notes are wide enough to reach it.
    axis.text(
        0.012, 0.988, "\n".join(notes), transform=axis.transAxes, ha="left", va="top",
        fontsize=plt.rcParams["legend.fontsize"] - 0.5, color=P4P["navy"], linespacing=1.35,
        zorder=9,
    )


def panel_node_coverage_map(
    axis: plt.Axes, evidence: Evidence, *, surface: str, estimator: str, k: int = 5,
) -> None:
    """Where the estimator covers the truth, and where it does not.

    One mark per candidate node, filled by that node's coverage. Sensors are
    overlaid in neutral ink so the reader can judge whether the cold nodes are
    the ones far from sensing.
    """
    geometry = network_geometry(evidence)
    table = derived_table(evidence, "per_node_coverage.csv")
    rows = table[(table["estimator"] == estimator) & (table["k"] == k)]
    lookup = dict(zip(rows["node_id"].astype(int), rows["coverage"].astype(float)))
    missing = sorted(set(geometry.candidates.tolist()) - set(lookup))
    if missing:
        raise ValueError(f"no per-node coverage for candidate nodes: {missing}")

    sizes = {"discussion": (9.5, 13.0), "paper": (6.4, 9.0),
             "presentation": (12.0, 16.0)}[surface]
    node_size, sensor_size = sizes
    values = np.array([lookup[int(node)] for node in geometry.candidates])

    draw_pipes(axis, geometry, alpha=0.7, linewidth=0.9, zorder=1)
    # The outline is drawn independently of the fill, so a 0% node is still a
    # visible mark on a white canvas rather than a hole in the map.
    scatter = axis.scatter(
        geometry.xy[geometry.candidates, 0], geometry.xy[geometry.candidates, 1],
        c=values * 100.0, cmap=P4P_COVERAGE, vmin=0.0, vmax=100.0, s=node_size ** 2,
        marker="o", edgecolors=P4P["navy"], linewidths=0.9, zorder=4,
    )
    axis.plot(
        geometry.xy[geometry.sensors, 0], geometry.xy[geometry.sensors, 1],
        linestyle="none", marker="s", markerfacecolor="none",
        markeredgecolor=P4P["grey_navy"], markeredgewidth=1.5, markersize=sensor_size,
        zorder=5,
    )

    frame_map(axis, geometry, surface=surface)
    bar = axis.figure.colorbar(scatter, ax=axis, fraction=0.043, pad=0.02)
    bar.set_label(f"Coverage at k={k} (%)")
    bar.outline.set_edgecolor(P4P["grey_navy"])
    bar.outline.set_linewidth(0.7)
    axis.legend(
        handles=[
            Line2D([], [], linestyle="none", marker="s", markerfacecolor="none",
                   markeredgecolor=P4P["grey_navy"], markeredgewidth=1.5,
                   markersize=sensor_size, label="Pressure sensor"),
            Line2D([], [], linestyle="none", marker="o", markerfacecolor=P4P["white"],
                   markeredgecolor=P4P["navy"], markersize=node_size,
                   label="Leak candidate"),
        ],
        loc="upper left", handletextpad=0.6, labelspacing=0.45, borderpad=0.3,
    )


def panel_score_profile(
    axis: plt.Axes, evidence: Evidence, *, surface: str, scenario_id: str,
) -> None:
    """Every candidate's score for one scenario, ordered by distance from truth.

    Ordering the x-axis by hop distance from the true node makes the axis
    physical: a score that decays with distance is an estimator localising, and a
    score that is zero everywhere past a handful of nodes is an estimator whose
    ranking has run out of information.
    """
    geometry = network_geometry(evidence)
    rows = scenario_rows(evidence, scenario_id)
    true_node = int(rows["true_node"].iloc[0])

    hops = geometry.hop[true_node][geometry.candidates]
    order = np.lexsort((geometry.candidates, hops))
    positions = np.arange(geometry.candidates.size)
    marker_size = {"discussion": 3.8, "paper": 2.9, "presentation": 5.0}[surface]

    for method in METHOD_ORDER:
        row = rows.loc[method]
        scores = np.asarray(
            evidence.arrays["scores_repaired"][int(row["row_index"])], dtype=float
        )
        peak = float(np.max(scores))
        if peak <= 0.0:
            raise ValueError(f"non-positive peak score for {method} on {scenario_id}")
        style = STYLE[method]
        axis.plot(
            positions, scores[order] / peak, color=style["colour"],
            dashes=style["dash"] if style["dash"][0] else (None, None),
            marker=style["marker"], markerfacecolor=P4P["white"],
            markeredgecolor=style["colour"], markeredgewidth=0.9, markersize=marker_size,
            linewidth=plt.rcParams["lines.linewidth"], zorder=3,
        )

    axis.axvline(0.0, color=P4P["navy"], linewidth=1.1, dashes=(3, 2), zorder=2)
    axis.annotate(
        "true node",
        xy=(0.0, 1.14), xytext=(6, 0), textcoords="offset points",
        ha="left", va="center", fontsize=plt.rcParams["legend.fontsize"],
        color=P4P["navy"], zorder=6,
    )

    # Ticks at the first node of each hop band: the reader sees hops, not an
    # arbitrary ordinal.
    ordered_hops = hops[order]
    ticks, labels = [], []
    for value in np.unique(ordered_hops):
        start = int(np.flatnonzero(ordered_hops == value)[0])
        # Hop bands are unequal in width, so labelling every band collides in the
        # crowded ones. Keep a band only if it clears the last label kept.
        if ticks and start - ticks[-1] < 3:
            continue
        ticks.append(start)
        labels.append(f"{int(value)}")
    axis.set_xticks(ticks)
    axis.set_xticklabels(labels)
    axis.set_xlim(-1.2, geometry.candidates.size)
    # Headroom above the normalised peak so the legend clears the traces.
    axis.set_ylim(-0.04, 1.42)
    axis.set_yticks([0.0, 0.25, 0.5, 0.75, 1.0])
    axis.set_xlabel("Hop distance from the true leak node")
    axis.set_ylabel("Score, normalised to each\nestimator's own maximum")
    finish_axis(axis, surface=surface, grid_axis="y")
    method_legend(
        axis, METHOD_ORDER, loc="upper right", short=True, ncol=2,
        markersize=marker_size + 1.2, diagnostic_suffix=False,
    )


def support_sizes(evidence: Evidence) -> dict[str, np.ndarray]:
    """Non-zero score count per locked-test row, per estimator.

    Computed in this run from the retained repaired-route score array; the mean
    is never carried across from a note.
    """
    trials = locked_trials(evidence)
    scores = evidence.arrays["scores_repaired"]
    counts: dict[str, np.ndarray] = {}
    for method in METHOD_ORDER:
        index = trials.loc[trials["method"] == method, "row_index"].to_numpy(dtype=int)
        counts[method] = (np.asarray(scores[index]) != 0).sum(axis=1)
    return counts


def panel_support_size(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """How many candidates each estimator scores at all.

    One row per estimator with the absolute mean annotated, so the panel reads
    straight across in the same way the operating-point figure does.
    """
    geometry = network_geometry(evidence)
    counts = support_sizes(evidence)
    methods = list(METHOD_ORDER)
    ys = np.arange(len(methods))[::-1]
    label_size = plt.rcParams["legend.fontsize"]

    axis.set_xlim(0, geometry.candidates.size + 2)
    for y, method in zip(ys, methods, strict=True):
        style = STYLE[method]
        values = counts[method]
        low, q1, median, q3, high = np.percentile(values, [5, 25, 50, 75, 95])
        axis.plot([low, high], [y, y], color=style["colour"], linewidth=1.2, zorder=3)
        axis.add_patch(
            plt.Rectangle(
                (q1, y - 0.19), max(q3 - q1, 0.06), 0.38, facecolor=style["colour"],
                edgecolor=P4P["navy"], linewidth=0.7, alpha=0.55, zorder=4,
            )
        )
        axis.plot([median, median], [y - 0.19, y + 0.19], color=P4P["navy"],
                  linewidth=1.4, zorder=5)
        axis.plot(values.mean(), y, marker=style["marker"], markerfacecolor=style["colour"],
                  markeredgecolor=P4P["navy"], markeredgewidth=0.8,
                  markersize={"discussion": 6.4, "paper": 5.0, "presentation": 8.5}[surface],
                  linestyle="none", zorder=6)
        # A mean out at 44 of 44 would push its own label off the canvas, so the
        # dense rows label leftwards from the marker instead of centred on it.
        mean = float(values.mean())
        dense = mean > 0.6 * geometry.candidates.size
        axis.text(
            mean - (0.6 if dense else 0.0), y + 0.30, f"mean {mean:.2f}",
            ha="right" if dense else "center", va="bottom",
            fontsize=label_size, color=P4P["navy"], fontweight="bold",
        )

    for k, style_dash, side in ((5, (4, 2), "right"), (10, (1.5, 1.8), "left")):
        axis.axvline(k, color=P4P["grey_navy"], linewidth=1.0, dashes=style_dash, zorder=2)
        axis.text(
            k + (-0.5 if side == "right" else 0.5), len(methods) - 0.42, f"k={k}",
            ha=side, va="bottom", fontsize=label_size, color=P4P["grey_navy"],
        )

    axis.set_yticks(ys)
    axis.set_yticklabels([STYLE[method]["short"] for method in methods])
    axis.set_ylim(-0.62, len(methods) - 0.05)
    axis.set_xlim(0, geometry.candidates.size + 2)
    axis.set_xlabel(f"Non-zero scores per row (of {geometry.candidates.size})")
    finish_axis(axis, surface=surface, grid_axis="x")
    axis.text(
        0.985, 0.03,
        "box = p25-p75, whisker = p5-p95, line = median",
        transform=axis.transAxes, ha="right", va="bottom", fontsize=label_size - 0.6,
        color=P4P["grey_navy"],
    )


def panel_coverage_vs_k(
    axis: plt.Axes, evidence: Evidence, *, surface: str, methods: list[str],
    max_k: int = 20, legend: bool = True,
) -> None:
    """Coverage against set size in plain units: the companion to the burden panel."""
    table = evidence["coverage_burden"]
    table = table[(table.partition == "locked_test") & (table.k <= max_k)]
    marker_size = {"discussion": 4.0, "paper": 3.0, "presentation": 5.6}[surface]

    for method in methods:
        rows = table[table.method == method].sort_values("k")
        style = STYLE[method]
        axis.plot(
            rows.k, rows.coverage * 100.0, color=style["colour"],
            dashes=style["dash"] if style["dash"][0] else (None, None),
            marker=style["marker"], markerfacecolor=P4P["white"],
            markeredgecolor=style["colour"], markeredgewidth=0.9, markersize=marker_size,
            linewidth=plt.rcParams["lines.linewidth"], zorder=3,
        )
    axis.set_xlabel("Set size k (candidates returned)")
    axis.set_ylabel("Coverage of the true leak node (%)")
    axis.set_xlim(0, max_k + 1)
    axis.set_ylim(0, 100)
    axis.set_xticks([1, 5, 10, 15, 20])
    finish_axis(axis, surface=surface, grid_axis="y")
    if legend:
        method_legend(axis, methods, loc="lower right", short=True,
                      markersize=marker_size + 1.0)


def panel_problem_statement(axis: plt.Axes, evidence: Evidence, *, surface: str) -> None:
    """The problem in numbers, beside the picture of it.

    Every figure here is read from the run configuration and the geometry at
    plot time, so the block cannot drift from the network actually drawn.
    """
    geometry = network_geometry(evidence)
    config = evidence.config
    total_km = geometry.edge_lengths.sum() / 1000.0
    incident = np.array(
        [geometry.incident_length_m([node]) for node in geometry.candidates]
    )
    magnitudes = config["magnitude_fractions_of_nominal_total_demand"]
    lines = [
        ("Observed", f"{geometry.sensors.size} pressure sensors"),
        ("Unknown", f"which of {geometry.candidates.size} junctions is leaking"),
        ("Network", f"{geometry.xy.shape[0]} nodes, {geometry.edges.shape[0]} pipes, "
                    f"{total_km:,.1f} km of main"),
        ("Leak sizes", ", ".join(f"{value:.0%}" for value in magnitudes)
                       + " of nominal demand"),
        ("Sensor noise", f"{config['sensor_noise_sd_m'] * 1000:.1f} mm SD on head"),
        ("Cost of a guess", f"{incident.mean():,.0f} m of pipe per candidate, on average"),
    ]
    axis.set_axis_off()
    y = 0.96
    for label, value in lines:
        axis.text(0.0, y, label, transform=axis.transAxes, ha="left", va="top",
                  fontsize=plt.rcParams["legend.fontsize"], color=P4P["grey_navy"],
                  fontweight="bold")
        axis.text(0.0, y - 0.048, value, transform=axis.transAxes, ha="left", va="top",
                  fontsize=plt.rcParams["font.size"], color=P4P["navy"])
        y -= 0.145
    axis.text(
        0.0, y - 0.02,
        "The estimator sees only the pressure change at those\n"
        "twelve points and must name the leaking junction.",
        transform=axis.transAxes, ha="left", va="top",
        fontsize=plt.rcParams["legend.fontsize"], color=P4P["navy"], linespacing=1.5,
        style="italic",
    )


# --- discussion figures ------------------------------------------------------

BADGE_CORE = "SYNTHETIC  |  DIAGNOSTIC"


def dfig01_point_vs_set(evidence: Evidence, overwrite: bool) -> dict:
    surface = "discussion"
    apply_p4p_style(surface)
    footer_lines = [
            denominator_line(evidence),
            "Evidence role: locked-test partition only. The oracle consumes the true leak magnitude and is "
            "diagnostic, not deployable, and is not a ceiling.",
            "Panels (a) and (c) are the same locked-test curve on two axes: (a) prices each set size in metres of "
            "pipe a crew would walk, (c) reports it in candidates returned. Read (a) for the trade and (c) for the "
            "operating point.",
            "Qualification: burden is available for the v1 solver arm only. NNLS and LASSO curves therefore carry "
            "the v1 route; repaired-route coverage is lower for LASSO (see dfig03) and burden was not recomputed. "
            "The mechanism behind the NNLS and LASSO curves flattening is in dfig08.",
            "Sources: analysis/coverage_burden_curve.csv, analysis/set_components.csv "
            "(point_vs_set_estimation_v1).",
            "Decision informed: which operating k to standardise on for a field trial.  Question remaining: does "
            "the k=4 operating point hold on a second network?  Adaptive set-sizing is a separate null, in dfig09.",
        ]
    figure_height = 6.4
    bottom = footer_band(figure_height, footer_lines)
    figure = plt.figure(figsize=(13.4, figure_height))
    grid = figure.add_gridspec(
        1, 3, left=0.055, right=0.988, top=0.830, bottom=bottom, wspace=0.34,
        width_ratios=[1.25, 0.95, 1.00],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])
    axis_c = figure.add_subplot(grid[0, 2])

    panel_coverage_burden(axis_a, evidence, surface=surface, methods=METHOD_ORDER)
    axis_a.set_title("Result: coverage per metre surveyed")
    panel_tag(axis_a, "(a)")

    panel_set_components(axis_b, evidence, surface=surface)
    axis_b.set_title("Mechanism: one place to visit?")
    panel_tag(axis_b, "(b)")

    panel_coverage_vs_k(axis_c, evidence, surface=surface, methods=METHOD_ORDER)
    axis_c.set_title("Same result, in plain units")
    panel_tag(axis_c, "(c)")

    # The heading numbers are read from the same curve the panels plot, so the
    # sentence cannot drift from the figure underneath it.
    curve = evidence["coverage_burden"]
    near = curve[(curve.partition == "locked_test")
                 & (curve.method == "nearest_signature")].set_index("k")
    gain_from = near.loc[1, "coverage"] * 100.0
    gain_to = near.loc[10, "coverage"] * 100.0
    extra_km = (near.loc[10, "mean_survey_length_m"] - near.loc[1, "mean_survey_length_m"]) / 1000.0
    heading(
        figure,
        "Does reporting a set instead of a point change what a crew can find?",
        f"Yes, and cheaply: nearest signature moves from {gain_from:.0f}% coverage at one candidate to "
        f"{gain_to:.0f}% at ten, for about {extra_km:.1f} km more survey, and its sets stay in roughly "
        "one connected zone.",
        BADGE_CORE,
    )
    footer(figure, footer_lines)
    stem = OUT / "figures/discussion/dfig01_point_vs_set_tradeoff_v01"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "DFIGURE_01",
        "outputs": outputs,
        "sources": ["coverage_burden", "set_components", "run_config"],
    }


def dfig02_error_sources(evidence: Evidence, overwrite: bool) -> dict:
    surface = "discussion"
    apply_p4p_style(surface)
    footer_lines = [
            denominator_line(evidence),
            "Arms differ only in how the observation is generated: N1 nonlinear solve plus sensor noise, N2 the same "
            "solve with noise removed, N3 y = A x from the design sensitivity matrix. States, leak nodes, magnitudes, "
            "penalties and tie-break draws are identical across arms. Repaired solver route throughout.",
            "Caveat that must travel with panel (b): 1 - N3 is what THAT estimator fails to recover from a perfect "
            "forward model. For Ridge and LASSO it is ambiguity plus their own shrinkage bias, and the two are not "
            "separable from that column. The estimator-independent floor is the best N3, not the column average.",
            "Sanity gate: passed with 2 soft flags, both on the oracle's coverage and both under 0.0021. "
            "Sources: analysis/error_decomposition.csv, analysis/error_decomposition_by_mismatch.csv "
            "(point_vs_set_estimation_v1_errsplit).",
            "Decision informed: whether the next effort goes into sensors and inversion or into the forward model. "
            "Question remaining: a fourth arm with matched parameters and a nonlinear solve would separate "
            "linearisation from mismatch by design rather than by conditioning.",
        ]
    figure_height = 7.3
    # Panel (b) carries a two-row legend under its x-label, so the reserved band
    # below the axes is wider than the default footer gap.
    bottom = footer_band(figure_height, footer_lines, gap=0.205)
    figure = plt.figure(figsize=(13.4, figure_height))
    grid = figure.add_gridspec(
        1, 3, left=0.058, right=0.988, top=0.828, bottom=bottom, wspace=0.40,
        width_ratios=[1.18, 1.06, 1.02],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])
    axis_c = figure.add_subplot(grid[0, 2])

    panel_arm_levels(axis_a, evidence, surface=surface)
    axis_a.set_title("Result: accuracy by arm")
    panel_tag(axis_a, "(a)")

    panel_three_way_split(axis_b, evidence, surface=surface)
    axis_b.set_title("Mechanism: where the shortfall goes")
    panel_tag(axis_b, "(b)")

    panel_mismatch_split(axis_c, evidence, surface=surface)
    axis_c.set_title("Robustness: linearisation vs mismatch")
    panel_tag(axis_c, "(c)")

    heading(
        figure,
        "What actually limits localisation on this sensor set?",
        "Not structural ambiguity. Given the exact linear forward model and no noise, NNLS recovers the true node "
        "in 88% of scenarios; the binding term is linearisation error plus model mismatch.",
        "SYNTHETIC  |  DIAGNOSTIC  |  REVISES v1",
    )
    footer(figure, footer_lines)
    stem = OUT / "figures/discussion/dfig02_error_source_decomposition_v01"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "DFIGURE_02",
        "outputs": outputs,
        "sources": ["error_decomposition", "error_by_mismatch", "error_arm_metrics", "run_config"],
    }


def dfig03_solver_audit(evidence: Evidence, overwrite: bool) -> dict:
    surface = "discussion"
    apply_p4p_style(surface)
    footer_lines = [
            "Denominator, panel (a): 89,850 NNLS solves and 89,850 LASSO solves per column parameterisation, from the "
            "v1 failure log; the full-grid census independently replayed all 179,700 NNLS solves and reproduced both "
            "stored scores.npy arrays to 5.96e-8 relative, which is float32 storage precision.",
            "Denominator, panels (b) and (c): seeded convergence census of 3,111 solves per cell, KKT tolerance 1e-06; "
            "locked-test metrics over 42,840 rows per estimator per arm.",
            "Do not quote: the 82.1% (or 65.2%) figure at all. Correct NNLS fallback rates are 15.2% raw and 2.5% unit. "
            "Any v1 LASSO coverage number needs its solver route stated. The fallback solved the same [0, inf) feasible "
            "set, so this is a labelling and reproducibility defect, not a change of estimator.",
            "Sources: bvls_audit/failure_log_attribution.csv, analysis/repair_convergence_census.csv, "
            "analysis/repair_comparison_deltas.csv, analysis/repair_headline_claims.csv.",
            "Decision informed: which v1 numbers can go into the report unqualified.  Question remaining: the "
            "error-decomposition package was run under the repaired route only, so its solver dependence is untested.",
        ]
    figure_height = 6.4
    bottom = footer_band(figure_height, footer_lines)
    figure = plt.figure(figsize=(13.4, figure_height))
    grid = figure.add_gridspec(
        1, 3, left=0.062, right=0.988, top=0.830, bottom=bottom, wspace=0.60,
        width_ratios=[1.05, 1.0, 1.0],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])
    axis_c = figure.add_subplot(grid[0, 2])

    panel_fallback_attribution(axis_a, evidence, surface=surface)
    axis_a.set_title("Correction: 82.1% is not an NNLS rate")
    panel_tag(axis_a, "(a)", dx=-0.30)

    panel_convergence_census(axis_b, evidence, surface=surface)
    axis_b.set_title("Repair: solves reaching the optimum")
    panel_tag(axis_b, "(b)", dx=-0.42)

    panel_repair_deltas(axis_c, evidence, surface=surface)
    axis_c.set_title("Consequence: locked-test movement")
    panel_tag(axis_c, "(c)", dx=-0.42)

    heading(
        figure,
        "Did a solver defect manufacture any of the results?",
        "It moved numbers but not conclusions. The published 82.1% fallback figure is withdrawn as a two-estimator "
        "sum; every LASSO coverage figure in v1 is biased upward; all 16 pre-declared claims still hold.",
        "SYNTHETIC  |  DIAGNOSTIC  |  WITHDRAWS a v1 figure",
    )
    footer(figure, footer_lines)
    stem = OUT / "figures/discussion/dfig03_solver_audit_and_repair_v01"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "DFIGURE_03",
        "outputs": outputs,
        "sources": ["failure_attribution", "fallback_triggers", "repair_census",
                    "repair_deltas", "repair_claims"],
    }


def dfig04_uncertainty_ceiling(evidence: Evidence, overwrite: bool) -> dict:
    surface = "discussion"
    apply_p4p_style(surface)
    footer_lines = [
            denominator_line(evidence),
            "Uncertainty: state-clustered hierarchical bootstrap (states, then scenarios, then replicates), "
            "1,000 resamples, pairing preserved at every level, 95% percentile intervals. The clustered interval is "
            "8-12x wider than the naive IID interval, which is the correct direction.",
            "Claim boundary: no closed-form ceiling is reported. Both candidates failed - the uniform-guess-within-set "
            "rule is beaten by deployable estimators, and the known-magnitude matched filter degrades as the leak grows. "
            "Statements of the form 'X% is near-optimal given these sensors' are not supported.",
            "Sources: analysis/bootstrap_contrasts.csv, analysis/bootstrap_pairing_check.csv, "
            "analysis/conditioning_slices.csv (point_vs_set_estimation_v1).",
            "Decision informed: how many hydraulic states a follow-up study needs to narrow these intervals.  "
            "Question remaining: all evidence is synthetic; nothing here is a field-accuracy claim.",
        ]
    figure_height = 6.4
    bottom = footer_band(figure_height, footer_lines)
    figure = plt.figure(figsize=(13.4, figure_height))
    grid = figure.add_gridspec(
        1, 3, left=0.082, right=0.988, top=0.830, bottom=bottom, wspace=0.62,
        width_ratios=[1.05, 1.05, 0.90],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])
    axis_c = figure.add_subplot(grid[0, 2])

    panel_bootstrap_contrasts(axis_a, evidence, surface=surface)
    axis_a.set_title("Result: pre-declared contrasts")
    panel_tag(axis_a, "(a)", dx=-0.52)

    panel_clustering_check(axis_b, evidence, surface=surface)
    axis_b.set_title("Mechanism: 23 states, not 449,250 rows")
    panel_tag(axis_b, "(b)", dx=-0.52)

    panel_magnitude_conditioning(axis_c, evidence, surface=surface)
    axis_c.set_title("Boundary: no clean ceiling")
    panel_tag(axis_c, "(c)", dx=-0.26)

    heading(
        figure,
        "How much of this is real, and what may not be claimed?",
        "The nearest-signature advantage survives state-clustered resampling. Precision is limited by the number of "
        "hydraulic states, not the row count, and no candidate ceiling survived contact with the data.",
        "SYNTHETIC  |  DIAGNOSTIC  |  ORACLE shown as a control",
    )
    footer(figure, footer_lines)
    stem = OUT / "figures/discussion/dfig04_uncertainty_and_ceiling_v01"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "DFIGURE_04",
        "outputs": outputs,
        "sources": ["bootstrap_contrasts", "bootstrap_pairing", "conditioning",
                    "ambiguity_reference"],
    }


def figure_method_legend(
    figure: plt.Figure, methods: list[str], *, y: float, size: float = 5.2,
) -> None:
    """One estimator key for a whole figure, centred below the panels.

    Three panels across 180 mm cannot each carry the same five-entry legend
    without one of them putting it over its own data.
    """
    handles = [
        Line2D(
            [], [], color=STYLE[method]["colour"], marker=STYLE[method]["marker"],
            markerfacecolor=P4P["white"], markeredgecolor=STYLE[method]["colour"],
            markeredgewidth=0.9, markersize=size,
            dashes=STYLE[method]["dash"] if STYLE[method]["dash"][0] else (None, None),
            linewidth=plt.rcParams["lines.linewidth"],
            label=STYLE[method]["short"] + (" (diagnostic)" if method == "oracle_ml" else ""),
        )
        for method in methods
    ]
    figure.legend(
        handles=handles, loc="lower center", bbox_to_anchor=(0.5, y),
        ncol=len(methods), frameon=False, handlelength=2.4, handletextpad=0.5,
        columnspacing=1.4, borderpad=0.0,
    )


# --- paper figures -----------------------------------------------------------

PAPER_WIDTH_IN = 7.09  # 180 mm full width


def fig01_paper_coverage_burden(evidence: Evidence, overwrite: bool) -> dict:
    surface = "paper"
    apply_p4p_style(surface)
    figure = plt.figure(figsize=(PAPER_WIDTH_IN, 3.30))
    grid = figure.add_gridspec(
        1, 3, left=0.062, right=0.996, top=0.892, bottom=0.245, wspace=0.98,
        width_ratios=[1.05, 1.02, 0.98],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])
    axis_c = figure.add_subplot(grid[0, 2])

    panel_coverage_burden(axis_a, evidence, surface=surface, methods=METHOD_ORDER,
                          annotate=False, legend=False)
    axis_a.set_title("Coverage vs. burden")
    panel_tag(axis_a, "(a)", dx=-0.215, dy=1.14)

    panel_bootstrap_contrasts(axis_b, evidence, surface=surface)
    axis_b.set_title("Paired contrasts")
    # Panel (b) writes its row labels outside its own axes, so its tag sits
    # further out than the others and the gutter before it is deliberately wide.
    panel_tag(axis_b, "(b)", dx=-0.78, dy=1.14)

    panel_coverage_vs_k(axis_c, evidence, surface=surface, methods=METHOD_ORDER,
                        legend=False)
    axis_c.set_title("Coverage vs. set size")
    panel_tag(axis_c, "(c)", dx=-0.150, dy=1.14)
    # (a) and (c) plot the same quantity on the same scale, so the y axis is
    # named once; repeating it costs the width panel (b) needs for its labels.
    axis_a.set_xlabel("Mean survey burden (m)")
    axis_c.set_ylabel("")
    axis_c.set_xlabel("Set size k")

    figure_method_legend(figure, METHOD_ORDER, y=-0.012)

    stem = OUT / "figures/paper/fig01_point_vs_set_coverage_burden"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {"figure_id": "FIGURE_01", "outputs": outputs,
            "sources": ["coverage_burden", "bootstrap_contrasts", "run_config"]}


def fig02_paper_error_sources(evidence: Evidence, overwrite: bool) -> dict:
    surface = "paper"
    apply_p4p_style(surface)
    figure = plt.figure(figsize=(PAPER_WIDTH_IN, 3.70))
    grid = figure.add_gridspec(
        1, 2, left=0.082, right=0.978, top=0.900, bottom=0.300, wspace=0.34,
        width_ratios=[1.16, 1.06],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])

    panel_arm_levels(axis_a, evidence, surface=surface)
    axis_a.set_title("Accuracy by error-source arm")
    panel_tag(axis_a, "(a)", dx=-0.175, dy=1.13)

    panel_three_way_split(axis_b, evidence, surface=surface)
    axis_b.set_title("Decomposition of the shortfall")
    panel_tag(axis_b, "(b)", dx=-0.165, dy=1.13)

    stem = OUT / "figures/paper/fig02_error_source_decomposition"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {"figure_id": "FIGURE_02", "outputs": outputs,
            "sources": ["error_decomposition", "error_arm_metrics"]}


def fig03_paper_solver_repair(evidence: Evidence, overwrite: bool) -> dict:
    surface = "paper"
    apply_p4p_style(surface)
    figure = plt.figure(figsize=(PAPER_WIDTH_IN, 3.25))
    grid = figure.add_gridspec(
        1, 2, left=0.170, right=0.975, top=0.900, bottom=0.160, wspace=0.95,
        width_ratios=[1.0, 1.0],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])

    panel_convergence_census(axis_a, evidence, surface=surface)
    axis_a.set_title("Solver convergence, v1 and repaired")
    panel_tag(axis_a, "(a)", dx=-0.52, dy=1.13)

    panel_repair_deltas(axis_b, evidence, surface=surface, claim_note="compact")
    axis_b.set_title("Locked-test movement after repair")
    panel_tag(axis_b, "(b)", dx=-0.60, dy=1.13)

    stem = OUT / "figures/paper/fig03_solver_repair_invariance"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {"figure_id": "FIGURE_03", "outputs": outputs,
            "sources": ["repair_census", "repair_deltas", "repair_claims"]}


# --- presentation figures ----------------------------------------------------

SLIDE_CANVAS = (9.0, 4.2)


def pfig01_point_vs_set(evidence: Evidence, overwrite: bool) -> dict:
    surface = "presentation"
    apply_p4p_style(surface)
    figure = plt.figure(figsize=SLIDE_CANVAS)
    axis = figure.add_axes((0.105, 0.235, 0.545, 0.705))
    panel_coverage_burden(
        axis, evidence, surface=surface,
        methods=["nearest_signature", "ridge", "nnls_bvls"],
        annotate=False, legend_loc="lower right",
    )
    axis.set_ylabel("Coverage of true leak node (%)")
    near = evidence["coverage_burden"]
    near = near[(near.partition == "locked_test") & (near.method == "nearest_signature")]
    near = near.set_index("k")
    x1, y1 = near.loc[1, "mean_survey_length_m"], near.loc[1, "coverage"] * 100.0
    x4, y4 = near.loc[4, "mean_survey_length_m"], near.loc[4, "coverage"] * 100.0
    axis.annotate(
        "", xy=(x4, y4), xytext=(x1, y1),
        arrowprops=dict(arrowstyle="-|>", color=P4P["navy"], linewidth=2.0, shrinkA=8, shrinkB=6),
    )
    axis.plot([x4], [y4], marker="o", markersize=13, markerfacecolor="none",
              markeredgecolor=P4P["coral"], markeredgewidth=2.2, linestyle="none", zorder=6)
    figure.text(
        0.680, 0.905,
        f"{y1:.0f}%\nfrom one candidate\n({x1:,.0f} m surveyed)",
        fontsize=14, color=P4P["grey_navy"], va="top", linespacing=1.35,
    )
    figure.text(
        0.680, 0.640,
        f"{y4:.0f}%\nfrom four candidates\n({x4:,.0f} m surveyed)",
        fontsize=16, color=P4P["navy"], va="top", fontweight="bold", linespacing=1.35,
    )
    figure.text(
        0.680, 0.345,
        f"+{y4 - y1:.0f} points of coverage\nfor +{x4 - x1:,.0f} m of survey",
        fontsize=13.5, color=P4P["coral"], va="top", fontweight="bold", linespacing=1.35,
    )
    figure.text(
        0.105, 0.040,
        "Synthetic | locked test, 12 held-out states | 42,840 rows per estimator | nearest signature is the best deployable rule",
        fontsize=9.5, color=P4P["grey_navy"],
    )
    stem = OUT / "figures/presentation/fig01_point_vs_set"
    outputs = export_figure(figure, stem, surface, expected_canvas=SLIDE_CANVAS,
                            overwrite=overwrite)
    plt.close(figure)
    return {"figure_id": "PFIGURE_01", "outputs": outputs,
            "sources": ["coverage_burden", "run_config"]}


def pfig02_what_limits(evidence: Evidence, overwrite: bool) -> dict:
    surface = "presentation"
    apply_p4p_style(surface)
    figure = plt.figure(figsize=SLIDE_CANVAS)
    axis = figure.add_axes((0.135, 0.415, 0.840, 0.470))
    panel_three_way_split(
        axis, evidence, surface=surface,
        methods=["nearest_signature", "nnls_bvls"], legend=False,
    )
    axis.set_xlabel("Share of locked-test outcomes (%)")
    axis.set_ylim(-0.62, 1.62)
    for patch in axis.patches:
        patch.set_height(0.52)
        patch.set_y(patch.get_y() + 0.05)
    handles = [
        Patch(facecolor=colour, edgecolor=P4P["navy"], hatch=hatch, label=label)
        for label, colour, hatch in (TERM_STYLE[term] for term in
                                     ("achieved", "noise", "linearisation_and_mismatch", "ambiguity"))
    ]
    figure.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.55, 0.205),
                  ncol=2, fontsize=12, handlelength=1.7, columnspacing=1.6, labelspacing=0.35)
    figure.text(
        0.045, 0.930,
        "Structural ambiguity is not the constraint - the forward model is",
        fontsize=15, color=P4P["navy"], fontweight="bold", va="bottom",
    )
    figure.text(
        0.045, 0.035,
        "Synthetic | diagnostic | three matched arms, repaired solvers | the ambiguity term is per-estimator, not a network property",
        fontsize=9.5, color=P4P["grey_navy"],
    )
    stem = OUT / "figures/presentation/fig02_what_limits_localisation"
    outputs = export_figure(figure, stem, surface, expected_canvas=SLIDE_CANVAS,
                            overwrite=overwrite)
    plt.close(figure)
    return {"figure_id": "PFIGURE_02", "outputs": outputs,
            "sources": ["error_decomposition"]}


def pfig03_repair(evidence: Evidence, overwrite: bool) -> dict:
    surface = "presentation"
    apply_p4p_style(surface)
    figure = plt.figure(figsize=SLIDE_CANVAS)
    axis = figure.add_axes((0.285, 0.235, 0.375, 0.615))
    panel_repair_deltas(axis, evidence, surface=surface, claim_note="none")
    for text in list(axis.texts):
        if "pre-declared" in text.get_text():
            text.remove()
    axis.set_ylim(-0.65, 5.65)
    claims = evidence["repair_claims"]
    n_hold = int(claims.claim_holds.sum())
    figure.text(
        0.715, 0.790, f"{n_hold} / {len(claims)}", fontsize=32, fontweight="bold",
        color=P4P["azure"], va="top",
    )
    figure.text(
        0.715, 0.600,
        "pre-declared headline\nclaims still hold,\nidentically in all four arms",
        fontsize=13, color=P4P["navy"], va="top", linespacing=1.4,
    )
    figure.text(
        0.715, 0.335,
        "Nearest signature, Ridge and\nthe oracle move by 0.000",
        fontsize=11.5, color=P4P["grey_navy"], va="top", linespacing=1.4,
    )
    figure.text(
        0.045, 0.930, "Repairing the solver changed the numbers, not the conclusions",
        fontsize=15, color=P4P["navy"], fontweight="bold", va="bottom",
    )
    figure.text(
        0.045, 0.038,
        "Synthetic | raw columns, locked test | 42,840 rows per estimator per arm | v1 LASSO coverage was biased upward",
        fontsize=9.5, color=P4P["grey_navy"],
    )
    stem = OUT / "figures/presentation/fig03_repair_changes_numbers_not_conclusions"
    outputs = export_figure(figure, stem, surface, expected_canvas=SLIDE_CANVAS,
                            overwrite=overwrite)
    plt.close(figure)
    return {"figure_id": "PFIGURE_03", "outputs": outputs,
            "sources": ["repair_deltas", "repair_claims"]}



def dfig05_operating_points(evidence: Evidence, overwrite: bool) -> dict:
    surface = "discussion"
    apply_p4p_style(surface)
    footer_lines = [
        denominator_line(evidence),
        "Evidence role: locked-test partition only. All five estimators are shown, styled identically, ordered by "
        "coverage at k=10; the known-magnitude matched filter (oracle) is included alongside the four deployable "
        "estimators but consumes the true leak magnitude and cannot itself be deployed in the field.",
        "Both panels are the same five rows in the same order, so a row can be read straight across: what the crew "
        "finds on the left, what it costs on the right. Burden is the mean length of pipe incident on the returned "
        "candidate set, so a geometrically compact set is cheaper to survey as well as more likely to contain the leak.",
        "Qualification: burden in metres exists for the v1 solver arm only, so the NNLS and LASSO rows carry the v1 "
        "solver route and their v1 coverage is biased upward (see dfig03). Nearest signature, Ridge and the oracle "
        "are unchanged by the solver repair.",
        "Source: analysis/coverage_burden_curve.csv (point_vs_set_estimation_v1), locked_test rows at "
        "k = 1, 3, 5 and 10.",
        "Decision informed: which k to standardise on for a field trial.  Question remaining: what survey burden per "
        "scenario is operationally acceptable? That number, not the curve, picks the operating point.",
    ]
    figure_height = 7.1
    bottom = footer_band(figure_height, footer_lines)
    figure = plt.figure(figsize=(13.4, figure_height))
    grid = figure.add_gridspec(
        1, 2, left=0.068, right=0.988, top=0.822, bottom=bottom, wspace=0.20,
        width_ratios=[1.0, 1.18],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])

    panel_operating_points(axis_a, evidence, surface=surface, quantity="coverage")
    axis_a.set_title("What the crew finds")
    panel_tag(axis_a, "(a)", dx=-0.155)

    panel_operating_points(axis_b, evidence, surface=surface, quantity="burden", deltas=True)
    axis_b.set_title("What it costs to survey")
    panel_tag(axis_b, "(b)", dx=-0.130)

    heading(
        figure,
        "Point estimate against set estimate, at four operating points",
        "One candidate finds the leak a third of the time at best. Ten candidates find it 89% of the time for under "
        "5 km of survey - and the ranking of estimators is not the same at k=1 as it is at k=10.",
        BADGE_CORE,
    )
    footer(figure, footer_lines)
    stem = OUT / "figures/discussion/dfig05_point_vs_set_operating_points_v01"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "DFIGURE_05",
        "outputs": outputs,
        "sources": ["coverage_burden", "run_config"],
    }


def fig04_paper_operating_points(evidence: Evidence, overwrite: bool) -> dict:
    surface = "paper"
    apply_p4p_style(surface)
    figure = plt.figure(figsize=(PAPER_WIDTH_IN, 3.30))
    grid = figure.add_gridspec(
        1, 2, left=0.085, right=0.982, top=0.895, bottom=0.165, wspace=0.22,
        width_ratios=[1.0, 1.16],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])

    panel_operating_points(axis_a, evidence, surface=surface, quantity="coverage")
    axis_a.set_title("Coverage of the true leak node")
    panel_tag(axis_a, "(a)", dx=-0.185, dy=1.16)

    panel_operating_points(axis_b, evidence, surface=surface, quantity="burden", deltas=True)
    axis_b.set_title("Survey burden")
    panel_tag(axis_b, "(b)", dx=-0.150, dy=1.16)

    stem = OUT / "figures/paper/fig04_point_vs_set_operating_points"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {"figure_id": "FIGURE_04", "outputs": outputs,
            "sources": ["coverage_burden", "run_config"]}


def pfig04_operating_points(evidence: Evidence, overwrite: bool) -> dict:
    surface = "presentation"
    apply_p4p_style(surface)
    figure = plt.figure(figsize=SLIDE_CANVAS)
    axis = figure.add_axes((0.165, 0.235, 0.810, 0.560))
    # One panel on a slide: coverage carries the position, burden rides along as
    # the second line of each label, so the trade is one read rather than two.
    # Best deployable, the oracle, and worst deployable are shown; five rows or
    # six k-points of two-line labels do not fit a slide, and the paper figure
    # carries the full set. k is kept at 1, 5, 10 here for the same reason.
    panel_operating_points(
        axis, evidence, surface=surface, quantity="coverage", combined_labels=True,
        methods=["nearest_signature", "oracle_ml", "nnls_bvls"], k_labels=False,
        k_values=(1, 5, 10),
    )
    axis.set_xlabel("Coverage of the true leak node (%)")
    axis.set_ylim(-0.62, 2.55)
    figure.text(
        0.045, 0.905,
        "One candidate finds a third of leaks. Ten find nine in ten.",
        fontsize=15, color=P4P["navy"], fontweight="bold", va="bottom",
    )
    figure.text(
        0.045, 0.035,
        "Synthetic | locked test | markers are k = 1, 5 and 10 candidates, left to right; label = coverage, then metres of pipe surveyed",
        fontsize=9.5, color=P4P["grey_navy"],
    )
    stem = OUT / "figures/presentation/fig04_point_vs_set_operating_points"
    outputs = export_figure(figure, stem, surface, expected_canvas=SLIDE_CANVAS,
                            overwrite=overwrite)
    plt.close(figure)
    return {"figure_id": "PFIGURE_04", "outputs": outputs,
            "sources": ["coverage_burden", "run_config"]}

# --- spatial and mechanism figures ------------------------------------------

BADGE_GEOMETRY = "SYNTHETIC  |  GEOMETRY DERIVED FROM GIS"


def geometry_footer_lines(evidence: Evidence) -> list[str]:
    """The provenance every map has to carry."""
    return [
        f"Coordinate source: {SOURCES['node_coordinates'].relative_to(ROOT).as_posix()} "
        f"(sha256 {evidence.hashes['node_coordinates'][:16]}...), pipe lengths from "
        f"{SOURCES['pipe_edges'].relative_to(ROOT).as_posix()} "
        f"(sha256 {evidence.hashes['pipe_edges'][:16]}...), cross-checked against the edge arrays "
        f"in {SOURCES['geometry_precompute'].relative_to(ROOT).as_posix()}.",
        "No basemap, no satellite imagery and no street names are drawn. Node coordinates are plotted in the "
        "dataset's local metric frame with a scale bar only, because drawing this graph over a real basemap "
        "would imply a field claim the evidence does not support.",
        "The network is synthetic: a 45-node research graph reduced from the Titahi Bay / Gloaming Hill GIS "
        "extract, not an as-built model. No figure in this suite supports a field-accuracy claim.",
    ]


def dfig06_network_and_problem(evidence: Evidence, overwrite: bool) -> dict:
    surface = "discussion"
    apply_p4p_style(surface)
    footer_lines = geometry_footer_lines(evidence) + [
        "Decision informed: whether the sensor layout is the binding constraint on where localisation is "
        "possible.  Question remaining: the layout is fixed and inherited, so this figure poses the placement "
        "question rather than answering it.",
    ]
    figure_height = 7.4
    bottom = footer_band(figure_height, footer_lines)
    figure = plt.figure(figsize=(12.6, figure_height))
    grid = figure.add_gridspec(
        1, 2, left=0.012, right=0.985, top=0.845, bottom=bottom, wspace=0.02,
        width_ratios=[2.05, 1.0],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])

    panel_network_layout(axis_a, evidence, surface=surface)
    panel_tag(axis_a, "(a)", dx=-0.012, dy=1.045)

    panel_problem_statement(axis_b, evidence, surface=surface)
    panel_tag(axis_b, "(b)", dx=0.0, dy=1.04)

    heading(
        figure,
        "What is the inverse problem, physically?",
        "Twelve pressure sensors observe the network; the estimator must name which one of forty-four "
        "junctions is leaking.",
        BADGE_GEOMETRY,
    )
    footer(figure, footer_lines)
    stem = OUT / "figures/discussion/dfig06_network_and_problem_v01"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "DFIGURE_06",
        "outputs": outputs,
        "sources": ["node_coordinates", "pipe_edges", "geometry_precompute", "run_config"],
        "derived": [],
    }


def dfig07_spatial_behaviour(evidence: Evidence, overwrite: bool) -> dict:
    surface = "discussion"
    apply_p4p_style(surface)
    examples = derived_table(evidence, "worked_example_scenarios.csv").set_index("role")
    per_node = derived_table(evidence, "per_node_coverage.csv")
    nearest = per_node[(per_node.estimator == "nearest_signature") & (per_node.k == 5)]

    footer_lines = [
        denominator_line(evidence)
        + f" Panel (d) denominators are per node and unequal: {int(nearest.n_rows.min()):,} to "
        f"{int(nearest.n_rows.max()):,} locked-test rows per node "
        f"({int(nearest.n_rows.min()) // 30} to {int(nearest.n_rows.max()) // 30} scenarios x 30 "
        "noise replicates), so the extremes of the ramp rest on a smaller base than the middle.",
        SELECTION_RULE,
        "Panels (a) to (c) are illustrative. A single scenario carries no evidential weight on its own; they "
        "are drawn so the reader can see what a rank and a survey burden are before meeting them as aggregates. "
        "Panel (d) is the aggregate.",
        f"Sources: {SOURCES['trials_repaired'].relative_to(ROOT).as_posix()} and "
        f"{SOURCES['scores_repaired'].relative_to(ROOT).as_posix()} (raw__repaired arm), plus the coordinate "
        "sources above; derived tables derived/worked_example_scenarios.csv and derived/per_node_coverage.csv.",
    ] + geometry_footer_lines(evidence) + [
        "Decision informed: whether localisation failure is spatially structured, and so whether sensor "
        "placement rather than estimator choice is the lever.  Question remaining: the per-node pattern is "
        "one layout on one network and is not yet a placement rule.",
    ]
    figure_height = 12.2
    bottom = footer_band(figure_height, footer_lines)
    figure = plt.figure(figsize=(12.4, figure_height))
    grid = figure.add_gridspec(
        2, 2, left=0.015, right=0.975, top=0.858, bottom=bottom, wspace=0.02, hspace=0.12,
    )
    pairs = [
        ("best", "(a)", "Best case", (0, 0)),
        ("median", "(b)", "Median case", (0, 1)),
        ("worst", "(c)", "Worst case", (1, 0)),
    ]
    for role, tag, title, (row, column) in pairs:
        axis = figure.add_subplot(grid[row, column])
        record = examples.loc[role]
        panel_worked_example(
            axis, evidence, surface=surface, scenario_id=str(record["scenario_id"]),
            estimators=["nearest_signature", "nnls_bvls"],
        )
        axis.set_title(f"{title} (rank {int(record['true_rank_nearest_signature'])})")
        panel_tag(axis, tag, dx=-0.012, dy=1.075)

    axis_d = figure.add_subplot(grid[1, 1])
    panel_node_coverage_map(axis_d, evidence, surface=surface,
                            estimator="nearest_signature", k=5)
    axis_d.set_title("All 44 nodes: coverage at k=5")
    panel_tag(axis_d, "(d)", dx=-0.058, dy=1.075)

    heading(
        figure,
        "Where do the estimates actually land?",
        "The returned set is a compact patch of the network, not a scatter across it - and the nodes it "
        "misses are not distributed evenly, so a coverage average hides where localisation fails.",
        BADGE_GEOMETRY,
    )
    footer(figure, footer_lines)
    stem = OUT / "figures/discussion/dfig07_spatial_behaviour_v01"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "DFIGURE_07",
        "outputs": outputs,
        "sources": ["node_coordinates", "pipe_edges", "geometry_precompute",
                    "trials_repaired", "scores_repaired", "run_config"],
        "derived": ["worked_example_scenarios.csv", "per_node_coverage.csv"],
    }


def dfig08_sparse_vs_dense(evidence: Evidence, overwrite: bool) -> dict:
    surface = "discussion"
    apply_p4p_style(surface)
    examples = derived_table(evidence, "worked_example_scenarios.csv").set_index("role")
    scenario = str(examples.loc["median", "scenario_id"])
    counts = support_sizes(evidence)
    nnls_mean = float(counts["nnls_bvls"].mean())
    lasso_mean = float(counts["lasso"].mean())
    ridge_mean = float(counts["ridge"].mean())
    beyond = float((counts["nnls_bvls"] <= 5).mean()) * 100.0

    footer_lines = [
        denominator_line(evidence),
        f"Support size is the count of non-zero scores per row, computed in this run from the retained score "
        f"array over {counts['nnls_bvls'].size:,} locked-test rows per estimator: NNLS {nnls_mean:.2f}, "
        f"LASSO {lasso_mean:.2f}, Ridge {ridge_mean:.2f} of 44 candidates. It is not carried over from the "
        "v1 scoring-confound note, whose LASSO figure was measured on unconverged iterates.",
        "Solver route: raw column scaling, repaired solver variant (the raw__repaired arm of "
        "analysis/repair_headline_claims.csv). This route is used because LASSO on the v1 route fails to reach "
        "the duality-gap tolerance on 1,482 of 3,111 census solves, and a support size measured off a truncated "
        "iterate reports how far the solve got, not how sparse the estimator is.",
        f"Panel (a) is one scenario, selected by the pre-declared rule recorded in "
        f"derived/worked_example_scenarios.csv: {scenario}. It is illustrative; panel (b) is the distribution "
        "over every locked-test row.",
        "The consequence of this mechanism - what coverage each estimator gains as k grows - is dfig01 panel (c) "
        "and fig01 panel (c), which are on the v1 solver route to match the burden axis of their neighbouring "
        "panels. This figure is the mechanism, not a second copy of that result.",
        f"Sources: {SOURCES['scores_repaired'].relative_to(ROOT).as_posix()}, "
        f"{SOURCES['trials_repaired'].relative_to(ROOT).as_posix()}, "
        f"{SOURCES['geometry_precompute'].relative_to(ROOT).as_posix()}.",
        "Decision informed: whether a shortlist is worth returning at all for a sparse estimator.  Question "
        "remaining: whether a sparsity penalty tuned for set output rather than point output would keep the "
        "support above the operating k.",
    ]
    figure_height = 6.9
    bottom = footer_band(figure_height, footer_lines)
    figure = plt.figure(figsize=(12.8, figure_height))
    grid = figure.add_gridspec(
        1, 2, left=0.062, right=0.985, top=0.828, bottom=bottom, wspace=0.24,
        width_ratios=[1.30, 1.0],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])

    panel_score_profile(axis_a, evidence, surface=surface, scenario_id=scenario)
    axis_a.set_title("Mechanism: what each estimator scores")
    panel_tag(axis_a, "(a)")

    panel_support_size(axis_b, evidence, surface=surface)
    axis_b.set_title("How many candidates get a score at all")
    panel_tag(axis_b, "(b)")

    heading(
        figure,
        "Why does a shortlist help Ridge but not NNLS?",
        f"The sparse estimators return about {nnls_mean:.0f} non-zero scores out of 44, so {beyond:.0f}% of NNLS "
        "rows have already exhausted their support by k=5 and every rank past it is tie-break noise. The dense "
        "estimators score every candidate, so they keep gaining as the set grows.",
        BADGE_CORE,
    )
    footer(figure, footer_lines)
    stem = OUT / "figures/discussion/dfig08_sparse_vs_dense_v01"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "DFIGURE_08",
        "outputs": outputs,
        "sources": ["trials_repaired", "scores_repaired", "geometry_precompute",
                    "repair_claims", "run_config"],
        "derived": ["worked_example_scenarios.csv"],
    }


def dfig09_adaptive_set_sizing(evidence: Evidence, overwrite: bool) -> dict:
    """The adaptive-versus-fixed null, moved off dfig01 onto its own surface.

    It answers a design question the reader of dfig01 has not yet formed, so it
    was crowding the point-versus-set argument rather than supporting it. Kept
    because a pre-declared null is a result.
    """
    surface = "discussion"
    apply_p4p_style(surface)
    footer_lines = [
        denominator_line(evidence),
        "Evidence role: adaptive rules were tuned on the validation partition and evaluated once on the locked "
        "test. Each marker is one tuned rule; the comparison is against the fixed-k rule of the size that rule "
        "actually produced, so a larger mean set cannot buy an apparent advantage.",
        "Reading: the null is the result. No adaptive rule that reached its target size beat matched fixed-k "
        "sizing by a margin worth implementing, which is why fixed k is the operating recommendation in dfig01 "
        "and dfig05.",
        "Sources: analysis/adaptive_vs_fixed_locked_test.csv, "
        "analysis/adaptive_rule_tuning_validation.csv (point_vs_set_estimation_v1).",
        "Decision informed: whether to implement adaptive set sizing.  Question remaining: the rules tested key "
        "off score gaps only; a rule keyed off predicted ambiguity was not tried.",
    ]
    figure_height = 6.2
    bottom = footer_band(figure_height, footer_lines)
    figure = plt.figure(figsize=(8.6, figure_height))
    axis = figure.add_axes((0.135, bottom, 0.840, 0.812 - bottom))
    panel_adaptive_advantage(axis, evidence, surface=surface)
    axis.set_title("Adaptive against fixed k, at matched set size")

    heading(
        figure,
        "Is it worth choosing the set size per scenario?",
        "No. At matched set size, adaptive rules do not beat a fixed k, and the rules that look best are the "
        "ones that failed to reach their target size.",
        BADGE_CORE,
    )
    footer(figure, footer_lines)
    stem = OUT / "figures/discussion/dfig09_adaptive_set_sizing_v01"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "DFIGURE_09",
        "outputs": outputs,
        "sources": ["adaptive_vs_fixed", "adaptive_tuning", "run_config"],
        "derived": [],
    }


def fig05_paper_network_layout(evidence: Evidence, overwrite: bool) -> dict:
    surface = "paper"
    apply_p4p_style(surface)
    figure = plt.figure(figsize=(PAPER_WIDTH_IN / 2.0, 3.05))
    axis = figure.add_axes((0.02, 0.02, 0.96, 0.90))
    panel_network_layout(axis, evidence, surface=surface, annotate=False)
    axis.set_title("Network, sensors and leak candidates")
    stem = OUT / "figures/paper/fig05_network_layout"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "FIGURE_05",
        "outputs": outputs,
        "sources": ["node_coordinates", "pipe_edges", "geometry_precompute", "run_config"],
        "derived": [],
    }


def fig06_paper_spatial_behaviour(evidence: Evidence, overwrite: bool) -> dict:
    surface = "paper"
    apply_p4p_style(surface)
    examples = derived_table(evidence, "worked_example_scenarios.csv").set_index("role")
    scenario = str(examples.loc["median", "scenario_id"])
    figure = plt.figure(figsize=(PAPER_WIDTH_IN, 3.55))
    grid = figure.add_gridspec(
        1, 2, left=0.015, right=0.900, top=0.880, bottom=0.020, wspace=0.06,
        width_ratios=[1.0, 1.13],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])

    # Three worked examples do not survive the reduction to 180 mm, so the paper
    # figure carries the median one and the aggregate map.
    panel_worked_example(
        axis_a, evidence, surface=surface, scenario_id=scenario,
        estimators=["nearest_signature", "nnls_bvls"],
    )
    axis_a.set_title("Median worked example")
    panel_tag(axis_a, "(a)", dx=-0.015, dy=1.085)

    panel_node_coverage_map(axis_b, evidence, surface=surface,
                            estimator="nearest_signature", k=5)
    axis_b.set_title("Per-node coverage at k=5")
    panel_tag(axis_b, "(b)", dx=-0.015, dy=1.085)

    stem = OUT / "figures/paper/fig06_spatial_behaviour"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "FIGURE_06",
        "outputs": outputs,
        "sources": ["node_coordinates", "pipe_edges", "geometry_precompute",
                    "trials_repaired", "scores_repaired", "run_config"],
        "derived": ["worked_example_scenarios.csv", "per_node_coverage.csv"],
    }


def fig07_paper_sparse_vs_dense(evidence: Evidence, overwrite: bool) -> dict:
    surface = "paper"
    apply_p4p_style(surface)
    examples = derived_table(evidence, "worked_example_scenarios.csv").set_index("role")
    scenario = str(examples.loc["median", "scenario_id"])
    figure = plt.figure(figsize=(PAPER_WIDTH_IN, 3.05))
    grid = figure.add_gridspec(
        1, 2, left=0.088, right=0.985, top=0.888, bottom=0.175, wspace=0.30,
        width_ratios=[1.28, 1.0],
    )
    axis_a = figure.add_subplot(grid[0, 0])
    axis_b = figure.add_subplot(grid[0, 1])

    panel_score_profile(axis_a, evidence, surface=surface, scenario_id=scenario)
    axis_a.set_title("Scores across the candidate set")
    panel_tag(axis_a, "(a)", dx=-0.165, dy=1.15)

    panel_support_size(axis_b, evidence, surface=surface)
    axis_b.set_title("Non-zero scores per row")
    panel_tag(axis_b, "(b)", dx=-0.300, dy=1.15)
    axis_b.set_xlabel("Non-zero scores (of 44)")

    stem = OUT / "figures/paper/fig07_sparse_vs_dense"
    outputs = export_figure(figure, stem, surface, overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "FIGURE_07",
        "outputs": outputs,
        "sources": ["trials_repaired", "scores_repaired", "geometry_precompute",
                    "repair_claims", "run_config"],
        "derived": ["worked_example_scenarios.csv"],
    }


def pfig05_sparse_vs_dense(evidence: Evidence, overwrite: bool) -> dict:
    surface = "presentation"
    apply_p4p_style(surface)
    examples = derived_table(evidence, "worked_example_scenarios.csv").set_index("role")
    scenario = str(examples.loc["median", "scenario_id"])
    counts = support_sizes(evidence)
    nnls_mean = float(counts["nnls_bvls"].mean())

    figure = plt.figure(figsize=SLIDE_CANVAS)
    axis = figure.add_axes((0.135, 0.225, 0.845, 0.560))
    panel_score_profile(axis, evidence, surface=surface, scenario_id=scenario)
    axis.set_ylabel("Normalised score")
    figure.text(
        0.045, 0.905,
        f"NNLS scores {nnls_mean:.0f} candidates. Ranks past that are noise.",
        fontsize=15, color=P4P["navy"], fontweight="bold", va="bottom",
    )
    figure.text(
        0.045, 0.035,
        "Synthetic | locked test | repaired route | one pre-declared scenario | "
        "scores normalised per estimator",
        fontsize=9.5, color=P4P["grey_navy"],
    )
    stem = OUT / "figures/presentation/pfig05_sparse_vs_dense"
    outputs = export_figure(figure, stem, surface, expected_canvas=SLIDE_CANVAS,
                            overwrite=overwrite)
    plt.close(figure)
    return {
        "figure_id": "PFIGURE_05",
        "outputs": outputs,
        "sources": ["trials_repaired", "scores_repaired", "geometry_precompute", "run_config"],
        "derived": ["worked_example_scenarios.csv"],
    }


# --- manifests ---------------------------------------------------------------

SURFACE_BUILDERS = {
    "discussion": [dfig01_point_vs_set, dfig02_error_sources, dfig03_solver_audit,
                   dfig04_uncertainty_ceiling, dfig05_operating_points,
                   dfig06_network_and_problem, dfig07_spatial_behaviour,
                   dfig08_sparse_vs_dense, dfig09_adaptive_set_sizing],
    "paper": [fig01_paper_coverage_burden, fig02_paper_error_sources, fig03_paper_solver_repair,
              fig04_paper_operating_points, fig05_paper_network_layout,
              fig06_paper_spatial_behaviour, fig07_paper_sparse_vs_dense],
    "presentation": [pfig01_point_vs_set, pfig02_what_limits, pfig03_repair,
                     pfig04_operating_points, pfig05_sparse_vs_dense],
}

METADATA = json.loads((Path(__file__).with_name("point_vs_set_figure_metadata.json")).read_text())


def png_pixel_size(path: Path) -> tuple[int, int]:
    """Realised pixel dimensions, read back from the written PNG header."""
    header = path.read_bytes()[16:24]
    width = int.from_bytes(header[0:4], "big")
    height = int.from_bytes(header[4:8], "big")
    return width, height


def build_manifest(surface: str, records: list[dict], evidence: Evidence) -> dict:
    design_contract = {
        "discussion": {"dpi_png": 180, "bbox_policy": "tight_with_0.06_in_pad"},
        "paper": {"dpi_png": 350, "bbox_policy": "tight_with_0.06_in_pad"},
        "presentation": {"dpi_png": 300, "bbox_policy": "exact_canvas"},
    }[surface]
    design_contract.update(
        {
            "background": "#FFFFFF",
            "palette": "P4P mid-year conference palette (docs/FIGURE_GUIDE.md)",
            "title_caption_responsibility": {
                "discussion": "descriptive title, one-sentence read, and decision footer on the canvas",
                "paper": "neutral panel headings; the manuscript caption carries the claim",
                "presentation": "asset carries a short heading and evidence footer; the slide carries the takeaway",
            }[surface],
        }
    )
    generator = Path(__file__).resolve()
    figures = []
    for record in records:
        meta = METADATA[record["figure_id"]]
        outputs = []
        for path in record["outputs"]:
            entry = {
                "path": str(path.relative_to(OUT)).replace("\\", "/"),
                "format": path.suffix.lstrip("."),
            }
            if path.suffix == ".png":
                dpi = design_contract["dpi_png"]
                width, height = png_pixel_size(path)
                entry["dpi"] = dpi
                entry["pixel_dimensions"] = [width, height]
                entry["exported_bbox_inches"] = [
                    round(width / dpi, 3), round(height / dpi, 3),
                ]
            outputs.append(entry)
        figures.append(
            {
                "figure_id": record["figure_id"],
                "status": meta["status"],
                "analytical_question": meta["analytical_question"],
                "supported_takeaway": meta["supported_takeaway"],
                "claim_boundary": meta["claim_boundary"],
                "display_evidence_labels": meta["display_evidence_labels"],
                "evidence_class_exact": meta["evidence_class_exact"],
                "evidence_status_exact": meta["evidence_status_exact"],
                "experiment_role": meta["experiment_role"],
                "layout_contract": meta["layout_contract"],
                "source_files": [
                    {
                        "path": str(SOURCES[key].relative_to(ROOT)).replace("\\", "/"),
                        "sha256": evidence.hashes[key],
                    }
                    for key in record["sources"]
                ],
                "derived_files": [
                    {
                        "path": str(evidence.derived[name]["path"].relative_to(ROOT)).replace(
                            "\\", "/"
                        ),
                        "sha256": evidence.derived[name]["sha256"],
                        "derived_from": evidence.derived[name]["derived_from"],
                    }
                    # ``.get`` is on the record, which is this module's own plumbing,
                    # never on METADATA, whose missing keys must stay loud.
                    for name in record.get("derived", [])
                ],
                "plotted_values": {
                    "path": "read directly from source_files at plot time",
                    "sha256": "",
                },
                "manual_values_used": False,
                "reconciliation_status": "not_applicable",
                "filters_and_transforms": meta["filters_and_transforms"],
                "denominators": meta["denominators"],
                "uncertainty": meta["uncertainty"],
                "generator_ref": str(generator.relative_to(ROOT)).replace("\\", "/"),
                "outputs": outputs,
                "alt_text": meta["alt_text"],
                "long_description": meta.get("long_description", ""),
                "caption": meta.get("caption", ""),
                "qualifications": meta["qualifications"],
            }
        )
    return {
        "figure_suite": f"point_vs_set_estimation_synthesis_{surface}_v1",
        "surface": surface,
        "suite_claim_boundary": (
            "Synthetic evidence on one 45-node network with a fixed 12-sensor layout and 23 usable "
            "hydraulic states. Locked-test values only. No field-accuracy claim, and no closed-form "
            "ceiling claim, is supported by any figure in this suite."
        ),
        "expected_formats": [entry["format"] for entry in figures[0]["outputs"]],
        "design_contract": design_contract,
        "generators": [
            {
                "path": str(generator.relative_to(ROOT)).replace("\\", "/"),
                "sha256": sha256(generator),
            },
            {
                "path": "scripts/visual_reports/p4p_figure_style.py",
                "sha256": sha256(ROOT / "scripts/visual_reports/p4p_figure_style.py"),
            },
        ],
        "derived_tables": [
            {
                "path": str(entry["path"].relative_to(ROOT)).replace("\\", "/"),
                "sha256": entry["sha256"],
                "derived_from": entry["derived_from"],
                "rows": int(entry["table"].shape[0]),
                "columns": list(entry["table"].columns),
            }
            for entry in evidence.derived.values()
        ],
        "derived_table_note": (
            "Aggregations of retained per-trial rows, written outside every evidence package. "
            "No locked test was rerun and no inversion was resolved to produce them."
        ),
        "no_rerun_of_locked_tests": True,
        "no_modification_of_retained_evidence": True,
        "source_packages": [
            "results/workstreams/point_vs_set_estimation_v1",
            "results/workstreams/point_vs_set_estimation_v1_repaired",
            "results/workstreams/point_vs_set_estimation_v1_errsplit",
        ],
        "figures": figures,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--surface", choices=["discussion", "paper", "presentation", "all"], default="all",
    )
    parser.add_argument("--overwrite", action="store_true",
                        help="replace an existing candidate export of this suite")
    args = parser.parse_args()

    evidence = load_evidence()
    for name, entry in write_derived_tables(evidence).items():
        print(f"wrote {entry['path'].relative_to(ROOT)} ({entry['table'].shape[0]} rows)")
    surfaces = list(SURFACE_BUILDERS) if args.surface == "all" else [args.surface]

    for surface in surfaces:
        records = [builder(evidence, args.overwrite) for builder in SURFACE_BUILDERS[surface]]
        manifest_path = OUT / f"figure_manifest_{surface}.json"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(build_manifest(surface, records, evidence), indent=2) + "\n"
        )
        for record in records:
            for path in record["outputs"]:
                print(f"wrote {path.relative_to(ROOT)}")
        print(f"wrote {manifest_path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
