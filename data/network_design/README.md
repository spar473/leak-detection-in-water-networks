# Network Design Data

This tree holds the Option B network-reduction study: one canonical **parent**
network and the named reductions that must all descend from it.

See `docs/network_redesign_option_b_design_note.md` for the workstream scope and
`docs/PROJECT_GUIDE.md` for how this relates to the existing evidence base.

```text
network_design/
    titahi_bay_gloaming_hill/
        parent/              <- POPULATED: the canonical parent network
        map_reduced/         <- placeholder (controlled comparator, not built yet)
        exact_reduced/       <- placeholder (not built yet)
        heuristic_reduced/   <- placeholder (not built yet)
```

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
| `data/current/...n45_sensors12/` | historical project baseline | existing retained evidence |
| `data/network_design/.../parent/` + its reductions | frozen-source canonical parent and its controlled reductions | strictly controlled reduction-method comparisons |

Do **not** describe the n45/s12 dataset as having been generated from the
recovered snapshot. Only this tree's reductions may be compared against this
tree's parent.

## Predecessor

This tree replaces the earlier `data/redesigned/` placeholder, which held a
README scaffold only and had never produced a generated artifact. `redesigned`
was a structural placeholder name; the four directories above are the real
method identities from the design note.
