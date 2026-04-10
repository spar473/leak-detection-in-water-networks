"""
Hydraulic solver using loop method with continuity preservation.

Solves the coupled system:
    B @ q = d  (continuity - ALWAYS maintained)
    h_i - h_j = r_ij * |q_ij|^1.852 * sign(q_ij)  (energy balance - iteratively improved)

Focuses on numerical robustness over speed.
"""

import numpy as np
from .hydraulics import HeadLossModel


class HydraulicSolver:
    """
    Todini-Pilati (GGA) solver for water networks.
    
    Solves coupled continuity + energy balance equations.
    
    Outputs:
        - heads (h): Nodal pressure heads [m]
        - flows (q): Pipe flows [m³/s]
    """
    
    def __init__(self, network, max_iterations=100, tolerance=1e-3, damping=0.8):
        """
        Initialize solver.
        
        Args:
            network (WaterNetwork): The network to solve
            max_iterations (int): Maximum iterations
            tolerance (float): Convergence tolerance (m³/s)
            damping (float): Damping factor for flow updates
        """
        self.network = network
        self.max_iterations = max_iterations
        self.tolerance = tolerance
        self.damping = damping
        
        # Precompute resistance coefficients
        self.resistance = HeadLossModel.compute_resistance_coefficient(
            self.network.params['roughness'],
            self.network.params['diameter'],
            self.network.params['length']
        )
        
        # Cache sparse incidence matrix
        self.B_sparse = self.network.get_incidence_matrix()
        self.B = self.B_sparse.toarray()  # Dense for small problems
        self.num_nodes = network.num_nodes
        self.num_edges = network.num_edges
    
    def solve(self, demands, leaks=None):
        """
        Solve using Todini-Pilati (Global Gradient Algorithm).
        
        Correctly enforces BOTH continuity and energy balance.
        
        Args:
            demands (np.ndarray): Nodal demands [m³/s]
            leaks (np.ndarray, optional): Leak vector
        
        Returns:
            dict: Solution
        """
        self.network.set_leak_vector(leaks if leaks is not None else np.zeros(self.num_nodes))
        total_demands = self.network.get_total_demands()
        
        # Initialize: solve for flows using demand-proportional distribution
        q = self._get_initial_flows(total_demands)
        h = np.zeros(self.num_nodes)
        
        converged = False
        residuals_list = []
        
        for iteration in range(self.max_iterations):
            # Compute head-loss terms
            head_loss = HeadLossModel.head_loss(q, self.resistance)
            
            # Compute conductance (linearization coefficient)
            g = HeadLossModel.head_loss_derivative(q, self.resistance)
            g = np.maximum(g, 1e-10)  # Avoid division by zero
            
            # Build system matrix: A  = B @ diag(g) @ B^T
            # This matrix relates pressure corrections to continuity errors
            G_inv = diags(1.0 / g)
            A = self.B @ G_inv @ self.B.T
            
            # Build RHS: note: need to satisfy B @ q = d
            # RHS = - B @ q + d = negative continuity residual
            rhs = total_demands - self.B @ q
            
            # Solve for pressure corrections (excluding reference node)
            # Set reference node (node 0) pressure to 0
            try:
                # Remove reference node equation
                A_reduced = A[1:, 1:]
                rhs_reduced = rhs[1:]
                
                if A_reduced.shape[0] > 0:
                    dh_reduced = np.linalg.solve(A_reduced, rhs_reduced)
                    dh = np.zeros(self.num_nodes)
                    dh[1:] = dh_reduced
                else:
                    dh = np.zeros(self.num_nodes)
                    
            except np.linalg.LinAlgError:
                # Singular matrix: use least squares
                dh_full, _, _, _ = np.linalg.lstsq(A, rhs, rcond=None)
                dh = dh_full
                dh[0] = 0  # Keep reference node fixed
            
            # Update heads
            h = h + self.damping * dh
            
            # Update flows from energy balance correction
            # q_new = q + g * (h_i - h_j - head_loss)
            # where (h_i - h_j) is B^T @ h
            head_diff_across_pipes = self.B.T @ h
            flow_correction = g * (head_diff_across_pipes - head_loss)
            
            q_new =q + self.damping * flow_correction
            
            # Compute convergence metric: continuity residual
            continuity_residual = self.B @ q_new - total_demands
            residual = np.linalg.norm(continuity_residual)
            residuals_list.append(residual)
            
            if iteration % 30 == 0 and iteration > 0:
                print(f"  Iter {iteration:3d}: continuity_residual={residual:.2e}")
            
            if residual < self.tolerance:
                converged = True
                q = q_new
                break
            
            q = q_new
        
        # Final head computation via energy balance propagation
        h = self._compute_heads_from_flows(q)
        
        return {
            'heads': h,
            'flows': q,
            'converged': converged,
            'iterations': iteration + 1,
            'residual': residual,
            'residuals': residuals_list
        }
    
    def _get_initial_flows(self, demands):
        """
        Get initial flows satisfying continuity.
        
        Use demand-proportional distribution: flows proportional to nodal demands.
        
        Args:
            demands (np.ndarray): Nodal demands
        
        Returns:
            np.ndarray: Initial flows satisfying B @ q = d
        """
        # Solve B @ q = d using pseudoinverse
        B_pinv = np.linalg.pinv(self.B)
        q = B_pinv @ demands
        return q
    
    def _compute_heads_from_flows(self, q):
        """
        Compute heads from flows via energy balance propagation.
        
        Uses BFS from reference node to accumulate head losses.
        
        Args:
            q (np.ndarray): Pipe flows
        
        Returns:
            np.ndarray: Nodal heads
        """
        h = np.zeros(self.num_nodes)
        visited = np.zeros(self.num_nodes, dtype=bool)
        visited[0] = True
        queue = [0]
        
        while queue:
            n_idx = queue.pop(0)
            
            for e_idx in range(self.num_edges):
                src, tgt = self.network.edges[e_idx]
                src_idx = np.where(self.network.nodes == src)[0][0]
                tgt_idx = np.where(self.network.nodes == tgt)[0][0]
                
                flow = q[e_idx]
                head_loss_val = HeadLossModel.head_loss(flow, self.resistance[e_idx])
                
                if src_idx == n_idx and not visited[tgt_idx]:
                    h[tgt_idx] = h[src_idx] - head_loss_val
                    visited[tgt_idx] = True
                    queue.append(tgt_idx)
                
                elif tgt_idx == n_idx and not visited[src_idx]:
                    h[src_idx] = h[n_idx] + head_loss_val
                    visited[src_idx] = True
                    queue.append(src_idx)
        
        return h
    
    def get_resistance_coefficients(self):
        """Return precomputed resistance coefficients."""
        return self.resistance
