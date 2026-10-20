# Project Guide

**Project:** P4P Water Leak Localisation

**Current maturity:** reproducible research prototype; not field validated or
operational

**Historical benchmark network:** `titahi_bay_gloaming_hill_n45_sensors12`.
The controlled representation study instead uses the 770-node Parent and its
179-node Exact / 45-node Map reductions. The historical n45 benchmark and the
controlled Map arm are distinct datasets, not interchangeable node mappings.

**Evidence current through:** candidate-density study and its pre-declared
follow-up, 2026-09-24. Earlier: representation E1-E4 execution and saved-result
blindspot audit, 2026-09-12. Historical workstreams retain their own dates and
authority; the Phase-6 delta remains unverifiable, pending Tharun sign-off.

**Repository structure current through:** 2026-07-19 documentation consolidation

## Aim and claim boundary

The project asks whether pressure/head residuals from a limited sensor set can
localise synthetic leaks in a water distribution network. It builds a
map-backed network, solves a simplified steady-state hydraulic model, constructs
a finite-difference sensitivity matrix, and evaluates inverse methods using
localisation-aware metrics.

The evidence supports conclusions about controlled synthetic inverse-problem
behaviour. It does not establish field accuracy, calibrated leak probability,
absolute-pressure validity, SCADA readiness, or operational deployment.

## Method in one page

The maintained modelling chain is:

```text
network JSON and GIS-derived tables
-> WaterNetwork graph
-> HydraulicSolver baseline and perturbed solves
-> finite-difference sensitivity matrix A
-> synthetic leak vector x and sensor residual y
-> inverse solver or hydraulic reranker
-> graph, geographic, Top-k, support, fit, and uncertainty metrics
```

The linear inverse problem is

```text
y = A @ x + noise
```

where `x` is sparse and non-negative, `A` maps candidate-node withdrawals to
sensor responses, and `y` is a clean or perturbed sensor residual. The number of
sensors is usually smaller than the number of candidate nodes, and many columns
of `A` are highly correlated. Existence, uniqueness, and stability are therefore
all limited.

### Hydraulic model

- The model is demand-driven and steady-state.
- Pipe loss uses a Hazen-Williams relationship.
- Node `0` is the fixed source/reference and demand-compensation node.
- Pumps, valves, tanks, pressure-dependent demands/leaks, multiple fixed-head
  sources, transients, and operational controls are absent.
- The sensitivity matrix is a local Jacobian around one baseline state; it is
  not automatically valid for large leaks or changed operating conditions.

The implementation authority is the code under
`forward-model-refined/core/`. Exact equations, signs, and tolerances should be
reported from the implementation and the frozen phase protocols indexed by
`VALIDATION_CONTRACTS.md`, not inferred from older prose.

### Inverse methods

The repository includes OLS/pseudoinverse, Ridge, LASSO, Elastic Net, NNLS,
TSVD, Positive Ridge, Positive Elastic Net, regional/effective-network
refinement, nonlinear hydraulic shortlist refinement, and Graph Positive Ridge.

OLS is a diagnostic baseline: an underdetermined system can have a nearly zero
sensor residual and still localise poorly. Non-negativity is physically
important because a leak is represented as additional withdrawal; true
constrained methods are distinct from clipping an unconstrained solution after
fitting.

### Metric hierarchy

Use localisation and burden metrics as the primary evidence:

- mean and median graph distance;
- within-one/two/three-hop success;
- Top-3 and Top-5 support coverage;
- exact support recovery with leak-count correctness;
- geographic error where coordinate quality permits it;
- inspection burden and ambiguity-family coverage.

Residual norm, rank, condition number, effective rank, sparsity, and runtime are
supporting diagnostics. Residual norm is never a sufficient localisation claim.

## Canonical data and evidence

| Role | Location | Use |
| --- | --- | --- |
| Fixed-network baselines | `data/current/titahi_bay_gloaming_hill_n45_sensors8/`, `n45_sensors12/`, `n60_sensors12/` | Controlled solver and diagnostic comparisons |
| Sensor-density grid | `data/current/sensor_density_full_scenario_grid_v1/` | Cross-network and sensor-density stress testing |
| Current summaries | `results/current/` | Active benchmark tables, figures, and final-report scorecards |
| Grouped Phase 0 evaluation | `results/next_phase/evaluation_protocol_20260711/` | Frozen calibration/test selection claims |
| External validation | `results/next_phase/external_hydraulic_validation_v1*/` | EPANET equation, sensitivity, and external-truth checks |
| Numerical stability | `results/next_phase/hydraulic_numerical_stability_v1/` | Controlled convergence and intervention evidence |
| Cross-seed Phase 3 | `results/next_phase/cross_seed_generalisation_v1/` | Transfer across generated seed families |
| Graph method Phase 4 | `results/next_phase/graph_structured_inverse_v1/` | Historical graph comparison; numerically invalidated |
| Verified graph-prior workstream | `results/workstreams/numerically_verified_topology_prior_replication_v1/` | Authoritative numerical audit, frozen replication, robustness study, and decision |
| Node-sensor density scaling pilot | `results/next_phase/node_sensor_density_scaling_v1_pilot/` | 110-attempt preregistered pilot: cost/feasibility snapshot for the densified 45-90 node grid and one real-DMA-scale (n400) probe; not itself a scaling-behaviour claim |
| Node-sensor density scaling grid | `results/next_phase/node_sensor_density_scaling_v1/` | Densification tier closeout (10 sizes x 10 seeds, 2,200 attempts): flow-derived convergence and B-eligible cell certification. Large-scale tier deferred |
| Sensor-placement rejection pilot | `results/current/sensor_placement_rejection_pilot_v2/` | n45/12 only, 12 sensors, independent noise. Five placement objectives vs the condition-number heuristic and a 30-layout random ensemble, on 6/6/12 partitioned states with clustered-bootstrap intervals. No objective passed; both coherence variants rejected, log-det identical to the existing heuristic. Gates the full sweep |
| Solver–placement generalisation pilot | `results/current/solver_placement_generalisation_pilot_v1/` | Run 2026-08-10 under its verified frozen protocol. Fresh n45/12 and n60/12 states; every retained placement crossed with NNLS/BVLS and amplitude-adjusted nearest-signature inversion. Solver main effect `+0.209` within-two-hop on both networks; `nearest_competitor` × solver interaction replicates; `greedy_condition` is a trade-off on the adverse-tail safeguard. Both datasets sit on the 10-state feasibility floor. Threshold rule not yet ratified. Does not select a placement objective |

### Network designs

Generated network packages carry a `network_design` identity in their
`metadata.json` (extended by `scripts/generate_realistic_map_network.py
--network-design`), so a network's provenance and its outputs stay
attributable without relying on node/sensor counts alone:

- `map_reduced`: the network above, under `data/current/`. The current
  map/topology-driven reduction methodology, unchanged and reproducible;
  every retained evidence table in this guide was produced against it.
