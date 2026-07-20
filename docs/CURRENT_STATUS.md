# Current Project Status

**Updated:** 2026-07-18
**Canonical network:** `titahi_bay_gloaming_hill_n45_sensors12`
**Maturity:** reproducible research prototype; not field validated or operational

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

### Expanded cross-fitted count-model result

The planned larger run is now complete: 384 training, 360 calibration, and 600
fresh test cases from 24 mutually disjoint simulation seeds. It compared
regularised logistic regression, shrinkage LDA, distance-weighted k-NN, and a
random forest using seed-grouped cross-fitting. Method and count threshold were
selected on calibration data only. All planned cases were retained; the test run
reported zero truth-generation and nonlinear-refinement failures.

Calibration selected logistic regression with a two-leak threshold of 0.70.
The four calibration scores were close, so there is no established advantage
for a more complex count model.

| Method | Exact support | Count accuracy | Mean graph error |
|---|---:|---:|---:|
| Selected stacked model | 40.5% | 71.7% | 0.65 edges |
| Nonlinear BIC-style baseline | 36.5% | 68.7% | 0.89 edges |

The paired exact-support improvement was +4.0 percentage points with a
seed-clustered 95% interval of +1.2 to +7.3 points. Mean graph error improved by
0.23 edges (interval 0.09 to 0.37). The +3.0-point count-accuracy change had an
interval of -2.2 to +7.8 points and is not established.

One-leak count recall was 90.3%, while two-leak recall was 53.0%. Exact two-leak
support was 33% at 0% relative noise, 28% at 1%, and 7% at 5%. Increasing the
calibration data improved the extreme 80% under-detection seen in the preliminary
run but did not make noisy two-leak inference reliable.

The maximum-recall `k=10` control included all ten asset-informed candidates.
Post-run calibration selected `k=10` to meet a 95% recall target: test true-node
recall was 63.5%, 85.5%, and 100% for `k=5`, `k=8`, and `k=10`, respectively.
Mean candidate fits were 14.1, 33.4, and 50.7. Adaptive `k=8` to `k=10`
escalation was therefore calibrated on the development seeds. It expands 45.6%
of calibration cases, reaches 95.6% shortlist recall, and uses 40.76 expected
candidate fits versus 50.49 for fixed `k=10`, a 19.3% reduction. Exact support
was the same as fixed `k=10` (45.6%). These are selection-split results only; a
frozen-policy evaluation on new `16001`--`16010` seeds is the confirmation step.

That confirmation is complete. On 600 new cases the frozen policy expanded
42.2% of cases and reduced expected candidate fits from 50.60 to 40.36 (20.2%),
but reached only 93.0% shortlist recall and therefore missed the 95% target.
Exact support was 37.8%, close to fixed `k=10` at 38.3%; count accuracy was
70.5% versus 70.7%, and graph error was 0.75 versus 0.72 edges. Two-leak count
recall remained 47.0%. The result supports adaptive cost control but not the
current miss-risk classifier as a validated 95%-recall policy.

A conservative v2 policy now adds Ridge boundary, pair-correlation, second-leak
stability, and uncertainty-state features. Its threshold was selected only when
the seed-bootstrap 95% lower calibration-recall bound reached 95%. On 600 new
`17001`--`17010` cases, v2 achieved 96.3% shortlist recall while expanding 51.7%
of cases and using 42.09 expected fits versus 50.78 for fixed `k=10`, a 17.1%
reduction. Exact support was 43.5% versus 43.8%, count accuracy 73.7% versus
73.8%, and graph error 0.76 for both; paired intervals showed no established
downstream degradation. Fifteen percent of cases were marked highly uncertain.

The overall target is now confirmed, but two-leak count recall remains 51.0%
and two-leak shortlist recall at 1% noise was only 92%. True incremental fitting
has been implemented so expanded cases add only the 19 rank-9/10 hypotheses,
but the full confirmation used exhaustive k=10 fits for auditability; a staged
wall-clock benchmark is still required.

An earlier 600-case expanded run reused five preliminary test seeds. It is
retained under `stacked_reranker_expanded/` as a development audit only. The
figures above come from `stacked_reranker_expanded_fresh_holdout/`, whose ten
test seeds (`15001`--`15010`) had not appeared in prior experiments.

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

### Linearisation-limit and robust-linear preliminary result

A controlled benchmark now supplies the true leak support and count while
sweeping leak magnitude, demand/roughness regimes, and connected pipe removal.
Across 112 converged controlled cases, median fixed-`A` response error was 8.8%,
versus 2.1% after recomputing the tangent in the truth regime. At the largest
tested leak magnitude (0.08 L/s per node), median regime-tangent error reached
11.3% for one leak and 12.5% for two leaks. Two-leak superposition error rose
monotonically from 0.15% at 0.002 L/s per node to 4.94% at 0.08 L/s.

Supplying the true support did not remove the linear magnitude error. Median
rate error was 12.9% for the fixed-`A` oracle fit and 3.0% for a tangent recomputed
in the truth regime; matched nonlinear oracle fitting reduced median rate error
to numerical precision. This directly separates model-form error from shortlist
and leak-count mistakes.

The seed-disjoint robustness study tuned models on two clean calibration seeds
and evaluated 180 converged cases from three held-out seeds. Graph-fused LASSO
improved clean top-1 accuracy from Ridge's 50.0% to 66.7%. Under one isolated
sensor outlier, Huber-Ridge achieved 45.8% versus Ridge's 12.5%. In the combined
OOD condition, graph-fused LASSO and Huber-Ridge each achieved 25.0% top-1,
versus 12.5% for Ridge; all methods remained weak. The graph-fused correctness
calibrator had the best mean Brier score (0.169) and ROC AUC (0.758), but
calibration remains preliminary.

One 16-case controlled regime was excluded because its regime sensitivity did
not converge. Twelve of 192 attempted robustness truth cases also failed: four
under 20% demand shift and eight under combined OOD. These failures are retained
in dedicated CSVs. The sample is deliberately modest and has no bootstrap
intervals, so these results motivate a larger preregistered run rather than a
final superiority claim.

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
- No EPANET cross-validation or field/SCADA pressure validation has been done.
- The source tree still uses legacy hyphenated directories and path manipulation;
  packaging metadata exists, but a proper installable namespace remains future work.

## Next decisions

1. Benchmark the implemented incremental `k=8` to `k=10` fitting path end to
   end, including measured wall-clock savings.
2. Improve noisy two-leak count evidence; the expanded classifier comparison did
   not establish superiority over regularised logistic regression.
3. Cross-check the reduced network and sensitivity responses against EPANET.
4. Obtain field pressure/leak data if operational claims are required.
5. Treat a dashboard or deployment API as out of scope until those validation
   steps are complete.
