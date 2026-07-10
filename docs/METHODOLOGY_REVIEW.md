# Methodology Review

Current as of the completed July 2026 sensor-density methodology deep dive on
branch `kevin-test`. This is the active ENGSCI 721-style audit companion to
`METHOD.md`, `LIMITATIONS.md`, `EXPERIMENT_DESIGN.md`, `RESULTS_SUMMARY.md`,
and `RESULT_SCHEMAS.md`.

## Executive Conclusion

The project now has a strong synthetic inverse-problem methodology baseline.
It demonstrates ill-posedness, separates measurement fit from localisation
performance, evaluates regularisation and constrained solvers, quantifies
candidate-set uncertainty, and reports graph-based engineering outcomes.

The main weakness is no longer missing analysis. It is the gap between
synthetic evidence and a deployable validation protocol. Parameter choices
still need a preregistered calibration/test policy, uncertainty operating points
are not independently or field calibrated, the robustness demand axis is a
leak-magnitude proxy, and large-network nonlinear hydraulic convergence is
incomplete.

## Deep-Dive Scope

| Evidence layer | Coverage |
| --- | --- |
| Sensor-density inventory and identifiability | All 16 existing `n45` to `n150` grid cases |
| Regularisation parameter sweep | 3,840 rows; Ridge, LASSO, and Elastic Net over 80 lambdas |
| Parameter-selection summary | 240 rows; residual, L-curve, graph, within-hop, and Top-5 rules |
| Synthetic candidate-set calibration | 1,280 rows across all 16 cases |
| Repeated robustness | 10,560 rows; four cases with 25 repeats and `n75_sensors15` with 10 |
| Local-linearity checks | 250 attempted scenario/multiplier conditions over five representative cases |
| Regional/structured refinement | 180 controlled representative-case rows |
| Iterative candidate-budget interpretation | 75 rows and 10 dataset/leak-count interpretation summaries |

Primary evidence is under
`results/current/methodology_deep_dive_20260710/`.

## Clean Key Findings

| Area | Result measure | Positive interpretation | Negative interpretation |
| --- | --- | --- | --- |
| Parameter choice | Residual-min selection is worse than the retrospective best-graph lambda in 83.3% of 48 dataset/model comparisons. Median penalty is 0.4-0.5 graph hops by model. | Confirms the ENGSCI 721 distinction between data fit and inverse-solution quality. | Best-graph selection uses leak truth and is an oracle benchmark, not a deployable tuning rule. |
| Synthetic robustness | Maximum combined stress increases mean graph error by 3.58 hops overall. NNLS, Positive Ridge, and Ridge degrade by 4.68, 5.07, and 5.63 hops respectively. | Full 25/10-repeat evidence and 5th-95th percentile bands now replace a one-repeat screen. | The strongest clean solvers are brittle under severe synthetic mismatch. The demand axis is a leak-magnitude proxy, not a hydraulic demand rerun. |
| LASSO robustness interpretation | LASSO changes by -1.05 hops at maximum stress, but starts at 8.15 clean graph hops and about 1.6% Top-5 accuracy. | Shows why changes from baseline must be reported beside absolute performance. | It would be misleading to call LASSO robust from the negative delta alone; its baseline is already poor. |
| Calibrated synthetic uncertainty | Only 7 of 54 valid scenario-noisy dataset/model groups, or 13.0%, have a tested rule reaching 90% complete-support coverage. | Coverage is now linked explicitly to mean and p90 inspection burden. | Successful 90% operating points have high burden: median 82.1 candidates overall; Ridge is lower at about 20 candidates for its two successful groups. This is not field calibration. |
| Local-linear validity | 115 of 250 attempted conditions, or 46.0%, have accepted hydraulic comparisons. Fully converged `n45`/`n75` controls have 4.2% median mismatch at 1x leak rate. | Small-control evidence supports local use of `A` near the baseline. Failed solves are retained rather than imputed. | `n100_sensors20` has 0% accepted comparisons; `n150_sensors18` and `n150_sensors36` have 20% and 10%. Large-case validity remains unresolved. |
| Observability | Sensor density has Spearman rho -0.40 with noisy graph error across 16 cases. Effective rank remains below the sensor-count ceiling. | The trend is directionally consistent with better observability from more sensors. | The relationship is descriptive, not causal; network size, placement, and conditioning confound it. |
| Structured/regional methods | Top-k refinement improves graph error by 1.76 hops on average, with 52.4% mean improved and 17.1% mean worsened. `regional_v2` and `effective_network` improve by 0.72 and 0.64 hops on average. | Structure-aware candidate restriction can materially improve selected configurations. | Results are configuration dependent. Current methods are candidate refinements, not a formal graph-Laplacian, total-variation, or higher-order regularisation objective. |
| Iterative interpretation | Semi-convergence-like behaviour occurs in 70% of 10 dataset/leak-count configurations: 100% for assumed one-leak fits and 40% for assumed two-leak fits. There are 27 settings where residual improves while graph error worsens. | Supports treating candidate budget as a regularisation/stopping choice. | This is an iterative-regularisation analogue, not classical Krylov semi-convergence, and no validated stopping rule exists yet. |

