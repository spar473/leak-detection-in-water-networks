#!/usr/bin/env python3
"""Build final reports, gate decisions, and the authoritative result index."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any, cast

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSTREAM = (
    ROOT
    / "results"
    / "workstreams"
    / "numerically_verified_topology_prior_replication_v1"
)
REPLICATION = WORKSTREAM / "replication_final_v3"
ANALYSIS = REPLICATION / "analysis_final"
AUDIT = WORKSTREAM / "invalidated_vs_corrected_audit"
SENSITIVITY = WORKSTREAM / "sensitivity_matrix_robustness_v2"
GATE1 = WORKSTREAM / "solver_validity_final_v4"
DEFAULT_OUTPUT = WORKSTREAM / "reports"


def refuse_nonempty(path: Path) -> None:
    if path.exists() and any(path.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty report output: {path}")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_hash(
    rows: list[dict[str, Any]], path: Path, expected: str, source: str
) -> None:
    actual = sha256(path) if path.exists() else None
    rows.append(
        {
            "source": source,
            "path": path.relative_to(ROOT).as_posix(),
            "exists": path.exists(),
            "expected_sha256": expected,
            "actual_sha256": actual,
            "match": actual == expected,
        }
    )


def reproduction_audit() -> tuple[pd.DataFrame, dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    gate_manifest = json.loads((GATE1 / "solver_validity_manifest.json").read_text())
    for name, metadata in gate_manifest["artifacts"].items():
        verify_hash(rows, GATE1 / name, metadata["sha256"], "gate_1_manifest")
    replication_manifest = json.loads((REPLICATION / "replication_manifest.json").read_text())
    for name, expected in replication_manifest["input_hashes"].items():
        verify_hash(rows, REPLICATION / name, expected, "replication_input_manifest")
    for view in ("two_leak", "one_leak"):
        calibration = REPLICATION / view / "calibration"
        snapshot = json.loads((calibration / "calibration_selection_snapshot.json").read_text())
        verify_hash(
            rows,
            calibration / "calibration_selections.csv",
            snapshot["selection_sha256"],
            f"{view}_calibration_snapshot",
        )
        verify_hash(
            rows,
            calibration / "calibration_grid_summary.csv",
            snapshot["grid_sha256"],
            f"{view}_calibration_snapshot",
        )
        verify_hash(
            rows,
            calibration / "calibration_validity.json",
            snapshot["calibration_validity_sha256"],
            f"{view}_calibration_snapshot",
        )
        for artifact in snapshot["per_solve_artifacts"]:
            verify_hash(
                rows,
                REPLICATION / artifact["path"],
                artifact["sha256"],
                f"{view}_calibration_snapshot",
            )
        test = REPLICATION / view / "test"
        completion = json.loads((test / "test_completion.json").read_text())
        verify_hash(
            rows,
            test / "test_results.csv.gz",
            completion["test_results_sha256"],
            f"{view}_test_completion",
        )
        for artifact in completion["per_solve_artifacts"]:
            verify_hash(
                rows,
                REPLICATION / artifact["path"],
                artifact["sha256"],
                f"{view}_test_completion",
            )
    frame = pd.DataFrame(rows)
    summary = {
        "protocol_id": "numerically_verified_topology_prior_replication_v1",
        "checked_artifacts": len(frame),
        "matching_artifacts": int(frame.match.sum()),
        "failed_hash_checks": int((~frame.match).sum()),
        "status": "passed" if frame.match.all() else "failed",
        "corrected_test_retreated_or_rerun": False,
    }
    return frame, summary


def markdown_effect_table(effects: pd.DataFrame, view: str) -> str:
    metrics = [
        "mean_matched_graph_distance",
        "top_5_complete_support",
        "inspection_nodes_to_all_true",
    ]
    frame = effects[
        effects.leak_view.eq(view)
        & effects.comparator.eq("positive_ridge")
        & effects.metric.isin(metrics)
    ].copy()
    labels = {
        "mean_matched_graph_distance": "matched distance (hops)",
        "top_5_complete_support": "complete-support Top-5",
        "inspection_nodes_to_all_true": "inspection burden",
    }
    lines = [
        "| Space | Measurement | Metric | Equal-seed effect | Descriptive 95% interval | Positive seeds | Valid/attempted |",
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for raw_row in frame.itertuples(index=False):
        row = cast(Any, raw_row)
        lines.append(
            f"| {row.space} | {row.measurement_mode} | {labels[row.metric]} | "
            f"{row.equal_weight_seed_mean_effect:.3f} | "
            f"[{row.descriptive_seed_cluster_bootstrap_95_low:.3f}, "
            f"{row.descriptive_seed_cluster_bootstrap_95_high:.3f}] | "
            f"{int(row.positive_seed_count)}/5 | {int(row.valid_pairs)}/"
            f"{int(row.attempted_pairs)} |"
        )
    return "\n".join(lines)


def sensitivity_effect_variation() -> tuple[pd.DataFrame, int]:
    frame = pd.read_csv(SENSITIVITY / "inversion_robustness.csv.gz", low_memory=False)
    valid = frame[frame.validity_pass.astype(bool)]
    keys = ["network_size", "demand_scale", "epsilon_m3s", "space"]
    grouped_mean = cast(Any, valid).groupby([*keys, "method"]).mean(
        numeric_only=True
    )
    aggregate = cast(
        pd.DataFrame,
        grouped_mean[
            ["mean_matched_graph_distance", "top_5_complete_support"]
        ].reset_index(),
    )
    graph = aggregate[aggregate.method.eq("graph_positive_ridge")]
    positive = aggregate[aggregate.method.eq("positive_ridge")]
    paired = graph.merge(positive, on=keys, suffixes=("_graph", "_positive"))
    paired["distance_effect"] = (
        paired.mean_matched_graph_distance_positive
        - paired.mean_matched_graph_distance_graph
    )
    paired["top5_effect"] = (
        paired.top_5_complete_support_graph
        - paired.top_5_complete_support_positive
    )
    variation = (
        paired.groupby(["network_size", "space"])
        .agg(
            minimum_distance_effect=("distance_effect", "min"),
            maximum_distance_effect=("distance_effect", "max"),
            minimum_top5_effect=("top5_effect", "min"),
            maximum_top5_effect=("top5_effect", "max"),
        )
        .reset_index()
    )
    variation["distance_direction_changes"] = (
        (variation.minimum_distance_effect < 0)
        & (variation.maximum_distance_effect > 0)
    )
    return variation, int(variation.distance_direction_changes.sum())


def write_invalidated_report(output: Path, audit: dict[str, Any]) -> Path:
    by_method = pd.read_csv(AUDIT / "method_audit_summary.csv")
    method_lines = [
        "| View | Method | Rows | Legacy valid | Material coefficient changes | Top-1 changes |",
        "|---|---|---:|---:|---:|---:|",
    ]
    for raw_row in by_method.itertuples(index=False):
        row = cast(Any, raw_row)
        method_lines.append(
            f"| {row.leak_view} | {row.method} | {int(row.rows)} | "
            f"{int(row.invalidated_valid_solves)} | "
            f"{int(row.material_coefficient_changes)} | {int(row.top1_changes)} |"
        )
    text = f"""# Invalidated-versus-corrected audit

