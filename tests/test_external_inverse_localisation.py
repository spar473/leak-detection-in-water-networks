from __future__ import annotations

import importlib.util
from pathlib import Path

import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/validate_external_inverse_localisation.py"
SPEC = importlib.util.spec_from_file_location("validate_external_inverse_localisation", SCRIPT)
assert SPEC and SPEC.loader
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def test_deterministic_ranking_breaks_exact_ties_by_node_id() -> None:
    assert module.deterministic_ranking(np.array([2.0, 2.0, 1.0]), [8, 3, 4]) == [3, 8, 4]


def test_nonnegative_methods_recover_simple_exact_case() -> None:
    matrix = np.eye(3)
    observation = np.array([0.0, module.LEAK_RATE_M3S, 0.0])
    for method in ("nnls", "positive_ridge"):
        solution = module.solve_nonnegative(matrix, observation, method)
        assert np.all(solution >= 0.0)
        assert int(np.argmax(solution)) == 1


def test_case_metrics_use_graph_distance_and_topk() -> None:
    graph = nx.path_graph([1, 2, 3])
    row = module.evaluate_case(
        graph=graph,
        scope="all_node",
        true_node=2,
        matrix_name="epanet",
        method="nnls",
        matrix=np.eye(3),
        observation=np.array([0.0, module.LEAK_RATE_M3S, 0.0]),
        column_nodes=[1, 2, 3],
    )
    assert row["top1_node"] == 2
    assert row["top1_hit"] == 1
    assert row["top1_graph_distance"] == 0
    assert row["relative_residual_norm"] <= 1e-12


def test_phase1d_context_accepts_only_cache_provenance_failure() -> None:
    context = module.load_phase1d_context()
    assert context["local"].shape == (12, 44)
    assert context["epanet"].shape == (12, 44)
    assert context["summary"]["full_matrix"]["failure_classification"] == "saved_cache_provenance_mismatch"


def test_phase1e_integration_writes_exact_inventory(tmp_path: Path) -> None:
    summary = module.run_validation(tmp_path)
    assert summary["completion_gate_passed"] is True
    assert summary["case_counts"]["inverse_rows"] == module.EXPECTED_ROWS
    actual = sorted(path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*") if path.is_file())
    assert actual == sorted(module.EXPECTED_OUTPUTS)
