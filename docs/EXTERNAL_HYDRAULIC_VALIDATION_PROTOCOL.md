# External Hydraulic Validation Protocol

**Protocol ID:** `external_hydraulic_validation_v1`  
**Status:** completed within the frozen zero-elevation equation-equivalence scope  
**Primary independent engine:** EPANET 2.2 through WNTR `EpanetSimulator`

## Scientific question

Under matched topology, demands, pipe parameters, boundary conditions, and
hydraulic assumptions, how closely do the current local solver and EPANET agree
on steady-state head changes and pipe flows?

The objective is quantified agreement or disagreement. The protocol must not
alter either engine after inspecting the canonical comparison merely to obtain
a passing result.

## Bounded sequence

1. Complete and isolate the Phase 0 baseline freeze.
2. Verify the equation and translation contract in this document.
3. Implement and inspect a hand-checkable two-junction micro-network.
4. Proceed to the canonical `n45_sensors12` no-leak baseline only if the
   micro-network gate passes.
5. Defer leak, sensitivity-matrix, and inverse-localisation comparisons until
   the canonical baseline gate passes.

## Equation-level audit

### Local pipe equation

The local implementation in `forward-model-refined/core/hydraulics.py` uses

```text
r_local = 10.67 C^-1.852 L d^-4.87
h_src - h_tgt = r_local sign(q_local) |q_local|^1.852
```

with length in metres, diameter converted from millimetres to metres, flow in
cubic metres per second, and dimensionless Hazen-Williams `C`.

EPANET/WNTR documents the metric Hazen-Williams form with coefficient `10.667`
and diameter exponent `4.871`. The forms are compatible but not numerically
identical. For one pipe,

```text
r_local / r_epanet = (10.67 / 10.667) d^0.001
```

This known coefficient/exponent difference must remain visible in the evidence.
It must not be silently removed after the comparison.

### Continuity and sign mapping

The stored incidence matrix has `+1` at an edge's source and `-1` at its target,
and the local solver enforces

```text
B q_local = d
```

for positive junction withdrawals. EPANET reports positive pipe flow from the
stored start node to the stored end node. Under the same stored orientation,
the equivalent quantities are therefore

```text
q_epanet = -q_local
```

The local solver also fixes its source variable to zero. Its reported `heads`
increase in the direction of physical head loss. Consequently, the compatible
EPANET total-head quantity is

```text
H_epanet_relative(i) = H_epanet(i) - H_epanet(source)
H_epanet_relative(i) = -h_local(i)
```

This is a semantic sign convention, not an arbitrary fitted offset. The raw
local `heads` and flows must never be compared directly to raw EPANET head and
flow columns.

### Source compensation

The local demand vector includes a negative source entry and moves any added
imbalance to the fixed source. EPANET must instead represent node `0` as a
reservoir with no junction demand. All non-source positive demands are exported
unchanged; reservoir supply is solved by EPANET. Source supply is then compared
against the negative local balanced source demand.

## Translation contract

| Item | Frozen pilot decision |
| --- | --- |
| Node IDs | `N0`, `N1`, ... preserve the integer local ID exactly. |
| Pipe IDs | Preserve `pipe_id` where present; otherwise use deterministic `P<index>`. |
| Edge orientation | Preserve JSON `source` to `target`; apply the declared flow-sign transform only during comparison. |
| Source | Local node `0` becomes one EPANET reservoir. |
| Source head | Set reservoir total head to `0 m` for the equivalence pilots. |
| Junction elevations | Set every junction elevation to `0 m` for the equivalence pilots. |
| Compared head | Source-referenced EPANET total head versus negated local `heads`; do not compare raw pressure. |
| Demand | Positive fixed withdrawal at non-source junctions. |
| Demand units | Use SI `m^3/s` internally; an exported INP file uses `LPS` with explicit conversion. |
| Source demand | Do not export the negative local source demand as a junction demand. |
| Pipe length | JSON `length`, metres. |
| Pipe diameter | JSON `diameter`, millimetres in INP and converted to metres by the engine. |
| Roughness | JSON `roughness` as dimensionless Hazen-Williams `C`. |
| Minor loss | Zero. |
| Pipe status | Open. |
| Head-loss model | Hazen-Williams. |
| Analysis | One steady-state demand-driven solve; duration zero. |
| Demand patterns | None; multiplier `1.0`. |
| Pumps, valves, tanks | Excluded from the equivalence pilots. |
| Leaks | Deferred; later represented first as additional fixed nodal demand, not an emitter. |

