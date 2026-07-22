# Next-Phase Evaluation Readout

## 1. Executive conclusion

The 16-case linear inverse track now has a deterministic scenario-grouped calibration/test protocol. Regularisation and candidate policies are selected on calibration labels only, frozen, and evaluated on untouched test scenarios. Test-selected rows remain non-deployable oracle diagnostics. The canonical nonlinear/learned-reranker results remain a separate historical benchmark track.

## 2. Repository evidence inspected

### Evidence inspected

- All ten required active documents: `METHOD.md`, `METHODOLOGY_REVIEW.md`,
  `EXPERIMENT_DESIGN.md`, `RESULTS_SUMMARY.md`, `LIMITATIONS.md`,
  `RESULT_SCHEMAS.md`, `RUNBOOK.md`, `SUPERVISOR_MEETING_READOUT.md`,
  `CURRENT_STATUS.md`, and `docs/README.md`.
- All machine-readable tables and the manifest under
  `results/current/methodology_deep_dive_20260710/`.
- `final_benchmark_scorecard.csv` (57 rows),
  `controlled_regional_refinement_validation.csv` (36),
  `validation_confidence_intervals.csv` (108),
  `ambiguity_threshold_sweep.csv` (36), and
  `ambiguity_threshold_policy.csv` (50).
- Canonical nonlinear-refinement, hardened Optuna, unknown-count, and stacked-
  reranker summaries and case-level outputs under the n45/sensors12 result root.
- Existing scripts, solver implementations, scenario metadata, all 16 train/test
  scenario files, network files, and the full pre-change test suite.

Machine-readable verification reproduced the published deep-dive values:
3,840 lambda rows, 10,560 robustness rows, 83.3% residual/oracle mismatch,
13.0% historical same-grid 90% candidate coverage availability, and 46.0%
accepted hydraulic comparisons. It also reproduced the historical nonlinear
66.1% exact-set result, the unknown-count 35.0% exact support/65.0% count result,
and the stacked 50.0% exact-support result. These remain separate evidence
tracks, not one solver ranking.

## 3. Documentation inconsistencies found

### Stale or conflicting documentation

- `CURRENT_STATUS.md` was dated 2026-06-30 despite the completed July 10 deep
  dive; it is now dated 2026-07-11 and includes the evidence hierarchy.
- Active review/readout text said a calibration/test protocol was still missing;
  those claims are now replaced by the verified grouped evaluation and its
  limitations.
- `methodology_deep_dive_manifest.json` records 825 local-linearity rows, while
  the current CSV has 960 rows representing 250 unique attempts: 115 accepted
  and 135 failed. The CSV and unique-attempt counts govern this audit; the
  current manifest was not overwritten.
- Historical deep-dive parameter and candidate operating points used all 25
  labelled evaluation rows for selection and reporting. They were correctly
  labelled descriptive/oracle evidence, but they were not independent results.

### Missing source pointers

- The local-linearity CSV does not persist final heads or flows, so head extrema
  and an independently recomputed final residual decomposition are unavailable.
- The historical nonlinear run summary contains a machine-specific Windows
  network path. Current relative result locations are used instead.
- Historical nonlinear trial rows do not expose `method_converged`; hardened
  trial outputs do. No historical convergence field was inferred silently.

### Historical versus current evidence

- The July 10 full-grid sweeps remain the historical descriptive/oracle layer.
- This directory is the current independent linear-grid calibration/test layer.
- Canonical nonlinear, unknown-count, and learned-reranker results retain their
  own fixed-network roles and existing splits. They were checked for consistency
  but were not re-ranked against the linear grid.

### Reproducibility issues

- Each generated dataset has only one scenario-generation seed. A seed-level
  within-dataset split is impossible; grouping therefore uses original scenario
  row and does not prove new-seed generalisation.
- The configured environment declares Python 3.12, while the available project
  virtual environment used for this run is Python 3.11.5. All tests pass, but a
  Python 3.12 reproduction remains desirable.
- Final hydraulic state diagnostics cannot be reconstructed exactly from the
  saved source output.

### Recommended cleanup

- In the next new result directory, persist final heads/flows or scaled
  continuity/head-loss components and refresh its manifest from the final CSV.
- Store repository-relative source pointers in new summaries.
- Add new scenario-generation seeds before repeating the frozen protocol.
- Do not edit or delete the historical current baseline to repair provenance.

## 4. Files created and modified

Created:

