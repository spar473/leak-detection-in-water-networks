# Next-Phase Implementation Readout

## 1. What Changed

Implemented a consolidation layer for final-report evidence. The new script builds a documentation-indexed benchmark scorecard, all-dataset regional-refinement validation table, controlled ambiguity threshold sweep, and sensor-placement fairness audit without regenerating hydraulic scenarios or adding new modelling scope.

## 2. Files Created

- `docs/DOCUMENTATION_INDEX.md`
- `docs/NEXT_PHASE_IMPLEMENTATION_READOUT.md`
- `scripts/build_next_phase_research_outputs.py`
- `tests/test_next_phase_research_outputs.py`
- `results/current/final_benchmark_scorecard.csv`
- `results/current/final_benchmark_scorecard.md`
- `results/current/regional_refinement_validation.csv`
- `results/current/regional_refinement_validation.md`
- `results/current/ambiguity_threshold_sweep.csv`
- `results/current/ambiguity_threshold_sweep.md`
- `results/current/sensor_placement_fairness_audit.csv`
- `results/current/sensor_placement_fairness_audit.md`
- `results/current/controlled_regional_refinement_validation.csv`
- `results/current/controlled_regional_refinement_validation.md`
- `results/current/validation_confidence_intervals.csv`
- `results/current/validation_confidence_intervals.md`
- `results/current/ambiguity_threshold_policy.csv`
- `results/current/ambiguity_threshold_policy.md`

## 3. Files Modified

- `docs/EXPERIMENT_DESIGN.md`
- `docs/LIMITATIONS.md`
- `docs/RESULTS_SUMMARY.md`
- `docs/RESULT_SCHEMAS.md`
- `docs/RUNBOOK.md`
- `docs/SUPERVISOR_MEETING_READOUT.md`

## 4. Commands Run

```bash
python3 scripts/build_next_phase_research_outputs.py
python3 scripts/validate_regional_refinement.py --network data/current/titahi_bay_gloaming_hill_n45_sensors8/network.json --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors8/scenario_2leaks --output-dir results/current/regional_refinement_validation/controlled_all_fixed/n45_sensors8 --models ridge nnls positive_ridge --measurement-modes scenario_noisy --refinement-methods effective_network regional_v2 --top-k-values 3 5 --seed 42 --overwrite
python3 scripts/validate_regional_refinement.py --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks --output-dir results/current/regional_refinement_validation/controlled_all_fixed/n45_sensors12 --models ridge nnls positive_ridge --measurement-modes scenario_noisy --refinement-methods effective_network regional_v2 --top-k-values 3 5 --seed 42 --overwrite
python3 scripts/validate_regional_refinement.py --network data/current/titahi_bay_gloaming_hill_n60_sensors12/network.json --scenario-dir data/current/titahi_bay_gloaming_hill_n60_sensors12/scenario_2leaks --output-dir results/current/regional_refinement_validation/controlled_all_fixed/n60_sensors12 --models ridge nnls positive_ridge --measurement-modes scenario_noisy --refinement-methods effective_network regional_v2 --top-k-values 3 5 --seed 42 --overwrite
python3 scripts/build_validation_improvements.py
python3 -m unittest tests/test_next_phase_research_outputs.py
python3 -m unittest discover -s tests -p "test_*.py"
python3 scripts/reproduce_current_baseline.py
```

`scripts/reproduce_current_baseline.py` was run in its default dry-run mode. It printed the ordered command map and did not overwrite `data/current/` or `results/current/`.

## 5. Tests Passed/Failed

- Focused next-phase tests: 7 tests passed.
- Full unit suite: 101 tests passed.
- No test failures observed.

## 6. New Result Tables

