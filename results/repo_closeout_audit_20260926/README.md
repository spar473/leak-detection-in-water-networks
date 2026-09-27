# Project close-out blindspot review — 26 September 2026

## Assessment and scope

**Needs revision for final-report claims; strong underlying undergraduate research.** The most defensible contribution is a verified computational inverse-modelling framework, a controlled demonstration of faithful hydraulic reduction, and evidence explaining why sparse noisy observations do not reliably identify an exact leak node. The evidence does not establish an operational leak detector.

This review addresses the supplied project objectives and the three-page *2026 P4P Final Report Rubric Students-1.pdf*. The rubric is an assessment source, not an instruction to modify the repository. Its weights are literature 10%, framing 10%, design 20%, execution/evaluation 30%, interpretation/impact 25%, and communication 5%. No final-report page limit is stated in that rubric.

The review covered the hydraulic and inverse implementation, principal experimental families, current and frozen result authorities, documentation/provenance, and the rubric. It independently recounted key candidate-density and follow-up results. **Coverage is broad but partial:** not every line of every historical document, every raw result row, or every figure was inspected. No new hydraulic experiment or independent bootstrap rerun was performed. This is not a claim that every repository document has been exhaustively read or every historical result certified.

Branch: `s2-research-final`; inspected HEAD: `d70426175b34b4b23317557da5e1fa69bdf16e50`. The tree already contained substantial edits and candidate-density relocations. Those were preserved. No research source, frozen protocol, dataset, or retained result was changed; no commit or push was made. This separate review note is the only research-facing addition from this pass.

## Overall judgement against the original objectives

| Original objective | Assessment | Honest final-report wording |
| --- | --- | --- |
| Forward model with demands and boundaries | Achieved for the simplified, single-reference, steady-state demand-driven model; independently checked against matched EPANET equations. | Implemented and verified a simplified hydraulic modelling framework; not a calibrated model of actual utility operations. |
| Inversion for location and strength | Achieved computationally; performance is highly conditional on candidate pool, truth site, signal/noise and modelling assumptions. | Estimated single-leak location and magnitude under controlled synthetic conditions and measured its limitations. |
| Detect leaks | Main representation/density studies assume a positive leak exists. Historical classification work exists, but does not validate an alarm for the current headline pipeline. | Conditional localisation; operational detection/false-alarm calibration remains unestablished. |
| Sparse multiple leaks | Explored in older benchmarks and unknown-count work; not established by the latest one-sparse results. | A bounded extension, reported separately with its own validation. |
| Multiple time snapshots | Many states are evaluated; this alone is not joint inference combining information across snapshots. | State dependence was investigated; distinguish any genuinely joint estimator from repeated single-state evaluations. |
| Uncertainty | Synthetic variation, bootstrap intervals, tie ambiguity and some mismatch studies exist. | Experimental uncertainty conditional on the stated design, not calibrated posterior leak probabilities or field confidence. |
| Sensor placement | Meaningful pilots and descriptive subset results exist. | Studied sensor configuration effects; no broadly established optimal deployment policy. |

Sources: [project guide](../../docs/PROJECT_GUIDE.md), [core solver](../../forward-model-refined/core/solver.py), [representation estimator](../../scripts/representation_study/estimators.py).

## What is strong enough to build the report around

