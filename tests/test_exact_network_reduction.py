"""Tests for the analytically exact hydraulic reduction of the canonical parent.

Coverage mirrors the acceptance requirements for the exact-reduction phase:
eligibility, series contraction, dead-end pruning, reduction-created parallel
equivalence, self-returning loop handling, solver resistance compatibility and
the end-to-end exact_reduced package.

The end-to-end tests are skipped (not failed) when the generated packages are
absent, so a fresh clone that has not run the builder still gets the full unit
coverage.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from core.hydraulics import HeadLossModel
from core.network import RESISTANCE_OVERRIDE_KEY, WaterNetwork
from core.solver import HydraulicSolver
from network_design import exact_reduction as xr
from utils.loaders import (
    EXPLICIT_RESISTANCE_EDGE_FIELD,
    EXPLICIT_RESISTANCE_MODE,
    RESISTANCE_MODE_KEY,
    load_network_from_json,
)

ROOT = Path(__file__).resolve().parents[1]
STUDY_DIR = ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill"
EXACT_DIR = STUDY_DIR / "exact_reduced"
PARENT_HYDRAULIC_DIR = STUDY_DIR / "parent_hydraulic"
COMPARISON_DIR = STUDY_DIR / "hydraulic_comparison"

N = xr.HAZEN_WILLIAMS_N


def pipe(pipe_id: str, a: str, b: str, r: float, length_m: float = 1.0) -> dict:
    return {
        "parent_pipe_id": pipe_id,
        "from_parent_node_id": a,
        "to_parent_node_id": b,
        "r": r,
        "length_m": length_m,
    }


def require_package(directory: Path, filename: str):
    path = directory / filename
    if not path.exists():
        pytest.skip(f"{path.relative_to(ROOT)} not generated; run build_exact_reduced.py")
    return path


def load_generated_json(directory: Path, filename: str):
    return json.loads(require_package(directory, filename).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# resistance algebra
# ---------------------------------------------------------------------------


class TestResistanceAlgebra:
    def test_exponent_matches_the_solver(self):
        xr.assert_matches_solver_exponent()
        assert HeadLossModel.ALPHA == N

    def test_series_resistance_is_the_sum(self):
        assert xr.series_resistance([3.0, 4.0, 5.5]) == 12.5

    def test_parallel_resistance_matches_the_closed_form(self):
        resistances = [4.0, 9.0, 16.0]
        expected = sum(r ** (-1.0 / N) for r in resistances) ** (-N)
        assert xr.parallel_resistance(resistances) == pytest.approx(expected, rel=0, abs=0)

    def test_parallel_of_one_branch_is_that_branch(self):
        assert xr.parallel_resistance([7.25]) == 7.25

    def test_parallel_resistance_rejects_non_positive(self):
        with pytest.raises(ValueError):
            xr.parallel_resistance([1.0, 0.0])

    def test_head_loss_round_trips(self):
        for q in (-0.01, -1e-5, 1e-6, 0.004, 0.5):
            dh = xr.head_loss(q, 12.5)
            assert xr.flow_from_head_loss(dh, 12.5) == pytest.approx(q, rel=1e-12)


# ---------------------------------------------------------------------------
# eligibility
# ---------------------------------------------------------------------------


class TestEligibility:
    def test_protected_nodes_are_never_eligible(self):
        reducer = xr.ExactReducer(
            ["A", "X", "B"], [pipe("P1", "A", "X", 3.0), pipe("P2", "X", "B", 4.0)], {"A", "X", "B"}, {}
        )
        assert reducer.classify("X") == xr.ELIGIBILITY_PROTECTED
        assert reducer.is_removable("X") is False
        assert reducer.run().nodes == ["A", "B", "X"]

    def test_source_is_never_removable_despite_degree_1(self):
        """PN0000 is the mandatory regression case: degree 1, but protected."""
        reducer = xr.ExactReducer(
            ["PN0000", "PN0001", "PN0002"],
            [pipe("P1", "PN0000", "PN0001", 3.0), pipe("P2", "PN0001", "PN0002", 4.0)],
            {"PN0000", "PN0002"},
            {},
        )
        assert reducer.degree("PN0000") == 1
        assert reducer.classify("PN0000") == xr.ELIGIBILITY_PROTECTED
        result = reducer.run()
        assert "PN0000" in result.nodes
        assert result.final_node_status["PN0000"] == "retained_protected"

    def test_demand_bearing_node_is_not_eligible_even_when_unprotected(self):
        reducer = xr.ExactReducer(
            ["A", "X", "B"],
            [pipe("P1", "A", "X", 3.0), pipe("P2", "X", "B", 4.0)],
            {"A", "B"},
            {"X": 1e-4},
        )
        assert reducer.classify("X") == xr.ELIGIBILITY_OTHER
        assert reducer.is_removable("X") is False
        assert "X" in reducer.run().nodes

    def test_eligibility_categories_use_degree_only_after_role_checks(self):
        reducer = xr.ExactReducer(
            ["A", "B", "C", "D", "E"],
            [
                pipe("P1", "A", "B", 1.0),
                pipe("P2", "B", "C", 1.0),
                pipe("P3", "C", "D", 1.0),
                pipe("P4", "C", "E", 1.0),
                pipe("P5", "D", "E", 1.0),
            ],
            {"A"},
            {},
        )
        assert reducer.classify("A") == xr.ELIGIBILITY_PROTECTED
        assert reducer.classify("B") == xr.ELIGIBILITY_DEGREE_2
        assert reducer.classify("C") == xr.ELIGIBILITY_DEGREE_3_PLUS

    def test_sensor_and_candidate_roles_protect_their_nodes(self):
        # Roles reach the reducer as the protected set; both must survive.
        reducer = xr.ExactReducer(
            ["A", "SENSOR", "CAND", "B"],
            [
                pipe("P1", "A", "SENSOR", 1.0),
                pipe("P2", "SENSOR", "CAND", 1.0),
                pipe("P3", "CAND", "B", 1.0),
            ],
            {"A", "SENSOR", "CAND", "B"},
            {},
        )
        result = reducer.run()
        assert result.nodes == ["A", "B", "CAND", "SENSOR"]
        assert result.operations == []


# ---------------------------------------------------------------------------
# series contraction
# ---------------------------------------------------------------------------


class TestSeriesContraction:
    def test_two_pipe_analytical_example(self):
        result = xr.ExactReducer(
            ["A", "X", "B"],
            [pipe("P1", "A", "X", 3.0, 10.0), pipe("P2", "X", "B", 4.0, 20.0)],
            {"A", "B"},
            {},
        ).run()
        assert len(result.edges) == 1
        edge = result.edges[0]
        assert edge.r == 7.0
        assert edge.prov.length_m == 30.0
        assert edge.prov.parent_pipe_ids() == ["P1", "P2"]
        assert edge.prov.interior_parent_node_ids() == ["X"]

    def test_multi_pipe_chain_sums_resistance(self):
        nodes = [f"N{i}" for i in range(7)]
        pipes = [pipe(f"P{i}", f"N{i}", f"N{i + 1}", float(i + 1), 2.0) for i in range(6)]
        result = xr.ExactReducer(nodes, pipes, {"N0", "N6"}, {}).run()
        assert len(result.edges) == 1
        assert result.edges[0].r == sum(float(i + 1) for i in range(6))
        assert result.edges[0].prov.length_m == 12.0
        assert result.edges[0].prov.via_parent_node_ids == ("N1", "N2", "N3", "N4", "N5")

    @pytest.mark.parametrize("q", [-0.05, -1e-4, 1e-6, 0.002, 0.31])
    def test_head_loss_equivalence_over_multiple_flows(self, q):
        r1, r2, r3 = 3.25, 11.5, 0.75
        result = xr.ExactReducer(
            ["A", "X", "Y", "B"],
            [
                pipe("P1", "A", "X", r1),
                pipe("P2", "X", "Y", r2),
                pipe("P3", "Y", "B", r3),
            ],
            {"A", "B"},
            {},
        ).run()
        stepwise = sum(xr.head_loss(q, r) for r in (r1, r2, r3))
        assert xr.head_loss(q, result.edges[0].r) == pytest.approx(stepwise, rel=1e-15)

    def test_contraction_preserves_orientation_for_flow_reconstruction(self):
        # P2 is stored B -> X, so traversing A -> B runs it backwards.
        result = xr.ExactReducer(
            ["A", "X", "B"],
            [pipe("P1", "A", "X", 2.0), pipe("P2", "B", "X", 3.0)],
            {"A", "B"},
            {},
        ).run()
        edge = result.edges[0]
        assert (edge.a, edge.b) == ("A", "B")
        flows = xr.expand_flows(edge.prov, 0.01)
        assert flows["P1"] == pytest.approx(0.01)
        assert flows["P2"] == pytest.approx(-0.01)

    def test_series_path_length_is_preserved_separately_from_resistance(self):
        result = xr.ExactReducer(
            ["A", "X", "B"],
            [pipe("P1", "A", "X", 3.0, 12.5), pipe("P2", "X", "B", 4.0, 7.5)],
            {"A", "B"},
            {},
        ).run()
        shortest, longest = result.edges[0].prov.branch_length_bounds()
        assert (shortest, longest) == (20.0, 20.0)


# ---------------------------------------------------------------------------
# dead ends
# ---------------------------------------------------------------------------


class TestDeadEnds:
    def test_zero_demand_terminal_branch_is_removable(self):
        result = xr.ExactReducer(
            ["A", "X", "Y"],
            [pipe("P1", "A", "X", 3.0), pipe("P2", "X", "Y", 4.0)],
            {"A"},
            {},
        ).run()
        assert result.nodes == ["A"]
        assert result.edges == []
        assert sorted(result.removed_parent_pipe_ids) == ["P1", "P2"]
        assert all(op["operation"] == xr.OP_PRUNE_DEAD_END for op in result.operations)

    def test_pruning_iterates_to_expose_new_leaves(self):
        nodes = ["A"] + [f"X{i}" for i in range(5)]
        pipes = [pipe("P0", "A", "X0", 1.0)] + [
            pipe(f"P{i + 1}", f"X{i}", f"X{i + 1}", 1.0) for i in range(4)
        ]
        result = xr.ExactReducer(nodes, pipes, {"A"}, {}).run()
        assert result.nodes == ["A"]
        assert len(result.operations) == 5

    def test_demand_bearing_terminal_branch_is_not_removable(self):
        result = xr.ExactReducer(
            ["A", "X", "Y"],
            [pipe("P1", "A", "X", 3.0), pipe("P2", "X", "Y", 4.0)],
            {"A"},
            {"Y": 5e-4},
        ).run()
        assert sorted(result.nodes) == ["A", "Y"]
        assert result.edges[0].r == 7.0
        assert result.final_node_status["Y"] == "retained_demand_bearing"

    def test_protected_terminal_node_is_not_removable(self):
        result = xr.ExactReducer(
            ["A", "X", "Y"],
            [pipe("P1", "A", "X", 3.0), pipe("P2", "X", "Y", 4.0)],
            {"A", "Y"},
            {},
        ).run()
        assert sorted(result.nodes) == ["A", "Y"]
        assert result.final_node_status["Y"] == "retained_protected"


# ---------------------------------------------------------------------------
# reduction-created parallel
# ---------------------------------------------------------------------------


class TestReductionCreatedParallel:
    def test_parallel_formula_against_direct_analytical_flows(self):
        """Two routes at a common head difference must carry the summed flow."""
        result = xr.ExactReducer(
            ["A", "X", "Y", "B"],
            [
                pipe("P1", "A", "X", 4.0),
                pipe("P2", "X", "B", 4.0),
                pipe("P3", "A", "Y", 11.0),
                pipe("P4", "Y", "B", 5.0),
            ],
            {"A", "B"},
            {},
        ).run()
        assert len(result.edges) == 1
        edge = result.edges[0]
        assert edge.prov.involves_parallel()

        for dh in (1e-6, 0.01, 2.5):
            q_top = xr.flow_from_head_loss(dh, 8.0)
            q_bottom = xr.flow_from_head_loss(dh, 16.0)
            q_total = xr.flow_from_head_loss(dh, edge.r)
            assert q_total == pytest.approx(q_top + q_bottom, rel=1e-12)

    def test_reduced_flow_expands_to_the_true_branch_flows(self):
        result = xr.ExactReducer(
            ["A", "X", "Y", "B"],
            [
                pipe("P1", "A", "X", 4.0),
                pipe("P2", "X", "B", 4.0),
                pipe("P3", "A", "Y", 11.0),
                pipe("P4", "Y", "B", 5.0),
            ],
            {"A", "B"},
            {},
        ).run()
        edge = result.edges[0]
        q_total = 0.02
        flows = xr.expand_flows(edge.prov, q_total)
        assert flows["P1"] == pytest.approx(flows["P2"], rel=1e-12)
        assert flows["P3"] == pytest.approx(flows["P4"], rel=1e-12)
        assert flows["P1"] + flows["P3"] == pytest.approx(q_total, rel=1e-12)

    def test_three_way_parallel_combines_exactly(self):
        resistances = [6.0, 6.0, 6.0]
        combined = xr.parallel_resistance(resistances)
        dh = 0.3
        total = sum(xr.flow_from_head_loss(dh, r) for r in resistances)
        assert xr.flow_from_head_loss(dh, combined) == pytest.approx(total, rel=1e-12)

    def test_parallel_input_must_be_reduction_created_not_original_gis(self):
        """A parallel pair in the INPUT is rejected: the parent must be simple."""
        with pytest.raises(ValueError, match="simple"):
            xr.ExactReducer(
                ["A", "B"],
                [pipe("P1", "A", "B", 3.0), pipe("P2", "A", "B", 4.0)],
                {"A", "B"},
                {},
            )

    def test_original_gis_parallel_records_do_not_activate_extra_parent_pipes(self):
        """The locked representative-only semantics survive into exact_reduced."""
        network = load_generated_json(EXACT_DIR, "exact_reduced_network.json")
        statistics = load_generated_json(EXACT_DIR, "reduction_statistics.json")
        parent_statistics = json.loads(
            (STUDY_DIR / "parent" / "network_statistics.json").read_text(encoding="utf-8")
        )
        # The parent keeps 3 parallel bundles, but only one representative each.
        assert parent_statistics["parallel_bundles_in_parent"] == 3
        assert statistics["parent_pipes"] == parent_statistics["pipes"] == 869
        conservation = statistics["parent_pipe_conservation"]
        assert conservation["no_parent_pipe_lost"]
        assert conservation["total"] == 869
        assert xr.REDUCTION_CREATED_PARALLEL_NOTE == network["metadata"]["parallel_semantics"]


# ---------------------------------------------------------------------------
# self-returning loops
# ---------------------------------------------------------------------------


class TestSelfReturningLoops:
    def _ring_off_one_anchor(self):
        return xr.ExactReducer(
            ["A", "X", "Y", "Z"],
            [
                pipe("P1", "A", "X", 3.0),
                pipe("P2", "X", "Y", 4.0),
                pipe("P3", "Y", "Z", 5.0),
                pipe("P4", "Z", "A", 6.0),
            ],
            {"A"},
            {},
        )

    def test_passive_zero_injection_self_returning_branch_is_detected(self):
        report = xr.analyse_inert_appendages(self._ring_off_one_anchor())
        assert report["self_returning_loop_count"] == 1
        appendage = report["inert_appendages"][0]
        assert appendage["classification"] == "self_returning_loop"
        assert appendage["anchor_parent_node_ids"] == ["A"]
        assert appendage["independent_cycles"] == 1
        assert appendage["parent_pipe_ids"] == ["P1", "P2", "P3", "P4"]

    def test_passive_self_returning_branch_is_fully_removed(self):
        result = self._ring_off_one_anchor().run()
        assert result.nodes == ["A"]
        assert result.edges == []
        assert sorted(result.removed_parent_pipe_ids) == ["P1", "P2", "P3", "P4"]

    def test_a_loop_carrying_demand_is_retained(self):
        reducer = xr.ExactReducer(
            ["A", "X", "Y", "Z"],
            [
                pipe("P1", "A", "X", 3.0),
                pipe("P2", "X", "Y", 4.0),
                pipe("P3", "Y", "Z", 5.0),
                pipe("P4", "Z", "A", 6.0),
            ],
            {"A"},
            {"Y": 1e-4},
        )
        report = xr.analyse_inert_appendages(reducer)
        assert report["self_returning_loop_count"] == 0
        result = reducer.run()
        assert "Y" in result.nodes
        assert len(result.edges) >= 1

    def test_a_through_path_loop_is_not_treated_as_inert(self):
        reducer = xr.ExactReducer(
            ["A", "X", "Y", "B"],
            [
                pipe("P1", "A", "X", 3.0),
                pipe("P2", "X", "Y", 4.0),
                pipe("P3", "Y", "B", 5.0),
            ],
            {"A", "B"},
            {},
        )
        report = xr.analyse_inert_appendages(reducer)
        assert report["inert_appendage_count"] == 0
        assert report["through_path_component_count"] == 1
        assert reducer.run().edges[0].r == 12.0

    def test_explicit_self_loop_handler_removes_a_provably_inert_loop(self):
        """Drive the self-loop branch directly, not via the ordering that avoids it."""
        reducer = xr.ExactReducer(
            ["A", "X", "Y"],
            [
                pipe("P1", "A", "X", 3.0),
                pipe("P2", "X", "Y", 4.0),
                pipe("P3", "Y", "A", 5.0),
            ],
            {"A"},
            {},
        )
        reducer._apply_series("X")  # A - Y edge (r=7) alongside the existing Y - A edge
        reducer._apply_series("Y")  # both ends land on A -> a genuine self-loop
        loop_uid = reducer._find_inert_self_loop()
        assert loop_uid is not None
        loop_edge = reducer.edges[loop_uid]
        assert loop_edge.a == loop_edge.b == "A"
        assert reducer.degree("A") == 2
        reducer._apply_inert_self_loop(loop_uid)
        assert reducer.edges == {}
        assert reducer.operations[-1]["operation"] == xr.OP_REMOVE_INERT_SELF_LOOP
        assert sorted(reducer.removed_parent_pipe_ids) == ["P1", "P2", "P3"]

    def test_uncertain_self_loop_is_retained_not_discarded(self):
        """Exactness beats size reduction when the inert proof cannot be made."""
        reducer = xr.ExactReducer(
            ["A", "X", "Y"],
            [
                pipe("P1", "A", "X", 3.0),
                pipe("P2", "X", "Y", 4.0),
                pipe("P3", "Y", "A", 5.0),
            ],
            {"A"},
            {},
        )
        reducer._apply_series("X")
        reducer._apply_series("Y")
        loop_uid = reducer._find_inert_self_loop()
        # Retro-actively make an interior node demand-bearing so the proof fails.
        reducer.demand["X"] = 1e-4
        reducer._apply_inert_self_loop(loop_uid)
        assert loop_uid in reducer.edges
        assert loop_uid in reducer.retained_self_loop_uids
        assert reducer.operations[-1]["operation"] == xr.OP_RETAIN_UNCERTAIN_SELF_LOOP
        assert reducer.operations[-1]["blocking_interior_parent_node_ids"] == ["X"]


# ---------------------------------------------------------------------------
# solver compatibility
# ---------------------------------------------------------------------------


def _simple_network(params_extra: dict | None = None) -> WaterNetwork:
    nodes = np.arange(4)
    edges = np.array([[0, 1], [1, 2], [2, 3], [3, 0]], dtype=int)
    params = {
        "roughness": np.array([130.0, 120.0, 110.0, 100.0]),
        "diameter": np.array([200.0, 150.0, 100.0, 250.0]),
        "length": np.array([100.0, 250.0, 80.0, 300.0]),
    }
    if params_extra:
        params.update(params_extra)
    demands = np.array([-0.03, 0.01, 0.012, 0.008])
    return WaterNetwork(nodes, edges, demands, params)


class TestSolverResistanceCompatibility:
    def test_absent_override_leaves_behaviour_identical(self):
        network = _simple_network()
        solver = HydraulicSolver(network, tolerance=1e-6)
        assert solver.resistance_source == "computed_from_length_diameter_roughness"
        expected = HeadLossModel.compute_resistance_coefficient(
            network.params["roughness"], network.params["diameter"], network.params["length"]
        )
        assert np.array_equal(solver.r, expected)

    def test_explicit_resistance_is_honoured_when_present(self):
        baseline = _simple_network()
        r_explicit = HeadLossModel.compute_resistance_coefficient(
            baseline.params["roughness"], baseline.params["diameter"], baseline.params["length"]
        )
        overridden = _simple_network({RESISTANCE_OVERRIDE_KEY: r_explicit})
        solver = HydraulicSolver(overridden, tolerance=1e-6)
        assert solver.resistance_source == "explicit_hazen_williams_r_si"
        assert np.array_equal(solver.r, r_explicit)

    def test_override_changes_the_solution_when_it_differs(self):
        baseline = _simple_network()
        base_solver = HydraulicSolver(baseline, tolerance=1e-6)
        base_result = base_solver.solve(baseline.demands)

        overridden = _simple_network({RESISTANCE_OVERRIDE_KEY: base_solver.r * 4.0})
        result = HydraulicSolver(overridden, tolerance=1e-6).solve(overridden.demands)
        assert not np.allclose(base_result["heads"], result["heads"])

    def test_matching_override_reproduces_the_default_path_exactly(self):
        baseline = _simple_network()
        base_solver = HydraulicSolver(baseline, tolerance=1e-6)
        base_result = base_solver.solve(baseline.demands)

        overridden = _simple_network({RESISTANCE_OVERRIDE_KEY: base_solver.r.copy()})
        result = HydraulicSolver(overridden, tolerance=1e-6).solve(overridden.demands)
        assert np.array_equal(base_result["heads"], result["heads"])
        assert np.array_equal(base_result["flows"], result["flows"])

    def test_override_must_be_positive_and_correctly_shaped(self):
        with pytest.raises(ValueError):
            HydraulicSolver(_simple_network({RESISTANCE_OVERRIDE_KEY: np.array([1.0, 2.0])}))
        with pytest.raises(ValueError):
            HydraulicSolver(
                _simple_network({RESISTANCE_OVERRIDE_KEY: np.array([1.0, -2.0, 3.0, 4.0])})
            )

    def test_network_validate_rejects_a_bad_override(self):
        network = _simple_network({RESISTANCE_OVERRIDE_KEY: np.array([1.0, 2.0, 0.0, 4.0])})
        with pytest.raises(ValueError, match=RESISTANCE_OVERRIDE_KEY):
            network.validate(source_node=0, require_connected=True)

    def test_loader_ignores_an_explicit_field_without_the_declaration(self, tmp_path):
        payload = {
            "nodes": [{"id": i, "demand": d} for i, d in enumerate([-0.02, 0.02])],
            "edges": [
                {
                    "source": 0,
                    "target": 1,
                    "length": 100.0,
                    "diameter": 150.0,
                    "roughness": 120.0,
                    EXPLICIT_RESISTANCE_EDGE_FIELD: 999.0,
                }
            ],
        }
        path = tmp_path / "network.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        network = load_network_from_json(str(path))
        assert RESISTANCE_OVERRIDE_KEY not in network.params
        assert HydraulicSolver(network).resistance_source == (
            "computed_from_length_diameter_roughness"
        )

    def test_loader_honours_the_explicit_declaration(self, tmp_path):
        payload = {
            RESISTANCE_MODE_KEY: EXPLICIT_RESISTANCE_MODE,
            "nodes": [{"id": i, "demand": d} for i, d in enumerate([-0.02, 0.02])],
            "edges": [
                {
                    "source": 0,
                    "target": 1,
                    "length": 100.0,
                    "diameter": 150.0,
                    "roughness": 120.0,
                    EXPLICIT_RESISTANCE_EDGE_FIELD: 999.0,
                }
            ],
        }
        path = tmp_path / "network.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        network = load_network_from_json(str(path))
        assert network.params[RESISTANCE_OVERRIDE_KEY] == pytest.approx([999.0])
        assert HydraulicSolver(network).resistance_source == "explicit_hazen_williams_r_si"

    def test_existing_datasets_do_not_declare_the_override(self):
        for network_path in (
            STUDY_DIR / "map_reduced" / "network.json",
            ROOT / "data" / "current" / "titahi_bay_gloaming_hill_n45_sensors12" / "network.json",
        ):
            if not network_path.exists():
                continue
            payload = json.loads(network_path.read_text(encoding="utf-8"))
            assert payload.get(RESISTANCE_MODE_KEY) is None


# ---------------------------------------------------------------------------
# install-year provenance regression
# ---------------------------------------------------------------------------


class TestInstallYearProvenance:
    def test_the_two_install_year_definitions_stay_distinct(self):
        report = load_generated_json(PARENT_HYDRAULIC_DIR, "install_year_provenance.json")
        presence = report["authoritative_definitions"]["raw_source_field_presence"]
        realness = report["authoritative_definitions"]["resolved_generator_value_realness"]
        assert (presence["real"], presence["imputed"]) == (863, 6)
        assert (realness["real"], realness["imputed"]) == (373, 496)
        assert presence["matches_earlier_diagnostic_863_6"]
        assert realness["matches_canonical_parent_report_373_496"]

    def test_the_gap_is_attributed_to_negative_epoch_dates(self):
        report = load_generated_json(PARENT_HYDRAULIC_DIR, "install_year_provenance.json")
        cause = report["root_cause_of_the_gap"]
        assert cause["gap_records"] == 490
        assert cause["representative_breakdown"]["negative_epoch_ms_unparsed_pre_1970"] == 487
        assert report["regression_assertions"]["source_presence_equals_real_plus_unparsed"]

    def test_the_canonical_parent_report_still_uses_resolved_realness(self):
        statistics = json.loads(
            (STUDY_DIR / "parent" / "network_statistics.json").read_text(encoding="utf-8")
        )
        coverage = statistics["attribute_coverage_parent_pipes"]["install_year"]
        assert (coverage["real"], coverage["imputed"]) == (373, 496)


# ---------------------------------------------------------------------------
# end-to-end
# ---------------------------------------------------------------------------


class TestExactReducedPackage:
    def test_parent_hydraulic_case_converges_across_all_states(self):
        validation = load_generated_json(PARENT_HYDRAULIC_DIR, "parent_hydraulic_validation.json")
        assert validation["all_checks_passed"]
        assert validation["demand_states"] == 336
        assert validation["convergence"]["states_converged"] == 336
        assert validation["nodes"] == 770
        assert validation["pipes"] == 869

    def test_exact_reduced_converges_across_all_states(self):
        validation = load_generated_json(EXACT_DIR, "hydraulic_exactness_validation.json")
        assert validation["demand_states"] == 336
        assert validation["convergence"]["exact_reduced_states_converged"] == 336
        assert validation["convergence"]["parent_states_converged"] == 336

    def test_anchor_errors_meet_the_strict_numerical_criterion(self):
        validation = load_generated_json(EXACT_DIR, "hydraulic_exactness_validation.json")
        acceptance = validation["acceptance"]
        assert acceptance["passed"]
        assert (
            acceptance["observed_max_anchor_abs_head_diff_m"] <= acceptance["threshold_m"]
        )
        # The criterion must stay a precision criterion, not an engineering one.
        assert acceptance["threshold_m"] < 1e-12

    def test_series_parallel_and_pruned_flow_checks_pass(self):
        validation = load_generated_json(EXACT_DIR, "hydraulic_exactness_validation.json")
        flow = validation["flow_equivalence"]
        bound = flow["acceptance_bound_m3s"]["value"]
        scale = flow["flow_scale_m3s"]

        assert flow["all_flow_checks_within_acceptance_bound"]
        for key in (
            "series_member_flow_vs_reduced_flow",
            "parallel_member_flow_reconstruction",
            "parallel_branch_sum_vs_reduced_flow",
            "reduced_edge_flow_vs_parent_branch_flow",
            "pruned_branch_parent_flow_should_be_zero",
            "inert_loop_parent_flow_should_be_zero",
        ):
            entry = flow[key]
            if not entry["count"]:
                continue
            assert entry["max"] <= bound, key

        # The bound must remain a numerical-precision bound, not an engineering one.
        assert bound / scale < 1e-6
        assert flow["zero_flow_parent_pipes_checked"] > 0

    def test_zero_flow_set_reconciles_with_the_appendage_report(self):
        validation = load_generated_json(EXACT_DIR, "hydraulic_exactness_validation.json")
        reconciliation = validation["flow_equivalence"]["zero_flow_set_reconciliation"]
        appendages = load_generated_json(EXACT_DIR, "inert_appendage_report.json")
        assert (
            reconciliation["maximal_inert_appendage_pipes"]
            == len(appendages["zero_flow_parent_pipe_ids"])
        )
        # Pruning is allowed to remove strictly more than the maximal inert
        # appendages, but never less, and never a pipe outside the removal set.
        assert (
            reconciliation["parent_pipes_removed_as_zero_flow"]
            >= reconciliation["maximal_inert_appendage_pipes"]
        )
        assert (
            reconciliation["of_which_inside_maximal_inert_appendages"]
            == reconciliation["maximal_inert_appendage_pipes"]
        )

    def test_self_returning_branches_are_reported_and_removed(self):
        appendages = load_generated_json(EXACT_DIR, "inert_appendage_report.json")
        loops = [
            a for a in appendages["inert_appendages"] if a["classification"] == "self_returning_loop"
        ]
        assert appendages["self_returning_loop_count"] == len(loops)
        for loop in loops:
            assert len(loop["anchor_parent_node_ids"]) == 1
            assert loop["independent_cycles"] >= 1
        removed = {
            row.split(",")[0]
            for row in require_package(EXACT_DIR, "removed_parent_pipes.csv")
            .read_text(encoding="utf-8")
            .strip()
            .splitlines()[1:]
        }
        for loop in loops:
            assert set(loop["parent_pipe_ids"]) <= removed

    def test_every_protected_role_survives_reduction(self):
        validation = load_generated_json(EXACT_DIR, "hydraulic_exactness_validation.json")
        assert validation["anchor_preservation"]["comparison_anchors"] == 45
        assert validation["anchor_preservation"]["all_anchor_nodes_retained"]
        assert validation["sensor_preservation"]["sensors"] == 12
        assert validation["sensor_preservation"]["all_sensor_nodes_retained"]
        assert validation["candidate_preservation"]["all_candidate_nodes_retained"]

    def test_candidate_records_and_nodes_are_reported_separately(self):
        validation = load_generated_json(EXACT_DIR, "hydraulic_exactness_validation.json")
        preservation = validation["candidate_preservation"]
        assert preservation["candidate_records"] == 10
        assert preservation["distinct_candidate_nodes"] == 9
        assert preservation["shared_node_records"] == {"PN0466": ["C6", "C9"]}

        rows = require_package(EXACT_DIR, "leak_candidate_records.csv").read_text(
            encoding="utf-8"
        ).strip().splitlines()
        assert len(rows) == 11  # header + 10 records
        assert sum(1 for row in rows[1:] if row.split(",")[1] == "PN0466") == 2

    def test_source_is_retained_at_solver_index_zero(self):
        network = load_generated_json(EXACT_DIR, "exact_reduced_network.json")
        assert network["nodes"][0]["parent_node_id"] == "PN0000"
        assert network["nodes"][0]["id"] == 0
        assert network["metadata"]["source_node"] == 0
        assert network["metadata"]["demands"][0] == 0.0

    def test_exact_reduced_declares_and_uses_explicit_resistance(self):
        path = require_package(EXACT_DIR, "exact_reduced_network.json")
        payload = json.loads(path.read_text(encoding="utf-8"))
        assert payload[RESISTANCE_MODE_KEY] == EXPLICIT_RESISTANCE_MODE
        network = load_network_from_json(str(path))
        solver = HydraulicSolver(network, tolerance=1e-6)
        assert solver.resistance_source == "explicit_hazen_williams_r_si"
        declared = np.array(
            [edge[EXPLICIT_RESISTANCE_EDGE_FIELD] for edge in payload["edges"]], dtype=float
        )
        assert np.array_equal(solver.r, declared)

    def test_synthetic_diameters_round_trip_to_the_equivalent_resistance(self):
        """A synthetic diameter must be derived from r_eq, not invented."""
        payload = load_generated_json(EXACT_DIR, "exact_reduced_network.json")
        checked = 0
        for edge in payload["edges"]:
            if edge["diameter_attribute_class"] != "synthetic_solver_equivalent_derived_from_r_eq":
                continue
            recomputed = HeadLossModel.compute_resistance_coefficient(
                edge["roughness"], edge["diameter"], edge["length"]
            )
            assert recomputed == pytest.approx(
                edge[EXPLICIT_RESISTANCE_EDGE_FIELD], rel=1e-12
            )
            checked += 1
        assert checked > 0

    def test_every_reduced_edge_carries_complete_parent_provenance(self):
        provenance = load_generated_json(EXACT_DIR, "exact_reduced_edge_provenance.json")
        network = load_generated_json(EXACT_DIR, "exact_reduced_network.json")
        assert len(provenance) == len(network["edges"])

        def collect(node) -> list[str]:
            if node["op"] == "parent_pipe":
                return [node["parent_pipe_id"]]
            out: list[str] = []
            for member in node["members"]:
                out.extend(collect(member))
            return out

        seen: set[str] = set()
        for record in provenance:
            pipe_ids = collect(record["provenance_tree"])
            assert pipe_ids, record["exact_reduced_pipe_id"]
            assert not (seen & set(pipe_ids)), "a parent pipe appears in two reduced edges"
            seen.update(pipe_ids)
            assert record["from_parent_node_id"].startswith("PN")
            assert record["to_parent_node_id"].startswith("PN")

        removed = require_package(EXACT_DIR, "removed_parent_pipes.csv").read_text(
            encoding="utf-8"
        ).strip().splitlines()[1:]
        assert len(seen) + len(removed) == 869

    def test_resistance_tree_arithmetic_matches_the_published_value(self):
        provenance = load_generated_json(EXACT_DIR, "exact_reduced_edge_provenance.json")

        def resistance(node) -> float:
            if node["op"] == "parent_pipe":
                return node["r"]
            members = [resistance(m) for m in node["members"]]
            if node["op"] == "series":
                return xr.series_resistance(members)
            return xr.parallel_resistance(members)

        for record in provenance:
            assert resistance(record["provenance_tree"]) == pytest.approx(
                record["equivalent_hazen_williams_r_si"], rel=1e-12
            )

    def test_reduction_statistics_reconcile(self):
        statistics = load_generated_json(EXACT_DIR, "reduction_statistics.json")
        assert statistics["parent_nodes"] == 770
        assert statistics["parent_pipes"] == 869
        assert statistics["protected_nodes"] == 45
        assert statistics["parent_pipe_conservation"]["no_parent_pipe_lost"]
        assert statistics["parent_node_conservation"]["no_parent_node_lost"]
        assert statistics["initial_exact_eligibility_counts"][xr.ELIGIBILITY_PROTECTED] == 45
        assert (
            sum(statistics["initial_exact_eligibility_counts"].values()) == 770
        )
        assert statistics["exact_reduced_nodes"] >= 45

    def test_reduction_reached_a_fixed_point(self):
        """No further exact operation may be available in the published result."""
        import collections

        payload = load_generated_json(EXACT_DIR, "exact_reduced_network.json")
        protected = {n["parent_node_id"] for n in payload["nodes"] if n["is_protected"]}
        pairs = [
            tuple(sorted((edge["from_parent_node_id"], edge["to_parent_node_id"])))
            for edge in payload["edges"]
        ]
        assert not [p for p in pairs if p[0] == p[1]], "a self-loop survived"
        assert len(pairs) == len(set(pairs)), "an unmerged parallel pair survived"

        degree = collections.Counter()
        for a, b in pairs:
            degree[a] += 1
            degree[b] += 1
        demand_nodes = {
            n["parent_node_id"] for n, d in zip(payload["nodes"], payload["metadata"]["demands"]) if d
        }
        for node in payload["nodes"]:
            node_id = node["parent_node_id"]
            if node_id in protected or node_id in demand_nodes:
                continue
            assert degree[node_id] >= 3, f"{node_id} is still exactly reducible"

    def test_first_state_naming_is_unambiguous(self):
        """'first state' must not be conflated with the experimental base demand."""
        validation = load_generated_json(PARENT_HYDRAULIC_DIR, "parent_hydraulic_validation.json")
        assert "experimental_base_demand" in validation["first_state_note"]
        network = load_generated_json(PARENT_HYDRAULIC_DIR, "parent_hydraulic_network.json")
        assert network["metadata"]["demands_are_state"] == 0
        require_package(PARENT_HYDRAULIC_DIR, "parent_first_state_node_heads.csv")
        assert not (PARENT_HYDRAULIC_DIR / "parent_base_state_node_heads.csv").exists()

    def test_parent_hydraulic_case_does_not_declare_the_resistance_override(self):
        """The parent must keep recomputing r; only exact_reduced opts in."""
        payload = load_generated_json(PARENT_HYDRAULIC_DIR, "parent_hydraulic_network.json")
        assert payload.get(RESISTANCE_MODE_KEY) is None
        validation = load_generated_json(PARENT_HYDRAULIC_DIR, "parent_hydraulic_validation.json")
        assert validation["solver"]["resistance_source"] == (
            "computed_from_length_diameter_roughness"
        )

    def test_deterministic_regeneration(self):
        validation = load_generated_json(EXACT_DIR, "hydraulic_exactness_validation.json")
        determinism = validation["deterministic_regeneration"]
        if not determinism.get("requested"):
            pytest.skip("run build_exact_reduced.py --determinism-check")
        assert determinism["identical"]
        assert determinism["artefacts_differing"] == []
        assert determinism["equivalent_resistances_bitwise_identical"]
        assert determinism["operation_log_identical"]

    def test_map_reduced_comparison_is_measured_not_asserted_exact(self):
        summary = load_generated_json(COMPARISON_DIR, "hydraulic_comparison_summary.json")
        distortion = summary["parent_vs_map_reduced"]
        exact = summary["parent_vs_exact_reduced"]
        assert distortion["common_comparison_anchor_count"] == 45
        # The whole point: map_reduced distortion is orders of magnitude above
        # the exact arm's numerical noise.
        assert (
            distortion["head_errors"]["common_comparison_anchors"]["max"]
            > exact["head_errors"]["comparison_anchors"]["max"] * 1e6
        )
        assert math.isfinite(distortion["worst_state_max_abs_head_error_m"])

    def test_map_reduced_package_was_not_modified(self):
        """This phase measures map_reduced; it must never rewrite it."""
        manifest = json.loads(
            (STUDY_DIR / "map_reduced" / "MANIFEST.json").read_text(encoding="utf-8")
        )
        import hashlib

        for filename, expected in manifest["files"].items():
            path = STUDY_DIR / "map_reduced" / filename
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest == expected["sha256"], filename

    def test_canonical_parent_package_was_not_modified(self):
        manifest = json.loads((STUDY_DIR / "parent" / "MANIFEST.json").read_text(encoding="utf-8"))
        import hashlib

        for filename, expected in manifest["files"].items():
            path = STUDY_DIR / "parent" / filename
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest == expected["sha256"], filename
