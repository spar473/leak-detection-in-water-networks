# Phase 2 Hydraulic Numerical-Stability Protocol

**Protocol ID:** `hydraulic_numerical_stability_v1`
**Status:** preregistered before controlled network generation or result inspection
**Baseline commit:** `bf4ea42f` (`Complete Phase 0 audit and Phase 1 validation`)
**Primary environment:** CPython 3.12.13, NumPy 2.5.1, SciPy 1.18.0,
NetworkX 3.6.1, pandas 3.0.3, Matplotlib 3.11.0, WNTR 1.5.0

### Preresult environment amendment 1

Generation attempt 1 stopped before creating any network or numerical result:
the isolated external-validation environment did not contain `requests`, which
the already frozen map generator imports even when it reads only the local GIS
snapshot. The failed attempt is preserved under
`results/next_phase/hydraulic_numerical_stability_v1_generation_attempt1_failed/`.

Before retry, add `requests==2.32.3`, the exact version in the project's frozen
`requirements-lock.txt`, to the same Python 3.12 environment. No generator
setting, seed, input, network rule, solver option, case, metric, threshold, or
output interpretation changes. This amendment was written before any
controlled network or hydraulic result existed.

## Scientific question

Why does local hydraulic convergence deteriorate as network size increases,
particularly between the successful n75 cases and the failing n100/n150
cases?

Phase 2 first diagnoses the unchanged local equation and numerical backend. It
does not begin by modifying the hydraulic equations or silently replacing the
baseline solver.

## Existing evidence and unresolved mechanism

The Phase 0 audit contains 250 saved perturbed attempts over representative
n45, n75, n100, and n150 datasets. All 135 failures have MINPACK stagnation
messages on connected, source-reachable, demand-balanced graphs. The saved
evidence did not retain final heads, final flows, evaluation histories, or
Jacobian diagnostics.

The historical cases are not a retry-disabled scaling experiment. They used a
baseline-head warm start and continuation attempts with 1, 2, 4, 8, and 16
steps. They are retained as a separate historical-replay evidence class and
are not pooled with the primary controlled sequence.

Baseline no-leak states converge for every existing size through n150. The
observed deterioration therefore concerns perturbed cases rather than simple
inability to solve the saved no-leak networks.

## Preregistered hypotheses

The following are diagnostic hypotheses, not assumptions of the result:

1. convergence deteriorates progressively with increasing numerical dimension;
2. deterioration is associated with approximate Jacobian conditioning or rank;
3. stagnation is associated with small baseline head differences and near-zero
   pipe flows, where the inverse Hazen-Williams head formulation is least
   smooth;
4. support location, source distance, bridges, or demand concentration explain
   some within-size variation;
5. initialization explains part of the failure pattern;
6. the current global residual scaling is insufficient for some networks;
7. EPANET converges on cases where the local MINPACK solve stagnates, indicating
   local numerical rather than shared hydraulic difficulty.

No threshold or intervention may be changed merely because these hypotheses
are unsupported.

## Evidence classes

| Evidence class | Purpose | Pooled with primary scaling result |
| --- | --- | --- |
| `primary_controlled_scaling` | Fresh seven-size, fixed-generation, fixed-case experiment | Yes |
| `historical_replay` | Exact existing Phase 0 representative cases | No |
| `targeted_intervention` | Phase 2D one-factor comparisons on the primary cases | Reported separately |
| `external_engine_diagnostic` | EPANET classification of selected primary sizes | Reported separately |

## Frozen source and input provenance

The code and data inputs are frozen by path and SHA-256:

| Input | SHA-256 |
| --- | --- |
| `scripts/generate_realistic_map_network.py` | `925ddcfb943a753d5d5af7bceb7f238f89816444396ce68eb4fe3959147558e0` |
| `forward-model-refined/core/solver.py` | `bb863322df76d3c4e4b829c72608e61aa048ce5e863f2bca2a4b79525cb1a73f` |
| `forward-model-refined/core/hydraulics.py` | `55caaebfbab6f0b61d31e0e02a4b070dd90632995c6e8c3921fa623d28b9931d` |
| `scripts/validate_external_hydraulics.py` | `b434eb4d0817ac1b8c2a595f74878b4bcb146ac9b4be61721c717664cb3f9840` |
| `requirements-external-validation.lock.txt` | `6b9e91812da51c582d06f481ab953ea7aaaa681dbc8dfbd5aa471edbdf0668e0` |
| sorted local-GIS snapshot hash listing | `7c5fee66377133f6a8e626e818950fd9253b8a8a43207d3c60e820596b28d675` |

