# Node-Sensor-Leak Scaling Protocol — Confirmatory (1-2 Leaks)

**Protocol ID:** `node_sensor_leak_scaling_confirmatory_v1`
**Status:** preregistered before scenario generation or result inspection
**Baseline commit:** `3d79d1b2384824810047f796ba6efefa149c7897` (`Github CI Update`)
**Output boundary:** `results/next_phase/node_sensor_leak_scaling_confirmatory_v1/`
**Dependency:** uses only cells that Protocol A
(`node_sensor_density_scaling_v1`) certifies as **B-eligible** in
`b_eligibility_manifest.csv`. This protocol may not begin generation until
Protocol A has a closeout or explicit no-go decision, including a possibly
partial per-cell outcome.

## Scientific question

Do the grouped calibration/test evaluation conclusions from Phase 0/3 hold
across a densified 45-90 node grid, and does node-count scaling interact with
sensor design (a fixed absolute sensor count versus a density-tracking sensor
count) and leak count (one versus two simultaneous leaks)? This is
confirmatory evidence, not a tuning phase: it reuses the existing frozen
inverse machinery unchanged so its results are comparable to Phase 0 and
Phase 3, not a new method study.

## Note on the inverse-machinery source (correction to the initial brief)

The initial scoping for this protocol described reusing "Ridge/LASSO/Elastic
Net, NNLS/Positive Ridge, candidate-rule grid, and lambda-selection rules
exactly as Phase 3 defines them." Having read the actual frozen contracts,
this is only half accurate and is corrected here rather than silently
resolved:

- **Ridge, positive LASSO, positive Elastic Net**, their shared 80-value
  log-spaced lambda grid (`1e-10` to `1e3`), the four calibration selection
  rules (`residual_minimum`, `L-curve`, `graph_primary`,
  `coverage_burden_primary`), and the candidate-rule grid (fixed Top-k
  `1,3,5,10,15,20`; cumulative mass `0.80,0.90,0.95`; `0.98`-correlation
  ambiguity expansion) **are** defined by Phase 3 (`EVALUATION_PROTOCOL.md`
  section "Regularisation selection" / "Candidate-set uncertainty", reused
  verbatim by `cross_seed_generalisation_v1`) and are reused verbatim below.