The Phase 4 machine-readable outputs named by its closeout were absent from the
repository. They were reconstructed from the frozen Phase 4 source and the
committed Phase 3 bytes in `invalidated_reconstruction/`. The known Phase 3
manifest-hash inconsistency is retained. These outputs are invalidated
diagnostic artefacts, not evidence of correctness.

## Numerical consequences

- legacy backend successes: {audit['invalidated_backend_successes']:,}/{audit['rows']:,};
- legacy solves passing the frozen numerical contract: {audit['invalidated_numerically_valid_solves']:,}/{audit['rows']:,};
- legacy numerically invalid solves: {audit['invalidated_numerically_invalid_solves']:,};
- corrected test solves failing the frozen contract: {audit['corrected_numerically_invalid_solves']:,};
- materially changed coefficient vectors: {audit['material_coefficient_changes']:,};
- changed Top-1 rankings: {audit['top1_ranking_changes']:,};
- changed full rankings: {audit['full_ranking_changes']:,};
- changed selected configurations: {audit['selection_configuration_changes']:,}/{audit['selection_rows']:,};
- aggregate effect-direction reversals: {audit['claim_effect_direction_reversals']:,}.

## Method-level audit

{"\n".join(method_lines)}

## Interpretation

Backend success was not a numerical-validity result. Correcting the solver
materially changed coefficients, rankings, parameter selections, and several
effect directions. The corrected workstream nevertheless does not establish a
graph-prior benefit; agreement or disagreement with the invalidated replay is
not used as evidence for that conclusion.
"""
    path = output / "INVALIDATED_VS_CORRECTED_AUDIT.md"
    path.write_text(text)
    return path


def write_sensitivity_report(
    output: Path,
    sensitivity: dict[str, Any],
    variation: pd.DataFrame,
    direction_changes: int,
) -> Path:
    perturbations = pd.read_csv(SENSITIVITY / "perturbation_summary.csv")
    failed = perturbations[perturbations.failed_columns.gt(0)]
    failed_lines = []
    for raw_row in failed.itertuples(index=False):
        row = cast(Any, raw_row)
        failed_lines.append(
            f"- n{int(row.network_size)}, demand x{row.demand_scale:.1f}, "
            f"step {row.epsilon_lps:.6g} L/s: "
            f"{int(row.failed_columns)} failed column;"
        )
    variation_lines = [
        "| Size | Space | Distance-effect range (hops) | Top-5-effect range | Direction changed |",
        "|---:|---|---:|---:|---|",
    ]
    for raw_row in variation.itertuples(index=False):
        row = cast(Any, raw_row)
        variation_lines.append(
            f"| {int(row.network_size)} | {row.space} | "
            f"[{row.minimum_distance_effect:.3f}, {row.maximum_distance_effect:.3f}] | "
            f"[{row.minimum_top5_effect:.3f}, {row.maximum_top5_effect:.3f}] | "
            f"{'yes' if row.distance_direction_changes else 'no'} |"
        )
    text = f"""# Sensitivity-matrix robustness report

