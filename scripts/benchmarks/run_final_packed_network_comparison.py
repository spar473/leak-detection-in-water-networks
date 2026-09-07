#!/usr/bin/env python3
# ruff: noqa: E402, I001
"""Compare matched linear and nonlinear point estimators on the packed network.

The observations are the retained nonlinear simulations from the 770-node
canonical parent.  Nonlinear inversion is performed on the 179-node exact
reduction, which is proven equivalent at every protected sensor and candidate
node.  The linear comparator is the exhaustive profiled-amplitude nearest-
signature estimator retained by the same Phase-8 experiment.

This is a fresh exploratory result package.  It never writes into the frozen
network-design evidence directories and it does not replace locked results.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "p4p-matplotlib-cache"))

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from network_design.build_localisation_validation import load_context  # noqa: E402
from network_design.build_sensitivity_validation import make_presolve  # noqa: E402
from research_pipeline import nonlinear_estimation as nle  # noqa: E402
from visual_reports.p4p_figure_style import (  # noqa: E402
    P4P,
    apply_p4p_style,
    export_figure,
    finish_axis,
)


STUDY = ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill"
EVIDENCE = STUDY / "localisation_validation"
DEFAULT_OUTPUT = ROOT / "results" / "final" / "nonlinear_vs_linear_packed_network"
DEFAULT_STATES = (195, 34, 114)  # minimum, median and peak demand Phase-9 states
DEFAULT_NOISE_REPLICATES = 3
RUN_SEED = 20260907
METHOD_LABELS = {
    "linear_nearest_signature": "Linear nearest signature",
    "nonlinear_one_sparse": "Nonlinear one-sparse",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def git_commit() -> str:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True
    )
    return result.stdout.strip()


def stable_rng(*keys: object) -> np.random.Generator:
    payload = ":".join([str(RUN_SEED), *(str(key) for key in keys)]).encode("utf-8")
    seed = int.from_bytes(hashlib.sha256(payload).digest()[:8], "little", signed=False)
    return np.random.default_rng(seed)


class ExactPackedProbe:
    """Warm-started exact-reduced probe for one packed-parent demand state."""

    def __init__(self, arm: object, demands: np.ndarray, sensor_nodes: list[int]):
        self.arm = arm
        self.solver = arm.solver
        self.demands = np.asarray(demands, dtype=float)
        self.sensor_nodes = [int(node) for node in sensor_nodes]
        initial = make_presolve(arm)(self.demands, None, None)
        baseline = self.solver.solve(self.demands, leaks=None, initial_heads=initial)
        if not float(baseline["residual"]) < float(self.solver.tolerance):
            raise RuntimeError(f"exact baseline residual is unacceptable: {baseline['residual']}")
        self.baseline_heads = np.asarray(baseline["heads"], dtype=float)
        self.baseline_record = baseline

    def full_heads(self, node: int, magnitude: float) -> tuple[np.ndarray, dict]:
        leaks = np.zeros(self.solver.num_nodes, dtype=float)
        leaks[int(node)] = float(magnitude)
        solution = self.solver.solve(
            self.demands, leaks=leaks, initial_heads=self.baseline_heads
        )
        residual = float(solution.get("residual", np.inf))
        scale = max(float(np.sum(self.demands)), np.finfo(float).tiny)
        if not np.isfinite(residual) or residual / scale >= nle.RELATIVE_CONTINUITY_TOLERANCE:
            initial = make_presolve(self.arm)(self.demands, leaks, self.baseline_heads)
            solution = self.solver.solve(self.demands, leaks=leaks, initial_heads=initial)
        heads = np.asarray(solution["heads"], dtype=float)
        return heads - self.baseline_heads, solution


def load_retained_arrays() -> dict[str, np.ndarray]:
    with np.load(EVIDENCE / "truth_observations.npz", allow_pickle=False) as stored:
        arrays = {name: np.asarray(stored[name]) for name in stored.files}
    arrays["noise"] = np.load(EVIDENCE / "noise_realizations.npy", mmap_mode="r")
    arrays["linear_order"] = np.load(EVIDENCE / "unique_location_order.npy", mmap_mode="r")
    return arrays


def unique_sensitivity(context: object, state_position: int) -> np.ndarray:
    record_matrix = np.asarray(context.sensitivities["exact_reduced"][state_position + 1])
    columns = [records[0] for records in context.equivalence.location_to_records]
    return record_matrix[:, columns]


def true_rank(order: np.ndarray, true_location: int) -> int:
    return int(np.flatnonzero(np.asarray(order, dtype=int) == int(true_location))[0]) + 1


def case_row(
    *,
    method: str,
    state_id: int,
    state_position: int,
    scenario: int,
    noise_replicate: int,
    true_location: int,
    predicted_location: int,
    order: np.ndarray,
    magnitude: float,
    q_hat: float,
    context: object,
    observation_norm: float,
    runtime_seconds: float,
    diagnostics: dict[str, object],
) -> dict[str, object]:
    distance = float(context.hop[int(true_location), int(predicted_location)])
    return {
        "state_id": int(state_id),
        "state_position": int(state_position),
        "scenario_index": int(scenario),
        "noise_condition": "clean" if noise_replicate < 0 else "sensor_noise_0p1mm",
        "noise_replicate": int(noise_replicate),
        "magnitude_fraction": float(
            arrays_global["magnitude_fractions"][state_position, scenario]
        ),
        "true_parent_node_id": context.equivalence.location_parent_node_ids[int(true_location)],
        "predicted_parent_node_id": context.equivalence.location_parent_node_ids[
            int(predicted_location)
        ],
        "method": method,
        "method_label": METHOD_LABELS[method],
        "true_magnitude_m3s": float(magnitude),
        "estimated_magnitude_m3s": float(q_hat),
        "absolute_magnitude_error_m3s": float(abs(q_hat - magnitude)),
        "relative_magnitude_error": float(abs(q_hat - magnitude) / magnitude),
        "exact_location_correct": bool(predicted_location == true_location),
        "within_1_hop_correct": bool(distance <= 1.0),
        "graph_distance_hops": distance,
        "true_location_rank": true_rank(order, true_location),
        "observation_norm_m": float(observation_norm),
        "runtime_seconds": float(runtime_seconds),
        **diagnostics,
    }


# Set during run so case_row stays a simple, testable record constructor.
arrays_global: dict[str, np.ndarray] = {}


def evaluate(states: tuple[int, ...], noise_replicates: int, scenario_limit: int | None) -> pd.DataFrame:
    global arrays_global
    context = load_context()
    arrays_global = load_retained_arrays()
    state_ids = arrays_global["state_ids"].astype(int).tolist()
    unknown = sorted(set(states) - set(state_ids))
    if unknown:
        raise ValueError(f"unknown controlled state ids: {unknown}")
    if noise_replicates < 0 or noise_replicates > arrays_global["noise"].shape[1]:
        raise ValueError("noise replicates must be between 0 and the 30 retained replicates")

    arm = context.arms["exact_reduced"]
    sensor_nodes = [
        context.arm_indices["exact_reduced"][node]
        for node in context.identities["sensor_parent_node_ids"]
    ]
    candidate_nodes = [
        context.arm_indices["exact_reduced"][node]
        for node in context.equivalence.location_parent_node_ids
    ]
    candidate_position = {node: position for position, node in enumerate(candidate_nodes)}
    rows: list[dict[str, object]] = []

    for state_number, state_id in enumerate(states, start=1):
        state_position = state_ids.index(int(state_id))
        demands = context.demands["exact_reduced"]["controlled"][state_position]
        total_demand = float(np.sum(demands))
        probe = ExactPackedProbe(arm, demands, sensor_nodes)
        matrix = unique_sensitivity(context, state_position)
        scenario_count = arrays_global["clean_residuals"].shape[1]
        if scenario_limit is not None:
            scenario_count = min(scenario_count, int(scenario_limit))
        print(
            f"state {state_number}/{len(states)}: {state_id} "
            f"({scenario_count} scenarios x {noise_replicates + 1} conditions)",
            flush=True,
        )
        for scenario in range(scenario_count):
            clean = np.asarray(arrays_global["clean_residuals"][state_position, scenario])
            true_location = int(arrays_global["true_locations"][state_position, scenario])
            magnitude = float(arrays_global["magnitudes"][state_position, scenario])
            for noise_replicate in (-1, *range(noise_replicates)):
                observation_case = 0 if noise_replicate < 0 else noise_replicate + 1
                observation = clean.copy()
                if noise_replicate >= 0:
                    observation += np.asarray(
                        arrays_global["noise"][state_position, noise_replicate, scenario],
                        dtype=float,
                    )
                observation_norm = float(np.linalg.norm(observation))

                linear_order = np.asarray(
                    arrays_global["linear_order"][
                        0, 1, state_position, observation_case, scenario
                    ],
                    dtype=int,
                )
                linear_location = int(linear_order[0])
                linear_q = float(nle.linear_start_magnitudes(matrix, observation)[linear_location])
                rows.append(
                    case_row(
                        method="linear_nearest_signature",
                        state_id=state_id,
                        state_position=state_position,
                        scenario=scenario,
                        noise_replicate=noise_replicate,
                        true_location=true_location,
                        predicted_location=linear_location,
                        order=linear_order,
                        magnitude=magnitude,
                        q_hat=linear_q,
                        context=context,
                        observation_norm=observation_norm,
                        runtime_seconds=0.0,
                        diagnostics={
                            "tie_set_size": np.nan,
                            "n_hydraulic_evaluations": 0,
                            "n_unacceptable_fits": 0,
                            "max_relative_continuity": np.nan,
                        },
                    )
                )

                started = time.perf_counter()
                estimate = nle.exhaustive_nonlinear_estimate(
                    probe,
                    candidate_nodes,
                    observation,
                    A_S=matrix,
                    max_magnitude=0.30 * total_demand,
                    continuity_scale=total_demand,
                )
                predicted_node, _ = nle.seeded_prediction(
                    estimate, stable_rng(state_id, scenario, noise_replicate)
                )
                predicted_location = candidate_position[predicted_node]
                nonlinear_order = np.asarray(
                    [candidate_position[estimate.candidates[int(i)]] for i in estimate.order],
                    dtype=int,
                )
                winner = candidate_position[predicted_node]
                rows.append(
                    case_row(
                        method="nonlinear_one_sparse",
                        state_id=state_id,
                        state_position=state_position,
                        scenario=scenario,
                        noise_replicate=noise_replicate,
                        true_location=true_location,
                        predicted_location=predicted_location,
                        order=nonlinear_order,
                        magnitude=magnitude,
                        q_hat=float(estimate.fits[winner].q_hat),
                        context=context,
                        observation_norm=observation_norm,
                        runtime_seconds=time.perf_counter() - started,
                        diagnostics={
                            "tie_set_size": int(estimate.tie_set.size),
                            "n_hydraulic_evaluations": estimate.total_function_evaluations(),
                            "n_unacceptable_fits": estimate.n_unacceptable_fits(),
                            "max_relative_continuity": estimate.max_relative_continuity(),
                        },
                    )
                )
    return pd.DataFrame(rows)


def build_summary(raw: pd.DataFrame) -> pd.DataFrame:
    return (
        raw.groupby(["method", "method_label", "noise_condition", "magnitude_fraction"], as_index=False)
        .agg(
            n_cases=("exact_location_correct", "size"),
            exact_location_accuracy=("exact_location_correct", "mean"),
            within_1_hop_accuracy=("within_1_hop_correct", "mean"),
            median_graph_distance_hops=("graph_distance_hops", "median"),
            median_relative_magnitude_error=("relative_magnitude_error", "median"),
            median_runtime_seconds=("runtime_seconds", "median"),
            hydraulic_evaluations=("n_hydraulic_evaluations", "sum"),
            unacceptable_fits=("n_unacceptable_fits", "sum"),
        )
        .sort_values(["noise_condition", "magnitude_fraction", "method"])
    )


def build_paired(raw: pd.DataFrame) -> pd.DataFrame:
    keys = ["state_id", "scenario_index", "noise_condition", "noise_replicate"]
    measures = ["exact_location_correct", "within_1_hop_correct", "graph_distance_hops"]
    wide = raw.pivot(index=keys, columns="method", values=measures).reset_index()
    wide.columns = [
        "_".join(part for part in column if part) if isinstance(column, tuple) else column
        for column in wide.columns
    ]
    wide["exact_delta_nonlinear_minus_linear"] = (
        wide["exact_location_correct_nonlinear_one_sparse"].astype(float)
        - wide["exact_location_correct_linear_nearest_signature"].astype(float)
    )
    wide["within_1_hop_delta_nonlinear_minus_linear"] = (
        wide["within_1_hop_correct_nonlinear_one_sparse"].astype(float)
        - wide["within_1_hop_correct_linear_nearest_signature"].astype(float)
    )
    wide["graph_distance_delta_nonlinear_minus_linear"] = (
        wide["graph_distance_hops_nonlinear_one_sparse"]
        - wide["graph_distance_hops_linear_nearest_signature"]
    )
    return wide


def save_source(frame: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


def plot_accuracy(summary: pd.DataFrame, output: Path) -> list[Path]:
    source = summary[
        [
            "method",
            "method_label",
            "noise_condition",
            "magnitude_fraction",
            "n_cases",
            "exact_location_accuracy",
            "within_1_hop_accuracy",
        ]
    ].copy()
    save_source(source, output / "sources" / "fig01_accuracy_source.csv")
    apply_p4p_style("discussion")
    figure, axes = plt.subplots(1, 2, figsize=(10.8, 4.2), sharey=True)
    colours = {"linear_nearest_signature": P4P["navy"], "nonlinear_one_sparse": P4P["coral"]}
    for axis, condition in zip(axes, ("clean", "sensor_noise_0p1mm"), strict=True):
        block = source[source["noise_condition"] == condition]
        if block.empty:
            axis.text(0.5, 0.5, "Not evaluated", ha="center", va="center", transform=axis.transAxes)
            axis.set_title("No sensor noise" if condition == "clean" else "0.1 mm sensor noise")
            finish_axis(axis, surface="discussion")
            continue
        fractions = sorted(block["magnitude_fraction"].unique())
        positions = np.arange(len(fractions))
        for offset, method in zip((-0.19, 0.19), METHOD_LABELS, strict=True):
            values = (
                block[block["method"] == method]
                .set_index("magnitude_fraction")
                .loc[fractions, "exact_location_accuracy"]
                .to_numpy()
            )
            bars = axis.bar(
                positions + offset,
                values,
                0.36,
                color=colours[method],
                edgecolor=P4P["navy"],
                linewidth=0.7,
                label=METHOD_LABELS[method],
                zorder=3,
            )
            axis.bar_label(bars, fmt="%.2f", padding=2, fontsize=8)
        axis.set_xticks(positions, [f"{100 * value:.0f}%" for value in fractions])
        axis.set_xlabel("Leak magnitude / total demand")
        axis.set_title("No sensor noise" if condition == "clean" else "0.1 mm sensor noise")
        axis.set_ylim(0.0, 1.05)
        finish_axis(axis, surface="discussion", grid_axis="y")
    axes[0].set_ylabel("Exact parent-location accuracy")
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.94), ncol=2)
    figure.suptitle("Linear and nonlinear point localisation on the packed network", y=1.02)
    figure.text(
        0.5,
        -0.01,
        "770-node parent nonlinear truth; nonlinear inversion uses its proven 179-node exact equivalent",
        ha="center",
        color=P4P["grey_navy"],
        fontsize=9,
    )
    figure.tight_layout(rect=(0, 0.06, 1, 0.88))
    paths = export_figure(
        figure, output / "figures" / "fig01_accuracy", "discussion", overwrite=True
    )
    plt.close(figure)
    return paths


def plot_paired_state(paired: pd.DataFrame, output: Path) -> list[Path]:
    source = (
        paired.groupby(["state_id", "noise_condition"], as_index=False)
        .agg(
            n_cases=("exact_delta_nonlinear_minus_linear", "size"),
            exact_accuracy_delta=("exact_delta_nonlinear_minus_linear", "mean"),
            within_1_hop_accuracy_delta=("within_1_hop_delta_nonlinear_minus_linear", "mean"),
            mean_graph_distance_delta=("graph_distance_delta_nonlinear_minus_linear", "mean"),
        )
        .sort_values(["noise_condition", "state_id"])
    )
    save_source(source, output / "sources" / "fig02_paired_state_source.csv")
    apply_p4p_style("discussion")
    figure, axes = plt.subplots(1, 2, figsize=(10.8, 4.0), sharey=True)
    for axis, condition in zip(axes, ("clean", "sensor_noise_0p1mm"), strict=True):
        block = source[source["noise_condition"] == condition]
        if block.empty:
            axis.text(0.5, 0.5, "Not evaluated", ha="center", va="center", transform=axis.transAxes)
            axis.set_title("No sensor noise" if condition == "clean" else "0.1 mm sensor noise")
            finish_axis(axis, surface="discussion")
            continue
        labels = [str(value) for value in block["state_id"]]
        values = block["exact_accuracy_delta"].to_numpy()
        positions = np.arange(len(block))
        colours = [P4P["navy"] if value >= 0 else P4P["coral"] for value in values]
        bars = axis.barh(positions, values, color=colours, edgecolor=P4P["navy"], linewidth=0.7)
        axis.bar_label(bars, fmt="%+.2f", padding=4, fontsize=8)
        axis.axvline(0.0, color=P4P["grey_navy"], linewidth=1.0)
        axis.set_yticks(positions, labels)
        axis.set_xlabel("Nonlinear minus linear exact accuracy")
        axis.set_title("No sensor noise" if condition == "clean" else "0.1 mm sensor noise")
        axis.set_xlim(min(-0.25, float(values.min()) - 0.08), max(0.25, float(values.max()) + 0.08))
        finish_axis(axis, surface="discussion", grid_axis="x")
    axes[0].set_ylabel("Controlled demand state")
    figure.suptitle("Paired localisation difference by operating state")
    figure.text(
        0.5,
        -0.01,
        "Same parent-truth observation and retained noise realization for both estimators",
        ha="center",
        color=P4P["grey_navy"],
        fontsize=9,
    )
    figure.tight_layout()
    paths = export_figure(
        figure, output / "figures" / "fig02_paired_state_delta", "discussion", overwrite=True
    )
    plt.close(figure)
    return paths


def plot_magnitude(raw: pd.DataFrame, output: Path) -> list[Path]:
    source = raw[
        [
            "method",
            "method_label",
            "noise_condition",
            "state_id",
            "scenario_index",
            "noise_replicate",
            "true_magnitude_m3s",
            "estimated_magnitude_m3s",
            "exact_location_correct",
        ]
    ].copy()
    save_source(source, output / "sources" / "fig03_magnitude_source.csv")
    apply_p4p_style("discussion")
    figure, axes = plt.subplots(1, 2, figsize=(10.8, 4.4), sharex=True, sharey=True)
    maximum = float(max(source["true_magnitude_m3s"].max(), source["estimated_magnitude_m3s"].max()))
    for axis, method in zip(axes, METHOD_LABELS, strict=True):
        block = source[source["method"] == method]
        for condition, marker, face in (
            ("clean", "o", P4P["navy"]),
            ("sensor_noise_0p1mm", "s", "none"),
        ):
            subset = block[block["noise_condition"] == condition]
            axis.scatter(
                1000.0 * subset["true_magnitude_m3s"],
                1000.0 * subset["estimated_magnitude_m3s"],
                s=22,
                marker=marker,
                facecolors=face,
                edgecolors=P4P["navy"] if condition == "clean" else P4P["coral"],
                linewidths=0.8,
                alpha=0.72,
                label="No noise" if condition == "clean" else "0.1 mm noise",
                zorder=3,
            )
        axis.plot([0, 1000 * maximum], [0, 1000 * maximum], "--", color=P4P["grey_navy"], lw=1.0)
        axis.set_title(METHOD_LABELS[method])
        axis.set_xlabel("True leak rate (L/s)")
        finish_axis(axis, surface="discussion", grid_axis="both")
    axes[0].set_ylabel("Estimated leak rate (L/s)")
    axes[0].legend(loc="upper left")
    figure.suptitle("Leak-magnitude recovery on matched packed-network observations")
    figure.tight_layout()
    paths = export_figure(
        figure, output / "figures" / "fig03_magnitude_recovery", "discussion", overwrite=True
    )
    plt.close(figure)
    return paths


def plot_network(output: Path) -> list[Path]:
    nodes = pd.read_csv(STUDY / "parent" / "parent_nodes.csv")
    pipes = pd.read_csv(STUDY / "parent" / "parent_pipes.csv")
    exact = pd.read_csv(STUDY / "exact_reduced" / "exact_reduced_node_parent_crosswalk.csv")
    sensors = pd.read_csv(STUDY / "exact_reduced" / "sensor_nodes.csv")
    candidates = pd.read_csv(STUDY / "exact_reduced" / "leak_candidate_records.csv")
    positions = nodes.set_index("parent_node_id")[["x_m", "y_m"]]
    source = nodes[["parent_node_id", "x_m", "y_m", "is_source_boundary"]].copy()
    source["is_exact_retained"] = source["parent_node_id"].isin(exact["parent_node_id"])
    source["is_sensor"] = source["parent_node_id"].isin(sensors["parent_node_id"])
    source["is_candidate"] = source["parent_node_id"].isin(candidates["parent_node_id"])
    save_source(source, output / "sources" / "fig04_network_nodes_source.csv")
    save_source(
        pipes[["parent_pipe_id", "from_parent_node_id", "to_parent_node_id", "length_m"]],
        output / "sources" / "fig04_network_edges_source.csv",
    )

    apply_p4p_style("discussion")
    figure, axis = plt.subplots(figsize=(9.2, 6.0))
    for row in pipes.itertuples():
        a = positions.loc[row.from_parent_node_id]
        b = positions.loc[row.to_parent_node_id]
        axis.plot(
            [a.x_m, b.x_m],
            [a.y_m, b.y_m],
            color=P4P["pipe_grey"],
            linewidth=0.55,
            alpha=0.60,
            zorder=1,
        )
    axis.scatter(
        source["x_m"],
        source["y_m"],
        s=3,
        color=P4P["pipe_grey"],
        alpha=0.70,
        label="Parent nodes (770)",
        zorder=2,
    )
    retained = source[source["is_exact_retained"]]
    axis.scatter(
        retained["x_m"], retained["y_m"], s=9, color=P4P["mahina"], label="Exact-retained nodes (179)", zorder=3
    )
    sensor_rows = source[source["is_sensor"]]
    axis.scatter(
        sensor_rows["x_m"], sensor_rows["y_m"], s=44, marker="s", color=P4P["blue"], edgecolor=P4P["navy"], label="Sensors (12)", zorder=4
    )
    candidate_rows = source[source["is_candidate"]]
    axis.scatter(
        candidate_rows["x_m"],
        candidate_rows["y_m"],
        s=55,
        marker="o",
        facecolor=P4P["coral"],
        edgecolor=P4P["navy"],
        label="Distinct leak locations (9)",
        zorder=5,
    )
    source_row = source[source["is_source_boundary"]]
    axis.scatter(
        source_row["x_m"], source_row["y_m"], s=75, marker="*", color=P4P["navy"], label="Fixed-head source", zorder=6
    )
    axis.set_aspect("equal", adjustable="datalim")
    axis.set_xlabel("Local easting (m)")
    axis.set_ylabel("Local northing (m)")
    axis.set_title("Canonical packed network and exact nonlinear representation")
    axis.legend(loc="upper left", ncol=3)
    finish_axis(axis, surface="discussion")
    figure.text(
        0.5,
        0.01,
        "All 770 parent nodes and 869 parent edges are shown; protected identities are never collapsed",
        ha="center",
        color=P4P["grey_navy"],
        fontsize=9,
    )
    figure.tight_layout(rect=(0, 0.04, 1, 1))
    paths = export_figure(
        figure, output / "figures" / "fig04_packed_network", "discussion", overwrite=True
    )
    plt.close(figure)
    return paths


def write_manifest(output: Path, generated_at_utc: str) -> None:
    files = {}
    for path in sorted(output.rglob("*")):
        if path.is_file() and path.name != "MANIFEST.json":
            relative = path.relative_to(output).as_posix()
            files[relative] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}
    manifest = {
        "dataset_id": "s2_research_final_packed_network_comparison_v1",
        "status": "complete",
        "generated_at_utc": generated_at_utc,
        "files": files,
    }
    (output / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def write_package(
    output: Path,
    raw: pd.DataFrame,
    summary: pd.DataFrame,
    paired: pd.DataFrame,
    states: tuple[int, ...],
    noise_replicates: int,
    elapsed: float,
) -> None:
    output.mkdir(parents=True, exist_ok=False)
    save_source(raw, output / "tables" / "case_results.csv")
    save_source(summary, output / "tables" / "method_summary.csv")
    save_source(paired, output / "tables" / "paired_case_deltas.csv")
    plot_accuracy(summary, output)
    plot_paired_state(paired, output)
    plot_magnitude(raw, output)
    plot_network(output)

    overall = (
        raw.groupby(["method", "method_label", "noise_condition"], as_index=False)
        .agg(
            n_cases=("exact_location_correct", "size"),
            exact_location_accuracy=("exact_location_correct", "mean"),
            within_1_hop_accuracy=("within_1_hop_correct", "mean"),
            median_graph_distance_hops=("graph_distance_hops", "median"),
            median_relative_magnitude_error=("relative_magnitude_error", "median"),
        )
    )
    save_source(overall, output / "tables" / "overall_summary.csv")
    paired_overall = (
        paired.groupby("noise_condition", as_index=False)
        .agg(
            n_cases=("exact_delta_nonlinear_minus_linear", "size"),
            exact_accuracy_delta=("exact_delta_nonlinear_minus_linear", "mean"),
            within_1_hop_accuracy_delta=("within_1_hop_delta_nonlinear_minus_linear", "mean"),
            mean_graph_distance_delta=("graph_distance_delta_nonlinear_minus_linear", "mean"),
        )
    )
    save_source(paired_overall, output / "tables" / "overall_paired_deltas.csv")

    chart_map = pd.DataFrame(
        [
            {
                "figure": "fig01_accuracy",
                "question": "How does exact-location accuracy differ by estimator, magnitude and noise?",
                "family": "grouped bar",
                "source": "sources/fig01_accuracy_source.csv",
            },
            {
                "figure": "fig02_paired_state_delta",
                "question": "Does the paired nonlinear-minus-linear difference persist across demand states?",
                "family": "diverging horizontal bar",
                "source": "sources/fig02_paired_state_source.csv",
            },
            {
                "figure": "fig03_magnitude_recovery",
                "question": "How closely does each estimator recover the leak magnitude?",
                "family": "faceted scatter with equality reference",
                "source": "sources/fig03_magnitude_source.csv",
            },
            {
                "figure": "fig04_packed_network",
                "question": "Which packed-parent nodes are retained by the exact nonlinear representation?",
                "family": "network map",
                "source": "sources/fig04_network_nodes_source.csv; sources/fig04_network_edges_source.csv",
            },
        ]
    )
    save_source(chart_map, output / "CHART_MAP.csv")

    config = {
        "study": "exploratory nonlinear-vs-linear packed-network comparison",
        "evidence_class": "exploratory_post_merge",
        "git_commit": git_commit(),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runtime_seconds": elapsed,
        "states": list(states),
        "state_roles": {"195": "minimum demand", "34": "median demand", "114": "peak demand"},
        "magnitude_fractions": [0.05, 0.10, 0.20],
        "noise_sd_m": 0.0001,
        "noise_replicates": noise_replicates,
        "seed": RUN_SEED,
        "truth_network": {
            "dataset_id": "titahi_bay_gloaming_hill_parent_v1",
            "nodes": 770,
            "hydraulic_edges": 869,
            "truth": "retained nonlinear canonical-parent observations",
        },
        "nonlinear_inverse_network": {
            "dataset_id": "titahi_bay_gloaming_hill_exact_reduced_v1",
            "nodes": 179,
            "hydraulic_edges": 259,
            "equivalence": "max protected-node head difference 2.6020852139652106e-18 m",
        },
        "sensors": 12,
        "candidate_records": 10,
        "distinct_candidate_locations": 9,
        "linear_method": "retained Parent-arm nearest-signature ranking",
        "nonlinear_method": "s2-research exhaustive nonlinear one-sparse estimator",
        "upstream": {
            "network_redesign_manifest": sha256_file(STUDY / "NETWORK_REDESIGN_MANIFEST.json"),
            "localisation_manifest": sha256_file(EVIDENCE / "MANIFEST.json"),
            "truth_observations": sha256_file(EVIDENCE / "truth_observations.npz"),
            "noise_realizations": sha256_file(EVIDENCE / "noise_realizations.npy"),
        },
        "boundary": (
            "This is a post-merge exploratory comparison on representative states. "
            "It is not a rerun or replacement of a locked evaluation."
        ),
    }
    (output / "RUN_METADATA.json").write_text(
        json.dumps(config, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )

    clean = overall[overall["noise_condition"] == "clean"].set_index("method")
    noisy = overall[overall["noise_condition"] == "sensor_noise_0p1mm"].set_index("method")
    clean_linear_exact = clean.loc["linear_nearest_signature", "exact_location_accuracy"]
    clean_nonlinear_exact = clean.loc["nonlinear_one_sparse", "exact_location_accuracy"]
    clean_linear_hop = clean.loc["linear_nearest_signature", "within_1_hop_accuracy"]
    clean_nonlinear_hop = clean.loc["nonlinear_one_sparse", "within_1_hop_accuracy"]
    noisy_linear_exact = noisy.loc["linear_nearest_signature", "exact_location_accuracy"]
    noisy_nonlinear_exact = noisy.loc["nonlinear_one_sparse", "exact_location_accuracy"]
    noisy_linear_hop = noisy.loc["linear_nearest_signature", "within_1_hop_accuracy"]
    noisy_nonlinear_hop = noisy.loc["nonlinear_one_sparse", "within_1_hop_accuracy"]
    readme = f"""# Final packed-network nonlinear vs linear comparison