1. **Verification is substantial.** The project distinguishes equation agreement, hydraulic completion, sensitivity completion, inverse numerical validity and localisation performance. Matched EPANET checks support the implemented equations without pretending to validate field pressures. The later datum study explains the negative-pressure warnings within its artificial demand-driven contract. [EPANET report](../../docs/reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md)
2. **Exact reduction is a substantial engineering contribution.** Parent 770 nodes/869 edges becomes Exact 179/259, with explicit series/parallel laws, protected roles, physical-ID mappings and retained provenance. The retained hydraulic comparison has maximum head discrepancy `2.602e-18 m` over 336 controlled states. This is strong conditional preservation evidence. [Exact package](../../data/network_design/titahi_bay_gloaming_hill/exact_reduced/README.md)
3. **The reduction study separates cost from accuracy.** The clean six-rung nonlinear timing completed 9/9 trials at each rung, and supports approximately 140× Parent/Exact mean per-trial runtime on that workload. The linear sweep's 90.7× and the forward-only benchmark's 75.95× are different quantities. Do not combine them or extrapolate to all candidate counts. [Current evidence](../../docs/PROJECT_GUIDE.md)
4. **The main comparator is meaningful.** Exhaustive nonlinear one-sparse fitting tests all declared candidates and estimates magnitude, making it a useful comparison with linear matching. It is not merely a nonlinear refinement of a potentially incorrect linear shortlist.
5. **Negative findings are useful research.** The verified topology-prior workstream invalidated an attractive earlier solver result and found no defensible benefit for the tested formulation. That demonstrates critical evaluation rather than project failure. [Verified authority](../workstreams/numerically_verified_topology_prior_replication_v1/RESULT_INDEX.md)
6. **Failures and provenance are unusually well retained.** Failed numerical gates, excluded environment-mismatch runs, paired observations, tie handling, source hashes and corrections support an auditable research account. The report should expose the lessons without reproducing the entire development diary. [Corrections register](../../docs/CORRECTIONS.md)

These are credible undergraduate contributions. The reduction identities and the general idea of hydraulic inverse leak modelling are established concepts; originality should be located in implementation, controlled comparisons, validation, and the specific empirical findings, unless a literature review supports a stronger novelty claim.

## Independently checked result anchors

| Design | Linear exact hits | Nonlinear exact hits | Interpretation |
| --- | --- | --- | --- |
| P=9, pooled headline grid | 703/1,296 = 54.24% | 699/1,296 = 53.94% | Selected truth sites are guaranteed to be in the nine searched candidates. |
| P=178, same headline grid | 373/1,296 = 28.78% | 452/1,296 = 34.88% | Full retained-node pool; still the original nine truth sites. |
| P=178, 0.1 mm noise | 72/243 = 29.63% | 87/243 = 35.80% | Fixed synthetic noise, three states, nine sites, three magnitudes, three repeats. |
| P=178, noiseless | 62/81 = 76.54% | 81/81 = 100% | Matched-model clean performance is not noisy or operational performance. |
| Follow-up: 12 newly sampled retained truths, 0.1 mm | 10/108 = 9.26% | 10/108 = 9.26% | Different truth-site sample and only one repeat per condition; do not present the difference as a matched causal estimate. |

Headline density magnitudes are 5%, 10%, 20%; the 1% exploratory rows are excluded. The full saved package has 1,728 trials per estimator. The headline pool contrast averages one noiseless condition and fifteen noisy conditions; it is a design-weighted summary, not an expected real-world accuracy.

The 40-new-state linear arm has 6,480 paired pool trials: 3,900 P=9 hits and 2,305 P=178 hits, giving a difference of −0.246142. This strengthens the state scope of the linear comparison, but retains the same nine truth sites and does not establish nonlinear state generalisation.

Raw authorities: [density trials](../candidate_density/candidate_density_20260921/04_inference_pool178/case_results.csv), [pool slices](../candidate_density/candidate_density_20260921/05_rung_slices/slices_long.csv.gz), [follow-up trials](../candidate_density/candidate_density_followup_20260923/03_inference/trial_rows.csv), [40-state trials](../candidate_density/candidate_density_followup_20260923/05_state_diversity/trial_rows.csv). Published intervals were inspected but not independently recomputed in this pass.

## Prioritised blindspots and proposed remedies

### 1. Detection and localisation are different tasks — high priority

The headline grid uses positive leak magnitudes and selects a candidate. Producing a location when a leak is assumed does not show that the system distinguishes a leak from normal variability. Historical classifiers elsewhere in the repository do not automatically transfer to this current estimator.

**Before submission:** use “localisation conditional on a leak” in objectives, abstract and conclusions unless a current-pipeline null experiment is added. If detection remains a central claim, freeze a small calibration/test null-versus-leak diagnostic and report false-alarm and missed-detection rates. Do not choose the threshold after seeing test results. A small sample is a demonstration, not a precise operational false-alarm guarantee.

### 2. Known demand states hide the central practical ambiguity — high priority

