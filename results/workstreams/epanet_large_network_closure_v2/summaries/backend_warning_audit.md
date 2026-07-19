# EPANET backend-warning audit

All `2150` retained EPANET solve rows across
`25` networks carry toolkit warning code `6`. WNTR's
EPANET warning registry defines code 6 as negative pressure at one or more
junctions with positive demand.

Every row returned a finite state and passed the frozen project continuity gate
of `1.0e-08 m3/s`; the largest retained continuity
residual was `7.36944609e-14 m3/s`. The matrix-completion label is
therefore valid under the preregistered algebraic gate, but it is not a claim
of pressure-feasible, calibrated, operational, field, or independent nonlinear
hydraulic validity. The warning rows remain in
`hydraulics/warnings_and_failures.csv` and are not silently discarded.
