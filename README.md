# P4P Water Leak Detection System

A two-phase machine learning + physics system for detecting and localizing leaks in water distribution networks.

## Overview

**Phase 1 (Complete)**: Forward hydraulic model simulating water flow using Hazen-Williams physics  
**Phase 2 (Complete)**: Inverse sparse recovery (LASSO/Ridge) to localize leaks from sensor measurements

### Architecture

```
Network Generation → Forward Simulation → Sensitivity Analysis → Inverse Solving → Leak Localization
```

## Quick Start

### Installation

```bash
# Clone repository
git clone <repo-url>
cd P4P

# Install dependencies
pip install -r requirements.txt
```

### Generate Networks

```bash
# Generate diverse test networks
python network_generator.py --type random --nodes 15 --edges 0.3 --seed 42
# Output: data/networks_generated/network_n15_e*_42.json
```

### Run Forward Model

```bash
# Single network with visualization
python run_forward_model.py --network data/networks_generated/network_n10_e10_42.json --plot
# Output: plots/network_n10_e10_42_topology.png, _heads.png

# Batch processing
python run_forward_model.py --batch data/networks_generated/ --plot
```

### Run End-to-End Leak Detection

```bash
# Complete forward + inverse pipeline
python run_leak_detection_batch.py --networks data/networks_generated/ --sensor-count 8
# Output: Results in results/ with metrics and plots
```

### Run Tests

```bash
# Forward model validation
cd forward-model-refined && python tests/validate_final.py

# Inverse model simple test
cd inverse-model && python tests/test_simple.py
```

## Project Structure

### Forward Model (`forward-model-refined/`)

Hydraulic simulation engine implementing Hazen-Williams physics.

- **`core/`** - Physics engine
  - `solver.py` - Main hydraulic solver with continuity projection ⭐
  - `network.py` - Network topology representation
  - `hydraulics.py` - Head-loss model and derivatives
  - `sensitivity.py` - Jacobian matrix computation

- **`simulation/`** - Measurement and scenario generation
  - `measurement.py` - Noisy sensor simulation
  - `scenarios.py` - Random leak scenario generation

- **`utils/`** - Utilities
  - `loaders.py` - Network JSON loading
  - `metrics.py` - Evaluation metrics
  - `plotting.py` - Visualization functions

- **`tests/`** - Validation
  - `validate_final.py` - Production validation (all networks)
  - `test_suite.py` - Comprehensive test suite
  - `test_detailed.py` - Physics validation
  - `example_forward_model.py` - Working example

- **`COMPREHENSIVE_DOCUMENTATION.md`** - Complete technical documentation
- **`generate_scenarios.py`** - Training scenario generator

### Inverse Model (`inverse-model/`)

Sparse inverse problem solvers for leak localization.

- **`solvers/`** - Inverse solvers
  - `lasso.py` - L1-regularized leak detection (primary)
  - `ridge.py` - L2-regularized baseline
  - `base.py` - Abstract solver interface

- **`metrics/`** - Evaluation
  - `base.py` - Localization accuracy metrics

- **`tests/`** - Testing
  - `test_simple.py` - 4-node ring test

- **`experiments/`** - Benchmarking
  - `exp_baseline_comparison.py` - LASSO vs Ridge comparison

### Data

- **`data/networks_generated/`** - Test networks (various topologies and sizes)
- **`data/networks_generated_mixed/`** - Extended network collection for validation

### Documentation

- **`AGENTS.md`** - AI agent guidelines and conventions
- **`NETWORK_GENERATOR_GUIDE.md`** - Network generation detailed guide
- **`PHASE_2_INVERSE_MODELLING_BRIEF.md`** - Phase 2 specification

## Key Concepts

### Network Representation

Networks are represented as JSON with nodes, edges, and pipe parameters:

```json
{
  "nodes": [
    {"id": 0, "demand": -0.4},
    {"id": 1, "demand": 0.1}
  ],
  "edges": [
    {"source": 0, "target": 1, "length": 1000.0, "diameter": 250.0, "roughness": 130.0}
  ]
}
```