The solver sees `base_demands + leak_vector`. Under this fixed-withdrawal model, an unknown positive consumption change at a node has the same hydraulic effect as an equal leak there. Main density trials give the inversion the matching state-specific demand conditions. Evaluating forty known states does not establish robustness to estimating the wrong demand state.

**Before submission:** make this structural ambiguity explicit. Keep earlier mismatch evidence separate. The highest-value optional new diagnostic is to generate truth with perturbed demands while holding the inversion's nominal demand model fixed, including no-leak cases. Predeclare the perturbation and report it as synthetic stress unless field evidence justifies its distribution. Source: [solver, line 113](../../forward-model-refined/core/solver.py#L113), [density runner](../../scripts/representation_study/candidate_density/stage2.py).

### 3. Exact reduction does not preserve every possible leak location — high priority

Only 44 Parent nodes receive consumption demand; 726/770 have zero assigned experimental demand. The nine original truth nodes and sensors are protected. Removing zero-demand nodes is mathematically justified for those roles. Adding a leak at an eliminated node changes the conditions under which it was removed. P=178 means every non-source node of Exact, not all 769 non-source Parent junctions or arbitrary pipe interiors.

**Before submission:** qualify every “no localisation cost” statement with the demand and retained-location conditions. Include the already completed removed-node follow-up instead of claiming it is absent. Its special exactness check covers one qualifying removed node, PN0646, with nine unique state×magnitude cases; “18 rows” counts both estimator records, not eighteen independent hydraulic cases. [Parent roles](../../data/network_design/titahi_bay_gloaming_hill/parent_experiment/README.md), [follow-up](../candidate_density/candidate_density_followup_20260923/README.md).

### 4. The original nine sites are a favourable, selected population — high priority

Four of nine truths are sensor nodes: PN0019, PN0048, PN0466 and PN0520. Two are particularly easy, but being a sensor node is not universally sufficient for good performance. The newly sampled retained-site result is much weaker. These are not minor footnotes to the nine-site headline.

**Before submission:** display original and new-site results together, show per-location or sensor/non-sensor breakdowns, and retain the declared C1 verdict **inconclusive**. The nonlinear interval narrowly excluding zero does not satisfy the predeclared requirement that its upper bound be below −5 percentage points. [C1 authority](../candidate_density/candidate_density_followup_20260923/04_tables/c1_truth_diversity_claim.json).

### 5. Candidate-density deterioration is partly guaranteed by the design — high priority

The pools are nested and always contain truth. With fixed scores, adding competitors cannot improve whether truth is the unique winner; ties require separate treatment. The stored monotonicity audit explicitly recognises this. The informative findings are the magnitude of the loss, the competing locations and their hydraulic similarity, and the implications for realistic candidate policies—not simply the direction of H1.

**Before submission:** explain the nesting argument and retain the >5-point effect-size question. Label truth-centred nearest-neighbour pools as oracle diagnostics: their very high within-500 m performance does not demonstrate a deployable search-area finder. [Monotonicity audit](../candidate_density/candidate_density_20260921/08_posthoc_blindspot/a2_monotonicity.json), [truth-centred construction](../../scripts/representation_study/candidate_density/wrapup_density.py).

### 6. The retained linear matrix is materially step-dependent — high priority

The sensitivity-validation authority states that changing the forward difference from `1e-5 m3/s` to `1e-4` or `1e-6` changes the matrix by 56% or 6.3% relative to the retained reference. That is not a derivative-convergence certificate. The retained step is also larger than the new 0.1% leak magnitudes for the selected low/median/high states.

**Before submission:** call it a finite-difference sensitivity/secant approximation. The linear–nonlinear difference can include finite-step truncation as well as response nonlinearity. If attributing the gain specifically to nonlinear physics is essential, run a small step-size ladder with tighter hydraulic solves and inspect column convergence, rankings and magnitude estimates. Preserve the original matrix and report the new result separately. [Sensitivity authority](../../data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/README.md).

### 7. Numerical gates need units and experiment-specific definitions — high priority

The core solver's reported residual takes the maximum of continuity in m³/s and energy error in metres. A generic `converged=True` is not a uniform scientific acceptance contract. Later work applies stricter profiles, normalised continuity checks and independent winning-fit verification. Do not transfer the guarantees of one wrapper to every historical runner.

