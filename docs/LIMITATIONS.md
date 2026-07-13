# Limitations

## Phase 3 generation boundary

Cross-seed inverse evidence is conditional on 12 successfully generated n45–n75
networks. Frozen sensitivity generation failed for 13/25 expected networks,
including every n100 and n150 case. Those failures prohibit a cross-seed inverse
generalisation claim at larger sizes. Five seeds also provide limited precision
for between-seed uncertainty, even with complete-seed bootstrap intervals.

Candidate-policy results are conditional on calibration feasibility: only
56/240 groups at target 0.80 and 44/240 at target 0.90 were deployable. Oracle
rows diagnose selection opportunity and are not operational performance.

## Research Status

This repository is a research prototype. It provides a controlled synthetic baseline for leak-localisation methods, not an operational leak-detection or field-deployment system.

The current results are not field validated. Public GIS geometry gives realistic context, but it is not a calibrated operational utility model.

## Hydraulic And Physical Modelling

- Hydraulics are simplified and steady-state.
- There is no transient pressure-wave modelling.
- There is no full pump, valve, tank, demand-control, or operational-control model.
- Hazen-Williams parameters and generated network attributes are not calibrated against field measurements.
- Current demand is synthetic or generated for scenario testing.
- Demand perturbation experiments are reduced model-mismatch tests, not full hydraulic reruns.
- Robustness remains a reduced diagnostic unless the hydraulic model and sensitivity matrix are rerun under perturbed demands.
- Leaks are represented as non-negative extra nodal withdrawal.
- The model uses a local linear sensitivity approximation around the baseline state.

## Data And Validation

- Sensors are synthetic or hypothetical.
- Leaks are synthetic and generated for benchmark scenarios.
- Public GIS geometry has not been field validated.
- There is no operational deployment, live monitoring data, or utility-confirmed leak archive.
- Field deployment is out of scope for the current project.
- There is no proof that generated source, demand, pipe, and asset assumptions match the real network.

## Inverse Problem

- The inverse problem is underdetermined because there are usually fewer sensor equations than leak-node unknowns.
- Sensitivity matrices have low effective rank.
- Many node sensitivity signatures are correlated, making exact node identification ambiguous.
- OLS can fit residuals very well while producing poor localisation.
- Regularisation and non-negativity improve stability but do not eliminate ambiguity.
- The finite-difference sensitivity matrix is a local linearisation around one baseline hydraulic state; large leaks or changed demand/boundary states may require recomputing `A` or iterative relinearisation.
- The methodology deep dive obtains accepted nonlinear local-linearity comparisons for only 46% of attempted representative-case conditions. Phase 2 classifies the missing large-case solves as local numerical stagnation and demonstrates a successful initialization intervention, but it does not retroactively rerun or replace those local-linearity rows. Large-network local-linear validity therefore still requires a new controlled evaluation.
- Local-linearity reports exclude failed hydraulic solves from mismatch curves but retain them in convergence-rate tables. A small residual from a stagnated nonlinear optimiser is not accepted without a scale-aware residual check.
- Phase 2 uses one controlled generator seed. Network size, topology, bridge
  count, and source distance change together, so the observed size trend is not
  a causal node-count effect.
- Flow-derived initial heads reach 77/77 convergence in Phase 2, but the helper
  propagates heads over a legacy tree traversal on cyclic graphs. It remains a
  tested intervention rather than the default solver policy pending cross-seed
  and implementation audit.
- Clean Phase 2 generation changes 18 nonhydraulic pipe-material labels while
  preserving every hydraulic field and result. Scientific outputs reproduce,
  but full generated packages are not byte-identical.
- No discrepancy-principle parameter-choice policy is implemented because the current project does not have a field-calibrated sensor-noise model.
- Current regularisation choices are validation and engineering-metric conventions, not field-calibrated optimum choices.
- Deep-dive best-graph, best-within-hop, and best-Top-k lambda rows use leak truth and are retrospective oracle benchmarks. They must not be presented as deployable parameter-selection rules.
- No full Bayesian inference is currently implemented.
- Hyperparameter selection is still a research convention rather than a fully validated calibration procedure.
- No neural, PINN, or learned surrogate model is currently validated against field data; physics-informed ML remains future work.

## Source/Reference Node

- Node `0` is currently the fixed source/reference/compensation node.
- Generated sensor placements should exclude node `0`.
- Generated leak candidates should exclude node `0` unless a diagnostic explicitly says otherwise.
- Graph-distance and hydraulic results can depend on this source/reference convention.

## Metrics And Reporting

- Graph distance is useful for network inspection distance, but it does not capture all operational access constraints.
- Geographic error in metres depends on coordinate quality and does not account for barriers, road access, or pipe depth.
- Exact Top-1 is strict and useful, but it should not be the only headline metric.
- Top-k and within-hop metrics are more engineering-oriented but still simplify field inspection practice.
- Inspection-cost metrics assume ranked-node inspection and do not model crew logistics.
- Ambiguity-aware metrics depend on the chosen sensitivity-correlation threshold.
- Residual norm is a fit diagnostic only.
- Bootstrap confidence intervals in current result tables summarise variability across synthetic experiment rows; they are not field-validation intervals, posterior credible intervals, or calibrated confidence sets for real leak parameters.
- Deep-dive robustness bands are empirical 5th-95th percentiles over synthetic perturbation repeats. Deep-dive candidate-set operating points are same-grid descriptive calibration, not independent confidence-set validation.
- Only 13.0% of valid scenario-noisy dataset/model groups reach 90% complete-support coverage under the tested candidate rules, and successful operating points can require large inspection sets.
- A small robustness delta is not sufficient evidence of a robust solver. Deep-dive LASSO has a poor clean baseline, so its negative maximum-stress graph-error delta does not imply useful absolute performance.

## Clean/Noisy Comparison Caveats

- Clean alternative-placement rows should not be compared directly against noisy current-reference rows.
- Scenario-noisy rows are only fair against rows generated under the same measurement mode.
- Some legacy outputs combine multiple measurement modes in one CSV. Downstream summaries must group by `measurement_mode`.
- Missing `measurement_mode` or `evidence_class` in old outputs should be treated as a schema limitation, not inferred silently.

## Diagnostic/Oracle Placement Caveats

- `diagnostic_ambiguity_targeted` rows are probes, not deployable evidence.
- `diagnostic_oracle` rows are upper-bound diagnostics, not deployment recommendations.
- Diagnostic/oracle placements must not be used as deployment evidence in scorecards or final-report claims.
- Node-56-family diagnostics are graph-specific and should be re-derived for each graph before making graph-specific claims.
- Deployable generated placements must be ranked separately from diagnostic/oracle placements.

## Packaging And Maintenance

The project still uses historical top-level folders such as `forward-model-refined/` and `inverse-model/`. These are preserved for backwards compatibility with existing scripts and result reproduction.

### Future packaging cleanup

Future work should consider a non-disruptive migration to an importable package layout, for example:

- introduce a canonical package name such as `p4p`;
- keep compatibility wrappers for existing scripts;
- move shared path setup into one tested helper;
- document whether notebooks and scripts import installed packages or repo-local modules;
- avoid changing result paths during the packaging migration.

This cleanup should be separate from final-report result generation.
