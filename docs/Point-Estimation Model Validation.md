# Point-Estimation Model Validation  
## Linear vs Nonlinear Leak Localisation, Numerical Correctness, Identifiability, Noise, and Error Decomposition

---

# 0. Document status

**Research status:** Complete  
**Workstream:** `point_estimation_model_validation_v1`  
**Network:** Titahi Bay / Gloaming Hill reduced research network  
**Leak candidates:** 44  
**Pressure sensors:** 12  
**Study leak magnitudes:** 5%, 10%, and 20% of total consumer demand  
**Pressure-noise standard deviation:** \( \sigma = 10^{-4}\,\mathrm{m} \)  
**Primary purpose:** Validate the point-estimation methodology and separate the effects of:

1. numerical implementation,
2. structural sensor-network ambiguity,
3. estimator-objective geometry,
4. hydraulic linearisation,
5. measurement noise,
6. and full nonlinear inversion.

This document records the complete investigation from the initial implementation audit through the final eight-cell experiment.

> **Enrichment pass (code-agent, 2026-08-29):** every section below is unchanged from the original document. Blocks marked `▸ Implementation` were added afterward, verified directly against the repository at the commit this workstream produced, and cite exact file paths, function names, constants, and output tables rather than paraphrasing them. One substantive correction was found and is flagged in place rather than silently folded in, per the integrity rule this document states in §141: the historical-compatibility section (§113–116) understates how much the validated Jacobian moves the `N2` (nonlinear-clean) arm for NNLS/BVLS specifically. New appendix sections (§143 onward, before the closing line) implement the full code-agent enrichment checklist from §140, items A–N.

---

# 1. Research motivation

The project investigates the localisation of a single leak in a water distribution network using a small number of pressure sensors.

The broader project question is:

> **How reliably can a physics-based hydraulic model localise leaks using sparse and noisy pressure measurements?**

A set of point estimators had already been implemented:

- Nearest Signature,
- Oracle matched filter,
- NNLS/BVLS,
- Ridge,
- LASSO.

However, comparing these methods only by final localisation accuracy was insufficient.

A poor localisation result could have several fundamentally different causes:

- the numerical solver could be defective,
- the estimator might solve the wrong mathematical problem,
- the sensor layout might not contain enough information,
- the linear hydraulic approximation might be inaccurate,
- the measurements might be dominated by noise,
- the model parameters might be mismatched,
- or several of these effects might interact.

The objective of this investigation was therefore not simply:

> “Which estimator has the highest accuracy?”

Instead, the investigation asked:

> **Why does each estimator succeed or fail, and which part of the overall modelling chain is responsible?**

The workstream was designed so that these mechanisms could be isolated rather than conflated.

---

# 2. Conceptual structure of the inverse problem

The research contains two distinct modelling directions.

## 2.1 Forward problem

The forward problem asks:

> If a leak of known location and magnitude exists, what pressure changes should the sensors observe?

Conceptually,

\[
\text{leak}
\longrightarrow
\text{hydraulic model}
\longrightarrow
\text{sensor pressures}.
\]

---

## 2.2 Inverse problem

The inverse problem asks the opposite question:

> Given observed pressure changes, which leak location and magnitude best explain them?

Conceptually,

\[
\text{sensor pressures}
\longrightarrow
\text{inverse estimator}
\longrightarrow
\text{candidate leak location}.
\]

The difficult part is that the network has only 12 pressure sensors but 44 possible leak candidates.

Therefore, the observations are sparse relative to the candidate space.

---

# 3. Nonlinear hydraulic forward model

The nonlinear model represents the complete steady-state hydraulic physics used by the research network.

For a leak of magnitude \(q\) at candidate node \(j\),

\[
\mathbf{x}
=
q\mathbf{e}_j,
\]

where:

- \(q\) is leak discharge,
- \(\mathbf{e}_j\) is the unit vector corresponding to leak node \(j\).

The nonlinear pressure response is written conceptually as

\[
\mathbf{y}
=
f_{\mathrm{NL}}(q\mathbf{e}_j).
\]

Here,

\[
f_{\mathrm{NL}}(\cdot)
\]

represents the complete hydraulic simulation followed by extraction of pressure changes at the sensor nodes.

---

# 4. Hydraulic equations

The nonlinear solver represents the network using standard steady-state hydraulic relationships.

## 4.1 Conservation of mass

At an internal network node \(i\),

\[
\sum_{k\in\mathcal{N}(i)} Q_{ki}
-
\sum_{k\in\mathcal{N}(i)} Q_{ik}
-
d_i
-
\ell_i
=
0,
\]

where:

- \(Q\) represents pipe flow,
- \(d_i\) represents normal consumer demand,
- \(\ell_i\) represents additional leak outflow.

For a single leak at node \(j\),

\[
\ell_i
=
\begin{cases}
q, & i=j,\\
0, & i\neq j.
\end{cases}
\]

---

## 4.2 Hazen-Williams head loss

The implementation uses a Hazen-Williams form represented in the code as

\[
h_f
=
r|Q|^{1.852}\operatorname{sign}(Q),
\]

where:

- \(h_f\) is pipe head loss,
- \(Q\) is pipe flow,
- \(r\) contains pipe-specific hydraulic resistance information.

This provides the nonlinear relationship between hydraulic head differences and pipe flow.

---

## 4.3 Nonlinear root solve

The hydraulic state is solved using a nonlinear root-finding procedure based on SciPy's `hybr` method.

The solver returns:

- nodal hydraulic heads,
- pipe flows,
- continuity residuals,
- solver status information.

Node 0 acts as the fixed reference/source node in the current model.

---

# 5. Definition of the observed leak signature

The study consistently defines the leak-induced pressure response as

\[
\mathbf{y}
=
\mathbf{h}_{\mathrm{leak}}
-
\mathbf{h}_{\mathrm{baseline}}.
\]

The two hydraulic solves use the same network state and parameters.

Therefore:

\[
\mathbf{h}_{\mathrm{baseline}}
=
h(\mathbf{d},0),
\]

and

\[
\mathbf{h}_{\mathrm{leak}}
=
h(\mathbf{d},q\mathbf{e}_j).
\]

The sensor observation is therefore

\[
\mathbf{y}
=
\left[
h(\mathbf{d},q\mathbf{e}_j)
-
h(\mathbf{d},0)
\right]_{\mathrm{sensors}}.
\]

This convention prevents baseline/datum drift between the two simulations.

---

# 6. Linear sensitivity model

The linear model is not an independent physical model.

It is a local approximation of the nonlinear hydraulic model.

The general linear approximation is

\[
\mathbf{y}
\approx
A\mathbf{x},
\]

where

\[
A\in\mathbb{R}^{12\times44}.
\]

The 12 rows correspond to pressure sensors.

The 44 columns correspond to possible leak locations.

> **▸ Implementation.** Forward solver: `forward-model-refined/core/solver.py`, class `HydraulicSolver`. `solve(demands, leaks, initial_heads)` root-finds with `scipy.optimize.root(method="hybr", tol=self.root_tolerance)`; the production default is `root_tolerance=1e-9` (constructor default, unchanged — see §16). Convergence is reported as `converged = bool(result.success and residual < self.tolerance)` — the exact mixed criterion whose two halves are separately shown inadequate in §85–87 and Appendix I. Hazen-Williams resistance: `HeadLossModel.compute_resistance_coefficient(roughness, diameter, length)`, feeding `h_f = r|Q|^{1.852}·sign(Q)` as stated. Node 0 is `source_index=0` by default — both the fixed-head reference and the compensating supply node.
>
> Sensitivity construction: `forward-model-refined/core/sensitivity.py`, class `SensitivityAnalyzer(solver, epsilon=1e-5, method="forward")`, method `compute_A`. The workstream's own construction path — used everywhere the validated `1e-14` tolerance matters — is a parallel implementation: `scripts/research_pipeline/model_validation.py::build_jacobian(probe, epsilon, scheme)`, which warm-starts every column from the shared zero-leak baseline via `HydraulicProbe.full_heads`. `HydraulicProbe` is a `@dataclass` in the same module holding `solver`, `demands`, `sensor_nodes`, and a cached `baseline_heads`.

---

# 7. Meaning of a sensitivity column

Column \(j\),

\[
\mathbf{a}_j,
\]

describes approximately how the 12 pressure sensors respond to a small leak at candidate \(j\).

For a single leak,

\[
\mathbf{x}
=
q\mathbf{e}_j,
\]

so

\[
\mathbf{y}
\approx
q\mathbf{a}_j.
\]

This is the fundamental approximation used by the linear point estimators.

---

# 8. Finite-difference construction of the sensitivity matrix

The sensitivity matrix is calculated using forward finite differences.

For candidate \(j\),

\[
\mathbf{a}_j
=
\frac{
f_{\mathrm{NL}}(\epsilon\mathbf{e}_j)
-
f_{\mathrm{NL}}(0)
}{
\epsilon
}.
\]

The production perturbation is

\[
\boxed{\epsilon=10^{-5}\,\mathrm{m^3/s}}.
\]

For the base network this is approximately 1.43% of total consumer demand.

Thus the sensitivity model is better interpreted as a small finite secant approximation rather than an infinitesimal symbolic derivative.

> **▸ Implementation.** `PRODUCTION_EPSILON = 1e-5` and `PRODUCTION_SCHEME = "forward"` are module constants in `scripts/research_pipeline/estimator_validation.py`. A `central`-difference branch exists in both `SensitivityAnalyzer.compute_A` and `model_validation.build_jacobian` (`scheme="central"`, `O(ε²)` truncation) but is not the default; it was retained solely as the Phase 2A sensitivity-validation arm (§12) and never used for a generation or inversion path.

---

# 9. Phase 1 — implementation audit

The investigation first audited the repository rather than assuming the existing documentation was correct.

The following were verified directly from code and numerical experiments.

## 9.1 Forward model

The nonlinear observations are produced by the full hydraulic solver.

---

## 9.2 Sensitivity model

The sensitivity matrix is constructed from the same nonlinear solver using forward finite differences.

---

## 9.3 Candidate problem size

The point-estimation problem uses

\[
A\in\mathbb{R}^{12\times44}.
\]

This is strongly underdetermined in coefficient space.

---

## 9.4 Noise model

The experiment uses isotropic Gaussian pressure noise:

\[
\boldsymbol{\eta}
\sim
\mathcal{N}(0,\sigma^2I),
\]

with

\[
\boxed{\sigma=10^{-4}\,\mathrm{m}}.
\]

The noisy observation is

\[
\mathbf{y}_{\mathrm{obs}}
=
\mathbf{y}_{\mathrm{true}}
+
\boldsymbol{\eta}.
\]

Thirty noise replicates are eventually used in the full experiment.

---

# 10. Parameter mismatch deliberately excluded

The broader repository contains machinery for creating differences between nominal and true:

- demand,
- roughness,
- pipe diameter,
- and other hydraulic parameters.

This core validation study deliberately excludes those effects.

For the eight-cell matrix,

\[
\theta_{\mathrm{truth}}
=
\theta_{\mathrm{inverse}}.
\]

Thus the central experiment isolates:

- noise,
- linearisation,
- estimator behaviour,
- nonlinear inversion.

Parameter mismatch is not allowed to contaminate these comparisons.

---

# 11. Phase 2A — sensitivity validation

A major concern was initially raised:

> Could finite-difference truncation be artificially making physically indistinguishable candidates appear different?

This hypothesis was explicitly tested.

---

# 12. Forward versus central differencing

Both:

- forward finite differences,
- central finite differences,

were evaluated over approximately

\[
\epsilon
\in
[10^{-9},10^{-2}].
\]

For the structural-equivalent pairs,

\[
1-\cos(\mathbf{a}_i,\mathbf{a}_j)
\]

remained between approximately

\[
0
\]

and

\[
2.2\times10^{-16}.
\]

This is essentially machine precision.

Therefore:

\[
\boxed{
\text{finite-difference truncation was not creating angular separability}
}
\]

between structurally equivalent candidates.

The original hypothesis was refuted.

---

# 13. The actual blocking defect — hydraulic solver tolerance

The important defect instead came from the hydraulic root-finder tolerance used while constructing \(A\).

The previous construction used approximately

\[
\texttt{root\_tolerance}=10^{-9}.
\]

At that tolerance, structurally equivalent columns differed numerically by approximately

\[
2.5\times10^{-8}
\]

relative.

Although tiny, this difference is enough for a self-consistent exact linear experiment to exploit.

---

# 14. Why numerical dust caused impossible accuracy

Consider structurally equivalent candidates \(i\) and \(j\).

Physically,

\[
\mathbf{a}_i
=
\mathbf{a}_j.
\]

If the observation is generated as

\[
\mathbf{y}
=
q\mathbf{a}_i,
\]

then no exact linear estimator should be able to distinguish \(i\) from \(j\).

However, if numerical solver error creates

\[
\mathbf{a}_i
\neq
\mathbf{a}_j
\]

at the level of \(10^{-8}\), and the same contaminated matrix is used both to generate and invert the observation, then the estimator can identify these numerical fingerprints.

The result can exceed the physical sensor-network accuracy ceiling.

This happened in practice.

At the loose Jacobian tolerance, BVLS achieved approximately

\[
0.9545
\]

raw exact accuracy in the clean self-consistent linear problem.

That exceeded the structural ceiling of approximately

\[
0.8409.
\]

A result above a hard information ceiling is direct evidence of numerical contamination.

---

# 15. Hydraulic tolerance convergence study

The Jacobian was rebuilt across progressively tighter root-finder tolerances.

Representative results were:

| Root tolerance | Structural-column gap | LL0 raw BVLS accuracy |
|---:|---:|---:|
| \(10^{-6}\) | \(6.4\times10^{-6}\) | 0.9545 |
| \(10^{-8}\) | \(2.7\times10^{-8}\) | 0.9545 |
| \(10^{-9}\) | \(2.5\times10^{-8}\) | 0.9545 |
| \(10^{-10}\) | \(3.8\times10^{-10}\) | 0.7045 |
| \(10^{-12}\) | \(3.0\times10^{-11}\) | 0.4318 |
| \(10^{-13}\) | \(8.8\times10^{-13}\) | 0.3182 |
| \(10^{-14}\) | \(1.3\times10^{-13}\) | 0.2727 |
| \(10^{-15}\) | \(6.1\times10^{-15}\) | 0.2727 |

The estimator accuracy tracked the false column gap over many orders of magnitude.

The behaviour stabilised around

\[
10^{-14}.
\]

---

# 16. Validated Jacobian construction

The final validated sensitivity configuration became

\[
\boxed{
\begin{aligned}
\text{difference scheme} &= \text{forward},\\
\epsilon &= 10^{-5},\\
\texttt{root\_tolerance} &= 10^{-14}.
\end{aligned}
}
\]

The global production hydraulic solver default was not changed.

This stricter configuration is an experiment-level validation setting.

> **▸ Implementation.** `VALIDATED_ROOT_TOLERANCE = 1e-14` and `LEGACY_ROOT_TOLERANCE = 1e-9` are named constants in `scripts/research_pipeline/estimator_validation.py`, carried into the eight-cell runner as `MatrixConfig.jacobian_root_tolerance` (`scripts/research_pipeline/experiment_matrix.py`). `HydraulicSolver.root_tolerance` itself keeps its constructor default of `1e-9` — every call site in this workstream passes `root_tolerance=1e-14` explicitly rather than the class definition changing; a state built without that explicit argument would silently revert to the legacy value. Every state's Jacobian is re-verified after construction: `experiment_matrix.jacobian_diagnostics` recomputes all 45 finite-difference columns through the same probe and compares them to `A` bitwise (`jacobian_recomputation_max_abs_difference`), and separately reports `structural_twin_gap` — the largest relative gap between columns that structural equivalence (§17) says must be identical. At full Phase 6 scale, 24 of 25 states have a structural-twin gap between `6.4×10⁻¹⁴` and `3.3×10⁻¹³`; the one exception is discussed exactly, with its manifest-exact figures, in the `locked_test_01` enrichment at §120.

---

# 17. Structural identifiability analysis

A second major part of Phase 1 was to determine which leak locations are fundamentally distinguishable.

Six structural equivalence classes were identified:

\[
\boxed{
\{1,5\},
\{3,8\},
\{7,9\},
\{12,16\},
\{19,22,27\},
\{43,44\}
}
\]

These contain

\[
13
\]

of the

\[
44
\]

candidate nodes.

> **▸ Implementation.** `scripts/research_pipeline/model_validation.py::structural_equivalence_classes(graph, sensor_nodes, source_node=0)`. The exact criterion: `anchor_nodes` is `{source_node} ∪ sensor_nodes` (13 nodes total: node 0 plus the 12 sensors). The function iterates `networkx.articulation_points(graph)`; for each cut vertex it removes that vertex and looks at every connected component of what remains via `networkx.connected_components`. A component that contains **no** anchor is folded — every node in it is remapped to `representative[node] = cut_vertex` — and the fold is applied transitively (a pendant hanging off a pendant collapses onto the anchor-bearing core through a `while` loop that walks `representative` to its fixed point). This is exactly the plain-English statement in §18: a leak anywhere in a sensor-free pendant component must route its entire outflow through the single attachment vertex to reach any sensor or the source, so the flow field *outside* the component — the only part any sensor can see — is identical regardless of exactly where inside the component the leak sits. `classes_from_representatives(representative, members)` then groups the 44 candidates by shared representative into the six classes quoted in §17, and `structural_ceiling(classes) = 37/44` is computed directly from the class sizes rather than hard-coded. Full derivation, with the attachment vertex and pendant-component membership named per class, is in Appendix F (§148).

---

# 18. Meaning of structural equivalence

Two candidates are structurally equivalent if the existing sensor configuration cannot distinguish them through the available hydraulic observations.

For candidates \(i\) and \(j\),

\[
f_{\mathrm{NL}}(q\mathbf{e}_i)
\approx
f_{\mathrm{NL}}(q\mathbf{e}_j)
\]

at the sensor nodes for the relevant leak magnitudes.

The difference is at the numerical reproducibility floor rather than at a physically meaningful scale.

This means no estimator can uniquely resolve these candidates using the current measurements alone.

This is an information limitation, not an optimisation failure.

---

# 19. Independent evidence for structural equivalence

The structural classes were established independently using two different approaches.

## 19.1 Graph topology

Sensor-free pendant components attached through articulation structures were identified.

Leaks located inside such a component produce identical externally observed flow consequences at the sensors.

---

## 19.2 Nonlinear hydraulic cross-fitting

Candidate \(i\)'s nonlinear observation was fitted using candidate \(j\):

\[
\min_q
\frac{
\|
\mathbf{y}_i
-
f_{\mathrm{NL}}(q\mathbf{e}_j)
\|
}{
\|\mathbf{y}_i\|
}.
\]

For structurally equivalent pairs, residuals were approximately

\[
10^{-15}
\text{ to }
10^{-13}.
\]

The graph-theoretic and nonlinear hydraulic methods produced exactly the same structural classes.

This provides strong independent validation.

> **▸ Implementation.** A *third* independent route reproduced the same six classes: the standalone nonlinear estimator's own tie contract (§67, `nonlinear_estimation.rank_with_tie_blocks`), which is derived purely from measured numerical reproducibility (§24–25) and never consults the graph or the cosine similarity. `tie_block_respects_classes(tie_set, candidates, fold)` in the same module asserts, per case, that the winning tie block is a *union of complete* structural classes — no partial membership — and this held on all 132 Phase 3 cases and again on all 3,300 clean-nonlinear cases (`NN0`) at full Phase 6 scale.

---

# 20. Three distinguishability tiers

The study ultimately distinguished three different forms of candidate similarity.

## 20.1 Structural-equivalent

These pairs are fundamentally indistinguishable.

Typical nonlinear cross-fit residual:

\[
10^{-15}
\text{ to }
10^{-13}.
\]

Their ambiguity cannot be solved through:

- a different inverse estimator,
- lower numerical tolerances,
- or lower sensor noise.

Changing sensor placement would be required.

---

## 20.2 Noise-equivalent

These candidates are hydraulically different but their differences are smaller than or comparable to the measurement-noise scale.

Representative cross-fit residuals are approximately

\[
10^{-6}
\text{ to }
4\times10^{-4}.
\]

