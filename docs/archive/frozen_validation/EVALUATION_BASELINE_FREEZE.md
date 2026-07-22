# Evaluation Baseline Freeze Candidate

**Protocol:** `evaluation_protocol_20260711`  
**Status:** committed baseline; not tagged  
**Reviewed:** 2026-07-11

## Purpose

This record defines the isolated Phase 0 evaluation baseline before external
hydraulic validation begins. It distinguishes the code freeze, the research
freeze, and the optional repository tag.

## Code freeze scope

The intended code-freeze change set consists of:

- `scripts/build_evaluation_protocol.py`;
- `tests/test_evaluation_protocol.py`;
- `docs/EVALUATION_PROTOCOL.md`;
- the related active-document updates listed in the next-phase readout;
- the six files under
  `results/next_phase/evaluation_protocol_20260711/`.

The diff was reviewed as one coherent evaluation-protocol change. `git
diff --check` passes. No archived document, baseline dataset, or artifact under
`results/current/` is modified. No machine-specific absolute path occurs in the
new protocol source, test, protocol document, or six result files.

## Research freeze snapshot

- Branch at verification: `kevin-test`.
- Baseline commit: `1975b05b356bdb0a885c2aa9fdf661d109b0cb99`.
- Parent commit: `f1169138dba146de69c59133616055ba8df058ce`.
- Baseline commit subject: `Add grouped calibration and test evaluation protocol`.
- Working tree after the baseline commit: only the separate Phase 1 planning
  documents are uncommitted.
- Protocol split seed: `20260711`.
- Bootstrap resamples: `2000`.
- Reproduction command:

```bash
MPLCONFIGDIR=/tmp/p4p-mpl .venv/bin/python \
  scripts/build_evaluation_protocol.py \
  --output-dir results/next_phase/evaluation_protocol_20260711
```

### Verification outcome

- Full suite: `144 passed in 95.67s`.
- `git diff --check`: passed.
- Output inventory: exactly five machine-readable files plus one Markdown
  readout.
- Calibration/test overlap: zero.
- Duplicate sample IDs: zero.
- Hydraulic audit rows: 250.

### Independent temporary-directory reproduction

The protocol command was rerun after the baseline commit with output directed
to `/tmp/p4p-evaluation-protocol-reproduction`. The rerun completed with 2,800
split rows, 864 parameter rows, 576 candidate rows, and 250 hydraulic-audit
rows.

Four files reproduced byte-for-byte:

- `evaluation_config.yaml`;
- `split_manifest.csv`;
- `candidate_uncertainty_results.csv`;
- `hydraulic_failure_audit.csv`.

`parameter_selection_results.csv` retained the same 864-by-40 schema, all
non-numeric fields, selected lambdas, localisation metrics, support metrics,
and oracle gaps. Three parsed numeric cells differed, with maximum absolute
difference `1.01e-16` and maximum relative difference `1.17e-14`; these are
floating-point tail differences and do not change a selection or reported
claim.

`NEXT_PHASE_READOUT.md` is a curated post-generation readout. The generator
creates an initial shorter readout in a new directory and deliberately refuses
to overwrite an existing readout. Consequently, the committed expanded readout
is verified against the tables but is not byte-recreated by the command alone.
This is a documentation reproducibility limitation; the five machine-readable
artifacts remain numerically reproducible as described above.

### Artifact hashes

| File | SHA-256 |
| --- | --- |
| `NEXT_PHASE_READOUT.md` | `e335e03d40c492c41a0b185d5ad26cdda7741e52a6fecb89b91e6e0cb655d78f` |
| `candidate_uncertainty_results.csv` | `2103863ae2cd9ff633c169ae014c5c58c5ec0792ffa6a4cb6c522053e438f998` |
| `evaluation_config.yaml` | `a2a673fd38f73aed7177adb338f9adcb31943e1647620b8338ec62b0215303ca` |
| `hydraulic_failure_audit.csv` | `90afc1d1966b54f6ad47f59a7ce2ba4c4edb4ac5edccd689bc029ce22ee25b36` |
| `parameter_selection_results.csv` | `ff394d1d7ffe7330adcb692f91363fc1ed9fb0e1503cc31682dac5ccdc334b47` |
| `split_manifest.csv` | `3d446cd549374524a206b9270e637cf76f5b61c6467c46483c0aafe1a74e9713` |

## Environment record

The original baseline was produced and verified in this recorded environment:

- interpreter: CPython `3.11.5` at `.venv/bin/python`;
- platform: Apple silicon macOS;
- key installed versions: NumPy `2.4.6`, SciPy `1.17.1`, NetworkX `3.6.1`,
  scikit-learn `1.9.0`, pandas `3.0.3`, Matplotlib `3.11.0`, pytest `8.0.2`,
  Ruff `0.15.20`, and Pyright `1.1.411`.

The project declares Python `>=3.12,<3.13`, and `requirements-lock.txt` records
the intended Python 3.12 research environment. A clean CPython `3.12.13`
environment was subsequently created from that exact lock and the baseline
commit was extracted to an independent temporary directory. All 144 baseline
tests passed, but the generated numerical outputs were not environment
equivalent to the Python 3.11 baseline:

- `179/864` parameter-selection rows changed selected parameters;
- `66/384` calibration-selection rows changed;
- graph-primary better/tied/worse changed from `30/34/32` to `42/25/29`;
- the 0.80 candidate-policy feasible/met counts changed from `25/11` to
  `30/15`, and the 0.90 counts changed from `18/6` to `24/10`;
- the median graph-primary oracle gap remained `0.25` hops;
- the hydraulic-audit differences were limited to 80 initial-residual cells,
  with maximum absolute difference `1.22e-19`.

The reproduction status is therefore
`tests_passed_outputs_not_environment_equivalent`. The Python 3.11 result
package remains the authoritative frozen baseline; the Python 3.12 run is an
environment-sensitivity audit and does not replace or retrospectively
reinterpret it. Its six-file evidence package is
`results/next_phase/evaluation_protocol_20260711_py312_audit/`.
The audit package itself also reproduced byte-for-byte in a fresh output
directory.

The audit also exposed absolute source paths embedded in the historical
scenario-grid manifest. The post-baseline builder now rebases those paths to a
valid project-local dataset and result copy when available. This portability
fix does not modify the frozen baseline artifacts. `requirements.lock.txt`
remains a historical machine-specific freeze and is not the authoritative
research lock.

## Known research limitations

- Each sensor-density dataset has one generation seed, so the grouped split
  does not establish new-seed generalisation.
- Saved hydraulic evidence does not contain final heads or flows.
- Measurements and candidate sets remain synthetic.
- No external hydraulic engine or field-pressure validation is included in
  this baseline.
- Numerically sensitive selection and candidate-policy conclusions must be
  reproduced in one declared environment before cross-environment comparison.

## Commit and tag status

The Phase 0 baseline is isolated in the dedicated commit recorded above. The
recommended optional tag is `evaluation-protocol-20260711`, but no tag has been
created and none should be created without separate explicit approval. The
subsequent Phase 0 reproduction audit and Phase 1 evidence are not part of the
baseline commit.
