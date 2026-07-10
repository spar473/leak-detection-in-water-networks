# Regional Refinement Validation

Dataset: `titahi_bay_gloaming_hill_n100_sensors20`.

This validation compares each requested refinement against the direct inverse prediction for the same sample, model, measurement mode, sensor placement, and leak count.

## Outputs

- `regional_refinement_rows.csv`: per-sample before/after rows.
- `regional_refinement_summary.csv`: grouped aggregate metrics.
- `improved_cases.csv`, `worsened_cases.csv`, `unchanged_cases.csv`: explicit status partitions.
- `worst_degradations.csv`, `best_improvements.csv`: sorted case lists.
- `analysis_config.json`: command/configuration and selected samples.
- `skipped_methods.json`: unsupported or unavailable requested items.

## Aggregate Result

- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`1.45`, mean_delta_graph_error=`-1.6`, percent_improved=`70`, percent_worsened=`10`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`1.45`, mean_delta_graph_error=`-1.6`, percent_improved=`70`, percent_worsened=`10`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`1.55`, mean_delta_graph_error=`-1.5`, percent_improved=`60`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`1.55`, mean_delta_graph_error=`-1.5`, percent_improved=`60`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`10`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`2`, mean_delta_graph_error=`-1.05`, percent_improved=`60`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`5`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`2.05`, mean_delta_graph_error=`-1`, percent_improved=`50`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`3`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`2.6`, mean_delta_graph_error=`-0.45`, percent_improved=`20`, percent_worsened=`10`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`ambiguity_family`, top_k=`3`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`3.05`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`ambiguity_family`, top_k=`5`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`3.05`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`ambiguity_family`, top_k=`10`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`3.05`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`10`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`3.05`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`10`, samples=`10`, mean_direct_graph_error=`3.05`, mean_refined_graph_error=`3.05`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`10`, samples=`10`, mean_direct_graph_error=`4.05`, mean_refined_graph_error=`2.6`, mean_delta_graph_error=`-1.45`, percent_improved=`70`, percent_worsened=`10`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`5`, samples=`10`, mean_direct_graph_error=`4.05`, mean_refined_graph_error=`2.75`, mean_delta_graph_error=`-1.3`, percent_improved=`60`, percent_worsened=`10`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`10`, mean_direct_graph_error=`4.05`, mean_refined_graph_error=`2.8`, mean_delta_graph_error=`-1.25`, percent_improved=`60`, percent_worsened=`10`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`10`, mean_direct_graph_error=`4.05`, mean_refined_graph_error=`2.9`, mean_delta_graph_error=`-1.15`, percent_improved=`60`, percent_worsened=`20`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`3`, samples=`10`, mean_direct_graph_error=`4.05`, mean_refined_graph_error=`3.1`, mean_delta_graph_error=`-0.95`, percent_improved=`50`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`ambiguity_family`, top_k=`3`, samples=`10`, mean_direct_graph_error=`4.05`, mean_refined_graph_error=`4.05`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`ambiguity_family`, top_k=`5`, samples=`10`, mean_direct_graph_error=`4.05`, mean_refined_graph_error=`4.05`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`ambiguity_family`, top_k=`10`, samples=`10`, mean_direct_graph_error=`4.05`, mean_refined_graph_error=`4.05`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`

## Case Status Counts

Improved: `118`; unchanged: `204`; worsened: `38`.
Worst degradation: sample `2`, model `ridge`, mode `scenario_noisy`, method `effective_network`, top_k `5`, delta graph error `6.5`.

## Skipped Items

No requested models, methods, or measurement modes were skipped.

## Interpretation rule

Regional refinement improves localisation when the refined graph/geographic errors decrease on the same measurement mode and the percent_improved plus mean/median deltas support the claim.

Regional refinement worsens localisation when candidate restriction removes the true area, when cluster aggregation points at the wrong region, or when a lower residual fit moves the reported node farther away.

This method should not be treated as validated improvement unless percent_improved and mean/median deltas support it.

Residual improvement alone is not sufficient.

Clean, scenario-noisy, and demand-perturbed rows must be interpreted separately.
