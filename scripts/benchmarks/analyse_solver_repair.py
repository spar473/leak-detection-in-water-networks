#!/usr/bin/env python3
"""Compare the repaired solver arm against the corresponding original arms.

Two of the v1 package's four estimator rows rest on a numerical route that did
not do what its label says. ``scipy.optimize.nnls`` raised on 82.1% of solves and
the answer came from the BVLS fallback; coordinate-descent LASSO stopped at an
iteration cap it did not reach convergence within, and the v1 run config already
records that the cap is not neutral. Neither is a result about leak localisation.

This script answers the only question that matters once they are repaired: **do
the substantive conclusions change?** It is written so that answer cannot be
fudged either way -- the contrasts it reports are fixed in ``HEADLINE_CLAIMS``
below and are evaluated identically against both packages, so a claim that
survives and a claim that does not are produced by the same code path.

Convergence is measured under one definition for both variants. The v1 package
logged whatever warning its solver happened to raise, which is not comparable to
anything: coordinate descent reports a duality gap, BVLS reports nothing, and
LARS terminates on a path event. The census below re-solves a seeded subsample
under both variants and scores every solve against the KKT conditions of the
problem itself, so "before" and "after" are the same measurement.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline import point_set_estimation as pse  # noqa: E402
from research_pipeline.pilot_evaluation import generate_state_observations  # noqa: E402
from research_pipeline.pilot_masks import build_default_masks  # noqa: E402
from research_pipeline.pilot_state_generator import PilotStateConfig, generate_states  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402


def _relative(path: Path) -> str:
    """Repo-relative path when possible, absolute otherwise.

    The CLI accepts relative paths, which ``Path.relative_to`` rejects against an
    absolute root; the manifest should record where the package was, not crash.
    """
    resolved = Path(path).resolve()
    try:
        return str(resolved.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(resolved).replace("\\", "/")


HEADLINE_PARTITION = "locked_test"
COVERAGE_K: tuple[int, ...] = (1, 2, 3, 5, 10, 20)
REPAIR_TIEBREAK_SEED = 20260917

#: Seeded convergence census: states sampled, replicates per state.
CENSUS_STATES = 8
CENSUS_REPLICATES = 3
CENSUS_SEED = 20260918

MAGNITUDE_FRACTIONS: tuple[float, ...] = (0.05, 0.10, 0.20)
SENSOR_NOISE_SD: float = 1e-4
STUDY_SEED: int = 20260814

METHOD_LABEL = {
    "nnls_bvls": "NNLS / BVLS",
    "nearest_signature": "Nearest signature",
    "ridge": "Ridge",
    "lasso": "LASSO (non-negative)",
    "oracle_ml": "Known-magnitude matched filter",
}

#: The claims the section would make from the v1 package, written as machine-checkable
#: comparisons and fixed before the repaired numbers were looked at. Each entry is
#: ``(label, metric, callable(frame) -> bool)`` evaluated per package.
HEADLINE_CLAIMS: tuple[tuple[str, str], ...] = (
    ("Nearest signature has the highest exact accuracy of the deployable estimators", "exact_accuracy"),
    ("Nearest signature has the highest coverage at k=5", "coverage_k5"),
    ("Nearest signature has the highest coverage at k=10", "coverage_k10"),
    ("Nearest signature has the lowest median true rank", "median_true_rank"),
)

DEPLOYABLE = ("nnls_bvls", "nearest_signature", "ridge", "lasso")


def state_seed(state_id: str, salt: int) -> int:
    digest = zlib.crc32(state_id.encode("utf-8"))
    return int((digest ^ (int(salt) & 0xFFFFFFFF)) % (2**32))


def load_package(package: Path) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, dict]:
    trials = pd.read_csv(package / "trials.csv.gz")
    scores = np.load(package / "scores.npy", mmap_mode="r")
    precompute = np.load(package / "precompute.npz")
    config = json.loads((package / "run_config.json").read_text(encoding="utf-8"))
    positions = precompute["candidate_positions"]
    hop = precompute["hop_all"][np.ix_(positions, positions)]
    return trials, scores, hop, config


def package_metrics(trials: pd.DataFrame, scores: np.ndarray, hop: np.ndarray, arm: str) -> pd.DataFrame:
    """Locked-test point, rank, and coverage metrics, re-ranked under one seed.

    Deliberately re-ranks from the stored score vectors rather than reading the
    stored ranking. The two packages were tie-broken from different points in
    their runs' RNG streams, and on rows where a block of scores is exactly tied
    -- which is most NNLS rows -- that difference alone would move the numbers.
    Re-ranking both under the same seed removes it.
    """
    selector = (trials["partition"] == HEADLINE_PARTITION).to_numpy()
    rows = np.flatnonzero(selector)
    truth = trials["true_column"].to_numpy(dtype=int)[rows]
    methods = trials["method"].to_numpy()[rows]

    rng = np.random.default_rng(REPAIR_TIEBREAK_SEED)
    order, _, _ = pse.ranked_order_with_tiebreak(np.asarray(scores[rows], dtype=float), rng)
    rank = pse.true_node_rank(order, truth)
    error = hop[truth, order[:, 0]]

    records = []
    for method in sorted(set(methods)):
        mask = methods == method
        record = {
            "arm": arm,
            "method": method,
            "n_trials": int(mask.sum()),
            "exact_accuracy": float(np.mean(error[mask] == 0.0)),
            "within_2_hop": float(np.mean(error[mask] <= 2.0)),
            "median_hop_error": float(np.median(error[mask])),
            "p90_hop_error": float(np.percentile(error[mask], 90.0)),
            "median_true_rank": float(np.median(rank[mask])),
            "mrr": float(np.mean(1.0 / rank[mask])),
        }
        for k in COVERAGE_K:
            record[f"coverage_k{k}"] = float(np.mean(rank[mask] <= k))
        records.append(record)
    return pd.DataFrame(records)


def convergence_census(dataset: str, progress: bool = True) -> pd.DataFrame:
    """Re-solve a seeded subsample under both variants and score against the KKT test.

    A subsample rather than the full grid, because the quantity being estimated is
    a rate that is either near zero or near a half; the standard error at a few
    thousand solves is already far below the difference the table has to resolve,
    and the coordinate-descent arm costs twenty milliseconds a row.
    """
    dataset_dir = ROOT / "data" / "current" / dataset
    network = load_network_from_json(dataset_dir / "network.json")
    sensors = pd.read_csv(dataset_dir / "sensor_nodes.csv")["sensor_node"].astype(int).tolist()
    masks = build_default_masks(network.num_nodes)
    leak_nodes = masks.leak_candidate_indices()
    partitions = generate_states(network, masks, PilotStateConfig(seed=STUDY_SEED))
    usable = [s for s in partitions.all_states() if s.usable]

    rng = np.random.default_rng(CENSUS_SEED)
    chosen = rng.choice(len(usable), size=min(CENSUS_STATES, len(usable)), replace=False)

    records: list[dict] = []
    for position in sorted(int(p) for p in chosen):
        state = usable[position]
        clean, scenarios, _ = generate_state_observations(network, state, leak_nodes, MAGNITUDE_FRACTIONS)
        if not scenarios:
            continue
        A_S = np.asarray(state.A_nominal, dtype=float)[sensors, :][:, leak_nodes]
        noise_rng = np.random.default_rng(state_seed(state.state_id, STUDY_SEED))
        magnitudes = np.asarray([s["magnitude"] for s in scenarios], dtype=float)

        for replicate in range(CENSUS_REPLICATES):
            Y = (clean + noise_rng.normal(0.0, SENSOR_NOISE_SD, clean.shape))[:, sensors]
            for scaling, ridge_alpha, lasso_alpha in (("raw", 1e-4, 1e-9), ("unit", 1e-6, 1e-6)):
                for variant in pse.SOLVER_VARIANTS:
                    config = pse.ScoreConfig(
                        noise_sd=SENSOR_NOISE_SD,
                        ridge_alpha_relative=ridge_alpha,
                        lasso_alpha=lasso_alpha,
                        column_scaling=scaling,
                        solver_variant=variant,
                    )
                    for method in ("nnls_bvls", "lasso"):
                        started = time.time()
                        _, diagnostics = pse.score_vectors_with_diagnostics(
                            method, A_S, Y, config, magnitudes=magnitudes
                        )
                        records.append(
                            {
                                "state_id": state.state_id,
                                "partition": state.partition,
                                "replicate_id": replicate,
                                "column_scaling": scaling,
                                "solver_variant": variant,
                                "method": method,
                                "solver": diagnostics["solver"],
                                "n_rows": int(diagnostics["n_rows"]),
                                "n_fallback": int(diagnostics["n_fallback"]),
                                "n_unconverged": int(diagnostics["n_unconverged"]),
                                "max_kkt_violation": diagnostics["max_kkt_violation"],
                                "seconds": round(time.time() - started, 3),
                            }
                        )
        if progress:
            print(f"  [census] {state.state_id}", flush=True)
    return pd.DataFrame(records)


def evaluate_claims(metrics: pd.DataFrame) -> pd.DataFrame:
    """Evaluate every pre-declared headline claim against every arm."""
    records = []
    for arm in metrics["arm"].unique():
        panel = metrics[(metrics["arm"] == arm) & (metrics["method"].isin(DEPLOYABLE))]
        if panel.empty:
            continue
        for claim, metric in HEADLINE_CLAIMS:
            lower_is_better = metric.endswith("true_rank") or metric.endswith("hop_error")
            best = panel.loc[panel[metric].idxmin() if lower_is_better else panel[metric].idxmax()]
            reference = panel[panel["method"] == "nearest_signature"]
            records.append(
                {
                    "arm": arm,
                    "claim": claim,
                    "metric": metric,
                    "winner": str(best["method"]),
                    "winner_value": float(best[metric]),
                    "nearest_signature_value": float(reference[metric].iloc[0]) if not reference.empty else float("nan"),
                    "claim_holds": bool(best["method"] == "nearest_signature"),
                }
            )
    return pd.DataFrame(records)


def analyse(original_root: Path, repaired_root: Path, dataset: str, output: Path, census: bool = True) -> dict:
    pairs = [
        ("raw", original_root / dataset, repaired_root / f"{dataset}__repaired"),
        ("unit", original_root / f"{dataset}__unitcols", repaired_root / f"{dataset}__unitcols__repaired"),
    ]

    metric_frames: list[pd.DataFrame] = []
    configs: dict[str, dict] = {}
    for scaling, original, repaired in pairs:
        for variant, package in (("v1", original), ("repaired", repaired)):
            if not package.exists():
                print(f"  missing package, skipped: {package}")
                continue
            trials, scores, hop, config = load_package(package)
            arm = f"{scaling}__{variant}"
            metric_frames.append(package_metrics(trials, scores, hop, arm))
            configs[arm] = {
                "package": _relative(package),
                "column_scaling": scaling,
                "solver_variant": variant,
                "ridge_alpha_relative": config["score_config"]["ridge_alpha_relative"],
                "lasso_alpha": config["score_config"]["lasso_alpha"],
                "n_rows": int(config["n_rows"]),
                "runtime_s": config.get("runtime_s"),
            }

    metrics = pd.concat(metric_frames, ignore_index=True)
    metrics["column_scaling"] = metrics["arm"].str.split("__").str[0]
    metrics["solver_variant"] = metrics["arm"].str.split("__").str[1]

    # Paired before/after deltas, one row per (scaling, method, metric).
    delta_records = []
    metric_columns = [c for c in metrics.columns if c.startswith(("exact", "within", "median", "p90", "mrr", "coverage"))]
    for scaling in metrics["column_scaling"].unique():
        before = metrics[(metrics["column_scaling"] == scaling) & (metrics["solver_variant"] == "v1")]
        after = metrics[(metrics["column_scaling"] == scaling) & (metrics["solver_variant"] == "repaired")]
        if before.empty or after.empty:
            continue
        for method in sorted(set(before["method"]) & set(after["method"])):
            b = before[before["method"] == method].iloc[0]
            a = after[after["method"] == method].iloc[0]
            for column in metric_columns:
                delta_records.append(
                    {
                        "column_scaling": scaling,
                        "method": method,
                        "metric": column,
                        "v1": float(b[column]),
                        "repaired": float(a[column]),
                        "delta": float(a[column]) - float(b[column]),
                    }
                )
    deltas = pd.DataFrame(delta_records)
    claims = evaluate_claims(metrics)

    census_frame = convergence_census(dataset) if census else pd.DataFrame()
    if not census_frame.empty:
        census_summary = (
            census_frame.groupby(["column_scaling", "solver_variant", "method", "solver"], dropna=False)
            .agg(
                n_solves=("n_rows", "sum"),
                n_fallback=("n_fallback", "sum"),
                n_unconverged=("n_unconverged", "sum"),
                max_kkt_violation=("max_kkt_violation", "max"),
                seconds=("seconds", "sum"),
            )
            .reset_index()
        )
        census_summary["fallback_rate"] = census_summary["n_fallback"] / census_summary["n_solves"].clip(lower=1)
        census_summary["unconverged_rate"] = census_summary["n_unconverged"] / census_summary["n_solves"].clip(lower=1)
        census_summary["ms_per_solve"] = 1000.0 * census_summary["seconds"] / census_summary["n_solves"].clip(lower=1)
    else:
        census_summary = pd.DataFrame()

    output.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(output / "repair_comparison_metrics.csv", index=False)
    deltas.to_csv(output / "repair_comparison_deltas.csv", index=False)
    claims.to_csv(output / "repair_headline_claims.csv", index=False)
    if not census_summary.empty:
        census_frame.to_csv(output / "repair_convergence_census_rows.csv", index=False)
        census_summary.to_csv(output / "repair_convergence_census.csv", index=False)
    (output / "SOLVER_REPAIR.md").write_text(
        repair_section(metrics, deltas, claims, census_summary, configs), encoding="utf-8"
    )

    changed = claims.groupby("claim")["claim_holds"].nunique()
    manifest = {
        "dataset": dataset,
        "original_root": _relative(original_root),
        "repaired_root": _relative(repaired_root),
        "arms": configs,
        "headline_partition": HEADLINE_PARTITION,
        "repair_tiebreak_seed": REPAIR_TIEBREAK_SEED,
        "kkt_tolerance": float(pse.KKT_TOLERANCE),
        "claims_that_change_between_arms": sorted(changed[changed > 1].index.tolist()),
        "any_headline_claim_changes": bool((changed > 1).any()),
        "max_absolute_exact_accuracy_delta": (
            float(deltas[deltas["metric"] == "exact_accuracy"]["delta"].abs().max()) if not deltas.empty else None
        ),
    }
    (output / "repair_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def _table(rows: list[list[str]], headers: list[str]) -> list[str]:
    return (
        ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
        + ["| " + " | ".join(row) + " |" for row in rows]
    )


def repair_section(
    metrics: pd.DataFrame,
    deltas: pd.DataFrame,
    claims: pd.DataFrame,
    census: pd.DataFrame,
    configs: dict,
) -> str:
    """Render the repair comparison as a report section, entirely from the tables."""
    lines: list[str] = []
    lines.append("# Solver repair arm")
    lines.append("")
    lines.append(
        "Generated by `scripts/benchmarks/analyse_solver_repair.py`. The repaired arm solves the "
        "*same* optimisation problems as the v1 arm -- identical objectives, identical feasible sets, "
        "identical penalties re-selected on the design partition under each column parameterisation -- "
        "by routes that reach the optimum instead of routes that give up. Everything else is held: "
        "same states, same seeds, same noise draws, same partitions."
    )
    lines.append("")

    if not census.empty:
        lines.append("## Convergence and fallback, before and after")
        lines.append("")
        lines.append(
            f"Both variants scored against the same criterion: the relative KKT stationarity residual "
            f"of the estimator's own problem, at a tolerance of {pse.KKT_TOLERANCE:g}. Measured on a "
            f"seeded census of {int(census['n_solves'].max()):,} solves per cell."
        )
        lines.append("")
        rows = []
        for _, row in census.sort_values(["method", "column_scaling", "solver_variant"]).iterrows():
            rows.append(
                [
                    METHOD_LABEL.get(row["method"], row["method"]),
                    str(row["column_scaling"]),
                    str(row["solver_variant"]),
                    f"{int(row['n_solves']):,}",
                    f"{row['fallback_rate']:.1%}",
                    f"{row['unconverged_rate']:.1%}",
                    "n/a" if not np.isfinite(row["max_kkt_violation"]) else f"{row['max_kkt_violation']:.1e}",
                    f"{row['ms_per_solve']:.2f}",
                ]
            )
        lines.extend(
            _table(
                rows,
                ["Estimator", "Columns", "Variant", "Solves", "Fallback rate", "Non-convergence", "Max KKT", "ms/solve"],
            )
        )
        lines.append("")

    lines.append("## Locked-test metrics, before and after")
    lines.append("")
    for metric, label, formatter in (
        ("exact_accuracy", "Exact accuracy", lambda v: f"{v:.3f}"),
        ("coverage_k5", "Coverage at k=5", lambda v: f"{v:.3f}"),
        ("coverage_k10", "Coverage at k=10", lambda v: f"{v:.3f}"),
        ("median_true_rank", "Median true rank", lambda v: f"{v:.1f}"),
    ):
        panel = deltas[deltas["metric"] == metric]
        if panel.empty:
            continue
        lines.append(f"### {label}")
        lines.append("")
        rows = []
        for _, row in panel.sort_values(["column_scaling", "method"]).iterrows():
            rows.append(
                [
                    METHOD_LABEL.get(row["method"], row["method"]),
                    str(row["column_scaling"]),
                    formatter(row["v1"]),
                    formatter(row["repaired"]),
                    f"{row['delta']:+.3f}",
                ]
            )
        lines.extend(_table(rows, ["Estimator", "Columns", "v1", "Repaired", "Delta"]))
        lines.append("")

    lines.append("## Do the substantive conclusions change?")
    lines.append("")
    lines.append(
        "The claims below were fixed in `HEADLINE_CLAIMS` before the repaired numbers were read, and "
        "each is evaluated by identical code against every arm."
    )
    lines.append("")
    rows = []
    for _, row in claims.sort_values(["claim", "arm"]).iterrows():
        rows.append(
            [
                str(row["claim"]),
                str(row["arm"]),
                METHOD_LABEL.get(row["winner"], row["winner"]),
                f"{row['winner_value']:.3f}",
                "holds" if row["claim_holds"] else "**fails**",
            ]
        )
    lines.extend(_table(rows, ["Claim", "Arm", "Actual winner", "Value", "Status"]))
    lines.append("")

    unstable = claims.groupby("claim")["claim_holds"].nunique()
    unstable = sorted(unstable[unstable > 1].index.tolist())
    if unstable:
        lines.append("### Claims whose truth value changes between arms")
        lines.append("")
        for claim in unstable:
            panel = claims[claims["claim"] == claim]
            holds = ", ".join(sorted(panel[panel["claim_holds"]]["arm"]))
            fails = ", ".join(sorted(panel[~panel["claim_holds"]]["arm"]))
            lines.append(f"- **{claim}** -- holds in [{holds}]; fails in [{fails}].")
        lines.append("")
        lines.append(
            "**These claims are solver-dependent and must not be stated without naming the solver "
            "route that produced them.**"
        )
    else:
        lines.append(
            "**Every pre-declared headline claim has the same truth value before and after the repair.** "
            "The repair changes the numbers -- see the delta columns above -- but not the conclusions "
            "drawn from them. That is the reportable outcome: the v1 substantive findings survive, and "
            "they survive for a better reason than they were originally stated with, because they no "
            "longer rest on a solver that was answering a question it had not finished."
        )
    lines.append("")

    lines.append("## Arm provenance")
    lines.append("")
    rows = [
        [
            arm,
            entry["package"],
            f"{entry['ridge_alpha_relative']:g}",
            f"{entry['lasso_alpha']:g}",
            f"{entry['n_rows']:,}",
            f"{entry['runtime_s']:,.0f}" if entry.get("runtime_s") else "n/a",
        ]
        for arm, entry in sorted(configs.items())
    ]
    lines.extend(_table(rows, ["Arm", "Package", "Ridge alpha", "LASSO alpha", "Rows", "Runtime (s)"]))
    lines.append("")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    workstreams = ROOT / "results" / "workstreams"
    parser.add_argument("--dataset", default="titahi_bay_gloaming_hill_n45_sensors12")
    parser.add_argument("--original-root", default=str(workstreams / "point_vs_set_estimation_v1"))
    parser.add_argument("--repaired-root", default=str(workstreams / "point_vs_set_estimation_v1_repaired"))
    parser.add_argument("--output", default=None, help="defaults to <repaired-root>/analysis")
    parser.add_argument("--skip-census", action="store_true")
    args = parser.parse_args()

    repaired_root = Path(args.repaired_root)
    output = Path(args.output) if args.output else repaired_root / "analysis"
    manifest = analyse(
        Path(args.original_root), repaired_root, args.dataset, output, census=not args.skip_census
    )
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