- `parent`: the canonical parent network at
  `data/network_design/titahi_bay_gloaming_hill/parent/`. Built by
  `scripts/network_design/build_parent_network.py` from the frozen raw-GIS
  snapshot `data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/`.
  770 nodes, 869 pipes, connected, 100 independent loops, 39,569.62 m of
  water main; stable `PN####`/`PP####` identities; full source-record
  provenance and a closed cleaning/exclusion audit. It carries **no** demands,
  sensors or leak candidates and **no** hydraulic reduction. See its
  `DATASET_CARD.md`.

- `map_reduced` (controlled arm): `data/network_design/titahi_bay_gloaming_hill/
  map_reduced/`. The same map-reduction methodology, unchanged, applied to the
  canonical parent instead of a GIS fetch. 45 nodes, 61 pipes, 12 sensors, 10
  leak candidates; hydraulic solve converges (residual 2.69e-13, 188
  iterations). Every reduced node resolves to exactly one `PN####` and every
  reduced pipe to an ordered, contiguity-validated `PN####`/`PP####` parent
  path. Built by `scripts/network_design/build_map_reduced_controlled.py`.
- `parent_experiment`: `data/network_design/titahi_bay_gloaming_hill/
  parent_experiment/`. The controlled experiment lifted into parent
  coordinates: 45 comparison anchors, 44 experimental-demand nodes, 12 sensors,
  9 leak-candidate nodes, 45 protected nodes with all applicable protection
  reasons recorded. Demand totals reconcile exactly with the controlled arm.
- `exact_reduced`: `data/network_design/titahi_bay_gloaming_hill/
  exact_reduced/`. An exact steady-state reduction with 179 nodes and 259
  pipes. Across all 336 controlled states, retained-node heads match Parent to
  a maximum 2.60e-18 m. Its sensitivity signatures and ambiguity structure
  match Parent to numerical precision.
- `localisation_validation`: `data/network_design/titahi_bay_gloaming_hill/
  localisation_validation/`. Completed Phase 8 evidence using canonical-parent
  nonlinear truth, shared noise, five established estimators, and parent-node
  scoring. Exact matches Parent for every estimator. Map effects are
  estimator-dependent: noisy Top-1 gaps span -0.533 to +0.059.
- `phase9_decision`: `data/network_design/titahi_bay_gloaming_hill/
  phase9_decision/`. Completed exact-sufficiency closeout. A matched 40-solve
  matched forward hydraulic 40-solve benchmark measured medians of 44.739 s
  (Parent), 0.589 s (Exact), and 0.242 s (Map): 75.95x Parent/Exact and
  184.84x Parent/Map matched-forward workload ratios. Exact passes
  the hydraulic-to-localisation closeout and is operationally manageable.
  Outcome A stops at Exact; Phase 10 was not implemented.

- Workstream closeout index:
  `data/network_design/titahi_bay_gloaming_hill/NETWORK_REDESIGN_MANIFEST.json`.
  This compact manifest links the frozen source and every Phase 2-9 package by
  dataset identity and manifest SHA-256. `NETWORK_REDESIGN_CLOSEOUT.csv` is the
  reusable Parent/Exact/Map summary table; neither file duplicates large
  arrays.

The scientific architecture is one canonical `parent` with two named
reductions built from it: `map_reduced` and `exact_reduced`. Phase 9 recommends
`exact_reduced` for downstream controlled work. `heuristic_reduced/` remains a
labelled, inactive placeholder because no scientific or computational need for
Phase 10 was demonstrated.

Parent and both implemented reduction arms share one hydraulic parent, whose solver-facing graph
carries exactly one hydraulic representative per endpoint pair.
Representative-only parallel handling is a canonical-parent modelling
assumption for the core experiment; `exact_reduced` must not adopt
parallel-aware physics while `map_reduced` uses representative-only physics.
Non-representative parallel records stay fully retained in parent provenance.

The `data/current/` n45/s12 baseline and the parent tree are **separate
experimental arms**. The n45/s12 package was produced from an uncommitted
historical GIS fetch: the frozen snapshot reproduces every raw/pre-reduction
statistic recorded in its `metadata.json` exactly, but is not a proven
byte-exact ancestor of its 45-node/12-sensor selection. It is therefore
prior-project continuity/reference evidence, and is **not** the parent of the
controlled `map_reduced` arm. Only the parent tree's own reductions may be used
for strictly controlled reduction-method comparisons.
`data/network_design/` replaces the former `data/redesigned/` scaffold, which
held a README only and never produced a generated artifact.
`scripts/generate_realistic_map_network.py` is scientifically unchanged; the
controlled arm calls its existing functions directly, and the only edit made to
it in this workstream is an additive provenance record of the ordered path
behind each reduced edge.

`data/previous_generated/`, `results/previous_generated/`, and the archive trees
are historical evidence. They must not silently replace current inputs or be
used for new headline claims.

## Repository organisation

The active repository root has no Python source files. Maintained executable
and support code is under `scripts/`, hydraulic implementation is under
`forward-model-refined/`, inverse implementation is under `inverse-model/`, and
tests are under `tests/`. Root-level Git, project, README, agent, and dependency
files stay at root because tools and frozen evidence address them there.

Root `AGENTS.md` is intentionally a small discovery shim because coding agents
look for that filename at repository boundaries. The complete instruction set
is maintained in `REPOSITORY_MAINTENANCE.md`; moving the discovery file entirely
under `docs/` would make automatic future prompting unreliable.

The April controlled-nodal entry points and superseded diagnostics are retained
only in ignored local `archive/` folders. Their concepts, commands, outputs, and
replacement paths are recorded in `COMPLETE_DOCUMENTATION.md` and
`RESEARCH_LOG.md`. Existing tracked archive trees that contain unique research
evidence remain versioned; the local-only rule applies to files retired by this
cleanup.

## Evidence rules

- Keep training, calibration, untouched test, and oracle-diagnostic roles
  explicit.
- Keep all views of one underlying scenario in the same grouped split.
- Select parameters and candidate policies on calibration data only.
- If a calibration coverage target is infeasible, record it as infeasible; do
  not select the nearest test-performing rule.
- Compare placements only within the same dataset and measurement mode.
- Keep `current_reference`, `deployable_generated`,
  `diagnostic_ambiguity_targeted`, and `diagnostic_oracle` separate.
- Exclude node `0` from generated sensors and leak candidates unless a named
  diagnostic explicitly studies it.
- Retain failed hydraulic and solver attempts in their denominators.

The combined validation map is `VALIDATION_CONTRACTS.md`. The exact grouped
contract and machine-readable schemas remain byte-preserved under
`archive/frozen_validation/`.

## Current evidence-backed conclusions

### Grouped parameter and candidate selection

The 16-case linear grid uses 13 calibration and 12 untouched test scenarios per
dataset. Calibration graph-primary selection did not consistently outperform
residual-minimum on test: 30 comparisons were better, 34 tied, and 32 were
worse. Scenario-noisy candidate rules often lost their calibration coverage on
test and commonly required roughly 58-64 inspected candidates among feasible
groups.