Separately, **704/1,296 headline rows per estimator** carry `below_numerical_resolution=True`. Its definition is signal divided by the largest observed warm/cold sensor-head discrepancy, with a required margin of 1,000. It does **not** mean that 54.3% of results have been proved numerically invalid. The name is stronger than what the diagnostic establishes.

The new SNR G-head check passes 54/54 production-versus-tight signal comparisons at the smallest magnitude; its maximum ratio to the allowed difference is `2.972e-7`. This supports that tested convergence comparison, not an absolute error bound or every candidate fit. Larger-magnitude coverage is an approved assumption in that protocol.

**Before submission:** one table should identify solver profile, residual units, acceptance test, truth/winner verification, and failure disposition for each headline study. Explain the precision flag and G-head separately. [Core solver](../../forward-model-refined/core/solver.py), [precision implementation](../../scripts/representation_study/precision.py), [G-head verdict](../candidate_density/snr_detectability_20260926_v2/01_g_head/verdict.json).

### 8. Physical scale and pressure interpretation need a clear boundary — high priority

The model uses a source-referenced local sign convention. The external validation correctly negates raw local heads/flows for comparison. State `H − H_source = −h_local`; pressure head additionally needs elevation. Choosing a zero datum alone does not explain the sign reversal.

The inspected density headline leak range is approximately 0.0129–0.290 L/s across the selected states. Do not mix it with the historical 1–50 L/s range already flagged as inappropriate for the small-demand canonical model. The 0.1 mm head perturbation is approximately 1 Pa; it has not been established as a realistic utility sensor error budget.

**Before submission:** give total demand, leak fraction and L/s, head-signal range, noise in mm/m, source/elevation assumptions and sensor count in one table. Distinguish synthetic perturbation from accuracy, resolution, drift and model error. Do not call matched EPANET verification independent field validation. [EPANET report](../../docs/reports/EPANET_MATCHED_EQUATION_VALIDATION_REPORT.md).

### 9. Trial volume is not independent experimental breadth — high priority

The primary 1,296 trials per estimator reuse nine truth sites and three selected states. Noise repeats and magnitudes do not create new networks or independent truth-site populations. The hierarchical bootstrap is better than an IID row bootstrap, but three state clusters cannot establish broad state generalisation. The 40-state extension is linear-only. Pool-chain 5th–95th percentile bands are not confidence intervals.

**Before submission:** name the resampling units beside intervals, show conditional scope, and avoid interpreting repeated conditions as independent sample size. Do not turn pointwise SNR intervals or the first bin crossing 50%/90% into a universal detection threshold. [Primary claim](../candidate_density/candidate_density_20260921/06_tables/primary_claim.json), [SNR design](../../docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md).

### 10. Magnitude deserves equal standing with location — medium/high priority

Magnitude is an explicit original objective. The restricted nine-site comparison shows markedly better nonlinear magnitude recovery, but wrong-location fits, near-zero estimates and tails matter. A pooled median can hide both difficult sites and occasional enormous relative error, especially for small truth magnitudes.

**Before submission:** report absolute error in L/s and relative error, both unconditional and conditional on correct localisation, with a tail quantile and fit-failure count. Use stored rows; no hydraulic rerun is required. Keep candidate-pool labels on every magnitude result. [Trial records](../candidate_density/candidate_density_20260921/04_inference_pool178/case_results.csv).

### 11. Set coverage is valuable, but is not a probability or field cost — medium priority

Larger sets improve coverage by construction. The useful question is coverage at an acceptable burden, and the repository already contains burden-matched summaries. Current burden sums the lengths of Parent pipes incident to selected nodes. It is not crew travel distance, search time, excavation cost, or a guaranteed connected inspection zone. Tie-endpoint scenarios are not necessarily extrema over every permissible tie ordering.

**Before submission:** show one coverage–burden curve, define the proxy, retain tie uncertainty and explain the operating choice. Resolve or omit the ambiguous k=4/k=10 headline; do not silently select a favourable point. Do not call an empirical shortlist a calibrated 95% credible region. [Burden definition](../../scripts/representation_study/candidate_density/derive.py), [existing burden-matched results](../candidate_density/candidate_density_20260921/08_posthoc_blindspot/a6_burden_matched_coverage.csv).

