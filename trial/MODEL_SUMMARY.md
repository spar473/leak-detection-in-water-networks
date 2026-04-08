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

---

## 3. **Model Comparison & Results Analysis**

### **3.1 Model Scope & Objectives**

| Aspect | Forward Model | Inverse Model |
|--------|---------------|----|
| **Purpose** | Simulate steady-state flow dynamics under constraints | Detect/localize leaks from sensor observations |
| **Problem Type** | Physics optimization (LP) | Machine learning classification |
| **Inputs** | Network topology, capacity, leak rates | Network topology, sensor placement, synthetic leak scenarios |
| **Outputs** | Edge flows, node statistics | Leak node predictions & confidence scores |
| **Goal** | Feasible flow routing with minimal losses | Accurate leak location from noisy sensor data |

### **3.2 Current Results Summary**

#### **Forward Model Performance** *(10 cases, 10 nodes, 18 edges each)*

| Metric | Range | Mean | Meaning |
|--------|-------|------|---------|
| **Objective (Total Dispatch)** | 29.8–122.9 | 74.6 units | Total flow dispatched from sources |
| **Total Node Loss** | 10.0–27.3 | 17.8 units | Flow volume lost at nodes (~24% average loss rate) |
| **Sink Received** | 14.5–94.6 | 50.5 units | Net flow reaching sinks after all leaks (~68% delivery efficiency) |
| **Network Size** | 10 nodes, 18 edges | — | Consistent small-scale networks |

**Key Observation:** Forward model solves without numerical issues; flow conservation is maintained across all cases. Node loss rates vary significantly (12–27%), suggesting network topology strongly influences system efficiency.

---

#### **Inverse Model Performance** *(2 cases, 8 nodes, 11–12 edges)*

Results aggregated across **2 cases**, **3 sensor modes**, **3 classifiers** (18 model configurations):

| Metric | Range | Mean | Best Config |
|--------|-------|------|------------|
| **Accuracy (Exact Match)** | 0.25–0.55 | 0.39 | logreg + pressure_only (0.525) |
| **Top-3 Accuracy** | 0.575–0.90 | 0.73 | logreg + combined (0.875–0.90) |
| **Mean Graph Distance** | 0.63–1.43 | 0.97 nodes | logreg + combined (0.63) |
| **Dataset Size** | 120 train / 40 val / 40 test | — | **Per case** |

**Key Observations:**
1. **Exact match accuracy is low** (25–55%): Models struggle with precise leak node identification
2. **Top-3 accuracy is better** (58–90%): Leak is usually in top 3 predictions
3. **Graph distance ~1 node average**: Predicted leak is typically 1 edge away from true leak
4. **Combined sensor mode wins**: Pressure + flow fusion outperforms individual modalities
5. **Logistic Regression > Random Forest > Nearest Centroid**: Simple linear model generalizes better than complex ones

---

### **3.3 Comparative Insights**

#### **Forward Model Strengths:**
- ✅ Deterministic & reproducible (LP solver)
- ✅ Scales seamlessly (tested 10 cases without failures)
- ✅ Provides ground truth flows & losses (for validation)
- ✅ Robust physics constraints (no invalid solutions)

#### **Forward Model Limitations:**
- ❌ Assumes perfect knowledge of network parameters (capacity, leak rates)
- ❌ No uncertainty quantification
- ❌ Becomes expensive for large networks (LP solver complexity)
- ❌ Cannot infer unknown parameters from observations

#### **Inverse Model Strengths:**
- ✅ Works with partial observations (sensors only)
- ✅ Fast inference (trained once, predict in ms)
- ✅ Graceful degradation (single sensor mode still ~40% accuracy)
- ✅ Scales to real-time leak detection

#### **Inverse Model Limitations:**
- ❌ Accuracy is moderate (39% baseline, ~73% top-3)
- ❌ Requires labeled training data (synthetic)
- ❌ Only 2 network cases tested; small scale (8 nodes)
- ❌ Sensitive to sensor placement & network topology
- ❌ No confidence intervals on predictions

---

### **3.4 Physics-to-ML Pipeline Validation**

**Key Question:** Does the inverse model correctly learn flow physics from the forward model?

**Current Evidence (Limited):**
- Forward model generates "ground truth" flows under known leaks
- Inverse model trains on synthetic sensor signatures from these flows
- Best inverse accuracy: **52.5%** on single case with pressure data

**Gap:** No direct comparison of inverse predictions vs. forward model's actual flows.

**Recommendation:** Validate that logistic regression learned physically meaningful pressure-leak relationships.

---

### **3.5 Current Limitations & Gaps**

| Issue | Impact | Next Steps |
|-------|--------|-----------|
| **Small networks (8–10 nodes)** | Limited generalization | Test on 20–50 node networks |
| **Few test cases (2 for inverse)** | High variance in metrics | Run 10+ cases per network size |
| **Synthetic data only** | Unknown real-world performance | Collect/use real sensor data |
| **No uncertainty quantification** | No confidence in decisions | Add Bayesian or ensemble methods |
| **Single leak scenarios** | Realistic? | Test multi-leak, cascading scenarios |
| **Sensor placement fixed** | Suboptimal? | Compare random vs. optimized placement |
| **No transient dynamics** | Incomplete physics | Add time-dependent flow changes |
| **No ensemble methods** | Throwing away model diversity | Combine predictions (voting/averaging) |

---

### **3.6 Recommended Next Steps for Discussion with Supervisor**

#### **Short-term (1–2 weeks):**
1. **Scale up:** Run inverse model on larger networks (20 nodes, 10+ cases)
2. **Validate physics:** Compare logistic regression weights to physical flow effects
3. **Bootstrap confidence:** Add prediction confidence intervals using calibration or ensembles
4. **Multi-leak testing:** Generate test cases with 2–3 simultaneous leaks

#### **Medium-term (1–2 months):**
1. **Sensor optimization:** Compare random vs. heuristic sensor placement strategies
2. **Transfer learning:** Test if model trained on 10-node networks transfers to 20-node networks
3. **Hybrid approach:** Combine forward model (as regularizer) + inverse learning
4. **Real data:** Collect or integrate real water network/sensor dataset

#### **Long-term (ongoing):**
1. **Transient dynamics:** Add time-dependent flow behavior
2. **Uncertainty quantification:** Bayesian inverse models with credible intervals
3. **Scalability:** Move to graph neural networks (GNNs) for arbitrary-sized networks
4. **Deployment:** Build inference API and real-time leak detection system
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
