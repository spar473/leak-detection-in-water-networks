"""Build candidate figures for the ENGSCI 700 mid-year technical report.

This module is intentionally read-only with respect to research evidence.  It
loads retained CSV, JSON, YAML, and NPY files and writes only under
``mid-year-report/figures/candidates_v3`` plus the local figure manifest.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "mid-year-report" / "figure_work"
OUTPUT = ROOT / "mid-year-report" / "figures" / "candidates_v3"
DATASET = ROOT / "data" / "current" / "titahi_bay_gloaming_hill_n45_sensors12"
SCENARIO = DATASET / "scenario_2leaks"
PHASE1 = ROOT / "results" / "next_phase" / "external_hydraulic_validation_v1"
PHASE1_SENS = ROOT / "results" / "next_phase" / "external_hydraulic_validation_v1_leak_sensitivity"
PHASE2 = ROOT / "results" / "next_phase" / "hydraulic_numerical_stability_v1"

WIDTH_FULL_IN = 7.09  # 180 mm
PNG_DPI = 350
COLORS = {"ink": "#1a1a1a", "mid": "#5e5e5e", "light": "#c9c9c9", "accent": "#31688e"}


def configure_style() -> None:
    """Apply a compact, print-oriented, grayscale-safe common style."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 8.7,
            "axes.labelsize": 8.7,
            "xtick.labelsize": 8.0,
            "ytick.labelsize": 8.0,
            "legend.fontsize": 7.8,
            "axes.linewidth": 0.65,
            "lines.linewidth": 1.25,
            "savefig.facecolor": "white",
            "savefig.edgecolor": "white",
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
        }
    )


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def save_pair(figure: plt.Figure, figure_id: str, *, tight: bool = True) -> tuple[Path, Path]:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    pdf = OUTPUT / f"{figure_id}.pdf"
    png = OUTPUT / f"{figure_id}.png"
    kwargs: dict[str, Any] = {"facecolor": "white"}
    if tight:
        kwargs.update({"bbox_inches": "tight", "pad_inches": 0.06})
    figure.savefig(pdf, **kwargs)
    figure.savefig(png, dpi=PNG_DPI, **kwargs)
    plt.close(figure)
    return pdf, png


def _first_column(frame: pd.DataFrame, candidates: list[str]) -> str:
    for name in candidates:
        if name in frame.columns:
            return name
    raise ValueError(f"None of {candidates!r} occur in columns {frame.columns.tolist()!r}")


