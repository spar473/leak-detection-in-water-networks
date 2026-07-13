# Phase 4 publication figure guide

Titles are deliberately neutral. Interpretive claims belong in captions and the
Phase 4 closeout.

## Figure 1 — Controlled performance

Compares Ridge, NNLS, Positive Ridge, and Graph Positive Ridge under the same
scenario-noisy datasets, calibration selections, inverse spaces, and failure
rules. Rows separate the derived one-leak and primary two-leak views.

## Figure 2 — Paired graph effect

Shows the equal-seed mean Graph Positive Ridge minus Positive Ridge graph-
distance contrast with complete-seed 95% bootstrap intervals. Negative values
favour graph regularisation.

## Figure 3 — Lambda–gamma calibration surface

Shows the all-node, scenario-noisy, two-leak calibration surface averaged over
datasets. It illustrates interaction and high-penalty degradation; it is not a
test-performance heatmap.

## Figure 4 — Localisation and solution spread

Pairs change in effective support size with change in graph distance for the
same test scenario. The upper-right quadrant is the preregistered oversmoothing
pattern: localisation worsens while estimated mass becomes more diffuse.

## Figure 5 — Runtime

Reports measured per-solve runtime for every comparator and leak-count view.
Calibration-grid cost is reported separately in the readout.

## Figure 6 — Representative topology estimates

Shows truth, Positive Ridge, and Graph Positive Ridge for the frozen largest
two-leak candidate/noisy paired loss. Node colour and size encode estimated
mass. This is a failure-mode illustration, not a representative mean case.
