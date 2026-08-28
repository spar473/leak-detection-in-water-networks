# Phase 4 — the integrated eight-cell point-estimation experiment

Design document for the runner. Cell semantics live in
`scripts/research_pipeline/experiment_matrix.py`; state and dataset plumbing in
`scripts/research_pipeline/estimator_matrix_support.py`; execution, verification
and persistence in `scripts/benchmarks/run_point_estimation_matrix.py`; contract
tests in `tests/test_experiment_matrix.py`.

Phases 1, 2A, 2B and 3 each held two of the three error sources at zero, so none
of them could say how much of the error in a realistic condition comes from
which source. This phase crosses the three factors so the differences between
cells *are* the error terms.

## The matrix

| Cell | Generation | Inversion | Noise | What the cell isolates |
|---|---|---|---|---|
| `LL0` | `y = A x` | linear | no | estimator objective + sensor layout alone |
| `LLN` | `y = A x` | linear | yes | + measurement noise, nothing else |
| `LN0` | `y = A x` | nonlinear | no | deliberate off-diagonal model mismatch |
| `LNN` | `y = A x` | nonlinear | yes | off-diagonal mismatch + noise |
| `NL0` | `y = f_NL(x)` | linear | no | + hydraulic linearisation, nothing else |
| `NLN` | `y = f_NL(x)` | linear | yes | linearisation + noise — realistic linear inverse |
| `NN0` | `y = f_NL(x)` | nonlinear | no | matched nonlinear — the Phase 3 gate, re-run integrated |
| `NNN` | `y = f_NL(x)` | nonlinear | yes | matched nonlinear + noise — principal nonlinear benchmark |

The cell id is not a label attached after the fact: `resolve_cell` maps the three
factor levels to exactly one cell, a test asserts that each id's three characters
reproduce its own factor levels, and every raw row carries `cell_id`,
`generation_model`, `inversion_model` and `noise_enabled` as separate columns so
no analysis has to parse the id.

Historical `N1`/`N2`/`N3` labels are not used anywhere in this workstream.

## Estimators

Linear-inversion cells run all five validated point estimators through the
shipped `point_set_estimation.score_vectors_with_diagnostics` route: nearest
signature, oracle matched filter, NNLS/BVLS, ridge, LASSO. Nonlinear-inversion
cells run the Phase 3 exhaustive one-sparse estimator.

`solver_variant = "repaired"` and `column_scaling = "raw"` are the primary route
and both are recorded on every raw row as well as in the manifest. The repaired
route is chosen because Phase 2B established that the shipped `v1` LASSO fails
its KKT conditions across the diagnostic λ path while the repaired route is valid,
and that `scipy.optimize.nnls` raises on 7 of 132 exact rows under raw columns
while BVLS solves all of them to `1e-14`. The `v1` route is retained for the
historical-compatibility arm, where matching the original package is the point.

Ridge `α_rel = 1e-4` and LASSO `λ = 1e-9` are the frozen benchmark values, used
verbatim. **No hyperparameter selection of any kind runs in this phase.**

## The three controls, and how they are enforced

The differences between cells are only readable as causes if the cells differ in
nothing else. Each control is enforced structurally rather than asserted
afterwards.

### Same hydraulic cases

A case is `(state, true node, magnitude fraction, replicate)`. `run_case`
generates *both* clean observations once — `q a_j` and `f_NL(q e_j)` — from one
state, one node and one magnitude, then hands the same object to every cell that
needs it. A cell has no way to draw a different leak.

Verified in `case_identity_check.csv`: the four clean cells cover an identical
set of 396 cases and the four noisy cells an identical set of 792, and every
`(state, node, fraction)` group carries exactly one magnitude.

### Same noise realisation

`measurement_noise` is keyed by `[study_seed, crc32(state_id), true_node,
fraction_index, replicate]` — and *not* by the cell. `LLN`, `LNN`, `NLN` and
`NNN` therefore add the bit-identical 12-vector to their respective clean
observations. `crc32` rather than `hash()`, because `hash()` on a `str` is salted
per interpreter process and would make a parallel run irreproducible while
looking deterministic inside any single worker.

Verified in `noise_pairing_check.csv` by *recomputing* the vector each cell would
have drawn and comparing bitwise — which tests that the key is a function of the
case, so a cell-dependence introduced later shows up as a mismatch rather than as
a silently different draw. A test additionally asserts the function signature
takes no cell argument at all.

