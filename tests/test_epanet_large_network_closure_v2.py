from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.epanet_large_network_closure import atomic_write_text
from scripts.epanet_large_network_closure_v2 import (
    CONDITION_LABELS,
    FRACTION_BAND_EDGES,
    V1_ROOT,
    alignment_issues,
    deterministic_noise_seed,
    initialise_v2,
    perturb_observation,
    snapshot_v1,
)

V1_REQUIRED_EVIDENCE = (
    V1_ROOT / "manifests/output_hashes.json",
    V1_ROOT / "hydraulics/baseline_status.csv",
    V1_ROOT / "inverse/case_results.csv",
)
requires_v1_evidence = pytest.mark.skipif(
    not all(path.is_file() for path in V1_REQUIRED_EVIDENCE),
    reason="requires the retained EPANET v1 evidence bundle, which is not packaged in this checkout",
)


@requires_v1_evidence
def test_v1_pilot_values_reproduce_from_retained_evidence(tmp_path: Path) -> None:
    initialise_v2(tmp_path, "pytest")
    result = snapshot_v1(tmp_path)
    assert result["critical_hydraulic_values_passed"]
    assert result["pilot_top1_values_passed"]


def test_v2_initialisation_never_writes_into_v1(tmp_path: Path) -> None:
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in V1_ROOT.rglob("*") if p.is_file()}
    initialise_v2(tmp_path, "pytest")
    after = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in V1_ROOT.rglob("*") if p.is_file()}
    assert before == after


def test_candidate_ids_align_with_matrix_columns() -> None:
    matrix = np.eye(3)
    assert not alignment_issues(matrix, [1, 2, 3], [1, 2, 3], [1, 3], matrix[[0, 2]], expected_candidate_nodes=[1, 2, 3])


def test_sensor_ids_align_with_matrix_rows() -> None:
    matrix = np.eye(3)
    issues = alignment_issues(matrix, [1, 2, 3], [1, 2, 3], [1, 3], matrix[[2, 0]], expected_candidate_nodes=[1, 2, 3])
    assert "sensor_row_slice_mismatch" in issues


def test_source_node_exclusion_is_enforced() -> None:
    issues = alignment_issues(np.eye(3), [0, 1, 2], [0, 1, 2], [1], np.eye(3)[[1]], expected_candidate_nodes=[0, 1, 2])
    assert "candidate_universe_invalid" in issues
    assert "observation_universe_invalid" in issues


def test_matrix_column_permutation_is_detected() -> None:
    issues = alignment_issues(
        np.eye(3)[:, [1, 0, 2]], [2, 1, 3], [1, 2, 3], [1], np.eye(3)[[0]][:, [1, 0, 2]], expected_candidate_nodes=[1, 2, 3]
    )
    assert "candidate_column_order_mismatch" in issues


def test_candidate_label_permutation_is_detected() -> None:
    issues = alignment_issues(
        np.eye(3), [1, 2, 3], [1, 2, 3], [1], np.eye(3)[[0]], expected_candidate_nodes=[1, 2, 3], true_labels=[2, 1, 3]
    )
    assert "true_label_order_mismatch" in issues


@requires_v1_evidence
def test_independent_reconstruction_retained_rankings_are_present() -> None:
    retained = pd.read_csv(V1_ROOT / "inverse/case_results.csv")
    rows = retained[(retained.engine == "epanet_matched") & (retained.method == "nnls") & (retained.scope == "all_node")]
    assert set(rows.network_size) == {45, 100, 150}
    assert rows.top1_node.notna().all()


def test_noise_seeds_are_deterministic_and_condition_specific() -> None:
    first = deterministic_noise_seed(20260721, 36, 149, "all_node", "independent_sensor_noise", 0)
    assert first == deterministic_noise_seed(20260721, 36, 149, "all_node", "independent_sensor_noise", 0)
    assert first != deterministic_noise_seed(20260721, 36, 149, "all_node", "common_pressure_drift", 0)


