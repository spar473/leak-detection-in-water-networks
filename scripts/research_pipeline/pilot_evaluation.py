"""Evaluation harness and ambiguity map for the sensor-placement rejection pilot.

Produces one long trial table with the clustering columns the hierarchical
bootstrap needs (``state_id``, ``scenario_id``, ``replicate_id``), so localisation
metrics can be aggregated either pooled or per-state without re-running anything.

Metric directionality is fixed and named accordingly. ``graph_distance`` is an
*error*: lower is better, and its adverse tail is the **90th** percentile,
``p90_graph_distance``. Metrics where higher is better (hit rates, within-k-hop
success) carry their adverse tail at the corresponding *low* percentile. The
phrase "worst decile" is never applied to an error metric here, because for an
error the worst cases live in the upper tail.

Observations are generated once per (state, leak node, magnitude) at *every* node
and then row-sliced per candidate layout. Every layout therefore sees the same
hydraulic realisation and the same noise field, which is what makes the paired
contrasts meaningful rather than a comparison of two independent draws.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import networkx as nx
import numpy as np
import pandas as pd

from research_pipeline.model_mismatch import simulate_observation
from research_pipeline.pilot_objectives import (
    nearest_competitor_index,
    nearest_competitor_separation,
    whiten_columns,
)
from research_pipeline.pilot_state_generator import HydraulicState

PRIMARY_SOLVER = "nnls"
SECONDARY_SOLVER = "nearest_signature"


@dataclass(frozen=True)
class EvaluationConfig:
    """Trial-generation settings.

    ``sensor_noise_sd`` is an *assumed* high-precision pressure-logger resolution
    of 1e-4 m head (0.1 mm, about 1 Pa), not a measured specification for any
    deployed device. It matches the independent sensor-noise level already used by
    this repository's EPANET noise-stress track, so the two are comparable. It was
    selected on the *validation* partition, never the locked test: at this level
    abstention sits near 10% and the localisation metrics land mid-range, leaving
    room for a method to look either better or worse. A coarser 1e-2 m logger
    makes roughly three quarters of physically-sized leaks undetectable on this
    network, which would leave nothing to compare.

    Leak sizes are expressed as ``magnitude_fractions`` of the state's *nominal*
    total consumer demand rather than as absolute rates. This canonical network
    delivers only about 0.70 L/s in total, so the repository's documented
    candidate range of 1e-3 to 5e-2 m3/s is 1x to 72x the entire system demand;
    at those sizes the steady-state solve stops converging for a large share of
    candidates (26/44 at 1e-2 m3/s) and the linearisation error exceeds 90%.
    Fractions keep leak size physically interpretable, keep convergence near
    100%, and hold signal-to-noise comparable across the low/medium/high demand
    periods. The fraction is taken from the nominal demand so that scenario
    definitions never depend on the perturbed truth.
    """

    magnitude_fractions: tuple[float, ...] = (0.05, 0.20)
    n_noise_replicates: int = 10
    sensor_noise_sd: float = 1e-4
    detection_threshold_sigma: float = 3.0
    seed: int = 20260802
    top_k: tuple[int, ...] = (1, 3, 5)

    def as_dict(self) -> dict:
        return {
            "magnitude_fractions_of_total_demand": [float(m) for m in self.magnitude_fractions],
            "magnitude_basis": "fraction of the state's nominal total consumer demand",
            "magnitude_rationale": (
                "network total consumer demand is ~0.70 L/s; the repository's documented 1e-3 to 5e-2 m3/s "
                "candidate range is 1x-72x total system demand and does not converge or linearise on this network"
            ),
            "n_noise_replicates": int(self.n_noise_replicates),
            "sensor_noise_sd_m": float(self.sensor_noise_sd),
            "sensor_noise_source": (
                "assumed high-precision logger resolution (1e-4 m head, 0.1 mm, ~1 Pa); matches this repository's "
                "EPANET noise-stress level; selected on the validation partition, not a measured device spec"
            ),
            "detection_threshold_sigma": float(self.detection_threshold_sigma),
            "seed": int(self.seed),
            "top_k": [int(k) for k in self.top_k],
        }


@dataclass
class SensorLayout:
    """A named candidate sensor layout produced by one placement method."""

    method: str
    sensors: list[int]
    evidence_class: str = "deployable_generated"
    replicate_index: int = 0
    metadata: dict = field(default_factory=dict)

    @property
    def label(self) -> str:
        return self.method if self.replicate_index == 0 else f"{self.method}#{self.replicate_index}"


def all_pairs_hop_distance(graph: nx.Graph, nodes: list[int]) -> np.ndarray:
    """Dense hop-distance matrix over ``nodes``; disconnected pairs become ``inf``."""
    index = {int(node): position for position, node in enumerate(nodes)}
    distances = np.full((len(nodes), len(nodes)), np.inf, dtype=float)
    for source, lengths in nx.all_pairs_shortest_path_length(graph):
        if int(source) not in index:
            continue
        row = index[int(source)]
        for target, length in lengths.items():
            if int(target) in index:
                distances[row, index[int(target)]] = float(length)
    return distances


def generate_state_observations(
    network,
    state: HydraulicState,
    leak_nodes: list[int],
    magnitude_fractions: tuple[float, ...],
    solver_tolerance: float = 1e-3,
) -> tuple[np.ndarray, list[dict], list[dict]]:
    """Solve every (leak node, magnitude) scenario once, at all nodes.

    Leak sizes are ``magnitude_fractions`` of this state's nominal total consumer
    demand. Returns the clean all-node residual matrix, the scenario descriptors,
    and a log of scenarios whose hydraulic solve failed. Failed scenarios are
    recorded and dropped from the residual matrix, never silently retried.
    """
    total_demand = float(np.sum(np.asarray(state.nominal.demands, dtype=float)[1:]))
    residuals: list[np.ndarray] = []
    scenarios: list[dict] = []
    failures: list[dict] = []
    for node in leak_nodes:
        for fraction in magnitude_fractions:
            magnitude = float(fraction) * total_demand
            leak_vector = np.zeros(network.num_nodes, dtype=float)
            leak_vector[int(node)] = magnitude
            observation = simulate_observation(
                network,
                state.truth,
                leak_vector,
                sensor_nodes=None,
                solver_tolerance=solver_tolerance,
            )
            descriptor = {
                "scenario_id": f"{state.state_id}_n{int(node):03d}_f{float(fraction):.2f}",
                "leak_node": int(node),
                "magnitude": magnitude,
                "magnitude_fraction": float(fraction),
            }
            if not observation["converged"]:
                failures.append({**descriptor, "state_id": state.state_id, "reason": "hydraulic solve did not converge"})
                continue
            residuals.append(np.asarray(observation["y"], dtype=float))
            scenarios.append(descriptor)
    matrix = np.vstack(residuals) if residuals else np.empty((0, network.num_nodes))
    return matrix, scenarios, failures


def _rank_scores(scores: np.ndarray) -> np.ndarray:
    """Descending rank positions of each column, per row (0 = best)."""
    order = np.argsort(-scores, axis=1, kind="stable")
    ranks = np.empty_like(order)
    rows = np.arange(scores.shape[0])[:, None]
    ranks[rows, order] = np.arange(scores.shape[1])[None, :]
    return ranks


def localise_nnls(A_S: np.ndarray, Y: np.ndarray) -> tuple[np.ndarray, int]:
    """Primary solver: non-negative least squares, ranked by coefficient magnitude.

    Returns ``(scores, n_fallback)``. The sensitivity columns here are extremely
    collinear, which makes the active-set solve inside ``scipy.optimize.nnls``
    genuinely singular on some rows. Those rows fall back to bounded least squares
    (BVLS), which solves the same non-negative problem by a more robust route.

    The shared ``research_analysis.solve_nnls_batch`` is deliberately not modified:
    it is on the path of frozen evidence, and it currently only guards the
    max-iteration ``RuntimeError``. The fallback count is returned rather than
    swallowed so the run report can state how often it fired.
    """
    from scipy.optimize import lsq_linear, nnls

    Y = np.asarray(Y, dtype=float)
    single = Y.ndim == 1
    rows_in = Y.reshape(1, -1) if single else Y
    iteration_cap = max(1000, 20 * A_S.shape[1])

    estimates = np.empty((rows_in.shape[0], A_S.shape[1]), dtype=float)
    n_fallback = 0
    for index, row in enumerate(rows_in):
        try:
            estimates[index] = nnls(A_S, row, maxiter=iteration_cap)[0]
        except (RuntimeError, np.linalg.LinAlgError):
            n_fallback += 1
            estimates[index] = lsq_linear(A_S, row, bounds=(0.0, np.inf), method="bvls").x
    return np.abs(estimates), n_fallback


def localise_nearest_signature(A_S: np.ndarray, Y: np.ndarray, noise_sd: float) -> np.ndarray:
    """Secondary solver: amplitude-optimised nearest-signature matching.

    Scores each candidate by ``max_{alpha >= 0} `` the variance explained by that
    candidate's whitened signature, i.e. the closed-form amplitude fit used by the
    separation objective. This is structurally unlike the sparse-optimisation
    path -- no regularisation, no joint support search, one candidate at a time --
    which is precisely why it is the right second opinion for solver staging.
    """
    A_whitened = whiten_columns(A_S, noise_sd**2)
    Y_whitened = np.asarray(Y, dtype=float) / float(noise_sd)
    column_energy = np.sum(A_whitened**2, axis=0)
    safe_energy = np.where(column_energy > 0.0, column_energy, np.inf)
    projections = np.maximum(Y_whitened @ A_whitened, 0.0)
    return (projections**2) / safe_energy[None, :]


def evaluate_layouts(
    network,
    states: list[HydraulicState],
    layouts: list[SensorLayout],
    leak_nodes: list[int],
    graph: nx.Graph,
    config: EvaluationConfig,
    solver: str = PRIMARY_SOLVER,
    progress: bool = False,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run every layout against every state and return (trials, ambiguity map, failures)."""
    node_ids = [int(n) for n in network.nodes]
    leak_nodes = [int(n) for n in leak_nodes]
    hop = all_pairs_hop_distance(graph, node_ids)
    node_position = {int(node): position for position, node in enumerate(node_ids)}
    leak_positions = [node_position[node] for node in leak_nodes]
    leak_index = {int(node): position for position, node in enumerate(leak_nodes)}
    leak_node_lookup = np.array(leak_nodes)

    rng = np.random.default_rng(config.seed)
    trial_frames: list[pd.DataFrame] = []
    ambiguity_rows: list[dict] = []
    failure_rows: list[dict] = []

    for state in states:
        if not state.usable:
            failure_rows.append({"state_id": state.state_id, "scope": "state", "reason": state.failure_reason or "unusable"})
            continue

        clean, scenarios, failures = generate_state_observations(network, state, leak_nodes, config.magnitude_fractions)
        failure_rows.extend({**failure, "scope": "scenario"} for failure in failures)
        if not scenarios:
            continue

        # One noise field per replicate, shared by every layout so contrasts stay paired.
        noise = rng.normal(
            0.0,
            config.sensor_noise_sd,
            size=(config.n_noise_replicates, clean.shape[0], clean.shape[1]),
        )
        scenario_ids = np.array([s["scenario_id"] for s in scenarios])
        leak_node_array = np.array([s["leak_node"] for s in scenarios])
        magnitude_array = np.array([s["magnitude"] for s in scenarios])
        fraction_array = np.array([s["magnitude_fraction"] for s in scenarios])
        truth_positions = np.array([node_position[node] for node in leak_node_array])

        A_state = np.asarray(state.A_nominal, dtype=float)

        for layout in layouts:
            sensors = [int(s) for s in layout.sensors]
            A_S = A_state[sensors, :][:, leak_positions]

            whitened = whiten_columns(A_state[sensors, :], config.sensor_noise_sd**2)
            separation = nearest_competitor_separation(whitened, leak_positions)
            competitor = nearest_competitor_index(whitened, leak_positions)
            separation_lookup = dict(zip(leak_nodes, separation))
            competitor_lookup = {node: leak_nodes[int(c)] for node, c in zip(leak_nodes, competitor)}
            for node in leak_nodes:
                ambiguity_rows.append(
                    {
                        "state_id": state.state_id,
                        "method": layout.label,
                        "leak_node": int(node),
                        "nearest_competitor_node": int(competitor_lookup[node]),
                        "nearest_competitor_separation": float(separation_lookup[node]),
                    }
                )

            for replicate in range(config.n_noise_replicates):
                Y = (clean + noise[replicate])[:, sensors]
                detection_floor = config.detection_threshold_sigma * config.sensor_noise_sd * np.sqrt(len(sensors))
                observed_norm = np.linalg.norm(Y, axis=1)
                abstained = observed_norm < detection_floor

                if solver == PRIMARY_SOLVER:
                    scores, n_fallback = localise_nnls(A_S, Y)
                    if n_fallback:
                        failure_rows.append(
                            {
                                "state_id": state.state_id,
                                "scope": "solver_fallback",
                                "method": layout.label,
                                "replicate_id": replicate,
                                "reason": f"{n_fallback} NNLS solves fell back to bounded least squares",
                                "count": int(n_fallback),
                            }
                        )
                elif solver == SECONDARY_SOLVER:
                    scores = localise_nearest_signature(A_S, Y, config.sensor_noise_sd)
                else:
                    raise ValueError(f"unknown solver: {solver}")

                ranks = _rank_scores(scores)
                order = np.argsort(-scores, axis=1, kind="stable")
                truth_column = np.array([leak_index[node] for node in leak_node_array])
                rows = np.arange(scores.shape[0])

                top1_position = order[:, 0]
                top1_node = leak_node_lookup[top1_position]
                graph_distance = hop[truth_positions, np.asarray(leak_positions)[top1_position]]
                truth_rank = ranks[rows, truth_column]

                frame = pd.DataFrame(
                    {
                        "state_id": state.state_id,
                        "partition": state.partition,
                        "demand_period": state.demand_period,
                        "is_model_mismatch": state.is_model_mismatch,
                        "scenario_id": scenario_ids,
                        "replicate_id": replicate,
                        "method": layout.label,
                        "base_method": layout.method,
                        "evidence_class": layout.evidence_class,
                        "solver": solver,
                        "sensor_count": len(sensors),
                        "leak_node": leak_node_array,
                        "magnitude": magnitude_array,
                        "magnitude_fraction": fraction_array,
                        "top1_node": top1_node,
                        "graph_distance": graph_distance,
                        "exact_top1": (top1_node == leak_node_array).astype(float),
                        "inspection_burden": truth_rank.astype(float) + 1.0,
                        "abstained": abstained.astype(float),
                        "residual_norm": observed_norm,
                        "nearest_competitor_separation": np.array([separation_lookup[n] for n in leak_node_array]),
                        "nearest_competitor_node": np.array([competitor_lookup[n] for n in leak_node_array]),
                    }
                )
                for hops in (1, 2, 3):
                    frame[f"within_{hops}_hop"] = (graph_distance <= hops).astype(float)
                for k in config.top_k:
                    top_k_nodes = leak_node_lookup[order[:, :k]]
                    frame[f"top_{k}_any_hit"] = (top_k_nodes == leak_node_array[:, None]).any(axis=1).astype(float)
                trial_frames.append(frame)

        if progress:
            print(f"  evaluated {state.state_id}: {len(scenarios)} scenarios x {len(layouts)} layouts")

    trials = pd.concat(trial_frames, ignore_index=True) if trial_frames else pd.DataFrame()
    ambiguity = pd.DataFrame(ambiguity_rows)
    failure_log = pd.DataFrame(failure_rows)
    return trials, ambiguity, failure_log