This package combines the two merged S2 workstreams. Its observations come
from the **770-node / 869-edge canonical packed parent** built by the network
workstream. The nonlinear point estimator is the exhaustive one-sparse method
from the model-validation workstream and runs on the proven exact hydraulic
equivalent (179 nodes / 259 edges). The retained equivalence error at protected
nodes is 2.602e-18 m.

## Result scope

The comparison uses controlled minimum-, median-, and peak-demand states
(`195`, `34`, `114`), all nine distinct candidate locations, leak magnitudes of
5%, 10%, and 20% of state demand, one clean observation, and
{noise_replicates} retained 0.1 mm noise realizations per case. Both estimators
receive the same parent-truth observation and noise vector.

| Condition | Linear exact accuracy | Nonlinear exact accuracy | Linear within 1 hop | Nonlinear within 1 hop |
| --- | ---: | ---: | ---: | ---: |
| No noise | {clean_linear_exact:.3f} | {clean_nonlinear_exact:.3f} | {clean_linear_hop:.3f} | {clean_nonlinear_hop:.3f} |
| 0.1 mm noise | {noisy_linear_exact:.3f} | {noisy_nonlinear_exact:.3f} | {noisy_linear_hop:.3f} | {noisy_nonlinear_hop:.3f} |

## Contents