This study is separate from the primary frozen replication. No frozen primary
sensitivity matrix was replaced or modified.

## Design

- representative datasets: {', '.join(sensitivity['representative_datasets'])};
- finite-difference steps: {', '.join(f'{value:.6g}' for value in sensitivity['finite_difference_steps_lps'])} L/s;
- operating demand multipliers: {', '.join(str(value) for value in sensitivity['operating_demand_scales'])};
- retained alternative matrix packages: {sensitivity['matrix_packages']};
- independent hydraulic-response checks: {sensitivity['independent_linearity_checks']}.

The steps span 0.001--0.1 L/s and are reported relative to the minimum, median,
and maximum nominal leak magnitudes in `perturbation_summary.csv`.

## Hydraulic failures

There were {sensitivity['failed_generation_attempts']} failed hydraulic
generation attempts among {sensitivity['generation_attempts']} retained
attempts. The affected matrices were:

{"\n".join(failed_lines)}

Unavailable inverse checks are retained as failures rather than omitted:
{sensitivity['invalid_inversion_checks']}/{sensitivity['inversion_checks']}.

## Local linearity and convergence

The median independently simulated response mismatch was
{sensitivity['median_local_linearity_relative_mismatch']:.3%}; the maximum was
{sensitivity['maximum_local_linearity_relative_mismatch']:.3%}. Matrix-norm and
column-correlation changes grow at the largest perturbation and vary by network
size and operating demand. One perturbation size or one engine comparison is
therefore not evidence of Jacobian convergence.

