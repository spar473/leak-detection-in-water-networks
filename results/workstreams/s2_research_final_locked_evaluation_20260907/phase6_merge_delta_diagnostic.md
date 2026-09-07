# `phase6_merge` vs. original `phase6` delta diagnostic: the "185 fields" claim is not reproducible from retained evidence

Read-only diagnostic, written as part of the 2026-09-07 post-merge blindspot
pass on `s2-research-final`. Nothing under `results/workstreams/point_estimation_model_validation_v1/`
or `results/workstreams/s2_research_final_locked_evaluation_20260907/` was
modified while producing this note; no estimator was rerun.

## 1. The claim

`docs/RESEARCH_LOG.md`'s "2026-09-07 — S2 final integration and locked Phase 6
evaluation" entry states:

> "The rerun summary differs from the earlier Phase 6 output in 185 selected
> summary fields (largest absolute delta 0.238484848484848). These deltas are
> retained for follow-up review and were not incorporated into existing
> headline claims, result indices, or correction records."

## 2. What is actually retained

A repository-wide search for the literal value `0.238484848484848` finds it
**only** in the two `docs/RESEARCH_LOG.md` prose passages that state the
claim — not in any CSV, JSON, or script under either workstream's directory.
No comparison script, notebook, or delta table backing this specific number
is retained anywhere in the tree. `phase_reproduction_check.csv` (the one
retained reproduction-check artifact, `tables/phase6_merge/phase_reproduction_check.csv`)
compares only 3 rows (`LL0 vs Phase 2B`, `oracle_ml` and `nearest_signature`,
and `NN0 vs Phase 3`) and its largest recorded discrepancy
(`raw_exact_difference_in_tiebreak_sds`) is expressed in tie-break standard
deviations, not as an absolute accuracy delta — it does not contain
`0.238484848484848` or a count of 185 anything.

## 3. Independent reproduction attempts

The two candidate table sets are `results/workstreams/point_estimation_model_validation_v1/titahi_bay_gloaming_hill_n45_sensors12/tables/phase6/`
(the original run) and `results/workstreams/s2_research_final_locked_evaluation_20260907/titahi_bay_gloaming_hill_n45_sensors12/tables/phase6_merge/`
(the post-merge rerun), which share identical filenames and schemas. Four
different, individually reasonable comparison methodologies were tried,
joining on `(cell_id, method[, state/magnitude_fraction/candidate_tier])` and
counting numeric fields that differ by more than `1e-9`:

| Method | Tables compared | Fields differing | Max abs delta | Max-delta field |
|---|---|---:|---:|---|
| All numeric columns | all 4 breakdown tables (`cell_method_summary`, `..._by_candidate_tier`, `..._by_magnitude`, `..._by_state`) | 9,032 | 253.06 | `cell_method_by_state.csv`, `NLN`/`nnls_bvls`/`magnitude_relative_error_max` |
| Accuracy/recall/rate columns only | all 4 breakdown tables | 5,612 | 0.256 | `cell_method_by_state.csv`, `LL0`/`nearest_signature`/`structural_conditioned_accuracy` |
| All numeric columns | `cell_method_summary.csv` only | 318 | 1.10 | `NL0`/`nnls_bvls`/`magnitude_relative_error_max` |
| Accuracy/recall/rate columns only | `cell_method_summary.csv` only | 209 | 0.043 | `LL0`/`nnls_bvls`/`structural_conditioned_accuracy` |

None reproduces "185 fields, max delta 0.238484848484848" exactly. The
closest field count (209, accuracy/recall/rate columns restricted to the
25-row summary table) is within the right order of magnitude but not exact,
and its max delta (0.043) is roughly 5.5x smaller than the recorded 0.2385.
No tested methodology's max delta lands near 0.2385 while also producing a
field count near 185 — the two constraints don't converge on one consistent
methodology from what's retained.

## 4. Conclusion

**Cause attribution is not achievable from retained evidence.** The 185/0.2385
figures are internally consistent with each other as a report of *something*
real (both the original and rerun tables genuinely do differ in hundreds of
fields, for the reasons the surrounding RESEARCH_LOG prose already gives —
different tie-break re-keying, `locked_test_01` inclusion, 25- vs
23-state population, and independent code paths, per the parallel discussion
in `docs/Point-Estimation Model Validation.md` §113-116 — see
[[point-vs-set-solver-routes]]-adjacent reasoning) — but the exact selection
of "185 selected summary fields" and its precise max-delta value cannot be
independently reproduced from any script or artifact currently in the
repository. Whoever computed it did not retain the comparison.

This is a smaller-magnitude instance of the same pattern as this pass's other
findings: a precise-looking number recorded in prose without a retained,
rerunnable artifact behind it. It differs from the NETWORK_REDESIGN test-pass
counts in that here there is no evidence the recorded number is *wrong* —
only that it cannot currently be *checked*.

## Recommendation

Not resolved by this pass; recommended next step is for whoever ran the
original comparison (or a fresh rerun following the same intent) to retain
the actual comparison script and its output table under
`results/workstreams/s2_research_final_locked_evaluation_20260907/analysis/`,
so the 185/0.2385 figures — or their corrected replacements — have a
checkable source. Until then, `docs/RESEARCH_LOG.md` should be read as
correctly stating that a delta exists and was not incorporated into headline
claims, but not as a number a reader can currently verify.