### Physics Model

**Hazen-Williams head-loss model**:
- Head loss: $h_f = r|Q|^{1.852} \cdot sign(Q)$
- Resistance: $r = 10.67 \cdot C^{-1.852} \cdot L / D^{4.87}$
- Continuity: $B \cdot q = d$ (mass conservation)
- Energy balance: $h_i - h_j = h_{loss}$ (pressure drop)

### Inverse Problem

Given noisy sensor measurements $y$, find leak locations $x$:

**LASSO**: $\min ||Ax - y||^2 + \lambda ||x||_1$ (sparse solution)  
**Ridge**: $\min ||Ax - y||^2 + \lambda ||x||_2^2$ (smooth solution)

where $A$ is the sensitivity matrix ($\partial heads / \partial leaks$).

## Performance

- **Forward Solve**: 1-5 ms per network (typically 1 iteration)
- **Sensitivity Matrix**: ~100 ms for 10-node network
- **LASSO Fit**: Fast (sklearn), cross-validation selects optimal $\lambda$
- **Accuracy**: LASSO 85-95%, Ridge 70-80% on leak localization

## Key Files for Development

### Modifying Forward Model Physics
- `forward-model-refined/core/solver.py` - Main algorithm
- `forward-model-refined/core/hydraulics.py` - Equations
- `forward-model-refined/tests/test_detailed.py` - Validation

### Modifying Inverse Solvers
- `inverse-model/solvers/lasso.py` - LASSO implementation
- `inverse-model/solvers/ridge.py` - Ridge implementation
- `inverse-model/tests/test_simple.py` - Validation

### Adding Features
- `network_generator.py` - Network topologies
- `forward-model-refined/simulation/scenarios.py` - Leak scenarios

## Documentation

See detailed documentation:
- **Forward Model**: `forward-model-refined/COMPREHENSIVE_DOCUMENTATION.md`
- **Inverse Model**: `inverse-model/README.md`
- **Network Generation**: `NETWORK_GENERATOR_GUIDE.md`
- **Phase 2 Specification**: `PHASE_2_INVERSE_MODELLING_BRIEF.md`

## Common Workflows

### Generate Training Data

```bash
python network_generator.py --type random --nodes 20 --edges 0.25 --count 50 --seed 2000
python forward-model-refined/generate_scenarios.py --networks data/networks_generated/ --output data/synthetic/
```

### Evaluate Leak Detection

```bash
python run_leak_detection_batch.py \
  --networks data/networks_generated/ \
  --sensor-count 8 \
  --train-samples 160 \
  --test-samples 60 \
  --noise-level 0.02
```

### Compare Methods

```bash
cd inverse-model/experiments
python exp_baseline_comparison.py
```

## Project Conventions

### Path Management
Use relative paths from project root:
```python
from pathlib import Path
ROOT = Path(__file__).resolve().parent
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
```

### Network Demand Balance
**Always**: Sum of demands = 0 (mass conservation)
- Negative demands = sources (supply)
- Positive demands = sinks (consumption)

### Physics Parameters
- **Hazen-Williams C** (roughness): 130 (clean steel/PVC)
- **Exponent**: 1.852 (standard)
- **Solver tolerance**: 1e-3 m (head imbalance)
- **Perturbation**: 1e-4 m³/s (Jacobian finite-difference)

### Sparse Matrices
Use `scipy.sparse.csr_matrix` for large networks (> 100 nodes)

## Testing

Run full test suite:
```bash
cd forward-model-refined && python tests/validate_final.py
cd ../inverse-model && python tests/test_simple.py
```

Expected results:
- Forward model: All networks converge in 1 iteration, energy balance < 1e-15 m
- Inverse model: LASSO > 85% top-1 accuracy on test set

## Contributing

See `CONTRIBUTING.md` for development guidelines.

## License

[Add license information]

## Contact

[Add contact information]

---

**Status**: Production-ready (Phase 1 ✓, Phase 2 ✓)  
**Last Updated**: April 26, 2026

