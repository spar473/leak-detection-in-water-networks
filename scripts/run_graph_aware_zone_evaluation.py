"""Calibrate graph-aware inspection zones and evaluate them on the fresh holdout."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import pandas as pd
from research_pipeline.adaptive_shortlist import AdaptiveShortlistPolicy, evaluate_adaptive_policy
from research_pipeline.common import load_network_data
from research_pipeline.graph_aware_zones import (
    GraphAwareZonePolicy,
    build_graph_zone_context,
    calibrate_graph_zone_policy,
    evaluate_graph_zone_policy,
    graph_zone_metric_summary,
)
from research_pipeline.stacked_reranker import add_sensitivity_correlation_feature
from run_stacked_reranker_benchmark import load_inference_sensitivity

DEFAULT_ROOT = Path("results/current/titahi_bay_gloaming_hill_n45_sensors12")
DEFAULT_DEVELOPMENT = DEFAULT_ROOT / "stacked_reranker_expanded_fresh_holdout"
DEFAULT_POLICY = DEFAULT_DEVELOPMENT / "adaptive_shortlist_development_v2/adaptive_shortlist_policy.joblib"
DEFAULT_CALIBRATION = DEFAULT_DEVELOPMENT / "calibration_candidate_features.csv"
DEFAULT_HOLDOUT = DEFAULT_ROOT / "adaptive_shortlist_confirmation_170xx"
DEFAULT_TEST = DEFAULT_HOLDOUT / "test_candidate_features.csv"
DEFAULT_OUTPUT = DEFAULT_HOLDOUT / "graph_aware_zone_evaluation"
DEFAULT_NETWORK = Path("data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adaptive-policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--network", type=Path, default=DEFAULT_NETWORK)
    parser.add_argument("--calibration-features", type=Path, default=DEFAULT_CALIBRATION)
    parser.add_argument("--test-features", type=Path, default=DEFAULT_TEST)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--coverage-target", type=float, default=0.95)
    parser.add_argument("--bootstrap-resamples", type=int, default=2_000)
    parser.add_argument("--max-graph-hops", type=int, default=2)
    return parser.parse_args()


def _condition_summary(zone_predictions: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame(
        zone_predictions.groupby(["noise_level", "true_leak_count"], as_index=False).agg(
            cases=("case_id", "size"),
            zone_coverage=("all_true_in_selected_zones", "mean"),
            any_truth_coverage=("any_true_in_selected_zones", "mean"),
            full_shortlist_coverage=("all_true_in_full_shortlist", "mean"),
            mean_selected_zones=("selected_zone_count", "mean"),
            mean_selected_nodes=("selected_node_count", "mean"),
            exact_support_rate=("exact_support_hit", "mean"),
            leak_count_accuracy=("leak_count_correct", "mean"),
        )
    ).sort_values(["noise_level", "true_leak_count"])


def main() -> None:
    args = parse_args()
    adaptive_policy = joblib.load(args.adaptive_policy)
    if not isinstance(adaptive_policy, AdaptiveShortlistPolicy):
        raise TypeError("--adaptive-policy does not contain an AdaptiveShortlistPolicy")

    output_dir = Path.cwd() / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)
    network_path = Path.cwd() / args.network
    network = load_network_data(network_path)
    sensitivity = load_inference_sensitivity(str(args.network), output_dir / "cache")
    context = build_graph_zone_context(network, sensitivity)

    calibration_candidates = add_sensitivity_correlation_feature(
        pd.read_csv(args.calibration_features),
        sensitivity,
    )
    test_candidates = add_sensitivity_correlation_feature(
        pd.read_csv(args.test_features),
        sensitivity,
    )
    calibration_predictions = evaluate_adaptive_policy(adaptive_policy, calibration_candidates)
    test_predictions = evaluate_adaptive_policy(adaptive_policy, test_candidates)

    calibration_seeds = set(calibration_predictions["seed"].to_numpy(dtype=int))
    holdout_seeds = set(test_predictions["seed"].to_numpy(dtype=int))
    if calibration_seeds.intersection(holdout_seeds):
        raise ValueError("Zone calibration and holdout seeds overlap")
    previously_inspected = {
        *range(10_001, 10_009),
        *range(11_001, 11_007),
        *range(15_001, 15_011),
        *range(16_001, 16_011),
    }
    if holdout_seeds.intersection(previously_inspected):
        raise ValueError("Zone holdout includes a training, calibration, or previously inspected seed")

    zone_policy = GraphAwareZonePolicy(
        max_zones=adaptive_policy.expanded_k,
        max_graph_hops=args.max_graph_hops,
    )
    calibration_curve = calibrate_graph_zone_policy(
        zone_policy,
        calibration_candidates,
        calibration_predictions,
        context,
        coverage_target=args.coverage_target,
        bootstrap_resamples=args.bootstrap_resamples,
        random_state=20_260_719,
        max_zone_options=[adaptive_policy.expanded_k],
        preserve_full_shortlist=True,
        target_mean_zone_size=2.0,
    )
    calibration_zone_predictions = evaluate_graph_zone_policy(
        zone_policy,
        calibration_candidates,
        calibration_predictions,
        context,
    )
    test_zone_predictions = evaluate_graph_zone_policy(
        zone_policy,
        test_candidates,
        test_predictions,
        context,
    )
    condition_summary = _condition_summary(test_zone_predictions)
    selected_calibration = calibration_curve.loc[calibration_curve["selected"], :].iloc[0]

    summary = {
        "status": "fresh_holdout_graph_aware_zone_evaluation",
        "interpretation": (
            "The zone layer groups physically near shortlist nodes with similar sensor signatures. "
            "It is an inspection aid, not a deterministic guarantee of exact leak location."
        ),
        "selection_rule": (
            "Preserve every node in the adaptive shortlist, then choose a grouping threshold whose "
            "mean zone size is closest to two nodes. Zones are prioritised but not pruned."
        ),
        "zone_calibration_seeds": sorted(map(int, calibration_seeds)),
        "holdout_seeds": sorted(map(int, holdout_seeds)),
        "coverage_target": float(args.coverage_target),
        "policy": {
            "affinity_threshold": zone_policy.affinity_threshold,
            "max_zones": zone_policy.max_zones,
            "max_graph_hops": zone_policy.max_graph_hops,
            "hydraulic_weight": zone_policy.hydraulic_weight,
            "topology_weight": zone_policy.topology_weight,
            "geographic_weight": zone_policy.geographic_weight,
        },
        "selected_calibration": {
            key: (int(value) if key in {"max_zones", "cases"} else float(value))
            for key, value in selected_calibration.items()
            if key != "selected"
        },
        "calibration": graph_zone_metric_summary(calibration_zone_predictions),
        "fresh_holdout": graph_zone_metric_summary(test_zone_predictions),
        "holdout_target_met": bool(
            test_zone_predictions["all_true_in_selected_zones"].mean() >= args.coverage_target
        ),
        "exact_node_accuracy_retained_for_reference": float(test_zone_predictions["exact_support_hit"].mean()),
        "leak_count_accuracy_retained_for_reference": float(test_zone_predictions["leak_count_correct"].mean()),
    }

    calibration_curve.to_csv(output_dir / "zone_calibration_curve.csv", index=False)
    calibration_zone_predictions.to_csv(output_dir / "zone_calibration_predictions.csv", index=False)
    test_zone_predictions.to_csv(output_dir / "zone_test_predictions.csv", index=False)
    condition_summary.to_csv(output_dir / "zone_condition_summary.csv", index=False)
    joblib.dump(zone_policy, output_dir / "graph_aware_zone_policy.joblib")
    summary_json = json.dumps(summary, indent=2)
    (output_dir / "graph_aware_zone_summary.json").write_text(summary_json, encoding="utf-8")
    print(summary_json)


if __name__ == "__main__":
    main()
