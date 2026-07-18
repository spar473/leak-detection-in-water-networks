# Superseded two-leak calibration attempt

This directory preserves the first corrected two-leak calibration attempt. It
is not an authoritative replication result and its selections must not be used.

- The attempt evaluated 230,880 solves and retained 17,760 grid-summary rows.
- All bounded NNLS, positive-Ridge, and graph-positive-Ridge solves passed the
  frozen numerical diagnostics.
- The unrestricted Ridge comparator had 105 invalid solves across 17
  configuration rows, all associated with the zero-penalty candidate-space
  solve under noisy measurements.
- The failures comprised 73 production stationarity failures, 30 independent
  reference stationarity failures, and 2 cases failing both checks.
- The failure was traced to scale-sensitive numerical-rank choices in the
  unrestricted least-squares implementations, not to a bounded objective or
  the topology prior.
- `calibration_selection_snapshot.json` records `test_files_read: false`.
  No corrected test stage was run from these selections.

The attempt is superseded by `../replication_final/`, which is governed by
freeze amendment 2 and the expanded Gate 1 validation. Its files remain here
as immutable audit evidence.
