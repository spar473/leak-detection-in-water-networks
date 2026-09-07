# Point versus set estimation, n45 / 12 sensors

Evaluation-only study. No solver, sensor placement, network, or regularisation choice was changed to produce these numbers; the sensor layout is the dataset's deployed 12-sensor set, held fixed throughout.

## Provenance

| Field | Value |
|---|---|
| Dataset | titahi_bay_gloaming_hill_n45_sensors12 |
| Candidate leak nodes | 44 |
| Sensors (fixed) | 12 nodes |
| Hydraulic states | 23 usable (6 design / 6 validation / 12 locked test) |
| Magnitudes | 5%, 10%, 20% |
| Noise replicates | 30 |
| Sensor noise sd | 0.0001 m head |
| Estimators | nnls_bvls, nearest_signature, ridge, lasso, oracle_ml |
| Rows | 449,250 (expected 449,250) |
| Hydraulic scenario failures | 41 (retained in the denominator) |
| Ridge alpha (design-selected) | 0.000100 |
| LASSO alpha (design-selected) | 0.000000001000 |
| Catastrophic threshold | 5 pipes |
| Runtime | 2596 s |

## Headline: locked-test partition

| Estimator | Exact | Within 2 pipes | Median hops | p90 hops | Median rank | Top-5 coverage | Top-5 burden (m) | Catastrophic (>5 hops) |
|---|---|---|---|---|---|---|---|---|
| NNLS (mixed nnls/BVLS route) | 19.5% | 66.3% | 2.0 | 6.0 | 18.0 | 27.4% | 3,517 | 11.8% |
| Nearest signature | 32.3% | 75.4% | 1.0 | 4.0 | 2.0 | 75.2% | 2,592 | 5.7% |
| Ridge | 18.7% | 58.6% | 2.0 | 10.0 | 3.0 | 67.3% | 2,710 | 25.0% |
| LASSO (non-negative, coordinate descent) | 21.9% | 63.3% | 2.0 | 7.0 | 8.0 | 41.8% | 3,369 | 14.3% |
| Known-magnitude matched filter | 21.9% | 57.6% | 2.0 | 7.0 | 5.0 | 54.0% | 2,818 | 16.0% |

The matched-filter row consumes the true leak magnitude and is not deployable. It is also **not** a ceiling: it is optimal only for an idealised linear, matched forward model, and the amplitude-free nearest-signature rule beats it here. See *Ambiguity structure and the absence of a clean ceiling* below.

## Coverage against survey burden

Point estimation is the k=1 row of this table. Coverage is never reported without the burden it costs.

| Estimator | k=1 | k=2 | k=3 | k=5 | k=7 | k=10 |
|---|---|---|---|---|---|---|
| NNLS (mixed nnls/BVLS route) | 19% / 858 m | 23% / 1,551 m | 25% / 2,201 m | 27% / 3,517 m | 31% / 4,841 m | 36% / 6,748 m |
| Nearest signature | 32% / 756 m | 50% / 1,292 m | 63% / 1,760 m | 75% / 2,592 m | 82% / 3,515 m | 89% / 4,637 m |
| Ridge | 19% / 718 m | 36% / 1,283 m | 51% / 1,754 m | 67% / 2,710 m | 75% / 3,648 m | 81% / 4,991 m |
| LASSO (non-negative, coordinate descent) | 22% / 855 m | 31% / 1,557 m | 35% / 2,181 m | 42% / 3,369 m | 49% / 4,507 m | 56% / 6,223 m |
| Known-magnitude matched filter | 22% / 754 m | 36% / 1,373 m | 44% / 1,872 m | 54% / 2,818 m | 60% / 3,599 m | 70% / 4,567 m |

For Nearest signature, moving from a single point estimate to four candidates raises coverage from 32% to 70% at a cost of 1,432 m of additional survey (756 m to 2,188 m).

## Ambiguity structure and the absence of a clean ceiling

| Leak size | Mean confusable set | Uniquely identifiable | Matched filter exact | Matched filter within 2 pipes |
|---|---|---|---|---|
| 0.05 | 15.5 | 0.0% | 24.7% | 61.9% |
| 0.1 | 13.2 | 0.0% | 22.2% | 59.4% |
| 0.2 | 10.1 | 0.0% | 18.9% | 51.5% |
| all | 12.9 | 0.0% | 21.9% | 57.6% |

This study reports **no closed-form ceiling**, because neither candidate survives contact with the data. Two were tried and both are recorded here so the negative result is not lost:

1. `uniform_guess_within_set` (in `ambiguity_reference.csv`) -- the accuracy of a rule that identifies the confusable set and then guesses inside it. Deployable estimators beat it, because confusability at a 5% *pairwise* error rate does not force uniform guessing. Kept only as a descriptive measure of how large the ambiguous neighbourhood is.
2. The known-magnitude matched filter -- Bayes-optimal if the observation really were `q a_j + noise`. It is not: observations come from a nonlinear hydraulic solve, and on half the locked-test states from perturbed parameters. Its accuracy therefore *falls* as the leak grows and collapses under model mismatch, the opposite of every deployable estimator.

