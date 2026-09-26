# Network Redesign Workstream — Current Setup, Weaknesses, Improvement Requirements, and Implementation Plan

## 1. Purpose of This Workstream

This workstream improves the **network-generation and network-reduction layer** used by the existing leak-localisation project.

The overall project aim remains unchanged:

> **How reliably can a physics-based hydraulic model localise leaks using sparse and noisy pressure measurements?**

The network redesign is therefore **not** a separate project whose goal is to produce an operational digital twin of Titahi Bay. Instead, the purpose is to ensure that the network used by the forward hydraulic model is simplified in a way that is:

- hydraulically defensible;
- reproducible;
- computationally manageable;
- traceable to the underlying GIS;
- compatible with sparse pressure sensing;
- compatible with the leak-sensitivity matrix;
- compatible with the existing inverse-localisation experiments.

The central question of the redesign workstream is:

> **How much can the parent hydraulic network be simplified while preserving the hydraulic and inverse information required for reliable leak localisation?**

---

# 2. Current Reference Setup

## 2.1 Active Reference Network

The active reference case is the **Titahi Bay / Gloaming Hill n45 / s12 network**.

It should be interpreted as:

> **a map-informed, deliberately reduced hydraulic research model**

and **not** as:

> a calibrated operational digital twin of the real Titahi Bay water network.

### Current configuration

| Aspect | Current configuration |
|---|---|
| Geographic basis | Titahi Bay, Porirua, New Zealand |
| Active model | 45 nodes, 61 pipes, 12 pressure sensors |
| Source | One fixed source, node `0`, associated with `PCC_PWRS261` |
| Structure | Connected, meshed graph with 17 independent loops |
| Demand | 44 consuming nodes |
| Total baseline demand | Approximately 0.699 L/s |
| Pipe extent | Approximately 17.25 km represented path length |
| Pipe sizes | 50–225 mm |
| Dominant diameter | 100 mm |
| Materials | Mostly AC, with UPVC, PE100, and one DICL segment |
| Sensor locations | Nodes 2, 4, 8, 9, 19, 20, 26, 28, 35, 36, 37, 43 |
| Leak candidate records | 12 pipe-associated records |
| Distinct leak-candidate nodes | 10 |

The present model is small enough for repeated nonlinear hydraulic solves and sensitivity-matrix construction, while remaining meshed enough to exhibit pressure coupling and localisation ambiguity.

---

# 3. Current Network-Generation Pipeline

## 3.1 Raw GIS Stage

The public GIS extraction contains approximately:

- **4,547 raw nodes**;
- **2,710 pipe features**.

The largest relevant connected water-main component contains approximately:

- **770 nodes**;
- **869 edges**.

(As built and frozen: the canonical parent package carries exactly 770 nodes and
869 solver-facing hydraulic pipes, one hydraulic representative per original
endpoint pair.)

This larger component is the main physical/geographic source from which the current n45 research model is produced.

---

## 3.2 Current Reduction Stage

The current reduction performs the following broad operations:

1. select the source;
2. choose geographically and topologically spread retained nodes;
3. connect retained nodes through shortest paths in the original asset graph;
4. construct a minimum-spanning backbone;
5. add additional path connections until the target pipe count is reached;
6. collapse the selected GIS paths into reduced network edges;
7. aggregate the physical properties of the underlying GIS assets.

Conceptually:

```text
Raw GIS
   ↓
Largest connected component
   ↓
Geographic/topological retained-node selection
   ↓
Shortest-path reconnection
   ↓
Minimum-spanning backbone
   ↓
Additional loops/path connections
   ↓
Path-property aggregation
   ↓
45-node / 61-pipe research network
```

This method provides a compact and geographically meaningful graph.

However, it is fundamentally a **map/topology-driven reduction**, not a formally hydraulic-equivalent reduction.

---

# 4. What Is Already Strong in the Current Setup

## 4.1 Real Geographic Basis

### Strength

The network is not an arbitrary synthetic graph.

It is rooted in public Wellington Water / Porirua GIS geometry.

This provides:

- physically meaningful topology;
- real pipe-path geometry;
- realistic spatial extent;
- real asset identifiers;
- a defensible geographic context.

### Why this should be retained

The project benefits from having a research network that is synthetic enough for controlled experiments but still anchored to a real water-distribution setting.

This balance is valuable and should not be removed.

---

## 4.2 Provenance of Reduced Edges

### Strength

A reduced edge retains information about the underlying GIS path, including constituent asset identifiers and path geometry.

Therefore, a reduced pipe is traceable back to the original public asset graph.

### Why this matters

This enables future:

- parent-to-reduced mapping;
- plotting;
- auditability;
- comparison across reduction strategies;
- localisation-error mapping;
- reconstruction of reduced paths in geographic space.

### Improvement needed

This provenance needs to become a **formal first-class data structure** rather than only an inherited property of the existing map-reduction implementation.

---

## 4.3 Meshed Topology

### Strength

The current n45 graph is not a simple tree.

It contains:

- 17 independent loops;
- alternative hydraulic paths;
- a maximum node degree of seven;
- eight terminal nodes;
- 13 degree-two nodes.

### Why this is valuable

Loops create:

- correlated pressure responses;
- alternative flow routes;
- structural ambiguity;
- realistic inverse-problem difficulty.

A network that is over-simplified into a tree could artificially make localisation easier.

### Improvement needed

Future reduction methods must preserve the important consequences of mesh structure, rather than only preserving connectivity.

---

## 4.4 Controlled Synthetic Demand

### Strength

Demand is:

- synthetic;
- spatially distributed;
- deterministic/reproducible;
- based on a stated population-equivalent assumption.

### Current assumptions

- population equivalent: 270 people;
- base consumption assumption: 225 L/person/day;
- demand distributed across non-source nodes;
- 14-day residential diurnal series generated for context.

### Why this is appropriate

The project needs controlled ground truth rather than uncertain operational calibration.

### Improvement needed

Demand should remain synthetic, but reduction validation should be performed over **multiple steady hydraulic states**, rather than only one baseline demand vector.

---

## 4.5 Sparse Sensor Design

### Strength

The 12 sensors create a realistic sparse-observation inverse problem.

They are hypothetical pressure loggers, not assumed to represent real installed telemetry.

### Current placement logic

Sensors are selected deterministically using:

1. weighted betweenness centrality;
2. spatial-spread criteria.

### Improvement needed

Sensor placement should initially be **held constant across network-reduction methods**.

Otherwise, network redesign and sensor redesign would become confounded.

---

## 4.6 Controlled Synthetic Leak Design

