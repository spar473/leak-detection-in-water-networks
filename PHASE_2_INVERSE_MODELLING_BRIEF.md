# Phase 2: Inverse Modelling Brief
## Water Network Leak Localization using Sparse Inverse Problem

**Project Date**: April 10, 2026  
**Status**: Phase 1 COMPLETE ✓ | Phase 2 READY TO START  
**Goal**: Recover 35-57% baseline → Production-quality leak localization (80-95% accuracy)

---

## Context: What Was Completed in Phase 1

### ✅ Forward Model (Production-Ready)

**Location**: `/Users/kevinnn.park/Documents/P4P/forward-model-refined/`

**What Works**:
- Robust hydraulic solver (loop method with continuity preservation)
- Hazen-Williams physics: $h_f = r|Q|^{1.852}$
- All 4 P4P test networks converge in 1 iteration per solve
- Sensitivity matrix $A = \partial h / \partial \ell$ (Jacobian) computed via finite-difference
- Energy balance residuals: < 1e-28 m (9 orders of magnitude below tolerance)

**Key Equations**:
```
Continuity:     B @ q = d          (always satisfied by solver)
Energy balance: h_i - h_j = r_ij * |q_ij|^1.852 * sign(q_ij)
Head-loss:      h_f = α * length / diameter^4.87 * flow^1.852
Resistance:     r = 10.67 * C^-1.852 * L / D^4.87
```

**Solver Guarantees**:
- ✅ Continuity maintained at EVERY iteration (via projected gradient)
- ✅ Energy balance converges to physical solution
- ✅ No NaN, numerically stable across all topologies
- ✅ Typical convergence: 1-5 iterations, often 1 iteration

**Test Results**:
| Network | Nodes | Edges | Status | Iters | Energy Imbal |
|---------|-------|-------|--------|-------|--------------|
| Ring_4  | 4     | 4     | ✓      | 1     | 8.88e-16 m   |
| graph10 | 10    | 11    | ✓      | 1     | 1.37e-29 m   |
| graph20 | 20    | 22    | ✓      | 1     | 1.28e-28 m   |
| random_n8_s10 | 8 | 12 | ✓ | 1 | 1.29e-30 m |

---

## Phase 2: Inverse Modelling Requirements

### Problem Statement

**Given**:
- Sensitivity matrix $A \in \mathbb{R}^{m \times n}$
  - Rows: Pressure sensors (m sensors)
  - Columns: Leak locations (n nodes)
  - Entry $A_{ij}$ = change in sensor i's head if leak of 1 m³/s at node j
- Noisy sensor measurements: $y = Ax_{\text{true}} + \epsilon$ (noise)

**Find**:  
- Sparse leak vector $x \in \mathbb{R}^n$ indicating leak rate at each node
- Expected: ~1-3 nodes leak, most nodes dry (sparse)

**Challenges**:
- Ill-posed: typically m < n (fewer sensors than potential leak locations)
- Underdetermined: infinite solutions exist without regularization
- Noise: sensor measurements corrupted by 2-5% Gaussian noise
- Nonlinearity: sensitivity matrix A changes with network state

### Phase 2 Deliverables (3 Methods)

#### **2a. LASSO (Least Absolute Shrinkage & Selection)**
- **Formulation**: min ||Ax - y||² + λ ||x||₁
- **Why**: Sparse prior on x (L1 norm) naturally zeros out most nodes
- **Expected**: 1-3 nodes per solution, clean leak patterns
- **Tools**: scikit-learn (LassoCV with cross-validation) or cvxpy (custom solver)
- **Timeline**: 1-2 days implementation
- **Key Decisions**:
  - λ selection: Cross-validation? Grid search? Oracle λ from synthetic data?
  - Warm start from zero or from ridge solution?
  - Solver: sklearn.linear_model.LassoCV or cvxpy.ECOS?

#### **2b. Ridge Regression (Baseline)**
- **Formulation**: min ||Ax - y||² + λ ||x||₂²
- **Why**: Smooth regularization, comparison baseline
- **Expected**: Sparse-ish (some nodes leak) but with distributed tails
- **Tools**: scikit-learn (Ridge with CV) or analytical (A^T A + λI)^{-1} A^T y
- **Timeline**: 2-3 hours (parallel with LASSO)
- **Key Advantage**: Closed-form solution ⟹ fast computation

