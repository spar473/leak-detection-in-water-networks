# P4P ENGSCI 700 — §3.5 Inverse Leak Estimation: Source Verification Audit

Audit date: 10 October 2026 (Pacific/Auckland). This is an implementation/evidence handover, not manuscript prose. Inspection was static: no experiment, estimator, hydraulic simulation, test, notebook or figure builder was run.

**Assessment: the core methods can be drafted with the qualifications below.** Phase 8 uses five linear estimators on a 12×10 raw-record dictionary, scored primarily at nine physical Parent locations. Later representation/density/SNR experiments chiefly compare nearest signature with exhaustive nonlinear one-sparse estimation. These are different experiments, with different magnitude bounds, solver settings and tie/metric conventions. A single generic “nonnegative sparse regression” description would misdescribe this evidence.

## A. Repository state and evidence authority

| Item | State at audit entry |
| --- | --- |
| Branch | `s2-research-final`, tracking `origin/s2-research-final` |
| HEAD | `3005cb4f900dd47ac9c7c9f16340a203a2f5b454` |
| Tracked changes | None reported by `git status --short --branch` |
| Authorised write | This new `P4P_S35_SOURCE_AUDIT.md` only |
| Prohibited work | Source/manuscript edits, simulations, result/figure regeneration, branch changes, commit and push |
| Verification meaning | Source tracing and retained-artifact inspection; no fresh numerical reproduction or full hash certification |

Pre-existing untracked paths, all preserved:

```text
P4P_S34_SOURCE_AUDIT.md
inverse-model/notebooks/final_report_poster_figures.ipynb
inverse-model/notebooks/final_report_poster_figures_v2.ipynb
results/final/report_poster_figures_20261007/
results/final/report_poster_figures_20261007_v2/
results/final_report_figures_20261007_v1/
results/final_report_figures_20261010_a4/
results/final_report_figures_20261010_v3/
scripts/visual_reports/build_legacy_poster_package.py
scripts/visual_reports/final_report_poster.py
scripts/visual_reports/legacy_poster_package/
tests/test_final_report_poster_v2.py
tests/test_legacy_poster_package.py
```

Git warned that the global ignore file was inaccessible. The displayed status and HEAD were readable; ignored-file completeness is not certified. The maintenance guide's historical expected branch `kevin-test` does not authorise switching away from the current feature branch. Existing untracked work is reported rather than overwritten.

Authority order for this audit:

1. User scope and `AGENTS.md`; complete `docs/REPOSITORY_MAINTENANCE.md`.
2. `docs/CORRECTIONS.md` and applicable superseding entries in `docs/RESEARCH_LOG.md`.
3. Workload-specific protocols, preregistrations, manifests, retained rows and validation records.
4. Current implementation, traced from each runner to its actual estimator; current source is not automatically the exact frozen executable that produced an older package.
5. Active guides (`README.md`, `docs/PROJECT_GUIDE.md`, `docs/REPRODUCTION.md`, `docs/VALIDATION_CONTRACTS.md`) and relevant implementation history in `docs/COMPLETE_DOCUMENTATION.md`. Historical summaries and figures cannot override a withdrawal or narrower protocol.

Frozen Phase 0–4 authorities are indexed in `docs/VALIDATION_CONTRACTS.md` and retained under `docs/archive/frozen_validation/`. The S2 research discipline requires preserved partitions, seeds, declared metrics and validation-only tuning (`docs/S2_RESEARCH_SCOPE.md:79–81`); workload-specific declarations/manifests are listed in G. `docs/FIGURE_GUIDE.md` is presentation guidance, not scientific authority. The earlier §3.4 audit was consulted for notation/context and its cited implementations were checked where needed; it is not a substitute for the underlying source.

Citation convention: all `file:line` references are repository-relative and refer to this working tree. A range identifies the relevant inspected block; a subsequent `:line` shorthand continues the immediately preceding named file. Source equations below are mathematical transcriptions of those blocks; additional deductions are explicitly identified. New figure builders listed above are untracked and must be identified as local working implementations, not as part of HEAD. Retained-artifact basenames without line numbers continue a full directory explicitly identified in that subsection or table.

**NOT FOUND in the inspected documentation/source text:** the actual frozen Report Plan v 1.1 and the provisional Prism §3.3/§3.4 manuscript. Therefore this report can verify implementations and recommend section boundaries, but cannot certify sentence-by-sentence agreement with those drafts or amend the frozen plan.

## B. Mathematical inverse-problem formulation

### B1. Coordinates, observation and sign

Let `S=(s₁,…,sₘ)` be the ordered sensor list, `C=(c₁,…,cₚ)` the ordered candidate dictionary and `B_C` the map from candidate coefficients into nodal withdrawals. In candidate coordinates,

\[
x\in\mathbb R^p,\quad \ell=B_Cx\in\mathbb R^N,\quad
f_C(x)=R_S\{h(d,B_Cx;\theta)-h(d, 0;\theta)\},
\qquad y=f_C(x_{\rm true})+\eta\approx Ax+\varepsilon.
\]

Here `hᵢ=H_source−Hᵢ`, so the observation is leaked-minus-baseline **source-referenced head-drop residual**, not leaked-minus-baseline conventional hydraulic head. With a fixed source, `y_clean=H_baseline−H_leaked`. The superseding sign clarification is `docs/RESEARCH_LOG.md:2641–2645`; physical leak addition/source balancing is `forward-model-refined/core/solver.py:97–116`. The actual difference and sensor extraction are `scripts/research_pipeline/model_validation.py:163–183`, `scripts/research_pipeline/packed_probes.py:13–37`, and Phase-8 truth generation `scripts/network_design/build_localisation_validation.py:337–372` (`clean.append(sensor_heads - baseline_sensor)` at line 361).

`A∈R^{m×p}` maps m³/s candidate withdrawals into sensor head-drop changes in metres; its entries have units m/(m³/s). In the approximation, `ε` can contain observation noise, finite-leak linearisation error and any declared model mismatch; it should not universally be identified with independent Gaussian sensor noise alone. Forward finite-difference construction is `scripts/research_pipeline/model_validation.py:327–351`; matched/mismatched truth construction must follow the particular workload, not this notation alone.

Phase 8 uses `m=12`, `p=10` raw records, but only nine distinct physical locations (`scripts/network_design/build_localisation_validation.py:139–167`; retained `data/network_design/titahi_bay_gloaming_hill/localisation_validation/PREREGISTRATION.json`). The later unique-site matrix uses one representative column per location (`scripts/representation_study/experiments/e2_same_network.py:37–54`). Thus “there are always fewer sensors than candidates” is false: it applies to e.g. 12×178 and 12×44, not to 12×10 or 12×9. Correlation, duplicate columns and rank deficiency still matter in the latter cases.

### B2. Truth support versus estimated support

Controlled truth has one positive withdrawal, `x_true=q e_j`, where `q=f D_state`, `f∈{0.05,0.10,0.20}` in Phase 8. The generator creates a zero nodal vector and sets one entry (`scripts/network_design/build_localisation_validation.py:350–357`). Later E-series also includes exploratory `f=0.01` (`scripts/representation_study/config.py:28–33`). The density/SNR truth restrictions are workload-specific (G).

Ridge, LASSO and NNLS fit a **joint coefficient vector**. None of their Phase-8 objectives imposes `||x||₀=1`, a known leak count, a fixed sum, or the true magnitude. They can return multi-site coefficients even though all evaluated truths are single-site. LASSO promotes sparsity through its penalty; NNLS imposes only a sign constraint. Ridge is unconstrained and signed, with absolute coefficients used for ranking (`scripts/research_pipeline/point_set_estimation.py:370–381,510–626,707–744`). Nearest signature and the nonlinear method compare individual single-site fits; zero amplitude remains feasible, so “exactly one strictly positive fitted leak” is not guaranteed.

### B3. Ordering and duplicate identities

Sensor order must match the rows of A and y. Candidate order must match columns, scores, physical IDs and tie priorities. The retained controlled maps are `data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/sensor_rows.csv:1–13` and `data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/candidate_columns.csv:1–11`. The latter assigns C6 and C9 to PN0466. The unique order is first occurrence of each Parent ID (`scripts/network_design/localisation_validation.py:50–74`):

```text
PN0399 PN0048 PN0609 PN0192 PN0520 PN0466 PN0344 PN0019 PN0061
```

Raw-record scores are aggregated **after fitting**:

\[
s_u=\sum_{j:c_j=u}s_j\quad\text{for Ridge/LASSO/NNLS},\qquad
s_u=\max_{j:c_j=u}s_j\quad\text{for nearest signature/oracle}.
\]

Implementation: `scripts/network_design/localisation_validation.py:84–100`; method membership: `scripts/research_pipeline/point_set_estimation.py:77–85`. Ridge's input to this aggregation is `|x̂_j|`, so its location score is `Σ|x̂_j|`, not a signed coefficient sum. The primary location prediction is the first ranked aggregate; the secondary record prediction comes from the separate raw order (`scripts/network_design/build_localisation_validation.py:908–935`).

**Mathematical consequence, not an additional experiment:** a duplicate-column regression need not equal regression on the deduplicated dictionary. For a fixed combined coefficient t, two identical Ridge columns can split t and reduce their minimum L2 cost from t² to t²/2; the trace/p denominator in relative alpha also changes with dictionary composition. Nonnegative LASSO's L1 cost for such a split is unchanged, while coefficient allocation can be nonunique. NNLS likewise can split mass. Aggregating scores corrects the location evaluation coordinate; it does not undo the raw-coordinate optimisation or establish invariance to duplicate records.

### B4. From fit to location

All five Phase-8 score APIs return finite nonnegative `(n_observations,p)` scores and rank **higher as better** (`scripts/research_pipeline/point_set_estimation.py:663–761`). This does not mean all underlying fitted coefficients are nonnegative or that scores are probabilities. Nonlinear inversion ranks **lower relative residual as better** (`scripts/research_pipeline/nonlinear_estimation.py:188–220,562–595`). Point prediction, support and Top-k are separate outputs (F).

