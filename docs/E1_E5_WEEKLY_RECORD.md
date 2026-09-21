# E1–E5 Weekly Record — Representation Study (2026-09-09 to 2026-09-17)

**Purpose of this document.** A single, plain-language, but detailed walk-through
of everything done on the E1–E5 representation study this week, in one place.
It is a narrative consolidation, not a new authority: where a number or claim
needs to be cited formally, cite the source document named next to it
(`docs/E5_CLOSEOUT.md`, `docs/E5_INTERPRETATION_NOTE.md`, `docs/PROJECT_GUIDE.md`,
`docs/RESEARCH_LOG.md`), which remain unchanged and authoritative. This file
exists so the week's work can be read start to finish without jumping between
those documents.

**Branch:** `s2-research-final`.
**Commits covered:** `d176f7c` → `acfce01` → `3837559` → `349138b` → `087d8c9`
→ `aa995d3` → `26afa0c` (2026-09-12 through 2026-09-16), plus the preceding
`55987b4` (2026-09-09) for context.

---

## 1. The question behind all of E1–E5

There are three versions of the same water network:

- **Parent** — the full 770-node / 869-edge network built from real GIS data.
- **Exact** (`exact_reduced`) — a 179-node / 259-edge network produced from
  Parent by 610 operations (dead-end pruning, series contraction, parallel
  merging) that are mathematically **exact**: the hydraulics are identical to
  Parent, not approximated.
- **Map** (`map_reduced`) — a 45-node network that **approximates** Parent via
  a separate heuristic method.

E1–E5 is a ladder of experiments that asks: *if you invert on a reduced
network instead of Parent, does leak localisation still work the same, and
what do you gain or lose?*

| Arm | Truth network | Search network | What it isolates |
| --- | --- | --- | --- |
| **E1** | toy | toy | basic estimator correctness |
| **E2** | Exact (179) | Exact (179) | method + linearisation only, no reduction involved |
| **E3** | Parent (770) | Exact (179) | cost of the *exact* reduction |
| **E4** | Parent (770) | Map (45) | cost of the *approximate* reduction |
| **E5** | each of 6 sizes, self-truth | same size | the reduction *path* itself, 770 → 179 in steps |

All of E1–E4 were pre-declared together in `docs/STAGE1_PREDECLARATION.md`.
E5 was pre-declared at the same time but not executed until this week.

---

## 2. Sep 9 (`55987b4`) — refreshed the nonlinear-vs-linear noise sweep

Before this week's representation-study work started, the separate "final
packed-network nonlinear-vs-linear comparison" (linear estimator on Parent,
nonlinear estimator on Exact, same observations) was re-run with a wider
variety of noise levels. Result, in plain terms: with no noise, both
estimators find the correct leak location 100% of the time. With realistic
0.1 mm sensor noise, they're about equally good at *location* (63.0% vs
62.6% exact-hit rate — not a real difference at this sample size), but the
nonlinear estimator is far better at recovering *leak size* (median relative
error 9.1% vs 45.0% for the linear one). This comparison is exploratory and
sits outside the pre-registered E1–E5 set, but the same location-vs-magnitude
split reappears inside E2/E3 below, so it's useful context.

- Evidence: `results/final/nonlinear_vs_linear_packed_network/`.

---

## 3. Sep 12 (`d176f7c`) — unblocking the nonlinear pilot (CheckedSolver fix)

Before E1–E4 could run for real, a bug had to be fixed. The strict
error-checking wrapper (`CheckedSolver`) had been applied to *every*
intermediate step of the nonlinear estimator's internal search, not just its
final answer. scipy's trust-region optimizer legitimately proposes
intermediate non-finite trial flows on its way to a valid zero-boundary
answer — normal behaviour — but the strict wrapper treated that as fatal and
aborted the whole pilot run.

**Fix:**
- Truth generation (the "ground truth" leak signal) keeps the strict solver —
  that's where a real numerical problem should actually be caught.
- The internal search now runs behind a `CountingSolver` that only counts
  calls and asserts nothing.
- A new `winning_fit_hydraulics` gate re-solves *only the winning candidate's*
  fitted flow strictly, so the number that actually gets reported is still
  protected.
- Removed a second, undeclared abort (`require(unacceptable == 0,
  "nonlinear_hydraulics")`) that wasn't part of the pre-declared gate set.

