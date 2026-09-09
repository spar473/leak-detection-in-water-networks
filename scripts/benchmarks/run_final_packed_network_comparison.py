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
import textwrap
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

from generate_realistic_map_network import (  # noqa: E402
    ASSET_DISCLAIMER,
    add_scale_bar,
    build_osm_basemap,
    extent_to_bbox,
    lonlat_to_web_mercator,
    padded_square_extent,
)
from network_design import localisation_validation as lv  # noqa: E402
from network_design.build_localisation_validation import (  # noqa: E402
    SCORE_CONFIG,
    STUDY_SEED,
    TIEBREAK_SEED,
    load_context,
    state_seed,
)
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

# The 0.1 mm level is the retained Phase-8 condition (frozen noise draws, shared
# comparability set). The others are new, freely-generated exploratory noise
# levels that exist only in this package -- see extra_noise_vector().
RETAINED_NOISE_MM = 0.1
EXTRA_NOISE_LEVELS_MM = (0.05, 0.2, 0.5, 1.0)
ALL_NOISE_LEVELS_MM = tuple(sorted({RETAINED_NOISE_MM, *EXTRA_NOISE_LEVELS_MM}))
METHOD_LABELS = {
    "linear_nearest_signature": "Linear nearest signature",
    "nonlinear_one_sparse": "Nonlinear one-sparse",
}
METHOD_SHORT = {
    "linear_nearest_signature": "linear",
    "nonlinear_one_sparse": "nonlinear",
}

# Worked-example selection rule (fig05): fixed before looking at any outcome.
# Median-demand state, middle magnitude fraction, first retained scenario at
# that magnitude, first noise replicate. Not chosen to favour either method.
WORKED_EXAMPLE_STATE_ID = 34
WORKED_EXAMPLE_MAGNITUDE_FRACTION = 0.10
WORKED_EXAMPLE_NOISE_REPLICATE = 0

# Basemap tile zoom candidates for fig06 (highest detail first); build_osm_basemap
# refuses anything needing more than 80 tiles, so this degrades gracefully.
GEO_TILE_ZOOM_CANDIDATES = (16, 15, 14, 13)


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


def noise_condition_id(sigma_mm: float) -> str:
    return f"sensor_noise_{sigma_mm:g}mm".replace(".", "p")


def noise_condition_label(sigma_mm: float) -> str:
    return f"{sigma_mm:g} mm sensor noise"


def ordered_conditions() -> list[tuple[str, float | None]]:
    return [("clean", None)] + [(noise_condition_id(sigma), sigma) for sigma in ALL_NOISE_LEVELS_MM]


def condition_title(sigma_mm: float | None) -> str:
    return "No sensor noise" if sigma_mm is None else noise_condition_label(sigma_mm)


def noise_scope_footer() -> str:
    extra = ", ".join(f"{value:g} mm" for value in EXTRA_NOISE_LEVELS_MM)
    return (
        f"{RETAINED_NOISE_MM:g} mm is the retained Phase-8 noise draw (shared comparability set); "
        f"{extra} are new exploratory noise levels generated only for this package."
    )


def extra_noise_vector(state_id: int, scenario: int, replicate: int, sigma_mm: float, n_sensors: int) -> np.ndarray:
    """Fresh synthetic sensor noise for an exploratory level beyond the retained 0.1 mm draws.

    Not part of the frozen Phase-8 ``noise_realizations.npy``; drawn from this
    script's own seed stream (tagged so it can never collide with the existing
    tie-break draws keyed on plain ``(state_id, scenario, replicate)``).
    """
    rng = stable_rng(state_id, scenario, replicate, "extra_sensor_noise_mm", sigma_mm)
    return rng.normal(0.0, sigma_mm / 1000.0, size=n_sensors)


