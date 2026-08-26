# Network Design Data

This tree holds the Option B network-reduction study: one canonical **parent**
network and the named reductions that must all descend from it.

See `docs/network_redesign_option_b_design_note.md` for the workstream scope and
`docs/PROJECT_GUIDE.md` for how this relates to the existing evidence base.

```text
network_design/
    titahi_bay_gloaming_hill/
        parent/              <- POPULATED: the canonical parent network (770 / 869)
        map_reduced/         <- POPULATED: the controlled arm (45 / 61)
        parent_experiment/   <- POPULATED: shared roles in parent coordinates
        exact_reduced/       <- placeholder (not built yet)
        heuristic_reduced/   <- placeholder (not built yet)
```

Build order:

```bash
python scripts/network_design/build_parent_network.py --determinism-check
python scripts/network_design/build_map_reduced_controlled.py --determinism-check
```

The second reads `parent/` as its only graph input and writes both
`map_reduced/` and `parent_experiment/`.

## Shared hydraulic parent semantics

The canonical parent's solver-facing graph carries exactly **one hydraulic
representative per endpoint pair**. This representative-only parallel handling is
a canonical-parent modelling assumption for the core controlled experiment, and
it is shared identically by `map_reduced`, `exact_reduced` and
`heuristic_reduced`. `exact_reduced` must not use parallel-aware physics while
`map_reduced` uses representative-only physics.

Non-representative parallel records remain fully retained in
`parent/parent_pipe_source_records.csv`. A parallel-aware hydraulic-parent
sensitivity study may be possible later; it is not implemented.

## Why this tree exists separately from `data/current/`

`data/current/titahi_bay_gloaming_hill_n45_sensors12/` is the **historical
project baseline**: the 45-node / 12-sensor map-reduced network every retained
sensitivity, localisation, inverse-estimation and sensor-placement result was
produced against. It is unchanged and must stay unchanged.

The parent in this tree is built from a **different, frozen** raw-GIS snapshot
(`data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/`). That
snapshot reproduces every raw/pre-reduction statistic recorded in the baseline's
`metadata.json` exactly, but it is **not** a proven byte-exact ancestor of the
checked-in n45/s12 selection (see the snapshot's own `PROVENANCE.md`).

So the two are kept as separate experimental arms:

| Arm | What it is | Used for |
| --- | --- | --- |
| `data/current/...n45_sensors12/` | historical project baseline, from an uncommitted live GIS fetch | prior-project continuity/reference evidence |
| `data/network_design/.../parent/` + its reductions | frozen-source canonical parent and its controlled reductions | strictly controlled reduction-method comparisons |

Do **not** describe the n45/s12 dataset as having been generated from the
recovered snapshot, and do **not** call it the parent of `map_reduced/`. Only
this tree's reductions may be compared against this tree's parent.

The two arms happen to be similar in size (45/61 nodes/pipes, 12 sensors each)
and 42 of 45 retained node coordinates coincide, but they are distinct datasets
built from different source fetches. `map_reduced/metadata.json` records that
comparison as documentation only — no geometric matching between the arms is
used to define any role.

## Predecessor

This tree replaces the earlier `data/redesigned/` placeholder, which held a
README scaffold only and had never produced a generated artifact. `redesigned`
was a structural placeholder name; the four directories above are the real
method identities from the design note.
