# E5 Close-Out — Exact Reduction Staircase

> **Historical record; superseded 2026-09-21 for current E5 status and runtime.**
> The statements below that Parent-scale nonlinear search failed to complete,
> that a clean parent-scale runtime was not established, or that capped trials
> were “still searching” are withdrawn. The current authority is the uncapped,
> sequential full-ladder result in
> `results/representation/e5_rungs_clean_20260921/`: 9/9 clean, correct trials
> at each of six rungs; 1,366.01 s mean at 770 nodes and 9.77 s at 179 nodes,
> a 140x full-ladder nonlinear per-trial Parent/179-node ratio. The separate
> linear full-sweep ratio is 90.7x under its sequential 1,728-trial-per-rung
> protocol. See `docs/PROJECT_GUIDE.md` and `docs/CORRECTIONS.md` for current
> claims and correction history. This file remains only as a historical record.

**Historical status at issue date:** E5 complete (Stage 1 A–G and Stage 2 executed).
**Historical statement, superseded:** clean parent-scale nonlinear runtime not established.
**Date:** 2026-09-16
**Branch:** `s2-research-final`
**Source HEAD at retained-bank rerun:** `3837559464247e6601c7b1c0a8c240742140a558`
**Authoritative linear evidence root:** `results/representation/e5_rerun_noisebank_20260916/`
**Original evidence root (retained, superseded for linear comparability):** `results/representation/e5_20260915/`
**Predeclaration:** `docs/STAGE1_PREDECLARATION.md`, SHA-256 `b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d` (verified unchanged at execution time)

> **Scope of this document.** This is the design rationale, execution record, and
> results summary for E5. It is not a protocol amendment. The predeclaration
> remains the authority for what E5 specifies; where E5 left something
> undefined, the interpretation applied is recorded in §4 below and is
> committed as a separate dated note (`docs/archive/E5_INTERPRETATION_NOTE.md`), never
> as an edit to the frozen file.

> **Status is not "E5 complete."** Stage 1 (A–G) ran and produced the artifacts
> recorded here. The Stage 2 diagnostics in §8 are unresolved, and open item 1
> could still change how a §4 metric is reported.

> **Stage 2 update (2026-09-16).** The magnitude-error diagnosis is complete and
> fixes the reporting rule without changing the headline metric. The k=0
> re-measurement ran once as required, but repeated high system-CPU samples make
> its outcome `NOT_CLEAN`. Item B therefore remains unresolved and E5 is not
> closed.

> **Comparability correction (2026-09-16).** The original linear sweep is
> preserved unchanged, but is superseded for accuracy and timing claims by the
> retained-noise-bank rerun. The rerun uses the exact E3 noise mapping and the
> shared E3 scoring/tie path. Its `k = 610` rung reproduces the published E3 arm,
> and all six rungs remain trial-for-trial invariant. The original 10-hit gap is
> attributable to the old run's noise mapping (+9 hits after replacement) and
> tie key (+1 additional hit).

---

## 1. What E5 is and why it was run

### 1.1 The question

The parent network has 770 nodes. Exact reduction shrinks it to 179 via 610
operations that are mathematically exact — dead-end pruning, series
contraction, parallel merging. Running the forward hydraulics on 179 nodes is
far cheaper than on 770.

The question E5 answers: **does exact reduction cost anything in localisation
performance?**

### 1.2 Why it needed running

E5 was predeclared in `STAGE1_PREDECLARATION.md` alongside E1–E4 but was not
executed by the narrower 2026-09-12 execution brief. Four documents recorded
it as outstanding:

| Document | Location | Statement |
| --- | --- | --- |
| `docs/VALIDATION_CONTRACTS.md` | lines 102–105 | The execution brief's structural staircase does not fulfil predeclared E5's hydraulic identity and intermediate-rung localisation experiments. E5 remains unexecuted. |
| `docs/PROJECT_GUIDE.md` | line 523 | The structural staircase is complete; the broader predeclared E5 hydraulic and localisation rung sweep remains unexecuted. Completion of the execution brief's Phases 1-3 must not be cited as completion of every Stage-1 experiment. |
| `docs/RESEARCH_LOG.md` | lines 1591–1594 | The staircase plots all 610 retained structural operations and keeps Map outside the exact ladder. Crosswalks explicitly cover all 770 Parent nodes for each comparison. The broader predeclared E5 hydraulic/rung sweep remains unexecuted; the narrower execution brief did not request that sweep. |
| `docs/S2_RESEARCH_SCOPE.md` | lines 11–13 | Completed follow-up work includes representation E1-E4, the structural reduction staircase, and metrics derived from saved trials. The separate predeclared E5 hydraulic/rung sweep remains unexecuted. |

Running E5 closes a declared gap rather than adding new scope. This matters for
how the result is defended: it is a pre-registered experiment executed late,
not a post-hoc addition.

### 1.3 Position in the ladder

E5 supplies the missing interior of an existing sequence:

| Arm | Truth network | Inversion network | Isolates |
| --- | --- | --- | --- |
| E1 (toy) | toy | toy | implementation correctness |
| E2 | `exact_reduced` (179) | `exact_reduced` (179) | method + linearisation only |
| **E5** | **each rung, self-truth** | **the same rung, 6 rungs 770 → 179** | **the exact reduction path itself** |
| E3 | parent (770) | `exact_reduced` (179) | exact reduction, endpoint only |
| E4 | parent (770) | `map_reduced` (45) | approximate reduction |

Each rung serves as both truth and inversion network, making E5 an E2-style
self-truth experiment repeated at six reduction depths. This is not a weaker
test than parent-truth inversion here: the §6.2 gate shows that each rung's
sensor ΔH matches the parent within 4.163e-17 m, so both constructions supply
the same observation vector to numerical precision. That gate licenses the
self-truth equivalence; it does not change the design as executed.

---

## 2. Design rationale

### 2.1 Why no new networks were built

The 770 → 179 path is 610 **exact** operations. Exactness holds after every
operation, not only at the endpoint. Intermediate networks therefore already
exist as prefixes of the sequence — they are obtained by stopping the pipeline
early, not by designing a new reduction method.

This is what makes E5 cheap. Any approximate network between 45 and 179 would
require a new method and its own hydraulic-error characterisation. A prefix
requires only a stopping condition.

### 2.2 Why 179 is the floor of the exact path

After the 610 operations the 179 retained nodes divide as 45
`retained_protected` and 134 `retained_unprotected_junction_degree_3_plus`
(counted from `retention_reason` in
`data/network_design/titahi_bay_gloaming_hill/exact_reduced/exact_reduced_nodes.csv`).
Collapsing a degree-3-or-higher junction requires a star-mesh transform, which
has no exact form under Hazen-Williams head loss (flow exponent `n = 1.852`;
`exact_reduction.HAZEN_WILLIAMS_N`, asserted against `HeadLossModel.ALPHA` by
`assert_matches_solver_exponent()` at `exact_reduction.py:80`). Going below 179
is therefore a switch to approximate reduction — a different method class,
already characterised by `map_reduced` at 45 nodes.

### 2.3 Why the reduction pipeline forced node-count rungs

`ExactReducer.run()` (`scripts/network_design/exact_reduction.py:684`) is a
**single repeating loop**, not three sequential passes. Each iteration checks
four operations in fixed priority order — `_find_inert_self_loop`,
`_find_dead_end`, `_find_parallel_group`, `_find_series` — applies the first
applicable one, `continue`s to the top, and breaks only when a full pass finds
nothing to do.

Consequence: operation types interleave throughout. The 610-operation log
contains **50 maximal same-type runs**, i.e. 49 type changes. A series
contraction can create a new degree-1 node that is pruned next; a series
contraction between already-merged edges can create a new parallel pair. There
is no clean "post-pruning" or "post-series" boundary to snapshot at.

Rungs are therefore defined by **node count**, per the predeclaration.

One partial exception is useful: operations 1–209 are 209 consecutive
`prune_dead_end` operations with no interruption (the first `contract_series`
is operation 210). The k=209 rung at 561 nodes is genuinely "end of the
pure-prune block", exactly as the predeclaration states.

### 2.4 The node-count identity

Operation composition across the 610-step log
(`exact_reduction_operations.json`):

| Type | Count | Removes a node? |
| --- | ---: | --- |
| `contract_series` | 361 | yes |
| `prune_dead_end` | 230 | yes |
| `merge_parallel` | 19 | no (removes edges only) |

`361 + 230 = 591`, and `770 − 179 = 591`. Every series contraction and every
prune removes exactly one node; parallel merges remove none.

Therefore:

```
node_count(k) = 770 − (cumulative prunes + cumulative series in first k operations)
```

Verified programmatically for all 610 steps, no failures. This identity let all
rungs be located by reading `exact_reduction_operations.json` with no re-runs.

Edge counts are *not* given by the same subtraction: a prune and a series
contraction each remove one edge, but a `merge_parallel` removes
`branch_count − 1` edges, so edge count must be accumulated from each merge's
recorded `branch_count`. Across the 19 merges this totals 869 → 259.

### 2.5 The finding that reframed the experiment

**All 9 leak candidates, all 12 sensors, and the source are in the protected
set.** None appears as a `removed_parent_node_id` in any of the 610 operations.
Both crosswalks are 1:1; the predeclaration states at line 185 that all
candidates survive verbatim and no clusters exist.

The initial hypothesis — that dead-end pruning would be expensive in
candidate-coverage terms, since dead ends are service connections and a
plausible leak site in a real network — **does not apply to this setup**. There
is no candidate coverage loss anywhere on the exact ladder.

This changes E5 from a tradeoff-curve experiment into a **verification**
experiment. With hydraulics exact and candidates protected, localisation should
be invariant across rungs and only runtime should move. The experiment still
had to be run — accumulated rounding across 610 sequential merges could have
tripped the identity gate at some prefix, and nobody had checked — but the
expected result was known in advance, which made it a low-variance experiment
to run a month out from deadline.

---

## 3. What E5 specifies

