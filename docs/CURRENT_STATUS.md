# Current Project Status

**Updated:** 2026-07-13
**Canonical network:** `titahi_bay_gloaming_hill_n45_sensors12`
**Maturity:** reproducible research prototype; not field validated or operational

## Evidence hierarchy

1. Frozen test results under `docs/EVALUATION_PROTOCOL.md` and
   `results/next_phase/evaluation_protocol_20260711/` for linear-grid parameter
   and candidate-policy claims.
2. Canonical nonlinear, unknown-count, and stacked-reranker held-out results as
   a separate fixed-network benchmark track.
3. Retrospective best-parameter, best-rule, and oracle-count rows as
   non-deployable diagnostics.
4. Historical same-grid summaries for provenance, not independent validation.

## Grouped evaluation status

The 16-case linear grid now uses 13 calibration and 12 untouched test scenarios
per dataset. Graph-primary lambda selection did not consistently beat
residual-minimum on test (30 better, 34 tied, 32 worse across 96 comparisons),
and its median oracle gap was 0.25 hops. Scenario-noisy candidate rules that met
coverage on calibration often missed on test and required roughly 58--64
candidates on average among calibration-feasible groups.

An independent CPython 3.12.13 reproduction of the exact Phase 0 baseline
commit passed all 144 tests but did not reproduce the selection outputs
equivalently: 179/864 selected-parameter rows changed, and the candidate-policy
feasibility counts also shifted. The original Python 3.11 package therefore
remains the frozen authority; the Python 3.12 package is retained as an
environment-sensitivity audit rather than substituted into the baseline.

The 250-case hydraulic audit attributes all 135 saved failures to optimizer
stagnation on connected, source-reachable, balanced graphs. Final head states
were not persisted, so the audit is complete for saved status/topology/balance
evidence but partial for state-level diagnostics.

## External hydraulic equivalence status

The preregistered micro-network and canonical `n45_sensors12` baseline both pass
against EPANET 2.2 through WNTR 1.5.0 under matched demand-driven,
zero-elevation, Hazen-Williams assumptions. The comparison applies the audited
local sign convention: EPANET source-referenced total head and oriented flow
equal the negatives of the raw local outputs.

For the canonical 45-node/61-pipe network, transformed-head normalised MAE is
0.146%, normalised maximum head error is 0.201%, flow normalised L1 error is
0.0045%, and all 61 active pipe directions agree. Local and EPANET maximum
continuity residuals are `2.42e-11` and `3.07e-11 m^3/s`. These results establish
close equation-level agreement for the simplified baseline.

The next frozen gate also passed for representative leaks at 1, 5, and 16
source hops. Across the full 12-sensor by 44-non-source-node sensitivity
matrix, local-versus-EPANET relative Frobenius error is 0.201%, normalised
maximum-entry error is 0.217%, minimum column cosine similarity is
0.999999998, maximum column normalised MAE is 0.185%, and singular-value
relative L2 error is 0.201%. Every local and EPANET perturbation converged and
all external-engine physics criteria passed.

The historical-cache branch of the full sensitivity gate remains closed: the freshly computed
local matrix differs from the saved inverse-pipeline `sensitivity_A.npy` by
`1.36e-7` in relative Frobenius norm, above the preregistered `1e-8` cache
reproduction threshold. Repository history shows that the saved matrix
predates later solver-tolerance, residual-scaling, and warm-start changes. The
legacy matrix remains untouched; a separate hashed copy of the validated
current-solver matrix was used for Phase 1E.

The preregistered external-truth inverse comparison completed 216 noiseless
single-leak rows. For all 44 non-source nodes, NNLS Top-1 was 43.2% with the
current local matrix versus 68.2% with the EPANET matrix, and mean Top-1 graph
error was 0.818 versus 0.386 hops. On the ten-node candidate set, NNLS Top-1
was 90% versus 100%; Positive Ridge was 90% with either matrix. The fact that
EPANET-matrix all-node NNLS reaches only 68.2% despite an essentially exact
residual confirms that structural ambiguity remains even without model-form
mismatch. Phase 1 is complete within its controlled scope. These results do not validate
absolute pressure, real elevations, operational boundaries, field
measurements, or SCADA data.

A post-hoc pairwise ambiguity diagnostic confirms that the two engines preserve
essentially the same sensitivity-column geometry: off-diagonal cosine
structures correlate at 0.9999999997, all ambiguity sets match at thresholds
0.95, 0.98, 0.995, and 0.999, and 42/44 nodes retain the same nearest ambiguity
neighbour. This strengthens the structural-ambiguity interpretation without
altering any preregistered gate.

