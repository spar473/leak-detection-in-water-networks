# Candidate-Density Study — Pre-declaration

- **Status:** declared 2026-09-21, before any run. Commit this file alone before
  Stage 1; its commit hash and SHA-256 are pinned in every results manifest.
  Never edit in place — revisions are new dated addenda.
- **Base commit:** `afbf25c5` on `s2-research-final`.
- **Location in repo:** `docs/CANDIDATE_DENSITY_PREDECLARATION.md`.

## 1. Question and hypotheses

Does localisation performance depend on the size of the candidate search pool
at fixed network scale, with truth, sensors, noise and hydraulics held fixed?

- **H1 (direction declared):** accuracy against the fixed 9 truth locations
  decreases as the search pool grows.
- **H2:** the decrease tracks the size of the true node's separability set.

A null result on either is reported as a null result.

## 2. Fixed design

| Item | Value |
| --- | --- |
| Network | `exact_reduced` (179 nodes); truth and inversion both on it (E2 arrangement) |
| Sensors | 12: PN0019 PN0048 PN0082 PN0097 PN0332 PN0340 PN0466 PN0520 PN0626 PN0654 PN0666 PN0743 |
| Truth locations | 9 unique Parent locations, which enumerate the 1728-trial grid; the 10-record structure (PN0466 = {C6, C9}) is kept for record ↔ node mapping only — unchanged |
| States | 195, 34, 114 |
| Magnitudes | 0.05, 0.10, 0.20 (headline); 0.01 (exploratory, labelled as such everywhere) |
| Noise | σ = 0 plus 5 noisy levels × R = 3 → 16 conditions; draws and seeds identical to `E2_matched_20260912` |
| Estimators | `linear_nearest_signature`, `nonlinear_one_sparse` |
| Tolerances | operational `1e-6` / `1e-12`; verification `1e-8` / `1e-14` for gates only |
| Environment | system Python, numpy 2.5.1, scipy 1.18.1 — asserted; any other environment is a hard fail |
| Anchor | `results/representation/E2_matched_20260912/` (1728 trials × 2 estimators) |

## 3. Varied factor: search pool

- **Pool sizes P:** 9, 20, 45, 90, 178.
  - P = 9 is the original 9 locations.
  - P = 178 is every non-source node on `exact_reduced` (sensor nodes included,
    matching the n45 convention).
- **The pool is defined by unique node ID.** Every pool contains all 9 truth
  locations. The source PN0000 is never in any pool.
- **Canonical candidate order.** First the 9 truth locations, in
  `E2_CONFIG.candidate_ids` order (the order the retained anchor used). Then
  the 169 non-truth nodes, sorted by node ID. Every pool, at every P and in
  every chain, is an ordered subsequence of this order.

  Tie outcomes depend on candidate order: the nonlinear draw indexes the tied
  set, and the linear priority indexes pool position. This rule makes the
  P = 9 slice use exactly the retained order, and keeps the truth 9 at
  positions 0–8 in every pool.
- **Intermediate pools come from nested random chains.**
  - C = 50 chains, seed 20260921.
  - Each chain is a uniform random permutation of the 169 non-truth nodes.
  - Each chain adds its first 11, 36 and 81 nodes to the truth 9, giving P = 20, 45 and 90.
  - This means 9 ⊂ 20 ⊂ 45 ⊂ 90 ⊂ 178 holds within every chain.

## 4. Execution rule

- **Inference runs once, at P = 178.** For every trial it stores a record for
  every candidate: objective, fitted magnitude, acceptability status, and any
  field the winner-selection logic reads.
- **Every smaller pool is derived by slicing these records.** It is not re-run.
  The slice applies the verified selection rule, including any fallback when
  the winning fit fails the hydraulic re-solve gate.
- **Gate G0 — sensitivity tensor identity.** The new tensor is keyed by unique
  node ID (178 columns). The retained `A_exact_reduced.npy` is keyed by the 10
  candidate records. For states 195, 34 and 114:
  - the retained C6 and C9 columns must be bit-identical to each other;
  - each must be bit-identical to the single new PN0466 column;
  - each of the other 8 retained record columns must be bit-identical to its
    node's new column.

  Any mismatch stops the study.
- **Gate G1 — anchor reproduction.** Sliced to P = 9, the run must reproduce
  `E2_matched_20260912` trial-for-trial for both estimators:
  - identical `predicted_parent_node_id`, `true_location_rank` and `tie_set_size`;
  - |objective difference| ≤ 1e-9.
- **Gate G2 — slice equals direct search.** On the pilot, a direct search at
  P = 20 (chain 0) must equal the P = 20 slice of the P = 178 run, under the
  same criteria.
- **If either gate fails, stop.** No pool results are derived or reported.

## 5. Metrics

Metrics are macro-averaged over the 9 truth locations.

**Point**
- Top-1 accuracy, always shown next to chance, 1/P.
- Parent pipe-path distance error: median and p90 in metres (hops secondary).
- Magnitude relative error: mean, median and IQR over all trials (Decision 5 rule).

**Set**
- Top-k coverage and survey burden at k ∈ {1, 3, 5, 10}, reported only where k < P.
- Burden follows the canonical definition in `point_set_estimation.py`: total
  Parent pipe length with at least one endpoint in the set.
- Coverage-burden curve per pool size.
- Rankings use the full stored per-candidate score vector.

**Structural**
- True-node `separability_sets` size, per pool, state and magnitude.
- Single-linkage families at 0.98 are reported descriptively only. Chaining
  puts 149 of 178 nodes in one family, so they are not used as evidence.

**Diagnostic**
- Unacceptable-fit rate per pool size, counting only candidates inside the pool.
- The rate is stratified by low-demand candidates: the bottom quartile of
  state-114 base demand among the 178.
- These trials stay in all denominators.

## 6. Inference and claims

- **Primary (only) confirmatory claim:** top-1 at P = 178 minus top-1 at P = 9,
  per estimator, headline magnitudes.
  - Test with a paired case bootstrap.
  - Use the ±0.05 equivalence margin.
  - H1 is supported if the upper CI bound is below −0.05. The result is
    declared equivalent if the whole CI lies within ±0.05.
- **Intermediate pools:** mean and 5th–95th percentile across the 50 chains.
  These are descriptive.
- **H2:** descriptive only. Report the direction and a Spearman ρ between
  true-node separability-set size and top-1 across pool × location.
- Anything else found is post-hoc and is labelled as such.

## 7. Exclusions and reporting rules

- **Runtime:** runtime from this study is not citable. It is measured under
  24-way parallel execution. Per-candidate cost claims use the existing clean
  measurements.
- **Linear tie priority (known, not changed):**
  - `linear_nearest_signature` breaks ties with a priority permutation whose
    width equals the pool size. Its tie outcomes therefore depend on P, not
    only on the trial and the tied set.
  - In the retained anchor, `tie_set_size` is only ever 1 or all candidates.
    All-tied trials are uninformative and resolve at the chance level for
    their P.
  - This is reported as-is, not corrected. Top-1 is always shown next to 1/P
    (§5). The tied-trial count per estimator and P is reported alongside the
    primary claim.
- **Failed solves:** no trial is excluded. Failed solves stay in denominators.
- **Candidate universes:** kept visibly separate in any cross-study figure,
  alongside the 44-candidate n45 lineage.
- **Retained artifacts:** the existing `A_exact_reduced.npy` and `E2_matched`
  are read-only inputs.
