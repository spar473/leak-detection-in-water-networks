# Figure provenance ? Pass 02A, 13 October 2026

Canonical deliverable: this `release/` directory. Earlier parent-level exports are superseded drafts; `qa_reproduction/` is a separate repeatability check. No prior repository figure is replaced.

## Repository and manuscript authority

- Working repository: `C:/Users/User/Documents/P4P`.
- Branch: `s2-research-final`; HEAD: `33bde9dfb0c29ff4643a482b08c5eecc50884d73`. No branch switch, commit or push.
- Initial tracked worktree: clean. Pre-existing untracked `P4P-evidence-raw.zip`, `P4P-evidence-review.zip`, `_evidence_second_pass/` preserved.
- Working manuscript supplied by this prompt: `C:/Users/User/Downloads/main-9.pdf`, 34 pages, SHA-256 `a2f021967835d92176e3a6c33bfe29740be75832590f6b07790b2b7d976bbb4a`. Inspected read-only; Section 3.2 is PDF page 13 / printed page 7; Section 3.6 is PDF page 16 / printed page 10. Earlier main-8 is not the working authority.
- Task instructions come from the user's explicit request to execute `P4P_PASS02_CODE_AGENT_PROMPT.md`. Earlier revision documents are context, not additional authorization. Repository maintenance/corrections and figure guide were inspected before output creation.

## Scientific source contract

Current retained data under `data/network_design/titahi_bay_gloaming_hill/` are the geometry/identity authority. Seven file-level manifests checked: Parent 13, Parent hydraulic 8, Parent experiment 3, Exact 15, Map 12, comparison 4, sensitivity 36; **91 / 91 match**, zero failures. Source files and package manifests have their as-read byte counts/SHA-256 in `source_manifest.json`; unchanged-input checks passed after export and QA.

| Display | Original sources | Meaning |
|---|---|---|
| Parent | `parent/parent_nodes.csv`, `parent/parent_pipes.csv`, `parent/parent_network.json` | 770 nodes, 869 physical model pipe representatives; public-GIS-informed synthetic uncalibrated reference |
| Exact | `exact_reduced/exact_reduced_nodes.csv`, `exact_reduced_node_parent_crosswalk.csv`, `exact_reduced_pipes.csv`, `exact_reduced_edge_provenance.json` | 179 retained nodes, 259 equivalent hydraulic links; all provenance-tree leaf IDs exist in Parent |
| Map | `map_reduced/map_reduced_node_parent_crosswalk.csv`, `map_reduced_edge_parent_paths.csv`, `pipes.csv`, `metadata.json` | 45 nodes, 61 approximate route-derived links; all 61 contiguous Parent paths checked |
| Shared roles | `exact_reduced/sensor_nodes.csv`, `leak_candidate_records.csv`, `map_reduced/sensor_nodes.csv`, `leak_candidates.csv`, `parent_experiment/parent_experimental_roles.csv` | Common source, sensors and physical truths; carried IDs and order verified |
| Optional diagnostic | `sensitivity_validation/A_parent.npy`, `A_parent_reference_state.csv`, `candidate_columns.csv`, `sensor_rows.csv`, `state_index.csv`, `ambiguity_parent.npy`, `validation_summary.json` | Retained tensor index 0, base state; no new solve or inference |

Historical `data/current/titahi_bay_gloaming_hill_n45_sensors12/` and `network_45_raw` are deliberately not figure inputs. The controlled Map is not a clustering/partition of all Parent nodes.

### Existing assets inspected

- `results/final_report_figures_20261010_v3/figures/fig01_network_and_reduction.png`: Parent/Exact overlay + Map + reduction sequence, rather than separate three-arm panels.
- `results/report_support_20260928/figures/paper/fig01_network_and_reduction.png`: earlier overlay/sequence design and earlier role-colour convention; does not satisfy current triptych specification.
- `results/final_report_figures_20261007_v1/raw_networks/network_770_raw.png`: topology-only raw view, without the required shared role markers or three-arm comparison.
- `results/final_report_figures_20261011_stage2_final_v1/FREEZE.json`: inspected to preserve its frozen F2/F5/F8/F6 asset boundary; no frozen asset changed.

Hashes for these inspected files are retained in the source manifest. A new triptych is necessary to satisfy the explicitly separate Parent/Exact/Map panels.

## Coordinates, topology and geometry checks

Input longitude/latitude in EPSG:4326 are projected identically to EPSG:3857 using R = 6,378,137 m: X = R?longitude(rad), Y = R?ln[tan(pi/4 + latitude(rad)/2)]. All panels subtract the **same** Parent-derived origin `[19461640.05673749, -5029550.766419362]` metres, then divide by 1,000. Axes are projected offsets in km, not ground-distance or hydraulic pipe-length estimates. North is up. Equal aspect, limits and orientation are identical across panels; raw local `x_m/y_m` are never overlaid.

The projection differs from retained `x_web_mercator/y_web_mercator` by at most 0.0012082150206 m per component. All 179 Exact and 45 Map crosswalk latitudes/longitudes exactly match the corresponding Parent rows; parent indices and unique identities match. All three graphs are connected, with no missing endpoints.