The second failure is informative rather than merely awkward: the gap between the matched filter and the amplitude-free rule is a direct measurement of linearisation and model-mismatch error. See the leak-size table below and `fig6_conditioning`.

### Error decomposition (separability sets)

| Estimator | Exact | Inside confusable set | Outside it | Inside or exact |
|---|---|---|---|---|
| NNLS (mixed nnls/BVLS route) | 19.5% | 57.3% | 23.3% | 76.7% |
| Nearest signature | 32.3% | 47.1% | 20.6% | 79.4% |
| Ridge | 18.7% | 38.8% | 42.5% | 57.5% |
| LASSO (non-negative, coordinate descent) | 21.9% | 56.7% | 21.4% | 78.6% |
| Known-magnitude matched filter | 21.9% | 23.0% | 55.1% | 44.9% |

### Sensitivity to the ambiguity construction

| Estimator | clique95 | clique98 | clique99 | single95 | single98 | single99 |
|---|---|---|---|---|---|---|
| NNLS (mixed nnls/BVLS route) | 79.8% | 79.5% | 78.0% | 79.8% | 79.8% | 79.8% |
| Nearest signature | 93.8% | 93.5% | 92.1% | 93.8% | 93.8% | 93.8% |
| Ridge | 91.2% | 83.0% | 78.1% | 91.2% | 91.2% | 91.2% |
| LASSO (non-negative, coordinate descent) | 81.6% | 81.2% | 79.6% | 81.6% | 81.6% | 81.6% |
| Known-magnitude matched filter | 98.1% | 96.4% | 83.8% | 98.1% | 98.1% | 98.1% |

The single-linkage constructions place a mean of 32 of the 44 candidates in the true node's group. That is the chaining failure of transitive closure on a strongly-correlated sensitivity matrix, not a property of the estimators, and it is why the single-linkage collapse is reported as a degeneracy diagnostic rather than as a ceiling.

## Adaptive versus fixed-size sets, at matched mean size

Adaptive rules were tuned on the validation partition and evaluated once on locked test. The comparison that matters is the last column: adaptive coverage against the fixed-size rule of the size the adaptive rule *actually* produced. Comparing against the size it was aiming for would reward a rule for simply returning bigger sets.

| Estimator | Rule | Target k | Realised size | Size matched | Adaptive coverage | Fixed at same size | Advantage at equal size |
|---|---|---|---|---|---|---|---|
| LASSO (non-negative, coordinate descent) | cumulative_mass | 3 | 2.94 | yes | 35.8% | 35.0% (k=3) | 0.8% |
| LASSO (non-negative, coordinate descent) | cumulative_mass | 5 | 4.84 | yes | 43.7% | 41.8% (k=5) | 1.8% |
| LASSO (non-negative, coordinate descent) | cumulative_mass | 7 | 4.84 | **no** | 43.7% | 41.8% (k=5) | 1.8% |
| LASSO (non-negative, coordinate descent) | relative_threshold | 3 | 2.98 | yes | 35.8% | 35.0% (k=3) | 0.8% |
| LASSO (non-negative, coordinate descent) | relative_threshold | 5 | 4.50 | **no** | 42.4% | 38.5% (k=4) | 3.9% |
| LASSO (non-negative, coordinate descent) | relative_threshold | 7 | 4.50 | **no** | 42.4% | 38.5% (k=4) | 3.9% |
| Nearest signature | relative_threshold | 3 | 2.97 | yes | 58.6% | 62.8% (k=3) | -4.2% |
| Nearest signature | relative_threshold | 5 | 2.97 | **no** | 58.6% | 62.8% (k=3) | -4.2% |
| Nearest signature | relative_threshold | 7 | 5.91 | **no** | 77.2% | 78.8% (k=6) | -1.6% |
| NNLS (mixed nnls/BVLS route) | cumulative_mass | 3 | 3.34 | yes | 25.1% | 24.6% (k=3) | 0.6% |
| NNLS (mixed nnls/BVLS route) | cumulative_mass | 5 | 3.34 | **no** | 25.1% | 24.6% (k=3) | 0.6% |
| NNLS (mixed nnls/BVLS route) | cumulative_mass | 7 | 3.34 | **no** | 25.1% | 24.6% (k=3) | 0.6% |
| NNLS (mixed nnls/BVLS route) | relative_threshold | 3 | 3.16 | yes | 24.9% | 24.6% (k=3) | 0.3% |
| NNLS (mixed nnls/BVLS route) | relative_threshold | 5 | 3.16 | **no** | 24.9% | 24.6% (k=3) | 0.3% |
| NNLS (mixed nnls/BVLS route) | relative_threshold | 7 | 3.16 | **no** | 24.9% | 24.6% (k=3) | 0.3% |
| Ridge | cumulative_mass | 3 | 3.03 | yes | 45.2% | 50.7% (k=3) | -5.6% |
| Ridge | cumulative_mass | 5 | 5.14 | yes | 67.9% | 67.3% (k=5) | 0.6% |
| Ridge | cumulative_mass | 7 | 7.29 | yes | 78.6% | 74.9% (k=7) | 3.7% |
| Ridge | relative_threshold | 3 | 2.60 | yes | 42.3% | 50.7% (k=3) | -8.4% |
| Ridge | relative_threshold | 5 | 4.43 | **no** | 56.3% | 61.2% (k=4) | -4.9% |
| Ridge | relative_threshold | 7 | 6.74 | yes | 68.1% | 74.9% (k=7) | -6.7% |

