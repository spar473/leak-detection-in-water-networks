# Multi-Leak Scaling Protocol — Exploratory (3-5 Leaks)

**Protocol ID:** `multi_leak_exploratory_v1`
**Status:** preregistered before scenario generation or result inspection
**Baseline commit:** `3d79d1b2384824810047f796ba6efefa149c7897` (`Github CI Update`)
**Output boundary:** `results/next_phase/multi_leak_exploratory_v1/`
**Dependency:** uses only cells that Protocol A (`node_sensor_density_scaling_v1`)
certifies as B-eligible in `b_eligibility_manifest.csv`. This protocol is a
separate, new exploratory workstream, not a parameter extension of Protocol
B1 (`node_sensor_leak_scaling_confirmatory_v1`); it may reference B1's frozen
conventions but must not begin generation until Protocol A has a closeout or
explicit no-go decision, and should not be read as gated on B1's completion.

## Scientific question

Does the localisation problem remain tractable and informative when three,
four, or five leaks occur simultaneously, at network sizes where the
inverse problem is already severely underdetermined and ambiguous at one and
two leaks (Phase 0/3's documented sensitivity-column correlation of
0.98-0.999)? The existing inference pipeline (linear shortlist, then
single/pair hydraulic-consistency hypotheses, a binary 1-vs-2 classifier, and
a learned reranker) is built specifically for one and two leaks and does not
directly generalise to combinatorial 3-5 leak support search. This protocol
therefore both runs a confirmatory-style scaling study **and** designs the
minimum new inference logic needed to make that study possible, freezing that
design before any result is generated.

This is genuinely exploratory: a negative, mixed, or partially tractable
result is a complete scientific outcome, exactly as Phase 3 and Phase 4
returned negative or bounded results without that being a protocol failure.

## Frozen source and input provenance

| Input | SHA-256 |
| --- | --- |
| `scripts/research_pipeline/sensor_placement.py` | `4c10500f98c03559bb5929e9e3da5ad094104e4523330a604239c26c2f5c571b` |
| `scripts/research_pipeline/research_analysis.py` | `ec3d6927e7f37a928681f54d02307574e2ad73a8be894d463d67a07c8294b5b9` |
| `scripts/research_pipeline/nonlinear_refinement.py` | `2ecd93e519e89ed36b2c1ad634124532be41673696714c664cf79caff097d0fc` |
| `scripts/run_phase3_cross_seed_validation.py` | `d2059983271f45b95e378ecedc74049e1c466128e0ecfcc84b5b2a31c21082b0` |
| `forward-model-refined/core/solver.py` | `bb863322df76d3c4e4b829c72608e61aa048ce5e863f2bca2a4b79525cb1a73f` |
| `forward-model-refined/core/hydraulics.py` | `55caaebfbab6f0b61d31e0e02a4b070dd90632995c6e8c3921fa623d28b9931d` |
| `forward-model-refined/core/sensitivity.py` | `e464561b6edb95dbb6c2504fc0008d785f75ba04a4d92cfadd10d085e2b24837` |
| `requirements-lock.txt` | `017d5d67b245ec19260f7f2502e46ac41db8436000aa571785584170f4c18406` |

Plus Protocol A's frozen inputs and every hash in `b_eligibility_manifest.csv`,
read-only. No hydraulic network is regenerated here; this protocol consumes
Protocol A's already-generated networks and all-candidate-node sensitivity
matrices for B-eligible cells.

## Pinned environment

CPython 3.12.10, NumPy 2.0.0, SciPy 1.14.0, NetworkX 3.6.1, pandas 2.2.2,
Matplotlib 3.9.0, scikit-learn 1.5.1, per `requirements-lock.txt` — the same
primary environment as Protocols A and B1.

## Frozen seed list

No new seeds. This protocol uses exactly the ten seeds frozen by Protocol A
(`20260801`-`20260810`), restricted to whichever (size, seed) cells are
B-eligible.

## Size range (open decision 3 resolved)

