# Solver Audit

This audit distinguishes true optimisation constraints from post-hoc clipping. A solver is marked as `true_constraint` only when non-negativity is enforced inside the optimisation problem.

## Package Solvers

| Solver/path | Objective solved | Regularisation | Non-negativity mode | Batched solving | Diagnostics | Main use |
|---|---|---:|---|---|---|---|
| `OlsSolver(method="lstsq"|"pinv", non_negative=False)` | `min ||A x - y||_2` by least squares or pseudoinverse | none | none | yes | `solve_with_diagnostics` returns residual norm, rank, condition number, and standard metadata | Tests, batch evaluation, `ModelEvaluator`, legacy batch runner |
| `OlsSolver(..., non_negative=True)` | same unconstrained OLS objective, then clips `x` | none | post-hoc clipping | yes | same as raw OLS, with `nonnegative_mode=posthoc_clip` | Backwards-compatible clipped OLS baselines |
| `RidgeSolver(non_negative=False)` | `min ||A x - y||_2^2 + lambda ||x||_2^2` | L2 | none | yes | added `solve_with_diagnostics`; fit metadata includes objective and selected lambda | `ModelEvaluator`, experiments, legacy runner |
| `RidgeSolver(non_negative=True)` | same unconstrained Ridge objective, then clips `x` | L2 | post-hoc clipping | yes | metadata marks `post_hoc_clipping=true`; not a constrained solver | Existing Ridge non-negative baselines |
| `LassoSolver(non_negative=False)` | sklearn LASSO on optionally column-scaled `A` | L1 | none | yes | added `solve_with_diagnostics`; fit metadata includes lambda, scaling, and max iterations | `ModelEvaluator`, experiments, legacy runner |
| `LassoSolver(non_negative=True)` | same LASSO objective, then clips `x` | L1 | post-hoc clipping | yes | metadata marks `post_hoc_clipping=true`; not a constrained solver | Backwards-compatible packaged LASSO path |
| `NNLSSolver` | `min ||A x - y||_2` subject to `x >= 0` | none | true optimisation constraint | yes | residual norm, success/converged, active/nonzero counts, solve method | New first-class constrained least-squares solver |
| `PositiveRidgeSolver` | `min ||A x - y||_2^2 + alpha ||x||_2^2` subject to `x >= 0` via augmented bounded LS | L2 | true optimisation constraint | yes | residual norm, regularisation norm, active/nonzero counts, success/converged, alpha | New first-class constrained Ridge solver |
| `PositiveElasticNetSolver` | sklearn Elastic Net with `positive=True`; sklearn uses its standard scaled Elastic Net objective | elastic net | true native positive-coefficient constraint | yes | alpha, l1 ratio, positive flag, iterations, convergence flag | Optional constrained sparse solver where fixed `alpha/l1_ratio` are acceptable |

## Research Helper Solvers

| Solver/path | Objective solved | Regularisation | Non-negativity mode | Batched solving | Diagnostics | Main use |
|---|---|---:|---|---|---|---|
| `scripts/research_pipeline/inverse_solvers.solve_ols` | `np.linalg.lstsq(A, y)` | none | none | no, one vector | `SolverResult` from `solve_all_methods` now includes standard metadata | Regional/effective-network helper baselines |
| `scripts/research_pipeline/inverse_solvers.solve_ridge(..., non_negative=True)` | closed-form unconstrained Ridge, then clips | L2 | post-hoc clipping | no, one vector | `SolverResult` metadata marks post-hoc clipping | Regional/effective-network helper baselines |
| `scripts/research_pipeline/inverse_solvers.solve_lasso(..., non_negative=True)` | sklearn LASSO with `positive=True` on scaled columns | L1 | true native positive-coefficient constraint | no, one vector | `SolverResult` metadata marks true constraint | Regional/effective-network helper baselines |
| `research_analysis.solve_nnls_batch` | SciPy NNLS, bounded LS fallback on iteration cap | none | true optimisation constraint | yes | fallback warning only; summary rows get metadata through caller | OLS variants, sensor sweeps |
| `research_analysis.solve_ridge(..., non_negative=True)` | closed-form unconstrained Ridge, then clips | L2 | post-hoc clipping | yes | summary rows mark post-hoc clipping | Lambda, demand, sensor analyses |
| `research_analysis.solve_positive_ridge` | augmented bounded LS Ridge | L2 | true optimisation constraint | yes | caller summary rows mark true constraint | New optional research/sensor solver path |
| `research_analysis.solve_lasso(..., non_negative=True)` | sklearn LASSO with `positive=True` on scaled columns | L1 | true native positive-coefficient constraint | yes | summary rows mark true constraint | Lambda, demand, sensor analyses |
| `research_analysis.solve_pinv` | Moore-Penrose pseudoinverse | none | none | yes | summary rows mark unconstrained | OLS variants, sensor sweeps |
| `research_analysis.solve_truncated_svd` | rank-truncated pseudoinverse | spectral truncation | none unless caller clips | yes | clipped variants are marked `posthoc_clip` in summary rows | OLS/TSVD variants and sensor sweeps |

## Candidate Refinement

| Solver/path | Objective solved | Regularisation | Non-negativity mode | Batched solving | Diagnostics | Main use |
|---|---|---:|---|---|---|---|
| `refine_candidates(..., leak_count=1, non_negative=True)` | single-candidate least-squares rate, then max with zero | none | true one-variable constrained optimum, implemented analytically by projection | yes over samples | per-candidate residual trials | Candidate refinement reports |
| `refine_candidates(..., leak_count>1, non_negative=True)` | tiny subset NNLS by active-set enumeration | none | true optimisation constraint for the candidate subset | yes over samples | per-candidate residual trials | Candidate refinement reports |
| `refine_candidates(..., non_negative=False)` | subset least squares | none | none | yes over samples | per-candidate residual trials | Diagnostic comparison only |

## Notes

- Existing `non_negative=True` flags in packaged OLS/Ridge/LASSO are preserved for compatibility, but OLS/Ridge/LASSO package metadata now labels them as `posthoc_clip`.
- The new first-class constrained solvers are `NNLSSolver`, `PositiveRidgeSolver`, and fixed-parameter `PositiveElasticNetSolver`.
- Positive Elastic Net was feasible because scikit-learn is already a dependency. A future design decision is whether to add a cross-validation policy for `alpha` and `l1_ratio` or keep it fixed-parameter to avoid another model-selection convention.
- TSVD clipped variants remain diagnostic baselines; clipping after a truncated solve is not a true non-negative optimisation constraint.