## Frozen-selection inverse effects

{"\n".join(variation_lines)}

Distance-effect direction changed across step/operating combinations in
{direction_changes}/{len(variation)} size-space groups. The robustness study
does not rescue the primary claim; instead it adds sensitivity-matrix choice
and hydraulic convergence as material limitations.
"""
    path = output / "SENSITIVITY_MATRIX_ROBUSTNESS_REPORT.md"
    path.write_text(text)
    return path


def write_scientific_report(
    output: Path,
    gate1: dict[str, Any],
    analysis: dict[str, Any],
    audit: dict[str, Any],
    sensitivity: dict[str, Any],
    effects: pd.DataFrame,
    mechanism: pd.DataFrame,
) -> Path:
    primary_table = markdown_effect_table(effects, "two_leak")
    derived_table = markdown_effect_table(effects, "one_leak")
    oversmoothing = mechanism[mechanism.leak_view.eq("two_leak")]
    event_count = int(oversmoothing.oversmoothing_events.sum())
    valid_count = int(oversmoothing.valid_pairs.sum())
    strict_count = int(oversmoothing.strict_worsening_spread_events.sum())
    text = f"""# Scientific interpretation report

## 1. Executive summary

The corrected frozen replication does **not** establish a defensible and
practically meaningful graph-Laplacian-prior benefit. Gate 1 passed on all
{gate1['total_cases']:,} predeclared validation cases, and Gate 2 passes because
the calibration/test boundary and complete evidence contract were preserved.
Gate 3 fails: two primary baseline test solves fail the frozen numerical
contract, the matched-baseline distance threshold is not met across clean and
noisy conditions, seed/space consistency fails, and the separate sensitivity
study shows composition-dependent reversals.

**Outcome: No Defensible Graph-Prior Benefit.**

## 2. Background

Phase 4 used a bounded TRF solver that could report success while returning
materially inaccurate non-negative solutions. This research workstream audits
that failure and asks what changes when only the bounded inverse solver is
corrected. It is not a new method and is not Phase 5.

## 3. Frozen inputs and provenance

The Phase 4 parent is `c9320bd6a15d17dca6d21f505f8db74ae90aa6a6`; the
invalidated implementation commit is
`27ce09c028bbace14d2264b4b4467f042617e5ea`. Forty successful sensor
configurations from 12 networks and 13 failed Phase 3 networks remain in the
accounting. The committed Phase 3 manifest bytes and the legacy expected hashes
are both retained.

## 4. Formal objectives and solver contract

NNLS, Positive Ridge, Graph Positive Ridge, and unrestricted Ridge use the
equations and common sensitivity scaling frozen in the protocol. Production
bounded solves use dedicated NNLS; independent bounded references use
common-scaled BVLS. Unrestricted production/reference solves use common-scaled
pivoted QR/SVD with the pre-test `cond=1e-10` rank cutoff.

## 5. Gate 1 numerical validity

Gate 1 passed {gate1['total_cases']:,}/{gate1['total_cases']:,} cases. The
maximum bounded production KKT diagnostic was
`{gate1['max_production_normalised_kkt']:.3e}`; maximum unrestricted production
and reference stationarity were `{gate1['max_unrestricted_stationarity']:.3e}`
and `{gate1['max_unrestricted_reference_stationarity']:.3e}`; maximum clean
exact-fit residual was `{gate1['max_exact_fit_relative_data_residual']:.3e}`.

## 6. Calibration and test separation

Both views froze 640 selections before test access. Calibration validity was
230,880/230,880 for the primary view and 461,760/461,760 for the derived view.
Selection hashes were verified at test authorization. No test-informed solver,
grid, tie-break, threshold, or practical-significance change occurred.

## 7. Corrected-test numerical outcome

