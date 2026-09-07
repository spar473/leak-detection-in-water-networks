# Point-estimation model validation — results

The completed workstream, answering the questions the study was set up to answer.
Design in `EXPERIMENT_MATRIX.md`; correctness evidence in
`CORRECTNESS_VALIDATION.md`; pilot and its findings in `PILOT_RESULTS.md`;
per-figure interpretations in `../plots/FIGURE_NOTES.md`.

## What was run

| | |
|---|---|
| states | 25: `base` plus the whole locked design |
| leak candidates | 44 |
| magnitudes | 0.05, 0.10, 0.20 of each state's total consumer demand |
| noisy replicates | 30, paired across cells |
| cells | all 8 |
| raw rows | **1,227,600** |
| hydraulic solves | **167,920,495** |
| wall clock | 247 min on 24 workers |
| targeted arms | NNLS raw-vs-unit scaling (4 linear cells, 1,023,000 rows); validated-Jacobian reproduction of the frozen three-arm decomposition (1,347,750 rows) |

Every experimental control holds at full scale: the four clean cells cover an
identical set of 3,300 cases and the four noisy cells an identical set of 99,000;
the noise vector is **bitwise identical across the four noisy cells on all 99,000
cases**, with 99,000 distinct noise norms; the tie-break stream is
cell-independent and reproducible; and parameter mismatch is asserted
element-wise on all 24 generated states and structurally absent on `base`.

---

## A. Are the forward models numerically trustworthy?

Established in Phase 1 and **partly overturned in Phase 5**, which is the one
place this workstream contradicts its own earlier audit.

The sensitivity construction is sound at the validated configuration. What was
wrong was the *acceptability criterion*. The production test is
`residual < 1e-3 m³/s`, absolute, against a network whose total consumer demand
is `4.8e-4`–`9.3e-4 m³/s` — so the threshold exceeds the entire flow through the
network and cannot fail. Over a 79,332-solve dense sweep it detected **0 of 48**
genuinely failed solves. The raw MINPACK flag detects all 48 but is false on
**29.6%** of solves whose residual is `1e-16`.

A relative criterion — continuity residual as a fraction of total demand —
separates the two populations by **six orders of magnitude** (passes ≤ `2.8e-11`,
failures ≥ `1.7e-5`) with nothing in between. It is now the study's
acceptability test; `HydraulicSolver.converged` is untouched.

At full scale, 0.06–0.23% of the 167.9M evaluations fail it. After the
neutral-start re-fit, the *winning* candidate's fit is hydraulically acceptable on
**99.85–99.93%** of nonlinear inversions. The residual is a stated caveat, not a
silent one: `n_hydraulic_relative_failures`, `n_refits_attempted`,
`n_refits_kept`, `n_unacceptable_fits` and
`predicted_fit_hydraulically_acceptable` are on every raw row.

## B. Are the linear estimators solving their mathematical objectives?

Carried forward from Phase 2B unchanged, with one addition.

The addition: **the repaired LASSO's answer depends on its warm start.** Over
1,452 rows, the LARS-started and empty-started refinements reach the *identical
objective* on 1,441 of them and still disagree about the support on 49% and the
top-1 candidate on 20%, both KKT-valid throughout. That is the same
non-uniqueness Phase 2B established for NNLS: the penalised objective has a face
of optima, and the starting support selects a point on it. The warm start is a
selection rule, not an accelerator.

Separately, sklearn's `lars_path` raises on this network's near-duplicate columns
at a rate of **1 row in 24,552**. That is guarded, counted
(`n_warm_start_failures`), and the affected row's answer is still certified
against the KKT conditions — `1.5e-15` on the row that crashed the first full
run.

## C. Does the nonlinear point estimator solve the matched nonlinear problem?

Yes, and `NN0` reproduces the Phase 3 gate exactly.

