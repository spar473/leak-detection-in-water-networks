# Phase 2 Closeout — Hydraulic Numerical Stability

**Completed:** 2026-07-12
**Protocol:** `docs/HYDRAULIC_NUMERICAL_STABILITY_PROTOCOL.md`
**Evidence package:** `results/next_phase/hydraulic_numerical_stability_v1/`
**Frozen Phase 0/1 parent:** `bf4ea42`
**Status:** complete and reviewed; Phase 3 is authorized to begin

## Scientific question

Why does local hydraulic convergence deteriorate as network size increases,
particularly between the successful n75 cases and failing n100/n150 cases?

## Completion decision

Phase 2 is complete. The controlled study locates the first degraded size at
n90 and classifies the failures as local numerical stagnation interacting with
topology and zero-head initialization. It does not find evidence of disconnected
graphs, unbalanced demands, nonfinite hydraulic states, a rank-deficient final
approximate Jacobian, shared EPANET hydraulic difficulty, or Phase 1 translation
incompatibility.

One preregistered intervention—flow-derived initial heads—recovers every
baseline failure without changing the hydraulic equations or losing an existing
success. This is bounded method evidence, not authorization to rewrite historical
results or silently replace the baseline solver.

## Stage checklist

| Stage | Status | Evidence |
| --- | --- | --- |
| 2A evidence and diagnostic contract | Complete | Frozen seven-size generation, 77-case design, diagnostics, metrics, thresholds, and claim boundary |
| 2B richer diagnostic persistence | Complete | Termination state, function-evaluation history, heads, flows, residuals, R-factor diagnostics, extrema, balance, runtime, warnings |
| 2C controlled scaling study | Complete | 77/77 attempts retained; first degraded size n90 |
| 2C failure mechanism | Complete | `local_numerical_failure_with_topology_interaction` |
| 2D intervention preregistration | Complete | Three one-factor comparisons frozen after Phase 2C and before intervention results |
| 2D controlled interventions | Complete | 231/231 attempts retained |
| 2E EPANET diagnosis | Complete | 33/33 fixed cases at n75, n100, and n150 |
| 2E all-size completeness supplement | Complete | Separately preregistered 77/77 EPANET cases; original 33-case table retained |
| Publication figures | Complete | Five paper/presentation figures in PNG, PDF, and SVG from one deterministic script |
| Clean reproduction | Complete with documented nonhydraulic limitation | Scientific tables and hydraulic network projections reproduce; basic and publication figures byte-identical |

## Controlled inputs and denominators

- Sizes: 45, 60, 75, 90, 100, 125, and 150.
- Generator seed: `20260606` for every size.
- Source: frozen local GIS snapshot; no live query or fallback.
- Cases per size: one no-leak baseline, five fixed single-leak quantiles, and
  five fixed two-leak quantile pairs.
- Frozen baseline attempts: 77.
- Intervention attempts: 77 cases × 3 interventions = 231.
- Original EPANET diagnostic: 11 cases × 3 fixed sizes = 33.
- Separately preregistered all-size EPANET supplement: 11 cases × 7 sizes = 77.
- No failed case was removed from a convergence denominator.

## Baseline result

| Size | Converged / attempted | Rate | Median perturbed nfev among successes |
| ---: | ---: | ---: | ---: |
| 45 | 11 / 11 | 100.0% | 170.0 |
| 60 | 11 / 11 | 100.0% | 211.5 |
| 75 | 11 / 11 | 100.0% | 274.0 |
| 90 | 9 / 11 | 81.8% | 315.0 |
| 100 | 9 / 11 | 81.8% | 349.0 |
| 125 | 7 / 11 | 63.6% | 431.5 |
| 150 | 1 / 11 | 9.1% | 1154.0 |

There are 18 failures: 17 MINPACK status-5 stagnations and one status-4
stagnation. All failed states are finite and all miss the unchanged scaled
residual acceptance threshold.

Network size has Spearman correlation `-0.614` with primary convergence and
`+0.881` with function-evaluation count across the controlled cases. These are
descriptive associations within one generated family, not causal estimates of
node count alone.

