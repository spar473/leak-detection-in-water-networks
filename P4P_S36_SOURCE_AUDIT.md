# P4P ENGSCI 700 — §3.6 Hydraulic Network Reduction: Source Verification Audit

Audit date: 10 October 2026 (Pacific/Auckland). This is a read-only implementation and evidence handover, not manuscript prose. No source code, network data, experiment output, documentation or LaTeX was modified. No network was regenerated, no simulation or test was run, and no branch, commit or push action was taken. Five small read-only Python scripts were run in the session scratchpad. They parsed retained CSV/JSON artefacts and reproduced the counts in C–F. They did not import project code or call the solver. Those figures are labelled **[audit recomputation]**.

**Bottom line.** §3.6 can be drafted **without new experiments**. The 770→179 reduction is a deterministic fixed point of four local exact operations. It is not a target count and it has not been shown to be globally minimal. Its exactness holds analytically for the declared steady, single fixed-head, demand-driven, passive Hazen–Williams model, as long as every nonzero injection (demand or leak) sits on a retained node. Numerical checks confirm it to floating-point precision on the declared state family and on leaks at the nine protected candidate sites. Three framing corrections are required (J): the protected set is inherited from the Map arm; the 336 states are one spatial demand pattern rescaled; and one archived head-scale statement is wrong.

---

## A. Repository state and authority

| Item | State at audit entry |
| --- | --- |
| Branch | `s2-research-final`, tracking `origin/s2-research-final` (`git status --short --branch`) |
| HEAD | `3005cb4f900dd47ac9c7c9f16340a203a2f5b454` ("Few docs update for the report writing", 2026-10-05) |
| Tracked modifications | None |
| Authorised write | This new file `P4P_S36_SOURCE_AUDIT.md` only |
| Verification meaning | Static source tracing + retained-artefact inspection; no fresh numerical reproduction, no manifest hash certification |

Pre-existing untracked paths, all preserved and not inspected for this section:

```text
P4P_S34_SOURCE_AUDIT.md
P4P_S35_SOURCE_AUDIT.md
inverse-model/notebooks/final_report_poster_figures.ipynb
inverse-model/notebooks/final_report_poster_figures_v2.ipynb
results/final/report_poster_figures_20261007/
results/final/report_poster_figures_20261007_v2/
results/final_report_figures_20261007_v1/
results/final_report_figures_20261010_a4/
results/final_report_figures_20261010_v3/
scripts/visual_reports/build_legacy_poster_package.py
scripts/visual_reports/final_report_poster.py
scripts/visual_reports/legacy_poster_package/
tests/test_final_report_poster_v2.py
tests/test_legacy_poster_package.py
```

`docs/REPOSITORY_MAINTENANCE.md:37-38` names `kevin-test` as the expected cleanup branch. That historical instruction does not authorise switching away from the current branch, so no switch was made.

**Authority order used.**
1. User scope; `AGENTS.md`; `docs/REPOSITORY_MAINTENANCE.md` (read in full).
2. `docs/CORRECTIONS.md` (read in full) and the superseding notes it indexes.
3. Retained package manifests and generated validation JSON under `data/network_design/titahi_bay_gloaming_hill/` and `results/representation/`. These outrank prose, as `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:72-75` states.
4. Current implementation: `scripts/network_design/*.py` and `forward-model-refined/core/*.py`.
5. Active guides: `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md` (read in full), `docs/PROJECT_GUIDE.md`, `docs/VALIDATION_CONTRACTS.md:66-153`, `docs/STAGE1_PREDECLARATION.md` (read in full).
6. Historical/superseded records: `docs/archive/E5_CLOSEOUT.md` (header `:3-13` marks it historical).

**Current code versus frozen provenance.** `scripts/network_design/exact_reduction.py` has two commits. `e26724f` (2026-08-27) built the reducer. `3837559` (2026-09-16) added only the `stop_after_operations` early exit to `ExactReducer.run()`. `git diff e26724f 3837559` shows nothing else in the reduction logic changed. The retained Exact package was generated on 2026-08-26T12:16:07Z with Python 3.12.10 / NumPy 2.0.0 (`data/network_design/titahi_bay_gloaming_hill/exact_reduced/metadata.json`). Its determinism record shows a second build bit-identical in nodes, edges, `r_eq`, operation log and crosswalk (`exact_reduced/hydraulic_exactness_validation.json:147-174`). Current source is therefore functionally the generator of record, but the package is the authority for every number.

**Sources inspected.**
- Implementation:
  - `scripts/network_design/exact_reduction.py` (all 893 lines)
  - `scripts/network_design/build_exact_reduced.py:1-90, 636-668, 976-1220, 1351-1427, 1800-1990`
  - `scripts/network_design/parent_hydraulics.py` (all)
  - `scripts/network_design/build_map_reduced_controlled.py:1-170, 294-486`
  - `scripts/generate_realistic_map_network.py:913-1040, 1142-1188, 1295-1580`
  - `scripts/network_design/build_sensitivity_validation.py:121-270`
  - `scripts/network_design/build_localisation_validation.py:40-56, 236-300`
  - `scripts/representation_study/build_e5_rungs.py:60-180`
  - `scripts/representation_study/build_e5_1f_linear.py:225-255`
  - `scripts/representation_study/arms.py`
  - `forward-model-refined/core/hydraulics.py:14-90`
  - `forward-model-refined/core/solver.py:20-185`
- Tests: `tests/test_exact_network_reduction.py` (test inventory plus `:186-225, :841-866`).
- Retained packages under `data/network_design/titahi_bay_gloaming_hill/`:
  - `exact_reduced/`: `reduction_statistics.json`, `hydraulic_exactness_validation.json`, `exact_reduction_operations.json`, `exact_reduction_eligibility.csv`, `exact_reduced_pipes.csv`, `exact_reduced_node_parent_crosswalk.csv`, `removed_parent_pipes.csv`, `exact_reduced_state_convergence.csv`
  - `parent_hydraulic/parent_hydraulic_validation.json`
  - `parent_experiment/`
  - `map_reduced/`: `pipes.csv`, `map_reduced_edge_parent_paths.csv`, `hydraulic_validation.json`, `network.json`
  - `hydraulic_comparison/hydraulic_comparison_summary.json`
  - `phase9_decision/`: `runtime_summary.csv`, `runtime_environment.json`
- Representation and candidate-density results:
  - `results/representation/e5_20260915/`: `e5_forward_map_gate.json`, `1G_continuous_curve/1G_summary.json`
  - `results/representation/e5_rerun_noisebank_20260916/1F_linear/1F_linear_summary.json`
  - `results/representation/e5_rungs_clean_20260921/`: `manifest.json`, `figures/tables/nonlinear_tractability.csv`
  - `results/candidate_density/candidate_density_followup_20260923/04_tables/`: `c2_h4_dead_end_exactness.json`, `stratum_summary.csv`
- Protocols: `docs/STAGE1_PREDECLARATION.md`; `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md:25-150`.

**NOT FOUND in the repository:** the frozen Report Plan v1.1, the provisional Prism §3.3–3.5 text, and any bibliography or `.bib` citing Moser et al. (2015) or skeletonisation literature. A search for `moser`/`skeleton` across `docs/` and the mid-year `.tex` found none. Also not found: any agreed record dividing Semester-1 and Semester-2 work between team members.

Citation convention: all `file:line` references are repository-relative to this working tree. Package-file names without a directory continue the package named in that subsection.

---

## B. Canonical Parent model, protected nodes and demands

### B1. Source data and geographic realism