The five local snapshot files and their individual hashes must be copied into
the generated `network_manifest.csv`. No live GIS request is permitted.

## Controlled network-generation contract

The primary size sequence is:

```text
45, 60, 75, 90, 100, 125, 150
```

All seven networks are generated after this protocol is written. Existing
networks are not substituted into the primary sequence, because the existing
n150 family used a different seed and n90/n125 do not exist.

Frozen generator settings:

- data source: `local-gis-snapshot`;
- local snapshot: `data/previous_generated/map_backed_titahi_bay_20260613/raw_gis`;
- random seed: `20260606` for every size;
- target nodes: the controlled size;
- target pipes: generator default, approximately 1.35 times node count;
- sensor count: 12 for every size;
- population equivalent: 270;
- demand/leak window: 14 days;
- leak-candidate count: 10;
- generated true-leak count: 2;
- target leakage fraction: 0.08;
- candidate rate bounds and median: 0.002, 0.08, and 0.018 L/s;
- HTML output: disabled;
- online fallback: prohibited.

Sensors, generated candidate markers, and generated leak-event tables do not
enter the Phase 2 solve cases. They remain in the retained generator package
only for provenance.

Each generated graph must be connected, contain source node 0, have positive
pipe lengths and diameters, and make every node source-reachable. A generation
failure is retained and closes that size; the generator is not rerun with a
different seed.

After generation and before hashing, absolute repository and output-directory
prefixes in generated UTF-8 JSON, CSV, and Markdown provenance fields are
replaced with the literal tokens `${REPOSITORY_ROOT}` and
`${PHASE2_OUTPUT_DIR}`. This path-only normalisation is required for a clean
temporary-directory reproduction and must not change any numerical network,
demand, pipe, topology, or validation value.

## Controlled case-selection contract

For each network, sort all non-source nodes by:

1. unweighted shortest-path distance from source node 0;
2. ascending node ID.

For `m` non-source nodes and quantile `q`, select index
`floor(q * (m - 1))`. The five quantiles are 0, 0.25, 0.50, 0.75, and 1.00,
labelled `q00`, `q25`, `q50`, `q75`, and `q100`.

Each size has exactly eleven ordered cases:

1. `baseline`: no leak;
2. `single_q00` through `single_q100`: one selected node at `1e-5 m^3/s`;
3. `pair_q00_q100`;
4. `pair_q25_q75`;
5. `pair_q00_q50`;
6. `pair_q50_q100`;
7. `pair_q25_q100`.

Each node in a pair receives `1.5e-5 m^3/s`, so each pair has total added
demand `3e-5 m^3/s`. Source compensation follows the unchanged local solver.
The primary denominator is therefore 77 attempts. Every attempt remains in the
denominator regardless of solver status.

## Frozen baseline solver settings

The baseline reproduces the current `HydraulicSolver` numerical contract:

- formulation: head unknowns at all non-source nodes;
- source/reference index: 0;
- head-loss equation: unchanged local Hazen-Williams implementation;
- backend: `scipy.optimize.root` with `method="hybr"`;
- initial non-source heads: all zeros for every case;
- residual supplied to MINPACK: non-source continuity divided by one global
  flow scale;
- flow scale: sum of absolute balanced non-source demands, floored at `1e-12`;
- `root_tolerance`: `1e-9`;
- project residual tolerance: `1e-6 m^3/s`;
- nominal `max_iterations`: 200;
- actual `maxfev`: `max(2000, 20 * max_iterations) = 4000`;
- MINPACK finite-difference step, factor, and variable scaling: SciPy defaults;
- warm start: disabled;
- continuation: disabled;
- retry: disabled;
- parallel case execution: disabled for the authoritative run.

The existing `relax=0.4` constructor field is recorded but is unused by the
current head-based solver.

## Convergence and validity definitions

An attempt has `primary_converged=true` only when all conditions hold:

1. MINPACK reports `success=true`;
2. all final heads and flows are finite;
3. independently recomputed maximum absolute all-node continuity residual is
   no greater than `1e-6 m^3/s`;
4. absolute source-versus-non-source demand imbalance is no greater than
   `1e-12 m^3/s`;
5. independently recomputed maximum energy residual is no greater than
   `1e-10 m`.

Energy is satisfied by construction in this formulation and is a state-validity
check rather than the primary convergence signal.

The historical scaled-residual criterion of `1e-3` is retained only as
`scaled_residual_acceptable`. It does not convert a backend failure into a
primary convergence success.

The first degraded size is the smallest size with either:

- fewer than 10 of 11 primary cases converged; or
- median function-evaluation count among converged perturbed cases at least
  twice the corresponding n45 median.

This threshold is fixed before any primary result is generated. It is a study
classification, not a universal hydraulic-solver standard.

## Residual and scaling definitions

For balanced demands `d`, incidence matrix `B`, and final flows `q`:

```text
r_continuity = B q - d
raw_continuity_linf = max(abs(r_continuity))
raw_continuity_l2 = norm(r_continuity, 2)
flow_scale = max(sum(abs(d_non_source)), 1e-12)
scaled_continuity_linf = raw_continuity_linf / flow_scale
scaled_continuity_l2 = raw_continuity_l2 / flow_scale
r_energy = delta_head - local_head_loss(q)
```

Initial residuals use the identical definitions at the zero-head state.

## Diagnostic persistence

Persist, where technically available:

- attempt ID, evidence class, network size, case ID, support, and rates;
- termination success, integer status, and message;
- function-evaluation count (`nfev`), explicitly not called iteration count;
- initial and final heads and flows;
- raw and scaled continuity residuals and vectors;
- energy residual;
- every residual-function evaluation, including the trial heads, raw/scaled
  norms, and evaluation-to-evaluation head-step norm;
- final MINPACK `qtf`, `fjac`, and packed `R` availability;
- singular values, numerical rank, and condition number of the final MINPACK
  `R` factor when finite;
- head and flow extrema;
- finite-state checks;
- total demand, source supply, and balance;
- source distances, bridge membership, and baseline head/flow context for leak
  nodes;
- warm-start, continuation, retry, and scaling status;
- elapsed wall time;
- warnings and exceptions.

SciPy's `hybr` backend does not support an iteration callback. The persisted
history is a function-evaluation history, and its step norm is an
evaluation-to-evaluation trial-state difference. Exact iteration count and
exact trust-region step norm are recorded as unavailable. A gradient or
least-squares first-order optimality measure is not native to this root solve;
`qtf` is retained without relabelling it as a gradient.

## Scaling-study summaries

Report by size:

- attempted and converged counts and rates;
- backend status counts;
- median, minimum, and maximum `nfev`;
- initial/final raw and scaled residual distributions;
- head/flow extrema;
- approximate Jacobian condition and rank;
- topology statistics, including edges, cycles, bridges, degree, and source
  distance;
- elapsed time;
- failure categories.

Failures remain in all convergence denominators. Metrics requiring a converged
state may be reported on converged cases only, with their denominator explicit.

## Phase 2C decision and failure taxonomy

Each baseline attempt is classified in this order:

1. `generation_failed`;
2. `topology_disconnected`;
3. `source_unreachable`;
4. `exception`;
5. `nonfinite_state`;
6. `optimizer_stagnation_status_4`;
7. `optimizer_stagnation_status_5`;
8. `maximum_evaluations_status_2`;
9. `step_tolerance_status_3`;
10. `continuity_residual_failed`;
11. `energy_residual_failed`;
12. `source_balance_failed`;
13. `success`;
14. `unresolved_backend_failure`.

Phase 2C closes with a documented classification of numerical, hydraulic,
data-related, mixed, or unresolved. A no-go is acceptable.

## Phase 2D intervention dependency

No intervention is run until all 77 baseline attempts and the Phase 2C readout
exist. Then a versioned `intervention_protocol.yaml` must freeze a small subset
of the following mechanism-linked interventions before their results are
generated:

- baseline-head warm start;
- fixed leak continuation;
- explicit MINPACK variable scaling;
- one declared alternative root/least-squares backend;
- a bounded increased-evaluation budget.

