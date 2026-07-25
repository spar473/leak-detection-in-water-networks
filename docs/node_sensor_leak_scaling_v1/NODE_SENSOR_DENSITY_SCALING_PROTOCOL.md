# Node-Sensor Density Scaling Protocol — Generation & Stability

**Protocol ID:** `node_sensor_density_scaling_v1`
**Status:** preregistered before controlled network generation or result inspection
**Baseline commit:** `3d79d1b2384824810047f796ba6efefa149c7897` (`Github CI Update`)
**Output boundary:** `results/next_phase/node_sensor_density_scaling_v1/`
**Role:** Protocol A of a three-protocol node-sensor-leak scaling initiative. Gates
Protocol B1 (`node_sensor_leak_scaling_confirmatory_v1`) and Protocol B2
(`multi_leak_exploratory_v1`), which may not begin generation until this protocol
closes with a documented outcome.

## Scientific question

Does hydraulic generation and solver convergence hold across a densified
45-90 node grid, across independently generated seeds and across two named
initialization policies? Does a size step smaller than Phase 2's 15-node
increments reveal a smoother degradation curve than Phase 2's single
n75-to-n90 cliff, and does flow-derived initialization remain a robust
recovery intervention when repeated on genuinely independent topologies at
these sizes?

This protocol also carries a second, explicitly separate question added
after the initial scoping pass: does the same flow-derived recovery
intervention transfer to genuinely real-DMA-scale networks (a few hundred
nodes), not merely to a finer grid inside the range Phase 2 already probed?
The mid-year report's stated limitation — "generalisation is also bounded by
hydraulic convergence: cross-seed inverse experiments completed for the
smaller successful network families but failed to generate the full local
sensitivity set for every 100- and 150-node case" — is the limitation this
protocol's large-scale tier is designed to re-test with the flow-derived
intervention in force from the start, rather than only after failure, as
Phase 3 tested it. See "Large-scale tier" below.

This protocol diagnoses the unchanged local equation and numerical backend at
finer size resolution than Phase 2 and across independent seeds, as Phase 3
did for the historical n45-n150 grid. It does not modify the hydraulic
equations, and it does not select sensors: sensor choice does not affect the
forward hydraulic solve, only which rows of the sensitivity matrix are read
downstream. One all-candidate-node sensitivity matrix is generated per
(size, seed) cell that reaches sensitivity-eligibility; sensor tiers are
applied to that matrix downstream in Protocol B1.

## Relationship to the mid-year report's technical difficulties

This protocol targets one specific documented limitation directly (local
solver scalability and cross-seed sensitivity-generation failure at n100/
n150) and leaves the others explicitly untouched. For traceability, every
limitation named in the mid-year report is classified here:

| Mid-year limitation | Addressed by this initiative? |
| --- | --- |
| Local solver convergence/scalability at n100+; failed sensitivity columns at scale | Yes — this protocol's core question, extended by the large-scale tier |
| Sensor layout treated as fixed (12 sensors) rather than designed | Partially — Protocol B1's Tier F/D comparison, not this protocol |
| Correlated columns / structurally underdetermined inverse problem | No — diagnosed, not resolved, by B1's ambiguity metrics; not a generation question |
| Synthetic/hypothetical leaks, demands, sensor layouts | No — out of scope for all three protocols; still synthetic |
| No stored elevations, pumps, valves, tanks, controls, transients | No — the local solver equations are explicitly unchanged here |
| Pressure-dependent demand/leakage; multiple fixed-head boundaries | No — out of scope for all three protocols |
| Local-linearity mismatch under changed perturbation step/demand state | No — a separate robustness question, not retested here |
| EPANET matched-equation results are an upper bound, not retroactive validation of the failed local pipeline | Acknowledged — this protocol's own EPANET cross-check is a diagnostic classification, not a validation claim; see "Claim boundary" |

Protocol B1's claim boundary carries the corresponding "no" rows forward
explicitly rather than repeating this full table.

## Frozen source and input provenance

