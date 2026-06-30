# Expanded Sensor-Density Visual Summary

This folder summarizes the expanded node/sensor-density benchmark phase. Existing stabilized baselines are included only as labelled comparators; versioned expanded outputs remain separate from historical results.

## Headline Metrics

- Expanded source run(s): `none`.
- Expanded datasets included: `none`.
- Expanded raw rows containing node 0: `0`.
- Current stress row `n60_sensors12` clean NNLS: mean graph error `1.84`, top-3 any-hit `0.48`.
- Best deployable stress row: `degree` with `12` sensors, mean graph error `1.72`, top-3 any-hit `0.52`.
- Best diagnostic/oracle stress row: `ambiguity_family_cover` with mean graph error `0.26`. This is diagnostic evidence, not deployable evidence.

Residual norm is retained as a fit diagnostic only. Deployable rows are not ranked using diagnostic/oracle rows such as `ambiguity_family_cover`.

## Figures

- [node0_audit_historical_vs_expanded.png](node0_audit_historical_vs_expanded.png)
- [expanded_clean_nnls_placement_comparison.png](expanded_clean_nnls_placement_comparison.png)
- [cross_dataset_clean_nnls_graph_error_heatmap.png](cross_dataset_clean_nnls_graph_error_heatmap.png)
- [current_clean_vs_scenario_noisy_gap.png](current_clean_vs_scenario_noisy_gap.png)
- [residual_vs_graph_error_all_models.png](residual_vs_graph_error_all_models.png)
- [node56_family_correlation_vs_error.png](node56_family_correlation_vs_error.png)
- [key_rows_topk_scorecard.png](key_rows_topk_scorecard.png)

## Figure Guide

### `node0_audit_historical_vs_expanded.png`

Checks whether fixed source/reference node 0 appears in any raw placement rows. Historical stabilized-baseline context is shown separately from versioned expanded rows.

### `expanded_clean_nnls_placement_comparison.png`

Shows clean-measurement NNLS graph localisation error for the largest available stress dataset, separated by placement, sensor count, and evidence class.

### `cross_dataset_clean_nnls_graph_error_heatmap.png`

Compares current-reference and deployable-generated clean NNLS rows across datasets. Diagnostic/oracle rows are excluded from this deployment-facing heatmap.

### `current_clean_vs_scenario_noisy_gap.png`

Compares the current placement under clean, synthetic-noise, and scenario-noisy measurement modes where those rows exist. Clean alternative rows should not be mixed with noisy current rows without this label.

### `residual_vs_graph_error_all_models.png`

Shows that sensor-space residual and graph localisation can remain misaligned. This is a diagnostic plot, not a localisation ranking.

### `node56_family_correlation_vs_error.png`

Included when node 56 exists. It tracks whether node-56-family correlation changes with placement without claiming the ambiguity has disappeared. For generated graph sizes beyond the original n60 case, this is a fixed node-ID diagnostic unless the family is explicitly re-derived for that graph.

### `key_rows_topk_scorecard.png`

Compares top-k rates for current, best deployable, and best diagnostic/oracle rows on the largest available stress dataset.

## Tables

- `expanded_visual_metric_bundle.csv`: all strategy-summary rows with dataset labels.
- `deployable_diagnostic_scorecard.csv`: current, best deployable, and best diagnostic/oracle rows per dataset.
- `node0_audit.csv`: raw node-0 row counts by dataset/source run.
