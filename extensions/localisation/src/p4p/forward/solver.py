"""
Hydraulic solver for water networks using a head-based nonlinear solve.

The solver treats node 0 as the reference head and solves continuity at the
remaining nodes. Pipe flows are recovered from Hazen-Williams head loss, so the
energy equation is satisfied by construction.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import root

from .hydraulics import HeadLossModel


class HydraulicSolver:
    """
    Hydraulic solver for a `WaterNetwork`.

    Conventions:
    - Positive demand means water leaves the network at that node.
    - Node 0 is the compensating source when leaks add extra demand.
    - Head at node 0 is fixed to 0 as a reference.
    """

    def __init__(
        self,
        network,
        max_iterations=200,
        tolerance=1e-3,
        relax=0.4,
        root_tolerance=1e-9,
        source_index=0,
    ):
        self.network = network
        self.max_iterations = max_iterations
        self.tolerance = tolerance
        self.relax = relax
        self.root_tolerance = float(root_tolerance)
        self.source_index = int(source_index)

        self.r = HeadLossModel.compute_resistance_coefficient(
            network.params["roughness"],
            network.params["diameter"],
            network.params["length"],
        )

        self.B = network.get_incidence_matrix().toarray()
        self.num_nodes = network.num_nodes
        self.num_edges = network.num_edges
        if not 0 <= self.source_index < self.num_nodes:
            raise ValueError("source_index must identify a node in the network")
        self.unknown_indices = np.asarray(
            [index for index in range(self.num_nodes) if index != self.source_index],
            dtype=int,
        )
        self.edge_src_idx = np.array(
            [np.where(self.network.nodes == src)[0][0] for src, _ in self.network.edges],
            dtype=int,
        )
        self.edge_tgt_idx = np.array(
            [np.where(self.network.nodes == tgt)[0][0] for _, tgt in self.network.edges],
            dtype=int,
        )

    def solve(
        self,
        demands=None,
        leaks=None,
        initial_heads=None,
        *,
        source_head=0.0,
        leak_coefficients=None,
        leak_exponent=0.5,
    ):
        """
        Solve for heads and flows.

        Returns a dict with the same keys the rest of the project expects.
        """
        base_demands = np.asarray(
            self.network.demands if demands is None else demands,
            dtype=float,
        )
        if base_demands.shape != (self.num_nodes,):
            raise ValueError(f"demands must have shape ({self.num_nodes},)")

        leak_vector = np.zeros(self.num_nodes, dtype=float) if leaks is None else np.asarray(leaks, dtype=float)
        if leak_vector.shape != (self.num_nodes,):
            raise ValueError(f"leaks must have shape ({self.num_nodes},)")
        leak_coefficients = (
            np.zeros(self.num_nodes, dtype=float)
            if leak_coefficients is None
            else np.asarray(leak_coefficients, dtype=float)
        )
        if leak_coefficients.shape != (self.num_nodes,):
            raise ValueError(f"leak_coefficients must have shape ({self.num_nodes},)")
        source_head = float(source_head)
        leak_exponent = float(leak_exponent)
        if not np.isfinite(source_head):
            raise ValueError("source_head must be finite")
        if not np.all(np.isfinite(leak_coefficients)) or np.any(leak_coefficients < 0.0):
            raise ValueError("leak_coefficients must be finite and non-negative")
        if not np.isfinite(leak_exponent) or leak_exponent <= 0.0:
            raise ValueError("leak_exponent must be finite and positive")

        fixed_demands = (base_demands + leak_vector).astype(float, copy=True)

        def balanced_demands(heads):
            pressure_leaks = leak_coefficients * np.power(np.maximum(heads, 0.0), leak_exponent)
            pressure_leaks[self.source_index] = 0.0
            result = fixed_demands + pressure_leaks
            imbalance = float(np.sum(result))
            if abs(imbalance) > 1e-12:
                result = result.copy()
                result[self.source_index] -= imbalance
            return result, pressure_leaks

        if self.num_nodes == 1:
            heads = np.asarray([source_head], dtype=float)
            d, pressure_leaks = balanced_demands(heads)
            self.network.set_leak_vector(leak_vector + pressure_leaks)
            return {
                "heads": heads,
                "flows": np.zeros(self.num_edges),
                "converged": True,
                "iterations": 0,
                "residual": 0.0,
                "residuals": [0.0],
                "balanced_demands": d.copy(),
                "pressure_dependent_leaks": pressure_leaks,
                "fixed_source_head": source_head,
                "leak_exponent": leak_exponent,
                "message": "single-node network",
            }

        emitter_scale = leak_coefficients * np.power(max(source_head, 0.0), leak_exponent)
        flow_scale = max(
            float(np.sum(np.abs(fixed_demands[self.unknown_indices]) + emitter_scale[self.unknown_indices])),
            1e-12,
        )

        def continuity_residual(h_unknown):
            heads = np.full(self.num_nodes, source_head, dtype=float)
            heads[self.unknown_indices] = h_unknown
            flows = self._flows_from_heads(heads)
            d, _ = balanced_demands(heads)
            return (self.B @ flows - d)[self.unknown_indices] / flow_scale

        if initial_heads is None:
            x0 = np.zeros(self.num_nodes - 1, dtype=float)
        else:
            initial_heads = np.asarray(initial_heads, dtype=float)
            if initial_heads.shape != (self.num_nodes,):
                raise ValueError(f"initial_heads must have shape ({self.num_nodes},)")
            x0 = initial_heads[self.unknown_indices]

        result = root(
            continuity_residual,
            x0,
            method="hybr",
            tol=self.root_tolerance,
            options={"maxfev": max(2000, self.max_iterations * 20)},
        )

        heads = np.full(self.num_nodes, source_head, dtype=float)
        heads[self.unknown_indices] = result.x
        flows = self._flows_from_heads(heads)
        d, pressure_leaks = balanced_demands(heads)
        self.network.set_leak_vector(leak_vector + pressure_leaks)

        continuity = self.B @ flows - d
        head_diff = heads[self.edge_src_idx] - heads[self.edge_tgt_idx]
        energy = head_diff - HeadLossModel.head_loss(flows, self.r)

        continuity_res = float(np.max(np.abs(continuity)))
        energy_res = float(np.max(np.abs(energy))) if len(energy) else 0.0
        residual = max(continuity_res, energy_res)

        return {
            "heads": heads,
            "flows": flows,
            "converged": bool(result.success and residual < self.tolerance),
            "iterations": int(getattr(result, "nfev", 0)),
            "residual": residual,
            "residuals": [residual],
            "balanced_demands": d.copy(),
            "pressure_dependent_leaks": pressure_leaks,
            "fixed_source_head": source_head,
            "leak_exponent": leak_exponent,
            "message": str(result.message),
        }

    def _flows_from_heads(self, heads):
        """Recover pipe flows from node heads via inverse Hazen-Williams."""
        head_diff = heads[self.edge_src_idx] - heads[self.edge_tgt_idx]
        magnitude = np.power(
            np.maximum(np.abs(head_diff), 0.0) / np.maximum(self.r, 1e-12),
            1.0 / HeadLossModel.ALPHA,
        )
        return np.sign(head_diff) * magnitude

    def _init_flows(self, d):
        """Legacy helper kept for compatibility with older exploratory scripts."""
        return np.linalg.pinv(self.B) @ d

    def _project_continuity(self, q_trial, d):
        """Legacy helper kept for compatibility with older exploratory scripts."""
        B_pinv = np.linalg.pinv(self.B)
        cont_error = self.B @ q_trial - d
        return q_trial - B_pinv @ cont_error

    def _heads_from_flows(self, q):
        """
        Approximate heads from flows by propagating pipe head losses from node 0.

        This is mainly retained for older exploratory code paths; `solve()` now
        computes heads directly.
        """
        h = np.zeros(self.num_nodes)
        visited = {i: False for i in range(self.num_nodes)}
        visited[0] = True

        queue = [0]
        while queue:
            node_idx = queue.pop(0)
            for edge_idx in range(self.num_edges):
                src_idx = self.edge_src_idx[edge_idx]
                tgt_idx = self.edge_tgt_idx[edge_idx]
                h_loss = HeadLossModel.head_loss(q[edge_idx], self.r[edge_idx])

                if src_idx == node_idx and not visited[tgt_idx]:
                    h[tgt_idx] = h[src_idx] - h_loss
                    visited[tgt_idx] = True
                    queue.append(tgt_idx)
                elif tgt_idx == node_idx and not visited[src_idx]:
                    h[src_idx] = h[node_idx] + h_loss
                    visited[src_idx] = True
                    queue.append(src_idx)

        return h
