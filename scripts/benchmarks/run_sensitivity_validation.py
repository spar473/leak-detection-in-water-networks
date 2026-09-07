#!/usr/bin/env python3
"""Phase 2A: the blocking correctness gate for the point-estimation validation study.

Nothing downstream is interpretable until this passes, because every later cell
inherits its answers. The study runs in strict dependency order, and the order is
the point:

1. **Hydraulic tolerance convergence.** Establish where the nonlinear solver's
   answer stops changing. Until that is known, no claim about two candidates
   being "the same" or "different" can be separated from numerical noise.
2. **Numerical reproducibility floor.** Ask the same physical question by three
   irrelevant routes -- warm-started, cold-started, warm-started from a perturbed
   guess -- and measure the spread. This, and not a chosen constant, sets the tie
   tolerance for the nonlinear estimator.
3. **Structural equivalence.** Topological, exact, provable from the graph:
   which candidates can *no* estimator ever separate?
4. **Hydraulic equivalence.** The nonlinear ground truth, at the tolerance
   chosen in step 1 and judged against the floor from step 2. Depends on no
   Jacobian.
5. **Finite-difference convergence.** Only now, with an independent notion of
   which candidates are genuinely identical, can the production Jacobian be
   asked whether it agrees -- or whether truncation error has manufactured a
   separability that the physics does not support.
6. **Linearisation error** against leak magnitude.

Step 5 is the blocking finding. If forward differencing at the production
epsilon reports a separation between candidates that steps 3 and 4 say are
identical, then part of the existing clean-cell performance is an artefact of
how ``A`` was built rather than information the sensors actually carry.

Writes tables only. Figures are generated separately from the persisted tables so
a plot can be changed without re-running a single hydraulic solve.
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline import model_validation as mv  # noqa: E402

DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"
DEFAULT_OUTPUT = ROOT / "results" / "workstreams" / "point_estimation_model_validation_v1"

#: Production defaults, recorded so every deviation in this study is explicit.
PRODUCTION_ROOT_TOLERANCE: float = 1e-9
PRODUCTION_SOLVER_TOLERANCE: float = 1e-3
PRODUCTION_EPSILON: float = 1e-5
PRODUCTION_SCHEME: str = "forward"

#: Locked measurement-noise level of the point-versus-set study, for scale context.
SENSOR_NOISE_SD: float = 1e-4

#: Root-finder tolerances spanning the production value in both directions.
TOLERANCE_LADDER: tuple[float, ...] = (1e-6, 1e-8, 1e-9, 1e-10, 1e-11, 1e-12, 1e-13, 1e-14, 1e-15)

#: Finite-difference steps spanning the production epsilon in both directions.
EPSILON_LADDER: tuple[float, ...] = (1e-2, 1e-3, 1e-4, 1e-5, 1e-6, 1e-7, 1e-8, 1e-9)

#: Leak magnitudes as a fraction of nominal total consumer demand, matching the
#: point-versus-set study so the two remain comparable.
MAGNITUDE_FRACTIONS: tuple[float, ...] = (0.05, 0.10, 0.20)

#: Magnitudes for the linearisation-error curve, extended below the study range so
#: the local-linear limit can actually be observed rather than assumed.
LINEARISATION_FRACTIONS: tuple[float, ...] = (
    0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.10, 0.20, 0.40,
)


def git_commit() -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, check=True, capture_output=True, text=True
        )
        return result.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def load_dataset(dataset: str):
    """Load network, sensor layout, pipe graph, and candidate list."""
    from utils.loaders import load_network_from_json

    dataset_dir = ROOT / "data" / "current" / dataset
    if not dataset_dir.is_dir():
        raise FileNotFoundError(f"dataset not found: {dataset_dir}")
    network = load_network_from_json(dataset_dir / "network.json")
    sensors = pd.read_csv(dataset_dir / "sensor_nodes.csv")["sensor_node"].astype(int).tolist()
    graph = nx.Graph()
    graph.add_nodes_from(int(node) for node in network.nodes)
    graph.add_edges_from((int(a), int(b)) for a, b in network.edges)
    candidates = [index for index in range(network.num_nodes) if index != 0]
    return network, sensors, graph, candidates, dataset_dir


def make_probe(network, sensors, root_tolerance: float, solver_tolerance: float = PRODUCTION_SOLVER_TOLERANCE):
    from core.solver import HydraulicSolver

    solver = HydraulicSolver(
        network, tolerance=solver_tolerance, relax=0.4, root_tolerance=root_tolerance
    )
    return mv.HydraulicProbe(solver=solver, demands=network.demands, sensor_nodes=sensors)


# --- step 1: hydraulic tolerance convergence ---------------------------------


def tolerance_convergence(network, sensors, candidates, magnitude: float) -> pd.DataFrame:
    """Sensor response and residual components across the tolerance ladder.

    Convergence is measured against the tightest tolerance on the ladder rather
    than against an analytic answer, which does not exist here. The reported
    quantity is therefore self-consistency: the level at which further tightening
    stops moving the observation.
    """
    probes = {}
    responses: dict[float, np.ndarray] = {}
    records: list[dict] = []

    for tolerance in TOLERANCE_LADDER:
        probe = make_probe(network, sensors, tolerance)
        probes[tolerance] = probe
        baseline_parts = mv.residual_components(probe.solver, probe.baseline_record)
        stacked = []
        leak_parts = []
        for node in candidates:
            residual, solution = probe.full_heads(node, magnitude)
            stacked.append(residual[probe.sensor_nodes])
            leak_parts.append(mv.residual_components(probe.solver, solution))
        responses[tolerance] = np.vstack(stacked)
        records.append(
            {
                "root_tolerance": float(tolerance),
                "is_production_default": bool(float(tolerance) == PRODUCTION_ROOT_TOLERANCE),
                "baseline_continuity_residual_m3s": baseline_parts["continuity_residual_m3s"],
                "baseline_energy_residual_m": baseline_parts["energy_residual_m"],
                "leak_continuity_residual_m3s_max": max(p["continuity_residual_m3s"] for p in leak_parts),
                "leak_energy_residual_m_max": max(p["energy_residual_m"] for p in leak_parts),
                "leak_iterations_median": float(np.median([p["iterations"] for p in leak_parts])),
                "n_not_converged": int(sum(1 for p in leak_parts if not p["converged"])),
            }
        )

    finest = TOLERANCE_LADDER[-1]
    reference = responses[finest]
    scale = np.linalg.norm(reference, axis=1)
    for record in records:
        current = responses[record["root_tolerance"]]
        difference = np.linalg.norm(current - reference, axis=1)
        record["response_abs_diff_vs_finest_max"] = float(np.max(difference))
        record["response_rel_diff_vs_finest_max"] = float(
            np.max(np.where(scale > 0.0, difference / np.where(scale > 0.0, scale, 1.0), np.nan))
        )
        record["response_rel_diff_vs_finest_median"] = float(
            np.median(np.where(scale > 0.0, difference / np.where(scale > 0.0, scale, 1.0), np.nan))
        )
    return pd.DataFrame(records)


def reproducibility_floor(network, sensors, candidates, magnitudes: list[float]) -> pd.DataFrame:
    """Numerical reproducibility across the tolerance ladder and magnitudes."""
    rows: list[dict] = []
    for tolerance in TOLERANCE_LADDER:
        probe = make_probe(network, sensors, tolerance)
        for magnitude in magnitudes:
            summary = mv.solver_numerical_floor(probe, candidates, magnitude)
            summary["root_tolerance"] = float(tolerance)
            summary["is_production_default"] = bool(float(tolerance) == PRODUCTION_ROOT_TOLERANCE)
            rows.append(summary)
    return pd.DataFrame(rows)


# --- step 4: hydraulic equivalence -------------------------------------------


def hydraulic_equivalence(
    network, sensors, candidates, root_tolerance: float, magnitude: float
) -> tuple[pd.DataFrame, np.ndarray]:
    """Full candidate-by-candidate nonlinear cross-fit at one magnitude."""
    probe = make_probe(network, sensors, root_tolerance)
    relative, fitted = mv.hydraulic_equivalence_matrix(probe, candidates, magnitude)
    rows: list[dict] = []
    for row, source in enumerate(candidates):
        for column, target in enumerate(candidates):
            if source == target:
                continue
            rows.append(
                {
                    "source_node": int(source),
                    "target_node": int(target),
                    "magnitude": float(magnitude),
                    "relative_residual": float(relative[row, column]),
                    "fitted_magnitude": float(fitted[row, column]),
                    "magnitude_ratio": float(fitted[row, column] / magnitude) if magnitude else np.nan,
                }
            )
    return pd.DataFrame(rows), relative


# --- step 5: finite-difference convergence -----------------------------------


def finite_difference_sweep(
    network, sensors, candidates, root_tolerance: float, pairs: list[tuple[int, int]]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Jacobian convergence over epsilon, for both differencing schemes.

    Returns ``(matrix_table, pair_table)``. The pair table carries
    ``1 - cos(a_i, a_j)`` for the nominated candidate pairs and is the direct
    evidence for whether the production Jacobian manufactures separability: for a
    structurally equivalent pair the true value is zero, so any positive value is
    truncation error and any estimator exploiting it is fitting numerics.
    """
    probe_reference = make_probe(network, sensors, root_tolerance)
    jacobians: dict[tuple[str, float], np.ndarray] = {}
    matrix_rows: list[dict] = []
    pair_rows: list[dict] = []

    for scheme in ("forward", "central"):
        for epsilon in EPSILON_LADDER:
            jacobians[(scheme, epsilon)] = mv.build_jacobian(probe_reference, epsilon, scheme=scheme)

    reference = jacobians[("central", 1e-6)]
    reference_block = reference[:, candidates]
    reference_norm = float(np.linalg.norm(reference_block))

    for (scheme, epsilon), matrix in jacobians.items():
        block = matrix[:, candidates]
        column_norms = np.linalg.norm(block, axis=0)
        reference_columns = np.linalg.norm(reference_block, axis=0)
        column_relative = np.linalg.norm(block - reference_block, axis=0) / np.where(
            reference_columns > 0.0, reference_columns, np.nan
        )
        cosines = mv.column_cosines(matrix, candidates)
        matrix_rows.append(
            {
                "scheme": scheme,
                "epsilon": float(epsilon),
                "is_production": bool(scheme == PRODUCTION_SCHEME and float(epsilon) == PRODUCTION_EPSILON),
                "matrix_relative_error_vs_reference": float(
                    np.linalg.norm(block - reference_block) / reference_norm
                ),
                "column_relative_error_max": float(np.nanmax(column_relative)),
                "column_relative_error_median": float(np.nanmedian(column_relative)),
                "column_norm_min": float(np.min(column_norms)),
                "column_norm_max": float(np.max(column_norms)),
                "min_offdiagonal_one_minus_cos": float(
                    np.min(1.0 - cosines[~np.eye(len(candidates), dtype=bool)])
                ),
            }
        )
        position = {int(node): index for index, node in enumerate(candidates)}
        for left, right in pairs:
            pair_rows.append(
                {
                    "scheme": scheme,
                    "epsilon": float(epsilon),
                    "is_production": bool(
                        scheme == PRODUCTION_SCHEME and float(epsilon) == PRODUCTION_EPSILON
                    ),
                    "node_a": int(left),
                    "node_b": int(right),
                    "pair": f"{int(left)}-{int(right)}",
                    "one_minus_cos": float(1.0 - cosines[position[int(left)], position[int(right)]]),
                    "norm_ratio": float(
                        np.linalg.norm(matrix[:, int(left)]) / np.linalg.norm(matrix[:, int(right)])
                    ),
                }
            )
    return pd.DataFrame(matrix_rows), pd.DataFrame(pair_rows)


