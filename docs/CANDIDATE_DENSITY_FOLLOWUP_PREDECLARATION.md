# Candidate-Density Follow-up — Truth Diversity and Off-Network Truth: Pre-declaration

- **Status:** declared 2026-09-23, before any follow-up inference. Never edit in
  place. Revisions are new dated addenda. Its SHA-256 is pinned in every
  follow-up manifest.
- **Base commit:** `71956e9` on `s2-research-final`.
- **Commit gate:** follows the 2026-09-22 precedent recorded in the
  candidate-density Stage 1 manifests. The user decides when protocol documents
  are committed. Every manifest records the document hash and the dirty-tree
  provenance, and states whether the document was committed at run time.
- **Parent study:** `docs/CANDIDATE_DENSITY_PREDECLARATION.md` and Addenda 1–2.
  The Stage 2 results in `results/candidate_density_20260921/` are read-only
  inputs.

## 0. What was already seen

This design was written after a post-hoc review of the Stage 2 results. The
following was known when it was written, and motivates it:

- At P = 178, top-1 differs sharply by truth location. PN0019 and PN0048, both
  sensor nodes, stay near 0.93. Most of the other seven fall to about 0.01–0.19.
- Top-1 under nested pools is monotone. The intermediate-pool curve follows
  from the P = 178 truth ranks.
- Noiseless linear top-1 at P = 178 is below 1; noiseless nonlinear is 1.000.

No inference on any truth location outside the original nine has been run.

## 1. Questions and hypotheses

The parent study held truth fixed at 9 inherited sites, all of them retained
nodes of `exact_reduced`. The two questions below relax that.

- **Q1 — truth diversity.** Do P = 178 results for the 9 inherited sites
  generalise to other retained nodes?
  - **H3 (direction declared):** top-1 at P = 178 is lower for randomly drawn
    retained truth nodes than for the original nine.
- **Q2 — off-network truth.** How does inversion on `exact_reduced` behave
  when the leak is at a Parent node that the exact reduction removed? A leak
  there has no exact single-node equivalent unless the node sits in a pruned
  dead-end tree.
  - **H4 (exactness prediction):** for a removed node `t` whose boundary set
    (§4) has one member `b`, the Parent-truth sensor signature of a leak `q`
    at `t` equals the `exact_reduced` signature of a leak `q` at `b`. The
    tolerance is `1e-9` m, the existing `equivalence_head_atol`. This follows
    from the zero-flow argument that makes dead-end pruning exact.
  - **H5 (descriptive):** removed nodes with two boundary members (series
    interiors) localise worse than retained nodes, measured by representative
    hit (§4) and excess distance.

A null result on any of these is reported as a null result.

## 2. Fixed design

Inherited unchanged from the parent study unless stated here:

| Item | Value |
| --- | --- |
| Truth network | `parent` (770 nodes), as in E3 |
| Inversion network | `exact_reduced` (179 nodes) |
| Pool | the declared P = 178 canonical pool, unchanged |
| Sensors | the same 12 |
| States | 195, 34, 114 |
| Magnitudes | 0.05, 0.10, 0.20 of the state's consumer total, from the Parent demand vector as in E3 |
| Noise conditions | σ = 0 (replicate −1), plus σ ∈ {0.05, 0.1, 0.2, 0.5, 1.0} mm at replicate 0 only: 6 conditions |
| Estimators | `linear_nearest_signature`, `nonlinear_one_sparse` |
| Tolerances | verification profile at σ = 0, operational otherwise, as in Stage 2 |
| Environment | system Python 3.12.10, numpy 2.5.1, scipy 1.18.1; asserted |
| Sensitivity tensor | `A_pool178.npy`, SHA-256 `28bd19c1…af4b`, unchanged |
| Winner gate | Stage 2 `record` mode: a failed winner stays in every denominator as incorrect |

The exploratory 0.01 magnitude and replicates 1–2 are dropped. The run spends
that compute on more truth locations instead: location is the unit that
limited the parent study.

## 3. Truth strata

Strata are drawn with `numpy.random.default_rng(20260923)`, 12 nodes per
stratum, without replacement. Eligible sets are sorted by node ID before the
draw, and the strata are drawn in the order R, D, S. Status comes from
`exact_reduced/exact_reduction_eligibility.csv`, column `final_status`.

- **R — retained.** The 169 non-truth nodes of the P = 178 pool. Sensor nodes
  are included, because a leak can occur at a sensor node.
- **D — pruned dead end.** The 230 nodes with `removed_by_prune_dead_end`.
- **S — series interior.** The 361 nodes with `removed_by_contract_series`.

That gives 36 truth nodes. Each 36 × 3 states × 3 magnitudes × 6 conditions
= 1,944 trials per estimator, 3,888 rows.