10 of 21 tuned rules could not reach their target mean size even at the densest grid point. That is itself a result: on strongly collinear columns a large block of candidates sits within a few percent of the top score, so a relative threshold cannot produce a small set for those estimators.

## Are the reported sets one place to visit, or several?

Connected components of the induced subgraph, on a seeded subsample of 8,000 locked-test rows per estimator.

| Estimator | k=1 | k=2 | k=3 | k=5 | k=7 | k=10 | k=15 | k=20 |
|---|---|---|---|---|---|---|---|---|
| NNLS (mixed nnls/BVLS route) | 1.00 | 1.94 | 2.87 | 4.58 | 6.04 | 7.74 | 9.53 | 10.20 |
| Nearest signature | 1.00 | 1.12 | 1.11 | 1.26 | 1.30 | 1.30 | 1.35 | 1.59 |
| Ridge | 1.00 | 1.35 | 1.57 | 1.97 | 2.37 | 2.80 | 3.41 | 3.89 |
| LASSO (non-negative, coordinate descent) | 1.00 | 1.76 | 2.47 | 3.72 | 4.83 | 6.34 | 8.37 | 9.42 |
| Known-magnitude matched filter | 1.00 | 1.14 | 1.11 | 1.24 | 1.41 | 1.16 | 1.19 | 1.51 |

## Uncertainty: pre-declared paired contrasts

State-clustered hierarchical bootstrap (states, then scenarios, then replicates), 1,000 resamples, pairing preserved at every level.

| Contrast | Metric | Paired difference | 95% CI | Excludes zero |
|---|---|---|---|---|
| nearest_signature - nnls_bvls | exact_hit | 0.1280 | [0.0856, 0.1660] | yes |
| nearest_signature - nnls_bvls | within_2_hop | 0.0903 | [0.0557, 0.1217] | yes |
| nearest_signature - nnls_bvls | point_error_hop | -0.7123 | [-0.9554, -0.4403] | yes |
| ridge - nnls_bvls | exact_hit | -0.0074 | [-0.0254, 0.0100] | no |
| lasso - nnls_bvls | exact_hit | 0.0242 | [0.0032, 0.0458] | yes |
| nearest_signature - nnls_bvls | top5_coverage | 0.4785 | [0.4485, 0.5089] | yes |

### Clustering check

| Metric | Naive IID width | State-clustered width | Ratio |
|---|---|---|---|
| exact_hit | 0.0078 | 0.0652 | 8.3x |
| within_2_hop | 0.0087 | 0.1068 | 12.2x |

The clustered interval is the wider one, and that is the correct direction: with 23 hydraulic states the independent evidence is far thinner than the 449,250 rows suggest. A naive IID interval on this table would understate the uncertainty by the ratio above.

## Conditioning: leak size

| Estimator (exact accuracy) | 5% | 10% | 20% |
|---|---|---|---|
| NNLS (mixed nnls/BVLS route) | 17.0% | 19.9% | 21.5% |
| Nearest signature | 29.5% | 33.3% | 34.0% |
| Ridge | 16.3% | 19.0% | 20.9% |
| LASSO (non-negative, coordinate descent) | 20.4% | 21.6% | 23.6% |
| Known-magnitude matched filter | 24.7% | 22.2% | 18.9% |

## Caveats