- **Source data.** The source is a frozen, checksum-verified public-GIS snapshot, `map_backed_titahi_bay_20260613`. It holds five Wellington Water GeoJSON layers restored from Git history; no live fetch was made (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:496-520`; provenance `data/previous_generated/map_backed_titahi_bay_20260613/raw_gis/PROVENANCE.md`).
- **Snapping and component selection.**
  - Endpoints were snapped at 1 m. The raw graph had 4,547 nodes, 2,710 edges and 1,939 components.
  - The selected rank-0 component has 770 nodes, 869 solver-facing pipes, 100 independent loops and 39,569.62 m of main (`:531-544`).
- **Record reconciliation.** 3,158 raw line parts = 872 mapped + 426 CR-1 snapped self-loops + 1,860 outside-component (`:585-594`). Three in-component GIS parallel bundles keep representative-only solver semantics (`:620-644`).
- **What is geographically real.**
  - Pipe geometry, length (869/869 real) and diameter (869/869 real).
  - Material is real for 835 pipes and imputed for 34.
  - Hazen–Williams *C* is imputed for all 869 pipes from the material profile (`:655-661`).
  - Install year is not a solver input (`:663-670`).
- **Valves.** The valve and hydrant layers are read only as asset points (`scripts/generate_realistic_map_network.py:678-700`). No valve status, pump, tank or control element exists in the solver graph (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1811`).
- **Boundary and elevation.**
  - `PN0000` is a single fixed-head source at 0 m. It is an algebraic boundary near Gloaming Hill, not the reservoir asset; the upstream manifold is excluded (`:566-574, :847-853`).
  - Elevation is contextual metadata, not a solver input (`:176`, `:850-853`).
- **Verdict on realism: synthetic hydraulic model informed by geographical data. It is not physically calibrated.** `parent/DATASET_CARD.md:20` lists "a calibrated Titahi Bay digital twin" under **Is not**. `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:133-138` and `:1801, :1823` say the same.

### B2. Counts, connectivity and pipe law

| Quantity | Value | Evidence |
| --- | ---: | --- |
| Nodes / pipes / sources | 770 / 869 / 1 (`PN0000`) | `exact_reduced/reduction_statistics.json:2-3`; `parent_hydraulics.py:52, 165-166` |
| Independent loops (cyclomatic number) | 100 = 869 − 770 + 1 | `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:535`; **[audit recomputation]** |
| Degree distribution | 123 deg-1, 350 deg-2, 273 deg-3, 24 deg-4 | `:551-552`; **[audit recomputation]** from `exact_reduction_eligibility.csv` |
| Demand-bearing nodes | 44 (all non-source) | `parent_hydraulic/parent_hydraulic_validation.json` check `no_demand_invented_outside_the_44_consumption_nodes` |
| Zero-demand nodes | 726, including the source's solver input | same check; `parent_hydraulics.py:238-248` |
| Head field (fixed source = 0) | 0 to 0.006242751809745527 m | `parent_hydraulic_validation.json` `head_field` |

- **Solver law.**
  - Pipe head loss: Δh = r·sign(Q)|Q|^1.852 with r = 10.67·C^−1.852·L/D^4.87, D in m (`forward-model-refined/core/hydraulics.py:30-50, 53-67`).
  - The solver roots nodal continuity B·Q(h) = d with the source head fixed at 0. Leaks are added to demand and balanced at the source (`forward-model-refined/core/solver.py:91-155, 177-184`).
- **Resistance input.** Parent resistance is recomputed at full precision. The rounded `hazen_williams_r_si` column is never used (`parent_hydraulics.py:17-21, 179-181`).
- **Pre-solve.** A deterministic damped-Newton pre-solve supplies only the initial heads (`parent_hydraulics.py:283-391`).
- **Operating scale.** The whole Parent head field spans about 6.2 mm. The network is very lightly loaded (base 0.721 L/s; peak 1.4505 L/s). This matters for interpreting every absolute head error in H.

### B3. Demand construction and the 336 states

- **Where the demand comes from.** It is generated on the 45-node **Map** graph by the original generator, then relabelled into Parent IDs (`build_map_reduced_controlled.py:297-339, 343-484`).
  - Population equivalent: 270 people spread over the 44 non-source Map nodes with lognormal(0, 0.40) weights.
  - Per-node base demand = people × N(225, 18) L/person/day ÷ 86,400 (`scripts/generate_realistic_map_network.py:1340-1400`).
  - Base total: 0.721273 L/s (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:713-717`).
- **The 336 states.** 14 days × 24 h. Every hour multiplies the **whole** base vector by one common factor: `pattern[hour % 24] × N(1, 0.035)`. Values are rounded to 6 d.p. L/s (`scripts/generate_realistic_map_network.py:1331-1338, 1492-1509`).
- **Consequence [audit recomputation].** The 336 × 44 state matrix has σ₂/σ₁ = 2.95×10⁻⁶, and the maximum relative deviation of any node's demand share is 1.7×10⁻⁴. The states are one fixed spatial pattern rescaled, to within rounding. Totals run from 0.257453 L/s (state 195) to 1.450452 L/s (state 114).
- **The additional base state.** The sensitivity sweep adds `experimental_base_demand_m3s` from the roles table, giving 337 states. This is a distinct vector from state 0 (`build_sensitivity_validation.py:234-245`; `parent_hydraulic_validation.json` `first_state_note`).
- **Zero-demand convention.** The 726 zero-demand nodes are an experimental allocation, not a claim that those neighbourhoods use no water (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:715-717, 790-795, 1807, 1830`). §3.6 must say so explicitly.

### B4. Protected set — exact composition [audit recomputation from `exact_reduction_eligibility.csv`]

| Group | n | `protected_reasons` | Parent degree |
| --- | ---: | --- | --- |
| Source | 1 | `source_boundary\|comparison_anchor` | 1 |
| Demand anchors only | 27 | `comparison_anchor\|nonzero_experimental_demand` | |
| Demand anchors that are sensors | 8 | `…\|sensor` | |
| Demand anchors that are candidates | 5 | `…\|leak_candidate` | |
| Demand anchors that are sensor and candidate | 4 | `…\|sensor\|leak_candidate` | |
| **Total** | **45** | | 21 deg-3, 23 deg-4, 1 deg-1 |

- **Answer to B8.** Yes: 45 = source + 44 retained anchors. The 44 are exactly the 44 demand nodes. All 12 sensors and all 9 distinct candidate nodes are subsets of the demand anchors. There is no unprotected demand node.
- **Mapping tables.**
  - Sensors and candidates by Parent ID: `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:719-732`.
  - Sensor–candidate overlap: `PN0019, PN0048, PN0466, PN0520` (`:734-738`; `docs/CORRECTIONS.md:35`).
  - C6 and C9 both sit at `PN0466` (`:740-753`).
- **Why each node is protected.**
  - Source: it is the fixed-head boundary.
  - Demand anchors: a nonzero injection breaks both the equal-flow series argument and the zero-flow pruning argument. `ExactReducer.is_removable` refuses any demand-bearing node, whatever its role flags (`exact_reduction.py:454-458, 465-479`).
  - Comparison anchors: they keep the cross-arm hydraulic comparison coordinates.
  - Sensors: they are the observation rows.
  - Candidates: they are the leak-injection columns.
  - Protection is therefore over-determined: demand alone would protect the 44.
- **Origin of the set (critical).** These roles come from the Map arm. `farthest_point_nodes` selects the 45 Map nodes from non-degree-2 nodes, scored by planar min-distance + 0.06 × degree × bounding diagonal + jitter (`scripts/generate_realistic_map_network.py:1142-1186`). This explains why 23 of the 24 Parent degree-4 nodes are protected. The sensors come from `choose_sensor_nodes`: length-weighted betweenness plus spread (`:1295-1320`; `docs/CORRECTIONS.md:46`). The candidates come from `generate_leak_tables`: 10 Map pipes drawn by leak propensity, each placed at the pipe's `to_node` (`:1512-1550`). Two draws landed on `PN0466`, which is the origin of C6/C9.
- **Nine is not a designed candidate count.** It is the generator's default of 10, deduplicated to 9 (`docs/CORRECTIONS.md:33, 37`).

