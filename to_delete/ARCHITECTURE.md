"""
ARCHITECTURE GUIDE: Consistent Forward & Inverse Models with Randomization
===========================================================================

This guide explains the unified architecture for your leak detection project.

## 1. OVERVIEW

You now have:

  (A) FORWARD MODEL:
      - Solves: Given network topology, demands, leaks → predict flows/pressures
      - Implemented: Main_v2.py (improved version of Main.py)
      - Engine: PuLP linear optimization
      - Input: NetworkX DiGraph with node/edge attributes

  (B) INVERSE MODEL:
      - Solves: Given noisy sensor readings → estimate leak location & magnitude
      - Location: leak-detection/src/
      - Engine: Machine learning classifiers (Logistic Regression, Random Forest, etc.)
      - Input: Synthetic datasets generated from forward model

  (C) SHARED NETWORK GENERATION:
      - Location: leak-detection/src/network_generator.py
      - Provides: Deterministic random network generation with consistent parameters
      - Used by: Both forward and inverse models


## 2. KEY FILES

  leak-detection/src/network_generator.py  → Generate random networks
  Main_v2.py                               → Forward model (random or fixed)
  integrated_example.py                    → Demonstrates both models together


## 3. NETWORK CONSISTENCY

### Data Structure

All networks use NetworkX DiGraph internally:

  ```python
  G = nx.DiGraph()
  
  # Edge attributes
  G[u][v] = {
      "capacity": float,      # max flow
      "leak_rate": float,     # pipe leak fraction [0..1]
  }
  
  # Node attributes
  G.nodes[node] = {
      "demand": float,        # consumption (positive) or supply (negative)
      "leak_rate": float,     # node leak fraction [0..1]
  }
  ```

### NetworkParams (control randomization)

  ```python
  from network_generator import NetworkParams
  
  params = NetworkParams(
      n_nodes=15,                    # number of nodes
      random_ratio=1.5,              # edges ≈ n_nodes * ratio
      seed=42,                       # reproducibility
      
      # Physical parameters
      capacity_min=40.0, capacity_max=80.0,
      pipe_leak_rate_min=0.0, pipe_leak_rate_max=0.05,
      node_leak_rate_min=0.0, node_leak_rate_max=0.25,
      demand_min=5.0, demand_max=30.0,
  )
  ```


## 4. USAGE EXAMPLES

### Example 1: Run forward model with random network

  ```bash
  cd /Users/kevinnn.park/Documents/P4P
  python Main_v2.py --random --seed 42 --n-nodes 15
  ```

  Or in Python:
  
  ```python
  from Main_v2 import run
  from network_generator import NetworkParams
  
  params = NetworkParams(n_nodes=15, seed=42)
  run(use_random=True, network_params=params)
  ```

### Example 2: Run forward model with fixed (original) network

  ```bash
  python Main_v2.py  # no --random flag
  ```

### Example 3: Generate random network, train inverse model

  ```bash
  python integrated_example.py --seed 42 --n-nodes 12 --train 2000 --test 500
  ```

  This will:
  1. Generate random network with seed=42
  2. Run forward model on it
  3. Generate synthetic leak datasets
  4. Save everything to data/synthetic/random_12_seed42/

### Example 4: Multiple runs with different seeds (for robustness)

  ```python
  import itertools
  from integrated_example import run_integrated_example
  
  for seed in range(10):  # 10 different random networks
      result = run_integrated_example(seed=seed, n_nodes=15)
      # Each run is independent and reproducible
  ```


## 5. REPRODUCIBILITY & RANDOMIZATION

### Why randomization matters

Your project needs to:
  ✓ Work on different network topologies (real networks vary)
  ✓ Be reproducible for debugging/comparison
  ✓ Generate diverse synthetic data for ML training

### How it works

1. **Deterministic randomness**: Use `seed` parameter
   
   ```python
   params = NetworkParams(n_nodes=15, seed=42)
   G1, _, _ = generate_random_network(params)
   
   params2 = NetworkParams(n_nodes=15, seed=42)
   G2, _, _ = generate_random_network(params2)
   # G1 == G2 (same network!)
   ```

2. **Different networks**: Use different seeds
   
   ```python
   for seed in [10, 11, 12, 13]:
       params = NetworkParams(n_nodes=15, seed=seed)
       G, _, _ = generate_random_network(params)
       # Each G is different
   ```

3. **Inverse model training**: Uses separate seeds for train/test splits
   
   ```python
   # Training data (seed 42)
   train_df, _ = generate_balanced_dataset(..., seed=42)
   
   # Test data (seed 1042)
   test_df, _ = generate_balanced_dataset(..., seed=1042)
   ```


## 6. PARAMETER CONSISTENCY

### How to keep models aligned

**Problem**: Forward model uses physical parameters (capacity, leak rates, demands).
Inverse model must see the same distribution to work well.

**Solution**: Both reference NetworkParams and GenParams

  ```python
  # Network topology & physics
  net_params = NetworkParams(
      n_nodes=15,
      capacity_min=40.0, capacity_max=80.0,
      node_leak_rate_min=0.0, node_leak_rate_max=0.20,
  )
  G, edge_attrs, node_attrs = generate_random_network(net_params)
  
  # Data generation for inverse model
  gen_params = GenParams(
      P0=60.0,              # base pressure
      sigma_p=0.35,         # pressure noise
      sigma_q=0.25,         # flow noise
  )
  train_df, _ = generate_balanced_dataset(G, ..., params=gen_params)
  ```

Both use the same network and parameters, ensuring consistency.


## 7. EXTENDING THE FRAMEWORK

### Custom network topology

  Instead of random, use your own:
  
  ```python
  import networkx as nx
  
  G = nx.DiGraph()
  G.add_edges_from([(0,1), (1,2), (2,3), ...])
  
  # Add attributes
  for u, v in G.edges():
      G[u][v] = {"capacity": 60.0, "leak_rate": 0.02}
  
  # Use with forward model
  edges, demands, node_leaks = load_data_from_network(G, ...)
  ```

### Custom sensor placement

  Replace deterministic selection:
  
  ```python
  from sensors import SensorConfig
  
  # Manual selection
  cfg = SensorConfig(
      source=0,
      p_nodes=(1, 5, 9),            # your pressure sensors
      q_edges=((0,1), (2,3)),       # your flow sensors
      weight=None
  )
  ```

### Varying physics parameters

  ```python
  params = NetworkParams(
      node_leak_rate_min=0.05,   # higher baseline leaks
      node_leak_rate_max=0.35,   #
      capacity_min=20.0,         # tighter constraints
      capacity_max=40.0,         #
      seed=42
  )
  ```


## 8. WORKFLOW DIAGRAM

```
┌─────────────────────────┐
│  NetworkParams          │
│  (network topology)     │
└────────────┬────────────┘
             │
             v
┌─────────────────────────────────┐
│  generate_random_network()      │  ← network_generator.py
│  Returns: G, edge_attrs, node_  │
│  attributes                     │
└────────────┬────────────────────┘
             │
       ┌─────┴──────┐
       │            │
       v            v
    FORWARD      INVERSE
    MODEL        MODEL
       │            │
       ├─ Solve    ├─ Choose sensors
       │   flows   │
       ├─ Check    ├─ Generate synthetic
       │   demands │  datasets
       │           │
       └─────┬─────┘
             │
    (Both use same network!)
```

## 9. COMMON TASKS

### Generate 10 different networks

  ```python
  from network_generator import NetworkParams, generate_random_network
  
  for seed in range(10):
      params = NetworkParams(n_nodes=15, seed=seed)
      G, edge_attrs, node_attrs = generate_random_network(params)
      # Use each G for forward/inverse
  ```

### Run forward model once, reuse for multiple inverse models

  ```python
  from integrated_example import run_integrated_example
  
  # Single forward solve
  result = run_integrated_example(seed=42, n_samples_train=5000)
  
  # Outputs are saved; retraining on different parameters:
  # - Retrain with more samples
  # - Add noise
  # - Try different models (RF vs LogReg)
  ```

### Compare sensitivity to network changes

  ```python
  results = []
  for n in [8, 12, 16, 20]:
      result = run_integrated_example(n_nodes=n, seed=42)
      results.append(result)
  
  # Compare which network sizes give best accuracy?
  ```

### Create datasets for paper results

  ```bash
  # Generate 5 random networks × 2 seeds each
  for seed in {1000..1009}; do
      python integrated_example.py --seed $seed --n-nodes 15 --train 5000 --test 1000
  done
  ```


## 10. TROUBLESHOOTING

**Q: My two models give different results!**

A: Check consistency:
  1. Both using same NetworkParams?
  2. Both using same seed?
  3. Check graphs load correctly: `load_graph_json()`

**Q: How do I run on a real water network?**

A: Replace random generation with custom network:
  ```python
  G = nx.read_graphml("real_network.graphml")  # or JSON, etc.
  # Must have node "demand" and "leak_rate", edge "capacity" and "leak_rate"
  edges, demands, node_leaks = load_data_from_network(G)
  ```

**Q: My inverse model has poor accuracy**

A: Check in integrated_example.py output:
  1. Are sensors placed reasonably? (check choose_sensors_deterministic())
  2. Is noise too high? (GenParams.sigma_p, sigma_q)
  3. Is network too large? (n_nodes → n_classes grows)

**Q: I want to compare old vs new Main.py**

A: Both exist:
  - `Main.py` - original (hardcoded network)
  - `Main_v2.py` - new (random or hardcoded, better separation)


## 11. NEXT STEPS

Now that models are consistent:

  ✓ Run forward models on diverse topologies
  ✓ Generate diverse training data for inverse model
  ✓ Benchmark inverse model across network sizes
  ✓ Analyze sensor placement optimization
  ✓ Extend to time-varying demands
  ✓ Add uncertainty quantification (Bayesian approach?)
  ✓ Optimize sensor placement via experimental design

---

For questions, check the docstrings in:
  - network_generator.py
  - Main_v2.py
  - integrated_example.py
"""

if __name__ == "__main__":
    print(__doc__)
