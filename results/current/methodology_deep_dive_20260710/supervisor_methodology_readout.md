# Supervisor Methodology Readout

## 60-Second Summary

- Parameter choice matters: residual-minimising lambda selection was localisation-inferior to the retrospective oracle in 83.3% of 48 dataset/model comparisons.
- Synthetic robustness is now fully repeated: the maximum combined Gaussian-noise and leak-magnitude-proxy stress increased graph error by 3.58 hops on average.
- Candidate-set uncertainty is expensive: only 13.0% of scenario-noisy dataset/model groups had a tested rule reaching 90% complete-support coverage.
- Local-linear evidence is mixed: 46.0% of nonlinear scenario/multiplier conditions produced accepted hydraulic comparisons, while the fully converged n45/n75 controls had 4.2% median mismatch at the 1x leak rate.
- Candidate-budget refinement showed semi-convergence-like behaviour in 70.0% of tested dataset/leak-count configurations.
- Grid-wide sensor density was moderately associated with lower noisy graph error (Spearman rho -0.40), but network size and placement remain confounders.

## Claims Supported Now

1. Residual-space tuning alone is not a reliable proxy for localisation performance.
2. Noise robustness and candidate uncertainty must be reported with graph/Top-k metrics and inspection burden, not residuals alone.
3. Candidate shortlist size acts as a regularisation choice: a lower residual can coexist with a worse location.
4. Local-linear validity is credible for the converged small controls but remains unresolved for the larger cases because nonlinear hydraulic convergence is incomplete.

## Claims Not Supported

- The candidate sets are not Bayesian posterior credible sets and are not field calibrated.
- The leak-magnitude proxy is not a full hydraulic demand or roughness uncertainty experiment.
- The retrospective best-localisation lambda is not a deployable selection rule.
- Regional refinement is not yet a formal graph-structured regularisation objective.
- Larger-case local-linearity conclusions cannot be inferred from failed nonlinear solves.

## Suggested Slide Order

1. `fig06_observability_landscape` - establish the inverse-problem difficulty.
2. `fig01_regularisation_parameter_choice` - show the parameter-choice objective mismatch.
3. `fig02_noise_and_proxy_robustness` and `fig02b_noise_repeat_intervals` - show stress sensitivity and repeat variability.
4. `fig03_uncertainty_coverage_burden` - translate uncertainty into inspection burden.
5. `fig04_local_linear_validity` - separate converged controls from unresolved large cases.
6. `fig05_structured_and_iterative_refinement` - finish with the refinement opportunity and stopping-rule risk.