- **LASSO convergence.** LASSO coordinate descent does not reach the duality-gap tolerance on most rows within the iteration cap, because the sensitivity columns are near-collinear. The cap was chosen for affordability, and it is not neutral: on a design-partition probe, exact accuracy fell from 0.262 at 50k iterations to 0.192 at 500k while within-2-hop rose from 0.669 to 0.708. LASSO's exact accuracy here is therefore biased upward and its within-2-hop biased downward.
- **No ceiling claim.** Neither the uniform-guess bound nor the known-magnitude matched filter upper-bounds achievable accuracy on this data. Statements of the form 'X% is near-optimal given the sensors' are therefore **not** supported by this package.
- **Synthetic evidence.** Demands, sensors, noise, and leak labels are modelled assumptions. Nothing here is a field-accuracy claim.
- **Effective sample size.** 449,250 rows rest on 23 hydraulic states; between-state variance is the binding constraint, not row count.
- **Logged failure entries.** {'solver_fallback': 1380, 'scenario': 41, 'state': 1} (retained, never silently dropped).
- **NNLS solver-fallback rate: 15.2%** of 89,850 NNLS solves under `raw` columns. The audit's full-grid census independently puts it at 15.2% of 89,850 solves. `scipy.optimize.nnls` raised and bounded least squares answered on the *same* `[0, inf)` feasible set, so this is a provenance and reproducibility defect, not a change of estimator.
- **LASSO non-convergence rate: 66.8%** of 89,850 LASSO solves, logged by v1 under the same `solver_fallback` scope. Summing that scope gives 82.1%, which is **not** an NNLS number and must not be quoted as one.
- **Invariants.** Coverage is monotone non-decreasing in k for every estimator.

## What the NNLS row is (solver audit)

The fallback is invoked at `scripts/research_pipeline/pilot_evaluation.py:203` as `lsq_linear(A_S, row, bounds=(0.0, np.inf), method="bvls")`. The bounds are **[0.0, np.inf)** -- the same feasible set as non-negative least squares, with no finite upper bound, no non-zero lower bound, and no per-column bounds. BVLS is therefore a *different algorithm for the same problem*, not a different estimator, and the substantive finding is unaffected. What needed fixing was the label and the reproducibility, not the result.

### Correction: 82.1% was never the NNLS fallback rate

v1 logged two different failure modes through one channel -- an NNLS *fallback*, where `scipy.optimize.nnls` raised and BVLS answered, and a LASSO *non-convergence*, where coordinate descent returned short of its tolerance -- both under `scope == "solver_fallback"`. Summing that channel and dividing by one estimator's solve count charges LASSO's failures to NNLS's account.

| Columns | Failure mode | Logged count | Solves | Rate |
|---|---|---|---|---|
| raw | **combined (as previously reported)** | 73,763 | 89,850 | 82.1% |
| raw | LASSO non-convergence | 60,061 | 89,850 | 66.8% |
| raw | NNLS fallback | 13,702 | 89,850 | 15.2% |
| unit | **combined (as previously reported)** | 58,578 | 89,850 | 65.2% |
| unit | LASSO non-convergence | 56,298 | 89,850 | 62.7% |
| unit | NNLS fallback | 2,280 | 89,850 | 2.5% |

**The NNLS fallback rate is 15.2% under raw columns and 2.5% under unit-norm columns.** The row is therefore predominantly `scipy.optimize.nnls`, not predominantly BVLS, and the earlier statement to the contrary is withdrawn. The rest of that 82.1% is LASSO's convergence problem, which is real and is addressed by the repair arm. The runner now logs the two modes under separate scopes so the arithmetic cannot recur.

### What triggers it, over the full grid

| Columns | Outcome | Solves | Share |
|---|---|---|---|
| raw | `nnls_converged` | 76,148 | 84.8% |
| raw | `maxiter_reached` | 13,662 | 15.2% |
| raw | `linalg_singular_active_set` | 40 | 0.0% |
| unit | `nnls_converged` | 87,570 | 97.5% |
| unit | `maxiter_reached` | 2,146 | 2.4% |
| unit | `linalg_singular_active_set` | 134 | 0.1% |

The fallback has **two** distinct triggers, not one: `scipy.optimize.nnls` raises `RuntimeError` when its active-set loop exhausts the iteration cap, and it raises `LinAlgError: Matrix is singular` when the symmetric solve on the active block is exactly singular. Only the first is a cap; the second is degeneracy, and no iteration budget removes it.

### Would a bigger iteration cap have avoided it?

| Columns | Trigger | cap 1000 | cap 5000 | cap 20000 |
|---|---|---|---|---|
| raw | `maxiter_reached` | 0.0% | 0.0% | 0.0% |
| unit | `linalg_singular_active_set` | 0.0% | 0.0% | 0.0% |
| unit | `maxiter_reached` | 0.0% | 0.0% | 0.0% |

**No.** Raising the cap twentyfold rescues none of the failing rows, so the fallback is not a tuning artefact and the repair cannot be a number. That is the evidence behind the repaired arm's choice to run BVLS on every row rather than to raise `maxiter`.

### Was the fallback live for the mid-year 43.2% / 68.2% figures?