**Result:** the E2 pilot unblocked and ran (1,296 rows; noiseless gate 81/81
for both estimators). One regression cell (`s195_PN0019_f0.10`, σ=0.5mm,
rep 0) was traced end-to-end as a worked example: 190 estimator evaluations,
237 total solver calls, correctly predicts PN0019 at rank 1.

**Two things this fix deliberately did *not* close, both still true today:**

1. **Non-determinism at the ULP level.** `estimated_magnitude_m3s` for noisy
   nonlinear trials is not perfectly bit-reproducible: a 1-ULP difference in
   input can shift scipy's trust-region path enough to move the estimated
   magnitude by ~4e-9 relative (worst observed: 5.5e-08 of the true magnitude,
   across 516 diffed rows), and change how many evaluations it takes. This
   never changes a prediction, rank, or tie-block — it's bounded and
   decision-irrelevant — but it is a real, measured deviation from the
   "scientific columns must be deterministic" invariant. A regression test
   (`tests/test_representation_determinism.py`) pins the bound rather than
   trying to eliminate it.
2. **The "unacceptable candidate fit" pathology.** Of 3 known occurrences in
   the retained package, 2 resolved with this fix and 1 persisted almost
   unchanged (same candidate, PN0061; evaluation count shifted 289 → 288).
   `CheckedSolver` was not the cause and did not cure it — it's one of
   several things that shift which trials land on a path-sensitive boundary
   case.

Verification at this point: 741 tests passed, 7 failed (all 7 pre-existing
and unrelated — frozen-source hashes broken by an earlier merge, plus EPANET
tests needing untracked local artifacts); ruff clean on every file touched.

---

## 4. Sep 15 (`acfce01`) — full E1–E4 execution and independent audit

With the solver fixed, E1–E4 ran for real and were then independently
audited (not just trusted from the runner's own output).

**Design, per arm:** 108 location/magnitude/state combinations × 2
estimators (linear "nearest-signature", nonlinear "one-sparse") × (1
noiseless + 3 replicates × 5 positive noise levels) = **3,456 rows each**
for E2, E3, E4. 12 sensors fixed throughout. The 1% leak-fraction level is
exploratory; 5%, 10%, 20% are the retained comparison fractions.

**E1 (toy sanity check):** both estimators recovered all 12/12 known
locations.

**Noiseless gate (E2/E3):** both recover 81/81 retained noiseless cases for
both estimators. **Map (E4) recovers only 54/81** noiseless — the
approximate reduction already costs accuracy even before any sensor noise is
added.

**The E3 equivalence gate** (does Parent→Exact behave identically to
Exact→Exact?) passed all 3,456 paired comparisons, with no prediction
mismatch outside permitted mutual ties, and a maximum verification
clean-signal difference of `4.163336342344337e-17 m` — a new, case-specific
check, distinct from the older full-state hydraulic-head equivalence number
`2.602e-18 m` already on record from the network-redesign work.

**At 0.1 mm sensor noise, retained magnitudes (243 trials per row):**

| Truth / search | Estimator | Exact hits | Top-3 hits | Mean Parent distance (m) | Median magnitude error |
| --- | --- | ---: | ---: | ---: | ---: |
| Exact / Exact (E2) | Linear | 153/243 | 197/243 | 501.471 | 44.95% |
| Exact / Exact (E2) | Nonlinear | 152/243 | 199/243 | 515.701 | 9.11% |
| Parent / Exact (E3) | Linear | 153/243 | 197/243 | 501.471 | 44.95% |
| Parent / Exact (E3) | Nonlinear | 152/243 | 199/243 | 515.701 | 9.11% |
| Parent / Map (E4) | Linear | 106/243 | 181/243 | 609.614 | 98.60% |
| Parent / Map (E4) | Nonlinear | 105/243 | 177/243 | 591.167 | 98.30% |

**Reading it in plain terms:** E2 and E3 rows are identical — the *exact*
reduction changes nothing, as it should, since it's mathematically exact.
E4 is meaningfully worse on every metric — about 19 percentage points less
accurate at location, and magnitude estimation is essentially broken
(~98% error). **Candidate headline (not pre-registered):** the Map-minus-Exact
accuracy contrast is **−19.34 percentage points** for each estimator, 95%
paired case-bootstrap interval **[−27.57, −11.52]**. This conditions on the
three states and nine locations tested; it isn't evidence of transfer to new
networks or field data.

**What the independent audit checked (and found):**
- Rebuilt coverage, figure-verification, and document-inventory checks from
  scratch rather than trusting the runner.
- Confirmed solver-accounting language wasn't overstated: search-probe solver
  calls are not the same as an independently gated winner verification, and
  the manifests were corrected to say so.
- 260 rows from an attempted environment-mismatch extension were explicitly
  excluded from every completed-study summary (kept on disk in
  `E2_extended_20260912/` for the record, not deleted).
- Solver diagnostics retained 4, 5, and 22 trials with unacceptable candidate
  fits in E2/E3/E4 respectively, including 4 true-candidate failures in E4.
  Winning-fit verification passed regardless. These are descriptive counts
  for this grid, not a general solver failure rate.
- The structural reduction staircase (all 610 operations, node/edge counts,
  crosswalks) was built and is complete — but this is *not* the same as
  running E5's hydraulic and localisation rung sweep, which remained
  unexecuted at this point. Four separate docs (`VALIDATION_CONTRACTS.md`,
  `PROJECT_GUIDE.md`, `RESEARCH_LOG.md`, `S2_RESEARCH_SCOPE.md`) all recorded
  this gap explicitly rather than letting "E1-E4 done" be read as "E1-E5 done."

- Numerical authority: `results/representation/E2_matched_20260912/`,
  `results/representation/execution_20260912/comparison/E3/`, `E4/`.
- Audit: `results/representation/audit_20260912/`.
- Full detail: `docs/PROJECT_GUIDE.md` §"Representation-study follow-up
  (2026-09-12)".

---

## 5. Sep 15–16 — E5, the exact-reduction staircase

E5 closes the gap left open in §4: does the *reduction path itself*
(770 → 561 → 466 → 370 → 275 → 179 nodes) preserve accuracy at every step,
not just at the two endpoints? Four commits, run over 2026-09-15/16, took it
from execution through to full closeout.

### 5.1 Why this was cheap to build

The 770→179 path is 610 operations that are exact **after every single one**,
not just at the end. So the six intermediate "rungs" already exist as
prefixes of the same sequence — they just needed a stopping point, not a new
reduction method. The only code change required was adding a
`stop_after_operations` parameter to the reducer's main loop (12 lines
changed in `exact_reduction.py`), verified to produce identical output to a
full run when stopped at the true endpoint.