## Hydraulic numerical-stability status

Phase 2 is complete and reviewed. A preregistered seven-size family used the
same seed, generator, local GIS snapshot, case-selection rule, solver settings,
and zero-head initialization for 77 retry-disabled attempts. Convergence is
100% through n75, 81.8% at n90 and n100, 63.6% at n125, and 9.1% at n150. The
first frozen degradation gate is therefore n90 rather than n100.

All 18 failures are finite MINPACK stagnations on connected, source-reachable,
balanced graphs. Every final approximate R factor is numerically full rank, and
condition number alone does not separate successes from failures. Ten failures
remain close to the zero-head initial state. The supported mechanism is local
numerical stagnation interacting with topology and initialization, not a
disconnected or unbalanced network.

Flow-derived initial heads recover all 18 failures and reach 77/77 convergence
without losing a baseline success. Explicit MINPACK diagonal scaling reaches
55/77, recovering four failures but losing eight prior successes. Zero-start
trust-region least squares reaches 0/77 and costs 865 seconds, compared with
1.52 seconds for flow-derived initialization.

The preserved Phase 2E subset contains 33 n75/n100/n150 cases. A separately
preregistered completeness supplement applies the same contract to all 77
controlled cases. EPANET converges on 77/77, including all 18 local failures;
maximum continuity residual is `5.56e-15 m^3/s`. This closes every controlled
failure as local numerical rather than shared hydraulic difficulty. The
complete evidence is under `results/next_phase/hydraulic_numerical_stability_v1/`,
with five publication figures under
`results/next_phase/phase2_publication_figures/`.

## Graph-structured inverse status

Phase 4 is complete within the successful Phase 3 n45–n75 scope. Graph Positive
Ridge improves all-node one-leak mean distance by 0.269 hops under clean data
and 0.123 hops under scenario noise, with seed-clustered intervals below zero.
All primary two-leak intervals cross zero; candidate-clean performance is worse
on average by 0.115 hops. Across 5,760 paired comparisons there are 469 wins,
4,925 ties, 366 losses, and 183 oversmoothing-pattern cases. Unconstrained Ridge
remains the strongest localisation comparator. See `docs/PHASE4_CLOSEOUT.md`.

## What is complete

- Public-GIS-backed reduced topology: 45 nodes and 61 pipes.
- Documented single-source boundary at Gloaming Hill (`PCC_PWRS261`).
- Twelve hypothetical topology-aware sensor locations.
- Ten asset-informed candidate leak nodes; the reservoir is excluded.
- Forward hydraulic solver and finite-difference sensitivity calculation.
- OLS, Ridge, LASSO, Elastic Net, candidate refinement, regional search, and maintenance prototypes.
- Multi-seed statistical benchmark with bootstrap confidence intervals.
- Sensor-placement and demand-uncertainty studies.
- Locked Python 3.12 environment, pytest configuration, and GitHub Actions CI.
- Automated unit and integration tests for hydraulic inputs, benchmark metrics,
  nonlinear refinement, and stacked reranking.

## Cross-seed generalisation status

Phase 3 is complete within a restricted generated scope. The preregistered five-
seed design retained all 25 expected network attempts, but frozen sensitivity
generation succeeded for 12 networks and failed for 13: n45 4/5, n60 5/5,
n75 3/5, n100 0/5, and n150 0/5. Thus, the full-family cross-seed inverse claim
is a no-go; inverse results apply only to successful n45–n75 cases.

Among those cases, residual-minimum minus graph-primary mean graph distance is
`-0.047` hops with a seed-clustered 95% interval of `[-0.241, 0.167]`; only 2/5
seeds favour graph-primary. The test-to-oracle gap is positive in every seed,
pooled at `0.423` hops. Candidate coverage targets transfer incompletely and
require roughly 18–20 inspected nodes when feasible. Complete evidence and five
publication figures are under
`results/next_phase/cross_seed_generalisation_v1/`; the full interpretation is
in `docs/PHASE3_CLOSEOUT.md`.

## Canonical benchmark

The benchmark contains 1,800 independent simulated cases: three seeds, 100
trials per condition, one/two leaks, and 0%, 1%, and 5% relative measurement
noise. Each case is evaluated with four solvers. Leak rates use the network's
documented 0.002--0.08 L/s range.
Regularisation parameters are selected on a separate validation seed containing
25 trials per condition; those cases are excluded from the reported benchmark.

Candidate-constrained overall results:

| Method | Top-1 hit | Top-3 hit | Exact leak set | Mean graph error |
|---|---:|---:|---:|---:|
| Ridge | 49.4% | 77.6% | 34.1% | 2.24 edges |
| OLS | 47.2% | 70.7% | 29.8% | 2.60 edges |
| Elastic Net | 47.6% | 75.9% | 26.7% | 3.30 edges |
| LASSO | 43.1% | 66.6% | 23.6% | 3.38 edges |

Ridge's mean candidate-constrained graph error has a 95% bootstrap interval of
2.09--2.39 edges. Candidate-constrained performance assumes the ten-node
asset-informed shortlist is available. The unrestricted all-node Ridge result
is weaker: 25.3% top-1, 46.6% top-3, and 4.01 mean graph edges.

Noise is the dominant failure mode. Candidate-constrained Ridge top-1 accuracy
is 80.7% for one leak without noise, 35.7% at 1% noise, and 14.0% at 5% noise.
For two leaks, exact-set recovery is 54.3%, 15.0%, and 4.7%, respectively.

Outputs are under:

`results/current/titahi_bay_gloaming_hill_n45_sensors12/canonical_benchmark/`

## Sensor and demand findings

The sensor sweep confirms that more sensors improve top-k coverage and matrix
rank, but exact node recovery remains limited by highly correlated sensitivity
columns. Full-node sensing reaches complete Ridge top-3 coverage on the existing
25-case scenario while Ridge top-1 remains 4%, demonstrating that extra sensors
do not by themselves resolve identical or near-identical node signatures.

Demand uncertainty increases mean matrix conditioning from about 4,689 at the
baseline to about 21,605 at 20% demand perturbation. Hydraulic convergence rates
were 100% at 0% and 5%, 85% at 10%, and 90% at 20%. Metrics for successful cases
remain in `demand_uncertainty_summary.csv`; convergence rates are reported
separately so failed cases are not hidden.

## Nonlinear refinement result

A separate 360-case benchmark generates measurements with full nonlinear
hydraulic solves, then refines the Ridge top-five shortlist. Overall results:

| Method | Top-1 hit | Exact leak set | Mean graph error | Mean runtime |
|---|---:|---:|---:|---:|
| Ridge | 58.3% | 39.7% | 1.58 edges | 0.009 s |
| Linear refinement | 83.1% | 62.5% | 0.46 edges | 0.002 s |
| Nonlinear refinement | 83.6% | 66.1% | 0.38 edges | 0.215 s |

The paired nonlinear-minus-linear exact-set improvement is 3.6 percentage
points with a 95% bootstrap interval of 1.4--6.1 points (15 nonlinear wins and
2 losses). The main gain is two noiseless leaks: 85.0% exact recovery versus
65.0% for linear refinement. At 1% noise the two-leak gain is small, and at 5%
noise exact recovery is unchanged; shortlist recall becomes the limiting factor.

These figures are the historical same-model baseline. The benchmark implementation
has since been hardened: truth now uses independently perturbed roughness and
demands, observations include an absolute sensor-noise floor and common drift,
inference no longer receives clean-response-derived per-sensor weights, and
confidence intervals resample complete seeds. The historical figures must not be
presented as results of the hardened protocol; a new full run is required.

Optuna integration now tunes Ridge regularisation, nonlinear evaluation budget,
pressure-bias fitting, leak-count complexity, and Ridge-informed reranking using
validation seeds disjoint from final benchmark seeds. The benchmark now defaults
to fitting both one- and two-leak hypotheses; true count is available only through
the diagnostic flag `--oracle-leak-count`.

### Unknown leak-count and reranking result

The new model-selection layer was tested on 60 held-out cases from five seeds.
Exact support is awarded only when both the inferred count and all selected nodes
are correct.

| Configuration | Exact support | Count accuracy | Mean graph error | Runtime |
|---|---:|---:|---:|---:|
| Untuned unknown count (`k=5`) | 26.7% | 56.7% | 0.62 edges | 0.67 s |
| Tuned unknown count (`k=3`) | 35.0% | 65.0% | 0.82 edges | 0.25 s |
| Matched oracle-count control (`k=3`) | 40.0% | 100% | 0.97 edges | 0.12 s |

Against the untuned unknown-count baseline, tuning improved exact support and
count accuracy by 8.3 percentage points; both seed-cluster bootstrap intervals
were +1.7 to +15.0 points. Graph error worsened by 0.20 edges (interval +0.03 to
+0.40 worse), showing a precision-versus-spatial-error tradeoff. Supplying true
count increased exact support by another 5.0 points on the matched control.