## C. Five principal linear estimator specifications

The actual Phase-8 call chain is `build_localisation_validation.run_full` → `localisation_validation.score_estimator` → `point_set_estimation.score_vectors_with_diagnostics`; only the oracle receives the true magnitudes (`scripts/network_design/build_localisation_validation.py:904–912`; `scripts/network_design/localisation_validation.py:185–200`). It does **not** instantiate the similarly named generic classes in `inverse-model/solvers/`.

Frozen settings are explicitly `noise_sd=1e-4 m`, relative Ridge alpha `1e-4`, LASSO alpha `1e-6`, raw columns, `solver_variant='repaired'`, active-set rounds 200 and `rcond=1e-12` (`scripts/network_design/build_localisation_validation.py:68–85`). `lasso_max_iter=50000` and `lasso_tol=1e-7` are recorded, but govern the coordinate-descent route rather than the repaired active-set stopping rule. Generic `ScoreConfig()` defaults differ (`scripts/research_pipeline/point_set_estimation.py:315–323`); never substitute them for the retained configuration.

### C1. Nearest Signature — PRIMARY METHOD

For bⱼ=aⱼ/σ and z=y/σ, the score is

\[
\hat q_j=\max\{0,b_j^Tz/\|b_j\|_2^2\},\qquad
r_j=\min_{q\ge0}\|z-qb_j\|_2^2,
\qquad s_j=\|z\|_2^2-r_j
=\frac{[b_j^Tz]_+^2}{\|b_j\|_2^2}.
\]

For a zero column, `safe_energy=inf` and the score is zero. The implemented function returns **only the score**, not q̂. Exact code: `scripts/research_pipeline/pilot_evaluation.py:207–221`, notably `projections = np.maximum(Y_whitened @ A_whitened, 0.0)` and `(projections**2)/safe_energy`. Scalar whitening is `scripts/research_pipeline/pilot_objectives.py:50–74`. The scorer supplies scalar `noise_sd²`; although the whitening utility supports other covariance forms, that does not establish correlated-noise inference here.

This is per-candidate nonnegative amplitude profiling, without joint support estimation or regularisation. It is invariant to positive rescaling of an individual nonzero column in exact arithmetic. It is not unnormalised correlation or a known-amplitude matched filter. For a fixed nonzero observation its ordering equals positive-part cosine ordering because `s_j=||z||²[max(cos(b_j,z),0)]²`; its **values** are not cosines. This equivalence is explicitly checked by the independent formulas in `scripts/research_pipeline/estimator_validation.py:602–628`. A transformed score can affect a finite numerical tie rule, so mathematical order equivalence is not a guarantee of bitwise-identical seeded predictions under every tolerance.

Later adapters do report a magnitude, separately evaluating `[a_jᵀy/||a_j||²]_+` for the selected site (`scripts/research_pipeline/nonlinear_estimation.py:493–505`; `scripts/representation_study/estimators.py:55–65,95–100`). This is an added reporting calculation, not a change to the Phase-8 nearest-signature return type.

### C2. Ridge — PRIMARY METHOD

On the raw Phase-8 matrix,

\[
\lambda_R=10^{-4}\frac{\operatorname{tr}(A^TA)}{p},\qquad
\hat x=\arg\min_{x\in\mathbb R^p}\{\|Ax-y\|_2^2+\lambda_R\|x\|_2^2\},
\quad (A^TA+\lambda_RI)\hat x=A^Ty,\qquad s_j=|\hat x_j|.
\]

`np.linalg.solve` forms the mapping once and applies it to the observation block (`scripts/research_pipeline/point_set_estimation.py:370–381`). The denominator is the number of **candidate columns**, not sensors; the penalty is not an absolute `1e-4` and not sklearn LASSO's `1/(2m)` convention. Phase 8 applies neither input column normalisation nor positivity constraints nor post-hoc clipping. Absolute value is its scoring transform and should not be called physical nonnegative Ridge fitting.

The optional `column_scaling='unit'` fits `A D⁻¹`, then unscales coefficients (`scripts/research_pipeline/point_set_estimation.py:351–367,693–724`). It changes the penalised problem in physical coordinates; it is outside Phase-8 primary scope (`scripts/network_design/build_localisation_validation.py:200–206`). A same-alpha SVD reference is provided by `scripts/research_pipeline/estimator_validation.py:549–596`; comparing to an unregularised pseudoinverse would compare a different estimator.

Positive Ridge instead solves `min_{x≥0} ||Ax−y||²+α||x||²` through the augmented bounded system `[A;√α I]`, target `[y;0]` (`inverse-model/solvers/positive_ridge.py:55–83`). The small final clip in that class follows a bounded solve; it is not what imposes the constraint. Generic `research_analysis.solve_ridge` does solve then clip (`scripts/research_pipeline/research_analysis.py:186–194`) and is another method variant.

### C3. Repaired nonnegative LASSO — PRIMARY METHOD

\[
\hat x\in\arg\min_{x\ge0}\left\{\frac{1}{2m}\|Ax-y\|_2^2+10^{-6}\mathbf1^Tx\right\},
\qquad s_j=\hat x_j.
\]

The denominator m is the number of sensor equations (`scripts/research_pipeline/point_set_estimation.py:569–582`); equivalently the unnormalised squared-error objective has L1 coefficient `2m×10⁻⁶`. No intercept is fitted. Raw columns are used in Phase 8. Numerical recipe (`scripts/research_pipeline/point_set_estimation.py:510–626`):

1. `LassoLars(alpha=α, fit_intercept=False, positive=True, fit_path=False)` supplies an initial support.
2. Form `G=AᵀA/m`, `c=Aᵀy/m−α1`.
3. Solve the current support block with `np.linalg.lstsq(..., rcond=1e-12)`; retire negative-coefficient coordinates; admit the most negative off-support gradient coordinate; at most 200 outer rounds.
4. Independently calculate relative KKT violation. With `g=Aᵀ(Ax−y)/m`, require `g_j+α=0` on positive support and `g_j+α≥0` off support. Normalise by `max(α,max|Aᵀy|/m)` (`scripts/research_pipeline/point_set_estimation.py:424–454`). The recorded KKT threshold is `1e-6` (`scripts/research_pipeline/point_set_estimation.py:118,347`).

Rows exceeding KKT tolerance are counted and returned; they are not silently dropped (`:623–626,735–743`). LARS errors of type ValueError/LinAlgError cause a counted empty-support start (`:583–596`). The LARS support is scientifically relevant: different starts can choose different members of a nonunique optimal face (`:543–553`). Therefore the safe description is “active-set solution assessed against KKT tolerance”, not a universal exact/unique coefficient recovery theorem.

Repair boundaries:

- The v 1 score route uses nonnegative coordinate descent with `positive=True`, warm starts, 50,000 iterations and tolerance `1e-7`, but may not satisfy the independent KKT test (`:384–421`). It is constrained optimisation, despite numerical non-convergence.
- Positive LARS **alone** is a retained intermediate, not the final repair; the path can terminate above the requested alpha (`:478–507`).
- The generic `inverse-model/solvers/lasso.py:328–339` fits unconstrained sklearn Lasso and clips afterwards. Its optional column normalisation and selected lambda do not describe Phase 8. Historical long-form discussion of that class remains historical/class-specific, not evidence that repaired Phase-8 LASSO clips an unconstrained fit.
- Original raw point/set and validated historical model-matrix settings included `α=1e-9`; the repaired raw point/set/Phase-8 setting is `1e-6`. The change is not numerical equivalence at one alpha (`scripts/research_pipeline/estimator_validation.py:65–66`; repaired-package evidence in H).

### C4. NNLS/BVLS — PRIMARY METHOD

\[
\hat x\in\arg\min_{x\ge0}\|Ax-y\|_2^2,\qquad s_j=\hat x_j.
\]

Phase 8 calls `scipy.optimize.lsq_linear(A,row,bounds=(0,np.inf),method='bvls').x` for **every row** (`scripts/research_pipeline/point_set_estimation.py:457–475,707–717`). There is no L1/L2 penalty, fixed leak count, true-magnitude input or primary unit-column normalisation. Minimising the norm or its square has the same minimisers. `abs` protects the nonnegative score contract after bounded optimisation; it is not an unconstrained fit projected onto the orthant.

The wrapper does not explicitly pass SciPy tolerance/iteration parameters and does not inspect `result.success` before taking `.x`. It does enforce score shape/finiteness/nonnegativity (`:753–759`). Thus “the repaired wrapper independently certifies every BVLS output” would exceed the code. Independent NNLS/BVLS checks belong to the validation workstream: direct solver comparison, feasibility/stationarity/complementarity and objective inspection (`scripts/research_pipeline/estimator_validation.py:315–398`; retained `results/workstreams/point_vs_set_estimation_v1/BVLS_AUDIT.md`). Numerical nonuniqueness permits different valid coefficient allocations; optimiser agreement must be assessed on objectives/KKT as well as location.

The earlier placement/v 1 route first uses `scipy.optimize.nnls(maxiter=max(1000,20p))` and falls back to BVLS on RuntimeError/LinAlgError (`scripts/research_pipeline/pilot_evaluation.py:176–204`). The generic `inverse-model/solvers/nnls.py:49–75` instead contains a TRF fallback. Neither route should be attributed to repaired Phase 8. Validated-Jacobian and withdrawal boundaries are in H; do not restore historical N2/N3 results simply because “NNLS” appears in both packages.

### C5. Oracle Matched Filter — PRIMARY DIAGNOSTIC REFERENCE

\[
r_j=\|y-q_{\rm true}a_j\|_2^2,\qquad
s_j=\max_k r_k-r_j,\qquad \hat j=\arg\max_j s_j.
\]

Code: `scripts/research_pipeline/point_set_estimation.py:629–660`; the adapter refuses to run without magnitudes (`:745–748`). It searches location at a **known true magnitude**, unlike nearest signature's fitted amplitude. Its nonnegative scores are residual transforms, not leak magnitudes or candidate probabilities; cumulative coefficient-mass rules do not apply (`:652–654`). It is unavailable when the unknown leak's actual magnitude is not independently known.

