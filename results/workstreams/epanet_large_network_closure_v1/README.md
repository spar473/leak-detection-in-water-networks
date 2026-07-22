# EPANET large-network closure v1

This separate, versioned workstream tests whether the frozen Phase 3 n100/n150
failures were primarily local-solver failures and whether large-network
sensitivity matrices also show worse linear leak-localisation ambiguity.

Evidence is limited to matched-equation, steady-state, demand-driven,
Hazen-Williams simulations with zero junction elevation and source-referenced
heads. It is not a corrected Phase 3 result, calibrated-pressure evidence, or
field/operational validation.

Use `scripts/run_epanet_large_network_closure.py --help` for stage commands.
Every summary is regenerated from retained row-level outputs. Failed baselines,
perturbations, incomplete matrices, and inverse failures remain in their declared
denominators.
