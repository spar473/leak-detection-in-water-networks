#!/usr/bin/env python3
"""Run the preregistered solver-placement generalisation pilot.

Protocol: ``results/current/solver_placement_generalisation_pilot_v1/PREREGISTRATION.md``.
That file is frozen and checksummed. This script refuses to generate a single
hydraulic state until the checksum verifies, which is the gate
``docs/REPRODUCTION.md`` requires before the locked test may be opened.

Staged pipeline, per dataset, in this order and no other:

1. Verify the protocol checksum.
2. Generate the 6 design / 6 validation / 12 locked-test states from that
   dataset's frozen seed.
3. Build the four frozen layouts from the *design* partition only, using the
   preregistered hyperparameters. Nothing is tuned here: ``tau=1.0`` and
   ``prior_variance=0.1`` are fixed by the protocol, not selected.
4. Write the layouts to disk. This is the point of no return.
5. Open the locked test once, evaluating every layout under both solvers on the
   *same* observations and the same noise field.
6. Estimate solver contrasts, the solver main effect, and solver-by-placement
   interactions with a state-clustered bootstrap.
7. Apply the frozen practical-effect rule as a separate labelled layer.

This is not a placement-objective selection study. It cannot rank placements,
promote an objective, or revive the coherence objectives rejected in v2 — see the
protocol's reporting rules.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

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
    evaluate_layouts,
)
from research_pipeline.pilot_masks import build_default_masks  # noqa: E402
from research_pipeline.pilot_solver_contrasts import (  # noqa: E402
    DIAGNOSTIC_PLACEMENTS,
    SOLVER_NEAREST_SIGNATURE,
    SOLVER_NNLS,
    SolverEffectThresholds,
    apply_practical_effect_rule,
    build_solver_contrast_table,
    summarise_by_arm,
    summarise_by_stratum,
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
    choose_nearest_competitor,
    sensor_placement_candidates,
)
from utils.loaders import load_network_from_json  # noqa: E402

PROTOCOL_DIR = ROOT / "results" / "current" / "solver_placement_generalisation_pilot_v1"
PROTOCOL_FILE = PROTOCOL_DIR / "PREREGISTRATION.md"
PROTOCOL_CHECKSUM_FILE = PROTOCOL_DIR / "PREREGISTRATION.sha256"

# Frozen by the protocol: one seed per dataset, never shared, never retried.
DATASETS: tuple[dict, ...] = (
    {"key": "n45_sensors12", "dataset": "titahi_bay_gloaming_hill_n45_sensors12", "seed": 20260804},
    {"key": "n60_sensors12", "dataset": "titahi_bay_gloaming_hill_n60_sensors12", "seed": 20260805},
)

# Frozen by the protocol. These are NOT selected on the validation partition; the
# rejection pilot selected them once and this study inherits those values as fixed
# constants so that no locked-test information can leak into a design choice.
FROZEN_TAU = 1.0
FROZEN_PRIOR_VARIANCE = 0.1
SENSOR_COUNT = 12

SOLVER_LABELS = {PRIMARY_SOLVER: SOLVER_NNLS, SECONDARY_SOLVER: SOLVER_NEAREST_SIGNATURE}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument("--output-dir", type=Path, default=PROTOCOL_DIR)
    parser.add_argument("--bootstrap-resamples", type=int, default=2000)
    parser.add_argument("--noise-replicates", type=int, default=10)
    parser.add_argument(
        "--only-dataset",
        choices=[entry["key"] for entry in DATASETS],
        help="restrict to one dataset; the protocol requires both, so this is for debugging only",
    )
    return parser.parse_args()


def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def verify_protocol_checksum() -> str:
    """Hard gate. Refuse to run at all if the frozen protocol has drifted."""
    if not PROTOCOL_FILE.exists() or not PROTOCOL_CHECKSUM_FILE.exists():
        raise SystemExit(f"protocol or checksum missing under {PROTOCOL_DIR}; refusing to generate any state")

    expected = PROTOCOL_CHECKSUM_FILE.read_text(encoding="utf-8").split()[0].strip().lower()
    actual = hashlib.sha256(PROTOCOL_FILE.read_bytes()).hexdigest()
    if actual != expected:
        raise SystemExit(
            "PREREGISTRATION.md does not match its frozen checksum.\n"
            f"  expected {expected}\n  actual   {actual}\n"
            "The protocol has been edited after freezing. Refusing to generate any locked-test state. "
            "If the change is intended, record it as a new preregistration with its own checksum."
        )
    print(f"Protocol checksum verified: {actual}")
    return actual


def read_current_reference(dataset_dir: Path) -> list[int]:
    """The dataset's existing deployed 12-sensor layout, read from its own manifest."""
    table = pd.read_csv(dataset_dir / "sensor_nodes.csv")
    return [int(node) for node in table["sensor_node"].tolist()]


