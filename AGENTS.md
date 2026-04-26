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

# Other topology types
python network_generator.py --type ring --nodes 10 --seed 42
python network_generator.py --type grid --rows 5 --cols 4 --seed 42
python network_generator.py --type scale-free --nodes 20 --m 2 --seed 42
```

### Training Data Generation
```bash
# Generate synthetic scenarios (demands + leaks) for inverse model training
python forward-model-refined/generate_scenarios.py \
  --network data/networks_generated/network_n10_e10_42.json \
  --output data/synthetic/network_n10/ \
  --n-scenarios 200 --n-train 150 --n-val 25 --n-test 25
# Output: CSV files (train.csv, val.csv, test.csv) with columns [demand_0..n, leak_0..n]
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

# Baseline comparison
cd experiments && python exp_baseline_comparison.py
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
- **Multi-Module Imports**: `run_leak_detection_batch.py` adds both forward-model and inverse-model to path
- **⚠️ Hardcoded Paths**: Files `generate_scenarios.py` and `data_loaders.py` contain hardcoded user paths:
  ```python
  # ❌ NEEDS FIX: Lines use absolute paths like:
  # /Users/kevinnn.park/Documents/P4P/forward-model-refined
  # Should use: Path(__file__).resolve().parent / "forward-model-refined"
  ```
  When modifying these files, make paths relative to project root using `Path(__file__).resolve().parent`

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

### Simulation Module Patterns
- **MeasurementModel**: `measure(heads, seed)` adds Gaussian noise to pressure readings
- **LeakScenario**: `generate(seed)` creates random sparse leak vectors (few nodes with significant leaks)
- **Scenario Format**: CSV with columns `[demand_0, ..., demand_n, leak_0, ..., leak_n]` (each row = one scenario)

### Network Topology Types
- **ring**: Linear series (node i → node (i+1) % n_nodes)
- **random**: Erdős-Rényi graph with configurable edge probability
- **grid**: 2D rectangular mesh (rows × cols)
- **scale-free**: Power-law degree distribution (Barabási-Albert model)
All topologies support:
  - Randomized pipe parameters (length ±10%, diameter ±5%)
  - Configurable pipe roughness (C=130 default)
  - Reproducible generation via seed parameter

### Code Patterns
- **Vectorization**: Use numpy arrays, avoid loops where possible
- **Sparse Matrices**: `scipy.sparse.csr_matrix` for incidence matrices
- **Finite Differences**: Perturbation ε=1e-4 for Jacobian computation
- **Convergence**: Check max residual < 1e-3 for hydraulic solver
- **Import Inverse Model**: From `run_leak_detection_batch.py`:
  ```python
  # Forward model (already in path)
  from core.solver import HydraulicSolver
  from core.sensitivity import SensitivityAnalyzer
  
  # Inverse model (add to path first)
  from solvers import LassoSolver, RidgeSolver
  from metrics import LeakLocalizationMetrics  # Exports all_metrics(), print_metrics()
  from data_loaders import DataManager  # Unified data loading interface
  ```
- **Simulation Workflow**:
  ```python
  from simulation.measurement import MeasurementModel
  from simulation.scenarios import LeakScenario
  
  # Generate random leaks
  scenario = LeakScenario(num_nodes=10, num_leaks=2, seed=42)
  x = scenario.generate()
  
  # Simulate measurements with noise
  meas_model = MeasurementModel(sensor_nodes=[0,2,5,8], noise_std=0.05)
  y = meas_model.measure(heads, seed=42)
  ```

## Integration Points

### External Dependencies
- **Core**: numpy, scipy, networkx
- **ML**: scikit-learn (LASSO/Ridge), pandas
- **Visualization**: matplotlib, seaborn