**The full Protocol-A densification grid, contingent on B-eligibility**: 45,
50, 55, 60, 65, 70, 75, 80, 85, 90 — the identical size list and identical
eligibility test as Protocol B1, applied consistently across leak counts 3,
4, and 5. No leak count is restricted to a subset of sizes; this is the same
confound Protocol B1 avoids for leak counts 1-2, and it applies identically
here. Protocol A's separate large-scale tier (150-700 nodes) is out of scope
for this protocol, for the same reason it is out of scope for B1: its
sensor/candidate-table formulas are unvalidated at that scale.

Leak-candidate table sizes are the same B1-derived per-size table (this
protocol reuses B1's frozen candidate universe rather than defining its own,
since both read the same Protocol A candidate table):

| Size | 45 | 50 | 55 | 60 | 65 | 70 | 75 | 80 | 85 | 90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Candidate count | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 | 24 |

## Candidate-set sparsity — explicitly acknowledged, not silently handled

Five leaks drawn from a 15-24-node candidate table is not a sparse recovery
regime in the usual sense: at `n45` (15 candidates), 5 active leaks is
one-third of the entire candidate universe. This protocol does not treat that
as a defect to hide; it is reported as a first-class limitation of the small-
size, high-leak-count corner of this grid.

**Candidate-set scaling decision:** this protocol reuses Protocol B1's
**density-scaled Track (b)** inspection-budget values as its primary
inspection budget, not B1's fixed-10 Track (a), because a fixed absolute
budget of 10 is already comparable to or smaller than several leak counts
tested here (`k=10` items to inspect versus up to 5 true leaks leaves little
margin even under perfect ranking). B1's fixed-10 track is retained here only
as a **secondary, explicitly labelled stress comparison**, to show
concretely how a non-size-aware inspection budget degrades under multi-leak
load — reusing B1's exact Track (a)/(b) definitions and numbers verbatim,
never re-derived:

| Size | 45 | 50 | 55 | 60 | 65 | 70 | 75 | 80 | 85 | 90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Track (a) fixed | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| Track (b) density (primary here) | 10 | 11 | 12 | 13 | 14 | 15 | 17 | 18 | 19 | 20 |

**Sparsity-strain flag:** for every (size, leak_count) pair where
`4 * leak_count > candidate_count` for that size, the configuration is
tagged `sparsity_strained=true` in every output row. This is descriptive
metadata, not an exclusion rule — strained configurations remain in every
denominator, but their metrics must never be silently pooled with
unstrained configurations without that flag visible in the same table.

## Sensor design

