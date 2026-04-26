# AGENTS.md - AI Coding Agent Guidelines for P4P Water Leak Detection Project

## Project Overview

This is a two-phase water network leak detection system:

- **Phase 1 (Forward Model)**: Hydraulic simulation of water distribution networks using Hazen-Williams physics
- **Phase 2 (Inverse Model)**: Sparse inverse problems (LASSO/Ridge) to localize leaks from noisy sensor measurements

**Architecture**: Network generation → Forward physics simulation → Sensitivity matrix computation → Inverse leak localization

## Key Components

### Forward Model (`forward-model-refined/`)
- **Core Physics**: Hazen-Williams head-loss model ($h_f = r|Q|^{1.852}$)
- **Solver**: Iterative loop method with continuity projection (guaranteed convergence)
- **Sensitivity**: Finite-difference Jacobian computation for inverse problems
- **Networks**: Diverse topologies (ring, random, grid, scale-free)

### Inverse Model (`inverse-model/`)
- **LASSO Solver**: Sparse leak detection ($min ||Ax - y||^2 + λ||x||_1$)
- **Ridge Solver**: Smooth baseline ($min ||Ax - y||^2 + λ||x||_2^2$)
- **Metrics**: Localization accuracy, top-k accuracy, L2 error, sparsity

### Data Flow
```
Network JSON → Forward Solver → Heads/Flows + Jacobian A → Inverse Solver → Leak Locations
```

## Critical Workflows

### Network Generation
```bash
# Generate diverse networks for testing
python network_generator.py --type random --nodes 15 --edges 0.3 --seed 42
# Output: data/networks_generated/network_n15_e*_42.json
```

### Forward Model Execution
```bash
# Single network with visualization
python run_forward_model.py --network data/networks_generated/network_n10_e10_42.json --plot
# Output: plots/network_n10_e10_42_topology.png, _heads.png

# Batch processing all networks
python run_forward_model.py --batch data/networks_generated/ --plot
```

### Leak Detection Pipeline
```bash
# End-to-end leak localization
python run_leak_detection_batch.py --networks data/networks_generated/ --sensor-count 8
# Output: Results in results/ with metrics and plots
```

### Testing
```bash
# Forward model validation
cd forward-model-refined && python tests/validate_final.py

# Inverse model simple test
cd inverse-model && python tests/test_simple.py
```

## Project-Specific Conventions

### Path Management
- **Import Pattern**: Scripts add `forward-model-refined` to `sys.path` for core imports
- **Example**:
  ```python
  sys.path.insert(0, 'forward-model-refined')
  from core.network import WaterNetwork
  from core.solver import HydraulicSolver
  ```

### Network Representation
- **Format**: JSON with `nodes`, `edges`, `params` (length, diameter, roughness)
- **Demand Balancing**: Sum of nodal demands must be 0 (mass conservation)
- **Leak Model**: Leaks as additional positive demand at nodes
- **Example Node**: `{"id": 0, "demand": -0.4}` (source), `{"id": 1, "demand": 0.1}` (consumer)

### Physics Constants
- **Hazen-Williams**: Roughness C=130 (clean steel), exponent=1.852
- **Resistance**: $r = 10.67 \cdot C^{-1.852} \cdot L / D^{4.87}$
- **Head Loss**: $h_f = r \cdot |Q|^{1.852} \cdot sign(Q)$

### Inverse Problem Setup
- **Sensor Placement**: Typically all nodes or uniform subset
- **Noise Model**: Gaussian, 2-5% of signal magnitude
- **Regularization**: LASSO λ via cross-validation, Ridge as baseline
- **Evaluation**: Top-k accuracy (leak in top-k predictions), localization error

### Code Patterns
- **Vectorization**: Use numpy arrays, avoid loops where possible
- **Sparse Matrices**: `scipy.sparse.csr_matrix` for incidence matrices
- **Finite Differences**: Perturbation ε=1e-4 for Jacobian computation
- **Convergence**: Check max residual < 1e-3 for hydraulic solver

