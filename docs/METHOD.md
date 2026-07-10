# Method

## Project Aim

This project is a research baseline for physics-based leak localisation in water distribution networks. The goal is to estimate likely leak node locations from pressure/head residuals at a limited set of sensors, using a simplified steady-state hydraulic model and inverse solvers.

The current modelling chain is:

```text
Network JSON / GIS-derived network folder
-> WaterNetwork graph representation
-> HydraulicSolver baseline solve
-> SensitivityAnalyzer finite-difference matrix A
-> synthetic leak vector x
-> sensor residual y = A @ x + noise
-> inverse solvers
-> localisation metrics, diagnostics, plots, CSVs, JSON summaries
```

This is not an operational deployment system. Sensors, leaks, and demand scenarios are synthetic, and the public GIS geometry has not been field validated.

## Graph Representation

Networks are represented as graphs with junction/source nodes and pipe edges. The core inputs are stored as network JSON plus supporting CSV files such as `nodes.csv`, `pipes.csv`, `sensor_nodes.csv`, and leak-candidate files.

Node `0` is currently treated as the fixed source/reference/compensation node. Generated sensor placements and leak candidates should exclude this node unless a diagnostic explicitly says otherwise. Graph metrics use shortest-path distance on this network graph, while geographic metrics use stored coordinates when available.

## Steady-State Hydraulic Model

The forward model is steady-state. It solves a simplified hydraulic balance around a baseline demand condition, then recomputes pressure/head changes after synthetic nodal withdrawals are applied. It does not model transient pressure waves, valve operations, pump controls, or time-varying operational control.

The current approximation is useful for controlled inverse-modelling experiments because it gives a reproducible mapping from leak demand to sensor residuals. It should not be interpreted as a calibrated operational hydraulic twin.

## Hazen-Williams Head Loss

Pipe head loss is modelled with a Hazen-Williams-style relationship. In conventional form:

```text
h_f = 10.67 * L * Q^1.852 / (C^1.852 * d^4.871)
```

where `h_f` is head loss, `L` is pipe length, `Q` is flow, `C` is the roughness coefficient, and `d` is pipe diameter. The repository uses this as part of the simplified steady-state hydraulic calculation. The exact implementation should be read from `forward-model-refined/core/hydraulics.py` and related solver code when reporting implementation details.

## Source/Reference Node Assumption

Node `0` is the fixed source/reference node. It anchors the hydraulic solve and currently absorbs compensation in the simplified model. This is a practical modelling convention, but it is also a limitation:

- leak localisation at node `0` is not treated as a normal candidate problem;
- generated sensors should not include node `0`;
- graph-distance results can be influenced by the source location;
- future field-facing work should replace this with a validated source/reservoir/control representation.

## Sensitivity Matrix Construction

The sensitivity matrix `A` maps nodal leak demand to sensor pressure/head residuals. For each candidate leak node, the `SensitivityAnalyzer` perturbs the nodal withdrawal by a small finite-difference amount, reruns the hydraulic solve, and records the sensor residual response.

The result is:

```text
A.shape = (number of sensors, number of candidate nodes)
```

Each column is a sensor signature for a leak at one node. Similar columns indicate locations that are difficult to distinguish with the current sensors.

## Inverse Formulation

The inverse problem is:

```text
y = A @ x + noise
```

where:

- `A` is the sensitivity matrix;
- `x` is a sparse, non-negative nodal leak-demand vector;
- `y` is the measured or synthetic sensor residual vector;
- `noise` represents measurement noise or scenario perturbation.

The task is to recover the nonzero support of `x`, not only to fit `y`.

## Solver Summary

| Solver | Role | Main behaviour | Caveat |
| --- | --- | --- | --- |
| OLS / pseudoinverse | Strict least-squares baseline | Fits `min ||A x - y||_2` without regularisation | Underdetermined systems can have near-zero residual and poor localisation |
| Ridge | Stabilised dense baseline | Adds L2 penalty to reduce unstable coefficients | May spread mass across correlated nodes |
| LASSO | Sparse baseline | Adds L1 penalty to encourage few active nodes | Can be unstable when sensitivity columns are strongly correlated |
| NNLS | Non-negative constrained baseline | Solves least squares with `x >= 0` | No explicit sparsity or smoothness penalty |
| TSVD | Spectral diagnostic baseline | Uses only selected singular directions | Useful diagnostic, but rank choice is another modelling decision |
| Positive Ridge | Constrained regularised solver | Combines L2 stabilisation with `x >= 0` | Requires regularisation strength selection |
| Positive Elastic Net | Constrained sparse regularised solver | Uses positive coefficients with elastic-net penalty | Fixed hyperparameters are not yet fully tuned |
| Candidate/refinement solvers | Local refinement diagnostics | Refit leak rates over ranked candidate subsets | Residual improvement alone can worsen localisation |

The solver audit in `docs/archive/SOLVER_AUDIT.md` distinguishes true optimisation constraints from post-hoc clipping.

## Nonlinear Refinement And Reranking

