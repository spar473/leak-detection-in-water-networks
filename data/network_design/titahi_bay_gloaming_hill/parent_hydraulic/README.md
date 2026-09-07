# parent_hydraulic - titahi_bay_gloaming_hill_parent_hydraulic_v1

The canonical parent made **hydraulically executable**, without modifying the
canonical parent provenance package itself.

```
../parent/            topology and pipe properties  (unchanged)
../parent_experiment/ lifted controlled demands     (unchanged)
        |
        v
parent_hydraulic/     solver-facing parent case + 336-state validation
```

## Conventions

* `PN0000` is the fixed-head source boundary at solver index 0; its head is the
  reference head, identical to the controlled `map_reduced` arm.
* `PN0000` carries a demand entry of **exactly 0.0**. Its negative balancing
  accounting value from `parent_experiment` is never imposed as an ordinary
  junction demand - source throughput is recovered from continuity and then
  checked against the declared value (max difference
  9.000e-09 m3/s).
* The other 725 nodes carry zero experimental consumption
  demand **by definition of this controlled experiment**. That is not a claim
  that real demand there is zero.
* `elevation_m_context_only` is **not** introduced as a hydraulic input: the
  current solver does not consume node elevation.
* Resistances are recomputed at full precision by the solver's own
  `HeadLossModel.compute_resistance_coefficient`. The canonical parent's
  `hazen_williams_r_si` column is a rounded reporting value (~1e-6 relative) and
  is never used as hydraulic input.

## Convergence

All 336 controlled demand states converge:
336/336,
max residual 5.255e-12 against tolerance
1e-06.

The project solver roots continuity with `scipy.optimize.root(method="hybr")`.
On the 770-node parent that root-find **does not converge from the default
all-zero start**: the parent contains many branches whose true flow is exactly
zero, and `dQ/d(dh)` is unbounded at `dh = 0`. A deterministic damped-Newton
pre-solve on the *same* continuity equations supplies `initial_heads`. The
project solver remains the solver of record and reports the accepted residual;
no equation and no solver default was changed.

See `parent_hydraulic_validation.json` for all
12 checks.