| `NN0`, 3,300 cases over 25 states | |
|---|---|
| degeneracy-aware accuracy | **1.0000** |
| singleton-conditioned | **1.0000** |
| noise-equivalent-conditioned | **1.0000** |
| separable-conditioned | **1.0000** |
| raw exact-node | 0.8445 (ceiling 0.8409) |
| structural-conditioned | 0.4738 (uniform expectation 6/13 = 0.4615) |
| median true-node rank | 1 |
| median magnitude relative error | `0.0` |

Against the persisted Phase 3 tables on the 132 shared cases: best and true-node
relative residuals differ by **exactly 0.0**, tie sets identical, degeneracy-aware
correctness identical. `LL0` likewise reproduces Phase 2B with **exactly 0.0**
difference in the nearest-signature and oracle scores.

A separate regression (`tables/phase3_addendum/`) re-ran the Phase 3 gate through
the repaired pathway: **0 of 52 headline metrics changed, 0 of 5,808 fits moved.**

## D. What is the isolated effect of measurement noise?

`LL0 → LLN`, degeneracy-aware, with 95% paired bootstrap intervals:

| estimator | `LL0` | `LLN` | Δ | 95% CI |
|---|---|---|---|---|
| Nearest signature | 1.0000 | 0.5383 | **−0.4617** | [−0.4649, −0.4587] |
| Oracle matched filter | 1.0000 | 0.6760 | −0.3240 | [−0.3269, −0.3212] |
| LASSO | 0.4621 | 0.3051 | −0.1571 | [−0.1597, −0.1545] |
| NNLS / BVLS | 0.4500 | 0.3036 | −0.1464 | [−0.1493, −0.1436] |
| Ridge | 0.3864 | 0.2843 | −0.1021 | [−0.1040, −0.1002] |

Noise alone costs nearest signature **46 points** of degeneracy-aware accuracy,
on an otherwise exactly matched linear model. This is the single largest
degradation any one factor produces in the study.

## E. What is the isolated effect of hydraulic linearisation?

`LL0 → NL0`, degeneracy-aware:

| estimator | `LL0` | `NL0` | Δ | 95% CI |
|---|---|---|---|---|
| Oracle matched filter | 1.0000 | 0.3003 | **−0.6997** | [−0.7158, −0.6842] |
| Nearest signature | 1.0000 | 0.6312 | −0.3688 | [−0.3858, −0.3527] |
| NNLS / BVLS | 0.4500 | 0.2967 | −0.1533 | [−0.1664, −0.1406] |
| LASSO | 0.4621 | 0.3500 | −0.1121 | [−0.1264, −0.0985] |
| **Ridge** | 0.3864 | 0.3864 | **0.0000** | [0.0000, 0.0000] |

Two results worth separating.

**The oracle is the most linearisation-sensitive estimator in the study**, losing
70 points. It is handed the true magnitude, so when the observation is not
`q a_j` it absorbs the entire linearisation error into its residual instead of
rescaling past it. This confirms Phase 2B's prediction quantitatively.

**Ridge is exactly invariant** — its per-case exact correctness is identical
between `LL0` and `NL0` on all 3,300 cases, hence the degenerate interval. Ridge
is linear in `y` and scored by `|coefficient|`, and the linearisation error here
is dominantly an amplitude inflation along the true column (measured:
`‖y_NL‖/‖y_L‖` median 1.053), which rescales all its scores together. The
invariance does not help: ridge is uniformly poor, 0.386 → 0.386.

**Noise costs more than linearisation for the leading estimator.** For nearest
signature, −0.4617 (noise) against −0.3688 (linearisation). This does not follow
from Phase 1's observation that pooled linearisation error (2.2–10.2%) exceeds
relative sensor noise (0.44%), and the mechanism is that a scale-free ranking
absorbs a systematic amplitude inflation while isotropic noise moves the ranking
directly.

## F. What is the combined realistic degradation for linear inversion?

`LL0 → NLN`, degeneracy-aware: nearest signature **1.0000 → 0.4433**
(−0.5567, CI [−0.5598, −0.5537]); oracle 1.0000 → 0.2739; the coefficient
estimators fall from ~0.45 to ~0.27.

