# Complete Research Record: Network-Redesign Workstream

> **Expanded authoritative edition.** This version incorporates the complete
> Network Redesign Research progression from the initial preservation/design
> discussion through the Phase-9 stop decision, including the additional
> chronology, demand-state provenance, exactness assumptions, state-persistence
> results, validation baseline, and interpretation safeguards identified during
> final review. It remains a record of completed work; no new scientific
> experiment is introduced here.

## 1. Executive research overview

### 1.1 Purpose and final answer

This document is the authoritative, self-contained record of the completed
Option-B network-redesign workstream for the P4P leak-localisation project. It
records the motivation, frozen source, construction decisions, mathematics,
validation chain, limitations, unexpected findings, and Phase-9 stopping
decision. It does not introduce a new model, reduction, dataset, estimator, or
scientific result.

The project question throughout is: **how reliably can a physics-based
hydraulic model localise leaks from sparse, noisy pressure measurements?** The
redesign did not seek to make a field-calibrated digital twin or the smallest
possible graph. It asked whether a smaller working network could preserve the
controlled inverse problem that the project actually evaluates.

The final answer is **Outcome A: stop at exact reduction**. The 179-node
`exact_reduced` representation preserves the canonical Parent's controlled
steady-state hydraulics, finite-leak sensitivity matrices, ambiguity structure,
observable rank, and localisation behaviour, while the matched forward
hydraulic 40-solve suite measured a 75.95x Parent/Exact workload ratio
(44.739 s Parent median). No remaining project
workflow was blocked by the 179-node model. Consequently, Phase 10 heuristic
skeletonisation was neither scientifically nor computationally necessary and
was not implemented.

The evidence supports this bounded narrative:

> A frozen, auditable GIS snapshot supplied a 770-node canonical controlled
> hydraulic reference. Conservative analytical operations reduced it to 179
> nodes while preserving the defined steady-state controlled experiment to
> numerical precision. The original 45-node geography/topology-driven method,
> applied as a separate controlled comparator, substantially changed
> hydraulics, sensitivities, observability, and estimator behaviour. Exact
> reduction is therefore the recommended representation for downstream
> controlled work, subject to the scope limitations stated below.

### 1.2 Headline evidence

| Quantity | Canonical Parent | Exact Reduced | Controlled Map Reduced |
| --- | ---: | ---: | ---: |
| Hydraulic nodes | 770 | 179 | 45 |
| Hydraulic edges/pipes | 869 | 259 | 61 |
| Change from Parent | - | 76.7532% fewer nodes; 70.1956% fewer edges | Different, pragmatic reduction method |
| Maximum Parent comparison-head difference over 336 states | reference | `2.6020852139652106e-18 m` | `0.3819234696722226 m` |
| Deduplicated sensitivity rank | 9/9 | 9/9 | 8/9 |
| Noisy Top-1, NNLS/BVLS | 0.529 | 0.529 | 0.327 |
| Noisy Top-1, Nearest Signature | 0.598 | 0.598 | 0.436 |
| Noisy Top-1, Ridge | 0.302 | 0.302 | 0.361 |
| Noisy Top-1, LASSO | 0.531 | 0.531 | 0.326 |
| Noisy Top-1, Oracle matched filter | 0.666 | 0.666 | 0.133 |
| Matched 40-solve forward-suite median | 44.739 s | 0.589 s | 0.242 s |
| Matched forward hydraulic 40-solve suite Parent/arm ratio | 1.00x | 75.95x | 184.84x |

The Map arm is deliberately not a rung on an Exact-to-smaller continuum. It is
the original pragmatic geography/topology-driven reduction baseline, retained
to measure the consequences of non-equivalence-preserving reduction.

### 1.3 Evidence hierarchy and reading guide

When values differed across the repository, this record used the following
order of authority: generated final validation artefacts, manifests and
validation summaries, implementation, tests, current README/design prose, then
older research-log/task prose. All paths below are repository-relative.

The compact workstream index is
`data/network_design/titahi_bay_gloaming_hill/NETWORK_REDESIGN_MANIFEST.json`.
Its companion `NETWORK_REDESIGN_CLOSEOUT.csv` is the report-ready cross-arm
summary. The final Phase-9 decision is in
`data/network_design/titahi_bay_gloaming_hill/phase9_decision/decision_summary.json`.

Older prose sometimes quoted a sensitivity maximum near `3.55e-13`
`m/(m3/s)`. The final generated sensitivity summary reports the tighter,
authoritative value `1.084687895058778e-13 m/(m3/s)`, which is used throughout
this record. This is a reporting reconciliation, not a change in the
underlying conclusion or a fresh experiment.

### 1.4 Contents

1. Executive overview and conventions
2. Programme chronology and repository provenance
3. Historical model, motivation, and Option B
4. Frozen GIS source and Parent diagnostics
5. Canonical Parent and shared experimental coordinates
6. Controlled Map arm
7. Hydraulic model and exact-reduction mathematics
8. Hydraulic validation
9. Sensitivity validation
10. Localisation validation
11. Hypotheses, Ridge post-analysis, and Map interpretation
12. Runtime evidence and Phase-9 decision
13. Evidence packages, reproducibility, software, and validation
14. Limitations, lessons, and final conclusion

### 1.5 Research chain: evidence to conclusion

The workstream was deliberately designed as a sequence of increasingly demanding
checks. A network was not accepted merely because it looked reasonable on a map
or because its nonlinear solver converged. Each stage had to preserve the object
used by the next stage.

| Research question | Evidence used | Final answer |
| --- | --- | --- |
| Can a reproducible common reference be constructed? | Frozen GIS provenance, component audit, deterministic Parent build | Yes: 770-node / 869-pipe canonical Parent |
| Can the Parent be reduced using only proven hydraulic identities? | Dead-end, series, and reduction-created-parallel proofs plus operation ledger | Yes: 770 -> 179 nodes, 869 -> 259 edges |
| Does Exact preserve forward hydraulics? | 336-state Parent/Exact head and flow comparison | Yes: maximum retained-node difference `2.60e-18 m` |
| Does Exact preserve leak-response information? | 337-state sensitivity, ambiguity, and singular-value comparison | Yes: numerical-precision agreement and rank 9/9 |
| Does Exact preserve the actual inverse task? | Parent-generated nonlinear observations evaluated by five estimators | Yes: Parent/Exact primary localisation metrics are equivalent |
| Does the pragmatic Map reduction preserve the Parent problem? | Hydraulic, sensitivity, rank, and localisation comparisons | No: it materially changes the controlled forward and inverse problem |
| Is Exact computationally useful? | Matched forward hydraulic 40-solve suite, Parent median 44.739 s | Yes: measured Parent/Exact workload ratio `75.95x` |
| Is approximate Phase 10 reduction necessary? | Fidelity + runtime + workflow decision matrix | No: Outcome A, stop at Exact |

This chain is important because it separates **model reduction fidelity** from
**solver correctness**. A reduced network can solve its own equations perfectly
and still be a poor surrogate for the Parent. The Map arm demonstrates exactly
that distinction.

## 2. Scope, notation, units, and controlled terminology

### 2.1 Scope boundary

The workstream concerns a **defined steady-state, demand-driven, single-source
controlled experiment**. The Parent is the *canonical controlled hydraulic
reference network*, not the real Titahi Bay network. Public GIS contributes
asset geometry and attributes where available, but it does not establish
operational topology, calibrated pressure, demand, boundary conditions, or
field leak performance.

The following were intentionally outside scope: heuristic skeletonisation,
greedy or local-search reduction, star-mesh approximation, sensor optimisation,
new demand allocation, new leak candidates, multi-leak experiments, new
estimator families, column-normalised estimator variants, a `parent_v2`,
parallel-aware Parent physics, and repair of the install-year parser.

### 2.2 Notation

| Symbol | Meaning |
| --- | --- |
| \(G=(V,E)\) | Hydraulic graph with nodes \(V\) and pipes/edges \(E\). |
| \(h\) | Nodal hydraulic head. |
| \(Q\) | Oriented pipe flow. |
| \(d\) | Nodal demand vector; positive leak is an added demand. |
| \(r\) | Hazen-Williams resistance coefficient for a pipe or exact equivalent. |
| \(n\) | Hazen-Williams exponent, \(n=1.852\). |
| \(A\) | Sensor-by-candidate finite-leak sensitivity matrix. |
| \(a_j\) | Column \(j\) of \(A\), the pressure signature of candidate \(j\). |
| \(x\) | Estimated candidate coefficient vector. |
| \(y\) | Sensor response/residual supplied to an inverse estimator. |
| \(C_{ij}\) | Cosine ambiguity between candidate signatures \(a_i\) and \(a_j\). |
| \(\epsilon\) | Finite-difference leak increment used for \(A\). |

### 2.3 Units and conventions

| Quantity | Unit or convention |
| --- | --- |
| Head \(h\) | m |
| Flow \(Q\), demand \(d\), leak coefficient \(x\) | m3/s; some demand summaries report L/s |
| Pipe length | m |
| Source/output pipe diameter | mm where reported; converted to SI for resistance |
| Sensitivity \(A\) | m/(m3/s) |
| Finite-difference increment \(\epsilon\) | `1e-5 m3/s`, equal to `0.01 L/s` |
| Source boundary | `PN0000`, fixed head `0 m` |
| Positive leak | Added positive demand in the project algebra. The sign of the reported head/residual response follows the solver/reference convention and must not be read as the field statement that a physical leak increases pressure. |
| Physical localisation distance | Shortest pipe-length distance on the canonical Parent, in m |
| Elevation | Stored only as contextual/synthetic metadata in this controlled workstream; it is not consumed as a calibrated field-elevation input by the solver used for the reported comparisons |

**Definitions used below.** A *comparison anchor* is one of the 45 retained
Parent-coordinate locations used for cross-arm hydraulic comparison. A
*candidate record* is one of the 10 retained labels `C1`--`C10`; a *unique
candidate location* is a distinct Parent node, of which there are nine. An
*effective rank* is the numerical rank after removing the known duplicate
candidate column; it measures independent observable candidate directions, not
the arbitrary number of records. *Ambiguity* is cosine similarity between
candidate signatures. *BVLS* is bounded-variable least squares. *ULP* means
unit in the last place, the spacing of adjacent floating-point values at a
specified numerical scale.

### 2.4 Terms that must not be conflated

| Term | Meaning in this record |
| --- | --- |
| Historical network / historical n45/s12 | Earlier 45-node, 61-pipe, 12-sensor project baseline used for prior estimator and sensor-placement work; it is not a child of the frozen Parent. |
| Canonical Parent | The 770-node, 869-pipe, frozen-source controlled hydraulic reference. |
| `exact_reduced` | Analytically exact reduction of the canonical Parent for this defined steady-state controlled experiment. |
| `map_reduced` | Original pragmatic geography/topology-driven reduction baseline, rebuilt from the Parent for the controlled comparison. |
| Parent truth | Nonlinear observations generated only on the canonical Parent in Phase 8. |
| Experimental demand | Controlled synthetic load, not a claim about real customer demand. |
| Source boundary | The fixed-head Parent node, not a consumption demand node. |

## 3. Programme chronology and phase status

### 3.1 Evolution of the question

The project did not begin as a reduction study. Its question developed as the
evidence exposed a methodological risk:

```text
Can a small, realistic map-backed network be built?
                |
                v
Can sensor-placement and localisation methods work on that network?
                |
                v
Is the reduction itself changing the hydraulic inverse problem?
                |
                v
Can an analytical reduction preserve the relevant inverse information?
                |
                v
Is the exact representation faithful and fast enough that approximate reduction is unnecessary?
```

This sequence explains why the redesign is a controlled methodological
workstream, not a claim that the historical model was useless.

### 3.2 Phase-status table

| Phase | Description | Status |
| ---: | --- | --- |
| 0 | Preserve work/design split and repair branch provenance | Complete |
| 1 | Parent diagnostics and source recovery | Complete |
| 2 | Canonical Parent construction | Complete |
| 3 | Controlled Map reduction and shared Parent-coordinate roles | Complete |
| 4 | Exact analytical reduction | Complete |
| 5 | Provenance and shared-coordinate infrastructure | Complete |
| 6 | Parent/Exact/Map hydraulic validation | Complete |
| 7 | Sensitivity, ambiguity, and rank validation | Complete |
| 8 | Controlled nonlinear localisation validation | Complete |
| 9 | Exact-sufficiency decision | Complete |
| 10 | Heuristic reduction | Not required; not implemented |

### 3.3 What changed from the initial plan