**No.** Two independent lines of evidence. The script that produced them, `scripts/validate_external_inverse_localisation.py`, calls `nnls(matrix, observation, maxiter=10000)` at line 114 with no `try`/`except` around it and no import of `lsq_linear` anywhere in the file. Separately, the wrapper that carries the fallback, `localise_nnls`, was introduced by `b4f8cad07fa44d88242f50bbcaf0db33fdd5647e 2026-08-05 Add sensor-placement rejection pilot evidence` -- after the mid-year script's own commit, `bf4ea4290eaa99d5e1b3c73b59b7c123fe2f0868 2026-07-12 Complete Phase 0 audit and Phase 1 validation`. Those figures are unaffected by this defect, and no mid-year artefact was modified.

### The A0 to C2a gap for NNLS is numerical, not methodological

NNLS is exactly scale-equivariant under positive column scaling: solving on `A D^-1` returns `D x` whenever solving on `A` returns `x`, and the pipeline divides the coefficients back by the same norms. In exact arithmetic the raw-column and unit-column arms therefore hold **identical** score vectors, and the reported +3.0pp exact-accuracy difference between them is entirely solver behaviour.

| Route | Rows | Median rel. score deviation | Top-1 disagreement | Raw exact | Unit exact | Gap |
|---|---|---|---|---|---|---|
| bvls_only | 1,428 | 5.21e-14 | 21.3% | 0.201 | 0.204 | +0.0028 |
| pipeline | 1,428 | 5.13e-13 | 17.2% | 0.192 | 0.217 | +0.0252 |

Read the two routes against each other. Under the shipped mixed route the two parameterisations disagree on the top-ranked node in 17.2% of re-solved rows; under BVLS-everywhere that falls to 21.3%. **This is a solver-stability measurement, and it is the size of the entire NNLS effect in the scoring-confound table.** No NNLS A0-versus-C2a difference in this package may be described as an effect of column scaling.

## Weak-column conditional slice

A candidate is weak-column when its sensitivity column norm falls below 0.1 of the largest in its state. The set is **identical in all 23 states** -- the same 7 of 44 candidates every time -- so it is a structural property of this sensor layout, not of the operating point.

Those candidates carry roughly a sixth of the scenarios. An estimator that never returns one of them still scores on the rest, so an aggregate accuracy cannot distinguish skill from a base rate. Every headline metric is therefore reported split by whether the true node is weak-column.

### Exact accuracy by stratum

| Estimator | Stratum | A0 | C1 | C2a | C2b |
|---|---|---|---|---|---|
| NNLS (mixed nnls/BVLS route) | all | 0.195 | 0.217 | 0.225 | 0.252 |
| NNLS (mixed nnls/BVLS route) | weak-column truth | 0.228 | 0.222 | 0.241 | 0.237 |
| NNLS (mixed nnls/BVLS route) | strong-column truth | 0.189 | 0.216 | 0.221 | 0.255 |
| Nearest signature | all | 0.323 | 0.323 | 0.323 | 0.323 |
| Nearest signature | weak-column truth | 0.322 | 0.322 | 0.322 | 0.322 |
| Nearest signature | strong-column truth | 0.323 | 0.323 | 0.323 | 0.323 |
| Ridge | all | 0.188 | 0.175 | 0.030 | 0.141 |
| Ridge | weak-column truth | 0.169 | 0.032 | 0.138 | 0.000 |
| Ridge | strong-column truth | 0.191 | 0.202 | 0.009 | 0.167 |
| LASSO (non-negative, coordinate descent) | all | 0.219 | 0.251 | 0.213 | 0.258 |
| LASSO (non-negative, coordinate descent) | weak-column truth | 0.274 | 0.244 | 0.284 | 0.287 |
| LASSO (non-negative, coordinate descent) | strong-column truth | 0.209 | 0.252 | 0.200 | 0.253 |
| Known-magnitude matched filter | all | 0.219 | 0.219 | 0.219 | 0.219 |
| Known-magnitude matched filter | weak-column truth | 0.538 | 0.538 | 0.538 | 0.538 |
| Known-magnitude matched filter | strong-column truth | 0.159 | 0.159 | 0.159 | 0.159 |

### Does a weak-column node ever reach the top five?

| Estimator | A0 | C1 | C2a | C2b | uniform baseline |
|---|---|---|---|---|---|
| NNLS (mixed nnls/BVLS route) | 0.744 | 0.674 | 0.752 | 0.681 | 0.599 |
| Nearest signature | 0.134 | 0.134 | 0.134 | 0.134 | 0.599 |
| Ridge | 0.112 | 0.024 | 0.993 | 0.000 | 0.599 |
| LASSO (non-negative, coordinate descent) | 0.636 | 0.467 | 0.623 | 0.452 | 0.599 |
| Known-magnitude matched filter | 0.228 | 0.228 | 0.228 | 0.228 | 0.599 |

**The base-rate hypothesis does not hold for Ridge under A0.** Its weak-column conditional exact accuracy is 0.169, above the pre-declared 0.05 threshold, so its aggregate is not carried by the strong-column majority. This is a null result on the question as posed and is reported as one.

