# Phase 3 Closeout — Cross-Seed Generalisation

**Completed:** 2026-07-13  
**Protocol:** `docs/CROSS_SEED_GENERALISATION_PROTOCOL.md`  
**Evidence package:** `results/next_phase/cross_seed_generalisation_v1/`  
**Frozen Phase 2 parent:** `4dcb9acf52f769b55a61ffd2b5972b4ed7fa753c`  
**Status:** complete within the generated n45–n75 scope; full-family generalisation no-go; reviewed for Phase 4

## Scientific question

Do the grouped-evaluation conclusions survive independently generated synthetic
network and scenario seeds?

## Completion decision

Phase 3 is complete with a mandatory scope restriction. The frozen generator
produced 12/25 networks and 40/80 sensor configurations. Sensitivity generation
failed for 13 networks, including every n100 and n150 network. These failures
remain in all denominators. Consequently, the full n45–n150 cross-seed claim is
a no-go; the inverse results are conditional evidence from successful n45–n75
networks only.

Within that partial scope, residual-minimum and graph-primary selection do not
have a consistent ordering across seeds. The residual-minimum minus graph-primary
mean-distance contrast is `-0.047` hops (seed-clustered 95% interval
`[-0.241, 0.167]`), and graph-primary is favoured in only 2/5 seeds. The
test-to-oracle distance gap is positive in all seeds, pooled at `0.423` hops
(`[0.230, 0.578]`).

## Stage checklist

| Stage | Status | Evidence |
| --- | --- | --- |
| 3A inference/evaluation policy | Complete | Seeds, 16 configurations, roles, models, grids, metrics, exclusions, and clustered bootstrap frozen before generation |
| 3B independent generation | Partial by frozen outcome | 12/25 networks, 40/80 configurations, and 1,000/2,000 scenarios generated; 13 failures retained |
| 3C calibration selection | Complete for generated data | 960 parameter-policy rows and 480 candidate-policy rows frozen and hashed before test reads |
| 3C untouched test evaluation | Complete for deployable selections | 720/960 parameter rows and 100/480 candidate rows evaluated; infeasible rows retained |
| 3C oracle diagnostics | Complete and separate | 240 parameter and 480 candidate oracle rows |
| 3D cross-seed synthesis | Complete | Seed-level results, equal-seed pooled summaries, clustered intervals, variance, and direction consistency |
| Publication figures | Complete | Five neutral-title figures in PNG, PDF, and SVG |
| Clean reproduction | Complete with documented metadata limitation | Scientific tables and arrays equivalent; tied nonhydraulic material labels are not byte deterministic |

## Controlled inputs and denominators

- Seeds: `20260721` through `20260725`.
- Network sizes: 45, 60, 75, 100, and 150.
- Expected: 25 networks, 80 sensor configurations, 2,000 scenarios.
- Generated: 12 networks, 40 configurations, 1,000 scenarios (520 calibration,
  480 untouched test).
- Success by size: n45 4/5, n60 5/5, n75 3/5, n100 0/5, n150 0/5.
- All 13 generation failures remain in the expected-network denominator.
- Calibration-infeasible policies remain explicit non-evaluated rows rather
  than being replaced after test inspection.

## Headline results

Equal-seed pooled parameter-policy results are:

| Policy | Mean graph distance | Within 2 hops | Top-5 complete support |
| --- | ---: | ---: | ---: |
| Residual minimum | 1.846 | 73.5% | 13.9% |
| Graph primary | 1.893 | 76.5% | 16.1% |
| L-curve | 5.203 | 42.2% | 7.6% |

Graph-primary trades slightly worse mean distance for higher within-2-hop and
Top-5 recovery; no single policy dominates all localisation and fit metrics.
Ridge has the best graph-primary solver result: mean distance `0.986` hops
(`[0.795, 1.120]`), compared with Elastic Net `2.143` and LASSO `2.552`.

