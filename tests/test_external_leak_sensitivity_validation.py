from __future__ import annotations

import copy

import numpy as np

from scripts.validate_external_leak_sensitivity import (
    evaluate_full_matrix,
    evaluate_representative_case,
    normalised_response_metrics,
    select_representative_nodes,
)


def canonical_selection_data() -> dict:
    return {
        "metadata": {"source_node": 0},
        "nodes": [{"id": node} for node in range(7)],
        "edges": [
            {"source": 0, "target": 1},
            {"source": 1, "target": 2},
            {"source": 2, "target": 3},
            {"source": 3, "target": 4},
            {"source": 4, "target": 5},
            {"source": 5, "target": 6},
        ],
    }


def test_representative_selection_uses_first_lower_median_last() -> None:
    rows = [{"node_index": str(node)} for node in (6, 1, 5, 3, 2)]
    selected = select_representative_nodes(canonical_selection_data(), rows)
    assert [row["node_id"] for row in selected] == [1, 3, 6]
    assert [row["representative_role"] for row in selected] == ["near", "middle", "far"]


def test_response_metrics_are_zero_error_for_equal_vectors() -> None:
    values = np.asarray([1.0, 2.0, 3.0])
    metrics = normalised_response_metrics(values, values)
    assert metrics["normalised_mae"] == 0.0
    assert metrics["normalised_max_error"] == 0.0
    assert metrics["normalised_l1_error"] == 0.0
    assert metrics["cosine_similarity"] == 1.0


def representative_passing_metrics() -> dict[str, object]:
    return {
        "local_converged": True,
        "epanet_converged": True,
        "finite_results": True,
        "configured_leak_demand_abs_error_m3s": 0.0,
        "source_supply_increment_abs_error_m3s": 0.0,
        "local_max_continuity_abs_error_m3s": 0.0,
        "epanet_max_continuity_abs_error_m3s": 0.0,
        "head_response_normalised_mae": 0.005,
        "head_response_normalised_max_error": 0.01,
        "flow_response_normalised_l1_error": 0.005,
        "sensitivity_column_normalised_mae": 0.005,
        "sensitivity_column_normalised_max_error": 0.01,
        "sensitivity_column_cosine_similarity": 0.9999,
    }


def test_representative_gate_enforces_cosine_threshold() -> None:
    passed, checks = evaluate_representative_case(representative_passing_metrics())
    assert passed
    assert all(checks.values())
    metrics = copy.deepcopy(representative_passing_metrics())
    metrics["sensitivity_column_cosine_similarity"] = 0.9989
    passed, checks = evaluate_representative_case(metrics)
    assert not passed
    assert not checks["sensitivity_column_cosine"]


def full_passing_metrics() -> dict[str, object]:
    return {
        "all_local_converged": True,
        "all_epanet_converged": True,
        "finite_matrices": True,
        "relative_frobenius_error": 0.005,
        "normalised_max_entry_error": 0.01,
        "minimum_column_cosine_similarity": 0.9999,
        "maximum_column_normalised_mae": 0.005,
        "singular_value_relative_l2_error": 0.005,
        "saved_local_relative_frobenius_error": 1e-10,
    }


def test_full_gate_enforces_saved_cache_provenance() -> None:
    passed, checks = evaluate_full_matrix(full_passing_metrics())
    assert passed
    assert all(checks.values())
    metrics = copy.deepcopy(full_passing_metrics())
    metrics["saved_local_relative_frobenius_error"] = 1.01e-8
    passed, checks = evaluate_full_matrix(metrics)
    assert not passed
    assert not checks["saved_local_cache"]
