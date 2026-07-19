from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from scripts.build_epanet_large_network_closure_figures import build_figures
from scripts.epanet_large_network_closure import (
    ENGINE_LABELS,
    atomic_write_csv,
    atomic_write_text,
    build_phase3_inventory,
    build_summaries,
    ensure_output_tree,
    persist_matrix_result,
    row_slice_all_junction_matrix,
    run_epanet_sensitivity,
    run_local_sensitivity,
    write_static_workstream_files,
)


@pytest.fixture
def small_cyclic_network(tmp_path: Path) -> Path:
    payload = {
        "nodes": [
            {"id": 0, "type": "Reservoir", "demand": -0.003, "x": 0.0, "y": 0.0},
            {"id": 1, "type": "Junction", "demand": 0.001, "x": 1.0, "y": 0.0},
            {"id": 2, "type": "Junction", "demand": 0.001, "x": 1.0, "y": 1.0},
            {"id": 3, "type": "Junction", "demand": 0.001, "x": 0.0, "y": 1.0},
        ],
        "edges": [
            {"source": 0, "target": 1, "length": 100.0, "diameter": 250.0, "roughness": 130.0, "pipe_id": "P0"},
            {"source": 1, "target": 2, "length": 110.0, "diameter": 250.0, "roughness": 130.0, "pipe_id": "P1"},
            {"source": 2, "target": 3, "length": 120.0, "diameter": 250.0, "roughness": 130.0, "pipe_id": "P2"},
            {"source": 3, "target": 0, "length": 130.0, "diameter": 250.0, "roughness": 130.0, "pipe_id": "P3"},
        ],
        "metadata": {"source_node": 0},
    }
    path = tmp_path / "network.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_phase3_inventory_has_all_frozen_attempts_and_designs(tmp_path: Path) -> None:
    ensure_output_tree(tmp_path)
    networks, sensors, candidates = build_phase3_inventory(tmp_path)
    assert len(networks) == 25
    assert len(sensors) == 80
    assert len(candidates) > 0
    assert set(networks["network_size"]) == {45, 60, 75, 100, 150}
    assert networks["network_id"].is_unique
    assert int(networks["original_phase3_sensitivity_status"].eq("failed").sum()) == 13


def test_sensor_rows_are_exact_deterministic_slices() -> None:
    matrix = np.arange(20, dtype=float).reshape(4, 5)
    selected = row_slice_all_junction_matrix(matrix, [4, 2, 9, 7], [7, 4])
    np.testing.assert_array_equal(selected, matrix[[3, 0], :])
    with pytest.raises(ValueError, match="not eligible"):
        row_slice_all_junction_matrix(matrix, [4, 2, 9, 7], [5])


def test_local_paths_agree_after_cyclic_flow_initialisation_audit(small_cyclic_network: Path) -> None:
    zero = run_local_sensitivity(small_cyclic_network, "local_zero_start")
    flow = run_local_sensitivity(small_cyclic_network, "local_flow_initialised")
    assert zero["baseline_status"]["primary_converged"]
    assert flow["baseline_status"]["primary_converged"]
    assert flow["baseline_status"]["flow_initial_head_energy_linf_m"] > 0.0
    np.testing.assert_allclose(zero["baseline_heads"], flow["baseline_heads"], rtol=1e-7, atol=1e-10)
    np.testing.assert_allclose(zero["matrix"], flow["matrix"], rtol=1e-6, atol=1e-5)


def test_epanet_translation_and_all_junction_matrix_work_on_small_network(
    small_cyclic_network: Path, tmp_path: Path
) -> None:
    result = run_epanet_sensitivity(small_cyclic_network, tmp_path / "scratch")
    assert result["baseline_status"]["primary_converged"]
    assert result["matrix"].shape == (3, 3)
    assert np.isfinite(result["matrix"]).all()
    assert result["observation_nodes"] == [1, 2, 3]
    assert result["candidate_nodes"] == [1, 2, 3]
    direct_sensor_only = result["matrix"][[2, 0], :]
    sliced = row_slice_all_junction_matrix(result["matrix"], result["observation_nodes"], [3, 1])
    np.testing.assert_array_equal(sliced, direct_sensor_only)
    local = run_local_sensitivity(small_cyclic_network, "local_flow_initialised")
    epanet_normalised = result["matrix"] / np.linalg.norm(result["matrix"], axis=0)
    transformed_local = -local["matrix"] / np.linalg.norm(local["matrix"], axis=0)
    matched_cosines = np.sum(epanet_normalised * transformed_local, axis=0)
    assert np.min(matched_cosines) > 0.999


def test_partial_matrix_is_retained_and_not_marked_complete(tmp_path: Path) -> None:
    ensure_output_tree(tmp_path)
    matrix = np.array([[1.0, np.nan], [2.0, np.nan]])
    status = {
        "engine": "epanet_matched", "backend_success": True, "primary_converged": True,
        "finite_state": True, "solver_code": 0, "warning_code": "", "exception_type": "",
        "exception_message": "", "iterations_or_evaluations": "", "continuity_linf_m3s": 0.0,
        "project_residual": 0.0, "elapsed_seconds": 0.01, "message": "success",
    }
    failed = {**status, "primary_converged": False, "finite_state": False, "candidate_node": 2,
              "perturbation_m3s": 1e-5, "units": "head_response_m_per_m3s", "exception_type": "Failure"}
    passed = {**status, "candidate_node": 1, "perturbation_m3s": 1e-5, "units": "head_response_m_per_m3s"}
    result = {
        "matrix": matrix, "observation_nodes": [1, 2], "candidate_nodes": [1, 2],
        "baseline_heads": np.zeros(3), "baseline_flows": np.zeros(2), "baseline_status": status,
        "perturbation_status": [passed, failed],
    }
    network_row = pd.Series({"network_id": "seed_1:n3", "seed": 1, "network_size": 3})
    sensors = pd.DataFrame([{"network_id": "seed_1:n3", "sensor_count": 1, "sensor_nodes": "2"}])
    metadata = persist_matrix_result(tmp_path, network_row, sensors, result, "epanet_matched")
    assert metadata["matrix_status"] == "partial_matrix"
    assert metadata["complete_column_count"] == 1
    failures = pd.read_csv(tmp_path / "hydraulics/warnings_and_failures.csv")
    assert failures["candidate_node"].tolist() == [2]


