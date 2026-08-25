# Raw GIS snapshot provenance

Restored on branch `s2-research-network` for the Option B network-redesign
parent-network diagnostics task. Only this `raw_gis/` folder was restored --
the sibling generated artifacts that lived alongside it on `main` under
`data/previous_generated/map_backed_titahi_bay_20260613/` (network.json,
nodes.csv, scenario folders, etc.) were deliberately **not** restored, to
avoid reintroducing a historical generated-results package.

## Source

- Restored from: `main` at path
  `data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/`
  (git blob content, byte-identical; verified with `git hash-object`).
- Original commit chain: added as
  `data/real_life_like/map_backed_titahi_bay/raw_gis/` in `f1d6265`
  ("Regenerate GIS-backed Titahi Bay scenario", 2026-06-08), moved to this
  path by `34b30fd` ("Reorganize data around current Titahi Bay datasets",
  2026-06-14, a pure rename: 0 insertions/deletions). Unmodified on `main`
  since (verified: `git log --all -- <path>` shows only those two commits).
- Removed from the `s2-research` branch tree (along with the rest of
  `data/previous_generated/`) by `44f0553` ("Create focused S2 research
  workspace") when that branch was created; this restore does not touch
  `s2-research`, only this working tree on `s2-research-network`.
- Fetched from: Wellington Water ArcGIS MapServer
  `https://gis.wellingtonwater.co.nz/server1/rest/services/Councils/PCC_3_Waters_Underground_Services/MapServer`,
  layers `water_pipes` (13), `water_hydrants` (6), `water_valves` (7),
  `water_reservoirs_tanks` (8), `water_fittings_nodes` (12).

## Checksums (sha256, computed after restore)

| file | sha256 | bytes |
| --- | --- | --- |
| water_fittings_nodes.geojson | `8fcf500853257f9221840fb0e784425cd37f6aa4f16e138078de702765a3e35e` | 955067 |
| water_hydrants.geojson | `c3f959b9c8b6cde48d5a42382934f445ff5179f543094051192eb5c00b5a39a0` | 289513 |
| water_pipes.geojson | `a73a8df25d5a3b43f1d6a86b1cfeffa72f20c1cf540f39e7de1b8ea9787b0e2d` | 4911518 |
| water_reservoirs_tanks.geojson | `56e089f65c72394fdad5da1a5514b4167a4ee72c09b01dcf2fed938065d25e25` | 3152 |
| water_valves.geojson | `9556e4014197e6042f3999b91c087f7f9ab1404702b3f8825fbd092aaea76160` | 3177311 |

(git blob sha1 hashes for these files are the standard `git hash-object`
values recoverable from the commits above; not restated here since git
already tracks them once these files are committed.)

## What this snapshot does and does not establish

Loading this snapshot through the unchanged
`scripts/generate_realistic_map_network.py` parent-construction stage
(`load_local_gis_snapshot` + `build_graph_from_water_mains`, seed `20260606`,
`--preferred-source-dma Titahi_Bay,Gloaming_Hill`) reproduces, **exactly**,
every raw/pre-reduction statistic recorded in
`data/current/titahi_bay_gloaming_hill_n45_sensors12/metadata.json`:
`raw_water_graph_nodes` (4547), `raw_water_graph_edges` (2710),
`largest_component_nodes` (770), `largest_component_edges` (869),
`attribute_sources` (all five categories), and the source node identity/
coordinates (`PCC_PWRS261`, `-41.1073853, 174.84968369`).

It does **not** reproduce the exact 45-node/12-sensor selection currently
checked into `data/current/titahi_bay_gloaming_hill_n45_sensors12/` when run
through the (unmodified) reduction stage with the same seed and parameters
-- 9 of 12 sensor nodes match, 3 do not. This was confirmed to be a real
data difference, not run-to-run non-determinism (two fresh regenerations
from this snapshot with identical arguments reproduce each other exactly).
The generator's selection algorithm (`farthest_point_nodes`,
`reduce_asset_graph_if_needed`) has not changed since the commit that
produced the current canonical dataset (`git log --follow` on
`scripts/generate_realistic_map_network.py` shows only one commit after
that regeneration, `691de3f`, and it touched plotting code only). The most
consistent explanation is that the currently-checked-in canonical dataset
was generated from a separate, later live ArcGIS fetch whose raw response
was never committed -- `.gitignore` has excluded `data/current/**/raw_gis/`
since the same commit (`34b30fd`) that archived this snapshot, by design
("ignore generated current raw_gis snapshots ... so the active data tree
stays clean").

Treat this snapshot as a verified, aggregate-statistically-equivalent
capture of the same real-world Wellington Water infrastructure -- suitable
as a parent-network source for new work (e.g. `exact_reduced`) -- but not as
a proven byte-exact ancestor of the specific checked-in n45/s12 selection.