The exact Phase 0 baseline passed 144 tests under CPython 3.12.13, but 179 of
864 selected-parameter rows changed relative to the original Python 3.11
package. The original package remains the frozen authority; the Python 3.12
package is an environment-sensitivity audit.

### External hydraulic validation (Phase 1)

Under matched demand-driven, zero-elevation, Hazen-Williams assumptions, the
micro-network and canonical 45-node network agree closely with EPANET 2.2 via
WNTR 1.5.0. Canonical transformed-head normalised MAE is 0.146%, flow
normalised L1 error is 0.0045%, and all 61 active pipe directions agree.

The fresh 12-by-44 sensitivity matrices have 0.201% relative Frobenius error
and minimum column cosine similarity 0.999999998. The historical saved matrix
misses the strict reproduction threshold by `1.36e-7` versus `1e-8`, so it was
preserved and a separate versioned current-solver matrix was used.

With EPANET-generated noiseless single-leak observations, all-node NNLS Top-1
is 43.2% using the local matrix and 68.2% using the EPANET matrix. Exact
external sensitivities therefore reduce model-form error but do not remove
structural ambiguity.

### Hydraulic numerical stability (Phase 2)

In the frozen 77-case, seven-size family, zero-start convergence is 100%
through n75, first degrades at n90, and falls to 1/11 at n150. All 18 failures
are finite optimizer stagnations on connected, source-reachable, balanced
graphs. EPANET converges on all 77 cases.

Flow-derived initial heads recover all 18 failures without losing a prior
success. Explicit MINPACK scaling recovers only four failures and loses eight
successes; zero-start trust-region least squares converges on none of the 77
cases and is much slower. Flow-derived initialization remains a tested
intervention rather than a silent replacement for historical zero-start rows.

### Cross-seed generalisation (Phase 3)

The frozen generator completed 12 of 25 planned networks and 40 of 80 sensor
configurations. Every n100/n150 sensitivity generation failed, so full-family
inverse generalisation is a no-go. On successful n45-n75 cases, the pooled
residual-minimum minus graph-primary distance contrast is `-0.047` hops with a
seed-clustered 95% interval `[-0.241, 0.167]`. The deployable test-to-oracle gap
is positive in every seed.

These results apply only to the successful generated n45-n75 family. Failed
large networks remain in the denominator and may not be substituted.

### EPANET large-network closure follow-up

The separate `epanet_large_network_closure_v2` workstream completed matched
EPANET all-junction sensitivity matrices for all 25 frozen Phase 3 networks
(five seeds at n45, n60, n75, n100, and n150; 2,125/2,125 perturbation
columns). This closes the hydraulic-completion gap for a new diagnostic, but
does not correct or overwrite the historical Phase 3 local-solver outcome. All
2,150 EPANET solves retained warning code 6, meaning negative pressure occurred
at one or more positive-demand junctions. The states were finite and passed the
frozen continuity gate (worst residual `7.37e-14 m3/s`), but completion must not
be read as pressure-feasible or operational hydraulic validation.

At each network's highest frozen sensor count, exact-matrix noiseless NNLS
Top-1 means across five seeds were 0.745, 0.790, 0.751, 0.857, and 0.981 from
n45 through n150. The n150 ceiling is therefore reproducible across seeds, but
is not robust: under the frozen 0.1 mm independent sensor-noise stress its mean
Top-1 was 0.078, and under combined noise plus common drift it was 0.060. These
are linear matched-matrix stress results, not independent nonlinear truth.
Fair sensor-fraction bands, seed-level rows, ambiguity diagnostics, and full
denominators are indexed in
`results/workstreams/epanet_large_network_closure_v2/RESULT_INDEX.md`.

### Numerically verified topology-prior replication

The original Phase 4 bounded TRF implementation is numerically invalidated.
On a calibration-only freeze audit, its median relative residual was 0.485 and
1,039 of 1,040 clean exact-fit cases exceeded `1e-3`, even though every backend
call reported success. In the formal legacy replay, 15,081 of 23,040 selected
test solves fail the frozen objective/KKT contract; 19,248 coefficient vectors,
13,312 Top-1 rankings, and 736 of 1,280 selections materially changed after
correction.

The corrected research workstream uses dedicated NNLS with independent BVLS
checks and common-scaled QR/SVD unrestricted Ridge. Gate 1 passed all 79,450
predeclared calibration/adversarial validation cases. Calibration and test were
kept separate and both 640-row selection tables were hash-frozen. The primary
test then exposed two noisy all-node NNLS-family KKT failures (`1.94e-7` against
the frozen `1e-8` limit); they were retained and no test-informed correction or
rerun occurred. The derived test passed all 15,360 solves.

Against matched Positive Ridge, primary clean matched-distance effects are
negative in both spaces (`-2.240` all-node and `-0.639` candidate hops). Noisy
candidate inversion improves by only `0.203` hops, below the frozen `0.25`
threshold and positive in three of five seeds; its `+7.24` percentage-point
Top-5 effect is isolated and does not satisfy the joint contract. Gate 2 passes,
Gate 3 fails, and the authoritative outcome is **No Defensible Graph-Prior
Benefit**. The historical Phase 4 closeout remains provenance, not current
scientific evidence. The authoritative `completion_supplement_v3/` provides the
protocol's exact 25-section final-report structure and complete main and
supplementary figure inventories; it reads frozen outputs only and records that
no corrected test was rerun. Earlier completion supplements are explicitly
preserved as superseded readouts.

### Node-sensor density scaling: densification grid

The preregistered `node_sensor_density_scaling_v1` pilot (110 attempts) first
found that flow-derived initialization rescues zero-start failures on a
2-seed densification sample but does not rescue a single case at one
real-DMA-scale probe point (n400, 0/22 across both policies), and that
baseline convergence does not imply full sensitivity-column eligibility. The
subsequent full densification grid (10 sizes x 10 seeds, 2,200 attempts)
confirmed and sharpened this: `flow_derived` converged on **all 1,100/1,100**
primary attempts (complete rescue, all 161 `zero_start` failures recovered,
zero lost), while `zero_start` converged on 85.4% and first degrades at size
65. The sensitivity-eligibility pass found **61/100 cells (61%) B-eligible**
(every non-source candidate-node finite-difference column converged),
non-monotonic in size (8/10 at n45, 10/10 at n60, dropping to 3/10 at n65,
back up to 9/10 at n70, then down to 1/10 by n85-n90) — materially higher and
less regular than the pilot's 4-cell estimate. The large-scale tier (550
attempts, sizes 150-700) remains deferred pending a contract redesign, since
the pilot's single n400 probe failed under both initialization policies on
every case. See `RESEARCH_LOG.md` (2026-07-24, two entries), the pilot
readout at `results/next_phase/node_sensor_density_scaling_v1_pilot/NSDS_PILOT_READOUT.md`,
and the densification-grid closeout at
`results/next_phase/node_sensor_density_scaling_v1/NSDS_READOUT.md`.

### Canonical nonlinear and ML track

