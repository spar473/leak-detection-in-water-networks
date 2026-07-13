# Results Summary

## Phase 3 cross-seed result

The preregistered five-seed study completed 12/25 network generations and
40/80 sensor configurations. All n100/n150 sensitivity generations failed and
remain in the denominator, so full-family inverse generalisation is a no-go.
On successful n45–n75 cases, residual-minimum did not differ consistently from
graph-primary selection: the pooled residual-minus-graph distance contrast is
`-0.047` hops (seed-clustered 95% interval `[-0.241, 0.167]`). The deployable
test-to-oracle gap is positive in all five seeds. See `docs/PHASE3_CLOSEOUT.md`
and `results/next_phase/cross_seed_generalisation_v1/`.

## Status

The current repository is a research baseline for synthetic leak-localisation experiments. The results suggest useful solver, sensor-density, placement, ambiguity, and refinement patterns under these synthetic scenarios, but they are not field validated and should not be treated as operational deployment evidence.

## Headline Findings

- Regularised and constrained solvers are more useful than raw OLS for localisation.
- OLS can fit residuals almost exactly while localising poorly, especially when the sensitivity matrix is underdetermined and low-rank.
- Graph-distance, within-hop, geographic, Top-k, inspection-cost, and ambiguity-aware metrics are better headline metrics than residual norm or exact Top-1 alone.
- Sensor density and placement matter, but current deployable placement gains are modest compared with diagnostic/oracle upper bounds.
- Regional refinement suggests a promising direction, but it remains a validation target rather than a settled method.
- Nonlinear hydraulic refinement, unknown leak-count selection, and stacked reranking add a second benchmark track beyond the linear sensitivity model.
- Controlled hydraulic convergence first degrades at n90 under zero-head
  initialization; a flow-derived initial state recovers all controlled failures.

## Hydraulic Numerical Stability (2026-07-12)

The Phase 2 controlled family contains seven freshly generated network sizes
and 77 retry-disabled baseline cases. Convergence is 11/11 through n75, 9/11 at
n90 and n100, 7/11 at n125, and 1/11 at n150. All 18 failures are finite
MINPACK stagnations on connected, source-reachable, balanced graphs.

Approximate final R factors remain full rank in every case, and their condition
number does not separate failure from success. Ten failures remain within
`1e-3` of the zero-head initial state. Flow-derived initial heads achieve 77/77
convergence, recovering all 18 failures without losing a baseline success.
Explicit MINPACK scaling is inconsistent at 55/77, while zero-start
least-squares reaches 0/77 and costs 865 seconds.

The preserved original EPANET diagnostic covers 33 fixed n75/n100/n150 cases.
A separately preregistered completeness supplement covers all 77 controlled
cases: EPANET converges on 77/77, including all 18 local failures. The failures
are therefore local numerical stagnations rather than shared hydraulic
difficulties. The clean reproduction matches every scientific field outside
runtime and nonhydraulic material-label/hash fields; all publication-suite
files are byte-identical. See `docs/PHASE2_CLOSEOUT.md`,
`results/next_phase/hydraulic_numerical_stability_v1/`, and
`results/next_phase/phase2_publication_figures/`.

## Independent Grouped Evaluation (2026-07-11)

The 16-case linear methodology grid now has an explicit grouped split: 2,400
existing training rows retain the training role, while each dataset contributes
13 calibration and 12 untouched test scenarios (208 calibration and 192 test
scenarios overall). Clean/noisy measurements and all solver/parameter variants
of one scenario stay together. See `docs/EVALUATION_PROTOCOL.md` and
`results/next_phase/evaluation_protocol_20260711/`.

Across the 96 Ridge/LASSO/Elastic-Net dataset/model/measurement-mode test
comparisons, calibration graph-primary selection beat residual-minimum on 30,
tied on 34, and lost on 32. The pooled mean of dataset-level test graph errors
was 2.737 hops for graph-primary, 2.632 for residual-minimum, and 5.984 for the
L-curve. Graph-primary's median test-to-oracle gap was 0.25 hops. This does not
establish one universal selector; it shows that a 13-scenario calibration set
does not reliably realise the retrospective localisation opportunity.

