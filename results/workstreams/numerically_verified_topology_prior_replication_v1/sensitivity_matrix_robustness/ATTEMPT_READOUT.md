# Incomplete robustness packaging attempt

The first separate sensitivity-matrix run completed the representative n45
network and retained partial n60 matrix packages. A non-finite larger-network
sensitivity matrix then reached the inverse solver, which correctly rejected
it, but the robustness runner had not yet converted that expected hydraulic
failure into a retained unavailable-inversion row.

No primary frozen sensitivity matrix or replication output changed. This
directory is preserved as an incomplete robustness attempt. The corrected
failure-retaining runner writes to `../sensitivity_matrix_robustness_v2/`.
