# Final Benchmark Scorecard

CSV: `results/current/final_benchmark_scorecard.csv`.

This scorecard consolidates fixed-baseline solver rows and sensor-density-grid scorecard rows while keeping `dataset_role`, `measurement_mode`, and `evidence_class` explicit.

Fairness rule: compare rows only when dataset, dataset_role, model, measurement_mode, sensor_count, and evidence_class are compatible. Fixed-baseline rows are explicit mixed-noise full-experiment summaries; grid rows here are clean NNLS scorecard rows.

## Fixed-Baseline Solver Rows

| dataset | model | mean_graph_error | median_graph_error | within_2_hop | top3_any_hit | top5_any_hit | mean_residual_norm |
| --- | --- | --- | --- | --- | --- | --- | --- |
| n45_sensors12 | LASSO | 2.58 | 1.5 | 0.575 | 0.225 | 0.225 | 0.218 |
| n45_sensors12 | Ridge | 2.65 | 1 | 0.675 | 0.15 | 0.3 | 24.3 |
| n45_sensors12 | OLS | 3.05 | 1 | 0.675 | 0.175 | 0.275 | 2.37e-14 |
| n45_sensors8 | Ridge | 2.98 | 2 | 0.65 | 0.3 | 0.375 | 11.8 |
| n45_sensors8 | OLS | 3.05 | 2 | 0.65 | 0.275 | 0.35 | 4.5e-14 |
| n45_sensors8 | LASSO | 3.55 | 2 | 0.525 | 0.275 | 0.3 | 0.155 |
| n60_sensors12 | Ridge | 4.17 | 2 | 0.525 | 0.125 | 0.3 | 47.9 |
| n60_sensors12 | OLS | 4.47 | 2 | 0.525 | 0.1 | 0.3 | 0.056 |
| n60_sensors12 | LASSO | 5.55 | 4 | 0.4 | 0.2 | 0.325 | 0.354 |

## Grid `n45_sensors12` Rows

| dataset | dataset_role | evidence_class | mean_graph_error | top3_any_hit | top5_any_hit | notes |
| --- | --- | --- | --- | --- | --- | --- |
| n45_sensors12 | grid | current_reference | 0 | 1 | 1 | Grid current_reference row for placement=current; do not compare to fixed-baseline rows without dataset_role. |
| n45_sensors12 | grid | deployable_generated | 0 | 1 | 1 | Grid best_deployable_generated row for placement=spread; do not compare to fixed-baseline rows without dataset_role. |
| n45_sensors12 | grid | diagnostic_oracle | 0.28 | 0.96 | 0.96 | Grid best_diagnostic_or_probe row for placement=ambiguity_family_cover; do not compare to fixed-baseline rows without dataset_role. |

## Interpretation

- Residual norm is retained as a diagnostic column, not as the headline localisation criterion.
- `fixed-baseline n45_sensors12` and `grid n45_sensors12` are separate evidence rows via `dataset_role` and source files.
- Empty/NaN cells mean the metric was not available in the source artifact and was not fabricated.
