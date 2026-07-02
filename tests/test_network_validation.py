import sys
from pathlib import Path
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "forward-model-refined"))

from core.network import WaterNetwork  # noqa: E402


def make_network(
    *,
    nodes=None,
    edges=None,
    demands=None,
    lengths=None,
    diameters=None,
    roughness=None,
):
    nodes = np.array([0, 1, 2], dtype=int) if nodes is None else np.asarray(nodes, dtype=int)
    edges = np.array([[0, 1], [1, 2]], dtype=int) if edges is None else np.asarray(edges, dtype=int)
    demands = (
        np.array([-0.003, 0.001, 0.002], dtype=float)
        if demands is None
        else np.asarray(demands, dtype=float)
    )
    edge_count = len(edges)
    params = {
        "length": np.ones(edge_count, dtype=float) * 100.0 if lengths is None else np.asarray(lengths, dtype=float),
        "diameter": np.ones(edge_count, dtype=float) * 250.0 if diameters is None else np.asarray(diameters, dtype=float),
        "roughness": np.ones(edge_count, dtype=float) * 130.0 if roughness is None else np.asarray(roughness, dtype=float),
    }
    return WaterNetwork(nodes, edges, demands, params)


class WaterNetworkValidationTests(unittest.TestCase):
    def test_valid_tiny_network_passes(self):
        network = make_network()

        self.assertTrue(network.validate(source_node=0, require_connected=True))

    def test_negative_pipe_length_fails(self):
        network = make_network(lengths=[100.0, -1.0])

        with self.assertRaisesRegex(ValueError, "pipe lengths.*> 0"):
            network.validate()

    def test_zero_diameter_fails(self):
        network = make_network(diameters=[250.0, 0.0])

        with self.assertRaisesRegex(ValueError, "pipe diameters.*> 0"):
            network.validate()

    def test_invalid_edge_endpoint_fails_with_clear_message(self):
        with self.assertRaisesRegex(ValueError, "unknown node endpoint"):
            make_network(nodes=[0, 1], edges=[[0, 2]], demands=[-0.001, 0.001])

    def test_wrong_demand_vector_length_fails(self):
        network = make_network(demands=[-0.001, 0.001])

        with self.assertRaisesRegex(ValueError, "demand vector length"):
            network.validate()

    def test_disconnected_network_fails_when_connectedness_required(self):
        network = make_network(
            nodes=[0, 1, 2, 3],
            edges=[[0, 1], [2, 3]],
            demands=[-0.003, 0.001, 0.001, 0.001],
        )

        with self.assertRaisesRegex(ValueError, "connected"):
            network.validate(require_connected=True)


if __name__ == "__main__":
    unittest.main()
