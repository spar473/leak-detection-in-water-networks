#!/usr/bin/env python3
"""Does the Phase 3 ``NN0`` gate survive the Phase 4/5 repairs?

Four changes were made to the nonlinear pathway while building the eight-cell
matrix, all of them validation-level rather than estimator-level:

1. a *relative* hydraulic acceptability criterion -- continuity residual as a
   fraction of total consumer demand -- because the production absolute criterion
   is larger than this network's entire throughput and detects nothing;
2. a re-fit from a neutral start for any fit that evaluated an unacceptable solve;
3. a bounded fallback minimiser for the boundary optima ``least_squares(trf)``
   cannot terminate at while ``gtol`` is disabled;
4. a ``HydraulicProbe`` that accepts a baseline on its residual rather than on
   MINPACK's pessimistic ``success`` flag.

None of them was supposed to move a Phase 3 number. Phase 5 measured the exposure
directly: Phase 3's persisted gate contains 4 fits out of 5808 whose solves fail
the relative criterion, all of them candidate node 36 fitted to *other* nodes'
observations, all ranked 7th or worse, none in a winning tie block, none on a
true-node fit. The prediction is therefore that every headline metric is
unchanged and only those four fits move.

This script re-runs the gate through :func:`run_nonlinear_estimator_validation.run_nn0`
-- the identical gate code, so the comparison is of the pathway and not of a
reimplementation -- and diffs it against the persisted Phase 3 tables.

**It writes to ``tables/phase3_addendum/`` and never touches the Phase 3 tables.**
Rewriting them is warranted only if a metric actually changes, which is a decision
for a human reading this output.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from benchmarks.run_nonlinear_estimator_validation import (  # noqa: E402
    build_probe,
    nn0_summary,
    run_nn0,
)
from research_pipeline import estimator_validation as ev  # noqa: E402
from research_pipeline import nonlinear_estimation as nle  # noqa: E402

DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"
DEFAULT_OUTPUT = ROOT / "results" / "workstreams" / "point_estimation_model_validation_v1"

#: Metrics whose values the addendum is asserting are unchanged. Listed
#: explicitly rather than diffing every column, so that adding a column to the
#: summary later cannot silently weaken the check.
HEADLINE_METRICS: tuple[str, ...] = (
    "raw_exact_accuracy",
    "degeneracy_aware_accuracy",
    "singleton_conditioned_accuracy",
    "structural_equivalent_conditioned_accuracy",
    "noise_equivalent_conditioned_accuracy",
    "separable_conditioned_accuracy",
    "median_true_node_rank",
    "true_node_in_tie_set_fraction",
    "tie_sets_union_of_classes_fraction",
    "magnitude_absolute_error_median",
    "magnitude_absolute_error_max",
    "magnitude_relative_error_median",
    "magnitude_relative_error_max",
)

#: Below this the two runs are the same number. The gate's magnitude errors live
#: at 1e-16 and its accuracies are exact rationals over 44 or 132 cases, so any
#: real change is many orders above this and nothing here is a judgement call.
METRIC_TOLERANCE: float = 1e-12


def compare_summaries(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Metric-by-metric diff of the two ``nn0_summary`` tables."""
    rows: list[dict] = []
    merged = old.merge(new, on="magnitude_fraction", suffixes=("_phase3", "_repaired"))
    for _, row in merged.iterrows():
        for metric in HEADLINE_METRICS:
            before = float(row[f"{metric}_phase3"])
            after = float(row[f"{metric}_repaired"])
            change = after - before
            rows.append(
                {
                    "magnitude_fraction": row["magnitude_fraction"],
                    "metric": metric,
                    "phase3": before,
                    "repaired": after,
                    "absolute_change": change,
                    "relative_change": change / before if before not in (0.0,) else np.nan,
                    "unchanged": bool(abs(change) <= METRIC_TOLERANCE),
                }
            )
    return pd.DataFrame(rows)


