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

#: Optional ``params`` key carrying an explicit Hazen-Williams resistance.
#: When absent (the default for every historical and map-reduced dataset)
#: the solver recomputes r from length/diameter/roughness exactly as before.
RESISTANCE_OVERRIDE_KEY = "hazen_williams_r_si"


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
            - 'hazen_williams_r_si' (optional): explicit Hazen-Williams
              resistance r used directly by the solver instead of recomputing
              it from length/diameter/roughness. Absent by default; networks
              that do not supply it keep their existing behaviour exactly.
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
        self._node_to_index = {int(node_id): idx for idx, node_id in enumerate(self.nodes)}
        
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
            src = int(src)
            tgt = int(tgt)
            if src not in self._node_to_index or tgt not in self._node_to_index:
                raise ValueError(
                    f"Edge {j} references unknown node endpoint: {src} -> {tgt}"
                )
            src_idx = self._node_to_index[src]
            tgt_idx = self._node_to_index[tgt]
            
            row.extend([src_idx, tgt_idx])
            col.extend([j, j])
            data.extend([1, -1])
        
        self.B = csr_matrix(
            (data, (row, col)),
            shape=(self.num_nodes, self.num_edges)
        )

    def validate(self, source_node=0, require_connected=True):
        """
        Validate core hydraulic-network assumptions.

        Args:
            source_node (int): Fixed source/reference node ID expected by the
                current solver convention.
            require_connected (bool): If True, require an undirected connected
                graph.

        Returns:
            bool: True when validation succeeds.

        Raises:
            ValueError: If one or more validation checks fail.
        """
        errors = []

        if self.num_nodes <= 0:
            errors.append("node count must be > 0")
        if self.num_edges <= 0:
            errors.append("edge count must be > 0")

        node_ids = {int(node_id) for node_id in self.nodes}
        if len(node_ids) != self.num_nodes:
            errors.append("node IDs must be unique")

        if self.edges.ndim != 2 or (self.num_edges > 0 and self.edges.shape[1] != 2):
            errors.append("edges must have shape (num_edges, 2)")
        else:
            for edge_idx, (src, tgt) in enumerate(self.edges):
                if int(src) not in node_ids or int(tgt) not in node_ids:
                    errors.append(
                        f"edge {edge_idx} endpoint must reference existing nodes: {int(src)} -> {int(tgt)}"
                    )

        if len(self.demands) != self.num_nodes:
            errors.append(
                f"demand vector length must match num_nodes ({self.num_nodes}); got {len(self.demands)}"
            )

        for name, message in (
            ("length", "all pipe lengths must be > 0"),
            ("diameter", "all pipe diameters must be > 0"),
            ("roughness", "all roughness values must be > 0"),
        ):
            values = self.params.get(name)
            if values is None:
                errors.append(f"missing pipe parameter array: {name}")
                continue
            if len(values) != self.num_edges:
                errors.append(
                    f"pipe parameter '{name}' length must match num_edges ({self.num_edges}); got {len(values)}"
                )
                continue
            if not np.all(np.isfinite(values)):
                errors.append(f"pipe parameter '{name}' contains NaN or infinite values")
            if not np.all(values > 0):
                errors.append(message)

        override = self.params.get(RESISTANCE_OVERRIDE_KEY)
        if override is not None:
            if len(override) != self.num_edges:
                errors.append(
                    f"pipe parameter '{RESISTANCE_OVERRIDE_KEY}' length must match num_edges "
                    f"({self.num_edges}); got {len(override)}"
                )
            else:
                if not np.all(np.isfinite(override)):
                    errors.append(
                        f"pipe parameter '{RESISTANCE_OVERRIDE_KEY}' contains NaN or infinite values"
                    )
                if not np.all(override > 0):
                    errors.append(
                        f"all '{RESISTANCE_OVERRIDE_KEY}' resistances must be > 0"
                    )

        core_arrays = {
            "nodes": self.nodes,
            "edges": self.edges,
            "demands": self.demands,
        }
        for name, values in core_arrays.items():
            try:
                finite = np.all(np.isfinite(np.asarray(values, dtype=float)))
            except (TypeError, ValueError):
                finite = False
            if not finite:
                errors.append(f"{name} contains NaN or infinite values")

        if source_node is not None and int(source_node) not in node_ids:
            errors.append(f"source/reference node {int(source_node)} must exist")

        if require_connected and self.num_nodes > 0 and self.edges.ndim == 2:
            valid_edges = [
                (int(src), int(tgt))
                for src, tgt in self.edges
                if int(src) in node_ids and int(tgt) in node_ids
            ]
            if not self._is_connected(node_ids, valid_edges):
                errors.append("graph must be connected")

        if errors:
            raise ValueError("WaterNetwork validation failed: " + "; ".join(errors))
        return True

    @staticmethod
    def _is_connected(node_ids, edges):
        """Return True when the undirected graph is connected."""
        if not node_ids:
            return False
        adjacency = {node_id: set() for node_id in node_ids}
        for src, tgt in edges:
            adjacency[src].add(tgt)
            adjacency[tgt].add(src)

        start = next(iter(node_ids))
        visited = {start}
        stack = [start]
        while stack:
            node = stack.pop()
            for neighbor in adjacency[node]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    stack.append(neighbor)
        return len(visited) == len(node_ids)
    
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
