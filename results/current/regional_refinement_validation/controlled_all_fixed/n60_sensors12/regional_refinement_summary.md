# Regional Refinement Validation

Dataset: `titahi_bay_gloaming_hill_n60_sensors12`.

This validation compares each requested refinement against the direct inverse prediction for the same sample, model, measurement mode, sensor placement, and leak count.

## Outputs

- `regional_refinement_rows.csv`: per-sample before/after rows.
- `regional_refinement_summary.csv`: grouped aggregate metrics.
- `improved_cases.csv`, `worsened_cases.csv`, `unchanged_cases.csv`: explicit status partitions.
- `worst_degradations.csv`, `best_improvements.csv`: sorted case lists.
- `analysis_config.json`: command/configuration and selected samples.
- `skipped_methods.json`: unsupported or unavailable requested items.

## Aggregate Result

- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`25`, mean_direct_graph_error=`5.06`, mean_refined_graph_error=`1.58`, mean_delta_graph_error=`-3.48`, percent_improved=`76`, percent_worsened=`12`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`25`, mean_direct_graph_error=`5.06`, mean_refined_graph_error=`1.58`, mean_delta_graph_error=`-3.48`, percent_improved=`76`, percent_worsened=`12`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`25`, mean_direct_graph_error=`5.06`, mean_refined_graph_error=`2.32`, mean_delta_graph_error=`-2.74`, percent_improved=`68`, percent_worsened=`16`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`25`, mean_direct_graph_error=`5.06`, mean_refined_graph_error=`2.32`, mean_delta_graph_error=`-2.74`, percent_improved=`68`, percent_worsened=`16`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`25`, mean_direct_graph_error=`5.62`, mean_refined_graph_error=`4.52`, mean_delta_graph_error=`-1.1`, percent_improved=`44`, percent_worsened=`44`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`25`, mean_direct_graph_error=`5.62`, mean_refined_graph_error=`4.52`, mean_delta_graph_error=`-1.1`, percent_improved=`36`, percent_worsened=`36`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`25`, mean_direct_graph_error=`5.62`, mean_refined_graph_error=`5.36`, mean_delta_graph_error=`-0.26`, percent_improved=`40`, percent_worsened=`44`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`25`, mean_direct_graph_error=`5.62`, mean_refined_graph_error=`5.52`, mean_delta_graph_error=`-0.1`, percent_improved=`24`, percent_worsened=`44`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`25`, mean_direct_graph_error=`5.64`, mean_refined_graph_error=`5.12`, mean_delta_graph_error=`-0.52`, percent_improved=`40`, percent_worsened=`28`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`25`, mean_direct_graph_error=`5.64`, mean_refined_graph_error=`5.44`, mean_delta_graph_error=`-0.2`, percent_improved=`44`, percent_worsened=`32`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`25`, mean_direct_graph_error=`5.64`, mean_refined_graph_error=`6.22`, mean_delta_graph_error=`0.58`, percent_improved=`20`, percent_worsened=`36`
- model=`ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`25`, mean_direct_graph_error=`5.64`, mean_refined_graph_error=`6.44`, mean_delta_graph_error=`0.8`, percent_improved=`32`, percent_worsened=`48`

## Case Status Counts

Improved: `142`; unchanged: `66`; worsened: `92`.
Worst degradation: sample `5`, model `ridge`, mode `scenario_noisy`, method `effective_network`, top_k `3`, delta graph error `10.5`.

## Skipped Items

No requested models, methods, or measurement modes were skipped.

## Interpretation rule

Regional refinement improves localisation when the refined graph/geographic errors decrease on the same measurement mode and the percent_improved plus mean/median deltas support the claim.

Regional refinement worsens localisation when candidate restriction removes the true area, when cluster aggregation points at the wrong region, or when a lower residual fit moves the reported node farther away.

This method should not be treated as validated improvement unless percent_improved and mean/median deltas support it.

Residual improvement alone is not sufficient.

Clean, scenario-noisy, and demand-perturbed rows must be interpreted separately.
