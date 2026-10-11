# P4P ENGSCI 700 — §3.4 Observation and Sensitivity Models: Source Audit

Audit date: 10 October 2026 (Pacific/Auckland). Scope: static implementation tracing and inspection of retained evidence. This is an audit and writing handoff, not a draft of §3.4.

**Assessment: usable for drafting with the corrections below.** The implemented observation is a change in source-referenced head drop. Sensitivities are finite forward secants at a specified demand state, normally using a `1e-5 m³/s` perturbation. There is no universal candidate dictionary, noise model, rank convention, or ambiguity grouping across the project's studies.

## A. Repository state, authority and inspection scope

| Item | Verified state |
| --- | --- |
| Branch | `s2-research-final`, tracking `origin/s2-research-final` |
| HEAD | `3005cb4f900dd47ac9c7c9f16340a203a2f5b454` |
| Tracked working-tree changes at entry | None reported by `git status --short --branch` |
| Pre-existing untracked paths | Listed below; preserved |
| Permitted output | This new Markdown audit only |
| Execution boundary | No hydraulic solve, estimator, experiment, matrix regeneration, figure build, pytest, branch change, commit, or push |
| Read-only numerical inspection | Existing `.npy` shapes/dtypes and SHA-256 hashes; historical source-column maximum, duplicate-column equality, and stored CSV profile counts. No research module was imported or executed |

Initial untracked paths:

```text
inverse-model/notebooks/final_report_poster_figures.ipynb
inverse-model/notebooks/final_report_poster_figures_v2.ipynb
results/final/report_poster_figures_20261007/
results/final/report_poster_figures_20261007_v2/
results/final_report_figures_20261007_v1/
results/final_report_figures_20261010_v3/
scripts/visual_reports/build_legacy_poster_package.py
scripts/visual_reports/final_report_poster.py
scripts/visual_reports/legacy_poster_package/
tests/test_final_report_poster_v2.py
tests/test_legacy_poster_package.py
```

Git emitted a permission warning for the user's global ignore file. Branch/HEAD and the displayed repository status were readable; this audit does not certify ignored-file completeness.

Authority inspected: `AGENTS.md`; the complete `docs/REPOSITORY_MAINTENANCE.md`; `docs/CORRECTIONS.md`; `docs/VALIDATION_CONTRACTS.md`; `docs/PROJECT_GUIDE.md`; and relevant parts of `README.md`, `docs/REPRODUCTION.md`, `docs/RESEARCH_LOG.md`, `docs/COMPLETE_DOCUMENTATION.md`, frozen Phase-1 authority, and workload-specific protocols below. The maintenance guide's old cleanup expectation of `kevin-test` does not authorise switching away from the checked-out feature branch.

Principal implementation sources inspected:

- Hydraulic state and observation: `forward-model-refined/core/solver.py`, `core/network.py`, `utils/loaders.py`, `simulation/measurement.py`; `scripts/research_pipeline/model_validation.py`, `model_mismatch.py`, `packed_probes.py`, `experiment_matrix.py`, `estimator_validation.py`.
- Historical/scenario paths: `data/real_life_like/generate_scenario_from_real.py`; `scripts/generate_core_dataset.py`; `scripts/generate_realistic_map_network.py`.
- Controlled representations: `scripts/network_design/build_sensitivity_validation.py`, `sensitivity_validation.py`, `build_localisation_validation.py`, `localisation_validation.py`; `scripts/representation_study/config.py`, `arms.py`, `probes.py`, `grid.py`, `noise.py`, `estimators.py`, `experiments/cross_representation.py`.
- Candidate density and SNR: `scripts/representation_study/candidate_density/config.py`, `stage1.py`, `stage2.py`, `derive.py`, `sensor_count.py`, `snr_detectability.py`, `snr_inference.py`, `snr_derive.py`.
- Identifiability and placement: `scripts/research_pipeline/diagnostics.py`, `point_set_estimation.py`, `pilot_objectives.py`, `sensor_placement.py`, `pilot_state_generator.py`, `pilot_evaluation.py`; `scripts/benchmarks/analyse_point_estimation_matrix.py`; `scripts/build_phase1_ambiguity_supplement.py`; `scripts/validate_external_leak_sensitivity.py`, `validate_external_inverse_localisation.py`.

References below use repository-relative `file:line` locations at the audited HEAD. Within a paragraph/table, `:line` continues the immediately named source. Line spans identify the inspected implementation, not a historical-source checksum guarantee. Frozen artifacts retain their own code/environment provenance. Searches did not locate the actual frozen Report Plan v1.1 or the already audited §3.3 manuscript/source-audit document in the inspected documentation/result text corpus. Some temporary PDF-tool directories were inaccessible. Consequently the section-boundary recommendation in J follows the user's supplied brief, not an independently inspected plan. No LaTeX manuscript was edited.

## B. Verified mathematical formulations

### B1. Hydraulic baseline and leak injection

Use `H` for conventional hydraulic head and `h` for the solver's head-drop variable:

\[
h_i(d,x;\theta)=H_{\mathrm{source}}-H_i(d,x;\theta),\qquad h_{\mathrm{source}}=0.
\]

This sign follows the matched-engine contract `H_epanet_relative(i) = -h_local(i)` (`docs/archive/frozen_validation/EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md:52–78`) and the explicit report correction (`docs/CORRECTIONS.md:44`; `docs/RESEARCH_LOG.md:2640–2645`). It must override loose source docstrings that call all returned values simply “heads” or “pressure”.

For a fixed demand state `d` and hydraulic parameters `θ`, the leak-free baseline is

\[
h^0=h(d,0;\theta).
\]

It is not a zero-demand state and is not necessarily the same across demand states or models. `HydraulicProbe` solves the supplied demand vector with `leaks=None` and retains the result (`scripts/research_pipeline/model_validation.py:163–170`). `SensitivityAnalyzer.compute_A` defaults `baseline_leaks` to a zero vector, but explicitly supports a nonzero baseline (`forward-model-refined/core/sensitivity.py:233–235,257–264`). “Leak-free” applies to the audited studies' zero-leak calls, not every possible API call.

A single leak at candidate node `c_j` is a positive fixed withdrawal

\[
x=q_\ell e_{c_j},\qquad q_\ell\ge0\quad[\mathrm{m^3/s}].
\]

The solver forms `d_total = base_demands + leak_vector` and compensates the source for the total imbalance (`forward-model-refined/core/solver.py:97–116`). The controlled truth generator assigns `leaks[node_index] = magnitude` (`scripts/network_design/build_localisation_validation.py:350–357`). These are nodal fixed-demand leaks, not pressure-dependent emitters, leak areas, or physical pipe-orifice models.

### B2. Nonlinear observation

Let `S=(s_1,…,s_m)` be the **ordered** sensor list and `R_S` its row-selection operator. Define

\[
f_S(x;d,\theta)=R_S\{h(d,x;\theta)-h(d,0;\theta)\},
\qquad y_{\mathrm{clean}}=f_S(x;d,\theta),
\qquad y=y_{\mathrm{clean}}+\eta.
\]

