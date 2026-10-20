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

Cross-network grids, validation packages, and maintained visual summaries also
remain directly under `results/current/` because current scorecards, scripts, or
schema tests use them. Historical notes, dated meeting material, duplicate
readouts, and the unreferenced maintenance demo are indexed under
`results/current/archive/`.

## Frozen Phase 0-4 evidence

`results/next_phase/` contains the retained grouped evaluation, external
hydraulic validation, numerical-stability, cross-seed, historical graph-method,
and publication-figure packages. Despite the directory name, these are frozen
evidence authorities and remain directly in place.

Only explicitly failed or superseded attempts are under
`results/next_phase/archive/`. Its `README.md` maps each archived package to its
original role and explains how to resolve pre-migration paths in frozen records.

## Research workstreams

The authoritative verified topology-prior workstream is
`results/workstreams/numerically_verified_topology_prior_replication_v1/`.
Superseded solver, replication, robustness, and reporting attempts are retained
under its local `archive/`; `RESULT_INDEX.md` is the current reading path.

## Representation study and paper candidates (2026-09-12)

- `representation/E2_pilot/`: original retained pilot and its archive/exception
  evidence; unchanged.
- `representation/E2_extended_20260912/`: aborted environment-mismatch attempt;
  excluded from completed-study results. Do not pool it with the replacement.
- `representation/E2_matched_20260912/`: completed replacement E2, preserving
  the original pilot prefix and adding the missing trials in its environment.
- `representation/execution_20260912/`: fresh toy verification, E3/E4, structural
  staircase, explicit node mappings, metrics, hashes, and the separate CSV of
  all 260 excluded rows. Earlier pilot-only Phase-1 tables in this directory
  remain snapshots; use `metrics/metrics_by_noise.csv` for the full comparison.
- `representation/audit_20260912/`: independent saved-row reconciliation,
  document inventory, solver-accounting clarification, and remaining issues.
- `representation/publication_20260912/`: candidate paper figures, each as PDF,
  editable SVG, and 350-dpi PNG. `figure_catalog.json` and `captions.csv` identify
  source tables, denominators, uncertainty, caveats, and suggested placement.

All study comparisons use the same candidate identities and paired noise. The
E5 hydraulic/rung sweep is complete; current runtime authority and workload
labels are in `docs/PROJECT_GUIDE.md`. The k=4/k=10 operating-point and Phase-6
delta questions remain open, pending Tharun sign-off; the Phase-6 delta is
unverifiable until then.

## Candidate-density, review and sensor-count results (2026-09-26)

The dated packages were relocated under `results/candidate_density/`. Their
retained READMEs and manifests are unchanged; resolve historical root paths by
inserting `candidate_density/` after `results/`.

- `candidate_density/candidate_density_20260921/`: parent candidate-pool study
  and post-hoc blindspot analysis.
- `candidate_density/candidate_density_followup_20260923/`: new truth sites,
  state-diversity comparison, and GF1 anchor evidence. Addendum 02 retains the
  original GF1 failed verdict while authorising its tie-interval re-evaluation.
- `candidate_density/candidate_density_wrapup_20260926_completion/`: reviewed
  wrap-up tables and report/slide figures. Use `figures_reviewed/`.
- `candidate_density/candidate_density_review_20260926_v2/`: claim tie-order
  review and reviewed paper/presentation figures.
- `candidate_density/sensor_count_20260926/`: descriptive sensor-count tables
  and report/slide figures.
- `candidate_density/snr_detectability_20260926_v2/`: completed and verified SNR
  detectability grid (2026-09-27). `06_figures_v3/` is the active figure set;
  `06_figures/` and `06_figures_v2/` are retained failed/superseded exports. Start
  from its README and `07_verification/delivery_verification.json`. Four
  payloads of 50 MiB or more stay local (decision D13); verify, back up or
  regenerate them with `snr_large_files.py` as described in
  `docs/REPRODUCTION.md`. `candidate_density/snr_large_files_register.json`
  appears after the one-time `pin` step.

See `docs/PROJECT_GUIDE.md` and `docs/FIGURE_GUIDE.md` for claim pools,
denominators, confidence intervals, tie intervals, and evidence status.

## Report-support tables and figures (2026-09-28)

- `additional_report_figures/report_support_20260928/`: post-hoc descriptive tables (`tables/`), fixed and
  new report figures (`figures/`, each with a source CSV and caption JSON) and one
  `manifest.json` with input hashes, built from stored rows only. No inference,
  solve or refit was run; retained packages were not modified. The final
  paper figures for the report are in `figures/paper/` (`figNN` = register
  slot FNN; `sfigNN` = appendix).

## Previous generated evidence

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
