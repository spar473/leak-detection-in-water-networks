# ML Pipeline Research Plan

**Status:** implementation plan informed by primary literature
**Scope:** infer one versus two simultaneous leaks, improve shortlist recall, and evaluate on seed-disjoint synthetic cases
**Constraint:** all evidence remains synthetic and is not operational or field validation

## Current diagnosis

The preliminary 30-case stacker improves exact support recovery from 30% to
50% relative to the nonlinear BIC-style baseline, but predicts one leak for 12
of 15 two-leak cases. The selected count threshold came from only 12 calibration
cases. All true nodes were present in the eight-node shortlist in 25 of 30 test
cases, so failures occur both before and after candidate generation.

The immediate research question is therefore not "which large neural network
should replace the pipeline?" It is:

> Which small-data, uncertainty-aware count model most reliably distinguishes
> one from two leaks after physics-based fitting, and how much performance is
> lost to shortlist recall rather than count/ranking error?

## Findings from the literature

1. Residual-space classification is well established for water networks. Early
   work trains statistical classifiers on hydraulic pressure residuals while
   varying demand, sensor noise, and leak magnitude
   ([Ferrandez-Gamot et al., 2015](https://doi.org/10.1016/j.ifacol.2015.09.531)).
   A later comparison found SVM competitive under combined uncertainty, while
   also evaluating nearest-neighbour, Bayesian, and neural classifiers
   ([Quiñones-Grueiro et al., 2018](https://doi.org/10.1016/j.ifacol.2018.09.609)).

2. Bayesian-style classification is a natural match for simulator-derived
   uncertainty. Probability densities for residuals have been calibrated from
   hydraulic simulations spanning demand, leak-size, and sensor uncertainty
   ([Soldevila et al., 2017](https://doi.org/10.1016/j.jprocont.2017.03.015)).
   This supports testing a regularised generative classifier, but the project's
   current sample is too small for an unrestricted covariance estimate.

3. Two simultaneous leaks have been treated with k-NN and discriminant
   classifiers after dividing the network into zones, partly to control the
   combinatorial search. Relaxed neighbouring-node criteria are used to express
   spatial ambiguity rather than requiring exact nodes in every case
   ([Pérez-Pérez et al., 2023](https://doi.org/10.3390/w15173090)).

4. Successful multi-leak systems are commonly hierarchical. Pressure-leak
   duality iteratively updates a hydraulic model and diagnoses simultaneous
   leaks ([Steffelbauer et al., 2022](https://doi.org/10.1061/%28ASCE%29WR.1943-5452.0001515)).
   Another simulation/ML framework separates calibration, leak identification,
   and stepwise localization
   ([Li et al., 2022](https://doi.org/10.1061/%28ASCE%29WR.1943-5452.0001574)).
   This supports adaptive shortlist expansion rather than evaluating a very
   large candidate set for every case.

5. Topology can reduce ambiguous search regions. Residual evidence has been
   combined with graph paths and hydraulic resistance to form leak likelihoods
   ([Alves et al., 2021](https://doi.org/10.3390/s21227551)), while graph-based
   interpolation plus dictionary classification has been evaluated on L-TOWN
   ([Irofti et al., 2022](https://arxiv.org/abs/2110.06372)). Information-theory
   sensor placement also explicitly targets informative, non-redundant pressure
   measurements ([Santos-Ruiz et al., 2022](https://doi.org/10.3390/s22020443)).

6. Evaluation design is as important as model choice. The BattLeDIM challenge
   uses time-ordered SCADA data and multiple events to compare full detection
   and isolation workflows
   ([Vrachimis et al., 2022](https://zenodo.org/record/6641304)). Recent primary
   work demonstrates that random splits can substantially inflate reported leak
   localization accuracy
   ([Wee et al., 2025](https://doi.org/10.3390/w17131988)). Seed-grouped splits
   are therefore mandatory here; a future time-series dataset should also use
   temporal splits.

## Methods selected for the first count experiment

All methods receive the same case-level features from Ridge, linear fits, and
nonlinear hydraulic fits. Candidate ranking remains a regularised logistic
model so the count comparison changes one component at a time.

| Count method | Reason for inclusion | Main risk |
|---|---|---|
| Regularised logistic | Current interpretable baseline | Only linear feature effects |
| Shrinkage LDA | Regularised Bayesian/generative comparison | Gaussian class assumption |
| Distance-weighted k-NN | Directly motivated by two-leak literature | Sensitive to scaling and sparse coverage |
| Random forest | Nonlinear interaction control for tabular features | Can overfit simulator-specific patterns |
| Nonlinear BIC-style rule | Existing physics/model-selection baseline | Complexity penalty and noise model may be misspecified |

SVM is deferred from the first probability comparison because its probability
calibration would add another nested calibration problem. Neural networks and
GNNs are also deferred: 36 training cases are not credible support for them,
and the current data contain independent snapshots rather than operational time
series.

## Expanded seed-disjoint protocol

The expanded runner defaults to:

| Split | Seeds | Trials per count/noise condition | Cases |
|---|---:|---:|---:|
| Training | 8 | 8 | 384 |
| Threshold calibration | 6 | 10 | 360 |
| Final holdout | 10 | 10 | 600 |
| **Total** | **24 disjoint seeds** |  | **1,344** |

There are six conditions per seed: one/two leaks crossed with 0%, 1%, and 5%
relative noise. Calibration therefore contains 180 two-leak cases, including
120 noisy two-leak cases. The final holdout has 100 cases per condition and must
not be used to choose the classifier, threshold, shortlist strategy, or feature
set.

Model choice and the count threshold are selected using calibration data only.
Training cross-fitting keeps every simulation seed wholly within one fold.
Confidence intervals resample complete test seeds.

## Shortlist-recall experiment

Shortlist development should use only training and calibration seeds.

1. Establish the recall/runtime curve for Ridge top-k at `k = 5, 8, 10`. On the
   canonical asset-informed ten-node candidate set, `k = 10` is an all-candidate
   control, not evidence of a scalable shortlist method.
2. Test a fixed-budget ambiguity expansion: retain high-Ridge core nodes, then
   use sensitivity-column similarity and graph proximity to add alternatives
   that are hydraulically indistinguishable from the core. This follows the
   literature's zone and relaxed-neighbour reasoning.
3. Test hierarchical escalation: run `k = 8` first and expand toward `k = 10`
   only when count probability, ranking margin, or residual fit indicates low
   confidence.
4. Freeze the selected strategy before running the final ten holdout seeds.

Primary shortlist metrics are all-true-node recall, mean nonlinear evaluations,
runtime, and exact-support recovery. Recall must always be reported beside
candidate-set size because a larger shortlist improves recall mechanically.

## Decision metrics

The count comparison must report:

- one-leak and two-leak recall separately;
- balanced accuracy and count Brier score;
- exact support and graph distance after ranking;
- metrics by noise condition;
- calibration curves and the selected threshold;
- seed-clustered confidence intervals and convergence/failure counts.

The winning method is chosen by a preregistered calibration objective that
prioritises two-leak recall and exact support while constraining one-leak false
alarms. Final holdout results are reported once, including negative results.

## Implementation status

- Seed-grouped cross-fitting is implemented.
- Logistic, shrinkage LDA, distance-weighted k-NN, and random-forest count models
  are implemented behind the same interface.
- `scripts/run_leak_count_model_comparison.py` compares the methods on saved
  feature splits and labels the current, already-inspected split exploratory.
- `scripts/run_stacked_reranker_benchmark.py` now defaults to the expanded
  24-seed, 1,344-case protocol and writes to
  `stacked_reranker_expanded_fresh_holdout/` so historical results are not
  overwritten.
- The shortlist recall/candidate-fit audit is implemented. Adaptive expansion
  is now implemented as a class-balanced logistic miss-risk model using only
  evidence available after the `k=8` fits.

## Expanded benchmark result (2026-07-11)

The complete 1,344-case run produced all 384 training, 360 calibration, and 600
test cases. The test benchmark recorded zero truth-generation failures and zero
nonlinear-refinement failures.

Calibration selected regularised logistic regression at a two-leak threshold of
0.70. The four methods were close: logistic's calibration score was 0.608,
shrinkage LDA 0.606, random forest 0.594, and k-NN 0.587. This does not support a
claim that a more complex count classifier is better.

An initial expanded run reused five historical exploratory test seeds. It is
retained as a development audit and is not used for the final generalization
claim. The frozen development features and calibration choice were subsequently
evaluated on ten previously unused test seeds (`15001`--`15010`). On that fresh
600-case holdout:

| Method | Exact support | Count accuracy | Mean graph error |
|---|---:|---:|---:|
| Selected stacked model | 40.5% | 71.7% | 0.65 edges |
| Nonlinear BIC-style baseline | 36.5% | 68.7% | 0.89 edges |

The paired exact-support improvement was 4.0 percentage points with a
seed-clustered 95% interval of 1.2 to 7.3 points. Mean graph error improved by
0.23 edges with an interval of 0.09 to 0.37. Count accuracy improved by 3.0
points, with an interval of -2.2 to 7.8, so count improvement is not established.

The selected classifier correctly identified 271/300 one-leak cases (90.3%) and
159/300 two-leak cases (53.0%). Exact two-leak support fell from 33% without
relative noise to 28% at 1% noise and 7% at 5% noise. Leak-count inference and
noisy two-leak separation therefore remain the primary modelling problem.

The calibration-selected shortlist result was:

| k | Calibration recall | Test recall | Mean test candidate fits |
|---:|---:|---:|---:|
| 5 | 58.1% | 63.5% | 14.1 |
| 8 | 83.6% | 85.5% | 33.4 |
| 10 | 100.0% | 100.0% | 50.7 |

Only `k=10` met the preregistered 95% recall target, but it is the complete
ten-node asset prior and the full run took roughly 50 minutes. The next experiment
should therefore calibrate hierarchical `k=8` to `k=10` escalation on ambiguous
cases, aiming to recover most of the missing 15.8 percentage points while
avoiding the all-pairs cost on confident cases.

## Adaptive-shortlist development result (2026-07-18)

The expansion classifier was fitted on the eight training seeds. Its threshold
was selected on the six seed-disjoint calibration seeds; neither the previously
inspected `15001`--`15010` holdout nor the new confirmation seeds were used.
At threshold 0.46, the development comparison was:

| Policy | Shortlist recall | Cases expanded | Mean candidate fits | Exact support | Count accuracy | Mean graph error |
|---|---:|---:|---:|---:|---:|---:|
| Fixed `k=8` | 83.6% | 0.0% | 33.16 | 42.5% | 75.3% | 0.85 |
| Adaptive `k=8` to `k=10` | 95.6% | 45.6% | 40.76 | 45.6% | 75.6% | 0.73 |
| Fixed `k=10` | 100.0% | 100.0% | 50.49 | 45.6% | 75.0% | 0.74 |

The adaptive policy met the 95% overall recall target and reduced expected
candidate fits by 19.3% relative to fixed `k=10`. It expanded much more often
at 5% noise (73.3% across both leak counts) than at 0--1% noise. This is a
development selection result, not a generalisation estimate. Candidate-fit cost
is simulated from complete maximum-`k` feature tables; the confirmation run
still fits every `k=10` candidate so unexpanded misses can be audited.

## Frozen adaptive confirmation (2026-07-18)

The policy was frozen at threshold 0.46 and evaluated on 600 new cases from
seeds `16001`--`16010`. All ten seeds and all planned cases completed.

| Policy | Shortlist recall | Cases expanded | Mean candidate fits | Exact support | Count accuracy | Mean graph error |
|---|---:|---:|---:|---:|---:|---:|
| Fixed `k=8` | 82.5% | 0.0% | 33.23 | 37.2% | 69.5% | 0.83 |
| Adaptive `k=8` to `k=10` | 93.0% | 42.2% | 40.36 | 37.8% | 70.5% | 0.75 |
| Fixed `k=10` | 100.0% | 100.0% | 50.60 | 38.3% | 70.7% | 0.72 |

The adaptive policy reduced expected fits by 20.2% and nearly matched fixed
`k=10` downstream metrics, but it failed the preregistered 95% shortlist-recall
target. It recovered 63 of 105 base-shortlist misses while unnecessarily
expanding 190 already-covered cases. Shortlist recall was weakest for two leaks
at 0% and 1% noise (91% and 87%) and for one leak at 5% noise (93%). This holdout
must not now be used to lower the expansion threshold.

Relative to the nonlinear BIC-style baseline on these cases, adaptive exact
support was 2.2 percentage points higher, but its seed-clustered 95% interval
was -3.3 to +7.7 points. Mean graph error improved by 0.14 edges, with an
interval of 0.01 to 0.30. Two-leak count recall remained only 47%, confirming
that shortlist expansion does not solve the count-inference bottleneck.

Against fixed `k=10`, the adaptive policy saved 10.24 candidate fits per case
(seed-clustered 95% interval 9.28 to 11.18). Its exact-support change was -0.5
points (interval -1.8 to +1.0), and graph error was 0.03 edges worse (interval
0.06 worse to 0.01 better); neither downstream difference was established.

## Conservative v2 adaptive confirmation (2026-07-18)

V2 added Ridge rank-8/9/10 boundary evidence, pair-signature correlation,
second-leak rate and residual-margin features, explicit `confident`, `uncertain`,
and `highly_uncertain` states, and a new selection rule: the seed-bootstrap 95%
lower confidence bound for calibration shortlist recall had to reach 95%.
Logistic regression remained the selected count model at both shortlist sizes.

The development threshold moved from 0.46 to 0.37. Calibration recall was 96.4%
with a 95.6% lower bound, 55.6% expansion, 16.1% high-uncertainty review flags,
and 42.47 mean candidate fits. The complete policy was frozen before evaluating
seeds `17001`--`17010`.

All 600 new cases completed with zero truth-generation or nonlinear failures:

| Policy | Shortlist recall | Cases expanded | Review flags | Mean candidate fits | Exact support | Count accuracy | Mean graph error |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed `k=8` | 86.5% | 0.0% | 0.0% | 33.27 | 44.2% | 72.8% | 0.78 |
| Adaptive v2 | **96.3%** | 51.7% | 15.0% | **42.09** | 43.5% | 73.7% | 0.76 |
| Fixed `k=10` | 100.0% | 100.0% | 0.0% | 50.78 | 43.8% | 73.8% | 0.76 |

V2 therefore met the preregistered overall recall target and saved 8.69 fits per
case, or 17.1%, relative to fixed `k=10`. The seed-clustered 95% interval for
the fit reduction was 8.27 to 9.16. Adaptive-minus-fixed changes in exact support
(-0.3 points), count accuracy (-0.2 points), and graph error (+0.003 edges worse)
all had intervals spanning zero.

The result remains weaker for two leaks: count recall was 51.0%, and shortlist
recall for two leaks at 1% noise was 92%, despite overall recall passing 95%.
The policy should therefore report its uncertainty state and condition-specific
limitations rather than imply uniform reliability.

Relative to nonlinear BIC on the same holdout, adaptive v2 improved exact support
by 7.7 points (95% interval 3.7 to 11.3), count accuracy by 6.0 points (3.3 to
9.2), and graph error by 0.28 edges (0.18 to 0.37). These improvements are
established on this synthetic protocol, not field validation.

True incremental fitting is implemented in `research_pipeline/staged_reranker.py`:
confident cases stop after the 36 k=8 single/pair hypotheses, while expanded
cases fit only the 19 additional hypotheses involving ranks 9 or 10. The
confirmation above deliberately fitted all k=10 candidates for auditability, so
the 17.1% saving remains a candidate-fit estimate until a dedicated staged
wall-clock benchmark is run.
