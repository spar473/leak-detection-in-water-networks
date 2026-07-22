# Sensor-Density Full Scenario Grid Visual Summary

This folder summarizes a full scenario grid where each node/sensor-count pair has its own generated network, scenario, current/reference sensor set, and sensor-placement analysis outputs.

## Headline Metrics

- Source run: `sensor_density_full_scenario_grid_v1`.
- Scenario datasets included: `16`.
- Node counts included: `45, 60, 75, 100, 150`.
- Raw rows containing node 0: `0`.
- Best deployable clean NNLS row: `n45_sensors12` `spread` with mean graph error `0.00` and top-3 any-hit `1.00`.
- Largest current scenario-noisy NNLS error: `n150_sensors18` with mean graph error `8.96` and top-3 any-hit `0.08`.
- Diagnostic/oracle rows are included in tables but are not deployable evidence.

Residual norm is retained as a fit diagnostic only; it is not used as the localisation success metric.

## Figures

- [node0_audit_by_scenario.png](node0_audit_by_scenario.png)
- [current_clean_nnls_graph_error_heatmap.png](current_clean_nnls_graph_error_heatmap.png)
- [current_scenario_noisy_nnls_graph_error_heatmap.png](current_scenario_noisy_nnls_graph_error_heatmap.png)
- [best_deployable_clean_nnls_graph_error_heatmap.png](best_deployable_clean_nnls_graph_error_heatmap.png)
- [deployable_gain_vs_current_heatmap.png](deployable_gain_vs_current_heatmap.png)
- [current_scenario_noisy_top3_any_hit_heatmap.png](current_scenario_noisy_top3_any_hit_heatmap.png)
- [sensor_density_error_lines_by_node.png](sensor_density_error_lines_by_node.png)
- [residual_vs_graph_error_all_scenarios.png](residual_vs_graph_error_all_scenarios.png)

## Figure Guide

### `node0_audit_by_scenario.png`

Audits whether node 0, the fixed source/reference node, appears in raw placement rows for each generated scenario.

### `current_clean_nnls_graph_error_heatmap.png`

Shows current/reference clean NNLS mean graph localisation error by node count and scenario sensor count.

### `current_scenario_noisy_nnls_graph_error_heatmap.png`

Shows current/reference NNLS mean graph localisation error under the scenario's noisy measurements. This is available for every generated scenario because every sensor count has its own scenario folder.

### `best_deployable_clean_nnls_graph_error_heatmap.png`

Shows the best deployable-generated clean NNLS row per scenario. Diagnostic/oracle rows are excluded.

### `deployable_gain_vs_current_heatmap.png`

Shows current clean NNLS error minus best deployable clean NNLS error. Positive values mean the deployable placement improved mean graph error.

### `current_scenario_noisy_top3_any_hit_heatmap.png`

Shows top-3 any-hit rates for the current/reference row under each scenario's noisy measurements.

### `sensor_density_error_lines_by_node.png`

Plots how current clean, current noisy, and best deployable clean mean graph error change as sensor count increases within each node-count family.

### `residual_vs_graph_error_all_scenarios.png`

Checks whether residual fit and graph localisation agree across all clean rows and solver families. This is diagnostic only.

## Tables

- `scenario_grid_metric_bundle.csv`: all strategy-summary rows with scenario labels.
- `scenario_grid_scorecard.csv`: current, best deployable, and best diagnostic/oracle rows per scenario.
- `node0_audit.csv`: raw node-0 row counts by scenario.