## Integration Points

### External Dependencies
- **Core**: numpy, scipy, networkx
- **ML**: scikit-learn (LASSO/Ridge), pandas
- **Visualization**: matplotlib, seaborn

### Cross-Component Communication
- **Network → Solver**: JSON network files loaded via `load_network_from_json()`
- **Solver → Sensitivity**: `SensitivityAnalyzer` takes solver instance
- **Forward → Inverse**: Jacobian A matrix + noisy measurements y
- **Data Loaders**: CSV scenarios (demands + leaks) for training/validation

### File Formats
- **Networks**: JSON (networkx-compatible)
- **Scenarios**: CSV with columns `[demand_0, ..., demand_n, leak_0, ..., leak_n]`
- **Results**: PNG plots, CSV summaries, JSON metadata

## Key Files & Directories

### Entry Points
- `network_generator.py`: Generate test networks
- `run_forward_model.py`: Forward simulation runner
- `run_leak_detection_batch.py`: End-to-end inverse pipeline

### Core Modules
- `forward-model-refined/core/network.py`: Network data model
- `forward-model-refined/core/solver.py`: Hydraulic solver ⭐
- `forward-model-refined/core/sensitivity.py`: Jacobian computation
- `inverse-model/solvers/lasso.py`: LASSO implementation
- `inverse-model/solvers/ridge.py`: Ridge baseline

### Data & Results
- `data/networks_generated/`: Generated network JSONs
- `data/synthetic/`: Training scenarios (CSV)
- `plots/`: Visualization outputs
- `results/`: Experiment summaries and metrics

### Tests
- `forward-model-refined/tests/validate_final.py`: Physics validation
- `inverse-model/tests/test_simple.py`: 4-node ring test

## Common Patterns & Gotchas

### Demand Profiles
- **Conservation**: Σ demands = 0 always (sources negative, sinks positive)
- **Leak Impact**: Leaks increase total demand, requiring source compensation
- **Test Artifact**: Some tests show continuity error ~0.05 m³/s due to unbalanced demands

### Solver Stability
- **Continuity Projection**: Flows projected onto feasible subspace each iteration
- **Relaxation**: Conservative damping (relax=0.4) prevents overshoot
- **Conductance Clamping**: g ≥ 1e-10 to avoid division by zero

### Inverse Problem
- **Sparsity**: Real leaks affect few nodes; LASSO enforces this
- **Linearity**: Valid for small leaks (<0.005 m³/s); recompute A for large leaks
- **Sensor Subset**: Use `sensor_nodes=[0,2,5,8]` for partial observability

### Visualization
- **Topology Plot**: Nodes colored by pressure, edges by flow direction/magnitude
- **Head Plot**: Bar chart of pressures across nodes
- **Leak Plot**: True vs predicted leak locations/magnitudes

## Development Workflow

1. **Generate Networks**: Use `network_generator.py` for reproducible topologies
2. **Forward Simulation**: Run `run_forward_model.py` to compute physics
3. **Sensitivity Analysis**: Get Jacobian A for inverse problem
4. **Inverse Solving**: Fit LASSO/Ridge on synthetic noisy data
5. **Evaluation**: Compare predicted vs true leak locations
6. **Visualization**: Plot results in `plots/` directory

## Performance Expectations

- **Forward Solve**: 1-5 ms per network (converges in 1 iteration typically)
- **Sensitivity Matrix**: ~100 ms for 10-node network
- **LASSO Fit**: Fast (sklearn), CV selects optimal λ
- **Accuracy**: LASSO 85-95%, Ridge 70-80% on leak localization

## Error Handling

- **Convergence Failure**: Check network connectivity, demand balance
- **Import Errors**: Ensure `forward-model-refined` in `sys.path`
- **Memory Issues**: Use sparse matrices for large networks (>100 nodes)
- **Numerical Instability**: Reduce perturbation ε or increase relaxation

This project combines hydraulic engineering physics with machine learning for practical leak detection in water infrastructure.