Interventions use all 77 exact baseline cases. One factor is changed at a time
where technically possible. Baseline rows remain unchanged and are never
replaced. Primary thresholds and denominators are not retuned.

## Independent-engine diagnosis

After Phase 2C, run EPANET 2.2 through WNTR 1.5.0 for all eleven cases at n75,
n100, and n150. This fixed 33-case selection does not depend on local outcomes.

The Phase 1 translation contract remains unchanged:

- zero junction elevations and zero reservoir head;
- demand-driven, steady-state analysis;
- Hazen-Williams pipes;
- node 0 as the single reservoir;
- fixed leak withdrawals;
- EPANET flow equals negative raw local flow under stored orientation;
- EPANET source-referenced total head equals negative local head.

Classifications are:

- `local_numerical_failure_epanet_converged`;
- `shared_hydraulic_difficulty`;
- `translation_or_model_incompatibility`;
- `both_converged`;
- `unresolved`.

### Post-closeout completeness supplement

Following review, the original outcome-independent 33-case n75/n100/n150
selection is retained as the preregistered Phase 2E diagnostic. Before any
additional EPANET results were inspected, a separate supplement was frozen at
`results/next_phase/hydraulic_numerical_stability_v1/epanet_full_size_supplement_protocol.yaml`.
It applies the identical translation, convergence, metric, and classification
contract to all 77 controlled cases across n45, n60, n75, n90, n100, n125, and
n150. Its purpose is completeness, especially external classification of the
n90 and n125 local failures; it does not replace or retrospectively redefine
the original Phase 2E gate.

Phase 2 does not require local and EPANET heads to meet the Phase 1 publication
accuracy thresholds at every size; agreement metrics are reported descriptively
alongside convergence.

## Output boundary and inventory

All new experimental evidence is confined to:

```text
results/next_phase/hydraulic_numerical_stability_v1/
```

Root artifacts:

1. `protocol_snapshot.yaml`;
2. `network_manifest.csv`;
3. `case_manifest.csv`;
4. `attempt_diagnostics.csv`;
5. `function_evaluation_history.csv`;
6. `node_states.csv`;
7. `pipe_states.csv`;
8. `convergence_by_size.csv`;
9. `failure_taxonomy.csv`;
10. `baseline_summary.json`;
11. `intervention_protocol.yaml` after Phase 2C only;
12. `intervention_attempts.csv` after Phase 2C only;
13. `intervention_comparison.csv` after Phase 2C only;
14. `epanet_diagnostic_comparison.csv`;
15. `phase2_summary.json`;
16. `PHASE2_READOUT.md`;
17. `artifact_manifest.json`.

Each `generated_networks/n<size>/` directory retains the generator's bounded
non-HTML artifact set: dataset card, network JSON, metadata JSON, validation
summary, nodes, pipes, sensors, demand time series, candidates, generated leak
events, asset markers, valve/hydrant markers, and topology PNG.

Fixed figures:

1. `figures/convergence_by_size.png`;
2. `figures/residual_trajectories.png`;
3. `figures/jacobian_condition_by_size.png`;
4. `figures/head_flow_extrema.png`;
5. `figures/intervention_comparison.png`;
6. `figures/epanet_diagnostic_comparison.png`.

Temporary files and clean reproductions remain outside the repository. Nothing
under `data/current/`, `results/current/`, or an earlier evidence package may
be modified.

## Reproduction requirement

The authoritative final command must be rerun into a fresh temporary directory
using the same primary environment. Machine-readable CSV, JSON, YAML, NPY/NPZ,
and INP outputs must match byte-for-byte where deterministic. PNG metadata or
rendering differences may be compared by decoded pixel content and recorded
explicitly.

## Claim boundary

Phase 2 may support conclusions about numerical behaviour of the current local
head-based solver on a controlled synthetic, zero-reference-head,
demand-driven network family. It does not establish field hydraulic accuracy,
absolute pressure validity, operational convergence, pressure-dependent demand
or leakage, pumps, valves, tanks, multiple source boundaries, time dynamics,
or SCADA readiness.

No Phase 3 work may begin until Phase 2 has a closeout or explicit no-go
decision and is presented for review.