Candidate coverage also transferred imperfectly. Under scenario-noisy
measurements, 25 of 48 dataset/model groups found a calibration rule meeting
the 0.80 target, but only 11 still met it on test; their mean test coverage and
candidate count were 0.767 and 58.0. At the 0.90 target, 18 groups were feasible
on calibration and 6 met the target on test; mean test coverage and candidate
count were 0.792 and 64.3. These are synthetic candidate sets, not field
confidence regions.

### Declared-environment reproduction audit

The exact baseline commit was independently tested under CPython 3.12.13 with
the declared lock: all 144 tests passed. The generated parameter and candidate
policy results were not environment equivalent, however. Selected parameters
changed in 179/864 rows, graph-primary better/tied/worse changed from 30/34/32
to 42/25/29, and the candidate-policy feasibility counts also increased. The
original Python 3.11 result package remains the frozen authority; the six-file
Python 3.12 audit is retained at
`results/next_phase/evaluation_protocol_20260711_py312_audit/`. These shifts
make environment sensitivity an explicit limitation of fine-grained selection
claims.

The 250-row hydraulic audit classifies all 135 saved failures as optimizer
stagnation. All audited graphs are connected and source-reachable and all
source/demand balances close exactly. Success rates remain 100% for n45/n75,
0% for n100, 20% for n150 with 18 sensors, and 10% for n150 with 36 sensors.
Final heads were not persisted in the source evidence, so head extrema remain
missing rather than inferred.

## External Hydraulic Equivalence Pilot (2026-07-11)

A hand-checkable two-junction network first verified the network translation,
units, source boundary, local head/flow sign mapping, and the small documented
difference between the local and EPANET Hazen-Williams constants. The first
attempt retained a result-table demand-quantisation diagnostic; the corrected
configured-demand inventory definition passed without changing its frozen
tolerance.

The gated canonical baseline then compared the 45-node/61-pipe network against
EPANET 2.2 through WNTR 1.5.0. Both engines converged. Transformed-head
normalised MAE was 0.001455, transformed-head normalised maximum error was
0.002008, flow normalised L1 error was 0.0000450, and flow directions agreed for
all 61 active pipes. See
`results/next_phase/external_hydraulic_validation_v1/`.

The pilot deliberately sets junction elevations and reservoir head to zero and
compares source-referenced total head. It supports equation-level agreement,
not real-pressure, field, or operational hydraulic validity.

### Leak and sensitivity extension

The preregistered extension tested fixed `1e-5 m^3/s` leaks at nodes 23, 41,
and 4, spanning 1, 5, and 16 source hops. All representative head, flow, and
sensor-sensitivity comparisons passed. The full 12-by-44 non-source-node
sensitivity comparison also passed every external-engine physics criterion:
relative Frobenius error was 0.002006, normalised maximum-entry error was
0.002165, minimum column cosine similarity was 0.999999998, maximum column
normalised MAE was 0.001845, and singular-value relative L2 error was 0.002006.
All local and EPANET perturbations converged.

The historical-cache branch of the gate is closed because the freshly computed local matrix
differs from the saved inverse-pipeline matrix by `1.363e-7` in relative
Frobenius norm, exceeding the frozen `1e-8` cache-reproduction limit. The
saved artifact predates later solver and warm-start changes. This is a cache
provenance failure, not an external-physics disagreement. The legacy artifact
was preserved and was not used for the separate Phase 1E experiment. See
`results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/`.

### External-truth inverse extension

Phase 1E used EPANET-generated single-leak responses for every non-source node,
with no noise or parameter tuning. Across all 44 nodes, NNLS Top-1 was 43.2%
with the current local matrix and 68.2% with the EPANET matrix; mean Top-1 graph
distance was 0.818 and 0.386 hops. On the ten-node candidate scope, the same
comparison was 90% versus 100% Top-1. Positive Ridge reached 90% Top-1 and 100%
Top-3 in the candidate scope with either matrix.