Verbatim from `STAGE1_PREDECLARATION.md:141-162` (the adjacent "Precision"
block at line 163 is a separate top-level item, not part of E5):

> **E5 — Staircase**
>
> Checkpoints are defined as prefixes `k` of the 610-operation sequence.
>
> *Continuous curve, all 611 prefixes:*
> - node and edge count;
> - max retained-node head error vs Parent at states 114 and 0;
> - forward-solve runtime.
> - `map_reduced` is plotted as an off-staircase point on the same axes.
>
> *Localisation rungs:*
> - Target node counts: **770, 561, 466, 370, 275, 179**.
>   - 770 is Parent, 561 is the end of the pure-prune block, and 179 is `exact_reduced`.
>   - The three interior targets are evenly spaced between 561 and 179.
> - Each interior rung is the smallest `k` whose node count is ≤ the target and which is not one of the 19 parallel-pair prefixes.
> - The chosen `k` values are recorded in the run manifest.
>
> *At each rung:*
> - **Forward-map identity (gate):** sensor ΔH for all 108 cases matches `k = 610` within 1e-9 m, using verification-tolerance solves for this check.
> - **Linear localisation:** the full §2 grid.
> - **Nonlinear spot-check:** noiseless, 9 locations × magnitude 0.10 × state 114, giving 9 trials.

### 3.1 Fixed experimental parameters

| Parameter | Value | Source |
| --- | --- | --- |
| Sensors | 12: PN0019, PN0048, PN0082, PN0097, PN0332, PN0340, PN0466, PN0520, PN0626, PN0654, PN0666, PN0743 | §2; `representation_study/config.py:21-24` |
| Leak locations | 9 unique parent nodes (10 candidate records; PN0466 = C6/C9) | §2; `leak_candidate_records.csv` |
| Candidate node ids | PN0399, PN0048, PN0609, PN0192, PN0520, PN0466, PN0344, PN0019, PN0061 | `parent_experiment_definition.json` → `config.py:25-27` |
| Estimators | nearest-signature (linear), nonlinear one-sparse | §6; `estimators.METHODS` |
| States | 195, 34, 114 (linear grid); 114 only (nonlinear spot-check) | §2 |
| Magnitudes | 0.01 (exploratory), 0.05, 0.10, 0.20 | §2 |
| Noise levels | σ ∈ {0, 0.05, 0.1, 0.2, 0.5, 1.0} mm | §2 |
| Replicates | R = 3 (0-indexed; noiseless indexed −1) | §2 |
| Verification tolerance | `tolerance=1e-8`, `root_tolerance=1e-14` | §1 line 24; `config.StudyConfig.verification` |
| Operational tolerance | `tolerance=1e-6`, `root_tolerance=1e-12` | §1 line 23; `config.StudyConfig.operational` |
| Gate threshold | 1e-9 m on sensor ΔH | §5 line 207; `config.equivalence_head_atol` |
| Sensitivity epsilon / FD | `EPSILON = 1e-5`, forward difference | `build_sensitivity_validation.py:77-78` |

### 3.2 Metrics (§4, lines 168–187)

- **Primary:** `location_equivalence_top1`, macro-averaged over 9 locations
- **Secondary:** top-3 recall; parent pipe-path distance (median/p90 in metres,
  hops secondary); magnitude relative error; `runtime_seconds`;
  `n_hydraulic_evaluations`
- **Covariate:** per-case SNR

---

## 4. Interpretation decisions

E5 left four things undefined. Each decision below was fixed **before** the
corresponding run.

> **Action required:** these must be committed as a separate dated
> interpretation note, not as an edit to `STAGE1_PREDECLARATION.md`. Project
> convention is that archived authorities are never changed in place. A note
> written after the fact and presented as pre-registered would undermine
> everything else in this document.

| # | Gap | Decision | Rationale |
| --- | --- | --- | --- |
| 1 | ΔH aggregation across 12 sensors × 108 cases not specified | Max absolute difference over all 1,296 values, per rung; every value must be within 1e-9 m | Strictest reading. "Matches within 1e-9 m" most plainly means every value matches. RMS or per-case aggregation would let a single bad sensor hide, defeating the gate. |
| 2 | "The full §2 grid" — does it include noise and replicates? | **Broad**: 108 cases × (1 noiseless + 3 replicates × 5 σ) = 1,728 trials per rung per estimator | Matches the E2/E3/E4 convention, giving direct comparability. Cost-neutral: Stage 1E confirmed noise replicates add zero hydraulic solves. A flat result is only convincing if it is flat under noise too. |
| 3 | Empty edge case — no k satisfying the interior-rung rule | Nearest valid k below target, deviation logged in the manifest | Never fired. All six targets were hit exactly. |
| 4 | Compute budget | §7 budgeted ≈1 h for curve + 6 rungs; actual cost several hours | Recorded as a finding, not an excuse. The estimate predates any measurement of nonlinear cost at parent scale; measuring it is part of what E5 was for. Cost is concentrated entirely in nonlinear at k=0 and k=209. |

The retained-bank rerun makes decision 2's direct-comparability statement
literal: the `k = 610`, 0.1 mm retained-magnitude cell uses the same 243 noise
mappings and the same linear tie path as E3, and reproduces all E3 trial
decisions and metrics (§5.6 and §6.3).

The note required above is `docs/archive/E5_INTERPRETATION_NOTE.md`, dated 2026-09-16.

---

## 5. Implementation

### 5.1 Code change

Single change to `scripts/network_design/exact_reduction.py`: added
`stop_after_operations: int | None = None` to `ExactReducer.run()` as one guard
at the top of the loop. Actual diff:

```diff
--- a/scripts/network_design/exact_reduction.py
+++ b/scripts/network_design/exact_reduction.py
@@ -681,9 +681,20 @@ class ExactReducer:

     # -- driver -------------------------------------------------------------

-    def run(self, max_operations: int = 100_000) -> ExactReductionResult:
-        """Apply exact operations until no further one is available."""
+    def run(
+        self, max_operations: int = 100_000, stop_after_operations: int | None = None
+    ) -> ExactReductionResult:
+        """Apply exact operations until no further one is available.
+
+        ``stop_after_operations``, if given, stops after that many operations
+        have been applied (for inspecting an intermediate checkpoint) instead
+        of running to the fixed point. It does not change what a fixed-point
+        run produces: it only adds an earlier exit from the same loop, which
+        falls through to the same finalisation below.
+        """
         for _ in range(max_operations):
+            if stop_after_operations is not None and len(self.operations) >= stop_after_operations:
+                break
             uid = self._find_inert_self_loop()
             if uid is not None:
                 self._apply_inert_self_loop(uid)
```

That is the whole change: 12 insertions, 2 deletions, one file. Post-change
line numbers: `run()` at 684, the guard at 686–687, the fixed-point `break` at
714, the `for`/`else` runaway guard at 715–716, and the
`return ExactReductionResult(...)` block at 718–727.

Design points:

- The pre-existing fixed-point `break` (line 703 before the change, 714 after)
  already proved early exit falls through to the same
  `return ExactReductionResult(...)` block. That block reads only current
  reducer state (`sorted(self.alive_nodes)`, `self._canonical_edges()`,
  `self.final_node_status()`, `self.counts()`) and assumes nothing about
  having reached a fixed point.
- No changes to the return block, to any `_apply_*` / `_find_*` method, or to
  any existing call site. Default `None` preserves prior behaviour exactly;
  every existing call in `tests/test_exact_network_reduction.py` invokes
  `.run()` with no arguments.
- `max_operations` remains a pure runaway guard (`for`/`else` → `RuntimeError`
  only if 100,000 iterations pass without reaching a `break`). A
  `stop_after_operations` break is an ordinary loop exit and skips the `else`,
  exactly as the fixed-point break already did.

**Why not break the loop externally and call private methods.** That was the
available workaround. It was rejected: snapshots must be produced by the same
machinery that produced the validated 179-node network, not a parallel
hand-rolled path that could drift.

### 5.2 Why `final_node_status()` at a deliberate stop is correct

`final_node_status()` (`exact_reduction.py:741`) computes `self.degree(node)`
live from `self.incident` for whatever is currently in `self.alive_nodes`. It
has no memoisation and no dependency on operation count.

The staleness concern applies only to reading it and then continuing to mutate
the reducer — the returned dict is a snapshot, not a live view. At a deliberate
stop where the instance is never resumed, the degrees are that snapshot's real
degrees and the status is correct. Every E5 script obtains its result from a
single `run(stop_after_operations=k)` call and never resumes that instance.

### 5.3 Why the crosswalk had no blocker

Node identity is **never renamed** in this reducer. A node is either alive under
its verbatim `parent_node_id`, or a key in `removed_nodes` mapped to the
operation that removed it (`_apply_dead_end` at `exact_reduction.py:593`,
`_apply_series` at `:661`). No case requires walking `Provenance` trees to
resolve a surviving node's identity.

`removed_nodes` is populated incrementally, one entry per applied operation, so
it is complete and current at any prefix. The only end-only computation is the
integer node index from `sorted(alive_nodes)`, which is cheap and reproducible
on whatever `alive_nodes` currently holds.

### 5.4 Verification of the code change

| Check | Result |
| --- | --- |
| Existing tests unaffected | `pytest tests/test_exact_network_reduction.py` → 66 passed, 2 errors (pre-existing Windows `PermissionError` on the pytest temp-dir fixture, unrelated to this file) |
| `run(stop_after_operations=610)` vs `run()` | Identical: `nodes`, `edges` (endpoint pairs + provenance expression), `operations`, `final_node_status` all compare equal |
| `run(stop_after_operations=209)` | 561 nodes, as predicted by the §2.4 identity |
| k=610 rung vs locked evidence | 179-node set identical to the untouched `exact_reduced_nodes.csv` |

### 5.5 How each rung network is built for solving

Every E5 script builds a rung the same way (`build_e5_rungs.build_rung`,
`e5_forward_map_gate.build_rung_arm`, `build_e5_1f_linear.build_rung_arm`,
`build_e5_1f_nonlinear._rung_arm`, `build_e5_1g_curve.main`):