- `docs/EVALUATION_PROTOCOL.md`;
- `scripts/build_evaluation_protocol.py`;
- `tests/test_evaluation_protocol.py`;
- the six permanent files listed in the directory-cleanliness section.

Modified only the required active documentation: `CURRENT_STATUS.md`,
`EXPERIMENT_DESIGN.md`, `METHODOLOGY_REVIEW.md`, `docs/README.md`,
`RESULTS_SUMMARY.md`, `RESULT_SCHEMAS.md`, `RUNBOOK.md`, and
`SUPERVISOR_MEETING_READOUT.md`. No archived document, baseline dataset, or
`results/current/` artifact was modified.

## 5. Tests run and outcomes

- Pre-change full suite: 134 passed in 7.48 seconds.
- Focused protocol suite after final generation: 10 passed in 1.78 seconds.
- Post-change full suite: 144 passed in 2.36 seconds.
- Ruff on the new source and test: passed.
- `git diff --check`: passed.

## 6. Exact commands executed

- `.venv/bin/python -m pytest`
- `.venv/bin/python -m py_compile scripts/build_evaluation_protocol.py`
- `.venv/bin/ruff check scripts/build_evaluation_protocol.py tests/test_evaluation_protocol.py`
- `MPLCONFIGDIR=/tmp/p4p-mpl .venv/bin/python scripts/build_evaluation_protocol.py --output-dir results/next_phase/evaluation_protocol_20260711`
- `MPLCONFIGDIR=/tmp/p4p-mpl .venv/bin/python -m pytest tests/test_evaluation_protocol.py -q`
- `MPLCONFIGDIR=/tmp/p4p-mpl .venv/bin/python -m pytest`
- `git diff --check`
- `git status --short --branch`

The full generation command was run four times while correcting the import
path, explicit node-0 exclusion, calibration-versus-test target-status
metadata, and repository-relative source pointers. The final run produced the
tables reported here.

## 7. Split sizes and overlap checks

- total samples: 2800.
- training samples: 2400.
- calibration samples: 208.
- test samples: 192.
- calibration test overlap: 0.
- duplicate sample ids: 0.
- Grouping is by dataset plus original scenario row because each dataset has only one generator seed; a seed-level split would put the whole dataset on one side.

## 8. Parameter-selection results

| Selection method | Evaluated test groups | Pooled mean test graph distance | Mean within-2-hop | Mean Top-5 complete support | Median oracle gap |
| --- | ---: | ---: | ---: | ---: | ---: |
| Residual minimum | 96 | 2.632 | 0.591 | 0.115 | 0.208 |
| Calibration graph-primary | 96 | 2.737 | 0.612 | 0.119 | 0.250 |
| L-curve | 96 | 5.984 | 0.362 | 0.073 | 4.250 |
| Calibration coverage/burden-primary | 1 | 0.667 | 1.000 | 0.750 | 0.500 |

The coverage/burden parameter policy reached its 0.80 calibration Top-5 target
in only 1 of 96 groups and then achieved 0.75 on test. Its single favourable
test row is not a general comparison. Graph-primary beat residual-minimum in 30
paired test groups, tied in 34, and lost in 32; the mean graph-primary-minus-
residual difference was +0.105 hops (worse) and the median was zero.

## 9. Calibration-versus-test differences

Mean test-minus-calibration graph-distance changes were +0.399 hops for
graph-primary, +0.294 for L-curve, -0.169 for residual-minimum, and +0.282 for
the one feasible coverage/burden group. The direction varies substantially by
dataset/model/mode. Calibration and test metrics remain in one table with
`evaluation_role`; no test row participates in deployable selection.

## 10. Oracle gaps

- Median graph-primary test-to-oracle gap: 0.250 hops; mean 0.526.
- Median residual-minimum test-to-oracle gap: 0.208 hops; mean 0.421.
- Median L-curve test-to-oracle gap: 4.250 hops; mean 3.773.
- Oracle rows are `oracle_diagnostic`, `is_deployable=false`, and explicitly
  record that test labels selected them.

## 11. Candidate coverage-versus-burden results

| Mode | Target | Calibration-feasible groups | Still met target on test | Mean test coverage | Mean test candidates | Mean test p90 candidates |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Clean | 0.80 | 27 | 16 | 0.793 | 50.2 | 58.6 |
| Clean | 0.90 | 17 | 8 | 0.853 | 60.6 | 66.9 |
| Scenario-noisy | 0.80 | 25 | 11 | 0.767 | 58.0 | 68.1 |
| Scenario-noisy | 0.90 | 18 | 6 | 0.792 | 64.3 | 74.8 |