### 12. Sensor-count and removed-node interpretations exceed some comparisons — medium priority

The 12-sensor case is one designed placement; the 9/6/3 cases each use five sampled subsets. Their uncertainty is conditional on those subsets. A small 6-versus-9 reversal is not a sensor-count law or proof that extra sensors hurt. This is also not optimal experimental design.

The follow-up README's “removed-node leaks are no harder” and “the limit is noise, not the reduction” are stronger than its comparison of different sampled locations. D/S representative-hit metrics credit boundary sets, whereas retained-node exact hits credit one node.

**Before submission:** describe comparable observed distance performance in the sampled strata, without asserting equivalence or causal isolation. Show subset spread separately for sensor count. [Follow-up README](../candidate_density/candidate_density_followup_20260923/README.md), [sensor summary](../candidate_density/sensor_count_20260926/summary.csv).

### 13. The evidence registry needs reconciliation — high priority, no expensive rerun

- The current guide calls C3 post-hoc; its hashed addendum says it was specified before its inference and labels it confirmatory. A defensible neutral account is “a prospectively specified follow-up motivated by the original results,” pending provenance reconciliation. Preserve the hashed declaration. [Guide](../../docs/PROJECT_GUIDE.md), [Addendum 1](../../docs/CANDIDATE_DENSITY_FOLLOWUP_ADDENDUM_01.md).
- The weekly record's claim that `3.47e-18 m` is four orders below one rounding unit is not supported by the recorded head scale. Remove that comparison; retain absolute discrepancy and the actual gate. [Weekly record](../../docs/E1_E5_WEEKLY_RECORD.md), [numerical authority](../../data/network_design/titahi_bay_gloaming_hill/exact_reduced/hydraulic_exactness_validation.json).
- The weekly record calls 0.1 mm noise “realistic” without an instrument justification. Use “chosen synthetic head noise.”
- `CORRECTIONS.md` contains a shortened, nonexistent point-validation `analysis/RESULTS.md` path; the actual path includes `titahi_bay_gloaming_hill_n45_sensors12/`.
- S2 scope contains conflicting historical E5 statuses without a clean current September-21 resolution. Historical protocol precision language also needs an external interpretation note, not silent alteration.
- The phase-6 delta remains unverifiable; exclude it from conclusions. Resolve the k=4/k=10 presentation decision or show the curve without a unique recommended point.

### 14. Reproducibility is not yet submission-ready — high priority

The retained full-suite result is 809 passed/10 failed: three relocation-path failures and seven inherited environment/evidence/source-hash failures. Source-path fixes await verification. Inherited failures still affect an examiner's reproduction experience.

The latest representation environment is distinct from both benchmark and external-validation locks. Recorded Phase-0 environment changes altered 179/864 parameter selections despite passing tests, so installing “similar” dependencies is insufficient for exact reproduction.

This pass ran `python -m ruff check . --output-format json --no-cache`: **624 findings across 80 files**, principally line length/import layout plus redefinition/unused-code findings. This is a code-health result, not evidence that 624 scientific conclusions are wrong. `git diff --check` returned success with line-ending warnings. Full pytest was not rerun during the active SNR computation; no clean-suite claim is made.

**Before submission:** document an installable representation environment, verify a small fresh reproduction, test relocated paths, then run the declared suite after the active workload. Separate current-code tests from historical-source reproduction, and give precise instructions for evidence/environment-dependent checks. Do not alter frozen hashes or expectations just to turn tests green. Prioritise meaningful failures over mass formatting. [Reproduction guide](../../docs/REPRODUCTION.md).

### 15. The SNR study is useful but not yet a finished result

At review time `04_full/` contained the trial journal and initial recording QA, without a final completion/accounting package. G-head success is an earlier gate snapshot, not full-grid completion. Do not use partial-grid accuracy as a headline.

**Before submission:** let the already authorised run finish, verify declared keys, reused anchors, failed/unrun cells, candidate coverage, tie metadata and final summaries. The declared grid is 4,752 trials per estimator, 9,504 estimator rows and 1,691,712 candidate records. If incomplete by the writing freeze, omit the new conclusion and state the experiment is unfinished. Do not keep extending the grid to obtain a preferred curve.