def live_linear_order(
    context: object,
    raw_matrix: np.ndarray,
    observation: np.ndarray,
    state_id: int,
    scenario: int,
    replicate: int,
    sigma_mm: float,
    scenario_count: int,
) -> np.ndarray:
    """Nearest-signature location order for a noise level with no retained order.

    Reuses the exact Phase-8 chain (``score_estimator`` -> ``aggregate_scores``
    -> ``tolerance_rank_order``) so the observation is the only new ingredient.
    This was verified to reproduce ``unique_location_order.npy`` exactly for
    the clean and 0.1 mm conditions before being trusted for the new ones.
    """
    label = f"{state_id}_extra_noise_{sigma_mm:g}mm"
    row_index = replicate * scenario_count + scenario
    base = state_seed(label, STUDY_SEED + 9)
    key = np.asarray([np.uint64(base) * np.uint64(100000) + np.uint64(row_index)], dtype=np.uint64)
    priority = lv.tie_priorities(key, context.equivalence.n_locations, TIEBREAK_SEED)
    scores, _ = lv.score_estimator("nearest_signature", raw_matrix, observation[None, :], SCORE_CONFIG, None)
    location_scores = context.equivalence.aggregate_scores(scores, "nearest_signature")
    order, _, _ = lv.tolerance_rank_order(location_scores, priority)
    return order[0].astype(int)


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
    noise_condition: str,
    noise_replicate: int,
    noise_sd_mm: float,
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
        "noise_condition": noise_condition,
        "noise_replicate": int(noise_replicate),
        "noise_sd_mm": float(noise_sd_mm),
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

    run_started = time.perf_counter()
    total_scenario_count = arrays_global["clean_residuals"].shape[1]
    if scenario_limit is not None:
        total_scenario_count = min(total_scenario_count, int(scenario_limit))
    total_scenarios_all_states = len(states) * total_scenario_count
    scenarios_done = 0

    for state_number, state_id in enumerate(states, start=1):
        state_position = state_ids.index(int(state_id))
        demands = context.demands["exact_reduced"]["controlled"][state_position]
        total_demand = float(np.sum(demands))
        probe = ExactPackedProbe(arm, demands, sensor_nodes)
        matrix = unique_sensitivity(context, state_position)
        raw_matrix = np.asarray(context.sensitivities["exact_reduced"][state_position + 1], dtype=float)
        scenario_count = arrays_global["clean_residuals"].shape[1]
        if scenario_limit is not None:
            scenario_count = min(scenario_count, int(scenario_limit))
        print(
            f"state {state_number}/{len(states)}: {state_id} "
            f"({scenario_count} scenarios x "
            f"{1 + len(ALL_NOISE_LEVELS_MM) * noise_replicates} conditions)",
            flush=True,
        )
        noise_cases: list[tuple[str, float | None, int]] = [("clean", None, -1)]
        for sigma_mm in ALL_NOISE_LEVELS_MM:
            for replicate in range(noise_replicates):
                noise_cases.append((noise_condition_id(sigma_mm), sigma_mm, replicate))

        for scenario in range(scenario_count):
            clean = np.asarray(arrays_global["clean_residuals"][state_position, scenario])
            true_location = int(arrays_global["true_locations"][state_position, scenario])
            magnitude = float(arrays_global["magnitudes"][state_position, scenario])
            for noise_condition, sigma_mm, replicate in noise_cases:
                observation = clean.copy()
                noise_sd_mm = 0.0 if sigma_mm is None else sigma_mm
                if sigma_mm is not None and sigma_mm == RETAINED_NOISE_MM:
                    observation = observation + np.asarray(
                        arrays_global["noise"][state_position, replicate, scenario],
                        dtype=float,
                    )
                elif sigma_mm is not None:
                    observation = observation + extra_noise_vector(
                        state_id, scenario, replicate, sigma_mm, len(sensor_nodes)
                    )
                observation_norm = float(np.linalg.norm(observation))

                if sigma_mm is None or sigma_mm == RETAINED_NOISE_MM:
                    observation_case = 0 if sigma_mm is None else replicate + 1
                    linear_order = np.asarray(
                        arrays_global["linear_order"][
                            0, 1, state_position, observation_case, scenario
                        ],
                        dtype=int,
                    )
                else:
                    linear_order = live_linear_order(
                        context, raw_matrix, observation, state_id, scenario,
                        replicate, sigma_mm, scenario_count,
                    )
                linear_location = int(linear_order[0])
                linear_q = float(nle.linear_start_magnitudes(matrix, observation)[linear_location])
                rows.append(
                    case_row(
                        method="linear_nearest_signature",
                        state_id=state_id,
                        state_position=state_position,
                        scenario=scenario,
                        noise_condition=noise_condition,
                        noise_replicate=replicate,
                        noise_sd_mm=noise_sd_mm,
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
                if sigma_mm is None or sigma_mm == RETAINED_NOISE_MM:
                    tie_seed_key: tuple[object, ...] = (state_id, scenario, replicate)
                else:
                    tie_seed_key = (state_id, scenario, replicate, noise_condition)
                predicted_node, _ = nle.seeded_prediction(estimate, stable_rng(*tie_seed_key))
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
                        noise_condition=noise_condition,
                        noise_replicate=replicate,
                        noise_sd_mm=noise_sd_mm,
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

            scenarios_done += 1
            elapsed = time.perf_counter() - run_started
            fraction = scenarios_done / total_scenarios_all_states
            eta_seconds = elapsed * (1.0 - fraction) / fraction if fraction > 0 else float("nan")
            print(
                f"  [{elapsed / 60:6.1f} min elapsed | {100 * fraction:5.1f}% | "
                f"ETA {eta_seconds / 60:5.1f} min] state {state_number}/{len(states)} "
                f"({state_id}) scenario {scenario + 1}/{scenario_count} done "
                f"({scenarios_done}/{total_scenarios_all_states} overall)",
                flush=True,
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
    conditions = ordered_conditions()
    n_cols = 3
    n_rows = -(-len(conditions) // n_cols)
    figure, axes_grid = plt.subplots(
        n_rows, n_cols, figsize=(4.6 * n_cols, 4.2 * n_rows), sharey=True, squeeze=False
    )
    axes = axes_grid.reshape(-1)
    colours = {"linear_nearest_signature": P4P["navy"], "nonlinear_one_sparse": P4P["coral"]}
    for axis, (condition, sigma_mm) in zip(axes, conditions, strict=False):
        block = source[source["noise_condition"] == condition]
        if block.empty:
            axis.text(0.5, 0.5, "Not evaluated", ha="center", va="center", transform=axis.transAxes)
            axis.set_title(condition_title(sigma_mm))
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
        axis.set_title(condition_title(sigma_mm))
        axis.set_ylim(0.0, 1.05)
        finish_axis(axis, surface="discussion", grid_axis="y")
    for axis in axes[len(conditions):]:
        axis.set_visible(False)
    for row in range(n_rows):
        axes_grid[row, 0].set_ylabel("Exact parent-location accuracy")
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.965), ncol=2)
    figure.suptitle("Linear and nonlinear point localisation on the packed network", y=0.995)
    figure.text(
        0.5,
        0.005,
        "770-node parent nonlinear truth; nonlinear inversion uses its proven 179-node exact equivalent. "
        + noise_scope_footer(),
        ha="center",
        va="bottom",
        color=P4P["grey_navy"],
        fontsize=8.3,
        wrap=True,
    )
    figure.tight_layout(rect=(0, 0.05, 1, 0.91))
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
    conditions = ordered_conditions()
    n_cols = 3
    n_rows = -(-len(conditions) // n_cols)
    figure, axes_grid = plt.subplots(
        n_rows, n_cols, figsize=(3.8 * n_cols, 4.0 * n_rows), sharey=True, squeeze=False
    )
    axes = axes_grid.reshape(-1)
    for axis, (condition, sigma_mm) in zip(axes, conditions, strict=False):
        block = source[source["noise_condition"] == condition]
        if block.empty:
            axis.text(0.5, 0.5, "Not evaluated", ha="center", va="center", transform=axis.transAxes)
            axis.set_title(condition_title(sigma_mm))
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
        axis.set_title(condition_title(sigma_mm))
        axis.set_xlim(min(-0.25, float(values.min()) - 0.08), max(0.25, float(values.max()) + 0.08))
        finish_axis(axis, surface="discussion", grid_axis="x")
    for axis in axes[len(conditions):]:
        axis.set_visible(False)
    for row in range(n_rows):
        axes_grid[row, 0].set_ylabel("Controlled demand state")
    figure.suptitle("Paired localisation difference by operating state", y=0.995)
    figure.text(
        0.5,
        0.005,
        "Same parent-truth observation and noise realization for both estimators within each panel. "
        + noise_scope_footer(),
        ha="center",
        va="bottom",
        color=P4P["grey_navy"],
        fontsize=8.3,
        wrap=True,
    )
    figure.tight_layout(rect=(0, 0.05, 1, 0.94))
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
    conditions = ordered_conditions()
    n_cols = 3
    n_rows = -(-len(conditions) // n_cols)
    maximum = float(max(source["true_magnitude_m3s"].max(), source["estimated_magnitude_m3s"].max()))
    figure, axes_grid = plt.subplots(
        n_rows, n_cols, figsize=(4.2 * n_cols, 4.0 * n_rows), sharex=True, sharey=True, squeeze=False
    )
    axes = axes_grid.reshape(-1)
    method_style = {
        "linear_nearest_signature": ("o", P4P["navy"]),
        "nonlinear_one_sparse": ("D", P4P["coral"]),
    }
    for axis, (condition, sigma_mm) in zip(axes, conditions, strict=False):
        block = source[source["noise_condition"] == condition]
        if block.empty:
            axis.text(0.5, 0.5, "Not evaluated", ha="center", va="center", transform=axis.transAxes)
            axis.set_title(condition_title(sigma_mm))
            finish_axis(axis, surface="discussion")
            continue
        for method, (marker, colour) in method_style.items():
            subset = block[block["method"] == method]
            axis.scatter(
                1000.0 * subset["true_magnitude_m3s"],
                1000.0 * subset["estimated_magnitude_m3s"],
                s=20,
                marker=marker,
                facecolors=colour,
                edgecolors=P4P["navy"],
                linewidths=0.5,
                alpha=0.65,
                label=METHOD_LABELS[method],
                zorder=3,
            )
        axis.plot([0, 1000 * maximum], [0, 1000 * maximum], "--", color=P4P["grey_navy"], lw=1.0)
        axis.set_title(condition_title(sigma_mm))
        axis.set_xlabel("True leak rate (L/s)")
        finish_axis(axis, surface="discussion", grid_axis="both")
    for axis in axes[len(conditions):]:
        axis.set_visible(False)
    for row in range(n_rows):
        axes_grid[row, 0].set_ylabel("Estimated leak rate (L/s)")
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.965), ncol=2)
    figure.suptitle("Leak-magnitude recovery on matched packed-network observations", y=0.995)
    figure.text(
        0.5,
        0.005,
        noise_scope_footer(),
        ha="center",
        va="bottom",
        color=P4P["grey_navy"],
        fontsize=8.3,
        wrap=True,
    )
    figure.tight_layout(rect=(0, 0.03, 1, 0.91))
    paths = export_figure(
        figure, output / "figures" / "fig03_magnitude_recovery", "discussion", overwrite=True
    )
    plt.close(figure)
    return paths


def select_worked_example(raw: pd.DataFrame) -> pd.DataFrame:
    at_magnitude = raw[
        (raw["state_id"] == WORKED_EXAMPLE_STATE_ID)
        & np.isclose(raw["magnitude_fraction"], WORKED_EXAMPLE_MAGNITUDE_FRACTION)
    ]
    if at_magnitude.empty:
        raise ValueError("worked-example selection rule matched no retained scenario")
    scenario = int(at_magnitude["scenario_index"].min())
    block = at_magnitude[
        (at_magnitude["scenario_index"] == scenario)
        & (at_magnitude["noise_replicate"].isin([-1, WORKED_EXAMPLE_NOISE_REPLICATE]))
        & (at_magnitude["noise_condition"].isin(["clean", noise_condition_id(RETAINED_NOISE_MM)]))
    ].copy()
    return block.sort_values(["noise_condition", "method"])


def plot_worked_example(raw: pd.DataFrame, output: Path) -> list[Path]:
    block = select_worked_example(raw)
    save_source(block, output / "sources" / "fig05_worked_example_source.csv")

    nodes = pd.read_csv(STUDY / "parent" / "parent_nodes.csv")
    pipes = pd.read_csv(STUDY / "parent" / "parent_pipes.csv")
    exact = pd.read_csv(STUDY / "exact_reduced" / "exact_reduced_node_parent_crosswalk.csv")
    sensors = pd.read_csv(STUDY / "exact_reduced" / "sensor_nodes.csv")
    positions = nodes.set_index("parent_node_id")[["x_m", "y_m"]]
    exact_ids = set(exact["parent_node_id"])
    sensor_ids = set(sensors["parent_node_id"])

    apply_p4p_style("discussion")
    figure, axes = plt.subplots(1, 2, figsize=(11.6, 5.6))
    marker_style = {
        "linear_nearest_signature": ("^", P4P["navy"], "Linear predicted"),
        "nonlinear_one_sparse": ("D", P4P["coral"], "Nonlinear predicted"),
    }
    for axis, condition in zip(axes, ("clean", "sensor_noise_0p1mm"), strict=True):
        rows = block[block["noise_condition"] == condition]
        for pipe in pipes.itertuples():
            a = positions.loc[pipe.from_parent_node_id]
            b = positions.loc[pipe.to_parent_node_id]
            axis.plot(
                [a.x_m, b.x_m], [a.y_m, b.y_m],
                color=P4P["pipe_grey"], linewidth=0.5, alpha=0.55, zorder=1,
            )
        axis.scatter(nodes["x_m"], nodes["y_m"], s=3, color=P4P["pipe_grey"], alpha=0.6, zorder=2)
        retained = nodes[nodes["parent_node_id"].isin(exact_ids)]
        axis.scatter(retained["x_m"], retained["y_m"], s=7, color=P4P["mahina"], zorder=3)
        sensor_rows = nodes[nodes["parent_node_id"].isin(sensor_ids)]
        axis.scatter(
            sensor_rows["x_m"], sensor_rows["y_m"], s=34, marker="s",
            color=P4P["blue"], edgecolor=P4P["navy"], linewidths=0.5, alpha=0.85,
            zorder=4, label="Sensor" if condition == "clean" else None,
        )

        true_id = rows["true_parent_node_id"].iloc[0]
        true_xy = positions.loc[true_id]
        axis.scatter(
            [true_xy.x_m], [true_xy.y_m], s=210, marker="*", color="black",
            edgecolor="white", linewidths=0.8, zorder=6,
            label="True location" if condition == "clean" else None,
        )

        predicted: dict[str, tuple] = {}
        for method, (marker, color, label) in marker_style.items():
            method_row = rows[rows["method"] == method].iloc[0]
            pred_id = method_row["predicted_parent_node_id"]
            pred_xy = positions.loc[pred_id]
            predicted[method] = (pred_id, pred_xy, method_row)
            axis.scatter(
                [pred_xy.x_m], [pred_xy.y_m], s=115, marker=marker, facecolor=color,
                edgecolor="white", linewidths=0.9, alpha=0.85, zorder=7,
                label=label if condition == "clean" else None,
            )

        wrong_by_node: dict[str, list[tuple[str, float]]] = {}
        for method, (pred_id, _pred_xy, method_row) in predicted.items():
            if pred_id != true_id:
                wrong_by_node.setdefault(pred_id, []).append(
                    (method, float(method_row["graph_distance_hops"]))
                )
        for pred_id, entries in wrong_by_node.items():
            pred_xy = positions.loc[pred_id]
            axis.plot(
                [true_xy.x_m, pred_xy.x_m], [true_xy.y_m, pred_xy.y_m],
                linestyle="--", color=P4P["grey_navy"], linewidth=1.0, alpha=0.75, zorder=5,
            )
            hops = entries[0][1]
            who = " & ".join(METHOD_SHORT[method] for method, _ in entries)
            axis.annotate(
                f"{hops:.0f} hops ({who})",
                xy=((true_xy.x_m + pred_xy.x_m) / 2, (true_xy.y_m + pred_xy.y_m) / 2),
                fontsize=7.6, color=P4P["grey_navy"], ha="center", zorder=8,
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.72, "pad": 1.0},
            )

        axis.set_aspect("equal", adjustable="datalim")
        axis.set_title("No sensor noise" if condition == "clean" else "0.1 mm sensor noise")
        axis.set_xlabel("Local easting (m)")
        finish_axis(axis, surface="discussion")
    axes[0].set_ylabel("Local northing (m)")
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.965), ncol=4, fontsize=9)
    figure.suptitle(
        f"Worked example: state {WORKED_EXAMPLE_STATE_ID} (median demand), "
        f"{WORKED_EXAMPLE_MAGNITUDE_FRACTION:.0%} leak magnitude",
        y=0.99,
    )
    rule_text = (
        "Fixed selection rule, decided before any outcome was inspected: median-demand "
        "state, middle leak magnitude, first retained scenario at that magnitude, first "
        "noise replicate. One illustrative case, not aggregate evidence -- see fig01-fig03."
    )
    figure.text(0.5, -0.04, textwrap.fill(rule_text, width=140), ha="center", color=P4P["grey_navy"], fontsize=8.3)
    figure.tight_layout(rect=(0, 0.05, 1, 0.82))
    paths = export_figure(
        figure, output / "figures" / "fig05_worked_example", "discussion", overwrite=True
    )
    plt.close(figure)
    return paths


