# Canonical Parent Network — Titahi Bay / Gloaming Hill

`parent_dataset_id`: `titahi_bay_gloaming_hill_parent_v1`

The common, provenance-preserving hydraulic reference graph for the Option B
network-reduction study. Every reduction method (`map_reduced`,
`exact_reduced`, `heuristic_reduced`) must descend from this package.

Regenerate with:

```bash
python scripts/network_design/build_parent_network.py --determinism-check
```

## What this is — and is not

| | |
| --- | --- |
| **Is** | The cleaned, largest-connected-component water-main graph derived from one frozen public-GIS snapshot, with stable identities and full source-record provenance |
| **Is not** | A reduced network, a solver-ready package, a calibrated Titahi Bay digital twin, or an ancestor of the checked-in n45/s12 baseline |

**No hydraulic reduction of any kind has been applied.** No degree-2
contraction, no parallel hydraulic equivalence, no dead-end pruning, no demand
aggregation.

**Nothing has been invented.** There are no parent demands, no parent sensors
and no parent leak candidates. Zero demand has deliberately *not* been assigned
as a placeholder — the demand vector is absent, and `parent_network.json` sets
`"demands": null` with `"is_solver_ready": false`.

## Source

| | |
| --- | --- |
| `source_snapshot_id` | `map_backed_titahi_bay_20260613` |
| Path | `data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/` |
| Origin | Wellington Water / PCC 3 Waters Underground Services ArcGIS MapServer |
| Verification | All five layer files sha256-verified against the snapshot's `PROVENANCE.md` on every build (see `source_snapshot.json`) |
| Live fetch | None. No network access is used by the parent build. |

The snapshot reproduces every raw/pre-reduction statistic recorded in
`data/current/titahi_bay_gloaming_hill_n45_sensors12/metadata.json` exactly
(4547 raw nodes, 2710 raw edges, 770/869 largest component, all five
`attribute_sources` categories, source identity and coordinates). It is **not**
a proven byte-exact ancestor of that dataset's 45-node/12-sensor selection.

## Size

| Quantity | Value |
| --- | --- |
| Parent nodes | 770 |
| Parent hydraulic pipes | 869 |
| Source records mapped into the parent | 872 (869 + 3 retained parallel records) |
| Connected | yes |
| Independent loops | 100 |
| Degree histogram | 1:123, 2:350, 3:273, 4:24 (max degree 4) |
| Total pipe length | 39,569.62 m |
| Pipe length min / median / max | 0.33 / 16.24 / 389.52 m |

## Identities

| Field | Design |
| --- | --- |
| `parent_node_id` | `PN0000`–`PN0769`. Index 0 is the source/boundary node; remaining nodes ordered by (latitude, longitude). Deterministic for this frozen snapshot. |
| `parent_pipe_id` | `PP0001`–`PP0869`, ordered by (min node index, max node index). Deterministic for this frozen snapshot. |
| `coordinate_key` | `lat_lon` at 7 dp (~1 cm) — a numbering-independent cross-check that a node still denotes the same physical location. |
| Source asset IDs | Kept in their own columns (`representative_source_asset_id`, `source_asset_id`). Never overloaded as parent identities. |

Stability scope: these identities are guaranteed stable **within this frozen
source snapshot and datasets derived from it**. No claim is made that they
survive an arbitrary future live ArcGIS fetch.

## Source/boundary node

| | |
| --- | --- |
| `parent_node_id` | `PN0000` (node index 0) |
| Asset | `PCC_PWRS261`, Gloaming Hill reservoir, DMA `Gloaming_Hill` |
| Coordinates | −41.1073853, 174.84968369 |
| Degree | **1** |
| Protected | **yes** |

`PN0000` has degree 1 and is protected regardless. It must never be classified
removable by a degree-based rule. `validation_summary.json` asserts this.

Its `elevation_m_context_only` is the reservoir's real GIS `TWL_m` (89.66 m);
every other node carries the deterministic synthetic surface value. The current
solver uses a zero-reference head, so elevation is contextual only.