## Mechanism diagnosis

- Every graph is connected, source-reachable, and balanced.
- All 77 final MINPACK R factors are numerically full rank.
- Median approximate R-factor condition number is `1.58e6` for failures and
  `1.77e6` for successes, so condition number alone does not discriminate.
- Median maximum absolute final head is `4.98e-4` for failures and `9.43e-2`
  for successes. Ten of 18 failures remain below `1e-3`, near the zero-head
  initial state.
- The controlled seed-20260606 n150 no-leak baseline stagnates. The historical
  seed-20260609 n150 baseline converged, demonstrating a size/topology
  interaction and preventing a size-only causal claim.
- Bridge count and maximum source distance rise to 84 and 30 at n150, but these
  topology measures remain confounded with size in this single family.

The supported interpretation is that MINPACK increasingly stagnates in or
near the nonsmooth zero-head/zero-flow initial region as nonlinear dimension
and topology change.

## Intervention comparison

| Intervention | Converged | Recovered failures | Lost successes | Total runtime |
| --- | ---: | ---: | ---: | ---: |
| Flow-derived initial heads | 77 / 77 | 18 | 0 | 1.52 s |
| Explicit MINPACK diagonal scaling | 55 / 77 | 4 | 8 | 1.53 s |
| Zero-start least-squares TRF with Jacobian scaling | 0 / 77 | 0 | 59 | 865.27 s |

Flow-derived initialization uses the existing continuity-feasible pseudoinverse
flow helper followed by the existing tree head-propagation helper. It changes
only the initial state; equations, residual scaling, tolerances, cases, and
backend remain unchanged.

Explicit scaling is configuration dependent and harms more prior successes
than it recovers. Zero-start trust-region least squares is both unsuccessful
and approximately 570 times slower in total than flow-derived initialization.
Neither should be presented as a preferred improvement.

## Independent-engine diagnosis

EPANET 2.2 converges on all 33 fixed n75/n100/n150 cases. Every case records
warning code 6 from the deliberate zero-head/zero-elevation datum, but all
states are finite and balanced; the maximum independently recomputed continuity
residual is `5.56e-15 m^3/s`.

The fixed comparison contains 12 local failures at n100/n150, and EPANET
converges on all 12. The classifications are:

- 21 `both_converged`;
- 12 `local_numerical_failure_epanet_converged`;
- zero shared hydraulic difficulties;
- zero translation/model incompatibilities.

For mutually converged cases, median transformed-head normalized MAE is about
0.14% at n75, 0.16% at n100, and 0.15% for the one converged n150 local case.
Median flow normalized L1 error is no greater than 0.014%. This preserves the
Phase 1 equation-equivalence interpretation at the compared successful states.

Following review, the all-size completeness supplement froze the identical
translation, thresholds, metrics, and classification rules before inspecting
the four omitted sizes. EPANET converges on all 77 cases and on all 18 local
failures. The expanded classifications are 59 `both_converged` and 18
`local_numerical_failure_epanet_converged`, with zero shared hydraulic
difficulties and zero translation/model incompatibilities. The original
33-case result remains unchanged and separately identifiable.

## Failed attempts and amendments

1. Generation attempt 1 stopped before creating a network because the isolated
   Phase 1 environment lacked `requests`. The project-locked version 2.32.3 was
   added; no scientific setting changed. The failed package is retained under
   `results/next_phase/hydraulic_numerical_stability_v1_generation_attempt1_failed/`.
2. EPANET attempt 1 stopped before its first case because the standalone runner
   lacked the repository root on its import path. The import path was corrected;
   no EPANET or comparison rule changed. The readout is retained in the final
   evidence package.

## Reproduction

The complete workflow was rerun into `/tmp/p4p-phase2-reproduction`:

- all seven networks regenerated;
- all 77 baseline attempts rerun;
- all 231 intervention attempts rerun;
- all 33 original EPANET cases and all 77 supplement cases rerun;
- every scientific CSV field reproduced exactly after excluding declared
  elapsed-time fields and network file hashes;
