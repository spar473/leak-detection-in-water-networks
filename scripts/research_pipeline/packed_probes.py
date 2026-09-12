"""Legacy packed probe, extracted without changing its numerical behavior."""
from __future__ import annotations

import numpy as np
from network_design.build_sensitivity_validation import make_presolve

from research_pipeline import nonlinear_estimation as nle


class ExactPackedProbe:
    """Warm-started exact-reduced probe for one packed-parent demand state."""

    def __init__(self, arm: object, demands: np.ndarray, sensor_nodes: list[int]):
        self.arm = arm
        self.solver = arm.solver
        self.demands = np.asarray(demands, dtype=float)
        self.sensor_nodes = [int(node) for node in sensor_nodes]
        initial = make_presolve(arm)(self.demands, None, None)
        baseline = self.solver.solve(self.demands, leaks=None, initial_heads=initial)
        if not float(baseline["residual"]) < float(self.solver.tolerance):
            raise RuntimeError(f"exact baseline residual is unacceptable: {baseline['residual']}")
        self.baseline_heads = np.asarray(baseline["heads"], dtype=float)
        self.baseline_record = baseline

    def full_heads(self, node: int, magnitude: float) -> tuple[np.ndarray, dict]:
        leaks = np.zeros(self.solver.num_nodes, dtype=float)
        leaks[int(node)] = float(magnitude)
        solution = self.solver.solve(
            self.demands, leaks=leaks, initial_heads=self.baseline_heads
        )
        residual = float(solution.get("residual", np.inf))
        scale = max(float(np.sum(self.demands)), np.finfo(float).tiny)
        if not np.isfinite(residual) or residual / scale >= nle.RELATIVE_CONTINUITY_TOLERANCE:
            initial = make_presolve(self.arm)(self.demands, leaks, self.baseline_heads)
            solution = self.solver.solve(self.demands, leaks=leaks, initial_heads=initial)
        heads = np.asarray(solution["heads"], dtype=float)
        return heads - self.baseline_heads, solution