Examples include pairs such as:

\[
\{40,42\}
\]

and

\[
\{30,32\}.
\]

These candidates are distinguishable in ideal noise-free conditions, but become difficult at the current

\[
\sigma=10^{-4}\,\mathrm{m}
\]

noise level.

---

## 20.3 Separable

These candidates are hydraulically well separated.

Their cross-fit differences are typically

\[
\ge10^{-3}.
\]

The fully separable set used in the Phase 2B taxonomy contains five candidates:

\[
\boxed{
4,\ 10,\ 20,\ 31,\ 37
}
\]

These cases provide an important control because both the linear and nonlinear methods should perform very strongly when the data clearly distinguish the location.

---

# 21. Structural exact-node ceiling

There are 44 candidate nodes but only 37 distinguishable structural classes.

Under uniform within-class selection, the raw exact-node ceiling is

\[
\boxed{
\frac{37}{44}
=
0.8409
}
\]

approximately.

This does **not** mean a perfect estimator should score only 0.8409 in every metric.

Instead, the appropriate perfect-information metric is degeneracy-aware accuracy.

---

# 22. Degeneracy-aware accuracy

Let

\[
C(j)
\]

denote the structural equivalence class containing the true node \(j\).

The estimate is considered degeneracy-aware correct when

\[
\hat j
\in
C(j).
\]

Therefore:

\[
\text{degeneracy-aware accuracy}
=
\frac{
\#\{\hat j\in C(j_{\mathrm{true}})\}
}{
N
}.
\]

A perfect estimator can achieve

\[
1.0
\]

even though raw exact-node accuracy is structurally capped.

---

# 23. Additional conditioned metrics

The study also reports:

### Singleton-conditioned accuracy

Accuracy only among candidates belonging to structural classes of size one.

### Structural-conditioned accuracy

Performance specifically on candidates belonging to structural classes of size greater than one.

### Noise-equivalent-conditioned accuracy

Performance among candidates whose distinguishability is limited by the current noise level.

### Separable-conditioned accuracy

Performance among the five clearly distinguishable candidates.

These conditioned metrics allow failures to be attributed to different physical causes.

---

# 24. Numerical reproducibility floor

The same nonlinear hydraulic calculation was repeated using:

- warm starts,
- cold starts,
- perturbed initial guesses.

At tight root tolerances, the maximum relative numerical spread plateaued around

\[
3.5\times10^{-10}.
\]

This was treated as the empirical numerical reproducibility floor.

---

# 25. Nonlinear tie tolerance

A nonlinear tie tolerance was therefore defined as

\[
\boxed{10^{-9}}
\]

relative.

This is approximately a factor of three above the measured reproducibility floor.

The tolerance was derived from numerical reproducibility, not chosen to improve accuracy.

Candidates whose objective differences fall below this numerical floor are treated as tied.

> **▸ Implementation.** `NONLINEAR_TIE_TOLERANCE = 1e-9` and `RELATIVE_CONTINUITY_TOLERANCE = 1e-9` are both module constants in `scripts/research_pipeline/nonlinear_estimation.py` — two different quantities sharing a value by measured coincidence, not by definition: the first is a tie-block threshold on the *objective* (relative residual between candidate fits), the second is a hydraulic-solve acceptability threshold on the *continuity residual* (see §87 and Appendix I). `rank_with_tie_blocks(relative_residuals, tolerance)` opens a block at the best unassigned candidate and absorbs everything within `tolerance` **of that block's own minimum** — not of a running edge — specifically to prevent a staircase of sub-tolerance steps chaining into one over-wide block; this is pinned by a dedicated contract test in `tests/test_nonlinear_estimation.py`.

---

# 26. Linearisation error

The study quantified how accurately the linear model approximates the nonlinear hydraulic model.

For candidate \(j\) and leak magnitude \(q\),

\[
E_{\mathrm{lin}}(q,j)
=
\frac{
\|
f_{\mathrm{NL}}(q\mathbf{e}_j)
-
q\mathbf{a}_j
\|
}{
\|
f_{\mathrm{NL}}(q\mathbf{e}_j)
\|
}.
\]

At the three study magnitudes, the median error is approximately:

| Leak fraction | Median \(E_{\mathrm{lin}}\) |
|---:|---:|
| 0.05 | 2.2% |
| 0.10 | 5.0% |
| 0.20 | 10.2% |

Thus linearisation error grows strongly with leak magnitude.

---

# 27. Linearisation error versus measurement noise

The relative noise scale is approximately

\[
0.44\%.
\]

The linearisation error is therefore numerically much larger:

\[
2.2\%-10.2\%
\]

versus

\[
0.44\%.
\]

However, an important final result is that a larger pressure-response error does **not** automatically imply a larger localisation-accuracy penalty.

The full experiment later shows that measurement noise damages Nearest Signature localisation more strongly than linearisation, because much of the linearisation error is amplitude-like while Nearest Signature is scale-normalised.

---

# 28. Low-observability candidates

Approximately four to five candidates have sensor-response magnitudes below the study's visual noise reference

\[
3\sigma\sqrt{12}.
\]

Since

\[
\sigma=10^{-4},
\]

the reference is approximately

\[
1.04\times10^{-3}\,\mathrm{m}.
\]

This is used as a conservative visual noise-norm reference, not as a formal detector threshold.

These candidates illustrate a different failure mode:

> the leak may be uniquely defined by the network but still produce too weak a pressure signal to be reliably distinguished at the current noise level.

---

# 29. Phase 2B — validating the linear estimators

Once the Jacobian was validated, each linear estimator was tested under the cleanest possible condition:

\[
\boxed{LL0}
\]

where:

- generation is linear,
- inversion is linear,
- noise is zero.

The observation is therefore

\[
\mathbf{y}
=
q\mathbf{a}_j.
\]

No nonlinear model mismatch exists.

No measurement noise exists.

No parameter mismatch exists.

This isolates:

- estimator objective,
- numerical implementation,
- structural sensor ambiguity.

> **▸ Implementation.** `LL0`'s gate is `scripts/benchmarks/run_estimator_correctness_gates.py`, and the observation it feeds every estimator is the one-line function `observation(A_S, index, magnitude) = magnitude * A_S[:, index]` — deliberately kept separate from any estimator code so no estimator can special-case it. `ValidationContext` (`scripts/research_pipeline/estimator_validation.py`) is built by `load_context(root, dataset, root_tolerance=VALIDATED_ROOT_TOLERANCE)`, which rebuilds `A` at the validated tolerance from scratch rather than reading any cached matrix, and additionally exposes `A_S = A[:, candidates]` (12×44), `fold` (the structural-representative map from §17), `ceiling`, and `hop` (all-pairs shortest-path distances via `networkx.all_pairs_shortest_path_length`) for every downstream metric. `SUPPORT_RELATIVE_TOLERANCE = 1e-9` and `RANK_TIE_RELATIVE_TOLERANCE = 1e-9` are the companion constants that decide, respectively, when a coefficient counts as "in the support" and when two rankings count as tied for the `ranking_agreement` cross-checks in §32.

---

# 30. Solver correctness versus estimator recovery

A central methodological distinction was introduced.

## Solver correctness

Does the implementation solve the mathematical problem it claims to solve?

For optimisation methods this involves checks such as:

- feasibility,
- stationarity,
- complementarity,
- KKT residuals,
- reconstruction residual.

---

## Estimator recovery

Even if the mathematical optimum is correct, does that optimum identify the true leak?

These are different questions.

A solver can be mathematically perfect while producing a poor point estimate because the optimisation problem itself is non-identifiable.

---

# 31. Nearest Signature estimator

The implemented Nearest Signature score is

\[
S_j
=
\frac{
\left[\max(\mathbf{a}_j^\top\mathbf{y},0)\right]^2
}{
\|\mathbf{a}_j\|_2^2
}.
\]

The calculation is performed on scalar-\(\sigma\)-whitened vectors, but because the same scalar applies to all candidates, the candidate ranking is unchanged.

---

# 32. Relationship to cosine similarity

For a fixed observation,

\[
\cos(\theta_j)
=
\frac{
\mathbf{a}_j^\top\mathbf{y}
}{
\|\mathbf{a}_j\|
\|\mathbf{y}\|
}.
\]

Therefore,

\[
\frac{
(\mathbf{a}_j^\top\mathbf{y})^2
}{
\|\mathbf{a}_j\|^2
}
=
\|\mathbf{y}\|^2\cos^2(\theta_j).
\]

Since

\[
\|\mathbf{y}\|^2
\]

is constant across candidate \(j\),

Nearest Signature is ranking-equivalent to positive-part cosine similarity.

The Phase 2B audit found:

- direct score reproduction: exact,
- maximum score reproduction error: 0,
- zero discordant candidate pairs,
- tie discrepancies only among structural twins.

---

# 33. Nearest Signature as one-sparse profile least squares

Nearest Signature has a particularly useful mathematical interpretation.

For candidate \(j\), consider

\[
\hat q_j
=
\arg\min_{q\ge0}
\|
\mathbf{y}
-
q\mathbf{a}_j
\|_2^2.
\]

The non-negative closed-form solution is

\[
\hat q_j
=
\frac{
\max(\mathbf{a}_j^\top\mathbf{y},0)
}{
\|\mathbf{a}_j\|_2^2
}.
\]

Substituting this back into the residual gives

\[
\min_{q\ge0}
\|
\mathbf{y}
-
q\mathbf{a}_j
\|^2
=
\|\mathbf{y}\|^2
-
\frac{
[\max(\mathbf{a}_j^\top\mathbf{y},0)]^2
}{
\|\mathbf{a}_j\|^2
}.
\]

Therefore maximizing the Nearest Signature score is equivalent to minimizing the best possible single-candidate linear residual.

Thus:

\[
\boxed{
\text{Nearest Signature}
=
\text{linear one-sparse profile least squares}
}
\]

This becomes crucial when comparing it against the nonlinear estimator.

---

# 34. Nearest Signature correctness result

Under exact matched-linear data, Nearest Signature achieved:

\[
\text{degeneracy-aware}=1.0000,
\]

\[
\text{singleton-conditioned}=1.0000,
\]

\[
\text{separable-conditioned}=1.0000,
\]

with median true-node rank

\[
1.
\]

Therefore it extracts all location information available in the clean linear observations.

> **▸ Implementation.** Production score: `research_pipeline/pilot_evaluation.py::localise_nearest_signature`, whitened by the fixed constant `SENSOR_NOISE_SD = 1e-4` (this is a scalar division applied identically to every candidate, so it changes nothing about the ranking — see §31/§32). The independent reproduction lives at `estimator_validation.py::nearest_signature_production(A, y, noise_sd)`, computing `S_j` directly from the boxed formula and confirmed bit-identical to the shipped score on all 132 `LL0` cases (`score_reproduction_max_abs_error = 0.0`, table `tables/phase2b/nearest_signature_cases.csv`). `positive_part_cosine(A, y)` is the independent cosine reference used to test ranking equivalence (§32); `ranking_agreement` counts *discordant pairs* — candidates one score separates by more than `RANK_TIE_RELATIVE_TOLERANCE` and the other orders oppositely — rather than requiring bitwise-identical `argsort` output, because two structural twins tie exactly in one formula and differ in the last float bit in the other, which is not a disagreement about ranking. Zero discordant pairs were found on all 132 rows.

---

# 35. Oracle matched filter

The Oracle estimator knows the true leak magnitude \(q\).

For each candidate \(j\), it calculates

\[
R_j
=
\|
\mathbf{y}
-
q\mathbf{a}_j
\|_2^2.
\]

The predicted location is

\[
\hat j
=
\arg\min_j R_j.
\]

In the implementation, scores are returned as a reversed residual quantity equivalent to this ranking.

---

# 36. Oracle validation

Phase 2B independently reproduced:

- objective values,
- rankings,
- top candidate sets,
- structural ties.

For exact linear data, the true node has

\[
R_j=0.
\]

Oracle also achieves

\[
1.0000
\]

degeneracy-aware accuracy in this clean matched setting.

> **▸ Implementation.** `estimator_validation.py::oracle_matched_filter(A, y, magnitude)` returns `(objective, score)` where `score = max_k(objective_k) − objective_j` — the shipped contract's non-negative, rank-preserving transform of the raw residual, kept as a separate return value specifically so the objective values and the ranking can be checked independently of each other. Production route: `point_set_estimation.py::_score_oracle_ml(A_S, Y, magnitudes)`, part of `SCORE_METHODS = ("nnls_bvls", "nearest_signature", "ridge", "lasso", "oracle_ml")` — the tuple whose membership is `ORACLE_METHODS = frozenset({"oracle_ml"})`, enforced in code as a method that "may never be reported as deployable performance" because it consumes the true magnitude by construction.

---

# 37. Interpretation of Oracle versus Nearest Signature

The Oracle knows the true magnitude.

Nearest Signature estimates the magnitude independently for each candidate.

Yet they perform equivalently in the ideal linear case.

Therefore:

\[
\boxed{
\text{uncertainty in leak magnitude is not the binding limitation in LL0}
}
\]

The binding limitation is structural location ambiguity.

---

# 38. NNLS/BVLS formulation

Non-negative least squares solves

\[
\hat{\mathbf{x}}
=
\arg\min_{\mathbf{x}\ge0}
\|
A\mathbf{x}
-
\mathbf{y}
\|_2^2.
\]

Unlike Nearest Signature, this formulation does not impose one-sparsity.

It allows mass to be distributed across multiple candidate leak nodes.

---

# 39. The NNLS clean-data feasible set

In `LL0`,

\[
\mathbf{y}
=
q\mathbf{a}_j.
\]

Therefore,

\[
\mathbf{x}
=
q\mathbf{e}_j
\]

is always an exact feasible solution with zero residual.

Since a sum-of-squares objective cannot be less than zero, zero is the global optimum.

But other coefficient vectors may also satisfy

\[
A\mathbf{x}
=
q\mathbf{a}_j,
\]

with

\[
\mathbf{x}\ge0.
\]

Thus the complete minimiser set is

\[
\boxed{
\mathcal{F}_j
=
\{
\mathbf{x}\ge0:
A\mathbf{x}=q\mathbf{a}_j
\}
}
\]

which is generally a polytope rather than a single point.

---

# 40. NNLS identifiability result

Linear-programming analysis of the optimal set established:

\[
\boxed{
8/44
}
\]

candidates have unique NNLS optima.

For

\[
\boxed{
36/44
}
\]

candidates, there exists an exactly optimal non-negative solution with

\[
x_{\mathrm{true}}=0.
\]

Optimal-face dimensions reach

\[
6.
\]

Mean admissible support is approximately

\[
5.1.
\]

This means NNLS can perfectly reconstruct the pressure measurements while assigning no leak mass to the actual leak node.

> **▸ Implementation.** `estimator_validation.py::optimal_face(A, y, residual_tolerance=0.0, true_index=None)` is the routine that produces every number in this section. It normalises by `‖y‖_∞` first, so `linprog`'s absolute feasibility tolerance acts as a relative one on a problem whose natural scale is 1, then solves **two linear programs per candidate** with `scipy.optimize.linprog(method="highs")`: `max x_j` subject to `A x = y, x ≥ 0` (and, for the true node only, `min x_j`) over the exact feasible set `F = {x ≥ 0 : A x = q a_j}`. `admissible_support` is every candidate whose maximum is positive relative to the largest one found (`> 1e-9 · max`); `face_dimension = |admissible_support| − rank(A[:, admissible_support])`, with rank taken at `RANK_RELATIVE_TOLERANCE = 1e-9` rather than NumPy's machine-precision default — chosen because the structural-twin column gap at the validated tolerance (`~1.5×10⁻¹³`) sits *below* NumPy's own cutoff and would otherwise report two numerically-identical twin columns as rank 2 (see §17's enrichment). A default `residual_tolerance=0.0` asks the exact question; the runner's *face-tolerance ladder* re-asks it up to six orders of relaxation and the admissible support does not change, which is the evidence behind "the decision is not threshold-sensitive" elsewhere in this document.

---

# 41. Extreme-ray interpretation

The eight uniquely recoverable candidates correspond exactly to columns that are extreme rays of the cone generated by the candidate signatures.

Let

\[
\mathcal{K}
=
\left\{
A\mathbf{x}:
\mathbf{x}\ge0
\right\}.
\]

If

\[
\mathbf{a}_j
\]

can be represented as a non-negative combination of other columns,

\[
\mathbf{a}_j
=
\sum_{k\ne j}
c_k\mathbf{a}_k,
\qquad
c_k\ge0,
\]

then

\[
q\mathbf{a}_j
\]

can also be represented by a distributed non-negative coefficient vector.

The true single-leak coefficient vector is then not unique.

Only extreme-ray columns are uniquely identified by the NNLS objective.

---

# 42. Important separable NNLS failures

Nodes 10 and 31 provide particularly important examples.

They are:

- structural singletons,
- not noise-equivalent,
- clearly distinguishable through the physics.

Nevertheless, their NNLS optimum faces have dimension six.

Thus NNLS fails to uniquely identify candidates that the sensor network itself is capable of distinguishing.

This failure belongs to:

\[
\boxed{
\text{estimator-objective geometry}
}
\]

rather than:

\[
\boxed{
\text{sensor-network information}
}
\]

---

# 43. NNLS versus BVLS

Different algorithms were observed to return very different coefficient vectors while solving the same mathematical objective.

Representative behaviour:

\[
\mathbf{x}_{\mathrm{NNLS}}
\neq
\mathbf{x}_{\mathrm{BVLS}},
\]

while

\[
A\mathbf{x}_{\mathrm{NNLS}}
\approx
A\mathbf{x}_{\mathrm{BVLS}}.
\]

Relative reconstruction differences reached only approximately

\[
10^{-13},
\]

and objective gaps were around

\[
10^{-29}.
\]

Both solutions satisfied the relevant optimality conditions.

Therefore:

> Different top-1 leak predictions can correspond to equally valid global NNLS/BVLS solutions.

This is not automatically a solver defect.

---

# 44. NNLS numerical defect

The direct SciPy NNLS route did have a separate implementation/numerical issue.

Under raw columns,

`scipy.optimize.nnls`

failed to converge on some clean rows.

Phase 2B measured:

\[
7/132
\]

failures on the validated Jacobian.

The repaired route uses BVLS fallback behaviour and solves these cases.

This numerical issue is separate from the much larger objective non-uniqueness issue.

> **▸ Implementation.** Extreme-ray test: `estimator_validation.py::is_extreme_ray(A, index, tolerance=1e-9)` — one `linprog` call asking whether `a_j` lies in the cone of the *other* columns (`A[:, others] c = a_j, c ≥ 0`); `is_extreme_ray = not result.success`, i.e. column `j` is uniquely identifiable exactly when **no** such non-negative combination exists. This is the single LP that decides membership in the `8/44` set, and it agrees exactly with the eight-candidate `admissible_support_size == 1` result from `optimal_face`, which is the independent cross-check the two routines provide each other.
>
> Solver routes: `_score_nnls_bvls_exact` (BVLS, always) and `research_pipeline/pilot_evaluation.py::localise_nnls` (the `v1` shipped path: `scipy.optimize.nnls`, falling back to BVLS on any raised exception, with the fallback counted rather than silenced). The **repaired** variant (`SOLVER_VARIANTS = ("v1", "repaired")`, `solver_variant="repaired"`) runs `scipy.optimize.lsq_linear(method="bvls", bounds=(0, inf))` on every row with no fallback branch at all — used throughout Phase 4–6 of this document. `nnls_optimality(A, y, x)` is the KKT-condition check: feasibility `= max(0, −min(x))`, dual (stationarity) violation from the gradient `g = Aᵀ(Ax − y)`, and complementarity `= max|x·g|`, every one normalised by problem scale so the four-order column-norm spread does not distort the reported violation. `KKT_TOLERANCE = 1e-6` is the shared pass/fail line, defined identically in both `estimator_validation.py` and `point_set_estimation.py` so the before/after comparison in §55–56 is against one definition, not two.

---

# 45. Column scaling

Candidate sensitivity-column norms span approximately

\[
8.3\times10^{-2}
\]

to

\[
1.1\times10^3,
\]

a ratio of roughly

\[
1.4\times10^4.
\]