The two sources are **strongly sub-additive**: −0.4617 and −0.3688 individually,
−0.5567 together, against −0.8305 if they added. Neither error source has much
left to destroy once the other has acted.

## G. Does nonlinear inversion materially improve localisation?

**Yes — decisively on clean data, substantially under noise.**

The controlled comparison: nearest signature and the nonlinear one-sparse
estimator both assume one leak, search all 44 candidates, and profile the
magnitude out per candidate, on the *identical* observations and, in the noisy
arm, the identical noise vector. Only forward-model fidelity differs.

| observations | nearest signature | nonlinear one-sparse | Δ | 95% CI |
|---|---|---|---|---|
| `NL0` vs `NN0`, raw exact | 0.5852 | 0.8445 | **+0.2594** | [+0.2433, +0.2767] |
| `NL0` vs `NN0`, degeneracy-aware | 0.6312 | **1.0000** | **+0.3688** | [+0.3527, +0.3858] |
| `NLN` vs `NNN`, raw exact | 0.3874 | 0.4773 | **+0.0898** | [+0.0872, +0.0926] |
| `NLN` vs `NNN`, degeneracy-aware | 0.4433 | 0.5789 | **+0.1356** | [+0.1329, +0.1382] |

Case-level, which a difference of means cannot show: on the clean pair the
nonlinear estimator is right where the linear one is wrong **927** times against
**71** the other way (n = 3,300); on the noisy pair, **13,963** against **5,069**
(n = 99,000).

The advantage is roughly a third of its clean size once noise is present. Noise,
not forward-model fidelity, is what binds in the realistic condition.

## H. Which linear estimator performs best under realistic conditions?

`NLN`, all 25 states, 99,000 cases:

| estimator | exact | degeneracy-aware | singleton | separable | within-2-hop | median rank | top-5 recall |
|---|---|---|---|---|---|---|---|
| **Nearest signature** | **0.3874** | **0.4433** | **0.4771** | **0.9865** | **0.8148** | **2** | **0.797** |
| Ridge | 0.2091 | 0.2913 | 0.2007 | 0.5908 | 0.6801 | 3 | 0.720 |
| Oracle matched filter | 0.2356 | 0.2739 | 0.2812 | 0.6195 | 0.6072 | 4 | 0.571 |
| LASSO | 0.2153 | 0.2722 | 0.2321 | 0.5496 | 0.7037 | 14 | 0.362 |
| NNLS / BVLS | 0.2166 | 0.2693 | 0.2376 | 0.5449 | 0.6932 | 12 | 0.398 |

Nearest signature wins on every metric, by a wide margin, and the ordering behind
it depends on the metric: ridge is second on degeneracy-aware accuracy and rank
but fourth on within-2-hop; LASSO and NNLS are last on rank by an order of
magnitude (median 12–14 of 44) because their non-unique optima spread mass over
several candidates.

The result is *not* inferable from Phase 2B: there the oracle and nearest
signature were tied at the ceiling. It is the nonlinear truth that separates them.

## I. Does NNLS unit scaling remain beneficial under nonlinear/noisy truth?

**No.** The clean-data effect does not survive noise.

| cell | raw | unit | Δ (unit − raw) |
|---|---|---|---|
| `LL0` | 0.3218 | 0.3915 | **+0.0697** |
| `NL0` | 0.2479 | 0.2970 | **+0.0491** |
| `LLN` | 0.2304 | 0.2257 | −0.0047 |
| `NLN` | 0.2166 | 0.2146 | −0.0020 |

Unit scaling buys 5–7 points on the two *clean* cells and is neutral-to-slightly
negative on both noisy ones. Mean support size falls consistently (4.08 → 3.83,
4.26 → 3.65), so the effect on the solution *shape* persists while the effect on
localisation does not.

