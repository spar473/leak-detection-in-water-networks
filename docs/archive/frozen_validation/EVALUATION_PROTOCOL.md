# Evaluation Protocol

## Authority and scope

This document is the authoritative calibration/test protocol for the July 2026
next-phase evaluation. The reproducible run writes only to
`results/next_phase/evaluation_protocol_20260711/` and does not replace any
artifact under `data/current/` or `results/current/`.

The protocol evaluates three questions independently:

1. how regularisation parameters are selected;
2. how candidate-set coverage trades against inspection burden;
3. why the saved representative hydraulic cases converged or failed.

It does not create a universal ranking between the 16-case linear inverse
methodology grid and the canonical nonlinear/learned-reranker benchmark. Those
tracks use different dataset roles, forward-measurement assumptions, and model
selection procedures.

## Dataset roles

| Dataset role | Purpose | Permitted use |
| --- | --- | --- |
| `development` | Code, schema, and diagnostic development | May inform implementation, but not reported performance selection |
| `training` | Model fitting where a learned model requires it | May fit coefficients; may not set calibration thresholds or report final test performance |
| `calibration` | Labelled policy and parameter selection | May use leak labels for the preregistered selection metrics |
| `test` | Untouched final evaluation | Evaluated once after selection is frozen; labels cannot change a parameter, rule, threshold, shortlist, budget, or stopping point |
| `oracle_diagnostic` | Retrospective upper-bound analysis on test labels | Must be labelled non-deployable and cannot support a recommended policy |

For the sensor-density grid, the existing `train.csv` rows retain the
`training` role. The 25 existing `test.csv` scenario rows per dataset are
deterministically divided between `calibration` and `test`. The same original
scenario always has the same role for clean and scenario-noisy measurements,
all lambda values, and all solver variants.

The canonical nonlinear benchmark, unknown-count study, and stacked reranker
retain their existing training/calibration/test seeds and are treated as a
separate historical benchmark track. Their results are audited for consistency
but are not pooled with the sensor-density grid.

## Deterministic grouped split

- Split-generation seed: `20260711`.
- Grouping unit: dataset plus original source partition and scenario-row ID.
- Calibration fraction within each dataset's 25-row evaluation pool: `0.52`.
- Training rows are not reassigned.
- Clean and scenario-noisy views of one scenario are grouped.
- Repeated perturbations, lambda values, candidate rules, and solver variants
  inherit the scenario role and cannot cross the split.

The scenario generator used one seed within each dataset. A seed-level split
would therefore place the entire dataset on only one side. Scenario ID is the
finest available independent grouping unit. This permits an honest
within-dataset evaluation but does not demonstrate new-seed generalisation.

`split_manifest.csv` records every training and evaluation scenario, its seed,
leak support, assigned role, grouping unit, and source file. Validation requires:

- zero calibration/test scenario overlap;
- no duplicate sample IDs;
- every expected `train.csv` and `test.csv` row assigned;
- test rows excluded from deployable selection calculations.

## Preserved modelling distinctions

- Residual fit is a measurement-space diagnostic, not localisation performance.
- Retrospective test best-graph and test candidate-rule choices are
  `oracle_diagnostic`, with `is_deployable=false`.
- Leak labels may be used on calibration rows only for deployable selection.
- Clean and scenario-noisy measurements are evaluated separately.
- Fixed-network and sensor-density-grid evidence keep separate dataset roles.
- Diagnostic and oracle placements are not deployable placements.
- Node `0` remains excluded from generated sensors and normal leak candidates.
- The deep-dive demand axis remains a leak-magnitude proxy, not a hydraulic
  demand rerun.
- Failed hydraulic solves stay in the audit.
- Unavailable values stay missing; they are not imputed as successes or zeros.

## Regularisation selection

Supported models are Ridge, positive LASSO, and positive Elastic Net because
the existing methodology-deep-dive harness evaluates all three consistently.
The fixed lambda grid contains 80 log-spaced values from `1e-10` to `1e3`.

Four deployable comparators are selected using calibration scenarios only:

- residual-minimum lambda;
- L-curve corner from calibration mean residual and solution norms;
- calibration `graph_primary` lambda;
- calibration `coverage_burden_primary` lambda.

