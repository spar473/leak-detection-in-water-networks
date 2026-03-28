# Forward and Inverse Model Summary

This file summarizes what the two main model folders do and what they contain:

- [forward-model](forward-model)
- [inverse-model](inverse-model)

Both are currently configured for steady-state workflows (not transient).

## 1. Forward Model: [forward-model](forward-model)

### Purpose
The forward model simulates steady-state flow behavior on randomized water networks.
It solves a physics-constrained optimization problem (LP) to compute feasible edge flows under:
- edge capacities
- edge leak rates
- node leak rates
- source dispatch constraints

### Main workflow
1. Generate random directed graph inputs.
2. Solve steady-state forward LP.
3. Export flows, node statistics, network JSON, and run summaries.

### What it actually generates per case
For each case name like `random_n10_s4`, it creates:

- `forward-model/networks/random_n10_s4.json`
  - Directed graph structure and attributes used for that run.
- `forward-model/data/synthetic/random_n10_s4/flows.csv`
  - One row per edge with solved flow values.
  - Columns: `u`, `v`, `flow`.
- `forward-model/data/synthetic/random_n10_s4/node_stats.csv`
  - One row per node with post-solve flow accounting.
  - Columns: `node`, `arrived`, `lost_at_node`, `forwarded`.
- `forward-model/data/synthetic/random_n10_s4/meta.json`
  - Case metadata and key totals.
  - Keys include: `name`, `seed`, `objective`, `total_node_loss`, `total_sink_received`, `n_nodes`, `n_edges`, `model_type`, `transient`.

Across all cases, it creates:

- `forward-model/data/synthetic/summary.csv`
  - One row per case.
  - Columns: `case`, `objective`, `total_node_loss`, `total_sink_received`, `n_nodes`, `n_edges`.

### Key files
- [forward-model/src/run_experiment.py](forward-model/src/run_experiment.py): CLI entry point.
- [forward-model/src/generate.py](forward-model/src/generate.py): random case generation.
- [forward-model/src/models.py](forward-model/src/models.py): steady-state LP model + solver.
- [forward-model/src/eval.py](forward-model/src/eval.py): post-solve metrics and node stats.
- [forward-model/src/networks.py](forward-model/src/networks.py): graph save/load helpers.
- [forward-model/src/viz.py](forward-model/src/viz.py): plotting utilities.
- [forward-model/README.md](forward-model/README.md): usage notes.

### Defaults and outputs
- Default run command:
  - `python3 forward-model/src/run_experiment.py`
- Default random inputs:
  - `--cases 10`
  - `--n-nodes 10`
- Outputs:
  - per-case folder: `forward-model/data/synthetic/<case_name>/`
  - summary: `forward-model/data/synthetic/summary.csv`
  - network JSONs: `forward-model/networks/`

### Forward output terms (glossary)
- `objective`: LP objective value, i.e., total dispatched flow from source nodes.
- `arrived`: flow reaching a node after edge leak losses.
- `lost_at_node`: fraction of arrived flow lost at the node due to node leak rate.
- `forwarded`: total outgoing flow sent from that node.
- `total_node_loss`: sum of `lost_at_node` across all nodes.
- `total_sink_received`: total net flow absorbed by sink nodes after node leak loss.
- `n_nodes`, `n_edges`: graph size used in that case.

## 2. Inverse Model: [inverse-model](inverse-model)

### Purpose
The inverse model performs leak localization experiments from synthetic sensor data.
It generates labeled datasets from graph-based leak effects, then benchmarks classification models for leak location detection.

### Main workflow
1. Build graph set (fixed or random, default random).
2. Choose sensor placements deterministically.
3. Generate train/val/test synthetic datasets.
4. Train and evaluate baseline classifiers.
5. Export per-case data and run summaries.

### What it actually generates per case
For each case name like `random_n10_s4`, it creates:

- `inverse-model/networks/random_n10_s4.json`
  - Undirected graph used for synthetic inverse data generation.
- `inverse-model/data/synthetic/random_n10_s4/train.csv`
- `inverse-model/data/synthetic/random_n10_s4/val.csv`
- `inverse-model/data/synthetic/random_n10_s4/test.csv`
  - Sensor-feature datasets for leak classification.
  - Label column: `y`.
  - Feature columns are generated from sensor config:
    - pressure features: `p_n<node>`
    - flow features: `q_e<u>_<v>`
- `inverse-model/data/synthetic/random_n10_s4/meta.json`
  - Dataset generation metadata per case.
  - Includes class balance, label mapping, sensor config, generator parameters, and feature columns.

Across all cases, it creates:

- `inverse-model/data/synthetic/summary.csv`
  - One row per `(case, mode, model)` combination.
  - Modes: `pressure_only`, `flow_only`, `combined`.
  - Models: `nearest_centroid`, `logreg`, `random_forest`.
  - Columns: `case`, `mode`, `model`, `acc`, `top3`, `mean_graph_dist`, `n_nodes`, `n_edges`.
- `inverse-model/data/synthetic/run_meta.json`
  - Run-level metadata (graph mode, random graph settings, split sizes, seed, steady-state flag).

### Key files
- [inverse-model/src/run_experiment.py](inverse-model/src/run_experiment.py): CLI entry point.
- [inverse-model/src/network_generator.py](inverse-model/src/network_generator.py): random graph generator.
- [inverse-model/src/networks.py](inverse-model/src/networks.py): graph presets + save/load.
- [inverse-model/src/sensors.py](inverse-model/src/sensors.py): sensor placement and feature naming.
- [inverse-model/src/generate.py](inverse-model/src/generate.py): synthetic dataset generation.
- [inverse-model/src/models.py](inverse-model/src/models.py): baseline ML models.
- [inverse-model/src/eval.py](inverse-model/src/eval.py): inverse performance metrics.
- [inverse-model/README.md](inverse-model/README.md): usage notes.

### Defaults and outputs
- Default run command:
  - `python3 -m inverse-model.src.run_experiment`
- Default random inputs:
  - `--graph-mode random`
  - `--random-graphs 10`
  - `--random-nodes 10`
- Default split sizes:
  - `--train 1000 --val 200 --test 200`
- Outputs:
  - per-case folder: `inverse-model/data/synthetic/<case_name>/`
  - summary: `inverse-model/data/synthetic/summary.csv`
  - run metadata: `inverse-model/data/synthetic/run_meta.json`
  - network JSONs: `inverse-model/networks/`

### Inverse output terms (glossary)
- `y`: class label for each sample.
  - `y=0` means no leak.
  - `y=i+1` means leak at node `i` (node index in sorted node list).
- `acc`: exact classification accuracy.
- `top3`: fraction where true class appears in top-3 model scores.
- `mean_graph_dist`: mean shortest-path distance between predicted leak node and true leak node (computed on leak samples only).
- `pressure_only`: train/evaluate using only pressure sensor features.
- `flow_only`: train/evaluate using only flow sensor features.
- `combined`: train/evaluate using pressure + flow features together.
- `n_classes`: number of classes in generated dataset (`n_nodes + 1`, including no-leak class).
- `class_counts`: sample counts per class after balancing logic.

## 3. Relationship Between Them

- Forward model answers: given network and parameters, what flows/states are physically feasible?
- Inverse model answers: given sparse/noisy measurements, where is the leak likely located?

Together they form a practical simulation + inference pipeline:
1. Forward-style network physics and leak effects.
2. Inverse-style classification for leak localization.

## 4. Current Scope (Important)

Both folders are currently set up for steady-state workflows only.
No transient hydraulic modeling has been added yet.
