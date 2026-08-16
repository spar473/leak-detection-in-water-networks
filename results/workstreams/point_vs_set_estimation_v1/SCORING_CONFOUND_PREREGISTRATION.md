# Pre-registration: is finding #1 a scoring artefact or a structural limit?

Written and frozen **before** any C1 or C2 result was computed. The v1 package
(raw-column fitting, `|q_hat|` readout) already exists; nothing below has been run.

## The question

The v1 headline is that NNLS is much worse than nearest-signature at set
estimation (top-5 coverage 27.4% vs 75.2%, median true rank 18 vs 2). Column
norms of `A_S` span a **13,631x** range and 7 of 44 candidates sit below 10% of
the maximum. Nearest-signature divides by column energy and is therefore
scale-invariant by construction; NNLS, Ridge and LASSO are not. The finding may
therefore be an artefact of scaling rather than a property of the estimators.

## Mechanism: two opposing signs, not one

This is logged as an **empirical question, not an asserted mechanism**, because
the two effects act in opposite directions:

1. **Inflation.** A weak column needs a large coefficient to explain a given
   residual (`q ~ ||y|| / ||a_j||`). Ranking by `|q_hat|` therefore *promotes*
   weak-column nodes.
2. **Suppression.** An l1 or l2 penalty punishes large coefficients, so it
   *suppresses* those same nodes.

NNLS carries no penalty, so inflation runs unopposed — that is a clean candidate
explanation for its median rank of 18. For Ridge and LASSO the net sign depends
on lambda and **cannot be asserted a priori**. Any claim about their direction
must come from the result, not from this document.

## Why rescoring alone cannot settle it

The penalty acts *during fitting*. If LASSO has already driven a weak-column node
to exactly zero, no readout can recover it: `0 * ||a_j|| = 0`. The same holds for
any node outside NNLS's active set. Rescoring tests the **readout**; it cannot
test the **estimation** confound. Two arms are therefore required, and the cheap
one is not permitted to stand in for the expensive one.

## Design

A 2x2 over fitting geometry and readout, for the three coefficient-based
estimators (`nnls_bvls`, `ridge`, `lasso`). Nearest-signature is already
scale-invariant and is carried unchanged as the reference; the matched-filter
oracle is defined on physical magnitude and is likewise unchanged.

| Arm | Fitting | Readout | Source |
|---|---|---|---|
| A0 | raw columns | `\|q_hat\|` | v1 package (exists) |
| C1 | raw columns | `\|q_hat\| * \|\|a_j\|\|` | post-hoc on v1 |
| C2a | unit-norm columns | `\|q_hat\|` (unscaled back) | new run |
| C2b | unit-norm columns | `\|q_hat\| * \|\|a_j\|\|` | post-hoc on new run |

C2 re-selects the LASSO penalty on the **design partition** under the new
parameterisation, because an absolute `alpha` means something different once the
columns are unit-norm. The solver, seeds, noise draws, states and all other
settings are held identical, so the only thing that changes is column scaling.

`LassoLars` is deliberately **not** used here. It would change the solver and the
scaling at once and confound C2; it belongs to the separate LASSO-repair item.

Arm 3 from the original sketch ("variance explained") is **dropped**. Defined as
`(a_j^T y)^2 / ||a_j||^2` it is matched-filter scoring, which is essentially what
nearest-signature already computes, so all estimators would converge on it by
construction and the arm would report a tautology rather than a result.

## Required diagnostic

Reported alongside C1 and C2, because it determines whether C1 is informative at
all:

- **Zero fraction (broad).** Over all (scenario, weak-column node) pairs, the
  share whose fitted coefficient is exactly zero.
- **Zero fraction (targeted).** Among scenarios whose *true* node is weak-column,
  the share where the true node's fitted coefficient is exactly zero.

If the targeted fraction is high, C1's result is largely mechanical — zeros stay
zeros — and C2 is the only informative arm.

## Prediction

Logged before looking. Finding #1 is expected to **split**:

1. **The k=10 coverage deficit survives.** NNLS returns only a handful of
   non-zeros; beyond its support every score ties at zero and the seeded
   tie-break fills the rest at random. The observed 36% at k=10 is close to what
   a support of roughly 4-5 plus random fill would produce. This is a
   **support-size limit**, not a scoring artefact, and rescoring zeros yields
   zeros.
2. **Top-1 accuracy and median rank may move materially.** Those quantities live
   *inside* the support, which is exactly where a readout change bites.

If both hold, the headline is not overturned but sharpened: NNLS fails at set
estimation because **its support is smaller than the set being requested**. That
is a structural argument and a stronger one than a scoring-rule complaint.

Outcomes that would falsify the prediction, and would have to be reported as
such: the k=10 deficit closing materially under C1 or C2, or top-1 and median
rank proving insensitive to both.