### Strength

Leaks are simulated under known conditions.

Current leak design includes:

- pipe-level leak propensity;
- material/age/diameter-informed sampling;
- nodal withdrawal representation;
- synthetic bounded leak magnitudes.

### Current nominal range

Approximately:

- minimum: 0.002 L/s;
- maximum: 0.08 L/s;
- nominal median: 0.018 L/s.

### Why this is appropriate

The objective is controlled inverse-model evaluation, not real asset-condition prediction.

### Improvement needed

Leak candidates should be defined relative to the common parent network so that all reduction designs face the same localisation problem.

---

# 5. Current Hydraulic Model

## 5.1 Governing Hydraulic Relationship

The model uses steady-state demand-driven hydraulics with Hazen–Williams resistance.

The head-loss model is:

\[
h_f
=
r |Q|^{1.852}\operatorname{sign}(Q)
\]

with:

\[
r
=
10.67 C^{-1.852}
\frac{L}{D^{4.87}}
\]

where:

- \(h_f\) is pipe head loss;
- \(Q\) is pipe flow;
- \(C\) is the Hazen–Williams roughness coefficient;
- \(L\) is pipe length;
- \(D\) is pipe diameter;
- \(r\) is the hydraulic resistance coefficient.

---

## 5.2 Nonlinear Solver

The model:

- enforces continuity at all non-source nodes;
- treats node `0` as the balancing source;
- uses a fixed zero-head reference;
- recovers pipe flow from solved head differences;
- solves the nonlinear equations with SciPy `hybr`.

The active n45 case converges strongly.

Example:

- approximately 165 function evaluations;
- maximum residual around \(3.49\times10^{-10}\);
- passes the stricter \(10^{-6}\) residual validation threshold.

---

## 5.3 Important Interpretation of Solver Convergence

Solver convergence proves:

> **the hydraulic equations of the current reduced network have been solved accurately.**

It does **not** prove:

> **the reduced network is hydraulically equivalent to the original GIS-derived parent network.**

This distinction is central to the redesign.

---

# 6. Current Elevation Treatment

## Strength

Elevation metadata exists.

## Limitation

The operative hydraulic equations currently use a zero-reference-head / zero-elevation-style setup.

Therefore, the model is not calibrated to reproduce actual field pressures in Titahi Bay.

## Improvement requirement

No immediate change is required for Option B.

The redesign must remain consistent with the existing controlled research scope.

Adding full field-calibrated elevations, operational boundary conditions, tanks, pumps, or telemetry would expand the project into a different problem.

---

# 7. Current Sensitivity-Matrix Role

The core inverse model is:

\[
y = Ax + \varepsilon
\]

where:

- \(y\) is the vector of observed sensor pressure/head changes;
- \(A\) is the leak-sensitivity matrix;
- \(x\) represents leak support/magnitude;
- \(\varepsilon\) represents observation/model noise.

Each column of \(A\) represents the sensor response to a small leak perturbation at one candidate location.

The matrix is currently generated using finite-difference hydraulic perturbations, typically with:

\[
\epsilon = 10^{-5}\ \mathrm{m^3/s}
\]

---

# 8. Why Network Reduction Matters to Localisation

The sensitivity matrix depends on the network representation.

Therefore:

\[
\text{network reduction}
\rightarrow
\text{hydraulic response}
\rightarrow
A
\rightarrow
\text{inverse localisation performance}
\]

A reduced network may look reasonable on a map and may even reproduce baseline heads reasonably well while still significantly changing:

- sensitivity-column direction;
- sensitivity magnitude;
- candidate-to-candidate similarity;
- ambiguity families;
- singular-value spectrum;
- condition number;
- Top-k localisation;
- graph-distance error.

Therefore, pressure/head similarity alone is not an adequate validation criterion.

---

# 9. Main Weakness of the Current Reduction

The most important weakness is that the current reduced pipes are **aggregate map-path objects**, not formally equivalent hydraulic elements.

A reduced path such as:

```text
A -- p1 -- x -- p2 -- y -- p3 -- B
```

may become:

```text
A ----------------------------- B
```

while using aggregated properties such as:

- median diameter;
- mean roughness;
- aggregated material;
- aggregated age.

This is pragmatic, but not hydraulically exact.

---

# 10. Why Diameter Averaging Is Particularly Problematic

Hazen–Williams resistance contains:

\[
D^{-4.87}
\]

Therefore, diameter has a highly nonlinear influence on hydraulic resistance.

For example, using:

\[
D_{\text{reduced}}
=
\operatorname{median}(D_1,D_2,D_3)
\]

does not generally satisfy:

\[
r_{\text{reduced}}
=
r_1+r_2+r_3
\]

for pipes in series.

Therefore, the current path aggregation may materially change:

- head losses;
- flow redistribution;
- sensor responses;
- leak signatures.

---

# 11. Core Redesign Principle

The new framework should distinguish three concepts:

## 11.1 Map Reduction

The existing method.

Goal:

> Create a compact graph that remains geographically and topologically traceable to the GIS network.

This becomes the preserved baseline.

---

## 11.2 Exact Hydraulic Simplification

Goal:

> Remove only structures that can be simplified analytically without changing the relevant hydraulic equations.

This becomes the first new design.

---

## 11.3 Localisation-Aware Heuristic Skeletonisation

Goal:

> Permit additional approximate simplification, but explicitly control hydraulic and inverse-information loss.

This becomes the later optimisation-based design.

---

# 12. What Must Be Preserved From the Current Repository

The current network and results must remain available for comparison.

The redesign must therefore preserve:

- the current active n45/s12 network;
- current outputs;
- current localisation results;
- frozen evidence;
- current solver behaviour;
- current sensor definitions;
- current candidate definitions;
- current reproducibility pathways.

The existing network should become a named baseline rather than being silently overwritten.

---

# 13. Recommended Naming Concept

Exact directory names should only be changed after repository references are audited.

However, conceptually the structure should distinguish:

```text
titahi_bay_gloaming_hill/
    parent/                  BUILT  770 nodes / 869 pipes
    parent_experiment/       BUILT  shared roles in parent coordinates
    parent_hydraulic/        BUILT  the parent made solver-facing
    map_reduced/             BUILT   45 nodes /  61 edges
    exact_reduced/           BUILT  179 nodes / 259 edges
    hydraulic_comparison/    BUILT  head comparisons between the arms
    sensitivity_validation/  BUILT  sensitivity-matrix preservation
    localisation_validation/ BUILT  controlled nonlinear-truth localisation
    heuristic_reduced/       not built
```