The primary test completed 7,680 solves: 7,678 passed and two failed. Both
failures are the same noisy n45/s15 all-node scenario under NNLS and
zero-penalty Positive Ridge, with normalised KKT stationarity `1.94e-07`
against the frozen `1e-08` limit. They remain in denominators and exclude one
matched pair where relevant. The derived test passed all 15,360 solves. The
test was not rerun or used to tune the solver.

## 8. Statistical structure

Five seeds are the independent generalisation clusters. Individual seed
effects are primary; case rows remain paired within seed. Reported intervals
are 5,000-replicate deterministic seed-cluster percentile bootstraps and are
descriptive with only five clusters. Common-support summaries use n60 with 8,
12, and 16 sensors, the configurations present in all five seeds.

## 9. Primary two-leak results

Effects below are Graph Positive Ridge minus matched Positive Ridge, oriented
so positive is better.

{primary_table}

The only primary condition with a positive mean matched-distance effect is
noisy candidate-constrained inversion (`+0.203` hops), below the frozen `0.25`
threshold, with only three of five seeds positive and a descriptive interval
including zero. Clean effects are negative in both spaces. The +7.24 percentage
point noisy candidate Top-5 effect meets its isolated magnitude threshold, but
does not satisfy the joint distance, seed, clean/noisy, and burden/spread
contract.

## 10. Absolute performance and comparators

Absolute NNLS, Positive Ridge, unrestricted Ridge, and Graph Positive Ridge
metrics are retained in `pooled_method_summary.csv`. Graph regularisation is
reported against all three comparators. It cannot be declared beneficial from
one matched-baseline metric while the joint operational and numerical contract
fails.

## 11. Network-size, common-support, and composition checks

Size-, dataset-, seed-, and common-support effect tables are retained. The
benefit is not consistent across every size, clean/noisy measurement, space,
or four of five seeds. Incomplete n45/n75 seed coverage is not treated as a
balanced sample.

## 12. Calibration-to-test transfer

Dataset-level calibration and test effects, selected parameters, and boundary
selections are retained in `calibration_test_transfer.csv` and
`selection_distribution.csv`. Several calibration effects do not transfer in
direction or magnitude; no post-test reselection occurred.

## 13. Derived one-leak results

{derived_table}

These results are derived from two-leak cases and are secondary. They cannot
support a headline benefit regardless of their direction.

## 14. Support spreading and oversmoothing

The frozen oversmoothing event occurred {event_count}/{valid_count}
primary matched pairs ({event_count / valid_count:.2%}), below the isolated 5%
rate limit. However, {strict_count} companion cases combined graph-distance
worsening with the same spread pattern. Clean Graph Positive Ridge generally
increased effective support while worsening matched distance relative to
Positive Ridge. Neighbourhood diffusion is not interpreted as exact leak
identification.

## 15. Invalidated-versus-corrected consequences

The replay found {audit['invalidated_numerically_invalid_solves']:,} invalid
legacy solves despite {audit['invalidated_backend_successes']:,} backend-success
flags. {audit['material_coefficient_changes']:,} coefficient vectors and
{audit['top1_ranking_changes']:,} Top-1 rankings materially changed;
{audit['selection_configuration_changes']:,} selections changed. Old outputs
remain invalidated diagnostic artefacts.

## 16. Separate sensitivity-matrix robustness

The separate study generated {sensitivity['matrix_packages']} alternative
matrices. It retained {sensitivity['failed_generation_attempts']} hydraulic
failures, a median local-linearity mismatch of
{sensitivity['median_local_linearity_relative_mismatch']:.2%}, and a maximum of
{sensitivity['maximum_local_linearity_relative_mismatch']:.2%}. Alternative
matrix results vary with step, size, and operating demand and do not reverse the
negative primary decision.

## 17. Decision Gate 2