## What Is Strong

- The forward/inverse chain is explicit: network data to hydraulics to local
  sensitivity matrix to noisy measurements to inverse localisation metrics.
- The Hadamard audit is supported by rank, nullity, effective-rank,
  conditioning, singular-value, and column-correlation diagnostics.
- OLS/pseudoinverse instability is demonstrated empirically: excellent
  residual fit does not imply accurate localisation.
- True constrained methods are distinguished from post-hoc clipping.
- Graph distance, within-hop success, geographic error, Top-k coverage,
  inspection burden, and ambiguity metrics are available and prioritised over
  residual norm.
- Parameter choices, oracle evidence, measurement modes, and proxy stress tests
  are labelled explicitly in current outputs.
- Repeat-level robustness and failed hydraulic solves are preserved, making
  variability and failure rates auditable.

## What Is Weak Or Unresolved

- There is no deployable, preregistered regularisation-selection protocol with
  a clean calibration/test split.
- The project has no field-calibrated pressure-noise model, leak archive, or
  independently validated candidate-set coverage.
- The reduced leak-magnitude proxy does not test hydraulic demand, roughness,
  source-head, or common pressure-drift mismatch.
- Large-network hydraulic convergence prevents a complete local-linearity
  conclusion and may indicate numerical, topology, or model-generation issues.
- Regional and iterative methods can improve residuals while worsening
  localisation, so residual-only stopping or ranking is unsafe.
- Sensor-density trends are cross-network associations, not controlled causal
  estimates of sensor value.
- EPANET/WNTR and field-pressure validation remain absent.

## Revised ENGSCI 721 Gap Matrix

| Status | Area | Current evidence | Remaining action |
| --- | --- | --- | --- |
| Covered | Forward versus inverse problem | `METHOD.md` and the implemented chain distinguish hydraulic prediction from leak reconstruction. | Keep this distinction central in the report. |
| Covered | Hadamard well-posedness audit | Existence, uniqueness, and stability limitations are documented and measured spectrally. | Report solver results with rank/correlation context. |
| Covered | Least squares, pseudoinverse, and resolution limitations | OLS instability and minimum-residual/localisation mismatch are demonstrated. | Use OLS as a diagnostic baseline, not a preferred locator. |
| Covered | L2/L1/spectral/constrained solvers | Ridge, LASSO, Elastic Net, TSVD, NNLS, and Positive Ridge are implemented or benchmarked. | Preserve objective and constraint metadata. |
| Partially covered | Regularisation parameter choice | Residual, L-curve, and retrospective localisation rules are compared across the grid. | Choose a deployable calibration/test protocol without test-label leakage. |
| Partially covered | Synthetic noise model | Repeated Gaussian sensor noise is explicit and reproducible. | Replace or supplement the proxy with hydraulic demand/roughness/source mismatch based on a defensible range. |
| Partially covered | Calibrated uncertainty | Synthetic coverage-versus-burden curves and descriptive operating points are available. | Calibrate on one split and evaluate on an untouched split; field calibration remains future work. |
| Partially covered | Local-linear validity | Five leak multipliers and full-hydraulic comparisons are attempted. | Diagnose large-case convergence before making general local-validity claims. |
| Partially covered | Structured regularisation | Top-k, effective-network, regional, and ambiguity-family refinements are controlled and measured. | Compare one formal graph-structured objective under the same harness. |
| Partially covered | Iterative regularisation | Candidate-budget sweeps expose semi-convergence-like behaviour and residual/localisation conflict. | Define and validate an early-stopping rule using held-out localisation metrics. |
| Missing but useful | External hydraulic validation | No EPANET/WNTR or field-pressure cross-check is active. | Cross-check one small representative case before operational hydraulic claims. |
| Out of scope now | Full Bayesian inference, PINNs, operational twin | No field data or validated scaffolding supports these systems. | Do not prioritise them over validation and protocol quality. |