**Noise pairing.** Stratum member `j` (0–11) takes scenario slot `j mod 9`.
Its `source_scenario` is `slot × 3 + magnitude index`, so its noise vectors
and tie keys are exactly those of original truth slot `slot` in the parent
study. Noise is independent of truth location, so this is a valid paired draw.
Shared tie keys across locations are recorded, not corrected.

## 4. Scoring

- **Boundary set `B(t)`.** For a retained truth, `B(t) = {t}`. For a removed
  truth, `B(t)` is the set of retained nodes reachable from `t` in the Parent
  graph by a path whose interior nodes are all removed nodes. The size
  distribution of `B(t)` is reported per stratum.
- **Representative hit.** The winner is in `B(t)`. For R this is top-1.
- **Representative rank.** The best rank of any member of `B(t)`. Coverage at
  k ∈ {1, 3, 5, 10} means some member of `B(t)` is in the top k.
- **Distance.** Parent pipe-path distance from `t` to the winner, in metres.
  Median and p90 are reported, plus the within-250 m and within-500 m rates.
- **Floor and excess distance.** The floor is the minimum distance from `t` to
  `B(t)`, which is zero for R. Excess distance is distance minus floor.
- **Magnitude relative error**, against the true Parent leak magnitude.
- **Model-form residual (Q2).** The winning objective, compared by stratum
  under σ = 0.

## 5. Gates

Any gate failure stops the study before derived results are reported.

- **GF0 — environment and inputs.** Environment as §2. Tensor SHA-256 as §2.
  `forward-model-refined/core/` unchanged since `afbf25c5`. This document's
  SHA-256 matches the pinned value.
- **GF1 — anchor.** The original nine, with Parent truth, at σ ∈ {0, 0.1
  replicate 0}, all 3 states and 3 headline magnitudes. That is 162 trials per
  estimator. Each must reproduce the Stage 2 P = 178 `predicted_parent_node_id`
  and `true_location_rank` on every trial untied in both runs. Tied-trial
  agreement and objective differences are reported, not gated. GF1 also
  records the Parent-versus-`exact_reduced` true-magnitude difference.
- **GF2 — noise pairing.** For every trial, the noise SHA-256 equals Stage 2's
  for the same (state, slot, magnitude, σ, replicate).
- **GF3 — sampling.** Strata are disjoint, 12 each, and reproduce from the
  seed. No R member is an original truth node or the source.
- **GF4 — H4 check.** Not a stop gate. It is the H4 test, reported whatever
  the outcome.

## 6. Claims

- **C1 (confirmatory).** Stratum R minus the original nine, top-1 at P = 178,
  per estimator, over the 6 conditions and 3 headline magnitudes.
  - The original nine's rows come from Stage 2, restricted to the same
    conditions. GF1 makes the truth arm interchangeable.
  - The unit is the truth location: each location's top-1 is averaged over
    its 54 trials.
  - The CI is a percentile bootstrap that resamples locations within each
    group independently, B = 2000, seed 20260923.
  - H3 is supported if the upper bound is below −0.05. The groups are declared
    equivalent if the whole CI lies within ±0.05. Otherwise the result is
    inconclusive.
- **C2 (confirmatory, exact).** H4, as tested by GF4, on every σ = 0 trial
  whose truth has a single boundary member. Pass or fail, with the maximum
  absolute difference.
- **Descriptive.**
  - Per-stratum representative hit, coverage at k, distance, floor, excess
    distance and magnitude error, each with a location-bootstrap CI.
  - Results by sensor and non-sensor truth.
  - A Parent-uniform weighted summary, with stratum weights set to the Parent
    node shares: 178/769 retained, 230/769 dead end, 361/769 series. The R
    stratum stands in for all retained nodes.
- **Anything else is post-hoc** and is labelled as such.

## 7. Exclusions and reporting rules

- **Runtime is not citable.** It is measured under parallel execution.
- **No trial is excluded.** Failed solves and failed winner gates stay in
  every denominator.
- **Three states remain a limitation.** This design does not address it, and
  every summary says so.
- **No smaller pools are derived for strata R, D and S.** The object of study
  is the P = 178 ranking.
- **Separate post-hoc work.** Analyses of the already-seen Stage 2 records go
  to `results/candidate_density_20260921/08_posthoc_blindspot/`. They are
  post-hoc by construction and are not part of this pre-declaration. They
  cover:
  - leave-one-location-out on the primary claim;
  - monotonicity and a hypergeometric prediction check;
  - structured pools;
  - coverage matched on survey length;
  - wrong-answer distance;
  - noiseless linear failures;
  - H2 at fixed P.
- **Outputs.** `results/candidate_density_followup_20260923/`. Stage 2 evidence
  is read-only.
