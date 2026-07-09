# ENGSCI 721 Methodology Alignment

## Purpose

This note maps the ENGSCI 721 open-learning materials to the P4P water leak localisation project. It is a methodology checklist, not a new result claim. Use it to keep the final report aligned with inverse-problem, uncertainty, and physics-informed modelling concepts from the course.

Primary course source reviewed:

- `inverse-problems-learning-from-data/2025/lecture-notes/`
- `inverse-problems-learning-from-data/2025/problem-sets/`
- `inverse-problems-learning-from-data/2025/supplements/`

Supporting repo sections reviewed:

- `inverse-problems-learning-from-data/2018`, `2021`, `2022`, `2024`, `2025`
- `inverse-problems/2018`, `2021`, `2022`
- `decision-making-and-modelling-under-uncertainty/2023`, `2024`
- `engineering-centric-machine-learning/2024`
- `probability-and-markov-processes/`
- `partial-differential-equations/`
- `qualitative-analysis-dynamical-systems/`
- `reaction-kinetics-and-systems-biology/`
- `physical-science-for-engineers/`

The repo README warns that the open learning material may contain errors or inherited content. Treat it as course-alignment material rather than an external validated source.

## Whole-Repo Key Notes

| Repo section | Key knowledge | P4P relevance |
| --- | --- | --- |
| `inverse-problems-learning-from-data/2025` | Latest ENGSCI 721 sequence: forward versus inverse problems, ill-posedness, pseudoinverses, regularisation, SVD, iterative methods, parameter choice, uncertainty, and physics-informed/neural extensions. | Primary methodological source for P4P inverse formulation, solver choice, diagnostics, and future extensions. |
| `inverse-problems-learning-from-data/2018`, `2021`, `2022`, `2024` | Earlier versions of the same inverse-problems content with notebooks for inverse illustrations, equation solving, regularisation, SVD, and iterative methods. | Useful implementation examples and continuity checks. Prefer 2025 notes for final methodology wording. |
| `inverse-problems/2018`, `2021`, `2022` | Duplicate or earlier inverse-problems folders, including ENGSCI 741/721 notes and notebooks. | Background only unless a notebook is needed for a simple demonstration. |
| `decision-making-and-modelling-under-uncertainty` | Decision theory, expected utility, statistical decision-making, probability graphs, causality, and Markov models. | Supports P4P's decision-aware metrics, inspection-cost framing, threshold policies, and risk-style reporting. |
| `engineering-centric-machine-learning/2024` | Engineering ML framing for models that combine domain structure and data-driven prediction. | Supports careful use of ML baselines and future hybrid models, but does not replace hydraulic validation. |
| `probability-and-markov-processes` | Probability, random variables, Markov chains, R notes, and MCMC support material. | Supports sensor-noise modelling, bootstrap interpretation, and possible future Bayesian or Monte Carlo uncertainty propagation. |
| `partial-differential-equations` | PDE concepts and code examples. | Future relevance if P4P moves from steady-state head loss to transient or distributed hydraulic models. |
| `qualitative-analysis-dynamical-systems` | Nonlinear dynamics, stability, bifurcations, and ODE systems. | Background for dynamic hydraulic behaviour; low immediate relevance to the current steady-state model. |
| `reaction-kinetics-and-systems-biology` | Parameterised mechanistic models, system identification, and biological network modelling. | Conceptual analogy for parameter identifiability and model calibration, but not a direct water-network method source. |
| `physical-science-for-engineers` | Thermodynamics, energy, and physical-science fundamentals. | General engineering background only. |

## ENGSCI 721 Detailed Key Notes

