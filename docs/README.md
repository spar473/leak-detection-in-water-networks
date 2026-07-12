# Documentation

This folder keeps the active project docs small. Historical notes, audits, and
older long-form reports live in `docs/archive/` so they remain available without
crowding the main documentation surface.

## Read First

| Document | Purpose |
| --- | --- |
| `CURRENT_STATUS.md` | Current benchmark status, nonlinear refinement, unknown-count, and stacked-reranker results. |
| `EVALUATION_PROTOCOL.md` | Authoritative grouped split, calibration/test selection, oracle, and hydraulic-audit rules. |
| `EVALUATION_BASELINE_FREEZE.md` | Commit, environment, hashes, and bounded reproducibility record for the July evaluation baseline. |
| `EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md` | Preregistered local-versus-EPANET equation, translation, metric, tolerance, and stage gates. |
| `PHASE1_CLOSEOUT.md` | Completed Phase 1 checklist, evidence map, cache decision, reproduction commands, and Phase 2 handoff. |
| `HYDRAULIC_NUMERICAL_STABILITY_PROTOCOL.md` | Frozen Phase 2 network generation, solver diagnostics, convergence, intervention, and EPANET rules. |
| `PHASE2_CLOSEOUT.md` | Completed numerical-stability result, intervention comparison, reproduction status, and Phase 3 handoff. |
| `METHOD.md` | Inverse formulation, sensitivity matrix, solver framing, and metric rationale. |
| `METHODOLOGY_REVIEW.md` | Current ENGSCI 721-style gap matrix for the forward/inverse pipeline. |
| `EXPERIMENT_DESIGN.md` | Dataset roles, scenario types, evidence classes, measurement modes, and fairness rules. |
| `RESULTS_SUMMARY.md` | Cautious headline findings and pointers to current result tables. |
| `LIMITATIONS.md` | Scope, modelling, validation, metric, and packaging limitations. |
| `RUNBOOK.md` | Reproducible workflow commands and safe execution order. |
| `RESULT_SCHEMAS.md` | Expected schemas for important CSV/JSON result artifacts. |
| `SUPERVISOR_MEETING_READOUT.md` | Short supervisor-facing status, uncertainties, decisions, and next steps. |

## Current Methodology Deep Dive

The completed July 2026 sensor-density methodology evidence is under
`results/current/methodology_deep_dive_20260710/`.

| Artifact | Purpose |
| --- | --- |
| `methodology_deep_dive_report.md` | Full scope, evidence snapshot, and claim boundaries. |
| `methodology_key_findings.csv` | Machine-readable headline measures with evidence scope and interpretation. |
| `supervisor_methodology_readout.md` | One-page recent-results summary and suggested slide order. |
| `figures/FIGURE_GUIDE.md` | Research, supervisor-meeting, presentation, and paper use of the seven figures. |
| `methodology_deep_dive_manifest.json` | Historical completion record; see the grouped next-phase readout for the local-linearity row-count discrepancy. |

Use `METHODOLOGY_REVIEW.md` for the current positive/negative interpretation,
supervisor questions, and prioritised next research steps.

## Grouped Next-Phase Evaluation

- Protocol: `docs/EVALUATION_PROTOCOL.md`.
- Consolidated outputs and readout:
  `results/next_phase/evaluation_protocol_20260711/`.
- Declared-Python reproduction audit:
  `results/next_phase/evaluation_protocol_20260711_py312_audit/`. All baseline
  tests pass under the lock, but parameter and candidate-policy outputs are
  environment sensitive; the original package remains authoritative.

## External Hydraulic Equivalence Pilot

- Protocol: `docs/EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md`.
- Runner: `scripts/validate_external_hydraulics.py`.
- Micro-network and canonical n45 evidence:
  `results/next_phase/external_hydraulic_validation_v1/`.
- Leak/sensitivity runner: `scripts/validate_external_leak_sensitivity.py`.
- Representative and full-matrix evidence:
  `results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/`.
- External-truth inverse runner:
  `scripts/validate_external_inverse_localisation.py`.
- External-truth inverse evidence:
  `results/next_phase/external_hydraulic_validation_v1_inverse/`.
- Post-hoc pairwise ambiguity diagnostic:
  `results/next_phase/external_hydraulic_validation_v1_ambiguity/`.
- Publication and presentation figure suite:
  `results/next_phase/phase1_publication_figures/`.

This is a zero-elevation equation-equivalence result using source-referenced
total head. Representative leaks and the freshly computed 12-by-44 sensitivity
matrix agree with EPANET. The historical cache remains frozen, while a separate
versioned current-solver matrix supports the completed external-truth inverse
test. It is not absolute-pressure, elevation-model, field, or SCADA validation.

## Hydraulic Numerical Stability

- Protocol: `docs/HYDRAULIC_NUMERICAL_STABILITY_PROTOCOL.md`.
- Runner: `scripts/run_phase2_numerical_stability.py`.
- Reproduction audit: `scripts/audit_phase2_reproduction.py`.
- Evidence and diagnostic figures:
  `results/next_phase/hydraulic_numerical_stability_v1/`.
- Publication/presentation suite (five figures, PNG/PDF/SVG):
  `results/next_phase/phase2_publication_figures/`.

The retry-disabled controlled solver is stable through n75, first degrades at
n90, and reaches only 1/11 convergence at n150. The original Phase 2E subset
contains 33 cases; the separately preregistered completeness supplement shows
EPANET convergence on all 77 controlled cases, including all 18 local failures. Flow-derived
initial heads recover all 18 controlled local failures without changing the
hydraulic equations. This is numerical-method evidence within the synthetic
zero-reference-head scope, not field or operational validation.

## Archive

`docs/archive/` contains supporting material that is useful for provenance or
final-report drafting, but is not the primary place to update current claims:

| Document | Reason kept |
| --- | --- |
| `BASELINE_2026_07_02.md` | Frozen July 2026 baseline snapshot. |
| `NEXT_PHASE_IMPLEMENTATION_READOUT.md` | Implementation readout for final-report consolidation outputs. |
| `REGIONAL_REFINEMENT_AUDIT.md` | Background audit for regional/effective-network refinement. |
| `SENSOR_PLACEMENT_AUDIT.md` | Sensor-placement evidence-class and node-0 policy audit. |
| `SOLVER_AUDIT.md` | Solver naming and constrained/unconstrained caveats. |
| `ENGSCI721_METHODOLOGY_ALIGNMENT.md` | Course-methodology alignment notes. |
| `TITAHI_BAY_PUBLIC_SOURCE_REVIEW.md` | Public-source and GIS context. |
| `research_pipeline.md` | Older pipeline-oriented implementation notes. |
| `water-leak-localization-research.md` | Broader research notes. |
| `deep-research-report.md` | Extended research narrative. |
| `COMPLETE_DOCUMENTATION.md` | Older consolidated documentation bundle. |

When current behaviour changes, update the active docs first and only update
archived notes when preserving provenance requires it.

## Current Integrated Direction

The active documentation should reflect both current research tracks:

- Linear inverse diagnostics: OLS instability, sensitivity ambiguity,
  topology-vs-error, sensor placement, regional/effective-network refinement,
  NNLS, positive Ridge, Elastic Net, and graph/top-k/within-hop metrics.
- Nonlinear and ML benchmarks: nonlinear hydraulic shortlist refinement,
  Optuna tuning, unknown leak-count selection, PCA signature analysis,
  within-cluster search, maintenance-priority outputs, and stacked reranking.
