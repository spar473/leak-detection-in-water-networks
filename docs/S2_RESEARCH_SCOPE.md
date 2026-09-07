# S2 Research Branch Scope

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
