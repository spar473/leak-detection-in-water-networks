"""Analyze sensitivity-signature ambiguity families for a scenario."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")
os.environ.setdefault("XDG_CACHE_HOME", "/tmp/p4p-cache")

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
INVERSE_MODEL = ROOT / "inverse-model"
SCRIPTS = ROOT / "scripts"
for _path in (ROOT, INVERSE_MODEL, SCRIPTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from metrics import LeakLocalizationMetrics  # noqa: E402
from metrics.ambiguity import ambiguity_families, sensitivity_column_correlation  # noqa: E402
from research_pipeline.research_analysis import ensure_output_dir, load_network_graph, load_scenario_arrays, read_json_optional  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", required=True, help="Path to network.json")
    parser.add_argument("--scenario-dir", required=True, help="Scenario folder containing sensitivity_A.npy")
    parser.add_argument("--thresholds", nargs="+", type=float, default=[0.95, 0.98, 0.99])
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--top-pairs", type=int, default=100)
    return parser.parse_args()


def node_ids_for_scenario(scenario: Path, A: np.ndarray, metadata: dict, network_raw: dict) -> list[int]:
    test_csv = scenario / "test.csv"
    if test_csv.exists():
        _, _, _, node_ids, _, _ = load_scenario_arrays(test_csv, A, metadata)
        if len(node_ids) == A.shape[1]:
            return node_ids
    nodes = network_raw.get("nodes", [])
    if len(nodes) == A.shape[1]:
        return [int(node.get("id", idx)) if isinstance(node, dict) else int(node) for idx, node in enumerate(nodes)]
    return list(range(A.shape[1]))


def coordinate_arrays(network_raw: dict, node_ids: list[int]) -> tuple[np.ndarray | None, np.ndarray | None]:
    by_id = {
        int(rec.get("id", idx)): rec
        for idx, rec in enumerate(network_raw.get("nodes", []))
        if isinstance(rec, dict)
    }
    if not by_id:
        return None, None
    xy = np.full((len(node_ids), 2), np.nan, dtype=float)
    lonlat = np.full((len(node_ids), 2), np.nan, dtype=float)
    has_xy = False
    has_lonlat = False
    for idx, node in enumerate(node_ids):
        rec = by_id.get(int(node))
        if rec is None:
            continue
        x = rec.get("x", rec.get("lon"))
        y = rec.get("y", rec.get("lat"))
        lon = rec.get("lon")
        lat = rec.get("lat")
        if x is not None and y is not None:
            xy[idx] = (float(x), float(y))
            has_xy = True
        if lon is not None and lat is not None:
            lonlat[idx] = (float(lon), float(lat))
            has_lonlat = True
    return (xy if has_xy else None), (lonlat if has_lonlat else None)


def graph_distance(graph: nx.Graph, node_i: int, node_j: int) -> float:
    try:
        return float(nx.shortest_path_length(graph, int(node_i), int(node_j)))
    except nx.NetworkXNoPath:
        return float("inf")
    except nx.NodeNotFound:
        return float("nan")


def distance_m(xy: np.ndarray | None, lonlat: np.ndarray | None, idx_i: int, idx_j: int) -> float:
    if lonlat is not None:
        return LeakLocalizationMetrics._haversine_distance_m(lonlat, idx_i, idx_j)
    return LeakLocalizationMetrics._coordinate_distance(xy, idx_i, idx_j)


def family_rows(A: np.ndarray, node_ids: list[int], threshold: float) -> list[dict[str, int | float]]:
    rows = []
    for family_id, family in enumerate(ambiguity_families(A, node_ids=node_ids, threshold=threshold), start=1):
        for node in family:
            rows.append(
                {
                    "threshold": float(threshold),
                    "family_id": int(family_id),
                    "node_id": int(node),
                    "family_size": int(len(family)),
                }
            )
    return rows


def pair_rows(
    corr: np.ndarray,
    node_ids: list[int],
    threshold: float,
    graph: nx.Graph,
    xy: np.ndarray | None,
    lonlat: np.ndarray | None,
    top_n: int,
) -> list[dict[str, float | int]]:
    rows = []
    for i in range(corr.shape[0]):
        for j in range(i + 1, corr.shape[1]):
            rows.append(
                {
                    "threshold": float(threshold),
                    "node_i": int(node_ids[i]),
                    "node_j": int(node_ids[j]),
                    "correlation": float(corr[i, j]),
                    "graph_distance": graph_distance(graph, int(node_ids[i]), int(node_ids[j])),
                    "geographic_distance_m": distance_m(xy, lonlat, i, j),
                }
            )
    eligible = [row for row in rows if float(row["correlation"]) >= float(threshold)]
    if not eligible:
        eligible = rows
    return sorted(eligible, key=lambda row: float(row["correlation"]), reverse=True)[:top_n]


def write_summary(out: Path, family_df: pd.DataFrame, pair_df: pd.DataFrame, thresholds: list[float]) -> None:
    lines = [
        "# Ambiguity Family Analysis",
        "",
        "Ambiguity families are derived from sensitivity matrix column correlations for the supplied sensor layout. They are sensor-layout-specific and should not be treated as fixed node properties.",
        "",
    ]
    for threshold in thresholds:
        sub = family_df[family_df["threshold"] == threshold]
        sizes = sub.groupby("family_id")["family_size"].first().sort_values(ascending=False)
        largest = int(sizes.iloc[0]) if not sizes.empty else 0
        largest_ids = sizes[sizes == largest].index.tolist()[:5] if largest else []
        largest_nodes = []
        for family_id in largest_ids:
            nodes = sub[sub["family_id"] == family_id]["node_id"].astype(int).tolist()
            largest_nodes.append(nodes)
        lines.extend(
            [
                f"## Threshold {threshold:g}",
                "",
                f"- Number of families: {int(sizes.shape[0])}",
                f"- Largest family size: {largest}",
                f"- Nodes in largest families: {largest_nodes}",
                "",
            ]
        )
    if not pair_df.empty:
        top = pair_df.sort_values("correlation", ascending=False).head(5)
        lines.append("## Top Correlated Pairs")
        lines.append("")
        for row in top.itertuples(index=False):
            lines.append(
                f"- threshold {float(row.threshold):g}: node {int(row.node_i)} and node {int(row.node_j)} correlation {float(row.correlation):.6f}"
            )
        lines.append("")
    lines.extend(
        [
            "## Interpretation",
            "",
            "Exact Top-1 misses can be less severe when the predicted node sits in the true node's high-correlation ambiguity family. Use these outputs to interpret exact-node metrics alongside graph distance, geographic error, Top-3/Top-5 shortlist success, and inspection-cost metrics. Do not treat residual norm as the headline localisation metric.",
        ]
    )
    (out / "ambiguity_analysis_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    args = parse_args()
    network = Path(args.network)
    scenario = Path(args.scenario_dir)
    out = ensure_output_dir(args.output_dir)
    A = np.load(scenario / "sensitivity_A.npy")
    metadata = read_json_optional(scenario / "metadata.json")
    network_raw, graph, _, _ = load_network_graph(network)
    node_ids = node_ids_for_scenario(scenario, A, metadata, network_raw)
    xy, lonlat = coordinate_arrays(network_raw, node_ids)
    thresholds = [float(value) for value in args.thresholds]
    corr = sensitivity_column_correlation(A)

    all_family_rows = []
    all_summary_rows = []
    all_pair_rows = []
    for threshold in thresholds:
        families = ambiguity_families(A, node_ids=node_ids, threshold=threshold)
        all_family_rows.extend(family_rows(A, node_ids, threshold))
        sizes = [len(family) for family in families]
        non_singleton = [size for size in sizes if size > 1]
        all_summary_rows.append(
            {
                "threshold": threshold,
                "number_of_families": len(families),
                "singleton_families": int(sum(1 for size in sizes if size == 1)),
                "non_singleton_families": int(len(non_singleton)),
                "largest_family_size": int(max(sizes) if sizes else 0),
                "mean_family_size": float(np.mean(sizes)) if sizes else 0.0,
                "nodes_in_non_singleton_families": int(sum(non_singleton)),
            }
        )
        all_pair_rows.extend(pair_rows(corr, node_ids, threshold, graph, xy, lonlat, int(args.top_pairs)))

    family_df = pd.DataFrame(all_family_rows)
    summary_df = pd.DataFrame(all_summary_rows)
    pair_df = pd.DataFrame(all_pair_rows)
    family_df.to_csv(out / "ambiguity_families.csv", index=False)
    summary_df.to_csv(out / "ambiguity_family_summary.csv", index=False)
    pair_df.to_csv(out / "top_correlated_pairs.csv", index=False)

    plt.figure(figsize=(7.0, 4.8))
    for threshold in thresholds:
        sub = family_df[family_df["threshold"] == threshold]
        sizes = sub.groupby("family_id")["family_size"].first().to_numpy(dtype=int)
        if sizes.size:
            bins = np.arange(1, int(np.max(sizes)) + 2) - 0.5
            plt.hist(sizes, bins=bins, alpha=0.45, label=f"{threshold:g}")
    plt.title("Ambiguity Family Size Distribution")
    plt.xlabel("Family size")
    plt.ylabel("Count")
    plt.legend(title="threshold")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "family_size_distribution.png", dpi=220)
    plt.close()

    write_summary(out, family_df, pair_df, thresholds)
    print(f"Saved ambiguity analysis outputs to {out}")


if __name__ == "__main__":
    main()