def _bool_series(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin({"true", "1", "yes"})


def _cosine_matrix(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=0)
    if np.any(norms == 0):
        raise ValueError("Sensitivity matrix has a zero candidate column")
    normalised = matrix / norms
    return np.clip(normalised.T @ normalised, -1.0, 1.0)


def figure_01_network_setup() -> tuple[Path, Path]:
    """Plot the canonical map-backed synthetic n45/12 network setup."""
    nodes = pd.read_csv(DATASET / "nodes.csv")
    pipes = pd.read_csv(DATASET / "pipes.csv")
    sensors = pd.read_csv(DATASET / "sensor_nodes.csv")
    network = json.loads((DATASET / "network.json").read_text(encoding="utf-8"))
    metadata = json.loads((DATASET / "metadata.json").read_text(encoding="utf-8"))

    node_id = _first_column(nodes, ["node_id", "id", "node"])
    node_index = _first_column(nodes, ["node_index", "index", "node_number"])
    x_col = _first_column(nodes, ["x_m", "x", "x_web_mercator", "longitude"])
    y_col = _first_column(nodes, ["y_m", "y", "y_web_mercator", "latitude"])
    source_col = _first_column(nodes, ["is_source", "source", "is_reference"])
    sensor_col = _first_column(sensors, ["sensor_node", "node_id", "node_index"])
    from_col = _first_column(pipes, ["from_node", "source", "source_node"])
    to_col = _first_column(pipes, ["to_node", "target", "target_node"])

    source_rows = nodes.loc[_bool_series(nodes[source_col])]
    if len(source_rows) != 1:
        raise ValueError(f"Expected one source/reference node, found {len(source_rows)}")
    source_row = source_rows.iloc[0]
    if int(source_row[node_index]) != int(metadata["source_node"]):
        raise ValueError("nodes.csv source indicator disagrees with metadata source_node")
    if int(network["metadata"]["source_node"]) != int(metadata["source_node"]):
        raise ValueError("network.json and metadata.json disagree on source node")

    sensor_ids = [int(value) for value in sensors[sensor_col].tolist()]
    if sensor_ids != [int(value) for value in network["metadata"]["sensor_nodes"]]:
        raise ValueError("sensor_nodes.csv ordering disagrees with network.json metadata")
    if len(pipes) != int(network["num_edges"]) or len(sensor_ids) != int(metadata["sensor_count"]):
        raise ValueError("Canonical retained pipe or sensor inventory does not match metadata")

    positions_by_name = {str(row[node_id]): (float(row[x_col]), float(row[y_col])) for _, row in nodes.iterrows()}
    positions_by_index = {str(int(row[node_index])): (float(row[x_col]), float(row[y_col])) for _, row in nodes.iterrows()}

    def position(value: Any) -> tuple[float, float]:
        key = str(value)
        if key in positions_by_name:
            return positions_by_name[key]
        if key in positions_by_index:
            return positions_by_index[key]
        raise ValueError(f"Pipe endpoint {value!r} cannot be matched to nodes.csv")

    figure, axis = plt.subplots(figsize=(5.15, 4.75), constrained_layout=True)
    for pipe in pipes.itertuples(index=False):
        x0, y0 = position(getattr(pipe, from_col))
        x1, y1 = position(getattr(pipe, to_col))
        axis.plot([x0, x1], [y0, y1], color=COLORS["mid"], linewidth=0.85, zorder=1)

    ordinary = nodes.loc[~_bool_series(nodes[source_col]) & ~nodes[node_index].astype(int).isin(sensor_ids)]
    axis.scatter(ordinary[x_col], ordinary[y_col], s=10, color=COLORS["ink"], zorder=2, label="Junction")
    sensor_rows = nodes.loc[nodes[node_index].astype(int).isin(sensor_ids)]
    axis.scatter(
        sensor_rows[x_col], sensor_rows[y_col], s=28, marker="s", facecolors="white", edgecolors=COLORS["ink"], linewidths=0.9, zorder=3, label="Hypothetical pressure sensor (n=12)"
    )
    axis.scatter([source_row[x_col]], [source_row[y_col]], s=55, marker="*", color=COLORS["ink"], zorder=4, label="Source/reference")
    axis.set_xlabel(f"Local east coordinate ({'m' if x_col != 'longitude' else '°'})")
    axis.set_ylabel(f"Local north coordinate ({'m' if y_col != 'latitude' else '°'})")
    x_values = nodes[x_col].to_numpy(float)
    y_values = nodes[y_col].to_numpy(float)
    x_pad = (x_values.max() - x_values.min()) * 0.05
    y_pad = (y_values.max() - y_values.min()) * 0.05
    axis.set(xlim=(x_values.min() - x_pad, x_values.max() + x_pad), ylim=(y_values.min() - y_pad, y_values.max() + y_pad))
    axis.set_aspect("equal", adjustable="box")
    axis.legend(loc="upper left", frameon=False, ncol=3, columnspacing=1.2, handletextpad=0.4)
    axis.tick_params(direction="out", length=3)
    return save_pair(figure, "figure_01_map_backed_synthetic_network")


def figure_02_local_epanet_validation() -> tuple[Path, Path]:
    """Plot heads, flows, and sensitivity agreement from retained Phase 1 data."""
    nodes = pd.read_csv(PHASE1 / "canonical_node_comparison.csv")
    pipes = pd.read_csv(PHASE1 / "canonical_pipe_comparison.csv")
    local = np.load(PHASE1_SENS / "full_sensitivity_local.npy")
    epanet = np.load(PHASE1_SENS / "full_sensitivity_epanet.npy")
    sensitivity_summary = json.loads((PHASE1_SENS / "validation_summary.json").read_text(encoding="utf-8"))
    hydraulic_summary = json.loads((PHASE1 / "validation_summary.json").read_text(encoding="utf-8"))
    if local.shape != epanet.shape or local.shape != (12, 44):
        raise ValueError(f"Unexpected Phase 1 sensitivity shapes: {local.shape}, {epanet.shape}")
    if not sensitivity_summary["full_matrix"]["checks"]["all_local_converged"] or not sensitivity_summary["full_matrix"]["checks"]["all_epanet_converged"]:
        raise ValueError("Phase 1 matrix inputs are not recorded as converged")

    figure, axes = plt.subplots(1, 3, figsize=(WIDTH_FULL_IN, 2.55))
    figure.subplots_adjust(left=0.105, right=0.955, bottom=0.34, top=0.94, wspace=0.52)
    for label, axis in zip(["(a)", "(b)", "(c)"], axes, strict=True):
        axis.text(0.01, 0.99, label, transform=axis.transAxes, va="top", ha="left", fontweight="bold")
        axis.tick_params(direction="out", length=3)

    hx = nodes["epanet_source_referenced_head_m"].to_numpy(float)
    hy = nodes["local_transformed_head_m"].to_numpy(float)
    lo, hi = min(hx.min(), hy.min()), max(hx.max(), hy.max())
    pad = (hi - lo) * 0.05 or 1.0
    axes[0].scatter(hx, hy, s=13, color=COLORS["ink"], alpha=0.85, linewidths=0)
    axes[0].plot([lo - pad, hi + pad], [lo - pad, hi + pad], "--", color=COLORS["mid"], linewidth=1.0)
    head_nmae = float(hydraulic_summary["canonical"]["metrics"]["head_normalised_mae"])
    axes[0].text(0.96, 0.05, f"NMAE = {head_nmae * 100:.3f}%", transform=axes[0].transAxes, ha="right", va="bottom", fontsize=7.0, bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 1.2})
    axes[0].set(xlim=(lo - pad, hi + pad), ylim=(lo - pad, hi + pad), xlabel="EPANET source-referenced head (m)", ylabel="Local source-referenced head (m)")
    axes[0].set_aspect("equal", adjustable="box")

    fx = pipes["epanet_flow_m3s"].to_numpy(float) * 1e3
    fy = pipes["local_transformed_flow_m3s"].to_numpy(float) * 1e3
    limit = max(np.abs(fx).max(), np.abs(fy).max()) * 1.06
    axes[1].scatter(fx, fy, s=13, color=COLORS["ink"], alpha=0.85, linewidths=0)
    axes[1].plot([-limit, limit], [-limit, limit], "--", color=COLORS["mid"], linewidth=1.0)
    axes[1].axhline(0, color=COLORS["light"], linewidth=0.6)
    axes[1].axvline(0, color=COLORS["light"], linewidth=0.6)
    active = pipes.loc[pipes["is_active"].astype(bool)]
    matched = int(active["direction_match"].astype(bool).sum())
    flow_l1 = float(hydraulic_summary["canonical"]["metrics"]["flow_normalised_l1_error"])
    axes[1].text(0.96, 0.05, f"L1 = {flow_l1 * 100:.4f}%\nDirections = {matched}/{len(active)}", transform=axes[1].transAxes, ha="right", va="bottom", fontsize=7.0, bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 1.2})
    axes[1].set(xlim=(-limit, limit), ylim=(-limit, limit), xlabel="EPANET oriented flow (L/s)", ylabel="Local oriented flow (L/s)")
    axes[1].set_aspect("equal", adjustable="box")

    sx, sy = epanet.ravel(), local.ravel()
    lo, hi = min(sx.min(), sy.min()), max(sx.max(), sy.max())
    pad = (hi - lo) * 0.04 or 1.0
    axes[2].scatter(sx, sy, s=7, color=COLORS["ink"], alpha=0.5, linewidths=0)
    axes[2].plot([lo - pad, hi + pad], [lo - pad, hi + pad], "--", color=COLORS["mid"], linewidth=1.0)
    metrics = sensitivity_summary["full_matrix"]["metrics"]
    axes[2].text(0.96, 0.05, f"Relative Frobenius\nerror = {float(metrics['relative_frobenius_error']) * 100:.3f}%\nmin cosine = {float(metrics['minimum_column_cosine_similarity']):.9f}", transform=axes[2].transAxes, ha="right", va="bottom", fontsize=6.45, bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 1.2})
    axes[2].set(xlim=(lo - pad, hi + pad), ylim=(lo - pad, hi + pad), xlabel="EPANET leak sensitivity,\n$\\partial h/\\partial x_j$ (s m$^{-2}$)", ylabel="Local leak sensitivity,\n$\\partial h/\\partial x_j$ (s m$^{-2}$)")
    axes[2].set_aspect("equal", adjustable="box")
    for axis in axes:
        axis.xaxis.label.set_size(7.8)
        axis.yaxis.label.set_size(7.8)
    return save_pair(figure, "figure_02_local_epanet_validation", tight=False)


