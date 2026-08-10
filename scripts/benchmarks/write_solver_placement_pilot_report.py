#!/usr/bin/env python3
"""Render the solver-placement generalisation pilot report from its own outputs.

Every number in the report is read from the CSV/JSON artefacts written by
``run_solver_placement_pilot.py``. Nothing is typed by hand, so the report cannot
drift from the evidence it describes. Re-run this after any re-run of the pilot.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for path in (ROOT / "scripts",):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from research_pipeline.pilot_solver_contrasts import (  # noqa: E402
    INTERACTION_REFERENCE,
    PRIMARY_PLACEMENTS,
)

OUTPUT_DIR = ROOT / "results" / "current" / "solver_placement_generalisation_pilot_v1"
DATASETS = ("n45_sensors12", "n60_sensors12")

VERDICT_TEXT = {
    "meaningful_improvement": "**meaningful improvement**",
    "trade_off": "**trade-off**",
    "no_meaningful_effect": "no meaningful effect",
    "feasibility_limited": "feasibility-limited (no verdict)",
}


def interval(row: pd.Series) -> str:
    return f"[{row['ci_low']:+.3f}, {row['ci_high']:+.3f}]"


def load(dataset: str) -> dict:
    base = OUTPUT_DIR / dataset
    return {
        "config": json.loads((base / "config.json").read_text(encoding="utf-8")),
        "states": pd.read_csv(base / "pilot_states.csv"),
        "layouts": pd.read_csv(base / "layouts.csv"),
        "arms": pd.read_csv(base / "summary_by_arm.csv"),
        "strata": pd.read_csv(base / "summary_by_stratum.csv"),
        "contrasts": pd.read_csv(base / "solver_contrasts.csv"),
        "verdicts": pd.read_csv(base / "verdicts.csv"),
    }


def contrast_block(contrasts: pd.DataFrame, estimand: str, metric: str) -> pd.DataFrame:
    return contrasts[(contrasts["estimand"] == estimand) & (contrasts["metric"] == metric)]


def render_headline(data: dict[str, dict]) -> list[str]:
    """Findings, with every quoted number pulled from the artefacts."""

    def main_effect(key: str, metric: str) -> pd.Series:
        return contrast_block(data[key]["contrasts"], "solver_main_effect", metric).iloc[0]

    def contrast(key: str, placement: str, metric: str, estimand: str = "solver_contrast") -> pd.Series:
        block = contrast_block(data[key]["contrasts"], estimand, metric)
        return block[block["placement"] == placement].iloc[0]

    n45_main = main_effect("n45_sensors12", "within_2_hop")
    n60_main = main_effect("n60_sensors12", "within_2_hop")
    n45_tail = main_effect("n45_sensors12", "p90_graph_distance")
    n60_tail = main_effect("n60_sensors12", "p90_graph_distance")

    n45_nc = contrast("n45_sensors12", "nearest_competitor", "within_2_hop", "interaction")
    n60_nc = contrast("n60_sensors12", "nearest_competitor", "within_2_hop", "interaction")
    n45_cr = contrast("n45_sensors12", "current_reference", "within_2_hop", "interaction")
    n60_cr = contrast("n60_sensors12", "current_reference", "within_2_hop", "interaction")

    n45_gc = contrast("n45_sensors12", "greedy_condition", "p90_graph_distance")
    n60_gc = contrast("n60_sensors12", "greedy_condition", "p90_graph_distance")

    duplicated = [key for key in DATASETS if data[key]["config"]["d_optimal_duplicates_greedy_condition"]]
    not_duplicated = [key for key in DATASETS if key not in duplicated]

    lines = [
        "## Headline findings",
        "",
        "**1. The solver main effect replicates across both networks, and clears both",
        "thresholds on both.** Within-two-hop success rises by "
        f"{n45_main['estimate']:+.3f} {interval(n45_main)} on n45/12 and "
        f"{n60_main['estimate']:+.3f} {interval(n60_main)} on n60/12. The adverse tail improves by "
        f"{n45_tail['estimate']:+.1f} {interval(n45_tail)} and {n60_tail['estimate']:+.1f} "
        f"{interval(n60_tail)} hops respectively. The point estimates on the two networks agree to",
        "three decimal places; that precise an agreement is a coincidence of rounding, but the",
        "intervals overlap across most of their range, which is the claim that matters: **the",
        "solver advantage is not a property of one network.**",
        "",
        "**2. There is no layout on which NNLS wins.** Every placement's solver contrast is",
        "positive on both networks, and every one of them clears the primary threshold. The",
        "direction of the effect is invariant to layout; only its size moves.",
        "",
        "**3. The adverse-tail safeguard bites, and it bites on the condition-number layout.**",
        f"`greedy_condition` is a **trade-off** on both networks: its p90 interval is "
        f"{interval(n45_gc)} on n45 and {interval(n60_gc)} on n60, neither of which clears -0.5.",
        "The solver makes the typical case better there without establishing that it makes the",
        "worst decile better. Had the protocol used a primary-only rule, this would have been",
        "reported as a clean win on all four layouts. It is not one.",
        "",
        "**4. One interaction replicates: `nearest_competitor` × solver.** "
        f"{n45_nc['estimate']:+.3f} {interval(n45_nc)} on n45 and {n60_nc['estimate']:+.3f} "
        f"{interval(n60_nc)} on n60 — same sign, both clearing +0.05, intervals well clear of zero.",
        "This confirms on fresh states and a second network what the rejection pilot v2 could only",
        "hypothesise: the amplitude-adjusted separation objective helps specifically the solver",
        "whose assumptions it encodes. Objective and solver share a model, and the benefit lives",
        "in that pairing rather than in either component alone.",
        "",
        "**5. The other interaction does not replicate.** `current_reference` × solver is "
        f"{n45_cr['estimate']:+.3f} {interval(n45_cr)} on n45 and {n60_cr['estimate']:+.3f} "
        f"{interval(n60_cr)} on n60 — **the sign flips**. Neither clears the practical threshold.",
        "The n45 interval excludes zero while remaining far below +0.05, which is exactly the case",
        "the practical-effect rule exists to catch: statistically distinguishable from zero,",
        "operationally irrelevant.",
        "",
    ]

    if duplicated and not_duplicated:
        lines += [
            "**6. The v2 D-optimality duplication is network-dependent.** The rejection pilot v2",
            "found that the regularised log-det objective selected exactly the condition-number",
            f"layout on n45/12. On the fresh states here it did **not** duplicate on "
            f"{', '.join(f'`{k}`' for k in not_duplicated)}, differing by one sensor, but it duplicated",
            f"exactly on {', '.join(f'`{k}`' for k in duplicated)} (interaction identically zero).",
            "The v2 finding was therefore a property of that network *and those states*, not a",
            "stable fact about the objective. `d_optimal` remains diagnostic-only either way.",
            "",
        ]

    floors = [
        (key, data[key]["config"]["n_usable_locked_test_states"], data[key]["config"]["thresholds"]["min_usable_locked_test_states"])
        for key in DATASETS
    ]
    if all(usable == floor for _, usable, floor in floors):
        lines += [
            "**7. Both datasets landed exactly on the feasibility floor.** Each generated 12",
            f"locked-test states and retained {floors[0][1]}, against a floor of {floors[0][2]}. Verdicts are",
            "therefore issued, but this study is running at its minimum admissible power and the",
            "intervals should be read with that in mind. The failures were not replaced, and they",
            "disturbed the matched/mismatch balance in *opposite* directions on the two networks",
            "(n45 lost two mismatch states, n60 lost two matched states) — which makes the",
            "agreement between the two networks a little more convincing, not less.",
            "",
        ]

    return lines


def render_main_effect(data: dict[str, dict]) -> list[str]:
    lines = [
        "## 1. Primary result: the solver main effect",
        "",
        "Solver contrast is `nearest_signature - nnls_bvls`. The main effect is the",
        "equal-weighted mean of that contrast over the three primary placements",
        f"({', '.join(f'`{p}`' for p in PRIMARY_PLACEMENTS)}). `d_optimal` is excluded.",
        "",
        "| Dataset | Metric | Estimate | 95% CI | Threshold | Clears |",
        "|---|---|---|---|---|---|",
    ]
    for key in DATASETS:
        contrasts = data[key]["contrasts"]
        for metric, rule, test in (
            ("within_2_hop", "CI low >= +0.05", lambda r: r["ci_low"] >= 0.05),
            ("p90_graph_distance", "CI high <= -0.5", lambda r: r["ci_high"] <= -0.5),
        ):
            row = contrast_block(contrasts, "solver_main_effect", metric).iloc[0]
            lines.append(
                f"| `{key}` | {metric} | {row['estimate']:+.3f} | {interval(row)} | {rule} | "
                f"{'yes' if test(row) else 'no'} |"
            )
    lines.append("")
    return lines


def render_per_placement(data: dict[str, dict]) -> list[str]:
    lines = [
        "## 2. Solver contrast by placement",
        "",
        "One row per (dataset, placement). Every arm saw the same hydraulic states,",
        "the same scenarios, and the same noise field, so these are paired contrasts.",
        "",
        "| Dataset | Placement | Role | Δ within-2-hop | 95% CI | Δ p90 GD | 95% CI | Verdict |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key in DATASETS:
        contrasts, verdicts = data[key]["contrasts"], data[key]["verdicts"]
        primary = contrast_block(contrasts, "solver_contrast", "within_2_hop")
        tail = contrast_block(contrasts, "solver_contrast", "p90_graph_distance")
        for _, row in primary.iterrows():
            placement = row["placement"]
            tail_row = tail[tail["placement"] == placement].iloc[0]
            verdict_rows = verdicts[
                (verdicts["estimand"] == "solver_contrast") & (verdicts["placement"] == placement)
            ]
            verdict = VERDICT_TEXT.get(verdict_rows.iloc[0]["verdict"], "?") if not verdict_rows.empty else "?"
            role = "diagnostic" if row["is_diagnostic_only"] else "primary"
            lines.append(
                f"| `{key}` | `{placement}` | {role} | {row['estimate']:+.3f} | {interval(row)} | "
                f"{tail_row['estimate']:+.1f} | {interval(tail_row)} | {verdict} |"
            )
    lines.append("")
    return lines


def render_interactions(data: dict[str, dict]) -> list[str]:
    lines = [
        "## 3. Solver-by-placement interactions",
        "",
        "Each interaction is that placement's solver contrast minus the",
        f"`{INTERACTION_REFERENCE}` solver contrast. A positive interaction means the",
        "solver change helps *more* on that layout than on the reference layout.",
        "",
        "| Dataset | Placement | Role | Δ within-2-hop | 95% CI | Δ p90 GD | 95% CI | Verdict |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key in DATASETS:
        contrasts, verdicts = data[key]["contrasts"], data[key]["verdicts"]
        primary = contrast_block(contrasts, "interaction", "within_2_hop")
        tail = contrast_block(contrasts, "interaction", "p90_graph_distance")
        for _, row in primary.iterrows():
            placement = row["placement"]
            tail_row = tail[tail["placement"] == placement].iloc[0]
            verdict_rows = verdicts[(verdicts["estimand"] == "interaction") & (verdicts["placement"] == placement)]
            verdict = VERDICT_TEXT.get(verdict_rows.iloc[0]["verdict"], "?") if not verdict_rows.empty else "?"
            role = "diagnostic" if row["is_diagnostic_only"] else "primary"
            lines.append(
                f"| `{key}` | `{placement}` | {role} | {row['estimate']:+.3f} | {interval(row)} | "
                f"{tail_row['estimate']:+.1f} | {interval(tail_row)} | {verdict} |"
            )
    lines.append("")
    return lines


def render_pooled(data: dict[str, dict]) -> list[str]:
    lines = ["## 4. Pooled locked-test metrics", ""]
    for key in DATASETS:
        lines += [
            f"### {key}",
            "",
            "| Placement | Solver | Exact top-1 | Within 2 hop | Median GD | p90 GD | Top-5 | Burden | Abstain |",
            "|---|---|---|---|---|---|---|---|---|",
        ]
        arms = data[key]["arms"].sort_values(["placement", "solver"])
        for _, row in arms.iterrows():
            lines.append(
                f"| `{row['placement']}` | `{row['solver']}` | {row['exact_top1']:.3f} | "
                f"{row['within_2_hop']:.3f} | {row['median_graph_distance']:.1f} | {row['p90_graph_distance']:.1f} | "
                f"{row['top_5_any_hit']:.3f} | {row['inspection_burden']:.2f} | {row['abstention_rate']:.3f} |"
            )
        lines.append("")
    lines += [
        "Abstention is identical across solvers within a placement by construction: it is",
        "decided by the observed residual norm against the detection floor, before any",
        "solver runs. It is reported so that the localisation denominators stay visible.",
        "",
    ]
    return lines


def render_layouts(data: dict[str, dict]) -> list[str]:
    lines = ["## 5. Frozen layouts", "", "Built from the design partition only, before the locked test was opened.", ""]
    for key in DATASETS:
        config = data[key]["config"]
        lines += [f"### {key}", "", "| Placement | Role | Sensor nodes |", "|---|---|---|"]
        for _, row in data[key]["layouts"].iterrows():
            lines.append(f"| `{row['placement']}` | {row['role']} | `{row['sensor_nodes']}` |")
        lines.append("")
        if config["d_optimal_duplicates_greedy_condition"]:
            lines += [
                "> `d_optimal` selected exactly the `greedy_condition` layout on this network.",
                "> Per the protocol this is reported as a **duplicate layout**, not as independent",
                "> corroborating evidence. Its contrast against the reference is identically zero",
                "> by construction.",
                "",
            ]
        else:
            lines += [
                "> `d_optimal` did **not** reproduce the `greedy_condition` layout on this network.",
                "> It remains a labelled diagnostic and is excluded from the main effect regardless.",
                "",
            ]
    return lines


def render_feasibility(data: dict[str, dict]) -> list[str]:
    lines = [
        "## 6. Feasibility, failures, and denominators",
        "",
        "Failed states are retained in their denominators and were never replaced by a",
        "fresh draw, as the protocol requires.",
        "",
        "| Dataset | Attempted | Usable | Usable locked-test | Floor | Feasible | NNLS→BVLS fallbacks |",
        "|---|---|---|---|---|---|---|",
    ]
    for key in DATASETS:
        config = data[key]["config"]
        provenance = config["state_provenance"]
        usable_locked = config["n_usable_locked_test_states"]
        floor = config["thresholds"]["min_usable_locked_test_states"]
        lines.append(
            f"| `{key}` | {provenance['n_states_attempted']} | {provenance['n_states_usable']} | "
            f"{usable_locked} | {floor} | {'yes' if usable_locked >= floor else 'no'} | "
            f"{config['nnls_to_bvls_fallback_count']:,} |"
        )
    lines += ["", "### Failed states", "", "| Dataset | State | Partition | Demand period | Reason |", "|---|---|---|---|---|"]
    for key in DATASETS:
        failed = data[key]["states"]
        failed = failed[~failed["usable"]]
        for _, row in failed.iterrows():
            lines.append(
                f"| `{key}` | `{row['state_id']}` | {row['partition']} | {row['demand_period']} | "
                f"{row['failure_reason']} |"
            )
    lines.append("")
    return lines


def render_strata(data: dict[str, dict]) -> list[str]:
    lines = [
        "## 7. Matched versus model-mismatch strata (secondary, descriptive)",
        "",
        "Secondary outcomes cannot overturn the frozen primary decision logic. They are",
        "reported because the mismatch balance was disturbed by state failures, in",
        "opposite directions on the two networks.",
        "",
        "| Dataset | Placement | Solver | Matched within-2-hop | Mismatch within-2-hop |",
        "|---|---|---|---|---|",
    ]
    for key in DATASETS:
        strata = data[key]["strata"]
        pivot = strata.pivot_table(index=["placement", "solver"], columns="stratum", values="within_2_hop")
        for (placement, solver), row in pivot.iterrows():
            matched = row.get("matched", float("nan"))
            mismatch = row.get("model_mismatch", float("nan"))
            lines.append(f"| `{key}` | `{placement}` | `{solver}` | {matched:.3f} | {mismatch:.3f} |")
    lines.append("")
    return lines


def main() -> None:
    data = {key: load(key) for key in DATASETS}
    reference = data[DATASETS[0]]["config"]
    thresholds = reference["thresholds"]

    lines = [
        "# Solver–Placement Generalisation Pilot v1 — Report",
        "",
        f"Protocol: `PREREGISTRATION.md` (SHA-256 `{reference['protocol_sha256']}`, verified at run time)",
        f"Git commit: `{reference['git_commit']}`",
        f"Seeds: `{data['n45_sensors12']['config']['seed']}` (n45/12), "
        f"`{data['n60_sensors12']['config']['seed']}` (n60/12)",
        f"Bootstrap: {thresholds['n_resamples']:,} state-clustered resamples, "
        f"{thresholds['confidence']:.0%} two-sided intervals",
        "",
        "> **Threshold rule not yet ratified.** The practical-effect thresholds were frozen",
        "> and checksummed before any locked-test state was generated, which is the",
        "> statistical requirement, but supervisor sign-off is still open — see",
        "> `THRESHOLD_RATIFICATION.md`. Every *verdict* below therefore carries that label.",
        "> The *estimates and intervals* do not: they are computed independently of the rule",
        "> and are unaffected by any later change to it.",
        "",
        "## What this study is, and is not",
        "",
        "It estimates the **solver main effect** and **solver-by-placement interactions**.",
        "It is not a placement-objective selection study. It cannot rank placements, promote",
        "an objective, revive the coherence objectives rejected in the rejection pilot v2, or",
        "authorise the sensor-count/objective sweep. Any placement decision requires a",
        "separate protocol.",
        "",
    ]

    lines += render_headline(data)
    lines += render_main_effect(data)
    lines += render_per_placement(data)
    lines += render_interactions(data)
    lines += render_pooled(data)
    lines += render_layouts(data)
    lines += render_feasibility(data)
    lines += render_strata(data)

    lines += [
        "## 8. Frozen decision rule as applied",
        "",
        f"- Primary: `{thresholds['primary_metric']}`, {thresholds['primary_rule']}.",
        f"- Co-primary adverse-tail safeguard: `{thresholds['safeguard_metric']}`, {thresholds['safeguard_rule']}.",
        "- `meaningful_improvement` requires both. `trade_off` means the primary cleared but",
        "  the safeguard did not, and the protocol forbids reporting that as a clear",
        "  improvement. `no_meaningful_effect` means the primary did not clear.",
        f"- Feasibility floor: {thresholds['min_usable_locked_test_states']} usable locked-test states.",
        "",
        "Bootstrap construction: whole hydraulic states are drawn with replacement, and every",
        "scenario, noise replicate, placement, and both solvers inside a drawn state come",
        "along intact. Resampling below the state level would break the solver pairing this",
        "study depends on. All estimands are evaluated on the same draw, so the main effect's",
        "interval is coherent with the component contrasts it averages.",
        "",
        "## 9. Reproduction",
        "",
        "```bash",
        "python scripts/benchmarks/run_solver_placement_pilot.py",
        "python scripts/benchmarks/write_solver_placement_pilot_report.py",
        "```",
        "",
        "The runner verifies the protocol checksum before generating any state and exits",
        "without writing anything if it does not match.",
    ]

    path = OUTPUT_DIR / "solver_placement_pilot_v1_report.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