def test_output_root_refuses_unsafe_overwrite(tmp_path: Path) -> None:
    ensure_output_tree(tmp_path)
    atomic_write_text(tmp_path / "README.md", "occupied")
    with pytest.raises(FileExistsError, match="Refusing"):
        ensure_output_tree(tmp_path)
    ensure_output_tree(tmp_path, resume=True)


def test_atomic_text_failure_leaves_no_authoritative_or_temporary_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "evidence.txt"

    def fail_replace(_source: Path, _target: Path) -> None:
        raise OSError("simulated rename failure")

    monkeypatch.setattr("scripts.epanet_large_network_closure.os.replace", fail_replace)
    with pytest.raises(OSError, match="simulated"):
        atomic_write_text(target, "partial")
    assert not target.exists()
    assert not list(tmp_path.glob(".*.tmp"))


def test_summaries_regenerate_from_row_ledgers(tmp_path: Path) -> None:
    ensure_output_tree(tmp_path)
    baseline = pd.DataFrame(
        [{"network_id": "seed_1:n3", "seed": 1, "network_size": 3, "engine": "epanet_matched",
          "primary_converged": True, "elapsed_seconds": 0.2}]
    )
    perturbations = pd.DataFrame(
        [
            {"network_id": "seed_1:n3", "seed": 1, "network_size": 3, "engine": "epanet_matched",
             "matrix_status": "partial_matrix", "candidate_node": 1, "primary_converged": True, "elapsed_seconds": 0.1},
            {"network_id": "seed_1:n3", "seed": 1, "network_size": 3, "engine": "epanet_matched",
             "matrix_status": "partial_matrix", "candidate_node": 2, "primary_converged": False, "elapsed_seconds": 0.1},
        ]
    )
    atomic_write_csv(tmp_path / "hydraulics/baseline_status.csv", baseline)
    atomic_write_csv(tmp_path / "hydraulics/perturbation_status.csv", perturbations)
    build_summaries(tmp_path)
    summary = pd.read_csv(tmp_path / "summaries/network_level_summary.csv")
    assert summary.loc[0, "sensitivity_column_completion_rate"] == 0.5
    assert not bool(summary.loc[0, "complete_matrix"])


def test_empty_figure_evidence_is_skipped_and_manifest_names_are_unique(tmp_path: Path) -> None:
    ensure_output_tree(tmp_path)
    write_static_workstream_files(tmp_path, "pytest empty figure fixture")
    statuses = build_figures(tmp_path)
    manifest = json.loads((tmp_path / "config/figure_manifest.json").read_text(encoding="utf-8"))
    stems = [item["canonical_stem"] for item in manifest["figures"]]
    assert len(stems) == len(set(stems)) == 10
    assert set(statuses.values()) == {"skipped_insufficient_evidence"}
    assert not list((tmp_path / "figures").rglob("*.png"))
    assert len(list((tmp_path / "figures/source_data").glob("*_metadata.json"))) == 10


def test_figure_builder_uses_saved_values_and_writes_all_paper_formats(tmp_path: Path) -> None:
    ensure_output_tree(tmp_path)
    write_static_workstream_files(tmp_path, "pytest retained figure fixture")
    retained = pd.DataFrame(
        [
            {
                "network_size": 45,
                "engine": engine,
                "network_count": 1,
                "baseline_completion_rate": 1.0,
                "sensitivity_column_completion_rate": rate,
                "complete_matrix_rate": float(rate == 1.0),
                "median_baseline_runtime_seconds": 0.1,
                "median_matrix_runtime_seconds": runtime,
            }
            for engine, rate, runtime in (
                ("local_zero_start", 0.5, 0.2),
                ("local_flow_initialised", 1.0, 0.3),
                ("epanet_matched", 1.0, 0.4),
            )
        ]
    )
    atomic_write_csv(tmp_path / "summaries/size_level_summary.csv", retained)
    statuses = build_figures(tmp_path)
    assert statuses["figure_01_hydraulic_completion_by_network_size"] == "preliminary_pilot_complete"
    source = pd.read_csv(tmp_path / "figures/source_data/figure_01_hydraulic_completion_by_network_size.csv")
    expected = retained[
        [
            "network_size", "engine", "network_count", "baseline_completion_rate",
            "sensitivity_column_completion_rate", "complete_matrix_rate",
        ]
    ]
    pd.testing.assert_frame_equal(source, expected, check_dtype=False)
    for extension in ("svg", "pdf", "png"):
        figure = tmp_path / f"figures/paper/figure_01_hydraulic_completion_by_network_size.{extension}"
        assert figure.stat().st_size > 0


def test_engine_labels_are_canonical() -> None:
    assert ENGINE_LABELS == ("local_zero_start", "local_flow_initialised", "epanet_matched")
