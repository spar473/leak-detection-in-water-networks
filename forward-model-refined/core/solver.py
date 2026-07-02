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

    def __init__(self, network, max_iterations=200, tolerance=1e-3, relax=0.4):
        self.network = network
        self.max_iterations = max_iterations
        self.tolerance = tolerance
        self.relax = relax

        self.r = HeadLossModel.compute_resistance_coefficient(
            network.params["roughness"],
            network.params["diameter"],
            network.params["length"],
        )

        self.B = network.get_incidence_matrix().toarray()
        self.num_nodes = network.num_nodes
        self.num_edges = network.num_edges
        self.edge_src_idx = np.array(
            [np.where(self.network.nodes == src)[0][0] for src, _ in self.network.edges],
            dtype=int,
        )
        self.edge_tgt_idx = np.array(
            [np.where(self.network.nodes == tgt)[0][0] for _, tgt in self.network.edges],
            dtype=int,
        )

    def solve(self, demands, leaks=None):
        """
        Solve for heads and flows.

        Returns a dict with the same keys the rest of the project expects.
        """
        base_demands = np.asarray(
            self.network.demands if demands is None else demands,
            dtype=float,
        )
        if len(base_demands) != self.num_nodes:
            raise ValueError(
                f"Demand vector length must match num_nodes ({self.num_nodes}); got {len(base_demands)}"
            )

        leak_vector = (
            np.zeros(self.num_nodes, dtype=float)
            if leaks is None
            else np.asarray(leaks, dtype=float)
        )
        if len(leak_vector) != self.num_nodes:
            raise ValueError(
                f"Leak vector length must match num_nodes ({self.num_nodes}); got {len(leak_vector)}"
            )
        self.network.set_leak_vector(leak_vector)

        d = (base_demands + leak_vector).astype(float, copy=True)
        imbalance = float(np.sum(d))
        if abs(imbalance) > 1e-12:
            d[0] -= imbalance

        if self.num_nodes == 1:
            return {
                "heads": np.zeros(1),
                "flows": np.zeros(self.num_edges),
                "converged": True,
                "iterations": 0,
                "residual": 0.0,
                "residuals": [0.0],
                "balanced_demands": d.copy(),
            }

        def continuity_residual(h_unknown):
            heads = np.zeros(self.num_nodes, dtype=float)
            heads[1:] = h_unknown
            flows = self._flows_from_heads(heads)
            return (self.B @ flows - d)[1:]

        result = root(
            continuity_residual,
            np.zeros(self.num_nodes - 1, dtype=float),
            method="hybr",
            options={"maxfev": max(2000, self.max_iterations * 20)},
        )

        heads = np.zeros(self.num_nodes, dtype=float)
        heads[1:] = result.x
        flows = self._flows_from_heads(heads)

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
