#!/usr/bin/env python3
"""Phase 6 compatibility arm: the historical three-arm decomposition, corrected.

The frozen error-decomposition package reports a clean-linear arm (``N3``) whose
exact-node accuracy is **above the structural ceiling**: NNLS/BVLS 0.8831,
nearest signature 0.8579 and the oracle 0.8570, against a ceiling of
``37/44 = 0.8409`` that no estimator can exceed. Phase 2A explained why. The
Jacobian was built at the production ``root_tolerance = 1e-9``, at which columns
that are structurally identical differ by a small amount of numerical dust; that
dust lifts the exact degeneracy of the optimum and lets an estimator "separate"
candidates the sensors cannot distinguish. Measured here on the states of that
package, the structural-twin column gap is ``1.2e-7`` to ``3.4e-7`` at the
production tolerance and ``6e-14`` to ``3e-13`` at the validated one -- six
orders of difference.

This reruns the identical three-arm experiment with **exactly one variable
moved**: the Jacobian's root-finder tolerance, ``1e-9 -> 1e-14``. Everything else
is held: the same states (including the historical exclusion of
``locked_test_01``), the same leak cases, the same magnitudes, the same noise
realisations, the same seeded tie-break keyed by ``(state, replicate, method)``
and not by arm, the same scoring code, the same solver variant, and the frozen
package's own ridge and lasso penalties rather than a fresh selection.

The substitution is controlled rather than assumed:
``estimator_matrix_support.validated_all_node_jacobian`` reproduces
``build_sensitivity``'s matrix **bitwise** when handed the production tolerance,
verified on three states before this arm was run. So the difference between the
two packages is the tolerance and nothing else.

The frozen package is not touched. Output goes to
``point_estimation_model_validation_v1/.../phase6_error_decomposition/``.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from benchmarks import run_error_decomposition_arms as eda  # noqa: E402
from research_pipeline import estimator_validation as ev  # noqa: E402

DEFAULT_DATASET = "titahi_bay_gloaming_hill_n45_sensors12"
DEFAULT_OUTPUT = (
    ROOT / "results" / "workstreams" / "point_estimation_model_validation_v1"
)
FROZEN_PACKAGE = (
    ROOT
    / "results"
    / "workstreams"
    / "point_vs_set_estimation_v1_errsplit"
    / "titahi_bay_gloaming_hill_n45_sensors12__repaired"
)

#: The frozen package's own penalties, read from its ``run_config.json`` and
#: pinned here so the reproduction cannot drift if the selection code changes.
#: They differ from Phase 2B's ``FROZEN_LASSO_ALPHA`` because that package
#: re-selected under the repaired solver variant; using Phase 2B's would change
#: two things at once.
FROZEN_RIDGE_ALPHA_RELATIVE: float = 1e-4
FROZEN_LASSO_ALPHA: float = 1e-6

#: The exact structural equivalence classes, used to test whether an arm's
#: accuracy is above the ceiling any estimator can reach.
STRUCTURAL_CLASSES: tuple[tuple[int, ...], ...] = (
    (1, 5), (3, 8), (7, 9), (12, 16), (19, 22, 27), (43, 44),
)
STRUCTURAL_CEILING: float = 37.0 / 44.0


def arm_metrics(trials: pd.DataFrame, fold: dict[int, int]) -> pd.DataFrame:
    """Per-(arm, method) metrics, including the degeneracy-aware view.

    The frozen package reported exact accuracy without a degeneracy-aware
    counterpart, which is what allowed an above-ceiling number to be read as a
    good result. Both are reported here, and so is the ceiling itself.
    """
    trials = trials.copy()
    trials["degeneracy_aware_correct"] = [
        fold.get(int(t), -1) == fold.get(int(p), -2)
        for t, p in zip(trials["true_node"], trials["n_hat_node"])
    ]
    rows: list[dict] = []
    for (arm, method), group in trials.groupby(["arm", "method"], sort=True):
        exact = float((group["point_error_hop"] == 0).mean())
        rows.append(
            {
                "arm": arm,
                "method": method,
                "n_trials": int(len(group)),
                "exact_accuracy": exact,
                "degeneracy_aware_accuracy": float(group["degeneracy_aware_correct"].mean()),
                "structural_ceiling": STRUCTURAL_CEILING,
                "exceeds_structural_ceiling": bool(exact > STRUCTURAL_CEILING + 1e-12),
                "margin_over_ceiling": exact - STRUCTURAL_CEILING,
                "within_2_hop": float((group["point_error_hop"] <= 2).mean()),
                "median_hop_error": float(group["point_error_hop"].median()),
                "median_true_rank": float(group["true_rank"].median()),
                "mrr": float((1.0 / group["true_rank"]).mean()),
                "coverage_k5": float((group["true_rank"] <= 5).mean()),
                "coverage_k10": float((group["true_rank"] <= 10).mean()),
            }
        )
    return pd.DataFrame(rows)


def compare_packages(old: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """Old metric, validated-Jacobian metric, absolute and relative change."""
    merged = old.merge(new, on=["arm", "method"], suffixes=("_legacy", "_validated"))
    rows: list[dict] = []
    for _, row in merged.iterrows():
        for metric in ("exact_accuracy", "within_2_hop", "median_hop_error",
                       "median_true_rank", "mrr", "coverage_k5", "coverage_k10"):
            before = float(row[f"{metric}_legacy"])
            after = float(row[f"{metric}_validated"])
            rows.append(
                {
                    "arm": row["arm"],
                    "method": row["method"],
                    "metric": metric,
                    "legacy_jacobian": before,
                    "validated_jacobian": after,
                    "absolute_change": after - before,
                    "relative_change": (after - before) / before if before else np.nan,
                }
            )
        rows.append(
            {
                "arm": row["arm"],
                "method": row["method"],
                "metric": "exceeds_structural_ceiling",
                "legacy_jacobian": float(
                    row["exact_accuracy_legacy"] > STRUCTURAL_CEILING + 1e-12
                ),
                "validated_jacobian": float(
                    row["exact_accuracy_validated"] > STRUCTURAL_CEILING + 1e-12
                ),
                "absolute_change": np.nan,
                "relative_change": np.nan,
            }
        )
    return pd.DataFrame(rows)


def decomposition(metrics: pd.DataFrame) -> pd.DataFrame:
    """The three-way share split the historical package differences out.

    ``ambiguity = 1 - acc(N3)``; ``linearisation = acc(N3) - acc(N2)``;
    ``noise = acc(N2) - acc(N1)``. The first term is the one the corrected
    Jacobian moves, and it is the one the historical interpretation rested on.
    """
    wide = metrics.pivot_table(index="method", columns="arm", values="exact_accuracy")
    rows: list[dict] = []
    for method, row in wide.iterrows():
        n1, n2, n3 = row["N1_nonlinear_noisy"], row["N2_nonlinear_noiseless"], row["N3_linear_noiseless"]
        rows.append(
            {
                "method": method,
                "acc_N3_linear_clean": n3,
                "acc_N2_nonlinear_clean": n2,
                "acc_N1_nonlinear_noisy": n1,
                "share_ambiguity": 1.0 - n3,
                "share_linearisation_and_mismatch": n3 - n2,
                "share_noise": n2 - n1,
                "total_error": 1.0 - n1,
            }
        )
    return pd.DataFrame(rows)


def run(dataset: str, output_root: Path, progress: bool = True) -> Path:
    started = time.time()
    output = output_root / dataset / "phase6_error_decomposition"
    output.mkdir(parents=True, exist_ok=True)

    if progress:
        print("[1/3] re-running the three arms with the validated Jacobian ...", flush=True)
    package = eda.run(
        dataset,
        output,
        solver_variant="repaired",
        progress=progress,
        jacobian_root_tolerance=ev.VALIDATED_ROOT_TOLERANCE,
        fixed_hyperparameters=(FROZEN_RIDGE_ALPHA_RELATIVE, FROZEN_LASSO_ALPHA),
        output_name="validated_jacobian",
        study_label="point_estimation_model_validation_v1 / phase6_error_decomposition",
    )

    if progress:
        print("[2/3] scoring both packages on the same metrics ...", flush=True)
    fold = {}
    for group in STRUCTURAL_CLASSES:
        for node in group:
            fold[node] = group[0]
    for node in range(1, 45):
        fold.setdefault(node, node)

    new_trials = pd.read_csv(package / "trials.csv.gz")
    old_trials = pd.read_csv(FROZEN_PACKAGE / "trials.csv.gz")
    new_metrics = arm_metrics(new_trials, fold)
    old_metrics = arm_metrics(old_trials, fold)
    comparison = compare_packages(old_metrics, new_metrics)

    if progress:
        print("[3/3] writing tables ...", flush=True)
    old_metrics.to_csv(output / "arm_metrics_legacy_jacobian.csv", index=False)
    new_metrics.to_csv(output / "arm_metrics_validated_jacobian.csv", index=False)
    comparison.to_csv(output / "jacobian_compatibility_comparison.csv", index=False)
    decomposition(old_metrics).to_csv(output / "decomposition_legacy_jacobian.csv", index=False)
    decomposition(new_metrics).to_csv(output / "decomposition_validated_jacobian.csv", index=False)

    ceiling_old = old_metrics[old_metrics["exceeds_structural_ceiling"]]
    ceiling_new = new_metrics[new_metrics["exceeds_structural_ceiling"]]
    manifest = {
        "study": "point_estimation_model_validation_v1 / phase6_error_decomposition",
        "purpose": (
            "reproduce the frozen three-arm error decomposition with exactly one variable moved: "
            "the Jacobian root-finder tolerance, 1e-9 -> 1e-14"
        ),
        "frozen_package": str(FROZEN_PACKAGE.relative_to(ROOT)).replace("\\", "/"),
        "frozen_package_modified": False,
        "held_constant": [
            "hydraulic states, including the historical exclusion of locked_test_01",
            "leak cases and magnitudes",
            "noise realisations and the 30 replicates",
            "the tie-break seed and its (state, replicate, method) keying",
            "the scoring code and the repaired solver variant",
            "the frozen package's own ridge and lasso penalties",
        ],
        "changed": "Jacobian root_tolerance only",
        "jacobian_route_equivalence": (
            "validated_all_node_jacobian reproduces build_sensitivity bitwise at the production "
            "tolerance (max relative deviation 0.0 on design_00, design_03, locked_test_00), so "
            "the substitution moves the tolerance and nothing else"
        ),
        "ridge_alpha_relative": FROZEN_RIDGE_ALPHA_RELATIVE,
        "lasso_alpha": FROZEN_LASSO_ALPHA,
        "structural_ceiling": STRUCTURAL_CEILING,
        "arms_above_the_structural_ceiling_legacy": ceiling_old[["arm", "method", "exact_accuracy"]].to_dict(orient="records"),
        "arms_above_the_structural_ceiling_validated": ceiling_new[["arm", "method", "exact_accuracy"]].to_dict(orient="records"),
        "runtime_seconds": round(time.time() - started, 1),
    }
    (output / "compatibility_manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    if progress:
        print(f"\n  above-ceiling arms, legacy Jacobian:    {len(ceiling_old)}")
        print(f"  above-ceiling arms, validated Jacobian: {len(ceiling_new)}")
        print(f"  -> {output.relative_to(ROOT)}")
    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default=DEFAULT_DATASET)
    parser.add_argument("--output-root", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()
    run(args.dataset, args.output_root, progress=not args.quiet)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
