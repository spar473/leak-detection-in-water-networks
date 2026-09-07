# Oracle support vs weak-column set: diagnostic

**Status: read-only diagnostic. No retained file, figure, locked-test partition, or estimator
output was modified. No new estimator runs were performed; every number below is read from
already-retained files (`order.npy`, `scores.npy`, `trials.csv.gz`,
`coverage_burden_curve.csv`, `weak_column_stability.csv`).**

## Headline verdict: FAIL — the two premises do not describe the same object

The "oracle support = 43.000, zero variance" figure and the "weak-column set" are real, but
they are **not comparable claims**, and they do not coincide:

1. There is no oracle-support-equals-43 *claim* anywhere in `RESULT_INDEX.md` or
   `docs/COMPLETE_DOCUMENTATION.md`. The number `43.000` exists only as one interior row
   (`k=43`) of a full `k = 1..44` sweep in
   `titahi_bay_gloaming_hill_n45_sensors12/analysis/coverage_burden_curve.csv`. At that row,
   `mean_set_size = 43.0` with zero variance for **every** estimator in the study
   (`lasso`, `nearest_signature`, `nnls_bvls`, `oracle_ml`, `ridge`), not only the oracle — see
   §3. This is a tautology of the `fixed_size_sets(order, k)` construction, not a discovery
   about the oracle.
2. The retained weak-column set (`WEAK_COLUMN_CONDITIONAL.md`,
   `scoring_confound/weak_column_stability.csv`) has **7** members —
   `{6, 8, 13, 16, 20, 22, 25}` out of 44 candidates, identical across all 23 usable states
   (`set_is_identical_across_states = True`). It does **not** have 43 members. No retained file
   defines a 43-member weak-column set.

Because the two objects have different cardinalities (43 vs. 7) by definition, they cannot be
identical, and the premise that they might coincide does not survive contact with the retained
files. There is a genuine, narrower point of contact (§4), but it is not the one the premise
describes.

## 1. Where oracle support is computed