def build_frozen_layouts(partitions, candidates: list[int], leak_nodes: list[int], current_reference: list[int]):
    """The four protocol arms, all built from the design partition only.

    No random ensemble and no coherence objectives: both are excluded by the
    protocol, the first because this study does not rank placements and the second
    because they were rejected in the rejection pilot v2.
    """
    design = partitions.design_matrices()
    noise_variance = float(EvaluationConfig().sensor_noise_sd) ** 2
    return [
        SensorLayout("current_reference", list(current_reference), "current_reference"),
        SensorLayout("greedy_condition", choose_greedy(design[0], candidates, SENSOR_COUNT, "greedy_condition")),
        SensorLayout(
            "nearest_competitor",
            choose_nearest_competitor(design, candidates, SENSOR_COUNT, noise_variance, FROZEN_TAU, leak_nodes),
        ),
        SensorLayout(
            "d_optimal",
            choose_d_optimal(design, candidates, SENSOR_COUNT, noise_variance, FROZEN_PRIOR_VARIANCE, leak_nodes),
            evidence_class="diagnostic_only",
        ),
    ]


def run_dataset(entry: dict, output_root: Path, args: argparse.Namespace, protocol_checksum: str) -> dict:
    """Run the full staged protocol for one dataset and return its summary record."""
    dataset_dir = ROOT / "data" / "current" / entry["dataset"]
    network_path = dataset_dir / "network.json"
    output = output_root / entry["key"]
    output.mkdir(parents=True, exist_ok=True)

    print(f"\n{'=' * 78}\n{entry['key']}: {entry['dataset']} (seed {entry['seed']})\n{'=' * 78}")

    network = load_network_from_json(str(network_path))
    _, graph, _, _ = load_network_graph(network_path)
    masks = build_default_masks(network.num_nodes)
    leak_nodes = masks.leak_candidate_indices()
    candidates = [n for n in sensor_placement_candidates(network.num_nodes) if masks.sensor_candidate_mask[n]]
    print(f"  nodes={network.num_nodes} leak_candidates={len(leak_nodes)} sensor_candidates={len(candidates)}")

    # Step 2 -- states. Failures are retained in the denominator, never resampled.
    print("  generating 6 design / 6 validation / 12 locked-test states")
    state_config = PilotStateConfig(seed=int(entry["seed"]))
    partitions = generate_states(network, masks, state_config)
    save_state_summary(partitions, output)
    usable = partitions.provenance()["n_usable_by_partition"]
    n_usable_locked = int(usable["locked_test"])
    print(f"  usable states: {usable}")

    # Step 3/4 -- layouts from the design partition, written before the locked test opens.
    print("  building the four frozen layouts from the design partition")
    current_reference = read_current_reference(dataset_dir)
    layouts = build_frozen_layouts(partitions, candidates, leak_nodes, current_reference)
    layout_table = pd.DataFrame(
        [
            {
                "placement": layout.method,
                "role": "diagnostic_only" if layout.method in DIAGNOSTIC_PLACEMENTS else "primary",
                "evidence_class": layout.evidence_class,
                "sensor_nodes": ";".join(map(str, layout.sensors)),
                "sensor_count": len(layout.sensors),
            }
            for layout in layouts
        ]
    )
    layout_table.to_csv(output / "layouts.csv", index=False)
    for _, row in layout_table.iterrows():
        print(f"    {row['placement']:<20} {row['sensor_nodes']}")

    # The protocol requires this to be reported explicitly rather than treated as
    # independent corroboration if it happens.
    by_placement = dict(zip(layout_table["placement"], layout_table["sensor_nodes"]))
    d_optimal_duplicate = by_placement.get("d_optimal") == by_placement.get("greedy_condition")
    if d_optimal_duplicate:
        print("    NOTE: d_optimal reproduced the greedy_condition layout -- duplicate, not corroboration")

    # Step 5 -- open the locked test once, both solvers, same observations.
    evaluation_config = EvaluationConfig(n_noise_replicates=args.noise_replicates, seed=int(entry["seed"]))
    print(f"  opening locked test: {len(layouts)} layouts x {n_usable_locked} usable states x 2 solvers")

    frames, failure_frames = [], []
    for solver in (PRIMARY_SOLVER, SECONDARY_SOLVER):
        trials, _, failures = evaluate_layouts(
            network, partitions.locked_test, layouts, leak_nodes, graph, evaluation_config, solver=solver
        )
        # The protocol names the arm `nnls_bvls`; the harness names the code path `nnls`.
        trials["solver"] = trials["solver"].map(SOLVER_LABELS).fillna(trials["solver"])
        if len(failures):
            failures = failures.copy()
            failures["solver"] = SOLVER_LABELS[solver]
            failure_frames.append(failures)
        frames.append(trials)
        print(f"    {SOLVER_LABELS[solver]}: {len(trials)} trials")

    combined = pd.concat(frames, ignore_index=True)
    failure_log = pd.concat(failure_frames, ignore_index=True) if failure_frames else pd.DataFrame()
    if len(failure_log):
        failure_log.to_csv(output / "failure_ledger.csv", index=False)
    fallback_count = (
        int(failure_log[failure_log["scope"] == "solver_fallback"]["count"].sum())
        if len(failure_log) and "count" in failure_log.columns
        else 0
    )

    combined.to_csv(output / "trials_raw.csv.gz", index=False, compression="gzip")
    summarise_by_arm(combined).to_csv(output / "summary_by_arm.csv", index=False)
    summarise_by_stratum(combined).to_csv(output / "summary_by_stratum.csv", index=False)

    # Step 6/7 -- estimands first, then the rule as a separate layer.
    print(f"  bootstrapping solver estimands ({args.bootstrap_resamples} state-clustered resamples)")
    thresholds = SolverEffectThresholds(n_resamples=int(args.bootstrap_resamples))
    contrasts = build_solver_contrast_table(combined, thresholds, seed=int(entry["seed"]))
    contrasts.insert(0, "dataset", entry["key"])
    contrasts.to_csv(output / "solver_contrasts.csv", index=False)

    verdicts = apply_practical_effect_rule(contrasts, thresholds, n_usable_locked)
    verdicts.insert(0, "dataset", entry["key"])
    verdicts.to_csv(output / "verdicts.csv", index=False)

    config_payload = {
        "dataset": entry["dataset"],
        "dataset_key": entry["key"],
        "network": str(network_path),
        "protocol": str(PROTOCOL_FILE.relative_to(ROOT)).replace("\\", "/"),
        "protocol_sha256": protocol_checksum,
        "git_commit": git_commit(),
        "seed": int(entry["seed"]),
        "sensor_count": SENSOR_COUNT,
        "frozen_hyperparameters": {"tau": FROZEN_TAU, "prior_variance": FROZEN_PRIOR_VARIANCE},
        "hyperparameter_note": (
            "fixed by the protocol, not selected on the validation partition; the validation states are "
            "generated for partition integrity but are not used to tune anything in this study"
        ),
        "state_config": state_config.as_dict(),
        "evaluation_config": evaluation_config.as_dict(),
        "state_provenance": partitions.provenance(),
        "n_usable_locked_test_states": n_usable_locked,
        "solvers": [SOLVER_NNLS, SOLVER_NEAREST_SIGNATURE],
        "shared_noise_field": (
            "both solvers are evaluated on the same observations: the noise field is drawn per state from the "
            "same seeded generator before the layout loop, so it is identical across placements and across the "
            "two solver passes"
        ),
        "thresholds": thresholds.as_dict(),
        "d_optimal_duplicates_greedy_condition": bool(d_optimal_duplicate),
        "nnls_to_bvls_fallback_count": fallback_count,
        "scope": "solver main effects and solver-by-placement interactions only",
        "out_of_scope": [
            "ranking placements",
            "selecting or promoting a placement objective",
            "reviving min_mean_coherence or min_max_coherence",
            "extending the sensor-count/objective sweep",
        ],
    }
    (output / "config.json").write_text(json.dumps(config_payload, indent=2) + "\n", encoding="utf-8")

    print(f"  wrote {output}")
    return {
        "key": entry["key"],
        "dataset": entry["dataset"],
        "n_usable_locked": n_usable_locked,
        "contrasts": contrasts,
        "verdicts": verdicts,
        "summary": summarise_by_arm(combined),
        "layouts": layout_table,
        "d_optimal_duplicate": d_optimal_duplicate,
        "fallback_count": fallback_count,
        "provenance": partitions.provenance(),
        "config": config_payload,
    }


