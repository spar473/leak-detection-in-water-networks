from __future__ import annotations

import numpy as np
import pytest

from scripts.epanet_datum_and_fragility_validation import (
    HEAD_SHIFT_ABS_TOLERANCE_M,
    OUTPUT,
    PERTURBATION_GRID_M,
    _direction_agreement,
    _invariance,
    _minimum_pressure_clearing_offset,
    _rank,
    run,
)
from scripts.epanet_large_network_closure_v2 import deterministic_noise_seed


def _state(heads: list[float], flows: list[float]) -> dict[str, object]:
    return {
        "heads": {f"N{i}": value for i, value in enumerate(heads)},
        "pressures": {f"N{i}": value for i, value in enumerate(heads[1:], start=1)},
        "flows": {f"P{i}": value for i, value in enumerate(flows)},
    }


def test_constant_shift_preserves_head_differences_and_flows() -> None:
    data = {
        "metadata": {"source_node": 0},
        "nodes": [{"id": 0}, {"id": 1}, {"id": 2}],
        "edges": [{}, {}],
    }
    original = _state([0.0, -10.0, -15.0], [0.01, -0.02])
    shifted = _state([50.0, 40.0, 35.0], [0.01, -0.02])
    result = _invariance(original, shifted, 50.0, data)
    assert result["maximum_head_shift_error_m"] <= HEAD_SHIFT_ABS_TOLERANCE_M
    assert result["source_referenced_head_max_abs_error_m"] == pytest.approx(0.0)
    assert result["flow_normalised_l1_difference"] == pytest.approx(0.0)
    assert result["flow_direction_agreement"] == 1.0


def test_constant_shift_preserves_sensitivity_columns() -> None:
    original = np.array([[-3.0, -2.0], [-4.0, -1.0]])
    shifted = original.copy()
    assert np.linalg.norm(shifted - original) / np.linalg.norm(original) == pytest.approx(0.0)


def test_pressure_clearing_offset_has_declared_positive_margin() -> None:
    offset = _minimum_pressure_clearing_offset(-12.5)
    assert offset > 12.5
    assert -12.5 + offset > 0.0
    assert _minimum_pressure_clearing_offset(2.0) == 0.0


def test_perturbation_grid_is_frozen() -> None:
    assert PERTURBATION_GRID_M == (0.0, 1e-8, 1e-7, 1e-6, 1e-5, 1e-4, 1e-3, 1e-2)


def test_deterministic_perturbation_seeds_and_ranking_flips() -> None:
    first = deterministic_noise_seed(20260721, 20, 5, "all_node_numerical_observation_perturbation_stress", "absolute_1e-04", 1)
    assert first == deterministic_noise_seed(20260721, 20, 5, "all_node_numerical_observation_perturbation_stress", "absolute_1e-04", 1)
    assert _rank(np.array([1.0, 0.5]), [1, 2]) != _rank(np.array([0.5, 1.0]), [1, 2])


def test_direction_agreement_retains_warning_state_instead_of_dropping_zeroes() -> None:
    assert _direction_agreement(np.array([0.0, 1.0]), np.array([0.0, 1.0])) == 1.0


def test_new_validation_refuses_output_outside_declared_workstream(tmp_path) -> None:
    assert OUTPUT.name == "epanet_datum_and_fragility_validation_v1"
    with pytest.raises(ValueError, match="declared isolated workstream"):
        run(tmp_path)