# --- metric aggregation ------------------------------------------------------

PRIMARY_METRICS: dict[str, str] = {
    "exact_top1": "higher_is_better",
    "within_1_hop": "higher_is_better",
    "within_2_hop": "higher_is_better",
    "within_3_hop": "higher_is_better",
    "top_3_any_hit": "higher_is_better",
    "top_5_any_hit": "higher_is_better",
    "mean_graph_distance": "lower_is_better",
    "median_graph_distance": "lower_is_better",
    "p90_graph_distance": "lower_is_better",
    "inspection_burden": "lower_is_better",
    # Abstention is a detection *failure* rate: the localiser declined to answer
    # because the residual fell below the detection floor. Lower is better.
    "abstention_rate": "lower_is_better",
}


def metric_value(frame: pd.DataFrame, metric: str) -> float:
    """Evaluate one named metric on a trial subset.

    ``p90_graph_distance`` is the 90th percentile because graph distance is an
    error: its adverse tail is the *upper* one.
    """
    if frame.empty:
        return float("nan")
    if metric == "mean_graph_distance":
        return float(np.nanmean(frame["graph_distance"].to_numpy()))
    if metric == "median_graph_distance":
        return float(np.nanmedian(frame["graph_distance"].to_numpy()))
    if metric == "p90_graph_distance":
        return float(np.nanpercentile(frame["graph_distance"].to_numpy(), 90))
    if metric == "inspection_burden":
        return float(np.nanmean(frame["inspection_burden"].to_numpy()))
    if metric == "abstention_rate":
        return float(np.nanmean(frame["abstained"].to_numpy()))
    if metric in frame.columns:
        return float(np.nanmean(frame[metric].to_numpy()))
    raise ValueError(f"unknown metric: {metric}")