Reused from Protocol B1 without modification: Tier F (fixed 12) and Tier D
(`max(8, round(0.20*n))`, matching B1's table), placed with the same
`choose_spread` topology-aware placement rule and the same
`network_seed + sensor_count*997` substream, applied at every size in this
protocol's range. Both tiers are applied at every size and every leak count,
never gated to a subset.

## Leak-count and known-count scope

Leak counts **3, 4, and 5**. The true leak count is **known** to the
inference stage for every scenario in this protocol; unknown-count inference
remains a later, separately gated workstream and is out of scope here, per
the brief.

## Leak-magnitude regimes — two, never pooled

**Primary: fixed-total-leakage.** Total added withdrawal is held constant at
`3e-5 m^3/s` regardless of leak count — the same total magnitude as Protocol
A/Phase 2's two-leak pair cases (`1.5e-5 m^3/s` x 2), chosen for continuity
with an already-validated, numerically stable rate scale rather than a newly
invented total. The total is divided **equally** across the `k` active leak
nodes: `3e-5 / k` per node, giving `1.0e-5` at `k=3`, `7.5e-6` at `k=4`, and
`6.0e-6` at `k=5`. This isolates the effect of spreading one fixed signal
across more locations, holding total hydraulic perturbation constant.

**Secondary, labelled stress test: existing fixed-per-leak-rate regime.**
Reused unmodified from Protocol B1/Phase 3's scenario generation: each active
leak's nominal rate is drawn from the candidate table's own generated rate
(bounds 0.002/0.08 L/s, median 0.018 L/s) with `Normal(1, 0.08)` jitter
truncated below at zero, applied independently per leak regardless of leak
count. Under this regime, total withdrawal grows roughly linearly with leak
count instead of being held fixed.

These two regimes are reported in fully separate tables and figures and are
never averaged or pooled into one row.

## Graph-separation stratification

For each B-eligible network, compute all pairwise unweighted shortest-path
graph distances among that network's own candidate table (excluding node 0).
Terciles (33rd and 66th percentile) of that pairwise-distance distribution
define three network-specific separation bands: `adjacent` (below the 33rd
percentile), `moderately_separated` (33rd-66th percentile), and `distant`
(above the 66th percentile). This reuses the project's existing quantile-
based convention (Phase 2's node-quantile case selection) rather than a
fixed absolute hop threshold, so the bands remain meaningful as network size
and diameter change across the grid.

A `k`-leak scenario's separation class is determined by the **minimum**
pairwise graph distance among its `k` active leak nodes (its closest pair),
because the brief's own rationale — "two adjacent leaks may behave like one
bigger leak" — is driven by the closest pair, not the mean or farthest pair.
Every scenario is tagged with its separation class and its raw minimum
pairwise distance; results are reported by class, never pooled across
classes without the class visible.

## Inference logic — new design, frozen before any result is generated

**Primary arm: the existing frozen linear machinery, unchanged, applied
without a combinatorial hypothesis-enumeration step.** Ridge, positive LASSO,
positive Elastic Net (Phase 3's 80-value lambda grid and four selection
rules), NNLS, and Positive Ridge (the topology-prior protocol's ten-value
lambda grid, Gate 1 acceptance contract, and selection order) are applied
exactly as Protocol B1 defines them, to the `k`-leak scenario's sensor
residual over the size-appropriate candidate table. These methods are
leak-count-agnostic by construction: each produces one graded, non-negative
coefficient vector over the full candidate space regardless of true support
size, so no single/pair-specific enumeration is required to obtain a ranked
localisation output. All localisation metrics below are computed directly
from this ranked output. This arm is fully specified by B1's existing
contract and carries the least methodological risk.

**Secondary, exploratory arm: bounded combinatorial nonlinear refinement —
new logic designed and frozen here.** The existing single/pair nonlinear
hydraulic-consistency refinement
(`scripts/research_pipeline/nonlinear_refinement.py`) does not generalise to
combinatorial `k=3..5` search over a 15-24-node candidate table without
bounding. This protocol freezes a bounded extension:

1. From the primary arm's `graph_primary`-selected Positive Ridge
   coefficients, take the top `min(4*k, candidate_count)` candidates as a
   bounded shortlist (never the full unbounded candidate table, to keep
   combinatorics tractable across the grid; if `4*k >= candidate_count` the
   shortlist is simply the whole table and the case is already flagged
   `sparsity_strained`).
2. Enumerate every size-`k` combination of nodes from that shortlist only —
   `C(min(4*k, candidate_count), k)` hypotheses, bounded by construction
   (worst case at this grid: `C(20,5) = 15,504` at `k=5`).
3. Score each hypothesis by the existing nonlinear hydraulic-residual
   refinement objective, unmodified from
   `scripts/research_pipeline/nonlinear_refinement.py`.
4. The point estimate is the minimum-residual hypothesis; ties are broken by
   lowest total inferred leak rate, then by lexicographically smallest node
   ID tuple.

This bounded-shortlist enumeration is the concrete new/adapted inference
logic this protocol contributes. It is reported as a separate, clearly
labelled exploratory arm and is never pooled with the primary linear arm's
results — they answer related but distinct questions (graded ranking versus
a discrete best-hypothesis point estimate) and their comparison is itself
part of the reported evidence, not a step toward a single blended metric.

The existing binary 1-vs-2 classifier and stacked reranker
(`run_stacked_reranker_benchmark.py`) are explicitly **not** extended or
reused in this protocol; they are trained/scoped for the 1-2 leak case, and
retrofitting them is out of scope here per the brief.

## Metrics — exact-support-match is not the sole headline metric

For both inference arms, both leak-magnitude regimes (reported separately),
and every separation class:

- **support precision, recall, and F1** (equivalently reportable as
  Jaccard index) between the predicted active-node set (top-`k` of the
  primary arm's ranking, or the secondary arm's point-estimate hypothesis)
  and the true `k`-node support;
- **leak-count absolute error** — trivially zero for the secondary arm
  (its search space is constrained to exactly `k` nodes) but meaningful for
  the primary arm if a count-thresholding rule is applied on top of the
  ranked output; reported regardless, to catch inference bugs rather than
  assumed zero;
- **graph-matched localisation distance** — minimum-cost bipartite matching
  (Hungarian algorithm) between predicted and true leak-node sets on graph
  distance, reporting mean and median matched distance; this is the
  multi-leak generalisation of the existing mean/median Top-1 graph-distance
  metric;
- **inspection-budget coverage** — fraction of the true support contained
  within the Track (a) and Track (b) inspection budgets (Section
  "Candidate-set sparsity" above), reported for both tracks, never pooled;
- **within-hop coverage** — within-1/2/3-hop success per matched true leak,
  using the same bipartite matching as the distance metric;
- **total leak-rate error** — absolute difference between summed predicted
  active-node rates and the true total injected rate (`3e-5 m^3/s` under the
  primary regime; the scenario's realised total under the secondary regime);
- ambiguity/identifiability diagnostics (rank, effective rank, condition
  number, column coherence), reused from B1's definitions, reported per
  sensor design.

Residual norm remains a supporting diagnostic only, never a sufficient
localisation claim, per `PROJECT_GUIDE.md`'s metric hierarchy.

## Unconditional reporting requirement

Identical in form to Protocol B1: for every (size, sensor tier, leak count,
magnitude regime, inference arm) combination, report hydraulic-completion
rate (from Protocol A), conditional localisation success given valid
generation, and end-to-end success (their product). Networks that failed
generation or sensitivity-eligibility in Protocol A remain end-to-end
failures here, in the denominator, never dropped.

## Calibration/test split

Reused verbatim from Protocol B1/Phase 3's grouped discipline: 13 calibration
and 12 untouched test scenarios per (size, seed, leak_count, sensor_tier,
magnitude_regime) configuration, calibration selections frozen and hashed
before test data are read. The primary linear arm's lambda/model selection
uses calibration scenarios only, exactly as B1 defines. The secondary
combinatorial arm has no free parameters to select (its shortlist-size rule
and tie-break order are fixed above, not calibration-tuned), so it is
evaluated directly on both calibration and test scenarios with no selection
step; this asymmetry — one arm calibration-tuned, one arm parameter-free — is
recorded explicitly in the output schema rather than left implicit.

## Cross-seed synthesis and uncertainty

Reused verbatim from Protocol B1/Phase 3: seed-level results first, pooled
estimates secondary, 5,000 deterministic percentile-bootstrap resamples of
complete seeds, seed-clustered 95% intervals, forest plots per metric. The
same-seed-across-size pairing finding documented in Protocol B1's
`seed_pairing_audit.md` (road-node-selection prefix nesting only, not a
full-network paired design) applies unchanged here and is referenced, not
re-derived.

## Failure and exclusion rules

- All configurations expected under the calibration/test split contract
  remain in denominators, including those excluded because their parent
  (size, seed) cell was not B-eligible in Protocol A.
- `sparsity_strained` configurations remain in every denominator and are
  never excluded or reweighted; they are flagged, not dropped.
- Nonfinite predictions are failures, never zeros or successes.
- Combinatorial enumeration that exceeds the frozen shortlist bound is a
  contract violation, not a silent truncation: if a bounded shortlist somehow
  fails to bound the enumeration (implementation defect), the affected case
  is retained as `enumeration_bound_violated` and investigated, not fixed
  post hoc by changing the threshold on already-generated results.
- Missing configuration results are not mean-imputed.
- NNLS/Positive Ridge solves failing the frozen Gate 1 acceptance contract
  are retained as invalid attempts, never silently re-run or excluded.

## Output boundary

All new experimental evidence is confined to
`results/next_phase/multi_leak_exploratory_v1/`. Nothing under
`data/current/`, `results/current/`, `docs/archive/frozen_validation/`, or any
other existing evidence package — including Protocol A's or Protocol B1's own
output directories — may be modified. This protocol reads Protocol A's outputs
and references Protocol B1's frozen conventions but writes only to its own
directory.

## Expected outputs

1. `protocol_snapshot.yaml`;
2. `source_manifest.json`;
3. `configuration_manifest.csv` (size, seed, leak_count, sensor_tier,
   magnitude_regime, B-eligibility, sparsity_strained flag);
4. `scenario_manifest.csv` (including separation class and minimum pairwise
   distance per scenario);
5. `calibration_selections.csv` (primary linear arm only) plus a hash
   snapshot written before test;
6. `primary_arm_test_results.csv`;
7. `secondary_arm_test_results.csv`;
8. `oracle_diagnostics.csv`;
9. `candidate_scaling_tracks.csv` (Track (a)/(b), never pooled);
10. `ambiguity_diagnostics.csv`;
11. `separation_stratified_summary.csv`;
12. `magnitude_regime_comparison.csv` (primary vs. secondary, never pooled);
13. `unconditional_success_summary.csv`;
14. `seed_level_summary.csv`;
15. `pooled_summary.csv`;
16. `cross_seed_contrasts.csv`;
17. `failure_manifest.csv`;
18. forest plots, separation-class heatmaps, and magnitude-regime comparison
    figures in `figures/`;
19. `MLE_READOUT.md`;
20. `mle_summary.json`;
21. `artifact_manifest.json`;
22. `reproduction_audit.json` after a clean temporary reproduction.

## Stage gates

1. Protocol A must have a closeout or explicit no-go decision, and
   `b_eligibility_manifest.csv` must exist and be hashed, before this
   protocol's generation begins.
2. Protocol and source hashes, including the frozen bounded-enumeration
   design above, must exist before scenario generation.
3. All expected configuration attempts (including those excluded for
   B-ineligibility) must be manifested before calibration selection.
4. Calibration selections (primary arm) must be written and hashed before
   test data are read by evaluation code.
5. Test evaluation must complete, for both arms, before oracle rows are
   generated.
6. Seed-level tables must exist before pooled synthesis.
7. Clean reproduction and tests are required before closeout.

This protocol does not gate any further-numbered protocol; it is the current
terminal exploratory step of the node-sensor-leak scaling initiative.

## Claim boundary

This protocol can support exploratory, descriptive evidence about whether
support-recovery quality, inspection burden, and leak-separation effects
degrade, hold, or partially recover under three-to-five simultaneous
synthetic leaks, restricted to the controlled, zero-elevation, steady-state,
known-leak-count, residual-measurement families and (size, seed) cells
defined above. It is explicitly exploratory rather than confirmatory: the
secondary combinatorial-refinement arm is new, first-run logic, not a
previously validated method, and a negative or partial result does not
indicate a defect in the protocol. It does not establish field, SCADA,
real-elevation, absolute-pressure, pressure-dependent-leak, transient,
multiple-source, or operational generalisation; it does not establish
unknown-leak-count inference, which remains a separate, later, and
separately gated workstream; and it does not revise or supersede Protocol
B1's confirmatory one/two-leak conclusions. Like B1, it uses only Protocol
A's densification-tier cells, not the large-scale (150-700 node) tier, and
carries forward the same unresolved mid-year-report limitations B1 does
(structural underdetermination, synthetic leak/demand/sensor data, and the
absent stored-elevation, pump/valve/tank, control, transient, and
pressure-dependent-demand/leakage components).
