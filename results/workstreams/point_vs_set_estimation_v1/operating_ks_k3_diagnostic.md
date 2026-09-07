# `OPERATING_KS`/k=3 diagnostic: silently patched test, not a data problem

Read-only diagnostic, written as part of the 2026-09-07 post-merge blindspot
pass on `s2-research-final`. Nothing in `create_point_vs_set_synthesis_figures.py`,
its figures, or the underlying evidence was modified while producing this
note. This note does not decide whether adding k=3 was the right call — that
is for Kevin and Tharun, consistent with how
[dfig01_operating_point_diagnostic.md](dfig01_operating_point_diagnostic.md)
handled the adjacent k=4-vs-k=10 question.

## 1. What happened, precisely

`OPERATING_KS`, the module-level constant in
`scripts/visual_reports/create_point_vs_set_synthesis_figures.py` that fixes
which k values the operating-point tables and figures (`dfig05`, `FIGURE_04`,
`PFIGURE_04`, and the regression test) report, changed once in this branch's
history:

| Commit | Date | Change |
|---|---|---|
| `549f13a` "Add reproducible point-versus-set synthesis figures" | 2026-08-20 21:05 | Introduces `OPERATING_KS = (1, 5, 10)` and, in the same commit, `tests/test_p4p_figure_style.py::test_operating_point_values_come_from_the_retained_curve`, whose docstring reads "The k=1/5/10 table is read, never transcribed" and whose body asserts `list(synthesis.OPERATING_KS) == [1, 5, 10]`. |
| `0bc29a5` "Updated point and set estimation plots" | 2026-08-20 21:56 (51 minutes later) | Changes `OPERATING_KS` to `(1, 3, 5, 10)` and adds `oracle_ml` to `OPERATING_ORDER`. Does **not** touch `tests/test_p4p_figure_style.py` — confirmed by diffing that commit against the file. The commit message gives no rationale for either change. |

From this point (2026-08-20 21:56) until the `s2-research-final` merge, the
test's hardcoded `[1, 5, 10]` no longer matched the source constant
`(1, 3, 5, 10)`, so
`test_operating_point_values_come_from_the_retained_curve` would have failed
on any run of `pytest tests/test_p4p_figure_style.py` in that window —
`list((1, 3, 5, 10)) == [1, 5, 10]` is `False`.

The only other commit ever to touch this test file is `c3c1ddf` "Merge
point-estimation validation workstream" (2026-09-07), which changed the
docstring to "The k=1/3/5/10 table is read, never transcribed" and the
assertion to `[1, 3, 5, 10]` — i.e. brought the test back in line with the
constant it had drifted out of sync with roughly two and a half weeks
earlier. `git log -p` on this file shows no commit message or comment
anywhere explaining why `OPERATING_KS` was extended, or why the test was
updated to match rather than the source constant being reverted to match the
test.

## 2. Is this a cherry-picking / silent-retuning problem?

`docs/S2_RESEARCH_SCOPE.md` requires "predeclared metrics" and prohibits
silently retuning "while evaluating point versus set outputs" — the concern
this rule guards against is choosing which result to report *after* seeing
how it looks. Three structural facts argue this specific change is not that:

- The change is **purely additive**: k=3 was inserted into an existing
  `(1, 5, 10)` sweep; no k value already present was removed, substituted,
  or reordered around a result.
- Coverage and burden are **monotone non-decreasing in k by construction**
  (the test's own comment states this, and it is the reason the test can
  assert `coverages[i] <= coverages[i+1]` rather than checking exact
  values) — inserting an intermediate reporting point cannot make any
  *other* k's number look better or worse; each k's coverage/burden is read
  independently off the same fixed curve regardless of which other k values
  are also shown.
- The extended `(1, 3, 5, 10)` set is used **uniformly** across `dfig05`,
  `FIGURE_04`, and `PFIGURE_04` — all three are internally self-consistent
  on it (confirmed in `dfig01_operating_point_diagnostic.md` §3) — which
  reads as a deliberate figure-design decision (denser sweep for a clearer
  trade-off curve) made once, in the same working session the whole figure
  suite was authored in, not a later selective edit to one figure after
  seeing its numbers.

No pre-registration document fixes the point-vs-set operating-k sweep in
advance of `549f13a`/`0bc29a5` — unlike the network-redesign workstream's
`PREREGISTRATION.json`, there is no equivalent artifact for this workstream
(checked: no `*PREREGIST*` file under `results/workstreams/point_vs_set_estimation_v1*/`
addresses operating-k; `SCORING_CONFOUND_PREREGISTRATION.md` pre-registers a
different, unrelated sub-study). So there is no fixed prior spec that k=3
either honours or violates — the entire figure suite, including its k-sweep,
was authored and iterated in one working session on 2026-08-20.

## 3. What is and isn't a problem here

**Not a data-integrity problem.** No headline claim or figure currently
misstates a number because of this. `dfig05`/`FIGURE_04`/`PFIGURE_04` and the
now-corrected test are all consistent with the same `(1, 3, 5, 10)` constant
the code has used since 51 minutes into the workstream's first day.

**Is a process-governance gap.** The test existed specifically — per its own
docstring — to catch exactly this kind of silent drift between a transcribed
expectation and the live constant, and it did not catch it: the constant
changed, the test went stale and (if run) failing, and it sat that way,
seemingly unnoticed, for about two and a half weeks until a merge commit
quietly brought it back in sync with no note, diagnostic, or RESEARCH_LOG
entry recording that it had ever diverged. This is the same *pattern* as the
NETWORK_REDESIGN_COMPLETE_RESEARCH.md test-pass-count finding from this same
blindspot pass (a recorded expectation edited to match observed behaviour
rather than the discrepancy being investigated and explained at the time it
appeared) — but unlike that finding, this one turns out not to change any
retained claim, because the underlying data change (adding a k) is
non-adversarial to begin with.

## Summary for Kevin/Tharun

- `OPERATING_KS` changed from `(1, 5, 10)` to `(1, 3, 5, 10)` once, on
  2026-08-20, with no recorded rationale in the commit message, a comment,
  or `FIGURE_GUIDE.md`.
- The regression test written to guard against exactly this kind of drift
  fell out of sync with the constant for about two and a half weeks and was
  silently corrected at merge time (`c3c1ddf`, 2026-09-07) rather than
  investigated when it first diverged.
- Structurally (additive, monotone-curve, uniformly applied across three
  figures), this does not look like retuning to favour a result — but no
  pre-registration document exists either way to confirm k=3 was planned in
  advance, so a clean "this was always intended" claim cannot be made from
  retained evidence alone.
**Closed out 2026-09-07.** Kevin's ruling: the content question (was k=3
legitimate) is resolved as a denser reporting sweep, additive only, decided
in the same session the figure suite was authored — see the rationale note
in `docs/RESEARCH_LOG.md`'s "Post-merge blindspot pass" entry and the
resulting `point_vs_set_estimation` section of `docs/PROJECT_GUIDE.md`. The
*process* gap (a failing test silently patched to match code with no note,
for ~2.5 weeks) is tracked separately as a standing-rule candidate in
`docs/REPOSITORY_MAINTENANCE.md`, since it is a repository-hygiene concern
independent of whether k=3 itself was a good decision.
