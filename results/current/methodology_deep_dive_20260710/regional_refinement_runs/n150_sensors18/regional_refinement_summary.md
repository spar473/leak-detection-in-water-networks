# Regional Refinement Validation

Dataset: `titahi_bay_gloaming_hill_n150_sensors18`.

This validation compares each requested refinement against the direct inverse prediction for the same sample, model, measurement mode, sensor placement, and leak count.

## Outputs

- `regional_refinement_rows.csv`: per-sample before/after rows.
- `regional_refinement_summary.csv`: grouped aggregate metrics.
- `improved_cases.csv`, `worsened_cases.csv`, `unchanged_cases.csv`: explicit status partitions.
- `worst_degradations.csv`, `best_improvements.csv`: sorted case lists.
- `analysis_config.json`: command/configuration and selected samples.
- `skipped_methods.json`: unsupported or unavailable requested items.

## Aggregate Result

- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`10`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`5.25`, mean_delta_graph_error=`-2.5`, percent_improved=`60`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`10`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`5.7`, mean_delta_graph_error=`-2.05`, percent_improved=`50`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`10`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`5.7`, mean_delta_graph_error=`-2.05`, percent_improved=`50`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`6.05`, mean_delta_graph_error=`-1.7`, percent_improved=`60`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`6.05`, mean_delta_graph_error=`-1.7`, percent_improved=`60`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`5`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`7.35`, mean_delta_graph_error=`-0.4`, percent_improved=`60`, percent_worsened=`30`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`3`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`7.5`, mean_delta_graph_error=`-0.25`, percent_improved=`60`, percent_worsened=`30`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`ambiguity_family`, top_k=`3`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`7.75`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`ambiguity_family`, top_k=`5`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`7.75`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`ambiguity_family`, top_k=`10`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`7.75`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`7.8`, mean_delta_graph_error=`0.05`, percent_improved=`60`, percent_worsened=`30`
- model=`nnls`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`10`, mean_direct_graph_error=`7.75`, mean_refined_graph_error=`7.8`, mean_delta_graph_error=`0.05`, percent_improved=`60`, percent_worsened=`30`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`10`, samples=`10`, mean_direct_graph_error=`11.9`, mean_refined_graph_error=`5.05`, mean_delta_graph_error=`-6.85`, percent_improved=`90`, percent_worsened=`10`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`5`, samples=`10`, mean_direct_graph_error=`11.9`, mean_refined_graph_error=`5.1`, mean_delta_graph_error=`-6.8`, percent_improved=`80`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`5`, samples=`10`, mean_direct_graph_error=`11.9`, mean_refined_graph_error=`5.8`, mean_delta_graph_error=`-6.1`, percent_improved=`90`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`5`, samples=`10`, mean_direct_graph_error=`11.9`, mean_refined_graph_error=`6.5`, mean_delta_graph_error=`-5.4`, percent_improved=`70`, percent_worsened=`20`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`topk`, top_k=`3`, samples=`10`, mean_direct_graph_error=`11.9`, mean_refined_graph_error=`7.1`, mean_delta_graph_error=`-4.8`, percent_improved=`70`, percent_worsened=`30`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`effective_network`, top_k=`3`, samples=`10`, mean_direct_graph_error=`11.9`, mean_refined_graph_error=`7.15`, mean_delta_graph_error=`-4.75`, percent_improved=`70`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`10`, samples=`10`, mean_direct_graph_error=`11.9`, mean_refined_graph_error=`7.3`, mean_delta_graph_error=`-4.6`, percent_improved=`60`, percent_worsened=`20`
- model=`positive_ridge`, measurement_mode=`scenario_noisy`, refinement_method=`regional_v2`, top_k=`3`, samples=`10`, mean_direct_graph_error=`11.9`, mean_refined_graph_error=`8.15`, mean_delta_graph_error=`-3.75`, percent_improved=`60`, percent_worsened=`0`

## Case Status Counts

Improved: `160`; unchanged: `147`; worsened: `53`.
Worst degradation: sample `11`, model `ridge`, mode `scenario_noisy`, method `regional_v2`, top_k `3`, delta graph error `15.5`.

## Skipped Items

No requested models, methods, or measurement modes were skipped.

## Interpretation rule

Regional refinement improves localisation when the refined graph/geographic errors decrease on the same measurement mode and the percent_improved plus mean/median deltas support the claim.

Regional refinement worsens localisation when candidate restriction removes the true area, when cluster aggregation points at the wrong region, or when a lower residual fit moves the reported node farther away.

This method should not be treated as validated improvement unless percent_improved and mean/median deltas support it.

Residual improvement alone is not sufficient.

Clean, scenario-noisy, and demand-perturbed rows must be interpreted separately.
