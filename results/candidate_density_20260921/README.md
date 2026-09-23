# Candidate-density study (2026-09-21/22) — results index

**Question.** On the 179-node `exact_reduced` network, with truth, sensors, noise
and hydraulics held fixed, does localisation depend on the size of the candidate
search pool (P = 9, 20, 45, 90, 178)?

**Protocol.**
- `docs/CANDIDATE_DENSITY_PREDECLARATION.md` (SHA-256 `221fb390…e0e6c`)
- `docs/CANDIDATE_DENSITY_ADDENDUM_01.md` (`83428593…2c03e`)
- `docs/CANDIDATE_DENSITY_ADDENDUM_02.md` (`825667f4…8c578`)

Addendum 2 governs:
- P = 9 is the 9-slice of this study's own P = 178 run.
- G0 became G0a (determinism) plus G0b (provenance consistency).
- G1 became anchor consistency against `E2_matched_20260912`.

**Authority.** Each subdirectory's `manifest.json` is the numerical authority.
This index summarises; it does not replace them.

## Directory

| Path | Contents | Status |
| --- | --- | --- |
| `01_sensitivity_pool178/` | 3 × 12 × 178 tensor (`28bd19c1…af4b`), G0a/G0b, Addendum 1 prebuild checks; `attempt_01_system_python_g0_fail/` kept as a record only | gates passed |
| `02_selection_logic_check/` | selection is a pure function of stored records (20/20 replay), C6 ≡ C9, linear tie-width defect measured | passed |
| `03_pilot/` | P = 178 pilot (state 114), chains (50, seed 20260921), G1 and G2, resume demo | passed |
| `04_inference_pool178/` | full run: 1,728 trials × 2 estimators, 615,168 candidate records | complete, 0 winner-gate failures |
| `05_rung_slices/` | 152 pools × 3,456 trials, full-grid G1 (0 hard mismatches) | complete |
| `06_tables/` | declared point, set, structural and diagnostic tables; `primary_claim.json`; H2 | declared |
| `07_figures/` | F1–F7, S1–S5 (S4 and S5 post-hoc) | declared plus labelled post-hoc |
| `08_posthoc_blindspot/` | 2026-09-23 blindspot analyses, A1–A8 | **post-hoc** |

## Declared results

**Primary claim (confirmatory).** Top-1 at P = 178 minus top-1 at P = 9, headline
magnitudes. Paired case bootstrap, B = 2000.

| Estimator | Top-1 P = 9 | Top-1 P = 178 | Difference | 95% CI | Verdict |
| --- | ---: | ---: | ---: | --- | --- |
| Linear nearest signature | 0.542 | 0.288 | −0.255 | [−0.378, −0.133] | supported |
| Nonlinear one-sparse | 0.539 | 0.349 | −0.191 | [−0.287, −0.100] | supported |

- The top resampling level has only 3 state clusters. The direction holds in
  every state (−0.10 to −0.37); the interval width rests on 3 units.
- **H2 (descriptive).** Spearman ρ = −0.659 (linear) and −0.593 (nonlinear)
  across pool × location. This is confounded with P. See A8 for the fixed-P
  version.
- **Recorded, not hidden:**
  - 115 unacceptable candidate fits out of 307,584; no winner was affected.
  - The low-demand stratum is uninformative, because 134 of the 178 nodes have
    zero demand.
  - Burden at a fixed k falls as P grows.
  - Coverage at k = 1 exceeds top-1 on 9 nonlinear all-tied trials.

## Post-hoc blindspot analyses (`08_posthoc_blindspot/`)

These were computed on 2026-09-23 from the retained records, after the
results above had been seen. They are **post-hoc** and must be cited as such.
No inference was re-run. Pools not in the declared catalog use the verified
selection rule over the stored records; G2 showed this equals a direct search.

