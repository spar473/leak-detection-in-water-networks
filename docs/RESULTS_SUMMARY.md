# Results Summary

## Status

The current repository is a research baseline for synthetic leak-localisation experiments. The results suggest useful solver, sensor-density, placement, ambiguity, and refinement patterns under these synthetic scenarios, but they are not field validated and should not be treated as operational deployment evidence.

## Headline Findings

- Regularised and constrained solvers are more useful than raw OLS for localisation.
- OLS can fit residuals almost exactly while localising poorly, especially when the sensitivity matrix is underdetermined and low-rank.
- Graph-distance, within-hop, geographic, Top-k, inspection-cost, and ambiguity-aware metrics are better headline metrics than residual norm or exact Top-1 alone.
- Sensor density and placement matter, but current deployable placement gains are modest compared with diagnostic/oracle upper bounds.
- Regional refinement suggests a promising direction, but it remains a validation target rather than a settled method.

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

## Sensor-Placement Findings

The stabilized sensor-placement outputs suggest that deployable generated placements can modestly improve some clean NNLS rows, but diagnostic/oracle rows can be much stronger because they are allowed to target known ambiguity structure.

For the `n60` stress test:

- current clean NNLS mean graph error: 1.84, Top-3 any-hit 0.48;
- best deployable clean NNLS row: `degree`, mean graph error 1.72, Top-3 any-hit 0.52;
- best diagnostic/oracle clean NNLS row: `ambiguity_family_cover`, mean graph error 0.26, Top-3 any-hit 1.00;
- current scenario-noisy NNLS mean graph error: 5.08, Top-3 any-hit 0.08.

Use `results/current/stabilized_sensor_placement_visual_summary/visual_metric_bundle.csv` and `results/current/stabilized_sensor_placement_visual_summary/deployable_diagnostic_scorecard.csv` for detailed rows.

## Robustness Findings

The robustness experiment for `n45_sensors12` suggests NNLS performs strongly under the clean baseline, while some positive-ridge settings fail under the tested perturbation grid. The best mean graph error row is `nnls` under `clean` noise 0.0 and demand perturbation 0.0 at 0.040 hops.

Use:

- `results/current/robustness/n45_sensors12/robustness_summary.csv`;
- `results/current/robustness/n45_sensors12/robustness_rows.csv`;
- `results/current/robustness/n45_sensors12/robustness_summary.md`.

The demand perturbation mode is a reduced model-mismatch stress test, not a full hydraulic demand uncertainty rerun.

## Ambiguity Findings

The current diagnostics suggest localisation errors are often structured by sensor distance and sensitivity-signature correlation. The `n60_sensors12` node-56 family is a useful case study: diagnostic/oracle placement can localise that family much better, but those rows are not deployable evidence.

Use:

- `inverse-model/metrics/ambiguity.py` for ambiguity-aware metric definitions;
- `results/current/stabilized_sensor_placement_visual_summary/n60_node56_family_correlation_vs_error.png`;
- `results/current/stabilized_sensor_placement_visual_summary/n60_key_rows_topk_scorecard.png`;
- `results/current/inverse_diagnostics_summary.md`.

Ambiguity-aware results should be reported separately from strict forced-node Top-1 results.

## Regional-Refinement Finding

Regional and effective-network methods suggest a promising research direction: they can reduce the candidate search space and improve some same-sample graph errors. The smoke validation on `n60_sensors12` includes both improved and worsened cases, so the fair conclusion is mixed but promising.

Use:

- `results/current/regional_refinement_validation/n60_sensors12_smoke_max5/regional_refinement_summary.csv`;
- `results/current/regional_refinement_validation/n60_sensors12_smoke_max5/regional_refinement_rows.csv`;
- `docs/REGIONAL_REFINEMENT_AUDIT.md`.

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
| Robustness | `results/current/robustness/n45_sensors12/robustness_summary.csv` |
| Regional refinement | `results/current/regional_refinement_validation/n60_sensors12_smoke_max5/regional_refinement_summary.csv` |
| Baseline inventory | `results/current/baseline_manifest.json` |