Candidate policies transfer imperfectly. At the 0.80 calibration target, pooled
test complete-support coverage is `0.799`, mean burden is 17.9 nodes, and the
target-transfer rate is `0.598`. At target 0.90, these are `0.886`, 20.1 nodes,
and `0.743`. Only 56/240 and 44/240 calibration groups, respectively, were
feasible; missing test points are not discarded observations.

Sensitivity ambiguity remains severe. Across generated configurations, median
absolute column correlation is approximately 0.990–0.998 and mean 0.98-family
size rises from about 30 at n45 to 44 at n75.

## Failed attempts and amendment

The first test implementation evaluated LASSO and Elastic Net through a
one-alpha path inconsistent with calibration. That output is preserved under
`test_attempt1_path_inconsistency/`; no selection changed, and the corrected
test uses the exact stored 80-lambda path. Candidate-test attempt 1 stopped on
the mechanical string representation `"7.0"` before writing results; its
readout is preserved and only parsing changed.

Generation attempt 1 recorded exceptions but lost partial column diagnostics.
A diagnostics-only rerun persisted the missing states. All 13 cases reproduced
the same failed columns; thresholds, outcomes, and denominators did not change.

## Reproduction, tests, and figures

The complete workflow was rerun into `/tmp/p4p-phase3-reproduction`. All
scientific CSV fields reproduce within `rtol=1e-12`, `atol=1e-14`; all retained
NumPy arrays are numerically equivalent; the scientific summary is equivalent.
Selection CSV bytes differ only in floating-point text at roughly machine
precision. Tied nonhydraulic material-mode labels can differ, as already found
in Phase 2. The audit is `reproduction_audit.json`.

The publication suite is generated by
`scripts/build_phase3_publication_figures.py`. Titles are short and neutral;
interpretation is kept in `FIGURE_GUIDE.md` and this closeout. The test and lint
status recorded at handoff is in the Phase 3 readout and repository test output.

## Final-report-ready Generalisation interpretation

Across five independent synthetic seeds, successful n45–n75 datasets do not
support a consistent advantage of graph-primary over residual-minimum parameter
selection. Their pooled mean-distance difference is small and crosses zero,
although graph-primary improves within-two-hop and Top-5 recovery. Every seed
shows a deployable-to-oracle gap, candidate coverage targets transfer
imperfectly and at substantial inspection burden, and sensitivity columns remain
highly ambiguous. Frozen sensitivity generation failed for all n100/n150 cases,
so the evidence does not establish cross-seed inverse generalisation at those
sizes. It is controlled synthetic evidence, not field or operational validation.

## Claim boundary and artifact map

The supported claim is limited to generated, steady-state, zero-reference,
two-leak synthetic cases at successful n45–n75 networks. It excludes n100/n150
inverse generalisation, field/SCADA data, absolute pressure, real elevation,
multiple sources, pressure-dependent leakage, and operational readiness.

- Protocol: `docs/CROSS_SEED_GENERALISATION_PROTOCOL.md`.
- Runner: `scripts/run_phase3_cross_seed_validation.py`.
- Reproduction audit: `scripts/audit_phase3_reproduction.py` and
  `reproduction_audit.json`.
- Manifests: `network_manifest.csv`, `dataset_manifest.csv`,
  `scenario_manifest.csv`, and `failure_manifest.csv`.
- Selections: `calibration_selections.csv` and
  `candidate_calibration_selections.csv`, with frozen hash snapshots.
- Test/oracle evidence: `test_results.csv`, `oracle_diagnostics.csv`,
  `candidate_results.csv`, and `candidate_oracle_diagnostics.csv`.
- Synthesis: `seed_level_summary.csv`, `pooled_summary.csv`,
  `cross_seed_contrasts.csv`, and `phase3_summary.json`.
- Figures: `figures/`, `figure_manifest.json`, and `FIGURE_GUIDE.md`.

No file under `data/current/` or `results/current/` was modified. Historical
evidence was not overwritten. Phase 4 may use only the successful frozen Phase 3
datasets and must preserve the Phase 3 generation-failure boundary.
