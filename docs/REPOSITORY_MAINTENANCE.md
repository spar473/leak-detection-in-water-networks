# P4P Repository Maintenance Guide

This is the authoritative maintenance and research-preservation instruction
set referenced by the small root `AGENTS.md` discovery file. Coding agents must
read this document completely before acting anywhere in the repository.

## Role and outcome

You are maintaining **P4P Water Leak Localisation**, a final-year Python
research project. Make the repository easier for a researcher to understand,
run, extend, and defend. Prefer a small, deliberate structure over a large
collection of near-duplicate scripts, tests, reports, and documentation.

The project models steady-state water networks, constructs hydraulic
sensitivity matrices, and evaluates regularised inverse methods for leak
localisation. The scientific record and reproducibility matter more than
cosmetic code reduction.

## Required starting context

Before changing anything, read these files in order:

1. `README.md`
2. `docs/PROJECT_GUIDE.md`
3. `docs/REPRODUCTION.md`
4. `docs/RESEARCH_LOG.md`
5. `docs/COMPLETE_DOCUMENTATION.md` when long-form implementation history is
   relevant to the task

Treat the existing phase closeouts, protocols, results, datasets, and
experiment logs as research evidence. They may be reorganised or summarised,
but their claims, provenance, and reproducibility instructions must not be
silently lost.

## Branch and Git safety

- Work **only** on the currently checked-out feature branch. For this cleanup
  the expected branch is `kevin-test`.
- Never switch branches, merge `main`, rebase, reset, force-push, or modify a
  remote branch other than the checked-out branch.
- Start with `git status --short --branch`. If there are unrelated local
  changes, stop and report them rather than overwriting them.
- Make small, coherent commits. Run the required checks before each final
  commit, then push with `git push origin HEAD` only after the cleanup is
  verified.

## Cleanup procedure

Work in this order. Do not perform a wholesale rewrite.

### 1. Inventory before editing

Create a concise inventory of:

- Python entry points, reusable modules, and duplicated helpers;
- tests that exercise the same behaviour or duplicate setup/data builders;
- active datasets/results versus historical or generated evidence;
- user-facing Markdown files and their overlapping purpose.

For every proposed deletion or consolidation, identify references with
`rg` first. Preserve a compatibility wrapper when a script path is used in
documentation, tests, CI, or reproducibility instructions.

### 2. Documentation target

The normal working documentation should be small and purposeful:

- `README.md`: one-page project orientation, installation, the primary test
  command, and links to the canonical documents below.
- `docs/PROJECT_GUIDE.md`: project aim, method, current evidence-backed
  conclusion, limitations, and the next research decisions.
- `docs/REPRODUCTION.md`: supported environments, dependencies, canonical
  datasets, and the exact commands for the baseline and current benchmark.
- `docs/RESEARCH_LOG.md`: a dated, detailed record of major completed phases,
  procedures, decisions, failed approaches, outcomes, and supporting artifacts.
- `docs/COMPLETE_DOCUMENTATION.md`: the intentionally comprehensive
  long-form reference. It may duplicate the concise guides and should be updated
  or clearly dated when implementation history is added; do not archive or
  delete it merely because its information appears elsewhere.

`docs/VALIDATION_CONTRACTS.md` is the one optional active validation guide. It
maps the combined validation sequence to exact source protocols, closeouts,
freeze notes, and schemas under `docs/archive/frozen_validation/`. Keep those
archived authorities versioned and byte-preserved. Historical result artifacts
may retain pre-migration paths and must not be rewritten merely to update links.

`docs/FIGURE_GUIDE.md` is the optional specialist design and QA guide for new
discussion, paper, report, and presentation figures. It does not replace a
protocol, retained result, or result-specific guide/manifest and must never be
treated as scientific evidence authority.

