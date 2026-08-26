"""Tests for sensitivity-matrix preservation across the three network arms.

Covers the parts of this phase that fail silently: a sensitivity definition
that drifts from the project's existing one, a row or column whose meaning
differs between matrices, a candidate degeneracy misread as reduction damage,
and a metric implementation that quietly disagrees with the project helper it
claims to reuse.

Package-dependent tests skip (not fail) when the generated artefacts are
absent, so a fresh clone still gets the full unit coverage.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from core.hydraulics import HeadLossModel
from core.network import WaterNetwork
from core.sensitivity import SensitivityAnalyzer
from core.solver import HydraulicSolver
from network_design import sensitivity_validation as sv

ROOT = Path(__file__).resolve().parents[1]
STUDY_DIR = ROOT / "data" / "network_design" / "titahi_bay_gloaming_hill"
OUT_DIR = STUDY_DIR / "sensitivity_validation"
EXPERIMENT_DIR = STUDY_DIR / "parent_experiment"
REFERENCE_SCENARIO = (
    ROOT
    / "data"
    / "current"
    / "titahi_bay_gloaming_hill_n45_sensors12"
    / "scenario_2leaks"
)

ARMS = ("parent", "exact_reduced", "map_reduced")


def require(path: Path) -> Path:
    if not path.exists():
        pytest.skip(f"{path.relative_to(ROOT)} not generated; run build_sensitivity_validation.py")
    return path


def load_json(path: Path):
    return json.loads(require(path).read_text(encoding="utf-8"))


def load_module(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ring_network(num_nodes: int = 6) -> WaterNetwork:
    """Small deterministic loop with a mix of pipe properties."""
    edges = np.array([[i, (i + 1) % num_nodes] for i in range(num_nodes)], dtype=int)
    rng = np.random.default_rng(11)
    params = {
        "roughness": 100.0 + rng.random(num_nodes) * 40.0,
        "diameter": 80.0 + rng.random(num_nodes) * 160.0,
        "length": 50.0 + rng.random(num_nodes) * 250.0,
    }
    demands = np.full(num_nodes, 2.0e-4)
    demands[0] = -demands[1:].sum()
    return WaterNetwork(np.arange(num_nodes), edges, demands, params)


# ---------------------------------------------------------------------------
# the sensitivity definition itself
# ---------------------------------------------------------------------------


class TestSensitivityDefinition:
    def test_forward_difference_matches_its_own_definition(self):
        """A[:, j] must equal (h(leak eps at j) - h(no leak)) / eps, exactly."""
        network = ring_network()
        solver = HydraulicSolver(network, tolerance=1e-6)
        epsilon = 1e-5
        sensors = [1, 3, 4]
        result = SensitivityAnalyzer(solver, epsilon=epsilon).compute_A(
            network.demands, sensor_nodes=sensors
        )
        baseline = solver.solve(network.demands)["heads"]
        for j in range(network.num_nodes):
            leaks = np.zeros(network.num_nodes)
            leaks[j] = epsilon
            perturbed = solver.solve(network.demands, leaks=leaks, initial_heads=baseline)["heads"]
            expected = (perturbed - baseline)[sensors] / epsilon
            assert np.array_equal(result["A"][:, j], expected)

    def test_leak_is_an_added_positive_demand(self):
        """The leak convention: a leak adds demand, it does not subtract it."""
        network = ring_network()
        solver = HydraulicSolver(network, tolerance=1e-6)
        epsilon = 1e-5
        leaks = np.zeros(network.num_nodes)
        leaks[2] = epsilon
        with_leak = solver.solve(network.demands, leaks=leaks)
        combined = solver.solve(network.demands + leaks)
        assert np.allclose(with_leak["heads"], combined["heads"], rtol=0, atol=1e-12)

    def test_source_column_is_zero_under_the_reference_head_convention(self):
        network = ring_network()
        solver = HydraulicSolver(network, tolerance=1e-6)
        A = SensitivityAnalyzer(solver, epsilon=1e-5).compute_A(
            network.demands, sensor_nodes=[1, 2, 3]
        )["A"]
        assert np.allclose(A[:, 0], 0.0, atol=1e-9)

    def test_column_restriction_is_bit_identical_to_the_full_matrix(self):
        """leak_nodes is an efficiency restriction, never a definition change."""
        network = ring_network()
        solver = HydraulicSolver(network, tolerance=1e-6)
        sensors = [1, 3, 4]
        full = SensitivityAnalyzer(solver, epsilon=1e-5).compute_A(
            network.demands, sensor_nodes=sensors
        )["A"]
        subset = [4, 2, 5]
        restricted = SensitivityAnalyzer(solver, epsilon=1e-5).compute_A(
            network.demands, sensor_nodes=sensors, leak_nodes=subset
        )
        assert np.array_equal(restricted["A"], full[:, subset])
        assert restricted["leak_nodes"] == subset

    def test_absent_presolve_hook_leaves_behaviour_unchanged(self):
        network = ring_network()
        solver = HydraulicSolver(network, tolerance=1e-6)
        sensors = [1, 2]
        default = SensitivityAnalyzer(solver, epsilon=1e-5).compute_A(
            network.demands, sensor_nodes=sensors
        )["A"]
        identity = SensitivityAnalyzer(
            solver, epsilon=1e-5, presolve=lambda d, leaks, fallback: fallback
        ).compute_A(network.demands, sensor_nodes=sensors)["A"]
        assert np.array_equal(default, identity)

    def test_presolve_hook_does_not_move_the_solution(self):
        """A different starting point must reach the same root, not a different one."""
        network = ring_network()
        solver = HydraulicSolver(network, tolerance=1e-6)
        sensors = [1, 2]
        default = SensitivityAnalyzer(solver, epsilon=1e-5).compute_A(
            network.demands, sensor_nodes=sensors
        )["A"]
        seeded = SensitivityAnalyzer(
            solver,
            epsilon=1e-5,
            presolve=lambda d, leaks, fallback: np.zeros(network.num_nodes),
        ).compute_A(network.demands, sensor_nodes=sensors)["A"]
        assert np.allclose(default, seeded, rtol=1e-6, atol=1e-9)

    def test_leak_nodes_are_range_checked(self):
        network = ring_network()
        solver = HydraulicSolver(network, tolerance=1e-6)
        with pytest.raises(ValueError, match="Leak nodes out of range"):
            SensitivityAnalyzer(solver).compute_A(network.demands, leak_nodes=[0, 99])

    def test_epsilon_matches_the_checked_in_reference_scenario(self):
        metadata = load_json(REFERENCE_SCENARIO / "metadata.json")
        assert metadata["epsilon"] == 1e-5
        assert metadata["measurement_equation"] == "head_noisy ~= A @ leak + noise"

    def test_the_reference_matrix_is_reproduced_with_that_epsilon(self):
        """eps = 1e-5 is not a free choice: A is materially epsilon-dependent."""
        from utils.loaders import load_network_from_json

        dataset = REFERENCE_SCENARIO.parent
        reference = np.load(require(REFERENCE_SCENARIO / "sensitivity_A.npy"))
        sensors = load_json(REFERENCE_SCENARIO / "metadata.json")["sensor_nodes"]
        network = load_network_from_json(str(dataset / "network.json"))
        solver = HydraulicSolver(network, tolerance=1e-6)
        scale = float(np.abs(reference).max())

        matched = SensitivityAnalyzer(solver, epsilon=1e-5).compute_A(
            network.demands, sensor_nodes=sensors
        )["A"]
        assert np.abs(matched - reference).max() / scale < 1e-5

        for other in (1e-4, 1e-6):
            mismatched = SensitivityAnalyzer(solver, epsilon=other).compute_A(
                network.demands, sensor_nodes=sensors
            )["A"]
            assert np.abs(mismatched - reference).max() / scale > 1e-2


# ---------------------------------------------------------------------------
# metric implementations reuse project definitions
# ---------------------------------------------------------------------------


class TestMetricImplementations:
    def test_cosine_matrix_matches_the_phase1_supplement(self):
        module = load_module("phase1_amb", "scripts/build_phase1_ambiguity_supplement.py")
        matrix = np.random.default_rng(3).normal(size=(12, 10))
        mine, zero_norm = sv.cosine_matrix(matrix)
        assert np.array_equal(mine, module.cosine_matrix(matrix))
        assert zero_norm == []

    def test_rank_helpers_match_the_epsilon_stability_diagnostic(self):
        module = load_module(
            "eps_diag", "scripts/diagnostics/analyze_sensitivity_epsilon_stability.py"
        )
        rng = np.random.default_rng(5)
        for _ in range(50):
            values = np.sort(rng.random(9) * rng.choice([1.0, 1e3, 1e-6]))[::-1]
            assert sv.effective_rank(values) == module.effective_rank(values)
            mine = sv.condition_number(values)
            theirs = module.condition_number(values)
            assert mine == theirs or (np.isnan(mine) and np.isnan(theirs))

    def test_cosine_of_identical_and_opposite_columns(self):
        vector = np.array([1.0, 2.0, 3.0])
        assert sv.cosine_similarity(vector, vector) == pytest.approx(1.0)
        assert sv.cosine_similarity(vector, -vector) == pytest.approx(-1.0)
        assert sv.cosine_similarity(vector, 5.0 * vector) == pytest.approx(1.0)
        assert sv.cosine_similarity(np.array([1.0, 0.0]), np.array([0.0, 1.0])) == pytest.approx(0.0)

    def test_cosine_is_scale_invariant_but_norm_ratio_is_not(self):
        """A uniformly inflated matrix keeps cosine 1 while norm ratio reports the inflation."""
        matrix = np.random.default_rng(9).normal(size=(12, 5))
        rows = sv.compare_columns(matrix, 30.0 * matrix, [f"C{i}" for i in range(5)])
        for row in rows:
            assert row["cosine_similarity"] == pytest.approx(1.0)
            assert row["norm_ratio"] == pytest.approx(30.0)
            assert row["relative_l2_error"] == pytest.approx(29.0)

    def test_zero_norm_columns_are_reported_not_raised(self):
        matrix = np.random.default_rng(4).normal(size=(6, 4))
        matrix[:, 2] = 0.0
        cosines, zero_norm = sv.cosine_matrix(matrix)
        assert zero_norm == [2]
        assert np.allclose(np.diag(cosines), 1.0)
        assert np.allclose(cosines[2, [0, 1, 3]], 0.0)

    def test_ambiguity_matrix_is_symmetric_with_unit_diagonal(self):
        matrix = np.random.default_rng(6).normal(size=(12, 10))
        cosines, _ = sv.cosine_matrix(matrix)
        assert np.allclose(cosines, cosines.T, rtol=0, atol=1e-12)
        assert np.array_equal(np.diag(cosines), np.ones(10))
        assert np.all(cosines <= 1.0 + 1e-12) and np.all(cosines >= -1.0 - 1e-12)

    def test_svd_diagnostics_flag_a_duplicated_column(self):
        matrix = np.random.default_rng(8).normal(size=(12, 5))
        duplicated = np.hstack([matrix, matrix[:, [1]]])
        clean = sv.svd_diagnostics(matrix)
        degenerate = sv.svd_diagnostics(duplicated)
        assert clean["rank_deficiency"] == 0
        assert degenerate["rank_deficiency"] == 1
        assert degenerate["condition_number"] == float("inf")
        assert np.isfinite(clean["condition_number"])

    def test_neighbour_ranking_is_deterministic_under_ties(self):
        cosines = np.ones((4, 4))
        labels = ["C1", "C2", "C3", "C4"]
        ranking = sv.neighbour_ranking(cosines, labels)
        assert ranking["C1"] == ["C2", "C3", "C4"]
        assert sv.neighbour_ranking(cosines, labels) == ranking

    def test_ranking_comparison_detects_an_inversion(self):
        reference = {"C1": ["C2", "C3"], "C2": ["C1", "C3"], "C3": ["C1", "C2"]}
        swapped = {"C1": ["C3", "C2"], "C2": ["C1", "C3"], "C3": ["C1", "C2"]}
        result = sv.compare_rankings(reference, swapped, top_k=2)
        assert result["most_confusable_preserved"] == 2
        assert result["total_rank_inversions"] == 1

    def test_matrix_relative_error_is_frobenius_normalised(self):
        reference = np.array([[3.0, 0.0], [4.0, 0.0]])
        assert sv.matrix_relative_error(reference, reference) == 0.0
        assert sv.matrix_relative_error(reference, 2.0 * reference) == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# analytical preservation on a simple network
# ---------------------------------------------------------------------------


class TestAnalyticalPreservation:
    def test_exact_series_reduction_preserves_sensitivity_on_a_simple_network(self):
        """The phase's core claim, on a network small enough to verify by hand.

        A - X - B - C with X unprotected and zero-demand contracts to
        r_eq = r1 + r2. Sensitivities at the retained nodes must be unchanged.
        """
        from network_design import exact_reduction as xr

        lengths = np.array([120.0, 180.0, 90.0])
        diameters = np.array([150.0, 100.0, 200.0])
        roughness = np.array([120.0, 110.0, 130.0])
        r = HeadLossModel.compute_resistance_coefficient(roughness, diameters, lengths)

        # Full network: node order A(0) X(1) B(2) C(3)
        full = WaterNetwork(
            np.arange(4),
            np.array([[0, 1], [1, 2], [2, 3]], dtype=int),
            np.array([-3.0e-4, 0.0, 1.0e-4, 2.0e-4]),
            {"roughness": roughness, "diameter": diameters, "length": lengths},
        )
        # Reduced network: A(0) B(1) C(2), first edge carries r1 + r2
        r_eq = xr.series_resistance([r[0], r[1]])
        reduced = WaterNetwork(
            np.arange(3),
            np.array([[0, 1], [1, 2]], dtype=int),
            np.array([-3.0e-4, 1.0e-4, 2.0e-4]),
            {
                "roughness": roughness[[0, 2]],
                "diameter": diameters[[0, 2]],
                "length": lengths[[0, 2]],
                "hazen_williams_r_si": np.array([r_eq, r[2]]),
            },
        )
        assert HydraulicSolver(reduced).resistance_source == "explicit_hazen_williams_r_si"

        epsilon = 1e-5
        full_A = SensitivityAnalyzer(
            HydraulicSolver(full, tolerance=1e-6), epsilon=epsilon
        ).compute_A(full.demands, sensor_nodes=[2, 3], leak_nodes=[2, 3])["A"]
        reduced_A = SensitivityAnalyzer(
            HydraulicSolver(reduced, tolerance=1e-6), epsilon=epsilon
        ).compute_A(reduced.demands, sensor_nodes=[1, 2], leak_nodes=[1, 2])["A"]

        assert np.allclose(full_A, reduced_A, rtol=1e-9, atol=1e-9)
        rows = sv.compare_columns(full_A, reduced_A, ["C1", "C2"])
        for row in rows:
            assert row["cosine_similarity"] == pytest.approx(1.0, abs=1e-12)
            assert row["norm_ratio"] == pytest.approx(1.0, abs=1e-9)

    def test_a_distorted_resistance_does_change_sensitivity(self):
        """Guard against a comparison that would call anything preserved."""
        lengths = np.array([120.0, 180.0])
        diameters = np.array([150.0, 100.0])
        roughness = np.array([120.0, 110.0])
        base = WaterNetwork(
            np.arange(3),
            np.array([[0, 1], [1, 2]], dtype=int),
            np.array([-3.0e-4, 1.0e-4, 2.0e-4]),
            {"roughness": roughness, "diameter": diameters, "length": lengths},
        )
        r = HeadLossModel.compute_resistance_coefficient(roughness, diameters, lengths)
        distorted = WaterNetwork(
            np.arange(3),
            np.array([[0, 1], [1, 2]], dtype=int),
            np.array([-3.0e-4, 1.0e-4, 2.0e-4]),
            {
                "roughness": roughness,
                "diameter": diameters,
                "length": lengths,
                "hazen_williams_r_si": r * np.array([4.0, 1.0]),
            },
        )
        args = dict(sensor_nodes=[1, 2], leak_nodes=[1, 2])
        base_A = SensitivityAnalyzer(HydraulicSolver(base, tolerance=1e-6), epsilon=1e-5).compute_A(
            base.demands, **args
        )["A"]
        distorted_A = SensitivityAnalyzer(
            HydraulicSolver(distorted, tolerance=1e-6), epsilon=1e-5
        ).compute_A(distorted.demands, **args)["A"]
        rows = sv.compare_columns(base_A, distorted_A, ["C1", "C2"])
        assert max(abs(row["norm_ratio"] - 1.0) for row in rows) > 0.1


# ---------------------------------------------------------------------------
# generated package
# ---------------------------------------------------------------------------


class TestGeneratedPackage:
    def test_row_and_column_ordering_is_semantic_and_shared(self):
        summary = load_json(OUT_DIR / "validation_summary.json")
        identities = summary["identities"]
        assert identities["sensor_ids"] == [f"S{i}" for i in range(1, 13)]
        assert identities["candidate_ids"] == [f"C{i}" for i in range(1, 11)]
        for arm in ARMS:
            tensor = np.load(require(OUT_DIR / f"A_{arm}.npy"))
            assert tensor.shape[1] == 12
            assert tensor.shape[2] == 10
        shapes = {np.load(OUT_DIR / f"A_{arm}.npy").shape for arm in ARMS}
        assert len(shapes) == 1, "all three matrices must share one shape"

    def test_parent_ids_are_carried_into_every_matrix(self):
        summary = load_json(OUT_DIR / "validation_summary.json")
        identities = summary["identities"]
        definition = load_json(EXPERIMENT_DIR / "parent_experiment_definition.json")

        assert identities["sensor_parent_node_ids"] == [
            node
            for node, _ in sorted(
                definition["sensor_id_by_parent_node_id"].items(), key=lambda kv: int(kv[1][1:])
            )
        ]
        expected = []
        for node, ids in definition["leak_candidate_ids_by_parent_node_id"].items():
            for candidate_id in ids:
                expected.append((candidate_id, node))
        expected.sort(key=lambda pair: int(pair[0][1:]))
        assert identities["candidate_ids"] == [c for c, _ in expected]
        assert identities["candidate_parent_node_ids"] == [n for _, n in expected]

        for name in ("sensor_rows.csv", "candidate_columns.csv"):
            text = require(OUT_DIR / name).read_text(encoding="utf-8")
            assert text.count("PN") >= 10

    def test_candidate_records_are_not_collapsed(self):
        summary = load_json(OUT_DIR / "validation_summary.json")
        degeneracy = summary["candidate_degeneracy"]
        assert degeneracy["candidate_records"] == 10
        assert degeneracy["distinct_candidate_nodes"] == 9
        assert degeneracy["shared_candidate_nodes"] == {"PN0466": ["C6", "C9"]}
        assert summary["matrix_shape"]["candidate_records"] == 10

    def test_c6_c9_columns_are_identical_in_every_arm(self):
        """Identical columns here are candidate degeneracy, not reduction error."""
        summary = load_json(OUT_DIR / "validation_summary.json")
        for finding in summary["candidate_degeneracy"]["findings"]:
            assert finding["columns_identical_in_every_state"], finding["arm"]
            assert finding["max_abs_column_difference"] == 0.0
        assert "candidate-definition degeneracy" in summary["candidate_degeneracy"]["classification"]

        labels = summary["identities"]["candidate_ids"]
        first, second = labels.index("C6"), labels.index("C9")
        for arm in ARMS:
            tensor = np.load(require(OUT_DIR / f"A_{arm}.npy"))
            assert np.array_equal(tensor[:, :, first], tensor[:, :, second])

    def test_degeneracy_is_separated_from_reduction_rank_loss(self):
        """Candidate degeneracy and reduction-induced rank loss must be separable.

        Every arm loses one column to the C6/C9 duplication. Deduplicating
        removes exactly that, so any deficiency that survives deduplication is
        reduction-induced and belongs to the arm, not to the candidate
        definition. The test asserts the separation, not a particular verdict
        for map_reduced.
        """
        summary = load_json(OUT_DIR / "validation_summary.json")
        spectral = summary["spectral"]
        for arm in ARMS:
            full = spectral["per_arm"][arm]["full_10_column"]
            deduplicated = spectral["per_arm"][arm]["deduplicated_9_column"]
            assert full["rank_deficiency"] >= 1, arm
            assert full["rank_deficiency"] - deduplicated["rank_deficiency"] >= 1, arm

        # The parent defines the reference observability, and the exact
        # reduction must not remove any of it.
        parent = spectral["per_arm"]["parent"]["deduplicated_9_column"]
        exact = spectral["per_arm"]["exact_reduced"]["deduplicated_9_column"]
        assert parent["rank_deficiency"] == 0
        assert exact["rank_deficiency"] == parent["rank_deficiency"]
        assert exact["numerical_rank"] == parent["numerical_rank"]

        # Identity collapse would be a trivial explanation for a near-dependency;
        # rule it out so the spectrum reads as genuine hydraulic degeneracy.
        assert spectral["identity_preservation"]["no_candidate_or_sensor_collapse"]

    def test_reduction_induced_rank_loss_is_reported_for_each_arm(self):
        summary = load_json(OUT_DIR / "validation_summary.json")
        spectral = summary["spectral"]
        for arm in ARMS:
            deduplicated = spectral["per_arm"][arm]["deduplicated_9_column"]
            assert deduplicated["rank_deficiency"] >= 0
            assert deduplicated["min_singular_value"] is not None
            weakest = spectral["weakest_observable_direction"][f"{arm}__deduplicated_9_column"]
            assert len(weakest["dominant_candidates"]) == 3
        parent_min = spectral["per_arm"]["parent"]["deduplicated_9_column"]["min_singular_value"]
        exact_min = spectral["per_arm"]["exact_reduced"]["deduplicated_9_column"]["min_singular_value"]
        assert exact_min == pytest.approx(parent_min, rel=1e-6)

    def test_parent_vs_exact_meets_the_precision_criterion(self):
        summary = load_json(OUT_DIR / "validation_summary.json")
        acceptance = summary["parent_vs_exact_reduced"]["acceptance"]
        assert acceptance["passed"]
        assert (
            acceptance["observed_max_abs_entry_difference"]
            <= acceptance["threshold_abs_m_per_m3s"]
        )
        cosines = summary["parent_vs_exact_reduced"]["column_summary"]["cosine_similarity"]
        assert cosines["min"] > 1.0 - 1e-9
        ratios = summary["parent_vs_exact_reduced"]["column_summary"]["norm_ratio"]
        assert abs(ratios["min"] - 1.0) < 1e-9 and abs(ratios["max"] - 1.0) < 1e-9

    def test_map_reduced_distortion_is_reported_not_asserted_small(self):
        summary = load_json(OUT_DIR / "validation_summary.json")
        distortion = summary["parent_vs_map_reduced"]
        exact = summary["parent_vs_exact_reduced"]
        assert (
            distortion["matrix_relative_error"]["max"]
            > exact["matrix_relative_error"]["max"] * 1e6
        )
        assert "measurement" in distortion["interpretation"]

    def test_states_include_the_reference_and_the_hydraulic_worst_case(self):
        summary = load_json(OUT_DIR / "validation_summary.json")
        states = summary["states"]
        assert states["reference_state"] == "base"
        assert states["evaluated"] == states["controlled_states"] + 1
        rows = require(OUT_DIR / "state_index.csv").read_text(encoding="utf-8").splitlines()
        labels = [line.split(",")[1] for line in rows[1:]]
        assert labels[0] == "base"
        if states["controlled_states"] == 336:
            for expected in ("114", str(states["min_demand_state"]), str(states["max_demand_state"])):
                assert expected in labels
            assert states["state_114_demand_rank"] == 336

    def test_state_114_relationship_is_measured_not_assumed(self):
        summary = load_json(OUT_DIR / "validation_summary.json")
        check = summary["parent_vs_map_reduced"].get("state_114_check")
        assert check is not None
        assert "measured, not assumed" in check["note"]
        assert isinstance(check["same_state"], bool)

    def test_ambiguity_matrices_are_symmetric_with_unit_diagonal(self):
        for arm in ARMS:
            cosines = np.load(require(OUT_DIR / f"ambiguity_{arm}.npy"))
            assert cosines.shape == (10, 10)
            assert np.allclose(cosines, cosines.T, rtol=0, atol=1e-12)
            assert np.array_equal(np.diag(cosines), np.ones(10))

    def test_singular_values_are_recorded_for_both_variants(self):
        rows = require(OUT_DIR / "singular_values.csv").read_text(encoding="utf-8").splitlines()[1:]
        variants = {(line.split(",")[0], line.split(",")[1]) for line in rows}
        for arm in ARMS:
            assert (arm, "full_10_column") in variants
            assert (arm, "deduplicated_9_column") in variants

    def test_deterministic_regeneration(self):
        summary = load_json(OUT_DIR / "validation_summary.json")
        determinism = summary["deterministic_regeneration"]
        if not determinism.get("requested"):
            pytest.skip("run build_sensitivity_validation.py --determinism-check")
        assert determinism["identical"]
        assert determinism["artefacts_differing"] == []
        assert all(determinism["matrices_bitwise_identical"].values())
        # The reduced parent scope must be declared, never silently truncated.
        assert determinism["parent_states_recomputed"]
        assert "stratified subset" in determinism["parent_recomputation_scope"]

    def test_manifest_covers_every_artefact(self):
        import hashlib

        manifest = load_json(OUT_DIR / "MANIFEST.json")
        assert manifest["dataset_id"].endswith("sensitivity_validation_v1")
        for filename, expected in manifest["files"].items():
            path = OUT_DIR / filename
            assert path.exists(), filename
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest == expected["sha256"], filename

    def test_no_estimator_output_is_present(self):
        """This phase must stop before any inverse estimator."""
        summary = load_json(OUT_DIR / "validation_summary.json")
        for banned in ("Nearest Signature", "Ridge", "LASSO", "NNLS", "Oracle MF"):
            assert banned in summary["not_implemented_here"]
        forbidden = ("ridge", "lasso", "nnls", "oracle", "estimate", "localisation_score")
        for path in OUT_DIR.glob("*.csv"):
            name = path.name.lower()
            assert not any(token in name for token in forbidden), path.name


# ---------------------------------------------------------------------------
# upstream packages must not be mutated
# ---------------------------------------------------------------------------


class TestUpstreamUnchanged:
    @pytest.mark.parametrize(
        "package",
        ["parent", "parent_experiment", "map_reduced", "exact_reduced", "parent_hydraulic"],
    )
    def test_package_matches_its_manifest(self, package):
        import hashlib

        directory = STUDY_DIR / package
        manifest = load_json(directory / "MANIFEST.json")
        for filename, expected in manifest["files"].items():
            path = directory / filename
            assert path.exists(), f"{package}/{filename}"
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            assert digest == expected["sha256"], f"{package}/{filename}"

    def test_historical_reference_scenario_is_untouched(self):
        metadata = load_json(REFERENCE_SCENARIO / "metadata.json")
        assert metadata["epsilon"] == 1e-5
        assert metadata["num_sensors"] == 12
        assert np.load(require(REFERENCE_SCENARIO / "sensitivity_A.npy")).shape == (12, 45)