def main() -> None:
    args = parse_args()
    protocol_checksum = verify_protocol_checksum()

    output_root = Path(args.output_dir)
    output_root.mkdir(parents=True, exist_ok=True)

    entries = [e for e in DATASETS if not args.only_dataset or e["key"] == args.only_dataset]
    if args.only_dataset:
        print(f"WARNING: running only {args.only_dataset}; the protocol requires both datasets")

    results = [run_dataset(entry, output_root, args, protocol_checksum) for entry in entries]

    combined_contrasts = pd.concat([r["contrasts"] for r in results], ignore_index=True)
    combined_contrasts.to_csv(output_root / "solver_contrasts_all_datasets.csv", index=False)
    combined_verdicts = pd.concat([r["verdicts"] for r in results], ignore_index=True)
    combined_verdicts.to_csv(output_root / "verdicts_all_datasets.csv", index=False)

    print(f"\n{'=' * 78}\nSolver main effect by dataset\n{'=' * 78}")
    main_effect = combined_contrasts[combined_contrasts["estimand"] == "solver_main_effect"]
    print(main_effect[["dataset", "metric", "estimate", "ci_low", "ci_high", "n_states"]].to_string(index=False))
    print(f"\nVerdicts (primary estimands)\n{'-' * 78}")
    primary = combined_verdicts[
        (~combined_verdicts["is_diagnostic_only"])
        & (combined_verdicts["estimand"].isin(["solver_main_effect", "solver_contrast", "interaction"]))
    ]
    print(primary[["dataset", "estimand", "placement", "verdict"]].to_string(index=False))
    print(f"\nWrote combined outputs to {output_root}")


if __name__ == "__main__":
    main()
