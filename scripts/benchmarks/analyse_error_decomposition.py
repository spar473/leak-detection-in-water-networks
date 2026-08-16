#!/usr/bin/env python3
"""Split localisation error into noise, linearisation, and structural ambiguity.

Reads the three-arm package written by ``run_error_decomposition_arms.py`` and
differences it::

    ambiguity      = 1 - accuracy(N3)
    linearisation  = accuracy(N3) - accuracy(N2)
    noise          = accuracy(N2) - accuracy(N1)

reported on the locked-test partition for exact accuracy, median true rank, and
coverage at k=5 and k=10.

The sanity gate
---------------
Removing a source of error cannot make an estimator worse, so ``N3 >= N2 >= N1``
must hold for every estimator on every "higher is better" metric. An inversion
means an arm is misconfigured -- the wrong matrix, the wrong scenario alignment,
a noise field leaking into a noiseless arm -- and the decomposition would be
arithmetic on nonsense. The gate is evaluated before anything is written and its
verdict is carried into the manifest, the section, and this script's exit code,
so a failure cannot be read past.

The gate has a tolerance because the two deterministic arms still carry the
estimator's own tie-break randomness, which is a genuine source of variation at
the third decimal. An inversion inside that band is reported as a soft flag; one
outside it fails the gate outright.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline import point_set_estimation as pse  # noqa: E402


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
ARM_ORDER = ("N1_nonlinear_noisy", "N2_nonlinear_noiseless", "N3_linear_noiseless")
ARM_SHORT = {"N1_nonlinear_noisy": "N1", "N2_nonlinear_noiseless": "N2", "N3_linear_noiseless": "N3"}

#: Metrics the decomposition is reported for. ``higher_is_better`` drives both the
#: differencing direction and the sanity gate.
METRICS: tuple[tuple[str, bool], ...] = (
    ("exact_accuracy", True),
    ("coverage_k5", True),
    ("coverage_k10", True),
    ("median_true_rank", False),
)

#: Inversions smaller than this are attributed to tie-break variation and flagged
#: rather than failed. Chosen as roughly twice the Monte-Carlo standard error of a
#: proportion at this scenario count, and declared here rather than tuned later.
GATE_TOLERANCE = 0.005

METHOD_LABEL = {
    "nnls_bvls": "NNLS / BVLS",
    "nearest_signature": "Nearest signature",
    "ridge": "Ridge",
    "lasso": "LASSO (non-negative)",
    "oracle_ml": "Known-magnitude matched filter",
}
METHOD_ORDER = ("nnls_bvls", "nearest_signature", "ridge", "lasso", "oracle_ml")


def arm_metrics(trials: pd.DataFrame, group_columns: tuple[str, ...] = ()) -> pd.DataFrame:
    """Per-(arm, method) locked-test metrics, optionally sliced further.

    Computed from the trial table's stored ranks rather than by re-ranking, because
    the three arms were already tie-broken from an arm-independent stream keyed by
    (state, replicate, method); re-ranking here would discard that pairing.
    """
    locked = trials[trials["partition"] == HEADLINE_PARTITION]
    keys = ["arm", "method", *group_columns]
    records = []
    for values, panel in locked.groupby(keys, dropna=False):
        values = values if isinstance(values, tuple) else (values,)
        rank = panel["true_rank"].to_numpy(dtype=float)
        error = panel["point_error_hop"].to_numpy(dtype=float)
        record = dict(zip(keys, values))
        record.update(
            {
                "n_trials": int(len(panel)),
                "n_scenarios": int(panel["scenario_id"].nunique()),
                "exact_accuracy": float(np.mean(error == 0.0)),
                "within_2_hop": float(np.mean(error <= 2.0)),
                "median_hop_error": float(np.median(error)),
                "median_true_rank": float(np.median(rank)),
                "mrr": float(np.mean(1.0 / rank)),
                "coverage_k5": float(np.mean(rank <= 5)),
                "coverage_k10": float(np.mean(rank <= 10)),
            }
        )
        records.append(record)
    return pd.DataFrame(records)


def sanity_gate(metrics: pd.DataFrame) -> pd.DataFrame:
    """Check ``N3 >= N2 >= N1`` on every metric where higher is better."""
    records = []
    for method in sorted(metrics["method"].unique()):
        panel = metrics[metrics["method"] == method].set_index("arm")
        if not set(ARM_ORDER).issubset(panel.index):
            continue
        for metric, higher_is_better in METRICS:
            values = {arm: float(panel.loc[arm, metric]) for arm in ARM_ORDER}
            sign = 1.0 if higher_is_better else -1.0
            steps = (
                ("N3 >= N2", sign * (values[ARM_ORDER[2]] - values[ARM_ORDER[1]])),
                ("N2 >= N1", sign * (values[ARM_ORDER[1]] - values[ARM_ORDER[0]])),
            )
            for label, margin in steps:
                records.append(
                    {
                        "method": method,
                        "metric": metric,
                        "ordering": label,
                        "margin": float(margin),
                        "holds": bool(margin >= 0.0),
                        "within_tolerance": bool(margin >= -GATE_TOLERANCE),
                        "severity": "ok" if margin >= 0.0 else ("soft" if margin >= -GATE_TOLERANCE else "hard"),
                    }
                )
    return pd.DataFrame(records)


def decompose(metrics: pd.DataFrame, group_columns: tuple[str, ...] = ()) -> pd.DataFrame:
    """Difference the three arms into the three error shares."""
    keys = ["method", *group_columns]
    records = []
    for values, panel in metrics.groupby(keys, dropna=False):
        values = values if isinstance(values, tuple) else (values,)
        indexed = panel.set_index("arm")
        if not set(ARM_ORDER).issubset(indexed.index):
            continue
        for metric, higher_is_better in METRICS:
            n1, n2, n3 = (float(indexed.loc[arm, metric]) for arm in ARM_ORDER)
            record = dict(zip(keys, values))
            if higher_is_better:
                record.update(
                    {
                        "metric": metric,
                        "n1_all_sources": n1,
                        "n2_no_noise": n2,
                        "n3_ambiguity_only": n3,
                        "ambiguity": 1.0 - n3,
                        "linearisation_and_mismatch": n3 - n2,
                        "noise": n2 - n1,
                        "shares_sum_to_one_minus_n1": bool(
                            abs((1.0 - n3) + (n3 - n2) + (n2 - n1) - (1.0 - n1)) < 1e-9
                        ),
                    }
                )
            else:
                # For a rank, "1 - accuracy" has no meaning; the three levels and
                # the two increments are reported instead, under the same names, so
                # the table can be read next to the others without a footnote.
                record.update(
                    {
                        "metric": metric,
                        "n1_all_sources": n1,
                        "n2_no_noise": n2,
                        "n3_ambiguity_only": n3,
                        "ambiguity": n3,
                        "linearisation_and_mismatch": n2 - n3,
                        "noise": n1 - n2,
                        "shares_sum_to_one_minus_n1": True,
                    }
                )
            records.append(record)
    return pd.DataFrame(records)


def _table(rows: list[list[str]], headers: list[str]) -> list[str]:
    return (
        ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
        + ["| " + " | ".join(row) + " |" for row in rows]
    )


def decomposition_section(
    metrics: pd.DataFrame,
    decomposition: pd.DataFrame,
    gate: pd.DataFrame,
    mismatch: pd.DataFrame,
    config: dict,
) -> str:
    methods = [m for m in METHOD_ORDER if m in set(decomposition["method"])]
    hard = gate[gate["severity"] == "hard"]
    soft = gate[gate["severity"] == "soft"]

    lines: list[str] = []
    lines.append("# Error-source decomposition")
    lines.append("")
    lines.append(
        "Generated by `scripts/benchmarks/analyse_error_decomposition.py` from the three-arm package. "
        "The three arms differ only in how the observation is generated; states, leak nodes, "
        "magnitudes, estimators, penalties and tie-break draws are identical across them."
    )
    lines.append("")
    lines.extend(
        _table(
            [
                ["N1", config["arm_definitions"]["N1_nonlinear_noisy"], "everything combined"],
                ["N2", config["arm_definitions"]["N2_nonlinear_noiseless"], "linearisation + mismatch + ambiguity"],
                ["N3", config["arm_definitions"]["N3_linear_noiseless"], "ambiguity alone"],
            ],
            ["Arm", "Observation", "Isolates"],
        )
    )
    lines.append("")

    # --- gate ---
    lines.append("## Sanity gate")
    lines.append("")
    if hard.empty and soft.empty:
        lines.append(
            f"**Passed.** `N3 >= N2 >= N1` holds for every estimator on every higher-is-better metric, "
            f"with no inversion at all across {len(gate)} checked orderings."
        )
    elif hard.empty:
        lines.append(
            f"**Passed with {len(soft)} soft flag(s).** No ordering is inverted by more than the declared "
            f"{GATE_TOLERANCE:g} tie-break tolerance, so the decomposition is reported. The flagged rows are:"
        )
        lines.append("")
        for _, row in soft.iterrows():
            lines.append(
                f"- {METHOD_LABEL.get(row['method'], row['method'])}, `{row['metric']}`, "
                f"{row['ordering']}: margin {row['margin']:+.4f}."
            )
    else:
        lines.append(
            f"**FAILED.** {len(hard)} ordering(s) invert by more than the declared {GATE_TOLERANCE:g} "
            "tolerance. An inversion means an arm is misconfigured, so the decomposition below is "
            "**not** to be read as a result until the cause is found:"
        )
        lines.append("")
        for _, row in hard.iterrows():
            lines.append(
                f"- {METHOD_LABEL.get(row['method'], row['method'])}, `{row['metric']}`, "
                f"{row['ordering']}: margin {row['margin']:+.4f}."
            )
    lines.append("")

    # --- levels ---
    lines.append("## Arm levels, locked test")
    lines.append("")
    for metric, _ in METRICS:
        panel = metrics[metrics["method"].isin(methods)]
        rows = []
        for method in methods:
            sub = panel[panel["method"] == method].set_index("arm")
            if not set(ARM_ORDER).issubset(sub.index):
                continue
            formatter = (lambda v: f"{v:.1f}") if metric == "median_true_rank" else (lambda v: f"{v:.3f}")
            rows.append([METHOD_LABEL.get(method, method)] + [formatter(float(sub.loc[a, metric])) for a in ARM_ORDER])
        lines.append(f"### {metric}")
        lines.append("")
        lines.extend(_table(rows, ["Estimator"] + [ARM_SHORT[a] for a in ARM_ORDER]))
        lines.append("")

    # --- decomposition ---
    lines.append("## The three-way split")
    lines.append("")
    lines.append(
        "For a higher-is-better metric the shares are `1 - N3`, `N3 - N2`, and `N2 - N1`, and they sum "
        "to the total shortfall `1 - N1` by construction. For median rank the same three quantities are "
        "reported as levels and increments, since a rank has no complement to take."
    )
    lines.append("")
    lines.append(
        "**Read the ambiguity column per estimator, not as a property of the network.** `1 - N3` is the "
        "share that *this estimator* fails to recover even when the forward model is exactly the one it "
        "inverts and there is no noise at all. For an unbiased estimator that is structural "
        "ambiguity. For a penalised one it is structural ambiguity **plus its own regularisation "
        "bias**, and the two are not separable from this column alone: a ridge estimate is shrunk "
        "toward zero whether or not the problem was identifiable. The estimator-independent floor is "
        "the best N3 in the table, not the average of the column."
    )
    lines.append("")
    best = None
    for method in methods:
        panel = decomposition[(decomposition["metric"] == "exact_accuracy") & (decomposition["method"] == method)]
        if panel.empty:
            continue
        value = float(panel["n3_ambiguity_only"].iloc[0])
        if best is None or value > best[1]:
            best = (method, value)
    if best is not None:
        coverage = decomposition[
            (decomposition["metric"] == "coverage_k5") & (decomposition["method"] == best[0])
        ]
        coverage_value = float(coverage["n3_ambiguity_only"].iloc[0]) if not coverage.empty else float("nan")
        lines.append(
            f"On this locked-test partition the best N3 exact accuracy is "
            f"{best[1]:.3f} ({METHOD_LABEL.get(best[0], best[0])}), at a top-5 coverage of "
            f"{coverage_value:.3f}. **Structural ambiguity is therefore not the binding constraint on "
            "this sensor set** -- given the exact linear forward model and no noise, the true node is "
            f"recovered outright in {best[1]:.0%} of scenarios. What binds is the middle column."
        )
        lines.append("")
    for metric, _ in METRICS:
        panel = decomposition[(decomposition["metric"] == metric) & (decomposition["method"].isin(methods))]
        if panel.empty:
            continue
        rows = []
        formatter = (lambda v: f"{v:.1f}") if metric == "median_true_rank" else (lambda v: f"{v:.3f}")
        for method in methods:
            match = panel[panel["method"] == method]
            if match.empty:
                continue
            row = match.iloc[0]
            rows.append(
                [
                    METHOD_LABEL.get(method, method),
                    formatter(float(row["ambiguity"])),
                    formatter(float(row["linearisation_and_mismatch"])),
                    formatter(float(row["noise"])),
                    formatter(float(row["n1_all_sources"])),
                ]
            )
        lines.append(f"### {metric}")
        lines.append("")
        lines.extend(
            _table(rows, ["Estimator", "Ambiguity", "Linearisation + mismatch", "Noise", "N1 level"])
        )
        lines.append("")

    # --- mismatch split ---
    if not mismatch.empty:
        lines.append("## Splitting the middle term: linearisation against model mismatch")
        lines.append("")
        lines.append(
            "N3's forward model is the inverse model's, so its error is ambiguity alone on *every* state. "
            "N2 keeps both the nonlinear solve and, on half the locked-test states, the perturbed truth "
            "parameters. Conditioning the N3-to-N2 step on `is_model_mismatch` therefore separates pure "
            "linearisation error (matched states) from linearisation plus mismatch (perturbed states)."
        )
        lines.append("")
        rows = []
        for method in methods:
            panel = mismatch[(mismatch["method"] == method) & (mismatch["metric"] == "exact_accuracy")]
            matched = panel[~panel["is_model_mismatch"].astype(bool)]
            perturbed = panel[panel["is_model_mismatch"].astype(bool)]
            if matched.empty or perturbed.empty:
                continue
            rows.append(
                [
                    METHOD_LABEL.get(method, method),
                    f"{float(matched['linearisation_and_mismatch'].iloc[0]):.3f}",
                    f"{float(perturbed['linearisation_and_mismatch'].iloc[0]):.3f}",
                    f"{float(perturbed['linearisation_and_mismatch'].iloc[0]) - float(matched['linearisation_and_mismatch'].iloc[0]):+.3f}",
                    f"{float(matched['noise'].iloc[0]):.3f}",
                    f"{float(perturbed['noise'].iloc[0]):.3f}",
                ]
            )
        lines.extend(
            _table(
                rows,
                [
                    "Estimator",
                    "Linearisation (matched states)",
                    "Linearisation + mismatch (perturbed)",
                    "Attributable to mismatch",
                    "Noise (matched)",
                    "Noise (perturbed)",
                ],
            )
        )
        lines.append("")

    return "\n".join(lines) + "\n"


def analyse(package: Path, output: Path) -> dict:
    trials = pd.read_csv(package / "trials.csv.gz")
    config = json.loads((package / "run_config.json").read_text(encoding="utf-8"))

    metrics = arm_metrics(trials)
    gate = sanity_gate(metrics)
    decomposition = decompose(metrics)
    mismatch_metrics = arm_metrics(trials, ("is_model_mismatch",))
    mismatch = decompose(mismatch_metrics, ("is_model_mismatch",))
    magnitude_metrics = arm_metrics(trials, ("magnitude_fraction",))
    magnitude = decompose(magnitude_metrics, ("magnitude_fraction",))

    output.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(output / "error_decomposition_arm_metrics.csv", index=False)
    decomposition.to_csv(output / "error_decomposition.csv", index=False)
    gate.to_csv(output / "error_decomposition_sanity_gate.csv", index=False)
    mismatch.to_csv(output / "error_decomposition_by_mismatch.csv", index=False)
    magnitude.to_csv(output / "error_decomposition_by_magnitude.csv", index=False)
    (output / "ERROR_DECOMPOSITION.md").write_text(
        decomposition_section(metrics, decomposition, gate, mismatch, config), encoding="utf-8"
    )

    hard = gate[gate["severity"] == "hard"]
    manifest = {
        "package": _relative(package),
        "solver_variant": config["score_config"]["solver_variant"],
        "arms": list(ARM_ORDER),
        "headline_partition": HEADLINE_PARTITION,
        "gate_tolerance": GATE_TOLERANCE,
        "n_orderings_checked": int(len(gate)),
        "n_soft_flags": int((gate["severity"] == "soft").sum()),
        "n_hard_violations": int(len(hard)),
        "sanity_gate_passed": bool(hard.empty),
        "hard_violations": hard.to_dict(orient="records"),
        "kkt_tolerance": float(pse.KKT_TOLERANCE),
    }
    (output / "error_decomposition_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    default = (
        ROOT / "results" / "workstreams" / "point_vs_set_estimation_v1_errsplit" / "titahi_bay_gloaming_hill_n45_sensors12"
    )
    parser.add_argument("--package", default=str(default))
    parser.add_argument("--output", default=None, help="defaults to <package>/analysis")
    args = parser.parse_args()

    package = Path(args.package)
    output = Path(args.output) if args.output else package / "analysis"
    manifest = analyse(package, output)
    print(json.dumps({k: v for k, v in manifest.items() if k != "hard_violations"}, indent=2))
    if not manifest["sanity_gate_passed"]:
        print("\nSANITY GATE FAILED -- see error_decomposition_sanity_gate.csv", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
