# Candidate-Density Study — Pre-declaration Addendum 1

- **Date:** 2026-09-22
- **Amends:** `docs/CANDIDATE_DENSITY_PREDECLARATION.md` (unchanged; this
  addendum is additive).
- **Location in repo:** `docs/CANDIDATE_DENSITY_ADDENDUM_01.md`. Its SHA-256
  is pinned in every manifest alongside the pre-declaration's.

## Trigger

G0 failed on the first tensor build. No inference, pilot, G1 or G2 result
existed when this addendum was written; the only outcome seen is the G0 gate
itself.

- **Build environment:** system Python 3.12.10, numpy 2.5.1, scipy 1.18.1.
- **Comparison:** all 30 retained-column comparisons differed at bit level.
  The maximum absolute differences were:

| State | max \|diff\| |
| --- | --- |
| 195 | 8.44e-15 |
| 34 | 6.57e-14 |
| 114 | 2.60e-13 |

- **C6 ≡ C9:** bit-identical in all three states.

## Finding

- **The retained tensor came from a different environment.** The manifest of
  `A_exact_reduced.npy` records Python 3.12.12 and numpy 2.0.0, which is the
  repo `.venv` environment.
- **The anchor used that tensor as a frozen input.** `E2_matched_20260912`
  consumed it while running inference under system Python.
- **The anchor's provenance is therefore split:**
  - sensitivity tensor built in the `.venv` environment;
  - inference run in the system environment.

## Change

1. **The 178-column sensitivity tensor** (`01_sensitivity_pool178/`) is built
   in the environment recorded in the retained tensor's manifest.
   - Python, numpy and scipy versions must match that manifest exactly. The
     build step asserts this and fails hard on mismatch.
   - This is the only step that uses that environment.
2. **Everything else stays in the §2 system environment:** inference,
   selection, slicing, metrics and figures, still asserted as before.
3. **The build is preceded by two checks:**
   - the retained tensor's manifest environment is read and recorded;
   - the `E2_matched_20260912` manifest's input hash for the sensitivity
     tensor equals the SHA-256 of the retained `A_exact_reduced.npy`.

   If either check fails, stop.

## Unchanged

- **G0 still requires bit identity, exactly as declared in §4.** No tolerance
  is introduced.
- **If G0 fails in the retained environment, the study stops.** No further
  change is made without a new dated addendum.
- **All other sections of the pre-declaration stand as written.**

## Disposition of the failed attempt

- **Where it goes:** the system-Python tensor and its G0 outputs move to
  `01_sensitivity_pool178/attempt_01_system_python_g0_fail/`.
- **How it is marked:** an `attempt_disposition.json` records the
  disposition `g0_fail_environment_drift`.
- **How it is used:** it is kept as a record, and is excluded from every
  analysis, table and figure.
