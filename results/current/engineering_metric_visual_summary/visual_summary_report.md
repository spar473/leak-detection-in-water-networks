# Engineering Metric Visual Summary

This folder is a clean, presentation-oriented view over the regenerated result metrics. It reads from `results/current/*/full_experiment/tables` and keeps all summary images in this one folder.

## Best Method

- `n45_sensors12`: **LASSO** by mean graph distance first (2.575 hops, 418.9 m, within-2-hop 0.575, Top-5 0.225).
- `n45_sensors8`: **Ridge** by mean graph distance first (2.975 hops, 444.8 m, within-2-hop 0.650, Top-5 0.375).
- `n60_sensors12`: **Ridge** by mean graph distance first (4.175 hops, 415.5 m, within-2-hop 0.525, Top-5 0.300).

## Figures

- `headline_engineering_scorecard.png`: Small-multiple heatmap of the four primary interpretation metrics.
- `best_method_ranking_triptych.png`: Dataset-level method comparison with the selected method circled.
- `localisation_tradeoff_scatter.png`: Distance tradeoff view; bubble size is Top-5 and color is within-2-hop accuracy.
- `success_curves_by_dataset.png`: Top-k, within-hop, and inspection success curves.
- `residual_vs_graph_error_warning.png`: Why residual norm should remain a diagnostic rather than the headline metric.
- `best_method_table.png`: Slide-friendly best-method table.

## Data Files

- `engineering_metric_bundle.csv`: one row per dataset/model aggregate.
- `engineering_metric_per_case.csv`: all full-experiment cases used for distribution/scatter plots.
