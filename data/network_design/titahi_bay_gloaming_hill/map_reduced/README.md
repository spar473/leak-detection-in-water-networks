# map_reduced — controlled arm

`dataset_id`: `titahi_bay_gloaming_hill_map_reduced_controlled_v1`

The **control experiment** for the Option B network-reduction study: the existing
map-reduction methodology applied to the frozen canonical parent in `../parent/`.

Regenerate with:

```bash
python scripts/network_design/build_map_reduced_controlled.py --determinism-check
```

## What makes this the *controlled* arm

The only graph input is `../parent/`. No GIS reconstruction and no live ArcGIS
access occur. Because `exact_reduced` and `heuristic_reduced` will descend from
that same parent, differences between the arms are attributable to the reduction
method rather than to different source assumptions.

The reduction is scientifically unchanged: every step calls
`generate_realistic_map_network` directly — `reduce_asset_graph_if_needed`
(farthest-point selection → shortest-path reconnection → MST → additional edges
→ path property aggregation), then `choose_sensor_nodes`,
`build_nodes_dataframe`, `build_pipes_dataframe`, `generate_demand_timeseries`
and `generate_leak_tables`, in the generator's own order with seed `20260606`.
Nothing is reimplemented and nothing is redesigned.

| | |
| --- | --- |
| Nodes | 45 |
| Pipes | 61 |
| Sensors | 12 |
| Leak candidates | 10 (on 9 distinct nodes) |
| Total base demand | 0.721273 L/s |
| Hydraulic solve | converged, residual 2.69e-13, 188 iterations |

## This is not the historical n45/s12 network

`data/current/titahi_bay_gloaming_hill_n45_sensors12/` is a **different arm**:
prior-project continuity evidence produced from an uncommitted live GIS fetch.
It is **not** this dataset's parent, and this dataset is not an attempt to
reproduce it. The shared RNG stream starts fresh here because the raw-GIS
ingestion draws happen during parent construction instead, which is the
documented reason the two selections differ.

`metadata.json` carries a descriptive comparison of the two (42 of 45 retained
node coordinates coincide, 11 of 12 sensor locations, 4 leak-candidate
locations). That comparison is **documentation only** — no geometric matching
between the arms was used to define any role here.

## Parent provenance

Parent identity is carried *through* the reduction as a node attribute, so the
0..44 relabelling never loses it and nothing is inferred geometrically
afterwards.

| File | Contents |
| --- | --- |
| `map_reduced_node_parent_crosswalk.csv` | each of the 45 reduced nodes → exactly one `PN####` |
| `map_reduced_edge_parent_paths.csv` | each of the 61 reduced pipes → its ordered parent path (`PN####` chain, `PP####` chain, source asset IDs), with a length cross-check |

`network.json` also carries `parent_node_id` on every node and
`parent_path_node_ids` / `parent_path_pipe_ids` on every edge.

Every path is validated as contiguous in the canonical parent, with endpoints
matching the node crosswalk and every referenced `PP####` resolving.

## Shared hydraulic parent semantics

The canonical parent's solver-facing graph carries exactly **one hydraulic
representative per endpoint pair**. This representative-only parallel handling
is a canonical-parent modelling assumption for the core experiment and is shared
identically by `map_reduced`, `exact_reduced` and `heuristic_reduced`.
`PP0197`'s representative is deliberately unchanged. Non-representative parallel
records remain fully retained in the parent's provenance layer.

## Files

`nodes.csv` · `pipes.csv` · `sensor_nodes.csv` · `demand_timeseries.csv` ·
`leak_candidates.csv` · `leak_events.csv` · `network.json` ·
`map_reduced_node_parent_crosswalk.csv` · `map_reduced_edge_parent_paths.csv` ·
`hydraulic_validation.json` · `validation_summary.json` (32 checks) ·
`metadata.json` · `MANIFEST.json`

The parent-coordinate experimental roles derived from this arm live in
`../parent_experiment/`.

## Not implemented here

Degree-2 contraction, series resistance equivalence, dead-end pruning,
parallel-aware parent hydraulics, heuristic skeletonisation, sensor
re-optimisation, demand redistribution, new leak-candidate selection,
sensitivity matrices, inverse estimators.