The historical same-model nonlinear benchmark improved exact leak-set recovery
from 39.7% for Ridge to 66.1% after nonlinear refinement. A hardened
150-case benchmark with model mismatch found a small, inconclusive exact-set
change but a credible 0.21-hop spatial-error improvement at about 4.5 times the
runtime.

Unknown-count tuning reached 35.0% exact support and 65.0% count accuracy on 60
held-out cases, with a graph-error trade-off. A preliminary stacked reranker
improved exact support from 30.0% to 50.0% on 30 held-out cases but still
under-detected second leaks. These results are separate from the frozen Phase
0-4 linear track and remain synthetic.

### Network redesign and exact hydraulic reduction (Phase 8-9)

A canonical 770-node / 869-edge "Parent" network was built from public
Wellington Water / Porirua City Council GIS asset layers for the Titahi Bay /
Gloaming Hill area — representative-only, not a field-verified operational
model. An exact hydraulic reduction ("Exact", 179 nodes / 259 edges, 76.75%
fewer nodes, 70.20% fewer edges) was validated against the Parent through
hydraulic, sensitivity, ambiguity, deduplicated-rank, primary point and
shortlist/set localisation, magnitude, state, and noise checks; the retained
maximum anchor-head equivalence error is `2.602e-18 m` — numerically exact,
not approximate. A separate heuristic "Map" reduced-controlled arm was also
built for comparison. On the matched forward hydraulic 40-solve suite, Parent's
median was 44.739 s; Exact's 0.589 s corresponds to a 75.95x Parent/Exact
matched-forward ratio, and Map's 0.242 s corresponds to a 184.84x Parent/Map
matched-forward ratio. These are empirical ratios from this one workload, not
asymptotic claims. Exact had no measured localisation, sensitivity, or
magnitude-recovery cost. Ridge's apparent noisy
Top-1 gain on the Map arm (+0.059 pooled) is not a broad win: 253 states
improve and 83 deteriorate, and Map's no-noise Top-1 for Ridge falls from
0.889 to 0.444, so it is reported as an estimator-dependent interaction with
the misspecified matrix rather than a general Map advantage. The Phase-9
decision is to stop at exact reduction: the 179-node Exact arm is recommended
for downstream controlled work, and a further heuristic ("Phase 10") arm was
judged unnecessary and was not built.

- Evidence: `data/network_design/titahi_bay_gloaming_hill/`; workstream index
  `NETWORK_REDESIGN_MANIFEST.json` and `NETWORK_REDESIGN_CLOSEOUT.csv`.
- Full report: `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md`.

### Point versus set estimation

Moving from a single point estimate (k=1) to a small candidate set materially
raises coverage at a rising inspection-burden cost, on the Titahi Bay /
Gloaming Hill n45/12-sensor network (44 candidates, locked-test partition,
nearest signature): 32.3% coverage / 756 m burden at k=1, rising to 70.3% /
2,188 m at k=4, 75.2% / 2,592 m at k=5, and 89.0% / 4,637 m at k=10. The
pre-declared headline claim set is anchored at k=5 and k=10 only. The
`dfig01` discussion figure currently states both k=4 (panel annotation,
footer, and design doc) and k=10 (its own big rendered headline sentence and
manifest text) as "the" operating point on the same canvas, with no recorded
rationale for the split; both numbers are individually correct against the
retained curve, but which one is the intended headline recommendation is an
open internal-consistency question, not a data error — see
`dfig01_operating_point_diagnostic.md` below. NNLS and LASSO support-size and
coverage figures are reported on a separate, repaired solver route from the
other three estimators (nearest signature, ridge, oracle) because LASSO
fails its duality-gap tolerance on roughly half of census solves on the
primary route; the two routes are not interchangeable and are labelled
separately wherever they appear.

- Evidence: `results/workstreams/point_vs_set_estimation_v1/`,
  `point_vs_set_estimation_v1_repaired/`, `point_vs_set_estimation_v1_errsplit/`.
- Figures: `results/workstreams/point_vs_set_estimation_synthesis_figures_v1/`.
- Open question: `dfig01_operating_point_diagnostic.md` (k=4 vs. k=10 — not
  yet resolved).
- Resolved diagnostics, kept for the record: `oracle_support_diagnostic.md`
  (clarifies the oracle's matched-filter support and the true 7-member
  weak-column set) and `operating_ks_k3_diagnostic.md` (the `(1,3,5,10)`
  reporting sweep — resolved 2026-09-07, rationale recorded in
  `docs/RESEARCH_LOG.md`). All three under
  `results/workstreams/point_vs_set_estimation_v1/`.

### Final packed-network nonlinear-versus-linear comparison

A deterministic, post-merge exploratory comparison combined the network-
redesign and point-estimation-validation workstreams without altering either
one's frozen evidence: the linear estimator (nearest signature) ran on the
770-node Parent, and the nonlinear one-sparse estimator ran on the
proven-equivalent 179-node Exact representation, both receiving identical
observations and noise. Across three representative demand states, nine
candidate locations, three leak magnitudes, and three retained 0.1 mm noise
realisations per case (324 cases per estimator), both estimators reach 1.000
exact-location accuracy without noise; under 0.1 mm noise, exact-location
accuracy is close between the two (0.630 linear vs. 0.626 nonlinear — not a
resolved advantage either way at this sample size), while nonlinear
inversion recovers leak magnitude substantially better under noise (median
relative error 0.091 vs. 0.450 for linear). This is explicitly exploratory,
representative-state evidence: it does not replace the locked point-
estimation matrix, and the k=4/k=10 operating-point question remains open,
pending Tharun sign-off; the NNLS/LASSO solver-route split is untouched.

**Candidate-pool qualifier (added 2026-09-23).**
- These numbers score a search over the 9 inherited truth sites only, so every
  leak is guaranteed to be one of the 9 candidates.
- The candidate-density study (see "Candidate-density study" below) re-scored
  the same grid on `exact_reduced` against all 178 non-source nodes.
  - At σ = 0.1 mm, top-1 falls to 0.296 (linear) and 0.358 (nonlinear).
  - Without noise, linear top-1 falls to 0.765 while nonlinear stays at 1.000.
  - The post-hoc linear-minus-nonlinear contrast at P = 178 is −0.061
    (95% CI [−0.117, −0.019]).
- "Not a resolved advantage either way" is therefore specific to the
  closed-world 9-candidate pool, where the truth is guaranteed to be searched.
  With the full pool, nonlinear leads.

- Evidence and figures: `results/final/nonlinear_vs_linear_packed_network/`.

## Representation-study follow-up (2026-09-12)

Both toy estimators recovered 12/12 known locations. The matched-environment
Exact-to-Exact baseline (E2), Parent-to-Exact (E3), and Parent-to-Map (E4)
each contain 3,456 rows: two estimators, 108 location/magnitude/state cases,
one noiseless observation and three replicates at each of five positive noise
levels. The 1% leak fraction is exploratory; 5%, 10%, and 20% are the retained
comparison fractions. Sensors remain fixed at 12.

