# Mid-year figure candidates v2 — readout and proposed captions

All values below are read from retained machine-readable evidence. The v2
generator writes only to `mid-year-report/figures/candidates_v2/`; original
candidates are retained unchanged.

## Figure 1 — Map-backed synthetic network setup

**Before → after:** the map-backed candidate is retained as a dedicated v2
report figure and verifies 61 pipes and
12 sensor nodes from the canonical
dataset metadata. No illustrative leak is shown, so a scenario event cannot be
misread as an observed field leak.

**Proposed caption:** Canonical n45/12 map-backed synthetic research network.
Lines show all 61 retained pipes; circles are ordinary
junctions, the star is the source/reference, and squares are the 12
hypothetical sensor nodes. Public GIS supplies realistic Wellington-region
spatial and topological context, while hydraulic attributes, demands, sensors,
and leak scenarios are controlled synthetic or hypothetical inputs.

## Figure 2 — Local model versus EPANET validation

**Before → after:** panel terminology now uses source-referenced heads and
oriented flows consistently; all three concise annotations are calculated from
the retained Phase 1 JSON summaries. The sensitivity labels are wrapped and
use the verified derivative unit.

**Proposed caption:** Retained Phase 1 comparison under matched demand-driven,
zero-elevation Hazen-Williams assumptions. (a) Canonical transformed/
source-referenced head NMAE is 0.146%.
(b) Normalised flow L1 error is 0.0045%
with 61/
61 active directions agreeing. (c) Fresh
source-excluded sensitivity relative Frobenius error is
0.201% and the
minimum column cosine is 0.999999998.
This matched-equation comparison is not calibrated field validation.

**Sensitivity-unit convention:** the retained Phase 1 runner forms each
sign-aligned sensor response column as `head_response / leak_epsilon_m3s`;
the retained configuration sets `leak_epsilon_m3s: 1e-05`. Therefore the
plotted derivative is ∂h/∂q, with units m/(m³/s) = s m⁻². This convention is
documented by `scripts/validate_external_leak_sensitivity.py` and
`validation_config.yaml`; no values are transcribed into the plotting code.

## Figure 3 — Identifiability and sensitivity ambiguity

**Before → after:** the diagonal remains masked, the colour scale now spans
the full cosine range −1 to 1, the below-axis pair sentence is removed, and
numeric labels identify the three marked off-diagonal pairs. The singular-value
panel adds the retained matrix shape.

**Proposed caption:** Source-excluded canonical local sensitivity matrix
$A\in\mathbb{R}^{12\times44}$ for the retained
12-sensor layout and `1e-5 m³/s` finite-difference perturbation. (a) Candidate
column cosine similarity, with the diagonal masked; white boxes and labels mark
the three strongest off-diagonal pairs: 1: N43–N44, 2: N19–N27, 3: N12–N16. (b) Normalised
singular-value spectrum. These structural diagnostics show ambiguity in the
sparse sensor response but do not alone quantify operational localisation
accuracy.

## Figure 4 — Hydraulic convergence versus network size

**Before → after:** repeated denominator labels are removed; the y-axis is
0–105%; series are horizontally offset at each size so the two 100% series
remain visible; and lower whitespace is reduced. The plotted convergence values
and denominators are unchanged.

**Proposed caption:** Retained Phase 2 hydraulic convergence by network size.
Each point uses **11 network instances per size**, including failures. The local
zero-start solver first degrades at n90, the flow-derived initial-head method
is shown as an experimental intervention, and EPANET converges on all retained
cases. The controlled synthetic family does not establish flow-derived
initialisation as a validated default policy.

## Quality-control record

- All four figures are full-width 180 mm designs with one shared print style.
- PDF exports are vector; PNG exports are 350 dpi.
- No plot title is placed inside an axis; legends use marker and line style as
  well as grayscale tone.
- Figure 2 and Figure 3 use `constrained_layout`; Figure 4 uses the same
  layout after removal of below-axis annotations.
