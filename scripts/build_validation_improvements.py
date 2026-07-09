#!/usr/bin/env python3
"""Build additional validation and uncertainty summaries.

This script reads existing next-phase outputs plus controlled regional
validation harness outputs. It adds bootstrap confidence intervals and a
controlled ambiguity-threshold policy table without changing hydraulic scope.
"""

from __future__ import annotations

import argparse
import math
import re
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "current"

CONTROLLED_DIR = RESULTS / "regional_refinement_validation" / "controlled_all_fixed"
FIXED_CASES = RESULTS / "engineering_metric_visual_summary" / "engineering_metric_per_case.csv"
AMBIGUITY_SWEEP = RESULTS / "ambiguity_threshold_sweep.csv"

CONTROLLED_COLUMNS = [
    "dataset",
    "node_count",
    "sensor_count",
    "measurement_mode",
    "model",
    "refinement_method",
    "top_k",
    "sample_count",
    "mean_graph_error_direct",
    "mean_graph_error_refined",
    "median_graph_error_direct",
    "median_graph_error_refined",
    "mean_delta_graph_error",
    "mean_delta_graph_error_ci_low",
    "mean_delta_graph_error_ci_high",
    "percent_improved",
    "percent_worsened",
    "direct_top3",
    "refined_top3",
    "top3_delta",
    "direct_top5",
    "refined_top5",
    "top5_delta",
    "mean_inspection_count_direct",
    "mean_inspection_count_refined",
    "mean_delta_inspection_count",
    "mean_delta_inspection_count_ci_low",
    "mean_delta_inspection_count_ci_high",
    "mean_residual_norm_direct",
    "mean_residual_norm_refined",
    "source_file",
    "notes",
]

CI_COLUMNS = [
    "evidence_table",
    "dataset",
    "dataset_role",
    "model",
    "measurement_mode",
    "metric",
    "estimate",
    "ci_low",
    "ci_high",
    "sample_count",
    "method",
    "source_file",
    "notes",
]