Implementation: `heads - self.baseline_heads`, then `[self.sensor_nodes]` (`scripts/research_pipeline/model_validation.py:172–183`); controlled Parent truth: `sensor_heads - baseline_sensor` (`scripts/network_design/build_localisation_validation.py:337–372`); packed probe: `scripts/research_pipeline/packed_probes.py:13–37`.

With the same fixed source head in baseline and leak states,

\[
y_{\mathrm{clean},i}=H_i^0-H_i^{\mathrm{leak}}
=-\bigl(H_i^{\mathrm{leak}}-H_i^0\bigr).
\]

Thus a positive `y` denotes increased source-referenced head drop and decreased conventional head. It is neither absolute head nor a difference between two sensor locations. The EPANET path independently implements `baseline_relative_head - leaked_relative_head`, matching the local `leaked_h - baseline_h` (`scripts/validate_external_leak_sensitivity.py:239–249`).

Noise is added to the clean residual itself in these controlled studies. They do not independently noise two head records and subtract them; a `sqrt(2)` increase in residual standard deviation must not be inserted without changing the observation model.

### B3. Linear observation and its discrepancy from hydraulic truth

For an ordered candidate list `C=(c_1,…,c_P)`, the local approximation is

\[
y_{\mathrm{lin}}=A(d,\theta)\,x_C+\eta,\qquad
A_{ij}\approx\left.\frac{\partial h_{s_i}}{\partial x_{c_j}}\right|_{x=0}.
\]

Here `x_C` is a candidate-coordinate vector, unlike an all-node leak vector. Historical scenario code actually generates the clean residual with `A @ x` (`data/real_life_like/generate_scenario_from_real.py:141–151`); it does not perform a nonlinear solve for each sampled training/test leak. Its optional `measurement_type="absolute"` adds the baseline **solver variable** to that linear residual, still without reconstructing conventional absolute `H` (`:145–149`). The retained n45 scenario selects `measurement_type: residual` in its `metadata.json`.

Later nonlinear truth solves the hydraulics with the leak present. Therefore linear generation and nonlinear generation are different experiments. The eight generation/inversion/noise cells are explicitly separated in `scripts/research_pipeline/experiment_matrix.py:14–26,88–104`.

A measured linearisation diagnostic is

\[
E_{\mathrm{lin}}(j,q_\ell)=
\frac{\|f_S(q_\ell e_{c_j})-q_\ell a_j\|_2}
{\|f_S(q_\ell e_{c_j})\|_2}.
\]

`scripts/research_pipeline/model_validation.py:363–384` returns both absolute and relative error; the relative value is `NaN` for a zero clean-response norm. This is a diagnostic of a state/site/magnitude, not a guarantee that all matrices are valid at all leak strengths.

## C. Exact implementation mapping and numerical safeguards

### C1. Finite-difference matrix builder

The maintained production builder is `SensitivityAnalyzer.compute_A` in `forward-model-refined/core/sensitivity.py:198–355`:

\[
A^{(\delta)}_{ij}=
\frac{h_{s_i}(d,x^0+\delta e_{c_j};\theta)-h_{s_i}(d,x^0;\theta)}{\delta},
\qquad \delta=10^{-5}\ \mathrm{m^3/s}=0.01\ \mathrm{L/s}
\]

for the principal historical/representation/density workloads. `A` has units `m/(m³/s) = s/m²`, `x` has m³/s, and `y` has metres. The step is a **positive added withdrawal**, not a demand percentage. The later percentage leak magnitudes are separate quantities.

| Implementation question | Verified implementation and precise reference |
| --- | --- |
| Baseline | One solve for supplied `demands, baseline_leaks`; abort if `converged` is false (`forward-model-refined/core/sensitivity.py:257–264`) |
| Per-candidate solves | Independent positive perturbation for each requested column, always from the shared baseline; one solve per forward column (`:277–278,315–325`) |
| Row extraction | `A[:, column] = head_change[sensor_nodes]` (`:330–331`) |
| Candidate order | Exactly the supplied `leak_nodes` sequence; default `range(num_nodes)` (`:250–255,278`) |
| Sensor order | Exactly the supplied `sensor_nodes` sequence after integer conversion; default all nodes (`:241–248`) |
| Validation | Baseline-vector length, sensor/candidate bounds, and method name checked (`:235–246,252–255,272–275`) |
| Perturbation failure | Raises `RuntimeError` immediately (`:303–304,323–324`); does not silently substitute a zero column or finish a partial matrix |
| Diagnostics | Local method, convergence flag, residual, iteration count and node index recorded (`:326–355`) |
| Warm starts | Default perturbed start is baseline heads; optional `presolve` supplies an initial guess (`:178–183,192–196,318–322`) |
| Central option | `(h_plus-h_minus)/(2δ)` with two solves; at zero baseline the default negative-leak safeguard falls back to forward (`:279–305`) |

The API does not itself exclude the source or reject duplicate sensor/candidate indices. It does not enforce a positive finite epsilon, evaluate truncation error automatically, or certify nonlinear validity at the eventual leak magnitude. These responsibilities must not be attributed to `compute_A`.

At source index zero, an added source “leak” is cancelled by source compensation and the source head remains fixed (`forward-model-refined/core/solver.py:113–116,132–135,154–155`). The retained historical source column has maximum absolute value **0.0**. Principal candidate experiments explicitly exclude that column. Likewise, a source sensor row would contain no leak information; it is excluded by their sensor definitions. The solver API now supports an explicit `source_index` (`forward-model-refined/core/solver.py:39,76–81`); the audited physical workloads use source zero / PN0000.

Node IDs and positions must be kept distinct. JSON node order is preserved by the loader (`forward-model-refined/utils/loaders.py:44–57`), and `WaterNetwork` builds an ID-to-position map (`forward-model-refined/core/network.py:48–55`). For different representations, use the published Parent crosswalks, not numerical equality of arm-local indices.

### C2. Additional builders and acceptance layers

1. **Model-validation Jacobian:** `scripts/research_pipeline/model_validation.py:327–351` separately builds all-node columns from `HydraulicProbe.response`. Its central option directly probes negative magnitudes and has no one-sided fallback. It is a validation alternative, not proof that the retained production matrices were central differences. `HydraulicProbe.full_heads` returns a leaked result without checking its convergence flag (`:172–178`); enclosing validation/gating matters.
2. **Validated n45 estimator matrix:** `scripts/research_pipeline/experiment_matrix.py:580–604` rebuilds the forward Jacobian with `root_tolerance=1e-14`. The legacy default is `1e-9`; both still use forward differences and `epsilon=1e-5` (`scripts/research_pipeline/estimator_validation.py:48–56`). The source explains that the legacy root tolerance produced spurious differences between structurally identical columns (`scripts/research_pipeline/experiment_matrix.py:581–585`). Do not describe this as a change to central differencing.
3. **Controlled representation tensors:** `scripts/network_design/build_sensitivity_validation.py:247–282` calls the production builder per state with the specified row/column lists. All arms use deterministic damped-Newton initial guesses (`:208–226`), because some Parent perturbations stagnate from the baseline guess alone. This changes initialisation, not the perturbation formula.
4. **Strict truth and search roles:** `scripts/representation_study/probes.py:15–50` permits one presolve-assisted retry and accepts finite heads with residual below the profile tolerance, retaining the raw backend flag separately. `CountingSolver` counts inner search calls without this gate (`:53–82`). `exact_probe` distinguishes truth/verifier from search (`:115–123`). It is incorrect to claim that every inner candidate-search hydraulic call is individually accepted by the truth gate.
5. **Production solver limitation:** `forward-model-refined/core/solver.py:158–169` combines maximum continuity error (m³/s) and energy error (m) into one `residual` and checks backend success plus an absolute tolerance. The units problem is expressly documented in `scripts/research_pipeline/model_validation.py:298–320`. Later nonlinear candidate/winner checks use their own relative-continuity contract; an API success flag alone is insufficient.