1. `ExactReducer(node_ids, pipes=case.pipe_records(), protected, demand_m3s)`
   from the same parent inputs `build_exact_reduced.py` uses, where
   `demand_m3s[n]` is that node's **maximum** consumption over all 336
   controlled states (a node bearing load in any state is demand-bearing).
2. `result = reducer.run(stop_after_operations=k)`.
3. Node index = position in `result.nodes` (which is already
   `sorted(alive_nodes)`); `PN0000` sorts first, so the source keeps solver
   index 0 and `WaterNetwork.validate(source_node=0, require_connected=True)`
   holds.
4. `parent_hydraulics.build_arm(..., explicit_r=r_eq)` with
   `r_eq[i] = result.edges[i].prov.r`. Because `explicit_r` is supplied, the
   solver's `resistance_source` is `explicit_hazen_williams_r_si` and the
   `length`/`diameter`/`roughness` arrays are **placeholder ones** — they are
   not consumed by the head-loss equation. This differs from
   `exact_reduced_network.json`, which carries synthetic solver-equivalent
   diameters for schema compatibility; both routes feed the solver the same
   authoritative `r_eq`.
5. Verification-tolerance solves are obtained by passing `profile="verification"`
   to `representation_study.probes.exact_probe`, which rebuilds the solver via
   `arm_for_profile` (`probes.py:85`) — `build_arm` itself always constructs at
   the operational values (`STRICT_TOLERANCE = 1e-6`, `ROOT_TOLERANCE = 1e-12`
   in `parent_hydraulics.py:56-57`, which are the *operational* profile despite
   the constant's name).

### 5.6 Shared production noise and trial path

The retained-bank rerun removes both deviations in the original E5 linear
sweep. Before any solve, it validates the complete
`noise_realizations.npy` shape `(336, 30, 27, 12)`, state ordering, scenario
mapping, replicate range, sigma, and all 243 unique retained-trial mappings.
The bank SHA-256 is
`819943fda9cfd29390c4655b35cf8a72794de7f2077f9744e0cf0c32386ddcf6`.
The predeclared 0.01-magnitude cases reuse the matching 0.05-fraction scenario;
all other exploratory sigma levels retain the shared E3 generator rule.

`estimators.linear_nearest_signature_details()` now holds the production
nearest-signature scoring, ordering, near-tie, and tie-priority path. Both E3's
`estimate_trial()` and the E5 rung loop call that helper. The E5 runner records
the full candidate-score vector, near-tie candidate IDs, tie key, and priority
vector on every row, making the decision path inspectable without changing the
estimator.

At `k = 610`, σ = 0.1 mm and the retained magnitudes, direct row joining against
E3 gives 243/243 identical predicted locations, exact flags, Top-3 flags, and
distance values. E5 and E3 both have 153 exact hits, 197 Top-3 hits, and mean
distance 501.4708230452675 m; E3's separately reduced summary prints
501.47082304526754 m, a one-ULP aggregation-order difference. This is
classified **REPRODUCES**.

The preserved original package recorded 143 hits. A sequential re-score shows
that substituting the retained noise bank while retaining the original E5 tie
key gives 152 hits (+9), and then substituting the E3 tie key gives 153 (+1).
Four retained-bank trial predictions change between the two tie keys. This is a
path-dependent decomposition; the reverse order is unavailable because the
original run did not retain candidate scores and no extra hydraulic rerun was
authorised.

### 5.7 Artifacts

The authoritative rerun artifacts are under
`results/representation/e5_rerun_noisebank_20260916/`. The package-level
`manifest.json` records every artifact and source SHA-256, the full environment,
the unchanged predeclaration hash, timestamps, branch, and source HEAD.

| Rerun artifact | SHA-256 | Role |
| --- | --- | --- |
| `manifest.json` | `bfdc7bc9742692f7e0a150fda94c67df54cb8230df9e1386bd82f7b554a0bac6` | package inventory and provenance |
| `1F_linear/1F_linear_summary.json` | `cc76ff4a3e41a5b8aaeb892187e998a3f9f8d72f610a9c99de2722473a3ddbf0` | six-rung metrics and sequential timings |
| `e3_reference_comparison.json` | `c64c977ab64d65707cef782d2b9e9ebc142050af3ceeea9dd4a69460182c270f` | 243-trial E3 identity proof |
| `linear_invariance_check.json` | `e50096da68d51feca06b8b2c27174709b3e32d9e02e7b6e85763df173a452de4` | 1,728-trial cross-rung identity proof |
| `gap_attribution.json` | `7451f68b62847d97e88142aabd9d713c4e16327df972a23de859d2f5f8d31273` | original 10-hit gap decomposition |
| `1F_nonlinear/1F_nonlinear_summary.json` | `e97122bd19eda4a86dfe3bcb5198c1fe3db5a7b26cf4c4299fafe2e539b4a751` | corrected field name, original values |
| `1F_nonlinear/nonlinear_summary_verification.json` | `db1d270039235fa026117e937cd6395d6c63e1ec897c4510339239c04d6a59c8` | rename-only proof |
| `runtime_step_diagnostic.json` | `b747e127b326fe6c7eb76393eee39990a6299c690ca34aa5bad2b06b09ca7aa2` | `efig05` step test |
| `figures/efig03_speed_vs_accuracy.png` | `1948ed271ad55dd851518f802e1a694d5cf2de239db81c0747cb13d8f2bcd647` | corrected retained-bank figure |

The following table inventories the **original retained package**. Its files
were not overwritten; its linear accuracy and timing claims are superseded by
the rerun above. Artifact SHA-256 values, sizes, and write times are local
filesystem completion times:

| Path (under `results/representation/e5_20260915/`) | SHA-256 | Bytes | Written |
| --- | --- | ---: | --- |
| `rungs/k0/nodes.csv` | `7c9132a36f893b38591f64e13f073883ebfcafd8154b52dbc5d02e317d7cac1f` | 8391 | 2026-09-15 12:14:47 |
| `rungs/k0/edges.csv` | `5624ee6f0e40b2c2f847a7e4f0d1a0f6d33efb4df77a99c574be3a6051d8a950` | 78446 | 2026-09-15 12:14:47 |
| `rungs/k0/parent_to_rung_crosswalk.csv` | `615a733e0b5a0f7b3435b3e3633ac06e91f12e0f355ffd66a44c92d21189eb47` | 53383 | 2026-09-15 12:14:47 |
| `rungs/k0/rung_manifest.json` | `841259ea8b63880c13508c05da73763c024878606091b616eaec021d9c2f55d4` | 736 | 2026-09-15 12:14:47 |
| `rungs/k209/nodes.csv` | `127ed3810d6eb7f7f4102f258cf547eec96a5c792f64c385a2a36fc6b5fbf46c` | 6092 | 2026-09-15 12:14:47 |
| `rungs/k209/edges.csv` | `09377493e90fca2bf0c67a5b859485099ef2da3a25f7153124dacb665c59a852` | 59553 | 2026-09-15 12:14:47 |
| `rungs/k209/parent_to_rung_crosswalk.csv` | `dcdefa1319c020940d035554af0c0d7a270394e8849a1fdc1b51a3d09df4d5bb` | 48994 | 2026-09-15 12:14:47 |
| `rungs/k209/rung_manifest.json` | `1391e3a24968a768257d7cb4a13685fb45d13ef8c0974343886f0f663072ee03` | 750 | 2026-09-15 12:14:47 |
| `rungs/k312/nodes.csv` | `3c6702d3ed4834daa31b0a265923a318768495341cd96eb676657ae9866da731` | 5047 | 2026-09-15 12:14:47 |
| `rungs/k312/edges.csv` | `4e3376217a899aad09c75196ad4fc99774185c7218dc6d1c80464ae6eaec79cd` | 50743 | 2026-09-15 12:14:47 |
| `rungs/k312/parent_to_rung_crosswalk.csv` | `e41594e1306e6d637aed3b0f74ba9c9ce9cfd6dba6ccc4374a20546e4d873248` | 47082 | 2026-09-15 12:14:47 |
| `rungs/k312/rung_manifest.json` | `75ac85dc8773d07f64c1f64574333183c03ee894ccc0b809af4b08d908938a21` | 750 | 2026-09-15 12:14:47 |
| `rungs/k413/nodes.csv` | `65406a6768aa2533f0af1d9bf068ab8f75a4265aa1e98178b1e44d0c201752cd` | 3991 | 2026-09-15 12:14:47 |
| `rungs/k413/edges.csv` | `15ec8b2dffa80964d768e98de1349be499462d20fa10cfa3835d3c69e413aae4` | 42297 | 2026-09-15 12:14:47 |
| `rungs/k413/parent_to_rung_crosswalk.csv` | `48c2d2aa06aaf8078eb596df228223b14d488738377167b0801c9d0c18cecac6` | 45158 | 2026-09-15 12:14:47 |
| `rungs/k413/rung_manifest.json` | `3e2f953ae4215840c53ab3c3186f00059ef63aeb29569bb086398d128ccc22a4` | 750 | 2026-09-15 12:14:47 |
| `rungs/k512/nodes.csv` | `af943eed1580d2e8adeca0619ce496fd69a517dc57651a542a203d560890acc2` | 2946 | 2026-09-15 12:14:48 |
| `rungs/k512/edges.csv` | `86fa675b2507506056d952349ccbdf1a107d44c8c3fdd9aa68441bd2b9f1f641` | 33884 | 2026-09-15 12:14:48 |
| `rungs/k512/parent_to_rung_crosswalk.csv` | `d79a4d17eddc87c835eae701d1de1e6ebf3f1cc0a1164e08616fca109feed9da` | 43253 | 2026-09-15 12:14:48 |
| `rungs/k512/rung_manifest.json` | `cf22f42b0941236c4b2d067a9aa1a1ec734f9a54cf87a3b7d951d76361c25791` | 750 | 2026-09-15 12:14:48 |
| `rungs/k610/nodes.csv` | `f116f9423ec3e9863ed194b539d11f926bd20cfc7ea52db80cef2d9c9319497b` | 1890 | 2026-09-15 12:14:48 |
| `rungs/k610/edges.csv` | `13d3d1ce9552d7c560da784128e66127cf6fc930f7c1b61e980f15d166c37baa` | 25701 | 2026-09-15 12:14:48 |
| `rungs/k610/parent_to_rung_crosswalk.csv` | `4721dd1fc45db4c4393106fdf6c34bae30b092ce5b4676a4f3e3f648bf8f4c36` | 41333 | 2026-09-15 12:14:48 |
| `rungs/k610/rung_manifest.json` | `45ea63101a44bb86367f5329e689e0671bf9956d1e9b35bef4f7e47987d32aac` | 750 | 2026-09-15 12:14:48 |
| `rungs/rungs_summary.json` | `660d4b53689a330dc555182aa732a8110928ed7f4c135d1d134f79dc0e324957` | 5011 | 2026-09-15 12:14:48 |
| `e5_forward_map_gate.json` | `b4f09c216a2192b5c0a52de2b16dda89e6bb1e5b2e434b79487539c488819353` | 2068 | 2026-09-15 12:39:46 |
| `cost_probe/linear_broad_k610.json` | `0dd79911d52da15469997238d09d9b07816b90d26ebe8605da68a6559261e7c1` | 829 | 2026-09-15 23:10:49 |
| `cost_probe/linear_broad_k413.json` | `8d57165dbbb7e3649aeab000cbce93c6a2bd441b2db66d6735286beaaecc1ebe` | 834 | 2026-09-15 23:12:50 |
| `cost_probe/e5_1e_summary.json` | `e9df664311b1ffcf0f9580e3fb5b99f24f79b95030faa242f99a6e1aac05682f` | 827 | 2026-09-15 23:35:26 |
| `1F_linear/k0_trials.csv` | `04f61f50c25e92bfa554e22356cf3e7f479a6e8a68455823dd897de9ce2ec61f` | 361612 | 2026-09-16 00:23:22 |
| `1F_linear/k209_trials.csv` | `7ed566817a72098c2c4a602666b2ff593a5f92b0864199cfb9a9f10bfb884fb6` | 365814 | 2026-09-16 00:27:14 |
| `1F_linear/k312_trials.csv` | `df50068935d5f97a26620736530f637d89a409109b19d6cd81d14b8cdb384b09` | 352801 | 2026-09-16 00:29:39 |
| `1F_linear/k413_trials.csv` | `a66705e606a846df153f43b8ad71a78963742f2fb6466279257c1752b86b0cc8` | 359458 | 2026-09-16 00:31:30 |
| `1F_linear/k512_trials.csv` | `2ad4087c70dc7a1e8cdf0c29e27e0190f280c6c530321a6faae731300fb12f39` | 359055 | 2026-09-16 00:31:44 |
| `1F_linear/k610_trials.csv` | `13d0c4a9a78578296c7dc7bb17215d274d04914300aed7ca868ffa9344c9e1bf` | 347016 | 2026-09-16 00:31:49 |
| `1F_linear/1F_linear_summary.json` | `83f4fdb135768d0d26279b773249ee9458ca77436ad1c989196c1d3fd9050eb9` | 5539 | 2026-09-16 00:31:49 |
| `1F_nonlinear/k610_trials.jsonl` | `b7d7a712272bd299a454cadacf04da37463fbe707092546a8ac363eaab2c047f` | 3512 | 2026-09-16 00:16:14 |
| `1F_nonlinear/k512_trials.jsonl` | `4e3f039819560c42b82249a6953e500c4c03c25cf8db6fda70f3a694379758a8` | 3627 | 2026-09-16 00:22:41 |
| `1F_nonlinear/k413_trials.jsonl` | `2f53de196347b856911d3b33cb78c1924b06668e20e66cafc988f1afa0d2f429` | 3644 | 2026-09-16 01:02:32 |
| `1F_nonlinear/k312_trials.jsonl` | `bf1d67755b0e34b1714230781e3c10f208bd593545cacbca1f5c4f113661108d` | 3405 | 2026-09-16 02:04:00 |
| `1F_nonlinear/k209_trials.jsonl` | `2c65ddf63f0a3dc4fd13aa7697a46ef14c2747319b1b74a6f439c8e1b33173d9` | 2204 | 2026-09-16 02:04:00 |
| `1F_nonlinear/k0_trials.jsonl` | `ba32e3a1b8bcdd546e6c9c057f53513de8ffe312f9f92476f315d7dfe7752669` | 1482 | 2026-09-16 02:04:00 |
| `1F_nonlinear/1F_nonlinear_summary.json` | `529884d28cb2fb7ae6494d3259b6014f2332e340b3d0fdab2cc8bbcae3f550a9` | 3640 | 2026-09-16 02:04:00 |
| `1G_continuous_curve/prefix_curve.csv` | `f9fde43edf6de0b9742c345c45d9c316e7251c2a872e5f33c7214059dc10798a` | 58134 | 2026-09-16 00:48:57 |
| `1G_continuous_curve/map_reduced_point.json` | `54e8918fe8389adb89cc3eacabcb9724a22148ac98f51879b278f014e94a3f43` | 248 | 2026-09-16 00:48:57 |
| `1G_continuous_curve/1G_summary.json` | `aaa253ca03570e627757a83901c0817928cfbd798cbfbea73b6b74e60016ce9a` | 607 | 2026-09-16 00:48:57 |

Original figures remain in `results/representation/e5_20260915/figures/` and
are catalogued with their own hashes there. Only the existing `efig05` catalog
caption was corrected after the saved runtime-step diagnostic; its image bytes
were unchanged. The regenerated linear figure and catalog are in the rerun
root.

### 5.8 Scripts

The retained-bank rerun modifies the original E5 runners and estimator helper
and adds two evidence-only finalizers. Hashes below are those sealed in the
rerun manifest:

| File | SHA-256 | Role |
| --- | --- | --- |
| `build_e5_rungs.py` | `e79f7a095a8157ee7c75e8402fda72cc458af548e7ec5a855b7c8e428bf8ea1c` | Stage 1C — rung node/edge lists, crosswalks, per-rung gates |
| `e5_forward_map_gate.py` | `fdcc7005f2f80f498e827dafdc31a551ee3cbc772c466a88b542ecbc54615a0e` | Stage 1D — forward-map identity gate |
| `e5_cost_probe.py` | `91eee2f0f38aaf04b0537ee983ff585bc33126132fad9dae9503a02aeef1b44a` | Stage 1E — linear broad-grid and nonlinear cost probes |
| `build_e5_1f_linear.py` | `715c055a77a691779af4a847733224aa212f6a664e9c3b82c10992c0867675d2` | retained-bank linear rerun, six sequential rungs |
| `estimators.py` | `5cb73a1c623aae79522e62598c1a60e1e93493cbcbb1253e60a1f836f5ef357b` | shared E3/E5 scoring and tie path |
| `build_e5_1f_nonlinear.py` | `1695aa3a469ab7e22383117b05a4c8ac3079444340db71890a144992370b71c2` | nonlinear worker plus summary-only corrected export |
| `run_e5_1f_nonlinear_parallel.py` | `552213ee8f02a348990715fdd1a3cef3bd0778a09534e0d4c010d36fa41e311e` | concurrent orchestrator using the shared summary writer |
| `build_e5_1g_curve.py` | `0566aeb2d4eff29c6f420790091c7860504a387c1bdce7eb3f45e933319dd0bf` | Stage 1G — 611-prefix continuous curve |
| `build_e5_figures.py` | `047268a957220d351aab095e24bbe8b1cd7b9f92f1d16e7fbb34f8d3c40e69e7` | parameterised retained-bank linear figure export |
| `analyze_e5_runtime_steps.py` | `74d9b59e04570bc39d5bb0276dc09707602059caf07f22fe12b19afe3ca5d908` | saved-data-only `efig05` diagnostic |
| `finalize_e5_rerun.py` | `ba8f0e996de6f6588d36b6f3c18c2a3c929d1758a05c2fa8c5ed7425be2a6154` | comparison refresh, nonlinear rename proof, manifest |
| `scripts/network_design/exact_reduction.py` | `1576dfc1dc567f7cde26b02f8747b3358ac69e52840bab7c93bbbefa32d7fd70` | modified (§5.1) |

Script hashes are recorded as at the time of writing. `build_e5_figures.py`
also records its own hash inside each `figure_catalog.json` entry as
`generator_sha256`, which is authoritative for the figures actually on disk.

Source operation log:
`data/network_design/titahi_bay_gloaming_hill/exact_reduced/exact_reduction_operations.json`
(the only copy in the repo; not under `results/`).

### 5.9 Environment

| Component | Version |
| --- | --- |
| CPython | 3.12.10 |
| NumPy | 2.5.1 |
| SciPy | 1.18.1 |
| Platform | Windows-11-10.0.22621-SP0 |
| Logical cores | 28 |

This matches the environment declared for `E2_matched_20260912`.

---

## 6. Results

### 6.1 Resolved rungs (Stage 1A/1C)

| Target | k | Nodes | Edges | Op at k | Parallel prefix? | Candidates | Sensors | Source | Crosswalk rows |
| ---: | ---: | ---: | ---: | --- | --- | --- | --- | --- | ---: |
| 770 | 0 | 770 | 869 | — (parent) | n/a | 9/9 | 12/12 | ✓ | 770 |
| 561 | 209 | 561 | 660 | `prune_dead_end` | no | 9/9 | 12/12 | ✓ | 770 |
| 466 | 312 | 466 | 557 | `contract_series` | no | 9/9 | 12/12 | ✓ | 770 |
| 370 | 413 | 370 | 456 | `contract_series` | no | 9/9 | 12/12 | ✓ | 770 |
| 275 | 512 | 275 | 357 | `contract_series` | no | 9/9 | 12/12 | ✓ | 770 |
| 179 | 610 | 179 | 259 | `contract_series` | no | 9/9 | 12/12 | ✓ | 770 |

All six targets hit exactly — the first k reaching each target node count was
already a non-`merge_parallel` prefix, so decision 3's fallback never fired and
no target required skipping. No assertion fired. Crosswalks contain 770 rows
with no duplicates.

### 6.2 Forward-map identity gate (Stage 1D) — **PASS**

6 rungs × 108 cases × 12 sensors = 7,776 comparisons at verification
tolerance, against k=610.

| Target | k | Max abs diff (m) | Worst case | Worst sensor | Result |
| ---: | ---: | ---: | --- | --- | --- |
| 770 | 0 | 4.163e-17 | s114_PN0048_f0.20 | PN0048 | PASS |
| 561 | 209 | 3.556e-17 | s114_PN0061_f0.20 | PN0743 | PASS |
| 466 | 312 | 3.730e-17 | s114_PN0061_f0.20 | PN0743 | PASS |
| 370 | 413 | 3.556e-17 | s114_PN0061_f0.20 | PN0743 | PASS |
| 275 | 512 | 3.643e-17 | s114_PN0061_f0.20 | PN0743 | PASS |
| 179 | 610 | 0.000e+00 | — | — | PASS (identity vs itself) |

Overall max **4.163e-17 m** against a 1e-9 m threshold — approximately 8 orders
of magnitude inside the gate. Wall-clock 819.6 s
(`e5_forward_map_gate.json:wall_clock_seconds`).

**Cross-check against E3.** The k=0 row is
`4.163336342344337e-17 m`, bit-identical to the
`maximum_clean_error_m` recorded by the approved `e3_equivalence` gate in
`results/representation/execution_20260912/comparison/E3/manifest.json` and
quoted at `docs/PROJECT_GUIDE.md:485`. These are the *same physical quantity* —
max |parent sensor ΔH − exact_reduced sensor ΔH| over the same 108 cases × 12
sensors at verification tolerance — computed by two independent
implementations: the production `cross_representation.py` path and E5's rung
harness. Bit-identical agreement is therefore a validation of E5's
re-implementation, not a coincidence of two unrelated measurements.

### 6.3 Linear sweep (Stage 1F-a)

Broad grid, 1,728 trials per rung, 10,368 total. The retained-bank rerun used
one sequential process, with rungs in the order k=0, 209, 312, 413, 512, 610.
Total measured rung time was 1,140.1 s.

| k | Nodes | Top-1 macro | Top-3 recall | Dist. med/p90 (m) | Hops med/p90 | Mag. rel. err. mean/median | Rung wall-clock |
| ---: | ---: | ---: | ---: | --- | --- | --- | ---: |
| 0 | 770 | 0.473958 | 0.664352 | 146.72 / 2362.85 | 3.0 / 35.0 | 6.6558 / 0.7038 | 450.1 s |
| 209 | 561 | 0.473958 | 0.664352 | 146.72 / 2362.85 | 3.0 / 35.0 | 6.6558 / 0.7038 | 282.5 s |
| 312 | 466 | 0.473958 | 0.664352 | 146.72 / 2362.85 | 3.0 / 35.0 | 6.6558 / 0.7038 | 239.8 s |
| 413 | 370 | 0.473958 | 0.664352 | 146.72 / 2362.85 | 3.0 / 35.0 | 6.6558 / 0.7038 | 148.1 s |
| 512 | 275 | 0.473958 | 0.664352 | 146.72 / 2362.85 | 3.0 / 35.0 | 6.6558 / 0.7038 | 14.7 s |
| 610 | 179 | 0.473958 | 0.664352 | 146.72 / 2362.85 | 3.0 / 35.0 | 6.6558 / 0.7038 | 5.0 s |

`n_hydraulic_evaluations = 0` at every rung (project convention for the linear
estimator: `estimators.py:56` sets `evaluations = 0` on that branch). SNR =
7.596 mean over noisy trials at every rung. Metrics are pooled over all four
magnitudes including the exploratory 0.01 and over all six σ levels. The
retained 0.1 mm, retained-magnitude subset is directly comparable to E3.

Metrics agree at the existing 12-significant-figure tolerance; the pooled
`magnitude_relative_error_mean` is approximately 6.655812 and its median is
approximately 0.703815 at every rung.

**Stronger than the aggregates.** Joining the six per-trial CSVs on
`(case_id, sigma_mm, replicate)` gives **1,728/1,728 identical
`predicted_location` values and identical `exact_location_correct` flags at
every rung**, with `estimated_magnitude_m3s` differing by at most 8.0e-16 m³/s.
The aggregate agreement is not a coincidence of pooled statistics; every
individual trial decides identically. At `k = 610`, the 243 retained E3 trials
also match E3 trial-for-trial: 153 exact hits, 197 Top-3 hits, and all decision
and distance fields identical.

**Mechanism.** This is the direct consequence of §6.2. The linear estimator
scores purely against sensor ΔH (`lv.score_estimator("nearest_signature", …)`
plus `nle.linear_start_magnitudes`); identical ΔH produces identical scores,
ranks, and predictions. It is not a coincidence and not a bug.

**Speedup:** 450.1 s → 5.0 s, **90.7×**. This is the cost of the whole linear
pipeline at that network size (sensitivity-matrix build + clean-truth
generation + 1,728 scored trials), not a single forward solve. It was measured
sequentially and is usable as a runtime result.

### 6.4 Nonlinear spot-check (Stage 1F-b)

9 declared trials per rung (noiseless, 9 locations × magnitude 0.10 × state
114), operational tolerance, rungs in ascending node-count order, 45-minute
(2,700 s) per-trial cap enforced by running each trial in its own
`multiprocessing` subprocess and terminating it on timeout.

| k | Nodes | Completed | Timed out | Mean estimator s/trial (completed) | Mean hyd. evals (completed) | Mean evals reached (timed out) | Top-1 | Top-3 |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 610 | 179 | 9/9 | 0 | 9.3 | 170.4 | — | 1.000 | 1.000 |
| 512 | 275 | 9/9 | 0 | 41.0 | 172.3 | — | 1.000 | 1.000 |
| 413 | 370 | 9/9 | 0 | 261.6 | 205.2 | — | 1.000 | 1.000 |
| 312 | 466 | 8/9 | 1 | 1066.5 | 199.1 | 687.0 | 1.000 | 1.000 |
| 209 | 561 | 3/9 | 6 | 1946.2 | 154.3 | 489.7 | 1.000 | 1.000 |
| 0 | 770 | 0/9 | 9 | — | — | 238.3 | — | — |

Timed-out trials are retained in the denominator with elapsed time and
evaluations reached. No retries, no tolerance relaxation, no case substitution.
Every trial that produced a prediction predicted the true location.

**Execution mode differs by rung — the concurrency caveat is narrower than the
whole table.** k=610, k=512, k=413 and the first three k=312 trials
(PN0399, PN0048, PN0609) ran **sequentially**, one trial at a time, in
`build_e5_1f_nonlinear.py`. The remaining 24 trials — k=312's last six, all of
k=209, all of k=0 — ran **24-way concurrent** in
`run_e5_1f_nonlinear_parallel.py` after the sequential runner was stopped at
02:04 on the user's instruction to finish within the hour. Consequences:

- Rows k=610, k=512, k=413 are clean sequential per-network timings and may be
  used as runtime results.
- k=312 is mixed: its three sequential trials averaged **289.7 s**, its six
  concurrent trials 938–2,702 s. The 1,066.5 s row mean is therefore inflated
  and should not be read as a per-network runtime; 289.7 s is the comparable
  figure, over three trials.
- k=209 and k=0 were entirely concurrent; no clean per-network timing exists
  for them.
- The inflation factor is directly visible: ~290 s sequential vs ~1,600 s mean
  concurrent at the same rung, roughly 5×, from CPU and cache contention across
  24 workers on 28 logical cores (BLAS threads were pinned to 1 per worker).
  Contention was also non-uniform: cheap rungs finished earlier and freed
  cores, so later trials ran under a changing, unrecorded load.

Use §6.3's sequential linear timings for the speedup story, or re-measure
nonlinear sequentially (Stage 2 Part D).

**Clock definitions in the artifacts.** For a completed trial,
`elapsed_seconds` is time *inside* `exhaustive_nonlinear_estimate` only, and
`elapsed_seconds_wallclock` is the full subprocess lifetime including the rung
rebuild and sensitivity-matrix build (typically 1.6–45 s more). For a
timed-out trial, `elapsed_seconds` is the parent-observed wall-clock at
termination (~2,702 s) and there is no `elapsed_seconds_wallclock`. The
regenerated summary names the completed-trial mean
`mean_estimator_internal_seconds_completed`, matching the value it contains.
`nonlinear_summary_verification.json` confirms that this key rename is the only
change from the original summary; all other fields and values are unchanged.

**k=0 non-convergence.** Double-confirmed: one Stage 1E trial unfinished at
19+ minutes, then 9 of 9 trials at the 45-minute cap. The defensible wording is
a statement about the budget actually tested, not about convergence in
principle:

> Exhaustive nonlinear one-sparse search did not complete within a 45-minute
> per-trial budget at parent scale in 9 of 9 trials.

The timed-out k=0 trials reached 223–249 evaluations (mean 238.3), against
170.4 mean evaluations for a *completed* trial at k=610 — so they were not
merely slow per evaluation; they were also still searching past the point where
a small-network trial finishes.

### 6.5 Continuous curve (Stage 1G)

All 611 prefixes, two demand states, max retained-node head error vs parent.
k=0's own baseline solve serves as the parent reference, since at k=0 no
operation has been applied and every edge's `r_eq` is still its single parent
pipe's `r`. Wall-clock 637.7 s; 1,222 solves at operational tolerance.

Structural: nodes 770 → 179, edges 869 → 259, both verified monotonically
non-increasing. Rung positions cross-checked against §6.1.

Head error vs parent:

| State | Min | Median | Mean | Max over all 611 prefixes |
| --- | ---: | ---: | ---: | ---: |
| 0 | 0.0 | 5.42e-20 | 6.35e-20 | 1.08e-19 m |
| 114 | 0.0 | 8.67e-19 | 1.33e-18 | 3.47e-18 m |

Every prefix at both states sits roughly 9 orders of magnitude inside the
1e-9 m gate. For scale: the parent head field spans 0 to ~62 m, so one ULP of a
head value is ~1e-14 m — these errors are ~4 orders of magnitude below a single
ULP of the quantities being compared, i.e. they arise from the last bits of the
resistance summation, not from the head solve.

**Consistency with the locked hydraulic comparison.** The endpoint number
already on record for `parent_vs_exact_reduced` is a max of
`2.602e-18 m` over all 336 states and all retained nodes
(`hydraulic_comparison_summary.json`, worst state 103). E5's 611-prefix max at
two states is 3.47e-18 m — the same order, same family of quantity, and
bracketing it as expected once more prefixes are included. This is also the
distinction `PROJECT_GUIDE.md:485-486` already draws between the case-specific
`4.163336342344337e-17 m` sensor-ΔH figure (§6.2) and the full-state
hydraulic-head figure; §6.2 lands on the first, §6.5 on the second. See §8
item 2.

Forward-solve runtime (single baseline solve, operational tolerance): mean
0.491 s at state 0 and 0.490 s at state 114; median 0.293 / 0.288 s; range
0.015 s at 179 nodes to 2.02 / 2.10 s at 770 nodes, scaling smoothly with node
count.

**`efig05` runtime-step diagnostic.** The apparent drops at k=245→246 and
k=463→464 do **not** align with operation-family boundaries. Both transitions
are `contract_series` operations inside uninterrupted `contract_series` runs
(k=231–257 and k=455–479). After/before runtime ratios are 0.736/0.789 for
states 0/114 at the first step and 0.417/0.443 at the second. The steps are
therefore most consistent with solver-internal behaviour, not a reduction
operation-type change. Per the diagnostic decision rule, no supplementary
figure was created; the existing `efig05` caption was corrected and its image
bytes were left unchanged.

### 6.6 Exact vs approximate

| | Exact reduction (any prefix) | `map_reduced` |
| --- | --- | --- |
| Nodes / edges | 770 → 179 / 869 → 259 | 45 / 61 |
| Worst-state max head error | ≤ 3.47e-18 m (state 114, 611 prefixes) | 0.382 m (worst state is also 114) |
| Localisation | unchanged at every rung | see below |

Approximately **17 orders of magnitude** apart. On any axis where
`map_reduced`'s error is visible, the entire exact curve is indistinguishable
from a flat zero line. `map_reduced` figures were read from existing locked
evidence (`hydraulic_comparison_summary.json`,
`map_reduced/hydraulic_validation.json`), not recomputed. Note the two error
figures are close but not identical in construction: E5's is a max over all
retained nodes at states 0 and 114, `map_reduced`'s is a max over the common
comparison anchors/sensors/candidates over all 336 states, attained at state
114.

**On the `map_reduced` accuracy cost.** `docs/PROJECT_GUIDE.md:499-503` records
a Map-minus-Exact contrast of **−19.34 percentage points for each estimator**,
95% paired case-bootstrap interval [−27.57, −11.52]. That number is
**conditional on one cell** — 0.1 mm noise and retained magnitudes, 243 trials
per arm/estimator — and is flagged there as a *candidate headline claim, not
pre-registered*. It is quoted here as existing E4 context. The rerun reproduces
the E3 endpoint cell, so that matched E3–E4 contrast is now valid comparison
context; E5 did not rerun or alter E4.

### 6.7 Execution timeline and concurrency

| Stage | Completed (local time) | Notes |
| --- | --- | --- |
| 1C rungs | 2026-09-15 12:14:47–48 | sole workload |
| 1D gate | 2026-09-15 12:39:46 | sole workload; 819.6 s |
| 1E cost probe | 2026-09-15 23:10:49 – 23:35:26 | sole workload |
| 1F-b nonlinear (sequential part) | 2026-09-16 00:16:14 – 01:02:32 | k=610, k=512, k=413, k=312 ×3 |
| 1F-a linear | 2026-09-16 00:23:22 – 00:31:49 | overlapped 1F-b's sequential runner (one competing process on 28 cores) |
| 1G curve | 2026-09-16 ~00:38:19 – 00:48:57 | overlapped 1F-b's sequential runner (one competing process) |
| 1F-b nonlinear (concurrent part) | 2026-09-16 ~01:19 – 02:04:00 | 24 concurrent workers; batch wall-clock 2,702 s |
| retained-bank 1F-a rerun | 2026-09-16 12:01:47 – 12:20:48 | sequential rungs; no nonlinear runner or Stage 2 workload active |

1F-a's and 1G's timings were taken with exactly one other CPU-bound process
running on a 28-core machine. That is a far weaker perturbation than 1F-b's
24-way batch; those original timings are superseded — 1F-a's k=0 total was
658.2 s (137×) in the original run versus 450.1 s (90.7×) in the
retained-bank rerun, and the ~1.46× gap is attributable to that single
competing process (the sensitivity-matrix-build and clean-truth-generation
code is byte-identical between the two runs); see the contention precedent
at RESEARCH_LOG.md:1719 and :1751-1752. The §6.3 retained-bank timings were
collected sequentially with no nonlinear runner active. The 90.7× value
remains a pipeline-cost ratio rather than a microbenchmark.

---

## 7. Claims E5 supports

1. **Exactness holds at every prefix, not only at checkpoints.** 611 prefixes ×
   2 states, max 3.47e-18 m; and 7,776 sensor-ΔH comparisons at six rungs, max
   4.163e-17 m against a 1e-9 m gate.
2. **Localisation is invariant to exact reduction.** E5's k = 610 rung
   reproduces the published E3 arm exactly, and linear
   localisation metrics are invariant across all six rungs of the exact reduction path.
   Predictions are identical trial-for-trial across the rungs (1,728/1,728 at
   each); nonlinear top-1 = 1.000 at every rung that completed.
3. Exact reduction substantially lowers the cost of exhaustive nonlinear
   one-sparse inversion without changing its answer. At 179 nodes, all nine
   trials completed correctly, with a mean estimator time of 9.3 s. At the
   770-node parent, the original nine trials ran under 24-way contention and
   none finished within the 45-minute cap. A later sequential check of three
   trials, which did not meet the clean-machine criterion, completed two
   correctly in 866 s and 1,952 s; the third reached the cap after 663
   evaluations. Parent-scale nonlinear inversion is therefore feasible in the
   tested setup, but roughly two orders of magnitude more expensive. A clean
   parent-scale runtime was not established.

   *Revised 2026-09-16 after Stage 2 diagnostics; superseded wording and reason
   recorded in `docs/RESEARCH_LOG.md`.*
4. **Exact and approximate reduction are not a matter of degree.** ~1e-18 m
   against 0.382 m, with accuracy cost appearing only on the approximate side.

**Claim 3 is the strongest narrative anchor.** "Exact reduction preserves the
answer" is a correctness result. "Exact reduction is what makes the method
runnable at all" is a reason the work mattered.

### 7.1 Claims E5 does **not** support

- **E5 is not evidence that localisation works.** Top-1 of 0.469 at 12 sensors
  is well short of an operational exact-node claim, consistent with
  `PROJECT_GUIDE.md`'s existing limitation that structural ambiguity, noise and
  the absence of field data prevent one. The correct framing is: *whatever the
  localisation performance is, exact reduction does not change it.* Those are
  separate claims and E5 tested only the second.
- **Candidate-coverage loss was not measured**, because there is none in this
  setup (§2.5). A network whose candidates are not protected could behave
  differently; E5 says nothing about that case.
- **Nonlinear per-network runtimes are not established** (§6.4).
- The 45-minute k=0 result bounds tractability under a declared budget, not
  convergence in principle.

*(Added after the draft, same spirit as the four above:)*

- **The pooled broad-grid number is not the retained 0.1 mm cell.** Quote the
  243-trial matched subset when comparing with E3/E4; quote the 1,728-trial
  pooled metric only for the declared broad-grid result.

---

## 8. Open items

| # | Item | Why it matters | Status |
| --- | --- | --- | --- |
| 1 | **Magnitude relative error tail.** Mean 6.66 vs median 0.70 in §6.3. | The mean is a statement about the worst tail reported as a central tendency. Needs a described cause before write-up. Check: concentration at high σ; concentration in wrong-location trials; whether the denominator (true magnitude) goes small or the numerator large; whether relative error is unbounded by construction. Also confirm the same tail exists in E2/E3/E4, so it reads as an estimator property rather than something E5 introduced. **Do not exclude, winsorise, clip or reweight** — retention discipline applies. | **Resolved 2026-09-16.** See Stage 2 diagnostics, `results/representation/e5_stage2_20260916/tail_summary.json`, and the final Checks 2–4 under `results/representation/e5_closeout_20260916/`. |
| 2 | **Reconcile 1D (4.163e-17 m) against 1G (3.47e-18 m).** | The two tables sit adjacent in the report; a ~100× difference invites a question. Hypothesis: different quantities. 1D is sensor ΔH (a difference of differences) at 12 sensors under leak scenarios vs k=610; 1G is absolute retained-node head at two demand states vs k=0. Supporting evidence already in `PROJECT_GUIDE.md`: it distinguishes the case-specific check `4.163336342344337e-17 m` from the historical full-state hydraulic-head equivalence number `2.602e-18 m` — 1D lands on the first floor, 1G on the second. Needs one line of confirmation. | **Resolved 2026-09-16.** They are different quantities and comparison sets; see `e5_forward_map_gate.json` and `1G_continuous_curve/1G_summary.json`. |
| 3 | **State 114 ≈ 16× state 0 head error.** | Only visible pattern in the 1G data. If the mean absolute head magnitude ratio between states is also ~16×, this is constant relative error and closes cleanly. | **Resolved 2026-09-16 as numerical context, not a proportionality claim.** Mean absolute retained-anchor head is 13.48× larger at state 114, while the machine-scale maximum error is 32× larger; both remain ≤3.47e-18 m. See `parent_anchor_heads.csv` and `1G_summary.json`. |
| 4 | **Nonlinear runtime contamination.** | Runtime is a declared §4 metric and speedup is half the research question. Either re-measure the four completed rungs sequentially, or label §6.4 timings as concurrent wall-clock and rely on §6.3. A sequential re-run must also confirm top-1 stays at 1.000 — if it moves, results depend on execution mode, which outranks the timing issue entirely. | **Resolved for the revised claim 3 on 2026-09-16.** The original k=0 run was `CONTENDED`; the sequential check remains `NOT_CLEAN` and does not establish clean runtime, but its two correct completions establish feasibility and bound observed relative cost. See `claim3_verification.json` and `cpu_attribution.json`. |
| 5 | **Interpretation note.** | §4's four decisions must be committed as a separate dated note before write-up, never as an edit to the frozen predeclaration. | Written 2026-09-16: `docs/archive/E5_INTERPRETATION_NOTE.md` |
| 6 | **Update the status documents.** | `PROJECT_GUIDE.md`, `RESEARCH_LOG.md`, and `S2_RESEARCH_SCOPE.md` identify the retained-bank rerun as the linear authority; `VALIDATION_CONTRACTS.md` remains unchanged because it contains no obsolete noise-comparability caveat. | Updated 2026-09-16 |

> Item 4 is partly answered by §6.4 as corrected: k=610, k=512 and k=413 *are*
> clean sequential measurements, and k=312 has three. Only k=209 and k=0 lack
> any sequential timing. The item remains open for those two.

> **Final closeout (2026-09-16):** the historical note above remains true about
> clean timing coverage, but a clean parent-scale runtime is not required for
> revised claim 3. The retained `NOT_CLEAN` label is unchanged.

## 8A. Stage 2 diagnostics

Stage 2 ran in the required order: Decisions 5 and 6 were written first, the
existing nonlinear timeline was classified, the conditional k=0 re-measurement
started, and the saved-artifact magnitude analysis ran while that measurement
continued. Evidence is under
`results/representation/e5_stage2_20260916/`.

**Item A — magnitude-error tail (resolved).** The retained-bank k=610 result
keeps its unconditional headline over all 1,728 retained trials: mean
`6.655812`, median `0.703815`, and IQR `1.356619`. The highest-error 10% supplies
`86.1%` of the total relative-error sum. Its members are jointly concentrated
in wrong-location (`69.9%`), high-noise (`64.7%` at 0.5 or 1.0 mm), and
smallest-magnitude (`63.0%` at the exploratory 1% level) trials. Within that
decile, `43.9%` cross the full-sample p90 absolute-error threshold and `57.2%`
cross the full-sample p10 true-magnitude threshold, so both numerator and
denominator contribute. E2, E3, and E5 have the same tail; E4's is more severe.
E5 k=610 matches E3 trial-for-trial. The tail is therefore not an exact-
reduction artifact. Sensitivity-column ratios support weak-column compensation
specifically in the tail, not universally. Full evidence is in
`tail_source.json`, `tail_numerator_denominator.json`,
`tail_stratification.csv`, `tail_cross_arm.csv`, and `tail_summary.json`.

**Item B — k=0 nonlinear tractability (unresolved).** Existing execution
records classify all nine k=0 and all nine k=209 Stage 1 trials as `CONTENDED`:
they ran in the same 24-way window. The first three k=0 trials in manifest order
were then measured once, sequentially, with the unchanged worker and 45-minute
cap. PN0399 completed in `1951.7 s` estimator time (252 evaluations), PN0048
completed in `866.1 s` (97 evaluations), and PN0609 timed out after `2732.6 s`
wall time and 663 evaluations. No other Python experiment process was observed,
but 13 system-CPU samples reached at least 25%; under the precommitted rule the
outcome is `NOT_CLEAN`, and no second rerun is permitted. Evidence is in
`contention_classification.json`, `k0_nonlinear_sequential.jsonl`, and
`k0_nonlinear_sequential_summary.json`.

**Final read-only Checks 1–4 (2026-09-16).** Check 1 found that the retained 89
CPU samples record system-wide utilisation only. They do not contain runner or
worker CPU, and neither thread environment variables nor the BLAS backend were
recorded. Attribution of the 13 flagged samples is therefore `UNDETERMINABLE`;
the Stage 2 outcome remains `NOT_CLEAN`. See
`results/representation/e5_closeout_20260916/cpu_attribution.json`.

Check 2 is `PREDECLARED_EXPLORATORY`: `STAGE1_PREDECLARATION.md` lines 62–63
label 5%, 10%, and 20% retained and 1% exploratory. The unconditional
1,728-trial headline remains mean `6.655812`, median `0.703815`, IQR `1.356619`.
The separately labelled 1,296-trial predeclared headline subset has mean
`2.363293`, median `0.615738`, and IQR `1.038528`. See
`magnitude_level_designation.json` and `tail_predeclared_subset.json`.

Check 3 is `WEAK_SIGNAL`. State 195 supplies 124/173 top-decile trials. Its
mean linear signature scale is 19.6% of state 34 and 5.27% of state 114; at a
10% leak and 0.1 mm noise its mean expected-L2 SNR is `0.622`, versus `3.172`
and `11.805`. Baseline sensor-head, demand, sensitivity-norm, candidate, and
all magnitude/noise comparisons are in `state195_diagnostic.json`.

Check 4 is `MIXED`, with underestimation dominant. In E4, median
`q_hat/q_true` is `0.0411`; `61.1%` of trials are below `0.1`, `63.6%` below
`0.5`, and `11.5%` exactly zero, while `25.9%` exceed `2`. Thus the median
relative error near one chiefly reflects collapsed estimates, but a substantial
overestimation tail drives the much larger mean. E3's median ratio is `1.229`,
with `8.68%` below `0.1`. See `e4_magnitude_bias.json`.

The approved claim 3 wording passed every artifact check: k=610 completed 9/9
correctly with mean estimator time `9.2584 s`; original contended k=0 completed
0/9; sequential k=0 completed correctly in `866.1 s` and `1951.7 s`, with one
timeout after 663 evaluations. The completed parent-to-k610 ratios are `93.6×`
and `210.8×`, supporting “roughly two orders of magnitude.” See
`claim3_verification.json`. These final checks close E5 without relabelling the
Stage 2 result or claiming a clean parent-scale runtime.

---

## 9. Process notes

Recorded because the sequencing mattered and is reusable.

- **The staged brief with hard stops was load-bearing.** Feasibility scoping
  (read-only) preceded implementation; implementation preceded the gate; the
  gate preceded localisation; a cost probe preceded the full sweep. Each stop
  was a real decision point, and two of them (broad-vs-narrow grid, k=0
  nonlinear budget) changed what ran next.
- **The cost probe paid for itself.** Stage 1E established that noise
  replicates add zero hydraulic solves, which settled the broad-vs-narrow
  question at no cost, and surfaced the k=0 nonlinear problem before it could
  consume an unbounded overnight run.
- **Checking the code before designing the experiment avoided a wasted plan.**
  The original design assumed three sequential reduction passes and would have
  snapshotted at phase boundaries. The pipeline loops. One read-only question
  caught it.
- **The protected-candidate finding inverted the expected result** (§2.5) and
  was found by reading artifacts, not by running anything.
- **Retention discipline was applied throughout**: timed-out trials kept in the
  denominator, no retries, no tolerance relaxation, no easier-network
  substitution, and the ugly magnitude-error mean reported rather than
  smoothed.

---

## 10. Authorities and conventions

- `docs/STAGE1_PREDECLARATION.md` is the authority for what E5 specifies. Never
  edited; hash verified at execution
  (`b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d`).
- Files under `docs/archive/frozen_validation/` are never edited in place.
  Amendments become new versioned documents with the relationship recorded in
  `RESEARCH_LOG.md`.
- Failed hydraulic and inverse solves remain in the declared denominator. Failed
  large networks are never replaced with easier networks or new seeds.
- Reproductions write to a new named directory and never overwrite an evidence
  package. E5 wrote only to `results/representation/e5_20260915/`; no file under
  `data/network_design/` or an existing `results/representation/*` package was
  modified.
- No staging, commit, or push was performed by the code agent at any stage.
  All commits are made by the author.

---

## 11. Manifest and row schemas

Schemas follow the conventions in
`docs/archive/frozen_validation/RESULT_SCHEMAS.md`: explicit labels, optional
folders tolerated, and no silent renaming of recorded fields.

### 11.1 `rungs/k<k>/rung_manifest.json`

| Field | Type | Meaning |
| --- | --- | --- |
| `target` | int | Declared target node count (770/561/466/370/275/179) |
| `k` | int | Chosen operation-log prefix |
| `node_count` | int | `len(result.nodes)` at the prefix |
| `edge_count` | int | `len(result.edges)` at the prefix |
| `operations_applied` | int | `len(result.operations)`; equals `k` |
| `checks` | list | One entry per gate, each `{gate, passed, k, …}` from `representation_study.gates.require` |
| `checks[].gate` | str | `rung_candidates_alive`, `rung_sensors_alive`, `rung_source_alive`, `rung_crosswalk_row_count`, `rung_crosswalk_no_duplicates` |
| `checks[].passed` | bool | Always `true` in a written manifest — `require` raises `GateFailure` instead of recording a failure |
| `checks[].missing` | list | Node ids absent (alive-checks only); empty when passing |
| `checks[].actual` | int | Observed row count (`rung_crosswalk_row_count` only) |
| `all_checks_passed` | bool | Conjunction of `checks[].passed` |
| `outputs` | list | File names written beside the manifest |

### 11.2 `rungs/rungs_summary.json`

JSON array, one object per rung, each identical in shape to §11.1.

### 11.3 `e5_forward_map_gate.json`

| Field | Type | Meaning |
| --- | --- | --- |
| `gate` | str | `e5_forward_map_identity` |
| `interpretation` | str | The §4 decision-1 aggregation, recorded in the artifact |
| `tolerance_m` | float | 1e-9 |
| `per_rung` | list | One entry per rung |
| `per_rung[].target`, `.k` | int | Rung identity |
| `per_rung[].max_abs_diff_m` | float | Max over 12 sensors × 108 cases vs k=610 |
| `per_rung[].worst_case_id` | str | `s{state}_{location}_f{fraction:.2f}` attaining the max |
| `per_rung[].worst_sensor_id` | str | Sensor attaining the max |
| `per_rung[].n_values_checked` | int | 1296 |
| `per_rung[].tolerance_m` | float | 1e-9 |
| `per_rung[].passed` | bool | `max_abs_diff_m <= tolerance_m` |
| `overall_max_abs_diff_m` | float | Max across rungs |
| `overall_max_detail` | object | `{k, abs_diff_m, case_id, sensor_id}` |
| `all_rungs_passed` | bool | Conjunction |
| `wall_clock_seconds` | float | Whole-stage wall-clock |

Non-zero exit: the script raises `SystemExit` if `all_rungs_passed` is false.

### 11.4 `1F_linear/1F_linear_summary.json`

`{"rungs": [...], "wall_clock_seconds": float}`; each rung entry:

| Field | Type | Meaning |
| --- | --- | --- |
| `target`, `k`, `n_nodes`, `n_edges` | int | Rung identity and size |
| `n_trials` | int | 1728 |
| `location_equivalence_top1_macro` | float | Primary metric: per-true-location accuracy, then unweighted mean over the 9 locations |
| `top3_recall` | float | Pooled over all trials (micro), not macro-averaged |
| `pipe_path_distance_m_median`, `_p90` | float | Parent pipe-path distance between predicted and true location, over **all** trials (0 for correct ones) |
| `hop_distance_median`, `_p90` | float | Same, in hops |
| `magnitude_relative_error_mean`, `_median` | float | `abs(q_hat − true)/true` |
| `runtime_seconds_mean_per_trial` | float | Per-trial scoring time only |
| `n_hydraulic_evaluations_mean` | float | 0.0 by convention |
| `snr_mean_noisy_only` | float | Mean per-case SNR over σ > 0 trials |
| `timing_seconds` | object | `{setup, sensitivity_matrix_build, clean_truth_generation, trial_evaluation, total}` |

### 11.5 `1F_linear/k<k>_trials.csv` — per-trial rows

The retained-bank rerun keeps the original columns and adds decision-audit
fields. There is one row per trial (1,728 per rung):

`rung_k`, `rung_target`, `case_id`, `state`, `true_location`,
`true_location_index`, `magnitude_fraction`, `sigma_mm`, `replicate`,
`predicted_location`, `predicted_location_index`, `exact_location_correct`,
`top3_correct`, `true_magnitude_m3s`, `estimated_magnitude_m3s`,
`absolute_magnitude_error_m3s`, `relative_magnitude_error`, `hop_distance`,
`pipe_path_distance_m`, `runtime_seconds`, `n_hydraulic_evaluations`, `snr`,
`near_ties`, `candidate_scores_json`, `near_tie_candidate_ids_json`,
`tie_priority_key`, `tie_priorities_json`.

`replicate` is `−1` for the noiseless condition; `snr` is empty for σ = 0
(undefined); `n_hydraulic_evaluations` is always 0.

### 11.6 `1F_nonlinear/1F_nonlinear_summary.json`

`{"rungs": [...]}`; each rung entry:

| Field | Type | Meaning |
| --- | --- | --- |
| `target`, `k` | int | Rung identity |
| `trials_completed` | int | Rows with `status == "completed"` |
| `trials_timed_out_or_failed` | int | Rows with `status` starting `retained_failure` |
| `mean_estimator_internal_seconds_completed` | float or null | Mean of `elapsed_seconds` over completed rows — estimator-internal time, see §6.4 |
| `total_wall_clock_seconds` | float | Sum of `elapsed_seconds` over all rows, completed and timed out |
| `mean_n_hydraulic_evaluations_completed` | float or null | Mean over completed rows only |
| `location_equivalence_top1_over_completed` | float or null | Over completed rows only |
| `top3_recall_over_completed` | float or null | Over completed rows only |
| `denominator_note` | str | States that timed-out trials are visible but not imputed |

`null` appears wherever a rung has zero completed trials (k=0).

### 11.7 `1F_nonlinear/k<k>_trials.jsonl` — per-trial rows

One JSON object per line, appended as each trial finishes (so the file is
usable if the run is interrupted). Three shapes:

**Completed** (`status == "completed"`):
`status`, `elapsed_seconds` (inside the estimator), `n_hydraulic_evaluations`,
`predicted_location`, `true_location_index`, `prediction_index`,
`exact_location_correct`, `top3_correct`, `q_hat`, `true_magnitude_m3s`,
`n_unacceptable_fits`, `location`, `elapsed_seconds_wallclock` (full subprocess
lifetime).

**Timed out** (`status == "retained_failure_timeout"`):
`location`, `status`, `elapsed_seconds` (parent-observed wall-clock at
termination, ≈2702), `n_hydraulic_evaluations_reached` (sampled from a shared
counter updated after every solver call, so a killed trial still reports a real
progress number), `timeout_seconds` (2700).

**Died without a result** (`status == "retained_failure_no_result"`):
`location`, `status`, `elapsed_seconds`, `n_hydraulic_evaluations_reached`,
`exit_code`. This shape did not occur in the E5 run.

A timed-out row carries **no** location/accuracy fields at all. Consumers must
therefore compute accuracy over completed rows only, and report
`trials_timed_out_or_failed` alongside, which is what §11.6 does.

Resumability: `build_e5_1f_nonlinear.load_completed()` keys on `location`
within a rung file, so re-running skips any trial already recorded in either
completed or retained-failure form. A retained failure is **not** retried.

### 11.8 `1G_continuous_curve/prefix_curve.csv` and `1G_summary.json`

`prefix_curve.csv`, 611 rows, 7 columns: `prefix`, `node_count`, `edge_count`,
`max_head_error_state0_m`, `runtime_seconds_state0`,
`max_head_error_state114_m`, `runtime_seconds_state114`. Row `prefix = 0` has
error exactly 0.0 at both states by construction — it is the reference.

`1G_summary.json`: `n_prefixes`, `wall_clock_seconds`,
`max_head_error_state0_m_over_all_prefixes`,
`max_head_error_state114_m_over_all_prefixes`, `total_solve_runtime_seconds`,
`mean_solve_runtime_seconds_per_prefix`, and `map_reduced_point`
(`num_nodes`, `num_edges`, `worst_state_max_abs_head_error_m`, `source`).

### 11.9 `cost_probe/*.json`

`linear_broad_k<k>.json`: `rung_k`, `n_nodes`, `n_edges`, `n_trials`,
`timing_seconds` (`setup`, `sensitivity_matrix_build`,
`clean_truth_generation`, `trial_evaluation`, `total`), `solver_calls`
(`sensitivity_matrix_build`, `clean_truth_generation`,
`trial_evaluation_n_hydraulic_evaluations`), `note`.

`e5_1e_summary.json`: `stage`, `linear_broad_probe` (paths),
`nonlinear_spotcheck_k0` (`status`, `reason`, `measured`, `task_id_aborted`,
`single_leak_solve_timings_at_k0_operational_tolerance_seconds`),
`projection_note`.

---

## 12. Reproduction

The retained-bank rerun was made from `s2-research-final` at source HEAD
`3837559464247e6601c7b1c0a8c240742140a558`, with the §5.9 environment. Its
linear runner writes only into
`results/representation/e5_rerun_noisebank_20260916/`. The original Stage 1
commands below are retained for provenance; they are not required to use the
recorded results.

```bash
# Stage 1C — rung packages (~2 s)
python scripts/representation_study/build_e5_rungs.py

# Stage 1D — forward-map identity gate (~14 min)
#   Exits non-zero (SystemExit) if any rung exceeds 1e-9 m.
python scripts/representation_study/e5_forward_map_gate.py

# Stage 1E — cost probes (optional; ~10 s and ~2 min respectively)
python scripts/representation_study/e5_cost_probe.py linear --k 610
python scripts/representation_study/e5_cost_probe.py linear --k 413
#   The nonlinear probe at k=0 does not terminate in a usable time; it was
#   aborted deliberately in the recorded run (see cost_probe/e5_1e_summary.json).
python scripts/representation_study/e5_cost_probe.py nonlinear --k 0

# Retained-bank Stage 1F-a rerun — linear sweep, six rungs (~19 min)
python scripts/representation_study/build_e5_1f_linear.py

# Saved-artifact diagnostics/finalization; neither command runs a solver
python scripts/representation_study/analyze_e5_runtime_steps.py
python scripts/representation_study/finalize_e5_rerun.py

# Stage 1F-b — nonlinear spot-check
#   Sequential (per-network timings; many hours, k=0 will consume 9 x 45 min):
python scripts/representation_study/build_e5_1f_nonlinear.py
#   Concurrent (wall-clock bounded by the 45-min cap; not per-network timings):
python scripts/representation_study/run_e5_1f_nonlinear_parallel.py
#   Both are resumable and share the same .jsonl files; either may be
#   interrupted and restarted, and already-recorded trials are skipped.

# Stage 1G — continuous curve, 611 prefixes (~11 min)
python scripts/representation_study/build_e5_1g_curve.py

# Figures (no solver runs; reads the artifacts above)
python scripts/representation_study/build_e5_figures.py
```

Expected runtimes are from the recorded run (§6.7) and assume the machine is
otherwise idle. Expected non-zero exits: only Stage 1D, and only on gate
failure. Stage 1F-b's `run_e5_1f_nonlinear_parallel.py` exits 0 even when every
trial times out — timeouts are recorded data, not an error condition.

To reproduce the exact recorded `1F_nonlinear` mix of sequential and concurrent
execution, run the sequential script first and interrupt it after k=413 and the
first three k=312 trials, then run the parallel orchestrator; that sequencing is
an artifact of how the run was scheduled (§6.7), not a requirement of the
design.
