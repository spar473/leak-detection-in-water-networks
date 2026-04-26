"""
Water network data model.

Represents a water distribution network as a graph with:
  - Nodes: junctions and tanks
  - Edges: pipes with hydraulic parameters
  - Demands: water consumption at each node
  - Parameters: roughness, diameter, length for each pipe
"""

import numpy as np
from scipy.sparse import csr_matrix


class WaterNetwork:
    """
    Hydraulic network representation.
    
    Attributes:
        nodes (np.ndarray): Node IDs, shape (num_nodes,)
        edges (np.ndarray): Edge pairs (source, target), shape (num_edges, 2)
        demands (np.ndarray): Water demand at each node, shape (num_nodes,)
        params (dict): Pipe parameters with keys:
            - 'roughness': Manning/Hazen-Williams coefficient, shape (num_edges,)
            - 'diameter': Pipe diameter in mm, shape (num_edges,)
            - 'length': Pipe length in m, shape (num_edges,)
    """
    
    def __init__(self, nodes, edges, demands, params):
        """
        Initialize water network.
        
        Args:
            nodes (np.ndarray): Node IDs
            edges (np.ndarray): Edge connectivity, shape (num_edges, 2)
            demands (np.ndarray): Nodal demands
            params (dict): Pipe parameters (roughness, diameter, length)
        """
        self.nodes = np.asarray(nodes)
        self.edges = np.asarray(edges, dtype=int)
        self.demands = np.asarray(demands, dtype=float)
        self.params = {k: np.asarray(v, dtype=float) for k, v in params.items()}
        
        self.num_nodes = len(self.nodes)
        self.num_edges = len(self.edges)
        
        # Build incidence matrix B (num_nodes × num_edges)
        # B[i,j] = +1 if pipe j flows out of node i
        #          -1 if pipe j flows into node i
        #           0 otherwise
        self._build_incidence_matrix()
        
    def _build_incidence_matrix(self):
        """Build sparse incidence matrix B."""
        row = []
        col = []
        data = []
        
        for j, (src, tgt) in enumerate(self.edges):
            # Ensure node IDs are valid indices
            src_idx = np.where(self.nodes == src)[0][0]
            tgt_idx = np.where(self.nodes == tgt)[0][0]
            
            row.extend([src_idx, tgt_idx])
            col.extend([j, j])
            data.extend([1, -1])
        
        self.B = csr_matrix(
            (data, (row, col)),
            shape=(self.num_nodes, self.num_edges)
        )
    
    def set_leak_vector(self, leak_vector):
        """
        Set leak demands (vector of leak rates at each node).
        
        Args:
            leak_vector (np.ndarray): Leak rate at each node [m³/s]
        """
        self.leak_vector = np.asarray(leak_vector, dtype=float)
        assert len(self.leak_vector) == self.num_nodes
        
    def get_total_demands(self):
        """
        Get total demand including leaks.
        
        Returns:
            np.ndarray: Total demand vector (size: num_nodes)
        """
        if hasattr(self, 'leak_vector'):
            return self.demands + self.leak_vector
        return self.demands.copy()
    
    def get_num_nodes(self):
        """Return number of nodes."""
        return self.num_nodes
    
    def get_num_edges(self):
        """Return number of edges."""
        return self.num_edges
    
    def get_incidence_matrix(self):
        """Return incidence matrix B."""
        return self.B

    @classmethod
    def from_json(cls, json_path):
        """Compatibility wrapper for older scripts that expect a classmethod loader."""
        from utils.loaders import load_network_from_json

        return load_network_from_json(str(json_path))
