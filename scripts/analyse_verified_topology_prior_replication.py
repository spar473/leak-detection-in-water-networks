#!/usr/bin/env python3
"""Analyse the frozen numerically verified topology-prior replication."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, cast

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORKSTREAM = (
    ROOT
    / "results"
    / "workstreams"
    / "numerically_verified_topology_prior_replication_v1"
)
DEFAULT_REPLICATION = WORKSTREAM / "replication_final_v3"
DEFAULT_OUTPUT = DEFAULT_REPLICATION / "analysis_final"
GATE1_CASES = WORKSTREAM / "solver_validity_final_v4" / "solver_validation_cases.csv"
BOOTSTRAP_SEED = 20260718
BOOTSTRAP_REPLICATES = 5000

INDEX = [
    "dataset_id",
    "seed",
    "network_size",
    "sensor_count",
    "space",
    "leak_view",
    "measurement_mode",
    "scenario_index",
    "parent_scenario_index",
    "component_index",
]
METHODS = ("nnls", "positive_ridge", "ridge", "graph_positive_ridge")
COMPARATORS = ("positive_ridge", "nnls", "ridge")
METRICS: dict[str, tuple[str, float | None]] = {
    "mean_matched_graph_distance": ("lower", 0.25),
    "top_1_graph_distance": ("lower", 0.25),
    "within_2_hop": ("higher", None),
    "top_5_complete_support": ("higher", 0.05),
    "exact_support_recovery": ("higher", None),
    "inspection_nodes_to_all_true": ("lower", None),
    "effective_support_size": ("lower", None),
    "fraction_mass_outside_2_hops": ("lower", None),
    "mass_at_true_nodes": ("higher", None),
    "reconstruction_l2_error": ("lower", None),
}
METHOD_SUMMARY_METRICS = [
    "top_1_any_hit",
    "top_1_graph_distance",
    "within_1_hop",
    "within_2_hop",
    "top_5_complete_support",
    "mean_matched_graph_distance",
    "worst_matched_graph_distance",
    "exact_support_recovery",
    "partial_support_recovery",
    "support_precision",
    "support_recall",
    "support_f1",
    "effective_support_size",
    "reconstruction_l1_error",
    "reconstruction_l2_error",
    "mass_at_true_nodes",
    "fraction_mass_outside_2_hops",
    "graph_roughness",
    "normalised_positive_mass_entropy",
    "inspection_nodes_to_first_true",
    "inspection_nodes_to_all_true",
    "candidate_burden",
]


def refuse_nonempty(path: Path) -> None:
    if path.exists() and any(path.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty analysis output: {path}")


def stable_seed(*parts: object) -> int:
    payload = "|".join(str(part) for part in parts).encode()
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big") % (2**32 - 1)


def load_results(replication: Path) -> pd.DataFrame:
    frames = []
    for view in ("two_leak", "one_leak"):
        path = replication / view / "test" / "test_results.csv.gz"
        frame = pd.read_csv(path, low_memory=False)
        frame["leak_view"] = view
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def sample_counts(frame: pd.DataFrame) -> pd.DataFrame:
    keys = [
        "leak_view",
        "seed",
        "network_size",
        "sensor_count",
        "space",
        "measurement_mode",
        "method",
    ]
    return (
        frame.groupby(keys, dropna=False)
        .agg(
            attempted_rows=("validity_pass", "size"),
            valid_rows=("validity_pass", "sum"),
        )
        .reset_index()
        .assign(failed_rows=lambda value: value.attempted_rows - value.valid_rows)
    )


def method_summary(frame: pd.DataFrame, keys: list[str]) -> pd.DataFrame:
    valid = frame[frame["validity_pass"]].copy()
    aggregations: dict[str, tuple[str, str]] = {
        "valid_rows": ("validity_pass", "size")
    }
    for metric in METHOD_SUMMARY_METRICS:
        aggregations[f"mean_{metric}"] = (metric, "mean")
        aggregations[f"median_{metric}"] = (metric, "median")
    return valid.groupby(keys, dropna=False).agg(**aggregations).reset_index()


def paired_effects(frame: pd.DataFrame) -> pd.DataFrame:
    graph = frame[frame["method"].eq("graph_positive_ridge")].set_index(INDEX)
    outputs = []
    for comparator in COMPARATORS:
        other = frame[frame["method"].eq(comparator)].set_index(INDEX)
        shared = graph.join(other, how="outer", lsuffix="_graph", rsuffix="_comparator")
        output = shared.reset_index()
        output["comparator"] = comparator
        output["pair_valid"] = (
            output["validity_pass_graph"].fillna(False)
            & output["validity_pass_comparator"].fillna(False)
        )
        for metric, (direction, _) in METRICS.items():
            if direction == "lower":
                effect = output[f"{metric}_comparator"] - output[f"{metric}_graph"]
            else:
                effect = output[f"{metric}_graph"] - output[f"{metric}_comparator"]
            output[f"effect_{metric}"] = effect.where(output["pair_valid"])
        retained = INDEX + [
            "comparator",
            "pair_valid",
            "validity_failure_reason_graph",
            "validity_failure_reason_comparator",
            "lambda_graph",
            "gamma_graph",
            "lambda_comparator",
            "gamma_comparator",
        ]
        retained += [f"effect_{metric}" for metric in METRICS]
        outputs.append(output[retained])
    return pd.concat(outputs, ignore_index=True)


def effect_summary(pairs: pd.DataFrame) -> pd.DataFrame:
    group_keys = ["leak_view", "space", "measurement_mode", "comparator"]
    rows: list[dict[str, Any]] = []
    for keys, group in pairs.groupby(group_keys, dropna=False, sort=True):
        key_values = cast(tuple[Any, ...], keys)
        identity = dict(zip(group_keys, key_values, strict=True))
        for metric, (_, practical_threshold) in METRICS.items():
            column = f"effect_{metric}"
            valid = group.dropna(subset=[column]).copy()
            seed_values = cast(
                pd.Series, cast(Any, valid.groupby("seed"))[column].mean()
            ).sort_index()
            if len(seed_values):
                values = seed_values.to_numpy(dtype=float)
                rng = np.random.default_rng(
                    stable_seed(BOOTSTRAP_SEED, *key_values, metric)
                )
                choices = rng.integers(0, len(values), size=(BOOTSTRAP_REPLICATES, len(values)))
                bootstrap = values[choices].mean(axis=1)
                lower, upper = np.percentile(bootstrap, [2.5, 97.5])
                equal_seed_mean = float(values.mean())
                median_seed = float(np.median(values))
            else:
                lower = upper = equal_seed_mean = median_seed = np.nan
            case_values = valid[column].to_numpy(dtype=float)
            rows.append(
                {
                    **identity,
                    "metric": metric,
                    "effect_definition": "positive_is_graph_better",
                    "attempted_pairs": len(group),
                    "valid_pairs": len(valid),
                    "failed_pairs": len(group) - len(valid),
                    "independent_seed_count": len(seed_values),
                    "equal_weight_seed_mean_effect": equal_seed_mean,
                    "median_seed_effect": median_seed,
                    "descriptive_seed_cluster_bootstrap_95_low": float(lower),
                    "descriptive_seed_cluster_bootstrap_95_high": float(upper),
                    "case_mean_effect": (
                        float(np.mean(case_values)) if len(case_values) else np.nan
                    ),
                    "case_median_effect": (
                        float(np.median(case_values)) if len(case_values) else np.nan
                    ),
                    "case_wins": int(np.sum(case_values > 1e-12)),
                    "case_losses": int(np.sum(case_values < -1e-12)),
                    "case_ties": int(np.sum(np.abs(case_values) <= 1e-12)),
                    "positive_seed_count": int(np.sum(seed_values > 0)),
                    "negative_seed_count": int(np.sum(seed_values < 0)),
                    "practical_threshold": practical_threshold,
                    "practical_threshold_met": (
                        bool(equal_seed_mean >= practical_threshold)
                        if practical_threshold is not None
                        and np.isfinite(equal_seed_mean)
                        else None
                    ),
                    "bootstrap_seed": BOOTSTRAP_SEED,
                    "bootstrap_replicates": BOOTSTRAP_REPLICATES,
                }
            )
    return pd.DataFrame(rows)


def grouped_pair_summary(pairs: pd.DataFrame, extra_keys: list[str]) -> pd.DataFrame:
    rows = []
    keys = ["leak_view", "space", "measurement_mode", "comparator", *extra_keys]
    for identity, group in pairs.groupby(keys, dropna=False, sort=True):
        identity_values = cast(tuple[Any, ...], identity)
        base = dict(zip(keys, identity_values, strict=True))
        for metric in METRICS:
            values = group[f"effect_{metric}"].dropna()
            rows.append(
                {
                    **base,
                    "metric": metric,
                    "attempted_pairs": len(group),
                    "valid_pairs": len(values),
                    "mean_effect": float(cast(Any, values.mean()))
                    if len(values)
                    else np.nan,
                    "median_effect": float(cast(Any, values.median()))
                    if len(values)
                    else np.nan,
                }
            )
    return pd.DataFrame(rows)


def common_support_configs(replication: Path) -> pd.DataFrame:
    manifest = pd.read_csv(replication / "dataset_manifest.csv")
    counts = cast(pd.DataFrame, (
        cast(Any, manifest.groupby(["network_size", "sensor_count"]))["seed"]
        .nunique()
        .reset_index(name="seed_count")
    ))
    seed_count = cast(Any, manifest["seed"].nunique())
    return cast(pd.DataFrame, counts[counts["seed_count"].eq(seed_count)])


def mechanism_analysis(frame: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    graph = frame[frame.method.eq("graph_positive_ridge")].set_index(INDEX)
    positive = frame[frame.method.eq("positive_ridge")].set_index(INDEX)
    paired = graph.join(positive, lsuffix="_graph", rsuffix="_positive").reset_index()
    paired["pair_valid"] = paired.validity_pass_graph & paired.validity_pass_positive
    paired["graph_distance_improves_or_ties"] = (
        paired.mean_matched_graph_distance_graph
        <= paired.mean_matched_graph_distance_positive
    )
    paired["graph_distance_worsens"] = (
        paired.mean_matched_graph_distance_graph
        > paired.mean_matched_graph_distance_positive
    )
    paired["exact_mass_falls"] = (
        paired.mass_at_true_nodes_graph < paired.mass_at_true_nodes_positive
    )
    paired["effective_support_grows_over_10_percent"] = (
        paired.effective_support_size_graph
        > 1.10 * paired.effective_support_size_positive
    )
    paired["false_positive_mass_grows"] = (
        paired.false_positive_mass_graph > paired.false_positive_mass_positive
    )
    paired["support_or_burden_worsens"] = (
        (paired.top_5_complete_support_graph < paired.top_5_complete_support_positive)
        | (
            paired.inspection_nodes_to_all_true_graph
            > paired.inspection_nodes_to_all_true_positive
        )
    )
    spread = (
        paired.exact_mass_falls
        & paired.effective_support_grows_over_10_percent
        & paired.false_positive_mass_grows
        & paired.support_or_burden_worsens
    )
    paired["oversmoothing_event"] = (
        paired.pair_valid & paired.graph_distance_improves_or_ties & spread
    )
    paired["strict_worsening_spread_event"] = (
        paired.pair_valid & paired.graph_distance_worsens & spread
    )
    paired["distance_improves_exact_support_worsens"] = (
        paired.pair_valid
        & (
            paired.mean_matched_graph_distance_graph
            < paired.mean_matched_graph_distance_positive
        )
        & (
            paired.exact_support_recovery_graph
            < paired.exact_support_recovery_positive
        )
    )
    paired["distance_effect"] = (
        paired.mean_matched_graph_distance_positive
        - paired.mean_matched_graph_distance_graph
    )
    paired["effective_support_change_fraction"] = (
        paired.effective_support_size_graph
        - paired.effective_support_size_positive
    ) / paired.effective_support_size_positive.replace(0, np.nan)
    paired["outside_two_hop_mass_change_fraction"] = (
        paired.fraction_mass_outside_2_hops_graph
        - paired.fraction_mass_outside_2_hops_positive
    ) / paired.fraction_mass_outside_2_hops_positive.replace(0, np.nan)
    paired["inspection_burden_change"] = (
        paired.inspection_nodes_to_all_true_graph
        - paired.inspection_nodes_to_all_true_positive
    )
    keys = ["leak_view", "space", "measurement_mode"]
    summary = (
        paired.groupby(keys, dropna=False)
        .agg(
            attempted_pairs=("pair_valid", "size"),
            valid_pairs=("pair_valid", "sum"),
            oversmoothing_events=("oversmoothing_event", "sum"),
            strict_worsening_spread_events=("strict_worsening_spread_event", "sum"),
            distance_improves_exact_support_worsens=(
                "distance_improves_exact_support_worsens",
                "sum",
            ),
            mean_distance_effect=("distance_effect", "mean"),
            mean_effective_support_change_fraction=(
                "effective_support_change_fraction",
                "mean",
            ),
            mean_outside_two_hop_mass_change_fraction=(
                "outside_two_hop_mass_change_fraction",
                "mean",
            ),
            mean_inspection_burden_change=("inspection_burden_change", "mean"),
        )
        .reset_index()
    )
    summary["oversmoothing_rate"] = (
        summary.oversmoothing_events / summary.valid_pairs.replace(0, np.nan)
    )
    return paired, summary


def selection_analysis(replication: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    selections = []
    for view in ("two_leak", "one_leak"):
        frame = pd.read_csv(
            replication / view / "calibration" / "calibration_selections.csv"
        )
        frame["leak_view"] = view
        selections.append(frame)
    selected = pd.concat(selections, ignore_index=True)
    selected["lambda_boundary"] = selected["lambda"].isin([0.0, 1.0])
    selected["gamma_boundary"] = selected["gamma"].isin([0.0, 1.0])
    distribution = cast(pd.DataFrame, (
        cast(Any, selected).groupby(
            [
                "leak_view",
                "space",
                "measurement_mode",
                "method",
                "lambda",
                "gamma",
            ],
            dropna=False,
        )
        .size()
        .reset_index(name="selection_count")
    ))
    return selected, distribution


def calibration_transfer(
    selected: pd.DataFrame, pairs: pd.DataFrame
) -> pd.DataFrame:
    graph = selected[selected.method.eq("graph_positive_ridge")].set_index(
        ["dataset_id", "space", "measurement_mode", "leak_view"]
    )
    positive = selected[selected.method.eq("positive_ridge")].set_index(
        ["dataset_id", "space", "measurement_mode", "leak_view"]
    )
    transfer = graph.join(positive, lsuffix="_graph", rsuffix="_positive").reset_index()
    transfer["calibration_distance_effect"] = (
        transfer.mean_graph_distance_positive - transfer.mean_graph_distance_graph
    )
    transfer["calibration_top5_effect"] = (
        transfer.top_5_complete_support_graph
        - transfer.top_5_complete_support_positive
    )
    test = pairs[pairs.comparator.eq("positive_ridge")]
    test = (
        test.groupby(["dataset_id", "space", "measurement_mode", "leak_view"])
        .agg(
            test_distance_effect=("effect_mean_matched_graph_distance", "mean"),
            test_top5_effect=("effect_top_5_complete_support", "mean"),
            test_valid_pairs=("pair_valid", "sum"),
            test_attempted_pairs=("pair_valid", "size"),
        )
        .reset_index()
    )
    return transfer.merge(
        test,
        on=["dataset_id", "space", "measurement_mode", "leak_view"],
        how="left",
        validate="one_to_one",
    )


def save_figures(
    output: Path,
    frame: pd.DataFrame,
    effects: pd.DataFrame,
    transfer: pd.DataFrame,
    mechanism: pd.DataFrame,
) -> None:
    figures = output / "figures"
    figures.mkdir(parents=True)
    plt.style.use("seaborn-v0_8-whitegrid")

    validation = pd.read_csv(
        GATE1_CASES,
        usecols=[
            "validation_class",
            "method",
            "validity_pass",
            "comparison_objective_gap_problem_scaled",
            "kkt_stationarity_normalised",
            "stationarity_stationarity_normalised",
        ],
        low_memory=False,
    )
    stationarity = validation.kkt_stationarity_normalised.fillna(
        validation.stationarity_stationarity_normalised
    )
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    axes[0].scatter(
        np.arange(len(validation)),
        np.maximum(stationarity, 1e-20),
        s=2,
        alpha=0.35,
        color="#2c7fb8",
    )
    axes[0].axhline(1e-8, color="#d7301f", linestyle="--", label="production gate")
    axes[0].set_yscale("log")
    axes[0].set_title("Gate 1 stationarity/KKT")
    axes[0].set_xlabel("retained validation case")
    axes[0].set_ylabel("normalised diagnostic")
    axes[0].legend()
    test_values = frame.kkt_stationarity_normalised.fillna(
        frame.stationarity_stationarity_normalised
    )
    colors = np.where(frame.validity_pass, "#31a354", "#de2d26")
    axes[1].scatter(
        np.arange(len(frame)), np.maximum(test_values, 1e-20), s=3, alpha=0.45, c=colors
    )
    axes[1].axhline(1e-8, color="#d7301f", linestyle="--")
    axes[1].set_yscale("log")
    axes[1].set_title("Frozen corrected-test diagnostics")
    axes[1].set_xlabel("test solve")
    axes[1].set_ylabel("normalised diagnostic")
    fig.tight_layout()
    fig.savefig(figures / "solver_validity.png", dpi=180)
    fig.savefig(figures / "solver_validity.svg")
    plt.close(fig)

    seed = effects[
        effects.metric.eq("mean_matched_graph_distance")
        & effects.comparator.eq("positive_ridge")
    ].copy()
    seed["condition"] = seed.leak_view + " | " + seed.space + " | " + seed.measurement_mode
    fig, ax = plt.subplots(figsize=(11, 5.5))
    positions = np.arange(len(seed))
    ax.errorbar(
        positions,
        seed.equal_weight_seed_mean_effect,
        yerr=[
            seed.equal_weight_seed_mean_effect
            - seed.descriptive_seed_cluster_bootstrap_95_low,
            seed.descriptive_seed_cluster_bootstrap_95_high
            - seed.equal_weight_seed_mean_effect,
        ],
        fmt="o",
        color="#225ea8",
        ecolor="#9ecae1",
        capsize=3,
    )
    ax.axhline(0, color="black", linewidth=0.8)
    ax.axhline(0.25, color="#d95f0e", linestyle="--", label="practical threshold")
    ax.set_xticks(positions, seed.condition, rotation=35, ha="right")
    ax.set_ylabel("hop improvement over Positive Ridge")
    ax.set_title("Equal-weight seed effects (descriptive 95% bootstrap)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures / "seed_level_paired_effects.png", dpi=180)
    fig.savefig(figures / "seed_level_paired_effects.svg")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 6))
    for view, group in transfer.groupby("leak_view"):
        ax.scatter(
            group.calibration_distance_effect,
            group.test_distance_effect,
            s=24,
            alpha=0.65,
            label=view,
        )
    limits = np.nanmax(
        np.abs(
            transfer[["calibration_distance_effect", "test_distance_effect"]].to_numpy()
        )
    )
    limits = max(float(limits), 0.1)
    ax.plot([-limits, limits], [-limits, limits], color="black", linewidth=0.8)
    ax.axhline(0, color="grey", linewidth=0.7)
    ax.axvline(0, color="grey", linewidth=0.7)
    ax.set_xlim(-limits, limits)
    ax.set_ylim(-limits, limits)
    ax.set_xlabel("calibration hop effect")
    ax.set_ylabel("test hop effect")
    ax.set_title("Calibration-to-test transfer")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures / "calibration_test_transfer.png", dpi=180)
    fig.savefig(figures / "calibration_test_transfer.svg")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 5.5))
    colors = np.where(mechanism.oversmoothing_event, "#de2d26", "#3182bd")
    ax.scatter(
        mechanism.distance_effect,
        mechanism.effective_support_change_fraction,
        c=colors,
        s=10,
        alpha=0.45,
    )
    ax.axhline(0.10, color="#d95f0e", linestyle="--", label="10% support growth")
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_xlabel("matched-distance improvement (hops)")
    ax.set_ylabel("effective-support change fraction")
    ax.set_title("Mass spreading and frozen oversmoothing events")
    ax.legend()
    fig.tight_layout()
    fig.savefig(figures / "support_spread_oversmoothing.png", dpi=180)
    fig.savefig(figures / "support_spread_oversmoothing.svg")
    plt.close(fig)

    primary = frame[
        frame.leak_view.eq("two_leak")
        & frame.validity_pass
        & frame.space.eq("candidate")
    ]
    grouped_mean = cast(Any, primary).groupby(
        ["measurement_mode", "method"]
    ).mean(numeric_only=True)
    summary = cast(
        pd.DataFrame,
        grouped_mean[["mean_matched_graph_distance", "top_5_complete_support"]]
        .reset_index(),
    )
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.5))
    for index, metric in enumerate(
        ["mean_matched_graph_distance", "top_5_complete_support"]
    ):
        pivot = summary.pivot(index="method", columns="measurement_mode", values=metric)
        pivot = pivot.reindex(METHODS)
        pivot.plot.bar(ax=axes[index], rot=25)
        axes[index].set_title(metric.replace("_", " "))
        axes[index].set_xlabel("")
        axes[index].legend(title="measurement")
    fig.suptitle("Corrected primary candidate-space performance")
    fig.tight_layout()
    fig.savefig(figures / "corrected_primary_performance.png", dpi=180)
    fig.savefig(figures / "corrected_primary_performance.svg")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--replication-dir", type=Path, default=DEFAULT_REPLICATION)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    replication = args.replication_dir.resolve()
    output = args.output_dir.resolve()
    refuse_nonempty(output)
    output.mkdir(parents=True)

    frame = load_results(replication)
    counts = sample_counts(frame)
    failures = frame[~frame.validity_pass].copy()
    pairs = paired_effects(frame)
    effects = effect_summary(pairs)
    dataset_effects = grouped_pair_summary(pairs, ["dataset_id", "seed"])
    seed_effects = grouped_pair_summary(pairs, ["seed"])
    size_effects = grouped_pair_summary(pairs, ["network_size"])
    common = common_support_configs(replication)
    common_pairs = pairs.merge(
        common[["network_size", "sensor_count"]],
        on=["network_size", "sensor_count"],
        how="inner",
    )
    common_effects = grouped_pair_summary(
        common_pairs, ["network_size", "sensor_count"]
    )
    mechanism, mechanism_summary = mechanism_analysis(frame)
    selections, selection_distribution = selection_analysis(replication)
    transfer = calibration_transfer(selections, pairs)

    counts.to_csv(output / "sample_counts.csv", index=False)
    failures.to_csv(output / "failed_test_solves.csv", index=False)
    method_summary(frame, ["leak_view", "space", "measurement_mode", "method"]).to_csv(
        output / "pooled_method_summary.csv", index=False
    )
    method_summary(
        frame,
        [
            "leak_view",
            "dataset_id",
            "seed",
            "network_size",
            "sensor_count",
            "space",
            "measurement_mode",
            "method",
        ],
    ).to_csv(output / "dataset_method_summary.csv", index=False)
    method_summary(
        frame, ["leak_view", "seed", "space", "measurement_mode", "method"]
    ).to_csv(output / "seed_method_summary.csv", index=False)
    method_summary(
        frame, ["leak_view", "network_size", "space", "measurement_mode", "method"]
    ).to_csv(output / "size_method_summary.csv", index=False)
    pairs.to_csv(
        output / "case_paired_effects.csv.gz",
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )
    effects.to_csv(output / "paired_effect_summary.csv", index=False)
    dataset_effects.to_csv(output / "dataset_paired_effects.csv", index=False)
    seed_effects.to_csv(output / "seed_paired_effects.csv", index=False)
    size_effects.to_csv(output / "size_paired_effects.csv", index=False)
    common.to_csv(output / "common_support_configurations.csv", index=False)
    common_effects.to_csv(output / "common_support_paired_effects.csv", index=False)
    mechanism.to_csv(
        output / "mechanism_cases.csv.gz",
        index=False,
        compression={"method": "gzip", "mtime": 0},
    )
    mechanism_summary.to_csv(output / "mechanism_summary.csv", index=False)
    selections.to_csv(output / "selected_configurations.csv", index=False)
    selection_distribution.to_csv(output / "selection_distribution.csv", index=False)
    transfer.to_csv(output / "calibration_test_transfer.csv", index=False)
    save_figures(output, frame, effects, transfer, mechanism)

    summary = {
        "protocol_id": "numerically_verified_topology_prior_replication_v1",
        "status": "analysis_complete_with_explicit_numerical_failures",
        "test_rows": len(frame),
        "valid_test_rows": int(frame.validity_pass.sum()),
        "failed_test_rows": int((~frame.validity_pass).sum()),
        "two_leak_failed_test_rows": int(
            ((frame.leak_view == "two_leak") & ~frame.validity_pass).sum()
        ),
        "one_leak_failed_test_rows": int(
            ((frame.leak_view == "one_leak") & ~frame.validity_pass).sum()
        ),
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_replicates": BOOTSTRAP_REPLICATES,
        "independent_seed_count": int(frame.seed.nunique()),
        "gate_3_solver_validity_requirement": "failed",
        "reason": (
            "Two primary corrected-test NNLS-family solves failed the frozen "
            "KKT/projected-gradient contract; no positive graph-prior claim is permitted."
        ),
    }
    (output / "analysis_summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