### B5. Historical n45/s12 versus controlled Map 45

| Network | Path | Relationship to Parent |
| --- | --- | --- |
| Historical Semester-1 n45/s12 | `data/current/titahi_bay_gloaming_hill_n45_sensors12/` | **Not** a Parent child. It came from an uncommitted live GIS fetch; the frozen snapshot is not its proven byte ancestor (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:324-341, 522-529, 1822`) |
| Controlled Map 45 | `data/network_design/titahi_bay_gloaming_hill/map_reduced/` | The same generator method and seed (20260606), rebuilt from the frozen Parent only (`:755-772`; `build_map_reduced_controlled.py:74-89`) |

The two share size and many coordinates: 42/45 nodes and 11/12 sensors overlap (`:522-529`). That overlap is descriptive, not ancestry. §3.6 should mention the historical network in one sentence at most.

---

## C. Exact reduction algorithm and operation mathematics

### C1. Authoritative implementation

| Part | Location |
| --- | --- |
| Reducer | `scripts/network_design/exact_reduction.py:368-768` (`ExactReducer`) |
| Driver | `scripts/network_design/build_exact_reduced.py:653-668` (`run_exact_reduction`) |
| Exponent guard | `exact_reduction.py:53-55, 80-88` (`HAZEN_WILLIAMS_N = 1.852`, asserted equal to `HeadLossModel.ALPHA`) |
| Input requirement | The Parent must be a simple graph (no self-loop, no multi-edge); the constructor raises otherwise (`exact_reduction.py:398-419`) |

- **Demand used for eligibility.** Each node gets its **maximum** demand over all 336 states, so a node loaded in any state is demand-bearing (`build_exact_reduced.py:655-659`).

### C2. Fixed-point loop — interleaved, not three passes

`ExactReducer.run()` (`exact_reduction.py:684-727`) is one loop. Each iteration tries four operations in fixed priority:

1. `_find_inert_self_loop` (`:487-495`)
2. `_find_dead_end` (`:505-518`)
3. `_find_parallel_group` (`:520-530`)
4. `_find_series` (`:532-544`)

It applies exactly **one** operation, chosen by lexicographic node or pair ID, and restarts. It stops only when all four searches return nothing. A runaway guard raises if no fixed point is reached (`:715-716`).

**Retained log [audit recomputation from `exact_reduction_operations.json`, 610 entries].**

| Check | Result |
| --- | --- |
| Interleaving | 50 maximal same-type runs. Operations 1–209 are pure `prune_dead_end`; the first `contract_series` is #210 and the first `merge_parallel` is #214. Pruning recurs up to #454 and merging up to #537. Matches `docs/archive/E5_CLOSEOUT.md:127-147` |
| Counts | `prune_dead_end` 230, `contract_series` 361, `merge_parallel` 19, `remove_inert_self_loop` 0, `retain_uncertain_self_loop` 0. Total 610 (`reduction_statistics.json:13-29`) |
| Nodes | 770 − 230 − 361 = **179**; **591** removed (`:43-49`) |
| Pipes | 869 → **259** reduced edges. 608 Parent pipes are represented inside reduced edges and 261 are removed as zero-flow (`:36-42`) |
| Parallel merges | All 19 are 2-branch. 10 merged edges were later removed entirely by pruning (inside zero-flow loops); 9 survive as `parallel\|series` edges in the final network |
| Loop accounting | Series and prune operations preserve the cyclomatic number; each 2-branch merge reduces it by 1. 100 − 19 = **81** = 259 − 179 + 1 |
| Final edge types | 141 `series`, 109 single Parent pipe, 9 `parallel\|series` |
| Self-returning branches | 3 detected in the initial maximal-component analysis (`reduction_statistics.json:18`). Resolved as merge then prune (`exact_reduction.py:790-796`), not via the explicit self-loop operation (0 used). No series contraction created a self-loop |

All counts claimed in the brief — 230 / 361 / 19 / 610 / 591 / 770→179 / 869→259 — **PASS**.

### C3. Series contraction

- **Preconditions** (`exact_reduction.py:532-544, 454-458`): the node is unprotected; its maximum demand is exactly 0.0; it has exactly two incident edges; neither is a self-loop.
- **Mathematics.** Continuity at a zero-injection node X between A and B gives Q_AX = Q_XB = Q. Then

  h_A − h_B = r₁·sign(Q)|Q|ⁿ + r₂·sign(Q)|Q|ⁿ = (r₁ + r₂)·sign(Q)|Q|ⁿ.

  This holds for every Q, including flow reversal, because both pipes share the same oriented flow and the same exponent n. So r_eq = r₁ + r₂ is flow-independent and exact (`exact_reduction.py:20-24, 269-271, 648-680`; `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:866-881`).
- **Why it works with a nonlinear law.** The nonlinearity does not obstruct series addition because the two pipes carry the *same* flow. The exponent n must be common to both pipes; the guard enforces n = 1.852 everywhere.
- **Orientation.** Pipe direction is only a sign convention for Q; a passive HW pipe has a symmetric law. The equivalent resistance sums r regardless of stored direction. `Provenance.leaf.orient = ±1` records each Parent pipe's direction relative to the traversal, so Parent pipe flows can be reconstructed with the correct sign (`exact_reduction.py:96-124, 164-174, 299-318`). Test: `tests/test_exact_network_reduction.py:211-223`.
- **Head at a removed series node** (mathematical reasoning, not retained output): h_X = h_A − r₁·sign(Q)|Q|ⁿ, with Q the reduced-edge flow.
- **When exactness fails.**
  - Any nonzero injection at X (demand or leak): the flows on the two sides differ by that injection.
  - Different exponents on the two pipes, for example a Darcy–Weisbach or minor-loss mix.
  - An active device at X or on either pipe.
- **Retained checks.** Series-member flow versus reduced flow over 336 states: maximum 2.218×10⁻¹⁵ m³/s (`hydraulic_exactness_validation.json:68-74`). Unit tests: `tests/test_exact_network_reduction.py:172-225` (multi-flow equivalence at `:195-209`).

### C4. Parallel merging

- **Preconditions** (`exact_reduction.py:520-530, 611-646`): two or more non-loop edges share the same unordered endpoint pair.
  - The Parent is simple, so every such pair is **created by series contraction**. The three original GIS parallel records are never activated (`exact_reduction.py:31-35, 57-65`; `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:640-644, 883-903`).
- **Mathematics.** Both branches see one Δh, so Q_j = sign(Δh)(|Δh|/r_j)^(1/n). Summing and requiring Q_eq = sign(Δh)(|Δh|/r_eq)^(1/n) gives

  r_eq = (Σ_j r_j^(−1/n))^(−n).

  This is exact and flow-independent, because each branch's flow scales as |Δh|^(1/n) with the same exponent.
- **Implementation.** `parallel_resistance` (`exact_reduction.py:274-284`) raises on any non-positive r and returns a single branch unchanged.
- **Orientation.** Members are oriented from the common endpoint `a` before combining (`:617`).
- **Retained checks** (`hydraulic_exactness_validation.json:75-88`):
  - Parallel-member flow reconstruction: maximum 3.891×10⁻¹⁶ m³/s.
  - Branch-sum versus reduced flow, checked at every nested parallel node (`build_exact_reduced.py:990-1014`): maximum 1.234×10⁻¹⁶ m³/s.
  - Tests: `tests/test_exact_network_reduction.py:291-350`.
- **When exactness fails.** Branches with different exponents; a node with nonzero injection inside a branch (that node would not have been contracted).

### C5. Dead-end pruning

- **Preconditions** (`exact_reduction.py:505-518, 587-609`): the node is unprotected; it has zero maximum demand; it has exactly one incident non-loop edge. Pruning iterates, so newly exposed leaves are removed too (`tests/test_exact_network_reduction.py:254-262`).
- **Mathematics.** Continuity at a degree-1 node with zero injection gives Q = 0 in its only edge. Hence Δh = 0, the removed node sits at its neighbour's head, and the remaining network's balance is unchanged. Iterating removes whole zero-flow trees.
  - A component of unprotected zero-demand nodes attached at exactly one node is inert as a whole (`exact_reduction.py:776-888`; `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:905-919`).
- **Not exact for arbitrary scenarios.** Pruning is exact only while *every* pruned node has zero injection in the scenario being solved. It is not exact for:
  - a demand or emitter on a pruned branch;
  - an active device or source on the branch;
  - a pressure-dependent outflow.
- **Leak inside a pruned branch.** The retained heads equal those for the same leak at the branch's attachment node; the removed node's own identity is lost. This is retained evidence: H4/C2, 18 rows, maximum 2.602×10⁻¹⁸ m against 10⁻⁹ m (`results/candidate_density/candidate_density_followup_20260923/04_tables/c2_h4_dead_end_exactness.json`; protocol `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md:38-44`).
- **Retained zero-flow checks.**
  - All 261 removed pipes were checked in every state. Maximum |Q| = 5.2547×10⁻¹² m³/s, which equals the Parent solve's own maximum continuity residual.
  - The acceptance bound is that residual × the deepest zero-flow branch depth (15 pipes) = 7.88×10⁻¹¹ m³/s (`hydraulic_exactness_validation.json:60-67, 96-118`; `build_exact_reduced.py:1100-1140`).
  - Of the 261 pipes, 73 lie in maximal inert appendages. The rest are twigs off through-path components, each justified when it was pruned (`hydraulic_exactness_validation.json:113-119`).

### C6. Inert self-loop removal (implemented, unused in the retained run)

`_apply_inert_self_loop` (`exact_reduction.py:546-585`) deletes a closed branch only if every interior node is unprotected and zero-demand; otherwise it logs `retain_uncertain_self_loop` and keeps the branch. Neither operation fired: both counts are 0 (`reduction_statistics.json:15-16`). §3.6 should describe **three** operation types and footnote that self-returning loops were resolved by merge plus prune.

### C7. Solver handling of equivalent edges

- The Exact package declares `solver_resistance_mode = explicit_equivalent_hazen_williams_r_si`, and the solver consumes `r_eq` verbatim (`forward-model-refined/core/solver.py:61-80`; loader `forward-model-refined/utils/loaders.py:125-135`).
- The builder fails if the solver does not adopt `r_eq` bit-identically (`build_exact_reduced.py:1937-1945`).
- Synthetic diameters at C = 100 exist only for schema compatibility (`build_exact_reduced.py:80-84, 641-650`; `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:938-947`).
- The Map network declares no override (**[audit recomputation]**: `map_reduced/network.json` has no `solver_resistance_mode`).

### C8. Source and protected-node safeguards

- `is_removable` refuses protected or demand-bearing nodes (`exact_reduction.py:454-458`).
- The builder aborts on any of these (`build_exact_reduced.py:1888-1900, 1960-1983`):
  - a lost Parent pipe or node;
  - a removed protected node;
  - a demand column that differs per node, or any invented demand;
  - a removed demand node;
  - a per-state total gap above 10⁻¹⁸ m³/s.
- Tests:
  - Source never removable: `tests/test_exact_network_reduction.py:107-120`.
  - Demand-bearing nodes not eligible: `:121-131`.
  - Roles protect nodes: `:149-170, :729-756`.

---

## D. Stopping criterion and justification of 179 nodes

### D1. Actual stopping rule

The loop exits when no inert self-loop, removable degree-1 node, parallel pair or removable degree-2 node remains (`exact_reduction.py:695-714`). It has no node-count target, no size objective and no tolerance.

### D2. What the retained final network contains [audit recomputation from `exact_reduced_pipes.csv` and `exact_reduction_eligibility.csv`]

| Retained group | n | Final-network degree | Parent degree |
| --- | ---: | --- | --- |
| Protected | 45 | 8 deg-1 (incl. source), 12 deg-2, 16 deg-3, 9 deg-4 | 1 × deg-1, 21 × deg-3, 23 × deg-4 |
| Unprotected zero-demand junctions | **134** | **all degree 3** | **all degree 3** |
| Self-loops / multi-edges | 0 / 0 | — | — |

These agree with `reduction_statistics.json:50-58` (`retained_unprotected_junction_degree_3_plus: 134`) and with the retained fixed-point test (`tests/test_exact_network_reduction.py:841-866`). All 134 are original Parent degree-3 junctions that still have three distinct neighbours after reduction; none are flow-carrying nodes of degree 2.

### D3. Classification of "179"

| Option | Verdict |
| --- | --- |
| 1. Arbitrary target count | **No.** No target exists in the code |
| 2. Exhaustion of the implemented admissible transformations | **Yes.** This is the defensible statement |
| 3. Proven globally minimal exact equivalent | **Not established.** Not proven anywhere in the repository |
| 4. Narrower condition | **Yes, as qualification.** It is a fixed point *for this Parent, this protected set and this demand support, under four local pipe-only operations in a deterministic order* |

**Not demonstrated in the repository:**
- Order-independence (confluence) of the fixed point. Only one deterministic order was run. It is plausible for this rule set but untested.
- That no non-local exact transformation, or exact equivalent multi-port element, could remove further nodes.
- Wording such as "proven hard floor" or "universally minimal" must not be used. The repository itself warns against it (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1827`).

