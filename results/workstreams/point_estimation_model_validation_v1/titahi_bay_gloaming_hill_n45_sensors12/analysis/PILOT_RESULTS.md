# Phase 5 — pilot results

Produced by `scripts/benchmarks/run_point_estimation_matrix.py --pilot`. Design
in `EXPERIMENT_MATRIX.md`. Raw rows in `raw/phase5/`, tables in `tables/phase5/`,
manifest `phase5_run_manifest.json`.

**The pilot's purpose is infrastructure validation, not statistics.** Every
number below is on 3 states and 2 noisy replicates and is quoted to show that the
machinery produces coherent, interpretable output — not as a result.

## Design executed

| | |
|---|---|
| states | `base` (the state Phases 2B and 3 ran on), `design_00` (low demand), `design_02` (high demand) |
| magnitudes | 0.05, 0.10, 0.20 of each state's total consumer demand |
| candidates | all 44 |
| cells | all 8 |
| noisy replicates | 2 |
| clean cases per cell | 396 = 3 × 3 × 44 |
| noisy cases per cell | 792 = 3 × 3 × 44 × 2 |
| raw rows | 14,256 (69 columns) |
| hydraulic solves | 1,940,966 |
| wall clock | 398 s on 24 workers (6,887 CPU-s, 17.3× speedup, 72% efficiency) |

## The twelve pilot checks

