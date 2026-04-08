from __future__ import annotations

"""CLI to generate synthetic leak datasets and benchmark simple models."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import networkx as nx

from .networks import GraphSpec, make_graph10, make_graph20, save_graph_json
from .network_generator import NetworkParams, generate_random_network
from .sensors import (
    choose_sensors_deterministic,
    pressure_feature_columns,
    flow_feature_columns,
)
from .generate import GenParams, generate_balanced_dataset, write_split, write_meta
from .models import train_nearest_centroid, train_logreg, train_random_forest
from .eval import accuracy, topk_accuracy, mean_graph_distance_error


def _workspace_paths() -> tuple[Path, Path]:
    """Return (data_root, networks_root) under leak-detection folder."""
    leak_root = Path(__file__).resolve().parents[1]
    data_root = leak_root / "data" / "synthetic"
    networks_root = leak_root / "networks"
    return data_root, networks_root


def _load_xy(df: pd.DataFrame, feature_cols: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """Slice a dataframe into feature matrix and integer label vector."""
    X = df[feature_cols].to_numpy(dtype=float)
    y = df["y"].to_numpy(dtype=int)
    return X, y


def _get_scores(model, X: np.ndarray) -> np.ndarray:
    """
    Return score/probability-like matrix (n_samples, n_classes).

    - If model supports predict_proba -> return that.
    - If model is NearestCentroid -> convert centroid distances to softmax scores.
    """
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)

    # NearestCentroid (sklearn.neighbors.NearestCentroid)
    if hasattr(model, "centroids_"):
        diffs = X[:, None, :] - model.centroids_[None, :, :]
        dists = np.sqrt(np.sum(diffs * diffs, axis=2))  # (n_samples, n_classes)
        z = -dists
        z = z - z.max(axis=1, keepdims=True)  # stability
        expz = np.exp(z)
        return expz / expz.sum(axis=1, keepdims=True)

    raise ValueError("Model has neither predict_proba nor centroids_.")


def _run_one_mode(
    G: nx.Graph,
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    feature_cols: list[str],
) -> list[tuple[str, float, float, float]]:
    """Train baseline models and collect accuracy/top-k/graph-distance metrics."""
    Xtr, ytr = _load_xy(train_df, feature_cols)
    Xte, yte = _load_xy(test_df, feature_cols)

    trained = [
        train_nearest_centroid(Xtr, ytr),
        train_logreg(Xtr, ytr),
        train_random_forest(Xtr, ytr),
    ]

    results: list[tuple[str, float, float, float]] = []
    for tm in trained:
        ypred = tm.model.predict(Xte)
        acc = accuracy(yte, ypred)

        scores = _get_scores(tm.model, Xte)
        top3 = topk_accuracy(yte, scores, tm.classes_, k=3)

        gde = mean_graph_distance_error(G, yte, ypred)
        results.append((tm.name, acc, top3, gde))

    return results


def main() -> None:
    """Generate synthetic datasets and evaluate inverse baselines."""
    ap = argparse.ArgumentParser()
    data_root, networks_root = _workspace_paths()

    ap.add_argument("--out", type=str, default=str(data_root), help="Output base directory")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--train", type=int, default=1_000)
    ap.add_argument("--val", type=int, default=200)
    ap.add_argument("--test", type=int, default=200)
    ap.add_argument("--graph-mode", choices=["fixed", "random"], default="random")
    ap.add_argument("--random-graphs", type=int, default=10, help="Number of random graphs when graph-mode=random")
    ap.add_argument("--random-nodes", type=int, default=10, help="Nodes per random graph when graph-mode=random")
    args = ap.parse_args()

    if args.graph_mode == "fixed":
        graphs = [
            make_graph10(),
            make_graph20(),
        ]
    else:
        graphs = []
        for i in range(args.random_graphs):
            rp = NetworkParams(n_nodes=args.random_nodes, seed=args.seed + i)
            Gd, _, _ = generate_random_network(rp)
            Gu = Gd.to_undirected()
            name = f"random_n{args.random_nodes}_s{args.seed + i}"
            graphs.append((Gu, GraphSpec(name=name, source=0, weight=None)))

    params = GenParams()
    summary_rows: list[dict[str, float | int | str]] = []

    for (G, spec) in graphs:
        # Save network JSON (so you can inspect and later reuse)
        net_path = networks_root / f"{spec.name}.json"
        save_graph_json(G, spec, net_path)

        # Deterministic sensors
        cfg = choose_sensors_deterministic(G, source=spec.source, weight=spec.weight)

        # Generate data
        out_dir = Path(args.out) / spec.name
        train_df, meta_train = generate_balanced_dataset(G, cfg, args.train, params, seed=args.seed)
        val_df, _ = generate_balanced_dataset(G, cfg, args.val, params, seed=args.seed + 1)
        test_df, _ = generate_balanced_dataset(G, cfg, args.test, params, seed=args.seed + 2)

        meta = meta_train | {
            "splits": {
                "train": int(args.train),
                "val": int(args.val),
                "test": int(args.test),
            }
        }

        write_split(out_dir, "train", train_df)
        write_split(out_dir, "val", val_df)
        write_split(out_dir, "test", test_df)
        write_meta(out_dir, meta)

        p_cols = pressure_feature_columns(cfg)
        q_cols = flow_feature_columns(cfg)
        both_cols = p_cols + q_cols

        print(f"\n=== {spec.name} ===")
        print(f"Pressure sensors: {cfg.p_nodes}")
        print(f"Flow sensors: {cfg.q_edges}")
        print("Columns(p):", p_cols)
        print("Columns(q):", q_cols)

        for mode_name, feat_cols in [
            ("pressure_only", p_cols),
            ("flow_only", q_cols),
            ("combined", both_cols),
        ]:
            results = _run_one_mode(G, train_df, test_df, feat_cols)

            print(f"\n--- Mode: {mode_name} (n_features={len(feat_cols)}) ---")
            print("model\t\t\tacc\t\ttop3\t\tmean_graph_dist")
            for name, acc, top3, gde in results:
                print(f"{name:20s}{acc:0.4f}\t\t{top3:0.4f}\t\t{gde:0.3f}")

                summary_rows.append(
                    {
                        "case": spec.name,
                        "mode": mode_name,
                        "model": name,
                        "acc": float(acc),
                        "top3": float(top3),
                        "mean_graph_dist": float(gde),
                        "n_nodes": int(G.number_of_nodes()),
                        "n_edges": int(G.number_of_edges()),
                    }
                )

    out_base = Path(args.out)
    out_base.mkdir(parents=True, exist_ok=True)
    summary_df = pd.DataFrame(summary_rows)
    summary_df.to_csv(out_base / "summary.csv", index=False)

    run_meta = {
        "model_type": "inverse_leak_classification",
        "transient": False,
        "graph_mode": args.graph_mode,
        "random_graphs": int(args.random_graphs),
        "random_nodes": int(args.random_nodes),
        "seed": int(args.seed),
        "splits": {
            "train": int(args.train),
            "val": int(args.val),
            "test": int(args.test),
        },
    }
    (out_base / "run_meta.json").write_text(json.dumps(run_meta, indent=2))

    print(f"\nCompleted {len(graphs)} inverse cases.")
    print(f"Summary: {out_base / 'summary.csv'}")
    print(f"Run meta: {out_base / 'run_meta.json'}")


if __name__ == "__main__":
    main()