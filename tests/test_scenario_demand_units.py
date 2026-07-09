import sys
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data" / "real_life_like"))

from generate_scenario_from_real import average_demand_profile_m3s  # noqa: E402


class ScenarioDemandUnitTests(unittest.TestCase):
    def test_average_demand_profile_converts_lps_to_m3s(self):
        demand_ts = pd.DataFrame(
            {
                "N0": [-1.0, -3.0],
                "N1": [0.5, 1.5],
                "N2": [0.5, 1.5],
            }
        )

        profile, source = average_demand_profile_m3s(
            demand_ts,
            network_demands=np.array([-0.002, 0.001, 0.001], dtype=float),
            num_nodes=3,
        )

        self.assertEqual(source, "demand_timeseries_mean_lps_converted_to_m3s")
        self.assertTrue(np.allclose(profile, [-0.002, 0.001, 0.001]))

    def test_average_demand_profile_falls_back_to_network_demands(self):
        network_demands = np.array([-0.002, 0.001, 0.001], dtype=float)

        profile, source = average_demand_profile_m3s(
            pd.DataFrame({"other": [1.0]}),
            network_demands=network_demands,
            num_nodes=3,
        )

        self.assertEqual(source, "network_json_demands_m3s")
        self.assertTrue(np.allclose(profile, network_demands))


if __name__ == "__main__":
    unittest.main()