- baseline summary, case manifest, function-evaluation history, node states,
  pipe states, failure taxonomy, and intervention protocol are byte-identical;
- all hydraulic network projections are identical;
- all basic figures and all 17 publication-suite files are byte-identical.

The generator changes 18 nonhydraulic pipe `material` labels across the clean
run for n90–n150. Topology, demands, length, diameter, roughness, pipe IDs, all
hydraulic results, and all conclusions remain identical. The status is
`scientific_outputs_reproduced_nonhydraulic_material_labels_nondeterministic`,
not byte-identical generation.

## Tests and checks

- Phase 2/external Python 3.12 suite: 26 passed.
- Full repository Python 3.11 suite: 176 passed.
- Ruff for the Phase 2 runners, publication builder, and Phase 2 tests: passed.
- Output and reproduction audit: complete.

## Final-report-ready Numerical Stability interpretation

Under a preregistered seven-size synthetic scaling study, the unchanged local
head-based MINPACK solver converged for every case through n75, then declined
from 81.8% at n90/n100 to 9.1% at n150. The failed graphs remained connected,
source-reachable, balanced, finite, and full rank under the final approximate
R-factor diagnostic. EPANET converged on all 77 independently checked cases,
including all 18 local failures. The deterioration is therefore best
classified as local numerical stagnation interacting with topology and a
zero-head initial state, not hydraulic infeasibility. Initializing heads from a
continuity-feasible flow estimate recovered all 18 controlled failures without
changing the hydraulic equations, whereas explicit scaling was inconsistent
and zero-start trust-region least squares failed at high computational cost.
This supports a bounded initialization improvement for the synthetic solver;
it does not establish operational, field, or absolute-pressure validity.

## Claim boundary and unresolved decisions

Phase 2 supports claims about numerical behaviour of the current synthetic,
steady-state, zero-reference-head, demand-driven solver family. It does not
validate field convergence, absolute pressures, real elevations, pumps,
valves, tanks, pressure-dependent demand or leakage, multiple sources, time
dynamics, or SCADA operation.

Before making flow-derived initialization the default solver policy, decide
whether to:

1. repeat it across independent generation seeds in Phase 3;
2. replace or audit the legacy tree head propagation on cyclic graphs;
3. add deterministic ordering to nonhydraulic material generation;
4. retain zero-start behavior as an explicit historical comparator.

## Artifact map

- Protocol: `docs/HYDRAULIC_NUMERICAL_STABILITY_PROTOCOL.md`.
- Runner: `scripts/run_phase2_numerical_stability.py`.
- Reproduction audit: `scripts/audit_phase2_reproduction.py` and
  `results/next_phase/hydraulic_numerical_stability_v1/reproduction_audit.json`.
- Controlled networks and manifests: `generated_networks/`,
  `network_manifest.csv`, and `case_manifest.csv`.
- Baseline diagnostics: `attempt_diagnostics.csv`,
  `function_evaluation_history.csv`, `node_states.csv`, and `pipe_states.csv`.
- Scaling summary: `convergence_by_size.csv`, `failure_taxonomy.csv`, and
  `baseline_summary.json`.
- Interventions: `intervention_protocol.yaml`, `intervention_attempts.csv`, and
  `intervention_comparison.csv`.
- Independent engine: preserved original `epanet_diagnostic_comparison.csv`
  plus `epanet_full_size_supplement_protocol.yaml`,
  `epanet_full_size_diagnostic_comparison.csv`, and
  `epanet_full_size_summary.json`.
- Human-readable result: `PHASE2_READOUT.md`.
- Diagnostic figures: `figures/`.
- Publication figures and guide:
  `results/next_phase/phase2_publication_figures/`.
- Publication figure builder: `scripts/build_phase2_publication_figures.py`.

No file under `data/current/` or `results/current/` was modified. Historical
Phase 0/1 evidence was not overwritten. All Phase 2 changes remain uncommitted
at this closeout point. Review is complete and Phase 3 may now begin.
