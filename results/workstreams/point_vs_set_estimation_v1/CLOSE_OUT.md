# Point-versus-set estimation: close-out

Written by hand as a reading guide. Every number quoted below is present in a
table or a generated document named beside it; nothing here is a new
measurement. Where a figure disagrees with an earlier statement, the earlier
statement is named and withdrawn rather than quietly replaced.

Working tree is dirty and uncommitted, by instruction.

---

## 1. What survived unchanged

**The headline ordering of the estimators.** Nearest-signature has the highest
exact accuracy, the highest coverage at k=5 and k=10, and the lowest median true
rank, among the deployable estimators. That holds in all four arms of the
solver-repair comparison — raw and unit columns, before and after the repair —
with the winner identical to four decimal places
(`point_vs_set_estimation_v1_repaired/analysis/repair_headline_claims.csv`, 16
rows, all `claim_holds = True`).

**The structural reading of NNLS's set-estimation deficit.** Its coverage at
k=10 is 0.41 after repair against nearest-signature's 0.89. The pre-registered
explanation — that its support is smaller than the set being requested — is
untouched by anything below.

**The scoring-confound conclusion.** Nearest-signature is identical to three
decimals across all four scoring arms; it remains the reference control and it
still passes.

**The mid-year 43.2% / 68.2% figures.** Unaffected by the solver defect, on two
independent lines of evidence (`BVLS_AUDIT.md`). No mid-year artefact was read
for anything except its solver call, and none was modified.

**Both v1 evidence packages.** Byte-identical; every new arm went to a new
directory.

---

## 2. What was revised

### 2.1 The "82.1% of NNLS solves fell back to BVLS" figure is wrong

This was the premise of the whole audit and it does not survive reading the log
per method. v1 wrote **two different failure modes through one channel**: an NNLS
*fallback*, and a LASSO *non-convergence*, both under
`scope == "solver_fallback"`. Summing the channel and dividing by one
estimator's solve count charged LASSO's failures to NNLS.

| Columns | NNLS fallback | LASSO non-convergence | Sum (as published) |
|---|---|---|---|
| raw | **15.2%** | 66.8% | 82.1% |
| unit | **2.5%** | 62.7% | 65.2% |

Source: `bvls_audit/failure_log_attribution.csv`. The `nnls_bvls` row is
*predominantly* `scipy.optimize.nnls`, not predominantly BVLS. The sentence "the
reported NNLS row is therefore predominantly BVLS" in the v1 `RESULT_INDEX.md`
is withdrawn. The runner now logs the two modes under separate scopes.

Independently confirmed by the full-grid census, which replayed all 179,700 NNLS
solves from the same per-state noise stream and reproduced both stored
`scores.npy` arrays to 5.96e-8 relative — float32 storage precision — so the
counts describe the shipped run rather than a re-run of it
(`bvls_audit/fallback_triggers.csv`):

| Columns | `nnls_converged` | `maxiter_reached` | `linalg_singular_active_set` | Fallback total |
|---|---|---|---|---|
| raw | 76,148 (84.75%) | 13,662 (15.21%) | 40 (0.04%) | 13,702 = **15.25%** |
| unit | 87,570 (97.46%) | 2,146 (2.39%) | 134 (0.15%) | 2,280 = **2.54%** |

The census totals match the failure log's per-method counts exactly, which is
the cross-check that makes the correction safe to act on.

### 2.2 The estimator is not renamed

