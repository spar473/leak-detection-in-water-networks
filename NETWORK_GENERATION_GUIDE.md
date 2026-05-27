# Network Generation Guide

This project currently has two network-generation layers:

1. `network_generator.py`
   - Generic graph/topology generator.
   - Produces forward-model-compatible `network.json` files.
   - Useful for controlled topology experiments: ring, grid, random, scale-free.

2. `generate_real_life_like_network.py`
   - Project-level realistic network generator.
   - Calls the generic random topology generator first, then adds richer water-network context.
   - Produces `network.json` plus asset and scenario-support tables.

For the current leak-detection work, the recommended entry point is:

```powershell
python generate_core_dataset.py
```

That script builds a bare-bones network and direct nodal leak scenarios. The
older real-life-like scripts are useful later for extensions, but they include
extra assumptions about pipe assets and pipe leak events.

## Core Pipeline

```text
generate_core_dataset.py
  |
  |-- generate connected network graph
  |-- assign known nodal demands
  |-- choose sensor nodes
  |-- compute no-leak hydraulic baseline
  |-- compute sensitivity matrix A
  |-- generate random direct nodal leak vectors x
  |-- compute sensor residuals y = A x + noise
  |-- write train.csv and test.csv
```

This is the clean project model:

```text
known demands + boundary conditions -> forward model -> baseline pressure
measured pressure - baseline pressure -> pressure residual
pressure residual ~= A @ nodal leak vector
```

The scenario CSV columns named `head_*` and `head_noisy_*` are pressure
residuals at selected sensor nodes, not absolute pressures.

## Real-Life-Like Extension Pipeline

```text
generate_dataset_sweep.py
  |
  |-- generate_real_life_like_network.py
  |     |
  |     |-- network_generator.py
  |     |     |
  |     |     |-- place nodes spatially
  |     |     |-- connect nearby nodes with a planar graph
  |     |     |-- keep a connected backbone
  |     |     |-- add loops until target meshedness
  |     |     |-- assign basic length/diameter/roughness
  |     |
  |     |-- choose reservoir/source node
  |     |-- assign elevation, pressure zone, population, base demand
  |     |-- assign pipe material, age, roughness, soil, leak-risk weight
  |     |-- generate valves and hydrants
  |     |-- generate hourly demand time series
  |     |-- generate leak events calibrated to target leakage fraction
  |     |-- write network and metadata files
  |
  |-- data/real_life_like/generate_scenario_from_real.py
        |
        |-- load network.json, demand_timeseries.csv, leak_events.csv
        |-- map pipe leak events to target nodes
        |-- compute sensitivity matrix A
        |-- sample leak scenarios
        |-- add noise to head measurements
        |-- write train.csv and test.csv
```

## What Each File Means

`network.json`
: The file consumed by the forward hydraulic model. It contains nodes, pipes, demands, and metadata.

`nodes.csv`
: Richer node table: coordinates, elevation, pressure zone, population equivalent, and base demand.

`pipes.csv`
: Richer pipe table: length, diameter, material, age, roughness, soil type, and leak-risk weight.

`valves_hydrants.csv`
: Synthetic asset placement, mostly useful for realism and documentation.

`demand_timeseries.csv`
: Hourly nodal demand in L/s. This is later averaged by `generate_scenario_from_real.py`.

`leak_events.csv`
: Synthetic leak events on pipes, with start/end time and flow rate in L/s.

`metadata.json`
: Settings and validation summary for the generated network.

`train.csv` and `test.csv`
: Inverse-model scenario datasets. Columns are grouped as demands, leaks, clean heads, and noisy heads.

## Main Parameters

`--nodes`
: Total number of graph nodes, including the reservoir/source node.

`--population`
: Scaled population equivalent distributed across consumer nodes.

`--area-size`
: Side length of the square service area, in metres.

`--meshedness`
: Target loop redundancy for the planar graph. `0` is tree-like, `0.28` is moderately looped, `1` is dense for a planar graph.

`--days`
: Length of the demand/leak event window used for synthetic demand and leak events.

`--target-leakage-fraction`
: Target leak volume divided by total demand volume.

`--noise-scale`
: Noise multiplier used when creating noisy head measurements in scenario CSVs.

`--sensor-count`
: Number of sensor nodes to use when writing `head_*` and `head_noisy_*` scenario columns. `0` means every network node is treated as a sensor.

