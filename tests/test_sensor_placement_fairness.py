import unittest

import networkx as nx
import numpy as np
import pandas as pd
from research_pipeline.fair_sensor_placement import normalize_sensor_placement_rows, rank_sensor_placements  # noqa: E402
from research_pipeline.sensor_placement import (  # noqa: E402
    FIXED_SOURCE_REFERENCE_NODE,
    choose_ambiguity_family_cover,
    choose_ambiguity_reduction,
    choose_d_optimal,
    choose_degree,
    choose_greedy,
    choose_min_max_coherence,
    choose_min_mean_coherence,
    choose_nearest_competitor,
    choose_random,
    choose_spread,
    placement_evidence_class,
    sensor_placement_candidates,
)


class SensorPlacementFairnessTests(unittest.TestCase):
    def setUp(self):
        self.graph = nx.path_graph(7)
        self.candidates_with_zero = list(range(7))
        self.A_all = np.array(
            [
                [2.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
                [1.0, 0.2, 0.4, 0.0, 0.3, 0.1, 0.5],
                [0.2, 1.0, 0.1, 0.4, 0.0, 0.5, 0.3],
                [0.4, 0.1, 1.0, 0.2, 0.5, 0.3, 0.0],
                [0.0, 0.4, 0.2, 1.0, 0.1, 0.5, 0.2],
                [0.3, 0.0, 0.5, 0.1, 1.0, 0.2, 0.4],
                [0.1, 0.3, 0.0, 0.5, 0.2, 1.0, 0.4],
            ],
            dtype=float,
        )

    def assertNoSourceNode(self, sensors):
        self.assertNotIn(FIXED_SOURCE_REFERENCE_NODE, sensors)

    def test_sensor_placement_candidates_excludes_node_zero(self):
        candidates = sensor_placement_candidates(5)

        self.assertEqual(candidates, [1, 2, 3, 4])
        self.assertNoSourceNode(candidates)

    def test_generated_placements_exclude_node_zero_even_if_candidates_include_it(self):
        rng = np.random.default_rng(123)
        placements = [
            choose_random(self.candidates_with_zero, count=3, rng=rng),
            choose_degree(self.graph, self.candidates_with_zero, count=3),
            choose_greedy(self.A_all, self.candidates_with_zero, count=3, mode="greedy_condition"),
            choose_greedy(self.A_all, self.candidates_with_zero, count=3, mode="greedy_rank"),
            choose_spread(self.graph, self.candidates_with_zero, count=3, seed=123),
            choose_ambiguity_reduction(self.A_all, self.candidates_with_zero, count=3, node56_family=[0, 1, 2], target=6),
            choose_ambiguity_family_cover(self.graph, self.candidates_with_zero, count=3, node56_family=[0, 1, 2], target=6),
        ]

        for sensors in placements:
            self.assertNoSourceNode(sensors)

    def test_rejection_pilot_placements_exclude_node_zero(self):
        """The four pilot objectives inherit the same node-0 exclusion policy."""
        leak_columns = [1, 2, 3, 4, 5, 6]
        states = [self.A_all, self.A_all * 1.05]
        placements = [
            choose_min_mean_coherence(states, self.candidates_with_zero, 3, 1.0, leak_columns),
            choose_min_max_coherence(states, self.candidates_with_zero, 3, 1.0, leak_columns),
            choose_d_optimal(states, self.candidates_with_zero, 3, 1.0, 1.0, leak_columns),
            choose_nearest_competitor(states, self.candidates_with_zero, 3, 1.0, 0.5, leak_columns),
        ]

        for sensors in placements:
            self.assertNoSourceNode(sensors)
            self.assertEqual(len(sensors), 3)

    def test_rejection_pilot_placements_respect_a_restricted_sensor_mask(self):
        """Sensor candidacy is independent of leak candidacy and must be honoured."""
        restricted_sensor_candidates = [2, 3, 5]
        leak_columns = [1, 2, 3, 4, 5, 6]
        states = [self.A_all]

        placements = [
            choose_min_mean_coherence(states, restricted_sensor_candidates, 2, 1.0, leak_columns),
            choose_min_max_coherence(states, restricted_sensor_candidates, 2, 1.0, leak_columns),
            choose_d_optimal(states, restricted_sensor_candidates, 2, 1.0, 1.0, leak_columns),
            choose_nearest_competitor(states, restricted_sensor_candidates, 2, 1.0, 0.5, leak_columns),
        ]

        for sensors in placements:
            self.assertTrue(set(sensors).issubset(set(restricted_sensor_candidates)))

    def test_rejection_pilot_placements_accept_a_single_state_matrix(self):
        """A bare ndarray is treated as a one-state design partition."""
        leak_columns = [1, 2, 3, 4, 5, 6]

        sensors = choose_d_optimal(self.A_all, self.candidates_with_zero, 3, 1.0, 1.0, leak_columns)

        self.assertNoSourceNode(sensors)
        self.assertEqual(len(sensors), 3)

    def test_evidence_class_mapping_is_explicit_and_conservative(self):
        expected = {
            "current": "current_reference",
            "random": "deployable_generated",
            "degree": "deployable_generated",
            "spread": "deployable_generated",
            "greedy_condition": "deployable_generated",
            "greedy_rank": "deployable_generated",
            "ambiguity_node56": "diagnostic_ambiguity_targeted",
            "ambiguity_node12": "diagnostic_ambiguity_targeted",
            "ambiguity_family_cover": "diagnostic_oracle",
            # Rejection-pilot objectives: design-time only, so deployable.
            "min_mean_coherence": "deployable_generated",
            "min_max_coherence": "deployable_generated",
            "d_optimal": "deployable_generated",
            "nearest_competitor": "deployable_generated",
        }

        for placement, evidence_class in expected.items():
            self.assertEqual(placement_evidence_class(placement), evidence_class)
        self.assertEqual(placement_evidence_class("new_experimental_strategy"), "unknown")
        self.assertNotEqual(placement_evidence_class("ambiguity_family_cover"), "deployable_generated")

    def test_normalization_preserves_measurement_mode_and_evidence_class(self):
        rows = pd.DataFrame(
            [
                {
                    "dataset": "n5",
                    "placement": "degree",
                    "placement_evidence_class": "deployable_generated",
                    "measurement_mode": "scenario_noisy",
                    "sensor_count": 3,
                    "model": "nnls",
                    "mean_graph_localisation_error": 1.0,
                }
            ]
        )

        normalized = normalize_sensor_placement_rows(rows)

        self.assertIn("measurement_mode", normalized.columns)
        self.assertIn("evidence_class", normalized.columns)
        self.assertEqual(normalized.loc[0, "measurement_mode"], "scenario_noisy")
        self.assertEqual(normalized.loc[0, "evidence_class"], "deployable_generated")
        self.assertEqual(float(normalized.loc[0, "mean_graph_error"]), 1.0)

    def test_ranking_does_not_mix_measurement_modes(self):
        rows = pd.DataFrame(
            [
                self._rank_row("clean_a", "clean", 1.0),
                self._rank_row("clean_b", "clean", 2.0),
                self._rank_row("noisy_a", "scenario_noisy", 9.0),
                self._rank_row("noisy_b", "scenario_noisy", 10.0),
            ]
        )

        ranking = rank_sensor_placements(rows)

        first_by_mode = ranking[ranking["rank_engineering"] == 1].set_index("measurement_mode")["placement"].to_dict()
        self.assertEqual(first_by_mode["clean"], "clean_a")
        self.assertEqual(first_by_mode["scenario_noisy"], "noisy_a")

    def test_ranking_excludes_diagnostic_oracle_rows_by_default(self):
        rows = pd.DataFrame(
            [
                self._rank_row("degree", "clean", 2.0, evidence_class="deployable_generated"),
                self._rank_row("ambiguity_family_cover", "clean", 0.0, evidence_class="diagnostic_oracle"),
                self._rank_row("ambiguity_node56", "clean", 0.5, evidence_class="diagnostic_ambiguity_targeted"),
            ]
        )

        ranking = rank_sensor_placements(rows)

        self.assertEqual(ranking["placement"].tolist(), ["degree"])
        self.assertTrue((ranking["evidence_class"] == "deployable_generated").all())

    def test_deployable_ranking_uses_engineering_metrics_before_residual_norm(self):
        rows = pd.DataFrame(
            [
                self._rank_row("lower_residual", "clean", 1.0, within_2=0.50, residual=0.01),
                self._rank_row("better_within_2", "clean", 1.0, within_2=0.90, residual=100.0),
            ]
        )

        ranking = rank_sensor_placements(rows)

        self.assertEqual(ranking.iloc[0]["placement"], "better_within_2")
        self.assertEqual(int(ranking.iloc[0]["rank_engineering"]), 1)

    def test_current_reference_rows_remain_labelled_separately(self):
        rows = pd.DataFrame(
            [
                {
                    "dataset": "n5",
                    "placement": "current",
                    "sensor_nodes": "0;2;3",
                    "measurement_mode": "clean",
                    "sensor_count": 3,
                    "model": "nnls",
                    "mean_graph_localisation_error": 1.0,
                }
            ]
        )

        normalized = normalize_sensor_placement_rows(rows)

        self.assertEqual(normalized.loc[0, "evidence_class"], "current_reference")

    def _rank_row(
        self,
        placement,
        measurement_mode,
        mean_graph,
        evidence_class="deployable_generated",
        within_2=0.0,
        top3=0.0,
        top5=0.0,
        residual=0.0,
    ):
        return {
            "dataset": "n5",
            "sensor_count": 3,
            "measurement_mode": measurement_mode,
            "model": "nnls",
            "placement": placement,
            "evidence_class": evidence_class,
            "mean_graph_error": mean_graph,
            "median_graph_error": mean_graph,
            "within_1_hop_accuracy": 0.0,
            "within_2_hop_accuracy": within_2,
            "within_3_hop_accuracy": within_2,
            "top_3_any_hit": top3,
            "top_5_any_hit": top5,
            "mean_geographic_error_m": 10.0,
            "residual_norm": residual,
        }


if __name__ == "__main__":
    unittest.main()
