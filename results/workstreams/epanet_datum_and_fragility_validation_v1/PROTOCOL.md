# EPANET datum and fragility validation v1 protocol

The matched v2 DD, zero-elevation, Hazen-Williams model is reused without
changing topology, demands, candidates, perturbation size, or solver settings.
Only the reservoir/reference head is incremented.  A positive `1e-6 m` margin
is added to the deterministic offset `max(0, -minimum_pressure + margin)`.

The numerical-observation perturbation stress uses the frozen absolute grid and
three deterministic repeats at non-zero levels.  It is not a sensor-noise or
operational model.  Material Top-1 decline is predeclared as >=0.10 absolute,
median flipping as >=0.50, and plateau proximity as <=0.02 absolute from the
`1e-2 m` Top-1 rate.