`--sensor-placement`
: How to choose sensor nodes when `--sensor-count` is smaller than `--nodes`. The core generator defaults to `random`; use `even` only as a controlled baseline.

`--leak-count`
: Number of active leak nodes sampled per inverse-model scenario.

## Reproducibility

All main generators accept a seed.

`generate_dataset_sweep.py` derives deterministic child seeds:

```text
network_seed = base_seed + node_count
scenario_seed = base_seed + node_count * 100 + leak_count
```

So if you keep the same command, you should get the same generated networks and scenario CSVs.

## Quick Commands

Explain the real-life-like generator without writing files:

```powershell
python generate_real_life_like_network.py --explain
```

Generate one core 40-node network with 10 sensors and direct nodal leaks:

```powershell
python generate_core_dataset.py --nodes 40 --sensor-count 10 --leak-count 1
```

The command above uses random sensor placement by default. To force the older
evenly spaced control layout:

```powershell
python generate_core_dataset.py --nodes 40 --sensor-count 10 --sensor-placement even --leak-count 1
```

Generate one core 40-node network with 10 sensors and two simultaneous nodal leaks:

```powershell
python generate_core_dataset.py --nodes 40 --sensor-count 10 --leak-count 2
```

Run the LASSO/Ridge classification comparison on the core dataset:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/core_nodal/network/network.json `
  --scenario-dir data/core_nodal/scenario `
  --output-dir results/core_nodal_lasso_ridge
```

LASSO and Ridge can use separate lambda grids. The default comparison uses a
lower LASSO range:

```text
LASSO: 1e-10 to 1e0
Ridge: 1e-8 to 1e2
```

Override them like this:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/core_nodal/network/network.json `
  --scenario-dir data/core_nodal/scenario `
  --output-dir results/core_nodal_lasso_ridge `
  --lasso-lambda-min 1e-12 `
  --lasso-lambda-max 1e-1 `
  --ridge-lambda-min 1e-8 `
  --ridge-lambda-max 1e2
```

Generate a noise sensitivity sweep manually:

```powershell
python generate_dataset_sweep.py --noise-scale 0
python generate_dataset_sweep.py --noise-scale 0.001
python generate_dataset_sweep.py --noise-scale 0.005
python generate_dataset_sweep.py --noise-scale 0.01
```

Compare LASSO and Ridge as leak/no-leak classifiers on one generated scenario:

```powershell
python compare_lasso_ridge_classification.py `
  --network data/real_life_like/networks/n40/network.json `
  --scenario-dir data/real_life_like/scenarios/n40/leaks_2 `
  --output-dir results/lasso_ridge_classification_n40_sensors10
```

The comparison writes:

`lambda_selection.csv`
: Validation performance for every lambda/threshold pair. This is where lambda is chosen from.

`classification_thresholds.csv`
: False positives, false negatives, precision, recall, F1, and expected cost at each threshold.

`reconstruction_summary.csv`
: Reconstruction/localization metrics for LASSO and Ridge before thresholding.

`node_predictions.csv`
: True and predicted leak score for every test sample and node.

`classification_threshold_tradeoff.png`
: Threshold-vs-FP/FN and precision-recall plots.

`best_threshold_confusion.png`
: Confusion matrices at the lowest-cost threshold for each model.

`leak_reconstruction.png`
: True leak vector versus the selected LASSO and Ridge reconstructions for one test sample.

By default, lambda is selected using validation F1:

```powershell
python compare_lasso_ridge_classification.py --lambda-selection-metric f1
```

Other useful choices are:

```powershell
python compare_lasso_ridge_classification.py --lambda-selection-metric recall
python compare_lasso_ridge_classification.py --lambda-selection-metric expected_cost
```

## Things To Clean Up Next

1. Rename `--edges` in `network_generator.py` for random networks, because it actually means meshedness there.
2. Retire or update older scripts that still assume `random_network(..., num_edges=...)`.
3. Keep pipe-level leak events as a later realism extension, not the default core workflow.
4. Add a small validation report for each generated network: connectedness, degree distribution, meshedness, demand balance, and leak-rate range.
5. Add richer sensor-placement strategies beyond evenly spaced node IDs, such as random, high-degree, or high-leak-risk placement.
