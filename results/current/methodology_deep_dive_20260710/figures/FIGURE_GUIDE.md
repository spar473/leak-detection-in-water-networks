# Methodology Deep-Dive Figure Guide

All figures are available as 300 dpi PNG and vector PDF. The PDF versions are preferred for papers and slides.

1. `fig01_regularisation_parameter_choice`: use for the claim that measurement-space fit and localisation-space performance are different objectives. The oracle curve is an upper-bound diagnostic, not a deployable selection rule.
2. `fig02_noise_and_proxy_robustness`: use for the factorial noise/model-mismatch story. The vertical axis is a leak-magnitude proxy, not a full hydraulic demand rerun.
3. `fig02b_noise_repeat_intervals`: use when repeat variability matters; bands are empirical 5th-95th percentiles across 25 repeats, or 10 for n75_sensors15.
4. `fig03_uncertainty_coverage_burden`: use for calibrated synthetic candidate-set coverage versus inspection burden. It is not a Bayesian credible-set plot or field calibration.
5. `fig04_local_linear_validity`: use to connect forward-model mismatch to changed localisation decisions. It shows accepted hydraulic comparisons only; n100 had none and n150 convergence was sparse. The 5% line is a visual guide, not a validated acceptance threshold.
6. `fig05_structured_and_iterative_refinement`: use to show that candidate budgets act like regularisation and that lower residuals can coexist with worse locations.
7. `fig06_observability_landscape`: use as the grid-wide context figure linking sensor density, resolved rank, conditioning, and graph error.
