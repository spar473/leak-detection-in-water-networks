# EPANET large-network closure v2

This follow-up preserves v1 and extends the matched EPANET study to the frozen
25-network Phase 3 family, deterministic sensor-fraction comparisons, and a
fixed linear noise/drift stress. Clean rows are exact-matrix identifiability
ceilings, not independent nonlinear truth. No result is field or SCADA evidence.

All 2,150 retained EPANET solves emitted warning code 6 (negative pressure at
one or more positive-demand junctions). They passed the frozen finite-state and
continuity gate, but this warning prevents physical or operational validation
claims; see `summaries/backend_warning_audit.md`.