The nonlinear benchmark track uses the linear inverse model as a candidate
generator rather than the final decision rule. Ridge or related solvers shortlist
candidate leak nodes from the sensitivity matrix, then the full hydraulic model
is used to compare candidate leak sets by nonlinear residual consistency.

The current nonlinear and ML additions include:

- bounded nonlinear hydraulic refinement over shortlisted candidates;
- Optuna tuning of shortlist size, Ridge regularisation, nonlinear solve budget,
  pressure-bias fitting, leak-count complexity, and reranking terms;
- unknown leak-count selection, where one- and two-leak hypotheses are compared
  without giving the model the true count;
- PCA/signature-overlap analysis for sensitivity ambiguity;
- a stacked reranker that combines Ridge rankings, linear residuals, and
  nonlinear hydraulic candidate features.

These methods still depend on synthetic scenarios and the current hydraulic
model family. Their results should be reported as benchmark evidence, not field
validation.

## Why Regularisation Is Needed

The systems are usually underdetermined: there are fewer sensor equations than leak-node unknowns. Sensitivity matrices also have low effective rank and highly correlated columns. Without regularisation, least-squares solvers can fit the measured residual while assigning leak mass to many physically different nodes.

Regularisation suppresses unstable directions, reduces variance under noise, and makes solver outputs more interpretable. It does not remove the need for localisation metrics, because a well-regularised residual fit can still choose the wrong correlated node.

Packaged Ridge and LASSO solvers expose internal lambda-selection metadata. Ridge's package-level automatic selection uses row-wise sensor cross-validation and held-out sensor-space mean-squared error; LASSO's package-level automatic selection uses scenario-level validation and either measurement MSE or leak-vector MSE when truth is supplied. These are useful numerical defaults, but they are not the same as selecting lambdas by engineering localisation metrics. Benchmark and final-report claims should prefer explicit validation tables that record graph distance, within-hop success, Top-k support, geographic error, and the selection split used.

The sensor-density deep dive quantifies this distinction. Residual-min lambda
selection is worse than the retrospective best-graph lambda in 83.3% of 48
dataset/model comparisons. The best-graph, best-within-hop, and best-Top-k rows
use leak truth and are therefore oracle upper bounds. A deployable rule must be
selected on a calibration split and evaluated on an untouched test split.

## ENGSCI 721 Methodology Alignment

The current inverse problem should be described using the standard well-posedness audit:

- existence: noisy or model-mismatched residuals may not be exactly explainable by the sensitivity model;
- uniqueness: many leak vectors can produce similar sensor residuals because there are fewer sensors than candidate leak nodes;
- stability: small measurement, demand, or modelling changes can move leak mass between highly correlated candidate nodes.

The finite-difference sensitivity matrix is a local Jacobian around the baseline hydraulic state. It is appropriate for small leak perturbations around that operating point, but large leaks, demand shifts, or changed boundary conditions should be treated as nonlinear/model-mismatch cases unless `A` is recomputed or an iterative relinearisation policy is introduced. In the deep dive, the fully converged `n45`/`n75` controls have 4.2% median mismatch at the 1x leak rate, but only 46% of all attempted large-and-small comparison conditions are accepted. The absence of accepted `n100` comparisons prevents a general large-network validity claim.

Regularisation-parameter choices should be recorded as modelling decisions. Current P4P evidence is strongest when lambdas, TSVD ranks, ambiguity thresholds, and candidate-set sizes are selected by engineering validation metrics such as graph distance, within-hop success, Top-k shortlist success, and geographic error. A discrepancy-principle choice is only defensible when the sensor-noise model is explicit enough to define an acceptable residual level. Residual norm by itself remains a diagnostic, not a selection objective.

Current uncertainty summaries include bootstrap intervals over generated rows,
empirical 5th-95th percentile robustness bands, and synthetic candidate-set
coverage-versus-burden curves. The candidate operating points are selected and
measured on the current synthetic grid; they are descriptive calibration, not
independent field validation. They should not be described as Bayesian
posteriors, posterior credible sets, field-confidence intervals, or calibrated
confidence regions for a real utility network.

## Why Non-Negativity Matters

Leaks are represented as additional nodal withdrawal, so physically meaningful leak rates are non-negative. Unconstrained solvers can use positive and negative coefficients to cancel sensitivity signatures and fit the residual. That can improve sensor-space fit while producing physically implausible leak vectors.

True non-negative solvers such as NNLS and Positive Ridge enforce the constraint inside the optimisation problem. Post-hoc clipping of unconstrained OLS or Ridge is not equivalent and should be reported separately.

## Why Top-1 Alone Is Insufficient

Exact Top-1 localisation is a strict benchmark, but it is too narrow for engineering interpretation. In water networks, nearby nodes or nodes in the same sensitivity ambiguity family may be operationally similar inspection targets. A useful report should include:

- mean and median graph distance;
- within-1-hop, within-2-hop, and within-3-hop success;
- geographic error in metres;
- Top-3 and Top-5 shortlist success;
- inspection-cost metrics;
- ambiguity-aware metrics where sensitivity signatures are correlated.

Residual norm is a fit diagnostic only. It should not be used as the headline localisation metric.
