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

Panel (a) sorts unit-normalised columns by dominant sensor and then ascending original norm. Panel (b) plots three-state ECDFs of half squared unit-vector distance, mathematically one minus cosine, with no zero floor or clipping. Panel (c) chooses the truth with the smallest nearest-other separation at tensor position 0; its same pair is evaluated in all three CSV summary rows. Closest-direction calculations are descriptive matrix summaries, not inverse estimation or trial scoring.
