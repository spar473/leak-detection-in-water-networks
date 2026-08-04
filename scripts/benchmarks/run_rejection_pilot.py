#!/usr/bin/env python3
"""Run the sensor-placement rejection pilot on one fixed network.

Pipeline:

1. Generate the 6/6/12 partitioned hydraulic states.
2. Select hyperparameters on the *validation* partition only.
3. Build one layout per placement method from the *design* partition, plus a
   random-layout ensemble.
4. Evaluate every layout on the *locked test* partition with the primary solver.
5. Re-evaluate with a structurally different secondary solver for solver staging.
6. Emit contrasts, random-layout ranking, ambiguity map, and staged verdicts.

The locked test is opened once, at step 4. Nothing before that step reads it.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from research_pipeline.pilot_evaluation import (  # noqa: E402
    PRIMARY_SOLVER,
    SECONDARY_SOLVER,
    EvaluationConfig,
    SensorLayout,
    ambiguity_map_analysis,
    evaluate_layouts,
    metric_value,
    summarise_by_method,
)
from research_pipeline.pilot_masks import build_default_masks  # noqa: E402
from research_pipeline.pilot_reporting import (  # noqa: E402
    DECISION_METRICS,
    RejectionThresholds,
    build_contrast_table,
    build_verdicts,
    per_state_variation,
    random_baseline_comparison,
    random_layout_distribution,
    required_random_layout_count,
    stage_final_verdicts,
)
from research_pipeline.pilot_state_generator import (  # noqa: E402
    PilotStateConfig,
    generate_states,
    save_state_summary,
)
from research_pipeline.research_analysis import load_network_graph  # noqa: E402
from research_pipeline.sensor_placement import (  # noqa: E402
    choose_d_optimal,
    choose_greedy,
    choose_min_max_coherence,
    choose_min_mean_coherence,
    choose_nearest_competitor,
    choose_random,
    sensor_placement_candidates,
)
from utils.loaders import load_network_from_json  # noqa: E402

DEFAULT_NETWORK = ROOT / "data" / "current" / "titahi_bay_gloaming_hill_n45_sensors12" / "network.json"
DEFAULT_OUTPUT = ROOT / "results" / "current" / "sensor_placement_rejection_pilot_v2"
CURRENT_SENSORS = [2, 4, 8, 9, 19, 20, 26, 28, 35, 36, 37, 43]

PRIOR_VARIANCE_GRID = (0.1, 1.0, 10.0)
TAU_GRID = (0.05, 0.25, 1.0, 4.0)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--network", type=Path, default=DEFAULT_NETWORK)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--sensor-count", type=int, default=12)
    parser.add_argument("--random-layouts", type=int, default=30)
    parser.add_argument("--noise-replicates", type=int, default=10)
    parser.add_argument("--validation-replicates", type=int, default=3)
    parser.add_argument("--bootstrap-resamples", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=20260802)
    parser.add_argument("--write-raw-trials", action="store_true", help="also write the full gzipped trial tables")
    parser.add_argument("--skip-secondary-solver", action="store_true")
    return parser.parse_args()


def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def select_hyperparameters(
    network,
    partitions,
    graph,
    leak_nodes: list[int],
    candidates: list[int],
    sensor_count: int,
    noise_variance: float,
    config: EvaluationConfig,
) -> tuple[dict, pd.DataFrame]:
    """Pick the log-det prior scale and the separation tau on the validation partition."""
    design = partitions.design_matrices()
    rows = []

    def score(layout: SensorLayout) -> dict:
        trials, _, _ = evaluate_layouts(
            network, partitions.validation, [layout], leak_nodes, graph, config, solver=PRIMARY_SOLVER
        )
        return {metric: metric_value(trials, metric) for metric in DECISION_METRICS}

    best_prior, best_prior_key = None, None
    for prior in PRIOR_VARIANCE_GRID:
        sensors = choose_d_optimal(design, candidates, sensor_count, noise_variance, prior, leak_nodes)
        metrics = score(SensorLayout("d_optimal_probe", sensors))
        rows.append({"objective": "d_optimal", "hyperparameter": "prior_variance", "value": prior, **metrics})
        key = (metrics["within_2_hop"], -metrics["median_graph_distance"])
        if best_prior_key is None or key > best_prior_key:
            best_prior_key, best_prior = key, prior

    best_tau, best_tau_key = None, None
    for tau in TAU_GRID:
        sensors = choose_nearest_competitor(design, candidates, sensor_count, noise_variance, tau, leak_nodes)
        metrics = score(SensorLayout("nearest_competitor_probe", sensors))
        rows.append({"objective": "nearest_competitor", "hyperparameter": "tau", "value": tau, **metrics})
        key = (metrics["within_2_hop"], -metrics["median_graph_distance"])
        if best_tau_key is None or key > best_tau_key:
            best_tau_key, best_tau = key, tau

    selected = {"prior_variance": float(best_prior), "tau": float(best_tau)}
    return selected, pd.DataFrame(rows)


def build_layouts(
    partitions,
    candidates: list[int],
    leak_nodes: list[int],
    sensor_count: int,
    noise_variance: float,
    selected: dict,
    n_random: int,
    seed: int,
) -> list[SensorLayout]:
    """One layout per method, plus the random ensemble and the current reference."""
    design = partitions.design_matrices()
    layouts = [
        SensorLayout("current_reference", list(CURRENT_SENSORS), "current_reference"),
        SensorLayout("greedy_condition", choose_greedy(design[0], candidates, sensor_count, "greedy_condition")),
        SensorLayout(
            "d_optimal",
            choose_d_optimal(design, candidates, sensor_count, noise_variance, selected["prior_variance"], leak_nodes),
        ),
        SensorLayout(
            "min_mean_coherence",
            choose_min_mean_coherence(design, candidates, sensor_count, noise_variance, leak_nodes),
        ),
        SensorLayout(
            "min_max_coherence",
            choose_min_max_coherence(design, candidates, sensor_count, noise_variance, leak_nodes),
        ),
        SensorLayout(
            "nearest_competitor",
            choose_nearest_competitor(design, candidates, sensor_count, noise_variance, selected["tau"], leak_nodes),
        ),
    ]
    rng = np.random.default_rng(seed)
    for index in range(1, int(n_random) + 1):
        layouts.append(
            SensorLayout("random", choose_random(candidates, sensor_count, rng), "deployable_generated", replicate_index=index)
        )
    return layouts


def main() -> None:
    args = parse_args()
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)

    print(f"Loading network: {args.network}")
    network = load_network_from_json(str(args.network))
    _, graph, _, _ = load_network_graph(args.network)
    masks = build_default_masks(network.num_nodes)
    leak_nodes = masks.leak_candidate_indices()
    candidates = sensor_placement_candidates(network.num_nodes)
    candidates = [node for node in candidates if masks.sensor_candidate_mask[node]]

    print("Generating partitioned hydraulic states (6 design / 6 validation / 12 locked test)")
    state_config = PilotStateConfig(seed=args.seed)
    partitions = generate_states(network, masks, state_config)
    save_state_summary(partitions, output)
    print(f"  usable states: {partitions.provenance()['n_usable_by_partition']}")

    # Whitening reference for the design objectives: the same assumed logger noise
    # the evaluation uses, so design and evaluation share one noise model.
    evaluation_config = EvaluationConfig(n_noise_replicates=args.noise_replicates, seed=args.seed)
    noise_variance = float(evaluation_config.sensor_noise_sd) ** 2

    print("Selecting hyperparameters on the validation partition")
    validation_config = EvaluationConfig(n_noise_replicates=args.validation_replicates, seed=args.seed)
    selected, selection_table = select_hyperparameters(
        network, partitions, graph, leak_nodes, candidates, args.sensor_count, noise_variance, validation_config
    )
    selection_table.to_csv(output / "hyperparameter_selection.csv", index=False)
    print(f"  selected: {selected}")

    print("Building layouts from the design partition")
    layouts = build_layouts(
        partitions, candidates, leak_nodes, args.sensor_count, noise_variance, selected, args.random_layouts, args.seed
    )
    pd.DataFrame(
        [
            {
                "method": layout.label,
                "base_method": layout.method,
                "evidence_class": layout.evidence_class,
                "sensor_nodes": ";".join(map(str, layout.sensors)),
                "sensor_count": len(layout.sensors),
            }
            for layout in layouts
        ]
    ).to_csv(output / "layouts.csv", index=False)

    print(f"Opening the locked test partition: {len(layouts)} layouts x {len(partitions.locked_test)} states")
    trials, ambiguity, failures = evaluate_layouts(
        network, partitions.locked_test, layouts, leak_nodes, graph, evaluation_config, solver=PRIMARY_SOLVER
    )
    print(f"  primary-solver trials: {len(trials)}")

    all_trials = [trials]
    if not args.skip_secondary_solver:
        print("Running the secondary solver for solver staging")
        secondary_trials, _, secondary_failures = evaluate_layouts(
            network, partitions.locked_test, layouts, leak_nodes, graph, evaluation_config, solver=SECONDARY_SOLVER
        )
        all_trials.append(secondary_trials)
        failures = pd.concat([failures, secondary_failures], ignore_index=True) if len(secondary_failures) else failures
        print(f"  secondary-solver trials: {len(secondary_trials)}")
    combined = pd.concat(all_trials, ignore_index=True)

    print("Summarising")
    summarise_by_method(combined).to_csv(output / "method_summary_pooled.csv", index=False)
    summarise_by_method(combined, per_state=True).to_csv(output / "method_summary_per_state.csv", index=False)
    per_state_variation(combined).to_csv(output / "per_state_variation.csv", index=False)
    ambiguity.to_csv(output / "ambiguity_map.csv", index=False)
    ambiguity_map_analysis(combined).to_csv(output / "ambiguity_map_analysis.csv", index=False)
    if len(failures):
        failures.to_csv(output / "failure_log.csv", index=False)

    layout_table = random_layout_distribution(combined)
    layout_table.to_csv(output / "random_layout_distribution.csv", index=False)
    precision = pd.DataFrame(
        [required_random_layout_count(layout_table[layout_table["solver"] == PRIMARY_SOLVER], metric, half_width)
         for metric, half_width in (("within_2_hop", 0.02), ("median_graph_distance", 0.25))]
    )
    precision.to_csv(output / "random_layout_precision.csv", index=False)

    random_comparison = random_baseline_comparison(combined)
    random_comparison.to_csv(output / "random_baseline_comparison.csv", index=False)

    print("Bootstrapping paired contrasts (clustered by state)")
    contrasts = build_contrast_table(combined, n_resamples=args.bootstrap_resamples, seed=args.seed)
    contrasts.to_csv(output / "paired_contrasts.csv", index=False)

    thresholds = RejectionThresholds()
    verdicts = build_verdicts(combined, contrasts, random_comparison, thresholds)
    verdicts.to_csv(output / "verdicts_by_solver.csv", index=False)
    staged = stage_final_verdicts(
        verdicts[verdicts["solver"] == PRIMARY_SOLVER],
        verdicts[verdicts["solver"] == SECONDARY_SOLVER] if not args.skip_secondary_solver else pd.DataFrame(),
    )
    staged.to_csv(output / "staged_verdicts.csv", index=False)

    if args.write_raw_trials:
        combined.to_csv(output / "trials_raw.csv.gz", index=False, compression="gzip")

    config_payload = {
        "network": str(args.network),
        "git_commit": git_commit(),
        "seed": int(args.seed),
        "sensor_count": int(args.sensor_count),
        "n_random_layouts": int(args.random_layouts),
        "bootstrap_resamples": int(args.bootstrap_resamples),
        "state_config": state_config.as_dict(),
        "evaluation_config": evaluation_config.as_dict(),
        "selected_hyperparameters": selected,
        "hyperparameter_grids": {"prior_variance": list(PRIOR_VARIANCE_GRID), "tau": list(TAU_GRID)},
        "rejection_thresholds": thresholds.as_dict(),
        "state_provenance": partitions.provenance(),
        "primary_solver": PRIMARY_SOLVER,
        "secondary_solver": None if args.skip_secondary_solver else SECONDARY_SOLVER,
        "scope": "n45_sensors12 only; sensor budget 12 only; independent noise only",
        "out_of_scope": [
            "n60_sensors12",
            "sensor counts 10/15/20",
            "criticality weighting",
            "correlated/common-mode noise",
            "structural-observability baseline",
        ],
    }
    (output / "config.json").write_text(json.dumps(config_payload, indent=2) + "\n", encoding="utf-8")

    print(f"\nWrote pilot outputs to {output}")
    if not staged.empty:
        print(staged.to_string(index=False))


if __name__ == "__main__":
    main()