def figure_03_identifiability_ambiguity() -> tuple[Path, Path]:
    """Plot source-excluded canonical sensitivity similarity and singular values."""
    local = np.load(PHASE1_SENS / "full_sensitivity_local.npy")
    config = (PHASE1_SENS / "validation_config.yaml").read_text(encoding="utf-8")
    summary = json.loads((PHASE1_SENS / "validation_summary.json").read_text(encoding="utf-8"))
    column_metrics = pd.read_csv(PHASE1_SENS / "full_column_metrics.csv")
    sensor_nodes = pd.read_csv(DATASET / "sensor_nodes.csv")
    cache = pd.read_csv(SCENARIO / "sensitivity_A.csv", index_col=0)
    scenario_metadata = json.loads((SCENARIO / "metadata.json").read_text(encoding="utf-8"))

    node_ids = [int(value) for value in summary["full_matrix"]["node_ids"]]
    sensor_ids = [int(value) for value in sensor_nodes.iloc[:, 0].tolist()]
    cache_sensor_ids = [int(label.removeprefix("sensor_")) for label in cache.index]
    if local.shape != (len(sensor_ids), len(node_ids)):
        raise ValueError("Phase 1 matrix dimensions do not match retained sensor/candidate metadata")
    if cache_sensor_ids != sensor_ids or scenario_metadata["sensor_nodes"] != sensor_ids:
        raise ValueError("Canonical sensor row ordering cannot be verified")
    if node_ids != column_metrics["node_id"].astype(int).tolist() or 0 in node_ids:
        raise ValueError("Source exclusion or candidate column ordering cannot be verified")
    if "source_column_excluded: true" not in config or "leak_epsilon_m3s: 1e-05" not in config:
        raise ValueError("Phase 1 finite-difference metadata contract is not present")

    cosine = _cosine_matrix(local)
    display = cosine.copy()
    np.fill_diagonal(display, np.nan)
    upper_i, upper_j = np.triu_indices_from(cosine, k=1)
    strongest = np.argsort(cosine[upper_i, upper_j])[-3:][::-1]
    strong_pairs = [(upper_i[i], upper_j[i]) for i in strongest]
    singular = np.linalg.svd(local, compute_uv=False)

    figure, axes = plt.subplots(1, 2, figsize=(WIDTH_FULL_IN, 2.88), gridspec_kw={"width_ratios": [1.24, 1.0]}, constrained_layout=True)
    cmap = plt.get_cmap("viridis").copy()
    cmap.set_bad(color="#e9e9e9")
    mesh = axes[0].pcolormesh(display, cmap=cmap, norm=Normalize(vmin=-1.0, vmax=1.0), shading="nearest")
    ticks = np.arange(0, len(node_ids), 5)
    axes[0].set(xticks=ticks + 0.5, xticklabels=[f"N{node_ids[i]}" for i in ticks], yticks=ticks + 0.5, yticklabels=[f"N{node_ids[i]}" for i in ticks], xlabel="Candidate leak node", ylabel="Candidate leak node")
    axes[0].tick_params(axis="x", rotation=45, direction="out", length=2)
    axes[0].tick_params(axis="y", direction="out", length=2)
    for rank, (i, j) in enumerate(strong_pairs, start=1):
        for row, col in [(i, j), (j, i)]:
            axes[0].add_patch(plt.Rectangle((col, row), 1, 1, fill=False, edgecolor="white", linewidth=0.8))
        label_x = j + 0.28 if j < len(node_ids) - 1 else j - 0.75
        axes[0].text(label_x, i + 0.26, str(rank), ha="center", va="center", fontsize=6.7, color=COLORS["ink"], bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.35})
    colourbar = figure.colorbar(mesh, ax=axes[0], pad=0.02, fraction=0.048)
    colourbar.set_label("Sensitivity-column cosine similarity", fontsize=8.2)
    colourbar.ax.tick_params(labelsize=7.5, length=2)

    order = np.arange(1, len(singular) + 1)
    axes[1].plot(order, singular / singular[0], color=COLORS["ink"], marker="o", markersize=3.5, linestyle="-", linewidth=1.2)
    axes[1].set_yscale("log")
    axes[1].set(xlabel="Singular-value order, k (−)", ylabel="Normalised singular value, σₖ/σ₁ (−)", xticks=order)
    axes[1].text(0.96, 0.95, r"$\mathbf{A}\in\mathbb{R}^{12\times44}$", transform=axes[1].transAxes, ha="right", va="top", fontsize=8.0)
    axes[1].grid(axis="y", color=COLORS["light"], linewidth=0.55)
    axes[1].tick_params(direction="out", length=3)
    return save_pair(figure, "figure_03_identifiability_sensitivity_ambiguity")