### Cross-Component Communication
- **Network → Solver**: JSON network files loaded via `WaterNetwork.from_json()` or `load_network_from_json()`
- **Solver → Sensitivity**: `SensitivityAnalyzer` takes solver instance and computes Jacobian A via finite-difference
- **Simulation → Measurements**: `MeasurementModel.measure(heads, seed)` adds Gaussian noise to simulated heads
- **Scenarios → Measurements**: CSV scenarios (demands + leaks) processed by:
  1. Forward model computes heads for each demand profile
  2. Jacobian A computed once per network
  3. Measurements y = leak @ A.T computed, noise added
- **Forward → Inverse**: A matrix (num_sensors × num_nodes) + noisy y (num_scenarios × num_sensors) passed to solvers
- **Data Loaders Workflow**: 
  ```
  DataManager → loads scenarios from CSV
             → lazily compute/load A matrix (caches in .npy)
             → get_measurements() returns (y_noisy, x_true) for splits
  ```

### File Formats
- **Networks**: JSON (networkx-compatible)
- **Scenarios**: CSV with columns `[demand_0, ..., demand_n, leak_0, ..., leak_n]`
- **Results**: PNG plots, CSV summaries, JSON metadata

## Key Files & Directories

### Entry Points
- `network_generator.py`: Generate test networks (supports ring, random, grid, scale-free topologies)
- `run_forward_model.py`: Forward simulation runner
- `run_leak_detection_batch.py`: End-to-end inverse pipeline
- `forward-model-refined/generate_scenarios.py`: Generate training/validation scenarios (CSV format)

### Core Modules
- `forward-model-refined/core/network.py`: Network data model
- `forward-model-refined/core/solver.py`: Hydraulic solver ⭐
- `forward-model-refined/core/sensitivity.py`: Jacobian computation
- `forward-model-refined/core/hydraulics.py`: Hazen-Williams physics equations
- `forward-model-refined/simulation/measurement.py`: Noisy sensor measurement simulation
- `forward-model-refined/simulation/scenarios.py`: Random leak scenario generation
- `inverse-model/solvers/lasso.py`: LASSO implementation ⭐
- `inverse-model/solvers/ridge.py`: Ridge baseline
- `inverse-model/data_loaders/__init__.py`: DataManager, ScenarioLoader, SensitivityMatrixBuilder
- `inverse-model/metrics/__init__.py`: Leak localization evaluation metrics

### Network Generation
- **TopologyGenerator**: `ring_network()`, `random_network()`, `grid_network()`, `scale_free_network()`
- **DemandProfileGenerator**: Create nodal demand profiles (source at node 0, sinks distributed)
- **NetworkExporter**: Export topology to JSON format compatible with forward model

### Data & Results
- `data/networks_generated/`: Generated network JSONs (format: `network_n{nodes}_e{edges}_{seed}.json`)
- `data/networks_generated_mixed/`: Extended network collection for robust validation
- `data/synthetic/`: Training scenarios (CSV: columns `[demand_0..n, leak_0..n]`)
- `plots/`: Visualization outputs (topology, heads, leaks)
- `results/`: Experiment summaries and metrics

### Tests
- `forward-model-refined/tests/validate_final.py`: Physics validation
- `forward-model-refined/tests/test_detailed.py`: Detailed physics validation
- `forward-model-refined/tests/test_suite.py`: Comprehensive test suite
- `forward-model-refined/tests/example_forward_model.py`: Working usage example
- `inverse-model/tests/test_simple.py`: 4-node ring test

### Experiments
- `inverse-model/experiments/exp_baseline_comparison.py`: LASSO vs Ridge benchmark

## Common Patterns & Gotchas

### Demand Profiles
- **Conservation**: Σ demands = 0 always (sources negative, sinks positive)
- **Leak Impact**: Leaks increase total demand, requiring source compensation
- **Test Artifact**: Some tests show continuity error ~0.05 m³/s due to unbalanced demands
- **Generation**: `DemandProfileGenerator` creates realistic profiles (single source node 0, distributed sinks)

