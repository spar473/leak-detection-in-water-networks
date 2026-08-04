"""Guards the model-mismatch contract: theta_true must never reach the design path.

If these tests fail, a "model mismatch" result silently becomes an ordinary
hydraulic-state-variation result, because the sensitivity matrix would have been
built from the same perturbed parameters that generated the observations.
"""

from __future__ import annotations

import numpy as np
import pytest
from research_pipeline.model_mismatch import (  # noqa: E402
    NominalParameters,
    TruthParameters,
    build_sensitivity,
    nominal_parameters_from_network,
    perturb_to_truth,
    scale_demands,
    simulate_observation,
)

from tests.pilot_fixtures import toy_water_network  # noqa: E402


def _nominal():
    return nominal_parameters_from_network(toy_water_network())


def test_design_path_rejects_the_perturbed_truth_parameters() -> None:
    network = toy_water_network()
    truth = perturb_to_truth(_nominal(), np.random.default_rng(1))

    with pytest.raises(TypeError, match="NominalParameters only"):
        build_sensitivity(network, truth, sensor_nodes=[1, 2])


def test_observation_path_rejects_the_nominal_parameters() -> None:
    network = toy_water_network()
    leak = np.zeros(network.num_nodes)
    leak[2] = 0.001

    with pytest.raises(TypeError, match="TruthParameters only"):
        simulate_observation(network, _nominal(), leak, sensor_nodes=[1, 2])


def test_the_two_roles_are_siblings_not_a_subclass_pair() -> None:
    """A subclass relationship would let isinstance() checks pass silently."""
    assert not issubclass(TruthParameters, NominalParameters)
    assert not issubclass(NominalParameters, TruthParameters)


def test_parameter_arrays_are_copied_and_immutable_so_paths_cannot_alias() -> None:
    network = toy_water_network()
    nominal = nominal_parameters_from_network(network)

    # Mutating the source network must not reach an already-built parameter set.
    original_roughness = float(nominal.roughness[0])
    network.params["roughness"][0] = 999.0
    assert float(nominal.roughness[0]) == original_roughness

    # And the stored arrays themselves are read-only.
    with pytest.raises(ValueError):
        nominal.roughness[0] = 1.0


def test_perturbation_changes_truth_without_touching_nominal() -> None:
    nominal = _nominal()
    roughness_before = np.array(nominal.roughness, copy=True)
    demands_before = np.array(nominal.demands, copy=True)

    truth = perturb_to_truth(nominal, np.random.default_rng(20260802))

    assert np.allclose(nominal.roughness, roughness_before)
    assert np.allclose(nominal.demands, demands_before)
    assert not np.allclose(truth.roughness, nominal.roughness)
    assert not np.allclose(truth.demands, nominal.demands)


def test_perturbed_demands_stay_balanced_and_positive() -> None:
    truth = perturb_to_truth(_nominal(), np.random.default_rng(5))

    assert np.isclose(float(np.sum(truth.demands)), 0.0, atol=1e-12)
    assert np.all(np.asarray(truth.demands)[1:] > 0.0)
    assert np.all(np.asarray(truth.roughness) > 0.0)
    assert np.all(np.asarray(truth.diameter) > 0.0)


def test_demand_perturbation_is_spatial_not_a_single_scalar_multiplier() -> None:
    """A scalar rescale would leave every node's share of total demand unchanged."""
    nominal = _nominal()
    truth = perturb_to_truth(nominal, np.random.default_rng(9), roughness_relative_sd=0.0, diameter_relative_sd=0.0)

    nominal_share = np.asarray(nominal.demands)[1:] / float(np.sum(np.asarray(nominal.demands)[1:]))
    truth_share = np.asarray(truth.demands)[1:] / float(np.sum(np.asarray(truth.demands)[1:]))

    assert not np.allclose(nominal_share, truth_share)


def test_scale_demands_preserves_the_parameter_role() -> None:
    nominal = _nominal()
    truth = perturb_to_truth(nominal, np.random.default_rng(3))

    assert isinstance(scale_demands(nominal, 1.2), NominalParameters)
    assert isinstance(scale_demands(truth, 1.2), TruthParameters)


def test_mismatched_observation_differs_from_the_matched_one() -> None:
    """The end-to-end point: y from theta_true is not y from theta_nominal."""
    network = toy_water_network()
    nominal = _nominal()
    truth = perturb_to_truth(nominal, np.random.default_rng(20260802))
    sensors = [1, 2, 3]
    leak = np.zeros(network.num_nodes)
    leak[4] = 0.002

    mismatched = simulate_observation(network, truth, leak, sensors)
    # Build a matched observation by relabelling the nominal set as the truth role.
    matched_truth = TruthParameters(
        roughness=nominal.roughness,
        diameter=nominal.diameter,
        length=nominal.length,
        demands=nominal.demands,
    )
    matched = simulate_observation(network, matched_truth, leak, sensors)

    assert mismatched["converged"]
    assert matched["converged"]
    assert not np.allclose(mismatched["y"], matched["y"])


def test_design_sensitivity_depends_only_on_nominal_parameters() -> None:
    """Two different truths must produce byte-identical design matrices."""
    network = toy_water_network()
    nominal = _nominal()
    sensors = [1, 2, 3]

    first = build_sensitivity(network, nominal, sensor_nodes=sensors)
    second = build_sensitivity(network, nominal, sensor_nodes=sensors)

    # Perturbing truth in between changes nothing about the design path.
    perturb_to_truth(nominal, np.random.default_rng(1))
    perturb_to_truth(nominal, np.random.default_rng(2))
    third = build_sensitivity(network, nominal, sensor_nodes=sensors)

    assert np.array_equal(first["A"], second["A"])
    assert np.array_equal(first["A"], third["A"])
    assert first["A"].shape == (len(sensors), network.num_nodes)
