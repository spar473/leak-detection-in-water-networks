# P4P Water Leak Detection System: Complete Documentation

- **Project**: Physics-based water distribution network simulation and inverse leak localization
- **Branch audited**: `kevin-test` tracking `origin/kevin-test`
- **Documentation refreshed**: 2026-07-02
- **Status**: Research/prototype grade. The core forward model, inverse solvers, map-backed scenario generation, inverse-diagnostics workflows, sensor-density benchmark scripts, visual-report scripts, result artifacts, and unit tests are present and usable. The project is not yet production packaged, and the current hydraulic assumptions remain simplified.

> Integration note: this archived bundle preserves the `kevin-test` long-form
> documentation. Current integrated claims for the `Cleaned` nonlinear hydraulic
> refinement, Optuna tuning, unknown leak-count selection, PCA signature
> analysis, and stacked reranker work are maintained in
> `docs/PROJECT_GUIDE.md`, with commands in `docs/REPRODUCTION.md` and dated
> decisions in `docs/RESEARCH_LOG.md`.

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Current Branch Snapshot](#2-current-branch-snapshot)
3. [System Overview](#3-system-overview)
4. [Core Theory](#4-core-theory)
5. [Architecture](#5-architecture)
6. [Data, Scenarios, and Results](#6-data-scenarios-and-results)
7. [Core Modules](#7-core-modules)
8. [Algorithms and Workflows](#8-algorithms-and-workflows)
9. [Usage Guide](#9-usage-guide)
10. [Validation and Testing](#10-validation-and-testing)
11. [API Reference](#11-api-reference)
12. [Directory Structure](#12-directory-structure)
13. [Known Limitations](#13-known-limitations)
14. [Next Steps](#14-next-steps)

---

## 1. Executive Summary

P4P is a two-phase water leak localization project.

The forward phase models a water distribution network as a graph of junctions and pipes, solves hydraulic heads and pipe flows with Hazen-Williams physics, and computes a finite-difference sensitivity matrix that maps nodal leak demand to pressure/head changes at sensors.

The inverse phase treats localization as a linearized sparse reconstruction problem:

```text
y = A @ x + noise
```

Where:

- `A` is the leak-to-sensor sensitivity matrix.
- `x` is the nodal leak vector.
- `y` is the pressure residual vector at sensor nodes.

The current branch includes:

- Map-backed Titahi Bay / Gloaming Hill research network generation from public Wellington Water / Porirua City Council GIS layers, with OSM/road-proxy/offline fallbacks.
- Current baseline datasets under `data/current/` for 45-node/8-sensor, 45-node/12-sensor, and 60-node/12-sensor network variants.
- A current full scenario grid under `data/current/sensor_density_full_scenario_grid_v1/` with 16 generated node/sensor-count scenarios across 45, 60, 75, 100, and 150 nodes.
- Current result artifacts under `results/current/`, including model runs, full experiment outputs, research-analysis suites, inverse diagnostics, sensor-placement sweeps, sensor-density grid summaries, engineering metric visual summaries, plots, HTML maps, CSV summaries, and JSON summaries regenerated with engineering-aware localisation metrics.
- OLS, Ridge, LASSO, NNLS, truncated-SVD, lambda-sweep, identifiability, topology, refinement, sensor-placement, demand-uncertainty, regional-search, effective-network, maintenance-priority, regional-refinement-v2, stabilized sensor-placement, and sensor-density analyses.
- A formal `unittest` suite in `tests/` covering solver behavior, LASSO L-curve output, decision metrics, engineering localisation metrics, measurement noise, inverse diagnostics, stabilized sensor-placement helpers, benchmark safety checks, full scenario-grid case expansion, NNLS fallback behavior, and regional-refinement helper logic.

The project should be interpreted as a research system, not an operational utility model. Public GIS geometry is used for realistic context, but sensors and leaks are synthetic/hypothetical, and field verification would be required for real-world asset decisions.

---

## 2. Current Branch Snapshot

### 2.1 Active Top-Level Files

The current branch has these active root-level project files:

| Path | Purpose |
|---|---|
| `network_generator.py` | Synthetic random/scale-free/structured network generation and JSON export. |
| `project_paths.py` | Repository-relative import-path and generated-network path helpers. |
| `requirements.txt` | Runtime dependencies. |
| `pyrightconfig.json` | Type-checking configuration. |
| `tests/*.py` | Formal unit tests runnable with `python -m unittest discover`. |

Important note: older documentation referred to root-level scripts such as `run_forward_model.py`, `generate_core_dataset.py`, `compare_lasso_ridge_classification.py`, and `run_sensor_count_sweep.py`. Those files are not present in the current `kevin-test` checkout. The active equivalents now live under `scripts/`, `misc/`, `inverse-model/experiments/`, and `data/real_life_like/`.

### 2.2 Active Workflow Entry Points

| Entry point | Current role |
|---|---|
| `scripts/generate_realistic_map_network.py` | Main map-backed network generator for Titahi Bay / Gloaming Hill. |
| `data/real_life_like/generate_scenario_from_real.py` | Builds train/test scenario CSVs and sensor sensitivity matrices from a generated real-life-like network folder. |
| `scripts/run_full_experiment.py` | Main full research pipeline: OLS/Ridge/LASSO comparison, diagnostics, effective-network refinement, regional search, node importance, maintenance recommendations, plots, HTML maps, summaries. |
| `scripts/run_research_analysis_suite.py` | Scenario-file analysis suite for identifiability, OLS variants, lambda sweeps, topology, refinement, error maps, sensor sweeps, and demand uncertainty. |
| `scripts/run_inverse_diagnostics.py` | Wrapper for current-dataset OLS-instability, topology/localisation, and effective-network inverse diagnostics. |
| `scripts/diagnostics/analyze_ols_instability.py` | Standalone OLS/null-space/low-residual bad-localisation diagnostic workflow. |
| `scripts/diagnostics/analyze_topology_vs_error.py` | Standalone topology/localisation error analysis entry point. |
| `scripts/diagnostics/analyze_effective_network.py` | Standalone effective-network regional inverse analysis entry point. |
| `scripts/diagnostics/analyze_regional_refinement_v2.py` | Regional-refinement-v2 evaluation with direct-vs-regional baselines and node-56-family diagnostics. |
| `scripts/evaluate_generated_scenarios.py` | Legacy wrapper around `scripts/research_pipeline/legacy_scenario_evaluator.py`. |
| `scripts/benchmarks/run_sensor_density_full_scenario_grid.py` | Generates and analyzes one full network/scenario per node/sensor-count pair for the current grid benchmark. |
| `scripts/benchmarks/create_sensor_density_full_scenario_grid_visuals.py` | Builds scenario-grid visual summary artifacts from sensor-placement strategy tables. |
| `scripts/benchmarks/run_expanded_sensor_density_benchmark.py` | Earlier expanded sensor-density benchmark runner; latest main outputs are archived rather than current. |
| `scripts/visual_reports/create_engineering_metric_visual_summary.py` | Presentation-oriented visual summary over the three current full-experiment result folders. |
| `scripts/visual_reports/create_sensor_density_engineering_metric_visuals.py` | Engineering-metric visual treatment for the full scenario grid. |
| `scripts/create_inverse_diagnostics_presentation_plots.py` | Presentation-oriented inverse-diagnostics plot bundle generator. |
| `misc/run_leak_detection_batch.py` | Legacy end-to-end batch inverse workflow. |
| `inverse-model/experiments/exp_accuracy_sweep.py` | Decision-aware robustness sweep over sensors, noise, leak rates, and leak counts. |
| `inverse-model/experiments/full_experiment.py` | Programmatic full-experiment helper using `ExperimentConfig`. |

Working-tree note at refresh time: `results/current/sensor_density_meeting_readout_20260702/` exists as an untracked local artifact with meeting figures, a notebook, and CSV readouts. It is useful local presentation material but is not treated here as a committed benchmark baseline.

### 2.3 Dependencies

`requirements.txt` currently lists:

- `numpy>=1.26.0`
- `scipy>=1.11.0`
- `networkx>=3.2.0`
- `scikit-learn>=1.4.0`
- `pandas>=2.2.0`
- `requests>=2.31.0`
- `matplotlib>=3.8.0`
- `seaborn>=0.13.0`
- `pillow>=10.0.0`
- `folium>=0.16.0`
- `notebook>=7.0.0`
- `ipython>=8.0.0`

---

## 3. System Overview

The standard research flow is:

```text
Network JSON / GIS-derived network folder
  -> WaterNetwork graph representation
  -> HydraulicSolver baseline solve
  -> SensitivityAnalyzer finite-difference matrix A
  -> Scenario generation: sparse leak vectors x
  -> Sensor measurements: y = A @ x + noise
  -> OLS / Ridge / LASSO / NNLS / TSVD inverse models
  -> Localization metrics, diagnostics, maps, CSVs, JSON summaries
```

Inputs:

- Network topology: `network.json` with nodes, edges, demands, pipe lengths, diameters, roughness, and metadata.
- Scenario CSVs: `train.csv` and `test.csv` containing `demand_*`, `leak_*`, `head_*`, and `head_noisy_*` columns.
- Sensitivity matrix: `sensitivity_A.npy` / `sensitivity_A.csv`.
- Sensor definitions: `sensor_nodes.csv` or `metadata.sensor_nodes`.
- Experiment settings: sensor counts, noise levels, leak counts, lambdas, clustering count, random seed, and output directories.

Outputs:

- Hydraulic outputs: heads, flows, residuals, convergence flags, iteration/function-evaluation counts.
- Sensitivity outputs: `A`, baseline heads, sensor nodes, matrix diagnostics.
- Inverse predictions: per-model leak vectors and top-k node predictions.
- Metrics: graph/geographic/euclidean localization error, residual norm, magnitude error, sparsity, rank, condition number, top-k accuracy, NRMSE, ROC/PR/risk curves.
- Artifacts: CSV tables, JSON summaries, PNG plots, Folium HTML maps, cached `.npy` matrices.

Core assumptions:

- Node `0` is the fixed reference head and demand-imbalance compensating source.
- Demands are positive withdrawals except source compensation.
- Leaks are represented as non-negative extra nodal withdrawal.
- The inverse model uses local linear sensitivity around the baseline operating point.
- Current generated Titahi Bay / Gloaming Hill scenarios are single-source pressure-zone research graphs.

---

## 4. Core Theory

### 4.1 Network Hydraulics

The network is represented as a graph:

- Nodes are junctions/source-equivalent points.
- Edges are pipes.
- Each pipe has length, diameter, and Hazen-Williams roughness.
- Each node has baseline demand.

The incidence matrix `B` has shape `(num_nodes, num_edges)`. The implementation uses `+1` at an edge source and `-1` at its target. The sign convention is internal and is used consistently in continuity residuals.

### 4.2 Hazen-Williams Head Loss

Head loss follows:

```text
h_f = r * |Q|^alpha * sign(Q)
alpha = 1.852
r = 10.67 * C^(-1.852) * L / D^4.87
```

Where:

- `Q` is pipe flow in m3/s.
- `C` is roughness.
- `L` is length in meters.
- `D` is diameter in meters after converting from millimeters.
- `r` is pipe resistance.

Longer pipes, smaller diameters, lower roughness, and larger flows increase head loss.

### 4.3 Continuity

Continuity is:

```text
B @ q = d
```

Where:

- `q` is pipe flow.
- `d` is total nodal demand after adding leaks and source compensation.

### 4.4 Head-Based Solver

The solver fixes `head[0] = 0` and solves for `head[1:]`.

Flow recovery:

```text
Q_ij = sign(h_i - h_j) * (|h_i - h_j| / r_ij)^(1 / alpha)
```

Root problem:

```text
Find h[1:] such that (B @ q(h) - d)[1:] = 0
```

Node `0` is excluded from the equations because it is both the pressure reference and compensating source.

### 4.5 Sensitivity Matrix

For each possible leak node `j`, the finite-difference sensitivity column is:

```text
A[:, j] ~= (heads_with_leak_j_at_epsilon[sensor_nodes] - baseline_heads[sensor_nodes]) / epsilon
```

The current default epsilon in map-backed scenario generation is `1e-5`. The matrix shape is:

```text
(num_sensors, num_nodes)
```

### 4.6 Inverse Solvers

OLS:

```text
min_x ||A x - y||_2
```

Ridge:

```text
min_x ||A x - y||_2^2 + lambda ||x||_2^2
```

LASSO:

```text
min_x ||A x - y||_2^2 + lambda ||x||_1
```

NNLS and active-set candidate refinement are used in analysis/refinement paths when non-negative reconstruction is required. Ridge and LASSO solvers in `inverse-model/solvers/` still apply non-negativity as post-solve clipping, not as a true constrained optimization objective.

---

## 5. Architecture

```text
Generation layer
  network_generator.py
  scripts/generate_realistic_map_network.py
  scripts/generate_real_life_like_network.py
  data/real_life_like/generate_scenario_from_real.py

Forward physics layer
  forward-model-refined/core/hydraulics.py
  forward-model-refined/core/network.py
  forward-model-refined/core/solver.py
  forward-model-refined/core/sensitivity.py

Simulation and utility layer
  forward-model-refined/simulation/measurement.py
  forward-model-refined/utils/loaders.py
  forward-model-refined/utils/plotting.py
  forward-model-refined/utils/plotting_research.py

Inverse-model layer
  inverse-model/solvers/base.py
  inverse-model/solvers/ols.py
  inverse-model/solvers/ridge.py
  inverse-model/solvers/lasso.py
  inverse-model/metrics/__init__.py
  inverse-model/refinement.py
  inverse-model/analysis/*.py

Research orchestration layer
  scripts/run_full_experiment.py
  scripts/run_research_analysis_suite.py
  scripts/run_inverse_diagnostics.py
  scripts/diagnostics/analyze_ols_instability.py
  scripts/diagnostics/analyze_topology_vs_error.py
  scripts/diagnostics/analyze_effective_network.py
  scripts/diagnostics/analyze_regional_refinement_v2.py
  scripts/evaluate_generated_scenarios.py
  scripts/research_pipeline/*.py
  scripts/benchmarks/*.py
  scripts/visual_reports/*.py
  inverse-model/experiments/*.py
  misc/run_leak_detection_batch.py
```

The most important contract between the forward and inverse phases is the explicit sensitivity matrix `A`. Most inverse logic can run without graph internals once it has:

- `A`
- leak truth matrix `x_true`
- sensor measurement matrix `y`
- optional graph/node metadata for distance and visualization metrics

---

## 6. Data, Scenarios, and Results

### 6.1 Current Data Folders

Current branch datasets live under `data/current/`:

| Folder | Network | Sensors | Scenario |
|---|---:|---:|---|
| `data/current/titahi_bay_gloaming_hill_n45_sensors8` | 45 nodes, 61 pipes | 8 | `scenario_2leaks` |
| `data/current/titahi_bay_gloaming_hill_n45_sensors12` | 45 nodes, 61 pipes | 12 | `scenario_2leaks` |
| `data/current/titahi_bay_gloaming_hill_n60_sensors12` | 60 nodes, 81 pipes | 12 | `scenario_2leaks` |
| `data/current/sensor_density_full_scenario_grid_v1/*` | 45, 60, 75, 100, and 150 node generated networks | 6-36 depending on scenario | one `scenario_2leaks` per node/sensor-count pair |

Each network folder contains:

- `network.json`
- `nodes.csv`
- `pipes.csv`
- `sensor_nodes.csv`
- `demand_timeseries.csv`
- `leak_candidates.csv`
- `leak_events.csv`
- `asset_markers.csv`
- `valves_hydrants.csv`
- `metadata.json`
- `validation_summary.json`
- `network_topology.png`
- `network_topology.html`
- `raw_gis/*.geojson`
- `scenario_2leaks/`

Each `scenario_2leaks/` folder contains:

- `train.csv`
- `test.csv`
- `sensor_nodes.csv`
- `baseline_heads.csv`
- `sensitivity_A.npy`
- `sensitivity_A.csv`
- `metadata.json`

The full scenario grid contains these 16 generated datasets:

| Node count | Sensor-count scenarios |
|---:|---|
| 45 | 6, 8, 12, 15 |
| 60 | 8, 12, 16 |
| 75 | 10, 15, 20 |
| 100 | 12, 20, 25 |
| 150 | 18, 30, 36 |

The first four node families use seed `20260606`. The 150-node family uses seed `20260609` in the full-scenario grid because earlier 150-node seed attempts did not meet hydraulic convergence across every sensor-count scenario.

### 6.2 Map-Backed Network Metadata

All three current network variants use these shared metadata assumptions:

- Place: Titahi Bay, Porirua, New Zealand.
- Seed: `20260606`.
- Data source mode: `wellington-water`.
- Pipe geometry source: Wellington Water / PCC 3 Waters GIS water pipes.
- ArcGIS service: `https://gis.wellingtonwater.co.nz/server1/rest/services/Councils/PCC_3_Waters_Underground_Services/MapServer`.
- ArcGIS layers: water pipes `13`, hydrants `6`, valves `7`, reservoirs/tanks `8`, fittings/nodes `12`.
- Preferred source DMA: `Titahi_Bay,Gloaming_Hill`.
- Source node: `0`.
- Source asset: `PCC_PWRS261`.
- Source coordinates: latitude `-41.1073853`, longitude `174.84968369`.
- Source elevation: `89.66 m`.
- Population equivalent: `270`.
- Demand assumption: `225 L/person/day` residential baseline with stochastic node allocation.
- Generated window: `14` days.
- Leak-candidate rate bounds: min `0.002 L/s`, median `0.018 L/s`, max `0.08 L/s`.
- Target event-volume leakage fraction: `0.08`.
- Raw water graph before reduction: `4547` nodes and `2710` edges.
- Largest connected component: `770` nodes and `869` edges.
- Snap tolerance: `1.0 m`.
- Public-data hygiene: derived asset marker CSVs omit SCADA-like tags, exact addresses/location fields, and free-text notes; raw GIS snapshots are retained as provenance only.

Attribute source counts in the generated raw GIS-derived graph:

| Attribute | Real | Computed/Imputed |
|---|---:|---:|
| `length_m` | 2732 | 0 computed |
| `diameter_mm` | 2718 | 14 imputed |
| `material` | 2125 | 607 imputed |
| `install_year` | 1068 | 1664 imputed |
| `geometry` | 2732 | 0 imputed |

### 6.3 Network Validation Summaries

| Dataset | Connected | Nodes | Edges | Sensors | Demand sum | Demand balance | Strict residual | Strict iterations |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| `n45_sensors8` | yes | 45 | 61 | `4,8,9,19,20,28,35,43` | `0.000699227 m3/s` | `-1.0e-9 m3/s` | `3.4880402841226676e-10` | 165 |
| `n45_sensors12` | yes | 45 | 61 | `2,4,8,9,19,20,26,28,35,36,37,43` | `0.000699227 m3/s` | `-1.0e-9 m3/s` | `3.4880402841226676e-10` | 165 |
| `n60_sensors12` | yes | 60 | 81 | `1,3,6,11,16,25,26,29,31,45,47,55` | `0.00070665 m3/s` | `-3.0e-9 m3/s` | `1.4324363863198978e-11` | 215 |

Each current network has:

- `positive_lengths=true`
- `positive_diameters=true`
- strict solver tolerance `1e-6` converged
- project solver tolerance `1e-3` converged
- OSM basemap tiles available
- HTML topology map written
- focused map-backed topology plot refreshed from existing artifacts

### 6.4 Scenario Metadata

All three current scenario folders use:

- Generator: `data/real_life_like/generate_scenario_from_real.py`
- Measurement type: `residual`
- Measurement equation: `head_noisy ~= A @ leak + noise`
- Sensor selection: `network`
- Excluded nodes: `[0]`
- Leak source: `candidates`
- Leak model: `leak_candidates_mapped_to_target_nodes`
- Leak count per sample: `2`
- Noise scale: `0.001`
- Sensitivity epsilon: `1e-5`
- Train samples: `150`
- Test samples: `25`
- Seed: `20260606`

Scenario-specific counts:

| Scenario | Nodes | Sensors | Candidate node count | Candidate sample count | `A` shape |
|---|---:|---:|---:|---:|---|
| `n45_sensors8/scenario_2leaks` | 45 | 8 | 10 | 12 | `(8, 45)` |
| `n45_sensors12/scenario_2leaks` | 45 | 12 | 10 | 12 | `(12, 45)` |
| `n60_sensors12/scenario_2leaks` | 60 | 12 | 15 | 16 | `(12, 60)` |

### 6.5 Current Model-Run Summaries

`results/current/*/model_run/result_info.json` records the legacy generated-scenario model run for each current dataset.

| Dataset | LASSO lambda | Ridge lambda | Lambda range | Lambdas | CV folds | A condition number | Baseline iterations |
|---|---:|---:|---|---:|---:|---:|---:|
| `n45_sensors8` | `1e-6` | `10.0` | `1e-6` to `10.0` | 9 | 2 | `1722.732959876252` | 165 |
| `n45_sensors12` | `1e-6` | `1e-6` | `1e-6` to `10.0` | 9 | 2 | `4688.502442408889` | 165 |
| `n60_sensors12` | `1e-6` | `10.0` | `1e-6` to `10.0` | 9 | 2 | `143864.9415564375` | 215 |

Model-run output files include:

- `summary.csv`
- `result_info.json`
- `result_info.txt`
- `lambda_sweep_lasso.csv`
- `lambda_sweep_ridge.csv`
- `regularization_fit.csv`
- `topology_singular_values.csv`
- `topology_diagnostics.json`
- `multi_leak_metrics.png`
- `metrics_comparison.png`
- `sensitivity_heatmap.png`
- `regularization_lcurve.png`
- `regularization_diagnostics.png`
- `candidate_refinement.csv`
- `candidate_refinement_residuals.png`
- `confusion_matrix_lasso.csv/.png`
- `confusion_matrix_ridge.csv/.png`
- `network_topology.png`
- `example_reconstruction.png`

### 6.6 Current Full-Experiment Summaries

`scripts/run_full_experiment.py` generated current full-experiment results under:

- `results/current/titahi_bay_gloaming_hill_n45_sensors8/full_experiment/`
- `results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/`
- `results/current/titahi_bay_gloaming_hill_n60_sensors12/full_experiment/`

Each current full experiment used:

- `sensor_counts`: the dataset sensor count only.
- `noise_levels`: `[0.0, 0.01]`.
- `leak_counts`: `[1, 2]`.
- `n_trials`: `10`.

The July 2026 regeneration uses engineering-aware ranking:

```text
1. mean_graph_distance, ascending
2. mean_geographic_error_m, ascending
3. within_2_hop_accuracy, descending
4. top_5_accuracy, descending
5. residual_norm, ascending, only as a supporting diagnostic
```

Top-1 is preserved in the tables, but it is no longer the primary selector.

Best-method summaries:

| Dataset | Method | Mean graph distance | Mean geo error | Within 2-hop | Top-5 exact | Top-1 exact | Mean residual norm |
|---|---|---:|---:|---:|---:|---:|---:|
| `n45_sensors8` | Ridge | `2.975` | `444.777 m` | `0.650` | `0.375` | `0.125` | `11.8263` |
| `n45_sensors8` | OLS | `3.050` | `453.222 m` | `0.650` | `0.350` | `0.125` | `4.50e-14` |
| `n45_sensors8` | LASSO | `3.550` | `488.639 m` | `0.525` | `0.300` | `0.200` | `0.1546` |
| `n45_sensors12` | LASSO | `2.575` | `418.911 m` | `0.575` | `0.225` | `0.100` | `0.2183` |
| `n45_sensors12` | Ridge | `2.650` | `361.976 m` | `0.675` | `0.300` | `0.125` | `24.3370` |
| `n45_sensors12` | OLS | `3.050` | `409.596 m` | `0.675` | `0.275` | `0.125` | `2.37e-14` |
| `n60_sensors12` | Ridge | `4.175` | `415.468 m` | `0.525` | `0.300` | `0.100` | `47.8930` |
| `n60_sensors12` | OLS | `4.475` | `419.403 m` | `0.525` | `0.300` | `0.100` | `0.0560` |
| `n60_sensors12` | LASSO | `5.550` | `399.601 m` | `0.400` | `0.325` | `0.150` | `0.3540` |

Best methods under the new ranking:

- `n45_sensors8`: Ridge.
- `n45_sensors12`: LASSO by the primary graph-distance sort, although Ridge has better geographic error, within-2-hop accuracy, and Top-5 exact success. This is a borderline selection and should be discussed as a tradeoff rather than a decisive win.
- `n60_sensors12`: Ridge.

The new metrics change the story most clearly for `n45_sensors12`: the old residual-driven summary selected OLS, but OLS is no longer preferred once exact residual fit is treated as diagnostic rather than localisation quality. OLS remains unstable because it can fit sensor residuals nearly exactly while placing leak mass on distant or physically implausible nodes.

Most important nodes:

| Dataset | Top node-importance nodes |
|---|---|
| `n45_sensors8` | `28, 31, 19, 34, 24` |
| `n45_sensors12` | `28, 31, 19, 34, 24` |
| `n60_sensors12` | `45, 50, 25, 51, 57` |

Top maintenance recommendations:

| Dataset | Top recommended nodes |
|---|---|
| `n45_sensors8` | node `26` inspect manually (`0.5379486815319007`), node `27` monitor, node `20` monitor, node `29` monitor, node `41` monitor |
| `n45_sensors12` | node `26` inspect manually (`0.5497332293804681`), node `13` monitor, node `27` monitor, node `29` monitor, node `2` monitor |
| `n60_sensors12` | node `39` inspect manually (`0.650843547506173`), node `33` inspect manually, node `35` add sensor, node `14` monitor, node `20` monitor |

Effective-network mean graph-error improvement after regeneration:

- `n45_sensors8`: `-3.875`
- `n45_sensors12`: `1.075`
- `n60_sensors12`: `-1.45`

Negative values mean the effective-network refinement was worse on average for the sampled cases and should not be treated as validated improvement.

### 6.7 Current Identifiability Summaries

| Dataset | Matrix shape | Rank | Effective rank | Condition number | Leading singular values |
|---|---|---:|---:|---:|---|
| `n45_sensors8` | `(8, 45)` | 8 | `1.5312928736796698` | `1722.732959876252` | `4979.0666, 223.6815, 103.1576, 69.3115, 58.1629` |
| `n45_sensors12` | `(12, 45)` | 12 | `1.5413891501332517` | `4688.502442408889` | `5936.3174, 256.1004, 115.2246, 77.1378, 58.1784` |
| `n60_sensors12` | `(12, 60)` | 12 | `1.113079801763259` | `143864.9415564375` | `41531.1568, 321.0479, 101.5692, 79.6963, 74.1811` |

Notable identifiability conclusions:

- All matrices are underdetermined because candidate leak nodes exceed sensors.
- Effective rank is low despite full row rank, indicating that most sensitivity energy is concentrated in a small number of modes.
- Many candidate leak nodes have nearly identical sensitivity columns. Examples include `(43,44)`, `(1,5)`, `(12,16)`, `(3,8)`, `(19,22)` in the 45-node datasets and multiple exact/near-exact correlations in the 60-node dataset.
- Node `0` has zero sensitivity because it is the fixed source/reference/compensation node and is excluded from scenario leak candidates.

### 6.8 Current Lambda Sweep Summaries

| Dataset | Model | L-curve lambda | Best engineering lambda | Best mean graph distance | Best mean geo error | Best within 2-hop | Best Top-5 |
|---|---|---:|---:|---:|---:|---:|---:|
| `n45_sensors8` | Ridge | `150.3886946955407` | `8.395578619995104e-05` | `0.80` | `183.284 m` | `0.88` | `0.40` |
| `n45_sensors8` | LASSO | `0.005422221006501581` | `0.0025413430367026337` | `1.44` | `244.184 m` | `0.88` | `0.16` |
| `n45_sensors12` | Ridge | `4.294487988789272e-08` | `1.2999422244132448e-06` | `0.40` | `68.053 m` | `1.00` | `0.60` |
| `n45_sensors12` | LASSO | `0.0037121050090663573` | `0.0011911031332830055` | `1.16` | `199.652 m` | `0.88` | `0.16` |
| `n60_sensors12` | Ridge | `1.5941590374559964` | `15.48365256585496` | `0.52` | `100.512 m` | `0.96` | `0.28` |
| `n60_sensors12` | LASSO | `0.03605471154250499` | `0.00017912844546220022` | `1.36` | `265.415 m` | `0.80` | `0.08` |

Interpretation:

- Reconstruction-oriented residuals and exact Top-1 accuracy are poorly aligned with engineering localisation quality.
- Best engineering lambdas are selected by graph distance first, not by Top-1 or residual.
- Top-1 remains low, but Ridge often achieves strong within-2-hop performance in the scenario-file lambda sweeps, especially with 12 sensors.
- Top-k, within-hop, graph/geographic distance, and maintenance-priority analyses are more informative than only single-node Top-1 accuracy for this branch state.

### 6.9 Current Engineering Metric Visual Summary

`results/current/engineering_metric_visual_summary/` is a presentation-oriented layer over the regenerated full-experiment tables for the three current baseline datasets.

Primary files:

- `visual_summary_report.md`
- `engineering_metric_bundle.csv`
- `engineering_metric_per_case.csv`
- `headline_engineering_scorecard.png`
- `best_method_ranking_triptych.png`
- `localisation_tradeoff_scatter.png`
- `success_curves_by_dataset.png`
- `residual_vs_graph_error_warning.png`
- `best_method_table.png`

Best method by the current engineering ranking:

| Dataset | Best method | Mean graph distance | Mean geographic error | Within 2-hop | Top-5 exact |
|---|---|---:|---:|---:|---:|
| `n45_sensors8` | Ridge | `2.975` | `444.8 m` | `0.650` | `0.375` |
| `n45_sensors12` | LASSO | `2.575` | `418.9 m` | `0.575` | `0.225` |
| `n60_sensors12` | Ridge | `4.175` | `415.5 m` | `0.525` | `0.300` |

Interpretation caveat: `n45_sensors12` selects LASSO by mean graph distance first, but Ridge has better geographic error, within-2-hop success, and Top-5 exact success. Treat this as a tradeoff, not a decisive model victory.

### 6.10 Stabilized Sensor-Placement Summary

`results/current/stabilized_sensor_placement_visual_summary/` summarizes the stabilized sensor-placement sweep after the fixed source/reference node exclusion was enforced.

Primary files:

- `visual_summary_report.md`
- `visual_metric_bundle.csv`
- `deployable_diagnostic_scorecard.csv`
- `historical_vs_stabilized_node0_audit.csv`
- `n60_clean_nnls_selected_rows.csv`
- `node0_audit_historical_vs_stabilized.png`
- `n60_clean_nnls_placement_comparison.png`
- `cross_dataset_clean_nnls_graph_error_heatmap.png`
- `current_clean_vs_scenario_noisy_gap.png`
- `n60_residual_vs_graph_error_all_models.png`
- `n60_node56_family_correlation_vs_error.png`
- `n60_key_rows_topk_scorecard.png`

Headline stabilized findings:

- Stabilized raw rows containing node `0`: `0`.
- Historical rows containing node `0`: `65` for `n60_sensors12`, `45` for `n45_sensors8`, and `70` for `n45_sensors12`.
- `n60_sensors12` current clean NNLS: mean graph error `1.84`, Top-3 any-hit `0.48`.
- `n60_sensors12` best deployable clean NNLS: `degree`, mean graph error `1.72`, Top-3 any-hit `0.52`.
- `n60_sensors12` best diagnostic/oracle clean NNLS: `ambiguity_family_cover`, mean graph error `0.26`, Top-3 any-hit `1.00`.
- `n60_sensors12` current scenario-noisy NNLS: mean graph error `5.08`, Top-3 any-hit `0.08`.

Evidence-class rule:

- `current_reference`: existing/current sensor layout rows.
- `deployable_generated`: generated strategies such as `degree`, `spread`, `random`, `greedy_condition`, and `greedy_rank`.
- `diagnostic_ambiguity_targeted`: ambiguity-specific probes such as `ambiguity_node56`.
- `diagnostic_oracle`: oracle-style probes such as `ambiguity_family_cover`.

Diagnostic/oracle rows are useful for understanding identifiability ceilings, but they are not deployable placement evidence.

### 6.11 Full Scenario Grid Summary

The current full scenario grid is the most complete sensor-density benchmark in the active workspace:

- Data root: `data/current/sensor_density_full_scenario_grid_v1/`
- Result root: `results/current/sensor_density_full_scenario_grid_v1/`
- Manifest: `results/current/sensor_density_full_scenario_grid_v1/scenario_grid_manifest.csv`
- Visual summary: `results/current/sensor_density_full_scenario_grid_v1_visual_summary/visual_summary_report.md`
- Engineering visual summary: `results/current/sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/visual_summary_report.md`

Grid scope:

- Scenario datasets completed: `16`.
- Node counts: `45, 60, 75, 100, 150`.
- Sensor counts: `6, 8, 10, 12, 15, 16, 18, 20, 25, 30, 36`.
- Raw placement rows containing node `0`: `0`.
- Each node/sensor-count pair has its own generated network, current/reference sensor set, scenario files, and sensor-placement analysis outputs.

Current/reference NNLS headline rows:

| Scenario | Current clean mean graph error | Current scenario-noisy mean graph error | Current scenario-noisy Top-3 any-hit |
|---|---:|---:|---:|
| `n45_sensors12` | `0.00` | `1.64` | `0.80` |
| `n60_sensors12` | `1.66` | `5.06` | `0.08` |
| `n75_sensors15` | `0.40` | `1.58` | `0.44` |
| `n100_sensors20` | `2.26` | `3.08` | `0.32` |
| `n150_sensors18` | `3.98` | `8.96` | `0.08` |

Full-grid deployment-oriented conclusions:

- Hardest current/reference scenario-noisy NNLS row: `n150_sensors18`, mean graph error `8.96`, Top-3 any-hit `0.08`.
- Best deployable clean NNLS reaches mean graph error `0.00` and Top-3 any-hit `1.00` in four scenarios: `n45_sensors12`, `n45_sensors15`, `n75_sensors15`, and `n75_sensors20`.
- Best deployable clean NNLS row in the original visual summary: `n45_sensors12` with `spread`, mean graph error `0.00`, Top-3 any-hit `1.00`.
- Largest current scenario-noisy NNLS error: `n150_sensors18`.
- Diagnostic/oracle rows are included in tables but excluded from deployable evidence claims.
- Residual norm is retained as a fit diagnostic only.

Deployable strategy family aggregate from the meeting readout artifact:

| Placement | Evidence class | Rows | Mean graph error | Mean Top-3 any-hit | Mean Top-3 all-hit |
|---|---|---:|---:|---:|---:|
| `current` | `current_reference` | 16 | `1.46` | `0.6475` | `0.4375` |
| `degree` | `deployable_generated` | 16 | `1.27125` | `0.7675` | `0.5075` |
| `random` | `deployable_generated` | 16 | `1.96105` | `0.5962` | `0.32795` |
| `spread` | `deployable_generated` | 16 | `2.04625` | `0.575` | `0.33` |
| `greedy_condition` | `deployable_generated` | 16 | `3.33375` | `0.415` | `0.175` |
| `greedy_rank` | `deployable_generated` | 16 | `3.33375` | `0.415` | `0.175` |

The aggregate favours `degree` on average in this readout, but the scenario-specific tables still show that placement benefit is not universal. Clean alternative-placement rows should not be directly compared with scenario-noisy current rows without preserving the measurement-mode label.

### 6.12 Presentation and Meeting Artifacts

`results/current/inverse_diagnostics_presentation/` contains presentation plots generated from inverse-diagnostics outputs:

- `plot_index.md`
- `task1_observability_rank_vs_unknowns.png`
- `task1_low_residual_vs_localisation.png`
- `task2_sensor_distance_vs_error_clean.png`
- `task2_common_confusions_clean.png`
- `task3_direct_vs_regional_clean.png`
- `task3_accuracy_search_space_tradeoff.png`

At refresh time, `results/current/sensor_density_meeting_readout_20260702/` is present but untracked by git. It contains a meeting notebook, figure guide, nine meeting figures, and CSV readouts derived from the full scenario grid. Treat it as local presentation material unless it is intentionally added to version control.

### 6.13 Archived Expanded Sensor-Density Benchmark

The earlier expanded sensor-density benchmark main run has been archived:

- Data archive: `data/archive/expanded_sensor_density_benchmark_main_v1/`
- Result archive: `results/archive/expanded_sensor_density_benchmark_main_v1/`
- Visual archive: `results/archive/expanded_sensor_density_benchmark_main_v1_visual_summary/`

Archived main-run headline clean NNLS rows:

| Dataset | Current mean error / Top-3 | Best deployable mean error / Top-3 | Best diagnostic/oracle mean error / Top-3 |
|---|---:|---:|---:|
| `n45_sensors12` | `0.02 / 1.00` | `degree` s=12: `0.00 / 1.00` | `ambiguity_family_cover` s=15: `0.00 / 1.00` |
| `n60_sensors12` | `1.84 / 0.48` | `degree` s=16: `1.40 / 0.64` | `ambiguity_family_cover` s=12: `0.26 / 1.00` |
| `n75_sensors15` | `0.68 / 0.96` | `degree` s=20: `0.24 / 1.00` | `ambiguity_family_cover` s=20: `0.16 / 0.96` |
| `n100_sensors20` | `1.92 / 0.32` | `random` s=25: `1.48 / 0.56` | `ambiguity_node56` s=25: `0.68 / 0.96` |
| `n150_sensors30` | `1.72 / 0.76` | `spread` s=36: `0.92 / 0.92` | `ambiguity_family_cover` s=36: `0.88 / 0.84` |

The archived run remains useful historical evidence, but the active current benchmark is `sensor_density_full_scenario_grid_v1`.

---

## 7. Core Modules

### 7.1 `network_generator.py`

Responsibilities:

- Generate synthetic networks independent of GIS.
- Attach pipe lengths, diameters, roughness, material, spatial coordinates, and demand profiles.
- Export loader-compatible JSON files.

Important APIs:

- `NetworkTopologyGenerator.random_network(...)`
- `NetworkTopologyGenerator.scale_free_network(...)`
- `NetworkTopologyGenerator.grid_network(...)`
- `NetworkTopologyGenerator.tree_network(...)`
- `DemandProfileGenerator.choose_source_and_demand_nodes(...)`
- `DemandProfileGenerator.generate_demands(...)`
- `NetworkExporter.to_json(...)`
- `build_connected_topology(args, seed)`

### 7.2 `scripts/generate_realistic_map_network.py`

Responsibilities:

- Query GIS/OSM data.
- Build a reduced local water-main graph.
- Select source and sensor nodes.
- Generate nodes, pipes, demands, leak candidates, leak events, asset markers, maps, metadata, and validation summaries.

Important implementation details:

- `fetch_wellington_water_layers(...)` reads public PCC/Wellington Water ArcGIS layers.
- `fallback_road_proxy(...)` and `build_road_proxy_network(...)` provide non-water-asset fallback generation.
- `reduce_asset_graph_if_needed(...)` reduces the large GIS graph to a target node count.
- `choose_asset_source_node(...)` prefers public reservoir/tank assets matching the requested DMA where available.
- `generate_leak_tables(...)` creates synthetic leak candidates/events from material/age propensity.
- `validate_outputs(...)` checks connectivity, lengths, diameters, demand balance, and solver convergence.

### 7.3 `data/real_life_like/generate_scenario_from_real.py`

Responsibilities:

- Convert a generated real-life-like network folder into inverse-model scenario files.
- Use network-defined sensor nodes when `--sensor-placement network`.
- Compute `sensitivity_A.npy` for the selected sensors.
- Write residual or absolute measurements.

Important APIs:

- `resolve_real_folder(path)`
- `choose_sensor_nodes(num_nodes, sensor_count, placement, rng, exclude_nodes, network_sensor_nodes)`
- `build_sample_row(...)`

Measurement modes:

- `residual`: `head_noisy ~= A @ leak + noise`.
- `absolute`: `head_noisy ~= baseline_head + A @ leak + noise`.

### 7.4 Forward Physics Modules

`forward-model-refined/core/hydraulics.py`:

- `HeadLossModel.compute_resistance_coefficient(...)`
- `HeadLossModel.head_loss(...)`
- `HeadLossModel.head_loss_derivative(...)`
- `ContinuityConstraint.residual(...)`
- `HydraulicEquations.compute_head_loss_vector(...)`
- `HydraulicEquations.compute_head_loss_jacobian(...)`

`forward-model-refined/core/network.py`:

- `WaterNetwork`
- Builds sparse incidence matrix.
- Stores nodes, edges, demands, and pipe params.
- Supports `set_leak_vector(...)`, `get_total_demands()`, `get_incidence_matrix()`, and `from_json(...)`.

`forward-model-refined/core/solver.py`:

- `HydraulicSolver`
- Uses `scipy.optimize.root(method="hybr")`.
- Balances total demand at node `0`.
- Fixes `head[0] = 0`.
- Returns heads, flows, convergence flag, iteration count, residual, and residual compatibility list.

`forward-model-refined/core/sensitivity.py`:

- `SensitivityAnalyzer`
- Computes finite-difference sensitivity matrices.
- `compute_A_cached(...)` currently delegates to `compute_A(...)`; persistent caching is handled by higher-level scripts.

### 7.5 Simulation and Plotting

`forward-model-refined/simulation/measurement.py`:

- `MeasurementModel(sensor_nodes, sigma_abs=0.0, sigma_rel=0.0, sensor_noise_std=0.0, seed=None)`
- Adds deterministic-seed heteroscedastic Gaussian noise to selected sensor readings.

`forward-model-refined/utils/loaders.py`:

- `load_network_from_json(...)`
- `load_network_simple(...)`

`forward-model-refined/utils/plotting.py`:

- `plot_network_topology(...)`
- `plot_heads_comparison(...)`
- `plot_leaks_heatmap(...)`
- `plot_convergence(...)`
- `print_summary(...)`
- Backward-compatible aliases `plot_network(...)` and `plot_heads(...)`.

`forward-model-refined/utils/plotting_research.py`:

- Research plot helpers for L-curves, lambda metrics, model comparison, reconstruction heatmaps, and topology diagnostics.

### 7.6 Inverse Solvers and Metrics

`inverse-model/solvers/base.py`:

- `InverseSolver` abstract base class with `fit(...)`, `solve(...)`, `get_info()`, and `validate_inputs(...)`.

`inverse-model/solvers/ols.py`:

- `OlsSolver(method="lstsq"|"pinv", non_negative=False)`
- Supports batched scenarios.
- Stores matrix rank and condition number during `fit(...)`.

`inverse-model/solvers/ridge.py`:

- `RidgeSolver(...)`
- Supports closed-form or scikit-learn Ridge.
- Supports `solve_with_lambda(...)` and static `solve_closed_form(...)`.

`inverse-model/solvers/lasso.py`:

- `LassoSolver(...)`
- Supports lambda search, column normalization, `solve_with_lambda(...)`, and `compute_l_curve(...)`.

`inverse-model/metrics/__init__.py`:

- `LeakLocalizationMetrics`
- `LeakClassificationMetrics`
- `threshold_sweep(...)`
- `compute_roc_curve(...)`
- `compute_precision_recall_curve(...)`
- `compute_risk_curve(...)`

The localisation metric suite now treats exact-node Top-1 as a strict benchmark rather than the headline result. The primary engineering-aware metrics are:

- Exact-node metrics: `top_1_accuracy`, `top_3_accuracy`, `top_5_accuracy`, and configurable `top_k_accuracy`.
- Graph-distance metrics: `mean_graph_distance`, `median_graph_distance`, `graph_distance_top1`, `min_graph_distance_to_top3`, `min_graph_distance_to_top5`, and within-hop success rates for 1, 2, and 3 hops.
- Geographic-distance metrics: `mean_geographic_error_m`, `median_geographic_error_m`, `geographic_distance_top1_m`, `min_geographic_distance_to_top3_m`, `min_geographic_distance_to_top5_m`, and within-distance success rates for 25 m, 50 m, 100 m, and 250 m.
- Inspection-cost metrics: ranked inspection nodes until the first hit, inspection success at 3/5/10 nodes, and average graph/geographic search radius from the top prediction.
- Multi-leak metrics: best-matching graph/geographic distances between true leaks and ranked predictions, leak-level recall at k, and scenario-level success at k. Scenario-level success is intentionally stricter because all true leaks must be covered.

Interpretation:

- `top_1_accuracy` answers whether the exact true node is the single highest-ranked prediction. This is useful for comparability but too strict for highly correlated neighbouring nodes.
- `top_3_accuracy` and `top_5_accuracy` answer whether the true leak set is contained in a short ranked candidate list. These are best read as dispatch shortlist metrics.
- Within-hop accuracy gives credit when the top prediction is in the correct local network neighbourhood. `within_2_hop_accuracy` is the main regional success metric because inspecting adjacent pipes/nodes is realistic for maintenance crews.
- Geographic error in metres connects graph predictions to field inspection effort and asset geography.

### 7.7 Research Pipeline Modules

`scripts/research_pipeline/common.py`:

- `NetworkData`
- `load_network_data(...)`
- `choose_sensor_nodes(...)`
- `compute_or_load_full_sensitivity(...)`
- `build_measurements(...)`
- `simulate_leaks(...)`
- graph/euclidean/geographic distance helpers

`scripts/research_pipeline/inverse_solvers.py`:

- Lightweight research OLS/Ridge/LASSO wrappers returning `SolverResult`.
- `solve_all_methods(...)` returns OLS, Ridge, and LASSO for one measurement vector.

`scripts/research_pipeline/diagnostics.py`:

- Matrix rank, singular values, condition number, effective rank, and plots.

`scripts/research_pipeline/effective_network.py`:

- Geographic/topology clustering.
- Reduced-matrix solving and full-node refinement from cluster solutions.

`scripts/research_pipeline/regional_search.py`:

- Recursive regional search using clustered candidate subsets.

`scripts/research_pipeline/node_importance.py`:

- Sensitivity/centrality-based node importance scoring and outputs.

`scripts/research_pipeline/maintenance_strategy.py`:

- Combines model results and node importance into maintenance recommendation rows.

`scripts/research_pipeline/research_analysis.py`:

- Shared scenario-file analysis helpers for singular diagnostics, OLS variants, Ridge/LASSO/NNLS/TSVD solving, prediction metrics, and graph loading.

`scripts/research_pipeline/sensor_placement.py`:

- Placement candidate filtering with fixed source/reference node `0` excluded.
- Strategy labelling via `placement_evidence_class(...)`.
- Generated placement strategies: random, degree, greedy condition, greedy rank, spread, ambiguity-node targeting, and ambiguity-family cover.
- Solver wrappers for NNLS, Ridge, clipped/raw pseudoinverse OLS, and truncated SVD in the sensor-placement sweep.
- Per-placement metrics including graph localisation error, Top-k any/all hit rates, residual norm, prediction sparsity, nearest-sensor distances, and node-56-family ambiguity metrics.

`scripts/research_pipeline/ols_instability_analysis.py`:

- OLS/null-space diagnostics, singular-value tables, low-residual bad-localisation examples, and per-sample failure metrics.

`scripts/research_pipeline/topology_localisation_analysis.py`:

- Joins graph-topology metrics with localisation error and common confusion patterns.

`scripts/research_pipeline/effective_network_deep_analysis.py`:

- Region-level sensitivity construction, grouped inverse solving, direct-vs-regional comparisons, search-space reduction, and region assignment outputs.

### 7.8 Benchmark and Visual-Report Modules

`scripts/benchmarks/run_sensor_density_full_scenario_grid.py`:

- Defines the full scenario grid plans for 45, 60, 75, 100, 150, 200, 300, and 770 nodes.
- Current main phase covers 45, 60, 75, 100, and 150 nodes.
- Builds network generation, scenario generation, and sensor-placement analysis commands for each node/sensor-count pair.
- Writes a scenario-grid manifest with actual network seed and stage status.

`scripts/benchmarks/create_sensor_density_full_scenario_grid_visuals.py`:

- Loads `sensor_placement_strategy_summary.csv` and `sensor_sweep_summary.csv` from every grid scenario.
- Builds scorecards separating current, deployable, and diagnostic/oracle rows.
- Writes grid heatmaps, residual-vs-error diagnostics, node-0 audit, and CSV bundles.

`scripts/benchmarks/run_expanded_sensor_density_benchmark.py` and `scripts/benchmarks/create_expanded_sensor_density_visuals.py`:

- Earlier expanded benchmark workflow now represented by archived outputs.
- Still useful for reproducing the archived `expanded_sensor_density_benchmark_main_v1` evidence.

`scripts/visual_reports/create_engineering_metric_visual_summary.py`:

- Loads the three current full-experiment folders and writes full-experiment engineering scorecards and ranking visuals.

`scripts/visual_reports/create_sensor_density_engineering_metric_visuals.py`:

- Applies the engineering-metric visual style to the full scenario grid.

`scripts/create_inverse_diagnostics_presentation_plots.py`:

- Builds simplified presentation plots from inverse-diagnostics outputs.

---

## 8. Algorithms and Workflows

### 8.1 Forward Solve

```text
Input: WaterNetwork, baseline demands, optional leaks

1. Copy demands.
2. Add leak vector if supplied.
3. If total demand is not balanced, adjust node 0.
4. Fix head[0] = 0.
5. Solve continuity residuals for nodes 1..n-1.
6. Recover pipe flows from head differences using inverse Hazen-Williams.
7. Compute continuity and energy residuals.
8. Mark converged only if SciPy succeeds and residual < tolerance.
```

### 8.2 Sensitivity Matrix Computation

```text
Input: solver, demand vector, optional baseline leaks, sensor nodes, epsilon

1. Solve baseline hydraulics.
2. For every candidate node j:
   a. Add epsilon leak at j.
   b. Solve hydraulics.
   c. Compute sensor head difference divided by epsilon.
   d. Store as A[:, j].
3. Return A, sensor nodes, baseline heads, baseline solution, epsilon.
```

### 8.3 Map-Backed Network Generation

```text
1. Parse place, bbox, target nodes, sensor count, population, leak settings, source preferences.
2. Fetch Wellington Water/PCC GIS layers when requested and available.
3. Build water-main graph from GIS lines.
4. Snap nearby endpoints and choose the largest connected component.
5. Select preferred source asset, usually PCC_PWRS261 for the current Gloaming Hill / Titahi Bay graph.
6. Reduce graph to requested target node count.
7. Assign node coordinates/elevations/demands and pipe attributes.
8. Choose topology-aware sensors.
9. Generate leak candidates and event markers.
10. Export network/scenario support files, maps, raw provenance snapshots, metadata, and validation summary.
```

### 8.4 Scenario Generation From Real-Life-Like Networks

```text
1. Resolve the input network folder.
2. Load network.json, demand_timeseries.csv, leak_events.csv, and leak_candidates.csv.
3. Select sensor nodes from network metadata or fallback rules.
4. Average the generated demand time series into one baseline demand vector.
5. Compute A at selected sensors.
6. Sample two leak candidates per row in the current scenarios.
7. Jitter candidate leak rates by Normal(1.0, 0.08).
8. Build residual measurements with y = A @ x + noise.
9. Write train/test CSVs, sensor_nodes.csv, baseline_heads.csv, sensitivity_A.npy/csv, and metadata.json.
```

### 8.5 Full Research Experiment

`scripts/run_full_experiment.py` does the following:

```text
1. Load network JSON into NetworkData.
2. Compute or load full all-node sensitivity.
3. Compute node importance and save ranked outputs.
4. Build geographic and topology cluster maps.
5. For each sensor count:
   a. Select sensors.
   b. Slice A.
   c. For each noise level:
      i. Save singular-value and L-curve diagnostics.
      ii. For each leak count:
          - Simulate leak vectors.
          - Build measurements.
          - Solve with OLS, Ridge, LASSO.
          - Compute exact Top-k, graph-distance, geographic-distance, inspection-cost, multi-leak matching, residual, sparsity, and magnitude metrics.
          - Plot first-trial overlays and HTML map outputs.
          - Run effective-network and regional-search cases for early trials.
6. Save comparison, diagnostics, effective-network, regional-search, LASSO-failure, node-importance, and maintenance tables.
7. Save graph-distance distribution, geographic-error distribution, within-hop success, inspection success, and Top-k success plots.
8. Save summary JSON with best method, worst cases, important nodes, and maintenance recommendations.
```

### 8.6 Research Analysis Suite

`scripts/run_research_analysis_suite.py` consumes an existing scenario folder and can run:

- `identifiability`: rank, condition number, effective rank, singular values, column norms, column correlations, least/most observable nodes.
- `ols`: pseudoinverse, clipped pseudoinverse, NNLS, Ridge reference, and truncated-SVD variants.
- `lambda`: Ridge and LASSO sweeps over a logarithmic lambda grid, selecting best engineering lambdas by graph distance, geographic error, within-hop accuracy, Top-5, then residual.
- `topology`: graph centrality and observability/error overlays.
- `refinement`: Ridge/LASSO candidate-set residual refinement for `k in {3,5,10}` and leak counts `{1,2}`.
- `maps`: confusion heatmap, node error frequency, top-k success map, example true-vs-predicted map.
- `sensor`: current/reference, random, degree, greedy-condition, greedy-rank, spread, ambiguity-node, and ambiguity-family-cover placement comparisons, with evidence-class labels and fixed-source node exclusion.
- `demand`: recomputes sensitivity under demand perturbation levels and compares model robustness. Non-converged hydraulic perturbations are retained as `demand_converged = 0` rows rather than aborting the suite.

### 8.7 Inverse Diagnostics Wrapper

`scripts/run_inverse_diagnostics.py` coordinates three current-dataset diagnostic stages:

```text
1. OLS instability:
   - matrix rank/nullity
   - singular-value decay
   - low-residual poor-localisation examples
   - raw/clipped OLS, TSVD, Ridge, and LASSO comparisons
2. Topology/localisation:
   - node topology metrics
   - nearest-sensor distance
   - repeated confusion patterns
   - topology/error correlations
3. Effective-network:
   - region assignments
   - reduced sensitivity matrices
   - direct-vs-regional inverse comparisons
   - search-space reduction metrics
```

The wrapper writes per-dataset outputs under `results/current/<dataset>/inverse_diagnostics/` and a cross-dataset summary at `results/current/inverse_diagnostics_summary.md`.

### 8.8 Sensor-Density Full Scenario Grid

`scripts/benchmarks/run_sensor_density_full_scenario_grid.py` creates one complete generated network and scenario per node/sensor-count pair:

```text
1. Select grid cases from the phase plan.
2. Generate a map-backed network from the local GIS snapshot.
3. Generate `scenario_2leaks` with network-defined sensors.
4. Run the scenario analysis suite's `sensor` stage.
5. Keep generated placements free of node 0.
6. Label rows by evidence class: current, deployable, diagnostic-targeted, or diagnostic-oracle.
7. Write per-scenario sensor placement tables and a grid manifest.
8. Build visual summaries from the resulting strategy tables.
```

The current main grid covers 16 cases from `n45_sensors6` through `n150_sensors36`. It is better evidence for sensor-density trends than the earlier expanded benchmark because each sensor count has its own generated scenario rather than reusing a single reference scenario for multiple sensor counts.

### 8.9 Visual Summary Generation

Visual-report scripts do not change model results. They read CSV/JSON outputs and produce presentation-focused bundles:

- `scripts/visual_reports/create_engineering_metric_visual_summary.py`: three baseline full-experiment scorecards and method-ranking figures.
- `scripts/visual_reports/create_sensor_density_engineering_metric_visuals.py`: engineering-metric scorecards for the full scenario grid.
- `scripts/benchmarks/create_sensor_density_full_scenario_grid_visuals.py`: node/sensor-grid heatmaps, scorecards, node-0 audit, and residual-vs-localisation diagnostics.
- `scripts/create_inverse_diagnostics_presentation_plots.py`: simplified task-oriented inverse-diagnostics figures.

---

## 9. Usage Guide

### 9.1 Install Dependencies

```bash
python3 -m pip install -r requirements.txt
```

### 9.2 Run Unit Tests

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```

### 9.3 Generate a Current Map-Backed Network

Example matching the current 45-node/12-sensor branch data:

```bash
python3 scripts/generate_realistic_map_network.py \
  --data-source wellington-water \
  --place "Titahi Bay, Porirua, New Zealand" \
  --target-nodes 45 \
  --sensor-count 12 \
  --population 270 \
  --leak-candidate-count 12 \
  --true-leak-count 4 \
  --target-leakage-fraction 0.08 \
  --candidate-leak-rate-min-lps 0.002 \
  --candidate-leak-rate-median-lps 0.018 \
  --candidate-leak-rate-max-lps 0.08 \
  --preferred-source-dma Titahi_Bay,Gloaming_Hill \
  --seed 20260606 \
  --make-html \
  --output-dir data/current/titahi_bay_gloaming_hill_n45_sensors12
```

### 9.4 Generate a Scenario From a Current Network

```bash
python3 data/real_life_like/generate_scenario_from_real.py \
  --real-folder data/current/titahi_bay_gloaming_hill_n45_sensors12 \
  --out-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --train-samples 150 \
  --test-samples 25 \
  --leak-count 2 \
  --sensor-count 12 \
  --sensor-placement network \
  --leak-source candidates \
  --exclude-source \
  --measurement-type residual \
  --epsilon 1e-5 \
  --seed 20260606
```

### 9.5 Run the Full Research Pipeline

```bash
python3 scripts/run_full_experiment.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --n_trials 10 \
  --sensor_counts 12 \
  --noise_levels 0.0 0.01 \
  --leak_counts 1 2 \
  --seed 20260606 \
  --results_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/tables \
  --figures_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/figures \
  --html_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/html \
  --cache_dir results/current/titahi_bay_gloaming_hill_n45_sensors12/full_experiment/cache
```

### 9.6 Run the Scenario Research Analysis Suite

```bash
python3 scripts/run_research_analysis_suite.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis \
  --only all \
  --seed 20260606
```

Useful reduced runs:

```bash
python3 scripts/run_research_analysis_suite.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis \
  --only identifiability,lambda,topology \
  --skip-sensor-sweep \
  --skip-demand-uncertainty
```

### 9.7 Run Legacy Generated-Scenario Evaluation

```bash
python3 scripts/evaluate_generated_scenarios.py \
  --network data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n45_sensors12/model_run
```

`scripts/evaluate_generated_scenarios.py` is a wrapper around `scripts/research_pipeline/legacy_scenario_evaluator.py`.

### 9.8 Generate Synthetic Non-GIS Networks

```bash
python3 network_generator.py \
  --type random \
  --nodes 15 \
  --edges 0.3 \
  --demand-type random \
  --seed 42
```

```bash
python3 network_generator.py \
  --type scale-free \
  --nodes 20 \
  --edges 3 \
  --demand-type peak-valley \
  --seed 42
```

### 9.9 Run Decision-Aware Accuracy Sweep

```bash
python3 inverse-model/experiments/exp_accuracy_sweep.py \
  --networks-dir data/current \
  --sensor-counts 4,8,all \
  --noise-levels 0,0.01,0.02,0.05 \
  --output-dir results/current/manual_accuracy_sweep
```

Check the script help before using it with a new folder layout:

```bash
python3 inverse-model/experiments/exp_accuracy_sweep.py --help
```

### 9.10 Run Inverse Diagnostics

All current baseline datasets:

```bash
python3 scripts/run_inverse_diagnostics.py \
  --make-plots \
  --overwrite
```

Single OLS-instability run:

```bash
python3 scripts/diagnostics/analyze_ols_instability.py \
  --network data/current/titahi_bay_gloaming_hill_n60_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n60_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n60_sensors12/inverse_diagnostics/ols_instability \
  --models ols_pinv_raw,ols_pinv_clipped,tsvd,ridge,lasso \
  --make-plots \
  --overwrite
```

### 9.11 Run Stabilized Sensor-Placement Analysis

Example for the n60 stress dataset:

```bash
python3 scripts/run_research_analysis_suite.py \
  --network data/current/titahi_bay_gloaming_hill_n60_sensors12/network.json \
  --scenario-dir data/current/titahi_bay_gloaming_hill_n60_sensors12/scenario_2leaks \
  --output-dir results/current/titahi_bay_gloaming_hill_n60_sensors12/inverse_diagnostics \
  --only sensor \
  --sensor-output-subdir stabilized_sensor_placement_sweep \
  --sensor-counts current \
  --placements current,random,degree,greedy_condition,greedy_rank,spread,ambiguity_node56,ambiguity_family_cover \
  --random-repeats 50 \
  --sensor-models nnls,ridge,tsvd_k8_clipped,ols_pinv_raw,ols_pinv_clipped \
  --sensor-measurement-modes clean,scenario_noisy
```

Generated placement rows exclude node `0`; current-reference rows are retained for comparison and explicitly labelled.

### 9.12 Run the Full Scenario Grid

Dry run the current main grid command plan:

```bash
python3 scripts/benchmarks/run_sensor_density_full_scenario_grid.py \
  --phase main \
  --dry-run
```

Run one selected pair:

```bash
python3 scripts/benchmarks/run_sensor_density_full_scenario_grid.py \
  --phase main \
  --node-sensor-pairs 75:10 \
  --version sensor_density_full_scenario_grid_v1
```

Regenerate the grid visual summaries from existing results:

```bash
python3 scripts/benchmarks/create_sensor_density_full_scenario_grid_visuals.py \
  --results-root results/current/sensor_density_full_scenario_grid_v1 \
  --output-dir results/current/sensor_density_full_scenario_grid_v1_visual_summary
```

### 9.13 Regenerate Presentation Visual Summaries

Full-experiment engineering metric visuals:

```bash
python3 scripts/visual_reports/create_engineering_metric_visual_summary.py \
  --results-root results/current \
  --output-dir results/current/engineering_metric_visual_summary
```

Full scenario-grid engineering metric visuals:

```bash
python3 scripts/visual_reports/create_sensor_density_engineering_metric_visuals.py \
  --results-root results/current/sensor_density_full_scenario_grid_v1 \
  --output-dir results/current/sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary
```

Inverse-diagnostics presentation plots:

```bash
python3 scripts/create_inverse_diagnostics_presentation_plots.py
```

---

## 10. Validation and Testing

### 10.1 Formal Unit Tests

The current formal test files are:

| File | Coverage |
|---|---|
| `tests/test_ols_solver.py` | `OlsSolver` full-rank recovery and pseudoinverse behavior for underdetermined systems. |
| `tests/test_lasso_l_curve.py` | `compute_l_curve(...)` row count and output fields. |
| `tests/test_decision_metrics.py` | ROC, precision-recall, and risk curve threshold behavior. |
| `tests/test_measurement_model.py` | Measurement noise reproducibility and deterministic per-sensor variability. |
| `tests/test_engineering_localisation_metrics.py` | Exact, within-hop, geographic, inspection, multi-leak, disconnected-graph, and missing-coordinate engineering metrics. |
| `tests/test_inverse_diagnostics.py` | Entropy effective rank, reduced sensitivity matrices, topology metric schema, and smoke tests for OLS-instability, topology/error, and effective-network diagnostics on tiny scenarios. |
| `tests/test_research_stabilization.py` | Sensor-placement candidate exclusion, evidence-class labels, package import stabilization, expanded/full-grid benchmark safety, NNLS fallback behavior, and regional-refinement helper summaries. |

Run:

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
```

### 10.2 Script-Level Validation

The current map-backed generated datasets also have validation artifacts:

- `data/current/*/validation_summary.json`
- `data/current/*/network_topology.png`
- `data/current/*/network_topology.html`
- `results/current/*/research_analysis/identifiability/identifiability_summary.json`
- `results/current/*/model_run/result_info.json`
- `results/current/*/full_experiment/tables/research_pipeline_run_summary.json`
- `results/current/*/inverse_diagnostics/*/*.csv`
- `results/current/stabilized_sensor_placement_visual_summary/*.csv`
- `results/current/sensor_density_full_scenario_grid_v1/scenario_grid_manifest.csv`
- `results/current/sensor_density_full_scenario_grid_v1_visual_summary/*.csv`
- `results/current/sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/*.csv`

Healthy current-network signals:

- Network is connected.
- Pipe lengths and diameters are positive.
- Demand balance is near zero after source compensation.
- Strict hydraulic solve at tolerance `1e-6` converges.
- Scenario `A` shape matches `(num_sensors, num_nodes)`.
- Matrix rank equals sensor count for current scenario matrices, but effective rank remains low.
- Generated sensor-placement rows exclude fixed source/reference node `0`.
- Diagnostic/oracle rows remain separated from deployable-generated rows in scorecards.
- Residual norm is kept as a diagnostic and not used as the headline localisation metric.

---

## 11. API Reference

### `WaterNetwork(nodes, edges, demands, params)`

Graph-backed network representation with:

- `nodes`
- `edges`
- `demands`
- `params`
- `num_nodes`
- `num_edges`
- `B`
- `id_to_index`

Important methods:

- `set_leak_vector(leak_vector)`
- `get_total_demands()`
- `get_incidence_matrix()`
- `from_json(json_path)`

### `HydraulicSolver(network, max_iterations=200, tolerance=1e-3, relax=0.4)`

Forward hydraulic solver.

Important method:

- `solve(demands, leaks=None) -> dict`

Returns:

- `heads`
- `flows`
- `converged`
- `iterations`
- `residual`
- `residuals`

### `SensitivityAnalyzer(solver, epsilon=1e-5)`

Finite-difference leak sensitivity builder.

Important methods:

- `compute_A(demands, baseline_leaks=None, sensor_nodes=None) -> dict`
- `compute_A_cached(...) -> dict`
- `analytical_sensitivity_test(...) -> dict`

### `MeasurementModel(sensor_nodes, sigma_abs=0.0, sigma_rel=0.0, sensor_noise_std=0.0, seed=None)`

Sensor measurement simulator.

Important method:

- `measure(heads, seed=None) -> np.ndarray`

Noise scale:

```text
sigma = sigma_abs + sigma_rel * abs(signal)
```

Optional `sensor_noise_std` multiplies the per-sensor scale.

### `OlsSolver(method="lstsq", non_negative=False, name="OLS")`

OLS inverse solver.

Important methods:

- `fit(A, y_train, val_data=None) -> dict`
- `solve(A, y) -> np.ndarray`
- `solve_with_diagnostics(A, y) -> tuple[np.ndarray, dict]`

### `RidgeSolver(...)`

Ridge inverse solver.

Important methods:

- `fit(A, y_train, val_data=None) -> dict`
- `solve(A, y) -> np.ndarray`
- `solve_with_lambda(A, y, lambda_) -> np.ndarray`
- `solve_closed_form(A, y, lambda_) -> np.ndarray`

### `LassoSolver(...)`

LASSO inverse solver.

Important methods:

- `fit(A, y_train, val_data=None) -> dict`
- `solve(A, y) -> np.ndarray`
- `solve_with_lambda(A, y, lambda_) -> np.ndarray`
- `compute_l_curve(A, y, lambdas) -> list[dict]`

### `LeakLocalizationMetrics`

Important methods:

- `top_k_accuracy(x_true, x_pred, k=3)`
- `localization_error(x_true, x_pred)`
- `l2_error(x_true, x_pred)`
- `normalized_rmse(y_true, y_pred)`
- `sparsity(x, threshold=1e-6)`
- `engineering_metrics(x_true, x_pred, graph=None, coordinates=None, geographic_coordinates=None, node_ids=None, top_ks=(1,3,5), configurable_k=5)`
- `all_metrics(x_true, x_pred, A, y_true=None, graph=None, coordinates=None, geographic_coordinates=None, node_ids=None, top_k=5)`

`all_metrics(...)` preserves legacy keys such as `l2_error`, `localization_error`, `top_1_accuracy`, `top_3_accuracy`, `top_5_accuracy`, `sparsity_pred`, and `nrmse`, while adding graph/geographic/inspection/multi-leak metrics when graph or coordinate context is supplied.

### Decision Metrics

Important functions/classes:

- `LeakClassificationMetrics`
- `threshold_sweep(...)`
- `compute_roc_curve(...)`
- `compute_precision_recall_curve(...)`
- `compute_risk_curve(...)`

### Candidate Refinement

`inverse-model/refinement.py`:

- `preprocess_sensor_space(A, *sensor_arrays, method="none"|"demean")`
- `refine_candidates(A, y, x_pred, k, leak_count=1, non_negative=True, source_model="model")`
- `refine_prediction_dict(A, y, predictions, k, leak_count=1, non_negative=True)`
- `candidate_trials_to_rows(trials)`

### Sensor-Placement Helpers

`scripts/research_pipeline/sensor_placement.py`:

- `sensor_placement_candidates(full_count, fixed_reference_node=0)`
- `placement_evidence_class(placement)`
- `parse_sensor_counts_for_sweep(text, full_count, current_count)`
- `choose_greedy(A_all, candidates, count, mode)`
- `choose_spread(graph, candidates, count, seed)`
- `choose_ambiguity_reduction(A_all, candidates, count, node56_family, target=56)`
- `choose_ambiguity_family_cover(graph, candidates, count, node56_family, target=56, seed=42)`
- `solve_sensor_model(A, y, model, ridge_alpha, lasso_alpha)`
- `model_localisation_metrics(...)`
- `run_sensor(...)`

Important invariant: generated placement helpers must not reintroduce node `0`, the fixed source/reference node. Tests cover this policy.

### Research Diagnostics Helpers

`scripts/research_pipeline/research_analysis.py`:

- `singular_diagnostics(A, tol=1e-10)`
- `top_correlated_pairs(corr, node_ids, n=25)`
- `solve_ridge(A, y, alpha, non_negative=True)`
- `solve_lasso(A, y, alpha, non_negative=True, max_iter=50000)`
- `solve_nnls_batch(A, y, maxiter=None)`
- `solve_truncated_svd(A, y, rank)`
- `prediction_metrics(...)`
- `prediction_rows(...)`
- `load_network_graph(network_path)`

`scripts/research_pipeline/effective_network_deep_analysis.py`:

- `build_reduced_sensitivity_matrix(A, network, node_to_cluster, aggregation)`

`scripts/diagnostics/analyze_regional_refinement_v2.py`:

- `_node56_family(node_ids, corr, threshold, explicit_nodes=None)`
- `_summarise(per_sample, dataset, node56_family)`

---

## 12. Directory Structure

Current important tree:

```text
P4P/
├── docs/
│   ├── COMPLETE_DOCUMENTATION.md
│   ├── TITAHI_BAY_PUBLIC_SOURCE_REVIEW.md
│   ├── deep-research-report.md
│   ├── research_pipeline.md
│   └── water-leak-localization-research.md
├── data/
│   ├── archive/
│   ├── current/
│   │   ├── titahi_bay_gloaming_hill_n45_sensors8/
│   │   ├── titahi_bay_gloaming_hill_n45_sensors12/
│   │   ├── titahi_bay_gloaming_hill_n60_sensors12/
│   │   └── sensor_density_full_scenario_grid_v1/
│   ├── previous_generated/
│   └── real_life_like/
│       └── generate_scenario_from_real.py
├── forward-model-refined/
│   ├── core/
│   │   ├── hydraulics.py
│   │   ├── network.py
│   │   ├── sensitivity.py
│   │   └── solver.py
│   ├── simulation/
│   │   └── measurement.py
│   └── utils/
│       ├── loaders.py
│       ├── plotting.py
│       └── plotting_research.py
├── inverse-model/
│   ├── analysis/
│   │   ├── lambda_sweep.py
│   │   ├── measurements.py
│   │   ├── model_evaluator.py
│   │   ├── scenario_generation.py
│   │   ├── sensor_selection.py
│   │   └── topology_diagnostics.py
│   ├── experiments/
│   │   ├── exp_accuracy_sweep.py
│   │   └── full_experiment.py
│   ├── metrics/
│   │   └── __init__.py
│   ├── notebooks/
│   ├── refinement.py
│   └── solvers/
│       ├── base.py
│       ├── lasso.py
│       ├── ols.py
│       └── ridge.py
├── misc/
│   └── run_leak_detection_batch.py
├── results/
│   ├── archive/
│   ├── current/
│   │   ├── engineering_metric_visual_summary/
│   │   ├── inverse_diagnostics_presentation/
│   │   ├── sensor_density_full_scenario_grid_v1/
│   │   ├── sensor_density_full_scenario_grid_v1_visual_summary/
│   │   ├── sensor_density_full_scenario_grid_v1_engineering_metric_visual_summary/
│   │   ├── stabilized_sensor_placement_visual_summary/
│   │   ├── titahi_bay_gloaming_hill_n45_sensors8/
│   │   ├── titahi_bay_gloaming_hill_n45_sensors12/
│   │   └── titahi_bay_gloaming_hill_n60_sensors12/
│   └── previous_generated/
├── scripts/
│   ├── analyze_effective_network.py
│   ├── analyze_ols_instability.py
│   ├── analyze_regional_refinement_v2.py
│   ├── analyze_topology_vs_error.py
│   ├── benchmarks/
│   ├── create_inverse_diagnostics_presentation_plots.py
│   ├── generate_real_life_like_network.py
│   ├── generate_realistic_map_network.py
│   ├── evaluate_generated_scenarios.py
│   ├── run_inverse_diagnostics.py
│   ├── run_full_experiment.py
│   ├── run_research_analysis_suite.py
│   ├── research_pipeline/
│   └── visual_reports/
├── tests/
│   ├── test_decision_metrics.py
│   ├── test_engineering_localisation_metrics.py
│   ├── test_inverse_diagnostics.py
│   ├── test_lasso_l_curve.py
│   ├── test_measurement_model.py
│   ├── test_ols_solver.py
│   └── test_research_stabilization.py
├── network_generator.py
├── project_paths.py
├── pyrightconfig.json
└── requirements.txt
```

---

## 13. Known Limitations

### 13.1 Hydraulic Model

- Node `0` is hardcoded as both fixed head and demand-imbalance compensator.
- Absolute pressures are relative to the reference head; there is no full reservoir/tank boundary-condition model.
- Pumps, valves, tanks, pressure-dependent demand, and multi-source fixed-head behavior are not modeled.
- The solver uses dense incidence internally, which limits scalability.
- `relax` is retained for compatibility but is not central to the current `scipy.optimize.root` solve path.

### 13.2 Sensitivity and Identifiability

- Sensitivity is local to the baseline operating point.
- Large leaks can violate the linear approximation.
- Current matrices are underdetermined and highly correlated.
- Effective ranks are low, especially in the 60-node/12-sensor case.
- Many nodes are indistinguishable from current sensor layouts.
- `SensitivityAnalyzer.compute_A_cached(...)` is not a true persistent cache.

### 13.3 Inverse Modeling

- Non-negativity is often post-solve clipping, not constrained optimization.
- OLS can produce near-zero residuals while being physically/localization-wise unstable.
- Exact-node Top-1 performance is weak in current scenario-file lambda sweeps.
- Ridge is smoother but can spread mass across many nodes.
- Top-1 node localization is too strict for highly correlated sensor responses; graph distance, geographic distance, within-hop success, Top-3/Top-5, and maintenance-priority analyses are more useful.

### 13.4 Engineering-Aware Metric Limitations

- Graph distance treats all hops equally, even though real pipe lengths, access constraints, valves, and road layouts vary.
- Geographic distance is straight-line distance between node coordinates, not walking/driving distance or pipe-trace distance.
- Within-hop tolerances are decision-support thresholds, not physical guarantees that the correct asset segment is reachable or isolated.
- Inspection-count metrics assume crews inspect ranked candidate nodes in model order and that exact node IDs correspond to actionable field assets.
- Multi-leak best matching evaluates coverage of true leak nodes by ranked predictions, but it does not prove that simultaneous leak rates are hydraulically identifiable.
- Missing coordinates or disconnected graph components are handled gracefully, but resulting NaN or infinite distances should be interpreted as data/model limitations rather than model successes.
- Residual norm can be near zero for poor localisation rows and must remain a fit diagnostic, not the headline success metric.

### 13.5 Data Realism

- Public GIS data gives expected asset locations only and is not construction/operations grade.
- Sensors are hypothetical topology-aware placements, not known deployed field loggers.
- Leak candidates/events are synthetic and sampled from pipe age/material propensity.
- Leak rates are bounded for research-scale local graphs.
- Demand is synthetic residential baseline demand, not observed SCADA/customer-meter demand.

### 13.6 Sensor-Placement and Benchmark Evidence

- Clean alternative-placement rows are not equivalent to current/reference scenario-noisy rows; measurement mode must stay explicit.
- `ambiguity_family_cover` is a diagnostic/oracle probe, not deployable evidence.
- `ambiguity_node56` and node-56-family diagnostics are tied to specific node IDs unless the ambiguity family is re-derived for each generated graph.
- Sensor-density trends are not perfectly monotonic because each node/sensor-count pair has its own generated network and scenario.
- The 150-node full-scenario-grid family required a seed override for hydraulic convergence, so it is a useful stress case but not a complete scalability proof.
- Archived expanded benchmark outputs remain useful historical context, but current claims should prioritize `sensor_density_full_scenario_grid_v1`.

### 13.7 Engineering

- The project is not packaged as an installable Python module.
- Several scripts manipulate `sys.path`.
- There is no CI configuration in the current checkout.
- Tests cover important utilities but not the full research pipeline end to end.
- Result schemas are implicit CSV/JSON contracts rather than versioned schemas.
- Network and result artifacts are large and branch-specific; documentation must be refreshed when regenerating them.
- Some presentation artifacts, including `results/current/sensor_density_meeting_readout_20260702/` at refresh time, may exist locally without being tracked by git.

---

## 14. Next Steps

Recommended technical next steps:

- Add an installable package layout or consistent module import strategy.
- Add pytest or unittest coverage for `HydraulicSolver`, `SensitivityAnalyzer`, and current research-pipeline scripts.
- Add metadata-hash based sensitivity cache validation.
- Add constrained non-negative solvers where feasible.
- Add noise-consistent evaluation for all deployable sensor-placement strategies so clean alternative rows are not compared against scenario-noisy current rows.
- Add sensor-placement optimization based on rank, condition number, graph distance, within-hop success, Top-k any/all hit rates, and measurement-mode-labelled robustness.
- Re-derive ambiguity families per generated graph instead of relying on fixed node-56-family diagnostics outside the original n60 stress case.
- Run regional-refinement-v2 validation across the best deployable placements, not only current/reference layouts.
- Add multi-source/fixed-head boundary support for more realistic pressure-zone modeling.
- Add scenario/result schema versions.
- Add CI for tests and type checks.
- Separate public-GIS provenance from generated research artifacts in a documented data-governance structure.
- Decide whether `results/current/sensor_density_meeting_readout_20260702/` should be tracked, archived, or left as local meeting material.
- Treat current results as a baseline benchmark, then regenerate after each major modeling change and update this document with new exact metrics and artifact paths.