| Initial expectation | What the evidence showed | Consequence |
| --- | --- | --- |
| Exact reduction might only modestly shrink the 770-node Parent. | The allowable operations reduced it to 179 nodes and 259 edges. | A large simplification was achieved without approximation. |
| A map reduction might be somewhat hydraulically inaccurate. | Its maximum anchor error, `0.3819 m`, was 61.18 times the Parent head-field span. | Fidelity had to be measured rather than assumed from visual/topological plausibility. |
| Nearest Signature might be substantially protected by preserved direction. | It lost 0.162 noisy Top-1 under Map. | Direction alone did not protect localisation. |
| Amplitude-sensitive estimators would degrade uniformly. | NNLS, LASSO, and Oracle degraded strongly, while Ridge pooled noisy Top-1 rose by 0.059. | Representation effects are estimator-dependent. |
| A further heuristic phase might be necessary. | Exact gave a measured 75.95x Parent/Exact ratio on the matched forward hydraulic 40-solve suite; no workflow was blocked. | Phase 10 was unnecessary. |

### 3.4 Detailed phase-by-phase chronology

The numbered phases were a research-control device rather than independent
software products. Supporting provenance work sometimes overlapped phases, but
the scientific progression remained fixed: preserve -> diagnose -> construct ->
reduce -> validate hydraulics -> validate sensitivity -> validate localisation ->
decide whether further approximation is justified.

**Phase 0 -- preservation and separation.** The existing historical n45/s12
package was deliberately frozen in place because many scripts, tests, reports,
and previous point-versus-set results referred to its canonical path. The new
workstream therefore used a separate `data/network_design/...` hierarchy. The
scientific terminology was also tightened: the old comparator was called
`map_reduced`, not `legacy_reference`, because its role is a reduction method,
not an unquestioned reference truth.

**Phase 1 -- diagnostics and source recovery.** The raw GIS snapshot was
recovered from Git history, checksum-verified, and audited before any new
reduction was built. This phase exposed the 1,939-component raw graph, the
770-node selected component, 426 snapped same-node line parts, 22 multi-record
endpoint pairs, and the nearby source/manifold questions that had previously
been implicit in generation code.

**Phase 2 -- canonical Parent.** Stable Parent node/pipe IDs, explicit source
provenance, component exclusions, attribute real/imputed flags, and a manifest
were created. The Parent was intentionally created before experimental sensor,
demand, or leak roles were imposed so that those roles could later be tracked
as experimental design rather than source-GIS facts.

**Phase 3 -- controlled Map and experimental roles.** The existing pragmatic
45-node reduction method was reapplied to the same frozen Parent. Its retained
locations were then lifted back to exact Parent IDs to define comparison
anchors, 44 consumption-demand nodes, 12 sensors, and 10 candidate records on
nine unique locations. This established one common coordinate system for every
later comparison.

**Phases 4--5 -- exact reduction and provenance.** Protected nodes were locked,
then zero-flow dead ends, unprotected zero-demand series nodes, and
reduction-created parallel branches were removed/combined using analytical
Hazen-Williams identities. Every reduced edge carries recursive provenance back
to Parent pipes; every removed pipe is accounted for in a removal ledger.

**Phase 6 -- hydraulic validation.** Parent and Exact were compared over all
336 controlled demand states. Exact agreed to floating-point precision. The
controlled Map comparator, despite converging, produced head errors far larger
than the complete Parent head-field span, establishing that solver convergence
was not enough to certify reduction fidelity.

**Phase 7 -- sensitivity validation.** The project's existing finite-leak
sensitivity definition was reused without changing epsilon. A reference state
plus all 336 controlled states were evaluated. Exact preserved columns, norms,
ambiguity, nearest-confusable rankings, and effective rank. Map produced large
non-uniform norm distortion, artificial ambiguity, and one additional lost
observable direction.

**Phase 8 -- localisation validation.** Nonlinear Parent simulations generated
the truth observations once. Those identical observations and noise vectors
were then inverted using Parent, Exact, and Map sensitivity models with the
same five established estimators and frozen hyperparameters. Parent/Exact
equivalence passed every gate. Map changed estimator behaviour in an
estimator-dependent way.

**Phase 9 -- sufficiency decision.** The matched forward hydraulic 40-solve
suite (Parent median 44.739 s) showed a `75.95x` Parent/Exact runtime ratio
while retaining the complete
controlled inverse behaviour. That removed the only remaining practical reason
for a heuristic reduction stage. Outcome A was therefore recorded and Phase 10
was intentionally not implemented.

## 4. Historical network, motivation, and Option B

### 4.1 Historical n45/s12 package

The historical project baseline at
`data/current/titahi_bay_gloaming_hill_n45_sensors12/` is a small,
map-backed network with 45 nodes, 61 pipes, and 12 sensors. It supported the
earlier estimator, sensitivity, localisation, and sensor-placement research.
It was intentionally retained, unchanged, as project continuity evidence.

However, its source was an uncommitted live GIS fetch. Although a recovered
snapshot reproduces its raw/pre-reduction graph statistics, it does not prove
that it is the byte-exact ancestor of the checked-in historical 45-node
selection. The historical baseline therefore could not be used as the Parent
of a controlled comparison of reduction methods.

The historical results are not invalidated by this finding. They answer prior
questions on their own declared dataset. What they cannot by themselves answer
is whether a change in reduction methodology changed the inverse problem,
because different upstream source and selection histories would be confounded.

### 4.2 Why redesign was necessary

The old reduction had been designed to make a compact, geographically and
topologically traceable model. That is a useful practical objective, but it is
not a proof that pressure heads, finite-leak signatures, candidate ambiguity,
or localisation rankings survive the reduction. In a sparse-sensor inverse
problem, a compact graph can be visually reasonable yet modify the quantities
that estimators use.

The redesign therefore separated two questions:

1. Can a pragmatic map reduction be retained as an interpretable baseline?
2. Can a reduction be constructed from the same Parent using only operations
   with a mathematical equivalence proof under the stated hydraulic model?

### 4.3 Option B design principle

Option B made one frozen canonical Parent the common origin for all controlled
arms. It required shared demands, sensors, candidate records, candidate order,
noise, estimator implementations, hyperparameters, and scoring. The only
intended changing factor in Phase 8 was the inverse network representation.

```text
frozen GIS snapshot
       |
       v
canonical Parent (770 / 869)
       |------------------------------|
       v                              v
controlled map_reduced (45 / 61)   exact_reduced (179 / 259)
       |                              |
       +----------- shared Parent-coordinate experiment -----------+
                                      |
                                      v
                        Parent-generated nonlinear observations
                                      |
                                      v
                         identical estimators and scoring
```

The intended protection was scientific, not cosmetic: it avoids attributing a
difference to a reduction method when it could instead be due to a different
truth generator, demand state, sensor placement, candidate definition, or
noise realisation.

### 4.4 How the original map-backed reduction worked

The historical generator was useful but deliberately pragmatic. At a high
level its pipeline was:

```text
GIS water assets
  -> snap pipe endpoints into a graph
  -> select a connected study component
  -> choose a small geographically/topologically spread retained set
  -> reconnect retained points through Parent/GIS shortest paths
  -> form an MST so the reduced graph is connected
  -> add selected extra paths to restore some redundancy/cycles
  -> aggregate the source-path pipe properties into one reduced edge
  -> generate synthetic demand, sensor, and leak-role artefacts
```

The controlled Map arm reused this established logic rather than inventing a
weaker straw-man comparator. Retained points are chosen by the existing
farthest-point logic; shortest-path calculations use graph distance; the MST
provides a connected backbone; and extra paths add selected non-tree
connections. This procedure gives a compact, traceable graph but does not
mathematically require the reduced edge to preserve the complete nonlinear
endpoint head-loss relation of every route it replaces.

That distinction motivated the new work. The original goal was **small,
map-informed, connected, and plausible**. The Exact goal became **remove only
what can be proven not to change the controlled hydraulic relation at retained
nodes**. The two methods therefore optimise different concepts and should not
be described as successive points on one size-accuracy curve.

### 4.5 Relationship to the earlier localisation and sensor-placement work

Earlier point-versus-set experiments, Nearest Signature/Ridge/LASSO/NNLS/Oracle
comparisons, and sensor-placement studies remain historical results on their
declared n45/s12 model. The redesign deliberately did not overwrite those
artefacts or retroactively reinterpret them as Parent-derived evidence.

The redesign instead adds a **model-representation layer** to the research:

1. earlier work asks how different inverse estimators behave on the historical
   research network;
2. the redesign asks whether the network-reduction method itself preserves the
   larger controlled Parent problem; and
3. Phase 8 then checks whether the representation differences propagate into
   the same estimator family under common Parent truth.

This is why the final conclusion is not "the old experiments were wrong". It
is that estimator conclusions should be interpreted together with the network
representation on which they were obtained.

## 5. Repository and branch provenance

### 5.1 Early branch correction

At the start of this workstream, `s2-research-network` existed but had been
created from `main` rather than `s2-research`. It therefore lacked the current
point-versus-set and localisation workstream on which the redesign needed to
build. It had zero unique commits, so it was safely reset to the correct
`s2-research` base before Option-B work began.

The retained reflog records the important provenance points: creation from
`HEAD`, then `branch: Reset to s2-research` on 2026-08-26, followed by the
network-redesign commits. This mattered scientifically as well as
operationally: validating an inverse-preserving reduction against an outdated
branch could silently omit the current estimator and scoring implementation.
It also matters reproducibly because the controlled comparison must identify
the code history supplying the shared estimators.

No irrelevant Git clean-up is part of the research claim. The only material
fact is that the workstream was deliberately re-based before construction and
then stayed on `s2-research-network`.

### 5.2 Directory and naming preservation decisions

The historical directory
`data/current/titahi_bay_gloaming_hill_n45_sensors12/` was **not renamed**. By
the time redesign began, it was referenced throughout scripts, tests, reports,
and documentation. Renaming it would have mixed repository maintenance risk
with a scientific network experiment. Instead, all controlled redesign outputs
were placed under:

```text
data/network_design/titahi_bay_gloaming_hill/
    parent/
    parent_experiment/
    parent_hydraulic/
    map_reduced/
    exact_reduced/
    hydraulic_comparison/
    sensitivity_validation/
    localisation_validation/
    phase9_decision/
```

This separation has two advantages. First, old work remains reproducible from
its original paths. Second, a reader can tell immediately whether an artefact
belongs to historical project continuity or to the controlled Parent-derived
redesign experiment.

The terminology was also corrected during the workstream. `map_reduced` is the
scientific role of the pragmatic comparator. Language such as
`legacy_reference` was removed because it could incorrectly imply that this
small network was the physical truth against which new reductions should be
judged.

## 6. Frozen GIS source and Parent diagnostics

### 6.1 Source recovery and immutability

The frozen source snapshot is `map_backed_titahi_bay_20260613`. Its raw GIS
folder was restored from the repository's older `main` history only, not fetched
live. The provenance record is
`data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/PROVENANCE.md`.
It records the original addition in `f1d6265` (2026-06-08), the pure rename in
`34b30fd` (2026-06-14), and restoration of only the raw GIS folder. Historical
generated siblings were deliberately not restored, preventing them from being
mistaken for current controlled evidence.

Five GeoJSON layers were restored and SHA-256 verified on every build:

| Frozen layer | Bytes | SHA-256 verification |
| --- | ---: | --- |
| `water_fittings_nodes.geojson` | 955,067 | matched |
| `water_hydrants.geojson` | 289,513 | matched |
| `water_pipes.geojson` | 4,911,518 | matched |
| `water_reservoirs_tanks.geojson` | 3,152 | matched |
| `water_valves.geojson` | 3,177,311 | matched |

The snapshot identifies the original Wellington Water ArcGIS MapServer and the
source layers, but no live service was called for controlled Parent or arm
construction. It is immutable evidence. The snapshot reproduces raw graph
statistics and source identity, not the exact historical 45-node selection.

**Historical reconciliation.** `PROVENANCE.md` reports that a direct replay of
the historical selection had 9/12 matching sensor nodes, while current
controlled-Map metadata describes 42/45 retained-node, 11/12 sensor, and 4
candidate-coordinate overlaps. These are descriptive comparisons from
different replay/selection contexts, not role definitions. The two values
cannot establish ancestry and no analysis used coordinate matching to create a
role. The correct scientific treatment is to keep historical n45/s12 and the
controlled Map arm distinct.

### 6.2 Raw graph and component audit

Endpoint snapping used a 1 m tolerance. The pre-Parent graph contained 4,547
nodes, 2,710 edges, and 1,939 connected components. The selected rank-0 study
component had 770 nodes, 869 solver-facing pipes, 100 independent loops, and
39,569.62 m of water main.