Possible interpretation:

### `parent`

Common cleaned GIS-derived hydraulic reference graph.

### `map_reduced`

Preserved existing reduction method.

### `exact_reduced`

Analytically safe hydraulic simplification. **As built: 179 nodes / 259 edges**
- a 76.75% node reduction and 70.20% edge reduction from the parent, produced
entirely by operations that leave the steady-state solution at every retained
node mathematically unchanged (dead-end pruning, degree-2 series contraction
with `r_eq = sum r_j`, and exact parallel equivalence
`r_eq = (sum_j r_j^(-1/n))^(-n)` for parallelism *created by the reduction*).

The reduction stops at 179 nodes because every remaining unprotected node is a
junction of degree 3 or more. Eliminating one needs a star-mesh (Y-delta)
transform, which is exact only for a linear head-loss law; at `n = 1.852` the
transformed resistances depend on the flow split, so no flow-independent
`r_eq` exists.

### `heuristic_reduced`

Later localisation-aware approximate skeletonisation.

The exact names may change during implementation, but the semantic distinction should remain.

---

# 14. Improvement 1 — Establish a Canonical Parent Network

## Current weakness

The larger GIS component is currently mainly treated as an intermediate input to the reduction process.

## Required improvement

Create a formal parent hydraulic network.

Conceptually:

```text
Raw GIS
   ↓
largest relevant component
   ↓
data cleaning / attribute preparation
   ↓
CANONICAL PARENT NETWORK
```

All reduction methods must descend from this same parent representation.

---

## Why this matters

This provides a common scientific reference.

The experiment becomes:

```text
                  ┌── current map reduction
Parent network ───┼── exact hydraulic reduction
                  └── heuristic reduction
```

This avoids comparing models that were built from different source assumptions.

---

# 15. Improvement 2 — Classify Node Roles

Every parent node should be classified according to whether it may be removed.

## 15.1 Protected Nodes

Initially protect:

- source/reservoir nodes;
- sensor nodes;
- leak-candidate nodes;
- nonzero-demand nodes;
- pump/valve/control boundaries if present;
- relevant asset-transition boundaries;
- important evaluation nodes;
- nodes whose removal would destroy required graph structure.

These nodes cannot be silently eliminated.

---

## 15.2 Candidate Reducible Nodes

The safest initial class is:

```text
degree = 2
demand = 0
not source
not sensor
not leak candidate
no control role
no protected asset role
```

These nodes often correspond to geometry or intermediate path points.

---

## 15.3 Pure Geometry Nodes

Where possible, distinguish nodes representing:

- hydraulic junctions;

from nodes representing:

- GIS shape/geometry.

Pure geometry nodes are the most natural targets for exact simplification.

---

# 16. Improvement 3 — Exact Series Reduction

Consider:

```text
A -- p1 -- X -- p2 -- Y -- p3 -- B
```

where:

- X and Y have zero demand;
- X and Y are not sensors;
- X and Y are not leak candidates;
- there are no branches;
- there are no controls or protected boundaries;
- the same flow passes through all pipes.

For each pipe:

\[
h_j
=
r_j |Q|^{1.852}\operatorname{sign}(Q)
\]

Therefore:

\[
h_{\text{total}}
=
\sum_j h_j
\]

and because the same flow passes through the series path:

\[
h_{\text{total}}
=
\left(\sum_j r_j\right)
|Q|^{1.852}\operatorname{sign}(Q)
\]

Hence:

\[
\boxed{
r_{\mathrm{eq}}
=
\sum_j r_j
}
\]

This is an exact hydraulic simplification under the model assumptions.

---

## Implementation requirement

Prefer storing:

- equivalent resistance;
- original segment IDs;
- reduction type;
- parent geometry;
- length;
- provenance.

Avoid forcing a fictitious equivalent diameter/roughness unless required by downstream software.

---

# 17. Improvement 4 — Exact Parallel Reduction

For parallel elements between the same retained nodes:

```text
       -- pipe 1 --
A ----|            |---- B
       -- pipe 2 --
```

with:

\[
\Delta h = rQ^n
\]

and:

\[
n=1.852
\]

the equivalent resistance is:

\[
\boxed{
r_{\mathrm{eq}}
=
\left(
\sum_j r_j^{-1/n}
\right)^{-n}
}
\]

This differs from the standard electrical-resistance formula.

---

## Conditions

Only apply when:

- both endpoints are identical;
- intermediate hydraulic distinctions are absent;
- no relevant assets are hidden;
- the reduction does not erase a protected physical distinction.

---

# 18. Improvement 5 — Trivial Dead-End Removal

Consider a branch:

```text
A ---- B ---- C
             |
             D
```

If D contains:

- zero demand;
- no sensor;
- no leak candidate;
- no control;
- no relevant asset role;

then the branch may be hydraulically inactive in the current steady-state model.

Such branches may be safely considered for removal.

---

## What is not included initially

Do not initially collapse:

- demand-carrying dead ends;
- candidate leak branches;
- sensor branches;
- branches requiring demand redistribution.

Those operations are approximate and belong to a later skeletonisation stage.

---

# 19. Improvement 6 — Formal Parent-to-Reduced Mapping

Every reduction must output explicit mappings.

Required mapping concepts include:

```text
parent_node -> reduced representation
reduced_node -> parent nodes
parent_edge -> reduced edge/path
reduced_edge -> parent edges
```

For example:

```text
reduced_pipe_17
    -> parent pipes 124, 125, 129, 130
```

---

## Why mapping is essential

It supports:

- provenance;
- plotting;
- physical-distance comparison;
- leak-candidate mapping;
- sensor mapping;
- localisation-result mapping;
- rollback/audit;
- comparison of different reduction methods.

---

# 20. Improvement 7 — Preserve Sensor Locations for Initial Comparisons

Sensor placement should not be re-optimised during the first network-comparison experiments.

Otherwise:

\[
\text{network effect}
\]

would be confounded with:

\[
\text{sensor-placement effect}
\]

Initial requirement:

> Use the same physical sensor locations, mapped consistently through the parent network.

Only after the network-reduction comparison is complete should sensor placement be re-optimised as a separate research question.

---

# 21. Improvement 8 — Preserve Leak Candidates for Initial Comparisons

Likewise, candidate leak locations should be defined relative to the parent network.

Each parent candidate must be mapped into:

- map-reduced network;
- exact-reduced network;
- heuristic-reduced network.

If a reduction cannot preserve a candidate distinctly, record this explicitly as:

> **candidate-resolution loss**

rather than silently removing or merging the candidate.

---