def plot_geo_parent_network(output: Path) -> list[Path]:
    nodes = pd.read_csv(STUDY / "parent" / "parent_nodes.csv")
    pipes = pd.read_csv(STUDY / "parent" / "parent_pipes.csv")
    exact = pd.read_csv(STUDY / "exact_reduced" / "exact_reduced_node_parent_crosswalk.csv")
    sensors = pd.read_csv(STUDY / "exact_reduced" / "sensor_nodes.csv")
    candidates = pd.read_csv(STUDY / "exact_reduced" / "leak_candidate_records.csv")
    exact_ids = set(exact["parent_node_id"])
    sensor_ids = set(sensors["parent_node_id"])
    candidate_ids = set(candidates["parent_node_id"])

    cache_dir = output / ".tile_cache"
    focused_extent = padded_square_extent(
        nodes["x_web_mercator"].astype(float), nodes["y_web_mercator"].astype(float),
        min_padding_m=220.0,
    )
    basemap = None
    basemap_zoom = None
    for zoom in GEO_TILE_ZOOM_CANDIDATES:
        basemap = build_osm_basemap(extent_to_bbox(focused_extent), zoom, cache_dir)
        if basemap is not None:
            basemap_zoom = zoom
            break

    apply_p4p_style("discussion")
    figure, axis = plt.subplots(figsize=(10.6, 9.8))
    if basemap is not None:
        image, image_extent = basemap
        axis.imshow(image, extent=image_extent, origin="upper", alpha=0.75, zorder=0)
        plot_extent = (
            max(focused_extent[0], image_extent[0]),
            min(focused_extent[1], image_extent[1]),
            max(focused_extent[2], image_extent[2]),
            min(focused_extent[3], image_extent[3]),
        )
        basemap_status = f"osm_tiles_zoom_{basemap_zoom}"
    else:
        axis.set_facecolor("#f2f2ef")
        plot_extent = focused_extent
        basemap_status = "unavailable"

    role_style = {
        "trunk": (P4P["navy"], 2.4),
        "distribution": (P4P["blue"], 1.5),
        "local_service_proxy": (P4P["azure"], 0.9),
    }
    for pipe in pipes.itertuples():
        try:
            geometry = json.loads(pipe.geometry_lonlat)
        except (TypeError, ValueError):
            geometry = None
        if not geometry:
            continue
        xy = [lonlat_to_web_mercator(lon, lat) for lon, lat in geometry]
        color, width = role_style.get(pipe.role, (P4P["blue"], 1.2))
        axis.plot(
            [p[0] for p in xy], [p[1] for p in xy], color="white",
            linewidth=width + 1.6, alpha=0.70, zorder=1, solid_capstyle="round",
        )
        axis.plot([p[0] for p in xy], [p[1] for p in xy], color=color, linewidth=width, alpha=0.95, zorder=2)

    axis.scatter(
        nodes["x_web_mercator"], nodes["y_web_mercator"], s=5, color=P4P["navy"],
        alpha=0.45, zorder=3, label="Parent nodes (770)",
    )
    retained = nodes[nodes["parent_node_id"].isin(exact_ids)]
    axis.scatter(
        retained["x_web_mercator"], retained["y_web_mercator"], s=13, color=P4P["mahina"],
        edgecolor=P4P["navy"], linewidths=0.2, zorder=4, label="Exact-retained nodes (179)",
    )
    sensor_rows = nodes[nodes["parent_node_id"].isin(sensor_ids)]
    axis.scatter(
        sensor_rows["x_web_mercator"], sensor_rows["y_web_mercator"], s=75, marker="s",
        color=P4P["blue"], edgecolor="white", linewidths=0.9, zorder=6, label="Sensors (12)",
    )
    candidate_rows = nodes[nodes["parent_node_id"].isin(candidate_ids)]
    axis.scatter(
        candidate_rows["x_web_mercator"], candidate_rows["y_web_mercator"], s=90, marker="o",
        facecolor=P4P["coral"], edgecolor="white", linewidths=0.9, zorder=7,
        label="Distinct leak locations (9)",
    )
    source_rows = nodes[nodes["is_source_boundary"]]
    axis.scatter(
        source_rows["x_web_mercator"], source_rows["y_web_mercator"], s=140, marker="*",
        color="black", edgecolor="white", linewidths=0.8, zorder=8, label="Fixed-head source",
    )

    axis.set_xlim(plot_extent[0], plot_extent[1])
    axis.set_ylim(plot_extent[2], plot_extent[3])
    axis.set_xticks([])
    axis.set_yticks([])
    add_scale_bar(axis, plot_extent)
    axis.set_title("Titahi Bay / Gloaming Hill canonical parent network (770 nodes, 869 pipes)")
    axis.legend(loc="upper left", fontsize=8.5, framealpha=0.88)
    credit = "(c) OpenStreetMap contributors" if basemap is not None else "Basemap tiles unavailable at generation time"
    figure.text(0.99, 0.008, credit, ha="right", fontsize=7.5, color=P4P["grey_navy"])
    figure.text(
        0.01, 0.008, textwrap.fill(ASSET_DISCLAIMER, width=100),
        ha="left", fontsize=7.3, color=P4P["grey_navy"],
    )
    figure.tight_layout()
    paths = export_figure(
        figure, output / "figures" / "fig06_parent_network_map", "discussion", overwrite=True
    )
    plt.close(figure)

    (output / "sources" / "fig06_basemap_status.json").write_text(
        json.dumps({"basemap_status": basemap_status, "tile_zoom": basemap_zoom}, indent=2) + "\n",
        encoding="utf-8",
    )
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