| # | Check | Result |
|---|---|---|
| 1 | all eight cells use identical leak cases | **pass** — the four clean cells share one set of 396 `(state, node, magnitude, replicate)` keys and the four noisy cells one set of 792; every `(state, node, fraction)` carries exactly one magnitude |
| 2 | parameter mismatch truly disabled | **pass** — element-wise on roughness, diameter, length and demands for both generated states; `base` carries one parameter object by construction; 0 of 24 locked-design states flagged `is_model_mismatch` against 6 in the frozen design; all 24 nominal demand vectors bit-identical to the frozen design's |
| 3 | paired noise vectors bit-identical | **pass** — all 792 noisy cases, 4 cells each, recomputed and compared bitwise; 792 distinct noise norms, so pairing is not achieved by handing every case the same draw |
| 4 | tie RNG arm-independent | **pass** — all six estimators reproducible for a repeated case and distinct across node, replicate and method; the function signature takes no cell argument |
| 5 | `LL0` reproduces Phase 2B | **pass** — see below |
| 6 | `NN0` reproduces Phase 3 | **pass** — see below |
| 7 | structural classes identical across cells | **pass** — every nonlinear-cell tie set in all four nonlinear cells is a union of complete structural classes (fraction 1.0000) |
| 8 | no raw floating-point tie leakage | **pass** — across 24 (cell, estimator) arms, 1 of 541 rows with an exact tie at the top predicted the lowest-indexed tied candidate, against ~270 expected from an unpermuted `argsort`. The single instance is one of only two tied rows in `LN0` and is the seeded draw landing there |
| 9 | nonlinear magnitude bounds behave | **pass** — no fit exceeds `10 D`; 750 of 17,424 `NN0` fits sit at the bound (4.3%, matching Phase 3's 250/5808 = 4.3%), all on hopeless candidates, none in a winning tie block |
| 10 | runtime acceptable | **pass** — projection below |
| 11 | raw tables aggregate to every requested metric | **pass** — all of brief §15 computed from the raw rows, plus by-magnitude, by-state and by-tier views |
| 12 | rerunning is deterministic | **pass** — a 7-worker re-run is **bitwise identical** to the 24-worker run in the raw table and in all 11 derived tables |

Three findings were surfaced by the pilot and are written up in full below. Two
required repairs before the checks above passed.

## 5 — `LL0` against the Phase 2B gate

Compared on the tie-break-invariant quantities, because the two phases key their
seeded tie-break differently by design: Phase 2B used `TIEBREAK_SEED + index`,
Phase 4 keys the whole case. *Which member of a structural class gets named* is
therefore allowed to differ; nothing else is.

| | nearest signature | oracle matched filter |
|---|---|---|
| cases matched | 132 | 132 |
| max relative difference in the peak score | `1.1e-13` | `8.6e-14` |
| exact-tie counts identical | yes | yes |
| degeneracy-aware correctness identical | yes, all 132 | yes, all 132 |
| deterministic-`argmax` prediction identical | yes, all 132 | yes, all 132 |
| raw exact accuracy, Phase 2B → Phase 4 | 0.8182 → 0.8182 | 0.7955 → 0.8561 |
| difference in tie-break standard deviations | 0.00 | 1.92 |

The `1e-13` score differences are the decimal precision the Phase 2B tables were
written to disk with, not a difference in the computation — the scores are
σ-whitened squared projections of order `1e10`.

The oracle's raw-exact difference is the seeded tie-break, quantified rather than
waved at. A uniform draw inside a class of size `m` is Bernoulli(1/m), so over
classes of sizes 2, 2, 2, 2, 3, 2 the variance of the exact-hit count is
`5 × 0.25 + 3 × (1/3)(2/3) = 1.9167`, giving an sd of `√1.9167 / 44 = 0.0315`.
The oracle moved 1.92 sd and nearest signature 0.00 sd, while both agree exactly
on every degeneracy-aware quantity. That is the expected signature of a
re-keyed tie-break and not of a changed estimator.

## 6 — `NN0` against the Phase 3 gate

| | result |
|---|---|
| cases matched | 132 |
| max difference in best relative residual | `1.6e-27` |
| max difference in the true node's relative residual | `1.6e-27` |
| tie sets identical | **yes, all 132** |
| true node inside the winning tie block, identical | yes, all 132 |
| degeneracy-aware correctness identical | yes, all 132 |
| raw exact accuracy, Phase 3 → Phase 4 | 0.8409 → 0.8712 (0.96 tie-break sd) |

Pooled over all three pilot states, `NN0` returns **degeneracy-aware accuracy
1.0000, singleton-conditioned 1.0000, separable-conditioned 1.0000, true node in
the winning tie block on 396/396 cases, and every tie set a union of complete
structural classes**. The integrated runner reproduces the Phase 3 matched-model
result exactly, and does so on two hydraulic states Phase 3 never ran.

## Findings that required a repair

### F1 — the hydraulic acceptability criterion is unusable in both directions

**Blocking for Phase 6; repaired.**

`NN0` initially returned degeneracy-aware 0.9975 rather than 1.0000. One case —
`design_02`, node 36, magnitude fraction 0.20 — fitted the *true node to its own
noise-free observation* with a 5.3% relative residual instead of `1e-15`, and the
true node fell to rank 18 of 44.

The objective was not the problem: a scan showed it perfectly unimodal with an
exact zero at `q_true`, and restarting the same fit from either `q_true` or `0`
converged exactly. What failed was one hydraulic solve. The linear start landed
at `q = 1.1102 q_true`, an isolated magnitude at which the warm-started `hybr`
root find stalls and returns a head field with a continuity residual of
`1.42e-5 m³/s` — **1.5% of that state's total consumer demand**. The trust-region
solve computed its finite-difference Jacobian from that corrupted solve, rejected
every step, and terminated on `xtol` essentially where it began.

Neither convergence reading the solver provides detects this:

| reading | behaviour |
|---|---|
| `converged` flag (`result.success and residual < tolerance`) | detects all failures, but is **false on 29.6% of solves whose residual is `1e-16`** — the pessimism Phase 3 §6F documented |
| `residual < 1e-3 m³/s` (production) | **detects none of them.** Total consumer demand on this network is `4.8e-4` to `9.3e-4 m³/s`, so the tolerance is 1.1–2.1× the entire flow through the network and a solve can be 100% wrong on mass balance and pass |

The implementation audit recorded the mixed-units defect as "real but inert". It
is inert at the study magnitudes on the base state, which is where it was
measured. Over the nonlinear estimator's `[0, 10 D]` search domain it is not.

**Measured** over 79,332 solves (3 states × 44 candidates × 601 magnitudes
spanning `[0, 0.30 D]`), with a second sweep over the full `[0, 10 D]` domain:

| | |
|---|---|
| solves with continuity residual > `1e-9` of total demand | 48 (0.061%) |
| of those, caught by `residual > 1e-3 m³/s` | **0** |
| solves with a false `converged` flag | 23,473 (29.6%) |
| largest relative continuity among passing solves | `2.8e-11` |
| smallest relative continuity among failing solves | `1.7e-5` |
| failing solves inside the study range `[0.05 D, 0.20 D]` | 25 of 48 |
| nodes affected | 36, 43, 30, 9, 32, 38 |
| study magnitudes producing one, any state | **0** |

The two populations are separated by **six orders of magnitude with nothing in
between**, so any threshold from `1e-10` to `1e-6` classifies identically — the
same quality of separation Phase 2A required of the tie tolerance. The failures
are isolated magnitudes, not a region, so there is no safe window to restrict the
search to. Because no study magnitude in any state produces one, the *generated
observations are clean* and only the estimator's inner search is exposed.

**Repair**, in `research_pipeline/nonlinear_estimation.py`:

1. `RELATIVE_CONTINUITY_TOLERANCE = 1e-9` — continuity residual as a fraction of
   total consumer demand. Counted per fit as `n_hydraulic_relative_failures`
   alongside, never replacing, the two existing readings.
2. A fit that evaluated an unacceptable solve is re-run from a neutral start.
   Phase 3 §3.4 established that the linear start and a zero start give identical
   answers on every fit that converges, so the retry changes nothing except which
   magnitudes are evaluated on the way — which is the thing that went wrong. The
   better fit is chosen on acceptability first and objective second, **never** on
   whether it identifies the true node.
3. `generate_clean_observations` raises if a *generating* solve is unacceptable.
   Expected never to fire; worth having because a corrupt observation would
   contaminate four cells at once and be indistinguishable downstream from an
   estimator failure.

`HydraulicSolver.converged` is untouched. This is a validation-level acceptance
criterion applied by this study only.

**Effect.** `NN0` degeneracy-aware went 0.9975 → **1.0000** on all three states.
Across the pilot, 87 of 104,544 candidate fits were re-run (0.083%), and the *predicted*
fit is hydraulically acceptable in 100.0% of `NN0`, `NNN` and `LNN` inversions and
99.75% of `LN0`.

**Phase 3 is not invalidated.** Its `nn0_candidate_fits` table contains exactly 4
contaminated fits out of 5808 (0.069%), all of them candidate node 36 fitted to
*other* nodes' observations, all ranked 7th or worse, none in a winning tie block
and none on a true-node fit. Phase 3's headline numbers stand unchanged; the
defect was present and undetected, and it happened to land only on hopeless
candidates.

### F2 — the trust-region solve cannot terminate at a boundary optimum

**Repaired.**

`least_squares(method='trf')` scales the gradient by `d = √(x − lb)`, which
vanishes as the iterate approaches `q = 0`. The trust-radius update divides by
its norm, so `Δ / 0` overflows, the augmented Jacobian fills with NaN, and the
step's SVD raises `ValueError: array must not contain infs or NaNs`. The
optimality exit that would normally stop the iteration first is disabled, because
Phase 3 sets `gtol=None` deliberately so the optimiser never decides a ranking by
stopping early.

The objective is not pathological there — the parameterisation is. When
`aⱼᵀy ≤ 0` the candidate is anti-correlated with the observation, the hydraulic
response is monotone in `q`, so the derivative `−2(y − f(q))·f′(q)` is positive
for every `q > 0` and the constrained minimiser *is* `q = 0`. The answer exists;
only TRF cannot report it.

Clean data essentially never produces `aⱼᵀy ≤ 0`, which is why Phase 3 never hit
this and why the pilot's noisy cells did. The solve is now guarded: on a raise or
a non-finite result the identical bounded problem is re-solved with
`minimize_scalar(method='bounded')`, whose interval parameterisation has no
boundary pathology, with both endpoints compared against Brent's interior answer.
The fallback fires only where TRF produced no answer at all, so it can never
disagree with a successful TRF solve, and `n_bounded_fallbacks` travels on every
raw row. It fired **3 times in 104,544 candidate fits** across the pilot, all in `LNN`.

Phase 3 is unaffected: every one of its 5808 fits started strictly above zero.

### F3 — a third of the locked-design states fail the baseline convergence flag

**Repaired.**

`HydraulicProbe.__post_init__` refuses to build if the baseline solve's
`converged` flag is false. At `root_tolerance = 1e-14`, **7 of the 24
locked-design states** raise on that flag, with baseline continuity residuals of
`2.1e-17` to `4.1e-16` — in every case *smaller* than the residual the same state
reports while being called converged at `1e-9` (`1.4e-15` to `2.7e-10`).

Dropping them would have removed the best-converged third of the design for a
reason unrelated to the physics. `make_validated_probe` judges the baseline on
its residual and records both readings; a genuinely unconverged baseline is still
rejected. `HydraulicSolver.converged` is untouched.

Separately, one state (`locked_test_01`) is marked unusable by the frozen state
generator because its *production-tolerance* sensitivity build failed on column 3.
This phase discards that build and constructs `A` at the validated tolerance,
where the state is sound, so it is retained with the frozen design's verdict
recorded in `hydraulic_states.csv`.

## Pilot numbers — coherence, not statistics

### The eight cells

Raw exact-node accuracy, with the structural ceiling at 0.8409:

| cell | nearest sig. | oracle | NNLS/BVLS | ridge | LASSO | nonlinear |
|---|---|---|---|---|---|---|
| `LL0` | 0.8232 | 0.8359 | 0.2955 | 0.2727 | 0.3687 | — |
| `LLN` | 0.4369 | 0.5720 | 0.2348 | 0.2058 | 0.2437 | — |
| `NL0` | 0.5783 | 0.2652 | 0.2576 | 0.2727 | 0.2955 | — |
| `NLN` | 0.3763 | 0.2260 | 0.2197 | 0.2083 | 0.2210 | — |
| `LN0` | — | — | — | — | — | 0.5253 |
| `LNN` | — | — | — | — | — | 0.3333 |
| `NN0` | — | — | — | — | — | **0.8460** |
| `NNN` | — | — | — | — | — | 0.4722 |

Degeneracy-aware: `LL0` nearest signature and oracle are both exactly **1.0000**,
and `NN0` is exactly **1.0000**. The three matched, noise-free arms hit their
ceilings on the nose, which is the strongest single indication that the runner is
wired correctly.

### The paired decompositions

Nearest signature, degeneracy-aware:

| comparison | question | delta |
|---|---|---|
| `LL0 → LLN` | measurement noise alone | **−0.4672** |
| `LL0 → NL0` | hydraulic linearisation alone | **−0.3712** |
| `LL0 → NLN` | both, realistic linear inverse | **−0.5682** |

The two effects are individually large and clearly sub-additive. In the pilot the
noise term is the larger of the two, which does not follow from Phase 1's
observation that pooled linearisation error (2.2–10.2%) exceeds relative sensor
noise (0.44%): linearisation error is largely a *systematic amplitude inflation*
along the true column (measured here: `‖y_NL‖/‖y_L‖` median 1.053) which a
scale-free ranking absorbs, while noise is isotropic and moves the ranking
directly. **This is a pilot observation with n = 3 states and 2 replicates and is
not a conclusion.**

### The primary linear-vs-nonlinear comparison

Both estimators assume one leak, search all 44 candidates and profile the
magnitude out per candidate, so this isolates forward-model fidelity alone. Cases
are exactly paired — same state, node, magnitude, replicate and, in the noisy
arm, the same noise vector.

| observations | nearest signature | nonlinear one-sparse | paired delta | 95% CI |
|---|---|---|---|---|
| `NL0` vs `NN0` (clean) | 0.5783 | 0.8460 | **+0.2677** | [+0.222, +0.316] |
| `NLN` vs `NNN` (noisy) | 0.3763 | 0.4722 | **+0.0960** | [+0.068, +0.125] |

Case-level: on the clean pair the nonlinear estimator is right where the linear
one is wrong 111 times and wrong where it is right 5 times; on the noisy pair,
105 against 29. Paired bootstrap, 4000 resamples.

Degeneracy-aware the gaps are +0.3712 (clean) and +0.1465 (noisy).

### Two mechanisms, visible in the magnitude dependence

| cell | 0.05 D | 0.10 D | 0.20 D | direction |
|---|---|---|---|---|
| `NL0` nearest signature | 0.6364 | 0.5758 | 0.5227 | **worse** with bigger leaks |
| `NN0` nonlinear | 0.8485 | 0.8333 | 0.8561 | flat |
| `NLN` nearest signature | 0.3258 | 0.3902 | 0.4129 | better |
| `NNN` nonlinear | 0.3333 | 0.4735 | 0.6098 | **much better** with bigger leaks |

The linear inverse on clean nonlinear truth degrades as the leak grows, because
linearisation error grows with magnitude. The nonlinear inverse under noise
improves as the leak grows, because SNR improves and it has no linearisation
error to accumulate. The two limits are cleanly separated by the design.

### Candidate tiers in the realistic cells

| tier | `NLN` nearest sig. | `NNN` nonlinear |
|---|---|---|
| separable (5 nodes) | 0.9889 | 0.9889 |
| noise-equivalent (26) | 0.3632 | 0.4573 |
| structural-equivalent (13), degeneracy-aware | 0.3547 | 0.6624 |

On the five fully separable candidates the two estimators are indistinguishable
and near-perfect; the entire nonlinear advantage sits on the noise-equivalent and
structurally degenerate tiers. Phase 3 proved the noise-equivalent tier is
perfectly separable without noise, so its degradation here is attributable to the
measurement-noise scale rather than to topology.

### Magnitude recovery

| cell / estimator | median relative error | max | bias |
|---|---|---|---|
| `LL0` nearest signature | 0.0 | `7.2e-13` | −0.0000 |
| `NN0` nonlinear | `8.1e-16` | `1.9e-11` | −0.0000 |
| `NL0` nearest signature | `5.2e-2` | 1.22 | **+0.1082** |
| `NLN` nearest signature | `5.5e-2` | 66.7 | +0.5139 |
| `NNN` nonlinear | `1.5e-3` | 11.06 | +0.0221 |

`NN0`'s median of `8.1e-16` matches Phase 3's `7.8e-16`. The +10.8% bias on `NL0`
is the linearisation amplitude inflation measured directly.

### Solver health

No linear estimator fell back or failed to converge anywhere in the pilot — 0
NNLS fallbacks and 0 LASSO non-convergences across all 11,880 linear-cell rows,
as expected from the repaired route. Nonlinear diagnostics per cell are in
`hydraulic_diagnostics.csv`, which reports the three convergence readings side by
side rather than reducing them to one.

## Phase 6 projection

Measured, from the pilot's per-unit runtimes at two worker counts:

| design | units | 24 workers | CPU-hours |
|---|---|---|---|
| `base` + all 24 locked-design states, 30 replicates | 2,325 | **≈ 7.2 h wall** | ≈ 173 |
| `base` + 12 locked-test states, 30 replicates | 1,209 | ≈ 3.7 h wall | ≈ 90 |
| `base` + 6 design states, 30 replicates | 651 | ≈ 2.0 h wall | ≈ 48 |

The full design is ≈ 167 million hydraulic solves and produces 1,227,600 raw
rows. Parallel efficiency is 72% at 24 workers; per-unit CPU cost is 1.7× higher
at 24 workers than at 7, so 24 workers is still the best wall-clock choice on this
machine but the scaling is memory-bound rather than ideal.

Nothing in the pilot argues for subsetting the design. The full run is feasible.

## Verdict

All twelve pilot checks pass. Three defects were found; all three are repaired,
tested, and confined to validation-level acceptance criteria and optimiser
robustness — no frozen quantity was changed. `LL0` reproduces Phase 2B and `NN0`
reproduces Phase 3, both to the precision the reference tables were written at.

**Phase 6 is safe to start**, subject to the authorisation the handoff requires.
