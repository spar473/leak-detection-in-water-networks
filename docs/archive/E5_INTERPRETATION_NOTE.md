# E5 Interpretation Note — decisions taken where the predeclaration is silent

**Written:** 2026-09-16
**Author:** recorded by the E5 executor on `s2-research-final`
**Applies to:** E5 only (`STAGE1_PREDECLARATION.md:141-162`)
**Evidence root:** `results/representation/e5_20260915/`

---

## Status of this note

**This note was written on 2026-09-16, after E5 executed.** It is not
pre-registered and must not be cited as if it were.

What *is* true about timing is narrower and is stated per decision below: each
decision was fixed before the stage it governs was run, and the value it fixed
is recorded inside that stage's own artifact where the artifact has a field for
it (decision 1 is written verbatim into `e5_forward_map_gate.json` as
`interpretation`; decision 2 is implied by the `n_trials = 1728` recorded in
every `1F_linear_summary.json` rung entry). This note collects those decisions
in one place and gives their reasoning; it does not establish their timing, and
nothing here should be read as evidence that a decision predated a result.

**This note is not an amendment.** `docs/STAGE1_PREDECLARATION.md` is the
authority for what E5 specifies. Its bytes are unchanged:

| File | SHA-256 | Status |
| --- | --- | --- |
| `docs/STAGE1_PREDECLARATION.md` | `b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d` | verified unchanged at execution and again at the time of writing |

That hash matches the value recorded in `VALIDATION_CONTRACTS.md`, in
`representation_study/config.py` (`StudyConfig.predeclaration_sha256`), and in
the published `publication_20260912` figure catalog. The predeclaration was
neither edited nor superseded by E5.

Project convention (`E5_CLOSEOUT.md` §10) is that archived authorities are
never changed in place. Where E5's text is silent, the gap is recorded here and
the predeclaration is left alone.

---

## Decision 1 — aggregation of the forward-map identity gate

**Governs:** Stage 1D (`e5_forward_map_gate.py`), completed 2026-09-15 12:39:46.

**The gap.** E5 states: *"Forward-map identity (gate): sensor ΔH for all 108
cases matches `k = 610` within 1e-9 m, using verification-tolerance solves for
this check."* It does not say how to aggregate across the 12 sensors and 108
cases — whether "matches within 1e-9 m" applies to every one of the 1,296
values, to a per-case norm, to an RMS, or to some other summary.

**Decision.** Max absolute difference over all 12 sensors × 108 cases = 1,296
values, per rung. Every value must be within 1e-9 m for the rung to pass.

**Rationale.** This is the strictest available reading. "Matches within 1e-9 m"
most plainly means every value matches within 1e-9 m. An RMS or per-case
aggregation would let a single badly-disagreeing sensor be averaged away by
eleven agreeing ones, which is exactly the failure a hydraulic identity gate
exists to catch.

**Recorded in the artifact.** `e5_forward_map_gate.json` carries the field
`interpretation` with this wording, and `per_rung[].n_values_checked = 1296`.

**Did it fire?** Yes, it governed the gate. The gate passed at all six rungs
with an overall max of 4.163e-17 m, roughly 8 orders of magnitude inside the
threshold, so the choice of aggregation did not change the pass/fail outcome —
any of the candidate aggregations would also have passed.

---

## Decision 2 — scope of "the full §2 grid"

**Governs:** Stage 1E cost probe and Stage 1F-a
(`e5_cost_probe.py`, `build_e5_1f_linear.py`), completed 2026-09-16 00:31:49.

**The gap.** E5 states: *"Linear localisation: the full §2 grid."* §2 defines a
108-case grid (3 states × 4 magnitudes × 9 locations) in one subsection and
noise levels and replicates in separate subsections. "The full §2 grid" can
therefore be read narrowly (108 noiseless cases) or broadly (108 cases × the
noise and replicate dimensions).

**Decision.** Broad: 108 cases × (1 noiseless + 3 replicates × 5 positive σ
levels) = **1,728 trials per rung per estimator**.

**Rationale.**

1. It matches the E2/E3/E4 convention, which §2 states as 1,728 trials per
   estimator per arm, so E5's grid has the same shape as the arms it sits
   between in the ladder.
