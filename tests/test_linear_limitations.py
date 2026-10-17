import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from research_pipeline.linear_limitations import (  # noqa: E402
    calibration_metrics,
    incidence_difference_matrix,
    oracle_linear_fit,
    ranking_confidence,
    solve_graph_fused_lasso,
    solve_huber_ridge,
)


def test_graph_fused_lasso_recovers_nonnegative_connected_signal():
    A = np.eye(4)
    y = np.array([0.0, 1.0, 0.9, 0.0])
    D = incidence_difference_matrix(4, [(0, 1), (1, 2), (2, 3)])
    estimate = solve_graph_fused_lasso(A, y, D, alpha=0.01, gamma=0.05)

    assert np.all(estimate >= 0.0)
    assert estimate[1] > estimate[0]
    assert estimate[2] > estimate[3]
    assert abs(estimate[1] - estimate[2]) < abs(y[1] - y[2])


def test_huber_ridge_resists_single_large_sensor_outlier():
    A = np.array([[1.0, 0.0], [1.0, 0.0], [1.0, 0.0], [0.0, 1.0]])
    y = np.array([1.0, 1.0, 20.0, 0.0])
    robust = solve_huber_ridge(A, y, alpha=1e-6, delta=1.0)
    ordinary = np.linalg.lstsq(A, y, rcond=None)[0]

    assert abs(robust[0] - 1.0) < abs(ordinary[0] - 1.0)
    assert np.all(robust >= 0.0)


def test_oracle_linear_fit_uses_only_supplied_support():
    A = np.array([[1.0, 0.0, 1.0], [0.0, 1.0, 1.0]])
    observed = np.array([0.3, 0.7])
    fit = oracle_linear_fit(A, observed, (0, 1))

    np.testing.assert_allclose(fit.rates, [0.3, 0.7], atol=1e-8)
    assert fit.residual_norm < 1e-8


def test_confidence_and_calibration_metrics_are_well_formed():
    first, second, margin = ranking_confidence(np.array([0.0, 0.8, 0.2]), [1, 2])
    metrics = calibration_metrics(np.array([0.9, 0.2]), np.array([1, 0]))

    assert (first, second) == (0.8, 0.2)
    assert 0.0 <= margin <= 1.0
    assert metrics["brier_score"] < 0.1
    assert 0.0 <= metrics["expected_calibration_error"] <= 1.0