- **A2 — H1's direction was guaranteed by design.**
  - Pools are nested and always contain the truth, so adding candidates can
    only turn a hit into a miss.
  - Observed: 0 trials wrong at P = 9 but right at P = 178. 662 went the other
    way.
  - Every nested-chain violation (357 linear, 344 nonlinear, out of 345,600
    comparisons) involves a tie.
  - A hypergeometric formula using only the P = 178 truth ranks predicts the
    chain-mean top-1 within 0.011 at every P.
  - The confirmatory test therefore measured the size of the loss, not its
    existence.
- **A1 — two locations carry the P = 178 headline.**
  - PN0019 and PN0048, both sensor nodes, keep median rank 1.
  - The five non-sensor truths fall to 0.089 (linear) and 0.196 (nonlinear)
    top-1 at P = 178, differences of −0.379 and −0.269.
  - The four sensor-node truths lose only 0.09–0.10, and that result is
    inconclusive.
  - Dropping any single location leaves H1 supported.
- **A3 — true-node rank.** Median noisy rank at P = 178 is 19–24 for non-sensor
  truths and 4–5 for sensor-node truths.
- **A4 — noiseless linear failures.**
  - Linear top-1 at σ = 0, P = 178, is 0.889, 0.778 and 0.630 at magnitudes
    0.05, 0.10 and 0.20. Nonlinear is 1.000 throughout.
  - The 19 misses sit at PN0609 (8), PN0061 (5), PN0344 (3) and PN0520 (3).
  - They are untied, and near the truth (median 44 m).
  - This is linearisation error, and it is invisible at P = 9.
- **A7 — nearby candidates cause the loss.**
  - Adding only the 11 nearest pipe-neighbours (P = 20) gives 0.309 (linear)
    and 0.370 (nonlinear) top-1, about the whole P = 178 loss.
  - Adding the farthest nodes costs little: 0.52 at P = 20 and 0.48 at P = 90.
  - Adding the most-confusable nodes by separability behaves like nearest-first.
- **A5 — wrong answers move closer but stay broad.** At σ = 0.1 mm, the median
  wrong-answer distance falls from about 1,450 m (P = 9, always another truth
  site) to about 780–810 m (P = 178). Within-500 m accuracy still falls,
  0.73 → 0.57.
- **A6 — survey-length-matched coverage.**
  - At a 500 m budget, coverage is 0.65 at P = 9 but 0.35 (linear) and 0.41
    (nonlinear) at P = 178.
  - At 1,500 m it is 0.96–0.97 versus 0.49–0.54.
  - The P = 9 coverage-burden frontier is an artefact of the closed world.
- **A8 — H2 without the pool-size confound.** At fixed P, across chains and
  within each location, a larger truth separability set goes with lower top-1.
  Within-location ρ is −0.16 to −0.24, negative for 6–9 of the 9 locations,
  at P = 20, 45 and 90.

## Follow-up

The pre-declared follow-up tests the two gaps this study cannot address:
truth locations beyond the inherited nine, and leaks at Parent nodes that the
exact reduction removed.
- Protocol: `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md`, with
  Addendum 01 (state diversity, linear) and Addendum 02 (the GF1 rank criterion
  inside tie blocks).
- Results: `results/candidate_density_followup_20260923/`.

## Reproduction

Run from the repository root with system Python 3.12.10, numpy 2.5.1 and
scipy 1.18.1. The runners assert these versions and refuse to run inside
`.venv`.

```powershell
$env:PYTHONPATH='scripts;forward-model-refined;inverse-model'
python scripts/representation_study/candidate_density/stage1.py all
python scripts/representation_study/candidate_density/stage2.py run --workers 24
python scripts/representation_study/candidate_density/stage2.py derive
python scripts/representation_study/candidate_density/figures.py
python scripts/representation_study/candidate_density/posthoc_blindspot.py   # post-hoc, read-only
```

- Stage 1 and Stage 2 pin their base commits. A fresh rerun needs a fresh output
  directory and a recorded reason.
- Runtime from this study is not citable. It was measured under 24-way
  parallel execution.