One important discovery while designing this: the reducer isn't three
sequential passes (prune, then merge, then contract) — it's a single loop
that interleaves operation types (361 series contractions, 230 dead-end
prunes, 19 parallel merges, in 50 alternating runs). That's why rungs are
defined by **node count**, not by "phase," and why this had to be checked by
reading the code before the experiment was designed at all — the original
plan assumed phase boundaries that don't exist.

### 5.2 The six rungs

| Target nodes | k (operation #) | Nodes | Edges | Operation at k |
| ---: | ---: | ---: | ---: | --- |
| 770 | 0 | 770 | 869 | — (Parent) |
| 561 | 209 | 561 | 660 | `prune_dead_end` |
| 466 | 312 | 466 | 557 | `contract_series` |
| 370 | 413 | 370 | 456 | `contract_series` |
| 275 | 512 | 275 | 357 | `contract_series` |
| 179 | 610 | 179 | 259 | `contract_series` |

All six declared targets were hit exactly — no fallback logic was ever
needed. A finding that reframed the whole experiment: **all 9 leak
candidates, all 12 sensors, and the source node survive at every single
rung** — none is ever pruned away. So E5 isn't really a coverage-tradeoff
experiment; it's a verification experiment, because nothing was expected to
change except runtime.

### 5.3 Four judgment calls where the pre-declaration was silent

The pre-declaration didn't specify everything, so four interpretation
decisions were made *before* each governed stage ran, and written up
afterward in `docs/E5_INTERPRETATION_NOTE.md` (dated 2026-09-16, explicitly
**not** claiming to be pre-registered):

1. **How to aggregate the hydraulic-identity check** across 12 sensors × 108
   cases: took the strictest reading — every single one of the 1,296 values
   must be within 1e-9 m, not an average. Didn't matter in practice — the
   actual result passed by ~8 orders of magnitude regardless of aggregation
   method.
2. **What "the full grid" means for the linear sweep**: read broadly —
   include noise and replicates (1,728 trials per rung), not just the 108
   noiseless cases. Confirmed cost-neutral first (noise adds zero extra
   hydraulic solves for the linear estimator), so this didn't blow the
   budget.
3. **What to do if no valid rung exists at a target**: never fired — all six
   targets were hit exactly on the first try.
4. **What to do about the compute budget** (predeclaration estimated ~1 hour
   for the whole thing): treated any overrun as a *finding to report*, not a
   reason to cut scope. This mattered a lot — see §5.5 below.

### 5.4 Results — linear sweep (accuracy is completely unchanged)

Across all six rungs, on the broad 1,728-trial grid, every accuracy metric
is identical to 12 significant figures: Top-1 macro `0.473958`, Top-3
`0.664352`, mean SNR `7.596`, magnitude relative error mean/median
`6.6558/0.7038`. Joining the per-trial tables confirms this isn't a
coincidence of averaging: **1,728 of 1,728 trials predict the identical
location at every rung**, with estimated magnitude differing by at most
8.0e-16 m³/s (floating-point noise). This is mechanically expected: the
linear estimator scores purely on sensor head-difference, and the hydraulic
identity gate (§5.6 below) shows that quantity is identical across rungs to
~1e-17 m, so identical inputs produce identical scores and predictions.

**Runtime: 450.1 s at 770 nodes → 5.0 s at 179 nodes, a 90.7× speedup**, for
zero accuracy cost. This is the whole linear pipeline cost (matrix build +
truth generation + 1,728 trials), measured sequentially.

### 5.5 Results — nonlinear spot-check (the load-bearing finding)

> **Superseded 2026-09-21.** The "0 of 9 at Parent scale" result below, and the
> reading built on it, are withdrawn. All six rungs were re-measured
> sequentially, BLAS-pinned and **uncapped**: 9/9 complete at every rung
> including the 770-node Parent, 54/54 clean, 54/54 correct, mean 1366.0 s per
> Parent trial. Exact reduction lowers the *cost* of nonlinear inversion by
> ~140× per trial; it is not what makes the method usable, because the method
> completes unreduced. The mechanism is a warm start that fails at a threshold
> between 275 and 370 nodes, not a search that fails to converge. See
> `results/representation/e5_rungs_clean_20260921/` and the 2026-09-21
> `docs/RESEARCH_LOG.md` entry. The original text is kept below unaltered.

9 trials per rung (noiseless, one per candidate location). At 179 nodes: 9/9
completed correctly, mean 9.3 seconds each. **At the 770-node Parent scale:
0 of 9 trials finished within a declared 45-minute-per-trial cap.** This is
the single most important result in E5: exact reduction isn't just "free
accuracy-wise," it's *what makes the nonlinear method usable at all* at this
budget.

This was measured carefully, and the caveats matter:
- The original 9 Parent-scale trials ran under **24-way concurrent** load
  (contending with other E5 stages running at the same time) — not a clean
  per-network timing.
- A later, precommitted **sequential** re-check of three of those Parent-scale
  trials completed two correctly (866.1 s and 1,951.7 s — roughly **94× and
  211× the 179-node mean**) and the third timed out after 663 evaluations.
  System-CPU samples during that re-check still occasionally spiked, so under
  the pre-agreed classification rule this is recorded as `NOT_CLEAN`, not a
  fully clean measurement.
- **The final, defensible wording that survived every check:** *"exhaustive
  nonlinear one-sparse search did not complete within a 45-minute per-trial
  budget at parent scale in 9 of 9 trials"* — a statement about the tested
  budget, not about convergence in principle. Parent-scale nonlinear
  inversion is feasible (the sequential check proved it can finish), but
  roughly two orders of magnitude more expensive, and no fully clean
  Parent-scale runtime number exists.

### 5.6 Hydraulic identity — how exact "exact" really is

Every prefix, not just the six rungs, was checked: across all 611 operation
prefixes and 2 demand states, the worst-case head error versus Parent is
`3.47e-18 m` — about 4 orders of magnitude below a single floating-point
rounding unit of the head values being compared. The six-rung sensor-level
check (12 sensors × 108 cases, 7,776 comparisons) came out at a worst case of
`4.163e-17 m` against a 1e-9 m gate — and that number is **bit-identical** to
a completely independently-computed number already on record from the
Sep 15 E3 work (`4.163336342344337e-17 m`), which is strong cross-validation
that two separate implementations agree, not a coincidence.

For comparison, `map_reduced`'s worst-case head error is `0.382 m` — roughly
**17 orders of magnitude** larger than any point on the exact path. Exact and
approximate reduction are not a matter of degree; the accuracy cost only
exists on the approximate side.

### 5.7 The comparability correction (`349138b`)

The first version of E5's linear sweep (in `3837559`) had quietly drawn its
own random noise and used its own tie-breaking rule, instead of reusing the
same noise bank and tie logic as the earlier E2/E3/E4 study. That made its
numbers *shaped* the same as E2/E3/E4 (same grid) but not *literally
comparable, trial-for-trial* — its k=610 cell recorded 143/243 hits versus
E3's published 153/243, an unexplained 10-hit gap.

This was fixed the same day: E5's linear sweep was rerun using the exact
same retained noise bank (`noise_realizations.npy`, verified shape and
mapping, SHA-256 `819943fd…ddcf6`) and the exact same scoring/tie-breaking
code path as E3. Result: **the rerun reproduces E3 exactly, trial-for-trial**
— all 243 predicted locations, exact-hit flags, Top-3 flags, and distances
match (153/243 exact, 197/243 Top-3, mean distance agreeing to one ULP). The
original 10-hit gap was fully decomposed: **+9 hits** came from swapping in
the correct noise bank, **+1** more from swapping in the correct tie-breaking
rule. Nothing about the *cross-rung invariance* finding changed — all six
rungs remained trial-for-trial identical to each other both before and after
this fix.

- Authoritative rerun evidence: `results/representation/e5_rerun_noisebank_20260916/`.
- Original run: preserved, not deleted, at `results/representation/e5_20260915/`,
  but superseded for any accuracy/timing claim.

### 5.8 The runtime-figure contention diagnostic (`087d8c9`)

A loose end: the original run's k=0 (Parent-scale) linear pipeline timing was
658.2 s (137× speedup), while the corrected rerun measured 450.1 s (90.7×).
This had been marked "superseded" earlier but never explained. Read-only
investigation (no rerun) confirmed the actual code was byte-identical between
the two runs — the gap was because the original run happened to overlap with
another process on the machine (contention), while the rerun was measured
with nothing else running. ~1.46× inflation from one competing process is
consistent with a previously documented ~5× inflation from 24-way contention
elsewhere in this same study. **90.7× remains the one usable, citable
speedup number.**

### 5.9 Stage 2 diagnostics and final closeout (`aa995d3`, `26afa0c`)

Two remaining loose ends were run down and closed:

- **The magnitude-error tail.** The E5 headline mean (6.66) looked alarming
  next to the median (0.70). Diagnosed, not hidden: the worst 10% of trials
  supply 86.1% of the total error, and are jointly concentrated in
  wrong-location trials (69.9%), high-noise trials (64.7%), and
  small-true-magnitude trials (63.0%). Critically, **the same tail shape
  exists in E2, E3, and E5** (and is worse in E4) — so it's a property of the
  estimator/metric in general, not something the reduction introduced.
  Per a pre-committed reporting rule (Decision 5 in the interpretation note),
  the unconditional mean/median/IQR stayed the headline; the decomposition is
  reported as explanatory context, not used to redefine or prettify the
  metric.
- **The k=0 contention question**, per §5.5 — classified all Parent-scale
  nonlinear trials as `CONTENDED` using only existing execution-timeline
  evidence (never inferred from runtime alone), ran the one permitted
  sequential re-check, and accepted the `NOT_CLEAN` result rather than
  re-running again, per the precommitted rule that only one re-measurement
  was authorised.
- Also closed as minor supporting checks: confirmed the 1D sensor-ΔH number
  (~1e-17 m) and the 1G full-state head-error number (~1e-18 m) are two
  different, individually correct quantities, not a contradiction; confirmed
  the higher head error at demand-state 114 versus state 0 tracks that
  state's larger absolute head magnitude (13.5×), not a proportionality bug;
  and confirmed E4's magnitude bias is a mix of mostly-collapsed-to-zero
  estimates (61.1% of trials below 10% of true value) with a smaller
  overestimation tail that drives its much larger mean error.

**Final status, as of `26afa0c` (2026-09-16): E5 is complete** — Stage 1 (A–G)
and Stage 2 both executed and closed. The one item that never became fully
"clean" (Parent-scale nonlinear timing under zero contention) was resolved by
revising the claim's wording rather than forcing a clean measurement: exact
reduction is reported as giving "roughly two orders of magnitude" cost
reduction for nonlinear inversion, backed by the two clean sequential
completions (94× and 211×), without asserting a single precise clean
Parent-scale number.

---

## 6. What E5 does and doesn't support (carried from `E5_CLOSEOUT.md` §7)

**Supports:**
1. Exactness holds at *every* prefix of the reduction, not just the two
   endpoints (max error 3.47e-18 m over 611 prefixes; max 4.163e-17 m over
   7,776 sensor comparisons — both ~8+ orders of magnitude inside their
   1e-9 m gate).
2. Localisation is completely invariant to exact reduction — identical
   predictions at every rung, and the k=610 rung reproduces E3 exactly.
3. Exact reduction is what makes exhaustive nonlinear inversion
   *computationally usable* — feasible but ~2 orders of magnitude cheaper at
   179 nodes than at 770.
4. Exact and approximate reduction are categorically different, not points on
   the same scale (~17 orders of magnitude apart in hydraulic error).

**Does not support:**
- That localisation "works" in an absolute sense — pooled Top-1 is 0.474 at
  12 sensors, well short of an operational claim. E5's claim is narrower:
  *whatever the localisation performance is, exact reduction doesn't change
  it.*
- Any claim about candidate-coverage loss under reduction — there was none to
  measure in this network, because every candidate happens to survive.
- A single, clean, uncontended Parent-scale nonlinear runtime number — that
  was never established.
- The 1,728-trial pooled broad-grid numbers as a substitute for the
  243-trial retained-noise cell when comparing against E3/E4 — they are
  different denominators and must be quoted separately.

---

## 7. Open items still outstanding (not resolved this week)

These predate this week and were not touched by any of the above — listed
here only so this file is a complete "where things stand" record:

- **`dfig01`'s k=4 vs k=10 headline inconsistency** in the point-vs-set
  estimation figures — an authoring inconsistency from 2026-08-20, not a data
  error, still unresolved.
- **The "burden was not recomputed" caveat** on four point-vs-set figures
  (`dfig01`, `dfig05`, `fig01`, `fig04`) — a fixable gap, not a hard limit,
  still pending a decision with Tharun and supervisors.
- **The 1-ULP nonlinear magnitude non-determinism** (§3 above) — bounded and
  harmless to any decision, but not eliminated.
- **The single persisting "unacceptable candidate fit"** on PN0061-type
  cases (§3 above) — rare, not caused or cured by the CheckedSolver fix.
- **The Map-vs-Exact −19.34pp accuracy gap** (§4 above) — a strong, clean
  candidate finding that is explicitly not yet pre-registered as a headline
  claim.

---

## 8. Suggested next steps

1. **Decide on the Map-vs-Exact accuracy-gap claim** (§4, §5.7) — it's a
   clean, well-evidenced number; worth a conscious call on whether to
   promote it to a registered headline.
2. **Resolve the two older open figure issues with Tharun** (§7,
   `dfig01` and the burden-recompute gap) — both are cheap fixes that have
   been sitting for weeks.
3. **Decide whether a clean Parent-scale nonlinear runtime is worth
   obtaining** — a dedicated single-process rerun of just the remaining 6
   untested Parent-scale trials (k=0's 2 already-run plus k=209's 6, all
   currently only measured under contention) would close the one
   `NOT_CLEAN` item in E5 for good, if a reviewer presses on the exact
   speedup number.
4. **Chase the remaining unacceptable-fit pathology** (§3) if the nonlinear
   pipeline needs to be fully clean before citation.
5. **Write up E1–E5 now** — this cluster is genuinely closed out (execution,
   independent audit, comparability correction, Stage 2 diagnostics, final
   sign-off all done), so it's in good shape to draft from before further
   experiments are layered on top.

---

## 9. Where the full detail and audit trail live

This file is a narrative summary. For citation-grade detail, provenance
hashes, full manifests, and reproduction commands, use:

- `docs/STAGE1_PREDECLARATION.md` — the frozen pre-registration for E1–E5
  (never edited).
- `docs/E5_CLOSEOUT.md` — full E5 design rationale, execution record,
  results, artifact hashes, and reproduction commands.
- `docs/E5_INTERPRETATION_NOTE.md` — the six dated interpretation/reporting
  decisions taken where the predeclaration was silent.
- `docs/PROJECT_GUIDE.md` — "Current evidence-backed conclusions" and
  "Representation-study follow-up" / "E5 exact-reduction staircase" sections
  — the whole-project authority these results feed into.
- `docs/RESEARCH_LOG.md` — dated log entries for every decision above.
- `results/representation/` — all numerical evidence (`E2_matched_20260912/`,
  `execution_20260912/`, `e5_20260915/`, `e5_rerun_noisebank_20260916/`,
  `e5_stage2_20260916/`, `e5_closeout_20260916/`, `audit_20260912/`).
