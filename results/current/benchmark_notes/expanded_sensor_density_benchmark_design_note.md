# Expanded Sensor-Density Benchmark Design Note

Date: 2026-07-01  
Scope: next benchmark phase after the stabilized sensor-placement rerun.

## Purpose

This phase expands the current 45/60-node reduced research skeletons into a
controlled node-size and sensor-density sweep while preserving the stabilized
reporting contract:

- generated placements exclude node 0, the fixed source/reference node;
- current/reference rows are preserved and explicitly audited for node-0 use;
- rows are labelled as `current_reference`, `deployable_generated`,
  `diagnostic_ambiguity_targeted`, or `diagnostic_oracle`;
- `ambiguity_family_cover` remains diagnostic/oracle evidence, not deployable
  evidence;
- residual norm is reported as a fit diagnostic only, not as a localisation
  success metric.

The smoke run writes versioned outputs under:

- `data/current/expanded_sensor_density_benchmark_v1/`
- `results/current/expanded_sensor_density_benchmark_v1/`
- `results/current/expanded_sensor_density_benchmark_v1_visual_summary/`

## Node-Size Plan

| Node count | Role | Status |
|---:|---|---|
| 45 | Current reduced research skeleton; comparability and density ablation. | Existing baseline, included in visual comparisons. |
| 60 | Current stress skeleton; node-56-family behavior exists. | Existing baseline, included in visual comparisons. |
| 75 | First near-term expansion; enough extra topology to test density effects without jumping to full captured component scale. | Smoke run completed. |
| 100 | Main near-term expansion target. | Intended main sweep. |
| 150 | Upper near-term realism target. | Intended main sweep. |
| 200, 300 | Optional scalability extensions if runtime remains reasonable. | Later optional sweep. |
| 770 | Largest captured public-GIS connected component, closest captured component scale. | Later stress/scalability target only. |

## Sensor-Density Bands

Counts are chosen against candidate nodes, with node 0 excluded from generated
placement candidates. The bands are approximate because counts are integral.

| Node count | Conservative | Research-pilot | Dense diagnostic |
|---:|---:|---:|---:|
| 45 | 6/8 | 12 | 15 |
| 60 | 8 | 12 | 16 |
| 75 | 10 | 15 | 20 |
| 100 | 12 | 20 | 25 |
| 150 | 18 | 30 | 36 |
| 200 | 24 | 40 | 50 |
| 300 | 36 | 60 | 75 |
| 770 | about 90 | 120-150 | 190+ |

## Why 75-150 Nodes First

The 45/60-node graphs are current reduced research skeletons, not the final
definition of realism. A 75-150 node range is the near-term target because it
adds topological complexity and a wider sensor-density space while keeping the
graph reduction, sensitivity cache, and visual/manual review loop tractable.

This avoids the unsupported assumption that more nodes are automatically more
realistic. The public-GIS-derived component is still a research substrate: it
does not encode live valve states, PRV settings, SCADA, operational tank levels,
or field-verified leak events.

## Why 770 Nodes Later

The 770-node largest connected component is the closest captured public-network
component in the current metadata, but it is not the first main benchmark target.
At that scale, runtime, sensitivity-cache size, sensor-count interpretation, and
pressure-zone reduction assumptions all become part of the experiment. It should
be treated as a stress/scalability target after the 75/100/150-node trend is
understood.

## Metrics To Reproduce And Extend

Each run should report:

- mean and median graph localisation error;
- top-1/top-3/top-5 any-hit;
- top-3 all-hit;
- mean residual norm as diagnostic only;
- prediction sparsity / active candidate count;
- eligible sensor candidate count;
- node-0 row audit;
- node-56-family behavior where node 56 exists;
- deployable-vs-diagnostic/oracle comparison;
- clean vs scenario-noisy or synthetic-noise measurement-mode gap;
- cross-dataset heatmaps and scorecards.

## Smoke Run Completed

Command:

```bash
python3 scripts/benchmarks/run_expanded_sensor_density_benchmark.py --phase smoke
python3 scripts/benchmarks/create_expanded_sensor_density_visuals.py
```

