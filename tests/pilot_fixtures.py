"""Small hand-checkable fixtures shared by the sensor-placement rejection pilot tests.

The toy sensitivity matrix below is built so that every pilot objective has an
analytically known answer on it. Its documented properties are relied on by
``tests/test_pilot_methods.py``; changing the numbers invalidates those tests.
"""

from __future__ import annotations

import numpy as np
from research_pipeline.pilot_masks import build_default_masks

# Rows are candidate sensor sites, columns are candidate leak nodes.
#
# Structural properties (all exact, no floating-point slack):
#   * Row 0 is identically zero, mirroring the fixed source/reference node in the
#     real network, which has no leak sensitivity.
#   * Column 0 is identically zero for the same reason: node 0 is not a leak
#     candidate.
#   * Columns 1 and 2 are identical, so they are perfectly coherent and remain
#     indistinguishable under every sensor subset.
#   * Columns 4 and 5 are amplitude-scaled copies of one another when observed by
#     sensor 3 alone (col4 -> [1], col5 -> [2]). The amplitude-adjusted distance
#     is therefore 0 while the naive equal-amplitude distance is 1. Adding sensor
#     5 breaks the degeneracy (col4 -> [1, 1], col5 -> [2, -2]).
#   * Rows 1 and 4 are identical, so sensor 4 is exactly redundant with sensor 1
#     and contributes zero marginal log-det once sensor 1 is selected.
TOY_SENSITIVITY_MATRIX = np.array(
    [
        [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 0.0, 1.0, 2.0],
        [0.0, 1.0, 1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 0.0, 1.0, -2.0],
    ],
    dtype=float,
)

TOY_NUM_NODES = TOY_SENSITIVITY_MATRIX.shape[0]

# Column pairs with known relationships, for readable assertions.
TOY_IDENTICAL_COLUMNS = (1, 2)
TOY_AMPLITUDE_SCALED_COLUMNS = (4, 5)
TOY_DUPLICATE_SENSOR_ROWS = (1, 4)


def toy_sensitivity_matrix() -> np.ndarray:
    """Return a copy of the toy sensitivity matrix."""
    return TOY_SENSITIVITY_MATRIX.copy()


def toy_masks():
    """Default masks over the toy network: everything except the source node."""
    return build_default_masks(TOY_NUM_NODES)


def toy_multi_state_matrices(num_states: int = 6, spread: float = 0.05) -> list[np.ndarray]:
    """Deterministic multi-state variants of the toy matrix.

    Used to exercise the six-state averaged log-det objective without invoking the
    hydraulic solver. Each state applies a small fixed multiplicative pattern, so
    the structural properties above are preserved (identical columns stay
    identical, the zero row stays zero) while the states differ numerically.
    """
    states = []
    for q in range(int(num_states)):
        factor = 1.0 + spread * ((q % 3) - 1)
        state = TOY_SENSITIVITY_MATRIX * factor
        states.append(state)
    return states


def toy_water_network():
    """A tiny connected WaterNetwork usable by the hydraulic solver.

    Node 0 is the fixed source/reference node. The topology is a 5-node ring so
    the graph is connected and has a cycle, which keeps the head solve
    non-degenerate.
    """
    from core.network import WaterNetwork

    num_nodes = 5
    nodes = np.arange(num_nodes)
    edges = np.array([[i, (i + 1) % num_nodes] for i in range(num_nodes)], dtype=int)
    demands = np.array([0.0, 0.004, 0.003, 0.005, 0.004], dtype=float)
    demands[0] = -float(np.sum(demands[1:]))
    params = {
        "roughness": np.full(len(edges), 130.0),
        "diameter": np.full(len(edges), 250.0),
        "length": np.array([800.0, 950.0, 1100.0, 900.0, 1000.0], dtype=float),
    }
    return WaterNetwork(nodes, edges, demands, params)
