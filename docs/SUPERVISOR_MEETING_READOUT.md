# Supervisor Meeting Readout

## 60-Second Status

The 16-case sensor-density study now has a reproducible grouped calibration/test
protocol: 13 calibration and 12 untouched test scenarios per dataset. The
result is cautionary. Calibration graph-primary selection did not reliably beat
residual-minimum on test, and candidate rules frequently lost their calibration
coverage while retaining high inspection burden.

The strongest overall narrative remains that measurement residual and leak
localisation are different objectives. The newest evidence shows that this
affects parameter choice, uncertainty reporting, and iterative stopping, not
only raw OLS.

The hydraulic audit also narrows all 135 saved n100/n150 failures to optimiser
stagnation on connected, source-reachable, balanced networks. This supports a
targeted numerical diagnostic next, not a change to the hydraulic equations.

## Recent Evidence

| Question | Result | Interpretation |
| --- | --- | --- |
| Does residual-min tuning select the best locator? | No. It is worse than the retrospective best-graph lambda in 83.3% of 48 comparisons, with a typical 0.4-0.5 hop penalty. | Parameter selection must be treated as a modelling decision. The best-graph row is an oracle upper bound. |
| Are the clean inverse solvers robust to severe synthetic mismatch? | NNLS, Positive Ridge, and Ridge lose 4.68, 5.07, and 5.63 graph hops at maximum combined stress. | Strong clean performance does not imply robustness. The current mismatch axis is still a leak-magnitude proxy. |
| Is LASSO robust? | Its maximum-stress graph error improves by 1.05 hops, but its clean baseline is already 8.15 hops and Top-5 is about 1.6%. | The delta alone is misleading; absolute baseline performance must be shown. |
| Can candidate sets provide 90% complete-support coverage? | Only 7 of 54 valid noisy dataset/model groups reach 90%; successful operating points require a median 82.1 candidates overall. | Synthetic uncertainty is now measurable, but no practical universal operating point exists. |
| Is the local sensitivity matrix valid? | Accepted hydraulic comparisons are available for 46% of 250 attempts. The converged `n45`/`n75` controls have 4.2% median mismatch at 1x. | Small-control evidence is useful, but `n100` has no accepted comparison and `n150` is sparse. |
| Do structured refinements help? | Top-k improves graph error by 1.76 hops on average; `regional_v2` and `effective_network` improve by 0.72 and 0.64. | Promising but configuration dependent; these are refinements rather than formal structured regularisation. |
| Is there semi-convergence-like behaviour? | Yes in 70% of dataset/leak-count configurations, with 27 settings where residual improves while graph error worsens. | Candidate budget behaves like a regularisation/stopping choice. |

## Positives

- The full forward-to-inverse chain is reproducible and documented.
- The inverse-problem narrative is supported by spectral diagnostics and
  localisation metrics, not only qualitative argument.
- The repeated robustness matrix is complete and reports empirical variation.
- Oracle, proxy, diagnostic, and deployable evidence are now labelled.
- Failed nonlinear solves remain visible in convergence rates.
- The results can support a coherent paper sequence: identifiability,
  parameter-choice mismatch, robustness, uncertainty burden, validity, then
  refinement.

## Negatives And Risks

- The grouped protocol is in place, but only 13 calibration and 12 test
  scenarios are available per dataset and they share one generator seed.
- Candidate uncertainty is synthetic, same-grid, and expensive at high
  coverage; it is not a posterior or field confidence set.
- The demand-perturbation label represents a leak-magnitude proxy, not a full
  demand/roughness hydraulic rerun.
- Large-case nonlinear hydraulic convergence is too weak for broad
  local-linearity claims.
- Regional and iterative gains are not universal, and residual improvement can
  worsen localisation.
- Cross-network sensor-density trends are confounded by graph and placement
  differences.

## Decisions Needed From The Supervisor

1. Confirm whether the paper should be framed primarily as an inverse-problem
   methodology study rather than a competition to identify one best solver.
2. Approve the primary metric hierarchy: mean/median graph distance,
   within-2-hop success, Top-5 coverage, geographic error, and inspection
   burden.
3. Ratify graph-primary and residual-minimum as separate evidence classes;
   L-curve is currently a weak label-free comparator.
4. Choose an uncertainty operating target and acceptable candidate burden.
5. Decide whether the frozen protocol must be repeated on new scenario seeds
   before the final submission.
6. Decide whether to invest next in large-network hydraulic convergence or
   explicitly limit local-validity claims to converged controls.
7. Approve realistic ranges for demand, roughness, source-head, and pressure
   drift perturbations.
8. Decide whether one EPANET/WNTR cross-check has higher value than adding
   another inverse solver.
9. Decide whether a formal graph-Laplacian/graph-TV method is necessary, or
   whether regional refinement should remain a case study.
10. Confirm whether the residual-versus-localisation stopping conflict should
    be a headline result.

## Recommended Next Work

1. Ratify the frozen selection hierarchy and choose an operational candidate
   coverage/burden target without using the new test rows to retune it.
2. Persist final hydraulic states and test explicit numerical retry flags for
   the n100/n150 optimizer-stagnation cases.
3. Replace the leak-magnitude proxy with one controlled full-hydraulic mismatch
   experiment using supervisor-approved perturbation ranges.
4. Repeat the frozen candidate-set policy on new generation seeds; do not tune
   the rule grid from the current test rows.
5. Add at most one formal graph-structured regulariser and compare it under the
   same evidence harness.
6. Define an early-stopping rule using calibration localisation metrics and test
   it without retuning.

Do not prioritise PINNs, full Bayesian inference, optional `n200+` cases, or
general UI work until the validation protocol and hydraulic scope are settled.

## Meeting Figures

Use `results/current/methodology_deep_dive_20260710/figures/FIGURE_GUIDE.md`.
Recommended order:

1. `fig06_observability_landscape`;
2. `fig01_regularisation_parameter_choice`;
3. `fig02_noise_and_proxy_robustness`;
4. `fig03_uncertainty_coverage_burden`;
5. `fig04_local_linear_validity`;
6. `fig05_structured_and_iterative_refinement`.