| Diagnostic | Final value |
| --- | ---: |
| Raw water-pipe line-part records | 3,158 |
| Raw graph nodes / edges / components | 4,547 / 2,710 / 1,939 |
| Selected study component | 770 nodes / 869 pipes / 39,569.62 m |
| Discarded components / nodes / edges | 1,938 / 3,777 / 1,841 |
| Discarded pipe length | 8,429.41 m |
| Singleton discarded components | 194 |
| Multi-node discarded components | 1,744 |
| Discarded edges under 50 mm / 50--<100 mm / >=100 mm | 1,807 / 13 / 21 |
| Multi-node discarded components within 5 m | 169 |
| Of those with a pipe >=50 mm / >=100 mm | 4 / 1 |

The Parent degree distribution was 123 degree-1 nodes, 350 degree-2 nodes,
273 degree-3 nodes, and 24 degree-4 nodes. Pipe lengths were 0.33 m minimum,
16.24 m median, 45.535 m mean, and 389.52 m maximum. The dominant diameter was
100 mm (315 pipes); 159 pipes were 50 mm and 139 were 150 mm. The material
distribution was led by AC (457), uPVC (85), PE100 (82), and PE80 (77), with
other materials retained in the package.

The component-selection verdict was **A: keep the 770-node component; merge no
fragment**. The nearby discarded population was overwhelmingly short 20--25 mm
service-lateral scale: 1,807 of 1,841 discarded edges were below 50 mm and
their mean length was 4.579 m, compared with the study component's 100 mm
median diameter and 45.535 m mean pipe length. This is a defensibility argument
for the stated single-source study scope, not proof that public GIS completely
captures the physical district metered area.

Two source-related components were recorded but not fabricated into the Parent:

* Gloaming Hill reservoir outlet manifold `PCC_PWRS261`: a separate 7-node,
  7-edge 150--250 mm CI/DI component, 18.554 m from the study component. It is
  upstream of the fixed-head boundary, so it is hydraulically inert under the
  one-source model. Merging it would require an invented connector.
* Tuna Terrace `PCC_PWRS263`: a 3-node, 3-edge, up-to-150 mm component only
  1.517 m away, but in the Pikarere DMA. Merging it would create a second
  source and change the research scope.

### 6.3 Cleaning rules and record reconciliation

| Rule | Decision | Reason |
| --- | --- | --- |
| CR-1 | Exclude a source line part when both endpoints snap to one node. | It has zero endpoint head difference and cannot carry flow; inventing a sub-metre split would create pathological near-zero resistance. |
| CR-2 | Preserve every original parallel source record in provenance; use the existing representative-only solver semantics. | Changing original parallel treatment while changing reduction method would confound the comparison. |
| CR-3 | Exclude records outside the selected component, retaining them with a reason. | No non-existent connector may be invented to merge a component. |
| CR-4 | Exclude degenerate/no-length geometry if present, retaining it with a reason. | A pipe needs valid geometry, length, resistance, and endpoints. |

The accounting closes exactly:

\[
3158 = 872\ \text{mapped into Parent} + 426\ \text{CR-1 records}
       + 1860\ \text{CR-3 records}.
\]

The 872 mapped source records form 869 solver-facing Parent pipes because
three extra records are parallel members preserved under their Parent-pipe
bundles. No records are silently lost.

### 6.4 Snapped self-loop audit (CR-1)

There were 426 source records whose endpoints collapsed to one snapped node.
Their total geometric length was 215.711 m; their median was 0.4924 m, mean
0.5064 m, 95th percentile 0.951 m, and maximum 1.3702 m. The buckets were 43
below 0.1 m, 172 from 0.1--<0.5 m, 208 from 0.5--<1 m, and three from 1--<2 m.
The apparent endpoint separation can slightly exceed 1 m because independent
endpoint snapping can chain to the same node.

These were not converted into hydraulic self-loop pipes. Once both endpoints
are the same hydraulic node \(u=v\),

\[
h_u-h_v=0,
\]

so a passive pipe has no driving head difference and carries no flow. A
distinct-node repair would invent a physical split below the snapping tolerance
and an artificial sub-metre pipe. The records were instead retained in
`excluded_source_records.csv` with geometry, asset ID, length, diameter,
material, install-year information, and the related snapped Parent node where
applicable. They are short real GIS fitting/connector artefacts, not duplicated
geometry: all 426 had distinct geometries and asset IDs.

### 6.5 Original GIS parallel-record audit (CR-2)

Twenty-two endpoint pairs had two source records; none was a byte or geometry
duplicate. Ten were classified as distinct physical parallel records and twelve
as geometrically distinct but otherwise undetermined. Three such pairs lay in
the Parent, all with materially different attributes:

| Parent pipe bundle | Source diameters/materials | Hydraulic representative |
| --- | --- | --- |
| `PP0184` | 150/100 mm, STCL/STCL | `PCC_PWP006276` |
| `PP0383` | 250/50 mm, PE100/PE80 | `PCC_PWP008175` |
| `PP0197` | 250/180 mm, PE100/PE100 | `PCC_PWP031826` (180 mm record) |

`PP0197` illustrates the caution: the pre-existing generator chose the shorter
representative, which is the 180 mm rather than 250 mm source record. The
Parent preserves both records and labels the representative; it does **not**
claim that the representative alone is hydraulically equivalent to the original
parallel infrastructure. A future parallel-aware Parent would be a new Parent
revision with a new controlled experiment, not a silent change to `parent_v1`.

Original GIS parallels must not be confused with **reduction-created parallel
equivalents**. The latter arise after exact series contractions in the
solver-facing simple graph and are combined with a proven nonlinear
Hazen-Williams parallel law. Original records were not activated as parallel
hydraulic branches during this workstream.

### 6.6 Parent identity and attribute provenance

`PN0000`--`PN0769` are deterministic Parent node identities: the source is
index 0 and the remaining nodes are ordered by latitude then longitude.
`PP0001`--`PP0869` are ordered by endpoint index pair. A 7-decimal
latitude/longitude `coordinate_key` provides a numbering-independent check.
Wellington Water IDs stay in dedicated source-asset fields. These identities
are stable only for this frozen snapshot and its derived packages.

| Parent-pipe attribute | Real | Imputed | Interpretation |
| --- | ---: | ---: | --- |
| Length | 869 | 0 | Source geometry/declared length retained |
| Diameter | 869 | 0 | Source attribute retained |
| Material | 835 | 34 | Missing material filled under frozen generator semantics |
| Install year | 373 | 496 | Successfully resolved year versus material-age imputation |
| Hazen-Williams C | 0 | 869 | Deterministically imputed from material profile |

An earlier diagnostic reported 863 source records with a non-empty install
field and six without. That is a **source-field-presence** count, not the
attribute-coverage statistic above. The `Date_Installed` values include
negative epoch milliseconds for pre-1970 dates; the preserved parser does not
recognise that branch and consequently imputes 490 otherwise-present values.
The parser was not repaired: install year is not a solver input, and changing
its random-number consumption would alter frozen imputed attributes. A repair
belongs only in a deliberate future Parent revision.

### 6.7 Canonical Parent package anatomy

The Parent dataset identifier is `titahi_bay_gloaming_hill_parent_v1`. The
package was built to make every modelling choice inspectable rather than bury
it inside one generator script. Important artefacts include:

| Artefact | Purpose |
| --- | --- |
| `parent_nodes.csv` | Stable Parent-node identities and source-coordinate provenance |
| `parent_pipes.csv` | Solver-facing Parent pipes and reported hydraulic/source attributes |
| `parent_pipe_source_records.csv` | One-to-many mapping from Parent pipe bundle to original source records |
| `excluded_source_records.csv` | Every excluded source record and explicit reason |
| `parallel_record_audit.csv` | Multi-record endpoint-pair audit and representative choice |
| `component_audit.csv` / summary | Evidence for selecting the 770-node component |
| `parent_node_roles.csv` | Source/protection eligibility information before experiment lifting |
| `parent_network.json` | Machine-readable canonical Parent graph |
| `network_statistics.json` | Final graph and attribute statistics |
| `source_snapshot.json` | Frozen-source identity and verification |
| `validation_summary.json` | Parent construction checks |
| `MANIFEST.json` | Hash-bearing package inventory |
| `DATASET_CARD.md` | Human-readable scope and caveats |

The package closes source-record accounting explicitly: 869 solver-facing
Parent pipes represent 872 mapped source records because three in-component
parallel bundles retain a second source record as provenance. Combined with
426 CR-1 exclusions and 1,860 outside-component exclusions, this reconciles all
3,158 raw pipe line parts.

## 7. Shared Parent-coordinate experiment and controlled Map arm

### 7.1 Role design before exact reduction

The Parent package initially carried no invented demand, sensor, or candidate
roles. The controlled Map build then lifted all experimental roles through
`parent_node_id`, not by nearest-coordinate matching. The resulting
`parent_experiment` package contains 45 comparison anchors, 44 non-source
experimental-demand nodes, 12 sensors, nine distinct candidate nodes, ten
candidate records, and one source boundary. Their union protects exactly 45
Parent nodes; the remaining 725 are unprotected for the later exact-reduction
eligibility analysis.

The base consumption is `0.721273 L/s` in both Parent coordinates and the
controlled Map arm, with zero difference in every one of 336 states. The source
has a negative balancing accounting entry but is not a consumption load. The
other 726 Parent nodes have zero *experimental* demand; that does not assert
that their real-world demand is zero.

| Sensor | Parent node | Candidate record | Parent node |
| --- | --- | --- | --- |
| S1 | PN0019 | C1 | PN0399 |
| S2 | PN0048 | C2 | PN0048 |
| S3 | PN0082 | C3 | PN0609 |
| S4 | PN0097 | C4 | PN0192 |
| S5 | PN0332 | C5 | PN0520 |
| S6 | PN0340 | C6 | PN0466 |
| S7 | PN0466 | C7 | PN0344 |
| S8 | PN0520 | C8 | PN0019 |
| S9 | PN0626 | C9 | PN0466 |
| S10 | PN0654 | C10 | PN0061 |
| S11 | PN0666 |  |  |
| S12 | PN0743 |  |  |

Four Parent nodes are simultaneously sensor and candidate locations:
`PN0019`, `PN0048`, `PN0466`, and `PN0520`. Their sensitivity columns therefore
contain a direct/self-location sensor response as well as responses at the
other sensors. This is part of the frozen experiment, not an artefact introduced
by Exact reduction.

### 7.2 Candidate degeneracy: C6/C9

`C6` and `C9` are distinct raw records but both model a leak at `PN0466`.
Consequently their 12-sensor sensitivity columns were bitwise identical in all
337 sensitivity states and all three arms. This is a candidate-definition
degeneracy, not a reduction error. It creates one unavoidable deficiency in the
10-column matrix.

Primary Phase-8 scoring therefore operates on nine unique Parent locations.
For coefficient-based estimators, coefficients at `PN0466` are summed. For
higher-is-better fit/similarity scores, the best record score is used. Raw
10-record results remain as secondary compatibility outputs; an arbitrary
coefficient split between `C6` and `C9` is not treated as physical
mislocalisation.

### 7.3 Controlled Map construction

The controlled Map dataset identifier is
`titahi_bay_gloaming_hill_map_reduced_controlled_v1`. The `map_reduced` package
was rebuilt from the frozen Parent only. It uses the
existing `map_reduction_farthest_point_mst_path_aggregation` procedure at the
frozen seed `20260606`: retain geographically/topologically selected points,
connect them by shortest Parent paths, form an MST, add required extra paths,
and aggregate path attributes. It produced 45 nodes and 61 pipes. Parent
identity travels with the node through reduction and relabelling; every reduced
pipe records an ordered Parent-node/Parent-pipe path, whose endpoints,
contiguity, and summed length were checked.

It is not an attempt to reconstruct the historical n45/s12 package. The
controlled Map and historical package happen to share size and much coordinate
overlap, but their source/selection provenance differs. The comparison arms
were built only from the canonical Parent, so differences can be attributed to
representation under the frozen controlled setup.

### 7.4 Controlled demand-state construction

The shared controlled demand package contains **336 steady-state demand
states**, corresponding to a 14-day by 24-hour experimental profile:

\[
14	imes 24 = 336.
\]

Each state is solved independently as a steady hydraulic condition; this is not
an extended-period simulation with tank storage or transient carry-over. The
44 non-source consumption locations are the lifted controlled-Map demand
locations. The base total consumption is `0.721273 L/s`. The same state table
is used by Parent, Exact, and Map, and state-total reconciliation between
Parent coordinates and the Map arm is exact to numerical precision.

