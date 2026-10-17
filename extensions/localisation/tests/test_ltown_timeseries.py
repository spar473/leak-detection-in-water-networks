from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import wntr

from p4p.evaluation import (
    evaluate_node_localization,
    extract_truth_leak_events,
    node_distance_wntr,
)
from p4p.ltown import LtownHydraulicModel, load_ltown, read_scada_csv, resample_hourly
from p4p.timeseries import (
    bootstrap_node_uncertainty,
    calibrate_change_detector,
    calibrate_node_top_k,
    detect_leak_events,
    fit_demand_regression_baseline,
    fit_hourly_baseline,
    localize_node_event,
)


def make_network():
    network = wntr.network.WaterNetworkModel()
    network.add_reservoir("source", base_head=100.0)
    network.add_junction("n1", base_demand=0.001, elevation=0.0)
    network.add_junction("n2", base_demand=0.001, elevation=0.0)
    network.add_junction("n3", base_demand=0.001, elevation=0.0)
    network.add_pipe("p1", "source", "n1", length=100.0, diameter=0.3, roughness=120.0)
    network.add_pipe("p2", "n1", "n2", length=200.0, diameter=0.3, roughness=120.0)
    network.add_pipe("p3", "n2", "n3", length=300.0, diameter=0.3, roughness=120.0)
    return network


def write_ltown_fixture(tmp_path):
    wntr.network.write_inpfile(make_network(), tmp_path / "L-TOWN.inp")
    index = pd.date_range("2018-01-01", periods=24, freq="5min")
    tables = {
        "Demands": pd.DataFrame({"n1": 3600.0, "n2": 3600.0}, index=index),
        "Flows": pd.DataFrame({"p1": 10.0}, index=index),
        "Pressures": pd.DataFrame({"n1": 90.0, "n2": 80.0}, index=index),
        "Levels": pd.DataFrame({"tank": 1.0}, index=index),
        "Leakages": pd.DataFrame({"p2": np.r_[np.zeros(12), np.ones(12)]}, index=index),
    }
    for suffix, frame in tables.items():
        frame.to_csv(tmp_path / f"2018_SCADA_{suffix}.csv" if suffix != "Leakages" else tmp_path / "2018_Leakages.csv")


def test_scada_loading_and_hourly_rate_resampling(tmp_path):
    write_ltown_fixture(tmp_path)
    raw = read_scada_csv(tmp_path / "2018_SCADA_Demands.csv")
    hourly = resample_hourly(raw)
    assert list(hourly["n1"]) == [3600.0, 3600.0]

    data = load_ltown(tmp_path, 2018, include_truth=True)
    assert data.demands_lph.shape == (2, 2)
    assert data.leakages_m3h is not None
    assert data.leakages_m3h.iloc[0, 0] == 0.0
    assert data.leakages_m3h.iloc[1, 0] == 1.0


def test_scada_loader_rejects_duplicate_timestamps(tmp_path):
    path = tmp_path / "duplicate.csv"
    pd.DataFrame({"Timestamp": ["2018-01-01", "2018-01-01"], "n1": [1, 2]}).to_csv(path, index=False)
    with pytest.raises(ValueError, match="duplicate"):
        read_scada_csv(path)


def test_scada_loader_accepts_battledim_decimal_comma_format(tmp_path):
    path = tmp_path / "battledim.csv"
    path.write_text("Timestamp;n1;n2\n2018-01-01 00:00:00;40,83;112,23\n", encoding="utf-8")
    frame = read_scada_csv(path)
    assert frame.iloc[0].to_dict() == pytest.approx({"n1": 40.83, "n2": 112.23})


def test_wntr_adapter_runs_baseline_and_nodal_leak(tmp_path):
    wntr.network.write_inpfile(make_network(), tmp_path / "L-TOWN.inp")
    model = LtownHydraulicModel(tmp_path / "L-TOWN.inp", demand_model="DD")
    timestamp = pd.Timestamp("2018-01-01 00:00")
    baseline = model.simulate(timestamp, pressure_nodes=["n1", "n2"], flow_links=["p1"])
    leaked = model.simulate(
        timestamp,
        pressure_nodes=["n1", "n2"],
        flow_links=["p1"],
        leak_node="n2",
        leak_m3h=2.0,
    )
    assert leaked["pressure_m"]["n2"] < baseline["pressure_m"]["n2"]
    assert leaked["flow_m3h"]["p1"] > baseline["flow_m3h"]["p1"]


def test_hourly_baseline_detects_persistent_flow_and_pressure_event():
    calibration_index = pd.date_range("2018-01-01", periods=24 * 14, freq="h")
    calibration = pd.DataFrame({"flow": 10.0, "pressure": 50.0}, index=calibration_index)
    baseline = fit_hourly_baseline(calibration, minimum_scale=0.1)

    test_index = pd.date_range("2018-01-15", periods=12, freq="h")
    observed = pd.DataFrame({"flow": 10.0, "pressure": 50.0}, index=test_index)
    observed.loc[test_index[4:9], "flow"] = 11.0
    observed.loc[test_index[4:9], "pressure"] = 49.0
    events = detect_leak_events(
        observed,
        baseline,
        flow_columns=["flow"],
        pressure_columns=["pressure"],
        flow_threshold=4.0,
        pressure_threshold=4.0,
        persistence=3,
    )
    assert len(events) == 1
    assert events[0].start == test_index[4]
    assert events[0].detected_at == test_index[6]