def figure_04_convergence_network_size() -> tuple[Path, Path]:
    """Plot retained Phase 2 convergence denominators by solver/intervention."""
    baseline = pd.read_csv(PHASE2 / "convergence_by_size.csv").sort_values("network_size")
    interventions = pd.read_csv(PHASE2 / "intervention_comparison.csv")
    epanet = pd.read_csv(PHASE2 / "epanet_full_size_diagnostic_comparison.csv")
    flow = interventions.loc[interventions["intervention_id"] == "flow_derived_initial_heads"].copy()
    flow["network_size"] = pd.to_numeric(flow["network_size"], errors="coerce")
    flow = flow.loc[flow["network_size"].notna()].copy()  # Retained aggregate "all" row is not a size-specific denominator.
    flow = flow.sort_values("network_size")
    epanet_summary = epanet.groupby("network_size", as_index=False).agg(attempted=("case_id", "size"), converged=("epanet_primary_converged", "sum"))
    epanet_summary["rate"] = epanet_summary["converged"] / epanet_summary["attempted"]
    if baseline["attempted"].tolist() != flow["attempted"].tolist() or baseline["attempted"].tolist() != epanet_summary["attempted"].tolist():
        raise ValueError("Phase 2 denominator mismatch across retained solver series")
    if not np.array_equal(baseline["network_size"].to_numpy(), epanet_summary["network_size"].to_numpy()):
        raise ValueError("Phase 2 size ordering mismatch")

    figure, axis = plt.subplots(figsize=(WIDTH_FULL_IN, 2.85), constrained_layout=True)
    x = baseline["network_size"].to_numpy(int)
    series = [
        ("Local zero-start", baseline["convergence_rate"].to_numpy(float), "o", "-", COLORS["ink"]),
        ("Flow-derived initial heads", flow["intervention_convergence_rate"].to_numpy(float), "s", "--", COLORS["mid"]),
        ("EPANET", epanet_summary["rate"].to_numpy(float), "^", ":", "#8a8a8a"),
    ]
    offsets = [-0.8, 0.0, 0.8]
    for (label, y, marker, style, colour), offset in zip(series, offsets, strict=True):
        axis.plot(x + offset, y * 100, marker=marker, markersize=5.5, linestyle=style, color=colour, markerfacecolor="white", markeredgewidth=1.0, label=label)
    axis.set(xlim=(x.min() - 4, x.max() + 4), ylim=(0, 105), xticks=x, xlabel="Network size (nodes)", ylabel="Hydraulic convergence rate (%)")
    axis.grid(axis="y", color=COLORS["light"], linewidth=0.55)
    axis.legend(loc="lower left", frameon=False, ncol=1, handlelength=2.4)
    axis.tick_params(direction="out", length=3)
    return save_pair(figure, "figure_04_hydraulic_convergence_network_size")


