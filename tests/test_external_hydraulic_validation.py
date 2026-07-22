from __future__ import annotations

import copy
import math

from scripts.validate_external_hydraulics import (
    EPANET_DIAMETER_EXPONENT,
    EPANET_HW_CONSTANT,
    LOCAL_DIAMETER_EXPONENT,
    LOCAL_HW_CONSTANT,
    MICRO_DIAMETER_M,
    MICRO_LENGTH_M,
    MICRO_ROUGHNESS,
    evaluate_canonical_gate,
    evaluate_micro_gate,
    hazen_williams_resistance,
    micro_analytic_values,
)


def passing_metrics() -> dict[str, object]:
    return {
        "inventory_exact": True,
        "local_converged": True,
        "epanet_converged": True,
        "finite_results": True,
        "max_demand_abs_error_m3s": 0.0,
        "source_supply_abs_error_m3s": 0.0,
        "max_local_flow_analytic_abs_error_m3s": 0.0,
        "max_epanet_flow_analytic_abs_error_m3s": 0.0,
        "max_local_head_analytic_abs_error_m": 0.0,
        "max_epanet_head_analytic_abs_error_m": 0.0,
        "sign_mapping_exact": True,
    }


def test_micro_flow_and_head_sign_mapping_is_explicit() -> None:
    analytic = micro_analytic_values()
    assert analytic["flow_epanet_m3s"] == {"P0": 0.003, "P1": 0.002}
    assert analytic["flow_local_m3s"] == {"P0": -0.003, "P1": -0.002}
    assert analytic["head_local_raw_m"]["N1"] > 0.0
    assert analytic["head_epanet_relative_m"]["N1"] < 0.0
    assert analytic["head_local_raw_m"]["N2"] > analytic["head_local_raw_m"]["N1"]
    assert analytic["head_epanet_relative_m"]["N2"] < analytic["head_epanet_relative_m"]["N1"]


def test_known_resistance_ratio_matches_frozen_formula() -> None:
    local = hazen_williams_resistance(
        constant=LOCAL_HW_CONSTANT,
        diameter_exponent=LOCAL_DIAMETER_EXPONENT,
        length_m=MICRO_LENGTH_M,
        diameter_m=MICRO_DIAMETER_M,
        roughness=MICRO_ROUGHNESS,
    )
    epanet = hazen_williams_resistance(
        constant=EPANET_HW_CONSTANT,
        diameter_exponent=EPANET_DIAMETER_EXPONENT,
        length_m=MICRO_LENGTH_M,
        diameter_m=MICRO_DIAMETER_M,
        roughness=MICRO_ROUGHNESS,
    )
    expected = (LOCAL_HW_CONSTANT / EPANET_HW_CONSTANT) * MICRO_DIAMETER_M**0.001
    assert math.isclose(local / epanet, expected, rel_tol=1e-14, abs_tol=0.0)
    assert math.isclose(local / epanet, 0.9979806581969287, rel_tol=1e-14, abs_tol=0.0)


def test_micro_gate_accepts_only_complete_passing_metrics() -> None:
    passed, checks = evaluate_micro_gate(passing_metrics())
    assert passed
    assert all(checks.values())


def test_micro_gate_rejects_error_above_preregistered_threshold() -> None:
    metrics = copy.deepcopy(passing_metrics())
    metrics["max_epanet_head_analytic_abs_error_m"] = 1.01e-5
    passed, checks = evaluate_micro_gate(metrics)
    assert not passed
    assert not checks["epanet_head_analytic_error"]


def canonical_passing_metrics() -> dict[str, object]:
    return {
        "inventory_exact": True,
        "local_converged": True,
        "epanet_converged": True,
        "finite_results": True,
        "local_max_continuity_abs_error_m3s": 0.0,
        "epanet_max_continuity_abs_error_m3s": 0.0,
        "source_supply_abs_error_m3s": 0.0,
        "head_normalised_mae": 0.005,
        "head_normalised_max_error": 0.01,
        "flow_normalised_l1_error": 0.005,
        "active_flow_direction_agreement": 1.0,
    }


def test_canonical_gate_uses_all_preregistered_thresholds() -> None:
    passed, checks = evaluate_canonical_gate(canonical_passing_metrics())
    assert passed
    assert all(checks.values())

    metrics = canonical_passing_metrics()
    metrics["flow_normalised_l1_error"] = 0.0100001
    passed, checks = evaluate_canonical_gate(metrics)
    assert not passed
    assert not checks["flow_normalised_l1_error"]
