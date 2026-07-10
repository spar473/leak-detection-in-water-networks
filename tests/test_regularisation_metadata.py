import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "inverse-model"))

from solvers import LassoSolver, RidgeSolver  # noqa: E402


class RegularisationMetadataTests(unittest.TestCase):
    def setUp(self):
        self.A = np.array(
            [
                [1.0, 0.2, 0.0],
                [0.0, 1.0, 0.3],
                [0.4, 0.0, 1.0],
            ],
            dtype=float,
        )
        self.x_train = np.array(
            [
                [0.6, 0.0, 0.2],
                [0.0, 0.5, 0.1],
                [0.3, 0.2, 0.0],
            ],
            dtype=float,
        )
        self.y_train = self.x_train @ self.A.T

    def test_ridge_records_residual_space_lambda_selection_policy(self):
        solver = RidgeSolver(lambda_range=(1e-6, 1e-3), n_lambdas=3, cv_folds=2, verbose=0)

        fit_info = solver.fit(self.A, self.y_train)
        _, diagnostics = solver.solve_with_diagnostics(self.A, self.y_train[0])

        self.assertEqual(fit_info["parameter_selection_method"], "row_wise_sensor_cv")
        self.assertEqual(fit_info["parameter_selection_metric"], "heldout_sensor_mse")
        self.assertEqual(fit_info["parameter_selection_unit"], "sensor_equation")
        self.assertFalse(fit_info["parameter_selection_uses_localisation_metrics"])
        self.assertEqual(diagnostics["parameter_selection_method"], "row_wise_sensor_cv")

    def test_lasso_records_scenario_level_measurement_selection_policy(self):
        solver = LassoSolver(lambda_range=(1e-6, 1e-3), n_lambdas=3, cv_folds=2, verbose=0)

        fit_info = solver.fit(self.A, self.y_train)

        self.assertEqual(fit_info["parameter_selection_method"], "scenario_level_cv")
        self.assertEqual(fit_info["parameter_selection_metric"], "measurement_mse")
        self.assertEqual(fit_info["parameter_selection_unit"], "scenario")
        self.assertEqual(fit_info["parameter_selection_source"], "training_scenario_kfold")
        self.assertFalse(fit_info["parameter_selection_uses_localisation_metrics"])

    def test_lasso_records_leak_vector_selection_when_truth_is_supplied(self):
        solver = LassoSolver(lambda_range=(1e-6, 1e-3), n_lambdas=3, cv_folds=2, verbose=0)

        fit_info = solver.fit(self.A, self.y_train, x_train=self.x_train)

        self.assertEqual(fit_info["parameter_selection_metric"], "leak_vector_mse")


if __name__ == "__main__":
    unittest.main()