Smoke case:

- dataset: `titahi_bay_gloaming_hill_n75_sensors15`;
- generation source: local cached public-GIS snapshot from
  `data/previous_generated/map_backed_titahi_bay_20260613/raw_gis`;
- generated graph: 75 nodes, 101 pipes, connected;
- sensor sweep counts: 10 and 15;
- placements: current, random, degree, greedy_condition, spread,
  ambiguity_family_cover;
- models: NNLS and Ridge;
- measurement modes: clean, synthetic_noise, scenario_noisy where applicable.

Smoke headline from
`results/current/expanded_sensor_density_benchmark_v1_visual_summary/visual_summary_report.md`:

- expanded raw rows containing node 0: `0`;
- n75 current clean NNLS mean graph error: `0.68`, top-3 any-hit: `0.96`;
- n75 current scenario-noisy NNLS mean graph error: `1.66`, top-3 any-hit:
  `0.40`;
- best deployable n75 clean NNLS row: `degree` with 15 sensors, mean graph
  error `0.28`, top-3 any-hit `1.00`;
- best diagnostic/oracle n75 clean NNLS row: `ambiguity_family_cover`, mean
  graph error `0.74`; this is not deployable evidence.

The smoke result is only a start signal. It does not validate a universal
deployment strategy, and it should not be used to claim that regional
refinement or any sensor heuristic is generally better across all datasets.

## Intended Main Sweep

Use a separate version name so the smoke outputs remain inspectable:

```bash
python3 scripts/benchmarks/run_expanded_sensor_density_benchmark.py \
  --phase main \
  --version expanded_sensor_density_benchmark_main_v1 \
  --placements current,random,degree,greedy_condition,greedy_rank,spread,ambiguity_node56,ambiguity_family_cover \
  --random-repeats 50 \
  --sensor-models nnls,ridge,tsvd_k8_clipped,ols_pinv_raw,ols_pinv_clipped \
  --measurement-modes clean,synthetic_noise,scenario_noisy

python3 scripts/benchmarks/create_expanded_sensor_density_visuals.py \
  --expanded-results-root results/current/expanded_sensor_density_benchmark_main_v1 \
  --output-dir results/current/expanded_sensor_density_benchmark_main_v1_visual_summary
```

This covers 45, 60, 75, 100, and 150 nodes using the density bands above.

## Optional Scalability Sweep

```bash
python3 scripts/benchmarks/run_expanded_sensor_density_benchmark.py \
  --phase optional \
  --version expanded_sensor_density_benchmark_optional_v1 \
  --placements current,random,degree,greedy_condition,greedy_rank,spread,ambiguity_node56,ambiguity_family_cover \
  --random-repeats 50 \
  --sensor-models nnls,ridge,tsvd_k8_clipped,ols_pinv_raw,ols_pinv_clipped \
  --measurement-modes clean,synthetic_noise,scenario_noisy

python3 scripts/benchmarks/create_expanded_sensor_density_visuals.py \
  --expanded-results-root results/current/expanded_sensor_density_benchmark_optional_v1 \
  --output-dir results/current/expanded_sensor_density_benchmark_optional_v1_visual_summary
```

This adds 200 and 300 nodes if runtime remains reasonable.

## 770-Node Stress Target

```bash
python3 scripts/benchmarks/run_expanded_sensor_density_benchmark.py \
  --node-sizes 770 \
  --version expanded_sensor_density_benchmark_770_stress_v1 \
  --placements current,degree,greedy_condition,greedy_rank,spread \
  --random-repeats 10 \
  --sensor-models nnls,ridge,tsvd_k8_clipped \
  --measurement-modes clean,synthetic_noise,scenario_noisy

python3 scripts/benchmarks/create_expanded_sensor_density_visuals.py \
  --expanded-results-root results/current/expanded_sensor_density_benchmark_770_stress_v1 \
  --output-dir results/current/expanded_sensor_density_benchmark_770_stress_v1_visual_summary
```

Start with fewer random repeats and deployable rows only for the 770-node stress
target. Add diagnostic/oracle rows only after runtime and memory behavior are
known.
