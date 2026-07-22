# Sensor Placement Audit

Date: 2026-07-02

## Scope

Inspected code:

- `scripts/research_pipeline/sensor_placement.py`
- `scripts/benchmarks/run_sensor_density_full_scenario_grid.py`
- `scripts/benchmarks/create_sensor_density_full_scenario_grid_visuals.py`
- `scripts/visual_reports/create_sensor_density_engineering_metric_visuals.py`
- `scripts/run_research_analysis_suite.py`
- `scripts/research_pipeline/research_analysis.py`
- `tests/test_research_stabilization.py`

Inspected outputs:

- `results/current/stabilized_sensor_placement_visual_summary/`
- `results/current/sensor_density_full_scenario_grid_v1/`
- `results/current/sensor_density_full_scenario_grid_v1_visual_summary/`

## Placement Strategies And Evidence Classes

| Placement | Evidence class | Deployable claim status |
|---|---|---|
| `current` | `current_reference` | Safe as the reference/current baseline, not a generated placement recommendation. |
| `random` | `deployable_generated` | Safe for deployable generated comparisons when measurement mode, dataset, model, and sensor count match. |
| `degree` | `deployable_generated` | Safe for deployable generated comparisons when grouped fairly. |
| `spread` / `topology_spread` | `deployable_generated` | Safe for deployable generated comparisons when grouped fairly. |
| `greedy_condition` | `deployable_generated` | Safe for deployable generated comparisons when grouped fairly. |
| `greedy_rank` | `deployable_generated` | Safe for deployable generated comparisons when grouped fairly. |
| `ambiguity_nodeXX` / `ambiguity_node56` / `node56_ambiguity` | `diagnostic_ambiguity_targeted` | Diagnostic/probe only. Do not present as deployable evidence. |
| `ambiguity_family_cover` / `node56_family_cover` | `diagnostic_oracle` | Oracle diagnostic only. Do not present as deployable evidence. |

Unknown placement names map to `unknown` and should not be treated as deployable unless explicitly classified.

## Node-0 Exclusion

Current generated placement code uses `sensor_placement_candidates(...)`, which excludes fixed source/reference node `0`. The generated helpers for random, degree, spread, greedy conditioning, greedy rank, ambiguity-targeted, and ambiguity-family cover now also defensively filter node `0` from explicit candidate lists.

Existing output audit:

- `results/current/stabilized_sensor_placement_visual_summary/historical_vs_stabilized_node0_audit.csv` shows historical node-0 leakage in old rows, then `0` node-0 rows after the stabilized rerun.
- `results/current/sensor_density_full_scenario_grid_v1_visual_summary/node0_audit.csv` shows `0` raw rows containing node `0` across the inspected full scenario grid.
- Current/reference rows are evaluated as-is and are flagged by `includes_fixed_source_reference_node0` if an unusual fixed/current sensor set contains node `0`.

## Measurement Mode Coverage

Sensor-placement raw and strategy-summary outputs include `measurement_mode`.

Observed modes in current outputs:

- `clean`
- `scenario_noisy`
- `synthetic_noise` in legacy/stabilized sweeps

The requested core modes are `clean`, `scenario_noisy`, and `demand_perturbed` where supported. The new robustness script writes `demand_perturbed` and `demand_perturbed_plus_noise` for its reduced perturbation mode. New sensor-placement runs now emit both `evidence_class` and legacy-compatible `placement_evidence_class`, plus `dataset` and `seed`.

## Clean Vs Noisy Comparisons

The inspected presentation outputs mostly avoid the unsafe comparison:

- `stabilized_sensor_placement_visual_summary/visual_summary_report.md` explicitly says current clean and current scenario-noisy are separate and that alternative sensor layouts do not have observed scenario-noisy measurements.
- `sensor_density_full_scenario_grid_v1_visual_summary/visual_summary_report.md` separates current clean NNLS, current scenario-noisy NNLS, and best deployable clean NNLS figures.
- `create_sensor_density_full_scenario_grid_visuals.py` and `create_sensor_density_engineering_metric_visuals.py` rank deployable rows from `measurement_mode=clean` and keep noisy current-reference values in separate columns.

Risk remaining in legacy tables: combined metric bundles contain multiple measurement modes in one CSV. They are safe as raw data, but unsafe for headline claims unless downstream ranking groups by `measurement_mode`.

## Node-56 Ambiguity Logic

Node-56-specific diagnostics are still present:

- `NODE56_AMBIGUITY_FAMILY` is defined in `sensor_placement.py`.
- Reports include node-56-family correlation columns.
- Existing visual reports correctly warn that node-56-family rows are configured fixed-ID diagnostics and should not be assumed to represent the same physical ambiguity on every graph.

This logic is diagnostic only. It should not be used as a deployable recommendation, and node-56 family results should be re-derived for each graph before making graph-specific ambiguity claims.

## Safe Tables For Deployable Claims

Safe with fair grouping:

- `sensor_placement_strategy_summary.csv` rows where `evidence_class` or `placement_evidence_class` is `deployable_generated`, grouped by dataset, sensor count, measurement mode, and model.
- `results/current/sensor_density_full_scenario_grid_v1_visual_summary/scenario_grid_scorecard.csv` row type `best_deployable_generated`, for clean deployable comparisons only.
- `results/current/stabilized_sensor_placement_visual_summary/deployable_diagnostic_scorecard.csv` row type `best_deployable_generated`, for clean deployable comparisons only.
- `results/current/fair_sensor_placement_benchmark/deployable_ranking.csv`, generated by the new fair-ranking helper, because it excludes diagnostic/oracle rows and ranks within fair comparison groups.

## Diagnostic/Oracle-Only Tables

Treat these as diagnostic/oracle only:

- Rows with `diagnostic_ambiguity_targeted`.
- Rows with `diagnostic_oracle`.
- Node-56-family correlation plots and node-56-family score columns.
- `best_diagnostic_or_probe`, `best_diagnostic_oracle_or_probe`, or equivalent scorecard rows.

Diagnostic/oracle rows can identify ambiguity structure or upper-bound what targeted instrumentation might achieve, but they are not deployment evidence.

## Audit Conclusion

The stabilized and full-grid outputs already label measurement mode and evidence class well enough to support fair analysis, and the inspected current output folders show no generated node-0 placements. The main hardening needed was to make evidence-class normalization and deployable-only ranking reusable and testable, and to ensure future sensor-placement outputs include canonical `evidence_class`, `dataset`, and `seed` columns alongside the legacy schema.