The exact EPANET matrix still achieved only 68.2% all-node NNLS Top-1 despite a
maximum relative residual of `1.56e-14`. Hydraulic model-form mismatch therefore
matters for NNLS, but it is not the only limitation: underdetermination and
correlated signatures remain visible with external truth. See
`results/next_phase/external_hydraulic_validation_v1_inverse/`.

### Pairwise ambiguity-structure diagnostic

A post-hoc comparison of all 946 off-diagonal sensitivity-column pairs found a
mean absolute local-versus-EPANET cosine difference of `6.06e-6`, maximum
difference `8.25e-5`, and correlation `0.9999999997`. Nearest ambiguity
neighbours match for 42/44 nodes, and the pair sets above 0.95, 0.98, 0.995,
and 0.999 are identical between engines. This diagnostic supports the claim
that ambiguity is structural rather than an artefact of one hydraulic engine;
it was not preregistered and is not a pass/fail gate. See
`results/next_phase/external_hydraulic_validation_v1_ambiguity/`.

## Nonlinear and ML Benchmark Findings

The nonlinear benchmark generates measurements with full hydraulic solves,
shortlists candidate nodes with Ridge, and then reranks/refines those candidates
with hydraulic consistency checks. In the reported held-out benchmark,
nonlinear hydraulic refinement improved exact leak-set recovery from 39.7% to
66.1%. This is a strong result for the historical same-model benchmark, but the
hardened protocol with demand/roughness mismatch and common pressure drift
requires a fresh full run before making a broader claim.

Unknown leak-count selection removes the assumption that the solver knows
whether there is one or two leaks. The tuned unknown-count run achieved 35.0%
exact support recovery and 65.0% count accuracy on 60 held-out cases. This
improved exact support and count accuracy relative to the untuned baseline, but
introduced a graph-error tradeoff.

The stacked reranker combines Ridge rankings, linear residuals, and nonlinear
hydraulic candidate features. On a 30-case held-out test it improved exact
support recovery from 30.0% to 50.0%, while count accuracy improved only
slightly and graph-error change was inconclusive. This should be reported as a
promising preliminary ML result that needs a larger calibration/test run.

Use:

- `docs/CURRENT_STATUS.md`;
- `results/current/titahi_bay_gloaming_hill_n45_sensors12/nonlinear_refinement_benchmark/`;
- `results/current/titahi_bay_gloaming_hill_n45_sensors12/optuna_unknown_count/`;
- `results/current/titahi_bay_gloaming_hill_n45_sensors12/stacked_reranker/`;
- `scripts/research_pipeline/nonlinear_refinement.py`;
- `scripts/research_pipeline/stacked_reranker.py`.

## Next-Phase Consolidated Outputs

The July 2026 consolidation adds four final-report-oriented evidence tables:

| Output | What it consolidates |
| --- | --- |
| `results/current/final_benchmark_scorecard.csv` | Fixed-baseline solver rows plus sensor-density-grid scorecard rows with explicit `dataset_role`, `measurement_mode`, and `evidence_class` |
| `results/current/regional_refinement_validation.csv` | All saved effective-network regional-refinement configurations across the three fixed datasets |
| `results/current/controlled_regional_refinement_validation.csv` | Same-harness controlled direct-vs-regional validation across all three fixed datasets |
| `results/current/validation_confidence_intervals.csv` | Bootstrap confidence intervals for fixed-baseline metrics and controlled regional deltas |
| `results/current/ambiguity_threshold_sweep.csv` | Controlled candidate-set threshold sweep at 0.95, 0.98, 0.995, and 0.999 |
| `results/current/ambiguity_threshold_policy.csv` | Explicit threshold policy screens for coverage and candidate-count limits |
| `results/current/sensor_placement_fairness_audit.csv` | Sensor-placement evidence-class and measurement-mode fairness audit |