The source describes optimality only for the assumed exact linear single-leak model with independent equal-variance Gaussian noise and a uniform location prior (`:632–645`). The actual observations can be nonlinear/mismatched. **No guaranteed accuracy upper bound is established.** The retained Phase-8 ledger explicitly calls it non-deployable and not a guaranteed upper bound (`scripts/network_design/localisation_validation.py:280–285`; `data/network_design/titahi_bay_gloaming_hill/localisation_validation/README.md:70`). Avoid “oracle ceiling” in §3.5.

## D. Nonlinear one-sparse estimator and numerical safeguards

### D1. Objective, exhaustive scope and bounds

For each permitted physical site j,

\[
\hat q_j\approx\arg\min_{0\le q\le q_{\max}}\|y-f_{C}(q e_j)\|_2^2,
\quad J_j=\|y-f_C(\hat q_j e_j)\|_2^2,
\quad \rho_j=\sqrt{J_j}/\|y\|_2.
\]

The approximate sign acknowledges that the inner optimiser is local. Every supplied candidate is fitted (`scripts/research_pipeline/nonlinear_estimation.py:508–550`, list comprehension over the full candidate list). There is no linear shortlist or screening. A is used only for all-candidate initial amplitudes `q₀ⱼ=[aⱼᵀy/||aⱼ||²]_+`, with zero-column energy replaced by infinity (`:493–505,527–530`). `A_S=None` runs from the supplied common default start. Exhaustive location enumeration does **not** prove global minimisation in q; source comments explicitly describe local bounded least squares and empirical grid checks (`:323–335,633–680`).

| Route | Implemented magnitude bound |
| --- | --- |
| Shared API | `[0,∞)` if `max_magnitude=None` (`scripts/research_pipeline/nonlinear_estimation.py:376`) |
| Historical n45 model-validation matrix | `[0,10D_state]` (`scripts/research_pipeline/experiment_matrix.py:186,413–417,981–989`) |
| Representation E2/E3/E4 | `[0,0.30D_state]` (`scripts/representation_study/config.py:42`; `scripts/representation_study/estimators.py:104–108`) |
| E5 rung nonlinear spot checks | Same `0.30D_state` (`scripts/representation_study/e5_cost_probe.py:243–253`) |
| Candidate-density and inherited SNR nonlinear helper | Same configured finite fractional bound, with scale passed from state consumption (`scripts/representation_study/candidate_density/stage1.py:857–864`; workload qualifications in G) |

These are search bounds, not known true leak magnitudes. Phase-8 five-estimator comparison does not itself include this nonlinear estimator (`scripts/network_design/localisation_validation.py:19–23`; `data/network_design/titahi_bay_gloaming_hill/localisation_validation/README.md:61`).

### D2. Optimisation and failure handling

`fit_candidate` calls SciPy `least_squares` on a scalar bounded parameter, with `xtol=ftol=1e-15`, `gtol=None`, and no explicit `method`/`max_nfev` override (`scripts/research_pipeline/nonlinear_estimation.py:61–62,386–393`). The source identifies the default route as trust-region reflective. Do not claim these termination tolerances are proved magnitude/objective error bounds.

On a ValueError or explicitly detected nonfinite q/function result, `_bounded_fallback` minimises the same residual-squared closure using `minimize_scalar(method='bounded')`, `xatol=1e-15×max(bound, 1)` and `maxiter=200`. It compares the returned interior value with q=0 and q=bound (`:261–310,397–404`). Other exception types are not universally caught by this function. If the generic API had no finite upper bound, the fallback substitutes `bound=1.0` (`:290`); consequently “identical feasible interval in every possible API invocation” is not supported. The audited production workloads use finite bounds, so this generic caveat need not obstruct their method description.

Each residual closure evaluation increments a counter and records hydraulic backend-flag failures, absolute residual failures, and relative continuity failures (`:350–374`). For supplied positive continuity scale D, an evaluated solve fails the relative criterion unless

\[
r_{\rm hyd}/D<10^{-9}.
\]

Source: `scripts/research_pipeline/nonlinear_estimation.py:128,363–373`. Precisely, `r_hyd` is the solver's scalar `solution['residual']`, computed as `max(||continuity||∞,||energy||∞)` (`forward-model-refined/core/solver.py:158–171`). Although these fields and protocols call the ratio “relative continuity”, the implementation takes the numeric maximum of flow-balance and head-loss residuals before dividing by D. It is not literally a pure continuity norm, and the mixed-unit maximum is not a dimensionally uniform physical error bound. This audit preserves the implemented acceptance rule rather than redefining it. A false MINPACK flag can coexist with an acceptable residual; the code retains both readings. Do not equate raw backend success with physical acceptability.

`CandidateFit.hydraulically_acceptable` means **zero recorded relative-continuity failures in that returned fit's residual evaluations** (`:169–172`). An unacceptable first fit is retried from `default_start`; an acceptable retry is preferred, otherwise the lower-objective fit remains flagged (`:433–490`). Both the occurrence of a retry and whether its answer was kept are retained. No truth label selects the retry. A final hydraulic solve is made at q̂ (`:406–429`), separately from the residual-evaluation counter. The final-solve fields and returned optimiser convergence flag are separate from `hydraulically_acceptable`.

**Boundary:** the shared exhaustive ranking does not discard flagged fits, replace all failed objectives by infinity, enforce optimiser success, or separately validate every final solve. Losing unacceptable fits can remain in the ranking with diagnostics. Nonfinite/zero-observation handling is not a universal completeness guarantee: `ρ` is NaN at zero observation norm (`:418`), and the block ranker does not explicitly reject nonfinite inputs (`:579–595`). This is not evidence of a failure in a retained positive-leak workload; it limits claims about all possible inputs.

### D3. CountingSolver, CheckedSolver and the winning fit

`scripts/representation_study/probes.py` provides two distinct wrappers:

- `CountingSolver` increments counts and directly calls the raw solver; no per-call gate or wrapper retry (`:53–82`).
- `CheckedSolver` checks finite heads and finite absolute residual below the profile tolerance, retries once with a presolve, then raises a gate failure (`:15–50`). It preserves the original backend flag as `backend_converged` while marking an accepted residual solve converged.
- `exact_probe(...,role='search')` selects CountingSolver; truth/verifier probes select CheckedSolver (`:115–123`).

The packed probe itself still retries once with Newton presolve if its first solution has nonfinite or relative continuity ≥`1e-9` (`scripts/research_pipeline/packed_probes.py:25–37`). Therefore “CountingSolver has no retry” is true of the wrapper, not of the complete probe path.

The representation adapter selects a seeded member of the winning tie set, then re-solves that winner with the strict verifier and requires finite relative continuity <`1e-9` (`scripts/representation_study/estimators.py:115–140`). This checks the reported winner even when a losing candidate has an unacceptable fit. In this adapter, the stored objective remains the search fit's value (`:118–119,167`); it does not recompute and compare the verifier's pressure objective. Candidate-density uses stronger stored-candidate checks for post-hoc pool replay (G/H). Do not transfer those stronger conditions to every E-series row by estimator name alone.

Corrected authority: `results/representation/audit_20260912/metadata_clarifications.json:7–11` and `docs/CORRECTIONS.md:24`. Historical manifest claims that every inner solve was individually gated are superseded without editing those manifests.

### D4. Baselines, presolves and counts

One baseline is computed per probe and reused for all candidate leak responses; each leak solve starts from those baseline heads (`scripts/research_pipeline/packed_probes.py:13–37`). Presolve supplies initial heads, not altered equations (`scripts/network_design/build_sensitivity_validation.py:208–226`). Separate truth/search/verifier probes can each have baseline construction costs; these are not necessarily inside a per-trial stopwatch/counter delta.

`n_hydraulic_evaluations` sums residual-closure evaluations from the **retained** fits (`scripts/research_pipeline/nonlinear_estimation.py:222–223,350–353`). It is not SciPy nfev, does not count the final solve at q̂, and does not include discarded-fit evaluation counts after retry selection. A probe evaluation can itself call the hydraulic solver twice. Newton presolve cost is another category.

The E-series CSV `n_solver_calls_total` is the search-probe count delta (`scripts/representation_study/estimators.py:85–86,166`), excluding a separate verifier's calls. `runtime_seconds` includes winner verification because the timer surrounds the estimator and verification (`:85,133–154`). Retained per-case accounting records search and verification totals separately (`scripts/representation_study/experiments/cross_representation.py:98–115`; `scripts/representation_study/experiments/e2_same_network.py:56–60`). It is elapsed wall time, affected by concurrency/host load, not isolated CPU time. `results/representation/audit_20260912/metadata_clarifications.json:10–11` explicitly prohibits interpreting it as total compute or an automatically comparable cross-arm speedup.

### D5. Nonlinear ties

Tie blocks use an **absolute difference in normalised residual** `ρ_j=||r_j||/||y||`, tolerance `1e-9`, not a relative difference in squared J. A new block is anchored at its smallest ρ; subsequent members must be within `1e-9` of that anchor, preventing chained merging (`scripts/research_pipeline/nonlinear_estimation.py:562–595`). The stored order within a block still follows raw residual values and carries no physical distinction. Point selection draws uniformly within block zero (`:196–220,618–627`). The selected point can therefore differ from `order[0]`, and its raw rank can exceed one. This matters for Top-k interpretation (F).

## E. Supporting, exploratory and withdrawn methods

