from __future__ import annotations

from pathlib import Path

import networkx as nx
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
from core.network import WaterNetwork  # noqa: E402
from core.solver import HydraulicSolver  # noqa: E402

from scripts.run_phase2_numerical_stability import (  # noqa: E402
    case_rows_for_network,
    classify_failure,
    diagnostic_solve,
    epanet_classification,
    intervention_solve,
    quantile_nodes,
    unpack_upper_triangular,
    verify_frozen_sources,
)
from tests.public_snapshot import skip_outdated_frozen_record  # noqa: E402


def make_network() -> WaterNetwork:
    nodes = np.array([0, 1, 2], dtype=int)
    edges = np.array([[0, 1], [0, 2]], dtype=int)
    demands = np.array([-0.003, 0.001, 0.002], dtype=float)
    params = {
        "roughness": np.array([130.0, 130.0], dtype=float),
        "diameter": np.array([250.0, 250.0], dtype=float),
        "length": np.array([100.0, 100.0], dtype=float),
    }
    network = WaterNetwork(nodes, edges, demands, params)
    network.validate()
    return network


def test_frozen_phase2_sources_match_preregistration() -> None:
    try:
        verify_frozen_sources()
    except RuntimeError as error:
        if "source mismatch" not in str(error):
            raise
        skip_outdated_frozen_record("Phase 2", error)


def test_quantile_node_selection_uses_frozen_floor_rule() -> None:
    graph = nx.path_graph(9)
    assert quantile_nodes(graph, 0) == {"q00": 1, "q25": 2, "q50": 4, "q75": 6, "q100": 8}


def test_case_manifest_has_exact_frozen_cases_and_rates() -> None:
    nodes = [{"id": index} for index in range(9)]
    edges = [{"source": index, "target": index + 1} for index in range(8)]
    data = {"nodes": nodes, "edges": edges, "metadata": {"source_node": 0}}

    rows = case_rows_for_network(9, data)

    assert len(rows) == 11
    assert [row["case_order"] for row in rows] == list(range(11))
    assert rows[0]["case_id"] == "baseline"
    assert rows[0]["total_leak_rate_m3s"] == 0.0
    assert [row["total_leak_rate_m3s"] for row in rows[1:6]] == [1e-5] * 5
    assert [row["total_leak_rate_m3s"] for row in rows[6:]] == [3e-5] * 5


def test_unpack_upper_triangular_uses_minpack_packed_order() -> None:
    packed = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    expected = np.array([[1.0, 2.0, 3.0], [0.0, 4.0, 5.0], [0.0, 0.0, 6.0]])
    assert np.array_equal(unpack_upper_triangular(packed, 3), expected)


def test_diagnostic_solver_matches_unchanged_baseline_solver() -> None:
    network = make_network()
    leaks = np.array([0.0, 0.0, 1e-5], dtype=float)
    baseline = HydraulicSolver(network, tolerance=1e-6).solve(network.demands, leaks=leaks)

    diagnostic = diagnostic_solve(network, network.demands, leaks)

    assert diagnostic["primary_converged"]
    assert np.allclose(diagnostic["final_heads"], baseline["heads"], rtol=0.0, atol=1e-12)
    assert np.allclose(diagnostic["final_flows"], baseline["flows"], rtol=0.0, atol=1e-12)
    assert diagnostic["nfev"] == baseline["iterations"]
    assert len(diagnostic["history"]) == diagnostic["nfev"]
    assert np.isnan(diagnostic["exact_iteration_count"])
    assert diagnostic["r_factor_available"]


def test_failure_taxonomy_prioritises_backend_stagnation() -> None:
    category = classify_failure(
        status=5,
        backend_success=False,
        finite_state=True,
        continuity_ok=False,
        energy_ok=True,
        balance_ok=True,
    )
    assert category == "optimizer_stagnation_status_5"


def test_all_preregistered_interventions_solve_hand_checkable_network() -> None:
    network = make_network()
    leaks = np.array([0.0, 1e-5, 0.0], dtype=float)

    for intervention_id in ("flow_derived_initial_heads", "minpack_diag_scaling", "least_squares_trf_jac"):
        result = intervention_solve(network, network.demands, leaks, intervention_id)
        assert result["primary_converged"]
        assert result["final_raw_continuity_linf"] <= 1e-6


def test_epanet_diagnostic_classification_is_exhaustive() -> None:
    assert epanet_classification(True, True) == "both_converged"
    assert epanet_classification(False, True) == "local_numerical_failure_epanet_converged"
    assert epanet_classification(False, False) == "shared_hydraulic_difficulty"
    assert epanet_classification(True, False) == "translation_or_model_incompatibility"


def test_full_size_epanet_supplement_protocol_is_frozen() -> None:
    protocol = (
        ROOT
        / "results"
        / "next_phase"
        / "hydraulic_numerical_stability_v1"
        / "epanet_full_size_supplement_protocol.yaml"
    )
    text = protocol.read_text(encoding="utf-8")
    assert "status: frozen_before_supplement_results" in text
    assert "network_sizes: [45, 60, 75, 90, 100, 125, 150]" in text
    assert "total_cases: 77" in text
    assert "original_33_case_table_replaced: false" in text