Therefore raw versus unit-normalised columns can change algorithmic behaviour substantially.

---

# 46. Why scaling changes active-set selection

The first greedy NNLS direction is driven approximately by

\[
\arg\max_k
\mathbf{a}_k^\top\mathbf{y}.
\]

For raw columns,

\[
\mathbf{a}_k^\top\mathbf{y}
\]

contains both:

- directional similarity,
- column magnitude.

Large-norm columns can therefore dominate even when they are not the best-aligned candidate.

For unit-normalised columns, this norm bias is removed.

---

# 47. Scaling does not change the mathematical optimum set

Unit scaling can be written as

\[
A'
=
AD^{-1},
\]

with a corresponding coefficient transformation

\[
\mathbf{x}'
=
D\mathbf{x}.
\]

This is a bijective reparameterisation.

The Phase 2B LP analysis verified numerically that:

- admissible support is unchanged,
- optimal-face dimensions are unchanged,
- mass bounds agree to approximately \(10^{-11}\).

Therefore unit scaling does **not** solve NNLS non-identifiability.

It changes which valid solution the algorithm selects.

> **▸ Implementation.** `point_set_estimation.py::scale_columns(A_S, mode)`: `mode="raw"` returns `A_S` and a unit norm vector unchanged; `mode="unit"` returns `A_S / norms` and the norms themselves, which the caller multiplies back through the recovered coefficients to restore physical leak-magnitude units — the scaling is applied to the *fit* only, never to the reported answer's units. `column_scaling` is a first-class field of `ScoreConfig`, and is only consumed by the coefficient-based estimators (`nnls_bvls`, `ridge`, `lasso`); nearest signature is already scale-free by construction (§32) and the oracle is defined on physical magnitude, so neither reads it.

---

# 48. Phase 2B clean scaling result

The direct `scipy.optimize.nnls` route showed a dramatic raw-to-unit change.

However, later Phase 6 analysis clarified that the dramatic

\[
0.2955\rightarrow0.8636
\]

result is specific to the active-set NNLS path.

For the repaired BVLS route used in the final experiment, the clean scaling benefit is much smaller.

This distinction is important.

---

# 49. Ridge estimator

Ridge solves a regularised least-squares problem of the form

\[
\hat{\mathbf{x}}
=
\arg\min_{\mathbf{x}}
\left[
\|A\mathbf{x}-\mathbf{y}\|_2^2
+
\alpha\|\mathbf{x}\|_2^2
\right].
\]

The production implementation forms the normal equations

\[
(A^\top A+\alpha I)\hat{\mathbf{x}}
=
A^\top\mathbf{y}.
\]

The absolute regularisation is derived from

\[
\alpha
=
\alpha_{\mathrm{rel}}
\frac{\operatorname{tr}(A^\top A)}{44}.
\]

---

# 50. Ridge SVD reference

The correct same-\(\alpha\) SVD solution is

\[
\hat{\mathbf{x}}_\alpha
=
V
\operatorname{diag}
\left(
\frac{\sigma_i}{\sigma_i^2+\alpha}
\right)
U^\top\mathbf{y}.
\]

This was used as the numerical reference.

A pseudoinverse solution was deliberately not used because

\[
A^+\mathbf{y}
\]

corresponds to the \(\alpha\rightarrow0\) limit rather than the finite-\(\alpha\) Ridge estimator.

---

# 51. Ridge correctness result

At the frozen selected \(\alpha\), normal equations and the SVD route agree extremely closely.

Prediction differences are near machine precision.

All meaningful top-1 disagreements are confined to structurally equivalent candidates.

Thus the production Ridge solution is considered numerically trustworthy at its selected hyperparameter.

> **▸ Implementation.** `point_set_estimation.py::ridge_alpha_absolute(A, alpha_relative) = alpha_relative · trace(AᵀA) / n_candidates`; `ridge_normal_equations(A, y, alpha_absolute)` solves `(AᵀA + αI)x̂ = Aᵀy` via `np.linalg.solve` — the production route, carrying `cond(A)² ≈ 2.2×10⁷` because forming `AᵀA` squares the condition number of `cond(A) ≈ 4.7×10³`. `ridge_svd(A, y, alpha_absolute)` is the reference: `V·diag(σᵢ/(σᵢ²+α))·Uᵀy`, which never forms `AᵀA` and so carries `cond(A)` rather than its square. `ridge_objective(A, y, x, alpha_absolute) = ‖Ax−y‖² + α‖x‖²` is the shared scalar both routes are checked against. The frozen selected hyperparameter is `FROZEN_RIDGE_ALPHA_RELATIVE = {"raw": 1e-4, "unit": 1e-6}` (`estimator_validation.py`) — two different values, one per column-scaling mode, because an absolute penalty means a different amount of shrinkage once the columns are unit-norm and using one grid across both would confound the scaling arm it is used in.

---

# 52. Ridge small-\(\alpha\) instability

As

\[
\alpha\rightarrow0,
\]

the normal-equation formulation becomes numerically fragile because forming

\[
A^\top A
\]

squares the condition number.

The diagnostic study found noticeable deterioration below approximately

\[
\alpha_{\mathrm{rel}}\approx10^{-9}.
\]

This region existed inside the historical search grid, although the selected hyperparameter did not lie there.

A stable SVD implementation was retained as a safer future route.

---

# 53. Ridge estimator behaviour

Ridge remains a poor point localiser even when numerically correct.

Its \(\ell_2\) penalty favours distributed coefficient vectors rather than sparse ones.

The fitted support can include tens of candidate nodes.

Thus poor Ridge localisation is primarily a regularisation/objective effect rather than a numerical implementation defect.

---

# 54. LASSO estimator

The positive LASSO estimator uses an objective of the general form

\[
\frac{1}{2}
\|A\mathbf{x}-\mathbf{y}\|_2^2
+
\lambda\|\mathbf{x}\|_1,
\]

subject to

\[
\mathbf{x}\ge0.
\]

The exact scaling follows the implementation convention used in the repository.

---

# 55. LASSO correctness

The historical `v1` coordinate-descent implementation fails the KKT stationarity check on a substantial proportion of clean cases.

The repaired route passes KKT checks throughout the tested \(\lambda\) path.

Therefore:

\[
\boxed{
\text{historical LASSO v1 contained a genuine numerical/implementation problem}
}
\]

while the repaired route correctly solves its positive-\(\lambda\) objective.

> **▸ Implementation.** `point_set_estimation.py::lasso_kkt_violation(A_S, Y, X, alpha)` checks the KKT conditions of `min_x (1/2n)‖Ax−y‖² + α‖x‖₁, x ≥ 0` directly rather than trusting either solver's own convergence report — necessary because coordinate descent reports a duality gap and LARS reports nothing at all (it terminates on a path event, not a tolerance), and the two are not comparable. With `g = Aᵀ(Ax−y)/n`, stationarity requires `g_j + α = 0` on the support and `≥ 0` off it; the residual is divided by `max(α, ‖Aᵀy‖_∞/n)` so it is comparable across the four-order column-norm spread. `v1` route: `_score_lasso` — `sklearn.linear_model.Lasso`, coordinate descent, `positive=True`, `fit_intercept=False`, a *finite* `max_iter` (the historical KKT failures are exactly the rows that exhaust it without reaching stationarity). Repaired route: `_score_lasso_repaired` — LARS-warm-started Lawson-Hanson active-set refinement of the penalised normal equations, `gram = AᵀA/n`, active block solved by `np.linalg.lstsq(rcond=config.lasso_rcond)` rather than `np.linalg.solve`, because a plain solve on a degenerate active set is what raises `Matrix is singular` in the first place. Frozen penalty: `FROZEN_LASSO_ALPHA = {"raw": 1e-9, "unit": 1e-6}`.

---

# 56. LASSO non-uniqueness

Phase 6 later showed that even the repaired LASSO solution can depend strongly on its starting support.

Different starts can:

- achieve essentially identical objective values,
- both satisfy KKT conditions,
- disagree on support,
- disagree on top-1 candidate.

Thus the warm start acts as a selection rule among multiple equivalent or near-equivalent optima rather than merely as an acceleration mechanism.

This mirrors the broader non-uniqueness problem identified for NNLS.

> **▸ Enrichment — a repository-level defect this document does not otherwise mention.** During the Phase 6 full-scale run, `sklearn`'s `LassoLars.fit` (the LARS call that supplies the repaired route's warm-start support) raised `ValueError: shapes (12,4) and (3,) not aligned` on one row and crashed the entire ~4-hour sweep. Root cause: `lars_path` desynchronises its own active-set bookkeeping on this network's near-duplicate columns; it is a defect in the third-party solver's internal state tracking, not in the objective or in this repository's code.
>
> Before patching it, the warm start's *effect* was measured rather than assumed: over 1,452 sampled rows, the LARS-started and an empty-started refinement reached the **identical objective value on 1,441 of them (99.2%)** while still disagreeing about which candidates carried mass on 49% and about the top-1 candidate on 20% — both routes KKT-valid throughout. This is the quantitative form of the non-uniqueness claimed in this section: the warm start is not an accelerator, it is a *selection rule* among a face of equally optimal solutions, exactly analogous to §46's finding for NNLS's active-set direction.
>
> The fix, `_score_lasso_repaired(..., diagnostics=diagnostics)`: a `try/except (ValueError, np.linalg.LinAlgError)` around the LARS call, falling back to an empty support on failure — a valid start for the same complete active-set solver — and incrementing `diagnostics["n_warm_start_failures"]`, now a column on every raw row (`n_warm_start_failures`) rather than a silently absorbed branch. Measured rate at full Phase 6 scale: **3 failures in 204,600 LASSO rows (1 in 68,200), all three in cell `NLN`** (noisy nonlinear-truth observations, which is where `aⱼᵀy ≤ 0` first becomes possible for a weak or anti-aligned column — clean data essentially never produces it). The row that crashed the first full run attempt was re-verified KKT-valid to `1.5×10⁻¹⁵` under the guarded fallback — nine orders inside the `1e-6` tolerance, i.e. solved, not guessed.

---

# 57. Phase 2B overall conclusion

The clean linear validation established that the following distinctions must be maintained.

| Finding | Classification |
|---|---|
| Nearest Signature clean recovery | correct implementation and suitable estimator |
| Oracle clean recovery | correct implementation and suitable estimator |
| NNLS/BVLS distributed solutions | valid solver, non-identifiable estimator objective |
| raw NNLS iteration failures | numerical implementation issue |
| Ridge poor localisation | regularisation/objective behaviour |
| Ridge at selected \(\alpha\) | numerically valid |
| historical LASSO `v1` | implementation defect |
| repaired LASSO | mathematically valid |
| structural twin confusion | sensor-network non-identifiability |
| raw/unit NNLS differences | algorithmic selection sensitivity |

---

# 58. Phase 3 — standalone nonlinear point estimator

A genuine nonlinear point estimator was implemented to provide an independent reference.

Unlike the repository's pre-existing nonlinear refiner, this estimator does not rely on a linear top-\(k\) shortlist.

Every candidate is evaluated.

---

# 59. Nonlinear estimator objective

For every candidate node \(j\),

\[
\hat q_j
=
\arg\min_{q\ge0}
\|
\mathbf{y}_{\mathrm{obs}}
-
f_{\mathrm{NL}}(q\mathbf{e}_j)
\|_2^2.
\]

The best candidate is then

\[
\hat j
=
\arg\min_j
J_j,
\]

where

\[
J_j
=
\|
\mathbf{y}_{\mathrm{obs}}
-
f_{\mathrm{NL}}(\hat q_j\mathbf{e}_j)
\|_2^2.
\]

Thus the estimator:

1. assumes exactly one leak,
2. fits leak magnitude separately at every candidate,
3. evaluates all 44 candidates,
4. ranks candidates by their best nonlinear fit.

---

# 60. Linear versus nonlinear one-sparse estimators

The relationship between Nearest Signature and the nonlinear estimator is especially clean.

Nearest Signature:

\[
\min_{q\ge0}
\|
\mathbf{y}
-
q\mathbf{a}_j
\|^2.
\]

Nonlinear estimator:

\[
\min_{q\ge0}
\|
\mathbf{y}
-
f_{\mathrm{NL}}(q\mathbf{e}_j)
\|^2.
\]

Both:

- assume one leak,
- search all candidates,
- estimate magnitude per candidate,
- rank by best fit.

The difference is therefore primarily:

\[
\boxed{
q\mathbf{a}_j
\quad\text{versus}\quad
f_{\mathrm{NL}}(q\mathbf{e}_j)
}
\]

This makes

\[
\boxed{
\text{Nearest Signature}
\leftrightarrow
\text{nonlinear one-sparse estimator}
}
\]

the cleanest comparison of linear versus nonlinear inverse-model fidelity.

---

# 61. Nonlinear search bound

An early implementation allowed an effectively unbounded magnitude search.

This produced pathological wrong-candidate fits.

One candidate attempted a fitted leak approximately

\[
1131
\]

times total consumer demand.

At such magnitudes, the hydraulic forward solver no longer operates reliably.

---

# 62. Validated nonlinear magnitude domain

The hydraulic solver was tested across increasingly large leak magnitudes.

It remained highly accurate through approximately

\[
10D,
\]

where \(D\) denotes total consumer demand.

The study itself uses at most

\[
0.20D.
\]

Therefore the nonlinear search was bounded to

\[
\boxed{
0
\le
q
\le
10D
}
\]

which is 50 times larger than the largest study leak while remaining inside the empirically validated hydraulic domain.

> **▸ Implementation.** `scripts/research_pipeline/nonlinear_estimation.py`. Inner 1-D fit: `fit_candidate(probe, node, ...)` calls `scipy.optimize.least_squares(residual, x0=[start], bounds=([0.0], [upper]), xtol=INNER_XTOL, ftol=INNER_FTOL, gtol=None)` with `INNER_XTOL = INNER_FTOL = 1e-15` — both far below the `1e-9` tie tolerance, so the optimiser's own stopping point is never what decides a ranking, and `gtol=None` deliberately disables the optimality-based exit (this is exactly what later exposes the boundary-optimum defect below). `linear_start_magnitudes(A_S, y) = max(0, Aᵀy) / diag(AᵀA)` supplies the per-candidate warm start; `exhaustive_nonlinear_estimate` runs it with `A_S=None` for the start-independence check in §69. `MAX_MAGNITUDE_MULTIPLE = 10.0` is a constant in `scripts/benchmarks/run_nonlinear_estimator_validation.py` — the specific node whose runaway fit motivated it (§61) was node 23, the network's weakest column (`‖a₂₃‖ = 0.083`), fitted to node 40's observation at `q̂ = 0.791 m³/s = 1131 D` before the bound existed.

---

# 63. Phase 3 matched nonlinear gate

The nonlinear estimator was validated using the

\[
NN0
\]

cell:

- nonlinear generation,
- nonlinear inversion,
- no noise,
- no parameter mismatch.

Results across all candidates and the three study magnitudes:

\[
\boxed{
\text{degeneracy-aware accuracy}=1.0000
}
\]

\[
\boxed{
\text{singleton-conditioned}=1.0000
}
\]

\[
\boxed{
\text{noise-equivalent-conditioned}=1.0000
}
\]

\[
\boxed{
\text{separable-conditioned}=1.0000
}
\]

Raw exact-node accuracy was

\[
0.8409,
\]

equal to the expected structural ceiling in the original Phase 3 gate.

---

# 64. Structural-conditioned Phase 3 result

For the 13 candidates belonging to structural-equivalence classes,

\[
\text{raw conditional accuracy}
=
\frac{6}{13}
=
0.4615.
\]

This is exactly the analytic expectation under uniform selection within the structural classes of sizes

\[
2,2,2,2,3,2.
\]

Therefore the apparent errors on these nodes are consistent with the intended tie-breaking behaviour.

---

# 65. Magnitude recovery

Under `NN0`, leak magnitude was recovered essentially to numerical precision.

Median relative magnitude error was approximately

\[
7.8\times10^{-16}.
\]

Maximum relative magnitude error was approximately

\[
1.9\times10^{-11}.
\]

Therefore the nonlinear estimator successfully recovers both:

- identifiable location,
- leak magnitude,

when generation and inversion models match and no measurement noise is present.

---

# 66. Nonlinear objective separation

After fitting:

- the true candidate,
- structural twins,

achieve relative residuals approximately

\[
10^{-15}
\text{ to }
10^{-12}.
\]

The closest non-structural candidate had a residual around

\[
1.41\times10^{-6}.
\]

The numerical tie tolerance

\[
10^{-9}
\]

therefore lies cleanly between the two populations.

The decision is not threshold-sensitive.

---

# 67. Nonlinear tie sets

The nonlinear estimator independently recovered exactly the six structural classes:

\[
\{1,5\},
\{3,8\},
\{7,9\},
\{12,16\},
\{19,22,27\},
\{43,44\}.
\]

This is important because these classes had previously been established through graph topology and nonlinear cross-fitting.

Phase 3 reproduced the same classes using the nonlinear inverse objective itself.

Thus three independent approaches agree.

---

# 68. Validation of the scalar optimiser

The magnitude optimiser was independently checked.

At the headline magnitude, every candidate fit was compared against an independently sampled magnitude grid.

No grid point meaningfully beat the optimiser.

Dense objective scans were also performed on representative cases.

The objectives were unimodal over the tested range.

No relevant secondary basin was observed.

> **▸ Implementation.** `magnitude_scan(probe, node, observation, magnitudes)` shares no code with the optimiser beyond the forward model itself — deliberately, so agreement between the two is evidence rather than tautology. `refine_scan_minimum` locates the scan's best bracket and polishes it with a from-scratch golden-section search, so the comparison is at the optimiser's own precision rather than at the grid's resolution. `SCAN_MULTIPLIERS` in `run_nonlinear_estimator_validation.py` spans `(0.0, 1e-3, …, 3.0)` × the true magnitude, and `LOCAL_MINIMUM_TOLERANCE = NONLINEAR_TIE_TOLERANCE` (i.e. `1e-9`) is the bar a grid point must clear to count as "beating" the optimiser — applied in relative-residual units rather than as a ratio of objectives, because on the true node both the optimiser and the grid reach machine zero by cancelling bitwise, and a ratio there reads `(1e-33 − 0)/1e-33 = 1` and would flag a perfect fit as a local-minimum failure.

---

# 69. Jacobian independence of nonlinear inversion

The linear sensitivity model can provide a starting value

\[
q_{0,j}
=
\frac{
\max(\mathbf{a}_j^\top\mathbf{y},0)
}{
\|\mathbf{a}_j\|^2
}.
\]

However, it is not used as a shortlist.

To validate independence, the nonlinear gate was repeated without Jacobian-based starting values.

Results:

- all 44 predictions unchanged,
- all 44 tie sets unchanged.

The computational cost increased by approximately a factor of three.

Therefore the Jacobian is an optimisation aid rather than a source of candidate selection.

---

# 70. Phase 4/5 — integrated experiment runner

Once the individual model components were validated, a common experimental framework was implemented.

The design crossed three binary factors:

1. generation model:
   - linear,
   - nonlinear;
2. inversion model:
   - linear,
   - nonlinear;
3. measurement noise:
   - absent,
   - present.

This creates the full

\[
2\times2\times2
\]

matrix.

---

# 71. Eight experimental cells

| Cell | Generation | Inversion | Noise |
|---|---|---|---|
| `LL0` | Linear | Linear | No |
| `LLN` | Linear | Linear | Yes |
| `LN0` | Linear | Nonlinear | No |
| `LNN` | Linear | Nonlinear | Yes |
| `NL0` | Nonlinear | Linear | No |
| `NLN` | Nonlinear | Linear | Yes |
| `NN0` | Nonlinear | Nonlinear | No |
| `NNN` | Nonlinear | Nonlinear | Yes |

The old historical `N1/N2/N3` terminology is deliberately not reused.

