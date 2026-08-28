# Phase 9 exact-sufficiency decision

## Technical summary

**Outcome A — stop at exact reduction.** The 179-node Exact representation preserves the canonical controlled Parent across hydraulics, sensitivity, ambiguity/rank, and every published localisation cut. Its measured forward cost is operationally manageable under criteria fixed before the supplemental benchmark. Phase 10 heuristic skeletonisation is not required for the stated research objective.

This conclusion is limited to the defined steady-state controlled experiment. It is not a universal physical-equivalence claim.

## Runtime evidence

Phase 8 measured 10,552.11 s for 9,072 canonical-parent nonlinear truth scenarios (1.1632 s per scenario). It also measured inverse-estimator evaluation for 281,232 observations per arm and estimator. Those inverse runtimes are matrix-size tasks (12 x 10 in every arm), so they are not evidence of hydraulic network speed-up.

Phase 9 added only a matched forward benchmark: base plus states 195 (minimum demand), 34 (median demand), and 114 (peak demand); one baseline and nine unique-candidate 10%-leak solves per state; three repetitions; `time.perf_counter`; deterministic arm-order rotation after one unmeasured warm-up per arm.

- Parent selected-suite median: 44.739 s.
- Exact selected-suite median: 0.589 s.
- Map selected-suite median: 0.242 s.
- Observed Parent / Exact speed-up: 75.95x.
- Observed Parent / Map speed-up: 184.84x.
- Exact all-five-estimator Phase 8 inverse total: 163.612 s.
- Exact 337-state x 11-solve planning projection: 54.2 s. This is a median-solve projection, not a measured full sweep.

The empirical ratios are observed speed-ups, not asymptotic complexity claims.

## Parent / Exact scientific closeout

| Metric | Parent/reference value | Exact value | Difference | Verdict |
|---|---:|---:|---:|---|
| hydraulics: max retained-node head difference (m) | 0 | 2.60209e-18 | 2.6e-18 | PASS |
| sensitivity: max A-entry difference (m per (m3/s)) | 0 | 1.08469e-13 | 1.08e-13 | PASS |
| ambiguity: max off-diagonal cosine change | 0 | 6.43929e-14 | 6.44e-14 | PASS |
| effective rank: deduplicated numerical rank | 9 | 9 | 0 | PASS |
| point localisation: max published metric difference | 0 | 0 | 0 | PASS |
| set/shortlist localisation: max published metric difference | 0 | 0 | 0 | PASS |
| magnitude estimation: max physical-unit metric difference (m3/s) | 0 | 1.59996e-15 | 1.6e-15 | PASS |
| magnitude estimation: max relative-error metric difference | 0 | 2.35056e-12 | 2.35e-12 | PASS |
| state robustness: max published metric difference | 0 | 0 | 0 | PASS |
| noise robustness: max published metric difference | 0 | 0 | 0 | PASS |
| secondary raw 10-record compatibility metrics | 0 | 0.0555556 | 0.0556 | STRUCTURAL DUPLICATE ONLY |

The retained sensitivity summary reports a maximum A-entry difference of 1.085e-13 m/(m3/s). This is the authoritative generated value and is tighter than the approximate value in the Phase 9 task brief.

## Ridge post-analysis

Ridge noisy Top-1 increases from 0.302 to 0.361 (+0.059). The change is candidate- and state-dependent: 4 unique locations improve, 5 deteriorate, and 0 are unchanged; 253 of 336 states improve, 83 deteriorate, and 0 tie.

| True location | Parent Top-1 | Map Top-1 | Map - Parent |
|---|---:|---:|---:|
| C2 / PN0048 | 0.405 | 0.957 | +0.552 |
| C8 / PN0019 | 0.436 | 0.895 | +0.459 |
| C6;C9 / PN0466 | 0.306 | 0.620 | +0.314 |
| C7 / PN0344 | 0.230 | 0.406 | +0.176 |
| C1 / PN0399 | 0.001 | 0.000 | -0.001 |
| C3 / PN0609 | 0.302 | 0.178 | -0.125 |
| C4 / PN0192 | 0.346 | 0.090 | -0.256 |
| C5 / PN0520 | 0.371 | 0.103 | -0.268 |
| C10 / PN0061 | 0.321 | 0.000 | -0.321 |