- `tables/case_results.csv`: auditable case-level results for both estimators.
- `tables/method_summary.csv`: magnitude- and noise-stratified results.
- `tables/paired_case_deltas.csv`: paired nonlinear-minus-linear comparisons.
- `figures/`: PNG and PDF exports.
- `sources/`: the exact retained table used by each figure.
- `CHART_MAP.csv`: question, chart family, and plot-time source mapping.
- `RUN_METADATA.json`: network identities, hashes, settings, commit, and scope.

## Interpretation boundary

This is a deterministic, post-merge **exploratory** package on three
representative operating states. It does not alter the locked S2 evaluation,
the k=4 versus k=10 question, or the support-threshold tolerance. Results are
synthetic controlled-network evidence, not field-calibrated performance.
"""
    (output / "README.md").write_text(readme, encoding="utf-8")

    write_manifest(output, config["generated_at_utc"])


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--states", default=",".join(str(value) for value in DEFAULT_STATES))
    parser.add_argument("--noise-replicates", type=int, default=DEFAULT_NOISE_REPLICATES)
    parser.add_argument("--scenario-limit", type=int, default=None, help=argparse.SUPPRESS)
    parser.add_argument(
        "--refresh-plots",
        action="store_true",
        help="regenerate figures from an existing package without rerunning hydraulics",
    )
    args = parser.parse_args()
    output = args.output.resolve()
    if args.refresh_plots:
        if not output.is_dir():
            raise FileNotFoundError(f"package does not exist: {output}")
        raw = pd.read_csv(output / "tables" / "case_results.csv")
        summary = pd.read_csv(output / "tables" / "method_summary.csv")
        paired = pd.read_csv(output / "tables" / "paired_case_deltas.csv")
        plot_accuracy(summary, output)
        plot_paired_state(paired, output)
        plot_magnitude(raw, output)
        plot_network(output)
        metadata = json.loads((output / "RUN_METADATA.json").read_text(encoding="utf-8"))
        write_manifest(output, metadata["generated_at_utc"])
        print(f"refreshed figures and manifest in {output}")
        return 0
    if output.exists():
        raise FileExistsError(f"refusing to overwrite existing output: {output}")
    states = tuple(int(value.strip()) for value in args.states.split(",") if value.strip())
    started = time.perf_counter()
    raw = evaluate(states, int(args.noise_replicates), args.scenario_limit)
    summary = build_summary(raw)
    paired = build_paired(raw)
    write_package(
        output,
        raw,
        summary,
        paired,
        states,
        int(args.noise_replicates),
        time.perf_counter() - started,
    )
    print(f"wrote {len(raw)} estimator rows to {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