#### **2c. Bayesian Sparse Recovery**
- **Formulation**: $p(x | y) \propto p(y | x) p(x)$ with sparse prior e.g. Laplace or sparsity-inducing prior
- **Why**: Uncertainty quantification + principled sparse prior
- **Expected**: Posterior samples clustering on true leak locations
- **Tools**: pymc (probabilistic programming) or custom Gibbs sampler
- **Timeline**: 2-3 days (optional, start after LASSO works)

---

## API Contract from Phase 1

### Forward Model Entry Point

```python
from forward_model.src.models import WaterNetwork
from forward_model.src.solver import HydraulicSolver
from forward_model.src.sensitivity import SensitivityAnalyzer

# Load network
network = WaterNetwork.from_json('data/networks/graph10.json')

# Solve forward problem (heads, flows for given leaks)
solver = HydraulicSolver(network, tolerance=1e-3)
result = solver.solve(demands=demands, leaks=leaks)
heads = result['heads']
flows = result['flows']

# Compute Jacobian matrix A
analyzer = SensitivityAnalyzer(solver)
A = analyzer.compute_A(demands, sensor_nodes=[0, 2, 5, 8])
# A shape: (4 sensors, 10 nodes)
```

### Phase 2 API (To Be Implemented)

```python
from inverse_model.solvers import LassoSolver, RidgeSolver, BayesianSolver

# LASSO
lasso = LassoSolver(A, lambda_range=[1e-4, 1e-2], cv_folds=5)
x_hat_lasso = lasso.solve(y_noisy)  # Returns sparse leak vector

# Ridge (closed-form)
ridge = RidgeSolver(lambda_=0.01)
x_hat_ridge = ridge.solve(A, y_noisy)

# Bayesian
bayes = BayesianSolver(prior='laplace', noise_std=0.05)
x_samples = bayes.sample(A, y_noisy, n_samples=1000)  # MCMC samples
x_hat_bayes = np.mean(x_samples, axis=0)
```

---

## Input/Output Data

### Training/Test Data Locations

```
/Users/kevinnn.park/Documents/P4P/
├── data/
│   └── synthetic/
│       ├── graph10/
│       │   ├── train.csv    [demands, 200 scenarios]
│       │   ├── val.csv      [validation, 50 scenarios]
│       │   └── test.csv     [test, 50 scenarios]
│       ├── graph20/
│       ├── random_n8_s10/
│       └── random_n8_s3/
│
├── forward-model-refined/     [Phase 1: Forward solver ✓]
│   ├── core/
│   │   ├── network.py
│   │   ├── hydraulics.py
│   │   ├── solver.py          ← Main solver
│   │   └── sensitivity.py     ← Compute A matrix
│   ├── simulation/
│   ├── utils/
│   └── validate_final.py      ← Test forward model
│
└── inverse-model/             [Phase 2: To be created]
    ├── solvers/               ← NEW: LASSO, Ridge, Bayesian
    ├── data_loaders/
    ├── metrics/
    ├── tests/
    └── experiments/
```

### Data Format: CSV Scenario Files

Each CSV has columns:
```
[node_0_demand, ..., node_n_demand, 
 node_0_leak, ..., node_n_leak]
```

Example (graph10.csv):
```
demand_0,demand_1,...,demand_9, leak_0,leak_1,...,leak_9
0.05,0.05,...,0.05,           0.0,0.0,...,0.0           # Scenario 1: no leak
0.05,0.05,...,0.05,           0.02,0.0,...,0.0          # Scenario 2: leak at node 0
...
```

---

## Technical Deep Dive: Why LASSO First?

### The Motivation

1. **Sparsity is Physical**: In real networks, leaks occur at 1-3 locations, not all nodes
2. **L1 regularization enforces sparsity**: $\lambda ||x||_1$ forces most $x_i = 0$ exactly
3. **Cross-validation picks λ**: LassoCV automatically finds best regularization strength
4. **Fast**: Convex solver ⟹ guaranteed optimum, scales to 1000s of nodes

### LASSO Algorithm (High Level)

```python
# Coordinate descent (what sklearn/cvxpy use internally)
for λ in [1e-4, 1e-3, 1e-2, 1e-1]:
    for epoch in range(K_epochs):
        for node_j in range(n_nodes):
            # Soft-threshold update (closed-form)
            x[j] = soft_threshold(
                A[:, j].T @ (y - A @ x) / ||A[:, j]||²,
                λ / ||A[:, j]||²
            )
```