**PASS.** Gate 1 passed; inputs, deviations, coefficients, diagnostics,
calibration failures, selections, manifests, hashes, metrics, and corrected
test outputs are retained; selection preceded test; no test-informed retuning
occurred. The two test failures are disclosed evidence, not concealed or
silently repaired.

## 18. Decision Gate 3

**FAIL.** The solver-validity requirement is incomplete on two primary test
rows; the +0.25-hop matched-baseline threshold is not met across clean and
noisy conditions; direction is not consistent in four of five seeds and across
spaces/sizes; and sensitivity-matrix choices materially change effects.

## 19. Claim classification

- The Phase 4 bounded-solver conclusions are invalidated: **Fully Supported**.
- Dedicated NNLS fixes the original clean exact-fit failure in Gate 1:
  **Fully Supported**, limited by two frozen test KKT failures.
- A broad or conditional graph-prior efficacy benefit: **Unsupported**.
- The noisy candidate Top-5 improvement: **Preliminary**, because the joint
  contract and distance criterion fail.
- Sensitivity-matrix convergence or field transfer: **Unsupported**.

## 20. Limitations

Only five seeds and 12 successful synthetic networks are available; n100/n150
networks failed upstream; the one-leak view is derived; hydraulic physics are
simplified; no field leaks validate the inverse; two primary baseline test
solves are numerically unacceptable; and finite-difference matrices are not
uniformly converged across operating conditions.

## 21. Final decision

> The corrected frozen replication did not establish a reproducible and
> practically meaningful benefit from graph-Laplacian regularisation under the
> tested assumptions.

This outcome does not show that topology priors can never help. It shows that
the tested implementation, data design, and frozen thresholds do not support
that claim.

## 22. Evidence boundary

