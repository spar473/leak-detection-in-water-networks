import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import compare_lasso_ridge_classification as comparison  # noqa: E402
from generate_core_dataset import choose_sensor_nodes, validate_sensitivity_matrix  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def load_comparison_dependencies():
    comparison.load_runtime_dependencies()


def test_ordinary_least_squares_remains_unconstrained():
    A = np.array([[1.0, 1.0], [0.0, 1.0]])
    y = np.array([0.0, 1.0])

    result = comparison.solve_ordinary_least_squares(A, y)

    np.testing.assert_allclose(result, np.array([-1.0, 1.0]), atol=1e-12)
    np.testing.assert_allclose(A @ result, y, atol=1e-12)


def test_fixed_support_nonnegative_fit_uses_nnls_boundary_solution():
    A = np.array([[1.0, 1.0], [0.0, 1.0]])
    y = np.array([0.0, 1.0])

    result = comparison.solve_fixed_support_least_squares(A, y, non_negative=True)

    assert np.all(result >= 0.0)
    np.testing.assert_allclose(result, np.array([0.0, 0.5]), atol=1e-12)


def test_source_sensor_exclusion_applies_to_all_eligible_sensors():
    rng = np.random.default_rng(7)

    sensors = choose_sensor_nodes(5, 0, "random", rng, allow_source_sensor=False)

    assert sensors == [1, 2, 3, 4]
    with pytest.raises(ValueError, match="larger than"):
        choose_sensor_nodes(5, 5, "random", rng, allow_source_sensor=False)


def test_sensitivity_validation_rejects_extreme_column():
    A = np.array([[0.0, 1.0, 2.0, 1e8], [0.0, 1.0, 2.0, 1e8]])

    with pytest.raises(RuntimeError, match="extreme column"):
        validate_sensitivity_matrix(
            A,
            np.array([10.0, 9.0]),
            leak_max=0.01,
            leak_count=1,
            max_abs_residual=1000.0,
            max_column_norm_ratio=100.0,
        )


def test_zero_noise_is_exactly_zero():
    rows = __import__("generate_core_dataset").build_rows(
        demands=np.zeros(2),
        leak_vectors=np.array([[0.0, 0.1]]),
        sensor_nodes=[1],
        A=np.array([[0.0, 2.0]]),
        noise_scale=0.0,
        rng=np.random.default_rng(11),
    )

    assert rows.loc[0, "head_noisy_1"] == rows.loc[0, "head_1"]
