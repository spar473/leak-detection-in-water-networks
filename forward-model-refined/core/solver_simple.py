"""
Simplified, robust hydraulic solver using loop method.

Focuses on numerical stability over speed.
"""

import numpy as np
from core.hydraulics import HeadLossModel


class SimpleSolver:
    """
    Simplified iterative solver using loop corrections.
    
    Guarantees:
      - Continuity is ALWAYS maintained
      - Energy balance is iteratively improved
      - Numerically stable for realistic networks
    """
    
    def __init__(self, network, max_iterations=200, tolerance=1e-3, relax=0.3):
        """
        Args:
            network (WaterNetwork): Network
            max_iterations (int): Max iterations
            tolerance (float): Convergence tolerance (max node head change, m)
            relax (float): Relaxation parameter (0, 1] - lower = more stable
        """
        self.network = network
        self.max_iterations = max_iterations
        self.tolerance = tolerance
        self.relax = relax
        
        # Precompute resistance
        self.r = HeadLossModel.compute_resistance_coefficient(
            network.params['roughness'],
            network.params['diameter'],
            network.params['length']
        )
        
        self.B = network.get_incidence_matrix().toarray()
        self.num_nodes = network.num_nodes
        self.num_edges = network.num_edges
    
    def solve(self, demands, leaks=None):
        """Solve for heads and flows."""
        self.network.set_leak_vector(leaks if leaks is not None else np.zeros(self.num_nodes))
        d = self.network.get_total_demands()
        
        # Initialize flows satisfying continuity
        q = self._init_flows(d)
        
        convergence_history = []
        
        for it in range(self.max_iterations):
            # Compute heads from current flows
            h = self._heads_from_flows(q)
            
            # Check energy balance (loop closure errors)
            head_diff = self.B.T @ h  # head difference across each pipe
            head_loss = HeadLossModel.head_loss(q, self.r)
            error = head_diff - head_loss  # Should be zero
            
            # Convergence metric: max head imbalance per pipe (m)
            conv_metric = np.max(np.abs(error))
            convergence_history.append(conv_metric)
            
            if it % 50 == 0:
                cont_err = np.max(np.abs(self.B @ q - d))
                print(f"    Iter {it:3d}: energy_imbalance={conv_metric:.2e}, continuity_err={cont_err:.2e}")
            
            if conv_metric < self.tolerance:
                print(f"    Converged in {it+1} iterations")
                return {
                    'heads': h,
                    'flows': q,
                    'converged': True,
                    'iterations': it + 1,
                    'residual': conv_metric,
                    'residuals': convergence_history
                }
            
            # Correct flows based on energy imbalance
            # Compute conductance (derivative)
            g = HeadLossModel.head_loss_derivative(q, self.r)
            g = np.maximum(g, 1e-10)
            
            # Flow correction: dq = -error / g_avg
            # (negative because if h_actual > h_required, we need more flow to increase loss)
            dq = -error / g
            
            # Apply relaxation for stability
            dq = self.relax * dq
            
            # Update flows WHILE maintaining continuity
            # Strategy: adjust flows proportionally but constrain to continuity subspace
            q_trial = q + dq
            
            # Force continuity by using least-error solution in continuity space
            # Project q_trial back onto continuity constraint
            q = self._project_continuity(q_trial, d)
        
        h_final = self._heads_from_flows(q)
        
        print(f"    Did not converge (max iterations reached)")
        return {
            'heads': h_final,
            'flows': q,
            'converged': False,
            'iterations': self.max_iterations,
            'residual': convergence_history[-1],
            'residuals': convergence_history
        }
    
    def _init_flows(self, d):
        """Initialize flows using pseudoinverse (satisfies continuity exactly)."""
        B_pinv = np.linalg.pinv(self.B)
        return B_pinv @ d
    
    def _project_continuity(self, q_trial, d):
        """
        Project q_trial onto the affine subspace {q : B@q = d}.
        
        Uses formula: q_proj = q_trial - B^+ (B @ q_trial - d)
        where B^+ is the pseudoinverse.
        
        This minimizes ||q_proj - q_trial||^2 subject to continuity.
        """
        B_pinv = np.linalg.pinv(self.B)
        cont_error = self.B @ q_trial - d
        return q_trial - B_pinv @ cont_error
    
    def _heads_from_flows(self, q):
        """
        Compute heads from flows using energy balance propagation (BFS).
        
        Starts at reference node (h[0] = 0) and traverses tree to compute all heads.
        Works for any network topology.
        """
        h = np.zeros(self.num_nodes)
        visited = {i: False for i in range(self.num_nodes)}
        visited[0] = True
        
        queue = [0]
        while queue:
            node_idx = queue.pop(0)
            
            # Find all pipes connected to this node
            for edge_idx in range(self.num_edges):
                src, tgt = self.network.edges[edge_idx]
                src_idx = np.where(self.network.nodes == src)[0][0]
                tgt_idx = np.where(self.network.nodes == tgt)[0][0]
                
                flow = q[edge_idx]
                h_loss = HeadLossModel.head_loss(flow, self.r[edge_idx])
                
                if src_idx == node_idx and not visited[tgt_idx]:
                    h[tgt_idx] = h[src_idx] - h_loss
                    visited[tgt_idx] = True
                    queue.append(tgt_idx)
                
                elif tgt_idx == node_idx and not visited[src_idx]:
                    h[src_idx] = h[node_idx] + h_loss
                    visited[src_idx] = True
                    queue.append(src_idx)
        
        return h