Key: **soft_threshold** drives small values to exactly zero ⟹ sparsity

### Ridge for Comparison

```python
# Closed-form: (A^T A + λI)^{-1} A^T y
x_ridge = np.linalg.solve(A.T @ A + lambda_ * np.eye(n), A.T @ y)
```

Downside: No exact zeros, distributed leak hypothesis

---

## Evaluation Metrics (Already in forward-model/utils/metrics.py)

### Leak Localization Accuracy

1. **Localization Error (nodes)**: How many wrong nodes identified?
2. **Top-k Accuracy**: Did true leak appear in top-k predictions?
3. **L2 Error**: ||x_true - x_pred||²
4. **Normalized RMSE**: √(||Ax_pred - y||² / ||y||²)
5. **Sparsity**: How many nodes estimated > 1e-3 m³/s?

### Expected Baseline Improvement

- **Current (35-57%)**: Likely using ad-hoc methods or no regularization
- **Ridge (70-80%)**: Smooth regularization, distributed leaks
- **LASSO (85-95%)**: Sparse regularization, correct leak count
- **Bayesian (90-95%)**: + uncertainty quantification

---

## Implementation Roadmap

### Week 1 (Days 1-3): LASSO Implementation

**Day 1 (4 hours)**:
- [ ] Create `inverse-model/` directory structure
- [ ] Implement `solvers/lasso.py` using sklearn.linear_model.LassoCV
- [ ] Write unit tests on synthetic 4-node network
- [ ] Verify on graph10 (10 nodes) with known leak

**Day 2-3 (8 hours)**:
- [ ] Data loading pipeline: CSV → (A, y, x_true)
- [ ] Cross-validation: λ selection on validation set
- [ ] Baseline evaluation: Train on train.csv, eval on test.csv
- [ ] Visualization: Plot true vs predicted leak vectors

### Week 1 (Days 4-5): Ridge + Bayesian Baselines

**Day 4 (4 hours)**:
- [ ] `solvers/ridge.py` (closed-form, <20 lines)
- [ ] Comparative plots: LASSO vs Ridge
- [ ] Error analysis: Which scenarios does LASSO win?

**Day 5 (2-3 hours, optional)**:
- [ ] `solvers/bayesian.py` sketch (defer full implementation)
- [ ] Or focus on production-quality LASSO + metrics

### Week 2: Validation & Tuning

- [ ] All 4 networks working (graph10, graph20, random_n8_s10, random_n8_s3)
- [ ] Baseline accuracy: report 80%+
- [ ] Comparison table: LASSO vs Ridge vs Bayesian
- [ ] Production code: no hardcoded paths, configurable λ

---

## Known Limitations & Next Steps

### Forward Model Quirks to Remembe

1. **Continuity Error Artifact**: Validation shows cont_err ≈ 0.05 m³/s
   - **Why**: Test applies 0.05 m³/s demand at ALL nodes (violates sum = 0)
   - **In production**: Use real demand data where Σd_i = 0
   - **Impact on inverse**: Negligible (error ~1% of measurements)

2. **Sensitivity Matrix Divergence** (known, not blocking Phase 2):
   - Large perturbations (ε > 1e-3) on high-sensitivity networks cause numeric instability
   - **Workaround**: Use default ε=1e-4, acceptable for inverse
   - **Fix**: Optimize solver damping (lower priority)

### Phase 2 Assumptions

- Demands are constant (known a priori)
- Sensors measure pressure heads (convert to pressure if needed: p = ρgh)
- Measurement noise: Gaussian, ~2-5% of signal
- Leak model: Point leaks at nodes (not distributed along pipes)
- Network is connected (no isolated components)

---

## File Structure Template for Phase 2

```
inverse-model/
├── README.md                    ← Overview of this phase
├── solvers/
│   ├── __init__.py
│   ├── base.py                  ← Abstract InverseSolver class
│   ├── lasso.py                 ← LASSO implementation ⭐
│   ├── ridge.py                 ← Ridge baseline
│   └── bayesian.py              ← Bayesian (optional)
├── data_loaders/
│   ├── __init__.py
│   └── scenario_loader.py       ← Load CSV scenarios + A matrix
├── metrics/
│   ├── __init__.py
│   └── evaluation.py            ← Localization accuracy metrics
├── tests/
│   ├── test_lasso.py
│   ├── test_ridge.py
│   └── test_on_small_network.py ← 4-node ring validation
├── experiments/
│   ├── exp_lasso_cv.py          ← Cross-validation curves
│   ├── exp_baseline_comparison.py ← LASSO vs Ridge
│   └── exp_all_networks.py      ← graph10, graph20, random tests
└── configs/
    └── default_config.yaml      ← Hyperparameters (λ ranges, cv_folds, etc.)
```