def test_demand_baseline_and_change_detector_are_frozen_before_evaluation():
    index = pd.date_range("2018-01-01", periods=24 * 21, freq="h")
    demand = pd.DataFrame({"demand": np.tile(np.arange(24), 21)}, index=index, dtype=float)
    signals = pd.DataFrame(
        {"flow": 2.0 * demand["demand"] + 10.0, "pressure": 80.0 - demand["demand"]},
        index=index,
    )
    regression = fit_demand_regression_baseline(demand, signals, alpha=0.0)
    assert np.max(np.abs(regression.predict(demand) - signals).to_numpy()) < 1e-10

    residuals = signals - regression.predict(demand)
    leakages = pd.DataFrame({"p1": 0.0}, index=index)
    event_start = index[-48]
    event_end = index[-25]
    leakages.loc[event_start:event_end, "p1"] = 1.0
    residuals.loc[event_start:event_end, "flow"] += 2.0
    residuals.loc[event_start:event_end, "pressure"] -= 2.0
    truths = extract_truth_leak_events(leakages)
    detector = calibrate_change_detector(
        residuals,
        leakages,
        truths,
        flow_columns=["flow"],
        pressure_columns=["pressure"],
        minimum_scale=0.1,
        lag_hours_values=(1, 3),
        flow_thresholds=(1.0,),
        pressure_thresholds=(1.0,),
        persistence_values=(1,),
        merge_gap_values=(1,),
    )
    assert detector.lag_hours in (1, 3)
    assert detector.calibration_metrics["true_positives"] == 1
    assert len(detector.detect(residuals)) == 1


class FakeHydraulicModel:
    junction_names = ["n1", "n2"]

    def simulate(
        self,
        timestamp,
        *,
        pressure_nodes,
        flow_links=(),
        demands_lph=None,
        levels_m=None,
        leak_node=None,
        leak_m3h=0.0,
    ):
        del timestamp, demands_lph, levels_m
        pressure = pd.Series(50.0, index=pressure_nodes)
        flow = pd.Series(10.0, index=flow_links)
        if leak_node == "n1":
            pressure += pd.Series({pressure_nodes[0]: -leak_m3h, pressure_nodes[1]: -0.2 * leak_m3h})
        elif leak_node == "n2":
            pressure += pd.Series({pressure_nodes[0]: -0.2 * leak_m3h, pressure_nodes[1]: -leak_m3h})
        if leak_node is not None:
            flow += leak_m3h
        return {"pressure_m": pressure, "flow_m3h": flow}


def test_node_localisation_nonlinear_rerank_and_bootstrap():
    index = pd.date_range("2018-01-01", periods=3, freq="h")
    model = FakeHydraulicModel()
    demands = pd.DataFrame({"n1": 100.0}, index=index)
    pressures = pd.DataFrame(index=index, columns=["s1", "s2"], dtype=float)
    flows = pd.DataFrame(index=index, columns=["f1"], dtype=float)
    for timestamp in index:
        simulation = model.simulate(
            timestamp,
            pressure_nodes=["s1", "s2"],
            flow_links=["f1"],
            leak_node="n2",
            leak_m3h=3.0,
        )
        pressures.loc[timestamp] = simulation["pressure_m"] + 0.4
        flows.loc[timestamp] = simulation["flow_m3h"] - 0.3

    result = localize_node_event(
        model,
        pressures,
        demands,
        observed_flows_m3h=flows,
        pressure_bias_m=pd.DataFrame(0.4, index=index, columns=pressures.columns),
        flow_bias_m3h=pd.DataFrame(-0.3, index=index, columns=flows.columns),
        pressure_std_m=0.1,
        flow_std_m3h=0.1,
        fd_step_m3h=1.0,
        magnitude_bounds_m3h=(0.0, 5.0),
        nonlinear_top_n=2,
    )
    assert result.best_node == "n2"
    assert result.best_magnitude_m3h == pytest.approx(3.0, abs=1e-3)
    assert all(candidate.stage == "nonlinear" for candidate in result.candidates)

    uncertainty = bootstrap_node_uncertainty(
        result,
        np.zeros((4, result.observation_count)),
        n_bootstrap=10,
        confidence=0.9,
        seed=1,
    )
    assert uncertainty["candidate_set"] == ["n2"]
    assert uncertainty["magnitude_interval_m3h"] == pytest.approx([3.0, 3.0])


def test_node_top_k_calibration():
    calibration = calibrate_node_top_k(
        [["n1", "n2", "n3"], ["n1", "n2", "n3"], ["n2", "n1", "n3"]],
        ["n1", "n2", "n1"],
        coverage=0.5,
    )
    assert calibration["k"] == 2
    assert calibration["calibration_coverage"] == 1.0


def test_truth_extraction_and_nodal_localisation_evaluation():
    index = pd.date_range("2019-01-01", periods=5, freq="h")
    leakages = pd.DataFrame({"p2": [0.0, 1.0, 2.0, 0.0, 0.0]}, index=index)
    truths = extract_truth_leak_events(leakages)
    assert len(truths) == 1
    assert truths[0].start == index[1]
    assert truths[0].end == index[2]
    assert truths[0].max_flow_m3h == 2.0

    network = make_network()
    assert node_distance_wntr(network, "n2", "n2") == 0.0
    assert node_distance_wntr(network, "n1", "n3") == pytest.approx(500.0)
    metrics = evaluate_node_localization(["n2", "n1", "n3"], "n1", network, candidate_set_size=2)
    assert metrics["predicted_node"] == "n2"
    assert metrics["distance_m"] == pytest.approx(200.0)
    assert metrics["true_node_rank"] == 2
    assert metrics["candidate_contains_truth"]