## Cleaning rules

| Rule | Name | Records |
| --- | --- | --- |
| CR-1 | sub-tolerance snapped self-loop exclusion | 426 |
| CR-2 | parallel source-record preservation | 22 pairs (3 in-parent), 0 records dropped |
| CR-3 | study-component scope | 1860 |

Full rule text, justification and audit statistics are in `metadata.json`
(`cleaning_rules`, `snapped_self_loop_audit`, `parallel_record_audit`).

Record accounting closes exactly:

```text
3158 raw water-main line-part records
 =  872 mapped into the parent
 +  426 excluded (CR-1, snapped self-loop)
 + 1860 excluded (CR-3, outside the study component)
```

Every excluded record keeps its asset ID, full geometry, geometric length, GIS
diameter/material/install year, and — where its snapped node is inside the
parent — the related `parent_node_id`.

## Component selection

**Verdict A**: the 770-node component remains justified as the parent study
network. No fragment is merged. Two source/boundary assets were found outside
it and both are recorded rather than merged: the Gloaming Hill reservoir's own
outlet manifold (7 nodes, 18.55 m undigitised gap, upstream of the fixed-head
boundary and therefore hydraulically inert) and the Tuna Terrace reservoir
cluster (a different DMA — merging it would introduce a second source).

Evidence and reasoning: `component_audit_summary.json`; per-component detail
for all 1939 components: `component_audit.csv`.

## Attribute coverage (869 parent pipes)

| Attribute | Real | Imputed |
| --- | ---: | ---: |
| length | 869 (100%) | 0 |
| diameter | 869 (100%) | 0 |
| material | 835 (96.1%) | 34 |
| install year | 373 (42.9%) | 496 |
| Hazen–Williams C | 0 | 869 (100%) |

Roughness is **always** imputed from the material profile — it is not a GIS
attribute. Every pipe row carries an explicit `*_source` and `*_is_real` pair.

## Files

| File | Contents |
| --- | --- |
| `parent_nodes.csv` | 770 nodes: identities, coordinates, degree, source/boundary flag |
| `parent_pipes.csv` | 869 hydraulic pipes: topology, length/diameter/roughness/material/age, `hazen_williams_r_si`, real-vs-imputed provenance, parallel-bundle flags, geometry |
| `parent_pipe_source_records.csv` | 872 rows — every source record behind every parent pipe, including retained parallel records, each with its own geometry and GIS attributes |
| `excluded_source_records.csv` | 2286 excluded records with reason, rule, geometry and related parent node |
| `parallel_record_audit.csv` | all 22 multi-record endpoint pairs, classified |
| `component_audit.csv` | all 1939 components with size, length, diameters, gap to the study component, nearest reservoir, classification and verdict |
| `component_audit_summary.json` | aggregate component evidence and the selection verdict |
| `parent_node_roles.csv` | protected roles and topological diagnostics (hydraulic eligibility deliberately undetermined) |
| `parent_network.json` | machine-readable topology and hydraulic properties; `demands: null` |
| `network_statistics.json` | parent statistics and attribute coverage |
| `source_snapshot.json` | snapshot identity and per-file sha256 verification |
| `validation_summary.json` | 23 validation checks + deterministic-regeneration result |
| `metadata.json` | generation metadata, cleaning rules, audits, explicit absences |
| `MANIFEST.json` | sha256 and byte size of every file above |

## Node roles

`parent_node_roles.csv` records only what is objectively known:

* `is_protected` is true for the source/boundary node **only**;
* `topological_class` (`terminal_degree_1`, `series_degree_2`,
  `junction_degree_3_plus`) is a **diagnostic**, not an eligibility decision;
* `hydraulic_reduction_eligibility` is
  `undetermined_parent_roles_not_yet_defined` for **every** node, because parent
  demand, sensor and leak-candidate roles have not been designed. No node is
  declared exact-reduction eligible on `degree == 2` alone.