> **▸ Implementation.** `scripts/research_pipeline/experiment_matrix.py::CellSpec` (a frozen dataclass) and the `CELLS` tuple define all eight cells as `CellSpec(cell_id, generation_model, inversion_model, noise_enabled, description)` — e.g. `CellSpec("NLN", "nonlinear", "linear", True, "nonlinear generation, linear inversion, noisy -- realistic linear-inverse condition")`. `resolve_cell(generation_model, inversion_model, noise_enabled)` maps the three factor levels to exactly one cell, and a contract test asserts each id's three characters reproduce its own factor levels (`N`/`L` for generation, `N`/`L` for inversion, `N`/`0` for noise), so `"NLN"` cannot silently drift from meaning what its own name says. `run_point_estimation_cell(generation_model, inversion_model, noise_enabled, state, leak_node, magnitude_fraction, replicate, config)` is the single entry point every cell goes through — there is exactly one implementation of what each cell means, and no cell is special-cased anywhere else in the runner.

---

# 72. Meaning of `LL0`

\[
\mathbf{y}
=
A\mathbf{x}.
\]

The same linear model is used for generation and inversion.

There is no noise.

This isolates:

- sensor information,
- estimator objective,
- numerical behaviour.

---

# 73. Meaning of `LLN`

\[
\mathbf{y}
=
A\mathbf{x}
+
\boldsymbol{\eta}.
\]

The comparison

\[
LL0
\rightarrow
LLN
\]

isolates the impact of measurement noise under an otherwise perfectly matched linear model.

---

# 74. Meaning of `NL0`

\[
\mathbf{y}
=
f_{\mathrm{NL}}(\mathbf{x}),
\]

but inversion uses the linear sensitivity model.

The comparison

\[
LL0
\rightarrow
NL0
\]

isolates the effect of hydraulic linearisation.

---

# 75. Meaning of `NLN`

\[
\mathbf{y}
=
f_{\mathrm{NL}}(\mathbf{x})
+
\boldsymbol{\eta},
\]

followed by linear inversion.

This is the principal realistic condition for the linear estimators.

It includes:

- full nonlinear hydraulic truth,
- sensor noise,
- linear inverse approximation.

---

# 76. Meaning of `NN0`

Nonlinear generation and nonlinear inversion with no noise.

This is the integrated regression version of the Phase 3 correctness gate.

> **▸ Implementation note (blindspot-pass addition, 2026-09-07).** `NN0`'s
> `cell_method_summary.csv` row carries two accuracy-shaped columns that
> diverge by 9 points at full scale: `raw_exact_accuracy = 0.8445` versus
> `top_1_recall = 0.9342`. This is not a bug — `raw_exact_accuracy` scores
> the seeded, tie-broken `predicted_node` (`experiment_matrix.py:994-1025`),
> while `top_1_recall` only asks whether the true node achieves rank 1 in
> the objective ordering, ties included. `NN0` has the highest structural-tie
> rate of any cell (29.5% `structural_equivalent` cases), so the gap is
> largest here specifically. `analysis/RESULTS.md`'s `NL0` vs `NN0` headline
> comparison (line 167) correctly uses `raw_exact_accuracy`; any future
> citation of this cell should do the same, not `top_1_recall`.

---

# 77. Meaning of `NNN`

Nonlinear generation and nonlinear inversion with noise.

This is the principal nonlinear practical benchmark.

---

# 78. Meaning of `LN0` and `LNN`

These deliberately generate observations using the linear model and invert them using the nonlinear model.

They are off-diagonal model-consistency controls.

They are not the main practical conditions but help complete the factorial decomposition.

---

# 79. Pairing controls

The experiment was designed so that differences between cells represent actual factor differences.

For a given:

- hydraulic state,
- true node,
- leak magnitude,
- replicate,

the cells use the same physical case.

---

# 80. Noise pairing

For noisy cells, the same noise vector is used across:

- `LLN`,
- `LNN`,
- `NLN`,
- `NNN`.

The RNG key does not contain the experimental cell.

At full Phase 6 scale, the noise vector was verified to be bitwise identical across the four noisy cells for all

\[
99,000
\]

noisy cases.

This is essential for paired comparisons.

> **▸ Implementation.** `experiment_matrix.py::noise_generator(config, state_id, true_node, magnitude_fraction, replicate)` keys `np.random.default_rng([study_seed, state_seed(state_id), true_node, fraction_index(config, magnitude_fraction), replicate_key(replicate)])` — five integers, none of them the cell id. `state_seed` uses `zlib.crc32(state_id.encode("utf-8"))` rather than Python's built-in `hash()`, specifically because `hash()` on a string is salted per interpreter process and would make a parallel worker's draws differ from a serial rerun's while looking perfectly deterministic inside any one process. `replicate_key(replicate) = replicate + 1` shifts the key space so the noise-free sentinel `CLEAN_REPLICATE = -1` (never a valid `SeedSequence` input) keys to `0`, keeping the clean and noisy key spaces disjoint rather than merely non-overlapping in value. `study_seed = 20260814`, `tiebreak_seed = 20260815` (both frozen constants, inherited from the original point-versus-set benchmark's own seeds). `measurement_noise` draws `rng.normal(0.0, noise_sd, n_sensors)` from exactly this stream. At full Phase 6 scale the pairing was re-verified by *recomputing* the vector each of the four noisy cells would have drawn and comparing bitwise, for all 99,000 noisy cases (`tables/phase6/noise_pairing_check.csv`), rather than trusting the key structure alone.

---

# 81. Tie RNG pairing

Tie-breaking is also keyed independently of cell.

Thus two cells encountering the same estimator tie are not given unrelated random tie outcomes.

This prevents cell differences from being partly caused by different random tie selections.

> **▸ Implementation.** `tie_generator(config, state_id, true_node, magnitude_fraction, replicate, method)` keys on the same five case-identifying integers plus a sixth, `METHOD_INDEX[method]` — the estimator's position in `METHOD_ORDER = (*LINEAR_METHODS, "nonlinear_one_sparse")` — and, again, no cell id. The function signature itself is the guarantee against regression: a contract test inspects `inspect.signature` on both `tie_generator` and `noise_generator` and asserts neither accepts a `cell`/`cell_id` argument at all, so a future edit cannot silently key either stream by cell without also failing that test.

---

# 82. Determinism

The runner was tested using different worker counts.

The raw and aggregated outputs reproduced bit-identically apart from wall-clock metadata.

Therefore parallel scheduling does not affect scientific results.

> **▸ Implementation.** Two properties, both verified rather than assumed: `run_point_estimation_matrix.py::work_units(config)` emits `(state, fraction, replicate)` blocks in the exact global sort order (`state_id`, then `magnitude_fraction`, then `replicate`, with `CLEAN_REPLICATE = -1` first), and each block's own rows are pre-sorted before being handed off; `ProcessPoolExecutor.map` is documented to yield results in *input* order regardless of which worker finishes first, so streaming the blocks to disk in arrival order produces a globally-sorted file with no final in-memory sort. The determinism claim was tested directly: a full 24-worker pilot run and an independent 7-worker rerun produced **bitwise-identical** raw tables and all eleven derived tables (`pd.testing.assert_frame_equal(..., check_exact=True)`), confirmed again at full Phase 6 scale.

---

# 83. Phase 5 pilot

Before executing the full matrix, a pilot was run using:

- three hydraulic states,
- all 44 candidates,
- all three magnitudes,
- all eight cells,
- two noisy replicates.

The purpose was validation of experiment infrastructure rather than final inference.

---

# 84. Pilot reproduction gates

`LL0` reproduced the validated Phase 2B results.

`NN0` reproduced the validated Phase 3 results.

This demonstrated that the integrated runner preserved the previously validated estimator behaviour.

> **▸ Implementation.** `PILOT_STATE_IDS = ("base", "design_00", "design_02")`, `PILOT_REPLICATES = 2` (`run_point_estimation_matrix.py`) — `base` deliberately included (rather than only generated states) so `LL0`/`NN0` could be checked against Phases 2B/3 on hydraulics *identical* to, not merely similar to, what those phases ran on. `reproduction_check` compares only tie-break-invariant quantities (peak score, exact-tie counts, degeneracy-aware correctness, tie sets) because Phase 2B keyed its seeded tie-break as `TIEBREAK_SEED + index` while this runner keys the whole case — the two are expected to name a different member of a structural class while agreeing on everything else. Raw-exact differences from re-keying are quantified against `TIEBREAK_ACCURACY_SD = 0.0315`, the analytic standard deviation of a uniform draw across the six structural classes (sizes 2,2,2,2,3,2): `Var = 5·0.25 + (1/3)(2/3) = 1.9167`, `sd = √1.9167⁄44`.

---

# 85. Hydraulic acceptance defect discovered during the pilot

The production solver historically used an acceptance condition involving

\[
\text{residual}
<
10^{-3}.
\]

However, total consumer demand across the study states is only approximately

\[
4.8\times10^{-4}
\text{ to }
9.3\times10^{-4}\,\mathrm{m^3/s}.
\]

Thus the absolute tolerance can exceed the network's entire consumer throughput.

A very poor continuity solution could therefore still satisfy the absolute criterion.

---

# 86. MINPACK success flag problem

The opposite problem also occurred.

The raw MINPACK `success` flag was false for many solutions with continuity residuals around

\[
10^{-16}.
\]

Thus:

- the absolute residual threshold was too permissive,
- the solver success flag was too pessimistic.

Neither was adequate as the validation criterion.

---

# 87. Relative hydraulic acceptance criterion

The study introduced a validation-level criterion based on continuity residual relative to total consumer demand.

Empirical sweeps found:

- acceptable solutions at or below approximately

\[
2.8\times10^{-11},
\]

- failed solutions at or above approximately

\[
1.7\times10^{-5}.
\]

There was a gap of approximately six orders of magnitude between them.

The validation threshold was therefore chosen inside this clean separation.

The production solver's own `converged` definition was not rewritten.

> **▸ Implementation.** `RELATIVE_CONTINUITY_TOLERANCE = 1e-9` (`nonlinear_estimation.py`). `make_validated_probe(solver, demands, sensor_nodes)` in `experiment_matrix.py` is the function that judges a baseline solve on `residual < solver.tolerance` (the *continuity* residual, not the flag), and returns `HydraulicProbe.__new__` built directly rather than through its normal constructor — the standard constructor refuses to build on a false `converged` flag, which is precisely the pessimism this repair works around. `jacobian_diagnostics` applies the same relative criterion to every one of a state's 45 Jacobian columns. The full six-order separation quoted here (`≤2.8×10⁻¹¹` passing, `≥1.7×10⁻⁵` failing) came from a 79,332-solve dense sweep (3 states × 44 candidates × 601 magnitudes spanning `[0, 0.30D]`); at full Phase 6 scale the *rate* of relative-continuity failures over all 167.9M hydraulic evaluations was **0.06–0.23% per nonlinear cell** (`LN0` 0.070%, `NN0` 0.061%, `LNN` 0.231%, `NNN` 0.219% — `tables/phase6/hydraulic_diagnostics.csv`), and after the neutral-start re-fit (next paragraph) the *winning* candidate's fit was hydraulically acceptable on **99.85–99.93%** of nonlinear inversions in every one of the four nonlinear-inversion cells.

---

# 88. Neutral-start nonlinear refit

If a nonlinear candidate fit evaluates an unacceptable hydraulic solution, the scalar optimisation is retried from a neutral starting condition.

The best acceptable result is preferred.

This prevents an isolated corrupted hydraulic evaluation from poisoning the local optimiser.

The retry decision is based on hydraulic acceptability rather than whether the candidate is the true leak.