# --- step 5c: does the Jacobian's own solver tolerance manufacture separability? ---


def jacobian_tolerance_sensitivity(
    network, sensors, candidates, graph, total_demand: float, magnitude_fraction: float = 0.10
) -> pd.DataFrame:
    """Rebuild ``A`` across the tolerance ladder and score the self-consistent linear cell.

    Structurally equivalent candidates have *identical* columns in the exact
    Jacobian, so the ``LL0`` cell -- which generates ``y = A x`` from the same
    matrix it inverts -- has no information with which to separate them. Any
    accuracy above the structural ceiling is therefore not skill: it is the
    estimator reading the numerical dust that a loose hydraulic solve leaves
    behind, which the self-consistent cell reproduces exactly and so makes
    perfectly exploitable.

    This is the step that decides whether the production Jacobian is fit to serve
    as the primary forward model for the validation study.
    """
    from scipy.optimize import lsq_linear

    representative = mv.structural_equivalence_classes(graph, sensors, source_node=0)
    classes = mv.classes_from_representatives(representative, candidates)
    fold = mv.representative_lookup(classes)
    ceiling = mv.structural_ceiling(classes)
    within_class_pairs = [
        (group[i], group[j])
        for group in classes
        if len(group) > 1
        for i in range(len(group))
        for j in range(i + 1, len(group))
    ]
    magnitude = float(magnitude_fraction) * total_demand

    rows: list[dict] = []
    for tolerance in TOLERANCE_LADDER:
        probe = make_probe(network, sensors, tolerance)
        A = mv.build_jacobian(probe, PRODUCTION_EPSILON, scheme=PRODUCTION_SCHEME)
        gaps = [float(np.linalg.norm(A[:, left] - A[:, right])) for left, right in within_class_pairs]
        median_norm = float(np.median([np.linalg.norm(A[:, node]) for node in candidates]))

        block = A[:, candidates]
        raw_hits = 0
        degeneracy_hits = 0
        supports = []
        for node in candidates:
            leak = np.zeros(network.num_nodes, dtype=float)
            leak[int(node)] = magnitude
            observation = A @ leak
            estimate = lsq_linear(block, observation, bounds=(0.0, np.inf), method="bvls").x
            scores = np.zeros(network.num_nodes, dtype=float)
            scores[candidates] = estimate
            top = int(np.argmax(scores))
            raw_hits += int(top == int(node))
            degeneracy_hits += int(fold[top] == fold[int(node)])
            supports.append(int(np.count_nonzero(estimate > 1e-14)))

        rows.append(
            {
                "root_tolerance": float(tolerance),
                "is_production_default": bool(float(tolerance) == PRODUCTION_ROOT_TOLERANCE),
                "within_class_column_gap_max": max(gaps),
                "within_class_column_gap_relative": max(gaps) / median_norm,
                "ll0_raw_exact_accuracy": raw_hits / len(candidates),
                "ll0_degeneracy_aware_accuracy": degeneracy_hits / len(candidates),
                "structural_raw_ceiling": ceiling,
                "exceeds_structural_ceiling": bool(raw_hits / len(candidates) > ceiling + 1e-12),
                "median_support_size": float(np.median(supports)),
            }
        )
    return pd.DataFrame(rows)