No-nearest-rule handling left 44 of 96 target-0.80 rows and 61 of 96
target-0.90 rows without a calibration selection or test metric. Rules are
dataset-specific; cross-dataset transfer was not attempted. These outputs are
not Bayesian probabilities, posterior credible sets, or field confidence
regions.

## 12. Hydraulic failure classifications

| Dataset | Size | Successes / attempts | Success rate | Per-multiplier result for 0.25, 0.5, 1, 2, 4 |
| --- | ---: | ---: | ---: | --- |
| n45_sensors12 | 45 | 50 / 50 | 100% | 10/10 at every multiplier |
| n75_sensors15 | 75 | 50 / 50 | 100% | 10/10 at every multiplier |
| n100_sensors20 | 100 | 0 / 50 | 0% | 0/10 at every multiplier |
| n150_sensors18 | 150 | 10 / 50 | 20% | 2/10 at every multiplier |
| n150_sensors36 | 150 | 5 / 50 | 10% | 1/10 at every multiplier |

All 135 failures are `optimizer_stagnation`; all 250 graphs are connected,
source-reachable, and exactly source/demand balanced. This rules out the saved
topology and gross balance checks as explanations but does not prove the final
state was physically valid. Original failures were classified before any retry;
optional retries remained disabled.

## 13. Interpretation and claim boundaries

Residual fit remains distinct from localisation performance: residual-minimum's
competitive test mean does not convert residual norm into a localisation
metric. The result instead shows that the small calibration split did not
reliably select the retrospective localisation opportunity. Results are
synthetic, same-generator-seed scenario-grid evidence. Clean and scenario-noisy
modes remain separate. The grid track is not combined with fixed-network
nonlinear or learned-reranker results. The demand axis remains a leak-magnitude
proxy. Candidate sets are inspection shortlists, not probabilities.

## 14. Unresolved issues

- One seed per generated dataset prevents seed-grouped within-dataset calibration/test evaluation.
- Final hydraulic heads/flows were not persisted in the source evidence; minimum/maximum head remain missing.
- No field data, external hydraulic engine, or field-calibrated uncertainty target is available.

## 15. Supervisor decisions required

1. Decide whether residual-minimum and graph-primary should remain parallel
   comparators until new-seed evidence is available.
2. Decide whether the mostly infeasible parameter coverage/burden policy should
   be retired or assigned a different preregistered coverage definition.
3. Choose whether 0.80 or 0.90 candidate complete-support coverage is operationally
   meaningful given the observed 50--64 mean candidate burden.
4. Decide whether the next run should prioritise persisted hydraulic diagnostics
   and flagged retries or an EPANET/WNTR cross-check.

## 16. Recommended next command

`MPLCONFIGDIR=/tmp/p4p-mpl .venv/bin/python scripts/build_evaluation_protocol.py --output-dir results/next_phase/evaluation_protocol_20260711`

## Deferred implementation recommendations

- Full-hydraulic mismatch: perturb demand, roughness, source head, and common pressure drift under supervisor-approved ranges, keeping truth hydraulics separate from nominal inference.
- Structured inverse method: add one non-negative graph-Laplacian Ridge objective under this same split and metadata harness.
- Stopping rule: calibrate one candidate-budget stopping rule on calibration graph/coverage metrics, then freeze it for test.
- External check: reproduce one small representative case in EPANET or WNTR before broader hydraulic-validity claims.

## 17. Directory-cleanliness summary

Permanent files created:

1. `evaluation_config.yaml`
2. `split_manifest.csv`
3. `parameter_selection_results.csv`
4. `candidate_uncertainty_results.csv`
5. `hydraulic_failure_audit.csv`
6. `NEXT_PHASE_READOUT.md`

- Temporary repository files removed: none were created; the Matplotlib cache
  was directed to `/tmp/p4p-mpl` outside the repository.
- Unavoidable additional files: none.
- Figures: none generated; the consolidated tables are sufficient for the current supervisor decisions.

## Reproducibility snapshot

- Branch: `kevin-test`.
- Commit: `f1169138dba146de69c59133616055ba8df058ce`.
- Python: `3.11.5`.
- Working tree: non-clean only because the files listed in this readout are
  uncommitted. Branch tracking remained `kevin-test...origin/kevin-test`.
- No commit was created.

PROTOCOL_COMPLETE_VALIDATION_PARTIAL
