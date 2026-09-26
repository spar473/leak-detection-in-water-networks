# S2 Research Branch Scope

## Current integrated scope (2026-09-12)

The checked-out feature branch is `s2-research-final`. The omissions described
below belong to the earlier S2 branch snapshot: the final integration restored
historical evidence, protocols, reports, and CI files. They are present on this
branch and must be preserved. The historical scope below is retained for
provenance, not as a description of the current directory tree.

Completed follow-up work includes representation E1-E4, the structural reduction
staircase, and metrics derived from saved trials. The separate predeclared E5
hydraulic/rung sweep remains unexecuted. Current evidence and outstanding
decisions are indexed in `PROJECT_GUIDE.md` and `RESEARCH_LOG.md`.

**Update 2026-09-16.** The E5 sentence above is superseded: E5 Stage 1 (A–G) was
executed on 2026-09-15/16. The retained-bank linear authority is
`results/representation/e5_rerun_noisebank_20260916/`; the original
`results/representation/e5_20260915/` package remains preserved and is
superseded only for linear comparability and timing claims.
**Stage 1 (A–G) executed; Stage 2 diagnostics outstanding.** E5 is therefore executed, not
closed. The execution record is
`docs/archive/E5_CLOSEOUT.md` and the interpretation
decisions taken where the predeclaration is silent are in
`docs/archive/E5_INTERPRETATION_NOTE.md`. The predeclaration itself was not edited. E5
wrote the rerun into its own new results directory; no E1–E4 or nonlinear solve
was rerun and no frozen evidence package was overwritten. Only the existing E5
`efig05` catalog caption was corrected from a saved-data diagnostic; the figure
bytes are unchanged. The preservation rules below are unaffected.
**Stage 2 status update (2026-09-16): partially complete.** Item A is resolved;
Item B remains unresolved because its required one-time k=0 re-measurement was
`NOT_CLEAN`.
**Final E5 status (2026-09-16): E5 complete (Stage 1 A–G and Stage 2 executed).**
Use `results/representation/publication_20260912/` for candidate paper assets;
use each source package's own manifest for numerical authority.

The standing fixed-partition and evidence-preservation rules below still apply.
No staging, commit, or push has been performed in the current execution/audit.

## Historical branch snapshot

This branch is a focused research workspace derived from the integrated `main` baseline.

## Intended use

Primary near-term work includes point-estimate versus set/region-estimate evaluation, ambiguity-aware localisation metrics, ranking/coverage-burden analysis, and closely related follow-on research.

## Retained from `main`

- `forward-model-refined/` — maintained hydraulic and sensitivity implementation.
- `inverse-model/` — maintained inverse solvers and localisation metrics.
- `scripts/` — active research, benchmark, diagnostic, and reproducibility code.
- `tests/` — software/research regression tests for the retained code.
- `data/current/` — current canonical datasets only, including the n45/12, n45/8, n60/12 and sensor-density grid datasets.
- Canonical project documentation: project guide, reproduction guide, research log, validation contracts, complete documentation, regression overview, and repository-maintenance guidance.
- Root dependency/configuration files required to run and test the research code.

## Deliberately omitted

This branch intentionally does not carry the historical/generated payload from:

- `results/`
- `mid-year-report/`
- `data/archive/`
- `data/previous_generated/`
- `data/real_life_like/`
- `data/core_nodal/`
- `docs/archive/`
- `docs/reports/`
- `docs/node_sensor_leak_scaling_v1/`
- repository CI workflow files

Those remain preserved on `main` and in repository history. Do not copy old results into this branch merely to make an experiment pass. New research outputs should be generated into new, clearly named directories such as `results/workstreams/<study_name>_v1/`.

## Provenance

The first commit on this branch is a direct child of the integrated `main` baseline. The cleanup changes only the working tree carried forward for new research; it does not rewrite or detach project history.

## Research discipline

For point-vs-set work, keep the initial study evaluation-only unless a separately documented follow-on deliberately changes scope. Preserve fixed test partitions, deterministic tie-breaking, paired scenarios/noise seeds, predeclared metrics, and validation-only tuning for adaptive set construction. Do not silently retune solvers or sensor placement while evaluating point versus set outputs.