`PN0000` is a fixed-head source. A negative balancing value may appear in
accounting tables, but its solver demand input is zero; source throughput is
solved from continuity. The remaining Parent nodes without an assigned
experimental load receive zero controlled consumption. This is an experimental
allocation convention, not an assertion that real households or service
connections consume no water there.

Several state IDs became useful diagnostics later:

- **state 114**: peak total demand, approximately `1.4505 L/s`; hydraulic and
  overall sensitivity-matrix distortion under Map are largest here;
- **state 195**: minimum total demand, approximately `0.2575 L/s`; angular and
  ambiguity distortion under Map are worst here;
- **state 9**: the largest Map candidate-ranking inversion count in the
  sensitivity sweep;
- **state 34**: the median-demand representative selected by the final Phase-9
  matched runtime benchmark.

Because the temporal profile can contain repeated/near-repeated total-demand
levels, a phrase such as "the median state" refers to the selected
representative used by that particular final artefact, not to a claim that only
one state can share the median total. Final generated metadata is the authority
for exact state IDs used in each benchmark.

### 7.5 Controlled Map parent-path provenance

The controlled 45-node arm preserves more than endpoint coordinates. Every one
of its 61 reduced edges stores the ordered Parent-node and Parent-pipe path from
which it was built. Across the final package, a Map edge contains between 2 and
17 Parent path nodes, with a median of 8. The 61 edges collapse 423 Parent
path hops and collectively represent 282 distinct Parent pipe IDs.

This provenance matters to the later interpretation. The Map arm does not
replace all 869 Parent pipes with exact equivalents; it selects a much smaller
set of routes and aggregates those routes. The resulting network can therefore
remain connected and visually traceable while materially changing effective
resistance because many alternative/cyclic hydraulic paths no longer
participate in the reduced graph.

## 8. Hydraulic model and exact-reduction mathematics

### 8.1 Solver model

All arms use the project steady-state demand-driven hydraulic equations with
one fixed-head source and passive Hazen-Williams pipes. For pipe flow \(Q\),

\[
\Delta h = r\,\operatorname{sign}(Q)|Q|^n,
\qquad n=1.852,
\]

with SI resistance

\[
r=10.67\,C^{-1.852}\frac{L}{D^{4.87}}.
\]

At each non-source node, continuity balances incident flows and imposed
experimental demand. `PN0000` is the fixed-head algebraic source boundary near
Gloaming Hill, not the actual reservoir outlet asset itself; the upstream
reservoir manifold is outside the controlled solver graph. Stored
`elevation_m_context_only` values are contextual/synthetic metadata and are not
consumed as calibrated field-elevation inputs in the reported controlled
solves.

The Parent's rounded reporting field `hazen_williams_r_si` is never used as an
input; resistance is recomputed at full precision from length, diameter, and
\(C\). A deterministic damped-Newton pre-solve provides only initial heads
because the Parent's default all-zero start fails around zero-flow branches
with an unbounded \(dQ/d\Delta h\). The project `HydraulicSolver` remains the
solver of record; equations, acceptance residual, and finite-difference
definition were unchanged. The Parent's maximum continuity residual over the
336-state validation, about `5.25e-12 m3/s`, is therefore also the practical
numerical floor used when checking whether nominally zero-flow pruned branches
are inert.

### 8.2 Exact series contraction

For a zero-demand, unprotected degree-2 node joining passive series pipes,
continuity forces the same flow through every member. Therefore

\[
\Delta h = \sum_k r_k\,\operatorname{sign}(Q)|Q|^n
          = r_{\mathrm{eq}}\,\operatorname{sign}(Q)|Q|^n,
\qquad
r_{\mathrm{eq}}=\sum_k r_k.
\]

This operation is exact under the stated model because it preserves the
endpoint head-loss relation for every admissible flow. It is not applied to a
source, sensor, candidate, anchor, nonzero-demand node, or any otherwise
protected node.

### 8.3 Exact parallel equivalence created by reduction

When contraction creates several branches sharing the same retained endpoints,
they see the same \(\Delta h\). Rearranging the head-loss law gives

\[
Q_j=\operatorname{sign}(\Delta h)
       \left(\frac{|\Delta h|}{r_j}\right)^{1/n}.
\]

Summing branches and requiring \(Q_{\mathrm{eq}}\) to have the same form gives

\[
r_{\mathrm{eq}}=
\left(\sum_j r_j^{-1/n}\right)^{-n}.
\]

This is an exact nonlinear Hazen-Williams parallel law. It applies to
parallelism created by the reduction framework, not to the original GIS
parallel records whose shared representative-only Parent semantics were frozen
for the controlled experiment.

### 8.4 Exact zero-flow pruning and inert appendages

An unprotected, zero-demand dead end can receive no net flow at its terminal
node. Its incident pipe therefore has \(Q=0\); repeated application removes a
zero-flow twig without changing the remaining network's balance. More broadly,
a connected component of unprotected zero-demand nodes touching the rest of the
network at exactly one anchor is an *inert appendage*: no net fluid can enter or
leave, so every passive branch within it has zero steady-state flow.

A self-returning passive branch may also be deleted only if all its interior
nodes are unprotected and zero-demand: its two endpoints are the same node, so
the endpoint head difference is zero. The implementation treats proof as a
precondition. If it cannot establish inertness, it retains the branch rather
than claiming extra reduction. Three self-returning branches were detected;
the final operation log contained no unsafe loop deletion.

### 8.5 Why exact reduction stops at 179 nodes

The Exact dataset identifier is `titahi_bay_gloaming_hill_exact_reduced_v1`.
The fixed-point reduction applied 230 dead-end prunes, 361 series contractions,
and 19 reduction-created parallel combinations: 610 exact operations. It
retained 179 nodes and 259 hydraulic edges. Of the Parent pipes, 608 are
represented by reduced edges and 261 were removed as proven zero-flow branches;
the provenance tree and removal ledger account for every Parent pipe and node.

The remaining 134 unprotected nodes are degree-3-or-higher junctions. Removing
one would require a star-mesh/Y-delta transform. Such a transform is exact for
a linear branch law, but for \(n=1.852\) the equivalent branch relation depends
on the flow split: there is no single flow-independent \(r_{\mathrm{eq}}\).
Eliminating those junctions would be an approximation. Stopping is therefore a
methodological result: 179 nodes is the boundary of the permitted exact
operations, not a missed opportunity to make the graph arbitrarily smaller.

### 8.6 Solver resistance override

An equivalent multi-pipe reduced edge cannot truthfully be represented as one
physical pipe diameter and roughness. `exact_reduced` explicitly opts into
`solver_resistance_mode = explicit_equivalent_hazen_williams_r_si`, and the
solver consumes its derived \(r_{\mathrm{eq}}\). Any synthetic diameter or
roughness present for schema compatibility is labelled as solver-equivalent,
not physical provenance. Single-parent-pipe edges retain their physical source
attributes. This prevents an accidental reversal in which a rounded or
synthetic pipe attribute becomes the hydraulic input.

### 8.7 Exactness assumptions and protection rules

"Exact" is always shorthand for **exact relative to the defined canonical
Parent and the stated passive steady-state model**. The proof does not claim
that the Parent itself is field truth. The conditions required by the reduction
are summarised below.

| Assumption / rule | Why it is required |
| --- | --- |
| Independent steady-state solves | No storage/transient state has to be preserved when a subgraph is removed |
| Passive Hazen-Williams pipes with common exponent `n=1.852` | Gives the series and parallel endpoint relations used in the proofs |
| Zero injection at a contracted degree-2 node | Forces equal series flow through the two incident pipes |
| Zero controlled demand in a pruned appendage | Allows the zero-net-flow argument |
| Source, sensors, candidates, demand nodes, and comparison anchors are protected | Prevents the reduction from deleting the experimental coordinates being compared |
| No pump/tank/control/active element inside an exact operation | Such devices cannot be represented by the simple passive `r_eq` identities |
| Original Parent semantics are frozen | Exactness is relative to `parent_v1`; changing source parallel-pipe semantics would define a different Parent |
| Explicit equivalent resistance is solver-authoritative | Prevents a synthetic diameter/roughness from reintroducing approximation |

These conditions explain why the 179-node result is strong but bounded. It is
not a universal graph-minimisation theorem; it is a proven reduction for the
controlled hydraulic model the project actually solves.

### 8.8 Complete exact-reduction accounting

| Quantity | Final count |
| --- | ---: |
| Parent nodes | 770 |
| Exact retained nodes | 179 |
| Removed nodes | 591 |
| Protected retained nodes | 45 |
| Remaining unprotected retained junctions | 134 |
| Parent solver-facing pipes | 869 |
| Parent pipes represented by Exact reduced edges | 608 |
| Parent pipes removed as proven zero-flow structure | 261 |
| Dead-end prune operations | 230 |
| Series-contraction operations | 361 |
| Reduction-created parallel merges | 19 |
| Total exact operations | 610 |
| Node reduction | 76.7532% |
| Edge reduction | 70.1956% |

For the 259 Exact edges, contributing Parent-pipe counts range from one to 12;
the median is two and the 90th percentile is five. Recursive structure
expressions and Parent source-asset provenance are retained so an equivalent
edge can be audited back through its series/parallel construction rather than
being treated as an unexplained synthetic pipe.

## 9. Hydraulic validation: Parent, Exact, and Map

### 9.1 Validation protocol

Hydraulic comparison evaluated all 336 controlled demand states. It compared
all retained Exact nodes, the 45 shared comparison anchors, the 12 sensor
nodes, and the nine distinct candidate nodes in Parent coordinates. Every
Parent, Exact, and Map state converged. Exact acceptance was deliberately a
numerical-precision criterion, not a loose engineering tolerance:

\[
\max |h_{\mathrm{Parent}}-h_{\mathrm{Exact}}|
\leq 1.3861693592399697\times10^{-15}\ \mathrm{m}.
\]

The threshold is 1,000 ULP at the Parent head scale. It accommodates rounding
through root finding, the nonlinear power law, and resistance summation, while
remaining only \(2.2\times10^{-13}\) of the observed Parent head range. It
would treat a material difference as an implementation failure rather than call
it "approximately exact."

### 9.2 Parent versus Exact: numerical preservation

| Measure | Result |
| --- | ---: |
| States converged, Parent / Exact | 336 / 336 |
| Parent maximum residual | `5.254747574478477e-12 m3/s` |
| Exact maximum residual | `2.2686252832901377e-16 m3/s` |
| Maximum retained-node head difference | `2.6020852139652106e-18 m` |
| Maximum anchor head difference | `2.6020852139652106e-18 m` |
| Maximum difference in ULP at head scale | 1.8772 |
| Median / RMSE retained-node difference | `1.0842e-19` / `3.2421e-19 m` |
| Maximum series-flow consistency error | `2.218233599192085e-15 m3/s` |
| Maximum reconstructed parallel-member flow error | `3.890930546507354e-16 m3/s` |
| Pruned-pipe maximum residual flow | `5.254747574478477e-12 m3/s` |

The Parent head field itself spans only `0.006242751809745527 m`; Exact's
maximum error is numerical noise, not an engineering-scale difference. All
261 removed Parent pipes were checked for zero flow in every state, and all
flow checks were within the stated numerical bound. Sensors, candidates, and
all comparison anchors were retained.

### 9.3 Parent versus Map: measured distortion

The controlled Map arm was not expected to be exact, but its distortion must be
reported at the Parent scale:

| Measure at common anchors | Map result |
| --- | ---: |
| Maximum head error | `0.3819234696722226 m` |
| Median head error | `0.06921842274444036 m` |
| RMSE | `0.1260757256902401 m` |
| Worst state | 114, 18:00 |
| Parent maximum absolute head | `0.006242751809745527 m` |
| Maximum error / Parent head range | 61.1787 |
| Parent pipes represented by Map paths | 282 / 869 |

Map converged in all 336 states, so the result is not a convergence failure.
It is a measurement of representation distortion: retained skeleton paths do
not represent many Parent routes, which changes effective resistance and the
head field. The Map arm remains a useful pragmatic baseline, but it cannot be
described as hydraulically equivalent to the Parent under this experiment.

The state-wise maximum anchor error is large across the operating range rather
than being a single outlier. Its distribution is approximately `0.0155 m`
minimum, `0.0460 m` p25, `0.0956 m` median, `0.1690 m` p75, `0.2828 m` p90,
and `0.3819 m` maximum. State 114, the peak-demand state, is the worst by this
hydraulic metric.

### 9.4 Hydraulic conclusion

The hydraulic stage established the necessary forward-model distinction:

```text
Parent vs Exact: retained-node heads and flows preserved to numerical precision.
Parent vs Map:   material controlled distortion, despite convergence.
```

Hydraulic equivalence alone was not treated as sufficient for the research
question. The next stages tested the actual objects used by inverse estimators:
finite-leak sensitivities, ambiguity/rank, and nonlinear localisation outcomes.

## 10. Sensitivity validation: preservation of the inverse geometry

### 10.1 Definition and state sweep

For sensor \(i\) and candidate record \(j\), the project reused the existing
forward finite-difference sensitivity definition:

\[
A_{ij}=
\frac{h_i(d+\epsilon e_j)-h_i(d)}{\epsilon},
\qquad \epsilon=10^{-5}\ \mathrm{m^3/s}.
\]

This is a *finite-leak secant sensitivity*, not an infinitesimal derivative:
it compares the nonlinear solution at a positive leak increment with the
no-leak solution. The sign follows the project's algebraic demand/head
reference convention; it must not be interpreted as the physical assertion
that an added field leak raises pressure. It was deliberately unnormalised, in
physical `m/(m3/s)` units. The historical epsilon was retained because `1e-5` reproduced
the checked-in reference matrix, whereas `1e-4` and `1e-6` differed materially.
All arms use the same deterministic pre-solve and equations; only the start of
the root-finding procedure changed from the zero initialisation that otherwise
failed on Parent perturbations.

The sensitivity increment was not treated as a tunable Phase-7 parameter. It
was traced to the existing project scenario metadata and checked against the
checked-in historical reference matrix. That audit showed the finite-difference
response is materially epsilon-dependent:

| `epsilon` | Difference from checked-in reference behaviour | Interpretation |
| ---: | ---: | --- |
| `1e-5 m3/s` | maximum relative discrepancy about `1.2e-6` | Reproduces the established project convention |
| `1e-4 m3/s` | about `5.6e-1` (`56%`) | Materially different secant response |
| `1e-6 m3/s` | about `6.3e-2` (`6.3%`) | Materially different secant response |

Therefore `epsilon=1e-5 m3/s` was frozen across all arms. The comparison tests
network representation under the established project sensitivity convention;
it does not claim epsilon-independence.

The sweep evaluated the base/reference state plus all 336 controlled states:
337 states in total. Every matrix has 12 sensor rows and 10 candidate-record
columns. State 195 is the minimum-demand state and state 114 the maximum-demand
state (`1.450452 L/s`). The base state is included in diagnostics but is not
double-weighted in Phase-8 full-state aggregates.

### 10.2 Comparison measures

The matrix comparisons intentionally examined more than an entrywise error:

| Measure | Definition | What it diagnoses |
| --- | --- | --- |
| Relative column error | \(\lVert a_j^{(T)}-a_j^{(P)}\rVert_2 / \lVert a_j^{(P)}\rVert_2\) | Joint direction-and-scale change |
| Column cosine | \(a_j^{(T)}\cdot a_j^{(P)} /(\lVert a_j^{(T)}\rVert_2\lVert a_j^{(P)}\rVert_2)\) | Directional preservation |
| Norm ratio | \(\lVert a_j^{(T)}\rVert_2 / \lVert a_j^{(P)}\rVert_2\) | Sensitivity magnitude distortion |
| Ambiguity | \(C_{ij}=a_i\cdot a_j/(\lVert a_i\rVert_2\lVert a_j\rVert_2)\) | Whether candidate signatures become harder to distinguish |
| Effective rank | Numerical rank after dropping C9, the duplicate C6/C9 column | Reduction-induced independent-direction loss |

Similarity bands in the generated tables are descriptive labels only; the
project did not invent a pass/fail ambiguity threshold after seeing results.

### 10.3 Parent versus Exact sensitivity result

| Measure | Final authoritative result |
| --- | ---: |
| Maximum absolute A-entry difference | `1.084687895058778e-13 m/(m3/s)` |
| Acceptance threshold | `1.3861693592399696e-10 m/(m3/s)` |
| Maximum matrix relative error | `1.8115066555284897e-14` |
| Minimum candidate cosine | `0.9999999999999993` across state summaries |
| Candidate norm-ratio range | 0.9999999999999899 to 1.000000000000101 |
| Maximum off-diagonal ambiguity change across states | `6.439293542825908e-14` |
| Reference-state ranking inversions | 0 |
| Deduplicated rank in every state | 9/9 |

The single-entry rounding floor is approximately `1.386e-13 m/(m3/s)`, so the
observed maximum is within floating-point scale. The final generated value is
the authoritative number even though earlier task wording quoted a larger,
still-negligible provisional maximum. Parent and Exact preserve all observed
column directions, magnitudes, ambiguity bands, nearest-neighbour rankings, and
effective rank.

### 10.4 Parent versus Map sensitivity result

| Measure | Map result across the sweep |
| --- | ---: |
| Matrix relative-error range | 29.2920 to 40.9530 |
| Minimum candidate-cosine range | 0.6213 to 0.6382 |
| Reference-state norm-ratio range | 0.0384 to 89.5568 |
| Maximum ambiguity-change range | 0.6027 to 0.7363 |
| Reference-state rank inversions | 93 |
| Deduplicated rank in every state | 8/9 |

At the reference state, candidate-level distortion shows why the Map error is
not a harmless common scale factor:

| Candidate | Parent node | Parent/Map column cosine | Map/Parent norm ratio | Relative L2 error |
| --- | --- | ---: | ---: | ---: |
| C1 | PN0399 | 0.9965 | 0.038 | 0.96 |
| C2 | PN0048 | 0.6302 | 19.83 | 19.2 |
| C3 | PN0609 | 0.9895 | 82.48 | 81.5 |
| C4 | PN0192 | 0.9899 | 89.56 | 88.6 |
| C5 | PN0520 | 0.9919 | 84.67 | 83.7 |
| C6 | PN0466 | 0.9630 | 1.99 | 1.06 |
| C7 | PN0344 | 0.9900 | 0.863 | 0.19 |
| C8 | PN0019 | 0.7358 | 40.64 | 39.9 |
| C9 | PN0466 | 0.9630 | 1.99 | 1.06 |
| C10 | PN0061 | 0.9434 | 69.71 | 68.8 |

Eight of ten record columns still have fairly high Parent/Map cosine, yet their
magnitudes can change by orders of magnitude. This is the reason Phase 7
separated **shape/direction preservation** from **magnitude preservation**.

At the reference state, the most changed ambiguity pair was C2/C8: Parent
cosine `0.3490626215909155` became Map cosine `0.9938031848791411`. Other large
changes were also concentrated around C2: C2/C6 and C2/C9 rose by about `0.501`,
C2/C3 by `0.491`, C2/C5 by `0.477`, and C2/C4 by `0.461`. The descriptive
similarity-band analysis counted 20 of 45 off-diagonal candidate pairs crossing
bands at the reference state, overwhelmingly toward greater confusability.

The 10-column matrix is rank-deficient by one in every arm due to C6/C9. After
removing that known duplicate, Parent and Exact retain rank nine; Map remains
rank eight, demonstrating one representation-induced lost observable direction.

### 10.5 C1 and C2/C8 case studies

The deduplicated Parent/Exact weakest observable direction is dominated by C1
(`PN0399`) but remains an actual observable direction. Under Map, the
deduplicated weakest singular vector is overwhelmingly C1 (weight
`0.9998519`) and the smallest singular value falls to about `1.57e-12`. This
is the structural basis for referring to C1 as near-unobservable under Map.

The C2/C8 change is distinct. These are separate Parent locations and their
Parent sensitivity directions are not intrinsically almost identical; Map makes
them nearly collinear. The result is a concrete geometry change that an
estimator can translate into confusion, rather than an artefact of the C6/C9
duplicate definition.

### 10.6 Operating-state dependence and persistence

The full 337-state sweep showed that the main Map findings are **persistent
structural effects**, not reference-state curiosities.

- C1 (`PN0399`) is the dominant weakest-observable Map direction in **337/337
  states**. Its Map/Parent signature-norm ratio remains only about `0.0373` to
  `0.0422`.
- C2/C8 is the single largest Map ambiguity-change pair in **337/337 states**.
  Parent cosine ranges approximately `0.252` to `0.392`; Map cosine ranges
  approximately `0.989` to `0.995`.
- After removing the structural C6/C9 duplicate, Parent and Exact remain rank
  `9/9` and Map remains rank `8/9` in **every state**.

Different facets of distortion peak at different operating conditions:

| Diagnostic state | Controlled demand context | Map finding |
| --- | --- | --- |
| 114 | Peak demand, about `1.4505 L/s` | Worst overall matrix-relative error, `40.95`; this is also the hydraulic-worst state |
| 195 | Minimum demand, about `0.2575 L/s` | Worst minimum-column cosine, about `0.6213`, and worst ambiguity change, about `0.736` |
| 9 | Intermediate demand | Largest candidate-ranking inversion count, 95 |

Therefore the distortion is not monotonic in demand. High demand maximises one
form of scale/matrix error, while low or intermediate conditions can maximise
angular confusion or ranking disruption. The correct conclusion is that Map
damage remains material throughout the controlled operating range, with
different diagnostics responding differently to operating state.

### 10.7 Sensitivity conclusion

The sensitivity stage extended the hydraulic result from retained-node heads to
the local inverse-response geometry:

```text
Exact: raw finite-leak sensitivity, ambiguity, and rank preserved to numerical precision.
Map:   directions, magnitudes, ambiguity, and effective rank materially altered.
```

This justified the final test: hold Parent nonlinear truth fixed and check
whether actual localisation behaviour changes.

## 11. Phase-8 controlled localisation validation

### 11.1 Experimental design and gates

Phase 8 asks whether representation changes the actual inverse task, not merely
a matrix diagnostic. Every observation was generated by a nonlinear solve on
the canonical Parent. The identical observation vector and identical generated
noise vector were then supplied to Parent, Exact, and Map inverse models.

Fixed across arms were demand state, true Parent location, leak-magnitude
protocol, 12 sensors, candidate ordering, noise realisation, estimator
implementation, estimator settings, and scoring. Thus a difference can be
ascribed to inverse representation within the experiment, not to regenerated
truth or noise.

| Design element | Frozen specification |
| --- | --- |
| Controlled demand states | 336 |
| Unique true locations / raw candidate records | 9 / 10 |
| Leak magnitudes | 5%, 10%, and 20% of the state's total controlled consumption |
| Nonlinear Parent leak scenarios | 9,072 = 336 x 9 x 3 |
| Noise conditions | One no-noise observation, plus 30 independent `0.0001 m` Gaussian-noise replicates |
| Primary observations | 281,232 = 9,072 x 31 |
| Raw estimator rows | 4,218,480 = 3 arms x 5 estimators x 281,232 observations |
| Truth generator | Canonical Parent `HydraulicSolver` only |

The gates were deliberately staged before the full run:

| Gate | Purpose | Result |
| --- | --- | --- |
| A | Algebraic estimator sanity against an exact-linear reference | PASS |
| B | Nonlinear Parent truth, base state, no noise | PASS |
| C | Stratified states 195, 34, 46, 126, 114, no noise | PASS |
| Full audit | Parent/Exact stored scores, rankings, supports, ties, and metrics | PASS |

The pre-results protocol is retained as
`localisation_validation/PREREGISTRATION.json`. The full evidence package is
manifested by `localisation_validation/MANIFEST.json`.

### 11.2 Estimators, mathematical objectives, and frozen settings

No new estimator family was introduced, and none was independently retuned by
network. Coefficient-based estimators use raw physical sensitivity columns;
there was no column normalisation intended to hide Map magnitude distortion.

| Estimator | Objective/readout | Frozen setting and role |
| --- | --- | --- |
| Nearest Signature | Profile a non-negative amplitude for each whitened \(a_j\), then choose the largest direction/similarity score. | Scale-free signature matcher; no magnitude estimate. |
| Ridge | \(\min_x \lVert Ax-y\rVert_2^2+\alpha\lVert x\rVert_2^2\); score \(|x_j|\). | Relative alpha `1e-4`, based on `trace(A^T A)/n`; coefficients may be signed. |
| LASSO | \(\min_{x\geq0}\lVert Ax-y\rVert_2^2+\alpha\lVert x\rVert_1\). | Alpha `1e-6`; repaired non-negative active-set route. |
| NNLS/BVLS | \(\min_{x\geq0}\lVert Ax-y\rVert_2\). | BVLS on `[0, inf)`; no tunable hyperparameter. |
| Oracle matched filter | \(\arg\min_j\lVert y-q a_j\rVert_2^2\) with true magnitude \(q\). | Non-deployable known-magnitude reference; not an upper bound. |