- **NNLS and Positive Ridge are not defined anywhere in the Phase 3
  contract.** Their frozen objective, solver implementation, ten-row lambda
  grid, numerical-diagnostic contract, and selection order are instead
  defined by the later and currently authoritative
  `numerically_verified_topology_prior_replication_v1` protocol. This
  protocol reuses that contract verbatim for NNLS and Positive Ridge, since
  it is the current numerically-validated authority for those two methods
  (`VALIDATION_CONTRACTS.md`'s combined sequence table); the historical
  Phase 4 bounded-TRF implementation of these objectives remains numerically
  invalidated and is not used here.

## Frozen source and input provenance

| Input | SHA-256 |
| --- | --- |
| `scripts/research_pipeline/sensor_placement.py` | `4c10500f98c03559bb5929e9e3da5ad094104e4523330a604239c26c2f5c571b` |
| `scripts/research_pipeline/research_analysis.py` | `ec3d6927e7f37a928681f54d02307574e2ad73a8be894d463d67a07c8294b5b9` |
| `scripts/build_evaluation_protocol.py` | `c4c1943cc4f2aa635530631d851253dd88777fcbbe89ea6c7cbca803136ca8d4` |
| `scripts/run_phase3_cross_seed_validation.py` | `d2059983271f45b95e378ecedc74049e1c466128e0ecfcc84b5b2a31c21082b0` |
| `forward-model-refined/core/solver.py` | `bb863322df76d3c4e4b829c72608e61aa048ce5e863f2bca2a4b79525cb1a73f` |
| `forward-model-refined/core/hydraulics.py` | `55caaebfbab6f0b61d31e0e02a4b070dd90632995c6e8c3921fa623d28b9931d` |
| `forward-model-refined/core/sensitivity.py` | `e464561b6edb95dbb6c2504fc0008d785f75ba04a4d92cfadd10d085e2b24837` |
| `requirements-lock.txt` | `017d5d67b245ec19260f7f2502e46ac41db8436000aa571785584170f4c18406` |

Plus Protocol A's frozen inputs and every hash in
`b_eligibility_manifest.csv`, read-only. No hydraulic network is regenerated
here; this protocol consumes Protocol A's already-generated networks and
all-candidate-node sensitivity matrices for B-eligible cells only.

## Pinned environment

CPython 3.12.10, NumPy 2.0.0, SciPy 1.14.0, NetworkX 3.6.1, pandas 2.2.2,
Matplotlib 3.9.0, scikit-learn 1.5.1, per `requirements-lock.txt` — the same
primary environment as Protocol A.

## Frozen seed list

No new seeds. This protocol uses exactly the ten seeds frozen by Protocol A
(`20260801`-`20260810`), restricted to whichever (size, seed) cells are
B-eligible.

## Network and sensor-design contract

**Sizes:** the same ten-point densification grid as Protocol A (45, 50, 55,
60, 65, 70, 75, 80, 85, 90), restricted per-cell to B-eligibility. No size is
dropped wholesale on account of some seeds failing at that size; each
(size, seed) cell is evaluated on its own eligibility. **This protocol does
not consume Protocol A's large-scale tier (150-700 nodes)** — that tier's
sensor/candidate-table formulas are not validated at that scale and
extending B1-style analysis to it is left as a future decision (see Protocol
A's "Large-scale tier" section).

**Leak count:** 1 and 2, applied identically at every eligible size — never
gated to a subset of sizes, to avoid confounding leak-count effects with size
effects.

**Sensor tiers (open decision 4 resolved), both applied at every eligible
size:**

| Tier | Rule | n45 | n50 | n55 | n60 | n65 | n70 | n75 | n80 | n85 | n90 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| F (fixed) | 12 at every size | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 | 12 |
| D (density) | `max(8, round(0.20 * n))` | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 |

Tier F and Tier D coincide at n60 (both 12), which is expected and acceptable
per the brief. Rounding uses round-half-up.

**Leak-candidate table (generation-time eligible-leak universe) — derived,
not one of the six asked open decisions; flagged for review:** to keep
continuity with the existing sensor-density grid's empirical relationship
between node count and candidate-table size (n45→15, n60→16, n75→20,
n100→25, n150→36; linear fit `15 + 0.2*(n-45)` reproduces all five anchor
points to within one node and is exact at n150), this protocol uses:

| Size | 45 | 50 | 55 | 60 | 65 | 70 | 75 | 80 | 85 | 90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Candidate count | 15 | 16 | 17 | 18 | 19 | 20 | 21 | 22 | 23 | 24 |

Both true leak locations and the localisation candidate/shortlist universe
are drawn from this table, excluding node 0.

**Sensor placement algorithm — the topology-aware placement rule, frozen and
documented:** `choose_spread` in `scripts/research_pipeline/sensor_placement.py`
(the `topology_spread` placement class), applied fresh to each B-eligible
network at each tier's count (Protocol A's provenance-only 12-sensor
generation-time placement is not reused for analysis, exactly as Phase 3
recomputed sensor sets downstream of one generated hydraulic network):

1. node 0 is excluded from eligible candidates (`eligible_sensor_candidates`);
2. the first sensor is the eligible node with maximum degree, ties broken by
   lowest node ID;
3. each subsequent sensor is chosen greedily to maximise
   `(min_graph_distance_to_selected, degree, tiny_seeded_jitter, -node_id)`
   in that lexicographic order;
4. the tie-breaking jitter is drawn from its own frozen substream,
   `numpy.random.default_rng(network_seed + sensor_count * 997)` — this is
   the exact, already-implemented substream derivation, not a new rule
   invented for this protocol;
5. output is sorted ascending.

This is deterministic given `(network, sensor_count, network_seed)` and is
recomputed independently for Tier F and Tier D at every size.

## Calibration/test split contract

Reused verbatim from Phase 3's grouped discipline (`cross_seed_generalisation_v1`):

- 13 labelled calibration scenarios and 12 untouched test scenarios per
  (size, seed, leak_count, sensor_tier) configuration;
- leak locations sampled without replacement from the frozen candidate table
  for that size, matching the configuration's leak count;
- clean residual measurements and a grouped scenario-noisy view at relative
  noise scale `1e-3`;
- nominal leak-rate jitter `Normal(1, 0.08)`, truncated below at zero;
- calibration and test use separate deterministic random substreams;
- every scenario and all measurement modes, solvers, lambdas, candidate
  rules, and oracle variants inherit one immutable group ID;
- generated test rows are not read by selection code until the corresponding
  calibration selections have been written and hashed.

Expected configuration count is `(B-eligible cells) x 2 leak counts x 2
sensor tiers`, up to 100 x 2 x 2 = 400 if every Protocol A cell were
B-eligible; the realised count is contingent on Protocol A's closeout and
must be reported exactly, not assumed.

## Frozen inverse-policy contract

**Ridge / positive LASSO / positive Elastic Net** (Phase 3 contract, reused
verbatim): 80-value log-spaced lambda grid, `1e-10` to `1e3`. Four deployable
calibration selections per (configuration, model, measurement mode):
`residual_minimum`; `L-curve` corner; `graph_primary` (order: minimise mean
Top-1 graph distance, maximise within-2-hop success, maximise Top-5 complete
support, minimise mean candidates to complete support, ascending lambda);
`coverage_burden_primary` at Top-5 target `0.80` (order: target satisfaction,
minimise p90 burden, minimise mean burden, minimise mean graph distance,
ascending lambda). `calibration_infeasible` configurations get no deployable
test row; a retrospective test-best `graph_primary` lambda is computed
separately as `oracle_diagnostic`, `is_deployable=false`.

**NNLS / Positive Ridge** (`numerically_verified_topology_prior_replication_v1`
contract, reused verbatim): common-scaled objective
`min_{x>=0} ||A_s x - y_s||_2^2 [+ lambda ||x||_2^2]` with
`s_A = ||A||_F / sqrt(m p)`. Ten-row shared lambda grid: `0, 1e-12,
3.1622776602e-11, 1e-9, 3.1622776602e-8, 1e-6, 3.1622776602e-5, 1e-3,
3.1622776602e-2, 1`. NNLS uses zero penalty only; Positive Ridge uses all ten
rows. Production solver is SciPy's dedicated `nnls` on the augmented system,
`maxiter = max(10000, 50*p)`, no warm start/retry/fallback, finite
non-negative output required. Selection order: minimise mean Top-1 graph
distance; maximise within-2-hop success; maximise Top-5 complete support;
minimise original-system residual norm; minimise effective support size;
smaller lambda. Frozen Gate 1 acceptance thresholds (primal/stationarity/
dual/complementarity/projected-gradient, each normalised, `<=1e-8`;
protocol objective gap `<=1e-10` against the independent BVLS reference,
`tol=1e-14`) apply to every solve before it may be reported as valid; a
solve failing Gate 1 is retained as an invalid attempt, never silently
dropped, exactly as the topology-prior protocol's primary test retained its
two KKT failures.

Unrestricted Ridge is not run here; it was a diagnostic comparator specific
to the graph-prior question and is out of scope for this protocol.

## Candidate-set policy

**Layer 1 — calibration-selected candidate-rule grid, reused verbatim from
Phase 3:** fixed Top-k for `k` in `1, 3, 5, 10, 15, 20`; cumulative positive-
score mass `0.80, 0.90, 0.95`; sensitivity ambiguity expansion at absolute
column correlation `0.98` from Top-1/3/5 seeds. Calibration selects the
lowest-burden feasible rule at targets `0.80` and `0.90` using Phase 3's exact
tie-break order (p90 count, mean count, mean graph error, frozen rule order).
Infeasible targets remain infeasible; test-best rules are oracle diagnostics
only.

**Layer 2 — two parallel, never-pooled descriptive tracks, per the brief,
reported directly without calibration selection and never averaged together:**

- **Track (a), fixed:** Top-10, at every size and sensor tier, for
  continuity with the existing canonical n45/12-sensor benchmark's Top-10
  reporting convention.
- **Track (b), density-scaled — derived, not one of the six asked open
  decisions; flagged for review:** `k = max(10, round(0.22 * n))`.

| Size | 45 | 50 | 55 | 60 | 65 | 70 | 75 | 80 | 85 | 90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Track (b) k | 10 | 11 | 12 | 13 | 14 | 15 | 17 | 18 | 19 | 20 |

Both tracks always sit strictly below that size's leak-candidate table count
(15-24), preserving a non-degenerate shortlist. Track (b) is deliberately
distinct from Layer 1's calibration-selected Top-k rungs: it answers "does a
fixed absolute inspection budget degrade as the network grows, versus one that
scales with it," a purely descriptive size-scaling question, not a deployable
selection claim.

## Metrics

Full existing localisation hierarchy, reused verbatim:

- mean and median graph distance; within-1/2/3-hop success; Top-3 and Top-5
  support coverage; exact support recovery with leak-count correctness;
  geographic error where coordinate quality permits; inspection burden;
  residual norm as a supporting diagnostic only.

Ambiguity/identifiability diagnostics, reported for **every** sensor design
(both tiers, at every size), not only where an issue is suspected:

- sensitivity matrix rank and effective rank;
- condition number;
- pairwise absolute column-correlation distribution (column coherence);
- `0.98`-threshold ambiguity-family size.

### Unconditional reporting requirement

For every (size, sensor tier, leak count) combination, report exactly three
numbers, never only the conditional one:

1. **hydraulic-completion rate** — the B-eligibility rate for that size from
   Protocol A's `b_eligibility_manifest.csv`;
2. **conditional localisation success** — the localisation success rate
   given valid generation (i.e., among B-eligible cells only);
3. **end-to-end success** — the product of (1) and (2).

A network that failed generation or sensitivity-eligibility in Protocol A is
an end-to-end failure here, counted in the denominator of (3), never
silently dropped from this protocol's tables.

## Cross-seed synthesis and uncertainty

Reused verbatim from Phase 3: every metric reported first by seed; pooled
case-level estimates are secondary. Uncertainty uses 5,000 deterministic
percentile-bootstrap resamples of complete seeds, stable bootstrap seed
derived from protocol ID and metric key, all rows from a sampled seed
travelling together. Report seed-level estimates and denominators, pooled
estimate, seed-clustered 95% interval, sample variance/standard deviation
between seed estimates, number/fraction of seeds with the same contrast
direction, and calibration feasibility/test-transfer counts. Forest plots
display every seed and the pooled interval; heatmaps may show
configuration-level results but cannot replace forest plots.

### Same-seed-across-size pairing: explicitly checked, not assumed

Per the brief's explicit instruction, the generator's actual behaviour was
read before assuming pairing. `farthest_point_nodes` (the greedy road-node
selector used before target-size reduction) initialises
`numpy.random.default_rng(seed)` fresh per call and consumes it in a strictly
incremental, greedy order whose per-step candidate scoring does not depend on
the requested `target_nodes` value — only the loop's stopping point differs.
For a fixed seed and source node, this means the selected road-node sequence
for a smaller target size **is** a deterministic prefix of the sequence for a
larger target size at that specific stage.

This prefix property does **not** propagate further, however. Pipe diameter,
material, and roughness assignment consumes a separate top-level
`numpy.random.default_rng(seed)` stream (`generate_map_network`, distinct
from the node-selection stream) over an edge/node iteration order that
differs in length and content across sizes, so it diverges immediately once
graph size differs. Sensor selection (`choose_sensor_nodes`) and this
protocol's own `choose_spread` placement each use their own
`seed`-plus-offset substreams evaluated over that size's own node set, which
also differs across sizes. A seed-`S`, size-45 network is therefore **not** an
induced subgraph of the seed-`S`, size-60 network once pipe attributes,
demand tables, and candidate/sensor selections are included.

**Conclusion, applied to this protocol:** reusing the same base seed value
across different sizes is a coincidentally shared RNG seed for every stage
except the underlying road-node draw, not a statistically paired or blocked
design. Cross-seed synthesis therefore treats seed as the sole clustering
unit, exactly as Phase 3 did, and does not claim or exploit any cross-size
matching. This finding is recorded once here and referenced, not
re-derived, by Protocol B2.

## Failure and exclusion rules

- All configurations expected under the calibration/test split contract
  remain in denominators, including those excluded entirely because their
  parent (size, seed) cell was not B-eligible in Protocol A.
- Nonfinite predictions are failures, never zeros or successes.
- A solver exception is retained with model, lambda, configuration ID,
  exception type, and message.
- Test rows are never excluded using residual size or localisation outcome.
- A failed calibration selection produces no deployable test estimate for
  that policy and is counted as calibration infeasibility.
- Missing configuration results are not mean-imputed.
- NNLS/Positive Ridge solves failing the frozen Gate 1 acceptance contract
  are retained as invalid attempts with their failing diagnostic, never
  silently re-run or excluded.
- Material-label nondeterminism (Phase 2's known finding) is nonhydraulic
  only if the complete hydraulic projection is identical; both full and
  hydraulic hashes are recorded.

## Output boundary

All new experimental evidence is confined to
`results/next_phase/node_sensor_leak_scaling_confirmatory_v1/`. Nothing under
`data/current/`, `results/current/`, `docs/archive/frozen_validation/`, or any
other existing evidence package — including Protocol A's own output directory
— may be modified. This protocol reads Protocol A's outputs but writes only to
its own directory.

## Expected outputs

1. `protocol_snapshot.yaml`;
2. `source_manifest.json`;
3. `configuration_manifest.csv` (size, seed, leak_count, sensor_tier,
   B-eligibility carried from Protocol A);
4. `sensor_selection.csv` (per tier, per size, per seed);
5. `scenario_manifest.csv`;
6. `calibration_selections.csv` plus a hash snapshot written before test;
7. `test_results.csv`;
8. `oracle_diagnostics.csv`;
9. `candidate_results.csv` (Layer 1, calibration-selected grid);
10. `candidate_scaling_tracks.csv` (Layer 2, fixed-10 vs. density-scaled,
    never pooled);
11. `ambiguity_diagnostics.csv` (every sensor design);
12. `unconditional_success_summary.csv` (hydraulic-completion x conditional x
    end-to-end, per size/tier/leak-count);
13. `seed_level_summary.csv`;
14. `pooled_summary.csv`;
15. `cross_seed_contrasts.csv`;
16. `seed_pairing_audit.md` (the prefix-nesting finding above, machine-checked
    against the actual generated node sets);
17. `failure_manifest.csv`;
18. forest plots and configuration heatmaps in `figures/`;
19. `NSLSC_READOUT.md`;
20. `nslsc_summary.json`;
21. `artifact_manifest.json`;
22. `reproduction_audit.json` after a clean temporary reproduction.

## Stage gates

1. Protocol A must have a closeout or explicit no-go decision, and
   `b_eligibility_manifest.csv` must exist and be hashed, before this
   protocol's generation begins.
2. Protocol and source hashes must exist before scenario generation.
3. All expected configuration attempts (including those excluded for
   B-ineligibility) must be manifested before calibration selection.
4. Calibration selections must be written and hashed before test data are
   read by evaluation code.
5. Test evaluation must complete before oracle rows are generated.
6. Seed-level tables must exist before pooled synthesis.
7. Clean reproduction and tests are required before closeout.

Protocol B2 may read this protocol's frozen inverse-machinery contract and
candidate-table convention for reference, but must not begin its own
generation until this protocol has a closeout or explicit no-go decision.

## Claim boundary

This protocol can support cross-seed, cross-size, cross-sensor-tier transfer
claims for the controlled synthetic, zero-elevation, steady-state, one- and
two-leak, fixed-withdrawal, residual-measurement families defined above,
restricted to the (size, seed) cells Protocol A certified as B-eligible. It
does not establish field, SCADA, real-elevation, absolute-pressure,
pressure-dependent-leak, transient, multiple-source, or operational
generalisation, and it does not extend to three or more simultaneous leaks —
that is Protocol B2's separate, exploratory scope. It carries forward, from
Protocol A's mid-year-report cross-reference table, every "No" row unresolved:
this protocol diagnoses sensor design (Tier F vs. D) but does not resolve
structural underdetermination, does not use real leak/demand/sensor data, and
does not add stored elevations, pumps, valves, tanks, controls, transients,
pressure-dependent demand/leakage, or multiple fixed-head boundaries.