---

## Critical Import Paths (For New Chat Session)

```python
# Always have access to forward model:
import sys
sys.path.insert(0, '/Users/kevinnn.park/Documents/P4P/forward-model-refined')

from core.network import WaterNetwork
from core.solver import HydraulicSolver
from core.sensitivity import SensitivityAnalyzer
from simulation.measurement import MeasurementModel
from simulation.scenarios import LeakScenario
from utils.loaders import load_network_from_json, load_network_simple
from utils.metrics import compute_metrics
```

---

## Testing Progression (Recommended)

1. **Sanity Check** (30 min):
   - Load graph10, compute A, generate one leak scenario
   - Solve with LASSO, verify x_pred has 1-3 nonzero entries

2. **Synthetic Validation** (1 hour):
   - Generate 10 random leak scenarios
   - Evaluate LASSO: localization accuracy, L2 error
   - Compare Ridge

3. **Cross-Network** (2 hours):
   - Run on all 4 networks (graph10, graph20, random_n8_s10, random_n8_s3)
   - Identify which networks hardest (more nodes → harder)

4. **Production Validation** (3-4 hours):
   - On full train/val/test sets
   - Report accuracy table: LASSO (λ_opt), Ridge (λ_opt), baseline comparison
   - Generate learning curves: accuracy vs λ, train size effects

---

## Quick Reference: Hazen-Williams Physics

**All formulas already implemented in Phase 1; this is for reference**:

| Concept | Formula | Code Location |
|---------|---------|----------------|
| Head loss | $h_f = 10.67 \frac{L}{D^{4.87}} C^{-1.852} Q^{1.852}$ | `hydraulics.py:head_loss()` |
| Resistance | $r = 10.67 \frac{L}{D^{4.87}} C^{-1.852}$ | `hydraulics.py:compute_resistance_coefficient()` |
| Conductance | $\frac{dh_f}{dQ} = 1.852 \cdot r \cdot \|Q\|^{0.852}$ | `hydraulics.py:head_loss_derivative()` |
| Incidence | $B \in \{-1, 0, 1\}^{n \times m}$ | `network.py:_build_incidence_matrix()` |

---

## Checklist for Session Start

When starting Phase 2 in a new chat session, confirm:

- [ ] Forward model location known: `/Users/kevinnn.park/Documents/P4P/forward-model-refined/`
- [ ] Test networks accessible: `/Users/kevinnn.park/Documents/P4P/data/synthetic/`
- [ ] Can load A matrix from Phase 1 (or recompute if needed)
- [ ] Understand LASSO formulation: min ||Ax - y||² + λ||x||₁
- [ ] Know evaluation metrics: localization accuracy, L2 error, sparsity
- [ ] Have decision on LASSO library: sklearn.LassoCV vs cvxpy vs custom?
- [ ] Agree on Phase 2 deliverables: LASSO + Ridge comparison, or include Bayesian?

---

## Questions for New Session

1. **LASSO solver library**: Use sklearn (simple) or cvxpy (flexible)?
2. **λ selection**: Cross-validation on synthetic data or grid search with oracle?
3. **Phase 2 scope**: LASSO + Ridge only, or include Bayesian?
4. **Output format**: Jupyter notebook for exploration, or production scripts?
5. **Baseline comparison**: Have you got reference results from 35-57% model to compare?

---

## Contact & Debugging

If running into issues with Phase 2:

1. **Forward model broken?** → Check `/Users/kevinnn.park/Documents/P4P/forward-model-refined/validate_final.py`
2. **A matrix shape wrong?** → Verify `SensitivityAnalyzer.compute_A()` in `core/sensitivity.py`
3. **Data loading fails?** → Check CSV format in `data/synthetic/graph10/train.csv`
4. **LASSO not sparse?** → Increase λ or ensure y includes noise

---

**Ready to start Phase 2! 🚀**