### D4. Why the remaining junctions cannot be removed exactly

- **Mathematical reasoning, consistent with `reduction_statistics.json:59` and `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:930-936`.** Take a zero-injection degree-3 junction J with neighbours A, B, C. Eliminating J needs branch relations among A, B, C that reproduce the node's three-terminal behaviour for every admissible pair of terminal flows.
  - For a linear law (n = 1) star–mesh / Y–Δ (Kron reduction) gives constant equivalent conductances.
  - For n = 1.852 the head at J is the root of Σ_k sign(h_k − h_J)(|h_k − h_J|/r_k)^(1/n) = 0. The resulting terminal flows are not a sum of independent pairwise branch laws of the same HW form with flow-independent coefficients.
  - So no fixed-r HW triangle exists in general. Any such elimination would be state-dependent, that is approximate.
  - Unprotected junctions of degree ≥ 3 that remain are therefore irreducible *by the permitted operations*.

**To go below 179 one would need at least one of the following:**
1. Fewer protected nodes. For example, drop comparison anchors or demand nodes. Demand nodes cannot be removed without moving their load, which is approximate unless the redistribution is exact.
2. Demand aggregation or relocation to neighbours — approximate.
3. Star–mesh or Kron elimination after linearising about an operating state. This is exact only for the linearised model at that state.
4. Heuristic or localisation-aware skeletonisation (Phase 10). It was deliberately not built (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1562-1575`; `docs/STAGE1_PREDECLARATION.md:214`).

**Evidence for the stopping rationale:** `reduction_statistics.json:50-59`; `exact_reduction.py:741-757` (`final_node_status`); the fixed-point test; the D2 recomputation; and `docs/archive/E5_CLOSEOUT.md:114-125`.

**Dependence on design (must be stated in §3.6).** The 179-node size depends on the experimental design. If realistic consumption were placed at every Parent junction, every demand-bearing node would be non-removable and almost no series contraction or pruning would be exact. The large reduction is possible *because* the controlled design places all load on 44 Map-derived nodes (B3–B4).

---

## E. Approximate Map reduction construction

The Map arm is built **directly from Parent**, not through Exact. The Map build (Phase 3) precedes the Exact build (Phase 4) and supplies Exact's protected set (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:282-293`; `build_exact_reduced.py:1814-1822` verifies the Map manifest before reduction).

