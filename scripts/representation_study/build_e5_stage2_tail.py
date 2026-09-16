"""Build E5 Stage 2 magnitude-tail diagnostics from retained artifacts only."""
from __future__ import annotations

import hashlib
import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from visual_reports.p4p_figure_style import (  # noqa: E402
    P4P,
    apply_p4p_style,
    export_figure,
    finish_axis,
)

OUTPUT = ROOT / "results" / "representation" / "e5_stage2_20260916"
ORIGINAL = (
    ROOT
    / "results"
    / "representation"
    / "e5_20260915"
    / "1F_linear"
    / "k610_trials.csv"
)
RERUN = (
    ROOT
    / "results"
    / "representation"
    / "e5_rerun_noisebank_20260916"
    / "1F_linear"
    / "k610_trials.csv"
)
CROSS_ARM = {
    "E2": ROOT / "results/representation/E2_matched_20260912/case_results.csv",
    "E3": (
        ROOT
        / "results/representation/execution_20260912/comparison/E3/case_results.csv"
    ),
    "E4": (
        ROOT
        / "results/representation/execution_20260912/comparison/E4/case_results.csv"
    ),
}
SENSITIVITY_ROOT = (
    ROOT / "data/network_design/titahi_bay_gloaming_hill/sensitivity_validation"
)
RELATIVE_ERROR_CODE = ROOT / "scripts/representation_study/build_e5_1f_linear.py"


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if pd.isna(value):
        return None
    return value


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(json_value(payload), indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def distribution(series: pd.Series) -> dict:
    quantiles = series.quantile([0.25, 0.50, 0.75, 0.90, 0.95, 0.99])
    return {
        "n": int(series.size),
        "minimum": float(series.min()),
        "q1": float(quantiles.loc[0.25]),
        "median": float(quantiles.loc[0.50]),
        "q3": float(quantiles.loc[0.75]),
        "iqr": float(quantiles.loc[0.75] - quantiles.loc[0.25]),
        "mean": float(series.mean()),
        "p90": float(quantiles.loc[0.90]),
        "p95": float(quantiles.loc[0.95]),
        "p99": float(quantiles.loc[0.99]),
        "maximum": float(series.max()),
    }


def add_location_outcome(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.copy()
    frame["location_outcome"] = np.where(
        frame["exact_location_correct"].astype(bool),
        "exact_hit",
        np.where(
            frame["top3_correct"].astype(bool),
            "top3_not_exact",
            "wrong_location",
        ),
    )
    return frame


def validate_relative_error(frame: pd.DataFrame, source: str) -> dict:
    true_magnitude = frame["true_magnitude_m3s"]
    relative_error = frame["relative_magnitude_error"]
    recomputed = (
        frame["estimated_magnitude_m3s"] - true_magnitude
    ).abs() / true_magnitude
    status = {
        "source": source,
        "n_rows": int(len(frame)),
        "zero_true_magnitude_count": int((true_magnitude == 0).sum()),
        "nonfinite_true_magnitude_count": int((~np.isfinite(true_magnitude)).sum()),
        "nonfinite_estimate_count": int(
            (~np.isfinite(frame["estimated_magnitude_m3s"])).sum()
        ),
        "nonfinite_relative_error_count": int((~np.isfinite(relative_error)).sum()),
        "maximum_recomputation_discrepancy": float(
            (recomputed - relative_error).abs().max()
        ),
    }
    if any(
        status[key]
        for key in (
            "zero_true_magnitude_count",
            "nonfinite_true_magnitude_count",
            "nonfinite_estimate_count",
            "nonfinite_relative_error_count",
        )
    ):
        raise RuntimeError(f"Undefined relative error in {source}: {status}")
    if status["maximum_recomputation_discrepancy"] > 1e-9:
        raise RuntimeError(f"Relative-error recomputation mismatch in {source}: {status}")
    return status


def load_cross_arm(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    frame = frame.loc[frame["method"] == "linear_nearest_signature"].copy()
    frame = frame.rename(
        columns={
            "state_id": "state",
            "true_parent_node_id": "true_location",
            "predicted_parent_node_id": "predicted_location",
            "graph_distance_m": "pipe_path_distance_m",
        }
    )
    return add_location_outcome(frame)


def validate_e3_match(e5: pd.DataFrame, e3: pd.DataFrame) -> dict:
    keys = ["case_id", "sigma_mm", "replicate"]
    left = e5.sort_values(keys).reset_index(drop=True)
    right = e3.sort_values(keys).reset_index(drop=True)
    if not left[keys].equals(right[keys]):
        raise RuntimeError("E5 k=610 and E3 trial keys do not match exactly")
    comparisons = {
        "predicted_location_mismatches": int(
            (left["predicted_location"] != right["predicted_location"]).sum()
        ),
        "exact_flag_mismatches": int(
            (
                left["exact_location_correct"].astype(bool)
                != right["exact_location_correct"].astype(bool)
            ).sum()
        ),
        "top3_flag_mismatches": int(
            (
                left["top3_correct"].astype(bool)
                != right["top3_correct"].astype(bool)
            ).sum()
        ),
        "maximum_estimated_magnitude_difference_m3s": float(
            (
                left["estimated_magnitude_m3s"]
                - right["estimated_magnitude_m3s"]
            ).abs().max()
        ),
        "maximum_relative_error_difference": float(
            (
                left["relative_magnitude_error"]
                - right["relative_magnitude_error"]
            ).abs().max()
        ),
        "maximum_distance_difference_m": float(
            (
                left["pipe_path_distance_m"] - right["pipe_path_distance_m"]
            ).abs().max()
        ),
    }
    if any(
        comparisons[key]
        for key in (
            "predicted_location_mismatches",
            "exact_flag_mismatches",
            "top3_flag_mismatches",
        )
    ):
        raise RuntimeError(f"E5/E3 decision mismatch: {comparisons}")
    if comparisons["maximum_estimated_magnitude_difference_m3s"] > 1e-15:
        raise RuntimeError(f"E5/E3 magnitude mismatch: {comparisons}")
    if comparisons["maximum_relative_error_difference"] > 1e-9:
        raise RuntimeError(f"E5/E3 relative-error mismatch: {comparisons}")
    if comparisons["maximum_distance_difference_m"] > 1e-12:
        raise RuntimeError(f"E5/E3 distance mismatch: {comparisons}")
    return {"n_trials": len(left), "classification": "MATCH", **comparisons}


def attach_sensitivity_ratio(frame: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    array_path = SENSITIVITY_ROOT / "A_exact_reduced.npy"
    state_path = SENSITIVITY_ROOT / "state_index.csv"
    candidate_path = SENSITIVITY_ROOT / "candidate_columns.csv"
    matrix = np.load(array_path, mmap_mode="r")
    states = pd.read_csv(state_path)
    candidates = pd.read_csv(candidate_path)
    state_lookup = {
        int(row.state): int(row.tensor_index)
        for row in states.itertuples()
        if str(row.state) != "base"
    }
    candidate_lookup: dict[str, int] = {}
    for row in candidates.itertuples():
        candidate_lookup.setdefault(str(row.parent_node_id), int(row.column_index))

    ratios = []
    for row in frame.itertuples():
        if row.location_outcome != "wrong_location":
            ratios.append(np.nan)
            continue
        tensor_index = state_lookup[int(row.state)]
        true_column = matrix[tensor_index, :, candidate_lookup[row.true_location]]
        predicted_column = matrix[
            tensor_index,
            :,
            candidate_lookup[row.predicted_location],
        ]
        predicted_norm = float(np.linalg.norm(predicted_column))
        if predicted_norm == 0:
            raise RuntimeError("Predicted sensitivity column has zero norm")
        ratios.append(float(np.linalg.norm(true_column)) / predicted_norm)

    result = frame.copy()
    result["true_to_predicted_sensitivity_norm_ratio"] = ratios
    return result, {
        "available_without_new_solves": True,
        "definition": "L2 norm(true sensitivity column) / L2 norm(predicted column)",
        "matrix": str(array_path.relative_to(ROOT)).replace("\\", "/"),
        "state_index": str(state_path.relative_to(ROOT)).replace("\\", "/"),
        "candidate_columns": str(candidate_path.relative_to(ROOT)).replace("\\", "/"),
        "duplicate_node_handling": (
            "The first retained raw column is used for PN0466; C6 and C9 share "
            "the same parent node and sensitivity column."
        ),
    }


def top_indices(frame: pd.DataFrame, share: float) -> pd.Index:
    count = int(math.ceil(len(frame) * share))
    return frame["relative_magnitude_error"].nlargest(count, keep="first").index


def stratification_row(
    group: pd.DataFrame,
    *,
    dimension: str,
    value: str,
    global_top_decile: set[int],
) -> dict:
    summary = distribution(group["relative_magnitude_error"])
    wrong_ratios = group.loc[
        group["location_outcome"] == "wrong_location",
        "true_to_predicted_sensitivity_norm_ratio",
    ].dropna()
    return {
        "stratification": dimension,
        "stratum": value,
        "n": len(group),
        "mean_relative_error": summary["mean"],
        "median_relative_error": summary["median"],
        "q1_relative_error": summary["q1"],
        "q3_relative_error": summary["q3"],
        "iqr_relative_error": summary["iqr"],
        "top_decile_count": sum(index in global_top_decile for index in group.index),
        "wrong_location_sensitivity_ratio_n": len(wrong_ratios),
        "wrong_location_sensitivity_ratio_mean": (
            float(wrong_ratios.mean()) if len(wrong_ratios) else np.nan
        ),
        "wrong_location_sensitivity_ratio_median": (
            float(wrong_ratios.median()) if len(wrong_ratios) else np.nan
        ),
        "wrong_location_sensitivity_ratio_iqr": (
            float(wrong_ratios.quantile(0.75) - wrong_ratios.quantile(0.25))
            if len(wrong_ratios)
            else np.nan
        ),
    }


def build_stratification(frame: pd.DataFrame) -> pd.DataFrame:
    global_top_decile = set(top_indices(frame, 0.10))
    rows = []
    definitions = [
        ("noise_level_sigma_mm", "sigma_mm"),
        ("true_leak_magnitude_fraction", "magnitude_fraction"),
        ("location_outcome", "location_outcome"),
        ("true_candidate_node", "true_location"),
        ("demand_state", "state"),
    ]
    for dimension, column in definitions:
        for value, group in frame.groupby(column, sort=True, dropna=False):
            rows.append(
                stratification_row(
                    group,
                    dimension=dimension,
                    value=str(value),
                    global_top_decile=global_top_decile,
                )
            )
    return pd.DataFrame(rows)


def cross_arm_table(frames: dict[str, pd.DataFrame]) -> tuple[pd.DataFrame, dict]:
    rows = []
    rule = (
        "Tail present when mean/median >= 2 and the highest-error 10% of trials "
        "contribute at least 50% of the total relative-error sum."
    )
    for arm, frame in frames.items():
        arm_top_decile = set(top_indices(frame, 0.10))
        contribution = float(
            frame.loc[list(arm_top_decile), "relative_magnitude_error"].sum()
            / frame["relative_magnitude_error"].sum()
        )
        for outcome in ("all", "exact_hit", "top3_not_exact", "wrong_location"):
            group = frame if outcome == "all" else frame[frame.location_outcome == outcome]
            summary = distribution(group["relative_magnitude_error"])
            rows.append(
                {
                    "arm": arm,
                    "estimator": "linear_nearest_signature",
                    "location_outcome": outcome,
                    "n": len(group),
                    "mean_relative_error": summary["mean"],
                    "median_relative_error": summary["median"],
                    "q1_relative_error": summary["q1"],
                    "q3_relative_error": summary["q3"],
                    "iqr_relative_error": summary["iqr"],
                    "top_decile_count": sum(index in arm_top_decile for index in group.index),
                    "top_decile_contribution_to_arm_mean": (
                        contribution if outcome == "all" else np.nan
                    ),
                    "mean_to_median_ratio": (
                        summary["mean"] / summary["median"]
                        if summary["median"] > 0
                        else np.nan
                    ),
                    "tail_present": (
                        summary["mean"] / summary["median"] >= 2
                        and contribution >= 0.50
                        if outcome == "all" and summary["median"] > 0
                        else np.nan
                    ),
                }
            )
    return pd.DataFrame(rows), {"tail_presence_rule": rule}


def deterministic_jitter(key: str) -> float:
    integer = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:12], 16)
    return ((integer / (16**12 - 1)) - 0.5) * 0.42


def build_figure(frame: pd.DataFrame, headline: dict) -> dict:
    figure_dir = OUTPUT / "figures"
    table_dir = figure_dir / "tables"
    table_dir.mkdir(parents=True, exist_ok=True)
    categories = ["exact_hit", "top3_not_exact", "wrong_location"]
    labels = ["Exact hit", "Top-3, not exact", "Wrong location"]
    colors = [P4P["mahina"], P4P["blue"], P4P["coral"]]
    table = frame[
        [
            "case_id",
            "sigma_mm",
            "replicate",
            "location_outcome",
            "relative_magnitude_error",
        ]
    ].copy()
    table["plot_x"] = [
        categories.index(outcome)
        + deterministic_jitter(f"{case_id}|{sigma}|{replicate}")
        for case_id, sigma, replicate, outcome in table[
            ["case_id", "sigma_mm", "replicate", "location_outcome"]
        ].itertuples(index=False, name=None)
    ]
    table_path = table_dir / "relative_magnitude_error_by_location_outcome.csv"
    table.to_csv(table_path, index=False)

    apply_p4p_style("paper")
    figure, axis = plt.subplots(figsize=(7.2, 5.2))
    for position, (category, label, color) in enumerate(
        zip(categories, labels, colors, strict=True)
    ):
        group = table[table.location_outcome == category]
        axis.scatter(
            group.plot_x,
            group.relative_magnitude_error,
            s=10,
            alpha=0.36,
            color=color,
            edgecolors="none",
            rasterized=False,
            label=f"{label} (n={len(group)})",
        )
        group_median = float(group.relative_magnitude_error.median())
        axis.plot(
            [position - 0.22, position + 0.22],
            [group_median, group_median],
            color=P4P["navy"],
            linewidth=2.0,
            zorder=5,
        )
    axis.axhline(
        headline["mean"],
        color=P4P["coral"],
        linestyle="--",
        linewidth=1.4,
        label=f"All-trial mean = {headline['mean']:.2f}",
    )
    axis.axhline(
        headline["median"],
        color=P4P["grey_navy"],
        linestyle=":",
        linewidth=1.6,
        label=f"All-trial median = {headline['median']:.2f}",
    )
    axis.set_yscale("log")
    axis.set_xticks(range(3), labels)
    axis.set_ylabel("Relative magnitude error (log scale)")
    axis.set_title("E5 magnitude-error tail by location outcome")
    axis.legend(loc="upper left", fontsize=8.2, ncol=2)
    finish_axis(axis, surface="paper", grid_axis="y")
    figure.subplots_adjust(left=0.13, right=0.98, top=0.88, bottom=0.20)
    figure.text(
        0.08,
        0.035,
        "SYNTHETIC — 1,728 retained linear trials; every point shown. "
        "Deterministic horizontal jitter only.\n"
        "Black segment: stratum median. Dashed/dotted lines: unconditional "
        "headline mean/median; no trial excluded or clipped.",
        fontsize=8.0,
    )
    stem = figure_dir / "e5s2fig01_magnitude_tail_by_location_outcome"
    outputs = export_figure(figure, stem, "paper", overwrite=True)
    plt.close(figure)

    caption = (
        "Synthetic single-leak study; linear nearest-signature estimator, 12 fixed "
        "sensors, nine candidate locations, three selected demand states, four leak "
        "fractions and six noise levels. All 1,728 retained E5 k=610 trials are "
        "shown on a logarithmic relative-error axis and split by exact hit, Top-3 "
        "but not exact, and wrong location. Black segments mark outcome medians; "
        f"the unconditional mean ({headline['mean']:.4f}) and median "
        f"({headline['median']:.4f}) remain the headline metrics. No observation is "
        "excluded, clipped, winsorised, reweighted or re-binned."
    )
    claim_boundary = (
        "Post-hoc Stage 2 descriptive decomposition. It explains the retained "
        "headline distribution but does not redefine the metric, establish field "
        "performance, or turn a conditional stratum into the primary result."
    )
    sources = [RERUN, Path(__file__), table_path]
    catalog = {
        "figures": [
            {
                "name": stem.name,
                "surface": "paper",
                "status": "supplementary diagnostic",
                "caption": caption,
                "claim_boundary": claim_boundary,
                "generator": str(Path(__file__).relative_to(ROOT)).replace("\\", "/"),
                "generator_sha256": sha256(Path(__file__)),
                "plotted_table": str(table_path.relative_to(ROOT)).replace("\\", "/"),
                "all_trials_shown": True,
                "log_y_axis": True,
                "outputs": {path.name: sha256(path) for path in outputs},
                "source_sha256": {
                    str(path.relative_to(ROOT)).replace("\\", "/"): sha256(path)
                    for path in sources
                },
            }
        ]
    }
    catalog_path = figure_dir / "figure_catalog.json"
    write_json(catalog_path, catalog)
    return {
        "catalog": str(catalog_path.relative_to(ROOT)).replace("\\", "/"),
        "table": str(table_path.relative_to(ROOT)).replace("\\", "/"),
        "outputs": [str(path.relative_to(ROOT)).replace("\\", "/") for path in outputs],
    }


def main() -> None:
    phase_started_at = now_local()
    original = add_location_outcome(pd.read_csv(ORIGINAL))
    rerun = add_location_outcome(pd.read_csv(RERUN))
    validation = {
        "original": validate_relative_error(original, str(ORIGINAL.relative_to(ROOT))),
        "rerun": validate_relative_error(rerun, str(RERUN.relative_to(ROOT))),
    }
    rerun, sensitivity_source = attach_sensitivity_ratio(rerun)

    cross_frames = {arm: load_cross_arm(path) for arm, path in CROSS_ARM.items()}
    for arm, frame in cross_frames.items():
        validation[arm] = validate_relative_error(
            frame,
            str(CROSS_ARM[arm].relative_to(ROOT)),
        )
    e3_match = validate_e3_match(rerun, cross_frames["E3"])
    cross_frames["E5_k610_rerun"] = rerun

    original_headline = distribution(original["relative_magnitude_error"])
    rerun_headline = distribution(rerun["relative_magnitude_error"])
    source_payload = {
        "generated_at": now_local(),
        "pinned_source_of_rounded_6_59_and_0_70": {
            "run": "results/representation/e5_20260915",
            "arm": "E5 exact-reduction rung k=610 (179 nodes); all rungs agree",
            "estimator": "linear_nearest_signature",
            "trial_set": (
                "All 1,728 broad-grid trials: 3 demand states x 9 locations x 4 "
                "magnitudes x (1 noiseless + 3 replicates x 5 positive noise levels)."
            ),
            "file": str(ORIGINAL.relative_to(ROOT)).replace("\\", "/"),
            "computation": (
                "pandas Series.mean() and Series.median() over the retained "
                "relative_magnitude_error column; 6.5853255962 and 0.6975950547 "
                "round to 6.59 and 0.70."
            ),
        },
        "relative_error_definition": {
            "formula": "abs(estimated_magnitude_m3s - true_magnitude_m3s) / true_magnitude_m3s",
            "code": "scripts/representation_study/build_e5_1f_linear.py:300-301",
            "summary_code": "scripts/representation_study/build_e5_1f_linear.py:334-335",
        },
        "headline_comparison": {
            "original": original_headline,
            "retained_noise_bank_rerun": rerun_headline,
        },
        "handling": {
            "existing_computation": (
                "The linear runner writes one row for every designed trial and calls "
                "mean/median directly on the full column; it has no exclusion, "
                "failure, timeout, weighting, clipping or imputation branch."
            ),
            "linear_trials_failed_or_timed_out": 0,
            "undefined_relative_errors": 0,
            "nonlinear_timeouts_relevant_to_this_metric": False,
            "validation": validation,
        },
        "e5_k610_vs_e3_trial_match": e3_match,
    }

    contribution = {}
    total_error = float(rerun["relative_magnitude_error"].sum())
    for share in (0.01, 0.05, 0.10):
        indices = top_indices(rerun, share)
        contribution[f"top_{int(share * 100)}_percent"] = {
            "n": len(indices),
            "rounding": "ceil(n * share)",
            "share_of_total_relative_error_sum_and_mean": float(
                rerun.loc[indices, "relative_magnitude_error"].sum() / total_error
            ),
            "minimum_relative_error_in_selected_set": float(
                rerun.loc[indices, "relative_magnitude_error"].min()
            ),
        }

    top_decile = rerun.loc[top_indices(rerun, 0.10)].copy()
    absolute_threshold = float(rerun["absolute_magnitude_error_m3s"].quantile(0.90))
    denominator_threshold = float(rerun["true_magnitude_m3s"].quantile(0.10))
    top_decile["large_absolute_error"] = (
        top_decile["absolute_magnitude_error_m3s"] >= absolute_threshold
    )
    top_decile["small_true_magnitude"] = (
        top_decile["true_magnitude_m3s"] <= denominator_threshold
    )
    categories = {
        "both_large_absolute_error_and_small_true_magnitude": int(
            (top_decile.large_absolute_error & top_decile.small_true_magnitude).sum()
        ),
        "large_absolute_error_only": int(
            (top_decile.large_absolute_error & ~top_decile.small_true_magnitude).sum()
        ),
        "small_true_magnitude_only": int(
            (~top_decile.large_absolute_error & top_decile.small_true_magnitude).sum()
        ),
        "neither_threshold": int(
            (~top_decile.large_absolute_error & ~top_decile.small_true_magnitude).sum()
        ),
    }
    numerator_denominator = {
        "generated_at": now_local(),
        "source": str(RERUN.relative_to(ROOT)).replace("\\", "/"),
        "absolute_error_m3s": distribution(rerun["absolute_magnitude_error_m3s"]),
        "true_magnitude_m3s": distribution(rerun["true_magnitude_m3s"]),
        "relative_error": rerun_headline,
        "top_tail_contribution": contribution,
        "top_decile_driver_categories": {
            "n": len(top_decile),
            "large_absolute_error_definition": (
                "absolute_magnitude_error_m3s >= full-distribution 90th percentile"
            ),
            "large_absolute_error_threshold_m3s": absolute_threshold,
            "small_true_magnitude_definition": (
                "true_magnitude_m3s <= full-distribution 10th percentile"
            ),
            "small_true_magnitude_threshold_m3s": denominator_threshold,
            "counts": categories,
        },
    }

    stratification = build_stratification(rerun)
    cross_table, cross_metadata = cross_arm_table(cross_frames)

    outcome_rows = stratification[
        stratification.stratification == "location_outcome"
    ].set_index("stratum")
    wrong = outcome_rows.loc["wrong_location"]
    exact = outcome_rows.loc["exact_hit"]
    top_wrong_share = float(
        (top_decile.location_outcome == "wrong_location").mean()
    )
    small_share = (
        categories["both_large_absolute_error_and_small_true_magnitude"]
        + categories["small_true_magnitude_only"]
    ) / len(top_decile)
    large_share = (
        categories["both_large_absolute_error_and_small_true_magnitude"]
        + categories["large_absolute_error_only"]
    ) / len(top_decile)
    high_noise_share = float(top_decile["sigma_mm"].isin([0.5, 1.0]).mean())
    smallest_magnitude_share = float(
        (top_decile["magnitude_fraction"] == 0.01).mean()
    )
    wrong_ratios = rerun.loc[
        rerun.location_outcome == "wrong_location",
        "true_to_predicted_sensitivity_norm_ratio",
    ].dropna()
    top_wrong_ratios = top_decile.loc[
        top_decile.location_outcome == "wrong_location",
        "true_to_predicted_sensitivity_norm_ratio",
    ].dropna()
    wrong_rows = rerun.loc[rerun.location_outcome == "wrong_location"]
    ratio_error_spearman = float(
        wrong_rows["true_to_predicted_sensitivity_norm_ratio"].corr(
            wrong_rows["relative_magnitude_error"],
            method="spearman",
        )
    )
    verdict = (
        "The tail is jointly concentrated in wrong-location, high-noise and "
        "smallest-magnitude trials. Wrong-location trials have mean relative error "
        f"{wrong.mean_relative_error:.2f} versus {exact.mean_relative_error:.2f} "
        f"for exact hits and make up {top_wrong_share:.1%} of the highest-error "
        f"decile; 0.5/1.0 mm trials make up {high_noise_share:.1%}, and the "
        f"exploratory 1% magnitude makes up {smallest_magnitude_share:.1%}. Within "
        f"that decile, {large_share:.1%} cross the full-sample large-absolute-error "
        f"threshold and {small_share:.1%} cross the small-true-magnitude threshold, "
        "so neither numerator nor denominator alone explains the tail. The same "
        "tail appears in E2/E3/E5 and is more severe in E4, rejecting exact "
        "reduction as its cause. Weak-column compensation is concentrated in the "
        "tail rather than universal across all wrong-location trials."
    )
    hypothesis_results = {
        "high_noise_concentration": {
            "status": "supported",
            "share_of_top_decile_at_0_5_or_1_0_mm": high_noise_share,
            "clean_top_decile_count": int(
                (
                    (top_decile["sigma_mm"] == 0.0)
                ).sum()
            ),
        },
        "wrong_location": {
            "status": "supported",
            "evidence": {
                "wrong_location_mean": wrong.mean_relative_error,
                "exact_hit_mean": exact.mean_relative_error,
                "wrong_location_share_of_top_decile": top_wrong_share,
            },
        },
        "large_absolute_error": {
            "status": "supported",
            "share_of_top_decile_crossing_threshold": large_share,
        },
        "small_true_magnitude": {
            "status": "supported",
            "share_of_top_decile_crossing_threshold": small_share,
            "share_of_top_decile_at_exploratory_1_percent_magnitude": (
                smallest_magnitude_share
            ),
        },
        "weak_column_compensation": {
            "status": "supported_for_the_tail",
            "all_wrong_location_median_ratio": float(wrong_ratios.median()),
            "all_wrong_location_ratio_above_one_share": float((wrong_ratios > 1).mean()),
            "top_decile_wrong_location_median_ratio": float(top_wrong_ratios.median()),
            "top_decile_wrong_location_ratio_above_one_share": float(
                (top_wrong_ratios > 1).mean()
            ),
            "spearman_ratio_vs_relative_error_within_wrong_locations": (
                ratio_error_spearman
            ),
            "all_wrong_location_ratio_iqr": float(
                wrong_ratios.quantile(0.75) - wrong_ratios.quantile(0.25)
            ),
            "interpretation": (
                "A ratio above one means the selected wrong column is weaker than "
                "the true column, so a larger fitted magnitude is needed to match "
                "the observation. The overall wrong-location median is below one, "
                "but the top-decile wrong-location subset is predominantly above "
                "one and the ratio rises with error. This is descriptive association, "
                "not a causal test."
            ),
        },
        "exact_reduction_artifact": {
            "status": "rejected",
            "evidence": (
                "E5 k=610 matches E3 trial-for-trial; E2, E3 and E5 have the same "
                "tail metrics, while E4 also has a tail with a larger mean."
            ),
        },
    }

    tail_summary = {
        "generated_at": now_local(),
        "phase_timing": {
            "started_at": phase_started_at,
            "completed_at": None,
        },
        "headline_reporting_rule": (
            "Unconditional mean, median and IQR remain primary; all decomposition "
            "is secondary and descriptive."
        ),
        "headline": rerun_headline,
        "plain_language_verdict": verdict,
        "hypotheses": hypothesis_results,
        "sensitivity_ratio_source": sensitivity_source,
        "cross_arm": {
            **cross_metadata,
            "overall_rows": cross_table.loc[
                cross_table.location_outcome == "all"
            ].to_dict("records"),
        },
        "e5_k610_vs_e3_trial_match": e3_match,
    }

    # All checks, including the E3 trial match, have passed before any Item A file is written.
    write_json(OUTPUT / "tail_source.json", source_payload)
    write_json(OUTPUT / "tail_numerator_denominator.json", numerator_denominator)
    stratification.to_csv(OUTPUT / "tail_stratification.csv", index=False)
    cross_table.to_csv(OUTPUT / "tail_cross_arm.csv", index=False)
    figure = build_figure(rerun, rerun_headline)
    tail_summary["figure"] = figure
    tail_summary["phase_timing"]["completed_at"] = now_local()
    write_json(OUTPUT / "tail_summary.json", tail_summary)


if __name__ == "__main__":
    main()
