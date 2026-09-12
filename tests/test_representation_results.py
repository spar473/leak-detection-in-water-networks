import json

import pytest
from representation_study.gates import GateFailure
from representation_study.manifest import RunManifest
from representation_study.results import COLUMNS, ResultWriter, read_rows


def row(case="one"):
    return {**dict.fromkeys(COLUMNS, ""), "experiment": "E1", "case_id": case,
            "sigma_mm": 0.0, "replicate": -1, "estimator": "linear_nearest_signature"}


def test_append_resume_duplicate_and_single_writer(tmp_path):
    path = tmp_path / "case_results.csv"
    with ResultWriter(path) as writer:
        writer.append(row())
        with pytest.raises(FileExistsError):
            ResultWriter(path)
        with pytest.raises(GateFailure, match="csv_duplicate"):
            writer.append(row())
    before = path.read_bytes()
    with ResultWriter(path) as writer:
        assert len(writer.keys) == 1
        writer.append(row("two"))
    assert path.read_bytes().startswith(before)
    assert len(read_rows(path)) == 2


def test_partial_row_rejected(tmp_path):
    path = tmp_path / "case_results.csv"
    with ResultWriter(path) as writer:
        writer.append(row())
    with path.open("a") as f:
        f.write("truncated,row")
    with pytest.raises(GateFailure, match="csv_truncated"):
        ResultWriter(path)


def test_manifest_required_provenance_and_segments(tmp_path):
    manifest = RunManifest(tmp_path, "E1", "toy", "toy", replicates=[-1])
    manifest.finish()
    stored = json.loads((tmp_path / "manifest.json").read_text())
    required = {"PREDECLARATION_COMMIT", "predeclaration_sha256", "code_commit", "code_provenance",
                "experiment", "truth_arm", "inversion_arm", "seeds", "solver_tolerances", "input_sha256",
                "noise_arrays", "package_versions", "worker_count", "run_segments", "gate_results"}
    assert required <= stored.keys()
    assert stored["PREDECLARATION_COMMIT"] is None
    assert stored["run_segments"][0]["ended_at"] and stored["run_segments"][0]["wall_clock_seconds"] >= 0
    resumed = RunManifest(tmp_path, "E1", "toy", "toy", replicates=[-1])
    resumed.finish()
    assert len(resumed.data["run_segments"]) == 2
