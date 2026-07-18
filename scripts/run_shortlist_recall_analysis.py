"""Select shortlist size on calibration features and audit it on a held-out split."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from research_pipeline.shortlist_recall import (
    select_shortlist_k,
    shortlist_recall_summary,
    shortlist_recall_trials,
)

DEFAULT_BASE = Path("results/current/titahi_bay_gloaming_hill_n45_sensors12/stacked_reranker_expanded_fresh_holdout")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibration-features", type=Path, default=DEFAULT_BASE / "calibration_candidate_features.csv")
    parser.add_argument("--test-features", type=Path, default=DEFAULT_BASE / "test_candidate_features.csv")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_BASE / "shortlist_recall")
    parser.add_argument("--k-values", type=int, nargs="+", default=[5, 8, 10])
    parser.add_argument("--recall-target", type=float, default=0.95)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    calibration = pd.read_csv(args.calibration_features)
    test = pd.read_csv(args.test_features)
    calibration_seeds = set(calibration["seed"].to_numpy(dtype=int))
    test_seeds = set(test["seed"].to_numpy(dtype=int))
    if calibration_seeds.intersection(test_seeds):
        raise ValueError("Calibration and test feature seeds must be disjoint")

    calibration_trials = shortlist_recall_trials(calibration, args.k_values)
    calibration_summary = shortlist_recall_summary(calibration_trials)
    selected_k = select_shortlist_k(calibration_summary, recall_target=args.recall_target)
    test_trials = shortlist_recall_trials(test, args.k_values)
    test_summary = shortlist_recall_summary(test_trials)
    selected_test = test_summary.loc[test_summary["k"] == selected_k, :].iloc[0]

    output_dir = Path.cwd() / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    calibration_trials.to_csv(output_dir / "calibration_shortlist_trials.csv", index=False)
    calibration_summary.to_csv(output_dir / "calibration_shortlist_summary.csv", index=False)
    test_trials.to_csv(output_dir / "test_shortlist_trials.csv", index=False)
    test_summary.to_csv(output_dir / "test_shortlist_summary.csv", index=False)
    summary = {
        "selection_split": "calibration",
        "selected_k": selected_k,
        "recall_target": args.recall_target,
        "calibration_seeds": sorted(map(int, calibration_seeds)),
        "test_seeds": sorted(map(int, test_seeds)),
        "selected_k_test_all_true_shortlisted_rate": float(selected_test["all_true_shortlisted_rate"]),
        "selected_k_test_mean_candidate_fits": float(selected_test["mean_candidate_fits"]),
    }
    summary_json = json.dumps(summary, indent=2)
    (output_dir / "shortlist_recall_summary.json").write_text(summary_json, encoding="utf-8")
    print(summary_json)


if __name__ == "__main__":
    main()
