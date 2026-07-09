# Regional Refinement Validation

Dataset: `titahi_bay_gloaming_hill_n45_sensors12`.

This validation compares each requested refinement against the direct inverse prediction for the same sample, model, measurement mode, sensor placement, and leak count.

## Outputs

- `regional_refinement_rows.csv`: per-sample before/after rows.
- `regional_refinement_summary.csv`: grouped aggregate metrics.
- `improved_cases.csv`, `worsened_cases.csv`, `unchanged_cases.csv`: explicit status partitions.
- `worst_degradations.csv`, `best_improvements.csv`: sorted case lists.
- `analysis_config.json`: command/configuration and selected samples.
- `skipped_methods.json`: unsupported or unavailable requested items.

## Aggregate Result

- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`25`, mean_direct_graph_error=`0.9`, mean_refined_graph_error=`0.78`, mean_delta_graph_error=`-0.12`, percent_improved=`8`, percent_worsened=`4`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`25`, mean_direct_graph_error=`0.9`, mean_refined_graph_error=`0.78`, mean_delta_graph_error=`-0.12`, percent_improved=`8`, percent_worsened=`4`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`25`, mean_direct_graph_error=`0.9`, mean_refined_graph_error=`0.92`, mean_delta_graph_error=`0.02`, percent_improved=`8`, percent_worsened=`16`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`25`, mean_direct_graph_error=`0.9`, mean_refined_graph_error=`0.92`, mean_delta_graph_error=`0.02`, percent_improved=`8`, percent_worsened=`16`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`25`, mean_direct_graph_error=`1.54`, mean_refined_graph_error=`1.64`, mean_delta_graph_error=`0.1`, percent_improved=`24`, percent_worsened=`48`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`25`, mean_direct_graph_error=`1.54`, mean_refined_graph_error=`1.74`, mean_delta_graph_error=`0.2`, percent_improved=`28`, percent_worsened=`44`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`25`, mean_direct_graph_error=`1.54`, mean_refined_graph_error=`2.02`, mean_delta_graph_error=`0.48`, percent_improved=`20`, percent_worsened=`44`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`25`, mean_direct_graph_error=`1.54`, mean_refined_graph_error=`2.32`, mean_delta_graph_error=`0.78`, percent_improved=`28`, percent_worsened=`52`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`25`, mean_direct_graph_error=`1.72`, mean_refined_graph_error=`1.42`, mean_delta_graph_error=`-0.3`, percent_improved=`20`, percent_worsened=`24`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`25`, mean_direct_graph_error=`1.72`, mean_refined_graph_error=`1.62`, mean_delta_graph_error=`-0.1`, percent_improved=`20`, percent_worsened=`24`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`25`, mean_direct_graph_error=`1.72`, mean_refined_graph_error=`1.86`, mean_delta_graph_error=`0.14`, percent_improved=`12`, percent_worsened=`20`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`25`, mean_direct_graph_error=`1.72`, mean_refined_graph_error=`1.9`, mean_delta_graph_error=`0.18`, percent_improved=`8`, percent_worsened=`24`

## Case Status Counts

Improved: `48`; unchanged: `172`; worsened: `80`.
Worst degradation: sample `8`, model `positive_ridge`, mode `scenario_noisy`, method `regional_v2`, top_k `3`, delta graph error `7`.

## Skipped Items

No requested models, methods, or measurement modes were skipped.

## Interpretation rule

Regional refinement improves localisation when the refined graph/geographic errors decrease on the same measurement mode and the percent_improved plus mean/median deltas support the claim.

Regional refinement worsens localisation when candidate restriction removes the true area, when cluster aggregation points at the wrong region, or when a lower residual fit moves the reported node farther away.

This method should not be treated as validated improvement unless percent_improved and mean/median deltas support it.

Residual improvement alone is not sufficient.

Clean, scenario-noisy, and demand-perturbed rows must be interpreted separately.
