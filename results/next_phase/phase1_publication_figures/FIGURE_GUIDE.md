# Phase 1 Publication Figure Guide

These figures use a consistent colourblind-safe visual language: orange is the
current local solver or matrix, blue is EPANET, green marks accepted external
validation evidence, and purple marks thresholds or candidate-node emphasis.
Every figure is supplied as a 450 dpi PNG plus vector PDF and SVG.

## Figure 1 — Hydraulic equation equivalence

**Files:** `fig01_hydraulic_equivalence.*`

**Paper use:** Primary Phase 1 baseline-validation figure.

**Caption:** Canonical n45 local-versus-EPANET comparison under the frozen
zero-elevation equivalence contract. Source-referenced node heads and
orientation-corrected pipe flows closely follow the identity line. Node and
pipe discrepancy panels retain the full case-level error distribution. The
comparison validates equation equivalence, not absolute field pressure.

## Figure 2 — Spatial discrepancy map

**Files:** `fig02_network_discrepancy.*`

**Presentation use:** Shows where the small remaining differences occur and
locates the source, sensors, and leak-candidate subset.

**Caption:** Spatial distribution of canonical head and flow discrepancies.
Node colour encodes absolute transformed-head error; pipe colour encodes
absolute oriented-flow error on a logarithmic scale. Hollow squares are sensors,
hollow circles are leak candidates, and the star is the source.

## Figure 3 — Sensitivity-matrix agreement

**Files:** `fig03_sensitivity_agreement.*`

**Paper use:** Primary Phase 1D matrix-validation figure.

**Caption:** Current-local and EPANET 12×44 sensitivity matrices, their
elementwise relative difference, and aligned singular spectra. Relative
Frobenius error is 0.201%, while minimum column cosine similarity is
0.999999998. Close matrix agreement does not imply unique inverse localisation.

## Figure 4 — Leak and column gates

**Files:** `fig04_leak_and_column_validation.*`

**Paper or appendix use:** Documents the preregistered thresholds and shows that
all full-matrix columns and near/middle/far representative leaks lie within the
frozen gates.

## Figure 5 — External-truth inverse performance

**Files:** `fig05_external_inverse_performance.*`

**Paper use:** Primary Phase 1E inverse-result figure.

**Caption:** Localisation of noiseless EPANET-generated single-leak responses
using either the current local or EPANET sensitivity matrix. Candidate
restriction gives high Top-k coverage, whereas the 44-node problem remains
ambiguous. All-node NNLS Top-1 changes from 68.2% with the EPANET matrix to
43.2% with the current local matrix.

## Figure 6 — Casewise ambiguity

**Files:** `fig06_casewise_ambiguity.*`

**Presentation or appendix use:** Identifies individual nodes where matrix
source changes spatial error and separates candidate-node cases from the full
search space.

## Recommended sequence

For a short presentation use Figures 1, 3, and 5. For the research paper use
Figures 1, 3, and 5 in the main text, with Figures 2, 4, and 6 in the appendix or
supplementary results.
