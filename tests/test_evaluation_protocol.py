from pathlib import Path

import numpy as np
import pandas as pd

from scripts.build_evaluation_protocol import (
    CANDIDATE_COLUMNS,
    HYDRAULIC_COLUMNS,
    PARAMETER_SELECTION_COLUMNS,
    bootstrap_ci,
    classify_hydraulic_failure,
    deterministic_group_split,
    evaluation_candidate_set,
    parameter_choice,
    per_sample_candidate_metrics,
    select_candidate_rule,
    validate_split_manifest,
)
from scripts.build_methodology_deep_dive import discover_cases

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "results/next_phase/evaluation_protocol_20260711"


def test_manifest_paths_rebase_to_the_current_project_copy(tmp_path: Path) -> None:
    data_root = tmp_path / "data"
    results_root = tmp_path / "results"
    dataset = "titahi_bay_gloaming_hill_n45_sensors6"
    local_data = data_root / dataset
    local_results = results_root / dataset
    local_data.mkdir(parents=True)
    local_results.mkdir(parents=True)
    pd.DataFrame(
        [
            {
                "dataset": dataset,
                "data_dir": "/different/machine/data/current/case",
                "results_dir": "/different/machine/results/current/case",
            }
        ]
    ).to_csv(results_root / "scenario_grid_manifest.csv", index=False)
    cases = discover_cases(data_root, results_root)
    assert len(cases) == 1
    assert cases[0].data_dir == local_data
    assert cases[0].results_dir == local_results


def _parameter_rows() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "evaluation_role": "calibration_selection",
                "mean_graph_distance": 1.0,
                "within_2_hop_success": 0.8,
                "top_5_complete_support": 0.8,
                "mean_candidate_burden": 5.0,
                "p90_candidate_burden": 7.0,
                "residual_norm": 0.2,
                "parameter_order": 0,
                "lambda": 0.1,
            },
            {
                "evaluation_role": "calibration_selection",
                "mean_graph_distance": 1.0,
                "within_2_hop_success": 0.8,
                "top_5_complete_support": 0.8,
                "mean_candidate_burden": 5.0,
                "p90_candidate_burden": 7.0,
                "residual_norm": 0.1,
                "parameter_order": 1,
                "lambda": 1.0,
            },
            {
                "evaluation_role": "test_evaluation",
                "mean_graph_distance": 0.0,
                "within_2_hop_success": 1.0,
                "top_5_complete_support": 1.0,
                "mean_candidate_burden": 1.0,
                "p90_candidate_burden": 1.0,
                "residual_norm": 0.0,
                "parameter_order": 99,
                "lambda": 99.0,
            },
        ]
    )


def test_grouped_split_is_deterministic_and_nonempty() -> None:
    groups = [f"scenario:{index}" for index in range(25)]
    first = deterministic_group_split(groups, 20260711)
    second = deterministic_group_split(list(reversed(groups)), 20260711)
    assert first == second
    assert set(first.values()) == {"calibration", "test"}


def test_split_manifest_rejects_calibration_test_overlap() -> None:
    frame = pd.DataFrame(
        [
            {"dataset": "d", "sample_id": "a", "scenario_id": "s", "assigned_role": "calibration", "grouping_unit": "d:s"},
            {"dataset": "d", "sample_id": "b", "scenario_id": "s", "assigned_role": "test", "grouping_unit": "d:s"},
        ]
    )
    try:
        validate_split_manifest(frame)
    except ValueError as error:
        assert "overlap" in str(error)
    else:
        raise AssertionError("Expected calibration/test overlap to fail validation")


def test_parameter_selection_excludes_test_and_ties_by_parameter_order() -> None:
    rows = _parameter_rows()
    selected = parameter_choice(rows, "graph_primary")
    assert selected is not None
    assert selected["lambda"] == 0.1
    mutated = rows.copy()
    mutated.loc[mutated["evaluation_role"] == "test_evaluation", "mean_graph_distance"] = -1000.0
    selected_after_test_change = parameter_choice(mutated, "graph_primary")
    assert selected_after_test_change is not None
    assert selected_after_test_change["lambda"] == 0.1


def test_candidate_coverage_and_burden_metrics() -> None:
    truth = np.asarray([[0.0, 1.0, 1.0, 0.0]])
    prediction = np.asarray([[0.1, 0.9, 0.8, 0.0]])
    graph = np.asarray(
        [
            [0, 1, 2, 3],
            [1, 0, 1, 2],
            [2, 1, 0, 1],
            [3, 2, 1, 0],
        ],
        dtype=float,
    )
    corr = np.eye(4)
    metrics = per_sample_candidate_metrics(truth, prediction, graph, corr, "topk", 2)
    assert metrics.loc[0, "complete_support"] == 1.0
    assert metrics.loc[0, "any_hit"] == 1.0
    assert metrics.loc[0, "candidate_count"] == 2.0
    assert metrics.loc[0, "top_candidate_graph_error"] == 0.0
    source_dominant_scores = np.asarray([100.0, 0.9, 0.8, 0.0])
    assert 0 not in evaluation_candidate_set(source_dominant_scores, "topk", 2, corr)


