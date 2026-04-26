# Contributing to P4P Water Leak Detection

## Development Workflow

### 1. Setting Up Development Environment

```bash
# Clone and install
git clone <repo-url>
cd P4P
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Working on Forward Model

If modifying physics or solver:

```bash
# Make changes in forward-model-refined/core/
# - solver.py (main algorithm)
# - hydraulics.py (equations)
# - network.py (data structures)
# - sensitivity.py (Jacobian computation)

# Validate changes
cd forward-model-refined
python tests/validate_final.py      # Full validation
python tests/test_detailed.py       # Physics validation
python tests/test_suite.py          # Comprehensive tests

# Test integration
cd ..
python run_forward_model.py --network data/networks_generated/network_n10_e10_42.json --plot
```

### 3. Working on Inverse Model

If modifying inverse solvers:

```bash
# Make changes in inverse-model/
# - solvers/lasso.py (L1 regularization)
# - solvers/ridge.py (L2 regularization)
# - metrics/base.py (evaluation metrics)

# Test changes
cd inverse-model
python tests/test_simple.py         # Simple 4-node test
python experiments/exp_baseline_comparison.py  # Comparison

# Test integration
cd ..
python run_leak_detection_batch.py --networks data/networks_generated/ --max-networks 2
```

### 4. Adding New Features

#### Adding Network Topology Type

Edit `network_generator.py`:

```python
@staticmethod
def your_network_type(num_nodes, **kwargs):
    """Generate your custom topology."""
    G = nx.Graph()
    # ... create network
    return G
```

#### Adding Solver Method

Create `inverse-model/solvers/your_solver.py`:

```python
from .base import InverseSolver

class YourSolver(InverseSolver):
    def fit(self, A, y_train):
        """Fit solver on training data."""
        # Implementation
        pass
    
    def solve(self, A, y):
        """Predict leak vector."""
        # Implementation
        return x_pred
```

#### Adding Evaluation Metric

Edit `inverse-model/metrics/base.py`:

```python
@staticmethod
def your_metric(x_true, x_pred, **kwargs):
    """Compute your metric."""
    # Implementation
    return metric_value
```

## Code Style

### Python Style

- **PEP 8** compliant
- **Type hints** for function signatures
- **Docstrings** for all public functions (NumPy style)

```python
def compute_resistance(roughness, diameter, length):
    """
    Compute resistance coefficient.
    
    Parameters
    ----------
    roughness : float
        Hazen-Williams roughness coefficient (dimensionless)
    diameter : float
        Pipe diameter (mm)
    length : float
        Pipe length (m)
    
    Returns
    -------
    float
        Resistance coefficient r
    """
    return 10.67 * (roughness ** -1.852) * (length / (diameter ** 4.87))
```

### Naming Conventions

- **Variables**: `snake_case` (e.g., `head_loss`, `leak_rate`)
- **Classes**: `PascalCase` (e.g., `WaterNetwork`, `HydraulicSolver`)
- **Constants**: `UPPER_CASE` (e.g., `HW_EXPONENT = 1.852`)

### Module Organization

- Keep functions focused and testable
- Use clear, descriptive names
- Add comments for non-obvious logic
- Separate concerns (physics, numerics, I/O)

## Testing Requirements

### For Physics Changes

```bash
# Must pass these tests
cd forward-model-refined/tests
python test_detailed.py           # Energy balance validation
python validate_final.py          # All networks converge
```

**Expected results**:
- Energy imbalance < 1e-15 m
- All test networks converge in 1 iteration
- Jacobian linearity error < 5%

### For Solver Changes

```bash
# Must pass these tests
cd inverse-model/tests
python test_simple.py             # Basic functionality
cd ../experiments
python exp_baseline_comparison.py # Comparison with baselines
```

**Expected results**:
- LASSO accuracy > 80%
- Ridge accuracy > 70%
- No numerical instability

### Adding New Tests

Create test files in appropriate `tests/` directory:

```python
# forward-model-refined/tests/test_your_feature.py
import pytest
import numpy as np
from core.solver import HydraulicSolver

def test_your_feature():
    """Test description."""
    # Setup
    network = create_test_network()
    solver = HydraulicSolver(network)
    
    # Execute
    result = solver.solve(demands)
    
    # Assert
    assert result['converged'] == True
    assert result['residual'] < 1e-3
