# Targeted local-solver intervention design

Status: design frozen, not executed within this timebox. Historical
`local_zero_start` and `local_flow_initialised` evidence remains unchanged.

The proposed diagnostic adds separately labelled
`local_baseline_head_warm_start` and `local_continuation_start`. The warm-start
path supplies the accepted no-leak baseline heads to each unchanged final
perturbation solve. The continuation path advances deterministically through
leak fractions `0.25, 0.50, 0.75, 1.00` of the frozen final perturbation
`1e-05 m3/s`, using only the immediately preceding accepted head state.
The final perturbation, 200-evaluation limit, project residual tolerance,
continuity gate, energy gate, and acceptance rules remain unchanged.

Every intervention row must retain baseline status, perturbation status,
function evaluations, project residual, continuity and energy validity,
runtime, recovered/lost-column flags, and common-success EPANET agreement.
No broad solver-option search or comparator overwrite is authorised.