# 22. Improvement 9 — Multi-State Hydraulic Validation

A reduction should not only be tested at the baseline demand vector.

Use multiple steady states.

For example:

\[
0.6d_0,\quad
0.8d_0,\quad
1.0d_0,\quad
1.2d_0,\quad
1.4d_0
\]

plus selected spatial demand perturbations.

This remains within the current steady-state research scope.

It does not require extended-period simulation.

---

# 23. Hydraulic Validation Metrics

For matching parent and reduced nodes:

\[
e_{h,i}
=
h_i^{(r)}
-
h_i^{(p)}
\]

Useful metrics include:

## 23.1 Head RMSE

\[
\operatorname{RMSE}_h
=
\sqrt{
\frac{1}{N}
\sum_i
\left(
h_i^{(r)}-h_i^{(p)}
\right)^2
}
\]

## 23.2 Maximum Absolute Head Error

\[
E_{h,\max}
=
\max_i
\left|
h_i^{(r)}-h_i^{(p)}
\right|
\]

## 23.3 Sensor-Head Error

Evaluate error specifically at the 12 sensor locations.

## 23.4 Flow Error

Where parent-to-reduced flow comparison is well-defined, compare retained-path or boundary flows.

## 23.5 Continuity and Nonlinear Residual

Continue validating the reduced hydraulic equations themselves.

## 23.6 Convergence Rate

Track:

- successful solves;
- failed solves;
- number of nonlinear function evaluations.

---

# 24. Improvement 10 — Sensitivity-Matrix Validation

For candidate \(i\), define:

\[
a_i = A_{:,i}
\]

For parent and reduced models compare:

\[
a_i^{(p)}
\quad \text{and} \quad
a_i^{(r)}
\]

---

## 24.1 Signature Direction

Use cosine similarity:

\[
\cos
\left(
a_i^{(p)},
a_i^{(r)}
\right)
=
\frac{
(a_i^{(p)})^T a_i^{(r)}
}{
\|a_i^{(p)}\|_2
\|a_i^{(r)}\|_2
}
\]

A value close to 1 indicates that the sensor-response pattern is strongly preserved.

---

## 24.2 Signature Magnitude

Compare:

\[
\frac{
\|a_i^{(r)}\|_2
}{
\|a_i^{(p)}\|_2
}
\]

This checks whether the reduced model preserves leak-response amplitude.

---

# 25. Improvement 11 — Ambiguity Preservation

Candidate ambiguity can be measured through pairwise cosine similarity:

\[
C_{ij}
=
\cos(a_i,a_j)
\]

Compute:

\[
C^{(p)}
\]

for the parent model and:

\[
C^{(r)}
\]

for the reduced model.

Then:

\[
\Delta C
=
C^{(r)}
-
C^{(p)}
\]

---

## Why this matters

A reduction can create artificial ambiguity.

Example:

```text
Parent:
cos(candidate 3, candidate 8) = 0.71

Reduced:
cos(candidate 3, candidate 8) = 0.97
```

The reduced network has made two originally distinguishable leaks nearly indistinguishable.

This could materially reduce localisation performance even if baseline heads remain close.

---

# 26. Improvement 12 — Rank, Singular Values, and Conditioning

Use:

\[
A
=
U\Sigma V^T
\]

to examine the singular values:

\[
\sigma_1,\sigma_2,\ldots
\]

Compare between parent and reduced networks:

- singular-value spectrum;
- effective numerical rank;
- condition number;
- near-dependent candidate directions.

---

## Interpretation

This asks:

> Did the network reduction remove independent inverse information?

It complements pairwise cosine-similarity analysis.

---

# 27. Improvement 13 — Localisation Is the Final Acceptance Test

A reduced network should not be considered successful based only on hydraulic similarity.

The existing inverse estimators should be rerun, including as appropriate:

- Nearest Signature;
- Ridge;
- LASSO;
- NNLS;
- Oracle matched filter.

Use the existing project localisation metrics.

---

## Localisation metrics

At minimum:

- Top-1;
- Top-k;
- within-1-hop;
- within-2-hop;
- median graph error;
- p90 graph error;
- shortlist size;
- inspection burden;
- failure denominator;
- ambiguity-group behaviour.

---

# 28. Improvement 14 — Use a Common Distance Reference

Raw hop distance cannot be compared directly between differently reduced graphs.

Example:

```text
Parent:
A - x - y - z - B
```

versus:

```text
Reduced:
A ----------- B
```

The same physical separation may be:

- four hops in the parent;
- one hop in the reduced graph.

---

## Recommended evaluation

Map predictions back to the parent representation and use either:

### Parent-graph distance

or

### Physical pipe-length distance

\[
d(i,j)
=
\text{shortest network path length between } i \text{ and } j
\]

This keeps the error coordinate system consistent across all designs.

---

# 29. Improvement 15 — Localisation-Aware Heuristic Skeletonisation

This stage is only implemented if exact hydraulic simplification is insufficient.

The heuristic design should start from:

> the exact-reduced network

rather than the raw parent graph.

This ensures that obvious exact simplifications are already removed before approximate decisions begin.

---

# 30. Heuristic Optimisation Formulation

Conceptually define a design \(R\) and seek:

\[
\max_R \quad \text{network reduction}
\]

subject to:

\[
E_h(R)
\le
\epsilon_h
\]

\[
E_A(R)
\le
\epsilon_A
\]

\[
E_{\text{ambiguity}}(R)
\le
\epsilon_{\text{ambiguity}}
\]

\[
E_{\text{localisation}}(R)
\le
\epsilon_{\text{localisation}}
\]

and:

\[
\text{all protected nodes retained}
\]

---

# 31. Greedy Construction Heuristic

For each allowed candidate reduction \(i\), estimate the damage:

\[
\Delta J_i
\]

Then choose:

\[
i^*
=
\arg\min_i \Delta J_i
\]

and apply that reduction.

Repeat until:

- no feasible reduction remains;
- a distortion tolerance would be exceeded;
- a target reduction size is reached.

---

# 32. Candidate Heuristic Score

A possible weighted formulation is:

\[
J
=
w_h E_h
+
w_s E_s
+
w_a E_a
+
w_l E_l
-
w_r R
\]

where:

- \(E_h\): hydraulic distortion;
- \(E_s\): sensitivity distortion;
- \(E_a\): ambiguity increase;
- \(E_l\): localisation degradation;
- \(R\): reduction benefit.

However, explicit constraints/tolerances are preferable where possible because they are easier to interpret than arbitrary weights.

---

# 33. Local Search Improvement

