# Superseded calibration package

This package is not authoritative and no corrected test stage was run from it.

- The two-leak calibration completed with 230,880 valid solves and froze 640
  selections.
- Independent reconciliation of the derived one-leak calibration found 43
  invalid unrestricted Ridge solves out of 461,760. All were noisy,
  candidate-space, zero-penalty cases.
- The runner wrote a one-leak snapshot despite those invalid configurations;
  that snapshot is rejected and must not authorize test access.
- Both snapshots record `test_files_read: false`, and neither test directory
  exists.

Freeze amendment 3 expands numerical validation across both leak views and
adds a hard calibration-validity guard. The fresh authoritative execution is
`../replication_final_v3/`.