A separate fixed-top-eight study achieved 83.3% true-shortlist recall but only
23.3% exact support and 46.7% count accuracy on 30 held-out cases. It overfit its
small validation sample and frequently selected two leaks for single-leak cases.
That parameter set is retained as a negative result and is not recommended. A
larger count-calibration set or cross-fitted count classifier is required before
claiming an improved top-eight reranker.

### Stacked reranker result

A learned stacker now combines Ridge ranking, linear residuals, and nonlinear
hydraulic candidate fits. It uses separate logistic models for leak count and
candidate-set ranking, with disjoint training, threshold-calibration, and test
seeds. The preliminary run used 36 training, 12 calibration, and 30 held-out
cases with a fixed top-eight shortlist.

| Method | Exact support | Count accuracy | Mean graph error |
|---|---:|---:|---:|
| BIC/Ridge-prior reranker | 30.0% | 56.7% | 0.90 edges |
| Stacked reranker | 50.0% | 60.0% | 1.17 edges |

The paired exact-support improvement is +20 percentage points with a seed-
clustered 95% bootstrap interval of +10 to +30 points (seven wins, one loss).
Count-accuracy improvement is only +3.3 points with an interval spanning zero,
and graph error is statistically inconclusive. The stacker therefore improves
candidate-set selection when the count is correct, but still under-detects second
leaks: it predicted one leak for 12 of 15 two-leak test cases. This remains a
small preliminary result and requires a larger calibration/test run.

### Hardened preliminary result

A ten-trial Optuna study used three validation seeds and selected an eight-node
shortlist, Ridge alpha `1.46e-12`, 45 nonlinear evaluations, and common pressure-
bias fitting. The selected configuration and the untuned default were then run
on the same 150 cases from five untouched seeds:

| Configuration | Exact leak set | Mean graph error | Mean runtime | True leaks shortlisted |
|---|---:|---:|---:|---:|
| Default nonlinear (`k=5`) | 48.0% | 0.93 edges | 0.33 s | 60.0% |
| Optuna nonlinear (`k=8`) | 49.3% | 0.72 edges | 1.49 s | 81.3% |

The paired exact-set change is +1.3 percentage points with a seed-clustered 95%
bootstrap interval of -4.0 to +6.7 points, so an exact-recovery gain is not yet
established. Mean graph error improved by 0.21 edges, with a paired 95% interval
of 0.01 to 0.37 edges. Optuna therefore found a credible spatial-error improvement,
mostly by increasing shortlist recall, but runtime increased roughly 4.5 times.
This is a preliminary 150-case result, not a replacement for a larger canonical run.

## Interpretation

The prototype supports regional and candidate-shortlist localisation. It does
not support a claim of reliable exact-node detection under realistic uncertainty.
The current strongest method is Ridge when candidate nodes are known, but its
advantage degrades sharply under measurement noise and model mismatch.

## Remaining research risks

- Measurements remain synthetic. The hardened nonlinear benchmark introduces
  controlled hydraulic mismatch, but still uses the project's own solver family.
- Sensor locations, demands, leak events, and some pipe attributes are modelled
  assumptions rather than observed operations data.
- Hyperparameters now use a disjoint validation split, but the alpha grids and
  global selection objective should still be tested in a preregistered protocol.
- The hydraulic model lacks pumps, valves, tanks, pressure-dependent demands,
  multiple fixed-head boundaries, and time dynamics.
- Phase 2 resolves the controlled n75-to-large-network stagnation mechanism and
  identifies a successful initialization intervention, but it uses one generated
  seed family. Size and topology remain confounded, and the intervention is not
  yet the default solver policy.
- Phase 1 external validation is complete for the zero-elevation, noiseless,
  single-leak scope. The legacy sensitivity cache remains frozen and separate
  from the versioned current-solver matrix used in Phase 1E. Absolute pressure,
  real elevations, multiple leaks, pressure-dependent leakage, noise, and
  field/SCADA data remain unvalidated.
- The source tree still uses legacy hyphenated directories and path manipulation;
  packaging metadata exists, but a proper installable namespace remains future work.

## Next decisions

1. Begin the frozen Phase 3 cross-seed generalisation orientation and protocol.
2. In Phase 3, keep flow-derived initialization as a separately labelled tested
   intervention until it transfers across independent generation seeds.
3. Expand and cross-fit the stacked leak-count model only when the phased
   validation roadmap reaches that work.
4. Obtain field pressure/leak data if operational claims are required.
5. Treat a dashboard or deployment API as out of scope until those validation
   steps are complete.