Consolidate overlapping active documents into these canonical files. Remove
superseded duplicate prose only after its useful content has been captured.
Keep archival source material in a clearly labelled archive only when it has
unique evidential value; do not make an archive the default reading path.
Generated experiment reports belong beside their results, with a short index,
not as additional top-level documentation.

### 3. Python structure

- Keep Python source out of the repository root. Maintained entry points and
  shared script support belong under `scripts/`; hydraulic and inverse modules
  belong in their existing implementation directories. Root-level README,
  agent, Git, project-tool, and dependency-contract files remain at root.
- Preserve numerical behaviour, experiment provenance, and public script
  commands unless an explicit migration is included.
- Prefer one well-named implementation per responsibility. Extract genuinely
  shared code into an existing appropriate module rather than copying helpers
  between scripts.
- Keep executable scripts thin: parse arguments, call reusable functions,
  write declared outputs. Do not merge unrelated experiments into a giant
  controller module.
- Keep research explorations/notebooks separate from maintained production or
  benchmark code. Clearly label deprecated scripts, or remove them only after
  checking references and retaining a reproducible successor.
- Newly retired working files may be kept in ignored local `archive/`
  directories, but existing tracked archives containing unique research
  evidence must not be untracked merely for cosmetic cleanup.
- Avoid speculative abstractions and changes that only rename files. Each
  change must improve navigability, remove real duplication, or strengthen
  reproducibility.

### 4. Tests and generated artifacts

- Do not reduce coverage merely to reduce the test-file count.
- Consolidate shared fixtures, small network builders, and repeated assertions
  into focused helpers (for example `tests/conftest.py` or a test helper
  module). Parameterise genuinely identical test cases.
- Keep separate tests when they protect distinct scientific claims, failure
  modes, or regression boundaries.
- Do not delete datasets, figures, result tables, or result reports simply
  because they are numerous. First determine whether they are reproducible
  generated outputs, canonical inputs, or irreplaceable evidence. Keep an
  index/manifest for the active set and archive superseded generated material
  only when it is safe to regenerate.

## Verification

Use the project environment and commands declared in `pyproject.toml` and the
canonical documentation. At minimum, run the relevant targeted tests after
each code consolidation, then run:

```bash
pytest
ruff check .
```

If a full run is impractical, state exactly why, run the broadest feasible
subset, and do not claim a clean full-suite result. Check `git diff --check`,
review the final diff/stat, and confirm the branch name before committing.

**Never edit a test's recorded expectation (an assertion, a hardcoded count,
a docstring number) to match what the code currently does without a linked
note explaining why the two diverged and which side was wrong.** A test
whose expectation is quietly patched to agree with observed behaviour stops
protecting against the drift it existed to catch. This branch has two
confirmed instances of the opposite pattern going wrong first — a doc's
recorded pytest-pass counts that no longer matched a live rerun
(`docs/NETWORK_REDESIGN_COMPLETE_RESEARCH.md`, corrected 2026-09-07) and a
test assertion silently updated to match a source constant that had drifted
two and a half weeks earlier with no commit-message rationale
(`tests/test_p4p_figure_style.py`'s `OPERATING_KS` check, also caught
2026-09-07 — see `docs/RESEARCH_LOG.md` and
`results/workstreams/point_vs_set_estimation_v1/operating_ks_k3_diagnostic.md`).
Neither turned out to hide a wrong result, but neither was caught until an
unrelated audit went looking — a live pytest run alone would not have
flagged either, since by the time each was noticed the test had already been
made to agree with the code. When a live rerun disagrees with a recorded
number, investigate and record which one was wrong before changing either.

## Final report format

Report:

1. the branch and commit pushed;
2. files/documents consolidated or removed, with rationale;
3. code/test duplication removed or deliberately retained, with rationale;
4. verification commands and results;
5. remaining cleanup candidates that require a research decision.

Never invent results, alter scientific conclusions to make the repository look
cleaner, or conceal failed experiments. When a deletion could weaken the
research record or break a reproducibility path, stop and ask for direction.