The implementation sources are retained in
`scripts/research_pipeline/pilot_evaluation.py` and
`scripts/research_pipeline/point_set_estimation.py`; Phase 8 adapts them
through `scripts/network_design/localisation_validation.py`. NNLS always uses
the stated BVLS feasible set. LASSO's repaired route solves the same penalised
objective to active-set/KKT conditions rather than treating a numerical
iteration cap as a valid solution.

### 11.3 Point, ranked-set, support, and distance scoring

Primary Top-1 checks exact `parent_node_id` among the nine unique locations,
macro-averaged so each physical location has equal weight. The secondary raw
10-record metric is retained for compatibility. C6/C9 score aggregation follows
the rule in Section 7.2, which prevents arbitrary duplicate allocation from
turning into a false physical error.

The experiment also records Top-3 and Top-5 shortlist recall, support recall
and precision where a coefficient vector exists, true-location rank, candidate
metrics, state-level metrics, noise-level metrics, magnitude errors, and
canonical-Parent physical network distance. Shortlists use fixed \(k=3\) and
\(k=5\); support uses the established `1e-12` threshold. Reduced-network hop
count was never used as cross-arm localisation distance.

### 11.4 Primary noisy Top-1 result

The following is the primary `0.1 mm` noise condition, unique-Parent-location
Top-1, macro-averaged across nine physical locations:

| Estimator | Parent | Exact | Map | Map minus Parent |
| --- | ---: | ---: | ---: | ---: |
| NNLS/BVLS | 0.529273 | 0.529273 | 0.326811 | -0.202462 |
| Nearest Signature | 0.597935 | 0.597935 | 0.435755 | -0.162180 |
| Ridge | 0.302120 | 0.302120 | 0.361163 | +0.059042 |
| LASSO | 0.531305 | 0.531305 | 0.325511 | -0.205794 |
| Oracle matched filter | 0.666240 | 0.666240 | 0.132889 | -0.533352 |

Parent and Exact match exactly at the published pooled Top-1 values for all
five estimators. Map changes every estimator's behaviour, but not in a uniform
direction.

### 11.5 Exact localisation closeout beyond pooled Top-1

The Phase-9 closeout rechecked the detail cuts rather than relying on the table
above alone. Parent and Exact match for point localisation, Top-3 and Top-5
shortlists, support metrics, candidate-level and state-level summaries, noise
summaries, and Parent-network distance. Coefficient/magnitude summaries match
to physical numerical differences no larger than
`1.59996e-15 m3/s` and relative-error metric differences no larger than
`2.35056e-12`.

The only qualification is the expected secondary raw-record behaviour for
NNLS/BVLS and LASSO: they can distribute otherwise-identical mass differently
between C6 and C9. Unique-location ranking, aggregated coefficient mass,
support, and primary metrics match. The full equivalence audit records this as
duplicate-allocation non-identifiability, not a hidden Parent/Exact mismatch.

### 11.6 Published localisation detail at the noisy condition

The compact Phase-9 metric summary shows the breadth of the Exact match and
the nonuniform Map outcome. Values below are noisy macro summaries.

| Estimator | Arm | Top-1 | Top-3 | Top-5 | Median-of-candidate median distance (m) |
| --- | --- | ---: | ---: | ---: | ---: |
| NNLS/BVLS | Parent / Exact | 0.529 | 0.665 | 0.770 | 111.34 |
|  | Map | 0.327 | 0.557 | 0.703 | 254.83 |
| Nearest Signature | Parent / Exact | 0.598 | 0.829 | 0.911 | 0.00 |
|  | Map | 0.436 | 0.763 | 0.875 | 146.72 |
| Ridge | Parent / Exact | 0.302 | 0.570 | 0.787 | 963.91 |
|  | Map | 0.361 | 0.573 | 0.701 | 254.83 |
| LASSO | Parent / Exact | 0.531 | 0.662 | 0.767 | 0.00 |
|  | Map | 0.326 | 0.555 | 0.701 | 254.83 |
| Oracle MF | Parent / Exact | 0.666 | 0.944 | 0.981 | 0.00 |
|  | Map | 0.133 | 0.333 | 0.556 | 1,563.74 |

The table is a descriptive metric summary, not a license to select Map based
on any isolated favourable cell. Parent distance and Top-k also change in
estimator-specific ways, so one aggregate scalar cannot establish superior
representation fidelity.

## 12. Hypotheses, Map effects, and Ridge post-analysis

### 12.1 Pre-registered Phase-8 hypotheses

| Hypothesis | Result | Evidence-based interpretation |
| --- | --- | --- |
| H1: Parent and Exact localisation equivalence | Supported | All gates and full equivalence checks passed for all five estimators and detailed primary metrics. |
| H2: Nearest Signature is substantially protected from Map distortion | Not supported | Its noisy Top-1 fell by 0.162; preserving direction better than magnitude was not enough. |
| H3: Magnitude-sensitive estimators uniformly suffer more | Not supported | NNLS, LASSO, and Oracle degraded, but Ridge's pooled noisy Top-1 rose. |
| H4: C1 is especially problematic in Map | Supported | Map C1 Top-1 was 0.118 across the all-estimator diagnostic versus 0.341 for other locations; in Ridge it was effectively zero. |
| H5: Map C2/C8 ambiguity produces localisation confusion | Supported | All-estimator cross-confusion increased from 0.000112 to 0.007394. |
| H6: Map distortion persists across states | Supported | Map was below Parent in 1,427 of 1,680 state-estimator rows. |

The conclusions are about this controlled experiment. H2 and H3 being not
supported does not imply that signatures or magnitude never matter; it means
the stated simple protection/degradation patterns were not supported by this
evidence.

### 12.2 Estimator-dependent Map interpretation

Four of five estimators lose pooled noisy Top-1 with Map: NNLS/BVLS by 0.202,
Nearest Signature by 0.162, LASSO by 0.206, and Oracle matched filter by 0.533.
Ridge increases by 0.059. The appropriate conclusion is not "Map is uniformly
worse for every method" but rather:

> Map reduction materially changes the inverse geometry and produces
> estimator-dependent behaviour under the same Parent-generated observations.

The hydraulic, sensitivity, rank, and four-estimator results prevent a stronger
claim that Map is a better representation because one pooled Ridge metric rises.
Nor does the favourable Ridge Top-1 reverse the loss of one effective direction
or the measured C1/C2-C8 structural problems.

### 12.3 Ridge post-analysis: what improved and worsened

Phase 9 analysed existing Phase-8 output tables only; it did not rerun an
estimator. Ridge noisy Top-1 rose from `0.302120` (Parent) to `0.361163` (Map),
a `+0.059042` difference. The effect was concentrated, not broad:

| True unique location | Parent Top-1 | Map Top-1 | Map minus Parent |
| --- | ---: | ---: | ---: |
| C2 / PN0048 | 0.405 | 0.957 | +0.552 |
| C8 / PN0019 | 0.436 | 0.895 | +0.459 |
| C6;C9 / PN0466 | 0.306 | 0.620 | +0.314 |
| C7 / PN0344 | 0.230 | 0.406 | +0.176 |
| C1 / PN0399 | 0.001 | 0.000 | -0.001 |
| C3 / PN0609 | 0.302 | 0.178 | -0.125 |
| C4 / PN0192 | 0.346 | 0.090 | -0.256 |
| C5 / PN0520 | 0.371 | 0.103 | -0.268 |
| C10 / PN0061 | 0.321 | 0.000 | -0.321 |

Four locations improved, five deteriorated, and none tied. The positive sum of
candidate deltas was driven particularly by C2, C8, and the C6/C9 location;
the gain is therefore not a uniform improvement at every physical location.
C1 remained poor: Ridge Parent Top-1 was only `0.000661` and Map Top-1 was
zero.

### 12.4 Ridge by state, noise, shortlist, distance, and magnitude

At the state level, Map had a positive Ridge Top-1 difference in 253 of 336
states and a negative difference in 83; the median state difference was
`+0.09815`. This does not establish one mechanism because the candidate effects
were strongly mixed. The noise comparison is particularly cautionary:

| Condition | Parent Ridge Top-1 | Map Ridge Top-1 | Difference |
| --- | ---: | ---: | ---: |
| No noise | 0.888889 | 0.444444 | -0.444444 |
| 0.1 mm noise | 0.302120 | 0.361163 | +0.059042 |

The apparent Map gain is not a general clean-data improvement. It appears in
the noisy aggregate, while clean Top-1 is materially worse.

Ridge Top-3 changes only from 0.569533 to 0.573060, but Top-5 declines from
0.786526 to 0.701176. The median of candidate-level median Parent-distance
errors changes from 963.91 m to 254.83 m and the candidate-level p90 summary
from 2,391.54 m to 2,080.71 m. These are pooled performance descriptions, not
evidence that Map has become hydrodynamically faithful.

Magnitude calibration does not improve with Map. Ridge's median relative
magnitude error rises from 0.769882 to 0.957359. Its median true-location
coefficient falls from `1.18723e-4 m3/s` to `2.67874e-6 m3/s`; total and
incorrect coefficient masses also shrink sharply. This is compatible with a
regularised estimator interacting with a distorted sensitivity scale, but it
does not isolate a unique causal mechanism.

Ridge C2/C8 cross-confusion rose from zero for Parent/Exact to `0.000562` for
Map. For all estimators together it rose from `0.000112` to `0.007394`. Thus,
the aggregate Ridge Top-1 increase neither removes the known artificial
ambiguity nor establishes a better physical representation.

**Safest supported interpretation:** Ridge's aggregate noisy Top-1 increases
under the misspecified Map matrix, but the available evidence does not
establish a single causal mechanism. Candidate-specific geometry, regularisation
bias, scale distortion, and pooling can all be relevant; none was selectively
retuned or experimentally isolated here.

### 12.5 Oracle interpretation

Oracle matched filtering receives the true leak magnitude. It is a diagnostic
reference, not a deployable method and not a guaranteed upper bound for every
other estimator. Its large Map decline (`-0.533352` noisy Top-1) is especially
useful because it shows that knowing magnitude cannot compensate for a severely
misspecified candidate signature matrix. It must not be described as a field
operational performance guarantee.

## 13. Runtime evidence and Phase-9 exact-sufficiency decision

### 13.1 What Phase 8 actually measured

Phase 8 measured canonical-Parent nonlinear truth generation: 9,072 scenarios
took `10,552.111195 s`, or `1.1631516 s` per scenario. It also measured every
inverse estimator/arm stage on 281,232 observations. Those inverse matrices
all have the same 12-by-10 shape, so inverse runtime is not evidence of
770-versus-179-node hydraulic speed-up.

| Phase-8 stage | Parent (s) | Exact (s) | Map (s) | Scope |
| --- | ---: | ---: | ---: | --- |
| Nonlinear truth generation | 10,552.111 | not run | not run | Parent truth only; 9,072 scenarios |
| NNLS/BVLS inverse | 40.211 | 40.138 | 38.981 | 281,232 observations per arm |
| Nearest Signature inverse | 0.083 | 0.077 | 0.077 | Same matrix dimensions |
| Ridge inverse | 0.064 | 0.062 | 0.062 | Same matrix dimensions |
| LASSO inverse | 123.214 | 123.088 | 116.963 | Same matrix dimensions |
| Oracle MF inverse | 0.244 | 0.247 | 0.247 | Same matrix dimensions |

The optional within-arm nonlinear truth diagnostic was intentionally deferred:
it would have required 18,144 additional non-primary leak solves before the
mandatory Parent-truth comparison had been completed. The Phase-8 package
therefore did not invent a network-forward runtime split it had not measured.

### 13.2 Supplemental matched forward benchmark

Phase 9 filled the specific runtime evidence gap with a small benchmark, not a
new scientific experiment. It reused the frozen loaders and inputs and did not
regenerate any scientific arm. The suite comprised base plus states 195
(minimum demand), 34 (median demand), and 114 (peak demand); one baseline plus
nine unique 10%-leak solves per state; thus 40 comparable solves per arm.

There was one unmeasured warm-up per arm, three repetitions timed with the
monotonic `time.perf_counter`, and deterministic arm-order rotation. The
reported medians are observed wall-clock ratios, not asymptotic-complexity
claims.

| Arm | Matched forward hydraulic 40-solve suite median | Parent/arm ratio on that suite |
| --- | ---: | ---: |
| Parent | 44.738550 s | 1.000x |
| Exact | 0.589039 s | 75.9518x |
| Map | 0.242039 s | 184.8399x |