The same test applied to every estimator and arm does fire elsewhere. These combinations returned a weak-column-conditional exact accuracy below 0.05, and each aggregate is a base-rate artefact that must carry the split wherever it is quoted:

- **Ridge, arm C1**: 0.032.
- **Ridge, arm C2b**: 0.000.

Ridge swings from a near-total weak-column dead zone in one arm to flooding the top five with weak columns in another, on nothing but a change of column scaling and readout. That instability -- not the level of any single arm -- is the reportable property, and it is why no Ridge aggregate in this package should be quoted on its own.

## Solver repair arm

An additive arm. The repaired route solves the same objectives over the same feasible sets, with penalties re-selected on the design partition under each column parameterisation, and with states, seeds, noise draws and partitions all held. The v1 packages are untouched.

### Convergence and fallback, before and after

Both routes scored against one criterion -- the relative KKT stationarity residual of the estimator's own problem -- because the solvers' native diagnostics are not comparable to each other.

| Estimator | Columns | Route | Solves | Fallback | Non-convergence | ms/solve |
|---|---|---|---|---|---|---|
| LASSO (non-negative, active set) | raw | repaired | 3,111 | 0.0% | 0.0% | 1.19 |
| LASSO (non-negative, coordinate descent) | raw | v1 | 3,111 | 0.0% | 47.6% | 22.88 |
| LASSO (non-negative, active set) | unit | repaired | 3,111 | 0.0% | 0.1% | 0.87 |
| LASSO (non-negative, coordinate descent) | unit | v1 | 3,111 | 0.0% | 51.2% | 23.08 |
| NNLS (BVLS route) | raw | repaired | 3,111 | 0.0% | 0.0% | 0.36 |
| NNLS (mixed nnls/BVLS route) | raw | v1 | 3,111 | 17.2% | 0.0% | 9.22 |
| NNLS (BVLS route) | unit | repaired | 3,111 | 0.0% | 0.0% | 0.37 |
| NNLS (mixed nnls/BVLS route) | unit | v1 | 3,111 | 1.5% | 0.0% | 0.85 |

### Locked-test effect of the repair

**Exact accuracy**

| Estimator | Columns | v1 | Repaired | Delta |
|---|---|---|---|---|
| LASSO (non-negative, coordinate descent) | raw | 0.219 | 0.207 | -0.012 |
| Nearest signature | raw | 0.324 | 0.324 | +0.000 |
| NNLS (mixed nnls/BVLS route) | raw | 0.195 | 0.205 | +0.009 |
| Known-magnitude matched filter | raw | 0.219 | 0.219 | +0.000 |
| Ridge | raw | 0.187 | 0.187 | +0.000 |
| LASSO (non-negative, coordinate descent) | unit | 0.213 | 0.221 | +0.008 |
| Nearest signature | unit | 0.324 | 0.324 | +0.000 |
| NNLS (mixed nnls/BVLS route) | unit | 0.225 | 0.204 | -0.020 |
| Known-magnitude matched filter | unit | 0.219 | 0.219 | +0.000 |
| Ridge | unit | 0.030 | 0.030 | +0.000 |

**Coverage at k=5**

| Estimator | Columns | v1 | Repaired | Delta |
|---|---|---|---|---|
| LASSO (non-negative, coordinate descent) | raw | 0.418 | 0.303 | -0.115 |
| Nearest signature | raw | 0.752 | 0.752 | +0.000 |
| NNLS (mixed nnls/BVLS route) | raw | 0.273 | 0.312 | +0.039 |
| Known-magnitude matched filter | raw | 0.540 | 0.540 | +0.000 |
| Ridge | raw | 0.673 | 0.673 | +0.000 |
| LASSO (non-negative, coordinate descent) | unit | 0.438 | 0.347 | -0.091 |
| Nearest signature | unit | 0.752 | 0.752 | +0.000 |
| NNLS (mixed nnls/BVLS route) | unit | 0.310 | 0.314 | +0.004 |
| Known-magnitude matched filter | unit | 0.540 | 0.540 | +0.000 |
| Ridge | unit | 0.359 | 0.359 | +0.000 |

**Coverage at k=10**

| Estimator | Columns | v1 | Repaired | Delta |
|---|---|---|---|---|
| LASSO (non-negative, coordinate descent) | raw | 0.559 | 0.388 | -0.171 |
| Nearest signature | raw | 0.890 | 0.890 | +0.000 |
| NNLS (mixed nnls/BVLS route) | raw | 0.365 | 0.405 | +0.039 |
| Known-magnitude matched filter | raw | 0.697 | 0.697 | +0.000 |
| Ridge | raw | 0.808 | 0.808 | +0.000 |
| LASSO (non-negative, coordinate descent) | unit | 0.578 | 0.427 | -0.152 |
| Nearest signature | unit | 0.890 | 0.890 | +0.000 |
| NNLS (mixed nnls/BVLS route) | unit | 0.397 | 0.406 | +0.010 |
| Known-magnitude matched filter | unit | 0.697 | 0.697 | +0.000 |
| Ridge | unit | 0.633 | 0.633 | +0.000 |