The human-readable companions are the `.md` files with the same basenames. These outputs should be cited before older planning notes when making final-report claims.

## Best Current Solver Conclusions

The engineering metric visual summary reports the following best method rows by mean graph distance first:

| Dataset | Current best row | Mean graph distance | Pointer |
| --- | --- | ---: | --- |
| `n45_sensors8` | Ridge | 2.975 hops | `results/current/engineering_metric_visual_summary/engineering_metric_bundle.csv` |
| `n45_sensors12` | LASSO | 2.575 hops | `results/current/engineering_metric_visual_summary/engineering_metric_bundle.csv` |
| `n60_sensors12` | Ridge | 4.175 hops | `results/current/engineering_metric_visual_summary/engineering_metric_bundle.csv` |

This suggests Ridge is the most stable current research baseline across the harder fixed-network cases, while LASSO can be competitive on the easier `n45_sensors12` case. The conclusion should be phrased as a synthetic research baseline, not as a field-validated solver recommendation.

## OLS Instability Finding

The inverse diagnostics show that raw OLS can achieve near-zero residual while producing poor localisation:

| Dataset | Rank / unknowns | Raw median residual | Raw median graph error | Pointer |
| --- | ---: | ---: | ---: | --- |
| `n45_sensors8` | 8 / 45 | 7.81e-17 | 3.0 hops | `results/current/inverse_diagnostics_summary.md` |
| `n45_sensors12` | 12 / 45 | 4.61e-16 | 0.5 hops | `results/current/inverse_diagnostics_summary.md` |
| `n60_sensors12` | 12 / 60 | 2.86e-15 | 5.5 hops | `results/current/inverse_diagnostics_summary.md` |

This supports the rule that residual norm is a fit diagnostic, not the headline localisation metric.

## Sensor-Density Findings

The sensor-density scenario grid includes 16 scenarios across node counts 45, 60, 75, 100, and 150. Under current/reference NNLS rows, larger and harder networks generally show worse graph localisation under noisy measurements. The hardest current scenario-noisy NNLS row reported in the visual summary is `n150_sensors18`, with mean graph error 8.96 and Top-3 any-hit 0.08.

Use these tables for the detailed rows:

| Output | Use |
| --- | --- |
| `results/current/sensor_density_full_scenario_grid_v1/scenario_grid_manifest.csv` | Scenario-grid coverage and run status |
| `results/current/sensor_density_full_scenario_grid_v1_visual_summary/scenario_grid_metric_bundle.csv` | All loaded strategy-summary rows with scenario labels |
| `results/current/sensor_density_full_scenario_grid_v1_visual_summary/scenario_grid_scorecard.csv` | Current, best deployable, and best diagnostic/oracle rows |
| `results/current/sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/grid_engineering_metric_bundle.csv` | Engineering-metric normalised grid rows |
| `results/current/sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/grid_engineering_scorecard.csv` | Scenario-grid scorecard |

Cross-network trends should be reported as generated scenario-grid evidence, not as fixed-network controlled comparisons.

## Methodology Deep-Dive Findings

The completed sensor-density methodology deep dive uses all 16 grid cases for
parameter choice, identifiability, and synthetic candidate-set calibration,
with five representative cases for heavier robustness, local-linearity,
regional, and iterative-refinement analysis.

Headline results are:

- residual-minimising lambda selection is localisation-inferior to the
  retrospective best-graph lambda in 83.3% of 48 dataset/model comparisons;
- the maximum combined Gaussian-noise and leak-magnitude-proxy stress increases
  mean graph error by 3.58 hops relative to each dataset/model clean baseline;
- only 13.0% of scenario-noisy dataset/model groups have a tested candidate-set
  rule reaching 90% complete-support coverage, and successful operating points
  can require large inspection sets;