2. It is cost-neutral. Stage 1E confirmed by reading the code that noise
   replicates add **zero** hydraulic solves for the linear estimator: noise is
   added to an already-solved clean signature (`estimators.py:43`), and the
   linear branch performs no solves at all (`estimators.py:56` sets
   `evaluations = 0`). Broad and narrow cost the same number of solves; only
   the scoring loop grows, and that measured 0.24–0.71 s per rung.
3. An invariance result is only convincing if it holds under noise. A flat
   curve across rungs at σ = 0 alone would leave open whether reduction depth
   interacts with noise sensitivity.

**Correction to this decision's stated rationale.** Point 1 was written as
giving "direct comparability" to E2/E3/E4. That is true of the grid *shape* and
of comparisons *within* E5, but not of individual trials: E5 drew its own
σ = 0.1 mm noise from the exploratory generator rather than reusing the
retained Phase-8 `noise_realizations.npy` bank, and derived linear tie
priorities differently from `estimators.linear_priorities()`. See
`E5_CLOSEOUT.md` §5.6 for the measured consequence (143/243 vs the published
153/243 in the directly comparable cell). The decision itself is unaffected —
it was a decision about grid shape — but "comparable" must be read as "same
grid", not "same trials".

**Did it fire?** Yes. Every Stage 1F-a rung recorded `n_trials = 1728`.

---

## Decision 3 — empty edge case in the interior-rung rule

**Governs:** Stage 1A rung resolution, applied in Stage 1C
(`build_e5_rungs.py`), completed 2026-09-15 12:14:48.

**The gap.** E5 states: *"Each interior rung is the smallest `k` whose node
count is ≤ the target and which is not one of the 19 parallel-pair prefixes."*
It does not say what to do if no such `k` exists for some target — for example
if every prefix reaching a target node count happened to be a `merge_parallel`
prefix.

**Decision.** Take the nearest valid `k` below the target and log the deviation
explicitly in the run manifest.

**Rationale.** A declared, logged deviation is auditable; silently shifting a
target, or silently accepting a parallel-pair prefix the rule excludes, is not.
The exclusion exists because a `merge_parallel` prefix leaves node count
unchanged, so "the smallest k at this node count" would be ambiguous there.

**Did it fire? No.** All six targets were hit exactly, and in every case the
first prefix to reach the target node count was already a non-`merge_parallel`
operation, so no skipping was needed:

| Target | Chosen k | Node count at k | Operation at k |
| ---: | ---: | ---: | --- |
| 770 | 0 | 770 | — (parent, no operation applied) |
| 561 | 209 | 561 | `prune_dead_end` |
| 466 | 312 | 466 | `contract_series` |
| 370 | 413 | 370 | `contract_series` |
| 275 | 512 | 275 | `contract_series` |
| 179 | 610 | 179 | `contract_series` |

The fallback path was never exercised and no deviation was logged.

---

## Decision 4 — compute budget

**Governs:** Stage 1E onward (`e5_cost_probe.py` and everything after),
2026-09-15 23:10 onward.

**The gap.** §7 of the predeclaration budgets *"E5 (curve + 6 rungs) — ≈1 h"*.
It does not say what to do if the measured cost exceeds that, nor does it
decompose the estimate between the curve, the linear sweep and the nonlinear
spot-check.

**Decision.** Treat the overrun as a finding to record, not a reason to reduce
scope, relax tolerances, substitute cheaper cases, or drop a rung. Bound the
open-ended part instead: a declared 45-minute per-trial cap on the nonlinear
spot-check, with any trial exceeding it retained as a failure in the
denominator.

**Rationale.** The ≈1 h estimate predates any measurement of nonlinear
estimator cost at parent scale — measuring that cost is part of what E5 exists
to establish. Reporting the overrun is therefore a result, not an excuse. The
alternative dispositions all destroy the thing being measured: relaxing
tolerance changes the numerical contract, substituting cases breaks the
declared denominator, and dropping k=0 would delete the single most
informative tractability data point.

