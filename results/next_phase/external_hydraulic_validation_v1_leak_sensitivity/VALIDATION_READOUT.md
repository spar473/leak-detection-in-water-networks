# External Leak And Sensitivity Validation Readout

## Representative gate

Result: **PASS**.

- near node 23 (1 source hops): PASS
- middle node 41 (5 source hops): PASS
- far node 4 (16 source hops): PASS

## Attempt history

- Attempt 1: FAIL; classification: epanet_binary_result_precision.
- Attempt 2: FAIL; classification: epanet_warning_code_misclassified_as_failure.
- Attempt 3: PASS; classification: all_frozen_checks_passed.

## Full non-source sensitivity matrix

Result: **FAIL**.

- `all_local_converged`: `True`
- `all_epanet_converged`: `True`
- `finite_matrices`: `True`
- `matrix_shape`: `[12, 44]`
- `relative_frobenius_error`: `0.002006461979467255`
- `normalised_max_entry_error`: `0.002165430020728702`
- `minimum_column_cosine_similarity`: `0.9999999975634585`
- `median_column_cosine_similarity`: `0.9999999999392559`
- `maximum_column_normalised_mae`: `0.0018450091955962006`
- `singular_value_relative_l2_error`: `0.0020063370961958425`
- `saved_local_relative_frobenius_error`: `1.3631723374984797e-07`

Failure classification: `saved_cache_provenance_mismatch`.

All external-engine physics criteria pass, but the saved inverse-pipeline matrix predates later solver and warm-start changes and misses the frozen cache-reproduction threshold.

## Decision

The full sensitivity gate is closed. Do not proceed to external-truth inverse testing.
