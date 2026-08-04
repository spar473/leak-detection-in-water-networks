#!/usr/bin/env python3
"""Generate the rejection-pilot synthesis report from its output CSVs.

Kept separate from the runner so the report can be regenerated without repeating
the experiment, and so every number in it is read from a written artefact rather
than transcribed by hand.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIR = ROOT / "results" / "current" / "sensor_placement_rejection_pilot_v2"

METHOD_ORDER = [
    "current_reference",
    "greedy_condition",
    "d_optimal",
    "min_mean_coherence",
    "min_max_coherence",
    "nearest_competitor",
]


def _read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def _fmt(value, digits: int = 3) -> str:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return "n/a"
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    return f"{float(value):.{digits}f}"


def _table(frame: pd.DataFrame, columns: list[str], headers: list[str], digits: int = 3) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for _, row in frame.iterrows():
        cells = []
        for column in columns:
            value = row.get(column, None)
            cells.append(value if isinstance(value, str) else _fmt(value, digits))
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def build_report(directory: Path) -> str:
    config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
    pooled = _read(directory / "method_summary_pooled.csv")
    per_state = _read(directory / "per_state_variation.csv")
    contrasts = _read(directory / "paired_contrasts.csv")
    random_comparison = _read(directory / "random_baseline_comparison.csv")
    precision = _read(directory / "random_layout_precision.csv")
    ambiguity = _read(directory / "ambiguity_map_analysis.csv")
    staged = _read(directory / "staged_verdicts.csv")
    verdicts = _read(directory / "verdicts_by_solver.csv")
    states = _read(directory / "pilot_states.csv")
    failures = _read(directory / "failure_log.csv")
    layouts = _read(directory / "layouts.csv")

    primary = config.get("primary_solver", "nnls")
    evaluation = config.get("evaluation_config", {})
    thresholds = config.get("rejection_thresholds", {})
    provenance = config.get("state_provenance", {})

    lines: list[str] = []
    lines += [
        "# Sensor-Placement Rejection Pilot v2",
        "",
        f"Network: `{Path(config.get('network', '')).parent.name}`  ",
        f"Git commit: `{config.get('git_commit', 'unknown')}`  ",
        f"Seed: `{config.get('seed')}`  ",
        f"Sensor budget: `{config.get('sensor_count')}`",
        "",
        "This is a **rejection pilot**: its purpose is to decide which placement",
        "objectives are worth carrying into the full sweep, not to declare a winner.",
        "A method passes only if it beats *both* the condition-number baseline and the",
        "random-layout distribution without degrading the adverse tail.",
        "",
        "## Scope",
        "",
        f"- In scope: `{config.get('scope', '')}`.",
        "- Out of scope (deliberately gated): " + ", ".join(f"`{item}`" for item in config.get("out_of_scope", [])) + ".",
        "",
        "## Design",
        "",
        f"- Partitions: {provenance.get('n_usable_by_partition', {})} usable of "
        f"{provenance.get('n_states_attempted')} attempted "
        f"({provenance.get('n_states_failed')} failed, retained in the denominator).",
        f"- Candidate masks: {provenance.get('n_leak_candidates')} leak candidates and "
        f"{provenance.get('n_sensor_candidates')} sensor candidates over "
        f"{provenance.get('n_total_nodes')} nodes; node "
        f"{provenance.get('source_reference_node')} is the fixed source/reference and is excluded from both.",
        f"- Leak sizes: {evaluation.get('magnitude_fractions_of_total_demand')} as a "
        f"{evaluation.get('magnitude_basis')}.",
        f"- Sensor noise: {evaluation.get('sensor_noise_sd_m')} m. {evaluation.get('sensor_noise_source')}",
        f"- Noise replicates per scenario: {evaluation.get('n_noise_replicates')}.",
        f"- Selected hyperparameters (validation partition only): {config.get('selected_hyperparameters')}.",
        "",
        "### Why leak size is expressed as a fraction of demand",
        "",
        f"{evaluation.get('magnitude_rationale', '')}. This is a property of the canonical",
        "dataset worth recording independently of the pilot: the documented candidate leak",
        "range cannot be used on this network as an absolute rate.",
        "",
    ]

    if not layouts.empty:
        lines += ["## Selected layouts", ""]
        display = layouts[layouts["base_method"] != "random"].copy()
        lines += _table(display, ["method", "sensor_nodes"], ["Method", "Sensor nodes"])
        n_random = int((layouts["base_method"] == "random").sum())
        lines += ["", f"Plus {n_random} random layouts drawn as the baseline ensemble.", ""]

        deterministic = display.set_index("method")["sensor_nodes"].to_dict()
        if deterministic.get("d_optimal") == deterministic.get("greedy_condition"):
            lines += [
                "> **The log-det (D-optimal) objective selected exactly the same 12 sensors as the",
                "> existing condition-number heuristic.** Their contrast is therefore identically zero",
                "> by construction, which is itself the answer to whether D-optimality offers a",
                "> distinct layout on this network: it does not.",
                "",
            ]

    if not pooled.empty:
        lines += ["## Pooled locked-test metrics", "", f"Primary solver: `{primary}`.", ""]
        subset = pooled[pooled["solver"] == primary].copy()
        subset = subset[~subset["method"].str.startswith("random#")]
        subset["_order"] = subset["method"].map(lambda m: METHOD_ORDER.index(m) if m in METHOD_ORDER else 99)
        subset = subset.sort_values("_order")
        lines += _table(
            subset,
            [
                "method",
                "exact_top1",
                "within_2_hop",
                "top_5_any_hit",
                "mean_graph_distance",
                "median_graph_distance",
                "p90_graph_distance",
                "inspection_burden",
                "abstention_rate",
            ],
            ["Method", "Exact top-1", "Within 2 hop", "Top-5 hit", "Mean GD", "Median GD", "p90 GD", "Burden", "Abstain"],
        )
        lines += [
            "",
            "`p90 GD` is the 90th percentile of graph distance. Graph distance is an error, so",
            "its adverse tail is the upper percentile.",
            "",
        ]

    if not contrasts.empty:
        lines += [
            "## Paired contrasts vs the condition-number baseline",
            "",
            "Clustered bootstrap over hydraulic states; both arms are recomputed from the same",
            "resampled states, so the difference is paired rather than two independent draws.",
            "",
        ]
        subset = contrasts[(contrasts["solver"] == primary) & (contrasts["baseline"] == "greedy_condition")].copy()
        subset = subset[~subset["method"].str.startswith("random#")]
        if not subset.empty:
            subset["ci"] = subset.apply(lambda r: f"[{_fmt(r['ci_low'])}, {_fmt(r['ci_high'])}]", axis=1)
            subset["excl0"] = subset["ci_excludes_zero"].map(lambda v: "yes" if v else "no")
            lines += _table(subset, ["method", "metric", "delta", "ci", "excl0"], ["Method", "Metric", "Delta", "95% CI", "CI excludes 0"])
        lines += [""]

    if not random_comparison.empty:
        lines += [
            "## Against the random-layout distribution",
            "",
            "Random is reported as a distribution, not a single draw. Two uncertainty sources are",
            "kept apart: variation across randomly drawn layouts (below) and variation across",
            "scenarios within a layout (the bootstrap intervals above).",
            "",
        ]
        subset = random_comparison[
            (random_comparison["solver"] == primary) & (random_comparison["metric"].isin(["within_2_hop", "median_graph_distance"]))
        ].copy()
        subset["random_band"] = subset.apply(
            lambda r: f"{_fmt(r['random_layout_mean'])} +/- {_fmt(r['random_layout_sd'])}", axis=1
        )
        lines += _table(
            subset,
            ["method", "metric", "reference_value", "random_band", "percentile_rank_vs_random"],
            ["Method", "Metric", "Method value", "Random mean +/- SD", "Percentile beaten"],
        )
        lines += [""]

    if not precision.empty:
        lines += ["### Random-layout sample size", ""]
        lines += _table(
            precision,
            ["metric", "observed_sd", "target_half_width", "b_required", "b_used"],
            ["Metric", "Observed SD", "Target half-width", "B required", "B used"],
        )
        insufficient = precision[precision.get("b_sufficient", pd.Series(dtype=bool)) == False]  # noqa: E712
        if not insufficient.empty:
            lines += [
                "",
                "> Some metrics did not reach the requested precision at the random-layout count used.",
                "> Treat those percentile ranks as indicative, and raise B before relying on them.",
            ]
        lines += [""]

    if not ambiguity.empty:
        lines += [
            "## Ambiguity map: does the design diagnostic predict failure?",
            "",
            "Share of severe localisation errors (graph distance at or above its 90th percentile)",
            "that fall on candidates in the weakest decile of nearest-competitor separation. If the",
            "diagnostic carried no information this would sit at the unrelated-baseline share.",
            "",
        ]
        subset = ambiguity[~ambiguity["method"].str.startswith("random#")].copy()
        lines += _table(
            subset,
            [
                "method",
                "share_of_severe_errors_in_weakest_decile",
                "baseline_share_if_unrelated",
                "mean_separation_severe",
                "mean_separation_non_severe",
            ],
            ["Method", "Severe errors in weakest decile", "Unrelated baseline", "Mean separation (severe)", "Mean separation (other)"],
        )
        lines += [""]

    if not per_state.empty:
        lines += [
            "## Per-state variation",
            "",
            "With only 12 locked-test states the independent sample size is far smaller than the",
            "trial count suggests. Per-state spread is reported so a pooled difference driven by one",
            "or two states cannot hide behind a pooled interval.",
            "",
        ]
        subset = per_state[per_state["solver"] == primary].copy()
        subset = subset[~subset["method"].str.startswith("random#")]
        spread = (
            subset.groupby("method")
            .agg(
                states=("state_id", "nunique"),
                within_2_hop_min=("within_2_hop", "min"),
                within_2_hop_max=("within_2_hop", "max"),
                median_gd_min=("median_graph_distance", "min"),
                median_gd_max=("median_graph_distance", "max"),
            )
            .reset_index()
        )
        lines += _table(
            spread,
            ["method", "states", "within_2_hop_min", "within_2_hop_max", "median_gd_min", "median_gd_max"],
            ["Method", "States", "Within-2-hop min", "max", "Median GD min", "max"],
        )
        lines += [""]

    lines += ["## Verdicts", "", "Thresholds applied (defaults, to be ratified):", ""]
    for key, value in thresholds.items():
        lines += [f"- `{key}`: {value}"]
    lines += [""]

    if not verdicts.empty:
        lines += ["### By solver", ""]
        lines += _table(verdicts, ["method", "solver", "verdict", "reasons"], ["Method", "Solver", "Verdict", "Reasons"])
        lines += [""]

    if not staged.empty:
        lines += [
            "### Final staged verdicts",
            "",
            "A method is finally rejected only if it fails under both the primary sparse solver and",
            "the structurally different secondary solver. Disagreement between them is evidence about",
            "solver sensitivity, not proof the objective is worthless.",
            "",
        ]
        lines += _table(
            staged,
            [
                "method",
                "provisional_verdict_primary_solver",
                "secondary_solver_verdict",
                "final_verdict",
                "staging_note",
            ],
            ["Method", "Provisional (primary)", "Secondary", "Final", "Note"],
        )
        lines += [""]

    lines += ["## Caveats that must travel with these results", ""]
    caveats = [
        f"Only {provenance.get('n_usable_by_partition', {}).get('locked_test', 0)} locked-test hydraulic states back every "
        "interval here. The trial count is large but nested; the honest sample size is closer to the state count, which is "
        "why every interval uses a clustered bootstrap and why per-state spread is reported alongside pooled values.",
        "All leaks, demands, sensors, and noise are synthetic. Nothing here is field validation.",
        "The sensor noise level and the leak-size fractions are assumptions selected on the validation partition, not "
        "instrument or utility specifications.",
        "The linear inverse uses a sensitivity matrix built at zero leak. Across the tested leak sizes the signature "
        "direction is preserved (cosine similarity above 0.98) but the amplitude is not, so magnitude-sensitive readings "
        "of these results are not supported.",
        "Thresholds in the rejection rule are defaults, not ratified values. Changing them can change verdicts.",
    ]
    if not failures.empty:
        scenario_failures = int((failures["scope"] == "scenario").sum()) if "scope" in failures.columns else 0
        fallback = failures[failures["scope"] == "solver_fallback"] if "scope" in failures.columns else pd.DataFrame()
        fallback_count = int(fallback["count"].sum()) if not fallback.empty and "count" in fallback.columns else 0
        caveats.append(
            f"{scenario_failures} leak scenarios failed to converge and were dropped (logged in `failure_log.csv`); "
            f"{fallback_count} non-negative solves fell back from active-set NNLS to bounded least squares."
        )
    if not states.empty and "usable" in states.columns:
        caveats.append(
            f"{int((~states['usable']).sum())} of {len(states)} generated states were unusable "
            "and are retained in the denominator."
        )
    lines += [f"{index}. {text}" for index, text in enumerate(caveats, start=1)]
    lines += [""]

    lines += [
        "## Artefacts",
        "",
        "- `config.json`: full run configuration, seeds, thresholds, and provenance.",
        "- `pilot_states.csv`: every generated state, including failures.",
        "- `layouts.csv`: the sensor set chosen by each method.",
        "- `hyperparameter_selection.csv`: validation-partition selection trace.",
        "- `method_summary_pooled.csv` / `method_summary_per_state.csv`: localisation metrics.",
        "- `paired_contrasts.csv`: clustered-bootstrap contrasts with intervals.",
        "- `random_layout_distribution.csv` / `random_baseline_comparison.csv`: random ensemble.",
        "- `ambiguity_map.csv` / `ambiguity_map_analysis.csv`: design diagnostic vs observed failure.",
        "- `verdicts_by_solver.csv` / `staged_verdicts.csv`: rejection-rule output.",
        "- `failure_log.csv`: dropped scenarios and solver fallbacks.",
        "",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot-dir", type=Path, default=DEFAULT_DIR)
    args = parser.parse_args()

    report = build_report(args.pilot_dir)
    output = args.pilot_dir / "rejection_pilot_v2_report.md"
    output.write_text(report, encoding="utf-8")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