def summarise_by_method(trials: pd.DataFrame, per_state: bool = False) -> pd.DataFrame:
    """Pooled or per-state metric table, one row per method (and state)."""
    if trials.empty:
        return pd.DataFrame()
    group_columns = ["method", "base_method", "evidence_class", "solver"]
    if per_state:
        group_columns += ["state_id", "partition", "is_model_mismatch", "demand_period"]
    rows = []
    for keys, group in trials.groupby(group_columns, sort=True):
        record = dict(zip(group_columns, keys if isinstance(keys, tuple) else (keys,)))
        record["n_trials"] = int(len(group))
        for metric in PRIMARY_METRICS:
            record[metric] = metric_value(group, metric)
        rows.append(record)
    return pd.DataFrame(rows)


def ambiguity_map_analysis(trials: pd.DataFrame, severe_quantile: float = 0.90, weak_decile: float = 0.10) -> pd.DataFrame:
    """Link design-time ambiguity to observed localisation failure.

    Reports, per method, what share of *severe* localisation errors (graph distance
    at or above its 90th percentile) fall on candidates in the weakest decile of
    nearest-competitor separation. If the design diagnostic is meaningful, that
    share should sit well above the 10% a null association would give.
    """
    if trials.empty:
        return pd.DataFrame()
    rows = []
    for method, group in trials.groupby("method", sort=True):
        distances = group["graph_distance"].to_numpy()
        separations = group["nearest_competitor_separation"].to_numpy()
        finite = np.isfinite(distances) & np.isfinite(separations)
        if not finite.any():
            continue
        distances, separations = distances[finite], separations[finite]

        severe_threshold = float(np.nanpercentile(distances, severe_quantile * 100.0))
        weak_threshold = float(np.nanpercentile(separations, weak_decile * 100.0))
        severe = distances >= severe_threshold
        weak = separations <= weak_threshold

        rows.append(
            {
                "method": method,
                "severe_error_threshold_hops": severe_threshold,
                "weak_separation_threshold": weak_threshold,
                "n_severe_errors": int(np.count_nonzero(severe)),
                "share_of_severe_errors_in_weakest_decile": float(np.mean(weak[severe])) if severe.any() else float("nan"),
                "baseline_share_if_unrelated": float(np.mean(weak)),
                "mean_separation_severe": float(np.mean(separations[severe])) if severe.any() else float("nan"),
                "mean_separation_non_severe": float(np.mean(separations[~severe])) if (~severe).any() else float("nan"),
            }
        )
    return pd.DataFrame(rows)