`CLEAN_REPLICATE = -1` marks the noise-free rows, so a noise-free row can never
be mistaken for replicate 0 in a table. `SeedSequence` accepts non-negative
integers only, so `replicate_key` shifts by one: clean keys on 0, replicate `r`
keys on `r + 1`, and the two spaces stay disjoint in the key as well.

### Same tie-break

`tie_generator` is keyed by `[tiebreak_seed, crc32(state_id), true_node,
fraction_index, replicate_key, method_index]` — by the case and the estimator,
not by the cell. The same estimator facing the same tie in two cells breaks it
the same way, so a cell-to-cell difference is never partly a coin toss.

`tie_rng_check.csv` records the two properties that pull against each other: the
stream is reproducible for a repeated case, and it differs across true node,
replicate and method. Both hold for all six estimators.

Selection itself reuses the frozen benchmark's own contract
(`ranked_order_with_tiebreak`) for the linear estimators and Phase 3's
`rank_with_tie_blocks` + `seeded_prediction` for the nonlinear one, so the object
under test is the shipped one.

## Parameter mismatch

Mismatch is not switched off — it is structurally absent. Each state builds one
`WaterNetwork`, and both `A` and the nonlinear observations come from that same
object, so there is no second parameter array for a mismatch to exist between.

On top of that, states drawn from the locked pilot design are generated with
`mismatch_roughness_relative_sd = mismatch_diameter_relative_sd =
mismatch_demand_relative_sd = 0` and `locked_test_mismatch_fraction = 0`, and
`mismatch_assertion` compares each state's `truth` and `nominal` roughness,
diameter, length and demand arrays element-wise and **raises** on any difference.
The assertion runs in the parent process before any hydraulics are spent, and its
result is persisted to `parameter_mismatch_assertion.csv` and the manifest.

`demand_pattern_equivalence` verifies the zeroing changes only `truth`: all 24
locked-design states have nominal demands bit-identical to the frozen design's,
and 0 of 24 remain flagged `is_model_mismatch` against 6 in the frozen design.

## Hydraulic states

`base` is the network's own demand vector — the state Phases 2B and 3 ran on. It
is carried into the matrix so `LL0` and `NN0` can be checked against those gates
on *identical* hydraulics rather than on a merely similar operating point. It is
prepended to the locked design, not substituted for any part of it.

The other states are the locked `PilotStateConfig(seed = 20260814)` design: 6
design + 6 validation + 12 locked-test, spread across low / medium / high demand
periods. Only their demand vectors are taken. Their `A_nominal` is built by
`build_sensitivity` at the production `root_tolerance = 1e-9` and is **discarded**
— this phase rebuilds `A` at the validated `1e-14`, because Phase 2A showed
`1e-9` manufactures separability that lets the clean linear cell score above the
structural ceiling.

Each state's Jacobian is re-measured after construction: all 45 finite-difference
columns are recomputed through the same probe and compared bitwise to `A`, and
their continuity residuals are persisted. `hydraulic_states.csv` carries the
per-state diagnostics, including whether the frozen design considered the state
usable and why not.

## Persistence

One raw row per `(cell, case, estimator)`. Every row carries the cell id and its
three factor levels, the state and its partition and demand period, the true
node, the magnitude fraction and absolute magnitude, the replicate, the candidate
tier and structural class, the prediction and its argmax counterpart, exact and
degeneracy-aware correctness, true-node rank, graph distance, tie counts, both
margins, the magnitude estimate and whether it hit the bound, support size, and
the solver diagnostics for whichever inverse ran.

Metric tables are aggregated by `(cell, method)`, and additionally by magnitude,
by state and by candidate tier. Every metric in the brief's section 15 is
computed from the raw rows rather than stored: exact, degeneracy-aware,
singleton-, structural-, noise-equivalent- and separable-conditioned accuracy;
within-1-hop and within-2-hop; mean/median/p90 graph distance; mean/median/p90
true-node rank; top-k recall at k = 1, 2, 3, 5, 10, 20; and for the
magnitude-estimating arms the absolute and relative error, bias, RMSE and
upper-bound censoring rate.

## Execution and determinism

Work is parallelised over `(state, magnitude fraction, replicate)` blocks. That
unit is deliberate: a block holds *all* 44 candidate nodes and all four
applicable cells, so the shared clean observations and the shared noise vector
never cross a process boundary and the pairing controls cannot be broken by
scheduling. Every random draw is keyed by the case rather than by call order, and
results are re-sorted on a fixed key before anything is written, so worker count
and completion order cannot affect the output.

A run manifest records the commit, the network and sensor set, every state, the
full configuration, the RNG schemes, the tolerances, the frozen hyperparameters,
the mismatch assertion, and the control verifications.