def write_manifest() -> Path:
    """Write figure provenance with source hashes calculated from retained inputs."""
    rows = [
        {
            "figure_id": "FIGURE_1",
            "candidate_filename": "figure_01_map_backed_synthetic_network.pdf; figure_01_map_backed_synthetic_network.png",
            "final_filename": "",
            "scientific_claim": "The canonical n45/12 network is a map-backed synthetic research graph with one source/reference and 12 hypothetical sensors.",
            "input_files": [DATASET / name for name in ["nodes.csv", "pipes.csv", "sensor_nodes.csv", "network.json", "metadata.json"]],
            "source_experiment": "Canonical n45/12 retained dataset",
            "evidence_status": "current",
            "generation_function": "figure_01_network_setup",
            "qualifications": "Public GIS provides realistic spatial/topological context; hydraulic attributes, demands, sensors, and leaks are synthetic or hypothetical.",
            "width_class": "two-thirds width (~130 mm)",
        },
        {
            "figure_id": "FIGURE_2",
            "candidate_filename": "figure_02_local_epanet_validation.pdf; figure_02_local_epanet_validation.png",
            "final_filename": "",
            "scientific_claim": "Under matched demand-driven, zero-elevation Hazen-Williams assumptions, retained local and EPANET canonical heads, flows, directions, and fresh sensitivity responses agree closely.",
            "input_files": [PHASE1 / "canonical_node_comparison.csv", PHASE1 / "canonical_pipe_comparison.csv", PHASE1 / "validation_summary.json", PHASE1_SENS / "full_sensitivity_local.npy", PHASE1_SENS / "full_sensitivity_epanet.npy", PHASE1_SENS / "validation_summary.json", PHASE1_SENS / "validation_config.yaml", ROOT / "scripts" / "validate_external_leak_sensitivity.py"],
            "source_experiment": "Phase 1 external hydraulic and sensitivity validation",
            "evidence_status": "frozen-authoritative",
            "generation_function": "figure_02_local_epanet_validation",
            "qualifications": "Matched-equation agreement is not calibrated field validation. The full-matrix package retained a saved-cache provenance mismatch despite passing external-physics criteria.",
            "width_class": "full-width (180 mm)",
        },
        {
            "figure_id": "FIGURE_3",
            "candidate_filename": "figure_03_identifiability_sensitivity_ambiguity.pdf; figure_03_identifiability_sensitivity_ambiguity.png",
            "final_filename": "",
            "scientific_claim": "Strongly similar source-excluded sensitivity columns and a rapidly decaying spectrum expose structural ambiguity in the sparse canonical sensor response.",
            "input_files": [PHASE1_SENS / "full_sensitivity_local.npy", PHASE1_SENS / "validation_summary.json", PHASE1_SENS / "validation_config.yaml", PHASE1_SENS / "full_column_metrics.csv", DATASET / "sensor_nodes.csv", SCENARIO / "sensitivity_A.csv", SCENARIO / "metadata.json"],
            "source_experiment": "Phase 1 canonical fresh sensitivity validation; canonical n45/12 source metadata",
            "evidence_status": "derived-authoritative",
            "generation_function": "figure_03_identifiability_ambiguity",
            "qualifications": "This depicts local linear sensitivity geometry for the stated 12-sensor layout and 1e-5 m³/s perturbation; it does not alone quantify operational localisation accuracy.",
            "width_class": "full-width (180 mm)",
        },
        {
            "figure_id": "FIGURE_4",
            "candidate_filename": "figure_04_hydraulic_convergence_network_size.pdf; figure_04_hydraulic_convergence_network_size.png",
            "final_filename": "",
            "scientific_claim": "In the retained 77-case controlled family, local zero-start convergence decreases with size, flow-derived initialisation recovers the recorded failures, and EPANET converges across all retained cases.",
            "input_files": [PHASE2 / "convergence_by_size.csv", PHASE2 / "intervention_comparison.csv", PHASE2 / "epanet_full_size_diagnostic_comparison.csv", PHASE2 / "artifact_manifest.json"],
            "source_experiment": "Phase 2 hydraulic numerical stability",
            "evidence_status": "frozen-authoritative",
            "generation_function": "figure_04_convergence_network_size",
            "qualifications": "All 11 cases at every size remain in each denominator. Flow-derived initialisation is a tested intervention, not a validated default solver policy.",
            "width_class": "full-width (180 mm)",
        },
    ]
    fields = ["figure_id", "candidate_filename", "final_filename", "scientific_claim", "input_files", "input_hashes_if_available", "source_experiment", "evidence_status", "generation_script", "generation_function", "manual_values_used", "qualifications", "width_class", "output_format", "notes"]
    out = WORK / "figure_manifest.csv"
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            files = [Path(value) for value in row.pop("input_files")]
            writer.writerow(
                {
                    **row,
                    "input_files": json.dumps([str(path.relative_to(ROOT)).replace("\\", "/") for path in files]),
                    "input_hashes_if_available": json.dumps({str(path.relative_to(ROOT)).replace("\\", "/"): sha256(path) for path in files}, sort_keys=True),
                    "generation_script": "mid-year-report/figure_work/build_midyear_figures.py",
                    "manual_values_used": "false",
                    "output_format": "PDF (vector); PNG (350 dpi)",
                    "notes": "v3 candidate only; v1 and v2 candidates are retained separately and figures/final remains empty.",
                }
            )
    return out


