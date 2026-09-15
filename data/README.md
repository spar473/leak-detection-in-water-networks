# Data Directory

This directory is organized around the current Titahi Bay / Gloaming Hill
map-backed research scenario. Older generated outputs are retained only when
they are useful for comparison or reproducibility.

## Current

Use `data/current/` for active experiments and dissertation figures.

Everything under `data/current/` is the `map_reduced` network design (see
`scripts/generate_realistic_map_network.py --network-design` and
`docs/PROJECT_GUIDE.md`): the current map/topology-driven reduction
methodology that produces the Titahi Bay / Gloaming Hill n45/s12 network,
and the reference network the existing sensitivity, localisation,
inverse-estimation, and sensor-placement evidence was built against. It
stays unchanged and reproducible while the canonical parent and its reductions
are developed under `data/network_design/` (below).

- `titahi_bay_gloaming_hill_n45_sensors12/`
  - Canonical current dataset.
  - 45 nodes, 61 pipes, 12 topology-aware hypothetical pressure sensors.
  - Source: `PCC_PWRS261` Gloaming Hill at `-41.1073853, 174.84968369`.
  - Scenario: `scenario_2leaks/`.
- `titahi_bay_gloaming_hill_n45_sensors8/`
  - Same 45-node public-GIS-backed topology with a more conservative 8-sensor
    layout.
  - Scenario: `scenario_2leaks/`.
- `titahi_bay_gloaming_hill_n60_sensors12/`
  - Higher-detail 60-node public-GIS-backed topology for sensitivity checks.
  - Scenario: `scenario_2leaks/`.

The fixed map-backed datasets use the public Wellington Water / PCC GIS source
where available and prefer the Gloaming Hill DMA/source context. Historical
absolute leak ranges are not validated operating ranges: the n45 audit found
some larger than total consumer demand. Controlled follow-up experiments use
explicit demand fractions and hydraulic checks; see `docs/PROJECT_GUIDE.md`.

## Network Design

The controlled Parent/Exact/Map construction and Phase-9 decision are complete.
The 2026-09-12 representation follow-up consumes these packages read-only and
writes to `results/representation/`. The historical n45/s12 under `data/current/`
is a separate lineage from the controlled 45-node Map arm; equal dimensions do
not imply interchangeable node IDs, demands, or sensor/candidate mappings.

`data/network_design/` holds the Option B network-reduction study: one canonical
`parent` network and the named reductions that must all descend from it. It
replaces the former `data/redesigned/` scaffold, which held a README only and
had never produced a generated artifact.

```text
network_design/titahi_bay_gloaming_hill/
    parent/              POPULATED - canonical parent network
    map_reduced/         POPULATED - controlled 45-node / 61-edge comparator
    exact_reduced/       POPULATED - exact 179-node / 259-edge reduction
    parent_experiment/   POPULATED - shared demands, sensors, and candidates
    localisation_validation/  POPULATED - frozen full-state Phase 8 evidence
    phase9_decision/     POPULATED - Outcome A: stop at Exact
    heuristic_reduced/   INACTIVE - explanatory placeholder; Phase 10 not built
```

`parent/` is the cleaned, provenance-preserving 770-node / 869-pipe water-main
graph derived from the frozen raw-GIS snapshot
`data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/`. Regenerate it
only in an explicitly authorised rebuild with:

```bash
python scripts/network_design/build_parent_network.py --determinism-check
```

The Parent geometry package itself carries no experimental demands, sensors,
or leak candidates. The completed `parent_experiment/` package assigns shared
roles and controlled demands for the reduction studies. See the Parent's
`DATASET_CARD.md` and the experiment manifest for the distinct contracts.

The `data/current/` n45/s12 network above and this tree are **separate
experimental arms**. The frozen snapshot reproduces every raw/pre-reduction
statistic in the n45/s12 `metadata.json` exactly, but is not a proven byte-exact
ancestor of that dataset's 45-node/12-sensor selection (see the snapshot's own
`PROVENANCE.md`). Do not describe the n45/s12 dataset as generated from it, and
do not replace `map_reduced/` by copying it. The controlled comparator was built
by applying the existing map-reduction algorithm to `parent/`.

`scripts/generate_realistic_map_network.py --network-design` is unchanged in
behaviour; its `redesigned` structural placeholder now defaults to
`data/network_design/titahi_bay_gloaming_hill/redesigned/` (a path change only),
and `map_reduced` still defaults to the canonical n45/s12 directory under
`data/current/` exactly as before. Every package written under a given
`--network-design` records that identity in its own `metadata.json`, so
downstream results stay attributable and designs cannot silently overwrite one
another.

## Previous Generated

Use `data/previous_generated/` only for looking back at older experiments that
may still help interpretation.

- `map_backed_titahi_bay_20260613/`: previous accepted map-backed Titahi Bay run
  before the current directory cleanup.
- `research_pipeline_map_network_offline_n35/`: older offline/proxy research
  pipeline map network.
- `titahi_bay_synthetic_n60_base/` and `titahi_bay_synthetic_n60_2leaks/`:
  older synthetic Titahi-style baseline and scenario.

## Archive

Use `data/archive/` for obsolete data that should not drive new experiments.
Archived data is retained to avoid losing provenance, but current code and docs
should not point to it.

Existing tracked archive datasets remain versioned research evidence. New
working files retired during maintenance may be stored locally in ignored
archive locations, but a canonical or irreplaceable dataset must not be made
local-only without a documented reproduction or preservation decision.

## Scenario Generation

The scenario generator remains at `data/real_life_like/generate_scenario_from_real.py`
for compatibility. Its default `--real-folder` points at the canonical current
dataset.

Use `docs/REPRODUCTION.md` for the maintained generation command, split rules,
safe output-directory policy, and the exact role of each dependency environment.