## Two-week close-out plan

| Days | Work | Stop condition / deliverable |
| --- | --- | --- |
| 1–2 | Freeze the report questions and create one claim/figure register; reconcile withdrawals, pools, denominators, C3 status, units and current paths. | Every intended headline has an authoritative table, status and limitation. No unresolved phase-6 number enters the report. |
| 1–3, overlapping | Finish the already-running SNR grid and verify accounting, or set a firm cutoff. | Final accepted package, or explicit omission; no claims from an incomplete grid. |
| 3–4 | Produce final tables/figures from stored rows: full-pool and new-site accuracy, magnitude including tails, per-site spread, coverage–burden. | Values/captions agree; no new solver work needed. |
| 4–6, only if needed | One bounded null/demand-mismatch sentinel. Add a small epsilon ladder only if nonlinear-versus-linear attribution depends on it. | Freeze design first; strict compute budget; report all attempted cases, failures, and exploratory status. If skipped, narrow the relevant claim. |
| 5–9 | Write methods/results/discussion around research questions; build a critical, source-checked literature synthesis. | Complete first draft, not a collection of workstream summaries. |
| 9–11 | Verify environment, repaired paths and a fresh small reproduction; run supported tests after active jobs. | Reproduction receipt distinguishing passes, actual failures, unavailable evidence and historical source requirements. |
| 11–14 | Supervisor review, claim audit, final PDF placement/legibility, citation and equation checks, compendium index. | No new scientific scope; final revision buffer protected. |

Do **not** rerun the complete Parent experiment, all frozen Phase 0–4 results, the full nonlinear state grid or every solver family merely for reassurance. Existing numerical failures and inconclusive findings are reportable. Change an experiment only for a demonstrated error or a specific missing claim, in a new versioned package with the old evidence preserved.

## Report structure aligned to the rubric

Suggested title: **Physics-based leak localisation under sparse sensing: hydraulic reduction, inverse estimation and limits of identifiability**.

Suggested central question: **Under controlled steady-state assumptions, how accurately can sparse head measurements recover a single leak's location and magnitude, and how do hydraulic representation, candidate ambiguity and measurement uncertainty affect that recovery?**

| Part | What it must accomplish | Main rubric contribution |
| --- | --- | --- |
| Abstract | Problem, controlled method, two or three scoped results, principal limitation, contribution. Write last. | E; F |
| 1. Introduction and objectives | Utility motivation; exact distinction between detection and conditional localisation; original objectives and final attainable scope. | A 10%; B 10% |
| 2. Related work and gap | Critically compare hydraulic inverse methods, regularisation/identifiability, model reduction, sensor design and uncertainty. Explain which assumptions the project tests. | A; B; C |
| 3. Mathematical formulation and experimental design | Graph/units/signs; hydraulic equations; boundary assumptions; leak model; finite differences; estimator objectives and bounds; reduction laws; data provenance; truth/inversion pairing; metrics/ties; uncertainty and numerical gates. | C 20%; D |
| 4. Results organised by question | Forward and numerical validity; exact/approximate representation effects and runtime; candidate-pool/noise/site effects on location AND magnitude; set coverage/burden; bounded sensor/SNR extensions. | D 30% |
| 5. Discussion | Explain mechanisms and competing explanations; compare with literature; distinguish demonstrated contributions from known theory; confront demand confounding, truth selection and field gaps; practical implications. | E 25%; D |
| 6. Conclusions and recommendations | Answer each research question directly. State achieved outcomes, limitations and ranked next steps; no new results. | E |
| Appendices and compendium | Full protocol/claim map, environment and reproduction guide, supplementary figures, legacy solver work, numerical diagnostics and withdrawal register. | F 5%; reproducibility support for C/D |

Do not organise the main report as “Phase 0, Phase 1, … E1, E2, E3.” Those are provenance labels. Readers need questions, methods, evidence and interpretation. Main text can focus on one canonical controlled network, two central estimators, and a small number of carefully matched contrasts; other studies support or qualify those claims.

The rubric puts **75% on design, execution/evaluation, and interpretation**. More algorithms or figures are not automatically better. Explain why the chosen study design answers the question, why each comparison is fair, and what the evidence does not establish.

