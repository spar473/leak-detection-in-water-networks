from __future__ import annotations

"""Visualization helpers for generated leak-detection datasets."""

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Iterable, Optional, Tuple

import numpy as np
import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt

# Allow running as a script (`python src/viz.py`) or as a module (`python -m leak_detection.src.viz`).
if __package__ in (None, ""):
    import sys

    sys.path.append(str(Path(__file__).resolve().parent))
    from networks import load_graph_json
    from sensors import SensorConfig
else:
    from .networks import load_graph_json
    from .sensors import SensorConfig


def plot_network_with_sensors(
    G: nx.Graph,
    source: int = 0,
    p_nodes: Iterable[int] = (),
    q_edges: Iterable[tuple[int, int]] = (),
    title: str = "",
    pos: Optional[dict[int, tuple[float, float]]] = None,
) -> dict[int, tuple[float, float]]:
    """Draw the network highlighting source, pressure nodes, and flow edges.

    Returns the layout positions used so they can be reused across plots.
    """
    if pos is None:
        # deterministic-ish layout when seed is fixed
        pos = nx.spring_layout(G, seed=0)

    p_nodes = list(p_nodes)
    q_edges = [tuple(e) for e in q_edges]

    plt.figure(figsize=(7, 5))
    nx.draw_networkx_edges(G, pos, alpha=0.35, width=1.5)

    # all nodes
    nx.draw_networkx_nodes(G, pos, node_size=450, node_color="#d9d9d9", edgecolors="#333333", linewidths=0.8)

    # source
    nx.draw_networkx_nodes(G, pos, nodelist=[source], node_size=520, node_color="#3182bd", edgecolors="#08306b", linewidths=1.2)

    # pressure sensors
    if p_nodes:
        nx.draw_networkx_nodes(G, pos, nodelist=p_nodes, node_size=520, node_color="#e6550d", edgecolors="#7f2704", linewidths=1.2)

    # flow sensor edges
    if q_edges:
        nx.draw_networkx_edges(G, pos, edgelist=q_edges, width=4.0, edge_color="#31a354", alpha=0.9)

    # labels
    nx.draw_networkx_labels(G, pos, font_size=10)

    lab = [
        "grey: nodes",
        "blue: source",
        "orange: pressure sensors",
        "green edges: flow sensors",
    ]
    plt.title(title or "Network + sensors\n" + ", ".join(lab))
    plt.axis("off")
    plt.tight_layout()
    return pos


def plot_feature_distributions(
    df: pd.DataFrame,
    feature_cols: list[str],
    title: str = "",
) -> None:
    """Plot a histogram grid of selected feature columns."""
    n = len(feature_cols)
    ncols = min(3, n)
    nrows = int(np.ceil(n / ncols))

    plt.figure(figsize=(4.5 * ncols, 3.2 * nrows))
    for i, col in enumerate(feature_cols, start=1):
        plt.subplot(nrows, ncols, i)
        plt.hist(df[col].values, bins=50, alpha=0.85, color="#4c78a8")
        plt.title(col)
        plt.grid(alpha=0.2)
    plt.suptitle(title or "Feature distributions", y=1.02)
    plt.tight_layout()


def plot_no_leak_vs_leak_scatter(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str = "",
) -> None:
    """Scatter plot comparing y=0 (no leak) vs y>0 (leak) for two features."""
    y = df["y"].to_numpy()
    mask0 = y == 0
    mask1 = y > 0

    plt.figure(figsize=(6.0, 5.0))
    plt.scatter(df.loc[mask0, x_col], df.loc[mask0, y_col], s=12, alpha=0.35, label="no leak (y=0)")
    plt.scatter(df.loc[mask1, x_col], df.loc[mask1, y_col], s=12, alpha=0.25, label="leak (y>0)")
    plt.xlabel(x_col)
    plt.ylabel(y_col)
    plt.title(title or f"No-leak vs leak scatter: {x_col} vs {y_col}")
    plt.legend()
    plt.grid(alpha=0.25)
    plt.tight_layout()


def plot_confusion_matrix(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    n_classes: int,
    title: str = "Confusion matrix",
    normalize: bool = True,
    max_classes: int = 30,
) -> None:
    """Plot a confusion matrix with optional row-normalization.

    For larger class counts this gets visually dense; ``max_classes`` limits usage.
    """
    if n_classes > max_classes:
        raise ValueError(f"Too many classes ({n_classes}) for a readable confusion matrix plot.")

    cm = np.zeros((n_classes, n_classes), dtype=float)
    for yt, yp in zip(y_true, y_pred):
        cm[int(yt), int(yp)] += 1.0

    if normalize:
        row_sums = cm.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1.0
        cm = cm / row_sums

    plt.figure(figsize=(7, 6))
    plt.imshow(cm, interpolation="nearest", cmap="Blues")
    plt.colorbar(fraction=0.046, pad=0.04)
    plt.title(title + (" (row-normalized)" if normalize else ""))
    plt.xlabel("Predicted")
    plt.ylabel("True")
    plt.xticks(range(n_classes))
    plt.yticks(range(n_classes))
    plt.tight_layout()


