# dfig01 operating-point diagnostic: k=4 vs k=10

Read-only diagnostic. Nothing in `dfig01`, its underlying data, or any other
retained file was modified while producing this note. No estimator was rerun
and no sweep was regenerated; every number below is read from files already
on disk. This note does not recommend a k — that decision is for Kevin and
Tharun.

## 1. What changed, when, and why

**There is no single edit that changed `dfig01`'s headline from k=4 to
k=10.** `git log -p` on
[create_point_vs_set_synthesis_figures.py](../../../scripts/visual_reports/create_point_vs_set_synthesis_figures.py)
shows the script has exactly two commits, and the `dfig01_point_vs_set`
function's headline computation (`gain_to = near.loc[10, ...]`) is identical,
character-for-character, in both:

| Commit | Date | Touches `dfig01_point_vs_set`? |
|---|---|---|
| `549f13a` "Add reproducible point-versus-set synthesis figures" | 2026-08-20 21:05 | Yes — introduces the function, headline already reads `near.loc[10]` |
| `0bc29a5` "Updated point and set estimation plots" | 2026-08-20 21:56 | No — this commit only touches `OPERATING_KS` (adds k=3 to the sweep), `panel_operating_points`, `panel_score_profile`, `dfig05_operating_points` and `pfig04_operating_points`. It never touches `dfig01_point_vs_set` or `FIGURE_GUIDE.md`. |

So the code has said "k=10" in the big headline sentence since the figure
script was first written, four days ago. Neither commit message mentions an
operating point, a change from 4 to 10, or any rationale for either value.
**No rationale is recoverable from git history for either k=4 or k=10 as
`dfig01`'s headline point.**

What *did* happen, and what looks like the real story: the retained analysis
document that predates the figure script,
[RESULT_INDEX.md](titahi_bay_gloaming_hill_n45_sensors12/RESULT_INDEX.md)
(added in commit `1511dba`, 2026-08-16 — four days before the figure script
existed), states as its one narrative headline sentence:

> "For Nearest signature, moving from a single point estimate to four
> candidates raises coverage from 32% to 70% at a cost of 1,432 m of
> additional survey (756 m to 2,188 m)." — `RESULT_INDEX.md:48`

k=4 isn't even a column in that document's own coverage/burden table (which
jumps k=1, 2, 3, 5, 7, 10) — it was pulled out on purpose as a distinct,
separately-computed sentence. That is the only place in the retained record
that reads as a deliberate prior "agreed operating point," and it says k=4.

When `create_point_vs_set_synthesis_figures.py` was written four days later,
its author reused the k=4 framing in three of the four places that touch
`dfig01`, but wrote the fourth — the big rendered headline sentence and the
manifest's `supported_takeaway` — around k=10 instead:

| Element (all inside `dfig01`'s own commit, `549f13a`) | Operating point used |
|---|---|
| Rendered headline sentence (`dfig01_point_vs_set`, the large text above the panels) | **k=10** ("32% ... to 89% at ten, for about 3.9 km more survey") |
| `point_vs_set_figure_metadata.json` → `DFIGURE_01.supported_takeaway` | **k=10** ("moving from one candidate to ten ... 32% to 89% ... about 4 km") |
| Panel (a)'s in-chart arrow + text annotation (`panel_coverage_burden`, `annotate=True`, hardcoded `near.loc[4, ...]`) | **k=4** ("k=1 to k=4: 32% to 70% coverage for +1,432 m of survey") |
| `dfig01`'s own rendered footer text (`footer_lines` in `dfig01_point_vs_set`) | **k=4** ("Question remaining: does the k=4 operating point hold on a second network?") |
| `FIGURE_GUIDE.md` design doc, dfig01 section, "one-sentence supported takeaway" | **k=4** ("Moving from one candidate to four raises ... coverage from 32% to 70% for about 1.4 km more survey") |

So the inconsistency is not something that crept in later — it has been
present, unchanged, since the figure script's first commit. It looks like an
authoring slip rather than a deliberate, sign-off'd change: whoever wrote the
`dfig01_point_vs_set` function carried the k=4 framing into the panel
annotation, the footer, and the design doc, but for some reason wrote the
one big rendered headline sentence (and the manifest text mirroring it)
around k=10 instead. Nothing in the code, commit messages, or `FIGURE_GUIDE.md`
explains why that one element differs from the other four.

Worth noting for scope: `panel_coverage_burden`'s `annotate=True` k=4 arrow is
unique to `dfig01`. The paper and presentation figures that reuse the same
panel function (`fig01_paper_coverage_burden`, `pfig01_point_vs_set`) both
call it with `annotate=False`, so they never render this annotation at all
— they carry the k=10 framing only, consistently with their own headline
text. `dfig01` is the only figure that renders both a k=4 and a k=10 claim
on the same canvas.

## 2. Coverage / burden at k=4, k=10, and neighbouring k

All values below are read directly from
[analysis/coverage_burden_curve.csv](titahi_bay_gloaming_hill_n45_sensors12/analysis/coverage_burden_curve.csv)
(`locked_test` partition, `sha256` matches the manifest's recorded hash for
`DFIGURE_01`) — the same file and partition `dfig01` plots. `mean_set_size`
is omitted because it is trivially equal to `k` for every row (fixed-size
sets by construction).

**Nearest signature** (the estimator the headline is about):

| k | Coverage | Mean survey burden | Δ coverage vs k=1 | Δ burden vs k=1 |
|---|---|---|---|---|
| 1 | 32.3% | 756 m | — | — |
| 3 | 62.8% | 1,760 m | +30.5 pts | +1,004 m |
| **4** | **70.3%** | **2,188 m** | **+37.9 pts** | **+1,432 m** |
| 5 | 75.2% | 2,592 m | +42.9 pts | +1,835 m |
| 8 | 84.1% | 3,881 m | +51.8 pts | +3,124 m |
| **10** | **89.0%** | **4,637 m** | **+56.7 pts** | **+3,881 m** |

Between k=4 and k=10, nearest-signature coverage gains another +18.7
percentage points for +2,449 m of additional burden — roughly 131 extra
metres surveyed per extra point of coverage in that range, versus about 38
extra metres per point between k=1 and k=4. The curve is still climbing
between 4 and 10, not flat, so the two points describe genuinely different
places on the trade-off, not a rounding difference.

All five estimators, same k values, for context (coverage % / burden m):

| k | Nearest sig. | Ridge | Oracle MF | LASSO | NNLS |
|---|---|---|---|---|---|
| 1 | 32.3 / 756 | 18.7 / 718 | 21.9 / 754 | 21.9 / 855 | 19.5 / 858 |
| 3 | 62.8 / 1,760 | 50.7 / 1,754 | 43.9 / 1,872 | 35.0 / 2,181 | 24.6 / 2,201 |
| **4** | **70.3 / 2,188** | **61.2 / 2,226** | **49.2 / 2,289** | **38.5 / 2,789** | **25.9 / 2,859** |
| 5 | 75.2 / 2,592 | 67.3 / 2,710 | 54.0 / 2,818 | 41.8 / 3,369 | 27.4 / 3,517 |
| 8 | 84.1 / 3,881 | 77.2 / 4,101 | 63.1 / 3,862 | 51.6 / 5,073 | 32.7 / 5,490 |
| **10** | **89.0 / 4,637** | **80.9 / 4,991** | **69.7 / 4,567** | **56.1 / 6,223** | **36.3 / 6,748** |

(NNLS and LASSO rows carry the v1 solver route per the existing
qualification; see [[point-vs-set-solver-routes]]. Nearest signature, Ridge
and the oracle are route-invariant.)

## 3. Other figures/claims that assume a specific k

- **The 16 pre-declared headline claims**
  (`point_vs_set_estimation_v1_repaired/analysis/repair_headline_claims.csv`,
  discussed in `CLOSE_OUT.md`) are anchored at **k=5 and k=10 only** — "Nearest
  signature has the highest coverage at k=5" / "... at k=10." k=4 does not
  appear anywhere in the pre-registered claim set. If k=4 becomes the
  standardised operating point, none of the existing pre-declared claims
  would directly cover it; a new pre-declared claim at k=4 would need to be
  added rather than reusing an existing one.
- **`dfig05` / `FIGURE_04` / `PFIGURE_04`** ("operating points" figures) use
  **k=1, 3, 5, 10** uniformly (all five estimators, both panels, same
  ordering) — no figure-internal reference to k=4 anywhere in this trio.
  Their manifest entries and rendered captions are self-consistent.
- **`PFIGURE_01`** (presentation slide) has its own analytical question,
  "What does a crew gain by inspecting four candidates instead of one?", and
  its own headline is built around **k=4** on purpose ("32% to 70% coverage
  for about 1.4 km more survey") — this one is internally consistent; it
  just happens to closely mirror the sentence in `RESULT_INDEX.md` and the
  `FIGURE_GUIDE.md` text for `dfig01`, not `dfig01`'s own rendered headline.
- **`dfig08`** cross-references "`dfig01` panel (c)" for the coverage
  consequence of estimator support size — that cross-reference is about the
  whole k=1..20 curve, not a specific k, so it is unaffected either way.
- `RESULT_INDEX.md` (analysis document, predates the figure suite) is the
  one place that states k=4 as a headline narrative point outside of
  `dfig01` itself; it does not reference k=10 in prose (k=10 only appears
  there as a table column and in the separate pre-declared-claims context).
- `COMPLETE_DOCUMENTATION.md` was searched for any stated operating-point
  assumption (k=4, k=10, or otherwise) and contains none — it does not
  weigh in either way. `AGENT_BRIEF_spatial_and_mechanism_figures.md` does
  not exist anywhere in this repository (not under any path), so it could
  not be checked; if it exists outside this working tree, check it
  separately.

## 4. Does the current caption/annotation match the current data?

Yes and no, depending on which element you mean — both readings are
internally accurate to the CSV, they just describe different k:

- The **rendered headline sentence** ("32% ... to 89% at ten, for about 3.9
  km more survey") matches the k=1/k=10 rows of the CSV exactly (32.3% →
  89.0%, +3,881 m). Not a data bug.
- The **rendered panel (a) annotation** ("k=1 to k=4: 32% to 70% coverage for
  +1,432 m of survey") matches the k=1/k=4 rows exactly (32.3% → 70.3%,
  +1,432 m). Also not a data bug.
- **Both are computed live from the same source CSV at plot time** (per the
  script's own comment: "The heading numbers are read from the same curve
  the panels plot, so the sentence cannot drift from the figure underneath
  it") — so neither is a stale or mismatched number. The actual defect is
  that the figure asserts two different operating points as "the" one in two
  different places on the same canvas: the headline arrow-points-to-eye-line
  sentence says k=10, the in-panel arrow explicitly stops at k=4 and labels
  it, and the footer's "question remaining" line explicitly names k=4 as
  "the operating point." A reader has no way to tell from the figure alone
  which of the two is intended as the actual recommendation.
- This is confirmed on the current rendered PNG/PDF
  (`figures/discussion/dfig01_point_vs_set_tradeoff_v01.png`), not just in
  source: the exported image visibly carries both the k=10 headline and the
  k=4 in-chart arrow/label simultaneously.

## Summary for Kevin/Tharun

- No commit, comment, or docstring anywhere records a decision to move
  `dfig01`'s headline from k=4 to k=10, or explains why k=10 was chosen for
  the headline while k=4 remains in the panel annotation, the footer, and
  the design doc. This looks like an authoring inconsistency baked in when
  the figure script was first written (2026-08-20), not a reviewed change.
- The one place that reads as a deliberate, pre-existing "agreed" operating
  point is `RESULT_INDEX.md`'s single narrative sentence from 2026-08-16,
  which uses k=4 — four days before the figure script existed.
- The pre-declared statistical claim set uses k=5 and k=10, never k=4.
- Both k=4 and k=10 numbers on the current figure are numerically correct
  against the retained CSV; the problem is internal inconsistency about
  which one the figure is claiming as "the" operating point, not incorrect
  data.
