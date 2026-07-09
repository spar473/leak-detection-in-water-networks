# Documentation Index

## Purpose

This is the source-of-truth map for current project documentation. It explains which document to read for which purpose and whether each file is source-of-truth, supporting evidence, planning-only, or legacy.

## Source-Of-Truth Documents

| Document | Role | Status | Update when |
| --- | --- | --- | --- |
| `docs/METHOD.md` | Physics-based inverse formulation, sensitivity matrix, solver framing, and metric rationale | Source-of-truth | The mathematical model, solver set, or metric definitions change |
| `docs/EXPERIMENT_DESIGN.md` | Dataset roles, scenario types, measurement modes, evidence classes, and fairness rules | Source-of-truth | New datasets, measurement modes, evidence classes, or comparison rules are added |
| `docs/BASELINE_2026_07_02.md` | Frozen baseline snapshot and research framing for the July 2026 baseline | Source-of-truth snapshot | Only for factual corrections to the snapshot |
| `docs/RESULTS_SUMMARY.md` | Cautious headline findings and pointers to current result tables | Source-of-truth | New validated result tables or headline findings are produced |
| `docs/LIMITATIONS.md` | Explicit scope, modelling, validation, and reporting limitations | Source-of-truth | A limitation is removed by evidence or a new limitation is discovered |
| `docs/RUNBOOK.md` | Reproducibility commands and safe workflow order | Source-of-truth | Commands, output paths, or workflow order change |
| `docs/SOLVER_AUDIT.md` | Solver definitions and constrained/unconstrained solver caveats | Source-of-truth | Solver implementations or naming conventions change |
| `docs/SENSOR_PLACEMENT_AUDIT.md` | Sensor-placement evidence classes, fairness caveats, and node-0 policy | Source-of-truth | Placement strategies, deployability assumptions, or fairness rules change |
| `docs/RESULT_SCHEMAS.md` | Expected CSV/JSON schemas for result artifacts | Source-of-truth | New result artifacts are added or schemas change |
| `docs/SUPERVISOR_MEETING_READOUT.md` | Concise supervisor-facing status, uncertainties, and decisions | Source-of-truth summary | Before supervisor meetings or after major evidence updates |
| `docs/DOCUMENTATION_INDEX.md` | This documentation map | Source-of-truth | Documentation roles or filenames change |

## New Consolidation Readout

| Document | Role | Status | Update when |
| --- | --- | --- | --- |
| `docs/NEXT_PHASE_IMPLEMENTATION_READOUT.md` | Supervisor-friendly readout of the next-phase consolidation work | Supporting evidence | New consolidation outputs are regenerated or tests change |

## Supporting Evidence Documents

| Document | Role | Status | Update when |
| --- | --- | --- | --- |
| `docs/REGIONAL_REFINEMENT_AUDIT.md` | Background audit for regional/effective-network refinement | Supporting evidence | Regional validation methods materially change |
| `docs/ENGSCI721_METHODOLOGY_ALIGNMENT.md` | Course-material alignment note for inverse-problem, uncertainty, regularisation, and physics-informed methodology | Supporting evidence | Course-alignment assumptions or methodology gaps change |
| `docs/TITAHI_BAY_PUBLIC_SOURCE_REVIEW.md` | Public-source and GIS context | Supporting evidence | Map/source assumptions or citations change |
| `docs/research_pipeline.md` | Pipeline-oriented implementation notes | Supporting evidence | Pipeline structure changes materially |
| `docs/water-leak-localization-research.md` | Broader research notes | Supporting evidence | Only if used in final-report drafting |
| `docs/deep-research-report.md` | Extended research narrative | Supporting evidence | Only if used in final-report drafting |

## Planning-Only Or Legacy Documents

| Document | Role | Status | Update when |
| --- | --- | --- | --- |
| `docs/COMPLETE_DOCUMENTATION.md` | Older consolidated documentation bundle | Legacy | Prefer updating the source-of-truth docs above instead |
| `results/current/baseline_evaluation_contract.md` | Historical/current baseline contract note | Supporting evidence | Only if baseline contract assumptions change |
| `results/current/next_phase_research_roadmap.md` | Earlier planning roadmap | Planning-only | Prefer converting completed items into source-of-truth docs |
| `results/current/inverse_diagnostics_summary.md` | Generated inverse-diagnostics summary | Supporting evidence | Regenerate with inverse diagnostics |
| `results/current/inverse_diagnostics_executive_summary.md` | Executive summary of inverse diagnostics | Supporting evidence | Regenerate with presentation diagnostics |

Old documents should not be deleted merely because they overlap. The preferred convention is to keep legacy/planning files available, but make source-of-truth status explicit here and in updated summaries.
