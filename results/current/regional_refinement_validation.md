# Regional Refinement Validation

CSV: `results/current/regional_refinement_validation.csv`.

This table consolidates the existing effective-network regional-refinement outputs for all three fixed datasets. All rows use the saved `head_noisy_*` measurement columns and are labelled `scenario_noisy`.

- Config rows evaluated: `340`.
- Rows with lower mean graph error than direct baseline: `160`.
- Rows worsened or equal by mean graph error: `180`.
- Rows where the selected top-3 regions did not always retain all true leak regions: `332`.

## Best Regional Row Per Dataset And Direct Model

| dataset | direct_model | regional_model | mean_graph_error_direct | mean_graph_error_regional | top3_any_hit_direct | top3_any_hit_regional | mean_candidate_count_regional | true_node_retained_rate |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| n45_sensors12 | nnls | sensitivity_k10_sum_nnls_top_regions3 | 0.9 | 0.7 | 0.88 | 0.88 | 18.9 | 0.88 |
| n45_sensors12 | ridge | geographic_k12_sum_ridge_top_regions3 | 1.76 | 0.76 | 0.96 | 0.96 | 11 | 0.8 |
| n45_sensors8 | nnls | hybrid_k8_mean_nnls_top_regions3 | 1.42 | 1.14 | 0.72 | 0.8 | 20 | 0.6 |
| n45_sensors8 | ridge | sensor_voronoi_k12_sum_ridge_top_regions3 | 2.94 | 2.36 | 0.88 | 0.84 | 11.4 | 0.52 |
| n60_sensors12 | nnls | geographic_k8_mean_nnls_top_regions3 | 5.06 | 1.58 | 0.08 | 0.72 | 22.2 | 0.48 |
| n60_sensors12 | ridge | geographic_k12_sum_ridge_top_regions3 | 5.6 | 4.28 | 0.56 | 0.6 | 16 | 0.24 |

## Interpretation

Regional refinement is promising but not universal. Some configurations reduce graph error and candidate count, while others fail because the true region is ranked outside the selected region set or the local solve picks the wrong node inside a plausible region.