```

## Documentation

### Adding Documentation

- **User guides**: Update relevant `.md` files
- **Code comments**: How does it work (for complex logic)
- **Docstrings**: What does it do (for all public functions)
- **Examples**: Show usage in test files

### Key Documentation Files

- `README.md` - Overview and quick start
- `AGENTS.md` - Conventions and patterns
- `forward-model-refined/COMPREHENSIVE_DOCUMENTATION.md` - Physics details
- `inverse-model/README.md` - Inverse model details
- `NETWORK_GENERATOR_GUIDE.md` - Network generation
- `PHASE_2_INVERSE_MODELLING_BRIEF.md` - Phase 2 specification

## Project Conventions

### Paths
```python
# Use relative paths from project root
from pathlib import Path
ROOT = Path(__file__).resolve().parent
FORWARD_MODEL_DIR = ROOT / "forward-model-refined"
```

### Physics Constants
```python
HW_ROUGHNESS = 130.0       # Clean steel/PVC
HW_EXPONENT = 1.852         # Hazen-Williams exponent
SOLVER_TOLERANCE = 1e-3     # Head imbalance [m]
PERTURBATION_SIZE = 1e-4    # Jacobian perturbation [m³/s]
CONDUCTANCE_MIN = 1e-10     # Avoid division by zero
RELAXATION = 0.4            # Conservative damping
```

### Network Representation
- **Demand balance**: Sum of demands = 0 (mass conservation)
- **Leak model**: Leaks as positive additional demand
- **JSON format**: networkx-compatible with params

### Sparse Matrices
Use `scipy.sparse.csr_matrix` for networks with >100 nodes

## Git Workflow

### Branch Naming

- Feature: `feature/your-feature`
- Bug fix: `bugfix/issue-description`
- Hotfix: `hotfix/issue-description`

### Commit Messages

```
[scope] Brief description

Detailed explanation if needed.
- Point 1
- Point 2
```

Examples:
```
[forward-model] Improve solver convergence
[inverse-model] Add Bayesian solver
[tests] Fix test_suite.py warnings
```

### Pull Request Process

1. Create feature branch from `main`
2. Make changes and commit with descriptive messages
3. Run full test suite locally
4. Create pull request with description
5. Address review comments
6. Merge when all checks pass

## Performance Guidelines

### Forward Model

Target performance:
- Single solve: 1-5 ms (small networks)
- Sensitivity matrix: ~100 ms (10 nodes)
- Batch 100 networks: < 1 second

Profiling:
```python
import cProfile
import pstats

profiler = cProfile.Profile()
profiler.enable()
# ... code to profile ...
profiler.disable()
stats = pstats.Stats(profiler)
stats.sort_stats('cumulative')
stats.print_stats(10)
```

### Inverse Model

Target performance:
- LASSO fit: < 100 ms (on test data)
- Ridge fit: < 50 ms (closed-form solution)
- Prediction: < 1 ms per sample

## Known Issues & Limitations

### Forward Model
- **Continuity error artifact**: Small amount (~0.05 m³/s) in test scenarios with unbalanced demands (not a solver bug)
- **Sensitivity divergence**: Large perturbations on high-sensitivity networks may be unstable (use ε=1e-4)
- **Steady-state only**: No transient dynamics

### Inverse Model
- **Linear approximation**: Valid for small leaks (<0.005 m³/s typical network flow)
- **Sensor placement**: Current tests use uniform spacing; topology-aware placement may improve accuracy
- **Training data**: Requires balanced scenarios with known leaks

## Debugging Tips

### Solver Convergence Issues

```python
solver = HydraulicSolver(network, verbose=True)
result = solver.solve(demands)

if not result['converged']:
    print(f"Failed after {result['iterations']} iterations")
    print(f"Residual: {result['residual']:.2e}")
    
    # Check network connectivity
    import networkx as nx
    G = network.graph
    if not nx.is_connected(G):
        print("Network is not connected!")
    
    # Check demand balance
    if abs(demands.sum()) > 1e-6:
        print(f"Unbalanced demands: sum = {demands.sum():.2e}")
```

### Jacobian Accuracy Issues

```python
analyzer = SensitivityAnalyzer(solver, epsilon=1e-4)
A = analyzer.compute_A(demands, sensor_nodes=sensor_nodes)

# Check condition number
cond = np.linalg.cond(A)
if cond > 1e6:
    print(f"Warning: Ill-conditioned A matrix (condition={cond:.2e})")
```

### Inverse Solver Issues

```python
lasso = LassoSolver(lambda_range=(1e-4, 1e-1), cv_folds=5, verbose=1)
lasso.fit(A, y_train)

# Check sparsity
sparsity = np.count_nonzero(lasso_solution > 1e-4) / len(lasso_solution)
print(f"Sparsity: {sparsity:.1%}")

# Check measurement fit
y_pred = lasso_solution @ A.T
mse = np.mean((y_pred - y_test) ** 2)
print(f"Prediction MSE: {mse:.2e}")
```

## Getting Help

- Review existing tests for examples
- Check documentation in code comments
- Look at `example_forward_model.py` for usage patterns
- See `AGENTS.md` for project conventions

## Questions?

Contact: [Add contact info]