Greedy reduction can make poor early decisions.

After greedy construction, apply simple neighbourhood search.

Possible neighbourhood moves:

- restore one removed node and remove another;
- undo one contraction;
- alter one retained/reduced decision;
- modify a small local region.

Accept a move if it improves the objective while maintaining feasibility.

---

# 34. Optional Random Restarts

If results depend strongly on reduction order:

1. generate several greedy solutions with small randomisation;
2. run local search from each;
3. retain the best final network.

This is optional.

Do not add:

- genetic algorithms;
- Tabu Search;
- Simulated Annealing;
- Large Neighbourhood Search;

unless simpler heuristics demonstrably fail.

---

# 35. What Is Explicitly Outside the First Option B Implementation

The following should not be included in the first implementation:

## 35.1 Full Operational Calibration

Do not add:

- SCADA calibration;
- field pressure calibration;
- real demand estimation;
- operational valve-state reconstruction.

---

## 35.2 Extended-Period Simulation

Not required initially.

Multiple independent steady states are sufficient for reduction validation.

---

## 35.3 Pumps, Tanks, and Control Logic

Do not expand the model purely for realism unless required by the existing research question.

---

## 35.4 Pressure-Dependent Demand

Not required for the first redesign.

---

## 35.5 Demand Aggregation Skeletonisation

Do not initially move nonzero demand between nodes.

This is an approximate operation and should only be considered later.

---

## 35.6 Joint Sensor and Network Optimisation

Do not simultaneously optimise:

- network reduction;
- sensor placement.

First isolate the effect of the network representation.

---

## 35.7 Kron / Nonlinear Hydraulic Elimination

Keep this as an exploratory later option.

It is not part of the first implementation path.

---

# 36. Role of Linearised Hydraulic Elimination

A future exploratory method may linearise the hydraulic system around an operating state.

A generic partition might be:

\[
\begin{bmatrix}
J_{rr} & J_{re}\\
J_{er} & J_{ee}
\end{bmatrix}
\begin{bmatrix}
x_r\\
x_e
\end{bmatrix}
=
\begin{bmatrix}
b_r\\
b_e
\end{bmatrix}
\]

where:

- \(r\): retained variables;
- \(e\): eliminated variables.

Interior variables may then be algebraically eliminated.

However, such a reduced model may produce:

- operating-point dependence;
- dense couplings;
- nonphysical multi-port equivalents;
- harder leak-candidate mappings.

Therefore this method should remain outside the first implementation.

---

# 37. Recommended Software Architecture

The current generator should conceptually be decomposed into clearer stages.

Recommended pipeline:

```text
1. GIS ingestion
        ↓
2. Data cleaning / imputation
        ↓
3. Canonical parent hydraulic graph
        ↓
4. Node-role classification
        ↓
5. Selected reduction method
      /         |          \
 map_reduced exact_reduced heuristic_reduced
      \         |          /
        ↓
6. Parent↔reduced mapping
        ↓
7. Hydraulic property construction
        ↓
8. Demand assignment
        ↓
9. Sensor / candidate mapping
        ↓
10. Hydraulic validation
        ↓
11. Sensitivity validation
        ↓
12. Localisation validation
```

This makes the reduction method modular.

---

# 38. Implementation Plan

## Phase 0 — Preserve the Existing Baseline

### Objective

Ensure the existing n45/s12 system remains reproducible.

### Actions

- identify all files/directories associated with the current active network;
- identify scripts/configs that reference those paths;
- identify frozen result/evidence paths;
- avoid destructive renaming;
- create a semantic distinction between the existing map-reduced network and new designs;
- verify that existing outputs remain reproducible.

### Acceptance condition

The existing research pipeline can still reproduce the current reference behaviour.

---

# 39. Phase 1 — Read-Only Network Diagnostics

Before implementing reduction, inspect the parent component.

Collect:

- number of nodes;
- number of edges;
- degree distribution;
- number of degree-1 nodes;
- number of degree-2 nodes;
- number of degree-3+ nodes;
- zero-demand degree-2 nodes;
- protected degree-2 nodes;
- parallel edges;
- zero-demand terminal branches;
- demand-carrying terminal branches;
- loop/cycle structure;
- material transitions;
- diameter transitions;
- roughness transitions;
- candidate leak locations;
- sensor locations;
- source location;
- estimated count of exactly reducible structures.

### Purpose

Determine whether exact reduction is materially worthwhile before building complex code.

---

# 40. Phase 2 — Establish the Canonical Parent Network

Create a formal parent-network artifact.

It should include:

- node IDs;
- edge IDs;
- coordinates;
- lengths;
- diameters;
- roughness;
- materials;
- ages where available;
- imputation metadata;
- demands;
- source metadata;
- GIS provenance;
- candidate mappings;
- sensor mappings;
- connectivity information.

### Acceptance condition

All later reduction methods can operate on the same parent representation.

---

# 41. Phase 3 — Preserve the Current Map-Reduced Method

Reorganise the existing map reduction into a clearly labelled baseline method.

### Required checks

- the method produces the same n45/s12 topology;
- the same sensors remain represented;
- the same candidate definitions remain available;
- the same hydraulic solve is reproducible;
- current results are not invalidated by directory changes.

### Acceptance condition

The current method becomes a formal comparison baseline.

---

# 42. Phase 4 — Implement Exact Hydraulic Reduction

Implement only conservative rules initially.

## 42.1 Degree-2 Series Contraction

Requirements:

- degree 2;
- zero demand;
- not protected;
- no control role;
- no branching;
- compatible hydraulic representation.

Use:

\[
r_{\mathrm{eq}}
=
r_1+r_2
\]

or the extension to longer chains.

---

## 42.2 Parallel Equivalent Reduction

Detect true parallel elements and use:

\[
r_{\mathrm{eq}}
=
\left(
\sum_j r_j^{-1/1.852}
\right)^{-1.852}
\]

where valid.

---

## 42.3 Trivial Empty Dead-End Removal

Only remove hydraulically inactive unprotected terminal structures.

---

# 43. Phase 5 — Build Provenance and Reduction Logs

Every operation should log:

- reduction type;
- original node IDs;
- original edge IDs;
- retained endpoints;
- equivalent resistance;
- reason the reduction was allowed;
- protected-node checks;
- original geometry;
- timestamp/version if appropriate.

Required mapping outputs:

```text
parent_to_reduced_nodes
reduced_to_parent_nodes
parent_to_reduced_edges
reduced_to_parent_edges
```

---

# 44. Phase 6 — Hydraulic Validation Harness

For each network:

- parent;
- map-reduced baseline;
- exact-reduced;

run the same hydraulic states.

Recommended first state set:

\[
0.6d_0,
0.8d_0,
1.0d_0,
1.2d_0,
1.4d_0
\]

plus selected spatial perturbations.

Collect:

- head RMSE;
- maximum head error;
- sensor-head error;
- flow error where comparable;
- nonlinear residual;
- solve success/failure;
- function evaluations;
- runtime.

---

# 45. Phase 7 — Sensitivity Validation Harness

For each candidate:

1. build the sensitivity column;
2. map the candidate consistently across networks;
3. compare parent and reduced columns.

Collect:

- cosine similarity;
- norm ratio;
- relative column error;
- pairwise ambiguity-matrix change;
- singular values;
- effective numerical rank;
- condition number.

---

# 46. Phase 8 — Localisation Validation Harness

Run the existing inverse estimators under matched experimental conditions.

Keep:

- sensor locations matched;
- candidate pool matched;
- leak magnitudes matched;
- demand states matched;
- noise assumptions matched.

Collect:

- Top-1;
- Top-k;
- within-1-hop;
- within-2-hop;
- physical/network distance;
- median graph error;
- p90 graph error;
- shortlist size;
- inspection burden;
- failure rate.

Use parent-network mapping for distance comparisons when reduced graph hop counts differ.

## As-built Phase 8 result

The controlled validation is complete under
`data/network_design/titahi_bay_gloaming_hill/localisation_validation/`. One
canonical-parent nonlinear observation and one shared noise realization were
sent to all three inverse representations for every comparison, so the arm was
the network representation rather than the generated truth. The experiment
covered 336 controlled demand states, nine unique parent candidate locations
(10 raw records), leak magnitudes of 5%, 10%, and 20% of state consumption,
and both no-noise and 0.1 mm sensor-noise conditions (30 noisy replicates).

Gates A-C passed. Parent and `exact_reduced` produced identical unique-location
rankings and metrics for all five established estimators. NNLS and LASSO could
allocate coefficient mass differently between the duplicate C6/C9 records at
`PN0466`; their summed physical-location scores and rankings remained equal, so
this non-identifiable representation did not create an artificial failure.

Under 0.1 mm noise, Parent Top-1 ranged from 0.302 (Ridge) to 0.666 (Oracle
matched filter). Exact matched Parent for every estimator. Map Top-1 ranged
from 0.133 to 0.436, with Map-minus-Parent gaps from -0.533 to +0.059. The
preregistered H2 nearest-signature-robustness and H3 uniform
amplitude-sensitive-degradation expectations were not supported; the C1
near-unobservability (H4), C2/C8 artificial-confusion (H5), and across-state
robustness (H6) diagnostics were supported. These mixed estimator-specific
effects became one input to Phase 9, which subsequently selected Outcome A.

---

# 47. Phase 9 — Exact-sufficiency decision

Phase 9 is complete. It asked whether the analytically exact 179-node
reduction is sufficient for the project's remaining computational and
experimental work. The criteria were written before the supplemental timing
benchmark and covered fidelity, runtime/manageability, additional heuristic
complexity, and research value.

All eight upstream manifests passed before analysis. The Phase 8 runtime log
contained a measured 10,552.1 s Parent truth build for 9,072 nonlinear
scenarios and per-estimator inverse times, but no matched forward timing for
Exact or Map. Phase 9 therefore ran only a small matched benchmark: base plus
states 195 (minimum demand), 34 (median demand), and 114 (peak demand), with a
baseline and all nine unique 10%-leak locations in each state. Three repeated
40-solve suites gave these median wall times:

| Arm | Nodes | Edges | Matched forward hydraulic 40-solve suite median | Parent/arm ratio on that suite |
|---|---:|---:|---:|---:|
| Parent | 770 | 869 | 44.739 s | 1.00x |
| Exact | 179 | 259 | 0.589 s | 75.95x |
| Map | 45 | 61 | 0.242 s | 184.84x |

These matched forward hydraulic 40-solve workload ratios are empirical
wall-clock ratios, not asymptotic-complexity claims. A
median-solve planning projection for an Exact 337-state, 11-solve-per-state
sensitivity-style workload is about 54.2 s; it is not a measured full sweep.
The measured Exact inverse evaluation over all five Phase 8 estimators totals
163.6 s. No identified remaining experiment, plot, selected robustness run, or
reproduction workflow is blocked by the 179-node representation.

The scientific closeout passes across hydraulics, sensitivity, ambiguity,
deduplicated rank, point localisation, shortlist/set localisation, magnitude
estimation, state robustness, and noise robustness. Secondary raw 10-record
metrics can differ for NNLS/LASSO because coefficient mass at duplicate records
C6/C9 is non-identifiable; unique-location rankings and primary metrics match.

**Outcome A — stop at exact reduction.** `exact_reduced` is the recommended
representation for downstream controlled work. Phase 10 is neither
scientifically nor computationally necessary for the stated project objective.
The compact evidence is under `phase9_decision/`; no scientific arm was
regenerated or changed.

---

# 48. Phase 10 — Heuristic Skeletonisation (not activated)

Phase 9 concluded that this phase is not required. The outline below is
retained only as a contingency if a future, concrete workflow breaches the
fixed manageability criterion; it is not an active implementation plan.

Start from the exact-reduced network.

## Step 1

Generate allowable additional reduction candidates.

## Step 2

Score candidate reductions using a cheap screening metric.

## Step 3

Evaluate the best/most promising candidates with full hydraulic and sensitivity calculations.

## Step 4

Apply the least damaging reduction.

## Step 5

Repeat until a tolerance or reduction target is reached.

## Step 6

Run local search.

## Step 7

Optionally use random restarts if reduction order is unstable.

---

# 49. Computational Efficiency Improvements (inactive contingency)

If a future project reopens heuristic reduction, it would be expensive if
every candidate required a complete sensitivity rebuild. This is not an active
Phase 10 plan.

Use the optimisation-course principle:

> Do not recompute expensive quantities unnecessarily.

Potential improvements include:

- caching hydraulic solves;
- caching sensitivity matrices;
- hashing network configurations;
- storing reduction objective values;
- reusing unaffected network quantities;
- cheap topology/flow/sensitivity screening before full evaluation;
- evaluating only shortlisted candidate reductions in full.

Dynamic-programming-style memoisation is useful here as an implementation technique, not as a separate reduction methodology.

---

# 50. Final Comparison Structure

The intended end-state comparison is:

| Network | Reduction philosophy | Nodes | Pipes | Hydraulic error | Signature preservation | Ambiguity change | Localisation performance | Runtime |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Parent | Common reference | 770 | 869 | — | — | — | noisy Top-1 0.302-0.666 by estimator | hydraulic reference |
| Map-reduced | Existing geographic/topological method | 45 | 61 | max 0.3819 m at anchors | materially distorted | materially changed | noisy Top-1 0.133-0.436; gaps -0.533 to +0.059 | 0.242 s matched forward hydraulic 40-solve median; 184.84x Parent/Map ratio on that workload |
| Exact-reduced | Analytically safe hydraulic simplification | 179 | 259 | 2.60e-18 m (numerical precision) | preserved to numerical precision | unchanged to numerical precision | identical primary location-aware behaviour to Parent for all five estimators | 0.589 s matched forward hydraulic 40-solve median; 75.95x Parent/Exact ratio on that workload |
| Heuristic-reduced | Localisation-aware approximate reduction | not built | not built | not evaluated | not evaluated | not evaluated | not evaluated | Phase 9 found no need |

Hydraulic, sensitivity, and localisation columns are **as-built measurements**
over the 336 controlled demand states. Localisation uses canonical-parent
nonlinear truth with shared noise across arms; it is not a within-arm nonlinear
runtime comparison. All inverse matrices have the same 12 x 10 shape.

## As-built status

**Parent vs exact_reduced is numerically exact.** Across all 336 controlled
demand states the maximum head difference at any retained node is
**2.60e-18 m**, against a precision threshold of 1.39e-15 m derived from the
head scale (1.88 ULP). Series, parallel, pruned-branch and inert-loop flow
equivalence all hold to the parent solve's own residual. The exact reduction is
therefore a drop-in substitute for the parent at every retained node, not an
approximation with a small error.

**The controlled map_reduced arm is materially distorted.** Over the same
states the anchor head error reaches **0.3819 m** with RMSE 0.1261 m, which is
about 61x the parent's entire head range (6.24e-03 m); its own head field is
62x the parent's. The dominant mechanism is coverage: the 45-node arm
represents only **282 of the 869 parent pipes**, so it discards parallel routes
and raises the effective resistance of the retained skeleton. Directly
comparing resistances, `r_parent_series_sum / r_map_reduced` ranges from 0.36x
to 35.5x (median 1.05x).

`map_reduced` is therefore retained as the **original pragmatic reduction
baseline, not as a hydraulically equivalent model**. It remains a valid arm of
the controlled comparison precisely because it is the reduction the earlier
project work actually used; it is not evidence about what the parent network
does. Nothing in `map_reduced/` was changed in response to these measurements.

**Localisation preserves the Parent/Exact equivalence and exposes
estimator-dependent Map distortion.** Under 0.1 mm noise, Exact matches Parent
for all five estimators. Map materially degrades NNLS, nearest signature,
LASSO, and the known-magnitude Oracle matched filter, while Ridge improves by
0.059 Top-1. C1 remains markedly weak and C2/C8 cross-confusion increases in
the Map arm. Ridge's increase is concentrated in C2, C8, C6/C9, and C7 while
five other locations deteriorate; no-noise Ridge Top-1 falls from 0.889 to
0.444, Top-5 falls under noise, and relative coefficient calibration worsens.
The safest interpretation is an estimator-specific interaction with a
misspecified matrix, not evidence that Map is a better representation. Phase 9
used this result together with matched runtime evidence and selected Outcome A.


---

# 51. Acceptance Philosophy

The goal is **not**:

\[
\min \text{number of nodes}
\]

The goal is:

\[
\boxed{
\text{maximum useful reduction}
\quad
\text{subject to preserving localisation-relevant information}
}
\]

A smaller network is not automatically better.

Example:

```text
Design A
100 -> 60 nodes
head error: negligible
signature preservation: excellent
localisation degradation: negligible
runtime reduction: large
```

This is desirable.

By contrast:

```text
Design B
100 -> 25 nodes
head error: moderate
signature preservation: poor
Top-1 localisation degradation: large
```

This is not desirable even though it is smaller.

---

# 52. What This Workstream Is Not Trying to Prove

The redesigned network should not be presented as:

- a calibrated Titahi Bay digital twin;
- a validated operational planning model;
- a real leak-risk model;
- a real sensor deployment model;
- a SCADA reconstruction;
- an extended-period operational simulator.

It remains a controlled inverse-problem testbed.

---

# 53. Final Research Story

The project remains:

\[
\boxed{
\text{Sparse pressure measurements}
\rightarrow
\text{physics-based hydraulic model}
\rightarrow
\text{sensitivity matrix}
\rightarrow
\text{inverse leak localisation}
}
\]

The network-redesign workstream adds one upstream question:

\[
\boxed{
\text{What reduced network representation should the forward model use?}
}
\]

The answer is evaluated through:

\[
\boxed{
\text{Hydraulics}
\rightarrow
\text{Sensitivity / observability}
\rightarrow
\text{Actual localisation}
}
\]

The historical n45/s12 network remains important as historical project
evidence for earlier estimator and sensor-placement work. It is not claimed to
be byte-derived from the frozen Parent snapshot. The separately rebuilt
`map_reduced` arm is the controlled pragmatic geography/topology-driven
comparator.

The completed evidence answers the representation question: Exact preserves
the defined controlled experiment and is operationally manageable; Map changes
the physics and estimator behaviour; no heuristic arm is required.

---

# 54. Condensed Implementation Sequence

For quick reference:

This records the original gated sequence. The gate resolved **YES** at Phase 9;
the listed heuristic and local-search branches were not activated.

```text
1. Preserve current n45/s12 baseline
        ↓
2. Audit paths, directories, and references
        ↓
3. Diagnose the ~770-node parent component
        ↓
4. Establish canonical parent network
        ↓
5. Formalise current method as map-reduced baseline
        ↓
6. Classify protected / reducible nodes
        ↓
7. Implement exact series reduction
        ↓
8. Implement exact parallel reduction
        ↓
9. Implement trivial empty dead-end reduction
        ↓
10. Build full parent↔reduced mappings
        ↓
11. Validate hydraulics across multiple states
        ↓
12. Validate sensitivity columns and ambiguity
        ↓
13. Validate rank / singular values / conditioning
        ↓
14. Re-run localisation benchmarks
        ↓
15. Decision gate: exact reduction sufficient?
        ↓
       YES ──> stop
        │
        NO
        ↓
16. Greedy localisation-aware heuristic
        ↓
17. Local-search improvement
        ↓
18. Optional random restarts
        ↓
19. Final comparison against parent and map-reduced baseline
```