E2 and E3 each recover 81/81 retained noiseless cases for both estimators;
Map recovers 54/81. The approved E3 equivalence gate passes all 3,456 paired
comparisons with no prediction mismatch outside permitted mutual ties and a
maximum verification clean-signal difference of `4.163336342344337e-17 m`.
This is a new case-specific check, distinct from the historical full-state
hydraulic-head equivalence number `2.602e-18 m`.

At 0.1 mm noise and retained magnitudes, each arm/estimator has 243 trials:

| Truth / inversion | Estimator | Exact hits | Top-3 hits | Mean Parent distance (m) | Median relative magnitude error |
| --- | --- | ---: | ---: | ---: | ---: |
| Exact / Exact | Linear | 153 | 197 | 501.471 | 0.449544 |
| Exact / Exact | Nonlinear | 152 | 199 | 515.701 | 0.091068 |
| Parent / Exact | Linear | 153 | 197 | 501.471 | 0.449544 |
| Parent / Exact | Nonlinear | 152 | 199 | 515.701 | 0.091068 |
| Parent / Map | Linear | 106 | 181 | 609.614 | 0.986028 |
| Parent / Map | Nonlinear | 105 | 177 | 591.167 | 0.982961 |

**Post-hoc descriptive comparison; not pre-registered:** at 0.1 mm noise and
retained magnitudes, the Map-minus-Exact accuracy contrast is -19.34 percentage
points for each estimator (243 paired trials per arm/estimator; 81 cases across
three selected states and nine truth sites, with three replicates), with a
paired case-bootstrap 95% interval of [-27.57, -11.52] points. The interval
conditions on this selected-state, nine-site comparison and does not establish
transfer to new states, networks, or field data. Evidence:
`results/representation/execution_20260912/metrics/paired_accuracy_contrasts.csv`.

**Candidate-pool qualifier (added 2026-09-23).** Every accuracy in this table is
for a search over the 9 truth sites, with the leak guaranteed to be one of them.
It measures accuracy within that closed world, not over the network. The
Map-minus-Exact contrast compares two arms under the same restriction, so it
stays a valid representation comparison. The absolute hit rates do not carry
over to a full candidate pool; see "Candidate-density study" below.

- Numerical authority: `results/representation/E2_matched_20260912/` and
  `results/representation/execution_20260912/comparison/E3/`, `E4/`.
- Saved metrics: `results/representation/execution_20260912/metrics/`.
  Distance uses the common Parent pipe-path length in metres; Top-3 is the
  declared rank metric, and Top-5 plus signature-family accuracy are post-hoc.
  Those families use the existing cosine-0.98 definition, not reduction-node
  aggregation; the node crosswalks remain 1:1.
- The 260 excluded environment-mismatch rows are in
  `results/representation/execution_20260912/excluded_extension_rows.csv` and
  remain in the aborted `E2_extended_20260912/` package. They are excluded from
  every completed-study summary. The original 1,296-row pilot prefix is preserved.
- Solver diagnostics retain 4, 5, and 22 trials with unacceptable candidate
  fits in E2/E3/E4, including four E4 true-candidate failures. Winning-fit
  verification passed. These counts are descriptive of this grid, not a
  general solver-failure rate. Runtime is observational, not a matched speedup
  benchmark. See `results/representation/audit_20260912/metadata_clarifications.json`.
- **Historical execution-scope note (2026-09-12):** at that point the broader
  predeclared E5 hydraulic and localisation rung sweep remained unexecuted;
  completion of Phases 1–3 did not complete every Stage-1 experiment. This was
  superseded by E5 Stage 1 execution on 2026-09-15/16 and Stage 2 closeout on
  2026-09-21. The current E5 status and evidence are recorded in "E5
  exact-reduction staircase" below.
- Candidate paper assets and full captions:
  `results/representation/publication_20260912/figure_catalog.json`.

## E5 exact-reduction staircase (2026-09-16)

Predeclared E5 ran on 2026-09-15/16. **Historical status at 2026-09-16:**
Stage 1 (A–G) had executed while Stage 2 diagnostics remained outstanding, so
E5 was then described as not closed. That status was superseded on 2026-09-21,
when the remaining diagnostics and the uncapped full-ladder runtime were
completed; E5 is now closed. The 2026-09-16 diagnostics are indexed in
`docs/archive/E5_CLOSEOUT.md` §8. Linear numerical authority is
`results/representation/e5_rerun_noisebank_20260916/`; the original
`results/representation/e5_20260915/` package is retained but superseded for
linear comparability and timing claims. The execution record is
`docs/archive/E5_CLOSEOUT.md`, and the four interpretation
decisions taken where the predeclaration is silent are in
`docs/archive/E5_INTERPRETATION_NOTE.md` (written after execution, not pre-registered).

**Historical Stage 2 status (2026-09-16; superseded 2026-09-21).** The
magnitude-error tail was resolved as jointly associated with wrong location,
high noise, small true magnitude, and large absolute error. At that date, two
Parent trials completed and one timed out under the earlier sequential
re-measurement protocol, which was classified `NOT_CLEAN`; that partial result
and the statement that E5 was not closed were superseded by the retained
uncapped full-ladder run below.

**Superseded 2026-09-21 — historical E5 status (2026-09-16).** Under the earlier
24-way concurrent, capped parent-scale nonlinear spot-check, two completed
In the earlier 24-way concurrent, capped nonlinear spot-check, two completed
Parent trials had wall times 93.6x and 210.8x the 179-node per-trial mean; a
third reached the cap. These are protocol-specific historical ratios, not
current runtime claims. The observations and the resulting “clean parent-scale
runtime was not established” statement were superseded by the uncapped,
sequential full-ladder run below. E4
magnitude recovery remains mixed and asymmetric: most fitted magnitudes
collapse toward zero, with a substantial overestimation tail.

**Runtime-ladder update (2026-09-21): the tractability item is now closed.**
A clean parent-scale runtime was established on 2026-09-19 (9/9, mean 1366.0 s)
and the remaining four rungs were filled on 2026-09-21, giving 9/9 clean,
correct trials at all six rungs under one consistent protocol — sequential,
BLAS-pinned, uncapped, per-trial cleanliness. In this full-ladder nonlinear
one-sparse per-trial workload, the 770-node Parent mean is 1,366.01 s and the
179-node mean is 9.77 s, a 140x Parent/179-node runtime ratio. The mechanism
behind it is a warm start that fails at a threshold between 275 and 370 nodes
rather than degrading with size. Package:
`results/representation/e5_rungs_clean_20260921/`, which supersedes efig03 and
efig04 of the 2026-09-15 figure set and adds efig06.

The six rungs resolved from the 610-operation log with no re-run, using
`node_count(k) = 770 − (prunes + series in the first k operations)`. All six
declared targets were hit exactly and none required skipping a
`merge_parallel` prefix:

| Target | k | Nodes | Edges | Operation at k |
| ---: | ---: | ---: | ---: | --- |
| 770 | 0 | 770 | 869 | — (parent) |
| 561 | 209 | 561 | 660 | `prune_dead_end` |
| 466 | 312 | 466 | 557 | `contract_series` |
| 370 | 413 | 370 | 456 | `contract_series` |
| 275 | 512 | 275 | 357 | `contract_series` |
| 179 | 610 | 179 | 259 | `contract_series` |

All 9 leak candidates, all 12 sensors and the source are protected and survive
at every rung; every crosswalk carries 770 parent rows without duplicates.

**Hydraulic identity.** The forward-map identity gate passed at all six rungs,
worst case `4.163e-17 m` against the declared `1e-9 m` threshold over 7,776
comparisons. The k=0 figure `4.163336342344337e-17 m` is bit-identical to the
`maximum_clean_error_m` recorded by the approved `e3_equivalence` gate above,
reached by a different implementation. Across all 611 operation prefixes and
demand states 0 and 114, max retained-node head error versus parent is
`1.08e-19 m` and `3.47e-18 m` respectively — the same family of quantity as the
historical full-state number `2.602e-18 m`, not the case-specific sensor-ΔH
number.

**Localisation is invariant to exact reduction.** Over the broad grid (1,728
trials per rung, 10,368 total), every localisation metric is identical across
all six rungs at the existing 12-significant-figure tolerance: Top-1 macro
`0.473958`, Top-3 `0.664352`, parent pipe-path distance median/p90
`146.72 / 2362.85 m`, mean SNR `7.596`, and magnitude relative-error
mean/median `6.655812 / 0.703815`. Joining the per-trial tables on
`(case_id, sigma_mm, replicate)` gives
1,728 of 1,728 identical predicted locations at every rung, with estimated
magnitude differing by at most `8.0e-16 m³/s`. The nonlinear spot-check
recovered the true location in every trial that completed (Top-1 and Top-3 both
`1.000` at k=610, 512, 413, 312 and 209).

For denominator clarity, the broad 1,728-trial E5 grid includes 432 exploratory
1% trials. The separately predeclared 1,296-trial headline subset omits those
exploratory magnitude trials; do not substitute one denominator for the other.

**The retained-bank endpoint reproduces E3.** The rerun validates and reuses the
Phase-8 `noise_realizations.npy` mapping and calls the shared E3 scoring and tie
path. At k=610, 0.1 mm and retained magnitudes, all 243 predicted locations,
exact flags, Top-3 flags, and distances equal the published E3 rows: 153/243
exact and 197/243 Top-3. The original E5 package's 143 hits are explained by
its old noise mapping (+9 hits when replaced) and tie key (+1 further hit).
See `docs/archive/E5_CLOSEOUT.md` §5.6.

**Cost, which is the load-bearing result.** Linear pipeline cost falls from
450.1 s at 770 nodes to 5.0 s at 179 nodes, a 90.7x sequential full linear
sweep-pipeline ratio (matrix build, truth generation, and 1,728 scored trials),
while accuracy does not move. This workload differs from the nonlinear
per-trial timing below. The nonlinear spot-check completes
**9/9 trials at every one of the six rungs, including the 770-node Parent**,
and all 54 trials recover the true location (2026-09-21, strictly sequential,
BLAS pinned, no per-trial cap, per-trial cleanliness). Mean estimator time runs
9.77 s at 179 nodes to 1366.01 s at 770, the 140x full-ladder nonlinear
per-trial ratio stated above. Every trial is
retained in the denominator; none was retried, tolerance-relaxed or substituted.

The earlier statement that the search "did not complete within a 45-minute
per-trial budget at parent scale in 9 of 9 trials" is **superseded**: that
result came from trials running 24-at-a-time on a 20-core machine under a cap,
and is a property of that execution protocol, not of the estimator. Clean
sequential per-network nonlinear times now exist at every rung, so the earlier
caveat that "per-trial times at k=312, 209 and 0 were measured under 24-way
concurrency and are not per-network runtimes" no longer applies.

Evaluation counts are flat across the ladder (172–223 per trial, no trend), so
the full-ladder nonlinear per-trial ratio reflects per-evaluation cost, not
extra search. The mechanism is
a warm start that fails at a **threshold between 275 and 370 nodes** — sporadic
and node-specific below (8.9% of calls at 179, 15.6% at 275), universal and
magnitude-independent above (100% at 370 and every rung beyond). See
`results/representation/e5_rungs_clean_20260921/` and the 2026-09-21
`docs/RESEARCH_LOG.md` entry.

**Exact versus approximate.** Any exact prefix sits at ≤ `3.47e-18 m` head
error; `map_reduced` sits at `0.382 m` — roughly 17 orders of magnitude apart,
with the accuracy cost appearing only on the approximate side. E5 did not
rerun Map; because its endpoint reproduces E3, the existing matched E3–E4
contrast remains the applicable comparison.

E5's rung invariance was measured with the 9-site candidate pool. The pooled
0.474 below is therefore a closed-world figure, not the full-pool figure; see
"Candidate-density study" below. (Qualifier added 2026-09-23.)

E5 is not evidence that localisation works: pooled Top-1 of 0.474 at 12 sensors is far
short of an operational exact-node claim, and the existing limitations below
still apply. E5's claim is narrower — whatever the localisation performance is,
exact reduction does not change it.

- Linear numerical authority:
  `results/representation/e5_rerun_noisebank_20260916/`; the original package
  remains historical evidence for the nonlinear trials and Stage 1 gates.

## Candidate-density study, review and sensor-count evidence

The original density claim compared an inherited closed-world pool of 9 truth
sites with the full 178-node non-source pool of the 179-node `exact_reduced`
network. The leak was guaranteed to be in each pool. The predeclared primary
contrast is top-1 at P=178 minus top-1 at P=9, with 1,296 headline trials per
pool and estimator (9 truths × 3 demand states × 3 headline magnitudes × 16
noise/repeat conditions); the P=178 package also retains 432 exploratory 1%
trials, for 1,728 total. This is an asset-informed closed-world comparison, not
network-wide localisation accuracy. Evidence: `results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json`.

| Predeclared primary contrast | P=9 top-1 | P=178 top-1 | Difference, 95% hierarchical paired bootstrap CI | n per pool/estimator | Status |
| --- | ---: | ---: | --- | ---: | --- |
| Linear nearest-signature | 0.542 | 0.288 | -0.255 [-0.378, -0.133] | 1,296 | Predeclared H1 supported |
| Nonlinear one-sparse | 0.539 | 0.349 | -0.191 [-0.287, -0.100] | 1,296 | Predeclared H1 supported |

The hierarchical bootstrap used 2,000 resamples and seed 20260802. The
post-hoc structured-pool analysis attributes the candidate-density effect to
adding nearby pipe neighbours; the broader distribution of wrong answers is
also noise-driven. Keep those findings distinct. Do not describe the result as
“misses are far, not neighbours,” or use nearby candidates as a complete account
of all misses. Linear and nonlinear results at P=9 are closed-world results;
they do not establish linear/nonlinear parity over the full candidate pool.
The supporting primary, blindspot and follow-up evidence remains at the relocated paths under
`results/candidate_density/`.