| Step | Implementation | Note |
| --- | --- | --- |
| 1. Retained nodes | `farthest_point_nodes` (`scripts/generate_realistic_map_network.py:1142-1186`), from source node 0; target 45; seed 20260606 | Candidates are the non-degree-2 nodes. Greedy score = planar Web-Mercator min-distance to the selected set + 0.06·degree·bbox-diagonal + uniform jitter (0, 0.002·diagonal). The selection is **planar, not graph-distance**, and strongly favours high-degree junctions |
| 2. Pairwise routes | All-pairs Dijkstra on Parent pipe length (`:930-940`) | Builds a complete graph on the 45 nodes |
| 3. Backbone | `nx.minimum_spanning_tree` of the complete graph (`:1017-1019`) | 44 tree edges |
| 4. Redundancy | Add the shortest unused complete-graph edges until `round(45 × 1.35)` = 61 edges (`:923-924, 1021-1031`) | 17 independent loops (61 − 45 + 1), versus 100 in Parent and 81 in Exact |
| 5. Edge properties | `attrs_from_path` (`:946-1003`) | Length = sum of path lengths; diameter = **median**; C = **mean**; material = mode |
| 6. Hydraulic resistance | Solver recomputes r from aggregated (L, D_median, C_mean); no explicit-r override | **[audit recomputation]** Map r divided by the series sum of Parent r along the same path ranges 0.028–2.78 (median 0.955); only 4/61 edges are within 1 % |
| 7. Roles | Demand, sensors and candidates are generated on the Map graph and lifted by carried `parent_node_id` (`build_map_reduced_controlled.py:297-339, 343-484`) | Every Map node is one Parent node; there is no clustering |

**Information discarded [audit recomputation from `map_reduced_edge_parent_paths.csv`, against `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:814-827`]:**
- **Pipes.** The 61 edges span 423 path hops and 282 distinct Parent pipes. The other 587 Parent pipes, and every alternative route, take no part. 90 Parent pipes appear in more than one Map edge's path, so the same physical pipe is counted repeatedly.
- **Bypassed anchors.** 5 Map edges' Parent paths pass through another retained anchor without connecting to it.
- **Loops.** About 83 Parent loops are lost relative to Parent.

**Not calibrated or optimised.** No parameter of the Map arm was fitted to Parent heads, sensitivities or localisation. It is the unmodified historical method (`build_map_reduced_controlled.py:9-26`; `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:405-417`).

**Why Map is deliberately approximate.** There are three independent sources of non-equivalence:
1. Route deletion (loss of parallel and cyclic conductance).
2. Per-edge property aggregation that does not reproduce Σr.
3. Pipe reuse and anchor bypass.

The result was measured, not assumed: maximum anchor head error 0.3819 m, about 61× the Parent head span (`hydraulic_comparison/hydraulic_comparison_summary.json` `parent_vs_map_reduced`; `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1038-1063`).

**Wording guard.** The Map method is a pragmatic geography/topology heuristic, not an optimal or best reduction algorithm (`:66-68, 413-417, 1814`).

---

## F. Crosswalks and retained physical identities

| Crosswalk | Rows | Construction | Validation |
| --- | ---: | --- | --- |
| Parent→Exact nodes | 179 | `exact_reduced/exact_reduced_node_parent_crosswalk.csv`; `provenance_mode = retained_parent_node_identity_unchanged`. Exact index = sorted Parent ID, so `PN0000` is index 0 | `hydraulic_exactness_validation.json:127-146` (candidates, sensors and anchors all retained) |
| Parent→Exact, removed nodes | 591 | `exact_reduction_eligibility.csv` `final_status`; operation log gives the retained neighbour for prunes and the endpoints for series contractions | Node conservation 179 + 591 = 770 (`reduction_statistics.json:43-49`) |
| Parent pipes→Exact edges | 869 | Recursive `Provenance` tree per edge (`exact_reduced_edge_provenance.json`); `removed_parent_pipes.csv` (261) | Pipe conservation 608 + 261 = 869 (`:36-42`); test `tests/test_exact_network_reduction.py:785-827` |
| Parent→E5 rung | 770 per rung | `build_e5_rungs.py:121-171` | Asserts all candidates, sensors and source alive, 770 rows, no duplicates (`:150-171`) |
| Parent→Map nodes | 45 | `map_reduced/map_reduced_node_parent_crosswalk.csv`; carried attribute, not coordinate matching (`build_map_reduced_controlled.py:150-169, 343-354`) | Path endpoint, contiguity and length checks (`:240-290, 974-977`) |

- **Clustering or aggregation.** None in either reduction. Both crosswalks are 1:1 on retained nodes (`docs/STAGE1_PREDECLARATION.md:185`; `scripts/representation_study/audit_execution.py:129`). Removed Parent nodes have **no** node representative in the reduced arm.
- **Demand mapping.**
  - Exact demand columns are bit-identical per node, with no invented load (`build_exact_reduced.py:1950-1983`).
  - Map uses the same stored columns relabelled through the crosswalk, with zero per-state total difference (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:713-715, 786-788`; `build_map_reduced_controlled.py:486-538`).
  - The source's demand input is exactly 0 in every arm (`parent_hydraulics.py:238-248`).
- **Same physical sites, different matrix indices.**
  - Rows are ordered by sensor ID (S1–S12) and columns by candidate record ID (C1–C10), never by node index (`build_sensitivity_validation.py:121-160`).
  - Each arm's local index is looked up from its own crosswalk, `index_of = {parent_node_id: arm_index}` (`:179-203`; `build_localisation_validation.py:292-296`; `representation_study/arms.py:41-43`).
  - Scoring uses `parent_node_id`, and distance is Parent pipe-path distance (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1316-1329`; `docs/STAGE1_PREDECLARATION.md:51-53`).
  - Reduced-network hop count is never used across arms.
- **Nine-site dictionary.** 10 records collapse to 9 Parent locations, a closed-world pool in which every truth is searchable (`docs/CORRECTIONS.md:37`).
- **P = 178 search space.**
  - P = 178 is every non-source node of Exact: the 44 protected demand anchors plus the 134 junctions (`docs/CANDIDATE_DENSITY_PREDECLARATION.md:37-39`).
  - Leak columns at those 178 nodes are exact for Parent leaks at the same node. This follows analytically (the node is retained, so all removal preconditions still hold). It was verified numerically for the 9 original sites, and for the boundary nodes in H4.
- **Leaks at removed Parent nodes.**
  - **Not directly searchable.** None of the 591 removed Parent nodes is a candidate in Exact.
  - **Pruned dead-end node:** the leak is indistinguishable from a leak at its attachment node (H4).
  - **Series-interior node:** no single retained-node leak is exactly equivalent (`docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md:36-46`). Descriptive results are in `…/04_tables/stratum_summary.csv`, strata D/S/R.
  - §3.6 must not claim that every Parent node remains searchable.
- **Tested leak locations are always physically represented.** All 9 candidate nodes survive at every E5 rung (`docs/archive/E5_CLOSEOUT.md:177-189, 564-578`). This is guaranteed by protection, so there is no candidate-coverage loss to measure.

---

## G. Mathematical equivalence statement and limitations

### G1. Statement that the source supports (mathematical reasoning; implementation as cited in C)

Let the Parent network obey the steady single-source model:
- continuity at every non-source node, B·Q = d + ℓ;
- passive HW pipes, h_u − h_v = r_e·sign(Q_e)|Q_e|ⁿ with a common n = 1.852;
- fixed source head.

Let the injection vector d + ℓ be supported only on retained nodes. Then for every such injection:
1. **Heads.** The Exact network's solution gives retained-node heads equal to the Parent's. Composing the per-operation identities of C3–C5 preserves the retained nodes' head–injection relation exactly.
2. **Flows.**
   - The reduced-edge flow equals the Parent branch flow along its represented path, or the sum over its parallel branches.
   - Source throughput equals total injection in both arms.
