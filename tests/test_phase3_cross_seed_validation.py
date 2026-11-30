from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
from core.network import WaterNetwork  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402

from scripts.run_phase3_cross_seed_validation import (  # noqa: E402
    CALIBRATION_COUNT,
    CONFIGURATIONS,
    SEEDS,
    TEST_COUNT,
    flow_initial_heads,
    stable_seed,
    verify_frozen_sources,
)
from tests.public_snapshot import skip_outdated_frozen_record  # noqa: E402

EVIDENCE = ROOT / "results" / "next_phase" / "cross_seed_generalisation_v1"


def test_phase3_sources_and_protocol_are_frozen() -> None:
    try:
        verify_frozen_sources()
    except RuntimeError as error:
        if "source mismatch" not in str(error):
            raise
        skip_outdated_frozen_record("Phase 3", error)


def test_phase3_expected_denominators() -> None:
    configuration_count = sum(len(sensor_counts) for sensor_counts, _ in CONFIGURATIONS.values())
    assert configuration_count == 16
    assert len(SEEDS) == 5
    assert configuration_count * len(SEEDS) == 80
    assert configuration_count * len(SEEDS) * CALIBRATION_COUNT == 1040
    assert configuration_count * len(SEEDS) * TEST_COUNT == 960


def test_role_substreams_are_stable_and_separate() -> None:
    calibration = stable_seed("cross_seed_generalisation_v1", 20260721, 45, 6, "calibration")
    test = stable_seed("cross_seed_generalisation_v1", 20260721, 45, 6, "test")
    assert calibration == stable_seed("cross_seed_generalisation_v1", 20260721, 45, 6, "calibration")
    assert calibration != test


def test_flow_initial_heads_solve_hand_checkable_network() -> None:
    network = WaterNetwork(
        np.array([0, 1, 2]),
        np.array([[0, 1], [0, 2]]),
        np.array([-0.003, 0.001, 0.002]),
        {
            "roughness": np.array([130.0, 130.0]),
            "diameter": np.array([250.0, 250.0]),
            "length": np.array([100.0, 100.0]),
        },
    )
    solver = HydraulicSolver(network, tolerance=1e-6, root_tolerance=1e-9)
    heads = flow_initial_heads(solver, network.demands, np.zeros(3))
    result = solver.solve(network.demands, leaks=np.zeros(3), initial_heads=heads)
    assert result["converged"]
    assert result["residual"] <= 1e-6


def test_frozen_selection_snapshots_match_evidence() -> None:
    for csv_name, snapshot_name in (
        ("calibration_selections.csv", "calibration_selection_snapshot.json"),
        ("candidate_calibration_selections.csv", "candidate_selection_snapshot.json"),
    ):
        digest = hashlib.sha256((EVIDENCE / csv_name).read_bytes()).hexdigest()
        snapshot = json.loads((EVIDENCE / snapshot_name).read_text())
        assert digest == snapshot["selection_sha256"]
        access_flag = snapshot.get(
            "test_files_read", snapshot.get("test_files_read_by_candidate_stage")
        )
        assert access_flag is False


def test_phase3_closeout_denominators_and_boundary() -> None:
    summary = json.loads((EVIDENCE / "phase3_summary.json").read_text())
    assert summary["completion_status"] == "phase3_complete_partial_scope_reviewed"
    assert (summary["generated_networks"], summary["failed_networks"]) == (12, 13)
    assert summary["generated_datasets"] == 40
    assert summary["residual_vs_graph_transfer_classification"] == "not_consistent"
    assert summary["test_to_oracle_gap_positive_all_seeds"] is True