| Method | Classification and actual role | Source and qualification |
| --- | --- | --- |
| OLS / pseudoinverse | SUPPORTING COMPARATOR / diagnostic | `scripts/research_pipeline/research_analysis.py:266–277`: `lstsq` or `pinv`; a small residual does not establish location. Source-excluding candidate selection is workload-specific. |
| Generic CV Ridge/LASSO classes | HISTORICAL or SUPPORTING COMPARATOR, depending on package | `inverse-model/solvers/ridge.py:69–100,129–149`; `inverse-model/solvers/lasso.py:75–99,328–339`: selected penalties, optional normalisation/clipping differ from Phase 8. Presence in the repository does not make them the primary controlled implementations. |
| Elastic Net | SUPPORTING COMPARATOR / EXPLORATORY EXTENSION | `scripts/research_pipeline/research_analysis.py:237–263` uses normalised columns and sklearn `positive=non_negative`; `inverse-model/solvers/elastic_net.py:81–105` has a native positive constraint. For z in fitted coordinates: `(1/(2m))||A_fit z−y||²+αρ||z||₁+α(1−ρ)||z||²/2`; unscale afterwards. Not a Phase-8 member. |
| Truncated SVD | SUPPORTING COMPARATOR | `scripts/research_pipeline/research_analysis.py:319–326`: retain r singular directions, clamp denominator below `1e-30`; rank clamped to `[1,len(s)]`. It is spectral truncation, not Ridge or a one-site search. |
| Positive Ridge | SUPPORTING COMPARATOR | Augmented true nonnegative least squares (`inverse-model/solvers/positive_ridge.py:55–83`; `scripts/research_pipeline/research_analysis.py:197–218`). Earlier TRF success flags alone are not independent validation. |
| Graph Positive Ridge | EXPLORATORY EXTENSION; original Phase-4 benefit HISTORICAL OR INVALIDATED | Scaled objective `||A_s x−y_s||²+λ||x||²+γxᵀLx`, x≥0; spectral-radius-normalised unweighted Laplacian and augmented system (`scripts/research_pipeline/graph_structured_inverse.py:25–62,65–113`). Use the verified replication, not the invalidated TRF benefit. |
| Regional/topology search | EXPLORATORY EXTENSION | Candidate-combination/within-cluster/refinement helpers (`scripts/research_pipeline/regional_search.py:23–55,58–114,146–209`); conditional on the proposed cluster/region. Not the exhaustive nonlinear estimator. |
| Nonlinear hydraulic shortlist refinement | EXPLORATORY EXTENSION | `scripts/research_pipeline/nonlinear_refinement.py:79–137,172–235`: shortlist supplied by a linear prediction, possible multi-leak/count selection, bounded hydraulic refits. BIC-style/linear-prior selection at `:239–264` differs from exhaustive one-sparse residual-only ranking. |
| Stacked reranking / ML | EXPLORATORY EXTENSION | `scripts/research_pipeline/stacked_reranker.py:62–145,182–236`: candidate features and a fitted logistic pipeline over a shortlist. No equivalent use in the five-estimator Phase-8 or two-estimator density design. |
| Exhaustive nonlinear one-sparse | PRIMARY METHOD in later E-series/density/SNR; separate from Phase-8 linear five | D/G; exhaustive over the permitted dictionary, with one scalar bounded fit per candidate. |

The graph replication constructs the scaled augmented problem and independently recomputes objective components (`scripts/research_pipeline/verified_topology_prior.py:159–173,205–281`), with separate KKT/reference comparisons. Its authoritative conclusion is **No Defensible Graph-Prior Benefit**, not “graph methods do not exist” or “graph priors can never help”. Original Phase 4 is withdrawn (`docs/CORRECTIONS.md:18`; `docs/archive/frozen_validation/NUMERICALLY_VERIFIED_TOPOLOGY_PRIOR_REPLICATION_PROTOCOL.md`; `results/workstreams/numerically_verified_topology_prior_replication_v1/RESULT_INDEX.md` and `completion_supplement_v3/FINAL_WORKSTREAM_REPORT.md`).

Method-level project attribution is supportable: shared hydraulic/linear foundations; separate network-reduction and point-estimation-validation workstreams integrated into S2; subsequent representation/density extensions; and a separate canonical nonlinear/ML track (`docs/RESEARCH_LOG.md:433–466,1388–1396,1422–1454`). These sources do not establish an individual author for every estimator. The Phase-6 delta remains pending Tharun sign-off (`docs/PROJECT_GUIDE.md:840–842`); do not turn a Git author or this pending decision into a contribution claim. The report's named individual-contribution statement needs an agreed contribution record if required.

## F. Candidate ranking, ties and point-versus-set definitions

### F1. Three different ranking contracts

| Contract | Actual implementation | Consequence |
| --- | --- | --- |
| Historical point/set exact-score ranking | Randomly permute each row, then stable descending score sort (`scripts/research_pipeline/point_set_estimation.py:782–803`) | Only exactly equal scores are randomised. `near_tie_rtol` counts near-top scores; it does not merge them for ranking. |
| Controlled Phase-8 / E-series linear ranking | Scenario-hashed uniform priorities; descending tolerance blocks (`scripts/network_design/localisation_validation.py:126–182`) | Same scenario keys share priorities across arms/methods. Tolerance is `1e-12+1e-9×max(max|s|,1)`, from code at lines 166–167, not simply `rtol×row_max`. Blocks anchor at their first sorted score. |
| Nonlinear ranking | Ascending ρ blocks; uniform draw in winning block (`scripts/research_pipeline/nonlinear_estimation.py:562–627`) | Block tolerance is in relative residual units; raw in-block order is not the seeded point selection. |

Phase-8 study/tie seeds are `20260814`/`20260815` (`scripts/network_design/build_localisation_validation.py:71–72`); the shared priority payload is `seed:key` hashed with SHA-256 (`scripts/network_design/localisation_validation.py:134–138`). E-series linear case keys and nonlinear packed-RNG keys differ (`scripts/representation_study/estimators.py:20–41,110–115`). SNR's later case-key correction and unresolved earlier-key scope are recorded in H/K. Reproducibility requires the dictionary order, key construction and seed, not only a generic seed number.

### F2. Point, Top-k, support and families

Define a point as the selected physical site ĵ and exact point success as `1[ĵ=j_true]`. For a declared ordering π, the fixed shortlist `S_k={π₁,…,π_min(k,p)}` has inclusion coverage `1[j_true∈S_k]`; Top-3/5/10 are k=3/5/10 instances, not separate regressions. `fixed_size_sets` and one-based true rank are `scripts/research_pipeline/point_set_estimation.py:806–811,831–836`. Phase 8 predeclares k=1/3/5 (`scripts/network_design/localisation_validation.py:23`; runner `:924–935`); Top-10 adds no information for its nine-location pool and is not a primary Phase-8 metric. Top-10 is meaningful for historical 44-site and expanded pools.

Phase-8 coefficient support is `s_u>1e-12` (`scripts/network_design/build_localisation_validation.py:943–952`; `scripts/network_design/localisation_validation.py:27`), not the top k sites and not a strict-positive truth set. Historical numerical validation uses a **relative** coefficient threshold `|x_j|>1e-9 max|x|` (`scripts/research_pipeline/estimator_validation.py:68–69,400–412`). Neither threshold may be transplanted as a universal definition.

Adaptive sets also exist: `s_j≥τ max s`, with all-zero scores admitting every candidate; or the shortest ordered prefix reaching a chosen fraction of coefficient-like mass (`scripts/research_pipeline/point_set_estimation.py:839–870`). Cumulative mass applies to Ridge/LASSO/NNLS score types, not residual scores. These sets are evaluation alternatives, not hidden changes to the fitted estimator.

Ambiguity-family credit asks whether truth belongs to the predicted site's precomputed family, rather than whether truth is one of the top k individual candidates. Cosine-threshold single-linkage families can chain; the function named `complete_linkage_families` instead constructs a greedy clique partition of mutually similar columns, not standard complete-linkage hierarchical clustering (`scripts/research_pipeline/point_set_estimation.py:199–254`). General family coverage requires the predicted set to intersect each truth node's family (`inverse-model/metrics/ambiguity.py:143–157`); it differs from ordinary candidate Top-k (`:176–180`). Noise/amplitude-adjusted separability sets use a different distance/critical-value construction (`scripts/research_pipeline/point_set_estimation.py:277–302`). None is identical to a nonlinear objective tie block, a hydraulic exact-reduction equivalence class, or the C6/C9 duplicate-record identity.

### F3. Physical versus record accuracy

At PN0466, the primary unique-location observation is generated once. Secondary raw-record Top-1 credit is `1/class_size` if the selected record belongs to the correct physical class, hence 1/2 for either C6 or C9. Raw Top-k credit averages membership over the class records (`scripts/network_design/localisation_validation.py:102–123`). Primary physical Top-1 receives full credit for PN0466. Do not double-generate PN0466 truth or report ten records as ten independent physical truths.

Historical model-validation `raw_exact_accuracy` and the quantity called rank-inclusive `top_1_recall` are also different. The former scores the seeded selected point; the latter checks `true_node_rank<=1` using the stored objective order, which can put truth first even when the seeded choice selected another tied site (`scripts/research_pipeline/experiment_matrix.py:994–1025,1191,1223–1224`; `docs/CORRECTIONS.md:23`). It is not automatically full-block credit to every tied candidate or the expected accuracy of a uniformly chosen tied point. Retain the actual rank definition behind that descriptive label.

### F4. Burden and distance

Phase-8 distance uses the **canonical Parent** graph for every representation: hop shortest path and shortest pipe-length path in metres (`scripts/network_design/localisation_validation.py:203–230`). Parallel graph edges take the minimum length. Incident-pipe burden sums each edge once if either endpoint is selected (`:233–241`); this is an inspection proxy, not an optimal crew route. Historical geometry/set metrics also report cardinality, diameter/dispersion, edges/length and misses (`scripts/research_pipeline/point_set_estimation.py:898–967`). Within-500 m success in later density/SNR work is based on Parent weighted path distance, not geographic straight-line distance. Definitions and effect sizes belong primarily in §3.7/Chapter 4.

### F5. Repaired final figure routes

There is no single repository-wide “final figure” scoring convention:

