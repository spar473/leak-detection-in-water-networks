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
stays unchanged and reproducible while a second design is developed under
`data/redesigned/` (below).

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

All current datasets use the public Wellington Water / PCC GIS source where
available, prefer the Gloaming Hill DMA/source context, and bound candidate leak
rates to the local graph scale.

## Redesigned

Use `data/redesigned/` for the new network design being developed to sit
alongside the `map_reduced` network described above. It is a scaffold only:
no redesigned topology has been generated yet, and nothing under
`data/current/` is affected by its presence. Generate into it with
`scripts/generate_realistic_map_network.py --network-design redesigned`,
whose default output directory is `data/redesigned/titahi_bay_gloaming_hill/`
(no node/sensor-count suffix, since the redesign may change either). Every
package written under a given `--network-design` records that identity in its
own `metadata.json` (`network_design: "map_reduced"` or `"redesigned"`), so
downstream results stay attributable and the two designs' outputs cannot
silently overwrite one another.

`redesigned` is a structural placeholder name, not yet a scientific method
identity. The intended eventual architecture is a single canonical
`parent` network (source-GIS-derived, pre-reduction) with multiple named
reductions built from it: `map_reduced` (current, above), `exact_reduced`
(topology-preserving reduction; not yet implemented), and `heuristic_reduced`
(only later, if required). Nothing under `data/redesigned/` currently
implements `parent`, `exact_reduced`, or `heuristic_reduced` generation.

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