| Output | Rows | Purpose |
| --- | ---: | --- |
| `results/current/final_benchmark_scorecard.csv` | 57 | Fixed-baseline plus grid scorecard with explicit dataset role |
| `results/current/regional_refinement_validation.csv` | 340 | All saved effective-network regional configurations across fixed datasets |
| `results/current/ambiguity_threshold_sweep.csv` | 36 | Candidate-set threshold policy sweep for 0.95, 0.98, 0.995, 0.999 |
| `results/current/sensor_placement_fairness_audit.csv` | 1360 | Evidence-class and measurement-mode audit for placement rows |
| `results/current/controlled_regional_refinement_validation.csv` | 36 | Same-harness controlled regional validation across fixed datasets |
| `results/current/validation_confidence_intervals.csv` | 108 | Bootstrap intervals for fixed baseline metrics and regional deltas |
| `results/current/ambiguity_threshold_policy.csv` | 50 | Explicit threshold policy screens |

## 7. Key Findings

- Fixed-baseline best mean graph-error rows are Ridge for `n45_sensors8` at 2.975 hops, LASSO for `n45_sensors12` at 2.575 hops, and Ridge for `n60_sensors12` at 4.175 hops.
- OLS remains a residual-fit warning case: fixed-baseline OLS residuals can be near zero while localisation metrics do not dominate.
- Regional refinement is mixed: 160 of 340 configurations reduce mean graph error, while 180 are equal or worse.
- Regional selected top-3 regions do not always retain all true leak regions: 332 of 340 configuration rows have true-region retained rate below 1.0.
- Controlled regional validation is also mixed but sharper: 22 of 36 rows improve mean graph error, 13 worsen, and 1 is unchanged.
- The strongest controlled result is `n60_sensors12` NNLS top-k 3, where both regional methods reduce mean graph error by -3.48 hops with bootstrap 95% intervals below zero.
- Some apparent improvements are weak: several controlled regional delta intervals cross zero, so they should not be reported as robust gains.
- Ambiguity threshold sweep shows the expected tradeoff: mean coverage rises from 0.493 at threshold 0.95 to 0.591 at 0.999, while mean candidate count rises from 15.56 to 24.60.
- Ambiguity policy screens do not produce a global default threshold. Only 4 dataset/model-specific threshold-policy rows qualify under the tested coverage/count screens.
- Sensor-placement audit classified 800 deployable-generated rows, 240 current-reference rows, 160 diagnostic-oracle rows, and 160 diagnostic-ambiguity-targeted rows.
- The audit found no placement rows that include node 0/source/reference as a sensor in the consolidated grid source.

## 8. Claim Boundaries

Allowed claims remain: reproducible synthetic baseline, physics-based and map-backed inverse problem, underdetermined/identifiability-limited localisation, residual-only OLS unreliability, usefulness of constrained positive baselines, regional refinement as promising but mixed, and material sensor-placement effects.

Do not claim field readiness, an operational digital twin, fully validated demand uncertainty, universal regional-refinement improvement, deployability of diagnostic/oracle placements, or exact Top-1 as the primary success metric.

## 9. Remaining Risks

- Ambiguity threshold choice remains a design decision; no universal threshold is established.
- Regional refinement can hide the true leak outside the selected region set.
- Controlled regional refinement is configuration-dependent; top-k and solver choice materially change outcomes.
- Robustness remains a reduced diagnostic because full hydraulic reruns under perturbed demand were not implemented.
- Fixed-baseline full-experiment rows intentionally mix noise levels 0.0 and 0.01, so they are marked as mixed-mode summaries.
- Grid rows and fixed-baseline rows can share short dataset labels; `dataset_role` must be used in comparisons.

## 10. Recommended Supervisor Discussion Points

- Which metric hierarchy should be primary in the final report: graph distance, within-hop, Top-k, geographic error, candidate-set coverage, or inspection burden?
- Should ambiguity threshold selection prioritise coverage or concise inspection shortlist size?
- Which regional-refinement configuration, if any, is worth presenting as a case study given the mixed all-configuration result?
- Should sensor placement remain a supporting identifiability result rather than a deployment recommendation?
- Is full hydraulic demand-uncertainty validation out of scope for this report, with robustness kept as a reduced diagnostic?