| Input | SHA-256 |
| --- | --- |
| `scripts/generate_realistic_map_network.py` | `925ddcfb943a753d5d5af7bceb7f238f89816444396ce68eb4fe3959147558e0` |
| `forward-model-refined/core/solver.py` | `bb863322df76d3c4e4b829c72608e61aa048ce5e863f2bca2a4b79525cb1a73f` |
| `forward-model-refined/core/hydraulics.py` | `55caaebfbab6f0b61d31e0e02a4b070dd90632995c6e8c3921fa623d28b9931d` |
| `forward-model-refined/core/sensitivity.py` | `e464561b6edb95dbb6c2504fc0008d785f75ba04a4d92cfadd10d085e2b24837` |
| `scripts/validate_external_hydraulics.py` | `b434eb4d0817ac1b8c2a595f74878b4bcb146ac9b4be61721c717664cb3f9840` |
| `requirements-lock.txt` (primary environment) | `017d5d67b245ec19260f7f2502e46ac41db8436000aa571785584170f4c18406` |
| `requirements-external-validation.lock.txt` (EPANET sub-environment) | `6b9e91812da51c582d06f481ab953ea7aaaa681dbc8dfbd5aa471edbdf0668e0` |

Local GIS snapshot `data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/`
(unchanged since Phase 2/3; individually re-hashed for this protocol):

| File | SHA-256 |
| --- | --- |
| `water_fittings_nodes.geojson` | `8fcf500853257f9221840fb0e784425cd37f6aa4f16e138078de702765a3e35e` |
| `water_hydrants.geojson` | `c3f959b9c8b6cde48d5a42382934f445ff5179f543094051192eb5c00b5a39a0` |
| `water_pipes.geojson` | `a73a8df25d5a3b43f1d6a86b1cfeffa72f20c1cf540f39e7de1b8ea9787b0e2d` |
| `water_reservoirs_tanks.geojson` | `56e089f65c72394fdad5da1a5514b4167a4ee72c09b01dcf2fed938065d25e25` |
| `water_valves.geojson` | `9556e4014197e6042f3999b91c087f7f9ab1404702b3f8825fbd092aaea76160` |

No live GIS, OSM, or fallback network generation is permitted. These five hashes
must be copied into the generated `network_manifest.csv`.

## Pinned environment

Primary controlled-scaling environment: CPython 3.12.10, NumPy 2.0.0, SciPy
1.14.0, NetworkX 3.6.1, pandas 2.2.2, Matplotlib 3.9.0, scikit-learn 1.5.1, per
`requirements-lock.txt`.

Independent-engine sub-environment (Phase 2E-style EPANET diagnostic only):
CPython 3.12.13, NumPy 2.5.1, SciPy 1.18.0, NetworkX 3.6.1, pandas 3.0.3,
Matplotlib 3.11.0, WNTR 1.5.0, per `requirements-external-validation.lock.txt`.
This is the same isolated sub-environment Phase 1/2 used; it is not the primary
environment for controlled generation.

## Frozen seed list

Ten new network seeds, frozen before generation, distinct from every seed
already used anywhere in this repository for network or scenario generation
(`20260606`, `20260609`, `20260613` [a GIS-snapshot directory date, not a
seed], `20260630`, `20260701`, `20260702`, `20260708`, `20260710`, `20260711`,
`20260713`, `20260718`, `20260721`-`20260725`; confirmed by repository-wide
search before selection):

```text
20260801, 20260802, 20260803, 20260804, 20260805,
20260806, 20260807, 20260808, 20260809, 20260810
```

Every stochastic substream is derived deterministically from protocol ID,
network seed, network size, role, and case index, following Phase 3's
substream-derivation convention. Sequential reuse of one random-number
generator across roles is prohibited.

## Controlled network-generation contract

**Open decision 1 resolved:** the primary size sequence, frozen at ten points,
step 5:

```text
45, 50, 55, 60, 65, 70, 75, 80, 85, 90
```

This is a full factorial with the seed list: 10 sizes x 10 seeds = 100
independently generated networks, each generated once. Unlike Phase 2 (one
seed reused across all seven sizes), every (size, seed) cell here is a
genuinely independent topology draw, matching Phase 3's convention of treating
seed as the statistical clustering unit.

Frozen generator settings, otherwise identical to Phase 2's exact contract:

