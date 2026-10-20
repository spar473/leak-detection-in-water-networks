# Stage 0 — Read-only inventory: Network Representation Study

**Status:** read-only. No solver run wrote a result; no locked partition was rerun; nothing
inside an existing evidence package was touched. The only file this stage creates is this one.

**Inspected at:** working tree of `s2-research-final` @ `55987b46b5157da1d67f124aaa44ffb639ad0435`
(clean; the single `git status` warning is a permissions artefact on `.pytest-tmp-phase9-closeout/`,
not a modified file).

**Reference:** `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md` (1953 lines).

---

## 1. Branch state

| Branch | Head | Relation to `s2-research-network` |
|---|---|---|
| `s2-research-network` | `1c665a9` *Update NETWORK_REDESIGN_COMPLETE_RESEARCH.md* (2026-08-28) | — (local == `origin/`) |
| `s2-research-final` | `55987b4` *Updated results with a variety of noise* (2026-09-09) | **12 ahead, 0 behind** |

`git merge-base s2-research-final s2-research-network` returns `1c665a9` exactly, so
`s2-research-network` is a strict ancestor of `s2-research-final`. Nothing on the network branch
is missing from the final branch.

**The two "pending" branches named in the brief are both already merged into `s2-research-final`:**

- *Revised network generation* — the network-redesign workstream, merged at `2774f08`
  ("Merge network exact-reduction workstream with preserved evidence"). The only post-merge change
  to `scripts/generate_realistic_map_network.py` is a 5-line portability fix (hardcoded
  `/private/tmp` matplotlib cache → `tempfile.gettempdir()`). No scientific behaviour changed.
- *Linear/nonlinear model modifications* — the point-estimation workstream (`origin/s2-research`,
  5 commits), merged at `c3c1ddf`. This is what brings in
  `scripts/research_pipeline/nonlinear_estimation.py`, `model_validation.py`,
  `experiment_matrix.py`, `estimator_validation.py` and their tests.

On top of both merges, `s2-research-final` adds the packed-network nonlinear comparison
(`cbe9635`, `09b4e54`, `55987b4`), which is the closest existing thing to experiment E3.

> **Recommendation: run new work on `s2-research-final` @ `55987b4`,** branching a new
> `s2-research-representation` from it. It is the only ref that carries the canonical Parent,
> the exact reduction, the Phase-8 localisation evidence **and** the nonlinear one-sparse
> estimator simultaneously. Working from `s2-research-network` would mean re-merging the
> nonlinear estimator that invariant 6 requires.

**Test baseline on this commit** (network-design subset):
`tests/test_exact_network_reduction.py`, `test_localisation_validation.py`,
`test_sensitivity_preservation.py`, `test_canonical_parent_network.py`,
`test_controlled_map_reduced_arm.py`, `test_nonlinear_estimation.py`
→ **180 passed, 2 errors in 5.77 s**. Both errors are `PermissionError` on the sandbox's
`%TEMP%/pytest-of-User` directory (the `tmp_path` fixture), not code failures. Separately, the
repo-wide suite has a known pre-existing failure baseline carried over from `s2-research`.

---

## 2. Representations

All three load through one entry point — `network_design.build_localisation_validation.load_context()`
— which re-verifies the SHA-256 manifest of every upstream package before returning.
**Verified: loads cleanly in 6.2 s.**

| | `parent` | `exact_reduced` | `map_reduced` |
|---|---:|---:|---:|
| Hydraulic nodes | 770 | 179 | 45 |
| Hydraulic edges | 869 | 259 | 61 |
| Reduction vs Parent | — | 76.7532% / 70.1956% | pragmatic, non-equivalence-preserving |
| Candidate records / distinct locations | 10 / 9 | 10 / 9 | 10 / 9 |
| Sensors | 12 | 12 | 12 |
| Dataset dir | `data/network_design/titahi_bay_gloaming_hill/parent/` | `.../exact_reduced/` | `.../map_reduced/` |

### Sensors — invariant 5 holds

Resolved to Parent IDs through each arm's crosswalk:

```
PN0019 PN0048 PN0082 PN0097 PN0332 PN0340 PN0466 PN0520 PN0626 PN0654 PN0666 PN0743
```

**Verified identical across all three arms** (`exact` set == `map` set == Parent set; symmetric
difference empty). Sources: `exact_reduced/sensor_nodes.csv` (carries `parent_node_id` directly),
`map_reduced/sensor_nodes.csv` (bare indices `2,4,8,9,19,20,26,28,35,36,37,43`, resolved via
`map_reduced_node_parent_crosswalk.csv`), `parent_experiment/parent_experiment_definition.json`.

