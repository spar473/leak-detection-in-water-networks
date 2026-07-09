# Regional Refinement Validation

Dataset: `titahi_bay_gloaming_hill_n45_sensors8`.

This validation compares each requested refinement against the direct inverse prediction for the same sample, model, measurement mode, sensor placement, and leak count.

## Outputs

- `regional_refinement_rows.csv`: per-sample before/after rows.
- `regional_refinement_summary.csv`: grouped aggregate metrics.
- `improved_cases.csv`, `worsened_cases.csv`, `unchanged_cases.csv`: explicit status partitions.
- `worst_degradations.csv`, `best_improvements.csv`: sorted case lists.
- `analysis_config.json`: command/configuration and selected samples.
- `skipped_methods.json`: unsupported or unavailable requested items.

## Aggregate Result

- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`25`, mean_direct_graph_error=`1.42`, mean_refined_graph_error=`1.28`, mean_delta_graph_error=`-0.14`, percent_improved=`4`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`25`, mean_direct_graph_error=`1.42`, mean_refined_graph_error=`1.28`, mean_delta_graph_error=`-0.14`, percent_improved=`4`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`25`, mean_direct_graph_error=`1.42`, mean_refined_graph_error=`1.66`, mean_delta_graph_error=`0.24`, percent_improved=`4`, percent_worsened=`12`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`25`, mean_direct_graph_error=`1.42`, mean_refined_graph_error=`1.66`, mean_delta_graph_error=`0.24`, percent_improved=`4`, percent_worsened=`12`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`25`, mean_direct_graph_error=`3.16`, mean_refined_graph_error=`2.76`, mean_delta_graph_error=`-0.4`, percent_improved=`28`, percent_worsened=`12`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`25`, mean_direct_graph_error=`3.16`, mean_refined_graph_error=`2.88`, mean_delta_graph_error=`-0.28`, percent_improved=`24`, percent_worsened=`4`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`25`, mean_direct_graph_error=`3.16`, mean_refined_graph_error=`2.98`, mean_delta_graph_error=`-0.18`, percent_improved=`24`, percent_worsened=`12`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`25`, mean_direct_graph_error=`3.16`, mean_refined_graph_error=`3.46`, mean_delta_graph_error=`0.3`, percent_improved=`12`, percent_worsened=`24`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`25`, mean_direct_graph_error=`2.94`, mean_refined_graph_error=`2.52`, mean_delta_graph_error=`-0.42`, percent_improved=`28`, percent_worsened=`8`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`25`, mean_direct_graph_error=`2.94`, mean_refined_graph_error=`2.68`, mean_delta_graph_error=`-0.26`, percent_improved=`16`, percent_worsened=`4`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`25`, mean_direct_graph_error=`2.94`, mean_refined_graph_error=`2.9`, mean_delta_graph_error=`-0.04`, percent_improved=`8`, percent_worsened=`0`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`25`, mean_direct_graph_error=`2.94`, mean_refined_graph_error=`2.94`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`

## Case Status Counts

Improved: `39`; unchanged: `239`; worsened: `22`.
Worst degradation: sample `8`, model `nnls`, mode `scenario_noisy`, method `effective_network`, top_k `3`, delta graph error `6.5`.

## Skipped Items

No requested models, methods, or measurement modes were skipped.

## Interpretation rule

Regional refinement improves localisation when the refined graph/geographic errors decrease on the same measurement mode and the percent_improved plus mean/median deltas support the claim.

Regional refinement worsens localisation when candidate restriction removes the true area, when cluster aggregation points at the wrong region, or when a lower residual fit moves the reported node farther away.

This method should not be treated as validated improvement unless percent_improved and mean/median deltas support it.

Residual improvement alone is not sufficient.

Clean, scenario-noisy, and demand-perturbed rows must be interpreted separately.