The name `compute_A_cached` is misleading if read as a cache-hit guarantee: both branches currently call `compute_A` (`forward-model-refined/core/sensitivity.py:357–372`). Persisted-cache provenance checking is a separate facility (`:57–157`), including ordered sensors, epsilon, network/demand hashes, source and shape.

### C3. Secant versus infinitesimal derivative

The actual matrix is a finite secant. The retained sensitivity package explicitly reports material step dependence: epsilon `1e-4` and `1e-6` differ from the historical reference by about 56% and 6.3%, respectively; `1e-5` reproduces it to approximately `1.2e-6` relative (`data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/README.md:18–24`; `scripts/network_design/build_sensitivity_validation.py:17–22`). These are retained comparisons, not fresh calculations in this audit.

Use derivative notation as the mathematical target and explicitly give the implemented secant. Agreement of Parent and Exact at a common epsilon establishes preservation of that construction. It does not establish convergence to the infinitesimal Jacobian or accuracy for arbitrary finite leaks.

## D. Sensors, candidates and dimensions by principal workload

| Workload / identity | Network size | Sensors and matrix shape | Candidate population / scope |
| --- | ---: | --- | --- |
| April controlled-nodal artifact | 40 nodes | Stored `data/core_nodal/scenario/sensitivity_A.npy`: **10×40** | All-node storage; not the later n45 benchmark |
| Historical n45/s12 scenario | 45 nodes | **12×45**, including zero source column | 45 stored columns; 44 non-source inverse locations where that rule applies. Scenario generation itself samples a smaller asset-derived set: metadata records 10 distinct candidate nodes / 12 candidate records, two sampled records per scenario |
| Phase-1 external sensitivity comparison | Same historical 45-node network | **12×44** local and EPANET matrices | Every non-source node 1–44; the historical source column is removed for the comparison |
| Controlled Parent / Exact / Map sensitivity preservation | 770 / 179 / 45 nodes | Each stored tensor **337×12×10** | 10 candidate records C1–C10 at **nine unique Parent locations**; 337 = base + 336 demand states |
| Phase-8 localisation | Same controlled arms | Raw 12×10 matrices; location-level 12×9 dictionaries | Nine unique truth/search locations; same Parent truth across arms. 336 controlled states; base is for gates/reporting |
| E2 / E3 / E4 and E5 localisation | Exact 179 / Parent 770 / controlled Map 45; E5 intermediate rungs | 12 sensors, nine unique searched locations | Nine truth sites guaranteed in the P=9 search. E2 Exact truth; E3/E4 Parent truth. Three selected states 195, 34, 114 |
| Candidate-density primary | Exact 179 | Stored tensor **3×12×178** | All 178 non-source Exact nodes, including sensor nodes. Fixed nine truth sites; smaller P=9/20/45/90 pools are ordered subsets |
| Candidate-density follow-up / SNR | Parent truth, Exact inversion | 12 sensors; inherited state-wise 12×178 matrices for original three states | P=178. SNR retains the original nine truth sites; other follow-up arms have their own new-site or new-state populations |
| Later sensor-count characterisation | Parent truth, Exact inversion | `m×178`, m=12/9/6/3, row slices of the retained tensor | P fixed at 178; one reference layout and five sampled subsets at each lower count |
| n45 point-estimation model-validation matrix | Historical n45 | 12 sensors; all-node Jacobian storage with **44 non-source search columns** | 44 candidate locations; 25 states in the full retained study; separate validated-root-tolerance route |
| Solver–placement generalisation pilot | Historical n45 / n60 | 12 selected rows per layout, 44 / 59 non-source candidates | Fresh partitioned states, two solvers, three primary layouts plus labelled D-optimal diagnostic |

Dimension evidence was read directly from the arrays listed in the checksum appendix. Interpretation comes from `data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks/metadata.json`; `scripts/validate_external_leak_sensitivity.py:239–249` and its retained full-matrix summary; `scripts/network_design/build_sensitivity_validation.py:120–158,247–282`; `scripts/network_design/build_localisation_validation.py:139–149`; `scripts/representation_study/candidate_density/stage1.py:547–599`; and `scripts/representation_study/candidate_density/sensor_count.py:65–74,92–117`.

**Historical sensor order:** `[2,4,8,9,19,20,26,28,35,36,37,43]`, as recorded in `data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks/metadata.json`.

**Controlled sensor order (S1–S12 / CONFIG):** PN0019, PN0048, PN0082, PN0097, PN0332, PN0340, PN0466, PN0520, PN0626, PN0654, PN0666, PN0743 (`scripts/representation_study/config.py:21–24`; `scripts/network_design/build_sensitivity_validation.py:130–133`). The inherited generator chooses length-weighted betweenness plus greedy geographic spread, excludes source zero, and returns sorted indices (`scripts/generate_realistic_map_network.py:1295–1320`). Seed 20260606 is the controlled map-generation provenance; this was not localisation-optimised sensor placement (`docs/CORRECTIONS.md:46`).

**Controlled unique candidate order:** PN0399, PN0048, PN0609, PN0192, PN0520, PN0466, PN0344, PN0019, PN0061 (`scripts/representation_study/config.py:25–27`). The ten-record matrix uses C1–C10 numeric order; C6 and C9 both map to PN0466 (`data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/candidate_columns.csv:2–11`). Each duplicate record is actually solved independently (`scripts/network_design/build_sensitivity_validation.py:250–252`), and the retained package reports bit-identical columns throughout. This rank loss is candidate-definition degeneracy, not reduction damage.

**Expanded candidate order:** the nine truths above first, followed by 169 remaining non-source IDs sorted lexically (`scripts/representation_study/candidate_density/config.py:61–82`). Candidate and sensor order is published in `01_sensitivity_pool178/candidate_columns.csv`, `sensor_rows.csv`, and `state_index.csv`. Adding columns changes the inverse search space; it does not add sensors or change the underlying hydraulic node count.

The historical n45 and controlled 45-node Map are distinct dataset lineages (`docs/PROJECT_GUIDE.md:177–194`). `P=45` in density experiments is a candidate-pool size on the 179-node Exact network, not another 45-node network.

## E. Noise, leak strength, seeds and SNR by workload

### E1. Intended later SNR definition

For independent equal-standard-deviation residual noise,

\[
\eta\sim\mathcal N(0,\sigma_m^2 I_m),\qquad
\mathrm{SNR}=\frac{\|y_{\mathrm{clean}}\|_2}{\sigma_m\sqrt m}
=\frac{\mathrm{RMS}(y_{\mathrm{clean}})}{\sigma_m}.
\]