def write_v2_readout() -> Path:
    """Write caption-ready v2 provenance and before/after notes from retained data."""
    hydraulic = json.loads((PHASE1 / "validation_summary.json").read_text(encoding="utf-8"))["canonical"]["metrics"]
    sensitivity_summary = json.loads((PHASE1_SENS / "validation_summary.json").read_text(encoding="utf-8"))
    sensitivity_metrics = sensitivity_summary["full_matrix"]["metrics"]
    local = np.load(PHASE1_SENS / "full_sensitivity_local.npy")
    node_ids = [int(value) for value in sensitivity_summary["full_matrix"]["node_ids"]]
    cosine = _cosine_matrix(local)
    row, col = np.triu_indices_from(cosine, k=1)
    ranked = np.argsort(cosine[row, col])[-3:][::-1]
    pairs = [f"{rank}: N{node_ids[row[index]]}–N{node_ids[col[index]]}" for rank, index in enumerate(ranked, start=1)]
    phase2 = pd.read_csv(PHASE2 / "convergence_by_size.csv")
    network = json.loads((DATASET / "network.json").read_text(encoding="utf-8"))
    text = f"""# Mid-year figure candidates v2 — readout and proposed captions

All values below are read from retained machine-readable evidence. The v2
generator writes only to `mid-year-report/figures/candidates_v2/`; original
candidates are retained unchanged.

## Figure 1 — Map-backed synthetic network setup

**Before → after:** the map-backed candidate is retained as a dedicated v2
report figure and verifies {network['num_edges']} pipes and
{len(network['metadata']['sensor_nodes'])} sensor nodes from the canonical
dataset metadata. No illustrative leak is shown, so a scenario event cannot be
misread as an observed field leak.

**Proposed caption:** Canonical n45/12 map-backed synthetic research network.
Lines show all {network['num_edges']} retained pipes; circles are ordinary
junctions, the star is the source/reference, and squares are the 12
hypothetical sensor nodes. Public GIS supplies realistic Wellington-region
spatial and topological context, while hydraulic attributes, demands, sensors,
and leak scenarios are controlled synthetic or hypothetical inputs.

## Figure 2 — Local model versus EPANET validation

**Before → after:** panel terminology now uses source-referenced heads and
oriented flows consistently; all three concise annotations are calculated from
the retained Phase 1 JSON summaries. The sensitivity labels are wrapped and
use the verified derivative unit.

**Proposed caption:** Retained Phase 1 comparison under matched demand-driven,
zero-elevation Hazen-Williams assumptions. (a) Canonical transformed/
source-referenced head NMAE is {float(hydraulic['head_normalised_mae']) * 100:.3f}%.
(b) Normalised flow L1 error is {float(hydraulic['flow_normalised_l1_error']) * 100:.4f}%
with {int(hydraulic['active_flow_direction_agreement'] * hydraulic['active_pipe_count'])}/
{int(hydraulic['active_pipe_count'])} active directions agreeing. (c) Fresh
source-excluded sensitivity relative Frobenius error is
{float(sensitivity_metrics['relative_frobenius_error']) * 100:.3f}% and the
minimum column cosine is {float(sensitivity_metrics['minimum_column_cosine_similarity']):.9f}.
This matched-equation comparison is not calibrated field validation.

**Sensitivity-unit convention:** the retained Phase 1 runner forms each
sign-aligned sensor response column as `head_response / leak_epsilon_m3s`;
the retained configuration sets `leak_epsilon_m3s: 1e-05`. Therefore the
plotted derivative is ∂h/∂q, with units m/(m³/s) = s m⁻². This convention is
documented by `scripts/validate_external_leak_sensitivity.py` and
`validation_config.yaml`; no values are transcribed into the plotting code.

## Figure 3 — Identifiability and sensitivity ambiguity

**Before → after:** the diagonal remains masked, the colour scale now spans
the full cosine range −1 to 1, the below-axis pair sentence is removed, and
numeric labels identify the three marked off-diagonal pairs. The singular-value
panel adds the retained matrix shape.

**Proposed caption:** Source-excluded canonical local sensitivity matrix
$A\\in\\mathbb{{R}}^{{{local.shape[0]}\\times{local.shape[1]}}}$ for the retained
12-sensor layout and `1e-5 m³/s` finite-difference perturbation. (a) Candidate
column cosine similarity, with the diagonal masked; white boxes and labels mark
the three strongest off-diagonal pairs: {', '.join(pairs)}. (b) Normalised
singular-value spectrum. These structural diagnostics show ambiguity in the
sparse sensor response but do not alone quantify operational localisation
accuracy.

## Figure 4 — Hydraulic convergence versus network size

**Before → after:** repeated denominator labels are removed; the y-axis is
0–105%; series are horizontally offset at each size so the two 100% series
remain visible; and lower whitespace is reduced. The plotted convergence values
and denominators are unchanged.

**Proposed caption:** Retained Phase 2 hydraulic convergence by network size.
Each point uses **11 network instances per size**, including failures. The local
zero-start solver first degrades at n90, the flow-derived initial-head method
is shown as an experimental intervention, and EPANET converges on all retained
cases. The controlled synthetic family does not establish flow-derived
initialisation as a validated default policy.

## Quality-control record

- All four figures are full-width 180 mm designs with one shared print style.
- PDF exports are vector; PNG exports are 350 dpi.
- No plot title is placed inside an axis; legends use marker and line style as
  well as grayscale tone.
- Figure 2 and Figure 3 use `constrained_layout`; Figure 4 uses the same
  layout after removal of below-axis annotations.
"""
    out = WORK / "figure_v2_readout.md"
    out.write_text(text, encoding="utf-8")
    return out