Confirmed findings, invalidated claims, and unresolved questions are separated
in `CLAIM_CLASSIFICATIONS.csv`. No operational, field, or broad
cross-network-family claim is made.
"""
    path = output / "SCIENTIFIC_INTERPRETATION_REPORT.md"
    path.write_text(text)
    return path


def claim_classifications() -> pd.DataFrame:
    rows = [
        {
            "claim": "Phase 4 bounded solver outputs support scientific conclusions",
            "classification": "Unsupported",
            "numerical_validity": "failed",
            "methodological_validity": "invalidated artefact",
            "scope": "Phase 4 reconstructed outputs",
            "evidence": "15081/23040 legacy selected test solves fail frozen diagnostics",
            "limitation": "missing original machine outputs required reconstruction",
            "minimal_improvement_required": "all frozen numerical gates pass",
        },
        {
            "claim": "Dedicated NNLS resolves the original clean exact-fit defect",
            "classification": "Fully Supported",
            "numerical_validity": "Gate 1 passed",
            "methodological_validity": "complete",
            "scope": "1040 retained calibration exact-fit cases",
            "evidence": "maximum relative residual 4.03e-14",
            "limitation": "two later noisy test KKT failures remain",
            "minimal_improvement_required": "zero corrected-test numerical failures",
        },
        {
            "claim": "Graph Positive Ridge provides a broad practical benefit",
            "classification": "Unsupported",
            "numerical_validity": "two primary baseline failures",
            "methodological_validity": "Gate 2 passed",
            "scope": "tested two-leak synthetic networks",
            "evidence": "distance threshold and seed/condition consistency fail",
            "limitation": "five seeds, incomplete size coverage, synthetic only",
            "minimal_improvement_required": "frozen joint Gate 3 contract",
        },
        {
            "claim": "Noisy candidate-space Top-5 support improves",
            "classification": "Preliminary",
            "numerical_validity": "paired rows valid",
            "methodological_validity": "Gate 2 passed",
            "scope": "primary noisy candidate-constrained inversion",
            "evidence": "+7.24 percentage points, four positive seeds",
            "limitation": "distance effect is below threshold and interval includes zero",
            "minimal_improvement_required": "joint distance/support/burden contract",
        },
        {
            "claim": "Finite-difference sensitivity matrices are converged",
            "classification": "Unsupported",
            "numerical_validity": "four hydraulic generation failures",
            "methodological_validity": "separate robustness study complete",
            "scope": "three representative networks and demand scales",
            "evidence": "up to 29.9% response mismatch and effect reversals",
            "limitation": "representative rather than exhaustive robustness matrix",
            "minimal_improvement_required": "stable columns, responses, and effects",
        },
    ]
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    refuse_nonempty(output)
    output.mkdir(parents=True)

    gate1 = json.loads((GATE1 / "solver_validity_summary.json").read_text())
    analysis = json.loads((ANALYSIS / "analysis_summary.json").read_text())
    audit = json.loads((AUDIT / "audit_summary.json").read_text())
    sensitivity = json.loads(
        (SENSITIVITY / "sensitivity_robustness_summary.json").read_text()
    )
    effects = pd.read_csv(ANALYSIS / "paired_effect_summary.csv")
    mechanism = pd.read_csv(ANALYSIS / "mechanism_summary.csv")
    verification, verification_summary = reproduction_audit()
    verification_path = output / "REPRODUCTION_AUDIT.csv"
    verification.to_csv(verification_path, index=False)
    (output / "REPRODUCTION_AUDIT.json").write_text(
        json.dumps(verification_summary, indent=2, sort_keys=True) + "\n"
    )
    if verification_summary["status"] != "passed":
        raise RuntimeError("Reproduction artifact hash audit failed")

    variation, direction_changes = sensitivity_effect_variation()
    variation_path = output / "SENSITIVITY_EFFECT_VARIATION.csv"
    variation.to_csv(variation_path, index=False)
    invalidated_report = write_invalidated_report(output, audit)
    sensitivity_report = write_sensitivity_report(
        output, sensitivity, variation, direction_changes
    )
    scientific_report = write_scientific_report(
        output, gate1, analysis, audit, sensitivity, effects, mechanism
    )
    claims = claim_classifications()
    claims_path = output / "CLAIM_CLASSIFICATIONS.csv"
    claims.to_csv(claims_path, index=False)
    gate_decisions = {
        "protocol_id": "numerically_verified_topology_prior_replication_v1",
        "gate_1": {
            "status": "passed",
            "cases": gate1["total_cases"],
            "failures": gate1["failed_cases"],
        },
        "gate_2": {
            "status": "passed",
            "reason": (
                "Frozen inputs, role separation, deviations, coefficients, diagnostics, "
                "hashes, selections, metrics, failures, and outputs are complete; no "
                "test-informed retuning occurred."
            ),
        },
        "gate_3": {
            "status": "failed",
            "reasons": [
                "two primary corrected-test baseline solves fail the numerical contract",
                "the matched-baseline 0.25-hop threshold is not met across conditions",
                "direction is not consistent across four of five seeds, spaces, and sizes",
                "the joint support, burden, and sensitivity contract is not met",
            ],
        },
        "outcome": "No Defensible Graph-Prior Benefit",
        "final_language": (
            "The corrected frozen replication did not establish a reproducible and "
            "practically meaningful benefit from graph-Laplacian regularisation under "
            "the tested assumptions."
        ),
    }
    gate_path = output / "GATE_DECISIONS.json"
    gate_path.write_text(json.dumps(gate_decisions, indent=2, sort_keys=True) + "\n")

    authoritative = [
        WORKSTREAM / "FREEZE_AUDIT.md",
        WORKSTREAM / "freeze_audit.json",
        WORKSTREAM / "freeze_input_manifest.csv",
        WORKSTREAM / "environment.json",
        WORKSTREAM / "freeze_amendment_3.json",
        GATE1 / "solver_validity_manifest.json",
        GATE1 / "solver_validity_summary.json",
        GATE1 / "SOLVER_VALIDITY_REPORT.md",
        REPLICATION / "replication_manifest.json",
        REPLICATION / "two_leak" / "calibration" / "calibration_selection_snapshot.json",
        REPLICATION / "two_leak" / "test" / "test_completion.json",
        REPLICATION / "one_leak" / "calibration" / "calibration_selection_snapshot.json",
        REPLICATION / "one_leak" / "test" / "test_completion.json",
        ANALYSIS / "analysis_summary.json",
        ANALYSIS / "paired_effect_summary.csv",
        ANALYSIS / "mechanism_summary.csv",
        AUDIT / "audit_summary.json",
        SENSITIVITY / "sensitivity_robustness_summary.json",
        verification_path,
        output / "REPRODUCTION_AUDIT.json",
        variation_path,
        invalidated_report,
        sensitivity_report,
        scientific_report,
        claims_path,
        gate_path,
    ]
    index = {
        "protocol_id": "numerically_verified_topology_prior_replication_v1",
        "status": "complete",
        "authoritative_environment": WORKSTREAM.joinpath("environment.json")
        .relative_to(ROOT)
        .as_posix(),
        "authoritative_replication": REPLICATION.relative_to(ROOT).as_posix(),
        "outcome": gate_decisions["outcome"],
        "artifacts": {
            path.relative_to(ROOT).as_posix(): {
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in authoritative
        },
        "superseded_or_invalidated": [
            "results/workstreams/numerically_verified_topology_prior_replication_v1/archive/solver_validity/",
            "results/workstreams/numerically_verified_topology_prior_replication_v1/archive/solver_validity_final/",
            "results/workstreams/numerically_verified_topology_prior_replication_v1/archive/solver_validity_final_v2/",
            "results/workstreams/numerically_verified_topology_prior_replication_v1/archive/solver_validity_final_v3/",
            "results/workstreams/numerically_verified_topology_prior_replication_v1/archive/replication/",
            "results/workstreams/numerically_verified_topology_prior_replication_v1/archive/replication_final/",
            "results/workstreams/numerically_verified_topology_prior_replication_v1/archive/replication_final_v2/",
            "results/workstreams/numerically_verified_topology_prior_replication_v1/archive/replication_final_v3/analysis/",
            "results/workstreams/numerically_verified_topology_prior_replication_v1/invalidated_reconstruction/",
            "results/workstreams/numerically_verified_topology_prior_replication_v1/archive/sensitivity_matrix_robustness/",
        ],
    }
    index_path = WORKSTREAM / "RESULT_INDEX.json"
    index_path.write_text(json.dumps(index, indent=2, sort_keys=True) + "\n")
    index_markdown = f"""# Numerically verified topology-prior replication result index

**Status:** complete  
**Outcome:** {gate_decisions['outcome']}  
**Authoritative replication:** `replication_final_v3/`  
**Authoritative Gate 1:** `solver_validity_final_v4/`  
**Authoritative environment:** `environment.json`

## Read first

1. `reports/SCIENTIFIC_INTERPRETATION_REPORT.md`
2. `reports/GATE_DECISIONS.json`
3. `solver_validity_final_v4/SOLVER_VALIDITY_REPORT.md`
4. `reports/INVALIDATED_VS_CORRECTED_AUDIT.md`
5. `reports/SENSITIVITY_MATRIX_ROBUSTNESS_REPORT.md`
6. `reports/REPRODUCTION_AUDIT.json`

The complete hash index is `RESULT_INDEX.json`. Historical attempts are under
`archive/` and labelled by local `ATTEMPT_READOUT.md` or
`SUPERSEDED_READOUT.md` files. The reconstructed Phase 4 package remains in the
active workstream as a diagnostic dependency of the corrected comparison, but
it is invalidated and is not the authoritative result.
"""
    (WORKSTREAM / "RESULT_INDEX.md").write_text(index_markdown)
    print(json.dumps(gate_decisions, sort_keys=True))


if __name__ == "__main__":
    main()
