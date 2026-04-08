#!/usr/bin/env python3
"""
Run inverse model on the same networks as forward model.

This script:
1. Loads the 10-node forward model networks (random_n10_s0 - random_n10_s9)
2. Converts them from directed to undirected
3. Runs inverse model leak classification on each
4. Generates a comparable summary

This enables direct comparison of forward/inverse results on identical networks.
"""

import json
import argparse
from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd
import networkx as nx

# Import inverse model functions
import sys
inverse_model_path = Path(__file__).parent / 'inverse-model'
sys.path.insert(0, str(inverse_model_path))

from src.sensors import (
    choose_sensors_deterministic,
    pressure_feature_columns,
    flow_feature_columns,
)
from src.generate import GenParams, generate_balanced_dataset, write_split, write_meta
from src.networks import GraphSpec, save_graph_json
from src.models import train_nearest_centroid, train_logreg, train_random_forest
from src.eval import accuracy, topk_accuracy, mean_graph_distance_error


def load_forward_network(net_path: Path) -> Tuple[nx.DiGraph, str]:
    """Load a forward model network (directed graph from custom JSON format)."""
    with open(net_path, 'r') as f:
        data = json.load(f)
    
    # Build networkx graph from custom format
    G = nx.DiGraph()
    name = data.get('name', net_path.stem)
    
    # Add nodes with attributes
    for node_data in data.get('nodes', []):
        node_id = node_data['id']
        G.add_node(node_id, 
                   demand=node_data.get('demand', 0.0),
                   leak_rate=node_data.get('leak_rate', 0.0))
    
    # Add edges with attributes
    for edge_data in data.get('edges', []):
        u, v = edge_data['u'], edge_data['v']
        G.add_edge(u, v,
                   capacity=edge_data.get('capacity', 100.0),
                   leak_rate=edge_data.get('leak_rate', 0.0))
    
    return G, name


def _load_xy(df: pd.DataFrame, feature_cols: list[str]) -> Tuple[np.ndarray, np.ndarray]:
    """Slice a dataframe into feature matrix and integer label vector."""
    X = df[feature_cols].to_numpy(dtype=float)
    y = df["y"].to_numpy(dtype=int)
    return X, y


def _get_scores(model, X: np.ndarray) -> np.ndarray:
    """Return score/probability-like matrix (n_samples, n_classes)."""
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)

    if hasattr(model, "centroids_"):
        diffs = X[:, None, :] - model.centroids_[None, :, :]
        dists = np.sqrt(np.sum(diffs * diffs, axis=2))
        z = -dists
        z = z - z.max(axis=1, keepdims=True)
        expz = np.exp(z)
        return expz / expz.sum(axis=1, keepdims=True)

    raise ValueError("Model has neither predict_proba nor centroids_.")


def _run_one_mode(
    G: nx.Graph,
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    feature_cols: list[str],
) -> list[Tuple[str, float, float, float]]:
    """Train baseline models and collect metrics."""
    Xtr, ytr = _load_xy(train_df, feature_cols)
    Xte, yte = _load_xy(test_df, feature_cols)

    trained = [
        train_nearest_centroid(Xtr, ytr),
        train_logreg(Xtr, ytr),
        train_random_forest(Xtr, ytr),
    ]

    results: list[Tuple[str, float, float, float]] = []
    for tm in trained:
        ypred = tm.model.predict(Xte)
        acc = accuracy(yte, ypred)
        scores = _get_scores(tm.model, Xte)
        top3 = topk_accuracy(yte, scores, tm.classes_, k=3)
        gde = mean_graph_distance_error(G, yte, ypred)
        results.append((tm.name, acc, top3, gde))

    return results