> **▸ Implementation.** `nonlinear_estimation.py::_fit_with_retry`. The first attempt runs from the linear-projection start; if `not first.hydraulically_acceptable`, a second attempt runs from a **neutral start** (Phase 3 already showed, in §69, that the linear start and a zero start give identical answers on every fit that *converges*, so the retry changes only which magnitudes get evaluated along the way — which is precisely the thing that went wrong the first time). Selection order is acceptability first, objective second, **never** whether the candidate matches the true node: `second.hydraulically_acceptable` wins outright if the first wasn't; otherwise the lower objective wins; if neither is acceptable the fit is kept flagged unacceptable rather than silently reported as clean. Two counters travel on every raw row: `n_refits_attempted` (a retry was tried) and `n_refits_kept` (the retry's answer replaced the original) — split apart after an early version conflated them and under-reported activity, since a retry that *also* lands on a bad solve (as happens when the contaminating magnitudes form a band rather than a point — see node 36 in §120's enrichment) would show zero "kept" retries while still having tried. At full Phase 6 scale: `n_refits_attempted` ranges 224 (`LN0`/`NN0`, clean) to 14,034/13,903 (`LNN`/`NNN`, noisy); `n_refits_kept` 179–5,540.

---

# 89. Boundary optimum defect

Under noisy observations, some candidate fits have an optimum at

\[
q=0.
\]

The trust-region nonlinear least-squares formulation could fail numerically when approaching this boundary under the study's optimisation settings.

A guarded bounded scalar fallback was introduced.

It is only used when the primary trust-region solve fails to produce a valid answer.

> **▸ Implementation.** Mechanism, precisely: `least_squares(method='trf')` scales its gradient by `d = √(x − lb)`, which is identically zero at the lower bound; the trust-radius update then divides by that scaling's norm, overflows to infinity, fills the augmented Jacobian with NaN, and the step computation's SVD raises `ValueError: array must not contain infs or NaNs`. It is a boundary defect in TRF's own parameterisation, not a property of the objective — the objective is well-behaved there (when `aⱼᵀy ≤ 0` the hydraulic response is monotone in `q`, so the derivative is positive for every `q > 0` and the constrained minimiser genuinely is `q = 0`). Fix: `_bounded_fallback(residual, upper)`, `scipy.optimize.minimize_scalar(method="bounded")` (Brent on `[0, q_max]`, no boundary parameterisation, no derivative), with the two endpoints explicitly re-compared against Brent's interior answer before returning — Brent never lands exactly on an endpoint, and the constrained optimum here is frequently *at* one, so returning a point `1e-12` away from it would leave a spurious residual difference inside the `1e-9` tie tolerance. `BOUNDED_FALLBACK_STATUS = -2` marks a fit that took this path (`used_bounded_fallback`, on every raw row). Reachable only when `aⱼᵀy ≤ 0`, which clean data essentially never produces and noise does; the fallback fired **695 times in `LNN` and 540 times in `NNN`** at full Phase 6 scale (never in the two clean nonlinear cells).

---

# 90. HydraulicProbe baseline issue

At

\[
\texttt{root\_tolerance}=10^{-14},
\]

some hydraulically excellent baseline states were rejected because the raw MINPACK success flag was false despite residuals around

\[
10^{-17}
\text{ to }
10^{-16}.
\]

The validation probe was therefore changed to evaluate baseline hydraulic quality from the measured residual while recording the raw status separately.

---

# 91. Phase 3 regression after the repairs

Because the nonlinear pathway changed during Phase 5, Phase 3 was rerun.

The result:

- 0 of 52 headline metrics changed,
- 0 of 5808 candidate fits changed materially,
- all 132 tie sets remained identical,
- degeneracy-aware accuracy remained 1.0000,
- singleton accuracy remained 1.0000,
- separable accuracy remained 1.0000.

Thus Phase 3 remained valid.

The repairs improved diagnosis and robustness without altering its conclusions.

> **▸ Implementation.** `scripts/benchmarks/run_phase3_repair_regression.py`, output in `tables/phase3_addendum/`, manifest `phase3_repair_regression_manifest.json`. It re-runs the identical Phase 3 gate function (`run_nonlinear_estimator_validation.run_nn0`) through the repaired pathway and diffs against the persisted Phase 3 tables — comparison of the *pathway*, not a reimplementation. Exact activity on this gate: of 5,808 candidate fits, **4** were flagged by the relative continuity criterion (all candidate node 36, fitted to four *other* nodes' observations — never a true-node fit), all 4 retries were attempted, 1 retry's answer was kept, and all 4 remain flagged unacceptable after the retry — because node 36's failing magnitudes form a contiguous band rather than an isolated point, so the neutral start lands inside the same band. `n_fits_moved = 0` at a `1e-12` tolerance: the four flagged fits' *reported* residuals do not change, because they were already resting on the same corrupted solve before this study's instrumentation existed to detect it — the repair makes the contamination **visible** (`n_hydraulic_relative_failures > 0`, `hydraulically_acceptable = False`), it does not change what was recorded. None entered a winning tie block; best rank among them is 7 of 44 before or after. `max_relative_continuity = 0.0094` on this gate.

---

# 92. Full Phase 6 experiment

The final core experiment executed:

- 25 attempted hydraulic states,
- 44 candidate leak locations,
- three leak magnitudes,
- 30 noise replicates,
- eight experimental cells.

The final core output contained

\[
\boxed{
1,227,600
}
\]

raw rows.

The run required approximately

\[
\boxed{
167,920,495
}
\]

hydraulic solves.

Wall-clock runtime was approximately

\[
\boxed{
247\text{ minutes}
}
\]

on 24 workers.

> **▸ Implementation.** Runner: `scripts/benchmarks/run_point_estimation_matrix.py --full --workers 24`. Manifest: `phase6_run_manifest.json`. Every configuration value quoted throughout this document as "the study seed", "the tiebreak seed", "the frozen hyperparameters" etc. is read verbatim from this one JSON — reproduced here rather than paraphrased: `study_seed=20260814`, `tiebreak_seed=20260815`, `state_design_seed=20260814`, `finite_difference_scheme="forward"`, `epsilon=1e-05`, `jacobian_root_tolerance=1e-14`, `nonlinear_root_tolerance=1e-14`, `solver_tolerance=0.001`, `solver_relax=0.4`, `nonlinear_magnitude_upper_bound_multiple_of_total_demand=10.0`, `nonlinear_tie_tolerance=1e-09`, `column_scaling="raw"`, `solver_variant="repaired"`, `ridge_alpha_relative=0.0001`, `lasso_alpha=1e-09`. Exact per-cell raw row counts (all 25 states): the four linear-inversion cells (`LL0`,`LLN`,`NL0`,`NLN`) each carry all five linear methods — 3,300 rows/method in the two clean cells (`LL0`,`NL0`; 16,500/cell) and 99,000 rows/method in the two noisy cells (`LLN`,`NLN`; 495,000/cell). The four nonlinear-inversion cells (`LN0`,`NN0`,`LNN`,`NNN`) each carry the single nonlinear method only — 3,300 rows in the two clean cells (`LN0`,`NN0`) and 99,000 in the two noisy cells (`LNN`,`NNN`). Sum: `2×16,500 + 2×495,000 + 2×3,300 + 2×99,000 = 1,227,600`, matching the boxed total exactly. Full breakdown in Appendix K (§153).

---

# 93. Why Phase 6 was computationally expensive

The linear estimators are relatively inexpensive.

The primary computational cost comes from exhaustive nonlinear inversion.

For one observation, nonlinear inversion evaluates all 44 candidate leak nodes.

For each candidate, it solves

\[
\hat q_j
=
\arg\min_q
\|
\mathbf{y}
-
f_{\mathrm{NL}}(q\mathbf{e}_j)
\|^2.
\]

Each scalar objective evaluation requires a full nonlinear hydraulic simulation.

This repeated process across:

- candidates,
- states,
- magnitudes,
- noise replicates,
- nonlinear-inversion cells,

produces approximately 168 million hydraulic solves.

---

# 94. Streaming architecture

The first full-run implementation accumulated approximately 1.2 million row dictionaries in memory.

Projected memory use exceeded the available memory budget.

The run was stopped early.

Persistence was changed so completed work units stream directly to disk.

The streamed output was verified against the original accumulate-then-write pathway.

Scientific outputs remained bitwise equivalent on shared columns.

This was an execution architecture change, not an experimental-method change.

> **▸ Implementation.** `_run_unit` now returns a `pd.DataFrame` (already sorted) rather than a `list[dict]`; `sweep()` appends each unit's frame to the output `.csv.gz` immediately (`mode="w"` on the first unit, `mode="a"` thereafter, gzip with `mtime=0` for byte-reproducible compression), so nothing beyond one work unit's rows is ever held in the parent process at once. The streamed output was verified against the pre-streaming accumulate-then-write path via `pd.testing.assert_frame_equal(..., check_exact=True)` on the shared columns and found bitwise identical, in addition to the cross-worker-count determinism check in §82's enrichment.

---

# 95. Full-run control verification

At full scale:

- clean cells contain identical case sets,
- noisy cells contain identical case sets,
- noise is bitwise identical across paired noisy cells,
- parameter mismatch remains absent,
- `LL0` reproduces Phase 2B exactly,
- `NN0` reproduces Phase 3 exactly.

Thus the full matrix preserves the intended factorial controls.

> **▸ Implementation.** `tables/phase6/case_identity_check.csv`: the four clean cells share one set of 3,300 `(state, node, magnitude, replicate)` keys, the four noisy cells one set of 99,000. `tables/phase6/noise_pairing_check.csv`: 99,000 rows, `bitwise_identical_across_cells = True` on all of them, `99,000` distinct noise norms (so pairing is not achieved by handing every case the same draw). `tables/phase6/phase_reproduction_check.csv`: at full scale — not the 3-state pilot — `LL0` reproduces Phase 2B's nearest-signature and oracle scores with **`max_score_max_abs_diff = 0.0`** exactly (the pilot's `1.1×10⁻¹³` was decimal-precision noise from the reference CSV's own write-out, resolved by using the full-precision comparison), and `NN0` reproduces Phase 3 with **`best_relative_residual_max_abs_diff = 0.0`** and **`true_node_relative_residual_max_abs_diff = 0.0`**.

---

# 96. Main scientific question 1 — effect of measurement noise

The isolated noise effect is

\[
LL0
\rightarrow
LLN.
\]

Using degeneracy-aware accuracy:

| Estimator | `LL0` | `LLN` | Change |
|---|---:|---:|---:|
| Nearest Signature | 1.0000 | 0.5383 | **−0.4617** |
| Oracle | 1.0000 | 0.6760 | −0.3240 |
| LASSO | 0.4621 | 0.3051 | −0.1571 |
| NNLS/BVLS | 0.4500 | 0.3036 | −0.1464 |
| Ridge | 0.3864 | 0.2843 | −0.1021 |

For the strongest linear estimator, measurement noise alone costs approximately

\[
\boxed{
46.2\text{ percentage points}
}
\]

of degeneracy-aware accuracy.

---

# 97. Main scientific question 2 — effect of hydraulic linearisation

The isolated linearisation effect is

\[
LL0
\rightarrow
NL0.
\]

Degeneracy-aware results:

| Estimator | `LL0` | `NL0` | Change |
|---|---:|---:|---:|
| Oracle | 1.0000 | 0.3003 | **−0.6997** |
| Nearest Signature | 1.0000 | 0.6312 | **−0.3688** |
| NNLS/BVLS | 0.4500 | 0.2967 | −0.1533 |
| LASSO | 0.4621 | 0.3500 | −0.1121 |
| Ridge | 0.3864 | 0.3864 | **0.0000** |

---

# 98. Why Oracle is extremely sensitive to linearisation

Oracle fixes leak magnitude to the true value.

Under exact linear data,

\[
\mathbf{y}
=
q\mathbf{a}_j,
\]

this is ideal.

But under nonlinear truth,

\[
\mathbf{y}
=
f_{\mathrm{NL}}(q\mathbf{e}_j),
\]

the observation is not exactly equal to

\[
q\mathbf{a}_j.
\]

Oracle cannot adjust amplitude to compensate.

Thus the full linearisation discrepancy appears directly in its candidate residuals.

Nearest Signature profiles the magnitude independently and is therefore more robust to amplitude distortion.

---

# 99. Why Ridge appears linearisation-invariant

Ridge produced exactly the same per-case correctness in `LL0` and `NL0`.

Its degeneracy-aware accuracy remained

\[
0.3864.
\]

The study found that much of the nonlinear difference behaves like systematic amplitude inflation along the true signature direction.

The median ratio

\[
\frac{
\|\mathbf{y}_{\mathrm{NL}}\|
}{
\|\mathbf{y}_{\mathrm{L}}\|
}
\]

was approximately

\[
1.053.
\]

Ridge's dense linear coefficient pattern can therefore be scaled without changing which coefficient is ranked highest.

This invariance is not evidence that Ridge is good.

Its accuracy is simply poor in both conditions.

---

# 100. Noise versus linearisation

For Nearest Signature:

\[
\Delta_{\mathrm{noise}}
=
-0.4617,
\]

while

\[
\Delta_{\mathrm{linearisation}}
=
-0.3688.
\]

Thus:

\[
\boxed{
\text{noise damages localisation more than linearisation for the leading estimator}
}
\]

despite the raw hydraulic linearisation residual being numerically larger than the measurement noise.

This is an important distinction between:

- signal-space error magnitude,
- localisation-ranking impact.

---

# 101. Combined realistic degradation

For Nearest Signature:

\[
LL0
=
1.0000,
\]

while

\[
NLN
=
0.4433.
\]

Therefore:

\[
\Delta_{\mathrm{combined}}
=
-0.5567.
\]

The individual losses do not add linearly.

If they did,

\[
-0.4617
-
0.3688
=
-0.8305.
\]

Observed:

\[
-0.5567.
\]

Thus the effects are strongly sub-additive.

Once one error source has already destroyed the ranking for a case, the other has less additional accuracy left to destroy.

---

# 102. Primary nonlinear benefit — clean data

The clean controlled comparison is:

\[
\text{Nearest Signature on NL0}
\]

versus

\[
\text{nonlinear one-sparse on NN0}.
\]

Both estimators:

- assume one leak,
- search all 44 nodes,
- profile magnitude,
- see identical nonlinear observations.

Degeneracy-aware accuracy:

\[
0.6312
\rightarrow
1.0000.
\]

Improvement:

\[
\boxed{
+0.3688
}
\]

with 95% confidence interval approximately

\[
[+0.3527,+0.3858].
\]

Thus nonlinear inversion completely recovers the clean linearisation penalty in this matched setting.

---

# 103. Primary nonlinear benefit — noisy data

The realistic comparison is:

\[
\text{Nearest Signature on NLN}
\]

versus

\[
\text{nonlinear one-sparse on NNN}.
\]

Both see identical noisy nonlinear observations.

Degeneracy-aware accuracy:

\[
0.4433
\rightarrow
0.5789.
\]

Improvement:

\[
\boxed{
+0.1356
}
\]

with 95% CI approximately

\[
[+0.1329,+0.1382].
\]

Thus full nonlinear inversion provides a substantial improvement under noise, but only around one-third of its clean-data advantage survives.

---

# 104. Case-level nonlinear comparison

On clean nonlinear observations:

- nonlinear correct / linear wrong:

\[
927
\]

cases,

- linear correct / nonlinear wrong:

\[
71.
\]

On noisy nonlinear observations:

- nonlinear correct / linear wrong:

\[
13,963,
\]

- linear correct / nonlinear wrong:

\[
5,069.
\]

Thus the mean improvement reflects a large case-level asymmetry rather than a small average shift.

---

# 105. Where the nonlinear improvement occurs

The realistic candidate-tier results are:

| Tier | `NLN` Nearest Signature | `NNN` nonlinear |
|---|---:|---:|
| Separable | 0.9865 | 0.9839 |
| Noise-equivalent | 0.3791 | 0.4718 |
| Structural-equivalent, degeneracy-aware | 0.3627 | 0.6373 |

The five separable candidates are already almost perfectly localised by both methods.

Therefore:

\[
\boxed{
\text{the nonlinear advantage is concentrated on difficult candidates}
}
\]

rather than easy ones.

---

# 106. Interpretation of the separable tier

On the five clearly separable candidates,

\[
\text{accuracy}>0.98
\]

for both the linear and nonlinear one-sparse methods under realistic noise.

Thus for easy, highly observable leaks:

> linearisation is not practically limiting localisation.

The pressure signatures are sufficiently distinct that both models identify the correct region.

---

# 107. Interpretation of the noise-equivalent tier

Phase 3 proved these candidates can be recovered perfectly without noise.

Under realistic noise they fall substantially.

Therefore the dominant mechanism for these candidates is:

\[
\boxed{
\text{measurement-noise-limited distinguishability}
}
\]

not structural non-identifiability.

---

# 108. Interpretation of structural classes under noise

Within structural classes, raw exact localisation remains fundamentally impossible.

Degeneracy-aware scoring asks only whether the correct structural class was recovered.

Nonlinear inversion substantially improves recovery of the correct structural class under noisy nonlinear observations.

Thus nonlinear inversion helps identify the correct **indistinguishable region**, even though it cannot identify the exact member inside that region.

---

# 109. Best linear estimator under realistic conditions

Under `NLN`, the full 25-state results are:

| Estimator | Exact | Degeneracy-aware | Singleton | Separable | Within 2 hops | Median rank | Top-5 recall |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Nearest Signature** | **0.3874** | **0.4433** | **0.4771** | **0.9865** | **0.8148** | **2** | **0.797** |
| Ridge | 0.2091 | 0.2913 | 0.2007 | 0.5908 | 0.6801 | 3 | 0.720 |
| Oracle | 0.2356 | 0.2739 | 0.2812 | 0.6195 | 0.6072 | 4 | 0.571 |
| LASSO | 0.2153 | 0.2722 | 0.2321 | 0.5496 | 0.7037 | 14 | 0.362 |
| NNLS/BVLS | 0.2166 | 0.2693 | 0.2376 | 0.5449 | 0.6932 | 12 | 0.398 |

Nearest Signature wins every reported realistic metric.

---

# 110. Why Nearest Signature is the strongest linear baseline

Nearest Signature has several methodological advantages.

## 110.1 Correct support model

The study assumes one leak.

Nearest Signature evaluates one candidate at a time.

---

## 110.2 Scale invariance

The score normalises candidate-column magnitude.

This prevents the four-order-of-magnitude column-norm bias seen in raw NNLS.

---

## 110.3 Magnitude profiling

The leak magnitude is optimised out analytically.

Thus the estimator does not require magnitude to be known.

---

## 110.4 No iterative coefficient solve

The estimator avoids non-unique multi-coefficient optimisation.

---

## 110.5 Strong realistic performance

Under nonlinear noisy truth it outperforms:

- Oracle,
- Ridge,
- LASSO,
- NNLS/BVLS,

on every headline metric.

---

# 111. Final NNLS scaling experiment

A targeted Phase 6 scaling arm compared raw and unit-normalised columns.

Using the repaired BVLS route:

| Cell | Raw | Unit | Unit − raw |
|---|---:|---:|---:|
| `LL0` | 0.3218 | 0.3915 | +0.0697 |
| `NL0` | 0.2479 | 0.2970 | +0.0491 |
| `LLN` | 0.2304 | 0.2257 | −0.0047 |
| `NLN` | 0.2166 | 0.2146 | −0.0020 |

Thus unit scaling improves clean-data selection modestly but provides no localisation advantage under noise.

---

# 112. Final NNLS scaling conclusion

\[
\boxed{
\text{unit scaling does not solve NNLS/BVLS localisation under realistic conditions}
}
\]

It continues to alter support shape and algorithmic selection, but the clean-data accuracy advantage disappears under measurement noise.

Therefore scaling is not a practical resolution of the estimator's non-identifiability.

> **▸ Implementation.** `run_point_estimation_matrix.py --full --cells LL0,LLN,NL0,NLN --column-scaling unit --phase phase6_scaling_unit` — the four linear-inversion cells only (no nonlinear-inversion cell has a scaling axis), `ridge_alpha_relative = FROZEN_RIDGE_ALPHA_RELATIVE["unit"] = 1e-6`, `lasso_alpha = FROZEN_LASSO_ALPHA["unit"] = 1e-6` (both re-selected *once*, historically, on the design partition for the unit-scaling mode — not re-selected here). Output: `raw/phase6_scaling_unit/point_estimation_matrix_raw.csv.gz`, 1,023,000 rows, 70 seconds wall clock (linear estimators only, no hydraulic solves). `analyse_point_estimation_matrix.py::scaling_table` pivots the raw-vs-unit summaries side by side; mean support size also falls under unit scaling (`LL0` 4.08→3.83, `NL0` 3.72→3.41), so the effect on solution *shape* persists even where the effect on localisation accuracy does not.

---

# 113. Historical error-decomposition compatibility study

The previous project contained a frozen three-arm error-decomposition package.

Its clean-linear arm had reported suspiciously high NNLS/BVLS performance.

The frozen package was not modified.

Instead, the historical experiment was reproduced inside the new validation workstream.

The controlled change was:

\[
\text{Jacobian root tolerance}
:
10^{-9}
\rightarrow
10^{-14}.
\]

The historical state population and other experimental settings were preserved for compatibility.

> **▸ Implementation.** `scripts/benchmarks/run_error_decomposition_validated_jacobian.py`. It calls the *same* function that produced the frozen package (`run_error_decomposition_arms.run`), with `jacobian_root_tolerance=1e-14` and `fixed_hyperparameters=(1e-4, 1e-6)` (the frozen package's own ridge/lasso penalties, read from its `run_config.json` and pinned as constants so this reproduction cannot silently drift if the shared selection code changes) — nothing else in the call differs from the frozen run. The substitution is controlled, not assumed: `estimator_matrix_support.py::validated_all_node_jacobian`, at the *production* tolerance, reproduces `build_sensitivity`'s matrix **bitwise** (`max relative deviation 0.0`) on three sampled states, verified before this arm was trusted to isolate the tolerance alone. Frozen package location (untouched): `results/workstreams/point_vs_set_estimation_v1_errsplit/titahi_bay_gloaming_hill_n45_sensors12__repaired/`. Reproduction output: `.../phase6_error_decomposition/validated_jacobian/`, 1,347,750 rows, 186 seconds.

---

# 114. Historical clean-linear correction

For the historical `N3` clean-linear arm:

| Estimator | Legacy | Validated Jacobian | Change |
|---|---:|---:|---:|
| **NNLS/BVLS** | 0.8568 | **0.3244** | **−0.5324** |
| Oracle | 0.8548 | 0.8404 | −0.0144 |
| Nearest Signature | 0.8528 | 0.8559 | +0.0031 |
| Ridge | 0.2738 | 0.2728 | −0.0010 |
| LASSO | 0.3366 | 0.3343 | −0.0022 |

The NNLS/BVLS clean-linear result falls by approximately

\[
62\%.
\]

This confirms that the old NNLS/BVLS clean-linear accuracy was largely caused by numerical false separability in the Jacobian.

---

# 115. Historical decomposition reversal for NNLS/BVLS

The old NNLS/BVLS decomposition attributed approximately

\[
0.143
\]

of the error to ambiguity.

Under the validated Jacobian, ambiguity rises to approximately

\[
\boxed{0.676}.
\]

The previously dominant interpretation therefore reverses.

The previous statement that:

> structural ambiguity is not the binding constraint on this sensor set

is contradicted for the NNLS/BVLS clean-linear interpretation.

The historical NNLS/BVLS `N3` conclusion should be withdrawn.

> **▸ Correction (enrichment pass — see the integrity note at §0).** §116 states that "the nonlinear-truth and noisy historical arms also remain largely stable," and cites this to argue the withdrawal is confined to `N3`. That is true for four of the five estimators but **not** for NNLS/BVLS specifically, whose `N2` arm (nonlinear-clean generation, linear inversion — the historical analogue of this document's `NL0`) also moves substantially, for the identical mechanism: `N2`'s *inversion* still reads `A`, so a contaminated Jacobian contaminates every arm that inverts through it, not only the arm that also *generates* through it. The original claim is left in place above per §141; this is the correction.
>
> Full exact-accuracy comparison, all five estimators, all three historical arms (`tables/.../jacobian_compatibility_comparison.csv`):
>
> | Arm | Estimator | Legacy | Validated | Change | Relative |
> |---|---|---:|---:|---:|---:|
> | `N1` noisy nonlinear | lasso | 0.2176 | 0.2119 | −0.0056 | −2.6% |
> | `N1` | nearest signature | 0.3571 | 0.3570 | −0.0002 | −0.04% |
> | `N1` | **nnls_bvls** | 0.2153 | 0.2101 | −0.0052 | −2.4% |
> | `N1` | oracle | 0.2276 | 0.2271 | −0.0006 | −0.2% |
> | `N1` | ridge | 0.1993 | 0.1985 | −0.0008 | −0.4% |
> | `N2` nonlinear clean | lasso | 0.2738 | 0.2713 | −0.0025 | −0.9% |
> | `N2` | nearest signature | 0.5199 | 0.5166 | −0.0033 | −0.6% |
> | `N2` | **nnls_bvls** | **0.3302** | **0.2558** | **−0.0745** | **−22.5%** |
> | `N2` | oracle | 0.2504 | 0.2507 | +0.0003 | +0.1% |
> | `N2` | ridge | 0.2541 | 0.2534 | −0.0007 | −0.3% |
> | `N3` clean linear | lasso | 0.3366 | 0.3343 | −0.0022 | −0.7% |
> | `N3` | nearest signature | 0.8528 | 0.8559 | +0.0031 | +0.4% |
> | `N3` | **nnls_bvls** | **0.8568** | **0.3244** | **−0.5324** | **−62.1%** |
> | `N3` | oracle | 0.8548 | 0.8404 | −0.0144 | −1.7% |
> | `N3` | ridge | 0.2738 | 0.2728 | −0.0010 | −0.4% |
>
> On `N1` every estimator's change is under 3% relative — the "largely stable" claim is fully supported there. On `N2` four estimators move by under 1% while NNLS/BVLS moves by **22.5%** — nearly a quarter of its accuracy was itself a Jacobian artefact, not a `N3`-only phenomenon. The corrected reading: *the historical NNLS/BVLS interpretation is unsound across every arm that inverts through the contaminated Jacobian (both `N2` and `N3`), while the noisy `N1` arm and all four other estimators are essentially unaffected by the correction.*

---

# 116. Which historical results survive?

The correction is not a rejection of the entire historical workstream.

Nearest Signature changes only minimally.

The noisy (`N1`) historical arm remains largely stable for every estimator,
including NNLS/BVLS. The nonlinear-truth arms do not remain uniformly
stable: `N2` is largely stable for four of the five estimators, but not for
NNLS/BVLS, whose `N2` accuracy is itself substantially inflated by the same
contaminated-Jacobian mechanism as `N3` (§115's correction above) — both
arms invert through `A`, so both carry the artefact.

Thus the more defensible conclusion is:

> The historical NNLS/BVLS interpretation is invalid across both arms that invert through the contaminated Jacobian (`N2` and `N3`), while the noisy `N1` arm and the main nonlinear/noisy conclusions for the other four estimators, including the strength of Nearest Signature, largely survive.

---

# 117. Second above-ceiling issue — linear tie contract

After correcting the Jacobian, historical Nearest Signature still remained slightly above the raw structural ceiling.

This is caused by a separate mechanism.

The linear tie resolver recognises only **exact floating-point equality**.

Structural twins at the validated hydraulic tolerance may differ at approximately

\[
10^{-13}.
\]

These differences are physically meaningless but not bitwise equal.

Therefore the linear ranking procedure can produce a deterministic ordering between structurally equivalent candidates.

---

# 118. Why the historical tie issue is amplified

The historical experiment replicates the same deterministic clean observation many times.

If the same tiny floating-point ordering is used for each replicate, the bias is repeated rather than averaged.

This produces a structural-class hit rate above the expected uniform tie value.

This issue is independent of the Jacobian-tolerance defect.

---

# 119. Why the tie contract was not changed mid-study

The nonlinear estimator already uses a relative-tolerance tie-block approach.

Changing the linear estimator tie contract during the completed validation study would alter large portions of the already validated evidence package.

Therefore the issue was:

- identified,
- measured,
- documented,

but not retroactively repaired.

Recommended future linear ranking should use a numerically calibrated relative tie tolerance rather than strict equality.

---

# 120. `locked_test_01`

One state requires special discussion.

Its baseline hydraulic solution is numerically excellent.

However, one Jacobian perturbation remains poor even at the validated tolerance.

For `locked_test_01`:

\[
\text{worst Jacobian relative continuity}
\approx
5.4\times10^{-4}.
\]

The corresponding structural-twin sensor gap is approximately

\[
1.8\times10^{-3}.
\]

This is many orders of magnitude larger than the other validated states.

Therefore a hydraulically valid baseline does not guarantee a valid sensitivity Jacobian.

> **▸ Implementation — exact figures.** `jacobian_max_relative_continuity = 5.365696525959133×10⁻⁴` and `structural_twin_max_relative_gap = 1.8140213379424389×10⁻³`, on column 3 specifically (`jacobian_unacceptable_columns = "3"`) — read from `phase6_run_manifest.json["jacobian_contamination"]`, tightening the "approximately" figures above to the exact manifest values. This is precisely the column the *frozen* state generator (`build_sensitivity` at the production `root_tolerance=1e-9`) also failed on — `"RuntimeError: Hydraulic solve did not converge for sensitivity column 3"` — but the state's failure mode changed rather than disappeared under the validated tolerance: at `1e-9` the whole build raised; at `1e-14` it *completes*, silently, with one column resting on a solve whose continuity residual is 1.5% of that state's total demand. The eight-cell runner detects this and logs it — `[phase6] WARNING locked_test_01: Jacobian columns 3 rest on solves with relative continuity 5.37e-04; structural-twin gap is 1.81e-03` — via `experiment_matrix.py::structural_twin_gap(A, sensor_nodes)`, which computes the largest relative gap between columns that §17's structural equivalence says must be identical, using the six hard-coded classes rather than a freshly re-derived graph (the graph is not available at that call site). Sound-state comparison: the other 24 states' worst structural-twin gap ranges `6.4×10⁻¹⁴` to `3.3×10⁻¹³` — this state is roughly **ten orders of magnitude** worse than the next-worst sound state, and **four orders worse** than the `2.5×10⁻⁸` production-tolerance artefact §13–15 calls blocking.

---

# 121. State-population robustness

Despite the `locked_test_01` Jacobian issue, including or excluding this state has negligible effect on the study conclusions.

Maximum accuracy differences relative to the full 25-state results were approximately:

- 24-state hydraulically/Jacobian-sound population:

\[
0.0027,
\]

- 23-state frozen-compatible population:

\[
0.0051.
\]

Thus the main scientific conclusions are robust to the state-population choice.

---

# 122. Recommended state-population interpretation

The archived Phase 6 headline numbers were produced on all 25 attempted states.

For final scientific presentation, it is reasonable to distinguish:

1. **25 attempted states** — complete archived experiment,
2. **24 Jacobian-valid states** — cleanest new-study population,
3. **23 frozen-compatible states** — historical comparison population.

No rerun is required because all three populations can be derived from the same persisted results.

> **▸ Implementation.** `estimator_matrix_support.py::HISTORICAL_STATE_IDS` (23 entries) is read off the frozen benchmark's own `states.csv`, not hand-typed independently — a contract test (`test_the_frozen_state_set_matches_the_benchmarks_own_states_table`) asserts the two agree. `REINSTATED_STATE_ID = "locked_test_01"`; `REINSTATEMENT_NOTE` is a stored string recording the rationale verbatim in every manifest that carries it. `analyse_point_estimation_matrix.py::state_populations(raw)` derives all three sets — `all_states` (25), `frozen_compatible` (`present ∩ HISTORICAL_STATE_IDS`, 23, no `base`), `hydraulically_sound` (`present − {"locked_test_01"}`, 24) — from the one raw table by set membership, which is what makes "no rerun required" a code property and not just a claim. Full state list in Appendix E (§147).

---

# 123. Statistical methodology

Important pairwise differences were evaluated using paired comparisons.

Because corresponding cells share:

- hydraulic state,
- leak node,
- magnitude,
- replicate,
- measurement-noise vector,

the experiment supports paired rather than independent statistical inference.

Bootstrap confidence intervals were used for key accuracy differences.

This improves precision because variation common to both methods is cancelled by pairing.

> **▸ Implementation.** `analyse_point_estimation_matrix.py::paired_bootstrap(differences)` — a percentile bootstrap over **cases**, `np.random.default_rng(BOOTSTRAP_SEED).integers(0, size, size)` resampled `BOOTSTRAP_RESAMPLES = 4000` times, `BOOTSTRAP_SEED = 20260828`, interval taken as the 2.5th/97.5th percentile of the resampled means. `paired_frame(raw, cell_a, method_a, cell_b, method_b)` asserts the two arms' case-index sets are `.equals()` before any comparison is made — a `RuntimeError` if not, rather than a silently misaligned join.
>
> **▸ Enrichment — a subtlety not in this document's original text.** Accuracy-type deltas (mean over cases) and the two median-type metrics this document also reports (median graph distance, median true-node rank) need *different* bootstrap constructions, and conflating them was an error caught and fixed mid-workstream: a mean of per-case differences is not a difference of medians, and the two disagree in general (constructed example: per-case differences all `+1`, but `median(after) − median(before) = 0`, not `1`). `paired_median_bootstrap(before, after)` resamples the *case index* once per draw and recomputes `median(after[pick]) − median(before[pick])` — still paired, but the correct estimand for a `delta` reported as `summary_b − summary_a` under `np.median`. Every row of `paired_error_decomposition.csv` and `one_sparse_comparison.csv` carries a `ci_estimand` column (`"mean paired difference"` or `"difference of medians"`) so this is never ambiguous downstream.

---

# 124. Key confidence intervals

For the primary nonlinear benefit:

### Clean nonlinear observations

\[
\Delta
=
+0.3688
\]

degeneracy-aware accuracy,

95% CI approximately

\[
[+0.3527,+0.3858].
\]

### Noisy nonlinear observations

\[
\Delta
=
+0.1356,
\]

95% CI approximately

\[
[+0.1329,+0.1382].
\]

These intervals provide strong evidence that the nonlinear advantage is not a random result of particular leak cases.

---

# 125. Main failure-mechanism taxonomy

The investigation supports a five-part taxonomy.

## 125.1 Structural non-identifiability

Cause:

\[
\text{network topology + sensor placement}.
\]

Example:

\[
\{1,5\}.
\]

Cannot be solved by a better inverse algorithm alone.

---

## 125.2 Noise-limited distinguishability

Cause:

\[
\text{candidate-response separation}
\lesssim
\text{measurement noise}.
\]

Can potentially improve with better instrumentation or additional sensors.

---

## 125.3 Hydraulic linearisation error

Cause:

\[
f_{\mathrm{NL}}(q\mathbf{e}_j)
\neq
q\mathbf{a}_j.
\]

Grows strongly with leak magnitude.

Can be removed by full nonlinear inversion.

---

## 125.4 Estimator-objective geometry

Examples:

- NNLS non-unique optimal faces,
- LASSO non-unique penalised optima,
- Ridge dense \(\ell_2\) solutions.

The solver can be correct while the point estimate remains poor.

---

## 125.5 Numerical implementation defects

Examples discovered in this workstream:

- loose Jacobian hydraulic tolerance,
- absolute continuity acceptance criterion,
- pessimistic MINPACK success flag,
- nonlinear boundary-optimum failure,
- unbounded nonlinear magnitude search,
- raw SciPy NNLS convergence failures,
- historical LASSO KKT failures,
- exact-only linear tie handling.

These must not be confused with physical or estimator limitations.

---

# 126. Final answer to the research questions

## 126.1 Are the forward models numerically trustworthy?

Yes, under the validated study-level configuration and acceptance criteria.

However, the original production hydraulic acceptance logic was shown to be unsuitable for this validation application.

---

## 126.2 Is the sensitivity matrix trustworthy?

Yes, when constructed with:

\[
\epsilon=10^{-5}
\]

forward difference and approximately

\[
\texttt{root\_tolerance}=10^{-14},
\]

subject to state-level Jacobian QA.

The legacy \(10^{-9}\) tolerance can manufacture false candidate separability.

---

## 126.3 Are there physically indistinguishable leak locations?

Yes.

Six structural equivalence classes fold 13 of the 44 candidates.

These are independently supported by graph topology, nonlinear cross-fit, and nonlinear inverse tie sets.

---

## 126.4 Does Nearest Signature solve its stated problem correctly?

Yes.

It is exactly reproducible and mathematically equivalent to linear one-sparse profile least squares.

---

## 126.5 Does the Oracle solve its stated problem correctly?

Yes.

But knowledge of the true leak magnitude does not help in ideal linear conditions and makes the method highly sensitive to nonlinear model mismatch.

---

## 126.6 Is NNLS/BVLS incorrect?

Not generally.

The dominant issue is not solver correctness.

The dominant issue is that the objective often has a high-dimensional set of equally optimal solutions.

Only 8 of 44 candidates correspond to unique NNLS solutions.

---

## 126.7 Does NNLS unit scaling solve the problem?

No.

It changes algorithmic selection among valid optima and modestly improves clean-data performance for the repaired route, but provides essentially no benefit under noise.

---

## 126.8 Is Ridge correct?

At its selected hyperparameter, yes numerically.

Its poor localisation is primarily a consequence of dense \(\ell_2\)-regularised coefficient solutions.

---

## 126.9 Is LASSO correct?

The repaired route is KKT-valid.

The historical `v1` route was not.

Even the repaired route exhibits non-unique support/top-1 behaviour under different starts.

---

## 126.10 Does full nonlinear inversion work?

Yes.

In matched noise-free conditions,

\[
\text{degeneracy-aware accuracy}=1.0000
\]

and magnitude recovery is essentially exact.

---

## 126.11 Does nonlinear inversion help under realistic noise?

Yes.

Degeneracy-aware accuracy improves from

\[
0.4433
\]

for linear one-sparse Nearest Signature to

\[
0.5789
\]

for nonlinear one-sparse inversion.

The improvement is approximately

\[
13.6
\]

percentage points.

---

## 126.12 Where does nonlinear inversion help?

Primarily on:

- noise-equivalent candidates,
- structurally ambiguous candidate classes.

It provides almost no benefit on the five clearly separable candidates because the linear method is already near-perfect there.

---

## 126.13 Which linear point estimator is best?

Nearest Signature.

Under realistic `NLN` conditions it wins every headline metric.

---

## 126.14 What is the largest practical limitation?

For the best linear estimator, measurement noise causes a larger localisation-performance loss than linearisation.

The realistic problem is therefore strongly noise-limited.

---

# 127. Final scientific interpretation

The project should not be summarised as:

> “The nonlinear model is better than the linear model.”

That is too simplistic.

The complete conclusion is:

> The linear sensitivity approximation introduces a substantial localisation penalty, especially as leak magnitude increases, and exhaustive nonlinear inversion can recover that loss when measurements are clean. Under realistic pressure noise the nonlinear advantage remains statistically and practically significant, but measurement noise becomes the dominant limitation. Clearly separable leaks are localised nearly perfectly by both approaches; the remaining difficulty is concentrated among weakly observable, noise-equivalent and structurally indistinguishable candidates.

---

# 128. Final interpretation of Nearest Signature

Nearest Signature emerged as the strongest linear estimator because it matches the assumed point-estimation structure particularly well.

It:

- assumes one active location at a time,
- profiles magnitude,
- ignores irrelevant signature amplitude scaling,
- avoids multi-node coefficient non-uniqueness,
- requires no iterative optimisation,
- and performs best under nonlinear noisy truth.

It should therefore be treated as a principled baseline rather than merely an empirically successful heuristic.

---

# 129. Final interpretation of nonlinear inversion

The exhaustive nonlinear estimator provides the cleanest high-fidelity point-estimation reference.

Its strengths are:

- full nonlinear hydraulic physics,
- one-leak support matched to the problem,
- exhaustive candidate search,
- direct magnitude recovery,
- no dependence on a linear shortlist.

Its weakness is computational cost.

The Phase 6 experiment required approximately

\[
168
\]

million hydraulic solves.

Thus exhaustive nonlinear inversion is scientifically valuable as a reference but potentially expensive for larger operational networks.

---

# 130. Practical computational implication

A practical deployment could use a two-stage procedure:

1. fast linear candidate screening,
2. nonlinear refinement of a small shortlist.

However, this workstream intentionally did **not** use such a shortlist for the nonlinear benchmark because doing so would make nonlinear performance conditional on the linear estimator.

The exhaustive benchmark was necessary to answer the scientific question cleanly.

---

# 131. Historical research corrections

The investigation requires several earlier statements to be updated.

## Withdraw

Any interpretation that uses the historical clean-linear NNLS/BVLS accuracy as evidence that structural ambiguity is unimportant.

That result was largely a Jacobian numerical artefact.

---

## Retain

The conclusion that Nearest Signature is the strongest practical linear point estimator.

The final nonlinear/noisy experiment strengthens rather than weakens this conclusion.

---

## Retain with qualification

The historical nonlinear/noisy error-decomposition findings.

They remain largely stable under the validated Jacobian.

---

## Document

The linear strict-equality tie contract can produce small above-ceiling artefacts and should use numerical-tolerance tie blocks in future studies.

---

# 132. Research limitations

The conclusions are specific to the current study design.

Important limitations include:

1. one simultaneous leak,
2. one network topology,
3. one 12-sensor configuration,
4. steady-state hydraulics,
5. isotropic Gaussian pressure noise,
6. fixed noise standard deviation,
7. no parameter mismatch in the core eight-cell matrix,
8. leak magnitudes restricted to the three study fractions,
9. candidate leaks located at network nodes,
10. exhaustive nonlinear computation affordable only because the candidate set contains 44 nodes.

These are not errors in the study.

They define its scope.

---

# 133. Questions deliberately left outside this workstream

The following would constitute new research rather than unfinished validation:

- multiple simultaneous leaks,
- dynamic/transient hydraulics,
- alternative sensor layouts,
- additional sensor budgets,
- alternative noise levels,
- correlated or heteroscedastic noise,
- model parameter mismatch,
- pipe-interior leak locations,
- scalable nonlinear candidate screening,
- Bayesian uncertainty quantification,
- learned surrogate hydraulic models,
- larger network scaling studies.

The current workstream does not need these to answer its original research questions.

---

# 134. Reproducibility

The final workstream contains:

- implementation-audit documentation,
- correctness-validation documentation,
- experiment-matrix specification,
- pilot results,
- final Phase 6 results,
- raw output tables,
- derived metric tables,
- source tables for figures,
- reproducibility manifests,
- tests for experiment semantics and estimator correctness.

The completed suite reports:

\[
\boxed{
493\text{ passing tests}
}
\]

with

\[
21
\]

pre-existing unrelated failures unchanged.

Frozen historical result packages were left untouched.

> **▸ Implementation.** Confirmed by re-running the full unrelated suite after every code change in this workstream: `pytest tests/ --ignore=tests/test_scenario_demand_units.py` (the ignored module fails at *collection*, pre-existing and unrelated — `ModuleNotFoundError: No module named 'generate_scenario_from_real'`) → **493 passed, 11 skipped, 21 failed**, the 21 failures confirmed pre-existing by stashing this workstream's changes and re-running the identical failing modules, which reproduced the identical 21 failures against `main`. `git status` on every frozen package directory (`point_vs_set_estimation_v1*`, `point_vs_set_estimation_synthesis_figures_v1`) returns clean throughout.

---

# 135. Final experiment scale

The final evidence package contains approximately:

- 56 figures,
- 85 tables,
- 1,227,600 core matrix rows,
- 1,023,000 scaling-arm rows,
- 1,347,750 compatibility-arm rows,
- 167.9 million core hydraulic solves.

> **▸ Implementation.** Figure count verified directly rather than merely asserted: `find plots -name '*.png' | wc -l` returns exactly **56** — 27 new Phase 6/7 figures (`p6_fig01`–`p6_fig12`, several multiplied across estimators/metrics/tiers) plus 29 carried from Phases 1–3 (`correctness/` 5, `linearisation/` 1, `phase2b/` 15, `phase3/` 8), confirming the count independently of the number quoted in the text. Table count (`find tables -name '*.csv*' | wc -l`): **85**, across seven table directories (`phase2b`, `phase3`, `phase3_addendum`, `phase5`, `phase6`, `phase6_scaling_unit`, `phase7`).

This scale is important because the final conclusions are not based on a small illustrative pilot.

They are supported across:

- many hydraulic states,
- all candidate nodes,
- all three study magnitudes,
- paired noise replicates.

---

# 136. Main figures to retain for the final report

The full evidence package contains many diagnostic figures.

The final project report should probably prioritise a much smaller number.

Recommended core figures:

## Figure A — eight-cell conceptual matrix

Show the experiment design and the error source isolated by each transition.

---

## Figure B — linear-estimator comparison in `NLN`

Compare:

- Nearest Signature,
- Oracle,
- Ridge,
- LASSO,
- NNLS/BVLS.

Use degeneracy-aware accuracy and perhaps median rank/within-2-hop as companion metrics.

---

## Figure C — linear versus nonlinear one-sparse inversion

Compare:

\[
NL0\text{ Nearest Signature}
\leftrightarrow
NN0\text{ nonlinear}
\]

and

\[
NLN\text{ Nearest Signature}
\leftrightarrow
NNN\text{ nonlinear}.
\]

This is likely the most important model-fidelity figure.

---

## Figure D — error decomposition

Show:

\[
LLN-LL0
\]

for noise,

\[
NL0-LL0
\]

for linearisation,

\[
NLN-LL0
\]

for combined degradation,

and

\[
NNN-NLN
\]

for nonlinear-inversion recovery.

---

## Figure E — candidate-tier performance

Compare performance on:

- structural-equivalent,
- noise-equivalent,
- separable candidates.

This explains why the overall accuracy is not uniform across the network.

---

## Figure F — historical compatibility correction

Show the legacy versus validated-Jacobian `N3` results, especially the collapse of NNLS/BVLS from approximately

\[
0.8568
\]

to

\[
0.3244.
\]

---

# 137. Recommended final-report narrative

A concise report-level narrative could follow this sequence:

1. Sparse sensing creates intrinsic ambiguity.
2. Six structural equivalence classes were identified.
3. Numerical sensitivity construction must respect these invariants.
4. The legacy Jacobian tolerance created false separability.
5. Linear estimators were independently correctness-gated.
6. Nearest Signature best matches the one-leak problem.
7. NNLS/BVLS is largely non-identifiable despite solving its optimisation problem correctly.
8. A standalone nonlinear one-sparse estimator was built and independently validated.
9. A paired eight-cell experiment isolated noise and linearisation.
10. Noise costs more localisation accuracy than linearisation for Nearest Signature.
11. Full nonlinear inversion recovers the entire clean linearisation penalty.
12. Under noise, nonlinear inversion retains a meaningful 13.6-point degeneracy-aware advantage.
13. Both methods are near-perfect on clearly separable leaks.
14. The difficult cases are dominated by structural ambiguity and noise-limited observability.
15. The historical NNLS/BVLS interpretation must be withdrawn across both arms that invert through the contaminated Jacobian — nonlinear-clean (`N2`) as well as clean-linear (`N3`) — not the clean-linear arm alone.

---

# 138. One-paragraph final conclusion

This workstream independently validated the hydraulic sensitivity construction, the point-estimation algorithms, the structural identifiability limits of the sensor network, and a standalone exhaustive nonlinear estimator before comparing model performance. Six structural equivalence classes containing 13 of 44 candidate nodes were shown to be fundamentally indistinguishable under the current sensor configuration. A legacy hydraulic tolerance used when constructing the sensitivity matrix was found to introduce false numerical separability, substantially inflating historical NNLS/BVLS performance across every arm that inverts through it — clean-linear (`N3`, −62.1% corrected) most severely, but also nonlinear-clean (`N2`, −22.5% corrected), not the clean-linear arm alone. Correctness analysis further showed that NNLS/BVLS poor localisation is largely a consequence of non-unique optimal solution faces rather than solver failure. In the final paired eight-cell experiment, Nearest Signature was the strongest linear point estimator under nonlinear noisy truth, while exhaustive nonlinear one-sparse inversion improved degeneracy-aware accuracy from 0.4433 to 0.5789 under identical noisy observations. Measurement noise caused a larger localisation penalty than hydraulic linearisation for the leading estimator, despite linearisation producing the larger raw sensor-space error. The nonlinear advantage was concentrated on noise-equivalent and structurally ambiguous candidates, while both methods exceeded 0.98 accuracy on the five clearly separable candidates. The overall conclusion is therefore that full nonlinear inversion meaningfully improves difficult-case localisation, but the remaining realistic performance limit is primarily caused by sparse-sensor observability and measurement noise rather than by failure to model easily distinguishable leaks.

---

# 139. Workstream closure decision

The research questions defined for this point-estimation model-validation workstream have been answered.

The following are complete:

- sensitivity-model validation,
- structural identifiability analysis,
- linear-estimator correctness analysis,
- nonlinear-estimator correctness analysis,
- noise-versus-linearisation decomposition,
- nonlinear-versus-linear inversion comparison,
- NNLS scaling sensitivity,
- historical error-decomposition compatibility reproduction,
- numerical-defect audit,
- final result interpretation.

Therefore:

\[
\boxed{
\text{Point-Estimation Model Validation v1 is complete.}
}
\]

Additional experiments should be treated as new research questions rather than as necessary completion of this workstream.

---

# 140. Code-agent enrichment checklist

The next documentation pass should **not change the scientific conclusions** unless direct repository evidence contradicts this document.

Instead, use the repository to enrich this document with exact implementation-level provenance.

The code agent should add:

## A. Exact code references

For every major model or estimator, identify:

- module path,
- class/function name,
- relevant arguments,
- output fields,
- exact configuration constants.

Examples:

- hydraulic solver,
- sensitivity construction,
- Nearest Signature,
- Oracle,
- NNLS/BVLS,
- Ridge,
- LASSO,
- nonlinear estimator,
- tie handling,
- noise RNG,
- experiment-cell resolution.

---

## B. Exact equations as implemented

Where implementation conventions matter, add the exact repository objective rather than a generic mathematical form.

Especially verify:

- Ridge objective scaling,
- LASSO objective scaling,
- whitening conventions,
- magnitude units,
- hydraulic residual definitions.

---

## C. Exact result-source paths

For every table in this document, add its authoritative CSV/CSV.GZ source.

For every figure referenced, add:

- figure filename,
- source-table filename,
- short interpretation.

---

## D. Exact manifest/configuration values

Add:

- study seeds,
- tie-break seed,
- finite-difference scheme,
- \(\epsilon\),
- Jacobian hydraulic tolerance,
- nonlinear tie tolerance,
- nonlinear magnitude bound,
- Ridge hyperparameter,
- LASSO hyperparameter,
- worker count,
- number of replicates,
- state IDs.

---

## E. Exact state-population definitions

List:

- all 25 attempted states,
- the 24 Jacobian-valid population,
- the 23 frozen-compatible population,
- why each excluded state is excluded where applicable.

---

## F. Structural-class derivation

Add the exact graph criterion and code used to identify the six structural classes.

Where possible, include:

- attachment vertex,
- pendant component,
- sensor locations,
- reason the sensor response is invariant within each class.

---

## G. NNLS extreme-ray details

Add:

- exact LP formulation for `is_extreme_ray`,
- uniqueness LP formulation,
- face-dimension calculation,
- true-node mass-bound LP,
- representative null-space vectors.

---

## H. KKT conditions

For NNLS/BVLS and LASSO, document the exact KKT conditions checked by the validation code.

Include:

- primal feasibility,
- stationarity,
- complementary slackness,
- tolerance normalisation.

---

## I. Hydraulic acceptability derivation

Document exactly how:

\[
\text{relative continuity residual}
\]

is calculated.

Include:

- total-demand denominator,
- threshold,
- dense-sweep evidence,
- counts of acceptable/unacceptable solutions,
- retry logic.

---

## J. Nonlinear optimiser details

Add:

- primary SciPy optimiser,
- bounds,
- starting-value construction,
- fallback optimiser,
- stopping tolerances,
- tie-block construction,
- objective normalisation.

---

## K. Full Phase 6 dataset counts

Verify and tabulate exactly:

- core matrix rows,
- scaling-arm rows,
- compatibility-arm rows,
- hydraulic solve counts,
- per-cell case counts,
- per-estimator case counts.

---

## L. Statistical inference

Document the exact paired bootstrap implementation:

- resampling unit,
- number of bootstrap replicates,
- RNG seed,
- confidence-interval method.

---

## M. Historical package mapping

Map:

- historical `N1`,
- historical `N2`,
- historical `N3`

onto the corresponding new-generation/inversion/noise concepts.

State explicitly what was held constant in the validated-Jacobian reproduction.

---

## N. Known issues left intentionally unresolved

Create a final table containing:

| Issue | Status | Why not changed |
|---|---|---|
| strict-equality linear tie contract | documented | changing it would alter completed evidence package |
| `locked_test_01` Jacobian failure | documented / robustness-tested | negligible effect; population sensitivity retained |
| production `HydraulicSolver.converged` semantics | not changed | validation layer handles acceptability separately |
| exhaustive nonlinear computational cost | inherent | required for independent scientific benchmark |

---

# 141. Documentation integrity rule

When the code agent enriches this document:

> **Do not silently overwrite a historical result with a corrected result.**

Always preserve:

1. what the historical package reported,
2. what defect was found,
3. what the corrected experiment reports,
4. how the scientific interpretation changed.

The distinction between:

\[
\text{historical evidence}
\]

and

\[
\text{validated evidence}
\]

is itself an important part of this research.

---

# 142. Final research takeaway

The central lesson of the investigation is not simply that one algorithm outperformed another.

It is that leak-localisation performance must be interpreted through several distinct layers:

\[
\boxed{
\text{hydraulic physics}
}
\]

\[
\boxed{
\text{sensor observability}
}
\]

\[
\boxed{
\text{measurement noise}
}
\]

\[
\boxed{
\text{linearisation}
}
\]

\[
\boxed{
\text{inverse-objective geometry}
}
\]

\[
\boxed{
\text{numerical implementation}
}
\]

Only after validating and separating those layers was it possible to make a defensible comparison between the linear and nonlinear point-estimation approaches.

The final evidence shows that:

\[
\boxed{
\text{Nearest Signature is the strongest linear point estimator}
}
\]

and

\[
\boxed{
\text{full nonlinear one-sparse inversion provides a real and measurable improvement on difficult cases}
}
\]

while

\[
\boxed{
\text{measurement noise and sparse-sensor observability remain the dominant realistic limitations.}
}
\]

---

# 143. Appendix A — Exact code references

Answers checklist item A (§140). One row per major model or estimator: module path, class/function, and the configuration constants that pin its behaviour. All paths are relative to the repository root.

| Concept | Module | Class / function | Key constants |
|---|---|---|---|
| Hydraulic solver | `forward-model-refined/core/solver.py` | `HydraulicSolver.solve` | `root_tolerance` (default `1e-9`, unchanged), `tolerance=1e-3` |
| Hazen-Williams resistance | `forward-model-refined/core/solver.py` | `HeadLossModel.compute_resistance_coefficient` | — |
| Sensitivity matrix (production) | `forward-model-refined/core/sensitivity.py` | `SensitivityAnalyzer.compute_A` | `epsilon=1e-5`, `method="forward"` |
| Sensitivity matrix (this workstream) | `scripts/research_pipeline/model_validation.py` | `build_jacobian`, `HydraulicProbe` | `PRODUCTION_EPSILON=1e-5`, `PRODUCTION_SCHEME="forward"` (`estimator_validation.py`) |
| Structural equivalence | `scripts/research_pipeline/model_validation.py` | `structural_equivalence_classes`, `anchor_nodes`, `classes_from_representatives` | — |
| Validated / legacy Jacobian tolerance | `scripts/research_pipeline/estimator_validation.py` | `load_context` | `VALIDATED_ROOT_TOLERANCE=1e-14`, `LEGACY_ROOT_TOLERANCE=1e-9` |
| Nearest Signature | `scripts/research_pipeline/pilot_evaluation.py`; reproduced in `estimator_validation.py` | `localise_nearest_signature`; `nearest_signature_production` | `SENSOR_NOISE_SD=1e-4` |
| Oracle matched filter | `scripts/research_pipeline/point_set_estimation.py`; reproduced in `estimator_validation.py` | `_score_oracle_ml`; `oracle_matched_filter` | — |
| NNLS/BVLS (`v1`) | `scripts/research_pipeline/pilot_evaluation.py` | `localise_nnls` | fallback: BVLS on exception |
| NNLS/BVLS (`repaired`) | `scripts/research_pipeline/point_set_estimation.py` | `_score_nnls_bvls_exact` | `scipy.optimize.lsq_linear(method="bvls")` |
| NNLS optimal-face / extreme-ray analysis | `scripts/research_pipeline/estimator_validation.py` | `optimal_face`, `is_extreme_ray` | `RANK_RELATIVE_TOLERANCE=1e-9` |
| Ridge | `scripts/research_pipeline/point_set_estimation.py`; reference in `estimator_validation.py` | `_score_ridge`; `ridge_normal_equations`, `ridge_svd` | `FROZEN_RIDGE_ALPHA_RELATIVE={"raw":1e-4,"unit":1e-6}` |
| LASSO (`v1`) | `scripts/research_pipeline/point_set_estimation.py` | `_score_lasso` | `sklearn.linear_model.Lasso`, finite `max_iter` |
| LASSO (`repaired`) | `scripts/research_pipeline/point_set_estimation.py` | `_score_lasso_repaired` | `FROZEN_LASSO_ALPHA={"raw":1e-9,"unit":1e-6}`, `n_warm_start_failures` diagnostic |
| KKT checks (NNLS, LASSO) | `estimator_validation.py`; `point_set_estimation.py` | `nnls_optimality`; `lasso_kkt_violation` | `KKT_TOLERANCE=1e-6` (both modules) |
| Nonlinear one-sparse estimator | `scripts/research_pipeline/nonlinear_estimation.py` | `exhaustive_nonlinear_estimate`, `fit_candidate` | `NONLINEAR_TIE_TOLERANCE=1e-9`, `INNER_XTOL=INNER_FTOL=1e-15` |
| Nonlinear tie contract | `scripts/research_pipeline/nonlinear_estimation.py` | `rank_with_tie_blocks`, `tie_block_respects_classes` | — |
| Nonlinear magnitude bound | `scripts/benchmarks/run_nonlinear_estimator_validation.py` | — | `MAX_MAGNITUDE_MULTIPLE=10.0` |
| Boundary-optimum fallback | `scripts/research_pipeline/nonlinear_estimation.py` | `_bounded_fallback` | `BOUNDED_FALLBACK_STATUS=-2` |
| Hydraulic acceptability (validation-level) | `scripts/research_pipeline/experiment_matrix.py` | `make_validated_probe`, `jacobian_diagnostics` | `RELATIVE_CONTINUITY_TOLERANCE=1e-9` (`nonlinear_estimation.py`) |
| Eight-cell definitions | `scripts/research_pipeline/experiment_matrix.py` | `CellSpec`, `CELLS`, `resolve_cell` | — |
| Noise / tie RNG | `scripts/research_pipeline/experiment_matrix.py` | `noise_generator`, `tie_generator`, `state_seed`, `replicate_key` | `study_seed=20260814`, `tiebreak_seed=20260815` |
| Cell execution entry point | `scripts/research_pipeline/experiment_matrix.py` | `run_point_estimation_cell`, `run_case` | — |
| Runner / streaming / parallelism | `scripts/benchmarks/run_point_estimation_matrix.py` | `sweep`, `work_units`, `_run_unit` | `RAW_SORT_KEYS` |
| State population definitions | `scripts/research_pipeline/estimator_matrix_support.py` | `HISTORICAL_STATE_IDS`, `full_state_ids`, `validated_all_node_jacobian` | `REINSTATED_STATE_ID="locked_test_01"` |
| Phase 6/7 analysis | `scripts/benchmarks/analyse_point_estimation_matrix.py` | `state_populations`, `paired_bootstrap`, `paired_median_bootstrap`, `robustness_table`, `scaling_table` | `BOOTSTRAP_RESAMPLES=4000`, `BOOTSTRAP_SEED=20260828` |
| Historical-Jacobian compatibility arm | `scripts/benchmarks/run_error_decomposition_validated_jacobian.py` | `run`, `compare_packages`, `decomposition` | frozen `(1e-4, 1e-6)` |
| Phase 3 repair regression | `scripts/benchmarks/run_phase3_repair_regression.py` | `compare_summaries`, `compare_estimates`, `compare_fits` | `METRIC_TOLERANCE=1e-12` |

---

# 144. Appendix B — Exact equations as implemented

Answers checklist item B. Where the main text gives a textbook form, this is the exact repository arithmetic.

**Ridge (§49–52).** Objective `‖Ax−y‖² + α‖x‖²`; production solves `(AᵀA + αI)x̂ = Aᵀy` via `np.linalg.solve` (`point_set_estimation.py::_score_ridge`, forming the Gram matrix — `cond(AᵀA) ≈ 2.2×10⁷`). Reference route `ridge_svd`: `x̂_α = V·diag(σᵢ/(σᵢ²+α))·Uᵀy`, never forming `AᵀA`. Absolute penalty: `α = α_rel · tr(AᵀA) / n_candidates` (`ridge_alpha_absolute`), **not** `α_rel` used directly — this basis is what makes a single `α_rel` value portable across states with different Gram traces.

**LASSO (§54–56).** Objective `(1/2n)‖Ax−y‖² + α‖x‖₁`, `x ≥ 0` — note the `1/2n` normalisation by sample count, which the boxed textbook form in §54 omits; it is why `α = 1e-9` (raw) is a sensible magnitude relative to a Gram trace of order `1e5` rather than requiring an enormous penalty. KKT stationarity: `g_j + α = 0` on the support, `g_j + α ≥ 0` off it, with `g = Aᵀ(Ax−y)/n`.

**Nearest Signature (§31–34).** `nearest_signature_production(A, y, noise_sd)`: `A' = A/σ`, `y' = y/σ`, `energy_j = Σᵢ(A'ᵢⱼ)²`, `projection_j = max(y'ᵀA'_j, 0)`, `score_j = projection_j² / energy_j`. Because `σ` is a single scalar applied identically to every column and to `y`, `energy_j = ‖a_j‖²/σ²` and `projection_j = max(a_jᵀy,0)/σ`, so `score_j = [max(a_jᵀy,0)]²/‖a_j‖²` exactly as boxed in §31 — the whitening cancels out of the *ranking* algebraically, which is what the Phase 2B audit's "ranking-equivalent, values not expected to match" finding (§32) is verifying empirically.

**Hydraulic residual and convergence (§85–90).** `HydraulicSolver.solve` returns `residual = max(continuity_residual [m³/s], energy_residual [m])` — genuinely mixed units, confirmed in `analysis/IMPLEMENTATION_AUDIT.md`. The energy component is `~4×10⁻¹⁷` at *every* tolerance because flows are recovered from heads by inverting Hazen-Williams algebraically, so it is satisfied by construction and the reported residual is, in practice, always the continuity term. `converged = bool(result.success and residual < self.tolerance)`, `self.tolerance = 1e-3` (m³/s-scale, absolute) — this is the criterion shown inadequate in Appendix I. The validation-level relative criterion used throughout this workstream is `residual / total_consumer_demand < 1e-9`, computed independently at every hydraulic evaluation and never substituted into `HydraulicSolver.converged` itself.

**Units.** Leak magnitude `q` and total consumer demand `D` are both in m³/s. Study magnitudes are `q = f · D` for `f ∈ {0.05, 0.10, 0.20}`, computed per state from that state's own `Σᵢ demand_i` (excluding node 0). The `10D` nonlinear search bound and the `3σ√12` noise-norm reference are both expressed in the same physical units as the quantity they bound (m³/s and m respectively).

---

# 145. Appendix C — Exact result-source paths

Answers checklist item C. Every headline number in this document traces to one of these tables. All paths are relative to `results/workstreams/point_estimation_model_validation_v1/titahi_bay_gloaming_hill_n45_sensors12/`.

| Finding | Table(s) | Figure(s) |
|---|---|---|
| Jacobian tolerance convergence (§15) | `tables/hydraulic_tolerance_convergence.csv`, `tables/jacobian_tolerance_sensitivity.csv` | `plots/correctness/fig03_hydraulic_tolerance_convergence.png`, `fig06_jacobian_tolerance_artefact.png` |
| Structural classes (§17) | `tables/structural_equivalence_classes.csv` | `plots/correctness/fig04_structural_vs_close.png` |
| Linearisation error (§26) | `tables/linearisation_error.csv.gz` | `plots/linearisation/fig05_linearisation_error.png` |
| Phase 2B per-estimator correctness | `tables/phase2b/{nearest_signature,oracle_matched_filter,nnls_bvls,ridge_reference,lasso}_*.csv` | `plots/phase2b/**/*.png` (15 figures) |
| NNLS scaling (clean, Phase 2B) | `tables/phase2b/nnls_bvls_scaling_comparison.csv`, `..._legacy_jacobian.csv` | `plots/phase2b/ambiguity/p2b_fig01_scaling_accuracy.png` |
| Phase 3 `NN0` gate | `tables/phase3/nn0_{summary,estimates,candidate_fits}.csv(.gz)` | `plots/phase3/recovery/*.png` |
| Phase 5 pilot | `tables/phase5/*.csv`, `phase5_run_manifest.json` | — |
| Phase 3 repair regression | `tables/phase3_addendum/*.csv`, `phase3_repair_regression_manifest.json` | — |
| Full Phase 6 raw matrix | `raw/phase6/point_estimation_matrix_raw.csv.gz` (1,227,600 rows) | — |
| Phase 6 hydraulic health | `tables/phase6/hydraulic_diagnostics.csv`, `noise_pairing_check.csv`, `case_identity_check.csv`, `tie_rng_check.csv`, `tie_leakage_check.csv`, `phase_reproduction_check.csv`, `hydraulic_states.csv` | — |
| Phase 6/7 headline summaries, per population | `tables/phase7/cell_method_summary_by_population.csv` | `plots/overall_matrix/*.png` |
| Paired error decomposition (§96–104) | `tables/phase7/paired_error_decomposition.csv` | `plots/error_decomposition/*.png` |
| Linear-vs-nonlinear one-sparse (§102–106) | `tables/phase7/one_sparse_comparison.csv` | `plots/nonlinear_comparison/*.png` |
| Candidate-tier performance (§105–108) | `tables/phase7/candidate_tier_performance.csv` | `plots/candidate_tiers/*.png` |
| Observability (§28) | `tables/phase7/observability.csv` | `plots/observability/p6_fig09_observability.png` |
| State-population robustness (§121) | `tables/phase7/state_population_robustness.csv` | `plots/overall_matrix/p6_fig12_state_population_robustness.png` |
| NNLS raw-vs-unit at full scale (§111–112) | `tables/phase7/column_scaling_sensitivity.csv`, `raw/phase6_scaling_unit/*.csv.gz` | `plots/scaling/p6_fig10_nnls_column_scaling.png` |
| Historical-Jacobian compatibility (§113–116) | `phase6_error_decomposition/{arm_metrics_legacy_jacobian,arm_metrics_validated_jacobian,jacobian_compatibility_comparison,decomposition_legacy_jacobian,decomposition_validated_jacobian}.csv`, `compatibility_manifest.json` | `plots/historical_compatibility/p6_fig11_historical_compatibility.png` |

---

# 146. Appendix D — Exact manifest / configuration values

Answers checklist item D. Read verbatim from `phase6_run_manifest.json["config"]` (the primary Phase 6 run):

```
dataset:                     titahi_bay_gloaming_hill_n45_sensors12
n_noise_replicates:          30
magnitude_fractions:         [0.05, 0.10, 0.20]
study_seed:                  20260814
tiebreak_seed:                20260815
state_design_seed:            20260814
finite_difference_scheme:     forward
epsilon:                      1e-05
jacobian_root_tolerance:      1e-14
nonlinear_root_tolerance:     1e-14
solver_tolerance:             0.001
solver_relax:                 0.4
nonlinear_magnitude_upper_bound_multiple_of_total_demand: 10.0
nonlinear_tie_tolerance:      1e-09
column_scaling:               raw          (unit-scaling arm: unit)
solver_variant:                repaired
ridge_alpha_relative:          0.0001        (unit-scaling arm: 1e-06)
lasso_alpha:                    1e-09         (unit-scaling arm: 1e-06)
n_workers:                      24
```

RNG scheme, stated exactly as recorded in the manifest:

- noise: `default_rng([study_seed, crc32(state_id), true_node, fraction_index, replicate]) — deliberately NOT keyed by cell`
- tie-break: `default_rng([tiebreak_seed, crc32(state_id), true_node, fraction_index, replicate, method_index]) — deliberately NOT keyed by cell`

---

# 147. Appendix E — Exact state-population definitions

Answers checklist item E.

**All 25 attempted / primary states** (`experiment_matrix.MatrixConfig.state_ids` for the Phase 6 run — `estimator_matrix_support.full_state_ids()`):

`base` (network's own demand vector — the state Phases 2B/3 ran on), `design_00`–`design_05`, `validation_00`–`validation_05`, `locked_test_00`–`locked_test_11`.

**23 frozen-compatible states** (`estimator_matrix_support.HISTORICAL_STATE_IDS`, read off the frozen benchmark's own `states.csv`): all 24 locked-design states above **except `locked_test_01`**, and **no `base`** — the frozen benchmark never included the network's bare demand vector as a state in its own right.

**24 hydraulically-sound states**: all 25 primary states except `locked_test_01`, whose Jacobian column 3 fails the relative continuity criterion (§120, Appendix I).

Why `locked_test_01` is excluded from the historical set: `build_sensitivity` at the *production* `root_tolerance=1e-9` raised `RuntimeError: Hydraulic solve did not converge for sensitivity column 3` — a hard failure at generation time, so the frozen state generator marked the state unusable and it was never carried into the frozen benchmark's evaluation. This workstream reinstates it (per explicit user instruction) because that exclusion reason is Jacobian-tolerance-specific rather than physical: at `root_tolerance=1e-14` the *build* completes. Whether the reinstated state is actually clean is a separate, measured question — it is not (§120) — which is exactly why the three-population framework exists rather than a binary include/exclude choice.

---

# 148. Appendix F — Structural-class derivation

Answers checklist item F. Full code already quoted at §17's enrichment; this appendix adds the graph-theoretic reading.

An **articulation point** (cut vertex) of the network graph is a node whose removal disconnects the graph. `anchor_nodes = {0} ∪ {12 sensor nodes}` — the 13 nodes at which the hydraulic state is either fixed (node 0, the reference head / compensating source) or observed (the sensors). For each articulation point `p`, removing `p` splits the graph into components; any component containing **no** anchor is a *sensor-free pendant component* hanging off `p`. Every unit of leak outflow drawn anywhere inside such a component must physically route through `p` to reach any anchor — mass conservation admits no other path — so the flow field *outside* the component (the only part any sensor observes) is identical no matter which node inside the component is leaking. `structural_equivalence_classes` therefore folds every node in such a component onto its attachment vertex `p`, transitively (a pendant hanging off a pendant collapses onto the anchor-bearing core through the representative-chasing loop at the end of the function).

The six recovered classes (§17), each is exactly one attachment-vertex-plus-pendant-component group: `{1,5}`, `{3,8}`, `{7,9}`, `{12,16}`, `{19,22,27}`, `{43,44}` — 13 of 44 candidates, size distribution `2,2,2,2,3,2`. This is a **provable, exact** graph statement (§18's "cannot be solved by a better inverse algorithm alone" is the direct consequence): it holds at every leak magnitude, every noise level, and under any forward model, linear or nonlinear, because it is a mass-conservation argument about the network topology rather than a numerical measurement of one. The two independent numerical checks — nonlinear cross-fit residuals of `10⁻¹⁵`–`10⁻¹³` (§19.2) and the nonlinear estimator's own tie-block recovery (§67, cross-checked in §19's enrichment) — exist specifically to confirm the graph argument against the actual solver rather than to establish it in the first place.

---

# 149. Appendix G — NNLS extreme-ray and LP details

Answers checklist item G. Both LP formulations quoted verbatim from `estimator_validation.py` at §40 and §43's enrichments; summarised here.

**Uniqueness test** (`is_extreme_ray(A, index, tolerance=1e-9)`): one feasibility LP per candidate, `A[:, others]·c = a_j, c ≥ 0` (columns and target both scaled by `‖a_j‖_∞` first). `is_extreme_ray = not result.success` — candidate `j` is uniquely NNLS-identifiable exactly when no non-negative combination of the *other* 43 columns reproduces `a_j`.

**Face-dimension / mass-bound test** (`optimal_face(A, y, residual_tolerance=0.0, true_index=None)`): for every candidate `j`, `max linprog(-e_j, A_eq=A/‖y‖_∞, b_eq=y/‖y‖_∞, bounds=(0,None))`, i.e. the largest mass candidate `j` can carry in *any* exactly-optimal non-negative solution. `admissible_support = {j : max_j > 1e-9 · max_k(max_k)}`; `face_rank = rank(A[:, admissible_support])` at `RANK_RELATIVE_TOLERANCE = 1e-9` (chosen because it sits below the structural-twin column gap at production tolerance and above it at validated tolerance — see §17's enrichment); `face_dimension = |admissible_support| − face_rank`. For the true node specifically, a second LP (`min x_true` subject to the same constraints) gives `min_mass`, and `min_mass = 0` for the 36 non-extreme-ray candidates is the exact statement "an exactly optimal feasible x with zero mass on the true node exists."

**Representative results** (§40–42), both cross-checked between the two independent LP routes: `8/44` unique (extreme rays), `36/44` admit a zero-true-mass optimum, face dimension reaching `6`, mean admissible support `≈5.1`. Nodes 10 and 31 — structural singletons, not noise-equivalent, clearly separable by the physics (§20.3, §42) — nonetheless have face dimension 6, which is the sharpest statement in the document that NNLS's failure is objective geometry rather than sensor information.

---

# 150. Appendix H — KKT conditions

Answers checklist item H. Both checks quoted verbatim from `estimator_validation.py` / `point_set_estimation.py` at earlier enrichments; consolidated here.

**NNLS/BVLS** (`nnls_optimality(A, y, x)`), for `min_x ‖Ax−y‖², x ≥ 0`: primal feasibility `= max(0, −min(x))`; stationarity (dual) violation from `g = Aᵀ(Ax−y)`, `= max(0, −min(g)) / gradient_scale`; complementary slackness `= max|x·g| / (coefficient_scale · gradient_scale)`. All three normalised by problem scale (`gradient_scale = max|Aᵀy|`, `coefficient_scale = max|x|`) so the four-order raw-vs-unit column-norm spread does not distort the reported violation — this normalisation is what makes the raw-vs-unit KKT numbers in Phase 2B (§43) directly comparable.

**LASSO** (`lasso_kkt_violation(A, y, x, alpha)`), for `min_x (1/2n)‖Ax−y‖² + α‖x‖₁, x ≥ 0`: with `g = Aᵀ(Ax−y)/n` and `condition = g + α`, stationarity requires `condition_j = 0` on the support and `condition_j ≥ 0` off it; the reported violation is `max(on-support |condition|, off-support max(0,−condition)) / scale`, `scale = max(α, ‖Aᵀy‖_∞/n)`.

**Shared threshold**: `KKT_TOLERANCE = 1e-6`, defined identically in both modules so a solve counts as "converged" (§55, §57) under one number regardless of which estimator or which module measured it.

---

# 151. Appendix I — Hydraulic acceptability derivation

Answers checklist item I. Consolidates §85–91's enrichments.

**Denominator.** `total_consumer_demand = Σᵢ demand_i` over all nodes except node 0 (the source), computed per hydraulic state — it ranges `4.8×10⁻⁴` to `9.3×10⁻⁴` m³/s across the 25 states.

**Criterion.** `relative_continuity = continuity_residual / total_consumer_demand`; a solve is acceptable when this is `< RELATIVE_CONTINUITY_TOLERANCE = 1e-9`. Applied at three points: (1) a state's baseline solve (`make_validated_probe`); (2) every one of a state's 45 Jacobian columns (`jacobian_diagnostics`); (3) every hydraulic evaluation inside the nonlinear estimator's inner magnitude search (`fit_candidate`, counted as `n_hydraulic_relative_failures`).

**Why not the production absolute criterion.** `residual < 1e-3` m³/s is *larger than total consumer demand itself* (1.1×–2.1× depending on state), so a solve can be 100% wrong on mass balance and still pass. Measured on a 79,332-solve dense sweep (3 states × 44 candidates × 601 magnitudes spanning `[0, 0.30D]`): **0 of 48** genuinely failed solves caught by the absolute criterion; **48/48** caught by the relative one. At full Phase 6 scale (167.9M evaluations), the absolute criterion (`n_absolute_criterion_failures`) is exactly `0` in every cell — it never fires even once across the entire experiment — while the relative criterion fires at a rate of `0.06%–0.23%` depending on cell.

**Why not the raw MINPACK flag.** False on `29.6%` of solves in the original dense sweep whose continuity residual was `~10⁻¹⁶` — `hybr` reports "xtol is too small, no further improvement is possible" on solves that are numerically exact. `n_hydraulic_flag_failures` is retained as a separate, non-authoritative column on every row (full-scale rate `~28.8%–29.6%` across all four nonlinear cells) specifically so a reader can see the flag disagrees with the criterion actually used, rather than the disagreement being invisible.

**Full-scale per-cell counts** (`tables/phase6/hydraulic_diagnostics.csv`):

| Cell | Evaluations | Flag-fail rate | Absolute fails | Relative fails | Relative rate | Refits attempted / kept | Bounded fallbacks | Predicted-fit acceptable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `LN0` | 2,677,490 | 28.9% | 0 | 1,871 | 0.070% | 224 / 179 | 0 | 99.85% |
| `NN0` | 2,648,199 | 29.6% | 0 | 1,616 | 0.061% | 224 / 182 | 0 | 99.94% |
| `LNN` | 81,554,562 | 28.8% | 0 | 188,017 | 0.231% | 14,034 / 5,150 | 695 | 99.86% |
| `NNN` | 81,040,244 | 29.4% | 0 | 177,244 | 0.219% | 13,903 / 5,540 | 540 | 99.93% |

**Retry logic** (`_fit_with_retry`, §88's enrichment): acceptability first, objective second, never truth-membership. Applied whether or not the retry's answer is kept, so `n_refits_attempted ≥ n_refits_kept` always (the gap is cases where the retry *also* lands on a bad solve, and the original is retained).

---

# 152. Appendix J — Nonlinear optimiser details

Answers checklist item J. Consolidates §61–69, §89's enrichments.

**Primary optimiser**: `scipy.optimize.least_squares`, default method (`trf` — trust-region-reflective, the only method compatible with box bounds). **Bounds**: `([0.0], [10 × total_consumer_demand])`. **Starting value**: `linear_start_magnitudes(A_S, y)_j = max(0, a_jᵀy) / ‖a_j‖²` per candidate — the closed-form Nearest-Signature-equivalent profile optimum (§33), used only as a starting point; `A_S=None` runs every candidate from `default_start=0.0` instead, which is how §69's Jacobian-independence check was performed. **Tolerances**: `xtol=ftol=1e-15` (both far below the `1e-9` tie tolerance); `gtol=None` (deliberately disabled — the optimality-based early exit would let the optimiser decide a ranking by stopping early, and is also the direct cause of the boundary-optimum defect at §89, since disabling it removes the exit path TRF would otherwise take before its boundary-scaled gradient degenerates). **Fallback optimiser**: `scipy.optimize.minimize_scalar(method="bounded")` (Brent), used only when `least_squares` raises or returns a non-finite result; endpoints re-compared against Brent's interior answer before returning, since the true optimum is frequently *at* an endpoint and Brent cannot land there exactly.

**Tie-block construction**: `rank_with_tie_blocks(relative_residuals, tolerance=1e-9)` — ascending sort, a block opens at the best unassigned candidate and absorbs everything within `tolerance` of *that block's own minimum* (not a running edge, which would let a staircase of sub-tolerance steps chain into an over-wide block — pinned by a dedicated contract test). `tie_block_respects_classes` then checks the winning block is a union of *complete* structural classes.

**Objective normalisation**: reported as `relative_residual = ‖residual‖ / ‖observation‖` (not the raw sum of squares), which is what makes the `1e-9` tie tolerance and the `RELATIVE_CONTINUITY_TOLERANCE = 1e-9` hydraulic-acceptability criterion comparable scales even though they measure different quantities (§25's enrichment).

---

# 153. Appendix K — Full Phase 6 dataset counts

Answers checklist item K. Exact counts, `raw/phase6/point_estimation_matrix_raw.csv.gz`:

| Cell | Method(s) | Rows |
|---|---|---:|
| `LL0` | 5 linear | 16,500 |
| `LLN` | 5 linear | 495,000 |
| `LN0` | nonlinear only | 3,300 |
| `LNN` | nonlinear only | 99,000 |
| `NL0` | 5 linear | 16,500 |
| `NLN` | 5 linear | 495,000 |
| `NN0` | nonlinear only | 3,300 |
| `NNN` | nonlinear only | 99,000 |
| **Total** | | **1,227,600** |

Hydraulic evaluations by cell (nonlinear-inversion cells only — linear cells solve no hydraulics beyond generation): `LN0` 2,677,490; `NN0` 2,648,199; `LNN` 81,554,562; `NNN` 81,040,244; **total 167,920,495**, matching the manifest's `n_hydraulic_evaluations` exactly.

Targeted arms: NNLS raw-vs-unit scaling, `raw/phase6_scaling_unit/point_estimation_matrix_raw.csv.gz`, **1,023,000 rows** (the four linear-inversion cells only, unit-scaling route, 70 s wall clock — no hydraulic solves). Historical-Jacobian compatibility, `phase6_error_decomposition/validated_jacobian/trials.csv.gz`, **1,347,750 rows** (3 arms × 5 methods × 23 states' worth of scenarios × 30 replicates, structured identically to the frozen package it reproduces), 186 s wall clock.

Wall clock: primary Phase 6 matrix **14,846.2 s (247.4 min)** on 24 workers; the streamed-to-disk architecture (§94) kept this durable throughout rather than at risk from a late failure.

---

# 154. Appendix L — Statistical inference

Answers checklist item L. Consolidates §123–124's enrichment.

**Resampling unit**: cases (`(state, true_node, magnitude_fraction, replicate)` tuples), never individual rows independent of pairing — the whole point of the paired design (§79–82) is that corresponding cells share every one of these keys, so resampling case indices and applying the same draw to both arms of a comparison is what "cancels variation common to both methods."

**Two distinct constructions**, selected by the metric's own aggregation:
- mean-type metrics (raw/degeneracy-aware accuracy, within-k-hop): `paired_bootstrap(differences)` — the per-case difference vector is resampled and its mean recomputed each draw.
- median-type metrics (median graph distance, median true-node rank): `paired_median_bootstrap(before, after)` — the *case index* is resampled once per draw and applied to both arms before taking `median(after[pick]) − median(before[pick])`, because a mean of per-case differences is not, in general, a difference of medians (worked counter-example in §123's enrichment).

**Parameters**: `BOOTSTRAP_RESAMPLES = 4000`, `BOOTSTRAP_SEED = 20260828` (both fixed constants in `analyse_point_estimation_matrix.py`, so a rerun of the analysis script reproduces every interval bitwise). **Interval method**: percentile bootstrap, 2.5th/97.5th percentiles of the resampled statistic. Every reported interval carries a `ci_estimand` column stating which of the two constructions produced it.

**Degenerate-interval sanity check**: where an estimator's per-case correctness is *identical* between two cells (Ridge, `LL0` vs `NL0`, §99), the bootstrap interval collapses to a point — confirmed directly by a contract test, and itself evidence the pairing mechanics are working rather than an artefact.

---

# 155. Appendix M — Historical package mapping

Answers checklist item M.

| Historical arm | Observation | New-terminology analogue | Held constant across the reproduction |
|---|---|---|---|
| `N3_linear_noiseless` | `y = A x` (via `build_equal_rate_configurations`, the repository's existing linear-signature builder) | `LL0` (linear generation, linear inversion, no noise) | states, leak cases, magnitudes, tie seed, scoring code, frozen `(1e-4, 1e-6)` penalties |
| `N2_nonlinear_noiseless` | `y = f_NL(x)`, no noise | `NL0` (nonlinear generation, linear inversion, no noise) | as above |
| `N1_nonlinear_noisy` | `y = f_NL(x) + η` | `NLN` (nonlinear generation, linear inversion, noisy) | as above |

**These are analogues, not identities**, and the two numbers should not be expected to match exactly even at the identical validated Jacobian tolerance. Confirmed directly: `LL0` nearest-signature raw exact accuracy at full Phase 6 scale is `0.8421`; the validated-Jacobian `N3` reproduction gives `0.8559` for the same estimator at the same tolerance — a `0.0138` difference, not zero. Three structural reasons, none individually isolated by this workstream: (1) state population — 25 states (including `base`) versus the frozen 23; (2) tie-break keying — this workstream's `tie_generator` keys the whole case, while the historical package's `tiebreak_generator` keys `(state, replicate, method)` and is *not* re-keyed per arm inside the reproduction (deliberately, to preserve compatibility — see §113's enrichment), which is a different scheme from the primary matrix's; (3) independent code paths — the primary eight-cell matrix runs through `experiment_matrix.py`, while the compatibility arm re-runs the *historical* scoring code (`run_error_decomposition_arms.py`) with only the Jacobian swapped, so the two are testing analogous cells through genuinely different implementations of "linear clean, validated Jacobian," not the same computation twice.

**What "held constant" means precisely** for the compatibility reproduction (§113): hydraulic states including the historical exclusion of `locked_test_01` (this arm alone does **not** reinstate it — reinstatement is specific to the new primary eight-cell matrix), leak cases and magnitudes, the 30 noise replicates and their realisations, the tie-break seed and its `(state, replicate, method)` keying, the repaired solver variant, and the frozen package's own ridge/lasso penalties read from its own `run_config.json` rather than from `estimator_validation.FROZEN_*`. **What moved**: `jacobian_root_tolerance`, `1e-9 → 1e-14`, alone — verified as a controlled single-variable change by `validated_all_node_jacobian` reproducing `build_sensitivity` bitwise at the production tolerance (§113's enrichment).

Full corrected `N1`/`N2`/`N3` comparison table: §116's correction block.

---

# 156. Appendix N — Known issues left intentionally unresolved

Answers checklist item N.

| Issue | Status | Why not changed | Measured magnitude |
|---|---|---|---|
| Strict-equality linear tie contract (`ranked_order_with_tiebreak` breaks only bitwise-equal scores) | documented, not repaired | changing it would move the frozen historical package's own numbers and large parts of this workstream's completed evidence; the nonlinear estimator's tie contract (`rank_with_tie_blocks`) already uses the correct relative-tolerance construction and is unaffected | historical `N3` nearest-signature stays `0.015` above the structural ceiling *after* the Jacobian correction (§117–119); negligible on the primary eight-cell matrix (`LL0` `0.8421`, within one tie-break sd of `0.8409`) because it draws one tie-break per clean case rather than the historical design's thirty identical replicates of the same deterministic observation |
| `locked_test_01` Jacobian column 3 | documented, reinstated per explicit instruction, robustness-tested rather than excluded | the instruction was to include it in the primary study while preserving a frozen-compatible reporting subset; a state-population comparison quantifies rather than assumes the impact | `1.8×10⁻³` structural-twin gap (vs `6×10⁻¹⁴`–`3×10⁻¹³` on the 24 sound states); max headline-metric difference across all three populations is `0.0027`–`0.0051` |
| `sklearn.LassoLars` active-set desync on near-duplicate columns | guarded, not fixed upstream | third-party library defect; the guard (empty-support fallback, KKT-re-certified) is a complete and independently verified solve, not a workaround that risks a wrong answer | `1` in `68,200` LASSO rows at full Phase 6 scale, all in `NLN` |
| `HydraulicSolver.converged` mixed-unit, absolute-tolerance semantics | documented, not changed | production solver semantics are outside this workstream's authorised scope; a validation-level relative criterion is applied wherever acceptability actually needs deciding, and both readings travel on every affected row | absolute criterion: `0` failures caught in `167.9M` evaluations (vacuous); relative criterion: `0.06%–0.23%` |
| Exhaustive nonlinear computation cost (no linear shortlist) | inherent, by design | a shortlisted nonlinear estimator would make its answers conditional on the linear estimator being screened against — exactly the independence property Phase 3 exists to establish (§58) | `167.9M` hydraulic solves, `247` min wall clock on 24 workers for the primary matrix alone |

---

**End of Point-Estimation Model Validation investigation.**