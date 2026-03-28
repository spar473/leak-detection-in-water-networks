"""
QUICK START GUIDE - Consistent Models with Randomization
=========================================================

## TL;DR

Your project now has:
  ✓ Unified network generation (network_generator.py)
  ✓ Updated forward model with randomization support (Main_v2.py)
  ✓ Example combining forward + inverse models (integrated_example.py)
  ✓ Batch experiment runner (run_experiments.py)

All models use the same NetworkX graph structure and parameters.


## QUICK COMMANDS

### 1. Run forward model with random network
```bash
python Main_v2.py --random --seed 42 --n-nodes 15
```

### 2. Run forward model with original fixed network
```bash
python Main_v2.py
```

### 3. Run one complete forward+inverse experiment
```bash
python integrated_example.py --seed 42 --n-nodes 12
```

### 4. Run batch of 10 experiments (different random seeds)
```bash
python run_experiments.py --n-seeds 10 --n-nodes 15 --train 2000
```

### 5. In Python - generate random network
```python
from leak_detection.src.network_generator import NetworkParams, generate_random_network

params = NetworkParams(n_nodes=15, seed=42)
G, edge_attrs, node_attrs = generate_random_network(params)
```

### 6. In Python - run forward model on random network
```python
from Main_v2 import run
from network_generator import NetworkParams

params = NetworkParams(n_nodes=20, seed=99)
run(use_random=True, network_params=params)
```

### 7. In Python - run full pipeline
```python
from integrated_example import run_integrated_example

result = run_integrated_example(seed=42, n_nodes=12, n_samples_train=1000)
# Returns network, forward results, inverse datasets, output dir
```


## KEY CONCEPTS

### 1. NetworkParams - Control network generation
```python
from network_generator import NetworkParams

params = NetworkParams(
    n_nodes=15,                    # how many nodes?
    seed=42,                       # random seed (same seed → same network)
    capacity_min=40,               # edge capacities
    capacity_max=80,
    node_leak_rate_min=0.0,        # node leak rates
    node_leak_rate_max=0.25,
    demand_min=5,
    demand_max=30,
)
```

### 2. Reproducibility with seeds
```python
# Same seed = same network (reproducible)
params1 = NetworkParams(n_nodes=15, seed=42)
G1, _, _ = generate_random_network(params1)

params2 = NetworkParams(n_nodes=15, seed=42)
G2, _, _ = generate_random_network(params2)
# G1 == G2

# Different seed = different network
params3 = NetworkParams(n_nodes=15, seed=43)
G3, _, _ = generate_random_network(params3)
# G3 != G1
```

### 3. NetworkX Graph Structure
All networks are `nx.DiGraph` with:

**Edge attributes:**
```python
G[u][v] = {
    "capacity": 60.0,           # max flow
    "leak_rate": 0.02,          # pipe loss fraction
}
```

**Node attributes:**
```python
G.nodes[node] = {
    "demand": 25.0,             # positive = consumption, negative = supply
    "leak_rate": 0.15,          # node loss fraction
}
```

### 4. Parameters Consistency
Forward model uses `NetworkParams` → network generation
Inverse model uses same network + `GenParams` (for sensor noise, etc.)

Both reference same source of truth:
```python
net_params = NetworkParams(...)  # shared
G, edge_attrs, node_attrs = generate_random_network(net_params)

# Forward model
edges, demands, node_leaks = load_data_from_network(G, edge_attrs, node_attrs)

# Inverse model  
train_df, _ = generate_balanced_dataset(G.to_undirected(), sensor_cfg, ...)
```


## WORKFLOW EXAMPLES

### Example 1: Single experiment, visualize both models
```bash
python integrated_example.py --seed 42 --n-nodes 12
# Generates:
# - data/synthetic/random_12_seed42/network.json (network topology)
# - data/synthetic/random_12_seed42/train.csv (inverse training data)
# - data/synthetic/random_12_seed42/test.csv (inverse test data)
# - data/synthetic/random_12_seed42/meta.json (metadata)
# - Prints forward model results to console
```

### Example 2: Study how model performance varies with network size
```python
from integrated_example import run_integrated_example

for n_nodes in [8, 10, 12, 15, 20]:
    result = run_integrated_example(
        seed=42,
        n_nodes=n_nodes,
        n_samples_train=2000
    )
    # Log results...
```

### Example 3: Run forward model on 100 different networks
```bash
for i in {0..99}; do
    python Main_v2.py --random --seed $i --n-nodes 15
done
```

### Example 4: Generate diverse datasets for ML training
```bash
# Create datasets from 20 different random networks
python run_experiments.py --n-seeds 20 --n-nodes 15 --train 5000 --test 1000
# Output: experiments/batch_<timestamp>/summary.json
```


## FILE STRUCTURE

Key files you interact with:

```
/Users/kevinnn.park/Documents/P4P/
├── Main.py                             # original forward model (unchanged)
├── Main_v2.py                          # NEW: forward model with randomization
├── integrated_example.py                # NEW: forward + inverse together
├── run_experiments.py                   # NEW: batch runner
├── ARCHITECTURE.md                      # NEW: comprehensive guide
├── QUICK_START.md                       # NEW: this file
└── leak-detection/src/
    ├── network_generator.py             # NEW: shared network generation
    ├── networks.py                      # existing (load/save networks)
    ├── sensors.py                       # existing (sensor placement)
    ├── generate.py                      # existing (synthetic data)
    ├── models.py                        # existing (ML models)
    └── run_experiment.py                # existing (inverse pipeline)
```

## CONSISTENCY CHECKLIST

Before running experiments, verify:

- [ ] Both models use same `NetworkParams` for network generation
- [ ] Both models reference same network JSON (if saved)
- [ ] Forward model produces flows that make physical sense
- [ ] Inverse model sensors are placed on significant edges/nodes
- [ ] Training/test data generation uses consistent seeds (train=seed, test=seed+1000)

## TROUBLESHOOTING

**Q: "ModuleNotFoundError: No module named 'network_generator'"**

A: Make sure import path includes leak-detection/src/:
```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "leak-detection" / "src"))
from network_generator import ...
```

**Q: Forward and inverse use different network structures**

A: Check that both use:
1. Same `NetworkParams` (same seed!)
2. Same graph conversion (forward uses directed, inverse uses undirected)

**Q: Model performance is poor**

Check:
- Is noise level reasonable? (GenParams.sigma_p, sigma_q)
- Are sensors well-placed? (examine choose_sensors_deterministic output)
- Are leak rates in (0, 1)? (NetworkParams.node_leak_rate_min/max)

**Q: Random seed doesn't give reproducible results**

A: Ensure:
```python
# Both use same seed
params = NetworkParams(seed=42)  ← same seed
G, _, _ = generate_random_network(params)

# Numpy may need explicit seeding too
import numpy as np
np.random.seed(42)
```


## NEXT ITERATIONS

Once this is working:

1. **Extend to edge leaks**: Modify forward model to optimize over both node + pipe leaks
2. **Time-varying**: Add temporal dimension to demands/leaks
3. **Sensor optimization**: Use experimental design to find best sensor placements
4. **Uncertainty**: Add Bayesian inference for leak quantification
5. **Real networks**: Load real water system topologies (INP files, GIS data)


## REFERENCES

- Main files: See docstrings in each .py file
- Detailed guide: ARCHITECTURE.md
- Project description: See project brief (Project #70)

---

Happy experimenting! 🚀
"""

if __name__ == "__main__":
    print(__doc__)