The full candidate/magnitude, state, Top-k, physical-distance, and coefficient-calibration cuts are in `ridge_post_analysis.csv`, `ridge_state_analysis.csv`, and `ridge_summary.json`. Safest interpretation: Ridge's aggregate Top-1 increases under the misspecified Map matrix, but the evidence does not establish a single causal mechanism. The result does not overturn Map's hydraulic, sensitivity, rank, or four-of-five-estimator fidelity failures.

## Decision matrix

| Criterion | Evidence | Exact result | Implication |
|---|---|---|---|
| Hydraulic fidelity | 336 controlled states | max retained-node difference 2.60e-18 m; PASS | preserved to numerical precision |
| Sensitivity fidelity | 337 states | max A-entry difference 1.085e-13; PASS | preserved to numerical precision |
| Localisation fidelity | 5 estimators; point, set, magnitude, state, noise | primary location-aware metrics match; magnitude deltas are numerical | no measured inverse-task information loss |
| Node reduction | 770 to 179 | 76.75% fewer nodes | substantial exact simplification already achieved |
| Edge reduction | 869 to 259 | 70.20% fewer hydraulic edges | substantial exact simplification already achieved |
| Runtime reduction | matched 40-solve suite, 3 repetitions | 75.95x Parent/Exact observed speed-up | meets the pre-fixed runtime rule |
| Remaining workflow cost | measured suite plus planning projection | Exact suite median 0.59 s; projected full 337x11 solve workload 54.2 s | operationally manageable |
| Additional heuristic complexity | methodological assessment | new approximation, objective, ordering, search, arm and validation burden | not justified without a blocked workflow |
| Scientific need | stated sparse-sensing localisation objective | smallest possible network is not required | Phase 10 adds no necessary project answer |

## Phase 8 package audit and Git treatment

The package contains 44 files totalling 257.91 MiB. Large reproducible arrays account for 249.82 MiB. Existing repository Git LFS rules cover the `.npy` arrays; small summaries, provenance, and figures remain suitable for ordinary Git. The completed checkpoint is a restart aid rather than a required final-number source. Nothing was deleted.

| Largest artefact | Size | Category | Recommendation |
|---|---:|---|---|
| `raw_estimator_scores.npy` | 160.92 MiB | large_reproducible_array | Git LFS (already configured); do not place the binary in ordinary Git |
| `raw_record_order.npy` | 40.23 MiB | large_reproducible_array | Git LFS (already configured); do not place the binary in ordinary Git |
| `unique_location_order.npy` | 36.21 MiB | large_reproducible_array | Git LFS (already configured); do not place the binary in ordinary Git |
| `noise_realizations.npy` | 12.46 MiB | large_reproducible_array | Git LFS (already configured); do not place the binary in ordinary Git |
| `state_level_metrics.csv` | 3.28 MiB | machine_readable_summary | commit in ordinary Git |
| `truth_observations_checkpoint.npz` | 1.33 MiB | restart_checkpoint | keep locally or in LFS; not essential to reproduce final reported numbers |
| `truth_observations.npz` | 1.33 MiB | nonlinear_truth_evidence | retain; ordinary Git is acceptable at current size, or LFS if policy changes |
| `solver_diagnostics.csv` | 0.46 MiB | machine_readable_summary | commit in ordinary Git |

## Recommendation and boundary

Use Exact as the recommended network representation for downstream controlled work, retain Parent as the canonical controlled hydraulic reference, and retain Map as the pragmatic non-equivalent baseline. The historical n45/s12 model remains the historical project baseline and is not represented as a child of the frozen Parent snapshot.

Do not begin heuristic reduction unless a new concrete workflow later breaches the fixed runtime criterion. No Phase 10 output was generated here.
