# Mid-year figure candidates v3 - readout and proposed captions

All values below are read from retained machine-readable evidence. The v3
generator writes only to `mid-year-report/figures/candidates_v3/`; earlier
candidates are retained unchanged.

## Figure 1 - Map-backed synthetic network setup

**Before -> after:** recropped to the retained coordinate extent plus 5% padding,
with equal east/north scaling, a near-square canvas, and slightly heavier pipes.
No illustrative leak is shown, so a scenario event cannot be misread as a field
leak.

**Proposed caption:** Map-backed synthetic water-network configuration derived
from public GIS geometry in the Titahi Bay and Gloaming Hill area. The canonical
model contains 45 nodes, 61 pipes, one
source/reference node, and 12
hypothetical pressure sensors. The geometry provides realistic Wellington-region
spatial and topological context, while hydraulic attributes, demands, sensor
configuration, and leak scenarios are generated for controlled numerical
experiments.

## Figure 2 - Local model versus EPANET validation

**Before -> after:** panel (a) has extra explicit-margin and export padding.
Panel (c) now shows the derivative with respect to candidate-node leak rate
$x_j$, rather than pipe-flow vector q; its annotation says relative Frobenius
error.

**Proposed caption:** Independent comparison of the local hydraulic
implementation with EPANET 2.2 for the canonical network under matched
steady-state, demand-driven, zero-elevation, source-referenced Hazen-Williams
assumptions. The panels compare source-referenced nodal heads, oriented pipe
flows, and finite-difference leak sensitivities $\partial h/\partial x_j$.
The retained head NMAE is 0.146%,
normalised flow L1 error is 0.0045%,
and sensitivity relative Frobenius error is
0.201%. The close
parity validates the implemented hydraulic equations and first-order
sensitivity construction under the matched formulation; it is not calibration
against observed field pressures.

**Sensitivity-unit convention:** the retained Phase 1 runner forms each
sign-aligned sensor response column as `head_response / leak_epsilon_m3s`; the
retained configuration sets `leak_epsilon_m3s: 1e-05`. Therefore the plotted
derivative is $\partial h/\partial x_j$, with units m/(m3/s) = s m-2. This
convention is documented by `scripts/validate_external_leak_sensitivity.py`
and `validation_config.yaml`; no values are transcribed into the plotting code.

## Figure 3 - Identifiability and sensitivity ambiguity

**Before -> after:** the diagonal remains masked and the scale remains the full
cosine range -1 to 1. Label 1 is moved inward from the upper-right boundary;
the colour bar now names sensitivity-column cosine similarity.

**Proposed caption:** Identifiability diagnostics for the canonical network
sensitivity matrix $A\in\mathbb{R}^{12\times44}$.
The left panel shows pairwise cosine similarity between candidate-node
sensitivity columns, with the diagonal masked and the three most similar
off-diagonal pairs highlighted: 1: N43-N44, 2: N19-N27, 3: N12-N16. The right panel shows
singular values normalised by the leading singular value. High column
similarities and rapid singular-value decay show that several candidate leak
locations produce nearly interchangeable sensor responses, limiting exact-node
localisation even under clean conditions.

## Figure 4 - Hydraulic convergence versus network size

**Before -> after:** the y-axis remains 0-105%, series stay horizontally offset,
and lower whitespace remains reduced. The legend is shortened to
"Flow-derived initial heads"; the experimental-intervention qualification stays
in this caption.

**Proposed caption:** Hydraulic convergence rate across seven network sizes,
with 11 independently generated network instances evaluated
at each size. The local zero-start solver converged for all cases through 75
nodes but became progressively less reliable for larger networks. Flow-derived
initial heads recovered all observed local-solver failures, while EPANET
converged for all retained cases. Flow-derived initialisation is treated as an
experimental intervention pending further transfer and implementation
validation.

## Quality control

- Figures 2-4 are full-width 180 mm designs; Figure 1 is a recropped
  approximately two-thirds-width design, all with one shared print style.
- PDF exports are vector; PNG exports are 350 dpi.
- No plot title is placed inside an axis; legends use marker and line style as
  well as grayscale tone.
