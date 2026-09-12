# Stage 1 — Pre-declaration: Network Representation Study

- **Status:** decisions recorded 2026-09-12; revised 2026-09-12 after the Stage 2 Step 0 audit, before any run.
- **Freeze rule:**
  - Before the first run, record this file's SHA-256.
  - Every results manifest carries that checksum. A run whose checksum differs from the file in the repo is invalid.
  - The file is committed together with the code at the first milestone commit.
- **Base:** all work is on `s2-research-final`, starting from `55987b4`. No new branch.
- **Revisions after the Step 0 audit:**
  - search set is 9 unique locations;
  - seed roles clarified;
  - replicate indexing clarified;
  - nonlinear magnitude bound declared;
  - linear score constant declared;
  - exploratory noise regenerated, with a continuity check;
  - E3 rerun in full;
  - evaluation-count definitions added.
- **Revisions after the E2 precision diagnostic (second round, 2026-09-12), before any pilot ran:**
  - two-tier solver tolerance adopted: operational tolerance for all reported (noisy) results; a tighter verification tolerance for every exactness gate;
  - precision-based case exclusion dropped for noisy-grid scoring; retained only as a non-blocking diagnostic label.
  - Rationale: a targeted tolerance sweep on the retained worst case (state 195, PN0399, 5%) showed the warm/cold gap collapses from `5.345080679e-7 m` at operational tolerance to `5.421010862e-20 m` at verification tolerance — a 13-order-of-magnitude drop from a 2-order tolerance change. This is the signature of a numerical-convergence artifact, not a physical floor. It is also, at operational tolerance, ~100× below the coarsest noise level studied (0.05 mm = 5e-5 m), so it cannot materially affect any noisy result either way.
- **Solver tolerances:**
  - **Operational:** `tolerance=1e-6`, `root_tolerance=1e-12` (the network-design values). Used for every solve that feeds a reported (noisy) result: all truth generation and all inversion across the noisy grid, in every experiment. Preserves comparability with retained Phase 8 / packed-network evidence.
  - **Verification:** `tolerance=1e-8`, `root_tolerance=1e-14`. Used only for solves that feed a pass/fail exactness gate: E1 (all trials, since E1 is itself noiseless), E2's noiseless gate, the E3 ≡ E2 equivalence check, and E5's forward-map identity check. Never used for a reported noisy number.
  - Both are asserted at every solver construction. Library defaults are not used at either tier.

---

## 1. Question and attribution

When localisation fails, which cause is responsible? Each cause is isolated by one paired contrast. The contrasts are sequential, not additive, so no claim is made that they sum.

| Cause | Contrast | Expected |
|---|---|---|
| Method | E1 noiseless: both estimators recover the node; nonlinear also recovers magnitude | Gate: pass |
| Linearisation | E2: `acc_NL − acc_L` at each σ | Small (see §5 margin) |
| Exact reduction | E3 vs E2, per trial | Gate: identical (§3) |
| Approximate reduction | E4 − E3, per estimator, per σ | Negative |
| Noise | E2 nonlinear: `acc(σ=0) − acc(σ)` | Grows with σ |
| Sensor count | Held at 12 as a declared control (supervisor instruction) | — |

## 2. Fixed design (all experiments except E1)

**Sensors**
- 12 sensors, identical across all arms: PN0019 PN0048 PN0082 PN0097 PN0332 PN0340 PN0466 PN0520 PN0626 PN0654 PN0666 PN0743.

**Candidates and scoring**
- Both estimators search the **9 unique Parent locations**.
  - The 10 candidate records collapse to 9 because PN0466 = {C6, C9}.
  - This matches the packed nonlinear path and the Phase-8 location aggregation.
- Scoring is by `parent_node_id`.
- Chance level is 1/9.

**Truth**
- Parent nonlinear solves, except in E2, where truth is solved on `exact_reduced`.

**Grid**

| Factor | Levels | Notes |
|---|---|---|
| States | 195, 34, 114 | |
| Magnitudes (fraction of state total consumption) | 0.05, 0.10, 0.20 | Retained |
| | 0.01 | **Exploratory**, new |
| Locations | all 9 | |

This gives **108 cases**.