The 75.95x Parent/Exact ratio on the matched forward hydraulic 40-solve suite
satisfies the predefined manageability criterion: Exact materially reduces
hydraulic runtime and leaves no identified remaining workflow computationally
blocked. A planning
projection based on median Exact leak-solve time estimates `54.2 s` for 337
states times 11 solves; it is explicitly a projection, not a measured full
sweep.

### 13.3 Phase-9 criteria and decision matrix

The Phase-9 criteria were written before the supplemental benchmark:
fidelity, runtime/manageability, added heuristic complexity, and research
value. The evidence leads to the decision rather than filling a table after a
preferred conclusion.

| Criterion | Evidence | Exact result | Implication |
| --- | --- | --- | --- |
| Hydraulic fidelity | 336 states | Maximum retained-node difference `2.60e-18 m`; PASS | Preserved to numerical precision |
| Sensitivity fidelity | 337 states | Maximum A-entry difference `1.085e-13`; PASS | Preserved to numerical precision |
| Localisation fidelity | Five estimators; point, set, magnitude, state, noise | Primary location-aware metrics match | No measured inverse-task information loss |
| Node reduction | 770 to 179 | 76.75% fewer nodes | Large exact simplification already achieved |
| Edge reduction | 869 to 259 | 70.20% fewer edges | Large exact simplification already achieved |
| Runtime reduction | Matched forward hydraulic 40-solve suite, Parent median 44.739 s | 75.95x observed Parent/Exact ratio | Meets pre-fixed runtime criterion |
| Remaining workflow cost | Measured suite and projection | 0.59 s selected suite; 54.2 s planning projection | Operationally manageable |
| Extra heuristic complexity | Methodological assessment | New approximation, objective, ordering/search, arm, validation and reporting burden | Not justified without a blocked workflow |
| Research value | Sparse-sensing localisation objective | Smallest possible network is not required | Phase 10 answers no necessary question |

### 13.4 Decision and what would change it

**Outcome A -- stop at exact reduction.** `exact_reduced` is the recommended
representation for downstream controlled work. Phase 10 is not scientifically
necessary because fidelity was already established; it is not computationally
necessary because 179 nodes is operationally manageable and substantially
faster.

Phase 10 would have required an approximate skeletonisation method, reduction
objective, thresholds, ordering/local-search policy, a new network arm, and a
new hydraulic-to-localisation validation burden. It could be justified only by
a future, concrete blocked workflow and a stated target size/runtime plus
maximum tolerable information loss. None existed here. No heuristic output was
generated.

## 14. Evidence packages, preservation policy, and reproducibility

### 14.1 Generated package chain

Each package has its own `MANIFEST.json`; the repository-level workstream
manifest links the frozen source and the following nine packages by dataset ID
and manifest hash. The package structure records derivation without duplicating
the large Phase-8 arrays in the closeout.

| Package | Dataset role | Key evidence |
| --- | --- | --- |
| `parent/` | Canonical source-derived graph | Source verification, IDs, component audit, raw-record reconciliation |
| `parent_experiment/` | Shared roles in Parent coordinates | Demands, anchors, sensors, candidates, crosswalks |
| `parent_hydraulic/` | Solver-facing Parent | 336-state Parent convergence and heads |
| `map_reduced/` | Controlled pragmatic baseline | Parent-path provenance and Map validation |
| `exact_reduced/` | Analytical reduction | Operations, provenance trees, retained-node crosswalk, flow checks |
| `hydraulic_comparison/` | Cross-arm forward evidence | Parent/Exact/Map head and flow comparison |
| `sensitivity_validation/` | Inverse-geometry evidence | \(A\) tensors, ambiguity, spectra, state metrics |
| `localisation_validation/` | Controlled nonlinear inverse evidence | Gates, observations, scores, metrics, diagnostics, figures |
| `phase9_decision/` | Sufficiency decision | Criteria, benchmark, closeout, Ridge analysis, size audit |

The top-level manifest lists the frozen snapshot and package identities. It
also records the final source snapshot hash and flags that all expected frozen
source assets are present. The closeout table is intentionally small and
report-ready; it is not another scientific result.

### 14.2 Large Phase-8 evidence package and Git policy

The localisation package contains 44 recursive files totalling 270,439,102
bytes (257.91 MiB). The four raw `.npy` arrays account for 249.82 MiB. Their
size is a reason to use existing repository Git LFS policy, not a reason to
discard audit material or to put binaries in ordinary Git history.

| Artefact | Size | Function | Recommended treatment |
| --- | ---: | --- | --- |
| `raw_estimator_scores.npy` | 160.92 MiB | Raw estimator scores/rankings | Existing Git LFS; needed for full audit |
| `raw_record_order.npy` | 40.23 MiB | Raw-record output ordering | Existing Git LFS; needed for full audit |
| `unique_location_order.npy` | 36.21 MiB | Unique-location output ordering | Existing Git LFS; needed for full audit |
| `noise_realizations.npy` | 12.46 MiB | Shared noise realisations | Existing Git LFS; needed for full audit |
| `state_level_metrics.csv` | 3.28 MiB | Machine-readable metric summary | Ordinary Git |
| `truth_observations.npz` | 1.33 MiB | Parent nonlinear observations | Retain; ordinary Git acceptable at current size |
| `truth_observations_checkpoint.npz` | 1.33 MiB | Restart/checkpoint aid | Frozen retained file; future equivalents local-only unless manifest requires them |
| `solver_diagnostics.csv` | 0.46 MiB | Convergence diagnostics | Ordinary Git |

Git LFS is already configured and the four `.npy` arrays are LFS-tracked. No
new LFS policy was introduced. Small provenance, summaries, CSVs, JSON, and
figures remain normal repository artefacts. Nothing was deleted in Phase 9.

### 14.3 Reproduction path

The supported interpreter series is CPython 3.12. Verification is normally
preferable to re-running frozen packages. The Phase-8 full build is expensive,
so it should not be launched merely to inspect recorded values. The current
reproduction guide is `docs/REPRODUCTION.md`; the essential Option-B sequence
is reproduced here for a future clean, authorised rebuild:

```bash
# Verify the immutable source before any build.
python -c "from scripts.network_design.source_snapshot import verify_snapshot; assert verify_snapshot()['all_files_match_expected']"

python scripts/network_design/build_parent_network.py --determinism-check
pytest tests/test_canonical_parent_network.py

python scripts/network_design/build_map_reduced_controlled.py --determinism-check
pytest tests/test_controlled_map_reduced_arm.py

python scripts/network_design/build_exact_reduced.py --determinism-check
pytest tests/test_exact_network_reduction.py

python scripts/network_design/build_sensitivity_validation.py --determinism-check
pytest tests/test_sensitivity_preservation.py
```

Phase 8 must preserve the stage order because the preregistration and gates
precede the full result:

```bash
python scripts/network_design/build_localisation_validation.py --stage preregister
pytest tests/test_localisation_validation.py
python scripts/network_design/build_localisation_validation.py --stage gates
python scripts/network_design/build_localisation_validation.py --stage full
python scripts/network_design/build_localisation_validation.py --stage finalize
python scripts/network_design/build_localisation_validation.py --stage determinism-check
```

Phase 9 runs compact analyses from frozen evidence and a small matched
benchmark. It does not regenerate the scientific arms:

```bash
python scripts/network_design/build_phase9_decision.py criteria
python scripts/network_design/build_phase9_decision.py benchmark --repetitions 3
python scripts/network_design/build_phase9_decision.py finalize
python scripts/network_design/build_phase9_decision.py determinism-check
python scripts/network_design/build_phase9_decision.py manifest
python scripts/network_design/build_phase9_decision.py workstream-closeout
pytest tests/test_phase9_decision.py
```

`data/network_design/titahi_bay_gloaming_hill/NETWORK_REDESIGN_MANIFEST.json`
and `NETWORK_REDESIGN_CLOSEOUT.csv` are the correct final entry points. The
Phase-9 `artifact.json` is portable report input; readable Markdown is in the
package README. HTML was not hand-written because the optional report packager
requires Node.js, which is not a declared project dependency.

### 14.4 Determinism and provenance checks

The Parent, Map, Exact, sensitivity, localisation, and Phase-9 packages include
determinism evidence. Exact regeneration checked identities, equivalent
resistances, operation log, provenance crosswalk, and inert-appendage report.
Sensitivity regeneration rechecked a stratified Parent subset and recomputed
the cheap arms in full. Phase 8 independently rechecked shared noise plus base
and selected truth states. Phase 9 verifies upstream manifests and checks that
its generated scientific files are stable.

These checks do not assert that the public GIS or synthetic demand is true in
the field. They assert that a stated frozen input and deterministic code path
produce the recorded controlled artefacts.

## 15. Software engineering, validation, and issues discovered

### 15.1 Implementations and tests

The workstream used the project's existing hydraulic and inverse machinery,
with explicit network-design build stages. Key implementation modules include:

| Area | Primary implementation/test paths |
| --- | --- |
| Frozen snapshot | `scripts/network_design/source_snapshot.py`, `scripts/network_design/build_parent_network.py`, `tests/test_canonical_parent_network.py` |
| Parent graph and Map arm | `scripts/network_design/parent_graph.py`, `scripts/network_design/build_map_reduced_controlled.py`, `tests/test_controlled_map_reduced_arm.py` |
| Parent hydraulics and exact reduction | `scripts/network_design/parent_hydraulics.py`, `scripts/network_design/exact_reduction.py`, `scripts/network_design/build_exact_reduced.py`, `tests/test_exact_network_reduction.py` |
| Sensitivity validation | `scripts/network_design/sensitivity_validation.py`, `scripts/network_design/build_sensitivity_validation.py`, `tests/test_sensitivity_preservation.py` |
| Localisation validation | `scripts/network_design/localisation_validation.py`, `scripts/network_design/build_localisation_validation.py`, `tests/test_localisation_validation.py` |
| Phase-9 closeout | `scripts/network_design/phase9_decision.py`, `scripts/network_design/build_phase9_decision.py`, `tests/test_phase9_decision.py` |

The retained Phase-8/Exact/Sensitivity focused tests passed. Phase-9 targeted
tests passed after using a repository-local pytest temporary base directory.
Targeted Ruff and compilation checks passed for the Phase-9 code. The broader
repository has pre-existing Ruff and evidence-path failures; they are not
attributed to this workstream and were neither repaired nor concealed.

### 15.2 Important issues and their resolutions

| Issue | Why it mattered | Resolution/boundary |
| --- | --- | --- |
| Branch initially based on `main` | Could omit current localisation methods | Reset to `s2-research` before work; recorded in reflog |
| Historical raw GIS absent from focused branch | Prevented an auditable controlled Parent | Restored only a checksum-verified historical raw snapshot; no live fetch |
| Snapshot not byte-exact historical n45/s12 ancestor | Would confound direct historical-versus-new comparisons | Keep historical baseline and controlled arms separate |
| Snapped self-loop source records | Could create fake sub-metre hydraulic elements | Exclude from topology under CR-1, retain full provenance |
| Original GIS parallel records | Replacing their semantics mid-study would move the Parent | Preserve representative-only Parent semantics and all source records |
| Parent zero-start solve | The nonlinear root solver did not converge from all-zero heads | Deterministic pre-solve supplies initials only; equations unchanged |
| C6/C9 duplicate candidate location | Raw record ranking/allocation can appear different without physical change | Primary Parent-location-aware scoring; retain raw metrics secondarily |
| Install-year parser limitation | Source-field presence differed from parsed realness | Report 373/496 as coverage; do not mutate the Parent generator mid-study |
| Old approximate sensitivity maximum | Could lead to conflicting citations | Use final generated `1.084687895058778e-13` as authority |
| Ridge pooled improvement | Could be overread as a Map win | Candidate/noise/Top-k/distance/calibration post-analysis and conservative wording |

### 15.3 What validation establishes and does not establish

The validation chain is deliberately cumulative:

```text
frozen source
  -> Parent graph / provenance
  -> controlled shared roles
  -> exact hydraulic equivalence
  -> exact sensitivity and observability equivalence
  -> exact nonlinear localisation equivalence
  -> runtime/manageability decision
```

Each arrow has manifest-backed evidence. The chain establishes no measurable
information loss for the defined experiment; it does not generalise automatic
exactness to arbitrary network physics, arbitrary demands, multiple sources,
or future live GIS snapshots.

### 15.4 Final closeout validation baseline

The final Phase-9 closeout environment and regression baseline should be kept
with the scientific record so future changes can distinguish historical
repository failures from regressions introduced by this workstream.

