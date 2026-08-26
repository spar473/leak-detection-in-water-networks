> ## INCOMPLETE BUILD - DO NOT CITE THESE NUMBERS
>
> The artefacts in this directory came from a **3-state debug run**
> (`--states 3`), not the full sweep. `validation_summary.json` records
> `states.evaluated = 4` and `deterministic_regeneration.requested = false`.
>
> They exist only because the pipeline was being verified end to end. Every
> metric here is computed over 4 states instead of 337, so no state-wise
> distribution, worst-state result or state-114 comparison in this build is
> meaningful.
>
> To produce the real package, run:
>
> ```bash
> python scripts/network_design/build_sensitivity_validation.py --determinism-check
> ```
>
> It takes roughly 75-90 minutes, dominated by the 337-state parent sweep
> (11 hydraulic solves per state on a 770-node network). The run overwrites
> everything here, including this banner.

# sensitivity_validation - titahi_bay_gloaming_hill_sensitivity_validation_v1

What the three network representations do to the leak-localisation sensitivity
matrix `A`. Built by `scripts/network_design/build_sensitivity_validation.py`.

**No inverse estimator is run here.** No Nearest Signature, Ridge, LASSO, NNLS,
Oracle MF, top-k localisation, graph-distance scoring, heuristic
skeletonisation or sensor optimisation.

## The sensitivity definition, reused not redefined

    A[i, j] = ( h_i(leak eps at candidate j) - h_i(no leak) ) / eps

from `core.sensitivity.SensitivityAnalyzer`, with the project's forward
difference and **eps = 1e-05 m3/s** - the value recorded in
`data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks/metadata.json`.

That epsilon is not a free choice. It reproduces the checked-in reference
matrix to 1.2e-6 relative, while eps = 1e-4 and eps = 1e-6 disagree with it by
56% and 6.3%. **`A` is materially epsilon-dependent**, so the identical epsilon
is used for every arm and the matrix must be read as a finite-difference secant,
not a true derivative.

Preserved verbatim: leak perturbation convention (a leak is an added positive
demand at a node), head convention (source head fixed at 0), sensor ordering
(S1..S12), candidate ordering (C1..C10), no normalisation, sign (positive:
a leak raises head under this reference convention), units m/(m3/s).

## Matrices

| | rows | columns |
| --- | --- | --- |
| `A_parent` | 12 sensors | 10 candidate records |
| `A_exact_reduced` | 12 sensors | 10 candidate records |
| `A_map_reduced` | 12 sensors | 10 candidate records |

Rows and columns carry identical semantics in all three; `sensor_rows.csv` and
`candidate_columns.csv` carry the `sensor_id -> parent_node_id` and
`candidate_id -> parent_node_id` maps. The `.npy` tensors are
`(states, sensors, candidates)` with states ordered as `state_index.csv`.

## States evaluated

**4 states**: the reference state plus all
3 controlled demand states.

The reference state is the **parent_experiment base demand profile**. That is
what the existing localisation pipeline uses, because it calls
`compute_A(network.demands, ...)` and the controlled arm's
`network.json:metadata.demands` is exactly that profile (reproduced to 1.1e-19).
Evaluating all controlled states on top of it makes state dependence a measured
result rather than an assumption, and automatically covers the low, median and
high demand states and the previously identified hydraulic worst case, state
114 - which is the **peak-demand hour** (1.4505 L/s,
rank 336 of 3).

## C6 / C9

candidate-definition degeneracy, NOT network-reduction error: two candidate RECORDS occupy one parent node, and the current formulation injects the leak at a node, so their columns cannot differ in any network. This is a property of the experimental candidate definition and is identical in parent, exact_reduced and map_reduced.

Both records sit on `PN0466`. Their columns are **bitwise identical in every
state in all three arms**, so the matrix is rank-deficient by exactly one
everywhere. The columns are **not** collapsed: the matrix keeps 10 candidate
records, matching the experimental definition. Spectral diagnostics are reported
for both the 10-column matrix and the 9-column deduplicated matrix so this
structural degeneracy is never mistaken for reduction-induced rank loss.

## Verdicts

**exact_reduced preserves sensitivity to numerical precision.** Worst candidate
cosine 1.000000000000000, max matrix
relative error 3.263e-15, max entry difference
4.352e-14 m/(m3/s) against a
precision threshold of 1.386e-10.

**map_reduced materially distorts sensitivity.** Worst candidate cosine
0.6302
(C2), median
norm ratio 30.2352, matrix
relative error median 31.7732 and
max 37.5985.

This is measurement only. `map_reduced` is not changed because of it, and no
localisation conclusion is drawn here.

## Files

| file | what it is |
| --- | --- |
| `A_{arm}.npy` | sensitivity tensor, (states, sensors, candidates) |
| `A_{arm}_reference_state.csv` | readable reference-state matrix |
| `sensor_rows.csv`, `candidate_columns.csv` | row/column identity tables |
| `state_index.csv` | state label -> row of the tensors |
| `column_metrics_{cmp}_reference_state.csv` | per-candidate column preservation |
| `state_metrics_{cmp}.csv` | per-state preservation metrics |
| `ambiguity_{arm}.npy` / `.csv` | candidate cosine matrices |
| `ambiguity_change_{cmp}_reference_state.csv` | per-pair ambiguity change |
| `neighbour_ranking_{cmp}_reference_state.csv` | nearest-confusable structure |
| `singular_values.csv` | spectra, rank and condition per arm and variant |
| `validation_summary.json` | every headline metric |
| `figures/` | the five figures |
