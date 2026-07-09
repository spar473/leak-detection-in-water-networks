# Controlled Regional Refinement Validation

CSV: `results/current/controlled_regional_refinement_validation.csv`.

This table is a stricter validation layer than the broad effective-network consolidation. It uses one harness and one policy across the three fixed datasets: `scenario_noisy`, models `ridge`, `nnls`, `positive_ridge`, methods `effective_network` and `regional_v2`, top-k values `3` and `5`, seed `42`, and all 25 test samples.

- Rows: `36`.
- Mean graph-error delta improved: `22` rows.
- Mean graph-error delta worsened: `13` rows.
- Mean graph-error delta unchanged: `1` rows.

Negative delta means the refined prediction has lower mean graph error than the direct baseline.

## Best Row Per Dataset And Model

| dataset | model | refinement_method | top_k | mean_delta_graph_error | mean_delta_graph_error_ci_low | mean_delta_graph_error_ci_high | top3_delta | top5_delta | mean_delta_inspection_count |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| n45_sensors12 | nnls | effective_network | 5 | -0.12 | -0.38 | 0.04 | 0 | 0 | -6.36 |
| n45_sensors12 | positive_ridge | regional_v2 | 5 | 0.1 | -0.46 | 0.7 | -0.32 | -0.52 | 5.68 |
| n45_sensors12 | ridge | effective_network | 3 | -0.3 | -0.98 | 0.26 | -0.04 | -0.2 | 6.24 |
| n45_sensors8 | nnls | effective_network | 5 | -0.14 | -0.42 | 0 | 0 | 0.04 | -5.52 |
| n45_sensors8 | positive_ridge | regional_v2 | 3 | -0.4 | -0.9 | 0.0805 | 0 | 0.04 | -3.56 |
| n45_sensors8 | ridge | effective_network | 3 | -0.42 | -0.88 | -0.04 | 0.04 | -0.08 | -6.72 |
| n60_sensors12 | nnls | effective_network | 3 | -3.48 | -4.7 | -2.26 | 0.12 | 0.12 | -19.7 |
| n60_sensors12 | positive_ridge | regional_v2 | 5 | -1.1 | -2.68 | 0.3 | 0 | 0 | -3.6 |
| n60_sensors12 | ridge | regional_v2 | 3 | -0.52 | -1.78 | 0.9 | -0.08 | -0.08 | -9.36 |

## Interpretation

The controlled run supports a mixed claim. Regional refinement is strongly helpful for `n60_sensors12` with NNLS, but it is not uniformly beneficial across models, datasets, and top-k choices. The final report should present regional refinement as promising and configuration-dependent.