This is a dimensionless amplitude ratio, not a power ratio or decibel value. Its denominator is `sqrt(E||η||²)`, not the realised noise norm and not exactly `E||η||`. Source: `scripts/representation_study/estimators.py:159`; `scripts/representation_study/candidate_density/stage1.py:1029–1031`; `scripts/representation_study/candidate_density/snr_inference.py:188–190`; frozen SNR V2 `docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md:218–221`.

| Workload | Noise and strength definition | Seeds / paired conditions / boundaries |
| --- | --- | --- |
| Historical n45 scenario | `σ_sample=max(1e-12, noise_scale*max(std(head_clean),1e-12))` metres, with `noise_scale=0.001` in the retained metadata. This dimensionless scale is **not** `0.001 m`. Leak rates come from candidate nominal m³/s or L/s converted by `/1000`, then independent 8% Gaussian multiplicative jitter clipped nonnegative | Single sequential `default_rng(seed)`, retained seed **20260606**; 150 train / 25 test; two candidate records sampled without replacement. Clean data are linear-generated. `data/real_life_like/generate_scenario_from_real.py:202,264–290,308–309` |
| Current controlled-nodal generator | Uniform leak magnitudes between CLI bounds (m³/s); `σ=0` when `noise_scale<=0`, otherwise `max(1e-12,noise_scale*std(Ax))` | Static random/even sensor selection and sequential supplied RNG; `scripts/generate_core_dataset.py:65–66,71–112`. Its zero-noise handling differs from the real-life-like generator |
| Phase-1 external inverse | Fixed single leak `1e-5 m³/s`, EPANET response; clean/noiseless external comparison | Protocol `docs/archive/frozen_validation/EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md:457–461`; no noisy or multiple-leak external-performance claim |
| Phase 8 | `σ=1e-4 m = 0.1 mm`; clean plus **30** noisy replicates. Leak `q=f*sum(consumer demands)`, f=5/10/20% | Study seed **20260814**, tie seed **20260815**; per-state seed `crc32(str(state_id)) XOR study_seed`; noise bank shared across arms and estimators. `scripts/network_design/build_localisation_validation.py:68–74,120–122,344–361,825–833` |
| n45 eight-cell model-validation study | `σ=1e-4 m`; 5/10/20% of state consumer demand; 30 noisy replicates | Study/state-design seed **20260814**; key `[study_seed, crc32(state_id), true_node, fraction_index, replicate_key]`, deliberately no cell ID. `scripts/research_pipeline/experiment_matrix.py:168–180,303–338`. Four noisy cells share each vector |
| E-series / candidate-density primary | σ in **mm**: 0, 0.05, 0.1, 0.2, 0.5, 1; three replicates for each positive level, one clean `replicate=-1`. Magnitudes 5/10/20% headline, 1% exploratory | Reuse Phase-8 bank at 0.1 mm; other positive levels use `extra_noise_vector` with sigma in its deterministic key. They are not all scaled copies of one draw. CONFIG study seed 20260814, linear tie seed 20260815, packed seed 20260907. `scripts/representation_study/config.py:28–39`; `scripts/representation_study/noise.py:66–80`; `scripts/research_pipeline/packed_comparison.py:16–32` |
| SNR V2 grid | σ in **mm**: 0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1. Leak fractions 0.001/0.002/0.005/0.01/0.02/0.05/0.10/0.20 of Parent consumer demand | **Scaled retained bank**, not E-series extra-noise generator. First three bank repeats; `float64(bank_row)*(sigma_mm/0.1)`. 5/10/20% use source slots `site*3+0/1/2`; all smaller fractions use the 5% slot. Deliberate cross-sigma and cross-magnitude correlation; both estimators receive identical observations. `scripts/representation_study/candidate_density/snr_inference.py:46–48,106–123,145–159` |
| Later sensor count | Retained 0.1 mm bank, repeats 0/1/2, original 5/10/20% Parent truth | Subset seed **20260926**; identical row projections of signal/noise into each subset; 243 trials per subset. `scripts/representation_study/candidate_density/sensor_count.py:46–74,104–117` |
| Solver–placement pilot | Independent `1e-4 m` noise; 5/20% of nominal state consumer demand; ten replicates | n45 seed **20260804**, n60 **20260805**. Draw all-node noise once per state/scenario/replicate, then slice by layout. `results/current/solver_placement_generalisation_pilot_v1/PREREGISTRATION.md:13–28`; `scripts/research_pipeline/pilot_evaluation.py:136–150,243–263` |

No sensor-noise level above is a verified field-device specification. The pilot explicitly calls 0.1 mm an assumed high-precision logger resolution (`results/current/sensor_placement_rejection_pilot_v2/config.json`, `evaluation_config.sensor_noise_source`).

**Frozen Phase-8 versus later grid:** Phase 8 has only clean and 0.1 mm, with 30 noisy repeats and 336 demand states. Later E-series/density uses three selected states, three noisy repeats, and five positive levels. SNR V2 extends magnitude/noise levels again. Their grids must not be collapsed into one “experimental noise setting”.

**Clean-case tolerance profile:** the primary declaration table says verification tolerances are ?for gates only? (`docs/CANDIDATE_DENSITY_PREDECLARATION.md:31`). The executed primary route selects `profile="verification"` whenever `sigma==0` (`scripts/representation_study/candidate_density/stage2.py:435?449`). The retained `04_inference_pool178/case_results.csv` confirms 216 clean verification rows (108 per estimator) and 648 operational rows at each positive sigma (324 per estimator). Report the executed clean/noisy distinction; the declaration shorthand alone does not describe this detail. This is a documentation discrepancy, not a fresh gate evaluation.

### E2. Alternative `snr_*` convention actually found

`scripts/benchmarks/analyse_point_estimation_matrix.py:447–482` produces a candidate-level observability table with

\[
\texttt{snr\_f}=
\frac{\operatorname{mean}_{\mathrm{states}}\|y_{\mathrm{NL,clean}}\|_2}
{3\sigma\sqrt{12}}.
\]

The source explicitly calls `3σ√m` a **visual noise-norm reference, not a detector threshold** (`:450–452`). It averages the clean signal norms by node/magnitude and is not the same grain as per-trial SNR. At the same signal norm it is one third of the later RMS/σ convention. Do not import these `snr_*` values onto the later SNR axis without labelling or conversion.

The placement evaluation also computes `detection_floor=3*σ*sqrt(m)` (`scripts/research_pipeline/pilot_evaluation.py:294`), which is an explicit study decision rule; it must not be confused with the later SNR grid's descriptive readouts. Similar constants do not make these uses scientifically interchangeable.

### E3. Zero noise and generic measurement support