Zero elevations deliberately remove the difference between total head and
pressure head for the strict equivalence pilot. Real elevations and a defensible
reservoir water-surface head belong to a later modelling-extension study and
must not be mixed into this equation-equivalence result.

## Engines and independence

The primary external result must use WNTR's `EpanetSimulator` with EPANET 2.2,
which uses EPANET's Global Gradient Algorithm. WNTR's Python
`WNTRSimulator` may be retained later as a secondary diagnostic, but it is not
the primary independent engine because it uses a separate Newton-based
implementation of EPANET-style equations.

The selected external package is WNTR `1.5.0`, the current stable release at
the time this contract was written. The implementation must record both that
package version and the EPANET engine version before generating evidence. WNTR
is not part of the Phase 0 baseline and belongs in a separate Phase 1
environment declaration.

Authoritative references:

- [WNTR hydraulic simulation](https://usepa.github.io/WNTR/hydraulics.html)
- [WNTR hydraulic options](https://usepa.github.io/WNTR/apidoc/wntr.network.options.HydraulicOptions.html)
- [EPANET 2.2 manual](https://usepa.github.io/EPANET2.2/)

## Micro-network gate

The first exported case is:

```text
Reservoir N0 -- P0 -- Junction N1 -- P1 -- Junction N2
```

Frozen values:

- elevations and reservoir head: `0 m`;
- demands: `N1 = 0.001 m^3/s`, `N2 = 0.002 m^3/s`;
- each pipe: length `100 m`, diameter `100 mm`, roughness `C = 130`;
- no minor losses, patterns, controls, or leaks.

Expected orientation-aware flows are analytically fixed by continuity:

```text
q_epanet(P0) = +0.003 m^3/s
q_epanet(P1) = +0.002 m^3/s
q_local = -q_epanet
```

Each engine must first be compared against the closed-form head losses from its
own documented resistance formula. Cross-engine head differences must then be
compared with the difference predicted by the two frozen Hazen-Williams
coefficient/exponent choices.

### Micro-network pass criteria

- Exact node, pipe, endpoint, status, and parameter inventory.
- Absolute configured input-demand and source-supply error no greater than
  `1e-10 m^3/s`.
- Each engine's pipe-flow error versus the analytic value no greater than
  `1e-9 m^3/s`.
- Local head error versus the local closed form no greater than `1e-8 m`.
- EPANET head error versus its closed form no greater than `1e-5 m`.
- All results finite and both solvers report convergence.
- The sign transforms above explain every head and flow direction without a
  case-specific fitted sign or offset.

Failure stops the work before the canonical export. The discrepancy is recorded
as an exporter, unit, equation, boundary, or solver issue.

### Micro-attempt interpretation amendment

Attempt 1 exposed that WNTR's EPANET result table reports delivered demand with
small binary-output quantisation. The gate's demand-inventory criterion is
therefore computed from the configured WNTR junction base demands, which are
the quantities translated by the exporter. Delivered-demand disagreement is
retained as a diagnostic but does not replace the configured-input inventory
check. The frozen `1e-10 m^3/s` threshold is unchanged, and the failed first
attempt remains in `validation_summary.json`.

## Canonical baseline pilot

The second case is
`data/current/titahi_bay_gloaming_hill_n45_sensors12/network.json` with its
baseline non-source demands and no leaks.

### Inventory requirements

- 45 mapped nodes including one reservoir.
- 61 mapped pipes.
- Exact endpoint, length, diameter, roughness, and open-status agreement.
- Exact sensor and candidate metadata are preserved in the comparison metadata
  even though they do not affect the hydraulic solve.
- Sum of exported junction demands equals the magnitude of the local solver's
  balanced source demand within `1e-10 m^3/s`. The raw JSON source entry is not
  used as an EPANET junction demand.

### Comparison metrics

- source-referenced transformed-head MAE and maximum absolute error;
- head normalised MAE and normalised maximum error, using the maximum absolute
  EPANET source-referenced head as the scale;
- orientation-corrected pipe-flow MAE, maximum error, and normalised L1 error;
- flow-direction agreement for active pipes;
- source-supply difference;
- independently recomputed nodal continuity residuals;
- per-node and per-pipe discrepancy tables;
- head scatter plot, flow scatter plot, and network discrepancy map.

An active pipe has absolute EPANET flow greater than
`max(1e-8 m^3/s, 1e-4 * maximum_absolute_pipe_flow)` so that numerical sign
noise around zero is not treated as a direction failure.

### Canonical pass criteria

- Both engines report a finite converged state.
- Maximum independently recomputed continuity residual for each engine is no
  greater than `1e-8 m^3/s`.
- Absolute source-supply difference is no greater than `1e-8 m^3/s`.
- Transformed-head normalised MAE is no greater than `1%`; normalised maximum
  error is no greater than `2%`.
- Orientation-corrected flow normalised L1 error is no greater than `1%`.
- Flow-direction agreement is `100%` among active pipes.

The thresholds are frozen before any EPANET result is generated. A failed
threshold is reported as disagreement; it is not repaired by retuning the
threshold.

## Output boundary

All pilot outputs must be new and confined to:

```text
results/next_phase/external_hydraulic_validation_v1/
```

The bounded permanent inventory is:

1. `validation_config.yaml`;
2. `micro_network.inp`;
3. `micro_network_comparison.csv`;
4. `canonical_n45.inp`;
5. `canonical_node_comparison.csv`;
6. `canonical_pipe_comparison.csv`;
7. `validation_summary.json`;
8. `VALIDATION_READOUT.md`;
9. `figures/head_scatter.png`;
10. `figures/flow_scatter.png`;
11. `figures/network_discrepancy.png`.

Temporary engine files must be directed outside the repository or removed.
Nothing under `data/current/` or `results/current/` may be overwritten.

## Go/no-go decision

### Current decision: conditional go to micro-network implementation

The local variables, units, source treatment, required network attributes, and
EPANET mappings are identifiable. The equation audit found a deterministic sign
mapping and a small documented Hazen-Williams coefficient/exponent difference;
neither prevents a controlled micro-network comparison.

Implementation remains gated on:

1. creation or selection of a declared Python 3.12 environment;
2. installation of the pinned WNTR `1.5.0` package;
3. verification that `EpanetSimulator` runs EPANET 2.2 on the target platform
   without changing the frozen comparison rules.

If any of those prerequisites cannot be met, stop and record the limitation.
Do not proceed directly to the canonical, leak, sensitivity, or inverse stages.

## Phase 1D — Leak response and sensitivity validation

**Status:** preregistered after the successful micro and canonical baseline
gates; no leak result was inspected when these rules were fixed.

### Scientific question

Under the same zero-elevation, demand-driven equivalence contract, do the local
and EPANET engines produce the same incremental hydraulic response to a fixed
nodal leak, and therefore the same sensor sensitivity columns?

Leaks are additional constant junction withdrawals. Emitters and
pressure-dependent leak laws remain excluded because they would test a
different model.

### Representative selection

Use the unique nodes in the canonical `leak_candidates.csv`. Sort them by:

1. unweighted graph distance from source node 0;
2. ascending node ID.

Select the first, lower median with index `floor((n-1)/2)`, and last entries.
For the ten canonical candidates this freezes nodes:

- near: node 23, one hop from the source;
- middle: node 41, five hops from the source;
- far: node 4, sixteen hops from the source.

Each case adds `1e-5 m^3/s`, matching the existing sensitivity-matrix epsilon.
No representative is chosen from observed external-engine performance.

### Incremental response convention

For one leak at node `j`:

```text
local_head_response = local_leaked_raw_head - local_baseline_raw_head
epanet_head_response = epanet_baseline_relative_head - epanet_leaked_relative_head

local_flow_response = local_baseline_raw_flow - local_leaked_raw_flow
epanet_flow_response = epanet_leaked_flow - epanet_baseline_flow

A[:, j] = sensor_head_response / 1e-5
```

The source remains a reservoir and is not a sensitivity column. The external
matrix therefore contains 44 non-source columns and 12 canonical sensor rows.

### Representative gate

Every representative case must satisfy:

- both engines converge with finite states;
- configured leak-demand error and source-supply increment error no greater
  than `1e-10 m^3/s`;
- maximum continuity residual no greater than `1e-8 m^3/s` in either engine;
- head-response normalised MAE no greater than `1%` and normalised maximum
  error no greater than `2%`;
- flow-response normalised L1 error no greater than `1%`;
- sensor sensitivity-column normalised MAE no greater than `1%`, normalised
  maximum error no greater than `2%`, and cosine similarity at least `0.999`.

Response normalisation uses the maximum absolute EPANET response for head
metrics and the EPANET response L1 norm for flow metrics. A failed case closes
the full-matrix gate; thresholds are not changed after inspection.

### Phase 1D attempt-1 retrieval amendment

Representative attempt 1 used the standard `EpanetSimulator` binary result
table. Node 23's full hydraulic-response metrics passed, but its very small
sensor head changes were quantised in the binary table and the sensitivity
column missed the frozen normalised-MAE threshold by 0.0876 percentage points.
The rerun uses EPANET 2.2's toolkit getters, which return double-precision state
values from the same engine and INP model before binary report serialization.
The network, demands, epsilon, equations, representative nodes, metrics, and
thresholds are unchanged. Attempt 1 remains in the Phase 1D summary.

The direct toolkit also exposes EPANET warning code 6 for negative pressures
created by the deliberately zero-head/zero-elevation datum. Under the toolkit
contract, codes below 100 are warnings and codes 100 or above are errors. The
runner therefore records code 6 while treating the finite, balanced hydraulic
solution as converged. Attempt 2, which misclassified this warning as failure,
also remains in the summary.

### Full non-source matrix gate

Only after all three representative cases pass, compute all 44 non-source
columns using the same fixed perturbation. The full matrix must satisfy:

- all local and EPANET perturbed solves converge;
- relative Frobenius error no greater than `1%`;
- maximum absolute entry error divided by the maximum absolute EPANET entry no
  greater than `2%`;
- minimum per-column cosine similarity at least `0.999`;
- maximum per-column normalised MAE no greater than `1%`;
- relative L2 error between the 12 singular-value vectors no greater than
  `1%`;
- relative Frobenius error between the freshly recomputed local matrix and the
  saved canonical `sensitivity_A.npy`, excluding source column 0, no greater
  than `1e-8`.

The last check protects the provenance of the matrix used by the inverse
pipeline. If it fails, external agreement cannot repair the cache mismatch;
the discrepancy must be resolved separately.

### Phase 1D output boundary

Write only to:

```text
results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/
```

The bounded permanent inventory is:

1. `validation_config.yaml`;
2. `representative_cases.csv`;
3. `representative_sensor_columns.csv`;
4. `full_sensitivity_local.npy`;
5. `full_sensitivity_epanet.npy`;
6. `full_sensitivity_difference.npy`;
7. `full_column_metrics.csv`;
8. `singular_values.csv`;
9. `validation_summary.json`;
10. `VALIDATION_READOUT.md`;
11. `figures/representative_response_scatter.png`;
12. `figures/full_sensitivity_heatmaps.png`;
13. `figures/column_error_distribution.png`;
14. `figures/singular_values.png`.

Engine scratch files remain under `/tmp`. Nothing in the 11-file baseline
equivalence package, `data/current/`, or `results/current/` may be overwritten.

## Phase 1E — External-truth inverse localisation

**Status:** completed after preregistration; no rule or threshold changed after
result inspection.

### Cache-provenance resolution

Phase 1D established that every external-engine physics criterion passes, but
the historical `scenario_2leaks/sensitivity_A.npy` predates later local-solver
changes and misses the frozen cache-reproduction threshold. Phase 1E resolves
this without rewriting history:

- the historical matrix remains untouched and continues to define historical
  inverse results;
- `full_sensitivity_local.npy` from the versioned Phase 1D package is the local
  current-solver matrix for this external-validation experiment only;
- `full_sensitivity_epanet.npy` from the same package is the external matrix;
- both matrices are copied into the Phase 1E package with hashes and source
  paths so the experiment is self-contained;
- no Phase 1 result is retroactively attributed to the historical matrix.

Phase 1E may proceed only if the Phase 1D failure classification is exactly
`saved_cache_provenance_mismatch`, every non-cache physics check passed, and
the two source matrices are finite, aligned `12 x 44` arrays.

### Scientific question

When noiseless single-leak sensor responses are generated by EPANET 2.2, how
much does localisation change when the inverse uses the independently generated
EPANET sensitivity matrix rather than the current local-solver matrix?

This is a controlled model-form mismatch experiment. It is not a field-noise,
multiple-leak, pressure-dependent leak, or operational validation.

### Cases and observations

Use every non-source node once, in ascending node order, for 44 all-node cases.
The leak is the frozen Phase 1D perturbation `1e-5 m^3/s`. The observation for
node `j` is the stored double-precision EPANET incremental response:

```text
y_j = A_epanet[:, j] * 1e-5
```

This is also the exact sensor response retained from the Phase 1D EPANET
perturbation solve. No noise, drift, rescaling, or synthetic local observation
is added. A second candidate-constrained view uses the ten unique nodes from
`leak_candidates.csv`; it is reported separately and never mixed with the
44-case all-node result.

### Frozen inverse methods

Run the same two true non-negative methods with each matrix:

1. NNLS: `min ||A x - y||_2` subject to `x >= 0`;
2. Positive Ridge: NNLS on the augmented system
   `[A; sqrt(alpha) I] x ~= [y; 0]`, with `alpha = 1e-12`.

The Ridge value is the already selected canonical benchmark value recorded in
`canonical_benchmark/benchmark_run_summary.json`; it is not selected from the
external cases. There is no parameter sweep, oracle tuning, post-hoc clipping,
or leak-count fitting. Ranking is deterministic: descending estimated rate,
then ascending node ID for exact ties.

### Metrics and completion criteria

For each case, matrix, scope, and method, retain:

- Top-1, Top-3, and Top-5 true-node inclusion;
- graph distance from the Top-1 node to the true node;
- absolute and relative residual norm;
- estimated rate at the true node and its relative error;
- ordered Top-1/3/5 predictions.

Aggregate by scope, matrix, and method using case count, Top-k rates, mean and
median graph distance, mean relative residual, and mean true-rate relative
error. Local-minus-EPANET matrix deltas are descriptive and paired by case.

The experiment is complete, regardless of which matrix localises better, when:

- all 44 external observations and both matrices are finite;
- all 216 preregistered inverse rows are present and finite;
- both methods run for both matrices on 44 all-node and 10 candidate cases;
- EPANET-matrix NNLS has relative residual no greater than `1e-8` in every
  case, verifying the stored observation/matrix alignment;
- no threshold or solver setting changes after result inspection.

There is deliberately no localisation-accuracy pass threshold. Agreement,
degradation, or no meaningful difference are all reportable results.

### Phase 1E output boundary

Write only to:

```text
results/next_phase/external_hydraulic_validation_v1_inverse/
```

The bounded permanent inventory is:

1. `validation_config.yaml`;
2. `current_solver_sensitivity_A.npy`;
3. `epanet_sensitivity_A.npy`;
4. `external_measurements.npy`;
5. `matrix_provenance.json`;
6. `per_case_localisation.csv`;
7. `aggregate_localisation.csv`;
8. `comparison_summary.json`;
9. `PHASE1E_READOUT.md`;
10. `figures/topk_accuracy.png`;
11. `figures/graph_error.png`;
12. `figures/paired_top1_changes.png`.

Temporary files remain outside the repository. Nothing under `data/current/`,
`results/current/`, or either earlier external-validation package may be
overwritten.

## Post-hoc Phase 1D ambiguity supplement

The final closeout audit identified that Phase 1D compared matched columns and
singular spectra but did not directly package the two matrices' internal
pairwise ambiguity geometry. This omission was identified after Phase 1E
results were known. The supplement is therefore explicitly post-hoc and does
not add, remove, or reinterpret a preregistered gate.

The diagnostic compares all 946 off-diagonal column pairs using cosine
similarity, the established ambiguity thresholds `0.95`, `0.98`, `0.995`, and
`0.999`, and each node's nearest other sensitivity column. It also reports the
ten-node candidate submatrix separately. Results are written only to:

```text
results/next_phase/external_hydraulic_validation_v1_ambiguity/
```

Its evidence class is `post_hoc_diagnostic`. It may support interpretation of
the already reported inverse ambiguity, but it must not be described as a
frozen Phase 1D pass criterion.