| Check | Final closeout status |
| --- | --- |
| Python | 3.12.10 |
| pytest | 8.0.2 |
| Ruff | 0.15.20 |
| New Phase-9 tests | 20 passed |
| Combined Phase-8 / Exact / Sensitivity / Map / Phase-9 regression | 189 passed |
| Full pytest excluding the known unrelated collection error | 707 passed, 7 pre-existing evidence-path failures, 0 skipped |
| Targeted Ruff on workstream changes | PASS |
| Python compilation checks | PASS |
| Determinism checks | PASS |
| Package manifest verification | PASS |
| `git diff --check` | PASS |
| Upstream scientific package mutation | None detected; all eight checked upstream packages remained manifest-identical |
| Phase-10 / heuristic output | None generated |

Repository-wide Ruff still contains historical violations outside the new
workstream files, and the broader suite retains unrelated evidence-path and
collection issues. They are recorded separately rather than silently repaired
during a network-design experiment.

The three test-count rows above were re-run and corrected on 2026-09-07
against `s2-research-final` HEAD (`cbe9635`), using the exact commands in
§14.3 with an explicit `--basetemp` (the default `%TEMP%\pytest-of-User` on
this machine accumulates unreadable sibling entries from prior sessions and
otherwise reports spurious `PermissionError`s — see §15.1 note below and
`docs/REPRODUCTION.md`). The originally recorded "17 passed" / "169 passed"
did not reproduce (live rerun of the unchanged §14.3 test files gives 20 and
189); those two rows were corrected, not just refreshed. The full-suite row
was also refreshed rather than corrected: the six Phase-8/9 test files
themselves are unchanged since this workstream's own commits, but the branch
has since merged in the point-estimation-model-validation workstream (five
additional test files, 162 passing tests) and other evidence, so the original
570/21/11 snapshot predates that merge and is expected to differ from a
current run, not wrong at the time it was written. The 7 remaining failures
are unchanged in kind from the originally reported 21 (frozen-source-hash and
evidence-path checks pre-dating this workstream); none are new.

## 16. Limitations and conclusions that are not supported

### 16.1 Scope limitations

| Limitation | Consequence for interpretation |
| --- | --- |
| Public GIS source | The Parent is an auditable controlled representation, not a field-verified operational network or true DMA. |
| Frozen source snapshot | Parent IDs and conclusions are stable only for `map_backed_titahi_bay_20260613`, not arbitrary future live GIS fetches. |
| One fixed-head source | The source/manifold decision is valid only for this defined single-source model. |
| Gloaming Hill source gap | No missing connection was fabricated; the upstream reservoir manifold is outside the fixed-head model. |
| Original parallel records | Representative-only Parent semantics were frozen for comparability; a parallel-aware Parent is separate future work. |
| Install-year parser | The negative-epoch limitation remains visible; repair requires a new Parent revision, not a silent data change. |
| Synthetic experimental demand | Zeros are experimental allocation choices, not claims about physical customer load. |
| Fixed sensors and candidates | The sensor layout is not claimed globally optimal; candidate locations are not an exhaustive leak universe. |
| C6/C9 degeneracy | The node-leak formulation cannot distinguish their raw records at `PN0466`. |
| Finite-difference sensitivity | \(A\) is epsilon- and operating-state-dependent; it is a secant, not a universal derivative. |
| Steady-state hydraulic scope | Pumps, tanks, controls, pressure-dependent demand/leaks, transients, elevation input, and multiple-source operation are outside the experiment. |
| Exact-reduction scope | Exactness is for passive Hazen-Williams operations allowed here; it is not universal equivalence for all nonlinear elements. |
| Remaining junctions | Degree-3-plus nodes remain because star-mesh would be approximate for \(n=1.852\). |
| Map comparator | Map is a deliberate pragmatic baseline, not an invalid network or an Exact continuum point. |

### 16.2 What should not be concluded

The completed evidence does **not** support any of the following statements:

| Overclaim | Why it is not supported |
| --- | --- |
| "The historical n45/s12 results are invalid." | They are historical evidence for their own declared dataset; they are not a controlled child of the Parent. |
| "The Parent is the true Titahi Bay network." | It is a frozen public-GIS controlled reference, not a field-calibrated digital twin. |
| "Map reduction always makes every estimator worse." | Ridge pooled noisy Top-1 rose, although several other metrics and estimators worsened. |
| "Ridge proves Map is the better network." | The gain is candidate/noise-dependent and occurs alongside hydraulic, sensitivity, rank, Top-5, and calibration failures. |
| "Oracle MF is an upper bound." | It has known true magnitude but is a diagnostic reference, not a general method upper bound. |
| "179 nodes is universally minimal." | It is the stopping point for permitted exact operations in this experiment. |
| "Exact reduction works for every nonlinear component." | The proof is limited to the stated passive Hazen-Williams operations and protected-role rules. |
| "C6 and C9 are physically distinguishable." | Both inject at the same modelled Parent node and therefore have identical columns. |
| "The demand field represents actual customer demand." | It is a controlled synthetic demand allocation. |
| "The sensor set is globally optimal." | Sensors were frozen for the comparison; no optimisation was carried out here. |
| "Phase 10 happened or is merely postponed." | It was not implemented and is not required unless a future concrete workflow changes the decision evidence. |

### 16.3 Non-blocking future revisions if the scientific scope changes

Several issues discovered during the work are legitimate future research
questions, but none is required to support the current conclusion. They should
be treated as **new controlled revisions**, not silent fixes to `parent_v1`:

- a `parent_v2` that correctly parses recoverable pre-1970 ArcGIS epoch dates
  and deliberately re-freezes all downstream imputation;
- a parallel-aware Parent in which original GIS parallel assets are activated
  hydraulically as a group rather than represented by the frozen historical
  representative-only rule;
- sensor placement optimised specifically on the Parent/Exact network rather
  than inherited from the controlled 45-node design;
- richer demand calibration or measured customer-demand geography;
- multiple-source, pressure-dependent-demand, pump/control, transient, or
  extended-period models;
- pipe-interior or continuous leak-location candidates instead of the current
  discrete node-candidate formulation.

Any such revision changes the scientific model and would require a new Parent
identity, regenerated controlled arms where applicable, and renewed validation.
It should not be presented as maintenance of the existing exactness proof.

## 17. Scientific contributions and final conclusion

### 17.1 Main contributions

The completed programme contributes the following, within its stated boundary:

1. An immutable, checksum-verified public-GIS source snapshot and auditable
   770-node canonical Parent with deterministic identity and record-level
   provenance.
2. A controlled comparison architecture that distinguishes historical n45/s12
   continuity evidence from Parent-derived Map and Exact arms.
3. A conservative exact-reduction implementation with explicit series,
   reduction-created parallel, zero-flow pruning, inert-appendage, and
   provenance rules.
4. A full forward-to-inverse validation chain: hydraulics, finite-leak
   sensitivities, ambiguity, deduplicated rank, nonlinear Parent-truth
   localisation, and runtime manageability.
5. Direct evidence that a pragmatic map/topology reduction can alter inverse
   localisation in estimator-dependent ways even when it remains a small,
   convergent, visually traceable graph.
6. A defensible stopping decision that avoids introducing approximation and a
   new validation programme without a demonstrated scientific or computational
   need.

### 17.2 Final comparison of network roles

| Representation | Correct final role | Supported statement |
| --- | --- | --- |
| Historical n45/s12 | Historical project baseline | Retained for earlier estimator and sensor-placement continuity; not a Parent child. |
| Canonical Parent | Canonical controlled hydraulic reference network | Frozen 770/869 source-derived truth generator for the controlled experiment. |
| Controlled Map Reduced | Original pragmatic geography/topology-driven reduction baseline | Retained to quantify consequences of non-equivalence-preserving reduction. |
| Exact Reduced | Analytically exact Parent reduction for the defined steady-state controlled experiment | Recommended downstream representation after fidelity and runtime closeout. |

### 17.3 Final evidence-to-decision summary

| Question | Key quantitative evidence | Conclusion |
| --- | --- | --- |
| How much exact simplification was possible? | `770 -> 179` nodes and `869 -> 259` edges | Large exact reduction was possible before any heuristic step |
| Did Exact change retained hydraulics? | Max difference `2.60e-18 m` across 336 states | No measurable change beyond floating-point precision |
| Did Exact change sensitivity geometry? | Max A-entry difference `1.085e-13`; min cosine essentially 1; rank 9/9 | No measurable information loss |
| Did Exact change localisation? | Parent/Exact primary metrics identical across five estimators; detailed equivalence audit passed | No measured inverse-task loss |
| Did Map preserve Parent hydraulics? | Max anchor error `0.3819 m` versus Parent head span `0.00624 m` | No |
| Did Map preserve leak observability? | Deduplicated rank `8/9`; persistent C1 weakness and C2/C8 collinearity | No |
| Did Map changes affect estimators? | Four estimators lose pooled noisy Top-1; Ridge changes differently | Yes, in an estimator-dependent way |
| Is Exact fast enough to be useful? | Matched forward hydraulic 40-solve suite, Parent median 44.739 s; Parent/Exact ratio `75.95x` | Yes |
| Is further approximate reduction necessary? | No fidelity deficit and no blocked workflow | No: Phase 10 intentionally omitted |

### 17.4 Concise conclusion

A 770-node canonical Parent was established from a frozen, auditable GIS
snapshot without pretending that it was a field-calibrated real network.
Analytically justified reduction produced a 179-node Exact model with 76.75%
fewer nodes and 70.20% fewer edges. Across the stated demand, sensor,
candidate, and steady-state assumptions, Exact preserved retained-node heads to
`2.60e-18 m`, finite-leak sensitivities to numerical precision, candidate
ambiguity and rank, and nonlinear Parent-truth localisation across five
established estimators.

The original 45-node pragmatic Map baseline did not preserve those quantities:
it materially distorted heads and sensitivities, lost one deduplicated
observable direction, made C1 near-unobservable, created C2/C8 ambiguity, and
changed estimator behaviour. Its isolated aggregate Ridge noisy Top-1 increase
does not overturn that conclusion.

Because Exact also achieved a measured 75.95x Parent/Exact runtime ratio on
the matched forward hydraulic 40-solve suite and left no concrete workflow
blocked, Phase 10 heuristic skeletonisation was
not required. The workstream closes with a complete, auditable chain from
frozen source through controlled inverse-task evidence and a proportionate
decision to stop at exact reduction.

## 18. Source index for this record

This record was grounded primarily in the following current repository
artefacts:

- `data/network_design/README.md`
- `data/network_design/titahi_bay_gloaming_hill/NETWORK_REDESIGN_MANIFEST.json`
- `data/network_design/titahi_bay_gloaming_hill/NETWORK_REDESIGN_CLOSEOUT.csv`
- `data/network_design/titahi_bay_gloaming_hill/parent/source_snapshot.json`
- `data/network_design/titahi_bay_gloaming_hill/parent/metadata.json`
- `data/network_design/titahi_bay_gloaming_hill/parent/component_audit_summary.json`
- `data/network_design/titahi_bay_gloaming_hill/parent/network_statistics.json`
- `data/network_design/titahi_bay_gloaming_hill/parent_experiment/parent_experiment_definition.json`
- `data/network_design/titahi_bay_gloaming_hill/exact_reduced/reduction_statistics.json`
- `data/network_design/titahi_bay_gloaming_hill/exact_reduced/hydraulic_exactness_validation.json`
- `data/network_design/titahi_bay_gloaming_hill/hydraulic_comparison/hydraulic_comparison_summary.json`
- `data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/validation_summary.json`
- `data/network_design/titahi_bay_gloaming_hill/localisation_validation/README.md`
- `data/network_design/titahi_bay_gloaming_hill/localisation_validation/validation_summary.json`
- `data/network_design/titahi_bay_gloaming_hill/localisation_validation/runtime_summary.csv`
- `data/network_design/titahi_bay_gloaming_hill/phase9_decision/decision_summary.json`
- `data/network_design/titahi_bay_gloaming_hill/phase9_decision/exact_parent_closeout.csv`
- `data/network_design/titahi_bay_gloaming_hill/phase9_decision/localisation_metric_summary.csv`
- `data/network_design/titahi_bay_gloaming_hill/phase9_decision/ridge_post_analysis.csv`
- `data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/PROVENANCE.md`
- `docs/network_redesign_option_b_design_note.md`
- `docs/RESEARCH_LOG.md`, `docs/REPRODUCTION.md`, `docs/PROJECT_GUIDE.md`, and
  `docs/COMPLETE_DOCUMENTATION.md`
- The implementation and contract-test paths listed in Section 15.1.

The source index is for auditability. It is not a replacement for the package
manifests, which remain the hash-bearing evidence authorities.
