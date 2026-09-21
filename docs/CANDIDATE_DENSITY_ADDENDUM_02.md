# Candidate-Density Study — Pre-declaration Addendum 2

- **Date:** 2026-09-22
- **Amends:** `docs/CANDIDATE_DENSITY_PREDECLARATION.md` and
  `docs/CANDIDATE_DENSITY_ADDENDUM_01.md`. Neither is edited; this addendum is
  additive.
- **Location in repo:** `docs/CANDIDATE_DENSITY_ADDENDUM_02.md`. Its SHA-256
  is pinned in every manifest alongside the others.

## Trigger

The Addendum 1 pre-build check failed before any computation.

- The retained tensor's manifest records Python 3.12.12, numpy 2.0.0, and **no
  SciPy version**.
- The available `.venv` is Python 3.12.10, numpy 2.0.0, scipy 1.14.0.
- The retained tensor's build environment therefore cannot be reproduced from
  recorded provenance.

No tensor was built under Addendum 1. No inference, pilot, G1 or G2 result
exists at the time of writing.

Recorded at the same check: the `E2_matched_20260912` input hash for the
sensitivity tensor equals the retained `A_exact_reduced.npy` SHA-256
(`15559b81…fac9`).

## Changes

1. **Addendum 1's scoped `.venv` tensor build is withdrawn.** Every step,
   tensor build included, runs in the §2 system environment (Python 3.12.10,
   numpy 2.5.1, scipy 1.18.1), asserted as before.
2. **The P = 9 rung comes from this study's own run.** It is the 9-slice of
   this study's P = 178 run. All five pool sizes therefore share one tensor
   and one environment.
   - The §6 primary claim compares P = 178 against this 9-slice.
   - `E2_matched_20260912` is no longer a source of reported P = 9 numbers.
     It is a consistency reference only (G1 below).
3. **G0 is replaced by G0a and G0b.** Both are hard gates.
   - **G0a — determinism.** Two system-environment builds of the 178-column
     tensor must be bit-identical in every column for all 3 states:
     - the fresh build;
     - the tensor retained in `attempt_01_system_python_g0_fail/`.
   - **G0b — provenance consistency.** For each state and each of the 9 truth
     locations, compare the new column with the retained record column (C6
     for PN0466; C6 ≡ C9 already verified bit-identical).
     - Test: max |diff| / max |retained column| ≤ 1e-10.
     - At the time of writing, attempt 1's absolute max |diff| per state is
       known: 8.44e-15, 6.57e-14 and 2.60e-13. This threshold is declared with
       those values visible.
     - The gate's purpose is to confirm the difference is floating-point
       environment drift, not a code or configuration difference.
4. **G1 is redefined as anchor consistency.** Compare the 9-slice with
   `E2_matched_20260912`, trial by trial, for both estimators, over the pilot
   scope and later the full grid.
   - **Hard.** On trials with `tie_set_size == 1` in both, 100% identical
     `predicted_parent_node_id` and `true_location_rank`.
   - **Reported, not gated.** Trials tied in either run: their count and
     agreement rate, per estimator.
   - **Reported, not gated.** Objective differences: max and distribution,
     per estimator. The earlier 1e-9 objective threshold is withdrawn.
5. **G2 is unchanged**, and stays exact. It is the within-study test of
   slice-equals-direct.

## Unchanged

- **Every other section of the pre-declaration stands as written:** design,
  pool sizes, chains, canonical order, metrics, primary claim and margin,
  reporting rules.
- **Any gate failure stops the study.** Nothing further changes without a new
  dated addendum.

## Disposition

- **`attempt_01_system_python_g0_fail/` keeps its disposition**
  (`g0_fail_environment_drift`, under the original G0). Its tensor is used only
  as the G0a comparator, and in no analysis.
- **`prebuild_checks.json` is retained** as the record of the Addendum 1
  failure.