1. **Historical repaired all-five figure:** the local `scripts/visual_reports/legacy_poster_package/evidence.py:254–319` reads retained repaired raw-column scores, reranks exact-score ties with common seed `20260917`, computes true rank and Top-1/3/5/10, and asserts agreement with `repair_comparison_metrics.csv` (`:278–295`). It does not refit estimators. Its denominator is 42,840 usable locked-test trials per method from 47,520 planned slots, with failed/unusable slots explicitly disclosed (`:303–319`). Thus a repaired common-seed historical percentage must not be silently substituted into a caption citing the original historical ordering.
2. **Historical nearest-only shortlist route:** local `scripts/visual_reports/final_report_poster.py:2398–2421` uses the retained nearest-signature coverage table; it is a distinct extraction path, not automatically the all-five repaired result.
3. **Expanded-pool final figures:** `scripts/representation_study/candidate_density/wrapup_density.py:210–226` computes observed Top-1 from the selected point, but observed Top-3/5/10 from the retained raw truth rank. Tie bounds use the truth block's best/worst rank; within-500 m bounds use any/all winning-block sites. These are deliberately separate summaries.
4. The local report/poster builder explicitly compares `covered_curve_k1` with selected-point correctness (`scripts/visual_reports/final_report_poster.py:1521–1563`). It permits a rank-coverage confidence interval to represent a seeded-point metric only after outcome identity is checked (`:1587–1596`). It specifically declines that transfer for the nonlinear P9 curve where outcomes differ (`:1681–1733`). Chain 5th/95th percentiles are labelled as chain spread, not confidence intervals.

Consequently a Top-k curve's k=1 endpoint is not automatically the seeded Top-1 point accuracy for nonlinear ties. A confidence interval, tie interval and random-pool/chain spread answer different questions. Keep their labels and actual source fields together. This audit inspected these local implementations; it did not rebuild or visually certify any figure or establish which file is currently inserted in Prism.

## G. Estimator-by-workload comparison matrix

Abbreviations: NS = profiled nearest signature; R = signed Ridge ranked by absolute coefficient; L = nonnegative LASSO; B = NNLS/BVLS route; O = known-magnitude oracle; NL = exhaustive nonlinear one-sparse. D denotes state consumption with the workload's source-excluding convention. “9 truths” means the inherited nine selected physical sites, not a random network census.

| Workload / network | Search pool and unique truth sites | Observation generator / magnitude assumptions | Active estimators and settings | Tie / retained evidence authority |
| --- | --- | --- | --- | --- |
| 1. Historical n45 model validation / eight-cell matrix | 45-node historical network; full Jacobian has 45 columns including source; inverse restricts to 44 non-source candidates/truth sites; 12 sensors; primary matrix 25 states | Separate exact-linear `Aq` and nonlinear-hydraulic truth cells, clean/noisy. Truth 5/10/20% D; nonlinear q bound 10D | Linear-inverse cells NS/R/L/B/O; nonlinear-inverse cells NL only. Validated raw R relative `1e-4`, L `1e-9`, repaired solver variant; unit diagnostic settings differ | Linear exact-score seeded ranking; nonlinear residual tie blocks and separately seeded point; **HIST** below. N2/N3 NNLS withdrawals cannot be overwritten by an analogy to current cells |
| 2. Controlled Phase 8 Parent/Exact/Map | Networks 770/179/45; 12 sensors; raw 10 columns, nine physical truths; 336 controlled states | Parent nonlinear truth shared across all inverse arms; 5/10/20% D; clean once plus 30 repeats at σ=0.1 mm | NS/R/L/B/O; raw columns; R relative `1e-4`, L `1e-6`, repaired routes. No primary NL or Positive Ridge | Tolerance score blocks with common scenario priorities; primary unique Parent-node scoring; **P8** below |
| 3. E2/E3/E4 representation experiments | Nine unique candidates/truths, 12 sensors; states 195/34/114 | E2 Exact→Exact; E3 Parent→Exact; E4 Parent→Map. Truth 5/10/20% D plus exploratory 1%; clean and σ=0.05/0.1/0.2/0.5/1 mm, R=3 | NS+NL only; NS keeps scoring σ constant at `1e-4 m`; NL q≤0.30D; clean verification and noisy operational profiles | E-series linear Phase-8 keys; nonlinear packed keys plus exploratory-condition/magnitude tags; **REP** below. 1,728 trials/estimator/arm, including exploratory conditions |
| 4. E5 exact-reduction staircase | Six rungs k=0/209/312/413/512/610; node counts 770/561/466/370/275/179; nine truth/search sites, 12 sensors | Forward identity across 108 clean cases; linear broad grid as above; nonlinear spot-check nine locations at state 114, 10% D, noiseless | Full NS sweep; NL nine-trial spot-check per rung, bound 0.30D. Distinguish identity gate, linear pipeline timing and nonlinear per-trial timing | Original linear noise/key mismatch superseded for cross-run comparability; retained-bank E3 keys; sequential uncapped NL authority; **E5** below |
| 5. Primary candidate density P=9/20/45/90/178 | Exact 179-node network; exclude source; 178 distinct searchable sites, nine fixed truth sites; 12 sensors; three states | **Matched Exact truth and Exact inference**. Retained 5/10/20% D; exploratory 1%; same E-series noise grid | NS+NL; exhaustive inference once at P178, then stored-record slicing. NL bound 0.30D; 50 nested chains for intermediate pools, seed 20260921 | Every pool contains all nine truths. P9 guarantees truth searchable. Nonlinear block draw; linear pool-width-dependent priorities. **DENS** below; 1,296 primary / 1,728 all-condition trials per estimator/endpoint |
| 6. SNR V2 | P178; nine fixed truths; 12 sensors; three states | **Parent truth→Exact inference**. Fractions 0.001/0.002/0.005/0.01/0.02/0.05/0.1/0.2; σ=0/0.01/0.02/0.05/0.1/0.2/0.5/1 mm; clean once/noisy R3 | NS+NL; shared density candidate fitter with 0.30D bound; inherited anchor rows plus new inference; 4,752 paired trials | Original anchor keys retained, new-magnitude keys corrected to unique case IDs; strict selected-winner gates, all candidates retained. **SNR** below. Later analytic density curves use truth+P−1 sampled optional sites, not nine-always-included chains |
| 7a. Sensor-count characterisation | P178; nine truths; three states; 12-sensor reference plus five sampled subsets each at 9/6/3 sensors | Retained Parent truth/noise row slices and Exact sensitivity row slices; 5/10/20%, σ0.1 mm, R3; no new hydraulic or sensitivity computation | NS only; separate profiled q̂ and seeded score ranking; 243 trials/subset;3,888 total | Post-hoc descriptive; subset seed 20260926; conditional-on-sampled-subsets intervals. **SENS** below. Reference 12→subset 9 changes both count and placement |
| 7b. Historical placement pilots | Historical n45/12,44 non-source truths/candidates; later generalisation n45 and n60 with 44/59 candidates; not controlled Map | Nonlinear `state.truth` observations, q based on nominal demand;5/20% D,0.1 mm,R10; design/validation/test partitions | NS plus NNLS→BVLS fallback; no five-estimator controlled sweep or NL exhaustive comparison | Stable descending sort without seeded tie randomisation in this harness; failed forward cases logged/omitted from returned matrix. **PLACE** below; its rank-based inspection burden differs from pipe-length burden |
| 8. Point-versus-set investigations | Historical n45,44 eligible sites, 12 sensors; locked-test subset; raw/unit and original/repaired arms | Nonlinear nominal/mismatched hydraulic states;5/10/20% nominal D; locked 0.1 mm noise,R30 | Five score methods NS/R/L/B/O; sets applied to their scores rather than new inverse fits. Original raw L1e-9 vs repaired raw L1e-6; unit L1e-6/Rrelative 1e-6 | Original exact-score tie seed and repair common-seed comparison differ. Repaired historical figure conditional on 42,840 usable trials/method. **SETS** below; separate adaptive-size/operating-point decisions remain unresolved |

### G1. Exact authority and source map

The table combines implemented settings with the retained workload declaration; it is not a fresh recount of every raw row. Numerical performance values are intentionally left to Chapter 4.