- E-series and density raw result rows record SNR as `None` at zero sigma; the clean vector is exactly zero noise (`scripts/representation_study/noise.py:70–74`; `scripts/representation_study/estimators.py:159`).
- SNR analysis converts noiseless SNR to infinity and excludes it from finite bins (`scripts/representation_study/candidate_density/snr_derive.py:146–150`). This is consistent for the positive-signal leak cases. If clean signal and sigma were both zero, the ratio would require an explicit undefined-case policy.
- The historical real-life-like generator retains a `1e-12 m` floor even at `noise_scale=0`; it is not an exact noiseless generator (`data/real_life_like/generate_scenario_from_real.py:150`).
- `MeasurementModel` supports a different heteroscedastic option: `σ_i=(σ_abs+σ_rel*|reading_i|)*sensor_scale_i`, where per-sensor scales are clipped Gaussian draws from `RandomState(self.seed)`; measurement noise uses the supplied measurement-call seed (`forward-model-refined/simulation/measurement.py:24–48`). The constructor seed alone does not fix every later noise draw. This additive standard-deviation rule is not root-sum-of-squares. Do not attribute it to Phase 8 or SNR V2, whose actual paths bypass it.

### E4. Demand variation and genuine model mismatch

Demand-state variation alone is not model mismatch when truth and inversion use the same state. The controlled representation/density/SNR studies vary known demand states; controlled Map inversion introduces representation mismatch, not independently uncertain demand or roughness.

Genuine mismatch is implemented separately: observations use `TruthParameters`, while the design matrix uses `NominalParameters`, with type guards (`scripts/research_pipeline/model_mismatch.py:175–207,210–249`). Truth roughness, diameter and nodal demand receive independent mean-one lognormal multipliers, default relative SD **10%, 5%, 15%**, respectively (`:113–146`). Length is retained. The pilot also varies nominal spatial demands (10% relative SD) and low/medium/high demand multipliers 0.7/1/1.3 (`scripts/research_pipeline/pilot_state_generator.py:199–229`; retained pilot `config.json`). The final six of twelve planned locked-test states use mismatch; actual failed-state counts remain in the ledgers.

Mismatch residuals compare leaked and leak-free states **under the same truth parameters** (`scripts/research_pipeline/model_mismatch.py:241–245`); they do not add an unrelated nominal-baseline offset. Source-head mismatch is explicitly absent: a common head shift cancels under this relative observation (`:23–29`). Field pressure drift is not thereby validated.

“Sparse sensor availability” in `scripts/run_defensible_inverse_workflow.py:6,47–56` means choosing a static random sparse layout. The later sensor-count study means fixed sampled subsets. A time-varying outage/dropout process was **NOT FOUND in the inspected principal observation paths**; do not imply missing-at-random time-series sensors were tested.

## F. Identifiability diagnostics, interpretation and section placement

| Quantity | Implemented definition / source | Limitation and recommended home |
| --- | --- | --- |
| Normalised signature | `u_j=a_j/||a_j||₂`, guarded zero norms; cosine `u_jᵀu_k` (`scripts/research_pipeline/model_validation.py:354–360`; `scripts/network_design/sensitivity_validation.py:60–76`) | Describes shape, discards strength. A near-unit cosine is not an absolute distinguishability threshold. Define in §3.4 |
| Pairwise cosine / coherence | Raw signed cosine above; placement coherence additionally uses absolute cosine and counts unobservable columns (`scripts/research_pipeline/pilot_objectives.py:165–194`) | Absolute coherence and signed positive-leak similarity are different conventions. Zero-norm cosine is undefined physically even where display code sets a diagonal to 1. Define chosen convention in §3.4 |
| Singular spectrum / numerical rank | `np.linalg.svd(..., full_matrices=False)` and `np.linalg.matrix_rank` (`scripts/network_design/sensitivity_validation.py:362–389`) | NumPy numerical rank depends on scale, dimensions and tolerance. Rank ≤ min(m,P). Do not equate full row rank with unique all-candidate inversion. §3.4 |
| Entropy effective rank | `exp(-Σ p_k log p_k)`, `p_k=s_k/Σs` (`scripts/network_design/sensitivity_validation.py:338–346`; `scripts/research_pipeline/diagnostics.py:12–19`) | Continuous spectral concentration measure, not a count of exactly identifiable leak nodes. §3.4 if used |
| Other rank summaries | Number with `s_k/s_1>1e-3` (`scripts/research_pipeline/diagnostics.py:28`); cumulative-energy ranks at 90/95/99% (`scripts/research_pipeline/sensor_placement.py:565–567`) | These are different definitions, not alternate names for numerical/entropy rank. State the threshold/definition beside any value |
| Condition number | Representation metrics use `s_max/s_min`, infinity when `s_min<=1e-12` (`scripts/network_design/sensitivity_validation.py:349–359`); general diagnostics use `np.linalg.cond(A)` (`scripts/research_pipeline/diagnostics.py:24–28`); greedy placement uses a `1e-15` floor (`scripts/research_pipeline/sensor_placement.py:106–111`) | Report which implementation. A wide full-row-rank matrix can have finite reported condition number while possessing a nontrivial candidate-space nullspace. §3.4 definition; Chapter 4 values |
| Amplitude-adjusted distinguishability | Whitened columns `b_j=R_noise^(-1/2)a_j`; directional squared residual `min_{α≥0}||b_j-αb_k||²`; implementation symmetrises by taking the minimum of the two directions (`scripts/research_pipeline/pilot_objectives.py:50–74,77–86,127–140`); `separability_matrix` returns its square root (`scripts/research_pipeline/point_set_estimation.py:277–280`) | Includes strength and noise weighting; name directed/symmetric convention. Linear Gaussian surrogate, not measured estimator accuracy or universal nonlinear identifiability. Brief §3.4; estimator use §3.5 |
| Cosine families | Single-linkage threshold graph connected components (`scripts/research_pipeline/point_set_estimation.py:199–223`); “complete linkage” helper is a deterministic greedy clique partition (`:226–253`) | Single linkage can chain dissimilar endpoints; clique partition depends on deterministic construction. Threshold 0.98 is descriptive, not a proof of hydraulic equivalence. E-series uses the latter; density `scripts/representation_study/candidate_density/derive.py:685–699` uses the former |
| Structural ambiguity | Source/sensor anchor set; fold sensor-free components separated by articulation vertices (`scripts/research_pipeline/model_validation.py:52–96`) | Exact topological argument within the fixed-demand model and fixed sensor layout. Additional sensors can alter the anchor set and separate an old class. Do not repeat an unqualified claim of equivalence “under any forward model” from the docstring |
| Nonlinear hydraulic ambiguity | Amplitude-fit another candidate's full nonlinear response; relative residual matrix (`scripts/research_pipeline/model_validation.py:225–253`) | Depends on demand state, leak strength, solver floor and fit acceptability. Distinct from cosine grouping. Explain distinction in §3.4; detailed validation/results in Chapter 4 |
| Noise-equivalent taxonomy | Directional nonlinear cross-fit absolute residual ≤ `σ√m`, after structural classes (`scripts/research_pipeline/estimator_validation.py:211–248`) | Not cosine-threshold grouping, not a calibrated field detection limit. Fixed sigma/magnitude/layout dependence |
| Tie blocks and outcomes | Seeded priority within tolerance blocks (`scripts/network_design/localisation_validation.py:126–182`); later nonlinear rank interval correction in follow-up Addendum 2 | An estimator's objective tie is not a sensitivity-family membership. Put ranking/tie policy in §3.5 and observed tie rates/coverage in Chapter 4 |

