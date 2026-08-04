# Solver–Placement Generalisation Pilot v1 — Preregistration

**Status:** frozen before fresh-state generation; no hydraulic state, solver
run, or locked-test result exists in this directory.

**Purpose:** estimate solver main effects and solver-by-placement interactions.
This is not a placement-objective selection study and cannot be used to revive
the rejected coherence objectives or extend the sensor-count/objective sweep.

## Scope and inputs

The fixed datasets are:

- `data/current/titahi_bay_gloaming_hill_n45_sensors12/`;
- `data/current/titahi_bay_gloaming_hill_n60_sensors12/`.

Each dataset uses 12 sensors and fresh, independently generated hydraulic
states. Per dataset, the state partition is six design states, six validation
states, and twelve locked-test states. Each partition spans low, medium, and
high demand periods; six locked-test states are matched and six use the
existing type-enforced nominal-versus-truth model-mismatch construction. State
generation must use a new seed for each dataset (`20260804` for n45 and
`20260805` for n60), retain every failed state/scenario in the denominator, and
must not substitute a fresh state for a failure.

Observations use the existing physically scaled leak sizes (0.05 and 0.20 of a
state's nominal total consumer demand), independent `1e-4 m` sensor noise, and
ten paired noise replicates. The shared noise field is used for every solver and
placement within a state/scenario/replicate.

## Factorial arms

Every arm below is evaluated under both solvers on both datasets:

| Placement | Role | Frozen construction |
| --- | --- | --- |
| `current_reference` | Primary retained placement | Dataset's existing 12-sensor layout |
| `greedy_condition` | Primary retained placement / interaction reference | Existing condition-number greedy heuristic, rebuilt from that dataset's fresh design states |
| `nearest_competitor` | Primary retained placement | Existing amplitude-adjusted separation objective, rebuilt from design states with `tau=1.0` |
| `d_optimal` | Labelled diagnostic only | Existing regularised log-det objective, rebuilt from design states with `prior_variance=0.1` |

The solvers are `nnls_bvls` (NNLS with the existing BVLS fallback and recorded
fallback count) and `nearest_signature` (amplitude-adjusted nearest-signature
inversion). `min_mean_coherence` and `min_max_coherence` are not arms in this
study, and no random ensemble or alternative placement objective is added.

The D-optimal row is descriptive only. If it again produces the
condition-number layout, it must be reported as a duplicate layout rather than
as independent corroborating evidence. If it differs on n60, that fact is a
diagnostic observation, not permission to select a new objective.

## Frozen estimands and practical thresholds

All primary estimates are calculated separately for n45/12 and n60/12. A
pooled two-dataset row may be shown only as secondary descriptive context and
must remain stratified by dataset in the source table.

For each primary placement, define the solver contrast as
`nearest_signature - nnls_bvls`. The solver main effect is the equal-weighted
mean of these contrasts over the three primary placements. For each non-reference
primary placement, the solver-by-placement interaction is its solver contrast
minus the `greedy_condition` solver contrast. D-optimal interactions are
labelled diagnostic and are excluded from the main-effect average.

- Primary outcome: within-two-hop success. A practically meaningful positive
  solver effect or interaction requires a two-sided 95% state-clustered
  bootstrap interval whose lower bound is at least `+0.05` (five percentage
  points).
- Co-primary adverse-tail safeguard: p90 graph distance. A practically
  meaningful improvement requires its 95% interval upper bound to be at most
  `-0.5` hops. A positive within-two-hop result that fails this safeguard is
  reported as a trade-off, not as a clear improvement.
- Secondary outcomes are exact Top-1, median graph distance, Top-3/Top-5
  coverage, inspection burden, abstention rate, NNLS-to-BVLS fallback count,
  and matched-versus-mismatch strata. They are descriptive and cannot overturn
  the frozen primary decision logic.

The bootstrap resamples whole hydraulic states, retaining the nested scenarios,
noise replicates, placements, and solver pairing inside each sampled state. It
uses 2,000 resamples and a two-sided 95% interval. If either dataset has fewer
than 10 usable locked-test states, its effect and interaction estimates are
reported as feasibility-limited with no practical-effect verdict; the attempted
and failed counts remain visible.

## Locked-test and reporting rules

1. Write and checksum this preregistration before generating any fresh state.
2. Generate design and validation states, construct the frozen layouts, and
   write their sensor-node lists before opening locked-test states.
3. Generate each locked-test state once; never tune `tau`, prior variance,
   seeds, thresholds, solver settings, or placement membership after it exists.
4. Cross every retained arm with both solvers using the same observations.
5. Write raw trial rows, state/scenario/solver failure ledgers, layouts,
   per-dataset summaries, solver contrasts, interaction contrasts, and the
   protocol checksum with the results.
6. Do not rank placements, declare a best objective, or start a new sweep from
   any result. A future placement decision requires a separate protocol.

The prior rejection-pilot v2 verdicts remain exploratory because their
thresholds were not ratified pre-test. This protocol does not retroactively
change them.
