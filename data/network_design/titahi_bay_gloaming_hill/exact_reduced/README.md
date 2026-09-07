# exact_reduced - titahi_bay_gloaming_hill_exact_reduced_v1

The **analytically exact** hydraulic reduction of `../parent/`, evaluated under
the controlled roles in `../parent_experiment/`.

Every operation applied here leaves the steady-state solution at every retained
node mathematically unchanged. There is no skeletonisation, no representative
diameter, no averaged roughness and no engineering tolerance anywhere in this
package. Built by `scripts/network_design/build_exact_reduced.py`.

## Result

| | parent | exact_reduced |
| --- | --- | --- |
| nodes | 770 | 179 |
| hydraulic edges | 869 | 259 |

Node reduction 76.7532%, edge reduction
70.1956%, from
610 exact operations
(230 dead-end prunes,
361 series contractions,
19 reduction-created parallel combinations,
0 inert-loop removals).

Max comparison-anchor head difference against the parent across all
336 controlled demand states:
**2.602e-18 m**, against a strict
numerical acceptance threshold of 1.386e-15 m.

## Operations, and why each is exact

`prune_dead_end`
: an unprotected degree-1 junction with zero experimental consumption demand
  carries zero flow in its only incident edge by continuity.

`contract_series`
: an unprotected, zero-demand degree-2 junction carries the same flow in both
  incident edges, so the head losses add: `r_eq = r1 + r2`.

`merge_parallel`
: edges sharing a retained endpoint pair see a common head difference, so
  `r_eq = (sum_j r_j**(-1/n))**(-n)` with `n = 1.852`.

`remove_inert_self_loop`
: a closed branch returning to its own endpoint has zero endpoint head
  difference; with only passive resistances and no interior demand its unique
  steady-state flow is zero.

Applied to a fixed point under a deterministic ordering. Every operation is
logged with its validity reason in `exact_reduction_operations.json`.

## Why the reduction stops where it does

Of the 179 retained nodes, 45 are protected and
134 are unprotected junctions of degree 3 or more. That is the
complete reason the reduction cannot go further: eliminating a degree-3+
junction needs a star-mesh (Y-delta) transform, and **star-mesh is not exact for a
nonlinear head-loss law**. It is exact only when head loss is linear in flow; at
`n = 1.852` the transformed branch resistances depend on the flow split, so a
single flow-independent `r_eq` does not exist. Anything that removed those nodes
would be an approximation, which is out of scope for this package.

No unprotected node is retained for any other reason - see
`why_remaining_unprotected_nodes_could_not_be_removed` in
`reduction_statistics.json`.

## Two distinct parallel concepts, kept separate

**Reduction-created parallelism** is handled exactly by `merge_parallel` above.
The solver-facing canonical parent is a simple graph, so any repeated endpoint
pair is provably created by this framework.

**Original GIS parallel record bundles** are a different thing. The canonical
parent's representative-only semantics are LOCKED: one solver-facing
representative per original endpoint pair. Exact reduction never activates the
non-representative records, which stay preserved in
`../parent/parent_pipe_source_records.csv`.

## Authoritative hydraulic property

`equivalent_hazen_williams_r_si` is the authoritative solver input and the
network JSON opts in with `solver_resistance_mode =
"explicit_equivalent_hazen_williams_r_si"`. On a multi-pipe edge, `diameter`
and `roughness` are **synthetic solver-equivalent** values derived from `r_eq`
purely for schema compatibility; `diameter_attribute_class` labels them and
they must never be read as physical provenance. `length` on such an edge is the
aggregated sum of contributing parent pipe lengths, kept for provenance and
plotting. Single-parent-pipe edges keep their real diameter, roughness and
length.

## Candidate identities

`leak_candidate_records.csv` keeps all **10 candidate records** on **9 distinct
candidate nodes**. `PN0466` carries both `C6` and `C9`; the IDs are not
collapsed. Candidate nodes are protected, so no exact contraction can remove
`PN0466` or any other candidate location. The localisation-scoring implications
of two records sharing one node are deliberately left to a later phase.

## Files

| file | what it is |
| --- | --- |
| `exact_reduced_network.json` | solver-facing network, opts into explicit `r_eq` |
| `exact_reduced_nodes.csv` | retained nodes with full experimental roles |
| `exact_reduced_pipes.csv` | reduced edges, `r_eq` and complete provenance |
| `exact_reduced_edge_provenance.json` | lossless provenance tree per edge |
| `exact_reduction_operations.json` | ordered operation log with validity reasons |
| `exact_reduction_eligibility.csv` | every parent node: initial eligibility and final status |
| `exact_reduced_node_parent_crosswalk.csv` | retained node -> parent identity |
| `removed_parent_pipes.csv` | every parent pipe removed, and by which operation |
| `inert_appendage_report.json` | zero-flow appendages, dead-end trees vs self-returning loops |
| `reduction_statistics.json` | section-16 statistics |
| `hydraulic_exactness_validation.json` | the acceptance evidence |
| `exact_reduced_state_convergence.csv` | per-state solver evidence |
| `exact_reduced_anchor_heads.csv` | anchor heads per state |
| `sensor_nodes.csv`, `leak_candidate_records.csv` | preserved experimental identities |

Not implemented here, deliberately: sensitivity matrices, signature/cosine
comparisons, ambiguity matrices, singular-value analysis, Nearest Signature,
Ridge, LASSO, NNLS, Oracle MF, heuristic skeletonisation, sensor optimisation,
new demands and new leak candidates.