- data source: `local-gis-snapshot`;
- local snapshot: `data/previous_generated/map_backed_titahi_bay_20260613/raw_gis`;
- target nodes: the controlled size;
- target pipes: generator default, approximately 1.35 times node count;
- sensor count: 12 for every size (generated for provenance only; not read by
  this protocol's cases or convergence analysis);
- leak-candidate count: 10 for every size (generated for provenance only; not
  read by this protocol's cases);
- population equivalent: 270;
- demand/leak window: 14 days;
- generated true-leak count: 2 (provenance only);
- target leakage fraction: 0.08;
- candidate rate bounds and median: 0.002, 0.08, and 0.018 L/s;
- HTML output: disabled;
- online fallback: prohibited.

Each generated graph must be connected, contain source node 0, have positive
pipe lengths and diameters, and make every node source-reachable. A generation
failure is retained and closes that (size, seed) cell; the generator is not
rerun with a different seed. No size is dropped wholesale on account of one
cell's failure.

After generation and before hashing, absolute repository and output-directory
prefixes in generated UTF-8 JSON, CSV, and Markdown provenance fields are
replaced with the literal tokens `${REPOSITORY_ROOT}` and
`${NSDS_OUTPUT_DIR}`, exactly as Phase 2 defines this normalisation. It must
not change any numerical network, demand, pipe, topology, or validation value.

## Large-scale tier (real-DMA-scale; added after initial scoping)

**Rationale.** The frozen local GIS snapshot's largest connected water-graph
component is **770 nodes** (`largest_component_nodes: 770` out of
`raw_water_graph_nodes: 4547`, already recorded in the existing n100/n150
dataset cards under `data/current/sensor_density_full_scenario_grid_v1/`).
This means a network approaching real-DMA scale is reachable from the
existing frozen input without any live GIS query, well beyond the 45-90
densification grid and beyond the historical n150 ceiling. This tier is kept
**separate from, not blended into**, the 45-90 densification grid: it answers
a different question (does the intervention transfer to real scale at all)
rather than resolving the same size step more finely, and its convergence
statistics are never pooled with the densification grid's.

**Size list**, chosen with margin below the 770-node ceiling (avoiding the
generator's `intersections`-versus-`all_nodes` candidate-pool fallback
boundary, whose exact crossover point is not established for this snapshot):

```text
150, 250, 400, 550, 700
```

**Seed list:** the first five of the ten frozen seeds above —
`20260801, 20260802, 20260803, 20260804, 20260805` — not a new seed
allocation. Five seeds at five sizes deliberately matches Phase 3's exact
historical scale (25 networks), a scope already known to be executable in
this repository.

**Design:** full factorial, 5 sizes x 5 seeds = 25 independently generated
networks, each carrying the same eleven-case selection contract, both
initialization policies, and the same convergence/validity/failure-taxonomy
definitions as the densification grid, without modification. Total large-scale
denominator: 25 networks x 11 cases x 2 policies = **550 attempts**, reported
in every table alongside but never merged with the densification grid's 2,200
attempts. The same "no seed replacement, no silent retry, no size dropped
wholesale" rule applies identically here.

The sensitivity-eligibility pass and the B-eligibility rule (below) apply
identically to large-scale cells. **Protocols B1 and B2, as currently
drafted, consume only B-eligible cells from the 45-90 densification grid.**
Extending B1/B2-style sensor-tier and candidate-table analysis to large-scale
B-eligible cells is deliberately left as a follow-on decision, not resolved
here, because B1's Tier D sensor-density formula and candidate-table formula
were fit to the 45-150-node historical range and have not been validated at,
e.g., a 700-node extrapolation (Tier D alone would imply 140 sensors at
n700). This protocol generates and certifies large-scale eligibility; it does
not extend B1/B2's specific numeric formulas to that regime.

## Controlled case-selection contract

Reused verbatim from Phase 2, applied independently to each of the 100
densification networks and each of the 25 large-scale networks (135 networks
total):

For each network, sort all non-source nodes by (1) unweighted shortest-path
distance from source node 0, then (2) ascending node ID. For `m` non-source
nodes and quantile `q`, select index `floor(q * (m - 1))`. The five quantiles
are 0, 0.25, 0.50, 0.75, and 1.00, labelled `q00`, `q25`, `q50`, `q75`, and
`q100`. Each network has exactly eleven ordered cases:

1. `baseline`: no leak;
2. `single_q00` through `single_q100`: one selected node at `1e-5 m^3/s`;
3. `pair_q00_q100`, `pair_q25_q75`, `pair_q00_q50`, `pair_q50_q100`,
   `pair_q25_q100`.

Each node in a pair receives `1.5e-5 m^3/s`. Source compensation follows the
unchanged local solver.

## Solver and initialization policy contract

**Factors are size x seed x initialization policy only.** Sensor count and
tier are explicitly excluded as a factor in this protocol, per the scientific
question above.

Two initialization policies are run as separately preregistered,
separately reported arms — never blended into a best-of-either rate:

- **`zero_start` (primary/comparator arm):** Phase 2's unchanged baseline
  contract. All non-source initial heads are zero for every case.
- **`flow_derived` (intervention arm):** Phase 2's exact recovery
  intervention, recomputed independently for each of the eleven cases (not a
  baseline-to-perturbed warm start): compute the continuity-feasible
  pseudoinverse flow for that case's demand vector, then propagate initial
  heads with the existing tree head-propagation helper.

All other solver settings are Phase 2's unchanged frozen baseline contract,
reused verbatim:

- formulation: head unknowns at all non-source nodes;
- source/reference index: 0;
- head-loss equation: unchanged local Hazen-Williams implementation;
- backend: `scipy.optimize.root` with `method="hybr"`;
- residual supplied to MINPACK: non-source continuity divided by one global
  flow scale, floored at `1e-12`;
- `root_tolerance`: `1e-9`; project residual tolerance: `1e-6 m^3/s`;
- nominal `max_iterations`: 200; actual `maxfev`: `4000`;
- MINPACK finite-difference step, factor, and variable scaling: SciPy
  defaults;
- warm start across cases: disabled; continuation: disabled; retry: disabled;
- parallel case execution: disabled for the authoritative run.

Total densification-grid primary denominator: 10 sizes x 10 seeds x 11 cases
x 2 policies = **2,200 attempts**. The large-scale tier's separate 550-attempt
denominator (5 sizes x 5 seeds x 11 cases x 2 policies) uses this identical
solver and initialization contract, unmodified. Every attempt in both tiers
remains in its own denominator regardless of solver status; there is no seed
replacement, silent retry, or wholesale size drop, and the two tiers' rates
are always reported side by side rather than combined into one pooled rate.
Eligibility for downstream protocols is decided per individual network (see
"Eligibility rule for Protocol B" below), not per size, tier, or seed.

### Rescue analysis

Reported separately from the two primary arms: for every (size, seed, case)
triple where `zero_start` fails primary convergence, report whether
`flow_derived` succeeds on the identical case. Use Phase 2's exact
recovered-failures / lost-successes framing:

| Size | Zero-start failures | Recovered by flow-derived | Flow-derived-only failures (lost vs. zero-start) |
| --- | ---: | ---: | ---: |

A case is a "lost success" only if `zero_start` converges and `flow_derived`
on the identical case does not; this table must be produced even if empty at
every size.

## Convergence and validity definitions

Reused verbatim from Phase 2. An attempt has `primary_converged=true` only
when all conditions hold:

1. MINPACK reports `success=true`;
2. all final heads and flows are finite;
3. independently recomputed maximum absolute all-node continuity residual is
   no greater than `1e-6 m^3/s`;
4. absolute source-versus-non-source demand imbalance is no greater than
   `1e-12 m^3/s`;
5. independently recomputed maximum energy residual is no greater than
   `1e-10 m`.

The historical scaled-residual criterion of `1e-3` is retained only as
`scaled_residual_acceptable` and does not convert a backend failure into a
primary convergence success.

The first degraded size (reported separately per initialization policy) is
the smallest size with either: fewer than 90 of 100 primary cases converged at
that size across seeds (10 seeds x 11 cases - 1 baseline counted with the
others = 110 cases per size; threshold accordingly scaled to "fewer than 99 of
110"), or median function-evaluation count among converged perturbed cases at
that size at least twice the corresponding n45 median. This threshold is fixed
before any primary result is generated and is a study classification, not a
universal solver standard.

## Residual and scaling definitions

Reused verbatim from Phase 2:

```text
r_continuity = B q - d
raw_continuity_linf = max(abs(r_continuity))
raw_continuity_l2 = norm(r_continuity, 2)
flow_scale = max(sum(abs(d_non_source)), 1e-12)
scaled_continuity_linf = raw_continuity_linf / flow_scale
scaled_continuity_l2 = raw_continuity_l2 / flow_scale
r_energy = delta_head - local_head_loss(q)
```

## Failure taxonomy

Reused verbatim from Phase 2, applied independently within each initialization
policy. Each attempt is classified in this order: `generation_failed`,
`topology_disconnected`, `source_unreachable`, `exception`, `nonfinite_state`,
`optimizer_stagnation_status_4`, `optimizer_stagnation_status_5`,
`maximum_evaluations_status_2`, `step_tolerance_status_3`,
`continuity_residual_failed`, `energy_residual_failed`,
`source_balance_failed`, `success`, `unresolved_backend_failure`.

## Diagnostic persistence

Reused verbatim from Phase 2's diagnostic-persistence list (attempt ID,
evidence class, size, seed, case ID, initialization policy, support and
rates, termination status/message, `nfev`, initial/final heads and flows, raw
and scaled residuals, energy residual, evaluation history, MINPACK R-factor
diagnostics where finite, head/flow extrema, finite-state checks, demand
balance, source distance/bridge context, elapsed wall time, warnings and
exceptions), with `initialization_policy` and `network_seed` added as explicit
persisted fields since this protocol runs a full seed x size factorial rather
than one shared seed.

## Sensitivity-eligibility pass (dependency for Protocol B)

This is a separate, additional pass, run only on (size, seed) cells whose
`flow_derived` `baseline` case (case 1 of 11) reached `primary_converged=true`.
It is not part of the 2,200-attempt primary denominator above and uses a
different, already-frozen generation policy: Phase 3's exact sensitivity
generation contract.

1. Solve the no-leak baseline under `flow_derived` initialization (already
   computed in the primary pass; reused, not recomputed).
2. Warm-start each `1e-5 m^3/s` forward-difference column, for every
   non-source candidate node (all-node sensitivity matrix, not the
   provenance-only 10-row leak-candidate table), from the converged baseline
   heads, per Phase 3's frozen sensitivity contract.
3. Persist per-column status, residuals, and function-evaluation counts using
   the same convergence and validity definitions above.

If the `flow_derived` baseline fails, the cell is not sensitivity-eligible and
no columns are attempted; this is recorded as `hydraulic_generation_failed`
for that cell, not silently skipped.

### Eligibility rule for Protocol B (explicit)

A (size, seed) cell is **B-eligible** if and only if all three hold:

1. network generation succeeded (connected, source-reachable, node 0 present,
   positive lengths/diameters);
2. the `flow_derived` no-leak `baseline` case reached `primary_converged=true`;
3. every one of that network's all-candidate-node finite-difference
   sensitivity columns reached `primary_converged=true` under the
   sensitivity-eligibility pass.

A cell that fails any condition is `hydraulic_generation_failed` for Protocol
B. It remains in the expected-network denominator for both this protocol and
every downstream Protocol B1/B2 configuration at that (size, seed); it is
never dropped, replaced with an easier network, or substituted with a
different seed. `zero_start`-only failures do not by themselves affect
B-eligibility, since `flow_derived` is the frozen downstream generation
policy (matching Phase 3's precedent); `zero_start` results remain the primary
comparator arm reported above regardless of B-eligibility.

Protocol B1 and B2 use only B-eligible cells and must report, for every
(size, seed) cell attempted, whether it was B-eligible, exactly as Phase 3
retained its 13 failed generation attempts in the denominator rather than
silently restricting to the successful subset.

## Independent-engine diagnosis (optional; open decision 2 resolved)

**Scope:** a fixed representative subset, not the full grid — three
densification sizes (45, 65, 90: minimum, an interior representative point,
and maximum) plus one large-scale-tier size (700: the tier's ceiling, chosen
because it is the most diagnostic point for "does EPANET still converge
where the local solver is under the most real-scale stress") x the first two
frozen seeds (`20260801`, `20260802`) x all eleven cases = 4 sizes x 2 seeds
x 11 cases = **88 fixed case attempts**. This fixed selection does not depend
on local outcomes and is chosen before any Protocol A result is inspected.

The Phase 1/2 translation contract remains unchanged: zero junction
elevations and zero reservoir head; demand-driven, steady-state analysis;
Hazen-Williams pipes; node 0 as the single reservoir; fixed leak withdrawals;
EPANET flow equals negative raw local flow under stored orientation; EPANET
source-referenced total head equals negative local head.

Each of the 88 EPANET solves is classified jointly against both local arms
for the identical case:

- `both_arms_converged_epanet_converged`;
- `zero_start_failed_flow_derived_converged_epanet_converged` (rescue
  agreement);
- `both_arms_failed_epanet_converged` (`local_numerical_failure_epanet_converged`,
  Phase 2's label, applied when neither local arm converges);
- `shared_hydraulic_difficulty` (EPANET also fails to converge);
- `translation_or_model_incompatibility`;
- `unresolved`.

Phase 2's descriptive agreement metrics (transformed-head normalised MAE, flow
normalised L1 error) are reported for mutually converged cases without
requiring them to meet the Phase 1 publication accuracy thresholds at every
size.

## Pilot dependency (open decision 6 resolved)

Because available compute for this campaign is not yet firmly bounded, the
full campaign does not begin until a small pilot has measured real cost and
the user has explicitly authorised each of the two tiers separately — the
densification grid and the large-scale tier are cost-gated independently,
since their per-attempt cost profile (network size, sensitivity-column count,
and expected failure rate) is expected to differ sharply.

**Pilot scope, 110 attempts total, in two labelled parts:**

- **Densification probe:** sizes 45 and 90 (grid extremes) x seeds
  `20260801` and `20260802` (first two frozen seeds) x both initialization
  policies x all eleven cases = 88 primary attempts, plus the
  sensitivity-eligibility pass for whichever of these 4 cells reach
  `flow_derived` baseline convergence.
- **Large-scale probe:** size 400 (the large-scale tier's midpoint) x seed
  `20260801` x both initialization policies x all eleven cases = 22 primary
  attempts, plus its sensitivity-eligibility pass if the `flow_derived`
  baseline converges. This single cell is one of the 25 large-scale-tier
  cells the pilot's own cost estimate will inform, not additional to it.

**Pilot deliverable, written to
`results/next_phase/node_sensor_density_scaling_v1_pilot/`:**

- measured wall-clock per network generation, per hydraulic solve (both
  policies), and per finite-difference sensitivity column, reported
  separately for the densification probe and the large-scale probe (large-
  scale generation and per-column sensitivity cost is not assumed to scale
  linearly from the 45-90 range and must be measured, not extrapolated, at
  n400 before projecting to n700);
- a projection of total CPU-hours for the remaining 2,112 densification-grid
  attempts and, separately, the remaining 528 large-scale-tier attempts;
- a projection of downstream Protocol B1/B2 cost using the densification
  probe's measured per-column sensitivity rate, at the sensor/candidate/
  leak-count scope those protocols define (B1/B2 do not currently consume
  large-scale cells, so no large-scale B1/B2 projection is required);
- two explicit, separately recorded go/no-go recommendations and requests
  for the user's sign-off: one for the remaining densification-grid cells,
  one for the remaining large-scale-tier cells. The user may authorise one
  tier without the other.

No primary attempt outside the 110-attempt combined pilot scope may be
generated before its tier's sign-off is recorded in `RESEARCH_LOG.md`.

## Scaling-study summaries

Report by size and separately by (size, initialization policy):

- attempted and converged counts and rates;
- backend status counts;
- median, minimum, and maximum `nfev`;
- initial/final raw and scaled residual distributions;
- head/flow extrema;
- approximate Jacobian condition and rank;
- topology statistics (edges, cycles, bridges, degree, source distance);
- elapsed time;
- failure categories;
- B-eligibility rate by size and by seed.

Failures remain in all convergence denominators. Metrics requiring a converged
state may be reported on converged cases only, with their denominator
explicit.

## Output boundary and inventory

All new experimental evidence is confined to:

```text
results/next_phase/node_sensor_density_scaling_v1/
```

(pilot evidence separately confined to
`results/next_phase/node_sensor_density_scaling_v1_pilot/`, per the pilot
dependency above).

Root artifacts:

1. `protocol_snapshot.yaml`;
2. `network_manifest.csv` (`tier` column: `densification` or `large_scale`);
3. `case_manifest.csv`;
4. `attempt_diagnostics.csv` (both initialization policies and both tiers, `initialization_policy` and `tier` columns explicit);
5. `function_evaluation_history.csv`;
6. `node_states.csv`;
7. `pipe_states.csv`;
8. `convergence_by_size.csv`;
9. `convergence_by_size_and_policy.csv` (reported per tier, never pooled across tiers);
10. `rescue_analysis.csv`;
11. `failure_taxonomy.csv`;
12. `sensitivity_eligibility.csv`;
13. `b_eligibility_manifest.csv` (all 135 cells across both tiers);
14. `baseline_summary.json`;
15. `epanet_diagnostic_comparison.csv`;
16. `nsds_summary.json`;
17. `NSDS_READOUT.md`;
18. `artifact_manifest.json`.

Each `generated_networks/n<size>_s<seed>/` directory retains the generator's
bounded non-HTML artifact set, matching Phase 2's per-network inventory, for
both tiers.

Fixed figures:

1. `figures/convergence_by_size_and_policy.png`;
2. `figures/rescue_analysis.png`;
3. `figures/residual_trajectories.png`;
4. `figures/jacobian_condition_by_size.png`;
5. `figures/b_eligibility_by_size.png`;
6. `figures/epanet_diagnostic_comparison.png`.

Temporary files and clean reproductions remain outside the repository.
Nothing under `data/current/`, `results/current/`,
`docs/archive/frozen_validation/`, or any other existing evidence package may
be modified.

## Reproduction requirement

The authoritative final command must be rerun into a fresh temporary directory
using the same primary environment. Machine-readable CSV, JSON, YAML, NPY/NPZ,
and INP outputs must match byte-for-byte where deterministic. PNG metadata or
rendering differences may be compared by decoded pixel content, and any
generator-level nonhydraulic nondeterminism (e.g. Phase 2's material-label
finding) is recorded explicitly rather than treated as a reproduction failure
if it is confined to nonhydraulic fields.

## Stage gates

1. Protocol and source hashes must exist before generation.
2. The 110-attempt combined pilot must complete and be reviewed, with two
   explicit user sign-offs recorded in `RESEARCH_LOG.md` (one per tier),
   before either tier's remaining cells are generated. A tier may proceed
   independently of the other's sign-off status.
3. All network attempts in a given tier, and their generation-failure status,
   must be manifested before that tier's sensitivity-eligibility pass begins.
4. The sensitivity-eligibility pass and `b_eligibility_manifest.csv`, across
   whichever tiers were authorised, must be complete and hashed before
   Protocol B1 or B2 reads any Protocol A output.
5. Clean reproduction and tests are required before this protocol's closeout.

**Protocol B1 and Protocol B2 may not begin generation until this protocol has
a closeout or an explicit no-go decision, recorded per size/seed cell where
applicable, and has been presented for review.** A partial no-go — some
(size, seed) cells B-eligible, others not, in either tier — is an acceptable
and expected closeout outcome, exactly as Phase 3's partial n45-n75 closeout
was acceptable for Phase 4. It is also acceptable for this protocol to close
out with only the densification tier authorised and the large-scale tier
deferred (or vice versa), since the two tiers' sign-offs are independent.

## Claim boundary

This protocol may support conclusions about numerical behaviour of the
current local head-based solver, across independently generated seeds, on
(a) a densified 45-90 node synthetic network family and (b) a separate,
real-DMA-scale 150-700 node synthetic network family drawn from the same
frozen local GIS snapshot, and about whether flow-derived initialization
transfers as a recovery intervention beyond the single Phase 2 seed, at both
scales. It does not establish field hydraulic accuracy, absolute pressure
validity, operational convergence, pressure-dependent demand or leakage,
pumps, valves, tanks, multiple fixed-head sources, transients, or SCADA
readiness. "Real-DMA-scale" describes node count reachable from real
Wellington-region GIS geometry, not an operationally calibrated demand,
leak, or sensor-cost model matched to an actual utility's DMA design — the
same synthetic/hypothetical-demand caveat that applies to the 45-90
densification grid applies unchanged to the large-scale tier. It does not by
itself establish any localisation or sensor-design conclusion; those require
Protocol B1/B2, which currently may only use densification-tier cells this
protocol certifies as B-eligible, pending a future decision on whether to
extend B1/B2-style analysis to large-scale cells.