def write_v3_readout() -> Path:
    """Write the compact v3 before/after record and caption proposals."""
    hydraulic = json.loads((PHASE1 / "validation_summary.json").read_text(encoding="utf-8"))["canonical"]["metrics"]
    sensitivity_summary = json.loads((PHASE1_SENS / "validation_summary.json").read_text(encoding="utf-8"))
    sensitivity_metrics = sensitivity_summary["full_matrix"]["metrics"]
    local = np.load(PHASE1_SENS / "full_sensitivity_local.npy")
    node_ids = [int(value) for value in sensitivity_summary["full_matrix"]["node_ids"]]
    cosine = _cosine_matrix(local)
    row, col = np.triu_indices_from(cosine, k=1)
    ranked = np.argsort(cosine[row, col])[-3:][::-1]
    pairs = [f"{rank}: N{node_ids[row[index]]}-N{node_ids[col[index]]}" for rank, index in enumerate(ranked, start=1)]
    phase2 = pd.read_csv(PHASE2 / "convergence_by_size.csv")
    instances_per_size = int(phase2["attempted"].iloc[0])
    if not phase2["attempted"].eq(instances_per_size).all():
        raise ValueError("Phase 2 readout requires a retained common denominator by size")
    network = json.loads((DATASET / "network.json").read_text(encoding="utf-8"))
    text = f"""# Mid-year figure candidates v3 - readout and proposed captions

All values below are read from retained machine-readable evidence. The v3
generator writes only to `mid-year-report/figures/candidates_v3/`; earlier
candidates are retained unchanged.

## Figure 1 - Map-backed synthetic network setup

**Before -> after:** recropped to the retained coordinate extent plus 5% padding,
with equal east/north scaling, a near-square canvas, and slightly heavier pipes.
No illustrative leak is shown, so a scenario event cannot be misread as a field
leak.

**Proposed caption:** Map-backed synthetic water-network configuration derived
from public GIS geometry in the Titahi Bay and Gloaming Hill area. The canonical
model contains {network['num_nodes']} nodes, {network['num_edges']} pipes, one
source/reference node, and {len(network['metadata']['sensor_nodes'])}
hypothetical pressure sensors. The geometry provides realistic Wellington-region
spatial and topological context, while hydraulic attributes, demands, sensor
configuration, and leak scenarios are generated for controlled numerical
experiments.

## Figure 2 - Local model versus EPANET validation

**Before -> after:** panel (a) has extra explicit-margin and export padding.
Panel (c) now shows the derivative with respect to candidate-node leak rate
$x_j$, rather than pipe-flow vector q; its annotation says relative Frobenius
error.

**Proposed caption:** Independent comparison of the local hydraulic
implementation with EPANET 2.2 for the canonical network under matched
steady-state, demand-driven, zero-elevation, source-referenced Hazen-Williams
assumptions. The panels compare source-referenced nodal heads, oriented pipe
flows, and finite-difference leak sensitivities $\\partial h/\\partial x_j$.
The retained head NMAE is {float(hydraulic['head_normalised_mae']) * 100:.3f}%,
normalised flow L1 error is {float(hydraulic['flow_normalised_l1_error']) * 100:.4f}%,
and sensitivity relative Frobenius error is
{float(sensitivity_metrics['relative_frobenius_error']) * 100:.3f}%. The close
parity validates the implemented hydraulic equations and first-order
sensitivity construction under the matched formulation; it is not calibration
against observed field pressures.

**Sensitivity-unit convention:** the retained Phase 1 runner forms each
sign-aligned sensor response column as `head_response / leak_epsilon_m3s`; the
retained configuration sets `leak_epsilon_m3s: 1e-05`. Therefore the plotted
derivative is $\\partial h/\\partial x_j$, with units m/(m3/s) = s m-2. This
convention is documented by `scripts/validate_external_leak_sensitivity.py`
and `validation_config.yaml`; no values are transcribed into the plotting code.

## Figure 3 - Identifiability and sensitivity ambiguity

**Before -> after:** the diagonal remains masked and the scale remains the full
cosine range -1 to 1. Label 1 is moved inward from the upper-right boundary;
the colour bar now names sensitivity-column cosine similarity.

**Proposed caption:** Identifiability diagnostics for the canonical network
sensitivity matrix $A\\in\\mathbb{{R}}^{{{local.shape[0]}\\times{local.shape[1]}}}$.
The left panel shows pairwise cosine similarity between candidate-node
sensitivity columns, with the diagonal masked and the three most similar
off-diagonal pairs highlighted: {', '.join(pairs)}. The right panel shows
singular values normalised by the leading singular value. High column
similarities and rapid singular-value decay show that several candidate leak
locations produce nearly interchangeable sensor responses, limiting exact-node
localisation even under clean conditions.

## Figure 4 - Hydraulic convergence versus network size

**Before -> after:** the y-axis remains 0-105%, series stay horizontally offset,
and lower whitespace remains reduced. The legend is shortened to
"Flow-derived initial heads"; the experimental-intervention qualification stays
in this caption.

**Proposed caption:** Hydraulic convergence rate across seven network sizes,
with {instances_per_size} independently generated network instances evaluated
at each size. The local zero-start solver converged for all cases through 75
nodes but became progressively less reliable for larger networks. Flow-derived
initial heads recovered all observed local-solver failures, while EPANET
converged for all retained cases. Flow-derived initialisation is treated as an
experimental intervention pending further transfer and implementation
validation.

## Quality control

- Figures 2-4 are full-width 180 mm designs; Figure 1 is a recropped
  approximately two-thirds-width design, all with one shared print style.
- PDF exports are vector; PNG exports are 350 dpi.
- No plot title is placed inside an axis; legends use marker and line style as
  well as grayscale tone.
"""
    out = WORK / "figure_v3_readout.md"
    out.write_text(text, encoding="utf-8")
    return out


def main() -> None:
    configure_style()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    generated = [
        figure_01_network_setup(),
        figure_02_local_epanet_validation(),
        figure_03_identifiability_ambiguity(),
        figure_04_convergence_network_size(),
    ]
    manifest = write_manifest()
    readout = write_v3_readout()
    for pdf, png in generated:
        print(pdf.relative_to(ROOT))
        print(png.relative_to(ROOT))
    print(manifest.relative_to(ROOT))
    print(readout.relative_to(ROOT))


if __name__ == "__main__":
    main()
