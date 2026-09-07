# parent_experiment — shared experimental roles in parent coordinates

`parent_experiment_id`: `titahi_bay_gloaming_hill_parent_experiment_v1`
`experimental_role_definition_version`: `1.0.0`

The controlled experiment expressed in **canonical parent coordinates**
(`PN0000`..`PN0769`), so every reduction arm can be compared against the same
spatial support without geometric remapping.

Generated alongside the controlled arm by:

```bash
python scripts/network_design/build_map_reduced_controlled.py --determinism-check
```

## Why this is a sibling of `../parent/` rather than part of it

`../parent/` is the canonical structural and provenance package. It is kept
byte-identical: this phase adds experimental roles as an **additive artefact**
in its own directory rather than editing the parent's files, so parent
provenance and experimental design stay independently verifiable.

`topological_class` is carried through from `../parent/parent_node_roles.csv`
unchanged and is kept separate from the experimental role columns.

## How roles were assigned

Every role descends from the controlled `map_reduced` arm through the
`parent_node_id` carried on each retained node during reduction.

**No nearest-coordinate matching was used anywhere, and no historical n45/s12
role was mapped onto the parent.**

## Role counts (770 parent nodes)

| Role | Count |
| --- | ---: |
| source/boundary | 1 |
| comparison anchor | 45 |
| nonzero experimental demand | 44 |
| sensor | 12 |
| leak candidate | 9 nodes (10 candidate records) |
| **protected** | **45** |
| not protected, role-complete | 725 |

A parent node is protected if it is **at least one** of: source/boundary,
comparison anchor, nonzero experimental demand location, sensor, or leak
candidate. `protected_reasons` records **all** applicable reasons, not just the
first. The protected set is exactly the union of the declared roles, and equals
the 45 comparison anchors.

## Demand semantics — read this before using the demand columns

These are **experimental control demands** derived from the controlled
`map_reduced` experimental design. They are **not** a claim about the real
spatial distribution of water demand in Titahi Bay / Gloaming Hill.

> `experimental_demand = 0` means **no load was assigned to that parent node
> under this controlled synthetic experiment**. It does **not** mean the true
> physical demand there is zero.

726 of 770 parent nodes carry zero experimental demand for exactly that reason.

Totals reconcile exactly with the controlled arm: base demand 0.721273 L/s in
both, difference 0.0; and across all 336 demand states the maximum absolute
per-state difference is 0.0.

One node needs care when filtering: the **source/boundary node `PN0000` carries
the negative balancing demand** (−0.721273 L/s) that closes continuity, not a
consumption load. It is therefore recorded with `has_experimental_demand =
False` while `experimental_base_demand_lps` is negative, and it is excluded from
the consumption total. Every *other* node with `has_experimental_demand = False`
carries exactly `0.0`. Filter on `has_experimental_demand`, not on
`experimental_base_demand_lps != 0`.

## Exact-reduction eligibility is deliberately undetermined

Every node records `exact_reduction_eligibility = not_yet_determined_next_phase`.
No node is marked eligible and no contraction has been performed. Hydraulic
eligibility will be determined in the next phase from topology + protected roles
+ hydraulic rules.

## Files

| File | Contents |
| --- | --- |
| `parent_experimental_roles.csv` | one row per parent node: identity, coordinates, degree, `topological_class`, `is_source_boundary`, `is_comparison_anchor`, `map_reduced_node_id`, `has_experimental_demand`, demand values, `is_sensor`/`sensor_id`, `is_leak_candidate`/`leak_candidate_ids`, `is_protected`, `protected_reasons`, `role_status`, `exact_reduction_eligibility`, `role_provenance` |
| `parent_experimental_demand_timeseries.csv` | the controlled 14-day series relabelled into parent coordinates |
| `parent_experiment_definition.json` | provenance, protection rule, role counts, demand reconciliation, sensor and leak-candidate parent IDs |
| `MANIFEST.json` | sha256 and byte size of each file above |