Interpretation is unchanged from Phase 2B and should not be overstated: the
optimal face is provably identical under the two parameterisations, so this is
**algorithmic selection among valid optima**, not a resolution of NNLS's
non-identifiability.

One correction to the handoff's framing. The dramatic raw→unit improvement quoted
there (0.2955 → 0.8636) is a property of the **`scipy.optimize.nnls` active-set
path**, not of the objective: Phase 2B's own table gives BVLS/unit as **0.3864**,
which matches the 0.3915 measured here. This study runs the repaired (BVLS) route
throughout, and under it the scaling effect is modest on clean data and absent
under noise.

## J. What actually limits localisation performance?

By tier, in the two realistic cells:

| tier | `NLN` nearest signature | `NNN` nonlinear |
|---|---|---|
| separable (5 candidates) | 0.9865 | 0.9839 |
| noise-equivalent (26) | 0.3791 | 0.4718 |
| structural-equivalent (13), degeneracy-aware | 0.3627 | 0.6373 |

The attribution, in the study's own categories:

- **Structural non-identifiability** caps raw exact accuracy at 0.8409 and is
  irreducible. Both matched clean arms sit at it, and their structural-conditioned
  accuracy (0.4656, 0.4738) sits at the uniform-selection expectation of 0.4615.
- **Noise-limited distinguishability** is the dominant realistic limitation. On
  the five fully separable candidates *both* estimators exceed 0.98 in the noisy
  cells; on the 26 noise-equivalent candidates they fall to 0.38–0.47. Phase 3
  proved this tier is recovered perfectly with no noise, so this is the σ scale,
  not topology.
- **Linearisation** costs the linear inverse 37 points of degeneracy-aware
  accuracy and is what the nonlinear estimator recovers.
- **Estimator-objective geometry** is what separates nearest signature from
  NNLS/ridge/LASSO: all three of the latter are valid solvers of objectives whose
  optima are non-unique, which is why their median true-node rank is 3–14 while
  nearest signature's is 2.
- **Numerical implementation** contributed three defects, all found and repaired
  in this workstream, none of which now affects a reported number by more than
  the tie-break noise.

**The entire nonlinear advantage sits on the noise-equivalent and structural
tiers.** On separable candidates the two estimators are indistinguishable.

## K. Does the historical error-decomposition interpretation survive?

**Partly. One arm is withdrawn; one is confirmed; and a second, independent
defect was found.**

The frozen package reported a clean-linear arm above the structural ceiling for
three estimators. Re-running the identical experiment with exactly one variable
moved — the Jacobian's root tolerance, `1e-9 → 1e-14`, on the same 23 states
including the historical exclusion of `locked_test_01`, the same leak cases,
noise, tie seeds, scoring code and penalties:

| `N3` clean-linear, exact accuracy | legacy | validated | change |
|---|---|---|---|
| **NNLS / BVLS** | 0.8568 | **0.3244** | **−0.5324 (−62%)** |
| Oracle matched filter | 0.8548 | 0.8404 | −0.0144 |
| Nearest signature | 0.8528 | 0.8559 | +0.0031 |
| Ridge | 0.2738 | 0.2728 | −0.0010 |
| LASSO | 0.3366 | 0.3343 | −0.0022 |

Arms above the structural ceiling: **3 under the legacy Jacobian, 1 under the
validated one.** The substitution is controlled — the replacement construction
reproduces `build_sensitivity` **bitwise** at the production tolerance — and the
mechanism is measured: the structural-twin column gap falls from `1.2e-7`–`3.4e-7`
to `6e-14`–`3.3e-13`, six orders.

**Withdrawn.** The historical NNLS/BVLS clean-linear result was almost entirely a
Jacobian artefact. Its error-decomposition shares invert completely: ambiguity
0.143 → **0.676**, linearisation 0.527 → 0.069. For that estimator the historical
statement that *structural ambiguity is not the binding constraint* is
**contradicted** — with the corrected Jacobian ambiguity is by far the largest
term.