def write_chart_map(output: Path) -> None:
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
            {
                "figure": "fig05_worked_example",
                "question": "What does one estimator success/failure actually look like on the network?",
                "family": "annotated network map, small multiples",
                "source": "sources/fig05_worked_example_source.csv",
            },
            {
                "figure": "fig06_parent_network_map",
                "question": "Where is the packed parent network, physically, and what does it look like on the ground?",
                "family": "geo-referenced network map",
                "source": "sources/fig04_network_nodes_source.csv; sources/fig06_basemap_status.json",
            },
        ]
    )
    save_source(chart_map, output / "CHART_MAP.csv")


def write_readme(output: Path, noise_replicates: int) -> None:
    overall = pd.read_csv(output / "tables" / "overall_summary.csv")
    table_rows = []
    for condition, sigma_mm in ordered_conditions():
        block = overall[overall["noise_condition"] == condition].set_index("method")
        table_rows.append(
            "| {label} | {le:.3f} | {ne:.3f} | {lh:.3f} | {nh:.3f} |".format(
                label=condition_title(sigma_mm),
                le=block.loc["linear_nearest_signature", "exact_location_accuracy"],
                ne=block.loc["nonlinear_one_sparse", "exact_location_accuracy"],
                lh=block.loc["linear_nearest_signature", "within_1_hop_accuracy"],
                nh=block.loc["nonlinear_one_sparse", "within_1_hop_accuracy"],
            )
        )
    accuracy_table = "\n".join(table_rows)
    extra_levels = ", ".join(f"{value:g}" for value in EXTRA_NOISE_LEVELS_MM)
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
{noise_replicates} noise realizations per case at each of {RETAINED_NOISE_MM:g} mm
and {extra_levels} mm sensor noise. The {RETAINED_NOISE_MM:g} mm condition uses
the retained Phase-8 noise draws shared with the rest of the S2 evaluation
chain; the {extra_levels} mm conditions are new, freely-generated exploratory
noise added only to this package (see `extra_noise_vector()` in the runner
script) and are not part of that frozen comparability set. Both estimators
receive the same parent-truth observation and noise vector within every
condition.