### Candidates — also identical

10 records over 9 distinct Parent nodes, identical in all three arms:

```
C1→PN0399  C2→PN0048  C3→PN0609  C4→PN0192  C5→PN0520
C6→PN0466  C7→PN0344  C8→PN0019  C9→PN0466  C10→PN0061
```

`C6` and `C9` share `PN0466` — that is the whole of the 10-vs-9 gap, and it is the declared
duplicate class in the Phase-8 preregistration.

### Protected nodes — invariant 4 holds by construction

`exact_reduction_eligibility.csv` marks **45 protected** Parent nodes, with reasons
`source_boundary` (1), `comparison_anchor` (45), `nonzero_experimental_demand` (44),
`sensor` (12), `leak_candidate` (9).

**Verified structural fact that matters for the whole study:**

```
45 protected  ==  map_reduced's 45 retained nodes  ⊂  exact_reduced's 179  ⊂  parent's 770
```

The 45 protected nodes and `map_reduced`'s retained node set are **exactly equal**, and both nest
inside `exact_reduced`. Every sensor, every candidate and the source survive in every arm with
their Parent identity intact. Invariant 4 is satisfied by construction and is cheap to re-assert.

Only **44 of 770** Parent nodes carry any experimental demand; the other 726 carry exactly 0.0.
That zero-demand mass is what makes the exact reduction as aggressive as it is.

---

## 3. Parent→reduced mapping

An explicit mapping exists for **both** reduced representations, but they are **different objects**
and the difference is load-bearing for E4.

| | `exact_reduced` | `map_reduced` |
|---|---|---|
| File | `exact_reduced_node_parent_crosswalk.csv` | `map_reduced_node_parent_crosswalk.csv` |
| Columns | `exact_reduced_node_index, parent_node_id, parent_node_index, provenance_mode` | `map_reduced_node_index, map_reduced_node_id, parent_node_id, parent_node_index, coordinate_key, latitude, longitude, is_source_boundary, source_asset_id, provenance_mode` |
| Rows | 179 | 45 |
| `provenance_mode` | `retained_parent_node_identity_unchanged` (all 179) | `carried_through_reduction_as_node_attribute` (all 45) |
| Cardinality | **1:1**, 179 distinct Parent nodes | **1:1**, 45 distinct Parent nodes |

**Answer to "how many parent nodes does each `map_reduced` node represent?" — one.**

This is the finding that most changes Stage 1. `map_reduced` is **not** a clustering or partition
of the 770 Parent nodes. It is a *representative* skeleton: 45 Parent nodes are retained verbatim
and the remaining 725 are **not assigned to any reduced node at all**. There is no cluster
structure in the retained files.

What *is* retained is an edge-level path aggregation:
`map_reduced_edge_parent_paths.csv` gives, for each of the 61 reduced pipes, the full Parent node
and pipe path it aggregates (`parent_path_node_ids`, `parent_path_pipe_ids`,
`aggregated_length_m`, plus a `parent_path_length_check_m` reconciliation). Those paths cover
**282 of 869** Parent pipes; the rest are not represented at all. `hydraulic_comparison_summary.json`
names that dropped-parallel-route coverage as the dominant mechanism behind the Map head
distortion.

For `exact_reduced` the corresponding object is richer: `exact_reduced_edge_provenance.json` holds
a recursive series/parallel provenance tree per reduced edge, and `removed_parent_pipes.csv` +
`exact_reduction_operations.json` account for every removed node and pipe (verified:
`no_parent_node_lost: true`, `no_parent_pipe_lost: true`).

---

## 4. Reduction log and checkpoints

**Retained:** yes. `exact_reduced/exact_reduction_operations.json` holds all **610** operations,
each with `operation`, `removed_parent_node_id`, `retained_neighbour_parent_node_id`,
`removed_parent_pipe_ids`, `interior_parent_node_ids`, `r_removed`, a prose `reason` (the proof
sketch for that identity), and `sequence`. **Verified: `sequence` is contiguous 1..610.**

Counts: `prune_dead_end` 230, `contract_series` 361, `merge_parallel` 19.

**Stage labels: no — and the brief's staircase does not match the execution order.**

The operations are *not* grouped into three labelled stages. Run-length encoding the type along
`sequence` gives:

