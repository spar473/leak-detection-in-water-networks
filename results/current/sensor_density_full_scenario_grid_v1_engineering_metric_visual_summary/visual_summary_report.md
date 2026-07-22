# Sensor-Density Grid Engineering Metric Visual Summary

This folder gives the new engineering-metric visual treatment to every generated scenario in `sensor_density_full_scenario_grid_v1`.

The grid diagnostics do not currently contain geographic-distance or inspection-count metrics, so these figures focus on graph localisation error, Top-k any-hit success, sensor density, residual diagnostics, and prediction sparsity.

## Quick Read

- Scenarios included: `16`.
- Node counts: `45, 60, 75, 100, 150`.
- Sensor counts: `6, 8, 10, 12, 15, 16, 18, 20, 25, 30, 36`.
- Best current/reference scenario by graph error: `n45_sensors12` at `0.00` hops.
- Hardest current/reference scenario by graph error: `n150_sensors18` at `3.98` hops.

## Figures

- `grid_current_engineering_metric_scorecard.png`: Primary all-scenario heatmap for graph error, Top-3, Top-5, and noisy graph error.
- `topk_any_hit_curves_by_node_count.png`: Top-1/Top-3/Top-5 success curves as sensor count increases.
- `sensor_density_tradeoff_scatter.png`: Sensor-density tradeoff; bubble size is Top-5 and color is Top-3.
- `noise_delta_graph_error_heatmap.png`: How scenario noise changes graph error relative to clean measurements.
- `deployable_delta_graph_error_heatmap.png`: Best deployable placement delta versus current placement.
- `best_row_type_by_scenario.png`: Whether current, deployable, or diagnostic/oracle rows have lowest graph error.
- `current_clean_model_comparison_by_node_count.png`: Current clean model comparison across node counts.
- `grid_residual_vs_graph_error_warning.png`: Residual fit versus localisation error across all grid rows.
- `prediction_sparsity_vs_graph_error.png`: Prediction spread versus localisation error.

## Tables

- `grid_engineering_metric_bundle.csv`: all loaded strategy rows with normalized metric names.
- `grid_engineering_scorecard.csv`: current, best deployable, and best diagnostic/oracle row per scenario.
