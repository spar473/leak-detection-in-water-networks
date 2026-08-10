# Solver–Placement Generalisation Pilot v1 — Threshold Ratification Request

**Status:** submitted for supervisor ratification. Not yet ratified.

**This document does not modify the preregistration.** `PREREGISTRATION.md` is
frozen and its SHA-256 (`5414184fe469b33a39f1adf3d8c9f28cb5ae83e7bed3c01b8dcd1e7809bff1b7`)
must continue to verify. This file records what is being asked for sign-off, the
basis for each number, and what would have to happen if a number is changed.

## 1. Why this document exists

The rejection pilot v2 closed with an explicit self-criticism, recorded in
`docs/RESEARCH_LOG.md` (2026-08-02):

> Thresholds in the rejection rule are defaults and were not ratified with
> supervisors before the locked test was opened. They should be agreed before any
> verdict here is treated as settled.

That criticism cost v2 its verdicts: the package is retained as *exploratory*
evidence rather than as a decision. This document exists so the same criticism
cannot be made of the solver–placement pilot. The thresholds below were fixed and
checksummed **before** any locked-test state was generated, which is the
statistical requirement. Supervisor ratification is the remaining governance step.

## 2. What is being asked for ratification

Two numbers, both in `PREREGISTRATION.md` §"Frozen estimands and practical
thresholds".

### 2.1 Primary outcome threshold — within-two-hop success, `+0.05`

> A practically meaningful positive solver effect or interaction requires a
> two-sided 95% state-clustered bootstrap interval whose **lower bound is at
> least `+0.05`** (five percentage points).

**Operational meaning.** A solver change is only called meaningful if we are 95%
confident it puts the true leak within two hops of the top-ranked candidate at
least five percentage points more often than the comparator.

**Basis for the number.**

- It is a *lower-bound* rule, not a point-estimate rule. The point estimate must
  clear +0.05 by enough margin that the whole interval does. This is strictly
  more conservative than the v2 rule, which required a point estimate ≥ 0.02 with
  an interval merely excluding zero.
- Five percentage points on this network is about 4–5 additional correctly
  localised scenarios per hundred. Below that, the operational difference to a
  field crew is not distinguishable from the inspection burden they already carry.
- It is 2.5× the v2 primary threshold (0.02). Raising it was deliberate: v2
  showed the solver axis produces large effects, so a low bar would have been
  uninformative.

### 2.2 Co-primary adverse-tail safeguard — p90 graph distance, `−0.5` hops

> A practically meaningful improvement requires its 95% interval **upper bound to
> be at most `−0.5` hops**. A positive within-two-hop result that fails this
> safeguard is reported as a trade-off, not as a clear improvement.

**Operational meaning.** A solver is not allowed to buy average-case accuracy by
making its worst decile worse. The 90th percentile of graph distance must also
improve, with confidence, by at least half a hop.

**Basis for the number.**

- Graph distance is integer-valued on this network. Half a hop is the smallest
  threshold that cannot be satisfied by rounding noise while still being
  achievable by a genuine one-hop improvement.
- v2 established that the adverse tail is where placement objectives actually
  died — `nearest_competitor` degraded p90 by +5 hops under NNLS while looking
  merely mediocre on average. A main-effect-only rule would have missed that.
- The safeguard is *co-primary*, not secondary: failing it downgrades the verdict
  to "trade-off" rather than being reported as a footnote.

### 2.3 Supporting frozen choices (ratify or flag)

| Item | Value | Note |
|---|---|---|
| Confidence level | 95%, two-sided | Repository standard |
| Bootstrap resamples | 2,000 | Doubled from v2's 1,000 |
| Clustering unit | Whole hydraulic state | Nested scenarios/replicates/placements retained |
| Feasibility floor | 10 usable locked-test states | Below this, no verdict is issued at all |
| Main effect | Equal-weighted mean over the three primary placements | D-optimal excluded |
| Interaction reference | `greedy_condition` | Both other primary placements contrast against it |

## 3. What changes if a threshold is not ratified

**Nothing has to be re-run.** This is the key design decision and it is why the
pilot can proceed in parallel with ratification.

The run writes, as primary output, the **point estimates and full 95% intervals**
for every solver contrast, main effect, and interaction. The threshold rule is
applied as a **separate, clearly labelled layer** on top of those numbers
(`*_verdicts.csv`), not baked into them. If a threshold is revised:

1. The estimates and intervals remain valid and unchanged.
2. The revised rule is re-applied to the stored contrasts in seconds.
3. A `PREREGISTRATION_v2.md` records the amendment, its date, its rationale, and
   its own checksum. The v1 protocol and its hash are retained, never edited.

What would *not* survive a revision is any claim of the form "this was our
pre-specified rule" for the revised number. An amended threshold is an amendment
and must be labelled as one in the research log.

## 4. Indicative sensitivity (from v2, old states — not the pilot's evidence)

These are the solver contrasts observed in the rejection pilot v2 on its own
n45/12 states. They are **not** this pilot's result: different seed, different
states, no n60. They are shown only so the ratifier can see whether the proposed
thresholds are plausibly discriminating or trivially passed.

| Placement | Δ within-2-hop (`nearest_signature − nnls`) | Δ p90 graph distance |
|---|---|---|
| `current_reference` | +0.096 | −3.0 |
| `greedy_condition` | +0.183 | −2.0 |
| `nearest_competitor` | +0.379 | −8.0 |

Read against the proposed thresholds (+0.05, −0.5):

- The **main effect** would clear both thresholds with substantial margin. The
  proposed bar is not the binding constraint on this axis.
- The **interactions** are where the thresholds bite. `current_reference` minus
  `greedy_condition` is −0.087 — a *negative* interaction, which the rule
  correctly refuses to call a meaningful improvement. `nearest_competitor` minus
  `greedy_condition` is +0.196, which would clear.
- Nothing here tells us about **n60**, which is the actual generalisation
  question and carries no prior at all.

If a ratifier believes +0.05 is too permissive given these magnitudes, the
defensible alternative is +0.10; that would still admit the main effect and the
`nearest_competitor` interaction while excluding marginal findings. This is
offered as context, not as a recommendation to change the frozen value.

## 5. Sign-off

| Field | Value |
|---|---|
| Protocol | `PREREGISTRATION.md` |
| Protocol SHA-256 | `5414184fe469b33a39f1adf3d8c9f28cb5ae83e7bed3c01b8dcd1e7809bff1b7` |
| Thresholds frozen before locked-test generation | Yes — verified by checksum |
| Supervisor ratification | ☐ Ratified as written ☐ Ratified with amendment ☐ Not accepted |
| Ratified by | |
| Date | |

Until this block is completed, every verdict produced by this pilot must carry the
label **"threshold rule not yet ratified"**. The estimates and intervals do not
carry that label: they are independent of the rule.