| 2025 lecture | Key knowledge | P4P action |
| --- | --- | --- |
| L01 Overview | Inverse problems infer causes from effects. Well-posedness requires existence, uniqueness, and stability. Inverse problems usually amplify noise and are often ill-posed or ill-conditioned. | Keep reporting P4P as an ill-posed inverse problem. Add existence/uniqueness/stability language to methodology and claims. |
| L02 Inverses I | Tall systems lead to least-squares approximate solutions. Wide systems lead to non-unique solutions and minimum-norm choices. Left/right inverses depend on matrix shape and rank. | P4P has fewer sensors than leak nodes, so non-uniqueness is structural, not just a bad solver outcome. |
| L03 Inverses II | Generalised and pseudoinverses address existence and uniqueness through least-squares/minimum-norm conventions, but do not guarantee stability. Projection and resolution operators explain what part of the truth is actually recovered. | OLS/pseudoinverse should stay a diagnostic baseline. Add resolution/ambiguity framing when interpreting correlated sensitivity columns. |
| L04 Linearity And Structure | Data can be structured as vectors, matrices, images, or fields. `vec`, `devec`, and Kronecker thinking preserve structure while allowing linear algebra. | P4P's sensitivity matrix is a structured linearisation of graph/hydraulic response; preserve node, graph, and geographic metadata rather than treating columns as anonymous features. |
| L05 Matrix Calculus | Least-squares normal equations arise from differentiating residual norms. Matrix calculus/Jacobians are central to inverse problems and ML. | P4P's finite-difference sensitivity matrix is a numerical Jacobian. Its perturbation size and local validity need explicit diagnostics. |
| L06 Tikhonov Regularisation | Regularisation builds a stable approximate inverse by trading data fit against model complexity. This connects to bias-variance and overfitting. | P4P should choose regularisation by localisation/validation objectives, not residual fit alone. |
| L07 General Tikhonov | Regularisation can use an operator `D`, not only an identity penalty. Higher-order penalties encode smoothness or structure. | Future P4P solvers can use graph-Laplacian, pipe-distance, grouped-region, or total-variation style penalties rather than only Ridge/LASSO. |
| L08 Sparsity And L1 | L1 penalties promote sparse solutions; LASSO differs from Ridge because it can set coefficients to zero. Total variation is another structure-preserving option. | LASSO matches the sparse-leak assumption, but high column correlation means sparse exact-node claims must still be ambiguity-aware. |
| L09 SVD | Small singular values and oscillatory singular vectors explain instability. TSVD is spectral filtering and a form of regularisation. L-curve/Picard ideas diagnose tradeoffs. | Keep singular values, condition number, effective rank, TSVD, and L-curve outputs as first-class diagnostics. |
| L10 Iterative Regularisation | Iterative methods are useful for nonlinear or large inverse problems. Early stopping can regularise; semi-convergence means later iterations can fit noise. | If P4P adds large-scale iterative solvers, report iteration count, stopping rule, and validation metric. Do not assume more convergence is better. |
| L11 SGD | Batch, stochastic, and mini-batch gradient descent estimate gradients from full or partial data. This links inverse problems to ML training. | Relevant only for future neural or large-scenario training. Any SGD-based solver needs seed, batch, epoch, and validation logging. |
| L12 Parameter Choice | Discrepancy principles use a known noise model to choose acceptable data fit. Cross-validation estimates prediction/generalisation error. Confidence sets are different from point estimates. | P4P currently uses engineering lambda sweeps and bootstrap intervals. Add a policy: use discrepancy only when a noise model is explicit; otherwise use grouped validation metrics and report uncertainty as synthetic-experiment uncertainty. |
| L13 Cheap Physics-Informed ML | Flexible data models can be paired with physical residual penalties. Differential equations can act as regularisation. Model misspecification creates a tradeoff rather than a perfect fit. | Prefer cheap physics-informed extensions first: hydraulic residual penalties, graph smoothness, demand consistency, and relinearisation. Avoid jumping directly to PINNs without field data. |
| L14 Neural Models | Neural networks are compositions of linear maps and nonlinear activations trained through matrix calculus/backpropagation. PINNs add physics residuals to the loss. | Neural models are future work only. A P4P neural model should be benchmarked against the current physics inverse baseline and should keep the hydraulic residual explicit. |
| Problem sets and supplement | Exercises reinforce ill-posedness, pseudoinverses, regularisation, SVD, and iterative computation. | Use as implementation practice or report appendices, not as new P4P evidence. |

