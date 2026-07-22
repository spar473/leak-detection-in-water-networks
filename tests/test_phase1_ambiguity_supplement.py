from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/build_phase1_ambiguity_supplement.py"
SPEC = importlib.util.spec_from_file_location("build_phase1_ambiguity_supplement", SCRIPT)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def test_cosine_matrix_has_unit_diagonal() -> None:
    matrix = np.array([[1.0, 1.0, 0.0], [0.0, 1.0, 1.0]])
    cosines = module.cosine_matrix(matrix)
    assert cosines.shape == (3, 3)
    np.testing.assert_allclose(np.diag(cosines), 1.0)
    np.testing.assert_allclose(cosines, cosines.T)


def test_nearest_neighbour_ties_follow_node_order() -> None:
    cosines = np.array([[1.0, 0.5, 0.5], [0.5, 1.0, 0.2], [0.5, 0.2, 1.0]])
    neighbours, _ = module.nearest_neighbours(cosines, [10, 20, 30])
    assert neighbours.tolist() == [20, 10, 10]


def test_integration_writes_exact_inventory(tmp_path: Path) -> None:
    summary = module.build(tmp_path)
    assert summary["diagnostic_status"] == "post_hoc_diagnostic_complete"
    assert summary["retroactive_gate_change"] is False
    assert summary["metrics"]["pair_count"] == 946
    actual = sorted(path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*") if path.is_file())
    assert actual == sorted(module.EXPECTED_OUTPUTS)
