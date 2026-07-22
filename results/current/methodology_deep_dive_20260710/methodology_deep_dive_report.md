# Methodology Deep Dive Report

This report consolidates synthetic sensor-density-grid evidence for ENGSCI 721 methodology gaps.

## Scope

- Grid cases inventoried: 16.
- Parameter-choice selected rows: 240.
- Uncertainty-calibration rows: 1280.
- Noise-robustness rows: 10560.
- Local-linearity rows: 825.
- Iterative-refinement rows: 75.
- Regional-refinement rows: 180.

## Main Interpretation

- The sensor-density grid is suitable as the broad evidence layer because all 16 n45-n150 cases have generated scenarios and inverse diagnostics.
- Regularisation choices should be reported as modelling decisions; residual-space choices are not automatically localisation-optimal.
- Uncertainty results here are empirical synthetic calibration of candidate sets, not Bayesian posterior inference or field confidence.
- Local-linear sensitivity validity is leak-size and network dependent; n100 had no accepted nonlinear comparisons and n150 convergence was sparse.
- Regional and candidate-refinement methods remain configuration-dependent structured refinements.

## Key Artifacts

- `grid_inventory.csv`
- `parameter_choice_grid_summary.csv`
- `uncertainty_calibration_grid.csv`
- `noise_robustness_representative_cases.csv`
- `local_linearity_representative_cases.csv`
- `grid_identifiability_trends.csv`
- `regional_refinement_grid_subset.csv`
- `iterative_refinement_summary.csv`
- `methodology_deep_dive_gap_matrix.csv`

## Robustness Scope

- The planned repeat matrix is complete (n100_sensors20: 25, n150_sensors18: 25, n150_sensors36: 25, n45_sensors12: 25, n75_sensors15: 10).
- Repeat bands are empirical 5th-95th percentiles across independent synthetic perturbations.
- The demand-perturbation axis remains a reduced leak-magnitude proxy; it does not recompute hydraulic demands or A.

## Parameter Choice Snapshot

- Best-graph rows generated for 48 dataset/model combinations.

## Local-Linearity Scope

- Accepted hydraulic comparisons: 46.0% of 250 attempted conditions.
- No accepted nonlinear comparisons were available for: n100_sensors20.
- Local-linearity curves and summaries exclude failed hydraulic solves rather than imputing them.

## Uncertainty Snapshot

- Highest coverage row: n45_sensors12 nnls score_mass=0.9 coverage 1.000, mean candidates 2.00.

## Evidence Snapshot

- Residual-min selection was worse than the retrospective best-graph lambda: 83.3% of dataset/model combinations (48 grid dataset/model combinations).
- Mean graph-error change at the maximum combined synthetic stress: 3.581 graph hops (five representative cases; planned 25/10 repeats).
- Dataset/model groups with an available candidate rule reaching 90% complete-support coverage: 13.0% of groups (all 16 grid cases under scenario-noisy measurements).
- Accepted nonlinear hydraulic comparisons across attempted scenario/multiplier conditions: 46.0% of attempted conditions (250 conditions across five representative cases).
- Median relative mismatch at 1x leak rate in the fully converged n45/n75 controls: 0.042 relative mismatch (two fully converged representative controls, 10 scenarios each).
- Best average tested refinement family: topk: -1.760 refined minus direct graph hops (five representative cases and controlled top-k settings).
- Dataset/leak-count configurations showing semi-convergence-like candidate-budget behaviour: 70.0% of configurations (10 representative dataset/leak-count configurations).
- Spearman association between sensor density and scenario-noisy graph error: -0.398 Spearman rho (16 grid cases).

## Presentation Figures

- Publication-ready PNG and vector PDF figures are in `figures/`.
- `figures/FIGURE_GUIDE.md` records the intended claim and caveat for each figure.
- `methodology_key_findings.csv` contains compact, evidence-scoped headline results.