Fallback bounds are `[0, inf)` at
[pilot_evaluation.py:203](../../../scripts/research_pipeline/pilot_evaluation.py#L203) —
the same feasible set as NNLS. BVLS is a different algorithm for the same
problem. The gate outcome is "labelling and reproducibility fix", not "different
estimator". Labels are now route-qualified everywhere
(`NNLS (mixed nnls/BVLS route)` / `NNLS (BVLS route)`).

### 2.3 The A0→C2a difference for NNLS is solver behaviour, not column scaling

NNLS is exactly scale-equivariant under positive column scaling, so in exact
arithmetic the two arms hold identical score vectors. Under the shipped mixed
route the two parameterisations differ in exact accuracy by **+0.0252**; under
BVLS on every row that collapses to **+0.0028**
(`bvls_audit/scale_equivariance.csv`). Pinned by
`test_nnls_is_scale_equivariant_under_the_repaired_route`.

### 2.4 The Ridge base-rate hypothesis fails on the arm it was asked about

Ridge A0's weak-column-conditional exact accuracy is **0.169**, above the
pre-declared 0.05 threshold, against 0.191 on strong columns. **This is a null
result and is reported as one.** The same test applied to every arm *does* fire
on Ridge C1 (0.032) and Ridge C2b (0.000). See
`scoring_confound/WEAK_COLUMN_CONDITIONAL.md`.

### 2.5 LASSO's set-estimation numbers were inflated by non-convergence

Repairing the solver moves LASSO's coverage at k=10 from 0.559 to **0.388** on
raw columns (−0.171) and its k=5 coverage from 0.418 to 0.303 (−0.115). The
correctly-solved LASSO is sparser and covers less. Every v1 LASSO coverage
number is biased upward.

### 2.6 Structural ambiguity is **not** the binding constraint — the largest revision

Given the exact linear forward model and no noise (arm N3), NNLS recovers the
true node in **88.3%** of locked-test scenarios and places it in the top five in
**100%** of them. The three-way split of the shortfall, per estimator:

| Estimator | Ambiguity | Linearisation + mismatch | Noise | Achieved (N1) |
|---|---|---|---|---|
| NNLS | 0.117 | **0.575** | 0.104 | 0.204 |
| Nearest signature | 0.142 | **0.409** | 0.126 | 0.323 |
| Ridge | 0.727 | 0.041 | 0.044 | 0.187 |
| LASSO | 0.672 | 0.072 | 0.049 | 0.207 |

Source: `..._errsplit/.../analysis/error_decomposition.csv`; sanity gate passed
(0 hard violations, 2 soft flags on the oracle's coverage, both under 0.0021).

The v1 package framed the residual error as structural ambiguity and reported
"no clean ceiling". The decomposition says the dominant term is **linearisation
error and model mismatch**, at 41–58 percentage points for the unbiased
estimators. Splitting that column on `is_model_mismatch` attributes +0.081
(NNLS) and +0.205 (nearest-signature) to mismatch specifically, leaving the
remainder as pure linearisation error.

**Caveat that must travel with this table:** `1 - accuracy(N3)` is what *that
estimator* fails to recover from a perfect forward model. For Ridge and LASSO it
is mostly their own shrinkage bias, not the network's geometry. The
estimator-independent floor is the *best* N3 in the table, not the column
average.

---

## 3. Numbers that must never be quoted without a qualifier

1. **"82.1% NNLS fallback rate"** — do not quote at all. It is a sum across two
   estimators. Correct values: 15.2% (raw), 2.5% (unit).
2. **Any Ridge aggregate** — never without the weak-column conditional split
   beside it. Ridge swings from a total weak-column dead zone (C2b: 0.000 exact,
   0.0% of rows put any weak column in the top five) to flooding the top five
   with weak columns (C2a: 99.3%) on nothing but a change of scaling and
   readout. That instability, not the level of any arm, is the property.
3. **Any v1 LASSO number** — qualify with the solver route. Coordinate descent
   missed the KKT test on 47.6% (raw) / 51.2% (unit) of solves. Coverage figures
   are biased upward; use the repaired arm.
4. **Any NNLS A0-versus-C2a contrast** — never describe it as an effect of
   column scaling. The estimator is scale-equivariant; the gap is solver noise.
5. **Any single-row NNLS attribution** — not reportable on this network. Two
   exact solvers disagree on the top-ranked candidate on roughly a fifth of rows
   because the optimum is frequently a face of a polytope rather than a point.
6. **The "ambiguity" column of the decomposition, for Ridge or LASSO** — it is
   ambiguity *plus regularisation bias* and the two are not separable from that
   column alone.
7. **Any exact-accuracy figure in this package** — locked test only, 23 usable
   hydraulic states, synthetic network. Between-state variance is the binding
   constraint on precision, not the 449,250 row count.

---

## 4. Deliverables

| Artefact | Generated by |
|---|---|
| `BVLS_AUDIT.md` | `write_bvls_audit.py` from `bvls_audit/*.csv` |
| `bvls_audit/` | `audit_bvls_fallback.py` |
| `scoring_confound/weak_column_conditional.csv` + `WEAK_COLUMN_CONDITIONAL.md` | `analyse_scoring_confound.py` |
| `../point_vs_set_estimation_v1_repaired/` | `run_point_vs_set_estimation.py --solver-variant repaired` |
| `..._repaired/analysis/SOLVER_REPAIR.md` | `analyse_solver_repair.py` |
| `../point_vs_set_estimation_v1_errsplit/` | `run_error_decomposition_arms.py` |
| `..._errsplit/.../analysis/error_decomposition.csv` + `ERROR_DECOMPOSITION.md` | `analyse_error_decomposition.py` |
| `LITERATURE_COMPARABILITY.md` | `write_literature_comparability.py` |
| `.../RESULT_INDEX.md` | `write_point_vs_set_report.py` |
| `.../figures/` (8 figures) | `create_point_vs_set_figures.py` |

---

## 5. Known gaps

- **`LITERATURE_COMPARABILITY.md` paper rows are empty on purpose.** The
  repository holds no bibliography — no `.bib` file in history, no `\cite`
  commands in the mid-year LaTeX — so the cited set could not be enumerated from
  an artefact. Filling them from memory would fabricate the comparability claim
  the table exists to prevent.
- **The error-decomposition package uses the repaired solvers only.** Running it
  under the v1 route would show how much of the decomposition is solver-dependent.
- **`N3 - N2` carries linearisation and model mismatch together.** The
  `is_model_mismatch` conditioning separates them descriptively; a fourth arm
  with matched parameters and a nonlinear solve would separate them by design.
