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
- Plot outputs: `before_after_graph_error.png`, `improvement_distribution.png`.

## Aggregate Result

- model=`nnls`, measurement_mode=`clean`, refinement_method=`effective_network`, top_k=`3`, samples=`5`, mean_direct_graph_error=`1`, mean_refined_graph_error=`0.4`, mean_delta_graph_error=`-0.6`, percent_improved=`60`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`clean`, refinement_method=`regional_v2`, top_k=`3`, samples=`5`, mean_direct_graph_error=`1`, mean_refined_graph_error=`0.4`, mean_delta_graph_error=`-0.6`, percent_improved=`60`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`clean`, refinement_method=`effective_network`, top_k=`5`, samples=`5`, mean_direct_graph_error=`1`, mean_refined_graph_error=`1`, mean_delta_graph_error=`0`, percent_improved=`20`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`clean`, refinement_method=`effective_network`, top_k=`10`, samples=`5`, mean_direct_graph_error=`1`, mean_refined_graph_error=`1`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`clean`, refinement_method=`regional_v2`, top_k=`5`, samples=`5`, mean_direct_graph_error=`1`, mean_refined_graph_error=`1`, mean_delta_graph_error=`0`, percent_improved=`20`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`clean`, refinement_method=`regional_v2`, top_k=`10`, samples=`5`, mean_direct_graph_error=`1`, mean_refined_graph_error=`1`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`clean`, refinement_method=`topk`, top_k=`3`, samples=`5`, mean_direct_graph_error=`1`, mean_refined_graph_error=`1`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`nnls`, measurement_mode=`clean`, refinement_method=`topk`, top_k=`5`, samples=`5`, mean_direct_graph_error=`1`, mean_refined_graph_error=`1.3`, mean_delta_graph_error=`0.3`, percent_improved=`0`, percent_worsened=`20`
- model=`nnls`, measurement_mode=`clean`, refinement_method=`topk`, top_k=`10`, samples=`5`, mean_direct_graph_error=`1`, mean_refined_graph_error=`1.3`, mean_delta_graph_error=`0.3`, percent_improved=`0`, percent_worsened=`20`
- model=`positive_ridge`, measurement_mode=`clean`, refinement_method=`topk`, top_k=`10`, samples=`5`, mean_direct_graph_error=`2.5`, mean_refined_graph_error=`0`, mean_delta_graph_error=`-2.5`, percent_improved=`80`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`clean`, refinement_method=`topk`, top_k=`5`, samples=`5`, mean_direct_graph_error=`2.5`, mean_refined_graph_error=`0.9`, mean_delta_graph_error=`-1.6`, percent_improved=`60`, percent_worsened=`20`
- model=`positive_ridge`, measurement_mode=`clean`, refinement_method=`topk`, top_k=`3`, samples=`5`, mean_direct_graph_error=`2.5`, mean_refined_graph_error=`1.1`, mean_delta_graph_error=`-1.4`, percent_improved=`60`, percent_worsened=`20`
- model=`positive_ridge`, measurement_mode=`clean`, refinement_method=`effective_network`, top_k=`10`, samples=`5`, mean_direct_graph_error=`2.5`, mean_refined_graph_error=`2.5`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`clean`, refinement_method=`regional_v2`, top_k=`10`, samples=`5`, mean_direct_graph_error=`2.5`, mean_refined_graph_error=`2.5`, mean_delta_graph_error=`0`, percent_improved=`0`, percent_worsened=`0`
- model=`positive_ridge`, measurement_mode=`clean`, refinement_method=`effective_network`, top_k=`3`, samples=`5`, mean_direct_graph_error=`2.5`, mean_refined_graph_error=`3.2`, mean_delta_graph_error=`0.7`, percent_improved=`40`, percent_worsened=`20`
- model=`positive_ridge`, measurement_mode=`clean`, refinement_method=`regional_v2`, top_k=`3`, samples=`5`, mean_direct_graph_error=`2.5`, mean_refined_graph_error=`3.5`, mean_delta_graph_error=`1`, percent_improved=`40`, percent_worsened=`20`
- model=`positive_ridge`, measurement_mode=`clean`, refinement_method=`effective_network`, top_k=`5`, samples=`5`, mean_direct_graph_error=`2.5`, mean_refined_graph_error=`5.6`, mean_delta_graph_error=`3.1`, percent_improved=`0`, percent_worsened=`60`
- model=`positive_ridge`, measurement_mode=`clean`, refinement_method=`regional_v2`, top_k=`5`, samples=`5`, mean_direct_graph_error=`2.5`, mean_refined_graph_error=`5.6`, mean_delta_graph_error=`3.1`, percent_improved=`0`, percent_worsened=`60`
- model=`ridge`, measurement_mode=`clean`, refinement_method=`topk`, top_k=`10`, samples=`5`, mean_direct_graph_error=`2.1`, mean_refined_graph_error=`0.1`, mean_delta_graph_error=`-2`, percent_improved=`80`, percent_worsened=`0`
- model=`ridge`, measurement_mode=`clean`, refinement_method=`topk`, top_k=`5`, samples=`5`, mean_direct_graph_error=`2.1`, mean_refined_graph_error=`1`, mean_delta_graph_error=`-1.1`, percent_improved=`60`, percent_worsened=`20`

## Case Status Counts

Improved: `81`; unchanged: `136`; worsened: `53`.
Worst degradation: sample `14`, model `positive_ridge`, mode `clean`, method `regional_v2`, top_k `5`, delta graph error `8`.

## Skipped Items

No requested models, methods, or measurement modes were skipped.

## Interpretation rule

Regional refinement improves localisation when the refined graph/geographic errors decrease on the same measurement mode and the percent_improved plus mean/median deltas support the claim.

Regional refinement worsens localisation when candidate restriction removes the true area, when cluster aggregation points at the wrong region, or when a lower residual fit moves the reported node farther away.

This method should not be treated as validated improvement unless percent_improved and mean/median deltas support it.

Residual improvement alone is not sufficient.

Clean, scenario-noisy, and demand-perturbed rows must be interpreted separately.