**Confirmed.** For nearest signature the shares barely move (ambiguity
0.147 → 0.144, linearisation 0.333 → 0.339) and the `N2`/`N1` arms are stable
across all five estimators (changes ≤ 0.0056 except NNLS's `N2`). The
nonlinear-truth and noisy conclusions of the historical package survive.

**A second defect, independent of the Jacobian.** Nearest signature remains
`0.015` above the ceiling *after* the correction. This is not the Jacobian: it is
the tie contract. `ranked_order_with_tiebreak` permutes and then stable-sorts, so
it breaks only **exactly equal** scores; at the validated tolerance structural
twins differ at `1e-13`, which is not an exact tie, so the order is decided by the
last bits. In the historical package's design each deterministic observation is
replicated 30 times, so that float-order decision is *reproduced* 30 times rather
than averaged, and on the 13 degenerate candidates accuracy comes out at 0.5118
against the 0.4615 uniform expectation. The nonlinear estimator does not have this
problem because `rank_with_tie_blocks` groups on a *relative* tolerance.

The eight-cell matrix is affected only marginally — `LL0` nearest signature
0.8421 and `NN0` 0.8445, both within about one tie-break standard deviation
(0.0036) of the ceiling — because it draws one tie-break per clean case rather
than thirty identical ones. **The fix is to give the linear score path a
relative-tolerance tie contract, and it is left as a recorded issue rather than
changed here**, because changing the tie contract mid-study would move every
frozen and validated number in the workstream.

---

## State-population robustness: does reinstating `locked_test_01` matter?

`locked_test_01` was reinstated on the grounds that its historical exclusion was
numerical rather than physical. That is **half right**: its baseline is sound at
the validated tolerance (`5.0e-17`), but its Jacobian column 3 — precisely the
column the frozen build failed on — still rests on a solve with `5.4e-4` relative
continuity, opening a structural-twin gap of `1.8e-3`. That is four orders worse
than the `2.5e-8` artefact Phase 2A declared blocking, and ten orders worse than
the other 24 states, whose worst twin gap is `3.3e-13`.

**It changes nothing measurable.** Across every reported accuracy metric:

| population | max |Δ| vs all 25 states |
|---|---|
| frozen-compatible (23 states) | **0.0051** |
| hydraulically sound (24 states) | **0.0027** |

On the headline arms the differences are ≤ 0.0011. The one larger difference in
the table (0.5) is a median *rank* moving from 6.5 to 7.0 — a discrete jump in a
median, not a change in behaviour.

The primary numbers above are the 25-state population as instructed; the
23-state frozen-compatible subset is carried in every table
(`state_population_robustness.csv`) and the conclusion is invariant to the choice.

---

## What this workstream supports saying

We independently validated the hydraulic sensitivity construction, the linear
estimator objectives, the structural identifiability limits and a standalone
nonlinear point estimator; found and repaired four numerical defects along the
way, one of which (the absolute continuity tolerance) had been recorded as inert
and is not; and then used a paired eight-cell experiment over 1.2 million rows to
separate the error sources.

Measurement noise costs the leading linear estimator 46 points of degeneracy-aware
accuracy and hydraulic linearisation 37, sub-additively to 56 combined. Full
nonlinear inversion recovers all 37 of the linearisation loss on clean data
(degeneracy-aware 1.0000) and about a third of the realistic gap under noise
(+0.136, CI [+0.133, +0.138]), with the entire advantage falling on the
noise-equivalent and structurally degenerate candidates and none on the five
separable ones. NNLS's poor localisation is a property of its objective's
non-unique optima rather than of its solver, its column-scaling remedy does not
survive noise, and the same non-uniqueness is now shown to hold for the penalised
LASSO. Of the historical error-decomposition conclusions, the nonlinear and noisy
arms survive the corrected Jacobian unchanged, while the clean-linear NNLS/BVLS
result is withdrawn as an artefact — and a second, independent above-ceiling
mechanism in the linear tie contract has been identified and left recorded.