## P4P Alignment Findings

P4P already covers these ENGSCI 721 ideas well:

- forward/inverse split through `WaterNetwork`, `HydraulicSolver`, `SensitivityAnalyzer`, and inverse solvers;
- linearised inverse form `y = A @ x + noise`;
- underdetermined systems, low effective rank, condition number, and sensitivity-column correlation;
- OLS/pseudoinverse instability and residual-fit caveats;
- Ridge, LASSO, NNLS, TSVD, positive Ridge, positive Elastic Net, and candidate refinement;
- lambda sweeps, L-curves, singular-value diagnostics, and engineering-aware metrics;
- bootstrap confidence intervals for synthetic validation summaries;
- sensor-placement, ambiguity-family, regional-refinement, and demand-perturbation diagnostics.

Methodology gaps or updates to carry into source-of-truth docs:

1. State the Hadamard well-posedness audit explicitly: existence, uniqueness, and stability are separate questions.
2. Treat the finite-difference sensitivity matrix as a local Jacobian and document the local-linear validity limits.
3. Separate noise-aware discrepancy principles from validation-driven parameter choice. P4P lacks a field noise model, so cross-validation or engineering-metric sweeps are more defensible than residual-only or discrepancy-only tuning.
4. Make uncertainty language precise: current intervals are bootstrap intervals over synthetic experiments, not field-validation intervals, Bayesian posteriors, or true parameter-confidence regions.
5. Prefer true constrained optimisation for non-negative leak rates; keep post-hoc clipping clearly labelled.
6. Consider structured regularisation next: graph-Laplacian, grouped-region, fused/total-variation, or hydraulic-residual penalties.
7. Treat iterative or neural methods as future extensions that require stopping-rule, validation, and baseline-comparison discipline.

## Recommended Methodology Updates

### Immediate Documentation Updates

- Add well-posedness language to `docs/METHOD.md`.
- Add a regularisation-parameter policy to `docs/METHOD.md`: choose lambdas/ranks by engineering validation metrics, with discrepancy principles only when the sensor-noise model is known.
- Add uncertainty wording to `docs/METHOD.md` and `docs/LIMITATIONS.md`: distinguish synthetic bootstrap intervals from field uncertainty or Bayesian inference.
- Add local-linear and relinearisation caveats to `docs/LIMITATIONS.md`.

### Next Implementation Candidates

| Candidate | Reason | Evidence to require |
| --- | --- | --- |
| Noise-consistent parameter-choice policy | Aligns with discrepancy/CV lecture material. | Store noise model, lambda/rank grid, chosen metric, measurement mode, and validation split. |
| Graph-structured regularisation | Encodes network geometry beyond independent node penalties. | Compare against Ridge/LASSO/NNLS on fixed baselines using graph distance, Top-k, and candidate count. |
| Iterative relinearisation | Handles large leaks or demand states where one baseline Jacobian is insufficient. | Show improvement over fixed `A` and report convergence, relinearisation count, and hydraulic failures. |
| Physics-informed residual penalty | Adds hydraulic consistency without requiring a full neural model. | Benchmark against current inverse baseline; report both localisation and hydraulic residuals. |
| Full uncertainty propagation | Moves beyond reduced perturbation diagnostics. | Rerun hydraulics and `A` under demand/roughness/noise ensembles; report interval coverage and failure rates. |

### Deferred Or Out Of Scope Unless Data Improves

- Full Bayesian posterior inference.
- PINN or neural surrogate claims.
- Operational leak-detection deployment.
- Field-calibrated confidence intervals.

