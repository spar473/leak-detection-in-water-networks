# Phase 8 controlled leak-localisation estimator validation

## Technical summary

The primary experiment sends one canonical-parent nonlinear observation and one shared noise vector to all three inverse representations. Gates A-C passed, and the full Parent/Exact estimator check passed.

The table below is unique-parent-location Top-1 under the established 0.1 mm sensor-noise condition, macro-averaged over nine physical candidate locations.

| Estimator | Parent | Exact | Map |
|---|---:|---:|---:|
| nnls_bvls | 0.529 | 0.529 | 0.327 |
| nearest_signature | 0.598 | 0.598 | 0.436 |
| ridge | 0.302 | 0.302 | 0.361 |
| lasso | 0.531 | 0.531 | 0.326 |
| oracle_ml | 0.666 | 0.666 | 0.133 |

Exact reduction is assessed relative to the canonical controlled parent, not as a claim about a field-calibrated real network. Map results test representation fidelity; they do not invalidate the historical n45/s12 estimator work.

## Scope, truth, and scoring

- Primary truth: nonlinear `HydraulicSolver` simulations on the 770-node canonical parent.
- Controlled states: 336. The base/reference state is reported through Gates A/B and is not double-weighted in full-state aggregates.
- Scenarios: one leak at each of 9 unique parent locations, at 5%, 10%, and 20% of that state's total controlled consumption.
- Noise: NN0 (one deterministic observation) and independent Gaussian sensor noise with 0.0001 m standard deviation (30 replicates). Each noise vector is generated once and shared by Parent, Exact, and Map.
- Primary scoring: exact `parent_node_id`; physical distance is shortest pipe length on the canonical parent.
- Secondary scoring: raw candidate record. C6/C9 stay as two columns but one PN0466 location; coefficient mass is summed and fit/similarity scores take the best higher-is-better score.

## Established estimator implementations

| Method | Authoritative implementation | Frozen setting / readout |
|---|---|---|
| Nearest Signature | `pilot_evaluation.localise_nearest_signature` via `point_set_estimation.score_vectors_with_diagnostics` | profiled-amplitude whitened signature score; no magnitude estimate |
| Ridge | `point_set_estimation._score_ridge` | relative alpha 0.0001; absolute coefficient score |
| LASSO | `point_set_estimation._score_lasso_repaired` | alpha 1e-06; repaired non-negative active-set route |
| NNLS | `point_set_estimation._score_nnls_bvls_exact` | BVLS on `[0, inf)`; no tunable hyperparameter |
| Oracle MF | `point_set_estimation._score_oracle_ml` | consumes true magnitude; non-deployable reference, not an upper bound |

All coefficient-based methods use raw physical columns. No column normalisation was introduced. The location shortlist is the established fixed Top-k rule at k=3 and k=5; support uses the established `1e-12` threshold.

## Parent / Exact gates and numerical equivalence

- Gate A (exact-linear reference): PASS.
- Gate B (nonlinear parent truth, base state, NN0): PASS.
- Gate C (states 195, 34, 46, 126, 114, NN0): PASS.
- Full stored-score/ranking equivalence: PASS.

See `parent_exact_equivalence_check.csv` and `parent_exact_full_equivalence_check.csv` for estimator-level score, point, ranking, support, and tie evidence.

## Structural diagnostics

- H2 Nearest Signature robustness: not supported as preregistered.
- H3 magnitude-sensitive degradation: not uniformly supported.
- H4 C1 near-unobservability: supported; Map C1 Top-1 is 0.118 versus 0.341 over other locations.
- H5 C2/C8 artificial ambiguity: supported; Map cross-confusion is 0.007 versus Parent 0.000.
- H6 state robustness: supported.

Candidate-, state-, noise-, C1-, and C2/C8-level tables are retained as CSV rather than inferred from figures.

## Runtime and Phase-9 inputs

`runtime_summary.csv` records nonlinear parent truth generation and each inverse arm/estimator runtime. The inverse matrices all have the same 12x10 shape, so inverse-stage runtime is not a proxy for full-network hydraulic runtime. The optional within-arm nonlinear diagnostic was not run in the primary stage; therefore this package answers localisation fidelity but does not by itself supply a full 770-vs-179-vs-45 nonlinear runtime benchmark.

The evidence may inform Phase 9, but this phase makes no heuristic-reduction go/no-go decision.

## Limitations and interpretation boundary

- Demands, sensors, leaks, magnitudes, and noise are controlled synthetic assumptions.
- The parent is the canonical controlled hydraulic reference, not a field-calibrated real network.
- Sensitivities are finite-difference secants at epsilon `1e-5 m3/s`; nonlinear truth uses larger evaluation leaks.
- Oracle MF uses unavailable true magnitude and is not guaranteed to upper-bound deployable estimators.
- C6/C9 raw-record accuracy is secondary because the node-leak model cannot distinguish those two records.
- No heuristic skeletonisation, sensor/candidate/demand optimisation, multi-leak extension, or new estimator was performed.

## Machine-readable evidence

`validation_summary.json` is the headline index. Raw score/ranking arrays are dimensioned by `array_schema.json`; observation/noise caches are indexed by `observation_index.csv` and `observation_case_index.csv`. `MANIFEST.json` hashes every retained Phase-8 artifact.