The truth-site/sensor overlap is 4 of 9: PN0019, PN0048, PN0466 and PN0520.
PN0019 and PN0048 are the two especially high-performing truth sites in the
retained analysis; they are not the total count of sensor-node truths. The
follow-up’s linear state-diversity comparison uses 40 new demand states and
reports a P=178 minus P=9 top-1 difference of -0.246 (95% paired hierarchical
bootstrap CI [-0.273, -0.221]). This is C3, a prospectively specified follow-up
(Addendum 1), motivated by the primary result; it is linear only and not a new
pre-registered primary claim. Evidence: `results/candidate_density/candidate_density_followup_20260923/05_state_diversity/c3_state_diversity_claim.json`.

C1 truth diversity remains inconclusive, not a pending experiment: 12 new
retained locations versus the original 9 gave linear difference -0.202 (95% CI
[-0.458, 0.008]) and nonlinear difference -0.191 (95% CI [-0.410, -0.002]).
The location-level resampling had only three selected demand states. Nonlinear
state diversity was not run and is a limitation. Evidence:
`results/candidate_density/candidate_density_followup_20260923/04_tables/c1_truth_diversity_claim.json` and `docs/RESEARCH_LOG.md` (2026-09-24 entry).

GF1’s original failed verdict is retained in the frozen `gf1_summary.json`.
Addendum 02 changed the nonlinear rank acceptance to a tie-block rank interval;
re-evaluation from stored records then passed 322/322 comparisons. Both facts
remain in the account. Tie-sensitive ranks are reported as intervals, not
float-order-dependent point ranks. Evidence:
`results/candidate_density/candidate_density_followup_20260923/02_gf1_anchor/gf1_summary.json` and `docs/CANDIDATE_DENSITY_FOLLOWUP_ADDENDUM_02.md`.

### Reviewed wrap-up claims

The 2026-09-26 wrap-up review covers retained evidence at P=178 and the
truth-centred P=9 hard case. All report-facing rank- or distance-threshold
claims are post-hoc descriptive, use reviewed intervals for tie-sensitive
metrics, and carry hierarchical 95% bootstrap intervals (2,000 draws, seed
20260802). The 1,296-trial headline denominator is 9 truths × 3 states × 3
headline magnitudes × 16 noise/repeat conditions. The P=178 full package has
1,728 trials per estimator because it also contains 432 exploratory 1% trials;
those extra trials are not in headline claims. The 5th–95th percentile bands
at P=20/45/90 are chain percentiles, not confidence intervals. Row-level pool,
denominator, interval, CI and claim-status fields are in
`results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv`; tie-order checks are in
`results/candidate_density/candidate_density_review_20260926_v2/tie_order_audit.csv`.

| Post-hoc descriptive claim | Pool | n | Tie/rank interval | Hierarchical 95% CI |
| --- | ---: | ---: | --- | --- |
| Actual seeded winner within 100 m, linear | 178 | 1,296 | [0.3287, 0.3573] | [0.2091, 0.4607] |
| Actual seeded winner within 250 m, linear | 178 | 1,296 | [0.3650, 0.3935] | [0.2276, 0.5131] |
| Actual seeded winner within 500 m, linear | 178 | 1,296 | [0.4938, 0.5224] | [0.3086, 0.6891] |
| Actual seeded winner within 100 m, nonlinear | 178 | 1,296 | [0.3897, 0.4221] | [0.2369, 0.5548] |
| Actual seeded winner within 250 m, nonlinear | 178 | 1,296 | [0.4267, 0.4591] | [0.2500, 0.6188] |
| Actual seeded winner within 500 m, nonlinear | 178 | 1,296 | [0.4938, 0.5262] | [0.3048, 0.6937] |
| Truth-centred P=9 hard-case top-1, linear | 9 | 1,296 | [0.3279, 0.4228] | [0.2307, 0.5015] |
| Truth-centred P=9 hard-case within 500 m, linear | 9 | 1,296 | [0.9961, 0.9969] | [0.9846, 1.0000] |
| Truth-centred P=9 hard-case top-1, nonlinear | 9 | 1,296 | [0.3881, 0.4830] | [0.2662, 0.5602] |
| Truth-centred P=9 hard-case within 500 m, nonlinear | 9 | 1,296 | [0.9954, 0.9961] | [0.9807, 1.0000] |
| Retained truth rank in top 20, linear | 178 | 1,296 | [0.5625, 0.6389] | [0.3750, 0.7623] |
| Retained truth rank in top 20, nonlinear | 178 | 1,296 | [0.5640, 0.6412] | [0.3727, 0.7677] |

### Sensor-count characterisation

This post-hoc descriptive characterisation (subsets fixed before scoring) holds
P=178 fixed. Twelve sensors use the inherited reference layout and 243 trials. The 9-, 6- and 3-sensor results each
use five sampled subsets and 1,215 trials (243 per subset); their intervals are
conditional on those sampled subsets. The design is descriptive, not
pre-registered. Top-1 tie intervals and their hierarchical 95% CI envelopes
(2,000 draws, seed 20260802) are:

| Sensors | Subsets | Pool | n | Top-1 tie interval | Hierarchical 95% CI envelope |
| ---: | ---: | ---: | ---: | --- | --- |
| 12 | 1 reference | 178 | 243 | [0.2963, 0.3086] | [0.1770, 0.4198] |
| 9 | 5 sampled | 178 | 1,215 | [0.1531, 0.1901] | [0.0765, 0.2757] |
| 6 | 5 sampled | 178 | 1,215 | [0.1704, 0.2379] | [0.1070, 0.3078] |
| 3 | 5 sampled | 178 | 1,215 | [0.0724, 0.1547] | [0.0412, 0.1918] |

The five reported metrics (top-1, top-3, top-5, top-10 and within 500 m) for all
four sensor counts are in the same reviewed claim table. The modest 6-versus-9
point-estimate reversal does not establish a sensor-count law. Evidence:
`results/candidate_density/sensor_count_20260926/summary.csv` and `results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv`.

Reviewed figure files: wrap-up report/slides `F_dens`, `F_dist`, `F_map`,
`F_partition`, `F_topk` and `F_zone` under
`results/candidate_density/candidate_density_wrapup_20260926_completion/figures_reviewed/`;
review `F_sensor_review` and `F_zone_size` under
`results/candidate_density/candidate_density_review_20260926_v2/figures/`; and
sensor-count `F_sensor_report` / `F_sensor_slides` under
`results/candidate_density/sensor_count_20260926/figures/`. The claim pools,
denominators, intervals and status for these surfaces are specified in
`docs/FIGURE_GUIDE.md`.

### SNR detectability grid (completed 2026-09-27)

