"""Run scenario-file research analyses for an existing leak-localisation scenario.

This is the single top-level entry point for dissertation-oriented analyses that
consume an existing scenario folder with sensitivity_A.npy, train.csv, test.csv,
and metadata.json. Reusable helpers live in scripts/research_pipeline/.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import cast

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd

from research_pipeline.common import compute_or_load_full_sensitivity
from research_pipeline.research_analysis import (
    column_metrics,
    ensure_output_dir,
    fail_missing,
    load_network_graph,
    load_scenario_arrays,
    parse_float_list,
    parse_int_list,
    prediction_metrics,
    prediction_rows,
    read_json_optional,
    sensor_nodes_from_metadata_or_network,
    singular_diagnostics,
    solve_elastic_net,
    solve_lasso,
    solve_lstsq_batch,
    solve_nnls_batch,
    solve_pinv,
    solve_ridge,
    solve_truncated_svd,
    top_correlated_pairs,
    write_json,
)
from refinement import candidate_trials_to_rows, refine_candidates


ANALYSES = ("identifiability", "ols", "lambda", "topology", "refinement", "maps", "sensor", "demand")


def rows_matching(df: pd.DataFrame, column: str, value: str) -> pd.DataFrame:
    mask = np.asarray(df[column].astype(str) == value, dtype=bool)
    return df.loc[mask, :].copy()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--network", required=True, help="Path to network.json")
    parser.add_argument("--scenario-dir", required=True, help="Scenario folder containing sensitivity_A.npy/train.csv/test.csv")
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--only", default="all", help="Comma-separated analyses to run, or all")
    parser.add_argument("--skip-demand-uncertainty", action="store_true")
    parser.add_argument("--skip-sensor-sweep", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--lambda-min", type=float, default=1e-10)
    parser.add_argument("--lambda-max", type=float, default=1e3)
    parser.add_argument("--n-lambdas", type=int, default=80)
    parser.add_argument("--ridge-alpha", type=float, default=1e-3)
    parser.add_argument("--lasso-alpha", type=float, default=1e-5)
    parser.add_argument("--elastic-net-l1-ratio", type=float, default=0.5)
    parser.add_argument("--sensor-counts", default="4,8,12,15,20,all")
    parser.add_argument("--placements", default="random,degree,greedy_condition,greedy_rank")
    parser.add_argument("--random-repeats", type=int, default=50)
    parser.add_argument("--uncertainty-levels", default="0,0.05,0.1,0.2")
    parser.add_argument("--demand-repeats", type=int, default=20)
    parser.add_argument("--models", default="ridge,lasso")
    return parser.parse_args()


def save_line(path: Path, x, y, title: str, xlabel: str, ylabel: str, yscale: str | None = None) -> None:
    plt.figure(figsize=(7.2, 4.6))
    plt.plot(x, y, marker="o", linewidth=1.5)
    if yscale:
        plt.yscale(yscale)
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(path, dpi=220)
    plt.close()


def run_identifiability(A: np.ndarray, metadata: dict, network_raw: dict, out: Path) -> None:
    out = ensure_output_dir(out)
    nodes = network_raw.get("nodes", [])
    node_ids = [int(n.get("id", n)) if isinstance(n, dict) else int(n) for n in nodes] if len(nodes) == A.shape[1] else list(range(A.shape[1]))
    diag = singular_diagnostics(A)
    norms, corr = column_metrics(A)
    max_corr = np.max(np.where(np.eye(corr.shape[0], dtype=bool), 0.0, np.abs(corr)), axis=1)
    mean_corr = (np.sum(np.abs(corr), axis=1) - 1.0) / max(corr.shape[0] - 1, 1)
    summary = pd.DataFrame(
        {
            "node": node_ids,
            "column_norm": norms,
            "max_abs_column_correlation": max_corr,
            "mean_abs_column_correlation": mean_corr,
        }
    ).sort_values("column_norm", ascending=False)
    summary.to_csv(out / "identifiability_summary.csv", index=False)
    write_json(
        out / "identifiability_summary.json",
        {
            "matrix_shape": diag["shape"],
            "num_sensors": diag["num_sensors"],
            "num_candidate_nodes": diag["num_candidate_nodes"],
            "rank": diag["rank"],
            "null_space_dimension": diag["null_space_dimension"],
            "effective_rank": diag["effective_rank"],
            "condition_number": diag["condition_number"],
            "problem_type": diag["problem_type"],
            "singular_values": diag["singular_values"],
            "most_correlated_leak_node_pairs": top_correlated_pairs(corr, node_ids),
            "least_observable_nodes": summary.sort_values("column_norm").head(25).to_dict(orient="records"),
            "most_observable_nodes": summary.head(25).to_dict(orient="records"),
        },
    )
    s = np.asarray(diag["singular_values"])
    save_line(out / "singular_value_spectrum.png", np.arange(1, len(s) + 1), s, "Singular Value Spectrum", "Index", "Singular value", "log")
    save_line(out / "cumulative_energy.png", np.arange(1, len(s) + 1), diag["cumulative_energy"], "Cumulative Singular-Value Energy", "Index", "Cumulative energy")
    save_line(out / "column_norms.png", node_ids, norms, "Sensitivity Column Norms", "Candidate node", "||A[:, j]||_2")
    plt.figure(figsize=(7.0, 6.0))
    image = plt.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1, aspect="auto")
    plt.colorbar(image, label="Column correlation")
    plt.title("Pairwise Sensitivity Column Correlation")
    plt.xlabel("Candidate node index")
    plt.ylabel("Candidate node index")
    plt.tight_layout()
    plt.savefig(out / "column_correlation_heatmap.png", dpi=220)
    plt.close()
    print(f"Saved identifiability outputs to {out}")


def run_ols(A: np.ndarray, test_csv: Path, metadata: dict, out: Path, ridge_alpha: float) -> Path:
    out = ensure_output_dir(out)
    _, x_true, y, _, _, _ = load_scenario_arrays(test_csv, A, metadata)
    predictions = {
        "ols_lstsq_raw": solve_lstsq_batch(A, y),
        "ols_min_norm_pinv_raw": solve_pinv(A, y),
        "ols_pinv_raw": solve_pinv(A, y),
        "ols_nnls": solve_nnls_batch(A, y),
        f"ridge_alpha_{ridge_alpha:g}": solve_ridge(A, y, ridge_alpha, non_negative=True),
    }
    predictions["ols_lstsq_clipped"] = np.clip(predictions["ols_lstsq_raw"], 0.0, None)
    predictions["ols_min_norm_pinv_clipped"] = np.clip(predictions["ols_min_norm_pinv_raw"], 0.0, None)
    predictions["ols_pinv_clipped"] = np.clip(predictions["ols_pinv_raw"], 0.0, None)
    for rank in (3, 5, 10, 15, 20):
        x = solve_truncated_svd(A, y, rank)
        predictions[f"ols_tsvd_r{rank}_raw"] = x
        predictions[f"ols_tsvd_r{rank}_clipped"] = np.clip(x, 0.0, None)

    rows = []
    node_rows = []
    for name, pred in predictions.items():
        rows.append({"model": name, **prediction_metrics(x_true, pred, A, y, top_ks=(1, 3, 5))})
        node_rows.extend(prediction_rows(name, x_true, pred, top_ks=(1, 3, 5)))
    pd.DataFrame(rows).sort_values(["top_1_accuracy", "nrmse"], ascending=[False, True]).to_csv(out / "ols_variant_summary.csv", index=False)
    pd.DataFrame(node_rows).to_csv(out / "node_predictions.csv", index=False)

    s = np.linalg.svd(A, compute_uv=False)
    save_line(out / "singular_value_cutoff_plot.png", np.arange(1, len(s) + 1), s, "Truncated SVD Cutoffs", "Singular value index", "Singular value", "log")
    sample = 0
    plt.figure(figsize=(10, 4.8))
    plt.plot(x_true[sample], marker="o", label="true leak")
    plt.plot(predictions["ols_pinv_clipped"][sample], marker="x", label="OLS pinv clipped")
    plt.plot(predictions[f"ridge_alpha_{ridge_alpha:g}"][sample], marker="s", label="Ridge reference")
    plt.title(f"Example Reconstruction (sample {sample})")
    plt.xlabel("Candidate node index")
    plt.ylabel("Leak rate")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "example_reconstruction.png", dpi=220)
    plt.close()
    print(f"Saved OLS outputs to {out}")
    return out / "node_predictions.csv"


def lcurve_corner(df: pd.DataFrame) -> float:
    x = np.log10(np.maximum(np.asarray(df["solution_norm"], dtype=float), 1e-30))
    y = np.log10(np.maximum(np.asarray(df["residual_norm"], dtype=float), 1e-30))
    p0 = np.array([x[0], y[0]])
    p1 = np.array([x[-1], y[-1]])
    line = p1 - p0
    dist = np.abs(np.cross(line, np.column_stack([x, y]) - p0)) / (np.linalg.norm(line) + 1e-30)
    return float(df.iloc[int(np.argmax(dist))]["lambda"])


def run_lambda(
    A: np.ndarray,
    train_csv: Path,
    test_csv: Path,
    metadata: dict,
    out: Path,
    lam_min: float,
    lam_max: float,
    n_lambdas: int,
    elastic_net_l1_ratio: float,
) -> None:
    out = ensure_output_dir(out)
    _, _, _, _, _, _ = load_scenario_arrays(train_csv, A, metadata)
    _, x_test, y_test, _, _, _ = load_scenario_arrays(test_csv, A, metadata)
    lambdas = np.logspace(np.log10(lam_min), np.log10(lam_max), n_lambdas)
    rows = []
    predictions: dict[str, dict[float, np.ndarray]] = {"ridge": {}, "lasso": {}, "elastic_net": {}}
    for model in ("ridge", "lasso", "elastic_net"):
        for lam in lambdas:
            if model == "ridge":
                pred = solve_ridge(A, y_test, lam, True)
            elif model == "lasso":
                pred = solve_lasso(A, y_test, lam, True)
            else:
                pred = solve_elastic_net(A, y_test, lam, elastic_net_l1_ratio, True)
            predictions[model][float(lam)] = pred
            metrics = prediction_metrics(x_test, pred, A, y_test, top_ks=(1, 3))
            if model == "ridge":
                norm = float(np.mean(np.linalg.norm(pred, axis=1)))
            else:
                norm = float(np.mean(np.sum(np.abs(pred), axis=1)))
            rows.append({"model": model, "lambda": float(lam), "solution_norm": norm, **metrics})
    df = pd.DataFrame(rows)
    df.to_csv(out / "lambda_sweep_summary.csv", index=False)

    best = {}
    for model in ("ridge", "lasso", "elastic_net"):
        sub = rows_matching(df, "model", model)
        corner = lcurve_corner(sub)
        best_row = (
            sub.sort_values("nrmse", ascending=True)
            .sort_values("top_3_accuracy", ascending=False)
            .sort_values("top_1_accuracy", ascending=False)
            .iloc[0]
        )
        best[model] = {"l_curve_corner_lambda": corner, "best_accuracy_lambda": float(best_row["lambda"]), "best_accuracy_top_1": float(best_row["top_1_accuracy"])}
        plt.figure(figsize=(6.6, 5.0))
        plt.plot(sub["solution_norm"], sub["residual_norm"], marker="o")
        plt.xscale("log")
        plt.yscale("log")
        plt.title(f"{model.upper()} L-curve")
        plt.xlabel("||x||_1" if model == "lasso" else "||x||_2")
        plt.ylabel("||Ax - y||_2")
        plt.grid(alpha=0.3, which="both")
        plt.tight_layout()
        plt.savefig(out / f"{model}_l_curve.png", dpi=220)
        plt.close()
    write_json(out / "best_lambda_summary.json", best)

    for metric, fname, ylabel in [("top_1_accuracy", "accuracy_vs_lambda.png", "Top-1 accuracy"), ("sparsity_pred", "sparsity_vs_lambda.png", "Sparsity"), ("nrmse", "nrmse_vs_lambda.png", "NRMSE")]:
        plt.figure(figsize=(7.2, 4.6))
        for model in ("ridge", "lasso", "elastic_net"):
            sub = rows_matching(df, "model", model)
            plt.plot(sub["lambda"], sub[metric], marker="o", label=model)
        plt.xscale("log")
        plt.title(ylabel + " vs lambda")
        plt.xlabel("lambda")
        plt.ylabel(ylabel)
        plt.legend()
        plt.grid(alpha=0.3, which="both")
        plt.tight_layout()
        plt.savefig(out / fname, dpi=220)
        plt.close()

    sample = 0
    plt.figure(figsize=(10, 5))
    plt.plot(x_test[sample], color="black", marker="o", label="true")
    for model in ("ridge", "lasso", "elastic_net"):
        lam = float(lambdas[np.argmin(np.abs(lambdas - best[model]["best_accuracy_lambda"]))])
        plt.plot(predictions[model][lam][sample], label=f"{model} {lam:.1e}")
    plt.title("Prediction Path Across Selected Lambdas")
    plt.xlabel("Candidate node index")
    plt.ylabel("Leak rate")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "lambda_prediction_path.png", dpi=220)
    plt.close()
    print(f"Saved lambda outputs to {out}")


def run_topology(A: np.ndarray, network: Path, predictions: Path | None, out: Path) -> None:
    out = ensure_output_dir(out)
    network_raw, graph, pos, node_ids = load_network_graph(network)
    if len(node_ids) != A.shape[1]:
        graph = nx.convert_node_labels_to_integers(graph)
        node_ids = list(range(A.shape[1]))
        pos = {i: (float(i), 0.0) for i in node_ids}
        network_raw = {}
    norms, corr = column_metrics(A)
    max_corr = np.max(np.where(np.eye(corr.shape[0], dtype=bool), 0.0, np.abs(corr)), axis=1)
    demand_by_node = {}
    for rec in network_raw.get("nodes", []):
        if isinstance(rec, dict):
            demand_by_node[int(rec.get("id", len(demand_by_node)))] = float(rec.get("demand", 0.0))
    positive_demand = {node: max(0.0, demand_by_node.get(node, 0.0)) for node in node_ids}
    downstream_demand = {node: 0.0 for node in node_ids}
    source = 0 if 0 in graph else node_ids[0] if node_ids else None
    if source is not None and source in graph:
        tree = nx.bfs_tree(graph, source)
        descendants = nx.descendants(tree, source)
        for node in node_ids:
            if node == source:
                served = descendants | {source}
            elif node in tree:
                served = nx.descendants(tree, node) | {node}
            else:
                served = {node}
            downstream_demand[node] = float(sum(positive_demand.get(child, 0.0) for child in served))
    true_counts = np.zeros(A.shape[1], dtype=int)
    miss_counts = np.zeros(A.shape[1], dtype=int)
    if predictions and predictions.exists():
        pred_df = pd.read_csv(predictions)
        for row in pred_df.itertuples(index=False):
            true_nodes = [int(v) for v in str(getattr(row, "true_nodes", "")).split(";") if v != ""]
            pred_top = int(getattr(row, "pred_top1", -1))
            for node in true_nodes:
                if 0 <= node < A.shape[1]:
                    true_counts[node] += 1
                    miss_counts[node] += int(pred_top not in true_nodes)
    degree = dict(graph.degree())
    bet = nx.betweenness_centrality(graph, normalized=True, weight="weight")
    close = nx.closeness_centrality(graph, distance="weight")
    try:
        eigen = nx.eigenvector_centrality_numpy(graph)
    except Exception:
        eigen = {node: np.nan for node in graph.nodes}
    articulation = set(nx.articulation_points(graph))
    bridge_adjacent = {node for edge in nx.bridges(graph) for node in edge}
    clustering = cast(dict[int, float], nx.clustering(graph))
    dist0 = nx.single_source_shortest_path_length(graph, 0) if 0 in graph else {}
    rows = []
    for idx, node in enumerate(node_ids):
        rows.append(
            {
                "node": node,
                "degree": degree.get(node, 0),
                "degree_centrality": degree.get(node, 0) / max(graph.number_of_nodes() - 1, 1),
                "betweenness_centrality": bet.get(node, 0.0),
                "closeness_centrality": close.get(node, 0.0),
                "eigenvector_centrality": eigen.get(node, np.nan),
                "articulation_point": int(node in articulation),
                "bridge_adjacent": int(node in bridge_adjacent),
                "demand": demand_by_node.get(node, 0.0),
                "downstream_demand_estimate": downstream_demand.get(node, 0.0),
                "shortest_distance_to_source_0": dist0.get(node, np.inf),
                "clustering_coefficient": clustering.get(node, 0.0),
                "column_norm": norms[idx],
                "maximum_column_correlation": max_corr[idx],
                "misprediction_count": miss_counts[idx],
                "true_leak_count": true_counts[idx],
            }
        )
    df = pd.DataFrame(rows)
    df.to_csv(out / "topology_identifiability_nodes.csv", index=False)
    plt.figure(figsize=(8, 5))
    plt.scatter(df["degree"], df["column_norm"], c=df["maximum_column_correlation"], cmap="viridis")
    plt.colorbar(label="Max abs column correlation")
    plt.title("Topology vs Observability")
    plt.xlabel("Degree")
    plt.ylabel("Sensitivity column norm")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "topology_vs_observability.png", dpi=220)
    plt.close()
    plt.figure(figsize=(8, 6))
    nx.draw_networkx_edges(graph, pos, alpha=0.35, width=0.8)
    nodes = nx.draw_networkx_nodes(graph, pos, node_color=[norms[node_ids.index(n)] if n in node_ids else 0 for n in graph.nodes], cmap="viridis", node_size=55)
    plt.colorbar(nodes, label="Sensitivity column norm")
    plt.title("Network Metric Overlay: Observability")
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out / "network_metric_overlay.png", dpi=220)
    plt.close()
    if predictions and predictions.exists():
        plt.figure(figsize=(8, 5))
        plt.scatter(df["betweenness_centrality"], df["misprediction_count"], c=df["column_norm"], cmap="plasma")
        plt.colorbar(label="Column norm")
        plt.title("Centrality vs Error")
        plt.xlabel("Betweenness centrality")
        plt.ylabel("Misprediction count")
        plt.tight_layout()
        plt.savefig(out / "centrality_vs_error.png", dpi=220)
        plt.close()
    print(f"Saved topology outputs to {out}")


def run_refinement(A: np.ndarray, test_csv: Path, metadata: dict, out: Path, ridge_alpha: float, lasso_alpha: float) -> None:
    out = ensure_output_dir(out)
    _, x_true, y, _, _, _ = load_scenario_arrays(test_csv, A, metadata)
    base = {"base_ridge": solve_ridge(A, y, ridge_alpha, True), "base_lasso": solve_lasso(A, y, lasso_alpha, True)}
    rows = []
    trials_all = []
    for name, pred in base.items():
        rows.append({"model": name, "k": 0, "leak_count": 0, **prediction_metrics(x_true, pred, A, y, top_ks=(1, 3, 5))})
        for k in (3, 5, 10):
            for leak_count in (1, 2):
                refined, trials = refine_candidates(A, y, pred, k=k, leak_count=leak_count, non_negative=True, source_model=name)
                rows.append({"model": f"refined_{name}", "k": k, "leak_count": leak_count, **prediction_metrics(x_true, refined, A, y, top_ks=(1, 3, 5))})
                trials_all.extend(candidate_trials_to_rows(trials))
    summary = pd.DataFrame(rows)
    summary.to_csv(out / "refinement_gain_summary.csv", index=False)
    pd.DataFrame(trials_all).to_csv(out / "candidate_trials.csv", index=False)
    plt.figure(figsize=(10.5, 5))
    labels = [r["model"] if r["k"] == 0 else f"{r['model']} k={r['k']} m={r['leak_count']}" for r in rows]
    plt.bar(labels, summary["top_3_accuracy"])
    plt.xticks(rotation=45, ha="right")
    plt.ylabel("Top-3 accuracy")
    plt.title("Refinement Gain")
    plt.grid(axis="y", alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "refinement_gain_barplot.png", dpi=220)
    plt.close()
    plt.figure(figsize=(10, 4.8))
    plt.plot(x_true[0], marker="o", color="black", label="true")
    plt.plot(base["base_ridge"][0], label="base ridge")
    plt.plot(base["base_lasso"][0], label="base lasso")
    plt.title("Example Refinement Case")
    plt.xlabel("Candidate node index")
    plt.ylabel("Leak rate")
    plt.legend()
    plt.tight_layout()
    plt.savefig(out / "example_refinement_case.png", dpi=220)
    plt.close()
    print(f"Saved refinement outputs to {out}")


def split_nodes(text: str) -> list[int]:
    return [int(v) for v in str(text).split(";") if str(v).strip()]


def run_maps(network: Path, predictions: Path, out: Path) -> None:
    out = ensure_output_dir(out)
    raw, graph, pos, node_ids = load_network_graph(network)
    sensors = sensor_nodes_from_metadata_or_network({}, raw)
    pred = pd.read_csv(predictions)
    if "model" in pred.columns and not pred.empty:
        pred = pred[pred["model"] == pred["model"].iloc[0]].copy()
    n = max(max(node_ids) + 1 if node_ids else 0, 1)
    confusion = np.zeros((n, n), dtype=int)
    err_freq = np.zeros(n, dtype=int)
    success = np.zeros(n, dtype=float)
    total = np.zeros(n, dtype=float)
    for row in pred.itertuples(index=False):
        true_nodes = split_nodes(getattr(row, "true_nodes", ""))
        pred_top = int(getattr(row, "pred_top1", -1))
        ok = int(getattr(row, "top_3_success", getattr(row, "top_1_success", 0)))
        for node in true_nodes:
            if 0 <= node < n and 0 <= pred_top < n:
                confusion[node, pred_top] += 1
                err_freq[node] += int(pred_top not in true_nodes)
                success[node] += ok
                total[node] += 1
    plt.figure(figsize=(7, 6))
    image = plt.imshow(confusion, cmap="magma", aspect="auto")
    plt.colorbar(image, label="Count")
    plt.title("Confusion Heatmap: True vs Predicted Top-1")
    plt.xlabel("Predicted node")
    plt.ylabel("True leak node")
    plt.tight_layout()
    plt.savefig(out / "confusion_heatmap_true_vs_pred.png", dpi=220)
    plt.close()
    plt.figure(figsize=(8, 4.8))
    plt.bar(np.arange(n), err_freq)
    plt.title("Node Error Frequency")
    plt.xlabel("True leak node")
    plt.ylabel("Top-1 misses")
    plt.tight_layout()
    plt.savefig(out / "node_error_frequency.png", dpi=220)
    plt.close()
    rate = np.divide(success, total, out=np.zeros_like(success), where=total > 0)
    plt.figure(figsize=(8, 6))
    nx.draw_networkx_edges(graph, pos, alpha=0.35, width=0.8)
    nx.draw_networkx_nodes(graph, pos, node_color="#d7d7d7", node_size=48)
    if sensors:
        nx.draw_networkx_nodes(graph, pos, nodelist=[n for n in sensors if n in graph], node_color="#2b6cb0", node_shape="s", node_size=80)
    nodes = nx.draw_networkx_nodes(graph, pos, nodelist=[n for n in graph.nodes if int(n) < len(rate)], node_color=[rate[int(n)] for n in graph.nodes if int(n) < len(rate)], cmap="viridis", vmin=0, vmax=1, node_size=72)
    plt.colorbar(nodes, label="Top-k success rate")
    plt.title("Top-k Success Map")
    plt.axis("equal")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out / "topk_success_map.png", dpi=220)
    plt.close()
    if not pred.empty:
        row = pred.iloc[0]
        true_nodes = split_nodes(row["true_nodes"])
        pred_nodes = split_nodes(row.get("pred_top_nodes", str(row["pred_top1"])))[:5]
        plt.figure(figsize=(8, 6))
        nx.draw_networkx_edges(graph, pos, alpha=0.35, width=0.8)
        nx.draw_networkx_nodes(graph, pos, node_color="#d7d7d7", node_size=48)
        nx.draw_networkx_nodes(graph, pos, nodelist=[n for n in pred_nodes if n in graph], node_color="#f6ad55", node_size=110, label="top-k")
        nx.draw_networkx_nodes(graph, pos, nodelist=[n for n in true_nodes if n in graph], node_color="#2f855a", node_shape="*", node_size=220, label="true")
        plt.legend()
        plt.title("Example True vs Predicted Map")
        plt.axis("equal")
        plt.axis("off")
        plt.tight_layout()
        plt.savefig(out / "example_true_vs_pred_map.png", dpi=220)
        plt.close()
    print(f"Saved map outputs to {out}")


def condition_score(A: np.ndarray) -> tuple[int, float, float]:
    s = np.linalg.svd(A, compute_uv=False)
    rank = int(np.linalg.matrix_rank(A))
    smallest = float(s[-1]) if s.size else 0.0
    cond = float(s[0] / s[-1]) if s.size and s[-1] > 1e-15 else float("inf")
    return rank, smallest, cond


def choose_greedy(A_all: np.ndarray, candidates: list[int], count: int, mode: str) -> list[int]:
    selected: list[int] = []
    remaining = list(candidates)
    while len(selected) < count and remaining:
        best_node = None
        best_key = None
        for node in remaining:
            trial = selected + [node]
            rank, smallest, cond = condition_score(A_all[trial, :])
            key = (rank, smallest, -cond, -node) if mode == "greedy_rank" else (smallest, rank, -cond, -node)
            if best_key is None or key > best_key:
                best_key = key
                best_node = node
        if best_node is None:
            break
        selected.append(int(best_node))
        remaining.remove(int(best_node))
    return sorted(selected)


def run_sensor(network: Path, scenario: Path, out: Path, seed: int, ridge_alpha: float, lasso_alpha: float, sensor_counts: str, placements_text: str, random_repeats: int) -> None:
    out = ensure_output_dir(out)
    _, graph, _, _ = load_network_graph(network)
    A_all = compute_or_load_full_sensitivity(network, out / "cache")
    scenario_A = np.load(scenario / "sensitivity_A.npy")
    metadata = read_json_optional(scenario / "metadata.json")
    _, x_test, _, _, _, _ = load_scenario_arrays(scenario / "test.csv", scenario_A, metadata)
    rng = np.random.default_rng(seed)
    counts = [A_all.shape[0] if v == "all" else int(v) for v in parse_int_list(sensor_counts, allow_all=True)]
    counts = sorted(set(min(max(1, count), A_all.shape[0]) for count in counts))
    placements = [item.strip() for item in placements_text.split(",") if item.strip()]
    candidates = list(range(A_all.shape[0]))
    degree_sorted = [int(node) for node, _ in sorted(graph.degree(), key=lambda item: (item[1], -item[0]), reverse=True) if int(node) in candidates]
    rows = []
    for count in counts:
        for placement in placements:
            repeats = random_repeats if placement == "random" else 1
            for repeat in range(repeats):
                if placement == "random":
                    sensors = sorted(rng.choice(candidates, size=count, replace=False).astype(int).tolist())
                elif placement == "degree":
                    sensors = sorted(degree_sorted[:count])
                elif placement in {"greedy_rank", "greedy_condition"}:
                    sensors = choose_greedy(A_all, candidates, count, placement)
                else:
                    raise ValueError(f"Unknown placement: {placement}")
                A = A_all[sensors, :]
                y = x_test @ A.T
                diag = singular_diagnostics(A)
                row = {
                    "sensor_count": count,
                    "placement": placement,
                    "repeat": repeat,
                    "sensor_nodes": ";".join(map(str, sensors)),
                    "rank": diag["rank"],
                    "effective_rank": diag["effective_rank"],
                    "condition_number": diag["condition_number"],
                }
                for model, pred in {"ridge": solve_ridge(A, y, ridge_alpha, True), "lasso": solve_lasso(A, y, lasso_alpha, True)}.items():
                    metrics = prediction_metrics(x_test, pred, A, y, top_ks=(1, 3))
                    row[f"{model}_top_1_accuracy"] = metrics["top_1_accuracy"]
                    row[f"{model}_top_3_accuracy"] = metrics["top_3_accuracy"]
                    row[f"{model}_nrmse"] = metrics["nrmse"]
                rows.append(row)
    df = pd.DataFrame(rows)
    df.to_csv(out / "sensor_sweep_summary.csv", index=False)
    agg = df.groupby(["sensor_count", "placement"], as_index=False).mean(numeric_only=True)
    for metric, fname, ylabel, yscale in [("rank", "rank_vs_sensor_count.png", "Rank", None), ("condition_number", "condition_vs_sensor_count.png", "Condition number", "log"), ("ridge_top_1_accuracy", "accuracy_vs_sensor_count.png", "Ridge top-1 accuracy", None)]:
        plt.figure(figsize=(7.2, 4.6))
        for placement in agg["placement"].unique():
            sub = agg[agg["placement"] == placement]
            plt.plot(sub["sensor_count"], sub[metric], marker="o", label=placement)
        if yscale:
            plt.yscale(yscale)
        plt.title(ylabel + " vs sensor count")
        plt.xlabel("Sensor count")
        plt.ylabel(ylabel)
        plt.legend()
        plt.grid(alpha=0.3, which="both")
        plt.tight_layout()
        plt.savefig(out / fname, dpi=220)
        plt.close()
    plt.figure(figsize=(8, 5))
    for placement in agg["placement"].unique():
        sub = agg[agg["placement"] == placement]
        plt.plot(sub["rank"], sub["condition_number"], marker="o", label=placement)
    plt.yscale("log")
    plt.title("Placement Comparison: Rank vs Conditioning")
    plt.xlabel("Rank")
    plt.ylabel("Condition number")
    plt.legend()
    plt.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(out / "placement_comparison.png", dpi=220)
    plt.close()
    print(f"Saved sensor outputs to {out}")


def recompute_A_for_demands(network: Path, sensor_nodes: list[int], demands: np.ndarray) -> np.ndarray:
    from core.sensitivity import SensitivityAnalyzer
    from core.solver import HydraulicSolver
    from utils.loaders import load_network_from_json

    water_network = load_network_from_json(str(network))
    water_network.demands = np.asarray(demands, dtype=float)
    solver = HydraulicSolver(water_network, tolerance=1e-3, relax=0.4)
    baseline = solver.solve(water_network.demands, leaks=None)
    if not baseline.get("converged", False):
        raise RuntimeError("Hydraulic baseline did not converge for perturbed demands.")
    analyzer = SensitivityAnalyzer(solver, epsilon=1e-5)
    return np.asarray(analyzer.compute_A(water_network.demands, sensor_nodes=sensor_nodes)["A"], dtype=float)


def run_demand(network: Path, scenario: Path, out: Path, ridge_alpha: float, lasso_alpha: float, uncertainty_levels: str, repeats: int, models_text: str, seed: int) -> None:
    out = ensure_output_dir(out)
    A_base = np.load(scenario / "sensitivity_A.npy")
    metadata = read_json_optional(scenario / "metadata.json")
    sensor_nodes = [int(v) for v in metadata.get("sensor_nodes", list(range(A_base.shape[0])))]
    _, x_test, y_test, _, _, _ = load_scenario_arrays(scenario / "test.csv", A_base, metadata)
    from utils.loaders import load_network_from_json

    base_network = load_network_from_json(str(network))
    base_demands = np.asarray(base_network.demands, dtype=float)
    levels = parse_float_list(uncertainty_levels)
    models = [item.strip().lower() for item in models_text.split(",") if item.strip()]
    rng = np.random.default_rng(seed)
    rows = []
    for level in levels:
        for repeat in range(repeats):
            try:
                if level == 0:
                    A = A_base
                else:
                    factors = np.clip(rng.normal(1.0, level, size=base_demands.shape), 0.05, None)
                    demands = base_demands * factors
                    demands[0] = -float(np.sum(demands[1:]))
                    A = recompute_A_for_demands(network, sensor_nodes, demands)
            except RuntimeError as exc:
                for model in models:
                    rows.append(
                        {
                            "uncertainty_level": level,
                            "repeat": repeat,
                            "model": model,
                            "hydraulic_converged": False,
                            "failure_reason": str(exc),
                        }
                    )
                continue
            diag = singular_diagnostics(A)
            for model in models:
                if model == "ridge":
                    pred = solve_ridge(A, y_test, ridge_alpha, True)
                elif model == "lasso":
                    pred = solve_lasso(A, y_test, lasso_alpha, True)
                else:
                    raise ValueError(f"Unsupported demand uncertainty model: {model}")
                rows.append({"uncertainty_level": level, "repeat": repeat, "model": model, "hydraulic_converged": True, "failure_reason": "", "rank": diag["rank"], "effective_rank": diag["effective_rank"], "condition_number": diag["condition_number"], **prediction_metrics(x_test, pred, A, y_test, top_ks=(1, 3))})
    df = pd.DataFrame(rows)
    df.to_csv(out / "demand_uncertainty_summary.csv", index=False)
    convergence = (
        df.groupby(["uncertainty_level", "model"], as_index=False)["hydraulic_converged"]
        .mean()
        .rename(columns={"hydraulic_converged": "hydraulic_convergence_rate"})
    )
    convergence.to_csv(out / "demand_uncertainty_convergence.csv", index=False)
    successful = df.loc[np.asarray(df["hydraulic_converged"], dtype=bool), :].copy()
    if successful.empty:
        raise RuntimeError("No perturbed-demand hydraulic solves converged; metrics cannot be computed.")
    agg = successful.groupby(["uncertainty_level", "model"], as_index=False).mean(numeric_only=True)
    for metric, fname, ylabel in [("top_1_accuracy", "accuracy_vs_demand_uncertainty.png", "Top-1 accuracy"), ("nrmse", "nrmse_vs_demand_uncertainty.png", "NRMSE"), ("condition_number", "condition_vs_demand_uncertainty.png", "Condition number")]:
        plt.figure(figsize=(7.2, 4.6))
        for model in agg["model"].unique():
            sub = agg[agg["model"] == model]
            plt.plot(sub["uncertainty_level"], sub[metric], marker="o", label=model)
        if metric == "condition_number":
            plt.yscale("log")
        plt.title(ylabel + " vs demand uncertainty")
        plt.xlabel("Demand perturbation std. fraction")
        plt.ylabel(ylabel)
        plt.legend()
        plt.grid(alpha=0.3, which="both")
        plt.tight_layout()
        plt.savefig(out / fname, dpi=220)
        plt.close()
    print(f"Saved demand outputs to {out}")


def write_index(out: Path, root: Path, sections: list[tuple[str, Path, list[str]]]) -> None:
    lines = ["Research Analysis Index", ""]
    for title, folder, files in sections:
        lines.append(title)
        for fname in files:
            path = folder / fname
            if path.exists():
                try:
                    shown = path.relative_to(root)
                except ValueError:
                    shown = path
                lines.append(f"- {shown}")
        lines.append("")
    path = out / "research_analysis_index.txt"
    path.write_text("\n".join(lines), encoding="utf-8")
    print(f"Saved suite index to {path}")


def selected_analyses(args: argparse.Namespace) -> set[str]:
    if args.only.strip().lower() == "all":
        chosen: set[str] = set(ANALYSES)
    else:
        chosen = {item.strip().lower() for item in args.only.split(",") if item.strip()}
        unknown = chosen - set(ANALYSES)
        if unknown:
            raise ValueError(f"Unknown analyses: {', '.join(sorted(unknown))}")
    if args.skip_sensor_sweep:
        chosen.discard("sensor")
    if args.skip_demand_uncertainty:
        chosen.discard("demand")
    return chosen


def main() -> None:
    args = parse_args()
    root = Path.cwd()
    network = fail_missing(args.network, "Network JSON")
    scenario = fail_missing(args.scenario_dir, "Scenario directory")
    out = ensure_output_dir(args.output_dir)
    A = np.load(fail_missing(scenario / "sensitivity_A.npy", "Scenario sensitivity_A.npy"))
    train = fail_missing(scenario / "train.csv", "Scenario train.csv")
    test = fail_missing(scenario / "test.csv", "Scenario test.csv")
    metadata = read_json_optional(scenario / "metadata.json")
    network_raw = read_json_optional(network)
    chosen = selected_analyses(args)

    dirs = {
        "identifiability": out / "identifiability",
        "ols": out / "ols_variants",
        "lambda": out / "lambda_sweep",
        "topology": out / "topology_identifiability",
        "refinement": out / "refinement_gain",
        "maps": out / "error_maps",
        "sensor": out / "sensor_identifiability_sweep",
        "demand": out / "demand_uncertainty",
    }
    predictions = dirs["ols"] / "node_predictions.csv"

    if "identifiability" in chosen:
        run_identifiability(A, metadata, network_raw, dirs["identifiability"])
    if "ols" in chosen or "topology" in chosen or "maps" in chosen:
        if not predictions.exists() or "ols" in chosen:
            predictions = run_ols(A, test, metadata, dirs["ols"], args.ridge_alpha)
    if "lambda" in chosen:
        run_lambda(A, train, test, metadata, dirs["lambda"], args.lambda_min, args.lambda_max, args.n_lambdas, args.elastic_net_l1_ratio)
    if "topology" in chosen:
        run_topology(A, network, predictions, dirs["topology"])
    if "refinement" in chosen:
        run_refinement(A, test, metadata, dirs["refinement"], args.ridge_alpha, args.lasso_alpha)
    if "maps" in chosen:
        run_maps(network, predictions, dirs["maps"])
    if "sensor" in chosen:
        run_sensor(network, scenario, dirs["sensor"], args.seed, args.ridge_alpha, args.lasso_alpha, args.sensor_counts, args.placements, args.random_repeats)
    if "demand" in chosen:
        run_demand(network, scenario, dirs["demand"], args.ridge_alpha, args.lasso_alpha, args.uncertainty_levels, args.demand_repeats, args.models, args.seed)

    sections = [
        ("Identifiability", dirs["identifiability"], ["identifiability_summary.csv", "identifiability_summary.json", "singular_value_spectrum.png"]),
        ("OLS Variants", dirs["ols"], ["ols_variant_summary.csv", "node_predictions.csv", "example_reconstruction.png"]),
        ("Lambda Sweep", dirs["lambda"], ["lambda_sweep_summary.csv", "best_lambda_summary.json", "ridge_l_curve.png", "lasso_l_curve.png", "elastic_net_l_curve.png"]),
        ("Topology", dirs["topology"], ["topology_identifiability_nodes.csv", "topology_vs_observability.png", "network_metric_overlay.png"]),
        ("Refinement", dirs["refinement"], ["refinement_gain_summary.csv", "candidate_trials.csv", "refinement_gain_barplot.png"]),
        ("Error Maps", dirs["maps"], ["confusion_heatmap_true_vs_pred.png", "topk_success_map.png", "example_true_vs_pred_map.png"]),
        ("Sensor Sweep", dirs["sensor"], ["sensor_sweep_summary.csv", "rank_vs_sensor_count.png", "condition_vs_sensor_count.png"]),
        ("Demand Uncertainty", dirs["demand"], ["demand_uncertainty_summary.csv", "demand_uncertainty_convergence.csv", "accuracy_vs_demand_uncertainty.png", "nrmse_vs_demand_uncertainty.png"]),
    ]
    write_index(out, root, sections)


if __name__ == "__main__":
    main()
