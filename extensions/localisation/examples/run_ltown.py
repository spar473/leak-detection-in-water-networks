"""Run the hourly L-Town detector and an optional synthetic nodal localiser."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from p4p.evaluation import evaluate_node_localization, extract_truth_leak_events
from p4p.ltown import LtownHydraulicModel, load_ltown
from p4p.timeseries import (
    calibrate_change_detector,
    evaluate_detection_times,
    fit_demand_regression_baseline,
    localize_node_event,
)


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data_dir", type=Path, help="Folder containing the external BattLeDIM files")
    parser.add_argument("--localize", action="store_true", help="Run the expensive all-junction nodal test")
    parser.add_argument("--evaluate", action="store_true", help="Reveal 2019 leak truth after predictions")
    parser.add_argument("--true-node", help="Synthetic leak junction; default is a deterministic non-sensor junction")
    parser.add_argument("--localization-time", help="Synthetic leak start; default is the middle 2019 hour")
    parser.add_argument("--leak-m3h", type=float, default=20.0)
    parser.add_argument("--window-hours", type=int, default=1)
    parser.add_argument("--nonlinear-top-n", type=int, default=0, help="Opt-in nonlinear reranking count")
    parser.add_argument("--jobs", type=int, default=1, help="Parallel workers for all-node finite differences")
    parser.add_argument("--candidate-set-size", type=int, default=10)
    return parser.parse_args()


def main():
    args = parse_args()
    if (
        args.window_hours < 1
        or args.nonlinear_top_n < 0
        or args.candidate_set_size < 1
        or args.jobs == 0
        or args.leak_m3h <= 0.0
    ):
        raise SystemExit("window hours and candidate set size must be positive; nonlinear top-n must be non-negative")

    training = load_ltown(args.data_dir, 2018, hourly=True, include_truth=True)
    evaluation = load_ltown(args.data_dir, 2019, hourly=True, include_truth=False)
    training_signals = pd.concat([training.flows_m3h, training.pressures_m], axis=1)
    evaluation_signals = pd.concat([evaluation.flows_m3h, evaluation.pressures_m], axis=1)
    training_inputs = pd.concat([training.demands_lph, training.levels_m], axis=1)
    evaluation_inputs = pd.concat([evaluation.demands_lph, evaluation.levels_m], axis=1)
    minimum_scale = pd.Series(
        {**{column: 1.0 for column in training.flows_m3h}, **{column: 0.1 for column in training.pressures_m}}
    )
    normal_hours = training.leakages_m3h.fillna(0.0).sum(axis=1) <= 0.0
    demand_baseline = fit_demand_regression_baseline(
        training_inputs.loc[normal_hours],
        training_signals.loc[normal_hours],
    )
    training_residuals = training_signals - demand_baseline.predict(training_inputs)
    evaluation_residuals = evaluation_signals - demand_baseline.predict(evaluation_inputs)
    training_truths = extract_truth_leak_events(training.leakages_m3h)
    detector = calibrate_change_detector(
        training_residuals,
        training.leakages_m3h,
        training_truths,
        flow_columns=list(training.flows_m3h.columns),
        pressure_columns=list(training.pressures_m.columns),
        minimum_scale=minimum_scale,
    )
    alarms = detector.detect(evaluation_residuals)

    output = {
        "dataset": "BattLeDIM L-Town",
        "training_year": 2018,
        "evaluation_year": 2019,
        "frequency": "hourly means",
        "normal_model": "Ridge(demands + tank level) with lagged residual changes",
        "detector_calibration": detector.summary(),
        "detected_events": len(alarms),
        "alarms": [
            {
                "start": event.start.isoformat(),
                "detected_at": event.detected_at.isoformat(),
                "end": event.end.isoformat(),
                "score": event.score,
            }
            for event in alarms
        ],
        "localisations": [],
    }

    if args.localize:
        model = LtownHydraulicModel(evaluation.inp_path)
        eligible_truth_nodes = [node for node in model.junction_names if node not in evaluation.pressures_m.columns]
        true_node = args.true_node or eligible_truth_nodes[len(eligible_truth_nodes) // 2]
        if true_node not in model.junction_names:
            raise SystemExit(f"unknown L-Town junction: {true_node}")
        start = pd.Timestamp(args.localization_time) if args.localization_time else evaluation.index[len(evaluation.index) // 2]
        window_end = start + pd.Timedelta(hours=args.window_hours - 1)
        window = evaluation.index[(evaluation.index >= start) & (evaluation.index <= window_end)]
        if len(window) != args.window_hours:
            raise SystemExit("localisation window must fall within the hourly 2019 data")

        synthetic_pressures = pd.DataFrame(index=window, columns=evaluation.pressures_m.columns, dtype=float)
        pressure_bias = pd.DataFrame(index=window, columns=evaluation.pressures_m.columns, dtype=float)
        for timestamp in window:
            simulation_inputs = {
                "pressure_nodes": list(evaluation.pressures_m.columns),
                "demands_lph": evaluation.demands_lph.loc[timestamp],
                "levels_m": evaluation.levels_m.loc[timestamp],
            }
            baseline_snapshot = model.simulate(timestamp, **simulation_inputs)
            leaked_snapshot = model.simulate(
                timestamp,
                **simulation_inputs,
                leak_node=true_node,
                leak_m3h=args.leak_m3h,
            )
            pressure_bias.loc[timestamp] = evaluation.pressures_m.loc[timestamp] - baseline_snapshot["pressure_m"]
            synthetic_pressures.loc[timestamp] = (
                evaluation.pressures_m.loc[timestamp]
                + leaked_snapshot["pressure_m"]
                - baseline_snapshot["pressure_m"]
            )

        result = localize_node_event(
            model,
            synthetic_pressures,
            evaluation.demands_lph.loc[window],
            levels_m=evaluation.levels_m.loc[window],
            pressure_bias_m=pressure_bias,
            pressure_std_m=0.1,
            nonlinear_top_n=args.nonlinear_top_n,
            n_jobs=args.jobs,
        )
        localization = evaluate_node_localization(
            result.ranked_nodes(),
            true_node,
            model.network,
            candidate_set_size=args.candidate_set_size,
        )
        localization.update(
            {
                "timestamp": start.isoformat(),
                "truth_selection": "user supplied" if args.true_node else "middle non-sensor junction in INP order",
                "signals": "33 pressure nodes",
                "candidate_count": len(model.junction_names),
                "true_magnitude_m3h": args.leak_m3h,
                "estimated_magnitude_m3h": result.best_magnitude_m3h,
                "stage": result.candidates[0].stage,
                "objective": result.candidates[0].objective,
                "claim_boundary": "synthetic nodal leak effect on the real L-Town hourly operating background",
            }
        )
        output["localisations"].append(localization)

    if args.evaluate:
        truth_data = load_ltown(args.data_dir, 2019, hourly=True, include_truth=True)
        combined_truth = pd.concat([training.leakages_m3h, truth_data.leakages_m3h])
        truths = [event for event in extract_truth_leak_events(combined_truth) if event.end >= truth_data.index[0]]
        output["detection_evaluation"] = evaluate_detection_times(alarms, truths)
        new_truths = [event for event in truths if event.start >= truth_data.index[0]]
        output["new_2019_event_evaluation"] = evaluate_detection_times(alarms, new_truths)

    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