def compare_estimates(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Per-case diff, on the quantities the gate's conclusions rest on."""
    merged = old.merge(
        new, on=["magnitude_fraction", "true_node"], suffixes=("_phase3", "_repaired")
    )
    tie_same = (
        merged["tie_set_nodes_phase3"].astype(str).str.split(",").apply(sorted)
        == merged["tie_set_nodes_repaired"].astype(str).str.split(",").apply(sorted)
    )
    return pd.DataFrame(
        [
            {
                "n_cases": int(len(merged)),
                "predicted_node_identical": int((merged["predicted_node_phase3"] == merged["predicted_node_repaired"]).sum()),
                "exact_correct_identical": int((merged["exact_correct_phase3"] == merged["exact_correct_repaired"]).sum()),
                "degeneracy_aware_identical": int(
                    (merged["degeneracy_aware_correct_phase3"] == merged["degeneracy_aware_correct_repaired"]).sum()
                ),
                "tie_sets_identical": int(tie_same.sum()),
                "true_node_rank_identical": int(
                    (merged["true_node_rank_phase3"] == merged["true_node_rank_repaired"]).sum()
                ),
                "true_node_in_tie_set_identical": int(
                    (merged["true_node_in_tie_set_phase3"] == merged["true_node_in_tie_set_repaired"]).sum()
                ),
                "best_relative_residual_max_abs_change": float(
                    np.max(np.abs(merged["best_relative_residual_phase3"] - merged["best_relative_residual_repaired"]))
                ),
                "true_node_relative_residual_max_abs_change": float(
                    np.max(
                        np.abs(
                            merged["true_node_relative_residual_phase3"]
                            - merged["true_node_relative_residual_repaired"]
                        )
                    )
                ),
                "true_node_q_hat_max_abs_change": float(
                    np.max(np.abs(merged["true_node_q_hat_phase3"] - merged["true_node_q_hat_repaired"]))
                ),
                "margin_to_next_distinguishable_max_abs_change": float(
                    np.max(
                        np.abs(
                            merged["margin_to_next_distinguishable_phase3"]
                            - merged["margin_to_next_distinguishable_repaired"]
                        )
                    )
                ),
            }
        ]
    )


def compare_fits(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Which individual candidate fits moved, and were any of them load-bearing?

    A fit that moved but never entered a winning tie block and never ranked near
    the top cannot have changed an answer, and separating those from the rest is
    the difference between "four numbers changed" and "a conclusion changed".
    """
    merged = old.merge(
        new, on=["magnitude_fraction", "true_node", "candidate_node"], suffixes=("_phase3", "_repaired")
    )
    moved = merged[
        np.abs(merged["relative_residual_phase3"] - merged["relative_residual_repaired"])
        > METRIC_TOLERANCE
    ]
    return pd.DataFrame(
        [
            {
                "n_fits": int(len(merged)),
                "n_fits_moved": int(len(moved)),
                "moved_fraction": float(len(moved) / max(len(merged), 1)),
                "n_moved_on_a_true_node_fit": int(moved["is_true_node_phase3"].sum())
                if len(moved)
                else 0,
                "n_moved_inside_a_winning_tie_block": int((moved["tie_block_repaired"] == 0).sum())
                if len(moved)
                else 0,
                "best_rank_among_moved_phase3": int(moved["rank_phase3"].min()) if len(moved) else -1,
                "best_rank_among_moved_repaired": int(moved["rank_repaired"].min())
                if len(moved)
                else -1,
                "moved_nodes": ",".join(str(n) for n in sorted(moved["candidate_node"].unique()))
                if len(moved)
                else "",
                "max_relative_residual_improvement": float(
                    np.max(moved["relative_residual_phase3"] - moved["relative_residual_repaired"])
                )
                if len(moved)
                else 0.0,
            }
        ]
    )


def repair_activity(fits: pd.DataFrame, estimates: pd.DataFrame) -> pd.DataFrame:
    """How often each of the four repairs actually fired on this gate."""
    return pd.DataFrame(
        [
            {
                "n_fits": int(len(fits)),
                "n_inversions": int(len(estimates)),
                "relative_continuity_tolerance": nle.RELATIVE_CONTINUITY_TOLERANCE,
                "n_fits_failing_the_relative_criterion": int(
                    (fits["n_hydraulic_relative_failures"] > 0).sum()
                )
                if "n_hydraulic_relative_failures" in fits
                else -1,
                "n_refits_attempted": int(fits["refit_attempted"].sum())
                if "refit_attempted" in fits
                else -1,
                "n_refits_kept": int(fits["refit_answer_kept"].sum())
                if "refit_answer_kept" in fits
                else -1,
                "n_fits_using_the_bounded_fallback": int(fits["used_bounded_fallback"].sum())
                if "used_bounded_fallback" in fits
                else -1,
                "n_fits_still_unacceptable_after_the_refit": int(
                    (fits["n_hydraulic_relative_failures"] > 0).sum()
                )
                if "n_hydraulic_relative_failures" in fits
                else -1,
                "max_relative_continuity": float(fits["max_relative_continuity"].max())
                if "max_relative_continuity" in fits
                else np.nan,
                "n_absolute_criterion_failures": int(fits["n_hydraulic_residual_failures"].sum()),
                "n_flag_failures": int(fits["n_hydraulic_flag_failures"].sum()),
                "n_fits_at_upper_bound": int(fits["q_hat_at_upper_bound"].sum()),
            }
        ]
    )


def run(dataset: str, output_root: Path) -> Path:
    started = time.time()
    workstream = output_root / dataset
    phase3 = workstream / "tables" / "phase3"
    out = workstream / "tables" / "phase3_addendum"
    out.mkdir(parents=True, exist_ok=True)

    print("[1/4] rebuilding the context and probe at the validated tolerance ...", flush=True)
    context = ev.load_context(ROOT, dataset, root_tolerance=ev.VALIDATED_ROOT_TOLERANCE)
    probe = build_probe(context)
    taxonomy = pd.read_csv(workstream / "tables" / "phase2b" / "candidate_taxonomy.csv")

    print("[2/4] re-running the NN0 gate through the repaired pathway ...", flush=True)
    fits, estimates = run_nn0(context, probe, taxonomy)
    summary = nn0_summary(estimates, taxonomy)

    print("[3/4] diffing against the persisted Phase 3 tables ...", flush=True)
    old_summary = pd.read_csv(phase3 / "nn0_summary.csv")
    old_estimates = pd.read_csv(phase3 / "nn0_estimates.csv")
    old_fits = pd.read_csv(phase3 / "nn0_candidate_fits.csv.gz")

    metric_diff = compare_summaries(old_summary, summary)
    case_diff = compare_estimates(old_estimates, estimates)
    fit_diff = compare_fits(old_fits, fits)
    activity = repair_activity(fits, estimates)

    print("[4/4] writing the addendum tables ...", flush=True)
    summary.to_csv(out / "nn0_summary_repaired_pathway.csv", index=False)
    estimates.to_csv(out / "nn0_estimates_repaired_pathway.csv", index=False)
    fits.to_csv(out / "nn0_candidate_fits_repaired_pathway.csv.gz", index=False, compression="gzip")
    metric_diff.to_csv(out / "nn0_metric_comparison.csv", index=False)
    case_diff.to_csv(out / "nn0_case_comparison.csv", index=False)
    fit_diff.to_csv(out / "nn0_fit_comparison.csv", index=False)
    activity.to_csv(out / "repair_activity.csv", index=False)

    changed = metric_diff[~metric_diff["unchanged"]]
    manifest = {
        "study": "point_estimation_model_validation_v1 / phase_3_repair_regression",
        "dataset": dataset,
        "purpose": (
            "confirm the Phase 3 NN0 headline conclusions survive the Phase 4/5 repairs: the "
            "relative hydraulic acceptability criterion, the neutral-start refit, the bounded "
            "fallback for boundary optima, and the HydraulicProbe baseline acceptance repair"
        ),
        "phase3_tables_modified": False,
        "python": platform.python_version(),
        "n_headline_metrics_compared": int(len(metric_diff)),
        "n_headline_metrics_changed": int(len(changed)),
        "changed_metrics": changed.to_dict(orient="records"),
        "metric_tolerance": METRIC_TOLERANCE,
        "repair_activity": activity.to_dict(orient="records")[0],
        "case_comparison": case_diff.to_dict(orient="records")[0],
        "fit_comparison": fit_diff.to_dict(orient="records")[0],
        "runtime_seconds": round(time.time() - started, 1),
    }
    (workstream / "phase3_repair_regression_manifest.json").write_text(
        json.dumps(manifest, indent=1), encoding="utf-8"
    )

    pooled = summary[summary["magnitude_fraction"] == "pooled"].iloc[0]
    print(
        f"\n  pooled: raw={pooled['raw_exact_accuracy']:.4f} "
        f"degeneracy-aware={pooled['degeneracy_aware_accuracy']:.4f} "
        f"singleton={pooled['singleton_conditioned_accuracy']:.4f} "
        f"separable={pooled['separable_conditioned_accuracy']:.4f}"
    )
    print(f"  headline metrics changed: {len(changed)} of {len(metric_diff)}")
    if len(changed):
        print(changed.to_string(index=False))
    print(f"  fits moved: {int(fit_diff['n_fits_moved'].iloc[0])} of {int(fit_diff['n_fits'].iloc[0])}")
    print(f"  -> {out.relative_to(ROOT)}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    run(args.dataset, args.output_root)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