The non-deployable comparator is the retrospective test best-graph lambda.

### `graph_primary`

Candidates are ordered by:

1. minimum mean Top-1 graph distance;
2. maximum within-2-hop Top-1 success;
3. maximum complete-support Top-5 coverage;
4. minimum mean number of ranked candidates required to include the complete
   true support;
5. ascending lambda-grid order.

### `coverage_burden_primary`

With the configured complete-support Top-5 target of `0.80`, candidates are
ordered by:

1. target satisfaction;
2. minimum p90 complete-support candidate burden;
3. minimum mean complete-support candidate burden;
4. minimum mean Top-1 graph distance;
5. ascending lambda-grid order.

If no calibration lambda reaches the target, the result is
`target_not_achieved`; no lambda is silently substituted and no test evaluation
is performed for that method.

Each frozen lambda is evaluated on its untouched test rows. Confidence
intervals use 2,000 deterministic percentile-bootstrap resamples over scenario
rows, with seeds derived from the split seed and a stable SHA-256 group key.

## Candidate-set uncertainty

Candidate policies use the calibration `graph_primary` lambda for the same
dataset, model, and measurement mode. Tested rules are:

- fixed Top-k for `k` in `1, 3, 5, 10, 15, 20`;
- cumulative absolute score mass at `0.80, 0.90, 0.95, 0.98, 0.995`;
- expansion from the top `1, 3, 5` seeds to sensitivity columns with absolute
  correlation at least `0.98`.

For targets `0.80` and `0.90`, calibration selection follows:

1. require complete-support coverage at or above the target;
2. minimise p90 candidate count;
3. minimise mean candidate count;
4. minimise Top-1 graph error;
5. use the fixed rule and parameter order.

If no rule reaches the target, the status is `target_not_achieved`, the rule
fields remain missing, and test metrics remain missing. The nearest rule is not
selected. A selected rule is frozen and evaluated on test scenarios. Test-best
rules are retained only as oracle diagnostics.

These sets are empirical synthetic candidate sets. They are not Bayesian
probabilities, posterior credible sets, field confidence regions, or estimates
of calibrated operational uncertainty.

## Hydraulic failure audit

The audit has one row for each of the 250 saved representative
dataset/scenario/leak-multiplier attempts. The original solver status and final
residual are read from
`local_linearity_representative_cases.csv`. Topology, source reachability,
demand/source balance, initial residual at the baseline-head warm start, and
sensitivity condition number are reconstructed from the unchanged network and
scenario files.

The current head-based solver satisfies pipe head loss by construction. The
saved evidence did not persist final heads or flows, so final minimum and
maximum head remain missing and the finite-state field states that limitation.
The saved scale-aware solver residual is used as the continuity diagnostic.

Failure categories are evaluated in this order:

1. `success`;
2. `topology_disconnected`;
3. `source_unreachable`;
4. `nonfinite_state`;
5. `optimizer_stagnation` when the saved optimiser message reports no progress;
6. `continuity_residual_failed`;
7. `headloss_residual_failed`;
8. `unknown_failure`.

Optional warm-start, continuation, scaled-tolerance, or increased-iteration
retries remain behind explicit flags. They are disabled in this run so the
original mechanism is documented before any solver behaviour changes. The
hydraulic equations are not modified.

## Evidence and claim classes

| Result row | Leak labels used for selection | Deployable interpretation |
| --- | ---: | --- |
| Calibration selection | As recorded by method | Policy-development evidence only |
| Frozen test evaluation | No test labels used in selection | Synthetic independent test evidence |
| Oracle diagnostic | Yes, test labels | Non-deployable upper bound |
| Hydraulic success/failure | Not a selection task | Numerical validity evidence only |

Results support claims about this synthetic scenario grid and saved hydraulic
attempts. They do not establish field performance, a universal solver winner,
new-seed generalisation, a posterior leak probability, or hydraulic validity
under an external engine.

## Reproduction

From the repository root:

```bash
python scripts/build_evaluation_protocol.py \
  --output-dir results/next_phase/evaluation_protocol_20260711
```

The command creates exactly the configured YAML, split manifest, three
consolidated result CSVs, and one readout Markdown file in the output directory.