For P>m, the all-candidate linear map cannot be injective on arbitrary vectors. Sparsity/nonnegativity may improve recovery for some cases, but a small residual, a finite condition number, or high numerical rank alone proves neither unique sparse recovery nor correct localisation. Source-column exclusion is necessary before interpreting a trivial zero column as ambiguity in the physical candidate population.

For the 12×10 controlled matrices, the duplicated PN0466 records introduce one exact dependence. The retained package reports rank loss and spectra for both raw-record and nine-location matrices; this should not be described as a sensitivity loss caused by Exact reduction. Reduced sensor selection changes the rows of A, its signature geometry and rank; it does not change the leak dictionary when P=178 is fixed.

## G. Principal frozen/retained evidence and claim boundaries

| Evidence / protocol | Retained data location | Sensor/candidate scope and permissible claim |
| --- | --- | --- |
| Semester-1 historical baseline/scenarios | `data/current/titahi_bay_gloaming_hill_n45_sensors12/`; `scenario_2leaks/{metadata.json,sensitivity_A.npy,train.csv,test.csv}`; April `data/core_nodal/scenario/` is separate | n45: 12 sensors, 45 stored columns, source zero column; asset-derived training truth distribution is narrower than all-node search. Current generator describes the route, but the cache is not a newly reproduced artifact |
| External EPANET validation | `docs/archive/frozen_validation/EXTERNAL_HYDRAULIC_VALIDATION_PROTOCOL.md`, `PHASE1_CLOSEOUT.md`; `results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/`; `..._inverse/`; `..._ambiguity/` | Historical n45, 12 sensors, 44 non-source comparison columns. Fixed single `1e-5 m³/s` leak. Equation/sign/sensitivity comparison under matched simplified assumptions, not field validation |
| External full-family follow-up | `results/workstreams/epanet_large_network_closure_v2/RESULT_INDEX.md`; `docs/reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md` | Separate 25-network / 2,125-column diagnostic indexed by `docs/PROJECT_GUIDE.md:303–323`; sensor counts depend on network/configuration. Exact-matrix clean and fixed-noise/drift stress are not independent nonlinear-truth validation; historical Phase-3 failure is not overwritten |
| Parent/Exact/Map sensitivity | `data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/`; `validation_summary.json`, `MANIFEST.json`, `sensor_rows.csv`, `candidate_columns.csv`, `state_index.csv`, `A_{arm}.npy`, `singular_values.csv` | 12×10 per state, nine unique locations, base + 336 states. Parent/Exact preserve this secant dictionary to numerical precision; Map distortion is measured. No inverse accuracy is generated by this phase |
| Phase-8 controlled localisation | `data/network_design/titahi_bay_gloaming_hill/localisation_validation/PREREGISTRATION.json`; `truth_observations.npz`, `noise_realizations.npy`, `MANIFEST.json` | Parent nonlinear truth shared by all three arms; 12 sensors, nine unique truth/search sites, 336 states, 5/10/20%, clean + 30×0.1 mm. Gate/reference base excluded from full-state aggregates |
| Representation E1–E4 | `docs/STAGE1_PREDECLARATION.md`; `results/representation/E2_matched_20260912/`; `results/representation/execution_20260912/comparison/E3/`, `E4/`; `.../metrics/` | E2 Exact/Exact; E3 Parent/Exact; E4 Parent/Map. 12 sensors, P=9, states195/34/114, 1,728 trials/estimator including 432 exploratory 1% cases; 1,296 retained-magnitude trials. Post-hoc family/Top-5 additions are labelled |
| Exact staircase E5 | Same Stage-1 declaration; `results/representation/e5_rerun_noisebank_20260916/`; `e5_rungs_clean_20260921/`; `docs/archive/E5_INTERPRETATION_NOTE.md` | Protected 12 sensors / nine locations across six rungs. Exact reduction preserves fixed observations/localisation under this dictionary. Original noise/tie/timing package remains historical; runtime is a Chapter-4 matter |
| Candidate-density primary | `docs/CANDIDATE_DENSITY_PREDECLARATION.md` plus `CANDIDATE_DENSITY_ADDENDUM_01.md`, `_02.md`; `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/`, `04_inference_pool178/`, `06_tables/primary_claim.json` | Exact truth and inversion; fixed nine truths, three states, 12 sensors; P=9/20/45/90/178. Own P=9 slice is the primary comparator under Addendum 2. 50 nested chains, seed20260921; truth always searchable. Not random-network accuracy |
| Follow-up | `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md` and addenda; `results/candidate_density/candidate_density_followup_20260923/` | Parent-truth GF1 anchor; new-location and linear-state-diversity arms have separate populations. Original GF1 failure retained; amended rank-interval reevaluation reported alongside it. Nonlinear state diversity was not run |
| SNR V2 | `docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md`; `results/candidate_density/snr_detectability_20260926_v2/01_g_head/verdict.json`, `inference_manifest.json`, `05_analysis/`, `07_verification/delivery_verification.json` | Parent truth / Exact inversion, P=178, 12 sensors, nine selected truths, three states; 4,752 trials/estimator. Prospective descriptive characterisation, not a fitted operational alarm threshold. Final delivery, not initial root manifest, establishes completion |
| Sensor count | `results/candidate_density/sensor_count_20260926/{analysis_plan.json,manifest.json,subsets.csv,trial_rows.csv,summary.csv}` | P=178, m=12/9/6/3, fixed original truth/state/magnitude/noise population; 243 reference trials, 1,215 per lower count. Post-hoc descriptive, conditional on five subsets; no new hydraulics and no general monotonic sensor-count law |
| Sensor placement and mismatch | `results/current/sensor_placement_rejection_pilot_v2/{config.json,pilot_states_provenance.json,rejection_pilot_v2_report.md}`; `results/current/solver_placement_generalisation_pilot_v1/{PREREGISTRATION.md,PREREGISTRATION.sha256,THRESHOLD_RATIFICATION.md}` and per-dataset config/layout/failure tables | n45/12 with 44 non-source leak candidates; later n60/12 with 59. Matched/mismatched fresh states, independent noise shared across layouts/solvers. Practical thresholds remain unratified; this does not select a universally best placement |
| n45 model-validation/linearisation | `results/workstreams/point_estimation_model_validation_v1/titahi_bay_gloaming_hill_n45_sensors12/{analysis/,tables/,phase6_error_decomposition/}` | 44 non-source candidates, 12 sensors, 25 states in retained full study, eight cells. Validated Jacobian and numerical acceptability correction are essential; original NNLS/BVLS N2 and N3 claims withdrawn |

The later representation/density raw environments are not interchangeable with the original tensor-generation environment. The candidate-density Addendum 2 explicitly replaces exact upstream-environment reproduction with G0a deterministic rebuilding and G0b relative retained-column consistency (`docs/CANDIDATE_DENSITY_ADDENDUM_02.md:12–65`). The retained G0 summary passes 534 deterministic column comparisons and 27 truth-column comparisons; maximum relative difference `1.399000836035556e-13`, threshold `1e-10`. This does not erase `attempt_01_system_python_g0_fail/`.