3. **Removed nodes.** Pipes removed by pruning carry zero flow. Heads at removed nodes are recoverable: at the attachment head for pruned nodes, by the series relation for contracted nodes.
4. **Uniqueness.** Statement 1 relies on unique steady solutions; this is standard for a connected passive network with strictly monotone pipe laws and a fixed-head source. It is not proven in the repository.

Because every step is an identity of the *map from retained-node injections to retained-node heads*, any derived quantity is equal in exact arithmetic. That includes leaked-minus-baseline sensor responses and finite-difference sensitivity columns at retained candidate nodes.

### G2. What each retained numerical check actually covers

| Claim | Retained check | Scope actually covered |
| --- | --- | --- |
| Retained heads equal | 336 states, all 179 retained nodes: maximum 2.602×10⁻¹⁸ m against 1.386×10⁻¹⁵ m (1000 ULP of the Parent head scale) (`hydraulic_exactness_validation.json:17-59`) | Baseline (no-leak) states only |
| Boundary and branch flows | All reduced edges: maximum 2.22×10⁻¹⁵ m³/s (`:89-95`). The source edge `ER0001` is included. Stored Parent/Exact source flows differ by at most 2.17×10⁻¹⁹ m³/s **[audit recomputation]** | 336 baseline states |
| Sensitivity columns equal | 337 states × 12 × 10: maximum 1.085×10⁻¹³ m/(m³/s); deduplicated rank 9/9 (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1138-1156`) | ε = 10⁻⁵ m³/s leaks at the 9 protected candidate nodes |
| Finite leak injections | E3 gate: 108 cases (3 states × 4 magnitudes × 9 sites), maximum 4.163×10⁻¹⁷ m against 10⁻⁹ m (`docs/STAGE1_PREDECLARATION.md:126-135`; `docs/VALIDATION_CONTRACTS.md:114-120`). Phase 8: identical primary metrics for 5 estimators (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1331-1362`) | 1–20 % leaks at protected sites |
| Intermediate rungs | E5 forward-map gate and 611-prefix curve (H) | Sensor ΔH at 6 rungs; baseline heads at all prefixes, states 0 and 114 |
| Leak at a removed dead end | H4: 18 rows, maximum 2.6×10⁻¹⁸ m | One-boundary removed truths only |

### G3. Distinctions §3.6 must keep

| Topic | What to say |
| --- | --- |
| Numerical precision | "Exact" means exact in mathematics. Observed differences (≤ 2.6×10⁻¹⁸ m, ~1.9 ULP at the 6.24 mm head scale) are solver rounding, not model error. The gate was set at 1000 ULP of the observed Parent head scale, derived from observed solver behaviour (`build_exact_reduced.py:1183-1220`). It is a precision criterion, not an engineering tolerance |
| Finite-difference sensitivity | A is a forward secant at ε = 10⁻⁵ m³/s, which is materially ε-dependent (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1085-1115`). Exact preserves that secant. It does not make it a derivative, and it says nothing about ε-independence |
| Identifiability | Equal forward maps mean identical inverse problems. Rank 9/9, the C6/C9 duplicate, C2/C8 ambiguity and the 12-sensor limits are all unchanged. Reduction does not improve uniqueness of leak identification |
| Removed-node leaks | Leaks at removed nodes are not recoverable as their own node. Dead-end leaks alias to the attachment node; series-interior leaks are model-misspecified for Exact |
| Demand changes | Preservation holds for any demand vector **supported on the retained nodes**. Moving load onto a removed node breaks it. The numerical verification covers only the 336-state scale family plus the base vector (B3) |
| Out-of-scope physics | Pressure-dependent emitters or demand, pumps, valves/PRVs, tanks, controls, extended-period dynamics, transients and multiple sources (`:949-969, 1811-1812`) |
| Estimator outputs | Preserved where outputs are deterministic functions of identical inputs (E5: 1,728/1,728 identical predictions per rung, magnitude differences ≤ 8.0×10⁻¹⁶ m³/s; `docs/archive/E5_CLOSEOUT.md:633-645`). Not guaranteed under numerical ties. Phase 8 NNLS/LASSO split C6/C9 mass differently between arms, with unique-location metrics equal (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1358-1362`). GF1 failed on within-tie-block rank before Addendum 02 (`docs/CORRECTIONS.md:36`) |
| Parent fidelity | All exactness is relative to `parent_v1` with representative-only GIS parallels. It does not certify field truth (`:951-953, 964`) |

---

## H. Retained validation and E5 evidence

### H1. Parent↔Exact and Parent↔Map hydraulics (336 states)

All values from `data/network_design/titahi_bay_gloaming_hill/exact_reduced/hydraulic_exactness_validation.json` and `hydraulic_comparison/hydraulic_comparison_summary.json`.

| Metric | Parent↔Exact | Parent↔Map |
| --- | ---: | ---: |
| Converged states | 336/336 each; residuals 5.25×10⁻¹² / 2.27×10⁻¹⁶ m³/s | 336/336 |
| Maximum head difference, all retained nodes | 2.6020852139652106×10⁻¹⁸ m (worst state 103) | — |
| Maximum / median / RMSE at 45 anchors | 2.60×10⁻¹⁸ / 5.4×10⁻²⁰ / 3.3×10⁻¹⁹ m | 0.38192 / 0.06922 / 0.12608 m (worst state 114) |
| Sensors / candidates maximum | 1.73×10⁻¹⁸ / 1.73×10⁻¹⁸ m | 0.38192 / 0.38192 m |
| Gate | ≤ 1.3862×10⁻¹⁵ m; **PASS** (1.877 ULP) | None; descriptive |

### H2. Sensitivity (337 states = base + 336)

Source: `docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1117-1198` and `sensitivity_validation/validation_summary.json`.

| Metric | Parent↔Exact | Parent↔Map |
| --- | ---: | ---: |
| Maximum absolute entry difference | 1.085×10⁻¹³ m/(m³/s), against a threshold of 1.386×10⁻¹⁰ | — |
| Maximum matrix relative error | 1.81×10⁻¹⁴ | 29.29–40.95 |
| Minimum column cosine | 0.9999999999999993 | 0.621–0.638 |
| Deduplicated rank | 9/9 | 8/9 |

**Superseded value:** the older ~3.55×10⁻¹³ is replaced by 1.085×10⁻¹³ (`:83-87`).

### H3. E5 staircase

Protocol: `docs/STAGE1_PREDECLARATION.md:141-161`. Interpretation note: `docs/archive/E5_INTERPRETATION_NOTE.md`.

- **Rungs.** Each rung is the first prefix k whose node count reaches the target. The rule excludes parallel-pair prefixes; the fallback never fired.

  | Target nodes | k | Edges |
  | ---: | ---: | ---: |
  | 770 | 0 | 869 |
  | 561 | 209 | 660 |
  | 466 | 312 | 557 |
  | 370 | 413 | 456 |
  | 275 | 512 | 357 |
  | 179 | 610 | 259 |

  Sources: `docs/archive/E5_CLOSEOUT.md:564-578`; `docs/PROJECT_GUIDE.md:610-620`. The identity node_count(k) = 770 − (prunes + series in the first k operations) is verified (`docs/archive/E5_CLOSEOUT.md:149-175`).
- **Forward-map identity gate.**
  - Sensor leaked-minus-baseline ΔH at each rung versus k = 610.
  - 108 cases × 12 sensors per rung; 7,776 comparisons in total.
  - Verification tolerance: solver `tolerance = 1e-8`, `root_tolerance = 1e-14`.
  - Maximum 4.163336342344337×10⁻¹⁷ m against 10⁻⁹ m; **PASS** at all rungs (`results/representation/e5_20260915/e5_forward_map_gate.json`).
  - The k = 0 value is bit-identical to the E3 gate (`docs/VALIDATION_CONTRACTS.md:114-125`).