**Noise**
- σ ∈ {0, 0.05, 0.1, 0.2, 0.5, 1.0} mm.
- 0.1 mm is the retained Phase-8 draw: `noise_realizations.npy`, SHA-256 `819943fd…ddcf6`.
- 0.05, 0.2, 0.5 and 1.0 mm are **exploratory**. They are regenerated deterministically by the packed generator: seed 20260907, keyed by (state, scenario, replicate, tag, σ).
- **Continuity check** against the old packed package, over every exploratory trial, requiring regenerated ‖y_obs‖₂ to match stored `observation_norm` to relative error ≤ 1e-12:
  - if it matches, the draws are declared identical to the package's;
  - if not, they are declared new draws and the package's exploratory numbers are superseded.
- Replicates are 0-based: 0, 1, 2. Noiseless is indexed −1.
- All levels appear in the noise curves. Any single number quoted in the abstract or conclusion uses 0.1 mm.

**Noise vectors for the 0.01 cases**
- These reuse the vector of the matching 0.05 case, i.e. the same (state, location, σ, replicate).
- This makes the magnitude contrast paired: only signal size differs.

**Seeds**
- Study: 20260814.
- Linear tie priorities: 20260815 (Phase-8 path).
- Packed RNG, used for exploratory noise and nonlinear tie draws: 20260907.

**Estimator constants**
- Nonlinear fit bound: 0 ≤ q ≤ 0.30 × state total consumption.
- Linear score configuration keeps `noise_sd = 1e-4` at every σ, as in the packed scoring path.
- `n_hydraulic_evaluations` follows the existing definition, which excludes presolve, retries and verification solves.
- `n_solver_calls_total` counts every solve.

**Replicates**
- R = 3, giving 108 × (1 + 5·3) = **1728 trials per estimator per arm**.
- R = 5 and R = 10 are future work.

**Pilot**
- R = 1 is run first on E2, E3 and E4, using replicate 0 of the R = 3 draws.
- It is a dress rehearsal for the gates and pipeline, and is not reported.
- Replicates 1–2 then extend it. No trial is rerun.

**Pairing**
- The same noise vectors are used across E2, E3 and E4 and across both estimators.

**One grid for the attribution table**
- The linear estimator is rerun on this grid in every arm.
- Phase-8 full-grid results are cited as supporting evidence only.

## 3. Experiments

**E1 — Toy validation**
- Network: `toy_water_network()`, a 5-node ring with node 0 as the source.
- Candidates: nodes 1–4.
- Sensors: 2 of those nodes, with pairwise non-collinear signature directions (asserted).
- Settings: 3 magnitudes, noiseless.
- Pass criteria:
  - both estimators pick the exact node;
  - nonlinear magnitude relative error ≤ 1e-6;
  - linear magnitude error is reported, not gated.

**E2 — 179 → 179**
- Truth and inversion both on `exact_reduced`.
- Gate: noiseless accuracy = 1.000 for both estimators at magnitudes 0.05–0.20, using verification-tolerance solves for every noiseless trial.
- The 0.01 noiseless result is reported, not gated.

**E3 — Parent → 179**
- Rerun in full in the new runner: all 108 cases and all 1728 trials.
- Why the old package is not reused:
  - it stores no objectives and no tie-block membership, so the E3 ≡ E2 gate cannot be evaluated from it;
  - its recorded commit does not contain the code that generated its exploratory noise.
- It is cited only through the continuity check.
- **Equivalence gate against E2:** both E2's and E3's clean truth solves used in this check are generated at verification tolerance.
  - (i) clean sensor observations agree: max |y_E3 − y_E2| ≤ 1e-9 m;
  - (ii) predicted `parent_node_id` is identical, except where each prediction lies inside the other's tie block (`NONLINEAR_TIE_TOLERANCE = 1e-9`).
  - If the gate fails, check solver convergence first, before suspecting the reduction.

**E4 — Parent → `map_reduced`**
- Build `MapPackedProbe`, mirroring `ExactPackedProbe`.
- Run both estimators on the §2 grid.

**E5 — Staircase**

Checkpoints are defined as prefixes `k` of the 610-operation sequence.

*Continuous curve, all 611 prefixes:*
- node and edge count;
- max retained-node head error vs Parent at states 114 and 0;
- forward-solve runtime.
- `map_reduced` is plotted as an off-staircase point on the same axes.

*Localisation rungs:*
- Target node counts: **770, 561, 466, 370, 275, 179**.
  - 770 is Parent, 561 is the end of the pure-prune block, and 179 is `exact_reduced`.
  - The three interior targets are evenly spaced between 561 and 179.
