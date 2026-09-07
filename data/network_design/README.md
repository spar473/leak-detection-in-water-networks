# Network Design Data

This tree holds the Option B network-reduction study: one canonical **parent**
network and the named reductions that must all descend from it.

See `docs/network_redesign_option_b_design_note.md` for the workstream scope and
`docs/PROJECT_GUIDE.md` for how this relates to the existing evidence base.

```text
network_design/
    titahi_bay_gloaming_hill/
        parent/               <- POPULATED: the canonical parent network (770 / 869)
        map_reduced/          <- POPULATED: the controlled arm (45 / 61)
        parent_experiment/    <- POPULATED: shared roles in parent coordinates
        parent_hydraulic/     <- POPULATED: the parent made solver-facing + 336-state validation
        exact_reduced/        <- POPULATED: the analytically exact reduction
        hydraulic_comparison/ <- POPULATED: parent vs exact_reduced vs map_reduced heads
        sensitivity_validation/ <- POPULATED: sensitivity-matrix preservation across arms
        heuristic_reduced/    <- placeholder (not built yet)
```

Build order:

```bash
python scripts/network_design/build_parent_network.py --determinism-check
python scripts/network_design/build_map_reduced_controlled.py --determinism-check
python scripts/network_design/build_exact_reduced.py --determinism-check
python scripts/network_design/build_sensitivity_validation.py --determinism-check
```

The second reads `parent/` as its only graph input and writes both
`map_reduced/` and `parent_experiment/`. The third reads `parent/` plus
`parent_experiment/`, writes `parent_hydraulic/` and `exact_reduced/`, and
measures `map_reduced/` without modifying it. The fourth reads all of those and
writes `sensitivity_validation/`, modifying none of them.

## Shared sensitivity definition

`sensitivity_validation/` reuses the project's existing finite-difference
definition from `core.sensitivity.SensitivityAnalyzer` rather than
reimplementing one:

```text
A[i, j] = ( h_i(leak eps at candidate j) - h_i(no leak) ) / eps
```

with the forward-difference default and **eps = 1e-5 m3/s** - the value recorded
in the checked-in reference scenario metadata under
`data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks/`. That
epsilon is not a free parameter: it reproduces the checked-in reference matrix
to 1.2e-6 relative, while eps = 1e-4 and eps = 1e-6 disagree by 56% and 6.3%.
`A` is a finite-difference secant, not a true derivative, so every arm must use
the identical epsilon for the comparison to mean anything.

## Hydraulic conventions shared by every arm

The canonical `parent/` package is deliberately **not** solver-ready: it carries
no demand vector. `parent_hydraulic/` is where the parent becomes executable, by
combining parent topology and properties with the `parent_experiment/` lifted
demands. Every arm then uses the same conventions:

* `PN0000` is the fixed-head source at solver index 0 and its head is the
  reference head.
* The source carries a demand entry of **exactly 0.0**. Its negative balancing
  value is an accounting entry, never an imposed junction load; source
  throughput is recovered from continuity.
* `elevation_m_context_only` is not a hydraulic input - the solver does not
  consume node elevation.
* Resistances are recomputed at full precision from length/diameter/C. The
  `hazen_williams_r_si` column in `parent/parent_pipes.csv` is a **rounded
  reporting value** and must never be fed to a solver.

`exact_reduced/` is the one exception to the last point, and it is explicit
about it: its equivalent resistances cannot be recovered from any single
physical pipe, so its network JSON declares
`solver_resistance_mode = "explicit_equivalent_hazen_williams_r_si"` and the
solver consumes `equivalent_hazen_williams_r_si` directly. Datasets that do not
declare that mode are unaffected.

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

**Reduction-created parallelism is a different thing.** Exact series contraction
in a loopy graph can leave two or more hydraulic edges sharing one retained
endpoint pair. Those are combined exactly with
`r_eq = (sum_j r_j^(-1/n))^(-n)`. Because the solver-facing parent is a simple
graph, any such pair is provably created by the reduction framework and never a
re-activated original GIS parallel record. `exact_reduction.py` keeps the two
concepts textually and structurally separate.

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
