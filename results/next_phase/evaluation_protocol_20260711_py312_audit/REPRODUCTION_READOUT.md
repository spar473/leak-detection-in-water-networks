# Phase 0 Python 3.12 Reproduction Audit

Status: **TESTS PASS; OUTPUTS ARE NOT ENVIRONMENT-EQUIVALENT**.

The exact baseline commit passed all 144 tests under the declared Python 3.12 lock. The original Phase 0 outputs remain frozen because several selection-dependent tables change materially under the locked dependency versions.

- Selected-parameter rows changed: 179/864.
- Calibration-selection rows changed: 66/384.
- Original graph-primary better/tied/worse: 30/34/32.
- Python 3.12 graph-primary better/tied/worse: 42/25/29.
- Original 0.80 coverage feasible/met: 25/11.
- Python 3.12 0.80 coverage feasible/met: 30/15.
- Original 0.90 coverage feasible/met: 18/6.
- Python 3.12 0.90 coverage feasible/met: 24/10.

Decision: preserve the original Phase 0 evidence as the commit-level baseline tied to its recorded environment. Treat this package as environment-sensitivity evidence. All future phases must use one declared environment without mixing selection results across locks.