- **HIST:** `scripts/research_pipeline/model_validation.py:327–351`; `scripts/research_pipeline/estimator_validation.py:183`; `scripts/research_pipeline/experiment_matrix.py:112–124,169–194,405–417,573–608`. Retained `results/workstreams/point_estimation_model_validation_v1/titahi_bay_gloaming_hill_n45_sensors12/phase6_run_manifest.json:11–28,146–147,863`; `analysis/RESULTS.md`; correction route `phase6_error_decomposition/compatibility_manifest.json`, `arm_metrics_legacy_jacobian.csv`, `arm_metrics_validated_jacobian.csv`, `validated_jacobian/run_config.json`. The later locked merge run is a separate `results/workstreams/s2_research_final_locked_evaluation_20260907/` package; its 185-field delta is not an authorised replacement headline (`docs/RESEARCH_LOG.md:1388–1420`).
- **P8:** `data/network_design/titahi_bay_gloaming_hill/localisation_validation/PREREGISTRATION.json`, `gate_results.json`, `validation_summary.json`, `solver_diagnostics.csv`, `array_schema.json`, `MANIFEST.json`. The schema records raw scores `(3,5,336,31,27,10)` and unique orders ending in 9; stored float32 scores and uint8 orders are different artifacts. Ranking occurs before float32 score storage (`scripts/network_design/build_localisation_validation.py:908–922`), so reranking rounded stored scores is not guaranteed to reproduce retained order. Use retained order for frozen outcomes.
- **REP:** `docs/STAGE1_PREDECLARATION.md:22–24,42–107,123–139,159–166`; `scripts/representation_study/experiments/e2_same_network.py:32–61,127–147`; `scripts/representation_study/experiments/cross_representation.py:82–115`; `scripts/representation_study/config.py:19–49`. Completed matched E2: `results/representation/E2_matched_20260912/manifest.json`; E3/E4: `results/representation/execution_20260912/comparison/E3/manifest.json` and `comparison/E4/manifest.json`, with `case_results.csv`. Execution inventory `phase2_completion_audit.json` and metric authority `metrics/metrics_manifest.json` under the same execution root. `results/representation/E2_extended_20260912/manifest.json` explicitly records `aborted_environment_mismatch`; do not cite it as completed matched E2.
- **E5:** `docs/STAGE1_PREDECLARATION.md:151–166`; unchanged declaration plus post-execution `docs/archive/E5_INTERPRETATION_NOTE.md`; `results/representation/e5_20260915/` for retained identity/structural evidence; `results/representation/e5_rerun_noisebank_20260916/manifest.json` and `1F_linear/1F_linear_summary.json` for sequential retained-bank linear workload; `results/representation/e5_rungs_clean_20260921/manifest.json:37–59` and `figures/tables/nonlinear_tractability.csv` for full-ladder nonlinear runtime, linked to the six source trial JSONLs. Its old `efig03_speed_vs_accuracy` is itself superseded for plotting stale linear values (`docs/CORRECTIONS.md:43`); a package name containing “clean” is not blanket authority for every figure in it.
- **DENS:** `docs/CANDIDATE_DENSITY_PREDECLARATION.md:24–65,93–103,127–139`, Addenda 01/02; `scripts/representation_study/candidate_density/config.py:19–42,61–81`, `scripts/representation_study/candidate_density/stage1.py:824–912`, `scripts/representation_study/candidate_density/selection.py:53–123`. Retained `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/manifest.json`, `04_inference_pool178/manifest.json`, `05_rung_slices/manifest.json`, `06_tables/primary_claim.json`. Completed inference records 3,456 estimator rows and 615,168 candidate records (both estimators/all conditions). Original GF1 failure and its tie-interval re-evaluation live under `results/candidate_density/candidate_density_followup_20260923/02_gf1_anchor/`; use `docs/CANDIDATE_DENSITY_FOLLOWUP_ADDENDUM_02.md:22–32,47–62` to interpret it. Follow-up truth diversity is a separate design, not an expansion of the primary nine-site denominator.
- **SNR:** `docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md:24–81,115–124,153–158`; `scripts/representation_study/candidate_density/snr_inference.py:145–159,189,210–244`; `scripts/representation_study/candidate_density/snr_detectability.py:85–120`. Retained `results/candidate_density/snr_detectability_20260926_v2/inference_manifest.json`, `03_pilot/key_replay/`, `05_analysis/manifest.json`, and current successful `results/candidate_density/snr_detectability_20260926_v2/07_verification/delivery_verification.json:2–30,54–59` plus `07_verification/validated/inference_verification.json`. Final delivery records 9,504 estimator rows and 1,691,712 candidate records. A failed verifier report in a different subdirectory is not the final verdict. Later analytic pools: `scripts/representation_study/candidate_density/snr_derive.py:124–131`.
- **SENS:** `scripts/representation_study/candidate_density/sensor_count.py:60–74,106–172`; `results/candidate_density/sensor_count_20260926/analysis_plan.json`, `subsets.csv`, `results/candidate_density/sensor_count_20260926/manifest.json:2–30,58–66`, `trial_rows.csv`, `summary.csv`. Recorded 3,888 accepted trials, 692,064 candidate records, zero hydraulic solves and zero sensitivity rebuilds. Scope correction: `docs/CORRECTIONS.md:46`.
- **PLACE:** `scripts/research_pipeline/pilot_evaluation.py:122–221,316–356`; `scripts/benchmarks/run_solver_placement_pilot.py:217–227`. Retained `results/current/sensor_placement_rejection_pilot_v2/config.json:8–44,71–107`; `results/current/solver_placement_generalisation_pilot_v1/n45_sensors12/config.json:36–57,88–92` and corresponding n60 config. Placement scope and inherited reference-layout provenance are distinct (`docs/RESEARCH_LOG.md:2649–2660`; `scripts/generate_realistic_map_network.py:1295–1320`).
- **SETS:** `scripts/benchmarks/run_point_vs_set_estimation.py:254–256,304–305,432–438`; original `results/workstreams/point_vs_set_estimation_v1/SCORING_CONFOUND_PREREGISTRATION.md`, `BVLS_AUDIT.md`, `CLOSE_OUT.md`; repaired `results/workstreams/point_vs_set_estimation_v1_repaired/analysis/SOLVER_REPAIR.md:7–18,109–114`, `analysis/repair_comparison_metrics.csv`, and raw/unit repaired subpackages. Final local extraction in F5 retains its own common-seed order and trial-index provenance.

### G2. Controls that must accompany interpretation

The historical n45 network and controlled 45-node Map network are distinct (`docs/PROJECT_GUIDE.md:8–11`); matching node count is not matching dataset lineage. Ten Phase-8 records mean nine physical sites. P9 guarantees inclusion of each tested truth; P178 expands the pool without randomising the nine primary truths. The same estimator name can refer to different alpha, scaling, backend, sign or tie policies. Oracle results always retain their unavailable-magnitude label.

Later SNR analytic pools condition on a particular truth and sample P−1 of 177 other candidates; the original density chain retains **all nine** original truth sites in every pool. These answer different pool-design questions (`scripts/representation_study/candidate_density/snr_derive.py:124–131`; `docs/CANDIDATE_DENSITY_PREDECLARATION.md:37–56`). No unqualified “candidate-density curve” should conceal that distinction.

## H. Reproducibility, numerical validity and corrections

### H1. Numerical contracts are workload-specific

The retained Phase-8 summary records gates A/B/C passed (`data/network_design/titahi_bay_gloaming_hill/localisation_validation/validation_summary.json:5–9`). Its Parent/Exact equivalence table explicitly permits NNLS/LASSO raw-record ranking differences while recording identical unique-location rankings and duplicate-allocation nonidentifiability (`:14–25,54–64`). This supports physical-location equivalence within that retained workload, not uniqueness of raw coefficients or a new independent solver certificate from this audit.

| Numerical issue | Supported implementation/evidence | Limit to preserve |
| --- | --- | --- |
| Raw versus scaled fitting | Phase 8 raw; optional unit scaling explicitly unscales coefficients (`scripts/research_pipeline/point_set_estimation.py:351–367,693–744`) | Unit scaling changes physical-coordinate penalties; equal numeric alpha is not equal regularisation across parameterisations |
| Ridge conditioning | Normal-equation mapping compared with same-alpha SVD (`scripts/research_pipeline/estimator_validation.py:549–596`) | No universal normal-equation stability claim; no guarantee coefficients have useful localisation |
| LASSO numerical validity | Independent relative KKT residual, warm-start failure counts, iteration-cap nonconvergence retained (`scripts/research_pipeline/point_set_estimation.py:424–454,583–626,735–743`) | `lasso_tol=1e-7` is not repaired-active-set tolerance; some historical unit repaired census rows still exceed KKT tolerance (`results/workstreams/point_vs_set_estimation_v1_repaired/analysis/SOLVER_REPAIR.md:13`) |
| BVLS validity | Actual bounded optimisation; independent validation helpers (`scripts/research_pipeline/estimator_validation.py:337–398`) | Production `.x` wrapper itself does not inspect success/KKT for every solve; historical backend success is insufficient |
| Validated Jacobian | Historical validation rebuild at root tolerance 1e-14, forward epsilon 1e-5 (`scripts/research_pipeline/experiment_matrix.py:581–608`; `scripts/research_pipeline/estimator_validation.py:48–53`) | Do not infer this historical root tolerance applies to all noisy representation solves |
| E-series profiles | Operational `tolerance=1e-6,root_tolerance=1e-12`; verification `1e-8,1e-14` (`scripts/representation_study/config.py:37–38`) | Noisy results retain operational profile; exactness gates use verification profile. A hydraulically acceptable final winner does not mean every inner call was gated |
| Density/SNR replay | Every nonlinear candidate independently re-solved and its acceptance stored (`scripts/representation_study/candidate_density/stage1.py:867–898`) | Verification checks hydraulic continuity, not an independently recomputed pressure-objective equality certificate. Failed records are retained; winner gate does not substitute another candidate |
| SNR G-head | Smallest-magnitude Parent/Exact probes; finite output, relative hydraulic residual<1e-9, production/tight sensor differences compared (`scripts/representation_study/candidate_density/snr_detectability.py:85–120`) | Extension of minimum-magnitude check to larger magnitudes is an approved worst-case assumption, not an all-magnitude certificate (`docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md:153–158`) |
| Seeded reproducibility | Source/dictionary ordering, profile, noise bank and key policy retained | Seed alone is insufficient; pool width affects linear priorities (`scripts/representation_study/candidate_density/selection.py:97–108`) |
| Zero/nonfinite data | Score API rejects nonfinite/negative outputs; nonlinear fit checks and fallback documented | Generic nonlinear rank/zero-observation inputs do not have a universal rejection contract; no evidence for claiming all possible optimisations return valid/unique answers |
| Hydraulic residual terminology | The backend stores the maximum of infinity-norm continuity and energy residuals (`forward-model-refined/core/solver.py:158–171`); nonlinear gates divide that scalar by state consumption | Protocol “relative continuity” is an implementation label. Do not transcribe it as a pure flow-balance norm or claim a dimensionally uniform combined physical error bound; D2 |

SNR final delivery explicitly retains 453 hydraulically unacceptable search fits, two independent candidate-verification failures and three bounded fallbacks, while **all selected winners pass**. It also identifies 35,244 reused nonlinear records lacking auxiliary optimiser/backend fields (`results/candidate_density/snr_detectability_20260926_v2/07_verification/delivery_verification.json:54–59`). These are material limits to an “all fits valid/all diagnostics present” claim, not reasons to erase rows or reverse the selected-winner result. Failed selected fits are zero-scored in the downstream metrics rather than silently replaced (`scripts/representation_study/candidate_density/wrapup_density.py:217–226`; `docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md:115–124`).

### H2. Corrections and stale statements to exclude from drafting

