# Network Generator - Usage Guide

**Location**: `/Users/kevinnn.park/Documents/P4P/network_generator.py`

Generates diverse, reproducible water network topologies for testing, training, and experimentation.

---

## Quick Start

### Generate a Single Ring Network (10 nodes)

```bash
cd /Users/kevinnn.park/Documents/P4P
python network_generator.py --type ring --nodes 10 --seed 42
```

**Output**:
```
Generating ring network...
✓ Saved: /Users/kevinnn.park/Documents/P4P/data/networks_generated/network_n10_e10_XXXX.json
  Nodes: 10, Edges: 10
  Demands: sum=0.00e+00 (should be ~0)
```

---

## Network Topology Types

### 1. **Ring** (Sequential Loop)
Simple series of nodes connected in a circle.

```bash
# Various sizes
python network_generator.py --type ring --nodes 4
python network_generator.py --type ring --nodes 10
python network_generator.py --type ring --nodes 20 --seed 123
```

**Use case**: Baseline tests, simple validation

**Parameters**:
- `--nodes`: Number of nodes
- `--pipe-length`: Pipe length [m]
- `--diameter`: Pipe diameter [mm]
- `--roughness`: Hazen-Williams coefficient (default 130)

---

### 2. **Random** (Erdős-Rényi)
Random connections with configurable edge probability.

```bash
# Sparse random network
python network_generator.py --type random --nodes 20 --edges 0.2 --seed 42

# Dense random network
python network_generator.py --type random --nodes 15 --edges 0.5 --seed 123

# With varied pipe sizes
python network_generator.py --type random --nodes 25 \
  --edges 0.3 \
  --pipe-length 800 --pipe-length-max 1500 \
  --diameter 200 --diameter-max 350 \
  --seed 999
```

**Use case**: Diverse topologies for robustness testing

**Parameters**:
- `--nodes`: Number of nodes
- `--edges`: Edge probability (0 to 1)
- `--pipe-length`, `--pipe-length-max`: Range of pipe lengths
- `--diameter`, `--diameter-max`: Range of diameters

---

### 3. **Grid** (2D Mesh)
Rectangular grid topology (river-like, arterial networks).

```bash
# Small grid
python network_generator.py --type grid --rows 3 --cols 4 --seed 42

# Larger grid
python network_generator.py --type grid --rows 10 --cols 10 --seed 123

# With long pipes
python network_generator.py --type grid --rows 5 --cols 8 \
  --pipe-length 2000 \
  --seed 42
```

**Use case**: Realistic urban water systems

**Parameters**:
- `--rows`, `--cols`: Grid dimensions
- `--pipe-length`: Distance between nodes in grid

---

### 4. **Scale-Free** (Power-Law Degree)
Barabási-Albert network: hub-and-spoke, realistic infrastructure.

```bash
# Create scale-free network with 2 attachment edges per new node
python network_generator.py --type scale-free --nodes 30 --edges 2 --seed 42

# More connectivity (more edges per node)
python network_generator.py --type scale-free --nodes 50 --edges 3 --seed 999

# With varied parameters
python network_generator.py --type scale-free --nodes 40 --edges 2 \
  --pipe-length 600 --pipe-length-max 1800 \
  --diameter 150 --diameter-max 400 \
  --seed 123
```

**Use case**: Real-world infrastructure (hubs, distribution)

**Parameters**:
- `--nodes`: Total nodes
- `--edges`: Attachment edges per new node (typically 2-3)

---

## Demand Profiles

### 1. **Uniform** (All nodes equal)
Every node demands same amount (except source).

```bash
python network_generator.py --type ring --nodes 10 \
  --demand-type uniform \
  --demand-per-node 0.05
```

**Result**: 9 nodes @ 0.05 m³/s, node 0 supplies -0.45 m³/s

---

### 2. **Random** (Varied demands)
Each node has random demand (realistic variability).

```bash
python network_generator.py --type ring --nodes 10 \
  --demand-type random \
  --demand-min 0.01 \
  --demand-max 0.1 \
  --seed 42
```

**Result**: Each node 0.01-0.1 m³/s, source balances

---

### 3. **Peak-Valley** (Concentrated demand)
Some nodes high-demand (peak), others low (valley).

```bash
# 50% of nodes are peaks
python network_generator.py --type random --nodes 20 --edges 0.3 \
  --demand-type peak-valley \
  --demand-min 0.02 \
  --demand-max 0.15
```

**Result**: Mix of high/low demands

---

## Pipe Parameters

### Default Hazen-Williams
```bash
python network_generator.py --type ring --nodes 10 \
  --roughness 130  # Clean steel/PVC
```

### Variable Parameters
```bash
# Old pipes (higher friction)
python network_generator.py --type random --nodes 15 --edges 0.3 \
  --roughness 90 \
  --diameter 200  # Smaller diameter = more friction
  
# Mixed pipe ages
python network_generator.py --type grid --rows 5 --cols 5 \
  --pipe-length 500 --pipe-length-max 2000 \
  --diameter 150 --diameter-max 500 \
  --roughness 120  # Average pipes
```

---

## Batch Generation

### Generate 10 Ring Networks (Different Seeds)

```bash
python network_generator.py --type ring --nodes 20 \
  --count 10 \
  --seed 1000 \
  --name training_ring_n20
```

**Output**: `training_ring_n20_seed1000.json`, `training_ring_n20_seed1001.json`, ... (10 files)

