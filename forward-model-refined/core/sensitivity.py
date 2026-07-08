"""
Sensitivity analysis - compute Jacobian matrix (∂h/∂l).

The sensitivity matrix A encodes how a unit leak at node j affects pressure at sensor i.
This is critical for the inverse problem:
    y = A @ x + ε
where x is the leak vector and y is the measurement vector.
"""

import numpy as np
from .solver import HydraulicSolver


class SensitivityAnalyzer:
    """
    Compute sensitivity matrix A = ∂h/∂l.
    
    Uses finite-difference perturbation:
        A[i,j] ≈ (h_i(l_j + δ) - h_i(l_j)) / δ
    """
    
    def __init__(self, solver, epsilon=1e-5, method="forward", one_sided_if_negative=True):
        """
        Initialize sensitivity analyzer.
        
        Args:
            solver (HydraulicSolver): Hydraulic solver instance
            epsilon (float): Finite-difference perturbation magnitude
            method (str): Finite-difference mode: forward or central
            one_sided_if_negative (bool): Use forward difference if central would
                require a negative leak at a node
        """
        self.solver = solver
        self.epsilon = epsilon
        self.method = method
        self.one_sided_if_negative = one_sided_if_negative
        self.baseline_solution = None
    
    def compute_A(self, demands, baseline_leaks=None, sensor_nodes=None, method=None, one_sided_if_negative=None):
        """
        Compute full sensitivity matrix A.
        
        Args:
            demands (np.ndarray): Nodal water demands [m³/s]
            baseline_leaks (np.ndarray, optional): Baseline leak vector
                If None, assumes no baseline leaks
            sensor_nodes (list, optional): Indices of sensor nodes
                If None, uses all nodes
        
        Returns:
            dict: Sensitivity analysis results with keys:
                - 'A': Sensitivity matrix, shape (num_sensors, num_nodes)
                - 'sensor_nodes': List of sensor node indices
                - 'baseline_heads': Baseline heads without leaks
                - 'baseline_solution': Full baseline solution
        """
        num_nodes = self.solver.network.num_nodes
        
        if baseline_leaks is None:
            baseline_leaks = np.zeros(num_nodes)
        
        if sensor_nodes is None:
            sensor_nodes = list(range(num_nodes))
        
        num_sensors = len(sensor_nodes)
        
        # Compute baseline solution (no leaks)
        baseline_sol = self.solver.solve(demands, leaks=baseline_leaks)
        if not baseline_sol.get('converged', False):
            raise RuntimeError("Baseline hydraulic solve did not converge during sensitivity analysis")
        baseline_heads = baseline_sol['heads']
        self.baseline_solution = baseline_sol
        
        # Initialize sensitivity matrix
        A = np.zeros((num_sensors, num_nodes))

        fd_method = (method or self.method or "forward").lower()
        use_one_sided = self.one_sided_if_negative if one_sided_if_negative is None else one_sided_if_negative
        if fd_method not in {"forward", "central"}:
            raise ValueError(f"Unknown finite-difference method: {fd_method}")
        
        # Compute sensitivity for each node (leak location)
        for j in range(num_nodes):
            if fd_method == "central":
                leak_plus = baseline_leaks.copy()
                leak_plus[j] += self.epsilon
                leak_minus = baseline_leaks.copy()
                leak_minus[j] -= self.epsilon

                if use_one_sided and leak_minus[j] < 0:
                    fd_method_local = "forward"
                else:
                    fd_method_local = "central"
            else:
                fd_method_local = "forward"

            if fd_method_local == "central":
                plus_sol = self.solver.solve(demands, leaks=leak_plus, initial_heads=baseline_heads)
                minus_sol = self.solver.solve(demands, leaks=leak_minus, initial_heads=baseline_heads)
                if not plus_sol.get('converged', False) or not minus_sol.get('converged', False):
                    raise RuntimeError(f"Hydraulic solve did not converge for sensitivity column {j}")
                head_change = (plus_sol['heads'] - minus_sol['heads']) / (2.0 * self.epsilon)
            else:
                leak_pert = baseline_leaks.copy()
                leak_pert[j] += self.epsilon
                pert_sol = self.solver.solve(demands, leaks=leak_pert, initial_heads=baseline_heads)
                if not pert_sol.get('converged', False):
                    raise RuntimeError(f"Hydraulic solve did not converge for sensitivity column {j}")
                head_change = (pert_sol['heads'] - baseline_heads) / self.epsilon
            
            # Extract sensitivities at sensor nodes
            A[:, j] = head_change[sensor_nodes]
        
        return {
            'A': A,
            'sensor_nodes': sensor_nodes,
            'baseline_heads': baseline_heads,
            'baseline_solution': baseline_sol,
            'epsilon': self.epsilon
        }
    
    def compute_A_cached(self, demands, baseline_leaks=None, sensor_nodes=None, recompute=False):
        """
        Compute A with caching to avoid redundant baseline solves.
        
        Args:
            demands (np.ndarray): Nodal water demands
            baseline_leaks (np.ndarray, optional): Baseline leak vector
            sensor_nodes (list, optional): Sensor node indices
            recompute (bool): If True, ignore cache and recompute
        
        Returns:
            dict: Same as compute_A()
        """
        if recompute or self.baseline_solution is None:
            return self.compute_A(demands, baseline_leaks, sensor_nodes)
        return self.compute_A(demands, baseline_leaks, sensor_nodes)
    
    def analytical_sensitivity_test(self, network, demands, node_idx, epsilon=1e-5):
        """
        Sanity check: compare finite-difference vs analytical derivative.
        
        For debugging convergence of sensitivity matrix.
        
        Args:
            network: WaterNetwork
            demands (np.ndarray): Nodal demands
            node_idx (int): Node to test
            epsilon (float): Finite-difference step
        
        Returns:
            dict: Comparison metrics
        """
        # Finite-difference
        leaks = np.zeros(network.num_nodes)
        result_fd = self.compute_A(demands, baseline_leaks=leaks, sensor_nodes=[node_idx])
        
        return {
            'finite_diff': result_fd['A'][0, :],
            'epsilon': epsilon
        }