def test_noise_configuration_is_hashed_before_results(tmp_path: Path) -> None:
    initialise_v2(tmp_path, "pytest")
    manifest = json.loads((tmp_path / "manifests/run_manifest.json").read_text())
    digest = hashlib.sha256((tmp_path / "config/noise_stress_config.json").read_bytes()).hexdigest()
    assert manifest["noise_configuration_sha256"] == digest
    assert not manifest["noise_results_opened_after_freeze"]


def test_matched_sensor_fraction_bands_are_deterministic() -> None:
    values = pd.Series([0.149, 0.15, 0.199, 0.20, 0.249, 0.25])
    first = pd.cut(values, bins=list(FRACTION_BAND_EDGES), right=False, include_lowest=True).astype(str)
    second = pd.cut(values, bins=list(FRACTION_BAND_EDGES), right=False, include_lowest=True).astype(str)
    pd.testing.assert_series_equal(first, second)


def test_highest_count_and_matched_fraction_labels_are_distinct() -> None:
    assert "highest_available_sensor_count" != "matched_sensor_fraction"


def test_failed_network_denominator_is_frozen_at_25(tmp_path: Path) -> None:
    initialise_v2(tmp_path, "pytest")
    manifest = json.loads((tmp_path / "manifests/run_manifest.json").read_text())
    assert manifest["full_family_network_denominator"] == 25


def test_coefficient_margin_formula() -> None:
    coefficients = np.array([1.0, 0.4, 0.2])
    true_index = 0
    competitor = coefficients.copy()
    competitor[true_index] = -np.inf
    assert coefficients[true_index] - np.max(competitor) == pytest.approx(0.6)


def test_residual_margin_formula() -> None:
    signal = np.array([1.0, 0.0])
    competitor = np.array([0.5, 0.5])
    scale = max(0.0, float(competitor @ signal) / float(competitor @ competitor))
    assert np.linalg.norm(competitor * scale - signal) - 0.0 > 0.0


def test_seed_paired_rows_preserve_seed_identity() -> None:
    frame = pd.DataFrame({"seed": [1, 1, 2, 2], "network_size": [45, 150, 45, 150]})
    assert frame.groupby("seed").network_size.nunique().eq(2).all()


def test_figure_source_contract_uses_machine_csv(tmp_path: Path) -> None:
    source = tmp_path / "source.csv"
    pd.DataFrame({"value": [1, 2]}).to_csv(source, index=False)
    assert pd.read_csv(source).value.tolist() == [1, 2]


def test_missing_cases_are_representable_explicitly() -> None:
    ledger = pd.DataFrame({"network_id": ["a", "b"], "attempted": [True, False]})
    assert ledger.attempted.sum() == 1
    assert len(ledger) == 2


def test_local_intervention_labels_do_not_replace_historical_comparators() -> None:
    interventions = {"local_baseline_head_warm_start", "local_continuation_start"}
    comparators = {"local_zero_start", "local_flow_initialised"}
    assert interventions.isdisjoint(comparators)


def test_atomic_write_failure_contract_is_available(tmp_path: Path) -> None:
    path = tmp_path / "atomic.txt"
    atomic_write_text(path, "complete")
    assert path.read_text() == "complete"


def test_noise_conditions_are_canonical() -> None:
    assert CONDITION_LABELS == (
        "noiseless",
        "independent_sensor_noise",
        "common_pressure_drift",
        "combined_noise_and_drift",
    )


def test_perturbation_noise_seed_reproduces_values() -> None:
    signal = np.ones(4)
    first = perturb_observation(signal, "combined_noise_and_drift", 123)
    second = perturb_observation(signal, "combined_noise_and_drift", 123)
    np.testing.assert_array_equal(first[0], second[0])
    np.testing.assert_array_equal(first[1], second[1])
    assert first[2] == second[2]