POLICY_COLUMNS = [
    "policy_name",
    "coverage_floor",
    "candidate_count_cap",
    "dataset",
    "model",
    "selected_threshold",
    "coverage_rate",
    "mean_candidate_count",
    "p90_candidate_count",
    "status",
    "notes",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--results-root", type=Path, default=RESULTS)
    parser.add_argument("--controlled-dir", type=Path, default=CONTROLLED_DIR)
    parser.add_argument("--output-dir", type=Path, default=RESULTS)
    parser.add_argument("--bootstrap-reps", type=int, default=2000)
    parser.add_argument("--seed", type=int, default=20260702)
    return parser.parse_args()


def rel(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(path)


def parse_counts(dataset: str) -> tuple[int | float, int | float]:
    match = re.search(r"n(?P<nodes>\d+)_sensors(?P<sensors>\d+)", str(dataset))
    if not match:
        return float("nan"), float("nan")
    return int(match.group("nodes")), int(match.group("sensors"))


def bootstrap_mean_ci(values: Iterable[float], reps: int, rng: np.random.Generator) -> tuple[float, float, float]:
    arr = np.asarray([value for value in values if np.isfinite(float(value))], dtype=float)
    if arr.size == 0:
        return float("nan"), float("nan"), float("nan")
    estimate = float(np.mean(arr))
    if arr.size == 1:
        return estimate, estimate, estimate
    samples = rng.choice(arr, size=(int(reps), arr.size), replace=True)
    means = np.mean(samples, axis=1)
    return estimate, float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def markdown_table(df: pd.DataFrame, columns: list[str], max_rows: int | None = None) -> str:
    if df.empty:
        return "_No rows._"
    view = df.loc[:, [col for col in columns if col in df.columns]].copy()
    if max_rows is not None:
        view = view.head(max_rows)
    lines = [
        "| " + " | ".join(view.columns) + " |",
        "| " + " | ".join("---" for _ in view.columns) + " |",
    ]
    for row in view.itertuples(index=False):
        cells = []
        for value in row:
            if isinstance(value, (float, np.floating)):
                if math.isnan(float(value)):
                    cells.append("")
                elif abs(float(value)) >= 100:
                    cells.append(f"{float(value):.1f}")
                else:
                    cells.append(f"{float(value):.3g}")
            else:
                cells.append(str(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_text(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def controlled_dataset_dirs(controlled_dir: Path) -> list[Path]:
    if not controlled_dir.exists():
        return []
    return sorted(path for path in controlled_dir.iterdir() if path.is_dir())


def build_controlled_regional_validation(
    controlled_dir: Path,
    output_dir: Path,
    reps: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for dataset_dir in controlled_dataset_dirs(controlled_dir):
        source = dataset_dir / "regional_refinement_rows.csv"
        if not source.exists():
            continue
        data = pd.read_csv(source)
        group_cols = ["dataset", "model", "measurement_mode", "refinement_method", "top_k"]
        for key, sub in data.groupby(group_cols, dropna=False):
            dataset_name = str(key[0]).replace("titahi_bay_gloaming_hill_", "")
            node_count, sensor_count = parse_counts(dataset_name)
            delta_graph = pd.to_numeric(sub["delta_graph_error"], errors="coerce").replace([np.inf, -np.inf], np.nan)
            delta_inspection = pd.to_numeric(sub["delta_inspection_count"], errors="coerce").replace([np.inf, -np.inf], np.nan)
            delta_est, delta_low, delta_high = bootstrap_mean_ci(delta_graph, reps, rng)
            inspection_est, inspection_low, inspection_high = bootstrap_mean_ci(delta_inspection, reps, rng)
            status_counts = sub["status"].value_counts()
            total = max(1, len(sub))
            row = {
                "dataset": dataset_name,
                "node_count": node_count,
                "sensor_count": sensor_count,
                "measurement_mode": key[2],
                "model": key[1],
                "refinement_method": key[3],
                "top_k": int(key[4]),
                "sample_count": int(len(sub)),
                "mean_graph_error_direct": float(pd.to_numeric(sub["direct_graph_error"], errors="coerce").mean()),
                "mean_graph_error_refined": float(pd.to_numeric(sub["refined_graph_error"], errors="coerce").mean()),
                "median_graph_error_direct": float(pd.to_numeric(sub["direct_graph_error"], errors="coerce").median()),
                "median_graph_error_refined": float(pd.to_numeric(sub["refined_graph_error"], errors="coerce").median()),
                "mean_delta_graph_error": delta_est,
                "mean_delta_graph_error_ci_low": delta_low,
                "mean_delta_graph_error_ci_high": delta_high,
                "percent_improved": float(100.0 * status_counts.get("improved", 0) / total),
                "percent_worsened": float(100.0 * status_counts.get("worsened", 0) / total),
                "direct_top3": float(pd.to_numeric(sub["direct_top3"], errors="coerce").mean()),
                "refined_top3": float(pd.to_numeric(sub["refined_top3"], errors="coerce").mean()),
                "top3_delta": float(pd.to_numeric(sub["refined_top3"], errors="coerce").mean() - pd.to_numeric(sub["direct_top3"], errors="coerce").mean()),
                "direct_top5": float(pd.to_numeric(sub["direct_top5"], errors="coerce").mean()),
                "refined_top5": float(pd.to_numeric(sub["refined_top5"], errors="coerce").mean()),
                "top5_delta": float(pd.to_numeric(sub["refined_top5"], errors="coerce").mean() - pd.to_numeric(sub["direct_top5"], errors="coerce").mean()),
                "mean_inspection_count_direct": float(pd.to_numeric(sub["direct_inspection_count"], errors="coerce").mean()),
                "mean_inspection_count_refined": float(pd.to_numeric(sub["refined_inspection_count"], errors="coerce").mean()),
                "mean_delta_inspection_count": inspection_est,
                "mean_delta_inspection_count_ci_low": inspection_low,
                "mean_delta_inspection_count_ci_high": inspection_high,
                "mean_residual_norm_direct": float(pd.to_numeric(sub["direct_residual_norm"], errors="coerce").mean()),
                "mean_residual_norm_refined": float(pd.to_numeric(sub["refined_residual_norm"], errors="coerce").mean()),
                "source_file": rel(source),
                "notes": "Controlled same-sample harness; scenario_noisy only; identical models/methods/top-k policy across fixed datasets.",
            }
            rows.append(row)

    out = pd.DataFrame(rows, columns=CONTROLLED_COLUMNS).sort_values(
        ["dataset", "model", "refinement_method", "top_k"],
        kind="stable",
    )
    csv_path = output_dir / "controlled_regional_refinement_validation.csv"
    md_path = output_dir / "controlled_regional_refinement_validation.md"
    out.to_csv(csv_path, index=False)

    improved = int((out["mean_delta_graph_error"] < 0).sum()) if not out.empty else 0
    worsened = int((out["mean_delta_graph_error"] > 0).sum()) if not out.empty else 0
    equal = int((out["mean_delta_graph_error"] == 0).sum()) if not out.empty else 0
    best = (
        out.sort_values(["dataset", "model", "mean_delta_graph_error", "top5_delta"], ascending=[True, True, True, False])
        .groupby(["dataset", "model"], as_index=False)
        .first()
        if not out.empty
        else out
    )
    lines = [
        "# Controlled Regional Refinement Validation",
        "",
        f"CSV: `{rel(csv_path)}`.",
        "",
        "This table is a stricter validation layer than the broad effective-network consolidation. It uses one harness and one policy across the three fixed datasets: `scenario_noisy`, models `ridge`, `nnls`, `positive_ridge`, methods `effective_network` and `regional_v2`, top-k values `3` and `5`, seed `42`, and all 25 test samples.",
        "",
        f"- Rows: `{len(out)}`.",
        f"- Mean graph-error delta improved: `{improved}` rows.",
        f"- Mean graph-error delta worsened: `{worsened}` rows.",
        f"- Mean graph-error delta unchanged: `{equal}` rows.",
        "",
        "Negative delta means the refined prediction has lower mean graph error than the direct baseline.",
        "",
        "## Best Row Per Dataset And Model",
        "",
        markdown_table(
            best,
            [
                "dataset",
                "model",
                "refinement_method",
                "top_k",
                "mean_delta_graph_error",
                "mean_delta_graph_error_ci_low",
                "mean_delta_graph_error_ci_high",
                "top3_delta",
                "top5_delta",
                "mean_delta_inspection_count",
            ],
        ),
        "",
        "## Interpretation",
        "",
        "The controlled run supports a mixed claim. Regional refinement is strongly helpful for `n60_sensors12` with NNLS, but it is not uniformly beneficial across models, datasets, and top-k choices. The final report should present regional refinement as promising and configuration-dependent.",
    ]
    write_text(md_path, lines)
    return out


def add_ci_row(
    rows: list[dict[str, object]],
    *,
    evidence_table: str,
    dataset: str,
    dataset_role: str,
    model: str,
    measurement_mode: str,
    metric: str,
    values: Iterable[float],
    method: str,
    source_file: Path,
    notes: str,
    reps: int,
    rng: np.random.Generator,
) -> None:
    numeric_values = pd.to_numeric(pd.Series(list(values)), errors="coerce").replace([np.inf, -np.inf], np.nan)
    estimate, low, high = bootstrap_mean_ci(numeric_values.dropna(), reps, rng)
    sample_count = int(numeric_values.dropna().shape[0])
    rows.append(
        {
            "evidence_table": evidence_table,
            "dataset": dataset,
            "dataset_role": dataset_role,
            "model": model,
            "measurement_mode": measurement_mode,
            "metric": metric,
            "estimate": estimate,
            "ci_low": low,
            "ci_high": high,
            "sample_count": sample_count,
            "method": method,
            "source_file": rel(source_file),
            "notes": notes,
        }
    )


def build_validation_confidence_intervals(
    output_dir: Path,
    controlled: pd.DataFrame,
    reps: int,
    rng: np.random.Generator,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    if FIXED_CASES.exists():
        cases = pd.read_csv(FIXED_CASES)
        for (dataset, model), sub in cases.groupby(["dataset", "method"], dropna=False):
            add_ci_row(
                rows,
                evidence_table="fixed_baseline_solver",
                dataset=str(dataset),
                dataset_role="fixed-baseline",
                model=str(model),
                measurement_mode="mixed_full_experiment_noise_0_and_0.01",
                metric="mean_graph_error",
                values=pd.to_numeric(sub["mean_graph_distance"], errors="coerce"),
                method="bootstrap_mean_95ci",
                source_file=FIXED_CASES,
                notes="Full-experiment fixed-baseline per-case rows; noise levels 0.0 and 0.01 are mixed by design.",
                reps=reps,
                rng=rng,
            )
            for metric, column in [
                ("top3_hit_rate", "top_3_accuracy"),
                ("top5_hit_rate", "top_5_accuracy"),
                ("mean_residual_norm", "residual_norm"),
            ]:
                add_ci_row(
                    rows,
                    evidence_table="fixed_baseline_solver",
                    dataset=str(dataset),
                    dataset_role="fixed-baseline",
                    model=str(model),
                    measurement_mode="mixed_full_experiment_noise_0_and_0.01",
                    metric=metric,
                    values=pd.to_numeric(sub[column], errors="coerce"),
                    method="bootstrap_mean_95ci",
                    source_file=FIXED_CASES,
                    notes="Full-experiment fixed-baseline per-case rows; noise levels 0.0 and 0.01 are mixed by design.",
                    reps=reps,
                    rng=rng,
                )

    if not controlled.empty:
        source = output_dir / "controlled_regional_refinement_validation.csv"
        for row in controlled.itertuples(index=False):
            for metric, estimate, low, high in [
                (
                    "delta_graph_error",
                    row.mean_delta_graph_error,
                    row.mean_delta_graph_error_ci_low,
                    row.mean_delta_graph_error_ci_high,
                ),
                (
                    "delta_inspection_count",
                    row.mean_delta_inspection_count,
                    row.mean_delta_inspection_count_ci_low,
                    row.mean_delta_inspection_count_ci_high,
                ),
            ]:
                rows.append(
                    {
                        "evidence_table": "controlled_regional_refinement",
                        "dataset": row.dataset,
                        "dataset_role": "fixed-baseline",
                        "model": row.model,
                        "measurement_mode": row.measurement_mode,
                        "metric": f"{metric}:{row.refinement_method}:top_k={int(row.top_k)}",
                        "estimate": float(estimate),
                        "ci_low": float(low),
                        "ci_high": float(high),
                        "sample_count": int(row.sample_count),
                        "method": "bootstrap_mean_95ci",
                        "source_file": rel(source),
                        "notes": "Controlled regional validation delta; negative graph-error delta is better.",
                    }
                )

    out = pd.DataFrame(rows, columns=CI_COLUMNS)
    csv_path = output_dir / "validation_confidence_intervals.csv"
    md_path = output_dir / "validation_confidence_intervals.md"
    out.to_csv(csv_path, index=False)

    fixed = out[out["evidence_table"] == "fixed_baseline_solver"]
    regional = out[out["evidence_table"] == "controlled_regional_refinement"]
    lines = [
        "# Validation Confidence Intervals",
        "",
        f"CSV: `{rel(csv_path)}`.",
        "",
        "Intervals are non-parametric bootstrap 95% intervals over available per-case rows. They are uncertainty summaries for synthetic experiments, not field-validation intervals.",
        "",
        "## Fixed-Baseline Mean Graph Error",
        "",
        markdown_table(
            fixed[fixed["metric"] == "mean_graph_error"].sort_values(["dataset", "estimate"]),
            ["dataset", "model", "estimate", "ci_low", "ci_high", "sample_count"],
        ),
        "",
        "## Controlled Regional Delta Graph Error",
        "",
        markdown_table(
            regional[regional["metric"].str.startswith("delta_graph_error", na=False)].sort_values(["dataset", "model", "estimate"]),
            ["dataset", "model", "metric", "estimate", "ci_low", "ci_high", "sample_count"],
            max_rows=36,
        ),
    ]
    write_text(md_path, lines)
    return out


def build_ambiguity_threshold_policy(output_dir: Path) -> pd.DataFrame:
    if not AMBIGUITY_SWEEP.exists():
        out = pd.DataFrame(columns=POLICY_COLUMNS)
        out.to_csv(output_dir / "ambiguity_threshold_policy.csv", index=False)
        return out
    sweep = pd.read_csv(AMBIGUITY_SWEEP)
    rows: list[dict[str, object]] = []
    policy_specs = [
        ("compact_min80", 0.80, 10.0),
        ("moderate_min80", 0.80, 15.0),
        ("wide_min80", 0.80, 25.0),
        ("moderate_min90", 0.90, 15.0),
        ("wide_min90", 0.90, 25.0),
    ]
    for policy_name, coverage_floor, candidate_cap in policy_specs:
        eligible_all = []
        for (dataset, model), sub in sweep.groupby(["dataset", "model"], dropna=False):
            eligible = sub[
                (pd.to_numeric(sub["coverage_rate"], errors="coerce") >= coverage_floor)
                & (pd.to_numeric(sub["mean_candidate_count"], errors="coerce") <= candidate_cap)
            ].sort_values(["mean_candidate_count", "threshold"], ascending=[True, True])
            if eligible.empty:
                rows.append(
                    {
                        "policy_name": policy_name,
                        "coverage_floor": coverage_floor,
                        "candidate_count_cap": candidate_cap,
                        "dataset": dataset,
                        "model": model,
                        "selected_threshold": np.nan,
                        "coverage_rate": np.nan,
                        "mean_candidate_count": np.nan,
                        "p90_candidate_count": np.nan,
                        "status": "no_dataset_model_threshold",
                        "notes": "No threshold meets this coverage/count policy for this dataset/model.",
                    }
                )
                continue
            selected = eligible.iloc[0]
            eligible_all.append((str(dataset), str(model), float(selected["threshold"])))
            rows.append(
                {
                    "policy_name": policy_name,
                    "coverage_floor": coverage_floor,
                    "candidate_count_cap": candidate_cap,
                    "dataset": dataset,
                    "model": model,
                    "selected_threshold": float(selected["threshold"]),
                    "coverage_rate": float(selected["coverage_rate"]),
                    "mean_candidate_count": float(selected["mean_candidate_count"]),
                    "p90_candidate_count": float(selected["p90_candidate_count"]),
                    "status": "dataset_model_threshold_available",
                    "notes": "Dataset/model-specific threshold only; not a global default.",
                }
            )
        all_pairs = sweep[["dataset", "model"]].drop_duplicates().shape[0]
        global_status = "global_policy_available" if len(eligible_all) == all_pairs and all_pairs > 0 else "no_global_policy"
        rows.append(
            {
                "policy_name": policy_name,
                "coverage_floor": coverage_floor,
                "candidate_count_cap": candidate_cap,
                "dataset": "all_fixed",
                "model": "all_models",
                "selected_threshold": np.nan,
                "coverage_rate": np.nan,
                "mean_candidate_count": np.nan,
                "p90_candidate_count": np.nan,
                "status": global_status,
                "notes": (
                    "All dataset/model pairs have a qualifying threshold." if global_status == "global_policy_available"
                    else "No single policy produced qualifying thresholds for every dataset/model pair."
                ),
            }
        )

    out = pd.DataFrame(rows, columns=POLICY_COLUMNS)
    csv_path = output_dir / "ambiguity_threshold_policy.csv"
    md_path = output_dir / "ambiguity_threshold_policy.md"
    out.to_csv(csv_path, index=False)

    available = out[out["status"] == "dataset_model_threshold_available"].copy()
    global_rows = out[out["dataset"] == "all_fixed"]
    lines = [
        "# Ambiguity Threshold Policy",
        "",
        f"CSV: `{rel(csv_path)}`.",
        "",
        "This table applies explicit policy screens to the threshold sweep. A threshold qualifies only if it meets both the coverage floor and mean candidate-count cap for that dataset/model pair.",
        "",
        "## Policy Screens",
        "",
        markdown_table(
            out[["policy_name", "coverage_floor", "candidate_count_cap"]].drop_duplicates(),
            ["policy_name", "coverage_floor", "candidate_count_cap"],
        ),
        "",
        "## Available Dataset/Model-Specific Thresholds",
        "",
        markdown_table(
            available.sort_values(["policy_name", "dataset", "model"]),
            ["policy_name", "dataset", "model", "selected_threshold", "coverage_rate", "mean_candidate_count", "p90_candidate_count"],
            max_rows=40,
        ),
        "",
        "## Global Default Check",
        "",
        markdown_table(global_rows, ["policy_name", "status", "notes"]),
        "",
        "## Recommendation",
        "",
        "No global default threshold is recommended from the current evidence. The policy can support dataset/model-specific threshold choices, but final threshold selection should remain a supervisor/design decision because coverage and inspection burden trade off sharply.",
    ]
    write_text(md_path, lines)
    return out


def main() -> int:
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(args.seed)
    controlled = build_controlled_regional_validation(args.controlled_dir, args.output_dir, args.bootstrap_reps, rng)
    ci = build_validation_confidence_intervals(args.output_dir, controlled, args.bootstrap_reps, rng)
    policy = build_ambiguity_threshold_policy(args.output_dir)
    print(f"Wrote {len(controlled)} controlled regional validation rows to {args.output_dir / 'controlled_regional_refinement_validation.csv'}")
    print(f"Wrote {len(ci)} confidence interval rows to {args.output_dir / 'validation_confidence_intervals.csv'}")
    print(f"Wrote {len(policy)} ambiguity policy rows to {args.output_dir / 'ambiguity_threshold_policy.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