The approved SNR characterisation (`docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md`)
is complete and verified: 8 leak magnitudes (0.1–20%) × 9 truths × 3 states ×
(noiseless + 7 noise levels × 3 repeats), 4,752 paired trials per estimator at
P=178, with every gate passed and every selected winner passed (maximum winner
relative continuity 9.93e-10 against 1e-9). The 453 hydraulically unacceptable
search fits, 2 candidate verification failures and 3 bounded fallbacks are
retained in the records. It is descriptive characterisation of nine selected
sites and three states, not random-network accuracy; runtime is not citable.
Start from the package README
`results/candidate_density/snr_detectability_20260926_v2/README.md` and the
delivery verification
`results/candidate_density/snr_detectability_20260926_v2/07_verification/delivery_verification.json`.
The active figures are `06_figures_v3/`; `06_figures/` and `06_figures_v2/` are
retained failed or superseded exports. Report-ready tables and fixed figures
built from these stored rows (post-hoc descriptive, including the sensor-node
versus non-sensor split) are in `results/additional_report_figures/report_support_20260928/`.

### Attribution and open items

Frame localisation failure by separating method, reduction, candidate pool,
noise/linearisation and sensor count. The retained evidence supports exact
hydraulic reduction as faithful; it does not make exact-node localisation
reliable over the full pool under noisy, small-leak conditions. C1 power and
nonlinear state diversity are limitations, not runs declared complete. The
candidate-density/SNR grid is complete and verified; see the SNR section above.

The operating-point questions for k=4/k=10 and the Phase-6 delta remain open,
marked **pending Tharun sign-off**. The Phase-6 delta is currently
**unverifiable — pending Tharun sign-off**.
## Limitations that must accompany results

- All measurements, leaks, demands, and sensors are synthetic or hypothetical.
- Public GIS geometry is contextual, not an operationally calibrated model.
- The hydraulic model omits important physical and control components.
- The inverse problem is underdetermined and sensitivity columns are highly
  correlated.
- The local sensitivity approximation has incomplete accepted comparisons on
  larger networks.
- Phase 2 uses one controlled generated family; size and topology are
  confounded.
- Frozen Phase 3 inverse claims exclude failed n100/n150 networks; the later
  EPANET-only closure is a separate exact-matrix diagnostic.
- Bootstrap intervals quantify synthetic experiment variation, not field
  confidence or Bayesian posterior uncertainty.
- Candidate-constrained results assume an asset-informed shortlist is already
  available.
- The representation, E5 and packed-network accuracy results score a
  9-candidate closed-world pool that always contains the leak; they are not
  network-wide accuracy estimates. Four of the nine primary truth sites are
  sensor nodes: PN0019, PN0048, PN0466 and PN0520. PN0019 and PN0048 are the two
  especially high-performing truth sites in the retained full-pool analysis.
- C1 truth-diversity power is inconclusive under the three selected states;
  nonlinear state diversity was not run. Treat both as limitations.
- The source layout is not yet a conventional import package and several
  maintained scripts still use a shared path helper for the two hyphenated
  implementation directories.

## Next research decisions

The closed EPANET matched-equation workstream completed all 25 frozen networks
and 2,125 columns. Its datum result applies only to the artificial DD,
zero-elevation reference contract, and its exact-matrix clean localisation is
materially fragile at `1e-8 m`. See
`reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md`.

1. Decide whether the final narrative is primarily an inverse-problem
   methodology study, with algorithmic gains as bounded case studies.
2. Ratify the primary metric hierarchy and an acceptable coverage-versus-
   inspection-burden target.
3. Decide whether the grouped protocol needs new independent scenario/network
   seeds beyond the completed Phase 3 boundary.
4. Test flow-derived initialization across additional independent families and
   audit its legacy tree head propagation on cyclic graphs before making it the
   default solver policy.
5. Replace the leak-magnitude proxy with a controlled full-hydraulic mismatch
   experiment using agreed demand, roughness, source-head, and pressure-drift
   ranges.
6. Expand the leak-count model only with larger, cross-fitted calibration and
   untouched test sets.
7. Obtain field pressure and confirmed-leak data before making operational
   claims.
8. Decide a redesigned real-DMA-scale contract (retry, continuation, or a
   different intervention) before resuming the node-sensor density scaling
   large-scale tier; the pilot's single n400 probe failed under the current
   zero-retry, zero-continuation contract on both initialization policies.
9. Obtain supervisor ratification of the solver–placement pilot's practical-effect
   thresholds (`THRESHOLD_RATIFICATION.md`). The pilot has been run and its
   estimates are final, but every verdict is labelled "threshold rule not yet
   ratified" until sign-off. A revised threshold re-applies to the stored
   contrasts without re-running anything; it must be recorded as an amendment
   with its own checksum, never as an edit to the v1 protocol.
10. Decide whether to raise the solver–placement pilot's power. Both datasets
   retained exactly 10 of 12 locked-test states, landing on the protocol's
   feasibility floor. The conclusions are consistent across two networks, but a
   confirmatory run at more states would tighten intervals that are currently as
   wide as the protocol admits.
11. Treat the amplitude-adjusted nearest-signature matcher, not sensor placement,
   as the live research axis. The pilot established that solver choice dominates
   layout choice on both networks and that the one replicated interaction is the
   objective–solver pairing, not the objective alone. A placement decision still
   requires a separate protocol; this pilot cannot supply one.
12. Replace the documented candidate leak range for the canonical network. At
   1e-3 to 5e-2 m3/s it is 1x to 72x that network's total consumer demand
   (~0.70 L/s), does not converge for a large share of candidates, and exceeds
   90% linearisation error.
13. Treat the Option B network-redesign sequence as closed at Exact unless a
    new concrete workflow breaches the fixed Phase 9 manageability criterion.
    Phase 9 selected Outcome A after a matched Parent/Exact/Map forward
    benchmark and the complete hydraulic-to-localisation closeout. Do not start
    heuristic reduction merely to obtain a smaller node count.
14. The report framing is to attribute localisation failure across method,
    reduction, candidate pool, noise/linearisation and sensor count. Keep the
    k=4/k=10 operating-point and Phase-6 delta questions open, pending Tharun
    sign-off; the Phase-6 delta remains unverifiable until then.

## Detailed records

- Environment and commands: `REPRODUCTION.md`.
- Dated decisions and failed attempts: `RESEARCH_LOG.md`.
- Comprehensive long-form reference: `COMPLETE_DOCUMENTATION.md`.
- Combined validation overview: `VALIDATION_CONTRACTS.md`.
- Future discussion, paper, and presentation figure standard:
  `FIGURE_GUIDE.md`.
- Exact protocols, closeouts, baseline freeze, and schemas:
  `archive/frozen_validation/`.
- Historical audits and narrative sources: `archive/`.
- Generated readouts and figure guides: beside their evidence under `results/`.
- Point-estimation model validation (numerical correctness, structural
  identifiability, noise, and linear-versus-nonlinear error decomposition for
  the `point_estimation_model_validation_v1` workstream):
  `Point-Estimation Model Validation.md`.
Archived and generated readouts are frozen records and may name documents or
result folders at their historical paths. Resolve document pointers through
`VALIDATION_CONTRACTS.md` rather than editing evidence packages in place.
