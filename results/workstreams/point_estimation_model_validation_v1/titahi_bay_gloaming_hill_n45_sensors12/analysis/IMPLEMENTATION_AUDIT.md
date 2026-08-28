# Implementation audit — point-estimation model validation (Phase 1)

Verified against the working tree at the commit recorded in `run_manifest.json`.
Every row was read from source or measured, not carried over from prior
descriptions of the code.

## Forward models

| Question | Verified answer |
|---|---|
| Nonlinear measurement generator | `model_mismatch.simulate_observation` → `core.solver.HydraulicSolver.solve`. Head-based continuity solve; Hazen–Williams `h_f = r·abs(Q)^1.852·sign(Q)`; `scipy.optimize.root(method="hybr")`. Node 0 is both the fixed reference head and the compensating supply point. |
| Baseline residual convention | `y = h(demands, leak) − h(demands, 0)`, both solves under the **same** parameter set, sliced at sensor nodes. Consistent; no datum drift. |
| Sensitivity construction | `core.sensitivity.SensitivityAnalyzer.compute_A`. **Forward** difference, `ε = 1e-5` m³/s, warm-started from baseline heads: `A[:,j] = (h(ε·e_j) − h(0))[sensors] / ε`. A central-difference branch exists but is **not** the default. |
| Perturbation scale in context | Total consumer demand is `7.0e-4` m³/s, so `ε = 1e-5` corresponds to a leak of **1.43 % of total demand** — inside the study's magnitude range (5–20 %), not infinitesimal relative to it. This is measured in `linearisation_error.csv.gz` and matters (see `CORRECTNESS_VALIDATION.md` §6). |
| Solver convergence criterion | `converged = result.success and residual < tolerance`, `tolerance = 1e-3`, where `residual = max(continuity [m³/s], energy [m])`. **Mixed units.** Documented, not rewritten, per the study rules. Measured: the energy component is `~4e-17` at *every* tolerance because flows are recovered from heads by inverse Hazen–Williams, so energy is satisfied by construction and the reported residual is always the continuity term. The units defect is real but inert. |
| Production root-finder tolerance | `root_tolerance = 1e-9`. **This value is not converged** — see the blocking finding. |

## Inverse models

| Question | Verified answer |
|---|---|
| Estimators in the point/set study | `SCORE_METHODS = (nnls_bvls, nearest_signature, ridge, lasso, oracle_ml)`. All five are **linear-model** estimators consuming `A` and `y`. No nonlinear inversion is present in that workstream. |
| Candidate restriction | `A_S = A_nominal[sensors, :][:, leak_nodes]`, 12 × 44. Node 0 excluded from both candidate masks by `build_default_masks`. |
| Nearest signature | `(max(a_jᵀy, 0))² / ‖a_j‖²` on σ-whitened columns — **not** plain cosine. Whitening is scalar division by σ. Because `‖y‖` is constant across candidates within a row, this is **rank-equivalent to positive-part cosine**: an independent cosine check validates the *ranking* but will not reproduce the *values*. |
| Oracle matched filter | `argmin_j ‖y − q·a_j‖²` with the true `q`, returned as `max_k r_k − r_j`. |
| Ridge | Normal equations: `solve(AᵀA + αI, Aᵀ)` with `α = α_rel · tr(G)/44`. The Gram is 44 × 44 with **rank 12** — structurally singular before regularisation, and `cond(AᵀA) ≈ cond(A)² ≈ 2.2e7`. Scored as `abs(q̂)`. |
| LASSO | sklearn coordinate descent, `positive=True`, `fit_intercept=False`, warm-started across rows. |
| Hyperparameter selection | `select_hyperparameters`, design partition only, 2 noise replicates per state, maximising exact accuracy. Grids: ridge `1e-10 … 1.0`, lasso `1e-12 … 1e-6`. Re-selected per `(column_scaling, solver_variant)` pair, never inherited. |
| Column scaling | `scale_columns` modes `raw` / `unit`. Candidate column norms span **8.3e-2 to 1.1e+3 (ratio 1.4e4)**, so the mode is not cosmetic. |
| Tie resolution | `ranked_order_with_tiebreak` — uniform random permutation then stable descending sort; multiplicity reported. |
| Existing nonlinear refinement | `NonlinearHydraulicRefiner` performs genuine `least_squares` over hydraulic solves, but **requires a top-k shortlist from a linear estimate**. It is therefore unsuitable as an independent validation reference, which is why Phase 3 builds a standalone exhaustive estimator. |

## Noise and mismatch

| Question | Verified answer |
|---|---|
| Noise model in use | Isotropic Gaussian, `σ = 1e-4` m (`SENSOR_NOISE_SD`), 30 replicates. The heteroscedastic `MeasurementModel` (`σ_abs + σ_rel·abs(signal)`) exists but is **not** used by this study. |
| Estimator noise assumption | `nearest_signature`, `oracle_ml` and the separability ceiling all assume isotropic σ. Model and assumption agree exactly — the noise arm tests the correctly-specified case. |
| Detection floor | `3σ√12 = 1.04e-3` m, already present in the runner. Measured: **4–5 of 44 candidates fall below it at every study magnitude.** |
| Parameter mismatch | `NominalParameters` build `A`; `TruthParameters` generate `y`; `locked_test_mismatch_fraction = 0.5`. **This validation study never constructs `TruthParameters` at all**, so mismatch is disabled by construction rather than by a flag, and is recorded as such in `run_manifest.json`. |

## What this study adds

`research_pipeline/model_validation.py` introduces three explicitly separated
notions of candidate indistinguishability — `structural` (topological, exact),
`hydraulic` (nonlinear, numerical) and `signature` (column cosine, `A`-dependent).
Prior work carried only the third, which is the weakest and the only one that
depends on how `A` was built.

---

## Addendum from Phase 5 — one row above is now known to be wrong

The solver-convergence row states that the mixed-units defect in
`converged = result.success and residual < tolerance` is "real but inert". That
was measured at the study magnitudes on the base state, where it is true. It is
**not** true over the range the Phase 3 nonlinear estimator actually searches.

`tolerance = 1e-3` is absolute and in m³/s. Total consumer demand is `4.8e-4` to
`9.3e-4` m³/s across the locked state design, so the tolerance is **1.1 to 2.1
times the entire flow through the network**: a solve can be 100% wrong on mass
balance and still be reported as converged.

Measured over 79,332 solves (3 states × 44 candidates × 601 magnitudes spanning
`[0, 0.30 D]`), 48 solves have a continuity residual above `1e-9` of total
demand — between `1.7e-5` and `1.5e-2` of it — and the absolute criterion catches
**none of them**. The raw `success` flag catches all 48 but is false on 29.6% of
solves whose residual is `1e-16`. Neither reading is usable on its own.

The energy component being `~4e-17` by construction is unchanged and still true;
what the audit under-stated is that the *continuity* component is therefore the
whole residual, and it is being compared against a threshold larger than the
quantity it measures.

See `PILOT_RESULTS.md` §F1 for the measurement, the six-order separation between
the passing and failing populations, and the validation-level relative criterion
introduced in response. `HydraulicSolver.converged` remains untouched.
