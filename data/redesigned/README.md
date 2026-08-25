# Redesigned Network (scaffold)

This directory is reserved for the `redesigned` network design. It exists so
that generated outputs for the redesigned network have a location that is
structurally separate from `data/current/` (the `map_reduced` network), and
so later experiments can compare the two designs without either overwriting
the other's artifacts.

`redesigned` is a structural placeholder name, not yet a scientific method
identity. The intended eventual architecture is a canonical `parent` network
(source-GIS-derived, pre-reduction) with named reductions built from it:
`map_reduced` (current, under `data/current/`), `exact_reduced`
(topology-preserving reduction), and `heuristic_reduced` (only later, if
required). None of `parent`, `exact_reduced`, or `heuristic_reduced`
generation exists yet.

No redesigned network has been generated yet. Topology, node/pipe selection,
GIS extraction rules, demand allocation, source/head assumptions, and sensor
placement for the redesign are all still to be defined — this directory is
structural scaffolding only, not a hydraulic redesign.

Generate into this location with:

```bash
python scripts/generate_realistic_map_network.py --network-design redesigned
```

which defaults `--output-dir` to `data/redesigned/titahi_bay_gloaming_hill/`
(no node/sensor-count suffix, since the redesign may change either) and
records `"network_design": "redesigned"` in the package's `metadata.json`.
Passing an explicit `--output-dir` overrides that default as usual.

See `data/README.md` and `docs/PROJECT_GUIDE.md` for the broader data-layout
conventions and the `map_reduced` canonical network this design will be
compared against.