- accepted nonlinear hydraulic comparisons are available for 46.0% of the 250
  attempted local-linearity scenario/multiplier conditions; `n100_sensors20`
  has no accepted comparison and the `n150` cases have sparse convergence;
- the fully converged `n45_sensors12` and `n75_sensors15` controls have about
  4.2% median hydraulic-versus-linear residual mismatch at the 1x leak rate;
- semi-convergence-like candidate-budget behaviour appears in 70.0% of the 10
  tested dataset/leak-count refinement configurations.

These results support the inverse-problem narrative but remain synthetic. The
best-localisation lambda is an oracle benchmark, candidate-set calibration is
same-grid and descriptive, and the demand axis is a leak-magnitude proxy rather
than a hydraulic demand rerun.

### Positive And Negative Interpretation

| Area | Positive result | Negative result / caveat |
| --- | --- | --- |
| Parameter choice | All three regularised models show a measurable localisation opportunity relative to residual-min tuning. | The retrospective localisation optimum uses leak labels and cannot be presented as a deployable rule. |
| Robustness | NNLS and constrained/Ridge methods are strong clean baselines, and repeat uncertainty is now quantified. | At maximum combined stress, NNLS, Positive Ridge, and Ridge lose 4.68, 5.07, and 5.63 graph hops. |
| LASSO | Its graph-error delta is small or negative under severe stress. | Its clean baseline is already poor at 8.15 graph hops with about 1.6% Top-5 accuracy, so the apparent robustness is not useful absolute performance. |
| Candidate uncertainty | Coverage can now be compared directly with mean and p90 inspection burden. | Only 13.0% of valid noisy groups reach 90% complete-support coverage; successful operating points have high burden. |
| Local linearity | `n45_sensors12` and `n75_sensors15` converge fully and have 4.2% median mismatch at the 1x rate. | `n100_sensors20` has no accepted comparisons and the two `n150` cases have only 20% and 10% acceptance. |
| Structured refinement | Top-k, `regional_v2`, and `effective_network` improve mean graph error by 1.76, 0.72, and 0.64 hops respectively. | Improvements are configuration dependent and current methods are not formal graph-regularised inverse objectives. |
| Candidate-budget iteration | Semi-convergence-like behaviour and residual/localisation conflict are now measured. | No independently validated early-stopping rule has been selected. |

Use:

- `results/current/methodology_deep_dive_20260710/methodology_deep_dive_report.md`;
- `results/current/methodology_deep_dive_20260710/methodology_key_findings.csv`;
- `results/current/methodology_deep_dive_20260710/supervisor_methodology_readout.md`;
- `results/current/methodology_deep_dive_20260710/figures/FIGURE_GUIDE.md`.

## Sensor-Placement Findings

The stabilized sensor-placement outputs suggest that deployable generated placements can modestly improve some clean NNLS rows, but diagnostic/oracle rows can be much stronger because they are allowed to target known ambiguity structure.

The new fairness audit classifies 1360 placement rows:

- `deployable_generated`: 800 rows;
- `current_reference`: 240 rows;
- `diagnostic_oracle`: 160 rows;
- `diagnostic_ambiguity_targeted`: 160 rows.

It found no rows with node `0` included as a sensor. It also confirms that clean, scenario-noisy, and legacy synthetic-noise rows coexist in broader placement groups, so comparisons must keep `measurement_mode` and `evidence_class` in the grouping key.

For the `n60` stress test:

- current clean NNLS mean graph error: 1.84, Top-3 any-hit 0.48;
- best deployable clean NNLS row: `degree`, mean graph error 1.72, Top-3 any-hit 0.52;
- best diagnostic/oracle clean NNLS row: `ambiguity_family_cover`, mean graph error 0.26, Top-3 any-hit 1.00;
- current scenario-noisy NNLS mean graph error: 5.08, Top-3 any-hit 0.08.

Use `results/current/stabilized_sensor_placement_visual_summary/visual_metric_bundle.csv` and `results/current/stabilized_sensor_placement_visual_summary/deployable_diagnostic_scorecard.csv` for detailed rows.