```
prune×209, series×4, parallel×1, prune×3, series×11, parallel×1, prune×1, series×27,
parallel×1, series×20, parallel×1, prune×2, ... , series×12, parallel×1, series×73
```

209 prunes run first, then prunes/series/parallel **interleave** for the remaining 401 operations.
This is forced, not incidental: `ExactReducer.run()` is a greedy fixed-point loop
(`scripts/network_design/exact_reduction.py:684`) ordered *self-loop → dead-end → parallel →
series*, and 21 of the 230 dead ends only *become* dead ends after a series contraction exposes
them. A literal "all prunes, then all series, then all parallel" ordering is therefore not
available — those 21 prunes are illegal before their enabling contractions.

> **This contradicts the E5 definition in the brief** ("checkpoints 770 → prunes → series →
> parallel → 179"). It is fixable, and the fix is better: define checkpoints as **prefixes of the
> operation sequence**, which are exactly replayable and need no re-derivation. See §11.

**Can checkpoints be rebuilt without re-running the reduction? Yes — and re-running is free anyway.**

Verified in memory by stepping the reducer's own greedy loop:

| Prefix `k` | Nodes | Edges | Operations applied | Build time |
|---:|---:|---:|---|---:|
| 0 | 770 | 869 | — | 0.00 s |
| 209 | 561 | 660 | prune 209 | 0.02 s |
| 400 | 383 | 469 | prune 225, series 162, parallel 13 | 0.07 s |
| 610 | 179 | 259 | prune 230, series 361, parallel 19 | 0.10 s |

**Full 770→179 reduction runs in 0.11 s.** Building the staircase costs nothing; the cost of E5 is
entirely in the forward solves and the localisation grid at each rung.

`ExactReducer.run(max_operations=k)` cannot be used directly as a checkpoint API — its
`for…else` guard raises `RuntimeError` if the fixed point is not reached within `k`. A ~10-line
`run_to_checkpoint(k)` helper (or the loop-stepping shown above) is all that is needed.

**Parallel-edge risk at checkpoints — audited and negligible.** Only **19 of 611** prefixes leave a
parallel pair in the graph, always at multiplicity exactly 2 (the pair created by the preceding
series contraction, merged on the very next step). Choosing checkpoints off those 19 indices gives
simple graphs throughout, so no multigraph handling is needed in the solver path.

---

## 5. Existing results

### 5a. Parent→179 accuracy grid — Phase 8

`data/network_design/titahi_bay_gloaming_hill/localisation_validation/`
Protocol frozen in `PREREGISTRATION.json` (written before results); outcomes in
`validation_summary.json`.

| | |
|---|---|
| Truth | canonical Parent nonlinear `HydraulicSolver` solves; observation = leak-state sensor heads − no-leak sensor heads |
| Inverse arms | `parent`, `exact_reduced`, `map_reduced` — **same observation and same noise vector across arms** |
| States | 336 controlled demand states (+ a `base` reference state, gates/reporting only) |
| Leak locations | 9 distinct (10 raw records), single leak only |
| Magnitudes | 0.05, 0.10, 0.20 as a fraction of state total consumption |
| Noise | `no_noise` (σ=0, 1 rep) and `sensor_noise_0p1mm` (σ=1e-4 m, 30 reps) |
| Estimators | `nearest_signature`, `ridge`, `lasso`, `nnls_bvls`, `oracle_ml` — **all five are linear-in-A** |
| Seeds | study 20260814, tiebreak 20260815 |
| Scale | 9072 scenarios × 31 realisations = **281,232 trials per estimator per arm** |

Metric tables: `point_metrics.csv` (90), `set_metrics.csv` (180), `candidate_level_metrics.csv` (810),
`noise_level_metrics.csv` (30), `state_level_metrics.csv` (10,080), `solver_diagnostics.csv` (5040),
`runtime_summary.csv` (16), plus raw `truth_observations.npz`, `noise_realizations.npy`,
`raw_estimator_scores.npy`.

**Headline already established:** `parent_exact_top1_gap_noisy` is **exactly 0.0 for all five
estimators**, and `parent_exact_full_equivalence` passes for all five. E3-vs-Parent is already
answered for the linear family.

### 5b. `map_reduced` results — Phases 6 and 8

- **Phase 6 (hydraulic):** `hydraulic_comparison/hydraulic_comparison_summary.json` +
  `parent_vs_map_reduced_state_errors.csv`, `parent_vs_map_reduced_anchor_errors.csv`.
  Max anchor head error `0.3819234696722226 m`, median `0.0692 m`, RMSE `0.1261 m`,
  worst state 114 (18:00). All 336 Map states converged, max residual 1.69e-16.
- **Phase 7 (sensitivity):** `sensitivity_validation/` — `A_map_reduced.npy` is `(337, 12, 10)`,
  same shape as Parent and Exact. Deduplicated rank 8/9 vs 9/9.
- **Phase 8 (localisation):** the `map_reduced` arm of the same grid as 5a.
  Noisy Top-1 (nearest signature): Parent/Exact 0.598, Map 0.436.

### 5c. Could parent→`map_reduced` be reused on the same grid as parent→179?

**Yes — it already is.** All three arms were evaluated inside a single Phase-8 run against the
same Parent truth observations and the same noise draws. The grid, the metrics, the seeds, the
tie policy and the candidate-equivalence rule are shared by construction. Nothing needs re-running
to put E3 and E4 on a common footing **for the linear family**.

The gap is only the estimator set: Phase 8 has no nonlinear one-sparse arm (see §10).

### 5d. Nonlinear comparison — `results/final/nonlinear_vs_linear_packed_network/`

The closest existing thing to E3 with the invariant-6 estimator pair.
`RUN_METADATA.json` @ commit `6a6fde3`, runtime 9480.5 s.

- Truth: retained Parent nonlinear observations (770/869).
- Inversion: `nonlinear_one_sparse` on `exact_reduced` (179/259), vs
  `linear_nearest_signature` — **exactly the invariant-6 estimator pair**.
- States 195 (min), 34 (median), 114 (peak demand); magnitudes 0.05/0.10/0.20;
  all 9 locations; 1 clean observation + 3 replicates at each of 5 noise levels.
- Noise: 0.1 mm is the retained Phase-8 draw; **0.05, 0.2, 0.5, 1.0 mm are new exploratory draws
  generated only for this package** and are outside the frozen comparability set.
- 1296 trials per method; `tables/case_results.csv` is case-level and auditable.

| Condition | Linear exact acc. | Nonlinear exact acc. |
|---|---:|---:|
| No sensor noise | **1.000** | **1.000** |
| 0.05 mm | 0.679 | 0.687 |
| 0.1 mm | 0.630 | 0.626 |
| 0.2 mm | 0.514 | 0.490 |
| 0.5 mm | 0.387 | 0.387 |
| 1 mm | 0.350 | 0.354 |

The noiseless row is already the E2/E3 exactness assertion the brief asks Stage 2 to gate on,
for the parent→179 route.

---

## 6. Leak locations — how the 9 were chosen

**Mechanism:** `scripts/generate_realistic_map_network.py:1512` `generate_leak_tables()`.
A seeded weighted draw **without replacement over pipes** — `rng.choice(n_pipes, size=10,
replace=False, p=leak_propensity/Σ)` — run on the 45-node `map_reduced` arm's 61 pipes with
seed **20260606**. Each candidate's node is the drawn pipe's `to_node`. Because pipes are drawn
rather than nodes, two draws can land on the same node: `C6` (P41) and `C9` (P4) both terminate at
`N26` = `PN0466`. That is the entire origin of "10 records, 9 locations".

**Direction of derivation — worth stating plainly:** the candidates were generated *on the reduced
arm* and then **lifted to the Parent** via the `parent_node_id` carried as a node attribute
through the reduction. They were not selected on the Parent and pushed down.

**Documented at:**
- `parent_experiment/parent_experiment_definition.json` — `mapping_method`, `protection_rule`,
  `leak_candidate_parent_node_ids`, `leak_candidate_ids_by_parent_node_id`. Explicitly:
  *"No nearest-coordinate matching was used."*
- `map_reduced/metadata.json` — `experimental_configuration` (seed, `leak_candidate_count: 10`,
  rate bounds min 0.002 / median 0.018 / max 0.08 L/s) and `experimental_stage`.
- `map_reduced/leak_candidates.csv`, `exact_reduced/leak_candidate_records.csv`.
- `localisation_validation/PREREGISTRATION.json` — `candidate_equivalence` block fixing
  `primary_key: parent_node_id` and the `PN0466: [C6, C9]` duplicate class.

---

## 7. Metrics

| # | Metric | Status | Where / what is missing |
|---|---|---|---|
| 1 | **Exact-parent accuracy** | **exists** | `location_equivalence_top1` (macro over 9 unique Parent locations) and `raw_exact_record_top1` (over 10 records) in `point_metrics.csv`, `candidate_level_metrics.csv`, `state_level_metrics.csv`, `noise_level_metrics.csv`. Also `exact_location_correct` in the packed-network `case_results.csv`. |
| 2 | **Correct-cluster accuracy** | **not applicable as framed; needs a definition before it can be built** | There are no clusters. Both crosswalks are 1:1 (§3) and all 9 candidates are protected nodes retained verbatim in every arm, so a prediction can never be "a reduced node covering several Parent nodes". The nearest existing surrogate is `within_1_hop_correct` (packed-network) / the hop-distance columns. **Decision needed in Stage 1** — see §11. |
| 3 | **Graph distance on Parent** | **exists, both units** | Metres: `mean/median/p90/maximum_parent_distance_m`. Hops: `median_parent_hop`, `p90_parent_hop`, and `graph_distance_hops` in the packed-network table. Computed by `localisation_validation.location_distance_matrices()` on the canonical Parent graph (770 nodes / 869 edges, verified loaded). Preregistered: primary = shortest Parent pipe-path length in metres, secondary = hop count. |
| 4 | **Top-k** | **exists** | `k ∈ {1, 3, 5}` (`localisation_validation.TOP_K`): `location_top3_recall`, `location_top5_recall`, `raw_record_top3/top5_recall`, and `set_metrics.csv` with `truth_location_recall_macro`, `shortlist_size`, `mean_survey_burden_m`, `support_recall/precision`. |
| 5 | **Leak-magnitude error** | **partial — needs building for nearest-signature in the Phase-8 package** | `median_magnitude_absolute_error_m3s`, `median_magnitude_relative_error`, `median_truth_location_coefficient_m3s` exist for `ridge`, `lasso`, `nnls_bvls`. **Verified empty for `nearest_signature` and `oracle_ml`** in `candidate_level_metrics.csv` — the preregistration sets `"magnitude_estimate": null` for both. *But* the packed-network runner already emits `estimated_magnitude_m3s` / `absolute_magnitude_error_m3s` / `relative_magnitude_error` for `linear_nearest_signature`, so the profiled amplitude is recoverable; it needs lifting into the study's metric path, not inventing. |
| 6 | **Runtime per trial** | **partial — needs building at trial granularity** | Phase 8 `runtime_summary.csv` is aggregated per (stage, arm, estimator): totals and `mean_s_per_scenario` only, no per-trial column. The packed-network `case_results.csv` **does** carry per-trial `runtime_seconds` and `n_hydraulic_evaluations`. Adopt that column set for new runs. |

**Reference runtimes already measured** (Phase 8 `runtime_summary.csv`, per scenario):
Parent truth generation 1.163 s; inverse — `nearest_signature` 2.96e-7 s, `ridge` 2.26e-7 s,
`oracle_ml` 8.69e-7 s, `nnls_bvls` 1.43e-4 s, `lasso` 4.38e-4 s. The linear estimators are free;
all cost is in forward solves.

---

## 8. Toy network

**A hydraulic toy exists; an E1 harness does not.**

- `tests/pilot_fixtures.py:74` `toy_water_network()` — a real `core.network.WaterNetwork`:
  5-node ring, node 0 as fixed source/reference, demands `[−0.016, 0.004, 0.003, 0.005, 0.004]`
  m³/s, roughness 130, diameter 250 mm, lengths 800–1100 m. Connected with a cycle, so the head
  solve is non-degenerate. It is solver-compatible today.
- `tests/pilot_fixtures.py:28` `TOY_SENSITIVITY_MATRIX` — a 6×6 hand-checked matrix with known
  degeneracies (identical columns 1/2, amplitude-scaled 4/5, duplicate sensor rows 1/4). Useful as
  an E1 sanity oracle but **not** a hydraulic network.
- `tests/test_nonlinear_estimation.py:30` `ToyProbe` — an *analytic* probe
  `response_i(q) = C[i,j]·q^0.54`. It exercises the nonlinear estimator's tie contract, inner fit
  and exhaustive sweep against analytically known answers, but it is not a hydraulic solve.

**Missing for E1:** candidate and sensor sets on the ring, a finite-leak `A` built the same way the
study builds it, and the glue joining `toy_water_network()` to the estimators. The probe interface
is already generic — `research_pipeline.model_validation.HydraulicProbe` (`:148`) takes any
`solver`/`demands`/`sensor_nodes` and exposes the `full_heads(node, magnitude)` contract that
`exhaustive_nonlinear_estimate` consumes. So E1 is glue, not new machinery.

---

## 9. Head-field span

### The quantity behind "0.3819 m = 61× span"

**Parent head-field span = `0.006242751809745527 m`.**

Definition, traced to source: `build_exact_reduced.py:1185` / `:1297`
`head_scale = float(np.max(np.abs(parent_solution["heads"])))`, where `parent_solution["heads"]`
is the **full 336 controlled demand states × 770 Parent nodes** head array. Heads are measured as
**head loss relative to the source datum**: `PN0000` is pinned to `0.0` by convention
(`parent_hydraulic_validation.json` → `head_field.reference`), and every other node is ≥ 0. So the
"span" is `max − min` over the whole controlled field, with `min = 0.0` at the source.

The ratio: `0.3819234696722226 / 0.006242751809745527 = 61.1787…`, recorded as
`max_error_as_fraction_of_parent_head_range: 61.17870473018067` in
`hydraulic_comparison/hydraulic_comparison_summary.json`. The same file records
`head_field_scale.map_reduced_max_abs_head_m = 0.38816622148196817` and
`map_reduced_over_parent = 62.1787…`.

**Verified independently from retained files:** `parent_hydraulic/parent_anchor_heads.csv`
(336 states × 45 anchors) has max `0.0062427518097455271`, attained at **state 114, node PN0048** —
reproducing `head_scale` to the last digit. The whole-field max and the anchor max coincide because
the argmax happens to sit on an anchor.

**Two cautions to carry into Stage 1.** First, the ratio compares a *worst-case pointwise error*
against a *global field maximum*; it is a legitimate scale statement but it is not "the Map is 61×
wrong" — the median Map anchor error is `0.0692 m`, about 11× the span. Second, the retained
artefacts only hold the 45-anchor head table per state plus a single all-770-node table for state 0;
the full 336×770 field is regenerated, not stored. Anything quoting the span from files alone is
quoting the anchor subset.

### Parent network-wide head range at baseline

"Baseline" is ambiguous in this repo and the two readings differ by ~2×.
`parent_hydraulic_validation.json` flags this explicitly (`first_state_note`).

| Reading | Value |
|---|---|
| **State 0 (hour 0), all 770 nodes** — `parent_first_state_node_heads.csv`, **verified** | min `0.0` (PN0000), max `4.6328141260117074e-4 m`, **range `4.6328141260117074e-4 m`** |
| Source flow at state 0 | `3.56127e-4 m³/s` |
| `base` reference demand profile (the `parent_experiment` base, index 0 of the 337-state sensitivity tensor) | total consumption `7.21273e-4 m³/s` — roughly 2× state 0, so its head range is larger; **not retained as an all-node table** |
| Whole controlled field, 336 states × 770 nodes | `0.0 … 6.242751809745527e-3 m` |

For reporting, state 0 is the defensible "baseline" (it is what `parent_first_state_node_heads.csv`
holds), and the two must not be conflated with the `base` profile.

---

## 10. Nonlinear inversion

**Available for 179→179? The estimator is; the 179→179 configuration specifically is not yet run.**

`scripts/research_pipeline/nonlinear_estimation.py::exhaustive_nonlinear_estimate` is the
one-sparse estimator. For every candidate *j* it solves
`q̂_j = argmin_{q≥0} ‖y_obs − f_NL(q e_j)‖²` with `f_NL` a full nonlinear hydraulic solve, then
ranks by final nonlinear objective. It is exhaustive (no shortlist), uses the linear model only as
a per-candidate starting value (`A_S=None` runs without it entirely), and groups candidates into
tie blocks at a measured `NONLINEAR_TIE_TOLERANCE = 1e-9` before any selection, with a seeded
uniform draw inside the winning block.

It is network-agnostic: it needs only a probe exposing `full_heads(node, magnitude)`,
`sensor_nodes`, `demands` and `solver`. `ExactPackedProbe`
(`run_final_packed_network_comparison.py:187`) is exactly that probe **built on the 179-node
`exact_reduced` arm**, with a convergence guard (`residual < solver.tolerance`, else re-presolve and
re-solve) that already satisfies invariant 7.

**What exists is parent-truth → 179-inversion (E3), not 179-truth → 179-inversion (E2).** E2 needs
the truth generated *on* `exact_reduced`. That is a small change to the runner — swap the truth
probe's arm — and since the exact reduction preserves retained-node heads to `2.60e-18 m` and
sensitivity entries to `1.08e-13`, E2 and E3 truth should agree to numerical noise. E3 ≈ E2 is
therefore near-tautological given the exactness proof, which is consistent with the brief's
expected outcome but worth saying out loud before Stage 3 treats it as a discovery.

### Runtime per trial — measured

From `results/final/nonlinear_vs_linear_packed_network/tables/case_results.csv`,
1296 nonlinear trials on the 179-node arm:

| | `nonlinear_one_sparse` (179 nodes) | `linear_nearest_signature` |
|---|---:|---:|
| median | **6.333 s** | 0.000 s |
| mean | **7.315 s** | 0.000 s |
| p90 | 14.186 s | 0.000 s |
| max | 39.074 s | 0.000 s |
| total (1296 trials) | 9479.9 s | ~0 s |
| hydraulic evaluations / trial | median 162.5, max 365 | 0 |

~162 solves per trial = 10 candidates × ~16 evaluations each.

Supporting forward-solve costs (`phase9_decision/runtime_summary.csv`, median leak solve):
Parent **1.1146 s**, Exact **0.01462 s** (76.2×), Map **0.00600 s** (185.9×).

> **The cost consequence that must shape Stage 1.** The full Phase-8 grid is 281,232 trials per
> estimator per arm. At 7.315 s/trial the nonlinear estimator would need
> **≈ 2.06 × 10⁶ s ≈ 571 core-hours ≈ 24 core-days** for *one* arm. Running E2–E4 nonlinear on the
> Phase-8 grid is not feasible. The packed-network run already took the sensible route — 3
> representative states (195/34/114) instead of 336 — and got 1296 trials into 2.6 hours. Stage 1
> must pre-declare an explicitly reduced nonlinear grid, and say so as a design choice rather than
> discovering it mid-Stage-2.

---

## 11. Issues to resolve before Stage 1 can be signed off

Four points where the brief as written does not match what is in the repository. None blocks
Stage 1; all of the first three change what should be pre-declared.

1. **E5's staircase order does not exist (§4).** "770 → prunes → series → parallel → 179" was never
   the execution order, and 21 of the 230 prunes are illegal before their enabling series
   contractions. *Proposed replacement:* define checkpoints as operation-sequence prefixes —
   e.g. `k = 0, 209, 400, 610` (770 / 561 / 383 / 179 nodes), avoiding the 19 prefixes that leave a
   parallel pair. This is exactly replayable, costs 0.11 s to build, and still separates "the prune
   phase" (k ≤ 209) from the interleaved contraction cascade.

2. **The `map_reduced` scoring rule is moot as posed (§3, §7).** Stage 1 asks how exact-parent
   accuracy is scored "when a predicted reduced node maps to multiple parent nodes". **That case
   cannot arise.** Both crosswalks are 1:1, the inverse problem is a fixed 10-column candidate
   dictionary, and all 9 candidate locations are protected nodes retained verbatim with identical
   Parent IDs in all three arms. The three options in the brief (0-unless-1:1 / expected 1/|cluster|
   / cluster-only) all collapse to the same answer. *Proposed replacement decision:* keep scoring
   by `parent_node_id` exactly as Phase 8 already does, and instead pre-declare what "correct
   cluster" means for metric 7.2 — the honest candidates are (a) drop it, (b) redefine it as
   within-1-hop / within-*d*-metres on the Parent graph, using columns that already exist, or
   (c) construct a genuine Parent→45 assignment from `map_reduced_edge_parent_paths.csv` and
   declare its ambiguity handling. I would recommend (b): it needs no new data and it measures the
   thing the metric was reaching for.

3. **The nonlinear grid must be pre-declared smaller than the Phase-8 grid (§10).** 24 core-days per
   arm on the full grid. Recommend inheriting the packed-network scope — states 195/34/114, all 9
   locations, 3 magnitudes — and pre-declaring the replicate count and noise levels explicitly.

4. **Two solver tolerances are in play (invariant 7).** `core/solver.py` defaults to
   `tolerance=1e-3`, `root_tolerance=1e-9`; the network-design packages run at `1e-6` / `1e-12`
   (`parent_hydraulic_validation.json`). New runs must assert against the **network-design** values,
   not the library defaults, or the assertion is vacuous.

Also worth pre-declaring: the packed-network noise levels 0.05, 0.2, 0.5 and 1.0 mm are
**freely-generated exploratory draws**, not part of the frozen comparability set — only 0.1 mm is
the retained Phase-8 condition. Reusing them is fine; labelling them as retained is not.

---

## 12. Experiment status table

Effort assumes one engineer on this repo; "compute" is wall-clock on the machine that produced the
measured runtimes above, single-core.

| Experiment | Exists? | Location | Missing pieces | Estimated effort |
|---|---|---|---|---|
| **E1 Toy** — toy network, one leak, noiseless, linear + nonlinear must recover node and magnitude. *Isolates: method.* | **No** — components only | `tests/pilot_fixtures.py:74` `toy_water_network()` (5-node ring, solver-ready); `research_pipeline/model_validation.py:148` `HydraulicProbe`; `nonlinear_estimation.exhaustive_nonlinear_estimate`; `tests/test_nonlinear_estimation.py` `ToyProbe` as an analytic oracle | Candidate + sensor sets on the ring; finite-leak `A` built to the study's definition; runner, manifest and assertions joining toy → both estimators | **0.5–1 day**; compute seconds |
| **E2 179→179** — truth *and* inversion on `exact_reduced`, linear vs nonlinear, over the noise grid. *Isolates: linearisation, noise.* | **No** — only parent-truth exists | Nearest equivalent: `results/final/nonlinear_vs_linear_packed_network/` (parent truth, not exact truth) | Truth generation on `exact_reduced` (swap the truth probe's arm in `run_final_packed_network_comparison.py`); per-cell linear-vs-nonlinear gap table; pre-declared reduced grid | **1–2 days** build; compute **≈2.6 h** at packed-network scope (1296 nonlinear trials @ 7.3 s), scaling linearly with any grid widening |
| **E3 parent→179** — *isolates: exact reduction. Expected ≈ E2.* | **Substantially yes** | `results/final/nonlinear_vs_linear_packed_network/` (nonlinear + nearest-signature, 3 states, 5 noise levels, 1296 trials/method, per-trial runtime); `localisation_validation/` (linear family, full 336-state grid, `parent_exact_top1_gap_noisy = 0.0` for all five estimators) | Per-trial E3-vs-E2 equality assertion within solver tolerance (needs E2 to exist first); re-emission onto the new manifest/provenance schema | **0.5 day** if the packed-network scope is reused as-is; **compute ≈0** (reuse) |
| **E4 parent→`map_reduced`** — *isolates: approximate reduction.* | **Linear: yes, on the identical grid. Nonlinear: no.** | `localisation_validation/` `map_reduced` arm — same Parent truth, same noise draws, same metrics as the `parent`/`exact_reduced` arms; `hydraulic_comparison/`, `sensitivity_validation/A_map_reduced.npy` | Nonlinear one-sparse arm on `map_reduced` (a `MapPackedProbe` mirroring `ExactPackedProbe`); resolution of the metric-7.2 decision in §11.2 | **1 day** build; compute **≈1.1 h** (45-node solves are 2.4× faster than 179-node: 0.0060 s vs 0.0146 s) |
| **E5 Staircase** — checkpoints with node count, max head error vs Parent at retained nodes, runtime; plus a light localisation grid (9 leaks, noiseless + one noise level, both estimators). | **No** | Reduction log complete and replayable (`exact_reduction_operations.json`, 610 ops, contiguous); checkpoint construction **verified working** in memory; `hydraulic_comparison` gives the head-error comparison pattern to copy | `run_to_checkpoint(k)` helper (~10 lines); checkpoint→`WaterNetwork` builder; per-checkpoint forward solve + head-error table; localisation grid at each rung; **the §11.1 redefinition of the checkpoints** | **2–3 days** build; compute dominated by nonlinear inversion on the large rungs — a 561-node rung costs ~0.5 s/solve ⇒ ~80 s/nonlinear trial, so **budget ~30 min per rung per (9 leaks × 2 noise conditions)** and pre-declare the rung count |

**Aggregate:** ≈5–7 engineer-days of build, ≈4–5 core-hours of compute if E3/E4 reuse the
packed-network scope and E5 is limited to ~4 rungs. Widening the nonlinear grid toward the full
336-state Phase-8 partition multiplies the compute by ~112× and is not advisable (§10).

---

## HARD STOP

Stage 1 is not started. It needs sign-off from Kevin and Tharun, and it needs decisions on the four
items in §11 — in particular §11.1 (E5 checkpoint definition) and §11.2 (what replaces the
`map_reduced` scoring rule, which is moot as posed).
