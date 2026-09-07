"""Contract tests for the Phase 9 exact-sufficiency closeout."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
from network_design.phase9_decision import (
    audit_artifacts,
    build_workstream_manifest,
    choose_outcome,
    sha256_file,
    summarise_benchmark,
    verify_manifest,
)

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill"
PHASE8 = STUDY / "localisation_validation"
PHASE9 = STUDY / "phase9_decision"
WORKSTREAM_MANIFEST = STUDY / "NETWORK_REDESIGN_MANIFEST.json"
WORKSTREAM_CLOSEOUT = STUDY / "NETWORK_REDESIGN_CLOSEOUT.csv"
UPSTREAM = (
    "parent",
    "parent_experiment",
    "parent_hydraulic",
    "exact_reduced",
    "map_reduced",
    "hydraulic_comparison",
    "sensitivity_validation",
    "localisation_validation",
)


@pytest.mark.parametrize("package", UPSTREAM)
def test_upstream_manifests_verify(package: str) -> None:
    report = verify_manifest(STUDY / package)
    assert report["all_match"], report["problems"]
    assert report["files_checked"] == report["declared_files"]


def test_exact_parent_closeout_loads_and_required_rows_pass() -> None:
    closeout = pd.read_csv(PHASE9 / "exact_parent_closeout.csv")
    required = closeout[closeout["required_for_fidelity"]]
    assert {
        "hydraulics: max retained-node head difference (m)",
        "sensitivity: max A-entry difference (m per (m3/s))",
        "point localisation: max published metric difference",
        "set/shortlist localisation: max published metric difference",
        "state robustness: max published metric difference",
        "noise robustness: max published metric difference",
    }.issubset(set(required["metric"]))
    assert (required["verdict"] == "PASS").all()
    assert (required["difference"] <= required["tolerance"]).all()


def test_runtime_ratios_use_parent_median_over_arm_median() -> None:
    rows = pd.DataFrame(
        [
            {"arm": "parent", "task": "solve", "repetition": 1, "elapsed_s": 4.0},
            {"arm": "parent", "task": "solve", "repetition": 2, "elapsed_s": 6.0},
            {"arm": "exact_reduced", "task": "solve", "repetition": 1, "elapsed_s": 1.0},
            {"arm": "exact_reduced", "task": "solve", "repetition": 2, "elapsed_s": 1.0},
        ]
    )
    summary = summarise_benchmark(rows).set_index("arm")
    assert summary.loc["parent", "median_s"] == 5.0
    assert summary.loc["exact_reduced", "parent_over_arm_speedup"] == 5.0


def test_phase8_artifact_audit_includes_every_file() -> None:
    audit = pd.read_csv(PHASE9 / "artifact_size_audit.csv")
    actual = {path.relative_to(PHASE8).as_posix() for path in PHASE8.rglob("*") if path.is_file()}
    assert set(audit["relative_path"]) == actual
    assert len(audit) == 44
    assert int(audit["bytes"].sum()) == 270_439_102


def test_decision_matrix_fields_are_complete() -> None:
    matrix = pd.read_csv(PHASE9 / "decision_matrix.csv")
    assert list(matrix.columns) == ["order", "criterion", "evidence", "exact_result", "implication"]
    assert len(matrix) == 9
    assert not matrix.isna().any().any()
    assert matrix["order"].tolist() == list(range(1, 10))


def test_ridge_analysis_uses_existing_phase8_outputs_only() -> None:
    summary = json.loads((PHASE9 / "ridge_summary.json").read_text(encoding="utf-8"))
    assert summary["source"] == "existing Phase 8 metric tables only; no estimator was rerun"
    assert summary["candidate_direction_counts"] == {
        "improved": 4,
        "deteriorated": 5,
        "unchanged": 0,
    }
    assert summary["c1"]["map_top1"] == 0.0


def test_decision_logic_does_not_force_outcome_a() -> None:
    common = {
        "upstream_valid": True,
        "fidelity_passed": True,
        "runtime_evidence_complete": True,
        "runtime_manageable": True,
        "concrete_workflow_blocked": False,
    }
    assert choose_outcome(**common) == "A"
    assert choose_outcome(**(common | {"runtime_manageable": False})) == "B"
    assert choose_outcome(**(common | {"concrete_workflow_blocked": True})) == "B"
    assert choose_outcome(**(common | {"runtime_evidence_complete": False})) == "C"
    assert choose_outcome(**(common | {"fidelity_passed": False})) == "C"


def test_phase9_package_is_deterministic_and_contains_no_phase10_output() -> None:
    deterministic = json.loads((PHASE9 / "determinism_summary.json").read_text(encoding="utf-8"))
    decision = json.loads((PHASE9 / "decision_summary.json").read_text(encoding="utf-8"))
    assert deterministic["stable_scientific_files_identical"]
    assert deterministic["byte_differences"] == []
    assert decision["scope"]["scientific_arms_regenerated"] is False
    assert decision["scope"]["phase10_output_generated"] is False
    assert not any("heuristic" in path.name.lower() or "phase10" in path.name.lower() for path in PHASE9.iterdir())


def test_phase9_manifest_verifies() -> None:
    report = verify_manifest(PHASE9)
    assert report["all_match"], report["problems"]


def test_artifact_classifier_matches_generated_audit() -> None:
    regenerated = audit_artifacts(PHASE8)
    retained = pd.read_csv(PHASE9 / "artifact_size_audit.csv")
    pd.testing.assert_frame_equal(
        regenerated.sort_values("relative_path").reset_index(drop=True),
        retained.sort_values("relative_path").reset_index(drop=True),
        check_dtype=False,
    )


def test_workstream_manifest_references_verified_packages() -> None:
    retained = json.loads(WORKSTREAM_MANIFEST.read_text(encoding="utf-8"))
    assert retained == build_workstream_manifest(STUDY)
    assert retained["decision"] == {
        "value": "stop_at_exact_reduction",
        "recommended_representation": "exact_reduced",
        "phase10_required": False,
    }
    assert retained["headline"]["parent"] == {"nodes": 770, "hydraulic_edges": 869}
    assert retained["headline"]["exact_reduced"] == {"nodes": 179, "hydraulic_edges": 259}
    assert retained["headline"]["controlled_map"] == {"nodes": 45, "hydraulic_edges": 61}
    for package in retained["packages"]:
        manifest_path = ROOT / package["manifest_path"]
        assert sha256_file(manifest_path) == package["manifest_sha256"]


def test_workstream_closeout_table_matches_retained_metrics() -> None:
    closeout = pd.read_csv(WORKSTREAM_CLOSEOUT).set_index("metric")
    assert closeout.loc["Nodes", ["parent", "exact", "map"]].tolist() == ["770", "179", "45"]
    assert closeout.loc[
        "Deduplicated sensitivity rank", ["parent", "exact", "map"]
    ].tolist() == ["9/9", "9/9", "8/9"]
    assert float(closeout.loc["Ridge noisy Top-1", "map"]) > float(
        closeout.loc["Ridge noisy Top-1", "parent"]
    )
    assert closeout.loc["Hydraulic fidelity", "map"] == "materially_distorted"
    assert "empirical" in closeout.loc["Forward benchmark", "qualification"]


def test_no_phase10_scientific_output_exists() -> None:
    placeholder = STUDY / "heuristic_reduced"
    assert {path.name for path in placeholder.iterdir()} == {"README.md"}
    text = (placeholder / "README.md").read_text(encoding="utf-8")
    assert "not required" in text.lower()
    assert "nothing has been generated" in text.lower()