### Scenario CSV Format
- **Columns**: `[demand_0, ..., demand_n-1, leak_0, ..., leak_n-1]` (one scenario per row)
- **Creation**: `forward-model-refined/generate_scenarios.py` generates all scenarios from a network
- **Access Pattern**: `DataManager.get_measurements(split='train', noise_level=0.02)` returns noise-added measurements
- **Caching**: DataManager caches A matrix in `A_matrix.npy` after first computation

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

1. **Generate Networks**: Use `network_generator.py` for reproducible topologies with specific seeds
   - Choose topology (ring/random/grid/scale-free) based on test needs
   - Specify nodes and edge probability to control connectivity
2. **Generate Scenarios**: Run `forward-model-refined/generate_scenarios.py` to create CSV training data
   - Outputs train/val/test splits with balanced leaks and demands
   - Generates noisy measurements via forward model
3. **Forward Simulation**: Run `run_forward_model.py` to compute physics and verify convergence
4. **Sensitivity Analysis**: Jacobian A computed automatically by DataManager; cached for efficiency
5. **Inverse Solving**: Fit LASSO/Ridge on training data, evaluate on test set
6. **Evaluation**: Use `LeakLocalizationMetrics.all_metrics()` for comprehensive performance assessment
7. **Visualization**: Plot results in `plots/` directory (topology, heads, leak predictions)
8. **Benchmarking**: Run experiments in `inverse-model/experiments/` for method comparison

## Performance Expectations

- **Forward Solve**: 1-5 ms per network (converges in 1 iteration typically)
- **Sensitivity Matrix**: ~100 ms for 10-node network
- **LASSO Fit**: Fast (sklearn), CV selects optimal λ
- **Accuracy**: LASSO 85-95%, Ridge 70-80% on leak localization

## Error Handling

- **Convergence Failure**: Check network connectivity, demand balance, and ensure Σ demands ≈ 0
- **Import Errors**: Ensure `forward-model-refined` and `inverse-model` in `sys.path`; watch for hardcoded paths in `generate_scenarios.py` and `data_loaders.py`
- **Memory Issues**: Use sparse matrices for large networks (>100 nodes); cache A matrices to avoid recomputation
- **Numerical Instability**: Reduce perturbation ε or increase relaxation; check A matrix condition number
- **Missing Scenarios**: Run `forward-model-refined/generate_scenarios.py` to create CSV training data before inverse modeling
- **Path Not Found**: If generate_scenarios.py fails, update hardcoded paths to use `Path(__file__).resolve().parent`-based patterns

## Experiment & Benchmarking

The inverse-model includes experiment scripts for method evaluation:

- **`exp_baseline_comparison.py`**: Compares LASSO vs Ridge solver accuracy on standard benchmarks
  - Reports top-1/top-3/top-5 accuracy, localization error, L2 error
  - Useful for validating solver implementations after changes

Run experiments from `inverse-model/` directory:
```bash
cd inverse-model
python experiments/exp_baseline_comparison.py
```

## Quick Debugging & Development

### Check Forward Model
```python
# Verify physics is working (e.g., from run_forward_model.py)
from core.solver import HydraulicSolver
solver = HydraulicSolver(network, verbose=True)
result = solver.solve(demands)
print(f"Converged: {result['converged']}, Iterations: {result['iterations']}")
```

### Check Sensitivity Matrix
```python
# Verify Jacobian computation accuracy
from core.sensitivity import SensitivityAnalyzer
analyzer = SensitivityAnalyzer(solver, epsilon=1e-4)
A = analyzer.compute_A(demands, sensor_nodes=[0,2,5,8])
print(f"A shape: {A.shape}, Condition number: {np.linalg.cond(A):.2e}")
```

### Check Data Loaders
```python
# Verify data pipeline from DataManager
from inverse_model.data_loaders import DataManager
dm = DataManager(network_path, scenario_dir, sensor_nodes=[0,2,5,8])
y_train, x_train = dm.get_measurements('train', noise_level=0.02, seed=42)
print(f"Loaded {y_train.shape[0]} training scenarios, y shape: {y_train.shape}")
```

This project combines hydraulic engineering physics with machine learning for practical leak detection in water infrastructure.
