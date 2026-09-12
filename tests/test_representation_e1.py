import json

from representation_study.experiments.e1_toy import run
from representation_study.results import read_rows


def test_e1_end_to_end(tmp_path):
    manifest = run(tmp_path)
    rows = read_rows(tmp_path / "case_results.csv")
    assert len(rows) == 24
    assert manifest["gate_results"]["e1_method"]["passed"]
    assert len(manifest["sensors"]) == 2
    assert all(r["exact_location_correct"] == "True" for r in rows)
    assert all(float(r["relative_magnitude_error"]) <= 1e-6 for r in rows if r["estimator"] == "nonlinear_one_sparse")
    assert all(json.loads(r["tie_block_ids"]) for r in rows)