def main():
    """Run inverse model on forward model networks."""
    ap = argparse.ArgumentParser(description='Run inverse model on forward model networks')
    ap.add_argument('--forward-nets', type=str, 
                    default='/Users/kevinnn.park/Documents/P4P/forward-model/networks',
                    help='Forward model networks directory')
    ap.add_argument('--out', type=str,
                    default='/Users/kevinnn.park/Documents/P4P/inverse-model/data/synthetic_matched',
                    help='Output directory for results')
    ap.add_argument('--train', type=int, default=1000, help='Training samples per case')
    ap.add_argument('--val', type=int, default=200, help='Validation samples')
    ap.add_argument('--test', type=int, default=200, help='Test samples')
    ap.add_argument('--seed', type=int, default=42, help='Random seed for data generation')
    
    args = ap.parse_args()
    
    forward_nets_dir = Path(args.forward_nets)
    out_base = Path(args.out)
    out_base.mkdir(parents=True, exist_ok=True)
    
    # Load forward model networks
    net_files = sorted(forward_nets_dir.glob('random_n10_s*.json'))
    print(f"\nFound {len(net_files)} forward model networks")
    
    params = GenParams()
    summary_rows = []
    
    for net_file in net_files:
        print(f"\n{'='*70}")
        print(f"Processing: {net_file.name}")
        print('='*70)
        
        # Load directed graph from forward model
        try:
            G_directed, name = load_forward_network(net_file)
        except Exception as e:
            print(f"❌ Error loading {net_file.name}: {e}")
            continue
        
        # Convert to undirected for inverse model
        G = G_directed.to_undirected()
        
        print(f"Network: {name}")
        print(f"  Nodes: {G.number_of_nodes()}")
        print(f"  Edges: {G.number_of_edges()}")
        
        # Create spec
        spec = GraphSpec(name=name, source=0, weight=None)
        
        # Choose sensors deterministically
        try:
            cfg = choose_sensors_deterministic(G, source=spec.source, weight=spec.weight)
            print(f"  Pressure sensors: {cfg.p_nodes}")
            print(f"  Flow sensors: {cfg.q_edges}")
        except Exception as e:
            print(f"❌ Error choosing sensors: {e}")
            continue
        
        # Generate synthetic data
        try:
            train_df, meta_train = generate_balanced_dataset(G, cfg, args.train, params, seed=args.seed)
            val_df, _ = generate_balanced_dataset(G, cfg, args.val, params, seed=args.seed + 1)
            test_df, _ = generate_balanced_dataset(G, cfg, args.test, params, seed=args.seed + 2)
            
            print(f"  Data generated: {args.train} train, {args.val} val, {args.test} test samples")
        except Exception as e:
            print(f"❌ Error generating data: {e}")
            continue
        
        # Save outputs
        out_dir = out_base / name
        out_dir.mkdir(parents=True, exist_ok=True)
        
        try:
            write_split(out_dir, "train", train_df)
            write_split(out_dir, "val", val_df)
            write_split(out_dir, "test", test_df)
            
            meta = meta_train | {
                "splits": {
                    "train": int(args.train),
                    "val": int(args.val),
                    "test": int(args.test),
                },
                "source_network": str(net_file),
            }
            write_meta(out_dir, meta)
            print(f"  ✓ Data saved to {out_dir}")
        except Exception as e:
            print(f"❌ Error saving data: {e}")
            continue
        
        # Get feature columns
        p_cols = pressure_feature_columns(cfg)
        q_cols = flow_feature_columns(cfg)
        both_cols = p_cols + q_cols
        
        # Evaluate models
        print(f"\n  Evaluating models:")
        print(f"  {'Mode':<20} {'Model':<20} {'Accuracy':<12} {'Top-3':<12} {'Distance':<12}")
        print(f"  {'-'*20} {'-'*20} {'-'*12} {'-'*12} {'-'*12}")
        
        for mode_name, feat_cols in [
            ("pressure_only", p_cols),
            ("flow_only", q_cols),
            ("combined", both_cols),
        ]:
            try:
                results = _run_one_mode(G, train_df, test_df, feat_cols)
                
                for model_name, acc, top3, gde in results:
                    print(f"  {mode_name:<20} {model_name:<20} {acc:<12.4f} {top3:<12.4f} {gde:<12.3f}")
                    
                    summary_rows.append({
                        "case": name,
                        "mode": mode_name,
                        "model": model_name,
                        "acc": float(acc),
                        "top3": float(top3),
                        "mean_graph_dist": float(gde),
                        "n_nodes": int(G.number_of_nodes()),
                        "n_edges": int(G.number_of_edges()),
                    })
            except Exception as e:
                print(f"  ❌ Error in mode {mode_name}: {e}")
                continue
    
    # Write summary
    print(f"\n{'='*70}")
    print("SUMMARY")
    print('='*70)
    
    if summary_rows:
        summary_df = pd.DataFrame(summary_rows)
        summary_path = out_base / "summary.csv"
        summary_df.to_csv(summary_path, index=False)
        print(f"\n✓ Summary saved to {summary_path}")
        print(f"\nResults shape: {summary_df.shape}")
        print(f"Cases: {summary_df['case'].nunique()}")
        print(f"Modes: {summary_df['mode'].unique()}")
        print(f"Models: {summary_df['model'].unique()}")
        
        print(f"\n--- Accuracy Statistics ---")
        print(summary_df.groupby('mode')['acc'].agg(['min', 'max', 'mean', 'std']))
        
        print(f"\n--- Top-3 Accuracy Statistics ---")
        print(summary_df.groupby('mode')['top3'].agg(['min', 'max', 'mean', 'std']))
        
        print(f"\n--- Best Configurations ---")
        best_acc = summary_df.loc[summary_df['acc'].idxmax()]
        print(f"Highest Accuracy: {best_acc['case']} - {best_acc['mode']} - {best_acc['model']}: {best_acc['acc']:.1%}")
        
        best_top3 = summary_df.loc[summary_df['top3'].idxmax()]
        print(f"Highest Top-3: {best_top3['case']} - {best_top3['mode']} - {best_top3['model']}: {best_top3['top3']:.1%}")
        
        best_dist = summary_df.loc[summary_df['mean_graph_dist'].idxmin()]
        print(f"Best Distance: {best_dist['case']} - {best_dist['mode']} - {best_dist['model']}: {best_dist['mean_graph_dist']:.2f} nodes")
        
        # Run metadata
        run_meta = {
            "model_type": "inverse_leak_classification_matched",
            "matching_forward_networks": True,
            "forward_networks_path": str(forward_nets_dir),
            "n_networks": len(net_files),
            "n_nodes_per_network": 10,
            "seed": int(args.seed),
            "splits": {
                "train": int(args.train),
                "val": int(args.val),
                "test": int(args.test),
            },
        }
        
        meta_path = out_base / "matched_run_meta.json"
        with open(meta_path, 'w') as f:
            json.dump(run_meta, f, indent=2)
        print(f"\n✓ Run metadata saved to {meta_path}")
    else:
        print("❌ No results generated!")
    
    print("\n" + "="*70)


if __name__ == "__main__":
    main()
