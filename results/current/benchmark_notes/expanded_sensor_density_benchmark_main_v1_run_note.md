# Expanded Sensor-Density Benchmark Main v1 Run Note

Date: 2026-07-01

This run expands the stabilized sensor-placement benchmark across the main node/sensor bands:

| Dataset | Sensor counts swept | Run seed | Network seed | Raw rows | Strategy rows | Node-0 rows |
|---|---:|---:|---:|---:|---:|---:|
| `n45_sensors12` | 6, 8, 12, 15 | 20260606 | 20260606 | 2255 | 295 | 0 |
| `n60_sensors12` | 8, 12, 16 | 20260606 | 20260606 | 1695 | 225 | 0 |
| `n75_sensors15` | 10, 15, 20 | 20260606 | 20260606 | 1695 | 225 | 0 |
| `n100_sensors20` | 12, 20, 25 | 20260606 | 20260606 | 1695 | 225 | 0 |
| `n150_sensors30` | 18, 30, 36 | 20260606 | 20260608 | 1695 | 225 | 0 |

The original n150 generation with seed `20260606` did not meet hydraulic convergence and was rejected by the sensitivity-matrix stage. The n150 case was regenerated inside the same versioned output directory with seed `20260608`, which met both strict and project solver tolerances. The manifest records both `run_seed` and actual `network_seed`.

## Headline Clean NNLS Rows

| Dataset | Current mean error / top-3 | Best deployable mean error / top-3 | Best diagnostic/oracle mean error / top-3 |
|---|---:|---:|---:|
| `n45_sensors12` | 0.02 / 1.00 | `degree` s=12: 0.00 / 1.00 | `ambiguity_family_cover` s=15: 0.00 / 1.00 |
| `n60_sensors12` | 1.84 / 0.48 | `degree` s=16: 1.40 / 0.64 | `ambiguity_family_cover` s=12: 0.26 / 1.00 |
| `n75_sensors15` | 0.68 / 0.96 | `degree` s=20: 0.24 / 1.00 | `ambiguity_family_cover` s=20: 0.16 / 0.96 |
| `n100_sensors20` | 1.92 / 0.32 | `random` s=25: 1.48 / 0.56 | `ambiguity_node56` s=25: 0.68 / 0.96 |
| `n150_sensors30` | 1.72 / 0.76 | `spread` s=36: 0.92 / 0.92 | `ambiguity_family_cover` s=36: 0.88 / 0.84 |

Diagnostic/oracle rows are not deployment evidence. Residual norm is retained only as a fit diagnostic, not a localisation metric.

## Outputs

- Main data root: `data/current/expanded_sensor_density_benchmark_main_v1/`
- Main result root: `results/current/expanded_sensor_density_benchmark_main_v1/`
- Expanded visual summary: `results/current/expanded_sensor_density_benchmark_main_v1_visual_summary/visual_summary_report.md`
- Full visual metric bundle: `results/current/expanded_sensor_density_benchmark_main_v1_visual_summary/expanded_visual_metric_bundle.csv`
- Deployable/diagnostic scorecard: `results/current/expanded_sensor_density_benchmark_main_v1_visual_summary/deployable_diagnostic_scorecard.csv`
- Node-0 audit: `results/current/expanded_sensor_density_benchmark_main_v1_visual_summary/node0_audit.csv`

## Caveats

- `n150_sensors30` is included as the largest main stress case, but it required a seed change to obtain a converged hydraulic baseline.
- Node-56-family plots on generated graph sizes beyond the original n60 case are fixed node-ID diagnostics unless the family is re-derived for that graph.
- `scenario_noisy` rows exist only for the current/reference placement because alternative generated placements do not have observed test CSV measurements.
