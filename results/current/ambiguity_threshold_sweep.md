# Ambiguity Threshold Sweep

CSV: `results/current/ambiguity_threshold_sweep.csv`.

Definitions:

- `coverage_rate` = fraction of cases where all true leak nodes are included in the reported candidate set.
- `any_hit_rate` = fraction of cases where at least one reported candidate is within 2 graph hops of a true leak node.
- `all_hit_rate` = fraction of cases where every reported candidate is within 2 graph hops of at least one true leak node.
- `candidate_count` = inspection burden / shortlist size.

The controlled threshold is cumulative absolute model-score mass. Higher thresholds can improve coverage but increase inspection burden; lower thresholds can give concise candidates but risk excluding the true leak.

## Sweep Summary

| dataset | model | threshold | coverage_rate | mean_candidate_count | p90_candidate_count | mean_graph_error_of_top_candidate |
| --- | --- | --- | --- | --- | --- | --- |
| n45_sensors8 | nnls | 0.95 | 0.12 | 1.92 | 3 | 4.02 |
| n45_sensors8 | nnls | 0.98 | 0.12 | 2.28 | 3 | 4.02 |
| n45_sensors8 | nnls | 0.995 | 0.12 | 2.64 | 4 | 4.02 |
| n45_sensors8 | nnls | 0.999 | 0.12 | 3.16 | 5 | 4.02 |
| n45_sensors8 | ridge | 0.95 | 0.4 | 12 | 19 | 3.88 |
| n45_sensors8 | ridge | 0.98 | 0.56 | 14.8 | 23 | 3.88 |
| n45_sensors8 | ridge | 0.995 | 0.64 | 18.2 | 24 | 3.88 |
| n45_sensors8 | ridge | 0.999 | 0.64 | 22.4 | 26 | 3.88 |
| n45_sensors8 | ols_pinv_raw | 0.95 | 0.48 | 18.1 | 28.6 | 3.88 |
| n45_sensors8 | ols_pinv_raw | 0.98 | 0.56 | 23.6 | 32.6 | 3.88 |
| n45_sensors8 | ols_pinv_raw | 0.995 | 0.64 | 30.7 | 36 | 3.88 |
| n45_sensors8 | ols_pinv_raw | 0.999 | 0.64 | 36.9 | 39 | 3.88 |
| n45_sensors12 | nnls | 0.95 | 0.28 | 2.76 | 4 | 4.38 |
| n45_sensors12 | nnls | 0.98 | 0.28 | 3.28 | 5 | 4.38 |
| n45_sensors12 | nnls | 0.995 | 0.28 | 3.92 | 6 | 4.38 |
| n45_sensors12 | nnls | 0.999 | 0.28 | 4.64 | 7 | 4.38 |
| n45_sensors12 | ridge | 0.95 | 0.88 | 12.6 | 18 | 4.3 |
| n45_sensors12 | ridge | 0.98 | 0.88 | 15.6 | 21 | 4.3 |
| n45_sensors12 | ridge | 0.995 | 0.96 | 19.2 | 24 | 4.3 |
| n45_sensors12 | ridge | 0.999 | 0.96 | 21.5 | 27 | 4.3 |
| n45_sensors12 | ols_pinv_raw | 0.95 | 0.88 | 22.9 | 29.6 | 4.3 |
| n45_sensors12 | ols_pinv_raw | 0.98 | 0.88 | 29.1 | 36 | 4.3 |
| n45_sensors12 | ols_pinv_raw | 0.995 | 0.96 | 35.2 | 40.6 | 4.3 |
| n45_sensors12 | ols_pinv_raw | 0.999 | 1 | 39.5 | 43 | 4.3 |
| n60_sensors12 | nnls | 0.95 | 0.04 | 10.1 | 11 | 8.18 |
| n60_sensors12 | nnls | 0.98 | 0.04 | 11.3 | 12 | 8.18 |
| n60_sensors12 | nnls | 0.995 | 0.04 | 11.8 | 12 | 8.18 |
| n60_sensors12 | nnls | 0.999 | 0.04 | 12 | 12 | 8.18 |
| n60_sensors12 | ridge | 0.95 | 0.56 | 18 | 23.6 | 7.4 |
| n60_sensors12 | ridge | 0.98 | 0.6 | 20.6 | 25.6 | 7.4 |
| n60_sensors12 | ridge | 0.995 | 0.64 | 23.2 | 28.6 | 7.4 |
| n60_sensors12 | ridge | 0.999 | 0.64 | 24.4 | 30 | 7.4 |
| n60_sensors12 | ols_pinv_raw | 0.95 | 0.8 | 41.7 | 46 | 7.66 |
| n60_sensors12 | ols_pinv_raw | 0.98 | 0.88 | 48.3 | 52.6 | 7.66 |
| n60_sensors12 | ols_pinv_raw | 0.995 | 1 | 53.9 | 57 | 7.66 |
| n60_sensors12 | ols_pinv_raw | 0.999 | 1 | 56.9 | 59 | 7.66 |

## Default Threshold

No default threshold is recommended from this sweep; threshold selection remains a supervisor/design decision.
