import pytest

from p4p.low_flow_passive import (
    DEFAULT_NOISE_STD_M,
    run_leak_threshold_for_sensor_budget,
    run_low_flow_passive_comparison,
    run_network_sensor_budget,
    run_noise_free_sensor_budget,
)
from p4p.titahi_bay import DEMAND_CASE_POPULATION_SCALED, SENSOR_NODES


@pytest.fixture(scope="module")
def result():
    return run_low_flow_passive_comparison(true_node=27, replicates=8, seed=19)


@pytest.fixture(scope="module")
def budget_result():
    return run_network_sensor_budget(replicates_per_node=2, max_additional_sensors=2, seed=29)


def test_low_flow_comparison_uses_fixed_population_scaled_conditions(result):
    conditions = result["conditions"]
    assert conditions["demand_case"] == DEMAND_CASE_POPULATION_SCALED
    assert conditions["known_leak_magnitude_lps"] == pytest.approx(0.005)
    assert conditions["fixed_noise_std_m"] == pytest.approx(DEFAULT_NOISE_STD_M)
    assert conditions["nominal_dma_demand_lps"] == pytest.approx(16.43125)
    assert conditions["replicates"] == 8


def test_both_requested_placement_rules_are_applied(result):
    representative = result["representative_first_replicate"]
    top_sensor = representative["top_candidate"]["selected_sensor_node"]
    assert top_sensor == representative["initial"]["top_five"][0]["node"]
    assert representative["top_candidate"]["co_located_with_initial_sensor"] == (
        top_sensor in SENSOR_NODES
    )
    assert representative["pair_separation"]["selected_sensor_node"] not in SENSOR_NODES
    assert set(result["strategies"]) == {"initial_12", "pair_separation", "top_candidate"}


def test_detected_only_never_contains_more_trials_than_unconditional(result):
    for strategy in result["strategies"].values():
        detected_only = strategy["detected_only"]
        if detected_only is not None:
            assert detected_only["trials"] <= strategy["all_trials"]["trials"]


def test_low_flow_comparison_is_repeatable():
    first = run_low_flow_passive_comparison(true_node=27, replicates=3, seed=23)
    second = run_low_flow_passive_comparison(true_node=27, replicates=3, seed=23)
    assert first == second


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"true_node": 0}, "true_node"),
        ({"replicates": 0}, "replicates"),
        ({"seed": -1}, "seed"),
        ({"leak_lps": 0}, "leak_lps"),
        ({"false_alarm_probability": 1}, "false_alarm_probability"),
    ],
)
def test_low_flow_comparison_rejects_invalid_inputs(kwargs, message):
    with pytest.raises(ValueError, match=message):
        run_low_flow_passive_comparison(**{"true_node": 27, **kwargs})


def test_network_budget_covers_every_truth_node_and_requested_budget(budget_result):
    conditions = budget_result["conditions"]
    assert conditions["truth_nodes"] == list(range(1, 45))
    assert conditions["total_trials_per_budget"] == 88
    assert [row["additional_sensors"] for row in budget_result["sensor_budget_curve"]] == [0, 1, 2]


def test_network_budget_never_colocates_temporary_sensors(budget_result):
    assert not budget_result["conditions"]["temporary_sensor_co_location_allowed"]
    for step in budget_result["selection_counts_by_step"]:
        assert sum(row["count"] for row in step["counts"]) == 88
        assert all(row["node"] not in SENSOR_NODES for row in step["counts"])


def test_network_budget_detection_percentage_is_well_scaled(budget_result):
    realised = budget_result["detection_before_temporary_placement"]["realised_power_pct"]
    assert 0 <= realised <= 100


def test_network_budget_is_repeatable():
    first = run_network_sensor_budget(replicates_per_node=1, max_additional_sensors=1, seed=31)
    second = run_network_sensor_budget(replicates_per_node=1, max_additional_sensors=1, seed=31)
    assert first == second


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"replicates_per_node": 0}, "replicates_per_node"),
        ({"max_additional_sensors": 33}, "max_additional_sensors"),
        ({"top_three_target": 0}, "top_three_target"),
        ({"within_500m_target": 1.1}, "within_500m_target"),
        ({"required_node_coverage": 0}, "required_node_coverage"),
    ],
)
def test_network_budget_rejects_invalid_inputs(kwargs, message):
    with pytest.raises(ValueError, match=message):
        run_network_sensor_budget(**kwargs)


def test_noise_free_budget_is_all_node_deterministic_control():
    result = run_noise_free_sensor_budget(max_additional_sensors=2)
    assert result["conditions"]["measurement_noise_std_m"] == 0.0
    assert result["conditions"]["truth_nodes"] == list(range(1, 45))
    assert [row["additional_sensors"] for row in result["sensor_budget_curve"]] == [0, 1, 2]
    assert all(row["all_nodes"]["trials"] == 44 for row in result["sensor_budget_curve"])
    for step in result["selection_counts_by_step"]:
        assert sum(row["count"] for row in step["counts"]) == 44
        assert all(row["node"] not in SENSOR_NODES for row in step["counts"])


def test_leak_threshold_search_uses_fixed_sensor_budget_and_ascending_grid():
    result = run_leak_threshold_for_sensor_budget(
        additional_sensors=2,
        magnitudes_lps=(0.005, 0.01),
        replicates_per_node=1,
        seed=37,
    )
    assert result["conditions"]["additional_sensors"] == 2
    assert result["conditions"]["trials_per_magnitude"] == 44
    assert [row["leak_lps"] for row in result["by_magnitude_ascending"]] == [0.005, 0.01]


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"additional_sensors": 33}, "additional_sensors"),
        ({"magnitudes_lps": ()}, "magnitudes_lps"),
        ({"magnitudes_lps": (0.01, 0.005)}, "strictly ascending"),
        ({"exact_target": 0}, "exact_target"),
    ],
)
def test_leak_threshold_search_rejects_invalid_inputs(kwargs, message):
    with pytest.raises(ValueError, match=message):
        run_leak_threshold_for_sensor_budget(**kwargs)
