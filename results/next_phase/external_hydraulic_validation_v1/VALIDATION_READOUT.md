# External Hydraulic Validation Readout

## Current gate

Micro-network result: **PASS**.

The comparison uses EPANET 2.2 through WNTR 1.5.0 under the preregistered zero-elevation, demand-driven, Hazen-Williams contract.

## Equation mapping

- EPANET pipe flow along the stored edge orientation equals negative local flow.
- EPANET source-referenced total head equals negative local `heads`.
- Each engine is checked against its own documented Hazen-Williams coefficient and diameter exponent.

## Metrics

- `epanet_converged`: `True`
- `epanet_error_code`: `None`
- `epanet_source_supply_m3s`: `0.003000000026077032`
- `finite_results`: `True`
- `inventory_exact`: `True`
- `local_converged`: `True`
- `local_residual`: `5.551115123125783e-17`
- `local_source_supply_m3s`: `0.003`
- `max_delivered_demand_abs_error_m3s`: `1.3783574108472418e-10`
- `max_demand_abs_error_m3s`: `0.0`
- `max_epanet_flow_analytic_abs_error_m3s`: `1.3783574108472418e-10`
- `max_epanet_head_analytic_abs_error_m`: `7.848032989532516e-06`
- `max_local_flow_analytic_abs_error_m3s`: `3.903127820947816e-18`
- `max_local_head_analytic_abs_error_m`: `5.828670879282072e-16`
- `sign_mapping_exact`: `True`
- `source_supply_abs_error_m3s`: `2.6077032026783353e-11`

## Frozen checks

- [x] `demand_error`
- [x] `epanet_converged`
- [x] `epanet_flow_analytic_error`
- [x] `epanet_head_analytic_error`
- [x] `finite_results`
- [x] `inventory_exact`
- [x] `local_converged`
- [x] `local_flow_analytic_error`
- [x] `local_head_analytic_error`
- [x] `sign_mapping_exact`
- [x] `source_supply_error`

## Attempt history

- Attempt 1: FAIL; classification: result_output_precision_metric_definition.
- Attempt 2: PASS; classification: all_frozen_checks_passed.

## Decision

The micro-network gate is open. Canonical n45 implementation may begin without changing the frozen thresholds.

## Canonical n45 baseline

Canonical result: **PASS**.

### Metrics

- `inventory_exact`: `True`
- `local_converged`: `True`
- `epanet_converged`: `True`
- `epanet_error_code`: `None`
- `finite_results`: `True`
- `node_count`: `45`
- `pipe_count`: `61`
- `head_mae_m`: `0.00014182430434679514`
- `head_max_abs_error_m`: `0.00019566144562170595`
- `head_scale_m`: `0.09744424372911453`
- `head_normalised_mae`: `0.0014554405567665221`
- `head_normalised_max_error`: `0.002007932312201279`
- `flow_mae_m3s`: `4.586623981307109e-09`
- `flow_max_abs_error_m3s`: `3.5708474679322505e-08`
- `flow_normalised_l1_error`: `4.501812904349756e-05`
- `active_pipe_count`: `61`
- `active_flow_direction_agreement`: `1.0`
- `local_max_continuity_abs_error_m3s`: `2.4235484118219634e-11`
- `epanet_max_continuity_abs_error_m3s`: `3.0711926519491064e-11`
- `local_source_supply_m3s`: `0.000699227`
- `epanet_source_supply_m3s`: `0.000699227093718946`
- `source_supply_abs_error_m3s`: `9.371894601518937e-11`

### Frozen checks

- [x] `inventory_exact`
- [x] `local_converged`
- [x] `epanet_converged`
- [x] `finite_results`
- [x] `local_continuity`
- [x] `epanet_continuity`
- [x] `source_supply`
- [x] `head_normalised_mae`
- [x] `head_normalised_max_error`
- [x] `flow_normalised_l1_error`
- [x] `active_flow_direction`

### Decision

The canonical baseline gate is open. Leak and sensitivity validation may be planned next.