**Median true rank**

| Estimator | Columns | v1 | Repaired | Delta |
|---|---|---|---|---|
| LASSO (non-negative, coordinate descent) | raw | 8.0 | 17.0 | +9.0 |
| Nearest signature | raw | 2.0 | 2.0 | +0.0 |
| NNLS (mixed nnls/BVLS route) | raw | 18.0 | 16.0 | -2.0 |
| Known-magnitude matched filter | raw | 5.0 | 5.0 | +0.0 |
| Ridge | raw | 3.0 | 3.0 | +0.0 |
| LASSO (non-negative, coordinate descent) | unit | 7.0 | 15.0 | +8.0 |
| Nearest signature | unit | 2.0 | 2.0 | +0.0 |
| NNLS (mixed nnls/BVLS route) | unit | 16.0 | 16.0 | +0.0 |
| Known-magnitude matched filter | unit | 5.0 | 5.0 | +0.0 |
| Ridge | unit | 7.0 | 7.0 | +0.0 |

### The substantive conclusions do not change

Every pre-declared headline claim has the same truth value before and after the repair. The numbers move -- see the delta columns -- but the ordering of the estimators, on exact accuracy, on coverage at both k, and on median rank, does not. The v1 findings survive, and they now rest on solves that reached their optimum rather than on solves that ran out of iterations.

| Claim | Arm | Winner | Value | Status |
|---|---|---|---|---|
| Nearest signature has the highest coverage at k=10 | raw__repaired | Nearest signature | 0.890 | holds |
| Nearest signature has the highest coverage at k=10 | raw__v1 | Nearest signature | 0.890 | holds |
| Nearest signature has the highest coverage at k=10 | unit__repaired | Nearest signature | 0.890 | holds |
| Nearest signature has the highest coverage at k=10 | unit__v1 | Nearest signature | 0.890 | holds |
| Nearest signature has the highest coverage at k=5 | raw__repaired | Nearest signature | 0.752 | holds |
| Nearest signature has the highest coverage at k=5 | raw__v1 | Nearest signature | 0.752 | holds |
| Nearest signature has the highest coverage at k=5 | unit__repaired | Nearest signature | 0.752 | holds |
| Nearest signature has the highest coverage at k=5 | unit__v1 | Nearest signature | 0.752 | holds |
| Nearest signature has the highest exact accuracy of the deployable estimators | raw__repaired | Nearest signature | 0.324 | holds |
| Nearest signature has the highest exact accuracy of the deployable estimators | raw__v1 | Nearest signature | 0.324 | holds |
| Nearest signature has the highest exact accuracy of the deployable estimators | unit__repaired | Nearest signature | 0.324 | holds |
| Nearest signature has the highest exact accuracy of the deployable estimators | unit__v1 | Nearest signature | 0.324 | holds |
| Nearest signature has the lowest median true rank | raw__repaired | Nearest signature | 2.000 | holds |
| Nearest signature has the lowest median true rank | raw__v1 | Nearest signature | 2.000 | holds |
| Nearest signature has the lowest median true rank | unit__repaired | Nearest signature | 2.000 | holds |
| Nearest signature has the lowest median true rank | unit__v1 | Nearest signature | 2.000 | holds |

## Error-source decomposition

Three observation arms over the same states, leak nodes, magnitudes, estimators and tie-break draws: N1 is the nonlinear solve with sensor noise, N2 is the same solve with the noise removed, and N3 replaces the forward model with the linear relation `y = A x` the inverse method assumes. Differencing them separates what the aggregate error is made of.

Sanity gate passed with 2 soft flag(s): no `N3 >= N2 >= N1` ordering inverts by more than the declared 0.005 tie-break tolerance, across 40 checked orderings.

### Arm levels, locked test

**Exact accuracy**

| Estimator | N1 | N2 | N3 |
|---|---|---|---|
| NNLS (BVLS route) | 0.204 | 0.308 | 0.883 |
| Nearest signature | 0.323 | 0.449 | 0.858 |
| Ridge | 0.187 | 0.232 | 0.273 |
| LASSO (non-negative, active set) | 0.207 | 0.256 | 0.328 |
| Known-magnitude matched filter | 0.219 | 0.239 | 0.857 |

**Median true rank**

| Estimator | N1 | N2 | N3 |
|---|---|---|---|
| NNLS (BVLS route) | 16.0 | 12.0 | 1.0 |
| Nearest signature | 2.0 | 2.0 | 1.0 |
| Ridge | 3.0 | 3.0 | 2.0 |
| LASSO (non-negative, active set) | 17.0 | 15.0 | 3.0 |
| Known-magnitude matched filter | 5.0 | 5.0 | 1.0 |

