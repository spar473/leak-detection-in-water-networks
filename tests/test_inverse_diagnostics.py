import inspect
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "inverse-model"))

from research_pipeline.common import load_network_data  # noqa: E402
from research_pipeline.diagnostics import entropy_effective_rank  # noqa: E402
from research_pipeline.effective_network import reduced_matrix  # noqa: E402
from research_pipeline.effective_network_deep_analysis import build_reduced_sensitivity_matrix, main as run_effective_network  # noqa: E402
from research_pipeline.ols_instability_analysis import main as run_ols_instability  # noqa: E402
from research_pipeline.topology_localisation_analysis import compute_topology_metric_table, main as run_topology_error  # noqa: E402


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    for name, func in sorted(globals().items()):
        if name.startswith("test_") and callable(func):
            suite.addTest(unittest.FunctionTestCase(_unittest_callable(func), description=name))
    return suite


def _unittest_callable(func):
    signature = inspect.signature(func)

    def call():
        if "tmp_path" in signature.parameters:
            with tempfile.TemporaryDirectory() as tmpdir:
                return func(Path(tmpdir))
        return func()

    call.__name__ = func.__name__
    return call


def _write_tiny_network(path: Path) -> None:
    network = {
        "nodes": [
            {"id": 0, "x": 0.0, "y": 0.0, "lat": 0.0, "lon": 0.0, "type": "Reservoir"},
            {"id": 1, "x": 1.0, "y": 0.0, "lat": 0.0, "lon": 0.001, "type": "Junction"},
            {"id": 2, "x": 2.0, "y": 0.0, "lat": 0.0, "lon": 0.002, "type": "Junction"},
            {"id": 3, "x": 3.0, "y": 0.0, "lat": 0.0, "lon": 0.003, "type": "Junction"},
        ],
        "edges": [
            {"source": 0, "target": 1, "length": 1.0},
            {"source": 1, "target": 2, "length": 1.0},
            {"source": 2, "target": 3, "length": 1.0},
        ],
    }
    path.write_text(json.dumps(network), encoding="utf-8")


def _write_tiny_scenario(path: Path) -> np.ndarray:
    path.mkdir(parents=True)
    A = np.array([[1.0, 0.95, 0.1, 0.05], [0.05, 0.1, 0.9, 1.0]])
    np.save(path / "sensitivity_A.npy", A)
    x = np.array(
        [
            [0.1, 0.0, 0.0, 0.02],
            [0.0, 0.08, 0.03, 0.0],
            [0.0, 0.0, 0.05, 0.04],
        ]
    )
    y = x @ A.T
    df = pd.DataFrame({f"leak_{i}": x[:, i] for i in range(x.shape[1])})
    df["head_noisy_0"] = y[:, 0]
    df["head_noisy_2"] = y[:, 1]
    df.to_csv(path / "test.csv", index=False)
    df.to_csv(path / "train.csv", index=False)
    (path / "metadata.json").write_text(json.dumps({"sensor_nodes": [0, 2]}), encoding="utf-8")
    return A


def test_entropy_effective_rank_known_cases():
    assert np.isclose(entropy_effective_rank(np.array([1.0, 1.0, 1.0, 1.0])), 4.0)
    assert np.isclose(entropy_effective_rank(np.array([10.0, 0.0, 0.0])), 1.0)
    assert entropy_effective_rank(np.array([4.0, 1.0])) > 1.0


def test_reduced_sensitivity_matrix_uses_cluster_column_means(tmp_path):
    network_path = tmp_path / "network.json"
    _write_tiny_network(network_path)
    network = load_network_data(network_path)
    A = np.array([[1.0, 3.0, 10.0, 12.0], [2.0, 4.0, 20.0, 22.0]])
    reduced, cluster_ids = reduced_matrix(A, network, {0: 0, 1: 0, 2: 1, 3: 1})

    assert cluster_ids == [0, 1]
    assert np.allclose(reduced, np.array([[2.0, 11.0], [3.0, 21.0]]))


def test_deep_reduced_sensitivity_matrix_supports_mean_and_sum(tmp_path):
    network_path = tmp_path / "network.json"
    _write_tiny_network(network_path)
    network = load_network_data(network_path)
    A = np.array([[1.0, 3.0, 10.0, 12.0], [2.0, 4.0, 20.0, 22.0]])
    mapping = {0: 0, 1: 0, 2: 1, 3: 1}

    mean_reduced, cluster_ids, members = build_reduced_sensitivity_matrix(A, network, mapping, "mean")
    sum_reduced, _, _ = build_reduced_sensitivity_matrix(A, network, mapping, "sum")

    assert cluster_ids == [0, 1]
    assert members == {0: [0, 1], 1: [2, 3]}
    assert np.allclose(mean_reduced, np.array([[2.0, 11.0], [3.0, 21.0]]))
    assert np.allclose(sum_reduced, np.array([[4.0, 22.0], [6.0, 42.0]]))


