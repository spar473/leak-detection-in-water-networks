# Candidate-Density Follow-up — Addendum 1: State Diversity (linear only)

- **Date:** 2026-09-23, before any inference for this addendum.
- **Amends:** `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md`. That document
  is unchanged; this addendum is additive. Its SHA-256 is pinned in this arm's
  manifests.
- **Trigger:** §7 of the follow-up records three demand states as a limitation
  the design does not address.
  - A timing probe, run with no localisation, showed the 178-column tensor
    builds in about 4 s per state.
  - The rebuilt state-114 slice was bit-identical to the retained
    `A_pool178.npy`.
  - The linear estimator is cheap enough to test the parent study's primary
    claim across many more states.

## Q3 — does the primary claim hold across demand states?

- **H6 (direction declared):** linear top-1 at P = 178 is lower than at P = 9
  across a random sample of demand states. This is the parent study's H1,
  re-tested with states as the resampled unit.

## Design

| Item | Value |
| --- | --- |
| States | 40, drawn with `numpy.random.default_rng(20260924)` without replacement from the 333 controlled states other than 195, 34 and 114, sorted by state ID before the draw |
| Truth | the original 9 locations, solved on `exact_reduced` as in the parent study (E2 arrangement) |
| Magnitudes | 0.05, 0.10, 0.20 of each state's consumer total |
| Noise | σ = 0, plus σ ∈ {0.05, 0.1, 0.2, 0.5, 1.0} mm at replicate 0; every noisy vector from `extra_noise_vector(state, scenario, 0, σ, 12)`. The retained 0.1 mm bank exists only for the 3 original states, so σ = 0.1 uses the same generator as the other levels. |
| Estimator | `linear_nearest_signature` only; nonlinear state diversity stays untested |
| Pools | P = 9 (the truth nine) and P = 178 (the canonical pool) |
| Tensor | 12 × 178 per state, built with the Stage 1 function `compute_arm_matrices` |
| Trials | 40 × 9 × 3 × 6 = 6,480 |

## Gates

- **GQ0 — tensor determinism.** Built for 195, 34 and 114 with the same code,
  the tensor equals `A_pool178.npy` bit for bit.
- **GQ1 — runner anchor.**
  - For the 3 original states, at σ ∈ {0, 0.05, 0.2, 0.5, 1.0}, replicate 0,
    the runner must reproduce Stage 2's linear P = 178 `predicted_parent_node_id`
    and `true_location_rank` on every trial untied in both runs.
  - σ = 0.1 is excluded, because its noise source differs by design.
- Either failure stops this arm.

## Claim C3 (confirmatory)

- **Estimand.** Linear top-1 at P = 178 minus P = 9, headline magnitudes, over
  the 40 new states.
- **Test.** `paired_contrast_bootstrap`, clustered state → case → condition,
  B = 2000, seed 20260802.
- **Decision rule and margin.** As in the parent study: supported if the upper
  bound is below −0.05; equivalent if the whole CI lies within ±0.05;
  otherwise inconclusive.
- **Descriptive.**
  - The per-state difference distribution and the share of states with a
    negative difference.
  - The same split for PN0019/PN0048 versus the other seven.
  - The noiseless P = 178 linear top-1 distribution across states.
- **Output.** `results/candidate_density_followup_20260923/05_state_diversity/`.