| Condition | Linear exact accuracy | Nonlinear exact accuracy | Linear within 1 hop | Nonlinear within 1 hop |
| --- | ---: | ---: | ---: | ---: |
{accuracy_table}

## Contents

- `tables/case_results.csv`: auditable case-level results for both estimators,
  across every noise condition above.
- `tables/method_summary.csv`: magnitude- and noise-stratified results.
- `tables/paired_case_deltas.csv`: paired nonlinear-minus-linear comparisons.
- `figures/fig01`-`fig03`: aggregate accuracy, paired-state delta, and
  magnitude recovery, each faceted across every noise condition above.
- `figures/fig04`: the packed-network node map (local coordinates).
- `figures/fig05_worked_example`: one fixed, pre-specified case (see its own
  footer for the selection rule) shown clean and under the retained 0.1 mm
  noise -- illustrative only, not aggregate evidence.
- `figures/fig06_parent_network_map`: the same packed network on a real
  OpenStreetMap basemap, for physical/geographic context.
- `sources/`: the exact retained table used by each figure.
- `CHART_MAP.csv`: question, chart family, and plot-time source mapping.
- `RUN_METADATA.json`: network identities, hashes, settings, commit, and scope.

## Interpretation boundary

This is a deterministic, post-merge **exploratory** package on three
representative operating states. It does not alter the locked S2 evaluation,
the k=4 versus k=10 question, or the support-threshold tolerance. Results are
synthetic controlled-network evidence, not field-calibrated performance.
`fig05_worked_example` is a single fixed case chosen by a rule stated before
its outcome was inspected; it illustrates the mechanism behind fig01-fig03,
it is not additional statistical evidence. `fig06_parent_network_map` depends
on a live OpenStreetMap tile fetch at generation time; if tiles were
unavailable that run, the figure and `sources/fig06_basemap_status.json`
both record `basemap_status: unavailable` rather than silently failing. The
{extra_levels} mm noise levels are new synthetic draws generated only for this
package to characterise the noise-sensitivity trend beyond the single
established 0.1 mm point; they carry no calibration against a real sensor
specification, same as the retained 0.1 mm level.
"""
    (output / "README.md").write_text(readme, encoding="utf-8")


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
    plot_worked_example(raw, output)
    plot_geo_parent_network(output)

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

    write_chart_map(output)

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
        "noise_levels_mm": [
            {
                "sigma_mm": level,
                "sigma_m": level / 1000.0,
                "provenance": "retained_phase8" if level == RETAINED_NOISE_MM else "exploratory_generated",
            }
            for level in ALL_NOISE_LEVELS_MM
        ],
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

    write_readme(output, noise_replicates)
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
        plot_worked_example(raw, output)
        plot_geo_parent_network(output)
        metadata = json.loads((output / "RUN_METADATA.json").read_text(encoding="utf-8"))
        write_chart_map(output)
        write_readme(output, int(metadata["noise_replicates"]))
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