**Did it fire? Yes, materially.** Measured cost was several hours against the
≈1 h estimate, concentrated entirely in the nonlinear spot-check at the two
largest rungs. Stage 1D took 819.6 s, Stage 1F-a 1,165.2 s and Stage 1G 637.7 s
— together roughly 44 min, close to the whole declared budget before any
nonlinear work. The nonlinear spot-check then consumed several further hours
and still returned 0 of 9 completed trials at k=0 and 3 of 9 at k=209.

The cap was declared in advance of the run it governs, is recorded in each
timed-out row as `timeout_seconds = 2700`, and every trial that hit it is
retained with its elapsed time and the evaluation count it reached. No trial
was retried, no tolerance was lowered, and no case was substituted.

---

## Decision 5 — Magnitude-error reporting rule (Stage 2)

**Decided by the author:** 2026-09-16, after the aggregate relative-magnitude-
error mean (6.59) and median (0.70) were known, but before any stratified or
decomposed Stage 2 result existed.

**Decision.** The headline magnitude metrics remain the mean, median, and IQR
of relative magnitude error over all retained trials. The decomposition,
including the correct-location versus wrong-location comparison, is secondary
and descriptive: it may explain the tail, but it does not redefine the metric
or replace an unconditional headline with a conditional result, regardless of
what the decomposition shows.

**Status.** This is a Stage 2 reporting rule, not a predeclaration amendment.
It does not claim pre-registration. Its purpose is to prevent the tail
diagnosis from changing the already-declared headline after the aggregate
mean and median were seen.

**Fired / outcome:** Yes. The unconditional mean, median, and IQR remain the
headline; the completed decomposition is secondary and descriptive. Final
Check 2 classified the 1% magnitude as `PREDECLARED_EXPLORATORY` from
`STAGE1_PREDECLARATION.md` lines 62–63, so a separately labelled 1,296-trial
predeclared headline subset is reported alongside the 1,728-trial headline in
`results/representation/e5_closeout_20260916/tail_predeclared_subset.json`.

---

## Decision 6 — Contention classification rule (Stage 2)

**Decided by the author:** 2026-09-16, before the Stage 2 execution-timeline
evidence was inspected for classification.

**Decision.** For each nonlinear trial at `k = 0` and `k = 209` in the Stage 1
1F-b run:

- **CLEAN:** recorded evidence shows that no other CPU-bound experiment process
  overlapped the trial's execution window.
- **CONTENDED:** any overlap occurred with another experiment runner, including
  other 1F-b rungs, 1F-a linear, 1G, or parallel workers.
- **UNDETERMINABLE:** timestamps or process records are insufficient. This is
  treated as **CONTENDED** for the Stage 2 compute decision.

Only existing evidence may be used: artifact write times, run metadata, the
execution-timeline table in `E5_CLOSEOUT.md`, `RESEARCH_LOG.md` entries, and
runner logs. Runtime magnitude alone is not classification evidence.

**Status.** This is a Stage 2 classification rule, not a predeclaration
amendment, and it does not claim pre-registration. Its fired/outcome line will
be added after the classification and any required sequential re-measurement
are complete.

**Fired / outcome:** Yes. All nine k=0 and all nine k=209 trials were
`CONTENDED`. The required one-time sequential k=0 re-measurement was
`NOT_CLEAN`, so Item B remains unresolved and was not rerun.

---

## Summary

| # | Gap | Decision | Stage governed | Fired? |
| --- | --- | --- | --- | --- |
| 1 | ΔH aggregation unspecified | Max over all 1,296 values per rung; every value within 1e-9 m | 1D | Yes (outcome unchanged by the choice) |
| 2 | "Full §2 grid" scope unspecified | Broad: 1,728 trials per rung per estimator | 1E, 1F-a | Yes |
| 3 | No valid interior `k` | Nearest valid `k` below target, deviation logged | 1A/1C | **No** — all six targets hit exactly |
| 4 | Budget overrun undefined | Record as a finding; bound with a declared 45-min per-trial cap; retain failures | 1E onward | Yes, materially |

None of these decisions changed a pass/fail outcome that would otherwise have
gone the other way. Decision 1's gate passed by ~8 orders of magnitude under
any aggregation; decision 3 never fired; decision 2 affected grid size, not
direction of result; decision 4 affected what was measurable, and its effect —
k=0 non-convergence under a 45-minute budget — is reported as a result rather
than hidden as a scope reduction.