def test_candidate_target_not_achieved_does_not_choose_nearest() -> None:
    rows = pd.DataFrame(
        [
            {
                "complete_support_coverage": 0.79,
                "p90_candidate_count": 4.0,
                "mean_candidate_count": 3.0,
                "top_candidate_graph_error": 1.0,
                "rule_order": 0,
                "parameter_order": 0,
            }
        ]
    )
    selected, status = select_candidate_rule(rows, 0.80)
    assert selected is None
    assert status == "target_not_achieved"


def test_candidate_selection_excludes_test_rows() -> None:
    rows = pd.DataFrame(
        [
            {
                "evaluation_role": "calibration_selection",
                "complete_support_coverage": 0.8,
                "p90_candidate_count": 5.0,
                "mean_candidate_count": 4.0,
                "top_candidate_graph_error": 1.0,
                "rule_order": 0,
                "parameter_order": 0,
                "rule_parameter": 5.0,
            },
            {
                "evaluation_role": "test_evaluation",
                "complete_support_coverage": 1.0,
                "p90_candidate_count": 1.0,
                "mean_candidate_count": 1.0,
                "top_candidate_graph_error": 0.0,
                "rule_order": 1,
                "parameter_order": 1,
                "rule_parameter": 1.0,
            },
        ]
    )
    selected, status = select_candidate_rule(rows, 0.8)
    assert status == "target_achieved"
    assert selected is not None
    assert selected["rule_parameter"] == 5.0


def test_bootstrap_confidence_interval_is_reproducible() -> None:
    values = [0.0, 1.0, 1.0, 0.0, 1.0]
    assert bootstrap_ci(values, 17, 200) == bootstrap_ci(values, 17, 200)


def test_hydraulic_failure_classification_prioritises_saved_mechanism() -> None:
    assert classify_hydraulic_failure("ok", "", 0.0, 0.0, True, True, True) == "success"
    assert (
        classify_hydraulic_failure(
            "hydraulic_failed",
            "The iteration is not making good progress",
            1e-5,
            1e-2,
            True,
            True,
            True,
        )
        == "optimizer_stagnation"
    )
    assert classify_hydraulic_failure("hydraulic_failed", "", np.nan, np.nan, True, True, False) == "nonfinite_state"


def test_consolidated_machine_readable_output_schemas() -> None:
    expected_files = {
        "evaluation_config.yaml",
        "split_manifest.csv",
        "parameter_selection_results.csv",
        "candidate_uncertainty_results.csv",
        "hydraulic_failure_audit.csv",
    }
    assert expected_files.issubset({path.name for path in OUTPUT.iterdir() if path.is_file()})
    config = (OUTPUT / "evaluation_config.yaml").read_text(encoding="utf-8")
    assert "split_generation_seed: 20260711" in config
    assert "test_label_selection_prohibited: true" in config

    split = pd.read_csv(OUTPUT / "split_manifest.csv")
    stats = validate_split_manifest(split, expected_samples=2800)
    assert stats["calibration_test_overlap"] == 0
    assert stats["duplicate_sample_ids"] == 0

    parameter = pd.read_csv(OUTPUT / "parameter_selection_results.csv")
    candidate = pd.read_csv(OUTPUT / "candidate_uncertainty_results.csv")
    hydraulic = pd.read_csv(OUTPUT / "hydraulic_failure_audit.csv")
    assert set(PARAMETER_SELECTION_COLUMNS).issubset(parameter.columns)
    assert set(CANDIDATE_COLUMNS).issubset(candidate.columns)
    assert set(HYDRAULIC_COLUMNS).issubset(hydraulic.columns)
    assert len(hydraulic) == 250
    for frame in (split, parameter, candidate, hydraulic):
        assert not frame["source_file"].astype(str).str.startswith("/").any()


def test_parameter_selection_metadata_and_oracle_labels() -> None:
    parameter = pd.read_csv(OUTPUT / "parameter_selection_results.csv")
    required = {
        "dataset",
        "dataset_role",
        "model",
        "measurement_mode",
        "evaluation_role",
        "selection_policy",
        "selected_parameter",
        "calibration_metric",
        "split_seed",
        "grouping_unit",
        "leak_labels_used_for_selection",
        "deployable_or_oracle",
        "source_file",
    }
    assert required.issubset(parameter.columns)
    oracle = parameter[parameter["evaluation_role"] == "oracle_diagnostic"]
    assert not oracle.empty
    assert not oracle["is_deployable"].astype(bool).any()
    assert oracle["leak_labels_used_for_selection"].astype(bool).all()
