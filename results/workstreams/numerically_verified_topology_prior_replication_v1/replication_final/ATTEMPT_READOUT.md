# Incomplete calibration execution

This directory preserves an incomplete two-leak calibration execution and is
not an authoritative replication result.

- Expanded Gate 1 had passed before the attempt began.
- The command wrapper reached its 120-second runtime ceiling and terminated the
  process before calibration aggregation or selection freezing completed.
- Twenty-eight per-dataset files (14 dataset pairs) had been written; no grid
  summary, selection file, or selection snapshot was produced.
- No corrected test stage was entered and no corrected test file was read.

No file in this directory is resumed or overwritten. The authoritative fresh
execution starts in `../replication_final_v2/` with a longer runtime wrapper.
