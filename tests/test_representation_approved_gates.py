"""Regression boundaries for the gate additions approved on 2026-09-12."""
import json

import numpy as np
import pytest
from representation_study.gates import GateFailure, e3_equivalence
from representation_study.manifest import RunManifest


def fixture_rows():
    return [{"case_id": "case", "sigma_mm": 0.1, "replicate": 0,
             "estimator": "nonlinear_one_sparse", "predicted_parent_node_id": "a",
             "tie_block_ids": json.dumps(["a", "b"])}]


def test_equivalence_accepts_mutual_tie_and_rejects_one_sided_tie():
    left = fixture_rows()
    right = [{**left[0], "predicted_parent_node_id": "b"}]
    keys = {("case", 0.1, 0, "nonlinear_one_sparse")}
    clean = np.zeros((108, 12))
    assert e3_equivalence(left, right, clean, clean, keys)["passed"]
    right[0]["tie_block_ids"] = '["b"]'
    with pytest.raises(GateFailure, match="e3_prediction_equivalence"):
        e3_equivalence(left, right, clean, clean, keys)


@pytest.mark.parametrize("kind", ["missing", "duplicate", "nonfinite", "head_error"])
def test_equivalence_rejects_incomplete_or_invalid_evidence(kind):
    left, right = fixture_rows(), fixture_rows()
    clean, other = np.zeros((108, 12)), np.zeros((108, 12))
    if kind == "missing":
        right = []
    elif kind == "duplicate":
        right *= 2
    elif kind == "nonfinite":
        other[0, 0] = np.nan
    else:
        other[0, 0] = 2e-9
    with pytest.raises(GateFailure):
        e3_equivalence(left, right, clean, other, {("case", 0.1, 0, "nonlinear_one_sparse")})


def test_resume_environment_mismatch_preserves_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr("representation_study.manifest.code_provenance",
                        lambda: {"commit": "test", "dirty": False, "source_sha256": {}})
    initial = RunManifest(tmp_path, "E2", "exact_reduced", "exact_reduced")
    initial.finish()
    before = initial.path.read_bytes()
    monkeypatch.setattr("representation_study.manifest.importlib.metadata.version", lambda package: "different")
    with pytest.raises(GateFailure, match="resume_environment_changed"):
        RunManifest(tmp_path, "E2", "exact_reduced", "exact_reduced")
    assert initial.path.read_bytes() == before
