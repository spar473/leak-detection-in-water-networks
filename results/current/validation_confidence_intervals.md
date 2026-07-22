# Validation Confidence Intervals

CSV: `results/current/validation_confidence_intervals.csv`.

Intervals are non-parametric bootstrap 95% intervals over available per-case rows. They are uncertainty summaries for synthetic experiments, not field-validation intervals.

## Fixed-Baseline Mean Graph Error

| dataset | model | estimate | ci_low | ci_high | sample_count |
| --- | --- | --- | --- | --- | --- |
| n45_sensors12 | LASSO | 2.58 | 1.8 | 3.53 | 40 |
| n45_sensors12 | Ridge | 2.65 | 1.73 | 3.77 | 40 |
| n45_sensors12 | OLS | 3.05 | 1.98 | 4.35 | 40 |
| n45_sensors8 | Ridge | 2.98 | 2.02 | 4.05 | 40 |
| n45_sensors8 | OLS | 3.05 | 2.02 | 4.17 | 40 |
| n45_sensors8 | LASSO | 3.55 | 2.42 | 4.83 | 40 |
| n60_sensors12 | Ridge | 4.17 | 2.77 | 5.78 | 40 |
| n60_sensors12 | OLS | 4.47 | 3.08 | 6.15 | 40 |
| n60_sensors12 | LASSO | 5.55 | 3.97 | 7.05 | 40 |

## Controlled Regional Delta Graph Error

| dataset | model | metric | estimate | ci_low | ci_high | sample_count |
| --- | --- | --- | --- | --- | --- | --- |
| n45_sensors12 | nnls | delta_graph_error:effective_network:top_k=5 | -0.12 | -0.38 | 0.04 | 25 |
| n45_sensors12 | nnls | delta_graph_error:regional_v2:top_k=5 | -0.12 | -0.4 | 0.04 | 25 |
| n45_sensors12 | nnls | delta_graph_error:effective_network:top_k=3 | 0.02 | -0.36 | 0.36 | 25 |
| n45_sensors12 | nnls | delta_graph_error:regional_v2:top_k=3 | 0.02 | -0.34 | 0.36 | 25 |
| n45_sensors12 | positive_ridge | delta_graph_error:regional_v2:top_k=5 | 0.1 | -0.46 | 0.7 | 25 |
| n45_sensors12 | positive_ridge | delta_graph_error:effective_network:top_k=3 | 0.2 | -0.52 | 0.88 | 25 |
| n45_sensors12 | positive_ridge | delta_graph_error:regional_v2:top_k=3 | 0.48 | -0.38 | 1.38 | 25 |
| n45_sensors12 | positive_ridge | delta_graph_error:effective_network:top_k=5 | 0.78 | 0.06 | 1.52 | 25 |
| n45_sensors12 | ridge | delta_graph_error:effective_network:top_k=3 | -0.3 | -0.98 | 0.26 | 25 |
| n45_sensors12 | ridge | delta_graph_error:regional_v2:top_k=3 | -0.1 | -0.9 | 0.64 | 25 |
| n45_sensors12 | ridge | delta_graph_error:regional_v2:top_k=5 | 0.14 | -0.34 | 0.6 | 25 |
| n45_sensors12 | ridge | delta_graph_error:effective_network:top_k=5 | 0.18 | -0.2 | 0.6 | 25 |
| n45_sensors8 | nnls | delta_graph_error:effective_network:top_k=5 | -0.14 | -0.42 | 0 | 25 |
| n45_sensors8 | nnls | delta_graph_error:regional_v2:top_k=5 | -0.14 | -0.42 | 0 | 25 |
| n45_sensors8 | nnls | delta_graph_error:effective_network:top_k=3 | 0.24 | -0.16 | 0.84 | 25 |
| n45_sensors8 | nnls | delta_graph_error:regional_v2:top_k=3 | 0.24 | -0.16 | 0.86 | 25 |
| n45_sensors8 | positive_ridge | delta_graph_error:regional_v2:top_k=3 | -0.4 | -0.9 | 0.0805 | 25 |
| n45_sensors8 | positive_ridge | delta_graph_error:effective_network:top_k=5 | -0.28 | -0.9 | 0.44 | 25 |
| n45_sensors8 | positive_ridge | delta_graph_error:effective_network:top_k=3 | -0.18 | -0.78 | 0.4 | 25 |
| n45_sensors8 | positive_ridge | delta_graph_error:regional_v2:top_k=5 | 0.3 | -0.26 | 0.94 | 25 |
| n45_sensors8 | ridge | delta_graph_error:effective_network:top_k=3 | -0.42 | -0.88 | -0.04 | 25 |
| n45_sensors8 | ridge | delta_graph_error:regional_v2:top_k=3 | -0.26 | -0.8 | 0.06 | 25 |
| n45_sensors8 | ridge | delta_graph_error:effective_network:top_k=5 | -0.04 | -0.1 | 0 | 25 |
| n45_sensors8 | ridge | delta_graph_error:regional_v2:top_k=5 | 0 | 0 | 0 | 25 |
| n60_sensors12 | nnls | delta_graph_error:effective_network:top_k=3 | -3.48 | -4.7 | -2.26 | 25 |
| n60_sensors12 | nnls | delta_graph_error:regional_v2:top_k=3 | -3.48 | -4.74 | -2.24 | 25 |
| n60_sensors12 | nnls | delta_graph_error:effective_network:top_k=5 | -2.74 | -4 | -1.48 | 25 |
| n60_sensors12 | nnls | delta_graph_error:regional_v2:top_k=5 | -2.74 | -3.98 | -1.5 | 25 |
| n60_sensors12 | positive_ridge | delta_graph_error:regional_v2:top_k=3 | -1.1 | -2.84 | 0.7 | 25 |
| n60_sensors12 | positive_ridge | delta_graph_error:regional_v2:top_k=5 | -1.1 | -2.68 | 0.3 | 25 |
| n60_sensors12 | positive_ridge | delta_graph_error:effective_network:top_k=3 | -0.26 | -2 | 1.5 | 25 |
| n60_sensors12 | positive_ridge | delta_graph_error:effective_network:top_k=5 | -0.1 | -1.74 | 1.32 | 25 |
| n60_sensors12 | ridge | delta_graph_error:regional_v2:top_k=3 | -0.52 | -1.78 | 0.9 | 25 |
| n60_sensors12 | ridge | delta_graph_error:effective_network:top_k=3 | -0.2 | -1.68 | 1.38 | 25 |
| n60_sensors12 | ridge | delta_graph_error:effective_network:top_k=5 | 0.58 | -0.2 | 1.38 | 25 |
| n60_sensors12 | ridge | delta_graph_error:regional_v2:top_k=5 | 0.8 | -0.26 | 1.86 | 25 |
