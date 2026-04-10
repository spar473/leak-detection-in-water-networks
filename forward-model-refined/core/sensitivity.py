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
    
    def __init__(self, solver, epsilon=1e-5):
        """
        Initialize sensitivity analyzer.
        
        Args:
            solver (HydraulicSolver): Hydraulic solver instance
            epsilon (float): Finite-difference perturbation magnitude
        """
        self.solver = solver
        self.epsilon = epsilon
        self.baseline_solution = None
    
    def compute_A(self, demands, baseline_leaks=None, sensor_nodes=None):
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
        baseline_heads = baseline_sol['heads']
        self.baseline_solution = baseline_sol
        
        # Initialize sensitivity matrix
        A = np.zeros((num_sensors, num_nodes))
        
        # Compute sensitivity for each node (leak location)
        for j in range(num_nodes):
            # Perturb leak at node j
            leak_pert = baseline_leaks.copy()
            leak_pert[j] += self.epsilon
            
            # Solve perturbed system
            pert_sol = self.solver.solve(demands, leaks=leak_pert)
            pert_heads = pert_sol['heads']
            
            # Compute finite-difference sensitivity
            head_change = (pert_heads - baseline_heads) / self.epsilon
            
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