def test_topology_metric_table_schema(tmp_path):
    network_path = tmp_path / "network.json"
    _write_tiny_network(network_path)
    network = load_network_data(network_path)
    A = np.array([[1.0, 0.95, 0.1, 0.05], [0.05, 0.1, 0.9, 1.0]])
    df = compute_topology_metric_table(network, A, [0, 1, 2, 3], [0, 2])

    expected = {
        "node_id",
        "degree",
        "weighted_degree_length",
        "weighted_degree_inverse_length",
        "betweenness_centrality",
        "closeness_centrality",
        "eigenvector_centrality",
        "clustering_coefficient",
        "articulation_point",
        "bridge_adjacent",
        "nearest_sensor_distance_hops",
        "sensors_within_1_hop",
        "distance_to_source_0_hops",
        "mean_node_connectivity_to_sensors",
        "mean_edge_disjoint_paths_to_sensors",
        "column_norm",
        "max_abs_column_correlation",
        "mean_top5_abs_column_correlation",
        "nearest_indistinguishable_neighbour",
    }
    assert expected.issubset(df.columns)
    assert len(df) == A.shape[1]


def test_ols_instability_script_smoke_on_tiny_scenario(tmp_path):
    network_path = tmp_path / "network.json"
    scenario_dir = tmp_path / "scenario_2leaks"
    output_dir = tmp_path / "ols_instability"
    _write_tiny_network(network_path)
    _write_tiny_scenario(scenario_dir)

    run_ols_instability(
        [
            "--network",
            str(network_path),
            "--scenario-dir",
            str(scenario_dir),
            "--output-dir",
            str(output_dir),
            "--models",
            "ols_pinv_raw,ols_pinv_clipped,tsvd,ridge",
            "--tsvd-ranks",
            "1,2",
        ]
    )

    assert (output_dir / "ols_instability_summary.csv").exists()
    assert (output_dir / "ols_per_sample_metrics.csv").exists()
    assert (output_dir / "singular_values.csv").exists()
    metrics = pd.read_csv(output_dir / "ols_per_sample_metrics.csv")
    assert {"sample_id", "method", "sensor_residual_norm", "graph_localisation_error", "top3_any_hit"}.issubset(metrics.columns)
    assert set(metrics["method"]) >= {"ols_pinv_raw", "ols_pinv_clipped", "ridge_alpha_0.001"}


def test_topology_error_script_smoke_on_tiny_scenario(tmp_path):
    network_path = tmp_path / "network.json"
    scenario_dir = tmp_path / "scenario_2leaks"
    output_dir = tmp_path / "topology_analysis"
    _write_tiny_network(network_path)
    _write_tiny_scenario(scenario_dir)

    run_topology_error(
        [
            "--network",
            str(network_path),
            "--scenario-dir",
            str(scenario_dir),
            "--output-dir",
            str(output_dir),
            "--models",
            "ols_pinv_raw,ridge",
        ]
    )

    assert (output_dir / "node_topology_error_analysis.csv").exists()
    assert (output_dir / "topology_metric_correlations.csv").exists()
    df = pd.read_csv(output_dir / "node_topology_error_analysis.csv")
    assert {"node_id", "nearest_sensor_distance_hops", "mean_graph_localisation_error", "top3_any_hit_rate"}.issubset(df.columns)


def test_effective_network_script_smoke_on_tiny_scenario(tmp_path):
    network_path = tmp_path / "network.json"
    scenario_dir = tmp_path / "scenario_2leaks"
    output_dir = tmp_path / "effective_network"
    _write_tiny_network(network_path)
    _write_tiny_scenario(scenario_dir)

    run_effective_network(
        [
            "--network",
            str(network_path),
            "--scenario-dir",
            str(scenario_dir),
            "--output-dir",
            str(output_dir),
            "--cluster-counts",
            "2,3",
            "--groupings",
            "geographic,sensitivity",
            "--aggregations",
            "mean",
            "--solvers",
            "ridge,nnls",
        ]
    )

    assert (output_dir / "effective_network_summary.csv").exists()
    assert (output_dir / "effective_network_per_sample.csv").exists()
    assert (output_dir / "region_assignments.csv").exists()
    summary = pd.read_csv(output_dir / "effective_network_summary.csv")
    assert {"grouping_method", "cluster_count", "node_top3_any_hit_rate", "mean_search_space_reduction"}.issubset(summary.columns)