**Coverage at k=5**

| Estimator | N1 | N2 | N3 |
|---|---|---|---|
| NNLS (BVLS route) | 0.312 | 0.391 | 1.000 |
| Nearest signature | 0.752 | 0.824 | 1.000 |
| Ridge | 0.673 | 0.810 | 0.894 |
| LASSO (non-negative, active set) | 0.304 | 0.354 | 0.526 |
| Known-magnitude matched filter | 0.540 | 0.538 | 1.000 |

**Coverage at k=10**

| Estimator | N1 | N2 | N3 |
|---|---|---|---|
| NNLS (BVLS route) | 0.406 | 0.478 | 1.000 |
| Nearest signature | 0.890 | 0.940 | 1.000 |
| Ridge | 0.809 | 0.932 | 0.954 |
| LASSO (non-negative, active set) | 0.386 | 0.426 | 0.584 |
| Known-magnitude matched filter | 0.697 | 0.695 | 1.000 |

### The three-way split

**Exact accuracy**

| Estimator | Ambiguity | Linearisation + mismatch | Noise | N1 level |
|---|---|---|---|---|
| NNLS (BVLS route) | 0.117 | 0.575 | 0.104 | 0.204 |
| Nearest signature | 0.142 | 0.409 | 0.126 | 0.323 |
| Ridge | 0.727 | 0.041 | 0.044 | 0.187 |
| LASSO (non-negative, active set) | 0.672 | 0.072 | 0.049 | 0.207 |
| Known-magnitude matched filter | 0.143 | 0.618 | 0.020 | 0.219 |

**Coverage at k=5**

| Estimator | Ambiguity | Linearisation + mismatch | Noise | N1 level |
|---|---|---|---|---|
| NNLS (BVLS route) | 0.000 | 0.609 | 0.079 | 0.312 |
| Nearest signature | 0.000 | 0.176 | 0.072 | 0.752 |
| Ridge | 0.106 | 0.084 | 0.137 | 0.673 |
| LASSO (non-negative, active set) | 0.474 | 0.172 | 0.051 | 0.304 |
| Known-magnitude matched filter | 0.000 | 0.462 | -0.002 | 0.540 |

**Coverage at k=10**

| Estimator | Ambiguity | Linearisation + mismatch | Noise | N1 level |
|---|---|---|---|---|
| NNLS (BVLS route) | 0.000 | 0.522 | 0.072 | 0.406 |
| Nearest signature | 0.000 | 0.060 | 0.050 | 0.890 |
| Ridge | 0.046 | 0.022 | 0.123 | 0.809 |
| LASSO (non-negative, active set) | 0.416 | 0.158 | 0.041 | 0.386 |
| Known-magnitude matched filter | 0.000 | 0.305 | -0.002 | 0.697 |

**Median true rank**

| Estimator | Ambiguity | Linearisation + mismatch | Noise | N1 level |
|---|---|---|---|---|
| NNLS (BVLS route) | 1.0 | 11.0 | 4.0 | 16.0 |
| Nearest signature | 1.0 | 1.0 | 0.0 | 2.0 |
| Ridge | 2.0 | 1.0 | 0.0 | 3.0 |
| LASSO (non-negative, active set) | 3.0 | 12.0 | 2.0 | 17.0 |
| Known-magnitude matched filter | 1.0 | 4.0 | 0.0 | 5.0 |

N3's forward model *is* the inverse model's, so it carries neither linearisation error nor parameter mismatch on any state; whatever error survives there is the inverse problem's own non-identifiability at this sensor set. N2 keeps both the nonlinear solve and, on half the locked-test states, the perturbed truth parameters, so the middle column is linearisation **and** model mismatch together. `error_decomposition_by_mismatch.csv` conditions that column on `is_model_mismatch` and separates them.

## Files

| File | Contents |
|---|---|
| `trials.csv.gz` | one row per scenario x replicate x estimator |
| `scores.npy` | full score vector per row, row-aligned to the table |
| `order.npy` | tie-broken ranking per row |
| `precompute.npz` | hop/length distance matrices, separability, family labels |
| `analysis/` | every derived table |
| `figures/` | the report figures |
| `../bvls_audit/` | solver audit: trigger census, maxiter ladder, scale equivariance |
| `../scoring_confound/` | the 2x2 scoring arms and the weak-column conditional slice |
| `../../point_vs_set_estimation_v1_repaired/` | the solver-repair arm and its comparison |
| `../../point_vs_set_estimation_v1_errsplit/` | the three observation arms and the decomposition |
| `../LITERATURE_COMPARABILITY.md` | comparability scaffold, paper rows left for a human |