# --- step 6: linearisation error ---------------------------------------------


def linearisation_curve(network, sensors, candidates, root_tolerance: float, total_demand: float) -> pd.DataFrame:
    """``E_lin`` for every candidate across a wide magnitude range."""
    probe = make_probe(network, sensors, root_tolerance)
    A = mv.build_jacobian(probe, PRODUCTION_EPSILON, scheme=PRODUCTION_SCHEME)
    rows: list[dict] = []
    for fraction in LINEARISATION_FRACTIONS:
        magnitude = float(fraction) * total_demand
        for node in candidates:
            record = mv.linearisation_error(probe, A, node, magnitude)
            record["magnitude_fraction"] = float(fraction)
            record["signal_to_noise"] = record["observed_norm"] / (SENSOR_NOISE_SD * np.sqrt(len(sensors)))
            rows.append(record)
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--equivalence-tolerance", type=float, default=1e-13)
    args = parser.parse_args()

    started = time.time()
    network, sensors, graph, candidates, dataset_dir = load_dataset(args.dataset)
    total_demand = float(np.sum(np.asarray(network.demands)[1:]))
    magnitudes = [fraction * total_demand for fraction in MAGNITUDE_FRACTIONS]

    output = args.output_root / args.dataset
    tables = output / "tables"
    raw = output / "raw"
    for directory in (tables, raw, output / "analysis"):
        directory.mkdir(parents=True, exist_ok=True)

    print(f"[1/6] tolerance convergence over {len(TOLERANCE_LADDER)} tolerances ...", flush=True)
    tolerance_table = tolerance_convergence(network, sensors, candidates, magnitudes[1])
    tolerance_table.to_csv(tables / "hydraulic_tolerance_convergence.csv", index=False)

    print("[2/6] numerical reproducibility floor ...", flush=True)
    floor_table = reproducibility_floor(network, sensors, candidates, magnitudes)
    floor_table.to_csv(tables / "numerical_reproducibility_floor.csv", index=False)

    print("[3/6] structural equivalence classes ...", flush=True)
    representative = mv.structural_equivalence_classes(graph, sensors, source_node=0)
    structural_classes = mv.classes_from_representatives(representative, candidates)
    structural_rows = [
        {
            "class_id": index,
            "members": ",".join(str(node) for node in group),
            "size": len(group),
            "attachment_node": int(representative[group[0]]),
            "contains_sensor": bool(set(group) & set(sensors)),
        }
        for index, group in enumerate(structural_classes)
    ]
    pd.DataFrame(structural_rows).to_csv(tables / "structural_equivalence_classes.csv", index=False)

    print("[4/6] hydraulic equivalence cross-fit ...", flush=True)
    equivalence_frames = []
    for magnitude, fraction in zip(magnitudes, MAGNITUDE_FRACTIONS):
        frame, matrix = hydraulic_equivalence(
            network, sensors, candidates, args.equivalence_tolerance, magnitude
        )
        frame["magnitude_fraction"] = float(fraction)
        equivalence_frames.append(frame)
        np.save(raw / f"hydraulic_relative_residual_f{fraction:.4f}.npy", matrix)
    equivalence_table = pd.concat(equivalence_frames, ignore_index=True)
    equivalence_table.to_csv(tables / "hydraulic_equivalence_pairs.csv.gz", index=False, compression="gzip")

    print("[5/6] finite-difference convergence sweep ...", flush=True)
    structural_pairs = [
        (group[i], group[j])
        for group in structural_classes
        if len(group) > 1
        for i in range(len(group))
        for j in range(i + 1, len(group))
    ]
    watch_pairs = structural_pairs + [(30, 32), (40, 42)]
    matrix_table, pair_table = finite_difference_sweep(
        network, sensors, candidates, args.equivalence_tolerance, watch_pairs
    )
    structural_set = {tuple(sorted(pair)) for pair in structural_pairs}
    pair_table["is_structural"] = [
        tuple(sorted((int(a), int(b)))) in structural_set
        for a, b in zip(pair_table["node_a"], pair_table["node_b"])
    ]
    matrix_table.to_csv(tables / "finite_difference_convergence.csv", index=False)
    pair_table.to_csv(tables / "finite_difference_pair_cosines.csv", index=False)

    print("[5c] Jacobian tolerance sensitivity (blocking gate) ...", flush=True)
    tolerance_sensitivity = jacobian_tolerance_sensitivity(
        network, sensors, candidates, graph, total_demand
    )
    tolerance_sensitivity.to_csv(tables / "jacobian_tolerance_sensitivity.csv", index=False)

    print("[6/6] linearisation error curve ...", flush=True)
    linearisation_table = linearisation_curve(
        network, sensors, candidates, args.equivalence_tolerance, total_demand
    )
    linearisation_table.to_csv(tables / "linearisation_error.csv.gz", index=False, compression="gzip")

    manifest = {
        "study": "point_estimation_model_validation_v1 / phase_2a_sensitivity_validation",
        "dataset": args.dataset,
        "dataset_dir": str(dataset_dir),
        "n_nodes": int(network.num_nodes),
        "n_edges": int(network.num_edges),
        "sensor_nodes": [int(node) for node in sensors],
        "candidate_nodes": [int(node) for node in candidates],
        "total_consumer_demand_m3s": total_demand,
        "magnitude_fractions": list(MAGNITUDE_FRACTIONS),
        "linearisation_fractions": list(LINEARISATION_FRACTIONS),
        "tolerance_ladder": list(TOLERANCE_LADDER),
        "epsilon_ladder": list(EPSILON_LADDER),
        "equivalence_root_tolerance": float(args.equivalence_tolerance),
        "production_defaults": {
            "root_tolerance": PRODUCTION_ROOT_TOLERANCE,
            "solver_tolerance": PRODUCTION_SOLVER_TOLERANCE,
            "epsilon": PRODUCTION_EPSILON,
            "scheme": PRODUCTION_SCHEME,
        },
        "sensor_noise_sd_m": SENSOR_NOISE_SD,
        "parameter_mismatch": "disabled -- this study never constructs TruthParameters",
        "structural_classes": [[int(n) for n in group] for group in structural_classes],
        "structural_raw_accuracy_ceiling": mv.structural_ceiling(structural_classes),
        "git_commit": git_commit(),
        "python": platform.python_version(),
        "numpy": np.__version__,
        "runtime_seconds": round(time.time() - started, 1),
    }
    (output / "run_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nwrote {output} in {manifest['runtime_seconds']}s")


if __name__ == "__main__":
    main()