SNR delivery reports all selected winners and gates passed, while retaining **453 unacceptable search fits, two independent candidate-verification failures and three bounded fallbacks** (`.../07_verification/delivery_verification.json`, `limitations`). The G-head verdict records **54/54** comparisons passed. The gate concerns the smallest 0.1% signal at the declared sites/states, comparing operational versus 1000× tighter tolerances, not global accuracy of every hydraulic state (`docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md:126–151`). No such check was rerun for this audit.

## H. Contradictions, corrections and superseded descriptions

1. **Head sign:** retained sensitivity README/summary and T1 say a leak “raises head”. Read as conventional head this is wrong. Use `h=H_source-H`, `y=Δh`; a leak lowers H (`docs/CORRECTIONS.md:44`). Preserve the retained words as historical evidence.
2. **“Exact Jacobian”:** retained A is epsilon-dependent forward secant, not an analytically evaluated infinitesimal derivative. Exact **reduction** does not make finite-difference linearisation exact.
3. **“12×44 versus 12×45”:** source-column exclusion, not an inconsistent sensor count or a different canonical network. Do not overwrite the historical 12×45 cache.
4. **“Ten candidates”:** distinguish records from unique locations. C6=C9 at PN0466; nine unique truth/search sites. Historical n45's ten distinct generation nodes are a separate population.
5. **“All observations are hydraulic truth”:** historical scenario train/test observations use A@x; Parent truth and the nonlinear cells use actual leaked solves. The historical optional “absolute” mode still uses the relative solver variable.
6. **“All Gaussian noise is the same”:** signal-relative scenario noise, generic heteroscedastic measurement support, fixed-metre Phase-8 noise, sigma-specific E-series streams and scaled-bank SNR V2 are distinct implementations. Raw zero-noise SNR can be null even though analysis displays infinity.
7. **“SNR everywhere means RMS/σ”:** the observability `snr_*` columns use state-averaged signal over `3σ√12`, a different descriptive quantity.
8. **“Phase-1 gate passed”:** external physics passed, but the combined full sensitivity/cache gate remains **false** in its retained readout. Cache mismatch `1.3631723374984797e-7` exceeded `1e-8`. Phase 1E continued only through the explicitly versioned fresh-matrix branch (`docs/archive/frozen_validation/PHASE1_CLOSEOUT.md:20–27,110–115`).
9. **“Source success certifies all solves”:** production flag/tolerance and later truth/search/winner contracts differ; some failures and retries are retained. Do not claim every inner search call was gated (`docs/CORRECTIONS.md:24`).
10. **“Cosine families are physical equivalence classes”:** similarity groups, structural classes, nonlinear amplitude cross-fits and estimator tie blocks are different objects. A connected component can chain. A layout change can alter structural classes.
11. **“Sensors were optimised for localisation”:** inherited reference layout is topology/spread based; later count subsets are post-hoc descriptive (`docs/CORRECTIONS.md:46`). No localisation-specific objective is established for the Parent/Exact reference layout.
12. **“Two sensor truth sites”:** four of nine are sensors, PN0019/PN0048/PN0466/PN0520. The SNR V2 declaration still says two; the register/narrative erratum supersedes that statement (`docs/CORRECTIONS.md:35`; retained SNR `narrative_errata.json`).
13. **“P=9 accuracy is network-wide”:** withdrawn inference; every truth is guaranteed in that search. P=178 also retains only nine selected truth sites, so its candidate expansion is not a random truth census (`docs/CORRECTIONS.md:33,37`).
14. **Historical invalidated inverse results:** Phase-4 graph-prior benefit is withdrawn; current verdict is No Defensible Graph-Prior Benefit. NNLS/BVLS withdrawals include both N2 nonlinear-clean and N3 clean-linear, not N3 alone. Raw exact accuracy and rank-inclusive top-1 are not interchangeable (`docs/CORRECTIONS.md:18,22–23`). None can validate A or an operational noise threshold.
15. **GF1 and ties:** original GF1 failed; follow-up Addendum 2 changes nonlinear truth-rank comparison to tie-block intervals and reports passing stored-record reevaluation. No retroactive claim that the initial gate passed (`docs/CORRECTIONS.md:36`). SNR new-magnitude tie-key collisions were corrected by stored-fit replay; scope before the SNR grid was not analysed and is closed under the freeze (`docs/CORRECTIONS.md:39,52`).
16. **E5 comparisons and timing:** original 143/243 endpoint, old noise/tie mapping, capped Parent noncompletion, and 658.2 s linear runtime are not current comparable evidence. Keep matched retained-bank endpoint and separate 90.7× full linear pipeline / 140× nonlinear per-trial workloads (`docs/CORRECTIONS.md:26–31,43`). These details belong in results, not the §3.4 model definition.
17. **Unchanged limitations:** C1 truth diversity is inconclusive; nonlinear state diversity was not run. Phase-6 delta and k=4/k=10 operating-point decision remain pending sign-off. Bootstrap conventions differ: E-series paired case versus candidate-density hierarchical paired versus C1 location bootstrap (`docs/CORRECTIONS.md:38,45,50–52`). No new experiment or reanalysis is authorised by this audit.

Other correction-register rows concern test counts, runtime metadata, path migration and BLAS flag recording; they remain binding but do not redefine the §3.4 equations. This audit supersedes none of them and edits no retained evidence.

## I. Verdicts for major report claims

PASS means supported within the stated workload; CORRECT means replace an overbroad/misleading formulation; SOURCE NEEDED means the named provenance or scope is not established here.

| Proposed claim | Verdict | Report-safe formulation / evidence |
| --- | --- | --- |
| Observations are absolute hydraulic heads | **CORRECT** | Principal residual studies use leaked minus leak-free source-referenced head drop, B2 |
| A leak causes positive sensor residuals while lowering conventional head | **PASS** | Explicit sign mapping and October correction, B1–B2 |
| Leak-free baseline uses normal state demands with zero leak | **PASS** | State-specific `h(d,0;θ)`, not zero demand, B1 |
| Leaks are added positive withdrawals in m³/s | **PASS** | Solver and truth injection, B1 |
| The sensitivity matrix is constructed using positive forward differences | **PASS** | Principal retained configurations; δ=1e-5 m³/s, C1 |
| Every candidate perturbation uses a new hydraulic solve | **PASS** | Forward construction, C1. Later row/column slicing of stored A does not regenerate it |
| A is an exact, state-independent derivative valid at any magnitude | **CORRECT** | State-dependent finite secant; validity assessed separately, B3/C3 |
| Current central-difference support means retained results used central differences | **CORRECT** | Optional API, default forward/fallback; validated n45 still forward, C1–C2 |
| The source is excluded by the generic matrix builder | **CORRECT** | Builder defaults include it; workload selection excludes it, C1/D |
| Historical n45 has 12×45 storage and 12×44 non-source comparisons | **PASS** | Actual stored shapes, D and checksum appendix |
| Representation matrices are 12×10 with ten unique nodes | **CORRECT** | Ten records, nine unique locations; C6=C9, D |
| P=178 means 178 random truth locations were evaluated | **CORRECT** | 178 searchable nodes, nine selected truths for primary/SNR, D/G |
| σ=0.1 mm means σ=1e-4 m | **PASS** | Phase8/retained grids, E |
| Historical `noise_scale=0.001` is an absolute sensor SD in metres | **CORRECT** | Dimensionless multiplier of signal spread, E |
| Later declared SNR is ||y_clean||/(σ√m) | **PASS** | Per-trial ratio; not the older `snr_*` convention, E1–E2 |
| All noisy comparison arms use matched observation/noise vectors | **PASS, scoped** | Phase8, paired E-series/density and SNR paths checked. This does not establish every exploratory package uses one stream |
| Positive SNR-grid sigma levels are independent draws | **CORRECT** | Same bank draw scaled across sigma; deliberate correlation, E |
| Source-head, pressure-dependent leak and time-varying sensor-dropout uncertainty were included | **SOURCE NEEDED** | Not established for these principal workloads; source-head shift explicitly absent, E4 |
| Cosine/effective rank/condition number directly measure localisation accuracy | **CORRECT** | Properties of A under stated convention; outcomes separate, F |
| Exact reduction preserves the declared sensitivity dictionary | **PASS** | Retained Parent/Exact secants at common inputs/epsilon; not arbitrary-state field validity, G |
| Phase1 establishes independent noisy, multileak, field accuracy | **CORRECT** | Simplified matched-engine single-leak scope; no such external-performance evidence, G |
| The current generator exactly reproduces the historical cache and demand baseline | **SOURCE NEEDED** | Known strict cache mismatch, different historical provenance; no regeneration performed, H8 |
| The draft follows the actual frozen Report Plan v1.1 and audited §3.3 wording | **SOURCE NEEDED** | Those documents not supplied/located in the inspected text scope; only user's h convention available, A/J/K |