- Each interior rung is the smallest `k` whose node count is ≤ the target and which is not one of the 19 parallel-pair prefixes.
- The chosen `k` values are recorded in the run manifest.

*At each rung:*
- **Forward-map identity (gate):** sensor ΔH for all 108 cases matches `k = 610` within 1e-9 m, using verification-tolerance solves for this check.
- **Linear localisation:** the full §2 grid.
- **Nonlinear spot-check:** noiseless, 9 locations × magnitude 0.10 × state 114, giving 9 trials.

**Precision — reported, not a scoring gate**
- No case is excluded from noisy-grid scoring on precision grounds, at any magnitude, including 1%.
- `precision_ratio` = ‖y_clean‖∞ / (measured operational-tolerance solver precision) is still computed and reported per case, and a `below_numerical_resolution` flag (ratio < 1000) is still written, for transparency and for the SNR-covariate analysis. Neither excludes a case or stops a run.
- Reason for dropping the exclusion: the measured solver-precision floor at operational tolerance (≤5.345e-7 m, confirmed non-hydraulic by the tolerance-sweep result above) is ~100× below the coarsest noise level studied (0.05 mm), so it cannot materially bias any noisy result.

## 4. Metrics

**Primary**
- Exact Parent-location top-1, macro-averaged over the 9 locations (`location_equivalence_top1`).

**Secondary**
- Top-3 recall.
- Parent pipe-path distance of the top-1 error: median and p90, in metres, with hops reported as secondary.
- Magnitude relative error for both estimators. The nearest-signature profiled amplitude is lifted from the packed runner.
- Per-trial `runtime_seconds` and `n_hydraulic_evaluations`.

**Covariate**
- Per-case SNR = ‖y_clean‖₂ / (σ√12).
- Results are reported against σ (mm) and SNR.
- Justification: Hazen-Williams scaling means results depend on SNR and leak fraction only.

**Cluster metric — dropped**
- Both crosswalks are 1:1 and all candidates survive verbatim, so no clusters exist.
- Near-miss performance is carried by Parent distance and top-3.
- The report states this in one sentence.

## 5. Uncertainty and decision rules

**Intervals**
- Single proportions: Wilson 95%.
- Paired contrasts: paired bootstrap over cases (location × magnitude × state), 10,000 resamples, seeded.
- The state-clustered bootstrap is not used, because 3 states is too few clusters.

**General rule**
- A contrast whose 95% interval includes 0 is reported as "no detectable difference".
- No directional claim is made from point estimates.

**Linearisation contrast**
- An equivalence margin applies: δ = 0.05.
- Linearisation is called "practically negligible" only if the whole 95% interval of `acc_NL − acc_L` lies within ±0.05.
- Why 0.05: it is under one third of the approximate-reduction penalty (Phase 8: 0.598 → 0.436).
- Otherwise the result is reported as an upper bound.

**Gates**
- E1, the E2 noiseless gate, E3 ≡ E2, the E5 forward-map identity and the precision check are pass/fail assertions.
- Any gate failure stops the run. The one exception is 0.01 precision failures, handled as stated in §3.

## 6. Out of scope, and future work

- **Out of scope:**
  - estimators other than nearest-signature and nonlinear one-sparse;
  - reduction below 179;
  - sensor count and placement;
  - multi-leak scenarios;
  - the full 336-state nonlinear grid.
- **Future work, if time allows:**
  - R = 5 and R = 10.

## 7. Compute (single core, R = 3)

| | Pilot (R = 1) | Full (R = 3) |
|---|---:|---:|
| E1 | seconds | seconds |
| E2 (nonlinear, 179) | ≈1.3 h | ≈3.5 h |
| E3 (full rerun) | ≈1.3 h | ≈3.5 h |
| E4 (nonlinear, 45) | ≈0.6 h | ≈1.5 h |
| E5 (curve + 6 rungs) | — | ≈1 h |
| **Total** | **≈3.2 h** | **≈9.5 h** (pilot included) |

## 8. Notifications (not approvals)

- **Tharun:** if the 179 results qualify the shared "linearisation dominates" claim, tell him before the supervisor briefing.
- **Oliver and Ru:** at the Day 5 briefing, show them the reduced nonlinear grid, the spot-check rungs, and the exploratory 0.01 magnitude as deliberate scope choices.