Use `results/current/sensor_placement_fairness_audit.csv` for the final deployability and fairness classification.

## Robustness Findings

The robustness experiment for `n45_sensors12` suggests NNLS performs strongly under the clean baseline, while some positive-ridge settings fail under the tested perturbation grid. The best mean graph error row is `nnls` under `clean` noise 0.0 and demand perturbation 0.0 at 0.040 hops.

Use:

- `results/current/robustness/n45_sensors12/robustness_summary.csv`;
- `results/current/robustness/n45_sensors12/robustness_rows.csv`;
- `results/current/robustness/n45_sensors12/robustness_summary.md`.

The demand perturbation mode is a reduced model-mismatch stress test, not a full hydraulic demand uncertainty rerun.

The newer five-case deep-dive robustness matrix supersedes the single-case run
for broad methodology claims. It contains the complete planned 25/10 repeats,
all 10,560 rows, and empirical 5th-95th percentile repeat intervals. The older
single-case result remains useful as a historical fixed-case control.

## Ambiguity Findings

The current diagnostics suggest localisation errors are often structured by sensor distance and sensitivity-signature correlation. The `n60_sensors12` node-56 family is a useful case study: diagnostic/oracle placement can localise that family much better, but those rows are not deployable evidence.

The controlled ambiguity threshold sweep reports the expected inspection-burden tradeoff under the cumulative absolute score-mass policy:

| Threshold | Mean coverage rate | Mean candidate count |
| ---: | ---: | ---: |
| 0.950 | 0.493 | 15.56 |
| 0.980 | 0.533 | 18.76 |
| 0.995 | 0.587 | 22.08 |
| 0.999 | 0.591 | 24.60 |

Higher thresholds increased candidate-set size and modestly improved coverage on average, but the result is model- and dataset-dependent. No universal threshold should be claimed without supervisor/design approval.

The threshold-policy screen confirms this. Under the tested policy screens, only 4 dataset/model-specific thresholds qualify and no policy produces qualifying thresholds for every dataset/model pair. For example, `n45_sensors12` with Ridge qualifies at threshold 0.95 under a coverage >= 0.80 and mean candidate-count <= 15 policy, but this does not transfer globally.

Use:

- `inverse-model/metrics/ambiguity.py` for ambiguity-aware metric definitions;
- `results/current/ambiguity_threshold_sweep.csv`;
- `results/current/ambiguity_threshold_policy.csv`;
- `results/current/stabilized_sensor_placement_visual_summary/n60_node56_family_correlation_vs_error.png`;
- `results/current/stabilized_sensor_placement_visual_summary/n60_key_rows_topk_scorecard.png`;
- `results/current/inverse_diagnostics_summary.md`.

Ambiguity-aware results should be reported separately from strict forced-node Top-1 results.

## Regional-Refinement Finding

Regional and effective-network methods suggest a promising research direction: they can reduce the candidate search space and improve some same-sample graph errors. The all-dataset consolidation includes 340 saved regional configuration rows across the three fixed datasets. Of these, 160 rows lower mean graph error relative to the same direct baseline, while 180 are equal or worse by mean graph error. The selected top-3 regions do not always retain all true leak regions, so refinement can hide the true leak outside the selected region.

The stricter controlled harness rerun uses the same policy across all three fixed datasets: `scenario_noisy`, models `ridge`, `nnls`, and `positive_ridge`, methods `effective_network` and `regional_v2`, top-k values `3` and `5`, seed `42`, and all 25 test samples. In that controlled table, 22 of 36 rows improve mean graph error, 13 worsen, and 1 is unchanged.

The strongest controlled result is `n60_sensors12` with NNLS: both `effective_network` and `regional_v2` at top-k 3 reduce mean graph error by -3.48 hops, with bootstrap 95% intervals roughly [-4.7, -2.24]. In contrast, `n45_sensors12` positive ridge often worsens and reduces Top-k success, so regional refinement should remain configuration-dependent rather than universal.

