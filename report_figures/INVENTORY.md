# Figure input inventory

Only retained CSV/JSON values and existing workflow drawing logic are used. No solver, estimator, scoring or bootstrap execution is permitted.

The user-attached FINAL-ENGSCI700-Report-ESB-formatted.zip is authoritative. Its main.tex is byte-identical to the earlier ESB ZIP and is copied byte-for-byte into reference/report_main.tex for read-only checks. The requested extracted report directory is absent.

## Figure mapping

### f02_methodology_workflow

Port: `build_methodology_workflow.py: build/add_box/add_arrow`.

- `results/final_report_figures_20261011_pilot_v1/staging_asset_repair/generator/build_methodology_workflow.py` — `37a5a7cc5232c8cf6caea06f4bf332669b4b3ad17711d9b15d37800b71367fbc` — CAPTURED

### f03_networks

Port: `build_pass02a.py: main, network-map block`.

- `data/network_design/titahi_bay_gloaming_hill/parent/parent_nodes.csv` — `21fd139ae131bfa8b594caa63298d275f656796d3c0e1856d41caa1c21542d64` — MATCH
- `data/network_design/titahi_bay_gloaming_hill/parent/parent_pipes.csv` — `c3f8294730190a94aca508c193d94ec25a930473f6cd2686ec9750482433413b` — MATCH
- `data/network_design/titahi_bay_gloaming_hill/exact_reduced/exact_reduced_nodes.csv` — `a2b536555e7acf72d6dffbde335b1d56e9aa03330f1a49d47a7de5abe13ccf0a` — MATCH
- `data/network_design/titahi_bay_gloaming_hill/exact_reduced/exact_reduced_pipes.csv` — `696ae814b0db9d3bb550568332cef601291cb147abd372b617e3e66f29a42fc7` — MATCH
- `data/network_design/titahi_bay_gloaming_hill/map_reduced/map_reduced_node_parent_crosswalk.csv` — `f91c4b449332fcf1f8c75a5cbdeffa60e19e1a843a64ac0c1d8c1d3af52669c5` — MATCH
- `data/network_design/titahi_bay_gloaming_hill/map_reduced/map_reduced_edge_parent_paths.csv` — `6f094a3bd68437f5279ce939ea3ac47a22088f84018d6db84a645bed33e4870a` — MATCH
- `data/network_design/titahi_bay_gloaming_hill/exact_reduced/sensor_nodes.csv` — `c8c68f4a8ac93ef4ad631d19b77b98152ed4d2eedfe9ef06002f685dad394e86` — MATCH
- `data/network_design/titahi_bay_gloaming_hill/exact_reduced/leak_candidate_records.csv` — `093e2dde62ebeaa044424490686d0faf0e07d477c91c0f0fa6b971e1f57e8dcb` — MATCH

### f04_signatures

Port basis: retained unit-column signature/profile logic, expanded by the authorised matrix-only nearest-neighbour description in `f04_signatures.describe/build`. Exact-to-Exact, P=178; top-level sensitivity files only.

- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy` ? `28bd19c11bbfe0dd60d7818a66a5356243374ef64a524cb9430165ef0a6aaf4b` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/state_index.csv` ? `9237bf5a26904249fad20348c8f732c81fbea0100b67ceda5bcc7886994e8c54` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/candidate_columns.csv` ? `da741e25f2d285688397c8fa05031ae77b6510823eac61962eda03a8ed1b0d11` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/sensor_rows.csv` ? `9032bbfc1fe26f9a63a893b97eff32fb628416263b83e03504272252beec37c7` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/sensitivity_diagnostics.csv` ? `5f6324bbcafe3117ed82e83cc5b63f6628bc487f91ee46e94df2021e37f6195f` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/g0_summary.json` ? `9e5311ef9417296b507c2e3e30c5fcea4c999970dfef8cbda0ecc30386a722a3` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/manifest.json` ? `c3808f3009225c905453732d5f3e020d59bd23265fc72cf0837538e8ea86648a` ? CAPTURED

### f05_fidelity_cost

Port: `refine_report_figures_pilot.py: fidelity/f2_b`.

- `results/final_report_figures_20261011_stage2_final_v1/source/fig02_exactness_and_cost.csv` — `5183554f003d587c8d18ce8807b5d4332f2e882b9a7f1bfa212a881ece4f7aee` — MATCH

### f06_discharge_error

Port: `build_figures.py: fig07`.

- `results/final_report_figures_20261010_a4/source/fig07_magnitude_error.csv` — `dab1b8b4ded62c3678b6fe76dbc75fd40a67e4a01be9fef4061fcc9e61c1ace0` — CAPTURED
- `results/report_support_20260928/tables/magnitude_tables.csv` — `405a3dc7f94da6cc7cecd04fb29350a44893418a0275b57a73429c5881e697c8` — MATCH

### f07_candidate_pool

Port: `refine_report_figures_pilot.py: density; refine_section4_figures.py: f5_final`.

- `results/final_report_figures_20261011_stage2_final_v1/source/fig05_candidate_density.csv` — `ffb73dffbd89623e3273eed6b70c97f845fa5375f740d6242bf766e4a1f6df23` — MATCH
- `results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json` — `630a7be2658142dc61f72f829075463fd82adb1a6c5ec32f302cd27b597186fa` — MATCH

### f08_truth_groups

Port: `build_figures.py: fig04/sigma_axis`.

- `results/final_report_figures_20261010_a4/source/fig04_accuracy_by_truth_group.csv` — `cfa5ca7a68bc6b10a8c417e09a370c4cd40b5525f1352042ce108ade7f7c946c` — CAPTURED

### f09_snr_accuracy

Port: `refine_section4_figures.py: f8_refined; finalize_section4_figures.py: targeted refinements`.

- `results/final_report_figures_20261011_stage2_final_v1/source/fig08_snr_accuracy.csv` — `5b7e3363c978305c7a6fa8a787c69042b7d296b1fa4e8fe9e36c870e594b1968` — MATCH
- `results/final_report_figures_20261011_stage2_final_v1/source/snr_support.csv` — `966617d23e2f55c7225af77125da6408244cc7e7f8d6a0d8f75dc37bfe273284` — MATCH
- `results/report_support_20260928/tables/sensor_attractor.csv` — `1c12c7139300e8be83444b43e94d53edf639ee56e89fd0af79ae9adad488c91b` — MATCH

### f10_sensor_subsets

Port: `build_figures.py: fig09`.

- `results/final_report_figures_20261010_a4/source/fig09_sensor_count.csv` — `b1b6efa57205206e026a307c55b144595928152bd6e2386961bbcbd15388d7d9` — CAPTURED
- `results/report_support_20260928/tables/sensor_count_mechanism.csv` — `71a14234ce6c7eae924ecbbccdb3f0db9d7b562fbafae14965a02cbef1066af3` — MATCH
- `results/candidate_density/sensor_count_20260926/summary.csv` — `5f58ba2cf7a9b1bc746d769f3095846652d6b8f2bb11ff00fb3af2967ec7cc23` — CAPTURED
- `results/candidate_density/candidate_density_wrapup_20260926_completion/proposed_claim_rows.csv` — `57c1ec891d1a01bd096a8bee1a07f706f44b7ac9620b5c8fe89510b1aa8fc73e` — CAPTURED

### f11_coverage_burden

Port: `refine_section4_figures.py: f6_refined; finalize_section4_figures.py: targeted refinements`.

- `results/final_report_figures_20261011_stage2_final_v1/source/fig06_coverage_burden.csv` — `c434bbd177a67b36d55267138e911206bd9c779a7c1e297d1d56be1fa7dc27f9` — MATCH

## Integrity

Register comparisons are retained in input_lock.json. CAPTURED means no previous hash was found for that resource, not a previous-register match. Every runtime read verifies the pinned hash. Any MISMATCH blocks all figures depending on that input.

## Superseded initial signature stop

f04_signatures: supplied reference matrix is 12 × 10 candidate records, with nine unique physical sites. It is not the requested 12 × 178 matrix. Final STOP CONDITIONS take precedence over the earlier instruction to plot a differing P honestly. No replacement matrix, statistics or figure is fabricated.

## Source dependencies

The pass02 release is untracked at task start. Network plotting reads its original manifest-verified network CSV/JSON inputs directly, so those untracked release tables are not runtime dependencies.

Times New Roman font paths and hashes, manuscript snapshot, authority-register paths/hashes, and every numerical input are in input_lock.json.

## Attached-report reconciliation

The attached report uses the seven-box methodology_workflow_v5 diagram, rather than the earlier two-lane generator output. The exact v5 generator was NOT FOUND. The final f02 ports box/arrow helpers from the located earlier generator and preserves content/order/layout from the retained, manifest-verified v5 SVG; workflow_reference in input_lock.json pins that asset. No experimental data are involved.

The separate P=9 median-discharge comparison is checked from metrics_by_noise.csv, verified against metrics_manifest.json, and remains distinct from the P=178 ECDF population. These additional QA inputs are pinned as p9_metrics and p9_authority.

The reviewed sensor claim table uses the explicitly authorised after-change hash in candidate_density_review_20260926_v2/manifest.json. Its before hash and preserved before snapshot remain recorded in input_lock.json; the frozen pre-review input hash is not substituted for the corrected reporting table.

## Completed f04 source contract (14 October 2026)

Exact-to-Exact candidate-pool study; top-level files only. No attempt_01 files are read. Tensor position 0 is demand state 195; positions 1 and 2 are 34 and 114. All states have 178 converged columns, 12 sensor rows, 12 sensor-node candidates and nine flagged truth sites.

- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy` ? `28bd19c11bbfe0dd60d7818a66a5356243374ef64a524cb9430165ef0a6aaf4b` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/state_index.csv` ? `9237bf5a26904249fad20348c8f732c81fbea0100b67ceda5bcc7886994e8c54` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/candidate_columns.csv` ? `da741e25f2d285688397c8fa05031ae77b6510823eac61962eda03a8ed1b0d11` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/sensor_rows.csv` ? `9032bbfc1fe26f9a63a893b97eff32fb628416263b83e03504272252beec37c7` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/sensitivity_diagnostics.csv` ? `5f6324bbcafe3117ed82e83cc5b63f6628bc487f91ee46e94df2021e37f6195f` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/g0_summary.json` ? `9e5311ef9417296b507c2e3e30c5fcea4c999970dfef8cbda0ecc30386a722a3` ? MATCH
- `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/manifest.json` ? `c3808f3009225c905453732d5f3e020d59bd23265fc72cf0837538e8ea86648a` ? CAPTURED

Panel (a) sorts unit-normalised columns by dominant sensor and then ascending original norm. Panel (b) now plots only state 0, with an explicit 1e-12 display floor and upper limit 1. Panel (c) contrasts sensor-node truth position 7 with competitor 11 and non-sensor truth position 6 with competitor 63. Both fixed pairs are evaluated in all three summary rows; all nine nearest-truth separations in each state are in out/f04_truth_nearest.csv. Closest-direction calculations are descriptive matrix summaries, not inverse estimation or trial scoring.

## Expanded final package: 14 figures (14 October 2026)

| Figure | Existing generator or retained logic | Inputs |
|---|---|---|
| f12_reduction_sequence | results/final_report_figures_20261010_a4/generator/build_figures.py: fig01 panel (c), fig02 head-prefix lines | operation log, statistics, head-prefix curve, gate tolerance, hydraulic precision bound, retained graph |
| f13_forward_verification | scripts/visual_reports/legacy_poster_package/render.py: epanet; evidence.py: epanet_tables; independent full_column_metrics.csv | original development-network CSV/JSON comparison outputs |
| f14_leak_size | existing SNR noiseless_accuracy.csv; snr_derive.py's retained truth-signature format; report Eq. sensitivity-linearisation-error | existing 81 clean cases at 5/10/20 percent demand; finite-leak responses and matching sensitivity columns |
| f15_lit_evaluation_design | new descriptive plot of the author's supplied comparison CSV | inputs_external/lit_evaluation_design.csv only |

All four sources exist. No NOT BUILT figure remains. New CAPTURED hashes mean no controlling prior hash was found; they are never represented as matches to a register. Prior matches are checked without updating data. The supplied literature CSV is preserved byte-for-byte.

| Lock key | Input path | SHA-256 | Prior register status |
|---|---|---|---|
| reduction_operations | `data/network_design/titahi_bay_gloaming_hill/exact_reduced/exact_reduction_operations.json` | `eaba7ade812d01b9200f30cbee4d713ca8fca60f1bf3f0803ad530278be6be63` | MATCH |
| reduction_statistics | `data/network_design/titahi_bay_gloaming_hill/exact_reduced/reduction_statistics.json` | `90a16563f001bec47b0ed97ffd34891b8ba2c87342bf8f2de1636e114dde66f8` | MATCH |
| reduction_curve | `results/representation/e5_20260915/figures/tables/head_error_curve.csv` | `0dc79cdf18fd63c9910352bfca5c44e07fdabe30be919ca90205618a43961cee` | MATCH |
| reduction_gate | `results/representation/e5_20260915/e5_forward_map_gate.json` | `b4f09c216a2192b5c0a52de2b16dda89e6bb1e5b2e434b79487539c488819353` | MATCH |
| hydraulic_summary | `data/network_design/titahi_bay_gloaming_hill/hydraulic_comparison/hydraulic_comparison_summary.json` | `7e484af57cdf9004244ca3a082e993f03959ba1e00cc9431ca7514bb7f5d8019` | MATCH |
| exact_nodes | `data/network_design/titahi_bay_gloaming_hill/exact_reduced/exact_reduced_nodes.csv` | `a2b536555e7acf72d6dffbde335b1d56e9aa03330f1a49d47a7de5abe13ccf0a` | MATCH |
| exact_pipes | `data/network_design/titahi_bay_gloaming_hill/exact_reduced/exact_reduced_pipes.csv` | `696ae814b0db9d3bb550568332cef601291cb147abd372b617e3e66f29a42fc7` | MATCH |
| epanet_heads | `results/next_phase/external_hydraulic_validation_v1/canonical_node_comparison.csv` | `2a5a3f5e86b05a3040df225cb973118b0cd3a683f11f3734be570b3c8b4bade7` | MATCH |
| epanet_pipes | `results/next_phase/external_hydraulic_validation_v1/canonical_pipe_comparison.csv` | `2ee4544b51733dcab53d5ed8d18b433eddf9fcc2f4ef7a0df3f184068b5d6a4b` | MATCH |
| epanet_summary | `results/next_phase/external_hydraulic_validation_v1/validation_summary.json` | `b7c2d48c62f9821f2f59236fff81b49724ad0deabfb5e40a530a67d6b58e6357` | MATCH |
| epanet_columns | `results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/full_column_metrics.csv` | `57d14af0ff6b054a12e294fc6faef581c157520ebfbf4679b9426fac0f6302ee` | CAPTURED |
| epanet_sensitivity_summary | `results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/validation_summary.json` | `5e1717e505d8f38112624ef9d91d27abd389f28daaa881e615bacb122db7cf7b` | CAPTURED |
| epanet_inverse | `results/next_phase/external_hydraulic_validation_v1_inverse/aggregate_localisation.csv` | `f5d2072894065558c1696d69efd3ff7e6b39c3c013c61e1735656fd206e62de3` | CAPTURED |
| leak_accuracy | `results/candidate_density/snr_detectability_20260926_v2/05_analysis/noiseless_accuracy.csv` | `11957670ac3e1a56507e9c8f296029abe4059a47e71e999f9cf64fd76b91385c` | MATCH |
| leak_signals | `results/candidate_density/snr_detectability_20260926_v2/05_analysis/truth_signatures.json` | `b8d2d34e67f504bb3ccca43a61360eeda3fd3469ab3f8fd504c5b046311eae49` | MATCH |
| leak_trials | `results/candidate_density/snr_detectability_20260926_v2/05_analysis/trial_rows.csv` | `593d35c14191216a5e381061edc8de6bec685427cc3dbe2a678c6a02135a5c2f` | MATCH |
| signature_tensor | `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy` | `28bd19c11bbfe0dd60d7818a66a5356243374ef64a524cb9430165ef0a6aaf4b` | MATCH |
| signature_states | `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/state_index.csv` | `9237bf5a26904249fad20348c8f732c81fbea0100b67ceda5bcc7886994e8c54` | MATCH |
| signature_columns | `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/candidate_columns.csv` | `da741e25f2d285688397c8fa05031ae77b6510823eac61962eda03a8ed1b0d11` | MATCH |
| literature_design | `report_figures/inputs_external/lit_evaluation_design.csv` | `4d5541113bbf79e14b826947bfe89dfc814331904c90dd55814b55df1bcd9bb2` | CAPTURED |
| development_authority | `results/final_report_figures_20261007_v1/evidence_sources.csv` | `0481d95b8e4305b55f05ebc88257452c6bb4798c5a12c34df35ecd76f1df21ba` | CAPTURED |

The EPANET head value is normalised MAE (0.145544... percent), not relative L1 head difference; this agrees with the authoritative Section 4.1 wording. Flow relative L1 is 0.0045018... percent. The sensitivity Frobenius difference is 0.200646... percent, matching both the report's 0.201 and the request's rounded 0.20. The source summary records a saved-cache provenance failure alongside passing external-physics criteria; the original independent current-solver comparisons are used here.
