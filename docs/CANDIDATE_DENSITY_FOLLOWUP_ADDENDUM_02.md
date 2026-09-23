# Candidate-Density Follow-up — Addendum 2: GF1 rank criterion inside tie blocks

- **Date:** 2026-09-23.
- **Amends:** `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md` §5 (GF1) only.
  Neither that document nor Addendum 1 is edited.
- **Written after GF1 failed.** The main inference (strata R, D, S) had not
  started. No result for any new truth node existed or had been seen.

## Trigger

- GF1 ran on its declared scope: 162 trials × 2 estimators, 324 comparisons.
- The noise matched in all 324.
- All 322 comparisons untied in both runs agreed on `predicted_parent_node_id`.
- One comparison disagreed on `true_location_rank`:
  - Trial: `s195_PN0061_f0.05`, σ = 0.1 mm, replicate 0, `nonlinear_one_sparse`.
  - Stage 2 rank: 33. Parent-truth rank: 35.
- Under §5 the study stopped. The failed verdict is kept in
  `02_gf1_anchor/gf1_summary.json` and the manifest (`status: gate_failed`).

## Diagnosis

- **The truth's fit collapsed to zero magnitude** (q̂ ≈ 3.6e-23, relative
  residual 1.0). It sits in a 153-member nonlinear tie block, `block_id` 25,
  from `rank_with_tie_blocks` with tolerance 1e-9.
- **The block is the same in both runs:** same membership size, same minimum
  (0.9999999997719927).
- **What moved:**
  - Three block members had a relative residual of exactly 1.0 under
    `exact_reduced` truth, and 0.9999999999999999 (1 ULP lower) under Parent
    truth.
  - Parent and `exact_reduced` truth differ at the 1e-17 m level (E3).
  - Raw floating-point order inside the block therefore moved the truth from
    position 33 to 35.
- **A position inside a tie block is not a property of the estimator.** The
  estimator's own rule declares the block's members indistinguishable. GF1 as
  written applied its hard rank test whenever the *winner's* tie set was a
  singleton, including when the *truth* sat in a tie block. That was a design
  error in §5, not a physics or code discrepancy.

## Change

GF1's hard criterion becomes the following, on every comparison untied in both
runs (winner tie set of size 1):

1. **Prediction.** `predicted_parent_node_id` agrees. Unchanged.
2. **Linear rank.** `true_location_rank` agrees, as before.
3. **Nonlinear rank.** The truth's tie-block rank interval — the lowest and
   highest rank occupied by the truth's `rank_with_tie_blocks` block — agrees.
   - When the truth's block is a singleton, this is exactly the original rank
     test.
   - The interval is computed from the stored per-candidate records of both
     runs. Nothing is re-run.
4. **Noise.** The noise SHA-256 agrees. Unchanged.

## Reported with the change

- Applied to the stored GF1 records, the revised criterion passes all 162
  nonlinear comparisons.
  - In 157 of them the truth is a singleton block in both runs.
- The original §5 verdict (fail, 1 of 322) is reported next to it.
- **The same ambiguity affects reported ranks elsewhere.** Nonlinear ranks and
  coverage at k inside large collapsed-fit tie blocks depend on raw
  floating-point order. That is true of the parent Stage 2 tables as declared,
  and of this follow-up's `representative_rank` and coverage at k. They are
  kept as declared for comparability, and flagged wherever reported.

## Unchanged

Everything else in the pre-declaration and Addendum 1. Any other gate failure
stops the study.