def load_generated_split(
    graph: str,
    split: str = "train",
    base_dir: str | Path = "data/synthetic",
) -> tuple[pd.DataFrame, dict, nx.Graph, SensorConfig]:
    """Load a generated split, its metadata, graph, and sensor config.

    Args:
        graph: Graph name (e.g., ``graph10`` or ``graph20``).
        split: One of ``train``, ``val``, or ``test``.
        base_dir: Base output directory produced by run_experiment.
    """
    out_dir = Path(base_dir) / graph
    df = pd.read_csv(out_dir / f"{split}.csv")
    meta = json.loads((out_dir / "meta.json").read_text())

    G, spec = load_graph_json(Path("networks") / f"{graph}.json")
    scfg = meta.get("sensor_config", {})
    cfg = SensorConfig(
        source=scfg.get("source", spec.source),
        p_nodes=tuple(scfg.get("p_nodes", [])),
        q_edges=tuple(tuple(e) for e in scfg.get("q_edges", [])),
        weight=scfg.get("weight", spec.weight),
    )
    return df, meta, G, cfg


def quicklook_generated_dataset(
    graph: str = "graph10",
    split: str = "train",
    base_dir: str | Path = "data/synthetic",
    sample: int = 500,
    show: bool = True,
    save_prefix: Optional[str] = None,
    pred_col: Optional[str] = "y_pred",
    normalize_confusion: bool = True,
) -> None:
    """Convenience routine to visualize a generated dataset split.

    Produces:
    - network plot with sensors highlighted
    - feature distribution histograms (sampled)
    - scatter of the first two features vs leak/no-leak labels
    - confusion matrix (uses prediction column if available)
    Optionally saves figures with ``save_prefix`` instead of showing.
    """
    df, meta, G, cfg = load_generated_split(graph, split=split, base_dir=base_dir)

    # Plot network with sensors
    pos = plot_network_with_sensors(G, source=cfg.source, p_nodes=cfg.p_nodes, q_edges=cfg.q_edges, title=f"{graph}: sensors")
    if save_prefix:
        plt.savefig(f"{save_prefix}_network.png", dpi=150)

    # Feature plots
    feature_cols = [c for c in meta.get("columns", []) if c != "y"] or [c for c in df.columns if c != "y"]
    df_sample = df.sample(min(len(df), sample), random_state=0) if len(df) > sample else df
    plot_feature_distributions(df_sample, feature_cols, title=f"{graph} {split} features (n={len(df_sample)})")
    if save_prefix:
        plt.savefig(f"{save_prefix}_features.png", dpi=150)

    if len(feature_cols) >= 2:
        plot_no_leak_vs_leak_scatter(
            df_sample,
            feature_cols[0],
            feature_cols[1],
            title=f"{graph} {split}: {feature_cols[0]} vs {feature_cols[1]}",
        )
        if save_prefix:
            plt.savefig(f"{save_prefix}_scatter.png", dpi=150)

    # Confusion matrix: prefer explicit prediction column, then common fallbacks.
    y_true = df["y"].to_numpy().astype(int)
    pred_candidates = [pred_col] if pred_col else []
    pred_candidates.extend(["pred", "prediction", "yhat", "y_hat"])
    pred_candidates = [c for c in pred_candidates if c and c in df.columns]

    if pred_candidates:
        pred_used = pred_candidates[0]
        y_pred = df[pred_used].to_numpy().astype(int)
        cm_title = f"{graph} {split}: confusion matrix ({pred_used})"
    else:
        # Keep quicklook self-contained even without model outputs.
        y_pred = y_true.copy()
        cm_title = f"{graph} {split}: confusion matrix (oracle y vs y; no prediction column found)"

    n_classes = int(max(np.max(y_true), np.max(y_pred))) + 1 if len(y_true) else 1
    plot_confusion_matrix(y_true, y_pred, n_classes=n_classes, title=cm_title, normalize=normalize_confusion)
    if save_prefix:
        plt.savefig(f"{save_prefix}_confusion.png", dpi=150)

    if show and not save_prefix:
        plt.show()


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Visualize generated leak-detection datasets.")
    ap.add_argument("--graph", type=str, default="graph10", help="Graph name, e.g. graph10 or graph20")
    ap.add_argument("--split", type=str, default="train", help="Dataset split: train/val/test")
    ap.add_argument("--base-dir", type=str, default="data/synthetic", help="Base directory containing generated data")
    ap.add_argument("--sample", type=int, default=500, help="Rows to sample for histograms and scatter")
    ap.add_argument("--save-prefix", type=str, default=None, help="If set, save figures with this prefix instead of showing")
    ap.add_argument(
        "--pred-col",
        type=str,
        default="y_pred",
        help="Prediction column for confusion matrix (falls back to common names, then y vs y)",
    )
    ap.add_argument(
        "--no-normalize-confusion",
        action="store_true",
        help="Disable row-normalization in confusion matrix",
    )
    args = ap.parse_args()

    quicklook_generated_dataset(
        graph=args.graph,
        split=args.split,
        base_dir=args.base_dir,
        sample=args.sample,
        show=args.save_prefix is None,
        save_prefix=args.save_prefix,
        pred_col=args.pred_col,
        normalize_confusion=not args.no_normalize_confusion,
    )