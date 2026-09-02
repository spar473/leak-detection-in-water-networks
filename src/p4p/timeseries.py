"""Compact hourly leak detection, nodal localisation, and uncertainty helpers."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from scipy.optimize import minimize_scalar
from sklearn.linear_model import Ridge


@dataclass(frozen=True)
class HourlyBaseline:
    """Robust normal-operation profile indexed by hour of week."""

    median: pd.DataFrame
    scale: pd.DataFrame
    seasonal: pd.DataFrame | None = None

    def predict(self, index: pd.DatetimeIndex) -> tuple[pd.DataFrame, pd.DataFrame]:
        keys = np.asarray(index.dayofweek * 24 + index.hour, dtype=int)
        missing = sorted(set(keys) - set(self.median.index))
        if missing:
            raise ValueError(f"baseline has no observations for hours of week {missing}")
        predicted = self.median.loc[keys].set_axis(index)
        if self.seasonal is not None:
            days = np.asarray(index.dayofyear, dtype=int)
            predicted = predicted + self.seasonal.loc[days].set_axis(index)
        scale = self.scale.loc[keys].set_axis(index)
        return predicted, scale


@dataclass(frozen=True)
class DetectedLeakEvent:
    start: pd.Timestamp
    detected_at: pd.Timestamp
    end: pd.Timestamp
    score: float


@dataclass(frozen=True)
class DemandRegressionBaseline:
    """Small multi-output Ridge model for demand-conditioned normal signals."""

    input_columns: tuple[str, ...]
    output_columns: tuple[str, ...]
    input_mean: pd.Series
    input_scale: pd.Series
    model: Ridge

    def predict(self, inputs: pd.DataFrame) -> pd.DataFrame:
        missing = sorted(set(self.input_columns) - set(inputs.columns))
        if missing:
            raise ValueError(f"demand baseline inputs are missing columns {missing}")
        ordered = inputs.loc[:, self.input_columns].astype(float)
        standardized = (ordered - self.input_mean) / self.input_scale
        predicted = self.model.predict(standardized.to_numpy())
        return pd.DataFrame(predicted, index=inputs.index, columns=self.output_columns)


@dataclass(frozen=True)
class CalibratedChangeDetector:
    """A lagged-residual detector selected on one labelled calibration period."""

    lag_hours: int
    baseline: HourlyBaseline
    configuration: dict
    calibration_metrics: dict
    flow_columns: tuple[str, ...]
    pressure_columns: tuple[str, ...]
    max_false_alarms: int
    num_configurations: int

    def detect(self, residuals: pd.DataFrame) -> list[DetectedLeakEvent]:
        changes = residuals.diff(self.lag_hours).dropna()
        return detect_leak_events(
            changes,
            self.baseline,
            flow_columns=self.flow_columns,
            pressure_columns=self.pressure_columns,
            **self.configuration,
        )

    def summary(self) -> dict:
        return {
            "lag_hours": self.lag_hours,
            "configuration": self.configuration,
            "calibration_metrics": self.calibration_metrics,
            "max_false_alarms": self.max_false_alarms,
            "false_alarm_constraint_met": (
                self.calibration_metrics["false_positives"] <= self.max_false_alarms
            ),
            "num_configurations": self.num_configurations,
        }


@dataclass(frozen=True)
class NodeCandidate:
    node: str
    magnitude_m3h: float
    objective: float
    residual_l2: float
    stage: str


@dataclass
class NodeLocalizationResult:
    best_node: str
    best_magnitude_m3h: float
    candidates: list[NodeCandidate]
    observation_count: int
    window_start: pd.Timestamp
    window_end: pd.Timestamp
    _observed_vector: np.ndarray = field(repr=False)
    _signatures: dict[str, np.ndarray] = field(repr=False)
    _fd_step_m3h: float = field(repr=False)
    _magnitude_bounds: tuple[float, float] = field(repr=False)

    def ranked_nodes(self) -> list[str]:
        return [candidate.node for candidate in self.candidates]


def fit_hourly_baseline(
    frame: pd.DataFrame,
    *,
    minimum_scale: float | pd.Series = 1e-6,
    seasonal_window_days: int = 31,
) -> HourlyBaseline:
    """Fit robust weekly profiles plus a smooth day-of-year correction."""
    if not isinstance(frame.index, pd.DatetimeIndex) or frame.empty:
        raise ValueError("frame must be a non-empty time-indexed table")
    if frame.isna().all(axis=None):
        raise ValueError("frame contains no finite observations")
    keys = pd.Series(frame.index.dayofweek * 24 + frame.index.hour, index=frame.index, name="hour_of_week")
    median = frame.groupby(keys).median().reindex(range(168)).interpolate(limit_direction="both")
    weekly = median.loc[keys.to_numpy()].set_axis(frame.index)
    preliminary = frame - weekly
    day_keys = pd.Series(frame.index.dayofyear, index=frame.index, name="day_of_year")
    daily = preliminary.groupby(day_keys).median().reindex(range(1, 367))
    daily = daily.interpolate(limit_direction="both")
    seasonal = daily.rolling(max(int(seasonal_window_days), 1), center=True, min_periods=1).median()
    centered = frame - weekly - seasonal.loc[day_keys.to_numpy()].set_axis(frame.index)
    mad = centered.abs().groupby(keys).median()
    scale = (1.4826 * mad).reindex(range(168)).interpolate(limit_direction="both")

    floor = pd.Series(minimum_scale, index=frame.columns, dtype=float)
    if (floor <= 0.0).any():
        raise ValueError("minimum_scale must be positive")
    fallback = frame.std(ddof=0).replace(0.0, np.nan).fillna(floor)
    scale = scale.fillna(fallback)
    for column in scale.columns:
        scale[column] = scale[column].clip(lower=float(floor[column]))
    median.index = median.index.astype(int)
    scale.index = scale.index.astype(int)
    return HourlyBaseline(median=median, scale=scale, seasonal=seasonal)


def fit_demand_regression_baseline(inputs: pd.DataFrame, outputs: pd.DataFrame, *, alpha: float = 10.0):
    """Fit expected flow/pressure from accessible demand and operating inputs."""
    index = inputs.index.intersection(outputs.index)
    if index.empty or alpha < 0.0:
        raise ValueError("inputs and outputs must align and alpha must be non-negative")
    x = inputs.loc[index].astype(float)
    y = outputs.loc[index].astype(float)
    if x.isna().any(axis=None) or y.isna().any(axis=None):
        raise ValueError("demand regression does not accept missing values")
    mean = x.mean()
    scale = x.std(ddof=0).replace(0.0, 1.0)
    standardized = (x - mean) / scale
    model = Ridge(alpha=float(alpha), fit_intercept=True)
    model.fit(standardized.to_numpy(), y.to_numpy())
    return DemandRegressionBaseline(
        input_columns=tuple(x.columns),
        output_columns=tuple(y.columns),
        input_mean=mean,
        input_scale=scale,
        model=model,
    )


def standardized_residuals(frame: pd.DataFrame, baseline: HourlyBaseline) -> pd.DataFrame:
    expected, scale = baseline.predict(frame.index)
    missing = sorted(set(frame.columns) - set(expected.columns))
    if missing:
        raise ValueError(f"baseline is missing columns {missing}")
    return (frame - expected[frame.columns]) / scale[frame.columns]


def detect_leak_events(
    frame: pd.DataFrame,
    baseline: HourlyBaseline,
    *,
    flow_columns: list[str] | tuple[str, ...],
    pressure_columns: list[str] | tuple[str, ...],
    flow_threshold: float = 4.0,
    pressure_threshold: float = 3.0,
    persistence: int = 3,
    merge_gap_hours: int = 6,
) -> list[DetectedLeakEvent]:
    """Detect persistent high-flow events supported by pressure reductions."""
    if persistence < 1 or merge_gap_hours < 0:
        raise ValueError("persistence must be positive and merge_gap_hours non-negative")
    flow_columns = list(flow_columns)
    pressure_columns = list(pressure_columns)
    missing = sorted(set(flow_columns + pressure_columns) - set(frame.columns))
    if not flow_columns or missing:
        raise ValueError(f"flow columns are required and all columns must exist; missing={missing}")

    z = standardized_residuals(frame, baseline)
    flow_evidence = z[flow_columns].max(axis=1)
    pressure_evidence = (
        (-z[pressure_columns]).quantile(0.9, axis=1) if pressure_columns else pd.Series(0.0, index=frame.index)
    )
    evidence = flow_evidence + np.maximum(pressure_evidence, 0.0)
    pressure_alarm = pressure_evidence >= float(pressure_threshold) if pressure_columns else True
    raw_alarm = (flow_evidence >= float(flow_threshold)) & pressure_alarm
    persistent = raw_alarm.rolling(int(persistence), min_periods=int(persistence)).sum() >= int(persistence)

    trigger_indices = np.flatnonzero(persistent.to_numpy())
    if len(trigger_indices) == 0:
        return []

    groups = [[int(trigger_indices[0])]]
    for index in trigger_indices[1:]:
        previous_time = frame.index[groups[-1][-1]]
        current_time = frame.index[int(index)]
        if current_time - previous_time <= pd.Timedelta(hours=merge_gap_hours + 1):
            groups[-1].append(int(index))
        else:
            groups.append([int(index)])

    events = []
    for group in groups:
        first_trigger = group[0]
        start_index = max(0, first_trigger - int(persistence) + 1)
        events.append(
            DetectedLeakEvent(
                start=pd.Timestamp(frame.index[start_index]),
                detected_at=pd.Timestamp(frame.index[first_trigger]),
                end=pd.Timestamp(frame.index[group[-1]]),
                score=float(evidence.iloc[group].max()),
            )
        )
    return events


def evaluate_detection_times(events, truths) -> dict:
    """Match alarms to active truth events without using location information."""
    events = sorted(events, key=lambda event: event.detected_at)
    truths = list(truths)
    used = set()
    delays = []
    for event in events:
        eligible = [
            (index, truth)
            for index, truth in enumerate(truths)
            if index not in used and truth.start <= event.detected_at <= truth.end
        ]
        if not eligible:
            continue
        index, truth = min(eligible, key=lambda item: item[1].start)
        used.add(index)
        delays.append(float((event.detected_at - truth.start) / pd.Timedelta(hours=1)))
    true_positive = len(used)
    false_positive = len(events) - true_positive
    false_negative = len(truths) - true_positive
    precision = true_positive / max(len(events), 1)
    recall = true_positive / max(len(truths), 1)
    f1 = 0.0 if precision + recall == 0.0 else 2.0 * precision * recall / (precision + recall)
    return {
        "true_positives": true_positive,
        "false_positives": false_positive,
        "false_negatives": false_negative,
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "median_detection_delay_hours": None if not delays else float(np.median(delays)),
    }


def calibrate_detector(
    frame: pd.DataFrame,
    baseline: HourlyBaseline,
    truths,
    *,
    flow_columns: list[str] | tuple[str, ...],
    pressure_columns: list[str] | tuple[str, ...],
    flow_thresholds=(2.0, 3.0, 4.0, 5.0, 6.0),
    pressure_thresholds=(1.5, 2.0, 3.0, 4.0),
    persistence_values=(3, 6, 12),
    merge_gap_values=(6, 12, 24, 48),
    max_false_alarms=5,
) -> dict:
    """Select detector settings using labelled calibration events only."""
    trials = []
    for flow_threshold in flow_thresholds:
        for pressure_threshold in pressure_thresholds:
            for persistence in persistence_values:
                for merge_gap_hours in merge_gap_values:
                    events = detect_leak_events(
                        frame,
                        baseline,
                        flow_columns=flow_columns,
                        pressure_columns=pressure_columns,
                        flow_threshold=float(flow_threshold),
                        pressure_threshold=float(pressure_threshold),
                        persistence=int(persistence),
                        merge_gap_hours=int(merge_gap_hours),
                    )
                    metrics = evaluate_detection_times(events, truths)
                    configuration = {
                        "flow_threshold": float(flow_threshold),
                        "pressure_threshold": float(pressure_threshold),
                        "persistence": int(persistence),
                        "merge_gap_hours": int(merge_gap_hours),
                    }
                    trials.append((configuration, metrics))
    feasible = [trial for trial in trials if trial[1]["false_positives"] <= int(max_false_alarms)]
    pool = feasible or trials
    configuration, metrics = max(
        pool,
        key=lambda trial: (
            trial[1]["f1"],
            trial[1]["recall"],
            -trial[1]["false_positives"],
            -trial[0]["persistence"],
        ),
    )
    return {
        "configuration": configuration,
        "calibration_metrics": metrics,
        "max_false_alarms": int(max_false_alarms),
        "false_alarm_constraint_met": metrics["false_positives"] <= int(max_false_alarms),
        "num_configurations": len(trials),
    }


def calibrate_change_detector(
    residuals: pd.DataFrame,
    leakages_m3h: pd.DataFrame,
    truths,
    *,
    flow_columns: list[str] | tuple[str, ...],
    pressure_columns: list[str] | tuple[str, ...],
    minimum_scale: float | pd.Series = 1e-6,
    lag_hours_values=(1, 3, 12, 24),
    stable_leak_tolerance_m3h: float = 1e-9,
    max_false_alarms: int = 5,
    **calibration_options,
) -> CalibratedChangeDetector:
    """Calibrate a detector for changes in model residuals, including its lag."""
    index = residuals.index.intersection(leakages_m3h.index)
    if index.empty or stable_leak_tolerance_m3h < 0.0:
        raise ValueError("residuals and leakages must align and tolerance must be non-negative")
    residuals = residuals.loc[index]
    leakages_m3h = leakages_m3h.loc[index].fillna(0.0)
    trials = []
    for lag_hours in lag_hours_values:
        lag_hours = int(lag_hours)
        if lag_hours < 1:
            raise ValueError("lag hours must be positive")
        changes = residuals.diff(lag_hours).dropna()
        leak_change = leakages_m3h.diff(lag_hours).abs().sum(axis=1)
        stable = leak_change.loc[changes.index] <= float(stable_leak_tolerance_m3h)
        if not stable.any():
            continue
        baseline = fit_hourly_baseline(changes.loc[stable], minimum_scale=minimum_scale)
        calibration = calibrate_detector(
            changes,
            baseline,
            truths,
            flow_columns=flow_columns,
            pressure_columns=pressure_columns,
            max_false_alarms=max_false_alarms,
            **calibration_options,
        )
        trials.append((lag_hours, baseline, calibration))
    if not trials:
        raise ValueError("no lag produced enough stable observations for calibration")

    lag_hours, baseline, calibration = max(
        trials,
        key=lambda trial: (
            trial[2]["calibration_metrics"]["f1"],
            trial[2]["calibration_metrics"]["recall"],
            -trial[2]["calibration_metrics"]["false_positives"],
            -trial[0],
        ),
    )
    return CalibratedChangeDetector(
        lag_hours=lag_hours,
        baseline=baseline,
        configuration=calibration["configuration"],
        calibration_metrics=calibration["calibration_metrics"],
        flow_columns=tuple(flow_columns),
        pressure_columns=tuple(pressure_columns),
        max_false_alarms=int(max_false_alarms),
        num_configurations=sum(trial[2]["num_configurations"] for trial in trials),
    )


def _aligned_window(*frames: pd.DataFrame | None) -> pd.DatetimeIndex:
    index = None
    for frame in frames:
        if frame is None:
            continue
        index = frame.index if index is None else index.intersection(frame.index)
    if index is None or index.empty:
        raise ValueError("localisation inputs have no common timestamps")
    return index


def localize_node_event(
    model,
    observed_pressures_m: pd.DataFrame,
    demands_lph: pd.DataFrame,
    *,
    levels_m: pd.DataFrame | None = None,
    observed_flows_m3h: pd.DataFrame | None = None,
    candidate_nodes: list[str] | tuple[str, ...] | None = None,
    pressure_std_m: float | pd.Series = 1.0,
    flow_std_m3h: float | pd.Series = 1.0,
    pressure_bias_m: pd.DataFrame | None = None,
    flow_bias_m3h: pd.DataFrame | None = None,
    fd_step_m3h: float = 1.0,
    magnitude_bounds_m3h: tuple[float, float] = (0.0, 100.0),
    nonlinear_top_n: int = 10,
    n_jobs: int = 1,
    xatol: float = 1e-3,
) -> NodeLocalizationResult:
    """Rank every candidate junction linearly, then nonlinearly refit the strongest."""
    if fd_step_m3h <= 0.0:
        raise ValueError("fd_step_m3h must be positive")
    if int(n_jobs) == 0:
        raise ValueError("n_jobs cannot be zero")
    lower, upper = (float(value) for value in magnitude_bounds_m3h)
    if lower < 0.0 or upper <= lower:
        raise ValueError("magnitude bounds must satisfy 0 <= lower < upper")

    index = _aligned_window(observed_pressures_m, demands_lph, levels_m, observed_flows_m3h)
    pressures = observed_pressures_m.loc[index]
    demands = demands_lph.loc[index]
    levels = None if levels_m is None else levels_m.loc[index]
    flows = None if observed_flows_m3h is None else observed_flows_m3h.loc[index]
    pressure_nodes = list(pressures.columns)
    flow_links = [] if flows is None else list(flows.columns)
    candidate_nodes = list(model.junction_names if candidate_nodes is None else candidate_nodes)
    if not candidate_nodes:
        raise ValueError("candidate_nodes cannot be empty")
    unknown = sorted(set(candidate_nodes) - set(model.junction_names))
    if unknown:
        raise ValueError(f"Unknown candidate junctions: {unknown}")

    pressure_scale = pd.Series(pressure_std_m, index=pressure_nodes, dtype=float)
    flow_scale = pd.Series(flow_std_m3h, index=flow_links, dtype=float)
    if (pressure_scale <= 0.0).any() or (flow_scale <= 0.0).any():
        raise ValueError("measurement standard deviations must be positive")

    baseline_snapshots = []
    observed_parts = []
    for timestamp in index:
        snapshot = model.simulate(
            timestamp,
            pressure_nodes=pressure_nodes,
            flow_links=flow_links,
            demands_lph=demands.loc[timestamp],
            levels_m=None if levels is None else levels.loc[timestamp],
        )
        baseline_snapshots.append(snapshot)
        pressure_bias = 0.0 if pressure_bias_m is None else pressure_bias_m.loc[timestamp, pressure_nodes]
        observed_parts.append(((pressures.loc[timestamp] - pressure_bias - snapshot["pressure_m"]) / pressure_scale).to_numpy())
        if flows is not None:
            flow_bias = 0.0 if flow_bias_m3h is None else flow_bias_m3h.loc[timestamp, flow_links]
            observed_parts.append(((flows.loc[timestamp] - flow_bias - snapshot["flow_m3h"]) / flow_scale).to_numpy())
    observed_vector = np.concatenate(observed_parts).astype(float)

    def linear_candidate(node):
        signature_parts = []
        for timestamp, baseline in zip(index, baseline_snapshots, strict=True):
            leaked = model.simulate(
                timestamp,
                pressure_nodes=pressure_nodes,
                flow_links=flow_links,
                demands_lph=demands.loc[timestamp],
                levels_m=None if levels is None else levels.loc[timestamp],
                leak_node=node,
                leak_m3h=float(fd_step_m3h),
            )
            signature_parts.append(((leaked["pressure_m"] - baseline["pressure_m"]) / pressure_scale).to_numpy())
            if flows is not None:
                signature_parts.append(((leaked["flow_m3h"] - baseline["flow_m3h"]) / flow_scale).to_numpy())
        signature = np.concatenate(signature_parts).astype(float)
        direction = signature / float(fd_step_m3h)
        denominator = float(np.dot(direction, direction))
        magnitude = lower if denominator <= np.finfo(float).eps else float(np.dot(direction, observed_vector) / denominator)
        magnitude = float(np.clip(magnitude, lower, upper))
        residual = direction * magnitude - observed_vector
        objective = float(np.dot(residual, residual))
        candidate = NodeCandidate(node, magnitude, objective, float(np.sqrt(objective)), "linear")
        return node, signature, candidate

    linear_results = Parallel(n_jobs=int(n_jobs), prefer="processes")(
        delayed(linear_candidate)(node) for node in candidate_nodes
    )
    signatures = {node: signature for node, signature, _ in linear_results}
    candidates = [candidate for _, _, candidate in linear_results]

    candidates.sort(key=lambda candidate: candidate.objective)
    nonlinear_names = {candidate.node for candidate in candidates[: min(int(nonlinear_top_n), len(candidates))]}
    refined = []
    for candidate in candidates:
        if candidate.node not in nonlinear_names:
            refined.append(candidate)
            continue

        cache = {}

        def objective(magnitude):
            key = float(np.round(magnitude, 12))
            if key in cache:
                return cache[key]
            predicted_parts = []
            for timestamp, baseline in zip(index, baseline_snapshots, strict=True):
                leaked = model.simulate(
                    timestamp,
                    pressure_nodes=pressure_nodes,
                    flow_links=flow_links,
                    demands_lph=demands.loc[timestamp],
                    levels_m=None if levels is None else levels.loc[timestamp],
                    leak_node=candidate.node,
                    leak_m3h=key,
                )
                predicted_parts.append(((leaked["pressure_m"] - baseline["pressure_m"]) / pressure_scale).to_numpy())
                if flows is not None:
                    predicted_parts.append(((leaked["flow_m3h"] - baseline["flow_m3h"]) / flow_scale).to_numpy())
            residual = np.concatenate(predicted_parts) - observed_vector
            cache[key] = float(np.dot(residual, residual))
            return cache[key]

        optimum = minimize_scalar(
            objective,
            bounds=(lower, upper),
            method="bounded",
            options={"xatol": float(xatol), "maxiter": 100},
        )
        trials = (lower, float(optimum.x), upper)
        magnitude = min(trials, key=objective)
        value = objective(magnitude)
        refined.append(NodeCandidate(candidate.node, float(magnitude), value, float(np.sqrt(value)), "nonlinear"))

    refined.sort(key=lambda candidate: candidate.objective)
    best = refined[0]
    return NodeLocalizationResult(
        best_node=best.node,
        best_magnitude_m3h=best.magnitude_m3h,
        candidates=refined,
        observation_count=int(len(observed_vector)),
        window_start=pd.Timestamp(index[0]),
        window_end=pd.Timestamp(index[-1]),
        _observed_vector=observed_vector,
        _signatures=signatures,
        _fd_step_m3h=float(fd_step_m3h),
        _magnitude_bounds=(lower, upper),
    )


def bootstrap_node_uncertainty(
    result: NodeLocalizationResult,
    error_samples: np.ndarray,
    *,
    n_bootstrap: int = 200,
    confidence: float = 0.9,
    seed: int = 0,
) -> dict:
    """Resample declared vector errors and rerun the all-node linear ranking."""
    errors = np.asarray(error_samples, dtype=float)
    if errors.ndim != 2 or errors.shape[1] != result.observation_count:
        raise ValueError("error_samples must have shape (samples, observation_count)")
    if len(errors) == 0 or n_bootstrap < 2 or not 0.0 < confidence < 1.0:
        raise ValueError("provide errors, n_bootstrap >= 2, and confidence in (0, 1)")

    rng = np.random.default_rng(seed)
    lower, upper = result._magnitude_bounds
    locations = []
    magnitudes = []
    for _ in range(int(n_bootstrap)):
        observed = result._observed_vector + errors[rng.integers(0, len(errors))]
        trials = []
        for node, signature in result._signatures.items():
            direction = signature / result._fd_step_m3h
            denominator = float(np.dot(direction, direction))
            magnitude = lower if denominator <= np.finfo(float).eps else float(np.dot(direction, observed) / denominator)
            magnitude = float(np.clip(magnitude, lower, upper))
            residual = direction * magnitude - observed
            trials.append((float(np.dot(residual, residual)), node, magnitude))
        _, node, magnitude = min(trials)
        locations.append(node)
        magnitudes.append(magnitude)

    counts = pd.Series(locations).value_counts()
    cumulative = counts.cumsum() / counts.sum()
    cutoff = int(np.searchsorted(cumulative.to_numpy(), confidence, side="left")) + 1
    alpha = 1.0 - float(confidence)
    return {
        "candidate_set": list(counts.index[:cutoff]),
        "selection_frequency": {str(node): float(count / len(locations)) for node, count in counts.items()},
        "magnitude_interval_m3h": [
            float(np.quantile(magnitudes, alpha / 2.0)),
            float(np.quantile(magnitudes, 1.0 - alpha / 2.0)),
        ],
        "confidence": float(confidence),
        "n_bootstrap": int(n_bootstrap),
        "coverage_calibrated": False,
    }


def calibrate_node_top_k(rankings: list[list[str]], true_nodes: list[str], *, coverage: float = 0.9) -> dict:
    """Choose a finite-sample-corrected top-k using held-out event ranks."""
    if len(rankings) != len(true_nodes) or not rankings:
        raise ValueError("rankings and true_nodes must be non-empty and aligned")
    if not 0.0 < coverage < 1.0:
        raise ValueError("coverage must be in (0, 1)")
    ranks = []
    for ranking, truth in zip(rankings, true_nodes, strict=True):
        if truth not in ranking:
            raise ValueError(f"true node {truth} is absent from its ranking")
        ranks.append(ranking.index(truth) + 1)
    ordered = np.sort(ranks)
    quantile_index = min(int(np.ceil((len(ranks) + 1) * coverage)) - 1, len(ranks) - 1)
    k = int(ordered[max(quantile_index, 0)])
    return {
        "k": k,
        "target_coverage": float(coverage),
        "calibration_coverage": float(np.mean(np.asarray(ranks) <= k)),
        "ranks": ranks,
        "num_calibration_events": len(ranks),
        "finite_sample_correction": True,
    }