- Estimator: `_score_oracle_ml` in
  [point_set_estimation.py:588-619](../../../scripts/research_pipeline/point_set_estimation.py#L588-L619).
  Score is `max_k(residual²_k) − residual²_j`, `residual = Y − magnitude · A_S[:, j]`, using the
  **true** leak magnitude and the **true** observation `Y` for that trial. This is a per-row,
  input-conditioned computation — see §4 for direct confirmation it is not a static fallback.
- "Support" (a candidate *set*, not just the point estimate) only exists via the set-construction
  rules in the same module: `fixed_size_sets`, `relative_threshold_sets`, `cumulative_mass_sets`
  (lines 787-826). The oracle score is explicitly **excluded** from
  `MASS_LIKE_METHODS` (line 85) with a documented reason (lines 611-613): oracle scores are a fit
  statistic, not a magnitude estimate, so `cumulative_mass_sets` is not meaningful for it.
  `fixed_size_sets` (top-k) has no such restriction and is what produced the "43" row.
- Retained output: `coverage_burden_curve.csv`, produced by
  `coverage_burden_curve()` in
  [analyse_point_vs_set_estimation.py:171](../../../scripts/benchmarks/analyse_point_vs_set_estimation.py#L171),
  which sweeps `fixed_size_sets` over `k = 1..n_candidates` (44) for every method and partition.

## 2. Where the weak-column set is defined

- `results/workstreams/point_vs_set_estimation_v1/scoring_confound/WEAK_COLUMN_CONDITIONAL.md`
  (design-matrix-collinearity construct, **not** the retracted single-linkage 0.98-cosine family):
  a candidate is weak-column when `‖a_j‖ < 0.1 · max_j ‖a_j‖`, evaluated per state.
- Retained per-state listing: `scoring_confound/weak_column_stability.csv`. Every one of the 23
  usable states lists exactly the same 7 indices: `6 8 13 16 20 22 25`. Summary row confirms
  `n_weak_columns=7.0`, `n_weak_min=7.0`, `n_weak_max=7.0`, `n_weak_in_every_state=7.0`,
  `set_is_identical_across_states=True`.

## 3. Per-test-case oracle support: extracted directly, not from a summary statistic

Extracted from `order.npy` (shape `(449250, 44)`, descending rank per row) and
`trials.csv.gz` (`row_index`, `method`, `partition`, `true_column`), filtered to
`method == "oracle_ml" & partition == "locked_test"` (42,840 rows):

- **Size**: `fixed_size_sets(order, k=43)` takes `order[:, :43]` for every row — by construction
  this is *always* exactly 43 members, for every row, for every method, at `k=43`. Verified this
  holds for `lasso`, `nearest_signature`, `nnls_bvls`, `ridge` too (all report
  `mean_set_size=43.0` at `k=43`, all three partitions) — confirming the zero-variance-in-size
  property is generic to the sweep construction, not specific to the oracle.
- **Coverage**: only `oracle_ml` reports `coverage = 1.0` exactly at `k=43` (others: 0.980–0.999).
  `43` out of 44 candidates means the top-43 set excludes exactly **one** candidate per row — the
  one the oracle's own scoring ranks worst (`score = 0`, i.e. `argmax` residual). Oracle coverage
  is 1.0 because, across all 42,840 locked-test rows, **the true node is never that one excluded
  candidate** (confirmed directly: `excluded == true_column` is `False` for all 42,840 rows).
- **Membership, not just count**: the single excluded candidate index takes exactly **two**
  distinct values across the whole locked-test partition:

  | Excluded candidate index | Locked-test rows | Share |
  |---|---|---|
  | 3  | 9,810  | 22.9% |
  | 22 | 33,030 | 77.1% |

  This is not constant (`is excluded constant across all rows` → `False`), so the oracle's
  per-case support is genuinely case-dependent, not a fixed 43-member set repeated verbatim.

## 4. Mechanism: is this conditioned on input, or a fallback?

Conditioned on input — confirmed, not assumed:

- The score formula (§1) is a direct function of the per-row observation `Y` and the per-row true
  magnitude; there is no branch that returns a constant/default vector.
- The excluded index (3 vs. 22) is not explained by any single logged categorical field: it
  varies **within** every `state_id` (both values occur in all 11 locked-test states present),
  within every `demand_period`, within both `is_model_mismatch` values, and within every
  `magnitude_fraction` (0.05/0.10/0.20 all split ~23%/77%). The split therefore tracks the
  continuous per-trial realisation (the specific hydraulic solve / observation vector), which is
  exactly what a genuinely input-conditioned oracle should do — a hard-coded fallback would not
  reproduce a state-independent, magnitude-independent, near-constant ~23/77 split unless the
  underlying continuous signal actually varies that way.
- **Zero variance in `mean_set_size` at a chosen `k` is expected and carries no information about
  conditioning.** `fixed_size_sets` forces `|S| = k` on every row by construction (it is
  `np.put_along_axis` over the top-`k` ranked indices), for any estimator, on any input,
  including pure noise. Reporting "support size has zero variance" at a fixed `k` is true by
  definition and is not evidence of degeneracy — the informative quantities are *which* indices
  are in the set (§3, genuinely varies) and *coverage* (§3, genuinely 1.0, and explained, not
  assumed).

One incidental, partial point of contact worth flagging so it isn't over-read: candidate **22**
(77% of the excluded-node rows) **is** a member of the 7-element weak-column set; candidate **3**
(23%) is **not**. This is a one-node overlap between a size-1 "worst residual" index and a
size-7 weak-column set — interesting as a footnote, but it is not, and cannot be inflated into,
an identity between a 43-member set and a 7-member set.

## 5. Downstream impact on `RESULT_INDEX.md` / `COMPLETE_DOCUMENTATION.md`

Searched both files for `oracle`, `43`, `ceiling`, and `support`. Findings:

- **No claim in either file cites "oracle support = 43" or attributes any structural/ceiling
  meaning to it.** The only "43"-adjacent strings in `RESULT_INDEX.md` are unrelated percentages
  (`43.2%`, `43.7%` — NNLS/LASSO accuracy figures, not support sizes).
- Both files already carry the correct, stronger caveat that pre-empts the premise this
  diagnostic was checking: `RESULT_INDEX.md` states explicitly *"This study reports **no
  closed-form ceiling**"* and *"No ceiling claim. Neither the uniform-guess bound nor the
  known-magnitude matched filter upper-bounds achievable accuracy on this data."* The oracle is
  documented throughout as "not deployable" and "not a ceiling," consistent with what §3–4 found.
- The `k=43` row is not plotted as a distinguishable point in any figure either:
  `figure_coverage_burden` in
  [create_point_vs_set_figures.py:189-244](../../../scripts/visual_reports/create_point_vs_set_figures.py#L189-L244)
  explicitly clips its set-size panel to `right.set_xlim(1, 20)`; the burden-axis panel plots the
  full curve but only annotates `k=1`. The synthesis-figure operating-point table
  (`OPERATING_KS = (1, 3, 5, 10)`,
  [create_point_vs_set_synthesis_figures.py:730](../../../scripts/visual_reports/create_point_vs_set_synthesis_figures.py#L730))
  never includes `k=43`.

**Conclusion: nothing in `RESULT_INDEX.md` or `COMPLETE_DOCUMENTATION.md` needs revision.** No
retained claim currently cites oracle support = 43, so there is no correction to make in those
documents. If a "43.000, zero variance" figure is circulating outside these retained files (e.g.
in conversation or a draft), it traces to the `k=43` row of `coverage_burden_curve.csv` read in
isolation from the rest of the sweep, and to a conflation of that row with the (differently
sized, differently constructed) weak-column set — not to a computation bug in the oracle
estimator itself, which is confirmed genuinely input-conditioned.