1. **Original Phase 4 graph-prior improvement is invalidated.** Use the verified replication's negative benefit verdict, preserve its two primary test KKT failures, and do not describe the pre-test gate as proof of universal later validity (`docs/CORRECTIONS.md:18`; `docs/PROJECT_GUIDE.md:327–350`).
2. **Historical NNLS/BVLS withdrawal includes N2 and N3.** The validated Jacobian changes nonlinear-clean inversion as well as exact-linear-clean inversion. Nonlinear generation does not protect a linear inverse that still reads the contaminated A (`docs/CORRECTIONS.md:22`; `docs/Point-Estimation Model Validation.md:3355–3373`). The frozen `results/workstreams/point_estimation_model_validation_v1/titahi_bay_gloaming_hill_n45_sensors12/analysis/RESULTS.md:365–366` retains narrower N3-only final wording; the active correction supersedes it. Compatibility replay changes the Jacobian in its declared historical route; it is not identical to the primary 25-state eight-cell workload (`docs/Point-Estimation Model Validation.md:4763–4765`).
3. **Original numerical LASSO outputs are not repaired evidence.** Coordinate-descent/KKT failures and LARS-only premature stopping are documented. Use repaired raw-column evidence for the final repaired comparison. Do not claim raw v 1 and repaired point/set used an identical selected alpha: the repair report's own arm table lists 1e-9 versus 1e-6 (`results/workstreams/point_vs_set_estimation_v1_repaired/analysis/SOLVER_REPAIR.md:3,109–114`). The report's “identical penalties re-selected” wording is overgeneralised if read as one fixed raw penalty. Unit repaired census non-convergence is 0.1%, so “all repaired outputs passed” also overstates the table (`:7–18`).
4. **Fallback is not non-convergence.** The old 82.1% combined fallback/nonconvergence statement was not an NNLS rate. The detailed BVLS audit corrects it to 15.2% raw and 2.5% unit for its particular full-grid census (`results/workstreams/point_vs_set_estimation_v1/BVLS_AUDIT.md:22–35,136–141`). These differ from 17.2%/1.5% fallback in the separate 3,111-solve repair census (`results/workstreams/point_vs_set_estimation_v1_repaired/analysis/SOLVER_REPAIR.md:7–18`). Preserve the census/parameterisation label; neither is a universal solver rate.
5. **CountingSolver metadata is superseded.** Inner calls are not individually gated; CSV search counts exclude separate verification; wall time includes verification and host load (`docs/CORRECTIONS.md:24`; `results/representation/audit_20260912/metadata_clarifications.json:7–11`).
6. **Historical raw point accuracy and rank-based recall differ.** Use actual fields/definitions and preserve the corrected NN0 distinction (`docs/CORRECTIONS.md:23`; F3). Final nonlinear P9 figure CI transfer is explicitly rejected when rank outcomes differ from seeded-point outcomes (F5).
7. **E5 originally used different noise/tie mapping.** The original endpoint remains valid only under its original protocol; the retained-bank rerun is the cross-study comparability authority. The difference is attributed to noise mapping plus tie key (`docs/CORRECTIONS.md:26`; `e5_rerun_noisebank_20260916/gap_attribution.json`). This audit does not rerun either result.
8. **Parent nonlinear non-completion is withdrawn.** The earlier capped 24-way experiment did not establish estimator non-convergence. The later sequential uncapped protocol completed all declared rungs/trials. Keep the 90.7× full linear sweep-pipeline ratio separate from the 140× nonlinear per-trial ratio (`docs/CORRECTIONS.md:27–32`). Also keep the Phase 9 matched 40-forward-solve ratios separate (`:41`). The obsolete E5 `efig03` plots stale values despite an updated caption and is marked superseded (`:43`). Outcome/timing ratios belong in Chapter 4, with workload labels.
9. **BLAS metadata has an erratum.** `--pin-blas` was a compatibility no-op; shell environment/override records establish actual pinning, not flag presence (`docs/CORRECTIONS.md:40`; `docs/BLAS_MANIFEST_ERRATUM.md`). Preserve original manifest bytes and the override.
10. **Candidate-density G0/G1 authority changed by addendum.** Addendum 02 fixes the system environment and scoped matrix-build comparisons; it withdraws the original G1 objective threshold and requires exact prediction/rank agreement only for cases untied in both arms (`docs/CANDIDATE_DENSITY_ADDENDUM_02.md:14–18,29–60`). A generic claim that all original G1 tests still apply is wrong.
11. **GF1's failed raw rank gate is preserved.** A large collapsed-amplitude tie block made raw in-block rank an unstable criterion. Addendum 02 uses tie-block intervals; the re-evaluation passes without erasing the original failure (`docs/CANDIDATE_DENSITY_FOLLOWUP_ADDENDUM_02.md:22–32,47–62`; `docs/CORRECTIONS.md:36`).
12. **SNR pilot key collision is corrected locally.**27 rows were rekeyed from retained fits and six selected winners changed; no candidate fit was rerun (`docs/CORRECTIONS.md:39`; `scripts/representation_study/candidate_density/snr_inference.py:229–233`). Earlier-package collision scope remains unanalyzed (`docs/CORRECTIONS.md:52`).
13. **Sensor provenance and truth overlap require correction.** Four of nine truths, not two, are sensors: PN0019/PN0048/PN0466/PN0520 (`docs/CORRECTIONS.md:35`; `scripts/representation_study/config.py:21–27`). The 12-sensor layout is inherited weighted-betweenness/spatial-spread reference placement; no localisation-optimised design criterion is documented for these 770/179 studies (`docs/CORRECTIONS.md:46`; `scripts/generate_realistic_map_network.py:1295–1320`). Historical placement-optimisation pilots are separate evidence.
14. **Bootstrap definitions differ.** E-series uses paired case resampling B10,000; density H1 uses hierarchical paired state→case→(sigma,replicate) resampling B2,000, seed 20260802; truth-diversity C1 uses location resampling (`docs/CORRECTIONS.md:45`; `docs/STAGE1_PREDECLARATION.md:189–198`). These are evaluation definitions for §3.7, not estimator objectives.

### H3. Provenance and verification receipt

Keep manifest fields distinct: repository HEAD; retained `code_commit`; `code_provenance.commit`/dirty source hashes; preregistration/addendum hashes; `predeclaration_commit_gate.base_commit`; and any explicit commit-gate waiver. Density schema records these separately (`scripts/representation_study/candidate_density/stage1.py:174–209`). A commit value alone does not identify dirty working-tree code.

E2 matched/E3/E4 manifests inspected here record code commit `d176f7c465571ed03884227adfb0fd51ba0dde32` with source hashes/dirty provenance and Python 3.12.10/NumPy 2.5.1/SciPy 1.18.1. The same nominal commit is not the present HEAD and does not collapse source hashes into it. E5 retained-bank provenance uses `source_head`/`git_head_at_finalization` and an `environment` object rather than the E-series schema. The E5 clean-ladder figure manifest links individual execution trial artifacts and an execution protocol; it is not a substitute for each rung runner's execution manifest.

The audit inspected test source for the relevant contracts: `tests/test_localisation_validation.py:19–118` (duplicates, ties, distances, estimator adapter); `tests/test_point_set_estimation.py:384–519` (KKT/repair and diagnostics); `tests/test_nonlinear_estimation.py:65–208` (non-chaining ties, exhaustive fitting, starts, hydraulic residuals and independent scans); `tests/test_representation_cross_runner.py:9–43` and `tests/test_representation_gates.py:34–57` (arm-index verification/profile/retry handling). These are evidence of intended regression coverage, **not freshly passing tests**. No test suite, linter, numerical reproduction, raw-payload census or figure render was run. Git/status and audit-file structural/reference checks are the only fresh delivery checks.

Some large SNR payloads are explicitly retained locally outside Git; a clone/manifest alone does not supply them (`docs/RESEARCH_LOG.md:2505–2509,2572–2603`). This report relies on inspected retained verification records where stated; it does not claim independent full replay of 1.69million candidate records. Historical result paths in hashed manifests may retain pre-relocation strings; resolve them using the correction register without editing frozen bytes.

## I. PASS / CORRECT / SOURCE NEEDED claim audit

PASS means directly supported within the named workload, not a universal theorem or fresh numerical reproduction. CORRECT supplies the needed amendment. SOURCE NEEDED identifies an evidence gap rather than declaring the claim false.

