# Results Directory

This directory mirrors the cleaned `data/` layout.

## Current

Use `results/current/` for active Titahi Bay / Gloaming Hill outputs.

Each current network folder contains:

- `model_run/`: retained historical scenario-backed LASSO/Ridge comparison
  outputs. Their original runner is preserved at
  `scripts/archive/visualize_single_leak_results.py`; use current benchmark
  entry points for new runs.
- `research_analysis/`: scenario-file analyses from
  `scripts/run_research_analysis_suite.py`, including identifiability, OLS
  variants, lambda sweeps, topology diagnostics, refinement analysis, and error
  maps.
- `full_experiment/`: bounded simulation run from `scripts/run_full_experiment.py`
  with tables, figures, optional HTML, and ignored local sensitivity caches.
- `canonical_benchmark/` (canonical 45-node/12-sensor dataset): multi-seed trial,
  condition-summary, overall-summary, and provenance outputs with bootstrap CIs.
- `nonlinear_refinement_benchmark/`: nonlinear hydraulic measurements and paired
  Ridge/linear-refinement/nonlinear-refinement comparisons.

Current result folders:

- `titahi_bay_gloaming_hill_n45_sensors12/`: canonical current result set.
- `titahi_bay_gloaming_hill_n45_sensors8/`: conservative sensor-density result set.
- `titahi_bay_gloaming_hill_n60_sensors12/`: higher-detail topology result set.

## Previous Generated

Use `results/previous_generated/` for older results that are still useful for
comparison or provenance.

## Archive

Use `results/archive/` for obsolete outputs that should not drive new reporting
or experiments.

Frozen and tracked archive results remain part of the research record. Newly
retired working files may be local-only, but result tables, reports, figures,
failed attempts, and provenance packages are not removed simply because they
are numerous. See `docs/PROJECT_GUIDE.md` for current conclusions and
`docs/REPRODUCTION.md` for safe new output locations.
