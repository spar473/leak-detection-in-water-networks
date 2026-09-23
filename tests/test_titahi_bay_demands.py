import numpy as np
import pytest

from p4p.forward import HydraulicSolver
from p4p.titahi_bay import (
    DEMAND_CASE_ORIGINAL,
    DEMAND_CASE_POPULATION_SCALED,
    DEMANDS,
    FOLLOWUP_LEAK_FRACTIONS_OF_DMA_DEMAND,
    FOLLOWUP_LEAK_MAGNITUDES_LPS,
    POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS,
    POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS,
    REGIONAL_RESIDENTIAL_USE_L_PER_PERSON_DAY,
    TITAHI_BAY_2023_CENSUS_POPULATION,
    build_titahi_bay_network,
    population_scaled_titahi_bay_demands,
    titahi_bay_demands,
    titahi_bay_hourly_demands,
)


def test_original_demand_case_is_unchanged():
    np.testing.assert_array_equal(titahi_bay_demands(DEMAND_CASE_ORIGINAL), np.asarray(DEMANDS))
    np.testing.assert_array_equal(build_titahi_bay_network().demands, np.asarray(DEMANDS))


def test_population_scaled_case_has_declared_total_and_preserves_spatial_proportions():
    original = np.asarray(DEMANDS, dtype=float)
    scaled = population_scaled_titahi_bay_demands()
    expected_total_m3_s = (
        TITAHI_BAY_2023_CENSUS_POPULATION * REGIONAL_RESIDENTIAL_USE_L_PER_PERSON_DAY / (1000.0 * 86400.0)
    )

    assert np.sum(scaled[1:]) == pytest.approx(expected_total_m3_s)
    assert np.sum(scaled) == pytest.approx(0.0, abs=1e-15)
    np.testing.assert_allclose(scaled[1:] / np.sum(scaled[1:]), original[1:] / np.sum(original[1:]))


def test_population_scaled_hourly_case_preserves_its_average_and_balance():
    expected = titahi_bay_demands(DEMAND_CASE_POPULATION_SCALED)
    multipliers, hourly_demands = titahi_bay_hourly_demands(DEMAND_CASE_POPULATION_SCALED)

    assert np.mean(multipliers) == pytest.approx(1.0)
    np.testing.assert_allclose(np.mean(hourly_demands, axis=0), expected)
    np.testing.assert_allclose(np.sum(hourly_demands, axis=1), 0.0, atol=1e-15)


def test_population_scaled_network_converges_with_finite_nontrivial_heads():
    network = build_titahi_bay_network(DEMAND_CASE_POPULATION_SCALED)
    result = HydraulicSolver(network, tolerance=1e-8).solve()

    assert result["converged"]
    assert result["residual"] < 1e-8
    assert np.all(np.isfinite(result["heads"]))
    assert np.ptp(result["heads"]) > 1.0


def test_followup_leaks_are_population_demand_fractions_and_fit_inside_bounds():
    expected = np.asarray(FOLLOWUP_LEAK_FRACTIONS_OF_DMA_DEMAND) * (
        POPULATION_SCALED_NOMINAL_DMA_DEMAND_LPS
    )

    np.testing.assert_allclose(FOLLOWUP_LEAK_MAGNITUDES_LPS, expected)
    assert FOLLOWUP_LEAK_FRACTIONS_OF_DMA_DEMAND == (0.01, 0.02, 0.03)
    assert 1000.0 * POPULATION_SCALED_NONLINEAR_MAGNITUDE_BOUNDS[1] > max(expected)


def test_unknown_demand_case_is_rejected():
    with pytest.raises(ValueError, match="unknown demand_case"):
        titahi_bay_demands("field_calibrated")