Best regional rows by dataset/direct model are:

| Dataset | Direct model | Direct mean graph error | Best regional mean graph error | Mean regional candidate count | True-region retained rate |
| --- | --- | ---: | ---: | ---: | ---: |
| `n45_sensors8` | `nnls` | 1.42 | 1.14 | 20.00 | 0.60 |
| `n45_sensors8` | `ridge` | 2.94 | 2.36 | 11.44 | 0.52 |
| `n45_sensors12` | `nnls` | 0.90 | 0.70 | 18.92 | 0.88 |
| `n45_sensors12` | `ridge` | 1.76 | 0.76 | 11.04 | 0.80 |
| `n60_sensors12` | `nnls` | 5.06 | 1.58 | 22.16 | 0.48 |
| `n60_sensors12` | `ridge` | 5.60 | 4.28 | 15.96 | 0.24 |

Use:

- `results/current/regional_refinement_validation.csv`;
- `results/current/regional_refinement_validation.md`;
- `results/current/controlled_regional_refinement_validation.csv`;
- `results/current/controlled_regional_refinement_validation.md`;
- `results/current/validation_confidence_intervals.csv`;
- `results/current/regional_refinement_validation/n60_sensors12_smoke_max5/regional_refinement_summary.csv`;
- `results/current/regional_refinement_validation/n60_sensors12_smoke_max5/regional_refinement_rows.csv`;
- `docs/archive/REGIONAL_REFINEMENT_AUDIT.md`.

Regional refinement should only be claimed as successful for a specific dataset/model/measurement-mode/configuration when graph/geographic errors and percent-improved statistics support it. Residual improvement alone is insufficient.

## Tables To Cite In The Final Report

| Claim area | Primary CSV/JSON |
| --- | --- |
| Fixed-network solver comparison | `results/current/engineering_metric_visual_summary/engineering_metric_bundle.csv` |
| Per-case engineering metrics | `results/current/engineering_metric_visual_summary/engineering_metric_per_case.csv` |
| OLS instability | `results/current/*/inverse_diagnostics/ols_instability/ols_instability_summary.csv` where present |
| Sensor-density coverage | `results/current/sensor_density_full_scenario_grid_v1/scenario_grid_manifest.csv` |
| Sensor-density metrics | `results/current/sensor_density_full_scenario_grid_v1_visual_summary/scenario_grid_metric_bundle.csv` |
| Sensor placement | `results/current/stabilized_sensor_placement_visual_summary/visual_metric_bundle.csv` |
| Sensor placement fairness | `results/current/sensor_placement_fairness_audit.csv` |
| Robustness | `results/current/robustness/n45_sensors12/robustness_summary.csv` |
| Regional refinement | `results/current/regional_refinement_validation.csv` |
| Controlled regional validation | `results/current/controlled_regional_refinement_validation.csv` |
| Validation uncertainty | `results/current/validation_confidence_intervals.csv` |
| Ambiguity threshold policy | `results/current/ambiguity_threshold_sweep.csv` |
| Ambiguity policy screens | `results/current/ambiguity_threshold_policy.csv` |
| Final benchmark scorecard | `results/current/final_benchmark_scorecard.csv` |
| Baseline inventory | `results/current/baseline_manifest.json` |
| Phase 2 numerical stability | `results/next_phase/hydraulic_numerical_stability_v1/convergence_by_size.csv` |
| Phase 2 interventions | `results/next_phase/hydraulic_numerical_stability_v1/intervention_comparison.csv` |
| Phase 2 independent engine | `results/next_phase/hydraulic_numerical_stability_v1/epanet_diagnostic_comparison.csv` |
| Phase 2 all-size EPANET supplement | `results/next_phase/hydraulic_numerical_stability_v1/epanet_full_size_diagnostic_comparison.csv` |
| Phase 2 publication figures | `results/next_phase/phase2_publication_figures/` |