The mid-year revision deliberately omitted literature/references for its own task. Do not transfer that formatting constraint to the final report: this rubric explicitly rewards literature knowledge and critical connections.

### Recommended main figures

1. Parent/Exact/Map overview with real, imputed and experimental attributes identified.
2. Verification summary separating hydraulic agreement, solver completion and inverse numerical validity.
3. Exact-reduction preservation versus computational cost, with the timing workload named.
4. P9/P178 accuracy by noise with original/new truth sites visibly distinguished.
5. Location and magnitude recovery together, including an error-tail view.
6. Coverage–burden curve with a declared burden proxy and tie treatment.
7. Finished SNR figure or sensor-subset figure, only if it adds a distinct argument.

Check these at their final printed size. Every quantitative caption needs truth/inversion models, pool, sensors, states/sites, magnitudes/noise, denominator, interval type and evidence status where material. This review did not visually certify every proposed report figure.

### Literature work still needed

Repository histories are not a substitute for a literature review. Build a small comparison matrix of primary studies: leak law, known/unknown demand, sensor types, candidate space, inverse method, uncertainty, validation type and transfer limits. Connect those differences to your own design choices.

Primary starting sources verified during this pass:

- [Pudar and Liggett, *Leaks in Pipe Networks* (1992)](https://doi.org/10.1061/%28ASCE%290733-9429%281992%29118%3A7%281031%29): prior inverse pressure/flow formulation and sensitivity to measurement placement/quality and friction assumptions. The general inverse-modelling idea is not new.
- [US EPA, EPANET 2.2 User Manual](https://nepis.epa.gov/Exe/ZyPURL.cgi?Dockey=P10113EM.TXT): distinguish the implemented demand-driven model from pressure-dependent demand and emitter/leak formulations. Use it to justify scope, not to claim those omitted capabilities were implemented.

These two sources are starting points, not a completed state-of-the-art review. Archived prose containing unresolved citation tokens should not be pasted into the final report as verified references.

## Appropriate future work

Keep these as specific next steps rather than two-week obligations:

- Field pressure/flow and confirmed-leak validation, calibrated sensor uncertainty and operational boundaries.
- Pressure-dependent leakage/demand, realistic elevations/reservoir levels, multiple sources and controls.
- Broader leak support: removed junctions, pipe interiors and more diverse networks.
- Joint estimation of uncertain demand, roughness or drift, with additional information needed to address confounding.
- Joint multi-snapshot and multi-leak inversion with independent calibration/test evidence.
- Sensor placement evaluated across multiple layouts and networks under a fixed budget.
- Operational inspection costs and independently validated uncertainty/abstention rules.

Each should name the present limitation it addresses. Acknowledging these does not erase the completed forward/inverse and reduction contributions.

## Review coverage and verification receipt

| Area | Assessment |
| --- | --- |
| Source authority | Current guide, corrections, principal declarations, result indices and raw selected tables traced; C3 status and several active pointers still conflict. |
| Calculations | Consequential density, follow-up and state-diversity counts independently recomputed; other historical numerical claims inspected from retained authorities, not independently rerun. |
| Methodology | Hydraulic core, main one-sparse/linear path, precision gates, reduction assumptions, known-state design, bootstrap units and subset aggregation reviewed. |
| Conclusions | Strong support for conditional reduction fidelity and observed ambiguity; practical detection, universal accuracy, causal off-network equivalence and optimal sensor claims need narrowing. |
| Documentation | All of RESEARCH_LOG read by the results reviewer; core/current guides and principal protocols/readouts reviewed; large COMPLETE_DOCUMENTATION and archives reviewed selectively, not exhaustively. |
| Visuals | All three rubric pages extracted; page 2 visually checked. Every repository/report figure was not visually reviewed. |
| Software checks | Ruff: 624 findings in 80 files. `git diff --check`: successful, line-ending warnings. No fresh full pytest or hydraulic rerun. |
| Data preservation | Existing dirty tree and all retained scientific artifacts preserved; new review note only. |

No numerical correction or scientific rerun has been applied by this review. The proposed changes are recommendations for the final close-out. The project is scientifically worthwhile; the principal remaining task is to make the final report's claims as disciplined as its strongest validation work.