## J. Recommended §3.4 writing structure

1. **Notation and observation operator.** State `h=H_source-H`, ordered sensors and fixed demand state; define leak-free baseline, positive leak withdrawals and nonlinear residual `f_S(x)` in metres.
2. **Linear approximation.** Define the candidate-coordinate relation `y≈Ax+η`, with separate sensor/candidate counts. Give the actual forward-secant formula, step and units; mention source exclusion, one baseline plus per-candidate solves, and state dependence.
3. **Synthetic observation/noise construction.** Distinguish linear-generated samples from nonlinear hydraulic truth. Describe the noise model appropriate to the reported workload. Give RMS/σ SNR and separate noiseless handling; point to an experiment table for varying noise grids.
4. **Identifiability and limitations.** Define column normalisation/cosine and the selected spectral conventions. Explain m<P, correlated columns, duplicate candidate records and limited linearisation validity. If pairwise separability is used, state its amplitude/noise weighting and linear-model scope.
5. **Short transition to inference.** Explain that regularisation, nearest-signature/nonlinear estimation, fitting bounds, ranking, tie resolution and set construction follow in §3.5. Keep numeric performance, noise/SNR curves, sensor-count effects, equivalence errors, withdrawals and runtime comparisons in Chapter 4.

Avoid inserting every historical helper into the main methodology. One concise workload table or cross-reference is sufficient to keep historical n45, controlled representation and expanded candidate-density dictionaries distinct. Do not transfer noise grids or rank thresholds between them without a label.

## K. Questions that genuinely remain

**No unresolved implementation question blocks the core equations in B or the forward-secant description in C.** The following block stronger provenance/coverage claims:

1. **Plan alignment:** obtain the actual frozen Report Plan v1.1 and audited §3.3 source handoff before certifying exact notation/section allocation. The equations here use the h definition explicitly supplied by the user; J is a recommendation, not a plan amendment.
2. **Historical exact reproduction:** the retained cache's exact generating source/environment and baseline demand provenance are not certified by this read-only audit. The scenario metadata lacks the later `demand_source`/`demand_units` fields written by current code, and Phase1 already records cache nonreproduction. A sentence claiming byte-exact recreation needs retained provenance, not a fresh solve or retroactive metadata insertion.
3. **Expanded scientific scope:** claims about real sensor hardware, field noise, time-varying outages, pressure-dependent leakage, or demand/model mismatch in the Parent/Exact SNR grid need a separate applicable retained protocol/result. Existing support for those mechanisms in another helper or pilot cannot supply that claim.

The pre-SNR tie-key scope, Phase-6 delta and operating-point sign-offs are existing research/report limitations, not reasons to rerun experiments for §3.4. Preserve their recorded status and keep them outside the core observation-model claim.

## Read-only verification receipt

- Initial status/HEAD recorded; this agent created only this audit. During inspection, an additional untracked `results/final_report_figures_20261010_a4/` directory appeared from concurrent work; it was not created or modified by this audit and is preserved alongside the initial untracked paths.
- Read-only checks also confirmed duplicate C6/C9 columns for all three arm tensors and counted stored primary-inference tolerance profiles.
- Principal arrays opened as existing data with `numpy.load(..., mmap_mode='r', allow_pickle=False)`; no matrix builder or hydraulic module executed.
- Source formulas traced to callers and workload-specific retained metadata/protocols rather than inferred from filenames or figure captions.
- Git whitespace check and citation-path/line existence check performed for this new document; these are document checks, not a clean repository test-suite claim.
- No external literature/browser lookup was needed: this is an implementation/evidence audit of supplied local sources, not a review of current external hydraulic standards or software documentation.

### Stored-array fingerprints read during this audit

| Existing artifact | Shape / dtype | SHA-256 |
| --- | --- | --- |
| `data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks/sensitivity_A.npy` | 12×45 / float64 | `62cc846c094b95f0475beac1c15fab14fb8ccffe4b31eb70e9bf190c35a5fcb8` |
| `data/core_nodal/scenario/sensitivity_A.npy` | 10×40 / float64 | `a898192717f000855c6b559e0c78ef41f3a781d6414750480b1dfc04e92d5f37` |
| `results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/full_sensitivity_local.npy` | 12×44 / float64 | `dfd7c0b3269e847baa5e766e80fb6ef536d6a75bf639d7a6ad8b0f0bacc334e0` |
| `results/next_phase/external_hydraulic_validation_v1_leak_sensitivity/full_sensitivity_epanet.npy` | 12×44 / float64 | `65c003bbffb1122f29ba9d2ea0c3179015d6b3b9a3343a66866578d8a6523478` |
| `data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/A_parent.npy` | 337×12×10 / float64 | `fa3a1812bb91dfea63317aae83bc943674533a195d4cda4f0242e0c13b4a78e8` |
| `data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/A_exact_reduced.npy` | 337×12×10 / float64 | `15559b8186ef2456e343cca61079430d1988e6331ee5292c4e0ae232194fcac9` |
| `data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/A_map_reduced.npy` | 337×12×10 / float64 | `4ae6574d263cca4f8b6d5cc05e786409b6e0164b75eeb15d3722dbd65aba8af3` |
| `results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/A_pool178.npy` | 3×12×178 / float64 | `28bd19c11bbfe0dd60d7818a66a5356243374ef64a524cb9430165ef0a6aaf4b` |
| `data/network_design/titahi_bay_gloaming_hill/localisation_validation/noise_realizations.npy` | 336×30×27×12 / float32 | `819943fda9cfd29390c4655b35cf8a72794de7f2077f9744e0cf0c32386ddcf6` |

End of audit. Existing evidence and source files are preserved.
