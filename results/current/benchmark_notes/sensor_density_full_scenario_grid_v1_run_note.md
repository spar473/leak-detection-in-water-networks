# Sensor-Density Full Scenario Grid v1 Run Note

Date: 2026-07-01

This run creates a separate generated network and scenario for each node/sensor-count pair, rather than sweeping several sensor counts inside one reference scenario.

## Scenario Grid

| Node count | Sensor-count scenarios |
|---:|---|
| 45 | 6, 8, 12, 15 |
| 60 | 8, 12, 16 |
| 75 | 10, 15, 20 |
| 100 | 12, 20, 25 |
| 150 | 18, 30, 36 |

The first four node families use seed `20260606`. The n150 family uses seed `20260609`, because the earlier n150 seed attempts did not meet hydraulic convergence for every sensor-count scenario.

## Outputs

- Data root: `data/current/sensor_density_full_scenario_grid_v1/`
- Result root: `results/current/sensor_density_full_scenario_grid_v1/`
- Manifest: `results/current/sensor_density_full_scenario_grid_v1/scenario_grid_manifest.csv`
- Visual summary: `results/current/sensor_density_full_scenario_grid_v1_visual_summary/visual_summary_report.md`
- Metric bundle: `results/current/sensor_density_full_scenario_grid_v1_visual_summary/scenario_grid_metric_bundle.csv`
- Scorecard: `results/current/sensor_density_full_scenario_grid_v1_visual_summary/scenario_grid_scorecard.csv`
- Node-0 audit: `results/current/sensor_density_full_scenario_grid_v1_visual_summary/node0_audit.csv`

## Headline Checks

- Scenario datasets completed: `16`.
- Raw placement rows containing node 0: `0`.
- Largest current scenario-noisy NNLS mean graph error: `n150_sensors18`, mean graph error `8.96`, top-3 any-hit `0.08`.
- Best deployable clean NNLS rows include `n45_sensors12` and `n45_sensors15` with `spread`, and `n75_sensors15` and `n75_sensors20` with `degree`, each reaching mean graph error `0.00` in this run.

## Caveats

- Every sensor count now has its own current/reference noisy scenario, so `scenario_noisy` comparisons are more complete than the previous sweep-only benchmark.
- Diagnostic/oracle rows such as `ambiguity_family_cover` and node-56-targeted rows remain diagnostic evidence, not deployable evidence.
- Residual norm is still only a fit diagnostic and should not be treated as a localisation metric.
- n150 remains a stress case: it required seed selection for hydraulic convergence and has the highest scenario-noisy localisation errors in this grid.
