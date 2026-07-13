# Phase 4 Graph-Structured Inverse — Evidence Readout

Phase 4 evaluates a true non-negative graph-Laplacian Ridge objective against
unconstrained Ridge, NNLS, and true Positive Ridge on all 40 successful Phase 3
configurations. The n100/n150 generation failures remain outside the inverse
experiment and inside the inherited Phase 3 denominator.

The graph penalty is not a universal improvement. Across 5,760 paired test
cases, Graph Positive Ridge records 469 wins, 4,925 ties, and 366 losses against
Positive Ridge. The strongest supported benefit is all-node one-leak
localisation: the equal-seed mean distance changes by `-0.269` hops under clean
measurements (95% interval `[-0.497, -0.086]`) and `-0.123` under scenario noise
(`[-0.252, -0.025]`). Candidate-space one-leak intervals cross zero.

For the primary two-leak view, all four space/noise intervals cross zero. The
candidate-clean mean changes by `+0.115` hops, while candidate-noisy changes by
`-0.025`; neither is directionally conclusive. Unconstrained Ridge remains the
strongest localisation comparator, including 0.358 mean hops and 75.6% Top-5
complete-support recovery for candidate/noisy two-leak cases.

There are 183 paired cases matching the preregistered oversmoothing pattern:
graph distance worsens while effective support increases. No selected test solve
failed. Mean bounded-solver runtime is on the order of 0.002–0.007 seconds per
case, versus roughly 0.0001–0.0007 seconds for closed-form Ridge.

The conclusion is conditional: explicit topology can help all-node single-leak
localisation, but it does not reliably improve two-leak recovery and sometimes
spreads mass or worsens candidate-space localisation. This is controlled
synthetic n45–n75 linear evidence, not field or operational validation.
