# Phase 2 Generation Attempt 1 — Failed Before Numerical Work

- Status: environment dependency failure.
- Networks generated: 0.
- Hydraulic cases run: 0.
- Failure: `ModuleNotFoundError: No module named 'requests'` while importing
  `scripts/generate_realistic_map_network.py`.
- Preserved files: the preregistered protocol snapshot and this readout.
- Amendment: add the project-locked `requests==2.32.3` package to the same
  Python 3.12 environment, then restart in the untouched authoritative output
  directory.

No scientific threshold, case, seed, solver setting, or generator setting was
changed in response to this failure.