## Questions For The Supervisor

### Final Research Narrative

1. Should the central contribution be framed as an inverse-problem methodology
   study, with algorithmic improvements as secondary evidence?
2. Are graph distance, within-2-hop success, Top-5 coverage, and inspection
   burden acceptable as the primary metric hierarchy for the report?

### Parameter Choice And Uncertainty

3. Should the final deployable parameter protocol use a fixed calibration/test
   split with graph/Top-k validation, while retaining L-curve selection as a
   label-free comparator?
4. What candidate-set coverage target and inspection burden are operationally
   meaningful: for example, 80% coverage with a short list, or 90% coverage
   with a potentially much larger list?
5. Is same-grid synthetic calibration sufficient for the project scope if it
   is clearly labelled, or is an independent synthetic calibration/test split
   required before submission?

### Physics And Validation

6. Should the next technical priority be diagnosing `n100`/`n150` hydraulic
   convergence, or should local-linearity claims be deliberately restricted to
   the converged `n45`/`n75` controls?
7. Which mismatch factors and ranges are defensible for a final robustness
   experiment: nodal demand, pipe roughness, source head, pressure drift, or a
   smaller agreed subset?
8. Is a small EPANET/WNTR cross-check worth prioritising over another inverse
   solver comparison?

### Structured And Iterative Methods

9. Should regional methods remain candidate-refinement case studies, or should
   one formal graph-Laplacian or graph-total-variation objective be added?
10. Is the residual/localisation conflict and candidate-budget stopping result
    strong enough to be a main paper figure, or should it remain a limitation?

## What To Look At Next

### Priority 1: Lock The Evaluation Protocol

1. Define training, calibration, and untouched test roles for every result used
   in the final report.
2. Preregister the parameter-selection metric and tie-breaking rule.
3. Keep retrospective best-graph rows as labelled oracle upper bounds only.
4. Fix the final metric hierarchy and uncertainty coverage/burden target with
   the supervisor.

This is the highest-value next step because it prevents optimistic test-label
selection and makes every later experiment easier to defend.

### Priority 2: Resolve Or Bound Hydraulic Validity

1. Audit failed `n100`/`n150` cases by topology, source connectivity, demand
   balance, initial state, continuation path, and scaled continuity residual.
2. Decide a numerical acceptance policy before rerunning.
3. If convergence cannot be made reliable without changing the model, restrict
   local-linearity claims to converged controls and report failure rates as a
   prototype limitation.

### Priority 3: Replace The Proxy With A Physics-Mismatch Experiment

1. Agree defensible demand, roughness, source-head, and common-drift ranges.
2. Generate measurements with perturbed full hydraulics while solving with the
   nominal `A` to measure model mismatch.
3. Compare fixed `A`, recomputed `A`, and one controlled relinearisation step.

### Priority 4: Make Synthetic Uncertainty Independently Testable

1. Select candidate-set rules on a calibration split.
2. Report coverage and mean/p90 burden on an untouched test split with
   confidence intervals.
3. Compare Top-k, score-mass, and ambiguity-family policies at supervisor-agreed
   operating targets.

### Priority 5: One Formal Structured Method And One Stopping Rule

1. Benchmark a graph-Laplacian Ridge or graph-total-variation objective against
   direct Ridge/NNLS and current regional refinement.
2. Define an early-stopping rule from calibration localisation metrics, then
   test it without retuning.
3. Report cases where residual decreases but graph error increases.

### Defer Unless New Evidence Appears

- Optional `n200+` stress cases;
- full Bayesian inference;
- PINNs or neural surrogates;
- operational deployment claims;
- broad UI work unrelated to validation.

## Claim Boundaries

The current evidence supports claims about synthetic inverse-problem behaviour,
regularisation-objective mismatch, candidate-set coverage/burden, and
configuration-dependent refinement. It does not support field-calibrated leak
probabilities, operational confidence regions, universal solver rankings,
hydraulic validity on all large cases, or deployment recommendations.

## Primary Sources

- `results/current/methodology_deep_dive_20260710/methodology_deep_dive_report.md`;
- `results/current/methodology_deep_dive_20260710/methodology_key_findings.csv`;
- `results/current/methodology_deep_dive_20260710/supervisor_methodology_readout.md`;
- `results/current/methodology_deep_dive_20260710/figures/FIGURE_GUIDE.md`;
- `results/current/methodology_deep_dive_20260710/methodology_deep_dive_manifest.json`.