Parent uses retained pipe polylines. Endpoint vertices differ from corresponding snapped node positions by up to 1.3248871644 projected m; 223/869 have an offset above 0.1 m. No vertices were snapped or edited. The maximum is about 0.021 mm at the recommended triptych size, below the line width. This is an input geometry caveat, not a claim of survey precision.

Exact uses straight endpoint chords and dashed edges. They are explicitly **schematic equivalent hydraulic links**, not physical routes. All 259 provenance trees reference valid Parent pipe IDs; reduction-created parallel links can share endpoints and therefore coincide visually. Counts come from edge records, not visible stroke count.

Map uses the retained Parent polyline segments named by each of 61 crosswalk paths, with dotted styling. Segments are kept separate to avoid inventing connectors across source-vertex/node offsets. These 61 links reference 282 distinct Parent pipes; routes may share segments and can coincide visually. They do not partition all 869 pipes. Crosswalk path continuity, endpoint identities, pipe-node incidence and stored path lengths agree (max length discrepancy 5.68434188608e-14 m). This representation visualises approximate route-derived links, not verified physical pipes.

## Marked identities and encoding

Source: `PN0000`.

Sensors (S1?S12 in order): PN0019, PN0048, PN0082, PN0097, PN0332, PN0340, PN0466, PN0520, PN0626, PN0654, PN0666, PN0743.

Nine distinct physical model truth sites: PN0019, PN0048, PN0061, PN0192, PN0344, PN0399, PN0466, PN0520, PN0609.

Four sensor/truth overlaps: PN0019, PN0048, PN0466, PN0520. C6 and C9 both occupy PN0466, displayed once. There are 17 distinct sensor/truth locations and 18 marked locations including the source in every panel. `tables/marked_parent_sites.csv` supplies Exact/Map indices and Parent-based projected coordinates.

Source = outlined mahina triangle; sensor = outlined azure square; truth = outlined coral disc; overlap = square with a central disc and white separation. Shape/outlines and solid/dashed/dotted edges preserve meaning without hue. No crowded node-ID labels. Colours and paper profile come from the unchanged repository style module.

## Reproducibility and exports

Working directory: repository root. Python 3.12.10, NumPy 2.5.1, pandas 3.0.3, Matplotlib 3.11.1; Pillow; PyMuPDF 1.28.2 for independent PDF QA. No new dependencies were installed. DejaVu Sans was used because Inter was unavailable; font path/hash are in `figure_manifest_paper.json`. PDF embeds TrueType fonts; SVG leaves selectable text and requires DejaVu Sans for identical external rendering.

Exact executed release generation: `python -B results/final/report_figures_pass02_20261013/generator/build_pass02a.py --repo . --out results/final/report_figures_pass02_20261013/release`.

Fresh-path reproduction using the delivered code:

```powershell
python -B results/final/report_figures_pass02_20261013/release/generator/build_pass02a.py --repo . --out results/final/report_figures_pass02_rebuild_20261013
```

Use another fresh name if that destination exists; the generator refuses to overwrite figures/tables or a completed package. The final generator was exercised in `qa_reproduction/`: both PNG files and all six derived CSV tables are byte-identical to this release. PDF/SVG timestamp metadata need not be byte-identical across runs; the preserved release hashes identify the reviewed artifacts.

Independent export inspection:

```powershell
python -B results/final/report_figures_pass02_20261013/release/generator/verify_exported_figures.py --repo . --package results/final/report_figures_pass02_rebuild_20261013 --pdf-tools .tmp/report_audit_pdf_tools
```

The existing local PDF helper was read with sandbox approval; it was not modified. A separate environment can install/use PyMuPDF 1.28.2 and pass its import directory. QA writes only under the supplied new package.

Primary PDF/SVG/PNG: 160 ? 91 mm; secondary: 140 ? 89 mm. PNGs are 350 dpi, opaque white. PDF QA found zero embedded raster images, selectable text and embedded fonts. Final PDF renders, grayscale renders and A4 placement proof are under `qa/`; proof is not a manuscript compilation. Full captions, alt text, long descriptions and uncertainty applicability are in the figure manifest. All substantive release file hashes are in `SHA256SUMS.txt` and `output_manifest.json`.

## Caveats and pending work

Map metadata embeds a historical Parent-manifest hash that differs from the present manifest. Its embedded Parent-network JSON hash matches the current network file. The current Parent manifest hash is `4b0d01861c0f2bed10e828088a14372882a4629a8be0f247a530e53547248e50`; Map's embedded historical value is `583fa34b928c45679af548629b6ecfe77fb59421447d40e1eb2e2c08b89d6dcf`. Their history/cause was not inferred. Current file-level manifest checks, identities, coordinates and paths passed; the discrepancy is logged in `VERIFICATION.json`. No metadata, manifest or correction was rewritten.

This visual does not establish Exact's hydraulic conditions, field calibration, optimal sensors, localisation accuracy or the mechanism of a missed localisation. The optional signature example is one finite-step reference state and supports no structural or causal inference. Full Prism placement/pagination, final caption numbering and page budget remain pending integration review. No scientific experiment or manuscript build was run.