- **Continuous curve.** Over all 611 prefixes, baseline heads at all retained nodes versus Parent: maximum 1.08×10⁻¹⁹ m at state 0 and 3.47×10⁻¹⁸ m at state 114 (`results/representation/e5_20260915/1G_continuous_curve/1G_summary.json`). This covers baselines only, two states.
- **Structural checks.** Candidates, sensors and source alive at every rung; 770-row crosswalks with no duplicates (`build_e5_rungs.py:150-171`; `docs/VALIDATION_CONTRACTS.md:126-128`).
- **Linear localisation.**
  - Truth and inversion are both generated on the rung network (`build_e5_1f_linear.py:228-250`). Each rung therefore checks rung-internal self-consistency; Parent-truth equivalence comes from the identity gate.
  - Result: 1,728/1,728 identical predictions at every rung (`docs/archive/E5_CLOSEOUT.md:609-651`; authority `results/representation/e5_rerun_noisebank_20260916/`).
  - These are closed-world P = 9 figures (`docs/PROJECT_GUIDE.md:689-691`).
- **Nonlinear spot-check.** 9 noiseless trials per rung, Top-1 = 1.000 at all six rungs (54/54) (`results/representation/e5_rungs_clean_20260921/manifest.json` `results`).

**Separation.** G1 is the analytical argument. H1–H3 are retained numerical confirmations on the stated finite scenario sets.

---

## I. Computational-cost workload distinctions

| Workload | Unit / denominator | Protocol and conditions | Parent | Reduced | Ratio | Authority |
| --- | --- | --- | ---: | ---: | ---: | --- |
| **1. Matched forward 40-solve suite** | Median of 3 timed repetitions of one suite. Suite = base + states 195, 34, 114 × (1 baseline + 9 unique 10 % leaks) = 40 solves per arm | 1 warm-up per arm; `time.perf_counter`; arm order rotated; i7 (28 logical cores), CPython 3.12.10. Concurrency **not recorded** | 44.7386 s | Exact 0.5890 s; Map 0.2420 s | **75.95×** (P/E); 184.84× (P/M) | `phase9_decision/runtime_summary.csv`; `runtime_environment.json`; `docs/CORRECTIONS.md:41` |
| **2. Sequential full linear sweep pipeline** | Total wall time per rung = A build + clean-truth generation on the rung + 1,728 scored trials | One sequential process, sole workload; operational tolerance. At 770 nodes, 418.1 of 450.1 s is truth generation and 0.79 s is trial scoring | 450.06 s (k = 0) | 4.96 s (k = 610) | **90.7×** | `results/representation/e5_rerun_noisebank_20260916/1F_linear/1F_linear_summary.json`; `docs/CORRECTIONS.md:27` |
| **3. Nonlinear one-sparse per-trial estimation** | Mean estimator-internal seconds over 9 declared trials per rung (noiseless, 10 %, state 114) | Strictly sequential; uncapped; BLAS pinned by shell environment (`--pin-blas` is a no-op); i7-14700K. Parent k = 0 run 2026-09-19, other rungs 2026-09-21 | 1,366.01 s | 9.77 s (179) | **140×** | `results/representation/e5_rungs_clean_20260921/figures/tables/nonlinear_tractability.csv`; `docs/CORRECTIONS.md:29, 40` |

**Interpretation boundaries.**
- **Forward versus inverse.** Workload 1 is forward-solver speed-up only. The Phase-8 inverse stages were identical in cost across arms, because every arm uses a 12×10 matrix (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:1494-1514`).
- **Workload 2** is an end-to-end pipeline ratio dominated by forward solves.
- **Workload 3** is an inverse-estimation ratio.
  - Evaluation counts are flat at 172–223 per trial; solver calls per evaluation rise from 1.14 to 3.14.
  - The mechanism is a warm-start failure threshold between 275 and 370 nodes (`docs/PROJECT_GUIDE.md:674-680`), so the ratio is not a size-scaling law.
- **Never combine the three ratios** (`docs/CORRECTIONS.md:28`).
- **Withdrawn — do not use:**
  - the 658.2 s / 137× linear figure (`:27`);
  - the 45-minute capped 24-way nonlinear non-completion, "reduction makes the method usable" and "still searching" (`:29-30`);
  - superseded figures efig03/efig04 (`:43`).
- **Per-solve costs differ across workloads.** Parent leak solve median 1.11 s in workload 1, against about 3.9 s per truth solve inside workload 2. Do not cross-derive.
- Detailed numbers belong in Chapter 4. §3.6 needs one sentence that names the workload.

---

## J. Contradictions, corrections and superseded claims

| # | Claim found | Status | Correct statement / action |
| --- | --- | --- | --- |
| J1 | `docs/archive/E5_CLOSEOUT.md:740-742`: "parent head field spans 0 to ~62 m … one ULP ~1e-14 m … errors ~4 orders below a single ULP" | **CONTRADICTED** by `parent_hydraulic/parent_hydraulic_validation.json` (maximum head 0.006242751809745527 m) and `hydraulic_exactness_validation.json:20` | The head scale is 6.24 mm and 1 ULP ≈ 1.39×10⁻¹⁸ m. The 3.47×10⁻¹⁸ m prefix maximum is ~2.5 ULP, at floating-point precision, **not** below one ULP. Not in `CORRECTIONS.md`; do not repeat. Not drafting-blocking |
| J2 | "179 is a proven hard floor" (memory/notes wording) | **OVERSTATED** | 179 is the fixed point of the implemented admissible operations; global minimality is not proven (D3) |
| J3 | "Protected nodes were chosen for exactness" (implied by some prose) | **CORRECT** | The 45 are the Map arm's retained nodes, with roles generated on Map and lifted (B4). Exact inherits this set |
| J4 | "Exactness verified across 336 demand states" | **QUALIFY** | Analytically valid for any retained-node-supported demand. Numerically, the 336 states are one spatial pattern rescaled (σ₂/σ₁ ≈ 3×10⁻⁶), plus the base vector |
| J5 | "Three independent passes" | **CORRECT** | One interleaved fixed-point loop; 50 runs (C2) |
| J6 | 75.95× described as localisation or general speed-up | Corrected 2026-09-26 (`docs/CORRECTIONS.md:41`) | Matched forward 40-solve ratio only |
| J7 | 658.2 s / 137× linear; capped nonlinear non-completion | Corrected/retracted (`docs/CORRECTIONS.md:27, 29-30`) | 90.7× linear pipeline; 140× nonlinear per-trial; 54/54 completed |
| J8 | Sensitivity maximum ~3.55×10⁻¹³ | Superseded (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:83-87`) | 1.0847×10⁻¹³ m/(m³/s) |
| J9 | "A leak raises head" (T1 / sensitivity README) | Clarified 2026-10-04 (`docs/CORRECTIONS.md:44`) | Solver `h` is source-referenced head drop; a leak lowers absolute H |
| J10 | 12-sensor layout "designed" | Clarified (`docs/CORRECTIONS.md:46`) | Inherited reference layout from the Map generator; no localisation-specific design |
| J11 | P = 9 accuracy as network-wide | Clarified (`docs/CORRECTIONS.md:33, 37`) | Closed-world; P = 178 lowers Top-1 |
| J12 | Four "exact operations" (module docstring `exact_reduction.py:12-41`) | **CLARIFY** | Four are implemented; three were used (self-loop count 0) |
| J13 | E5 forward-map gate tolerance 10⁻⁹ m versus Phase-6 gate 1.39×10⁻¹⁵ m | Not a contradiction | Different quantities (sensor ΔH at verification tolerance versus retained heads at operational tolerance); cite each with its own gate |
| J14 | Map "farthest-point… shortest paths use graph distance" (`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md:406-408`) | **CLARIFY** | Farthest-point selection is planar (Web Mercator) with a degree bonus; only the reconnection uses graph shortest paths (E) |

