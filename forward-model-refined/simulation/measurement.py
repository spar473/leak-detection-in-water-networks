"""
Measurement simulation - add sensor noise to true heads.
"""

import numpy as np


class MeasurementModel:
    """
    Simulate realistic sensor measurements with noise.
    
    Currently assumes Gaussian noise on head measurements.
    """
    
    def __init__(self, sensor_nodes, noise_std=0.0):
        """
        Initialize measurement model.
        
        Args:
            sensor_nodes (list): Indices of nodes with sensors
            noise_std (float): Standard deviation of measurement noise [m]
        """
        self.sensor_nodes = sensor_nodes
        self.noise_std = noise_std
    
    def measure(self, heads, seed=None):
        """
        Simulate sensor measurements with noise.
        
        Args:
            heads (np.ndarray): True nodal heads [m]
            seed (int, optional): Random seed for reproducibility
        
        Returns:
            np.ndarray: Noisy measurements at sensor nodes
        """
        if seed is not None:
            np.random.seed(seed)
        
        y_true = heads[self.sensor_nodes]
        
        if self.noise_std > 0:
            noise = np.random.normal(0, self.noise_std, size=len(y_true))
            return y_true + noise
        
        return y_true