| Proposed technical statement | Verdict | Supported replacement / reference |
| --- | --- | --- |
| Inverse observations are leaked-minus-baseline source-referenced head-drop residuals | PASS | B1; hydraulic/observation code and superseding sign clarification |
| Every inverse problem here is underdetermined because m<p | CORRECT | Phase 8 is 12×10 raw /12×9 unique; expanded pool and historical 44 are wider than 12. Rank/correlation still matter; B1 |
| Single-leak truth forces all linear estimates to be one-sparse | CORRECT | Joint Ridge/LASSO/NNLS have no cardinality-one constraint; B2/C |
| Every estimated coefficient is nonnegative | CORRECT | Ridge is signed, ranked by absolute coefficient; C2 |
| All five scores are calibrated probabilities or comparable fitted magnitudes | CORRECT | Fit statistics versus coefficient scores differ; C1–C5 |
| Nearest Signature profiles an unknown nonnegative amplitude | PASS | `scripts/research_pipeline/pilot_evaluation.py:207–221`; C1 |
| Nearest Signature is unnormalised correlation, or its returned score is cosine | CORRECT | Energy-normalised squared positive projection; cosine ranking equivalence only for a fixed row; C1 |
| Phase 8 nearest-signature function returns a magnitude | CORRECT | Score only; later adapters compute separate q̂; C1 |
| Phase 8 Ridge uses absolute alpha 1e-4 and positive coefficients | CORRECT | Relative trace/p penalty, signed solution, absolute ranking; C2 |
| Phase 8 Ridge and Positive Ridge are interchangeable | CORRECT | Different feasible sets and implementations; C2/E |
| Phase 8 LASSO uses alpha 1e-6 with raw physical columns and true nonnegative optimisation | PASS | `scripts/network_design/build_localisation_validation.py:76–85`; C3 |
| Repaired LASSO is sklearn coordinate descent to tolerance 1e-7 | CORRECT | LARS support plus active-set least-squares blocks and independent KKT check; C3 |
| LARS alone constitutes the repaired LASSO | CORRECT | Path termination can precede requested alpha; active-set refinement essential; C3 |
| Raw LASSO alpha is identical across all historical/current studies | CORRECT | Historical model matrix/raw v 1 uses 1e-9; repaired point/set/Phase 8 uses 1e-6; C3/G/H |
| NNLS/BVLS is unconstrained least squares followed by clipping | CORRECT | True bound-constrained optimisation; C4 |
| Phase 8 NNLS always uses scipy.nnls with occasional BVLS fallback | CORRECT | Repaired Phase 8 always uses BVLS; placement/v 1 uses fallback; C4 |
| Successful backend flags independently certify every fitted coefficient vector | CORRECT | KKT/objective/residual checks have separate workstream scope; C3/C4/H |
| Known-magnitude Oracle MF needs the true q | PASS | `scripts/research_pipeline/point_set_estimation.py:629–660,745–748`; C5 |
| Oracle MF is an operational estimator or guaranteed accuracy upper bound | CORRECT | Unavailable-magnitude diagnostic; no universal upper-bound theorem; C5 |
| Later nonlinear estimation fits every candidate | PASS | `scripts/research_pipeline/nonlinear_estimation.py:537–550`; D1 |
| Exhaustive candidate search proves global scalar-magnitude optima | CORRECT | Inner solver local; empirical scans validate stated cases, not all inputs; D1/D2 |
| Linear A screens candidates before exhaustive nonlinear fitting | CORRECT | All-candidate starting amplitudes only; D1 |
| One universal nonlinear magnitude bound applies everywhere | CORRECT | Generic unbounded /historical 10D /later 0.30D; D1/G |
| Every inner hydraulic call is individually gated by CheckedSolver | CORRECT | Counting search, fit diagnostics, checked truth/verifier distinguish stages; D3 |
| All accepted winners imply all search fits are acceptable | CORRECT | SNR explicitly retains unacceptable losing fits and candidate-verification failures; H1 |
| The quantity gated as relative continuity is exactly a pure continuity norm divided by D | CORRECT | Backend scalar also takes the numeric maximum with energy residual; preserve the implemented definition and its unit limitation; D2/H1 |
| E-series stored objective was independently recomputed during winner verification | SOURCE NEEDED | Current adapter checks hydraulic continuity only; objective retained from search; D3 |
| `n_hydraulic_evaluations` equals total hydraulic solves | CORRECT | Closure counters/kept fits versus retries/final/verifier/baselines; D4 |
| CSV `n_solver_calls_total` includes separate winner-verifier calls | CORRECT | Search counter delta; metadata erratum; D4 |
| Nonlinear “objective tie tolerance 1e-9” means relative squared-J tolerance | CORRECT | Absolute difference in normalised residualρ, anchor-based blocks; D5 |
| Historical near-tie rtol randomises near-equal linear scores | CORRECT | Historical exact-score sorter merely counts near ties; F1 |
| Phase 8 linear tie tolerance is exactly 1e-9 times row maximum | CORRECT | Additive 1e-12 and scale floor max(max|s|,1); F1 |
| P8 has ten independent candidate truth locations | CORRECT | Ten records, nine physical sites; C6/C9 bothPN0466; B/F |
| Duplicate coefficients can be aggregated before or after fitting with identical results | CORRECT | Raw-coordinate penalty/nonuniqueness effects; B3 |
| Top-k, nonzero support and ambiguity-family coverage are the same metric | CORRECT | Separate rules and thresholds; F2 |
| Nonlinear selected Top 1 always equals its stored raw-rank k 1 coverage | CORRECT | Seeded winner can differ within block; F3/F5 |
| Top-10 is a primary informative shortlist on the nine-site Phase 8 pool | CORRECT | P8 declares 1/3/5; Top 10 informative only for larger dictionaries; F2 |
| Historical n45 is the 45-node controlled Map arm | CORRECT | Distinct lineage; G |
| P178 accuracy is a network-wide random truth census | CORRECT | Primary nine selected truths retained; broader pool only; G |
| All original nine truths are non-sensor sites / only two are sensors | CORRECT | Four-site overlap, corrected register; H2 |
| Sensor-count reference layout is optimised specifically for leak localisation | CORRECT | Inherited graph/spatial reference, count/placement mixed; G/H |
| Original Phase 4 establishes graph-prior improvement | CORRECT | Withdrawn; verified verdict No Defensible Graph-Prior Benefit; E/H |
| A small residual or a KKT-valid fit guarantees correct localisation or unique coefficients | CORRECT | Collinearity/nonunique optimal faces; C3/C4/H |
| E5 Parent cap failure proves nonlinear infeasibility | CORRECT | Withdrawn execution-protocol inference; use uncapped sequential workload; H2 |
| Every current figure in a clean-named package agrees with its corrected caption | CORRECT | Explicit stale efig 03 erratum; G/H |
| Individual ownership of each estimator can be assigned from Git metadata | SOURCE NEEDED | Agreed method-level contribution record required; E/K |
| Current audit establishes agreement with frozen Plan v1.1 and provisional Prism sentences | SOURCE NEEDED | Those documents were not supplied/located; A/K |
| Earlier packages are unaffected by the SNR tie-key collision | SOURCE NEEDED | Scope explicitly unanalyzed/closed after freeze; K |

## J. Recommended compact §3.5 subsection plan

This is a proposed allocation for drafting, not a draft or modification of Report Plan v1.1.

1. **Inverse coordinates and physical constraints.** One short introduction using `y≈Ax+ε`, ordered sensor/candidate coordinates, one-site truth versus joint coefficient solutions, and the distinction between sign constraints and sparsity. Refer back to §3.4 for h/y/A construction rather than re-deriving hydraulics.
2. **Linear estimator definitions.** One compact equation table for profiled NS, relative-penalty signed Ridge, repaired nonnegative LASSO, bounded NNLS/BVLS and known-magnitude Oracle MF. Include output score/direction and the actual Phase 8 raw-column settings. State that the oracle is diagnostic, and that the generic legacy solver classes are different implementations.
3. **Exhaustive nonlinear one-sparse estimation.** Per-candidate bounded scalar hydraulic fit, all-candidate sensitivity initialisation, production 0.30D bound for later experiments, local optimisation plus fallback/retry, and search-versus-winner validity. Mention historical 10D only if the historical validation matrix is part of the reported methods.
4. **From estimates to locations and shortlists.** Higher-score/lower-residual ordering, duplicate records→physical Parent identities, seeded ties, fixed Top-k versus coefficient support. A short pointer to the separate metric definitions prevents equating rank-based k 1 with seeded point accuracy.
5. **Implementation scope note.** Five linear methods in Phase 8; NS/NL in later representation/density/SNR; NS-only sensor-count. Mention supporting/exploratory methods briefly if their results are retained in the final report; do not give each repository method equal space.

Place observation sign, noise construction, Jacobian epsilon and row/column alignment principally in **§3.4**. Place full accuracy/coverage/burden equations, denominator/failure handling, bootstrap/tie intervals and runtime estimands in **§3.7**. Place actual rankings, percentage changes, solver failure frequencies, graph negative result, density/SNR effects, correction comparisons and speedup numbers in **Chapter 4**. Keep provenance/repair history in an appendix or source note unless essential to understanding which method generated a result. Attribution belongs in the agreed contribution statement, not an invented estimator-by-author table.

## K. Genuine unresolved evidence questions and drafting impact

| Question | Evidence state | Does it block drafting? |
| --- | --- | --- |
| Exact frozen Plan v1.1 / provisional §3.3–3.4 notation and wording | NOT FOUND in inspected text; no live Prism manuscript supplied | Does not block source-backed method drafting. Blocks certification of plan/manuscript consistency and exact subsection numbering |
| Which final figure package/version is actually inserted in Prism? | Multiple local working extractors and retained sources; no manuscript insertion inspected | Does not block objectives/algorithm definitions. Blocks matching a quoted figure to one metric/seed/denominator without its actual asset |
| Individual method ownership/shared-versus-individual contribution | Workstream separation documented; per-method individual authorship insufficient | Blocks individual attribution only. Use project/workstream-level wording pending an agreed contribution record |
| Phase 6 merge 185-field delta | Explicitly unverifiable/pending sign-off (`docs/CORRECTIONS.md:51`) | Blocks replacement headline/merged-result claim, not the verified estimator specification |
| k 4 versus k 10 headline operating point and support threshold choice | Pending sign-off (`docs/CORRECTIONS.md:50`; historical closeouts) | Does not block fixed Top-k definition. Blocks claiming one agreed final adaptive/headline operating point |
| Earlier inherited nonlinear tie-key collision scope | Closed without analysis after freeze (`docs/CORRECTIONS.md:52`) | Does not block describing each retained key policy. Blocks declaring earlier packages collision-free; no new analysis is proposed here |
| Global optimality, unique estimates and inference at all possible inputs | No general theorem/all-input numerical certificate found; code has local scalar optimisation and generic edge-case limits | Does not block accurate bounded empirical methods. Omit universal guarantees |
| Independently recomputed final pressure-objective consistency for every E-series winner | Winning-fit adapter checks hydraulics, does not compare verified pressure objective; retained audit scope narrower | Does not block reporting implemented checks. Blocks saying every stored nonlinear objective is independently recertified |
| Full raw-record reproduction from a fresh clone | Some large payloads locally excluded; retained manifests/verifiers available | Does not block methods handover. Blocks claiming this static audit independently reproduced every fit/outcome or guarantees clone completeness |

The requested A–K topics are covered at source/retained-evidence level. Coverage of historical auxiliary methods and test files is targeted, not an assertion that every script, optimiser output or raw row was independently validated. There is no unresolved blocker to drafting a compact, qualified §3.5; the outstanding items limit manuscript alignment, attribution, particular result substitutions and universal validity claims. Existing source, frozen results, protocol bytes and manuscript remain unchanged.