---

# 55. Core Decisions to Carry Into Coding

1. **Do not overwrite the current n45/s12 network.**
2. **Do not silently rename directories before auditing references.**
3. **Create a canonical parent network.**
4. **Treat the current generator as a map-reduction baseline.**
5. **Apply exact hydraulic simplification before approximate skeletonisation.**
6. **Protect source, sensors, leak candidates, demand nodes, and relevant hydraulic boundaries.**
7. **Preserve complete parent-to-reduced provenance.**
8. **Hold sensors and candidate leaks fixed across initial comparisons.**
9. **Validate across multiple steady hydraulic states.**
10. **Validate sensitivity-matrix preservation, not only heads and flows.**
11. **Use actual localisation performance as the final acceptance criterion.**
12. **Do not build heuristic skeletonisation: Phase 9 found Exact sufficient.**
13. **Keep advanced Kron/local-equivalent elimination outside the initial implementation.**
14. **Keep the main project aim unchanged: sparse-pressure leak localisation.**

---

# 56. Final workstream methods summary

## A. Why the old reduction was revisited

The historical 45-node/12-sensor package supported earlier estimator and
sensor-placement work, but its relationship to a frozen parent snapshot was
not auditable. Option B therefore separated network-representation fidelity
from estimator behaviour.

## B. Frozen GIS to canonical parent

The public-GIS snapshot `map_backed_titahi_bay_20260613` was frozen with file
hashes and converted into a 770-node, 869-pipe canonical controlled hydraulic
reference. “Canonical” refers to this experiment's auditable reference, not a
complete or calibrated real DMA.

## C. Protected experimental roles

The fixed-head source, comparison anchors, demand nodes, the inherited 12
sensor locations, and leak-candidate nodes were protected. Parent identities
were carried through crosswalks so all arms used the same experimental roles.

## D. Exact reduction operations

Only zero-demand dead-end pruning, zero-demand unprotected degree-2 series
contraction, exact Hazen-Williams series resistance, reduction-created parallel
equivalence, and conservative inert-appendage handling were permitted. No
flow-dependent star-mesh approximation was used.

## E. Size result

The exact rules reduced 770 nodes / 869 pipes to 179 nodes / 259 hydraulic
edges: 76.7532% fewer nodes and 70.1956% fewer edges. The controlled pragmatic
Map comparator has 45 nodes / 61 pipes but uses a different,
non-equivalence-preserving reduction method.

## F. Hydraulic validation

Across 336 controlled demand states, Parent/Exact maximum retained-node head
difference was 2.6021e-18 m. Parent/Map maximum common-anchor error was 0.3819
m with 0.1261 m RMSE.

## G. Sensitivity validation

Across the reference state plus 336 controlled states, Parent/Exact finite-leak
sensitivity matrices matched to numerical precision and retained 9/9
deduplicated effective rank. Map retained 8/9 rank and materially changed
column scale, direction, and ambiguity.

## H. Localisation validation

Canonical-parent nonlinear observations and shared noise were evaluated with
identical Parent, Exact, and Map inverse protocols. Exact matched Parent's
primary point, shortlist/set, magnitude, state, and noise behaviour across all
five established estimators. Map effects were estimator-dependent, including a
pooled Ridge Top-1 increase that did not restore hydraulic or sensitivity
fidelity.

## I. Runtime result

The matched forward hydraulic 40-solve benchmark measured medians of 44.739 s
for Parent, 0.589 s for Exact, and 0.242 s for Map. The Parent/Exact ratio on
that workload was 75.95x. These are empirical wall-clock ratios, not
complexity claims.

## J. Why heuristic reduction was rejected

Exact has no measured scientific information loss in the defined experiment,
is operationally manageable, and already provides substantial size and runtime
reduction. A heuristic arm would add approximation choices, order/search
dependence, new validation, and reporting burden without answering a necessary
project question. Phase 9 therefore selected Outcome A.

---

# 57. Final limitations register

These limitations are retained as boundaries, not silently repaired:

- The canonical Parent is based on public GIS; it is not a calibrated
  operational digital twin or a claim of a complete real DMA.
- The hydraulic experiment uses a single fixed-head source abstraction.
- Original GIS parallel records use representative-only hydraulic treatment;
  only parallelism created by exact reduction is combined analytically.
- Parent v1 leaves 487 recoverable pre-1970 installation dates unparsed.
- Experimental demands are synthetic.
- The 12 sensors are inherited fixed locations, not locations optimised on the
  Parent.
- The sensitivity matrix uses a forward finite difference with
  `epsilon = 1e-5 m3/s`; it is a finite-leak secant response, not a true
  infinitesimal derivative.
- C6 and C9 occupy the same node, PN0466, and are structurally
  indistinguishable. Primary scoring therefore uses nine unique locations
  while retaining the ten raw records for audit compatibility.
- The remaining 134 unprotected Exact nodes are nonlinear degree-3-or-higher
  junctions. The implemented flow-independent exact rules cannot eliminate
  them; doing so would require an approximate transformation.
- The historical n45/s12 package is not byte-derived from the frozen canonical
  Parent snapshot.

---

# 58. Final phase status

| Phase | Status | Closeout |
|---:|---|---|
| 0 | Complete | Historical baseline preserved. |
| 1 | Complete | Existing paths, references, and reduction assumptions audited. |
| 2 | Complete | Frozen-GIS canonical Parent established. |
| 3 | Complete | Controlled pragmatic Map comparator established. |
| 4 | Complete | Analytically Exact reduction established. |
| 5 | Complete | Identity, crosswalk, provenance, and manifest chain established. |
| 6 | Complete | Hydraulic equivalence/distortion validated. |
| 7 | Complete | Sensitivity, ambiguity, and rank validated. |
| 8 | Complete | Controlled localisation validation completed. |
| 9 | Complete | Outcome A selected; Exact is sufficient. |
| 10 | Not required | No heuristic reduction was implemented or generated. |

---

# 59. Final reusable closeout artefacts

The repository-level machine-readable entry point is
`data/network_design/titahi_bay_gloaming_hill/NETWORK_REDESIGN_MANIFEST.json`.
It references the frozen source and all package manifests by identity and
SHA-256 without duplicating large evidence. The companion
`NETWORK_REDESIGN_CLOSEOUT.csv` provides the Parent/Exact/Map size, fidelity,
noisy Top-1, and observed runtime comparison used by final reporting. Map's
Ridge result must be read with its qualification: Map's estimator response is
estimator-dependent while its hydraulic and sensitivity representations are
materially distorted.
