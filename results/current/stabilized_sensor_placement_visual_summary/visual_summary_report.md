# Stabilized Sensor-Placement Visual Summary

This folder is a presentation layer over the stabilized sensor-placement sweep outputs. It separates deployable rows from diagnostic/oracle rows and keeps residual norm as a fit diagnostic rather than a localisation metric.

## Headline Metrics

- Stabilized raw rows containing node 0 across all datasets: `0`.
- n60 current clean NNLS: mean graph error `1.84`, top-3 any-hit `0.48`.
- n60 best deployable clean NNLS: `degree`, mean graph error `1.72`, top-3 any-hit `0.52`.
- n60 best diagnostic/oracle clean NNLS: `ambiguity_family_cover`, mean graph error `0.26`, top-3 any-hit `1.00`. This is not deployable evidence.
- n60 current scenario-noisy NNLS: mean graph error `5.08`, top-3 any-hit `0.08`.

## Figures

- [node0_audit_historical_vs_stabilized.png](node0_audit_historical_vs_stabilized.png)
- [n60_clean_nnls_placement_comparison.png](n60_clean_nnls_placement_comparison.png)
- [cross_dataset_clean_nnls_graph_error_heatmap.png](cross_dataset_clean_nnls_graph_error_heatmap.png)
- [current_clean_vs_scenario_noisy_gap.png](current_clean_vs_scenario_noisy_gap.png)
- [n60_residual_vs_graph_error_all_models.png](n60_residual_vs_graph_error_all_models.png)
- [n60_node56_family_correlation_vs_error.png](n60_node56_family_correlation_vs_error.png)
- [n60_key_rows_topk_scorecard.png](n60_key_rows_topk_scorecard.png)

## Figure Guide

### `node0_audit_historical_vs_stabilized.png`

This grouped bar chart checks the fixed source/reference node policy. The red historical bars count raw sensor-sweep rows whose `sensor_nodes` include node 0, while the green stabilized bars count the same condition after rerunning the sweep with the corrected candidate policy.

Key result: historical rows included node 0 in `65` n60 rows, `45` n45_sensors8 rows, and `70` n45_sensors12 rows. The stabilized rerun has `0` node-0 rows across all datasets.

Use this visual as a reproducibility and policy-compliance check, not as a localisation-performance plot.

### `n60_clean_nnls_placement_comparison.png`

This horizontal bar chart is the primary stress-test visual. It compares clean-measurement NNLS mean graph localisation error for every n60 placement row. Lower bars are better. Bar colour encodes evidence type: current reference, deployable generated, diagnostic ambiguity-targeted, or diagnostic oracle. The text at the end of each bar gives the top-3 any-hit rate for that placement.

Key result: the best deployable-generated row is `degree` with mean graph error `1.72` and top-3 any-hit `0.52`, compared with current clean NNLS at `1.84` and `0.48`. The lowest-error row is `ambiguity_family_cover` at `0.26`, but it is labelled `diagnostic_oracle` and should be read as an oracle/diagnostic ceiling, not as deployable evidence.

The important reading is the gap between deployable evidence and diagnostic/oracle evidence. The oracle row demonstrates that sensor placement can matter, but it does not by itself define a realistic deployment strategy.

### `cross_dataset_clean_nnls_graph_error_heatmap.png`

This heatmap compares clean NNLS mean graph error across the three benchmark datasets for only the current reference and deployable-generated placements. Diagnostic/oracle rows are intentionally excluded so the visual does not mix deployment evidence with oracle probes. Each cell is annotated with the mean graph localisation error in hops; lower values are better.

Key result: n60 remains the stress test, with current at `1.84` and best deployable `degree` at `1.72`. The n45_sensors8 cross-check favours the current layout (`0.14`) over its best deployable row (`degree` at `0.40`). The n45_sensors12 cross-check is easier under clean NNLS, with `degree` reaching `0.00` mean graph error versus current at `0.02`.

This plot is useful for guarding against overclaiming from n60 alone: the deployable placement story changes by dataset.

### `current_clean_vs_scenario_noisy_gap.png`

This grouped bar chart compares the current placement under two measurement modes: recomputed clean measurements and the actual scenario-noisy measurements from the existing test CSVs. It is restricted to the current placement because alternative sensor layouts do not have observed scenario-noisy measurement rows.

Key result: n60 current clean NNLS has mean graph error `1.84`, while n60 current scenario-noisy NNLS rises to `5.08`. The same clean/noisy gap appears in the n45 cross-checks, though less severely.

Use this visual to prevent an unfair comparison between clean alternative placements and noisy current-placement rows. It motivates the next experiment: generate noise-consistent measurements for every candidate placement.

### `n60_residual_vs_graph_error_all_models.png`

This scatter plot puts mean residual norm on a log-scaled x-axis and mean graph localisation error on the y-axis for all clean n60 placement/model rows. Marker shape identifies the inverse model. The plot deliberately labels residual norm as diagnostic only.

Key result: rows with very small residual norms still span a wide range of graph localisation errors. This directly supports the benchmark rule that residual norm must not be used as the localisation success metric.

This is a model-diagnostic plot rather than a placement-selection plot. It does not separate deployable and oracle rows because its purpose is to show that sensor-space fit and graph localisation can be misaligned across solvers.

### `n60_node56_family_correlation_vs_error.png`

This scatter plot focuses on the n60 node-56 ambiguity family. The x-axis is `1 - node56_family_max_abs_corr`, scaled to parts per million, so values near zero mean the strongest node-56-family ambiguity is still almost perfectly correlated. The y-axis is mean graph localisation error. Colour encodes evidence class, and larger markers indicate higher top-3 any-hit rate.

Key result: deployable rows can shift the correlation gap slightly, but the gaps remain tiny. `greedy_condition` creates the largest separation gap among labelled rows, yet its graph error remains worse than the current and degree rows. The oracle `ambiguity_family_cover` row localises well because it directly instruments the ambiguity family, not because the general identifiability problem is solved.

Use this plot to explain node-56-family behaviour without claiming the ambiguity has disappeared.

### `n60_key_rows_topk_scorecard.png`

This grouped bar chart compares the top-k localisation rates for three n60 rows: current reference, best deployable-generated placement, and best diagnostic/oracle placement. It shows top-1 any-hit, top-3 any-hit, top-5 any-hit, and top-3 all-hit.

Key result: the deployable row `degree` slightly improves top-3 any-hit from `0.48` to `0.52` and top-3 all-hit from `0.08` to `0.12`. The diagnostic/oracle row reaches top-3 any-hit `1.00` and top-3 all-hit `0.52`, but it remains non-deployable evidence.

This scorecard is the easiest figure to use in a slide when explaining why the oracle result is promising diagnostically but should not be presented as a deployment-ready improvement.


## Tables

- `visual_metric_bundle.csv`: clean NNLS rows with deltas versus the current clean reference.
- `deployable_diagnostic_scorecard.csv`: current, best deployable, and best diagnostic/oracle rows per dataset.
- `historical_vs_stabilized_node0_audit.csv`: old versus stabilized node-0 row counts.
- `n60_clean_nnls_selected_rows.csv`: n60 clean NNLS rows for detailed stress-test inspection.
