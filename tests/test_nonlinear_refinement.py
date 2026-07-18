import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.nonlinear_refinement import NonlinearHydraulicRefiner, candidate_model_score  # noqa: E402


class FakeNonlinearSolver:
    num_nodes = 3

    def __init__(self):
        self.initial_heads_seen = None

    def solve(self, demands, leaks=None, initial_heads=None):
        if leaks is not None and np.count_nonzero(leaks) == 0:
            self.initial_heads_seen = initial_heads
        leaks = np.zeros(3) if leaks is None else np.asarray(leaks, dtype=float)
        q1, q2 = leaks[1], leaks[2]
        heads = np.array([0.0, -(q1 + q2**2), -(q1**2 + q2)])
        return {"heads": heads, "converged": True, "residual": 0.0}


class NonlinearRefinementTests(unittest.TestCase):
    def test_nonlinear_residual_selects_correct_shortlisted_node(self):
        refiner = NonlinearHydraulicRefiner(
            FakeNonlinearSolver(),
            np.zeros(3),
            sensor_indices=[1, 2],
            leak_bounds=(0.01, 0.9),
            max_nfev=30,
        )
        observed, _ = refiner.simulate((2,), np.array([0.4]))
        result = refiner.refine(
            observed,
            source_prediction=np.array([0.0, 0.8, 0.7]),
            eligible_indices=[1, 2],
            k=2,
            leak_count=1,
        )

        self.assertEqual(result.best_fit.nodes, (2,))
        self.assertAlmostEqual(result.best_fit.rates[0], 0.4, places=5)
        self.assertLess(result.best_fit.residual_norm, 1e-7)

    def test_baseline_can_use_a_nearby_hydraulic_warm_start(self):
        solver = FakeNonlinearSolver()
        initial_heads = np.array([0.0, -0.2, -0.3])
        NonlinearHydraulicRefiner(
            solver,
            np.zeros(3),
            sensor_indices=[1, 2],
            leak_bounds=(0.01, 0.9),
            baseline_initial_heads=initial_heads,
        )
        np.testing.assert_array_equal(solver.initial_heads_seen, initial_heads)

    def test_unknown_count_selects_single_leak_when_extra_leak_is_unnecessary(self):
        refiner = NonlinearHydraulicRefiner(
            FakeNonlinearSolver(),
            np.zeros(3),
            sensor_indices=[1, 2],
            leak_bounds=(0.01, 0.9),
            max_nfev=30,
        )
        observed, _ = refiner.simulate((2,), np.array([0.4]))
        result = refiner.refine(
            observed,
            source_prediction=np.array([0.0, 0.7, 0.9]),
            eligible_indices=[1, 2],
            k=2,
            leak_count=None,
            max_leak_count=2,
        )
        self.assertEqual(result.best_fit.nodes, (2,))
        self.assertEqual(result.best_fit.parameter_count, 1)

    def test_ridge_prior_breaks_equal_hydraulic_scores(self):
        source = np.array([0.0, 0.9, 0.2])
        high_rank_score = candidate_model_score(
            1.0,
            observation_count=12,
            parameter_count=1,
            nodes=(1,),
            source_prediction=source,
            shortlist=(1, 2),
            ridge_prior_strength=1.0,
        )
        low_rank_score = candidate_model_score(
            1.0,
            observation_count=12,
            parameter_count=1,
            nodes=(2,),
            source_prediction=source,
            shortlist=(1, 2),
            ridge_prior_strength=1.0,
        )
        self.assertLess(high_rank_score, low_rank_score)

    def test_explicit_candidate_fit_supports_incremental_expansion(self):
        refiner = NonlinearHydraulicRefiner(
            FakeNonlinearSolver(),
            np.zeros(3),
            sensor_indices=[1, 2],
            leak_bounds=(0.01, 0.9),
            max_nfev=30,
        )
        observed, _ = refiner.simulate((2,), np.array([0.4]))
        result = refiner.refine_candidate_sets(
            observed,
            np.array([0.0, 0.8, 0.7]),
            shortlist=(1, 2),
            candidate_sets=[(2,)],
        )
        self.assertEqual(len(result.candidate_fits), 1)
        self.assertEqual(result.best_fit.nodes, (2,))


if __name__ == "__main__":
    unittest.main()
