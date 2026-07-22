# Phase 1E External-Truth Inverse Readout

Completion: **PASS**.

The historical sensitivity cache was not overwritten. This comparison uses the separate Phase 1 current-solver matrix.

## Aggregate results

- all_node / current_local / nnls: Top-1 43.2%, Top-3 43.2%, mean graph error 0.818 hops.
- all_node / current_local / positive_ridge: Top-1 38.6%, Top-3 61.4%, mean graph error 0.795 hops.
- all_node / epanet / nnls: Top-1 68.2%, Top-3 68.2%, mean graph error 0.386 hops.
- all_node / epanet / positive_ridge: Top-1 31.8%, Top-3 81.8%, mean graph error 0.955 hops.
- candidate_constrained / current_local / nnls: Top-1 90.0%, Top-3 90.0%, mean graph error 0.100 hops.
- candidate_constrained / current_local / positive_ridge: Top-1 90.0%, Top-3 100.0%, mean graph error 0.100 hops.
- candidate_constrained / epanet / nnls: Top-1 100.0%, Top-3 100.0%, mean graph error 0.000 hops.
- candidate_constrained / epanet / positive_ridge: Top-1 90.0%, Top-3 100.0%, mean graph error 0.100 hops.

## Paired matrix comparison

- all_node / nnls: local-minus-EPANET Top-1 -25.0%; local losses/wins/ties 17/6/21.
- all_node / positive_ridge: local-minus-EPANET Top-1 +6.8%; local losses/wins/ties 3/6/35.
- candidate_constrained / nnls: local-minus-EPANET Top-1 -10.0%; local losses/wins/ties 1/0/9.
- candidate_constrained / positive_ridge: local-minus-EPANET Top-1 +0.0%; local losses/wins/ties 0/0/10.

## Claim boundary

This is noiseless, single-leak, zero-elevation model-form evidence. It is not field, SCADA, absolute-pressure, multiple-leak, or pressure-dependent leak validation.