---

### Generate Diverse Test Suite

```bash
# Small ring
python network_generator.py --type ring --nodes 8 --seed 42

# Medium random
python network_generator.py --type random --nodes 15 --edges 0.3 --seed 43

# Large grid
python network_generator.py --type grid --rows 8 --cols 8 --seed 44

# Scale-free
python network_generator.py --type scale-free --nodes 25 --edges 2 --seed 45
```

Result: 4 diverse networks for comprehensive testing

---

## Advanced: Custom Combinations

### High-Performance Network (Large, sparse, long pipes)

```bash
python network_generator.py --type scale-free --nodes 100 --edges 2 \
  --pipe-length 2000 --pipe-length-max 3000 \
  --diameter 300 --diameter-max 500 \
  --roughness 140 \
  --demand-type random \
  --demand-min 0.001 --demand-max 0.05 \
  --seed 9999
```

### Complex Urban System (Dense grid, varied demands)

```bash
python network_generator.py --type grid --rows 12 --cols 12 \
  --pipe-length 500 \
  --diameter 150 --diameter-max 300 \
  --demand-type peak-valley \
  --demand-min 0.02 --demand-max 0.2 \
  --seed 8888
```

### Testing Suite (Multiple networks)

```bash
# Create 5 random networks for Phase 2 testing
python network_generator.py --type random --nodes 20 --edges 0.25 \
  --count 5 \
  --seed 5000 \
  --output /Users/kevinnn.park/Documents/P4P/data/networks_generated

# Verify they were created
ls -lh /Users/kevinnn.park/Documents/P4P/data/networks_generated/
```

---

## Output Files

**Location**: `/Users/kevinnn.park/Documents/P4P/data/networks_generated/`

**Format**: JSON (networkx-compatible, compatible with forward model loaders)

**Structure**:
```json
{
  "nodes": [
    {"id": 0, "demand": 0.0},
    {"id": 1, "demand": 0.05},
    ...
  ],
  "edges": [
    {"source": 0, "target": 1, "length": 1000.0, "diameter": 250.0, "roughness": 130.0},
    ...
  ],
  "num_nodes": 10,
  "num_edges": 10,
  "metadata": {
    "generated": true,
    "demands": [...],
    "sum": 0.0
  }
}
```

---

## Using Generated Networks with Forward Model

### Load in Python

```python
import sys
sys.path.insert(0, '/Users/kevinnn.park/Documents/P4P/forward-model-refined')

from utils.loaders import load_network_from_json

# Load any generated network
network = load_network_from_json(
    '/Users/kevinnn.park/Documents/P4P/data/networks_generated/network_n10_e10_1234.json'
)

print(f"Loaded: {network.num_nodes} nodes, {network.num_edges} edges")

# Solve with forward model
from core.solver import HydraulicSolver
solver = HydraulicSolver(network)
result = solver.solve(demands=network.params['demands'])
print(f"Converged: {result['converged']}, iterations: {result['iterations']}")
```

---

## Reproducibility

All networks are reproducible with seed:

```bash
# This creates identical network every time
python network_generator.py --type random --nodes 25 --edges 0.3 --seed 12345

# Same seed, same result
python network_generator.py --type random --nodes 25 --edges 0.3 --seed 12345
```

Perfect for **experiments, baselines, comparing methods**.

---

## Command Reference

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--type` | ring/random/grid/scale-free | ring | Topology type |
| `--nodes` | int | 10 | Number of nodes |
| `--edges` | float | 0.3 | Edge density or attachment |
| `--rows`, `--cols` | int | 5 | Grid dimensions |
| `--pipe-length` | float | 1000.0 | Pipe length [m] |
| `--pipe-length-max` | float | 1200.0 | Max pipe length [m] |
| `--diameter` | float | 250.0 | Pipe diameter [mm] |
| `--diameter-max` | float | 300.0 | Max diameter [mm] |
| `--roughness` | float | 130.0 | Hazen-Williams C |
| `--demand-type` | uniform/random/peak-valley | uniform | Demand profile |
| `--demand-per-node` | float | 0.05 | Uniform demand [m³/s] |
| `--demand-min`, `--demand-max` | float | 0.01, 0.1 | Demand range [m³/s] |
| `--output` | str | data/networks_generated | Output directory |
| `--name` | str | auto | Output filename |
| `--seed` | int | None | Random seed |
| `--count` | int | 1 | Batch generate N networks |

---

## Examples for Phase 2 (Inverse Model)

### Generate Training Data
```bash
# Create 50 diverse networks for LASSO training
python network_generator.py --type random --nodes 15 --edges 0.3 \
  --count 50 \
  --seed 2000 \
  --name phase2_training_random_n15
```

### Generate Test Networks
```bash
# Different topology to test generalization
python network_generator.py --type grid --rows 8 --cols 8 \
  --count 10 \
  --seed 3000 \
  --name phase2_test_grid_8x8
```

### Generate Edge Cases
```bash
# Very sparse
python network_generator.py --type random --nodes 20 --edges 0.1 --seed 4000

# Very dense
python network_generator.py --type random --nodes 20 --edges 0.8 --seed 4001

# Very large
python network_generator.py --type scale-free --nodes 200 --edges 2 --seed 4002
```

---

**Ready to generate networks!** 🚀

```bash
python network_generator.py --help  # See all options
```
