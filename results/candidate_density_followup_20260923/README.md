# Candidate-density follow-up (2026-09-23/24) — results index

**Questions.**
1. Do the P = 178 results for the 9 inherited truth sites hold for other
   retained nodes?
2. Does inversion on `exact_reduced` still work when the leak is at a Parent
   node the exact reduction removed?
3. Addendum 1: does the parent study's primary claim hold across many demand
   states (linear only)?

**Protocol.**
- `docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md` (`636ee0b3…4091`)
- Addendum 01, state diversity (`43b0e136…077a`)
- Addendum 02, the GF1 rank criterion inside tie blocks (`e02095d8…b60d`),
  written after GF1 failed

None of the three documents was committed at run time. That follows the
2026-09-22 precedent, and every manifest records the dirty tree.

**Authority.** Each subdirectory's `manifest.json`. This file summarises.

## Directory

| Path | Contents |
| --- | --- |
| `01_design/` | 36 truth nodes, 12 each of R (retained), D (pruned dead end) and S (series interior), with boundary sets and floor distances; GF0 and GF3 |
| `02_gf1_anchor/` | original nine with Parent truth vs Stage 2; `gf1_summary.json` (original §5 verdict: **failed**, 1 of 322 on rank); `gf1_addendum02_summary.json` (**passed**, 322/322) |
| `03_inference/` | 1,944 trials × 2 estimators at P = 178 on Parent truth, 692,064 candidate records; GF2 noise pairing 3,888/3,888; 0 winner-gate failures |
| `04_tables/` | C1, C2, stratum summaries, sensor split, results by noise level, per location, Parent-uniform weighted summary |
| `05_state_diversity/` | Addendum 1: 40 new demand states, linear, P = 9 vs P = 178; GQ0 and GQ1 |

## Results

The grid is 3 states × 3 headline magnitudes × 6 noise conditions (σ = 0,
plus 5 levels at replicate 0). The comparator "O" is the original nine, taken
from Stage 2 over the same 6 conditions.

**Representative hit** means the winner is in the truth's boundary set:
- for R and O, that is exact top-1;
- for D and S, the boundary set is usually 2 nodes, so hit rates are not
  directly comparable with R.

Distance metrics are comparable across all four strata.

### C1 — truth diversity (confirmatory): **inconclusive**

| Estimator | Original nine | 12 random retained | Difference | 95% CI (location bootstrap) |
| --- | ---: | ---: | ---: | --- |
| Linear | 0.337 | 0.136 | −0.202 | [−0.458, +0.008] |
| Nonlinear | 0.420 | 0.228 | −0.191 | [−0.410, −0.002] |

- The point estimates are a drop of about 20 points.
- The interval is wide because the unit is the location (9 vs 12), and the
  original nine are bimodal: PN0019 and PN0048 near 0.93, the rest low.
- The declared rule needs an upper bound below −0.05, so H3 is not supported
  as declared.
- The split by sensor node shows the pattern (descriptive):

| Group | Linear | Nonlinear |
| --- | ---: | ---: |
| Original non-sensor sites (5) | 0.130 | 0.270 |
| New non-sensor sites (11) | 0.116 | 0.215 |

- The original non-sensor sites were therefore roughly representative. The
  two easy sensor sites raised the original headline.
- The one new sensor node, PN0082, scores only 0.35–0.37. A sensor location
  is not automatically easy.

### C2 — dead-end exactness, H4 (confirmatory): **passed**

- Tested on all 18 σ = 0 trials whose truth has one boundary node.
- The Parent signature of a leak at the pruned node equals the
  `exact_reduced` signature of a leak at its attachment node. The maximum
  difference is **2.6e-18 m**, against a 1e-9 m tolerance.
- Only 1 of 12 sampled dead ends qualifies (PN0646). The other 11 hang off
  series interiors, so pruning usually does not make a leak exactly
  representable.

### Descriptive: off-network truth

All four strata, pooled over 6 conditions:

| Stratum | Estimator | Hit | Top-5 | Within 500 m | Median distance | Median floor | Median excess |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| O | Nonlinear | 0.420 | 0.527 | 0.566 | 241 m | 0 m | 241 m |
| R | Nonlinear | 0.228 | 0.298 | 0.404 | 757 m | 0 m | 757 m |
| D | Nonlinear | 0.281 | 0.451 | 0.443 | 677 m | 104 m | 543 m |
| S | Nonlinear | 0.255 | 0.372 | 0.418 | 795 m | 41 m | 734 m |
| R | Linear | 0.136 | 0.285 | 0.401 | 768 m | 0 m | 768 m |
| D | Linear | 0.241 | 0.434 | 0.409 | 725 m | 104 m | 545 m |
| S | Linear | 0.198 | 0.350 | 0.403 | 817 m | 41 m | 771 m |

**Removed-node leaks are no harder than typical retained ones.**
- Within 500 m, D and S (0.40–0.44) match R (0.40).
- Without noise, nonlinear inversion names a boundary node:
  - S: 0.852 of the time, with top-5 coverage of 1.000 and median excess
    distance 0 m;
  - D: 0.731 of the time, with top-5 coverage of 0.972.
- The limit on off-network leaks is noise, not the reduction.

**Typical sites under noise.**
- At σ = 0.1 mm, R top-1 is 0.093 for both estimators; the original nine
  score 0.30–0.37.
- At σ = 1 mm, R top-1 is 0.019.

**Noiseless linear top-1 at typical retained nodes is 0.519** (original nine:
0.765). Nonlinear is 1.000 for both.

**Parent-uniform estimate.** Weighting the strata by their share of the 769
non-source Parent nodes:

| Estimator | Hit | Within 500 m |
| --- | ---: | ---: |
| Linear | 0.196 | 0.404 |
| Nonlinear | 0.256 | 0.422 |

Median nonlinear magnitude error by stratum is R 0.133, D 0.205, S 0.247.

### Addendum 1 — state diversity (confirmatory C3): **supported**

- Linear top-1 across 40 new states is 0.602 at P = 9 and 0.356 at
  P = 178: a difference of −0.246, 95% CI [−0.273, −0.221].
- Every one of the 40 states is negative, ranging from −0.12 to −0.38.

## Caveats

- **Three states only**, for the new strata.
- **Location-level sample sizes** of 9 and 12.
- **Rank-based metrics** (representative rank, top-k coverage) inside large
  collapsed-fit tie blocks depend on floating-point order, as recorded in
  Addendum 2. This applies to Stage 2 as well.
- **Hit rates for D and S** credit either of two boundary nodes.
- **Runtime is not citable.** It was measured under 22-way parallel execution.
- **Run logs are not committed.** `run.log` files are git-ignored (`*.log`), as
  in Stage 2. The `05_state_diversity` manifest's hash for `run.log` was taken
  before the final stdout summary was appended to it, so it does not match the
  local file. Every other listed output hash was verified on 2026-09-24.

## Reproduction

See `docs/REPRODUCTION.md`, section "Candidate-density study and follow-up".
