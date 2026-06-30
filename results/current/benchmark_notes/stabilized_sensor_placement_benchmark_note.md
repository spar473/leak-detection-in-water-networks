# Stabilized Sensor-Placement Benchmark Note

Date: 2026-06-30  
Scope: rerun of the sensor-placement sweep after package-import stabilization and fixed-source node exclusion.

## What Changed

- `inverse-model/experiments/__init__.py` now imports real `ExperimentConfig` and `run_full_experiment` objects after initializing repo-local import paths. It no longer converts import failures to `None`.
- `inverse-model/__init__.py` no longer exports missing data-loader placeholders as `None`. Dead public exports for `DataManager`, `ScenarioLoader`, and `SensitivityMatrixBuilder` were removed.
- Stabilized sensor-placement outputs are written under each dataset's `inverse_diagnostics/stabilized_sensor_placement_sweep/` directory.
- Generated placements exclude node 0, the fixed source/reference node. Current-reference rows are still preserved as comparison rows and explicitly flagged.
- Placement evidence is labelled as `current_reference`, `deployable_generated`, `diagnostic_ambiguity_targeted`, or `diagnostic_oracle`.

## Commands

Smoke command run first for the n60 stress test:

```bash
python3 scripts/run_research_analysis_suite.py --network data/current/titahi_bay_gloaming_hill_n60_sensors12/network.json --scenario-dir data/current/titahi_bay_gloaming_hill_n60_sensors12/scenario_2leaks --output-dir results/current/titahi_bay_gloaming_hill_n60_sensors12/inverse_diagnostics --only sensor --sensor-output-subdir stabilized_sensor_placement_sweep --sensor-counts current --placements current,degree,ambiguity_family_cover --random-repeats 1 --sensor-models nnls --sensor-measurement-modes clean,scenario_noisy
```

Full command shape used for all three datasets:

```bash
python3 scripts/run_research_analysis_suite.py --network <dataset>/network.json --scenario-dir <dataset>/scenario_2leaks --output-dir results/current/<dataset>/inverse_diagnostics --only sensor --sensor-output-subdir stabilized_sensor_placement_sweep --sensor-counts current --placements current,random,degree,greedy_condition,greedy_rank,spread,ambiguity_node56,ambiguity_family_cover --random-repeats 50 --sensor-models nnls,ridge,tsvd_k8_clipped,ols_pinv_raw,ols_pinv_clipped --sensor-measurement-modes clean,scenario_noisy
```

## Node-0 Audit

| Dataset | Historical raw rows with node 0 | Historical affected placements | Stabilized raw rows with node 0 |
|---|---:|---|---:|
| `n60_sensors12` | 65 | `ambiguity_family_cover`, `degree`, `random`, `spread` | 0 |
| `n45_sensors8` | 45 | `degree`, `random` | 0 |
| `n45_sensors12` | 70 | `degree`, `random` | 0 |

The new strategy summaries have 45 rows per dataset: 25 `deployable_generated`, 10 `current_reference`, 5 `diagnostic_ambiguity_targeted`, and 5 `diagnostic_oracle` rows.

## Primary Stress Test: n60_sensors12

Clean NNLS rows use recomputed ideal measurements for the tested placement. The scenario-noisy row exists only for the current placement because alternative layouts do not have observed noisy test measurements.

| Evidence | Row | Node 0? | Mean / median graph error | Top-1 / top-3 / top-5 any-hit | Top-3 all-hit | Residual norm | Sparsity | Node-56-family behavior |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Historical diagnostic/oracle | `ambiguity_family_cover`, clean NNLS | yes | 0.30 / 0.50 | 0.76 / 1.00 / 1.00 | 0.44 | `2.12e-17` | 2.64 | top-1-to-56 rate 0.00; attractor 43 count 4 |
| Stabilized diagnostic/oracle | `ambiguity_family_cover`, clean NNLS | no | 0.26 / 0.00 | 0.76 / 1.00 / 1.00 | 0.52 | `4.34e-17` | 3.12 | top-1-to-56 rate 0.00; attractor 43 count 4 |
| Stabilized deployable | `degree`, clean NNLS | no | 1.72 / 2.00 | 0.32 / 0.52 / 0.52 | 0.12 | `4.94e-17` | 5.04 | top-1-to-56 rate 0.00; attractor 2 count 4 |
| Stabilized current reference | `current`, clean NNLS | no | 1.84 / 1.50 | 0.32 / 0.48 / 0.48 | 0.08 | `7.67e-08` | 5.60 | top-1-to-56 rate 0.00; attractor 19 count 5 |
| Stabilized current reference | `current`, scenario-noisy NNLS | no | 5.08 / 4.50 | 0.08 / 0.08 / 0.16 | 0.00 | `8.40e-16` | 12.00 | top-1-to-56 rate 0.25; attractor 22 count 8 |

