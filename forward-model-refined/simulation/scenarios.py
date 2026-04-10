"""
Scenario generation for testing and experimentation.
"""

import numpy as np


class LeakScenario:
    """Generate synthetic leak scenarios."""
    
    def __init__(self, num_nodes, num_leaks=1, max_leak_rate=0.1, seed=None):
        """
        Initialize leak scenario generator.
        
        Args:
            num_nodes (int): Total nodes in network
            num_leaks (int): Number of leak locations
            max_leak_rate (float): Maximum leak rate [m³/s]
            seed (int, optional): Random seed
        """
        self.num_nodes = num_nodes
        self.num_leaks = num_leaks
        self.max_leak_rate = max_leak_rate
        self.seed = seed
    
    def generate(self, seed=None):
        """
        Generate random sparse leak vector.
        
        Args:
            seed (int, optional): Random seed (overrides init seed)
        
        Returns:
            np.ndarray: Leak vector, shape (num_nodes,)
        """
        if seed is not None:
            np.random.seed(seed)
        elif self.seed is not None:
            np.random.seed(self.seed)
        
        leak_vector = np.zeros(self.num_nodes)
        
        # Randomly select leak locations
        leak_locs = np.random.choice(
            self.num_nodes,
            size=min(self.num_leaks, self.num_nodes),
            replace=False
        )
        
        # Assign leak rates
        leak_rates = np.random.uniform(
            0, self.max_leak_rate,
            size=len(leak_locs)
        )
        
        leak_vector[leak_locs] = leak_rates
        
        return leak_vector
