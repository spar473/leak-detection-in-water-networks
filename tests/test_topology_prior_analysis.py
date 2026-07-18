from __future__ import annotations

import numpy as np
import pandas as pd

from scripts.analyse_verified_topology_prior_replication import (
    INDEX,
    METRICS,
    effect_summary,
    mechanism_analysis,
    paired_effects,
)
from scripts.run_topology_prior_sensitivity_robustness import vector_correlation


def result_row(method: str, seed: int, distance: float) -> dict[str, object]:
    row: dict[str, object] = {
        "dataset_id": f"seed-{seed}",
        "seed": seed,
        "network_size": 60,
        "sensor_count": 12,
        "space": "candidate",
        "leak_view": "two_leak",
        "measurement_mode": "scenario_noisy",
        "scenario_index": 0,
        "parent_scenario_index": 0,
        "component_index": -1,
        "method": method,
        "validity_pass": True,
        "validity_failure_reason": "",
        "lambda": 0.0,
        "gamma": 0.0,
    }
    for metric, (direction, _) in METRICS.items():
        row[metric] = distance if direction == "lower" else 1.0 - distance / 10.0
    return row


def test_paired_effects_are_positive_when_graph_is_better() -> None:
    rows = [result_row("graph_positive_ridge", 1, 1.0)]
    rows += [result_row(method, 1, 2.0) for method in ("positive_ridge", "nnls", "ridge")]
    pairs = paired_effects(pd.DataFrame(rows))
    assert len(pairs) == 3
    assert pairs.pair_valid.all()
    assert np.allclose(pairs.effect_mean_matched_graph_distance, 1.0)
    assert np.allclose(pairs.effect_top_5_complete_support, 0.1)


def test_effect_summary_equal_weights_five_seed_clusters() -> None:
    rows = []
    for seed in range(5):
        rows.append(result_row("graph_positive_ridge", seed, 1.0))
        rows.extend(
            result_row(method, seed, 1.3)
            for method in ("positive_ridge", "nnls", "ridge")
        )
    summary = effect_summary(paired_effects(pd.DataFrame(rows)))
    row = summary[
        summary.comparator.eq("positive_ridge")
        & summary.metric.eq("mean_matched_graph_distance")
    ].iloc[0]
    assert row.independent_seed_count == 5
    assert np.isclose(row.equal_weight_seed_mean_effect, 0.3)
    assert np.isclose(row.descriptive_seed_cluster_bootstrap_95_low, 0.3)
    assert bool(row.practical_threshold_met)


def test_frozen_oversmoothing_event_requires_all_spread_conditions() -> None:
    identity = {
        key: value
        for key, value in result_row("graph_positive_ridge", 1, 1.0).items()
        if key in INDEX
    }
    graph = {
        **identity,
        "method": "graph_positive_ridge",
        "validity_pass": True,
        "mean_matched_graph_distance": 1.0,
        "mass_at_true_nodes": 0.4,
        "effective_support_size": 12.0,
        "false_positive_mass": 2.0,
        "top_5_complete_support": 0.0,
        "inspection_nodes_to_all_true": 4.0,
        "exact_support_recovery": 0.0,
        "fraction_mass_outside_2_hops": 0.2,
    }
    positive = {
        **identity,
        "method": "positive_ridge",
        "validity_pass": True,
        "mean_matched_graph_distance": 2.0,
        "mass_at_true_nodes": 0.8,
        "effective_support_size": 10.0,
        "false_positive_mass": 1.0,
        "top_5_complete_support": 1.0,
        "inspection_nodes_to_all_true": 3.0,
        "exact_support_recovery": 1.0,
        "fraction_mass_outside_2_hops": 0.1,
    }
    cases, summary = mechanism_analysis(pd.DataFrame([graph, positive]))
    assert bool(cases.iloc[0].oversmoothing_event)
    assert summary.iloc[0].oversmoothing_events == 1


def test_vector_correlation_handles_constant_and_reversed_columns() -> None:
    assert vector_correlation(np.ones(3), np.ones(3)) == 1.0
    assert np.isclose(
        vector_correlation(np.array([1.0, 2.0, 3.0]), np.array([3.0, 2.0, 1.0])),
        -1.0,
    )