Interpretation:

- The best n60 row is still `ambiguity_family_cover`, but it is explicitly `diagnostic_oracle`; it directly instruments the known ambiguity family and is not deployable evidence.
- The best deployable-generated n60 clean NNLS row is `degree`, with mean graph error 1.72 versus 1.84 for the current clean reference. This is a small clean-measurement improvement, not a field-noise claim.
- The current scenario-noisy row remains poor at 5.08 mean graph error and 0.08 top-3 any-hit, showing that clean recomputation and actual scenario measurements should not be mixed as equivalent evidence.
- Node-56-family correlation is not solved by deployable placement alone. The lowest-correlation clean rows, `greedy_condition` and `greedy_rank`, still have family max correlation `0.999958`, mean graph error 2.60, and a shifted attractor at node 26.
- Residual norms are reported only as fit sanity checks. They are not used to rank localisation quality.

## Cross-Checks

Clean NNLS cross-check rows:

| Dataset | Current reference mean / median | Current top-3 any / all | Best deployable row | Best deployable mean / median | Best deployable top-3 any / all | Diagnostic/oracle row | Node 0 in stabilized rows? |
|---|---:|---:|---|---:|---:|---|---:|
| `n45_sensors8` | 0.14 / 0.00 | 1.00 / 0.80 | `degree` | 0.40 / 0.00 | 0.92 / 0.76 | `ambiguity_family_cover`: 1.50 mean, 0.72 top-3 any | no |
| `n45_sensors12` | 0.02 / 0.00 | 1.00 / 0.96 | `degree` or `spread` | 0.00 / 0.00 | 1.00 / 1.00 | `ambiguity_family_cover`: 0.80 mean, 0.92 top-3 any | no |
| `n60_sensors12` | 1.84 / 1.50 | 0.48 / 0.08 | `degree` | 1.72 / 2.00 | 0.52 / 0.12 | `ambiguity_family_cover`: 0.26 mean, 1.00 top-3 any | no |

The cross-checks do not support a universal claim that new generated placements are always better than the current placement. `n45_sensors8` is strongest under the current reference layout, `n45_sensors12` is easy enough that degree/spread reach zero mean graph error under clean NNLS, and `n60_sensors12` remains the primary stress test.

## Caveats

- `ambiguity_family_cover` is an oracle/diagnostic probe, not a deployable sensor strategy.
- `ambiguity_node56` is ambiguity-targeted diagnostic evidence. On n60 clean NNLS it has mean graph error 4.64, so direct ambiguity targeting without the oracle cover did not solve the stress test.
- Residual norm is not a localisation metric. Several rows have near-zero residuals while graph localisation differs substantially.
- The sensor-placement sweep does not validate regional refinement across all three datasets. Regional claims still need the separate cross-dataset regional v2 validation.
- Node-56-family behavior is the primary stress-test diagnostic for `n60_sensors12`; the n45 datasets do not contain node 56.

## Recommended Next Experiment

Run a noise-consistent, deployable-only placement and regional-refinement validation:

1. Keep `n60_sensors12` as the decision dataset, with `n45_sensors8` and `n45_sensors12` as cross-checks.
2. Exclude `ambiguity_family_cover` from deployable comparisons; keep it only as an oracle diagnostic ceiling.
3. Generate synthetic-noise measurements for all alternative placements so current noisy rows are not compared against ideal-clean alternative rows.
4. Feed the best deployable placements into the regional-refinement v2 workflow across all three datasets.
5. Report mean and median graph error, top-k any/all hit rates, residual norm as a diagnostic, sparsity or candidate count, node-56-family behavior, and failure modes.