---

## K. PASS / CORRECT / SOURCE NEEDED verdict table

| # | Claim proposed for §3.6 | Verdict | Basis |
| --- | --- | --- | --- |
| 1 | Parent has 770 nodes, 869 pipes, one fixed-head source | PASS | B2 |
| 2 | Parent is built from public GIS and is not calibrated | PASS | B1 |
| 3 | Parent is a real Titahi Bay network / digital twin | CORRECT | B1; `DATASET_CARD.md:20` |
| 4 | 336 states = 14 d × 24 h of controlled steady demand on 44 nodes | PASS, with qualifier | B3; rescaled single pattern |
| 5 | Zero-demand nodes have no real consumption | CORRECT | Allocation convention (B3) |
| 6 | 45 protected = source + 44 demand anchors; sensors and candidates within them | PASS | B4 |
| 7 | Protected set was chosen by the exact-reduction design | CORRECT | Inherited from Map (B4, J3) |
| 8 | 230 / 361 / 19 / 610 / 591; 770→179; 869→259 | PASS | C2 |
| 9 | Operations interleaved in a fixed-point loop | PASS | C2 |
| 10 | Series r_eq = r₁ + r₂, exact for any flow sign | PASS | C3 |
| 11 | Parallel r_eq = (Σ r^(−1/n))^(−n); reduction-created only | PASS | C4 |
| 12 | Dead-end pruning exact for arbitrary demand or leak scenarios | CORRECT | Exact only with zero injection on the pruned branch (C5) |
| 13 | 179 = 45 protected + 134 unprotected junctions of degree 3 | PASS | D2 (all exactly degree 3) |
| 14 | 179 is the globally minimal exact network | CORRECT | Admissible-operation fixed point only (D3) |
| 15 | Star–mesh has no flow-independent exact HW form | PASS (mathematical reasoning) | D4; repository asserts but does not formally prove it |
| 16 | Map 45 is built directly from Parent by farthest-point + MST + shortest paths + aggregation | PASS, with clarification | E; planar selection |
| 17 | Map resistances approximate path resistance | PASS | E step 6 recomputation |
| 18 | Map is an optimal or best reduction | CORRECT | E |
| 19 | Crosswalks are 1:1; no clustering; Parent-ID scoring | PASS | F |
| 20 | Every Parent node remains searchable in Exact | CORRECT | 591 removed nodes are not candidates (F) |
| 21 | Retained heads equal to 2.60×10⁻¹⁸ m over 336 states | PASS | H1 |
| 22 | Sensitivities equal to 1.085×10⁻¹³ m/(m³/s), rank 9/9 | PASS | H2 |
| 23 | E5 identity at six rungs, 4.16×10⁻¹⁷ m | PASS | H3 |
| 24 | Exactness preserved for leaks at removed nodes | CORRECT | Dead ends alias to the attachment node; series interiors are not exact (F) |
| 25 | Exact improves leak identifiability | CORRECT | Unchanged inverse problem (G3) |
| 26 | 75.95× forward; 90.7× linear pipeline; 140× nonlinear per-trial | PASS, if workload-labelled | I |
| 27 | Parent nonlinear did not converge / reduction made it usable | CORRECT (retracted) | `docs/CORRECTIONS.md:29-30` |
| 28 | Moser et al. (2015) and exact skeletonisation prior art | SOURCE NEEDED | No citation or paper in the repository |
| 29 | Semester-1 shared versus Semester-2 individually led attribution | SOURCE NEEDED | No agreed record found; Git authorship is not evidence |
| 30 | "First study to compare reduced networks for leak localisation" | CORRECT (do not claim) | Unsupported |
| 31 | Unique steady solution, so the reduced solution equals the Parent's | PASS (standard theory) / SOURCE NEEDED for citation | G1; not proven in the repository |
| 32 | Head-scale/ULP statement from `docs/archive/E5_CLOSEOUT.md:740-742` | CORRECT | J1 |

---

## L. Recommended compact structure for §3.6

Target about 1.5–2 pages. Results stay in Chapter 4.

1. **§3.6.1 Purpose and representations (1 paragraph + 1 small table).**
   - Introduce Parent (770/869), Exact (179/259) and Map (45/61) as three representations of one frozen Parent for the controlled experiment.
   - State that the Parent is GIS-informed and synthetic, not calibrated.
   - Add one sentence separating the historical n45/s12 network.
2. **§3.6.2 Controlled roles and protected nodes (1 paragraph).**
   - Demand, sensors and candidates are generated on the 45-node Map layout and lifted to Parent IDs.
   - Protected set = source + 44 demand anchors.
   - The zero-demand convention is an allocation choice.
   - The states are a common hourly scaling of one pattern.
3. **§3.6.3 Exact reduction (equations).**
   - Model statement.
   - Three operations with preconditions and r_eq formulas: series sum, parallel (Σ r^(−1/n))^(−n), zero-flow pruning.
   - The fixed-point loop and its counts (230/361/19 = 610).
   - Orientation and explicit-r handling in one sentence each.
4. **§3.6.4 Equivalence statement and scope (boxed or italic proposition).**
   - G1 statement and its conditions: retained-node injection support, passive HW, steady, single fixed head.
   - Bullet list of exclusions (G3).
   - Finite-difference A is a preserved secant.
   - Leaks at removed nodes: dead ends alias; series interiors are not exact.
5. **§3.6.5 Why reduction stops at 179 (1 paragraph).**
   - 45 protected + 134 degree-3 junctions.
   - Star–mesh is not exact for n = 1.852.
   - Exhaustion of admissible operations, not global minimality.
   - Further reduction requires approximation.
6. **§3.6.6 Map comparator (1 paragraph).**
   - Planar farthest-point selection with degree bonus; shortest-path MST plus extra edges; median-D/mean-C aggregation; 17 loops versus 81.
   - Deliberately approximate; not tuned.
7. **§3.6.7 Verification design (short; numbers in Ch. 4).**
   - List the checks: 336-state heads and flows; 337-state sensitivity; E3 and E5 forward-map gates at six rungs; Phase-8 localisation.
   - Name the three cost workloads without merging them.

---

## M. Outstanding evidence questions and drafting blockers

| # | Item | Blocks drafting? | Resolution |
| --- | --- | --- | --- |
| M1 | Prior-art citations (Moser et al. 2015; exact series/parallel skeletonisation literature; star–mesh limits under HW) | **Yes, for the positioning sentences only** | Obtain and read the papers; until then use no comparative or "first" language |
| M2 | Agreed attribution of Semester-1 foundations versus Semester-2 reduction work | Yes, for any attribution sentence | Need a supervisor/team-agreed record; do not infer from commits |
| M3 | Report Plan v1.1 and Prism §3.3–3.5 not in the repository | No | Check notation (h vs H, r, n) against Prism manually |
| M4 | Order-independence of the 179 fixed point | No | Word as "the fixed point of the deterministic procedure"; do not claim confluence |
| M5 | Formal citation for unique steady solutions and for star–mesh non-existence under n ≠ 1 | No (can be stated as reasoning) | Optional textbook citation |
| M6 | Archived E5 head-scale error (J1) | No | Optional future erratum row in `docs/CORRECTIONS.md` (not done here; read-only scope) |
| M7 | Concurrency or background load for the Phase-9 40-solve benchmark not recorded | No | Report as an observed single-machine wall-clock ratio, as the source does |
| M8 | Numerical equivalence for leaks at the 134 unprotected junctions not separately gated (beyond H4 boundary rows) | No | Analytical; state as such |

**Conclusion: §3.6 can be drafted now without new experiments.** Every methodological statement in L is supported by implementation and retained evidence, subject to the qualifications in D3, G3 and J. Only the prior-art positioning (M1) and any attribution statement (M2) need sources not present in the repository. Those sentences should be omitted or held until the sources are supplied.
