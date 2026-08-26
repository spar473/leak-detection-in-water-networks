# map_reduced (placeholder - not generated)

Reserved for the **controlled** `map_reduced` comparator: the existing
map/topology-driven reduction algorithm in
`scripts/generate_realistic_map_network.py`, run **unchanged** against the
canonical parent in `../parent/`.

Nothing has been generated here. It is deliberately empty so that the comparison
is not confounded: the comparator must descend from the same frozen parent as
`exact_reduced` and `heuristic_reduced`, not from a separate GIS fetch.

The existing 45-node / 12-sensor map-reduced network remains at
`data/current/titahi_bay_gloaming_hill_n45_sensors12/` and is the historical
project baseline, a different experimental arm. It is not a substitute for this
controlled comparator, and this directory must never be populated by copying it.

The reduction algorithm itself is unchanged by the parent workstream, so the
comparator can be produced later without any scientific drift.
