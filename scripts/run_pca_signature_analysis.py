"""Visualise when different leak locations produce indistinguishable sensor signatures."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.axes import Axes
from research_pipeline.pca_signature_analysis import (
    build_equal_rate_configurations,
    configuration_label,
    pairwise_ambiguity_table,
    pca_projection,
    unit_norm_rows,
)

DEFAULT_SCENARIO = "data/current/titahi_bay_gloaming_hill_n45_sensors12/scenario_2leaks"
DEFAULT_CANDIDATES = "data/current/titahi_bay_gloaming_hill_n45_sensors12/leak_candidates.csv"
DEFAULT_OUTPUT = "results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis/pca_signature_overlap"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario-dir", default=DEFAULT_SCENARIO)
    parser.add_argument("--candidates", default=DEFAULT_CANDIDATES)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT)
    parser.add_argument("--reference-rate-lps", type=float, default=0.02)
    parser.add_argument("--noise-sigma-m", type=float, default=0.001)
    parser.add_argument("--seed", type=int, default=20260708)
    return parser.parse_args()


def scatter_signatures(
    axis: Axes,
    scores: np.ndarray,
    explained: np.ndarray,
    node_ids: list[int],
    candidate_nodes: set[int],
    title: str,
) -> None:
    candidates = np.array([node in candidate_nodes for node in node_ids])
    axis.scatter(scores[~candidates, 0], scores[~candidates, 1], s=28, color="#94a3b8", alpha=0.7, label="Other node")
    axis.scatter(
        scores[candidates, 0],
        scores[candidates, 1],
        s=64,
        color="#dc2626",
        edgecolor="white",
        linewidth=0.8,
        label="Asset-informed candidate",
        zorder=3,
    )
    for row, node in enumerate(node_ids):
        if node in candidate_nodes:
            axis.annotate(f"N{node}", scores[row], xytext=(4, 4), textcoords="offset points", fontsize=8)
    axis.set_title(title)
    axis.set_xlabel(f"PC1 ({100 * explained[0]:.1f}% variance)")
    axis.set_ylabel(f"PC2 ({100 * explained[1]:.1f}% variance)")
    axis.grid(alpha=0.2)


def plot_node_signatures(A: np.ndarray, candidates: list[int], out: Path) -> dict[str, list[float]]:
    node_ids = [node for node in range(A.shape[1]) if np.linalg.norm(A[:, node]) > 1e-15]
    raw = A[:, node_ids].T
    shapes, _ = unit_norm_rows(raw)
    raw_scores, raw_explained, _ = pca_projection(raw)
    shape_scores, shape_explained, _ = pca_projection(shapes)

    figure, axes = plt.subplots(1, 2, figsize=(13.2, 5.6))
    scatter_signatures(axes[0], raw_scores, raw_explained, node_ids, set(candidates), "Raw leak signatures")
    scatter_signatures(
        axes[1], shape_scores, shape_explained, node_ids, set(candidates), "Unit-normalised signature shapes"
    )
    axes[0].legend(loc="best", frameon=True)
    figure.suptitle("PCA of predicted pressure responses by leak location", fontsize=14)
    figure.tight_layout()
    figure.savefig(out / "node_signature_pca.png", dpi=240)
    plt.close(figure)
    return {"raw": raw_explained.tolist(), "shape_normalised": shape_explained.tolist()}


def plot_configuration_shapes(
    signatures: np.ndarray,
    configurations: list[tuple[int, ...]],
    ambiguity: pd.DataFrame,
    out: Path,
) -> tuple[np.ndarray, np.ndarray]:
    shapes, _ = unit_norm_rows(signatures)
    scores, explained, axes = pca_projection(shapes)
    counts = np.asarray([len(configuration) for configuration in configurations])
    figure, plot_axes = plt.subplots(1, 2, figsize=(13.2, 5.8))
    for axis in plot_axes:
        axis.scatter(scores[counts == 1, 0], scores[counts == 1, 1], s=65, color="#2563eb", label="Single leak")
        axis.scatter(scores[counts == 2, 0], scores[counts == 2, 1], s=42, color="#f59e0b", alpha=0.75, label="Two leaks")
        axis.set_xlabel(f"PC1 ({100 * explained[0]:.1f}% variance)")
        axis.set_ylabel(f"PC2 ({100 * explained[1]:.1f}% variance)")
        axis.grid(alpha=0.2)

    plot_axes[0].set_title("All candidate configurations")
    plot_axes[0].legend()
    centre = np.median(scores, axis=0)
    radius = np.linalg.norm(scores - centre, axis=1)
    core = scores[radius <= np.quantile(radius, 0.82)]
    margins = np.maximum(np.ptp(core, axis=0) * 0.12, 1e-4)
    plot_axes[1].set_xlim(float(np.min(core[:, 0]) - margins[0]), float(np.max(core[:, 0]) + margins[0]))
    plot_axes[1].set_ylim(float(np.min(core[:, 1]) - margins[1]), float(np.max(core[:, 1]) + margins[1]))
    plot_axes[1].set_title("Zoom: dense region of overlapping signatures")

    closest_disjoint = ambiguity.loc[~ambiguity["shared_node"]].head(4)
    highlighted: set[int] = set()
    pair_lines = []
    for row in closest_disjoint.itertuples(index=False):
        highlighted.update((int(row.index_a), int(row.index_b)))
        pair_lines.append(
            f"{row.configuration_a} vs {row.configuration_b}: {float(row.response_separation_sigma):.2f} sigma"
        )
    highlighted_array = np.asarray(sorted(highlighted), dtype=int)
    plot_axes[1].scatter(
        scores[highlighted_array, 0],
        scores[highlighted_array, 1],
        s=90,
        facecolors="none",
        edgecolors="#111827",
        linewidths=1.2,
        zorder=4,
    )
    plot_axes[1].text(
        0.02,
        0.98,
        "Closest disjoint pairs\n" + "\n".join(pair_lines),
        transform=plot_axes[1].transAxes,
        va="top",
        fontsize=8.5,
        bbox={"facecolor": "white", "alpha": 0.9, "edgecolor": "#cbd5e1"},
    )
    figure.suptitle("PCA of candidate leak-configuration signature shapes", fontsize=14)
    figure.tight_layout()
    figure.savefig(out / "candidate_configuration_pca.png", dpi=240)
    plt.close(figure)
    return axes, explained


def plot_closest_noise_cloud(
    signatures: np.ndarray,
    configurations: list[tuple[int, ...]],
    ambiguity: pd.DataFrame,
    noise_sigma: float,
    seed: int,
    out: Path,
) -> dict[str, object]:
    disjoint = ambiguity.loc[~ambiguity["shared_node"]]
    closest = disjoint.iloc[0] if not disjoint.empty else ambiguity.iloc[0]
    left = int(closest["index_a"])
    right = int(closest["index_b"])
    centred = signatures - np.mean(signatures, axis=0, keepdims=True)
    _, _, axes = np.linalg.svd(centred, full_matrices=False)
    projection = axes[:2]
    rng = np.random.default_rng(seed)
    cloud_left = signatures[left] + rng.normal(0.0, noise_sigma, size=(600, signatures.shape[1]))
    cloud_right = signatures[right] + rng.normal(0.0, noise_sigma, size=(600, signatures.shape[1]))
    mean = np.mean(signatures, axis=0, keepdims=True)
    projected_left = (cloud_left - mean) @ projection.T
    projected_right = (cloud_right - mean) @ projection.T

    figure, axis = plt.subplots(figsize=(8.2, 6.2))
    left_label = configuration_label(configurations[left])
    right_label = configuration_label(configurations[right])
    axis.scatter(projected_left[:, 0], projected_left[:, 1], s=12, alpha=0.22, color="#2563eb", label=left_label)
    axis.scatter(projected_right[:, 0], projected_right[:, 1], s=12, alpha=0.22, color="#dc2626", label=right_label)
    axis.set_title(f"Noise clouds for two confusable, disjoint leak sets (sigma={noise_sigma:g} m)")
    axis.set_xlabel("Configuration PC1")
    axis.set_ylabel("Configuration PC2")
    axis.grid(alpha=0.2)
    axis.legend(markerscale=2.5)
    figure.tight_layout()
    figure.savefig(out / "closest_configuration_noise_cloud.png", dpi=240)
    plt.close(figure)
    return {
        "configuration_a": left_label,
        "configuration_b": right_label,
        "full_space_separation_sigma": float(closest["response_separation_sigma"]),
        "shape_cosine_similarity": float(closest["cosine_similarity"]),
    }


def main() -> None:
    args = parse_args()
    scenario = Path(args.scenario_dir)
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    A = np.asarray(np.load(scenario / "sensitivity_A.npy"), dtype=float)
    candidate_frame = pd.read_csv(args.candidates)
    candidates = sorted(set(candidate_frame["node_index"].astype(int).tolist()))
    reference_rate = float(args.reference_rate_lps) / 1000.0

    explained = plot_node_signatures(A, candidates, out)
    signatures, configurations = build_equal_rate_configurations(A, candidates, reference_rate)
    ambiguity = pairwise_ambiguity_table(signatures, configurations, args.noise_sigma_m)
    ambiguity.to_csv(out / "candidate_configuration_ambiguity.csv", index=False)
    _, configuration_explained = plot_configuration_shapes(signatures, configurations, ambiguity, out)
    closest = plot_closest_noise_cloud(
        signatures, configurations, ambiguity, args.noise_sigma_m, args.seed, out
    )
    disjoint = ambiguity.loc[~ambiguity["shared_node"]]

    summary = {
        "sensitivity_shape": list(A.shape),
        "candidate_nodes": candidates,
        "candidate_configuration_count": len(configurations),
        "reference_rate_lps_per_leak": args.reference_rate_lps,
        "assumed_independent_sensor_noise_sigma_m": args.noise_sigma_m,
        "node_pca_explained_variance": explained,
        "configuration_shape_pca_explained_variance": configuration_explained.tolist(),
        "closest_disjoint_configuration_pair": closest,
        "disjoint_configuration_pair_counts": {
            "total": int(len(disjoint)),
            "below_1_sigma": int(np.sum(disjoint["response_separation_sigma"] < 1.0)),
            "below_2_sigma": int(np.sum(disjoint["response_separation_sigma"] < 2.0)),
            "below_3_sigma": int(np.sum(disjoint["response_separation_sigma"] < 3.0)),
        },
        "interpretation_note": (
            "PCA is a visual projection. Full-space response distances and cosine similarities in the CSV "
            "should be used when making distinguishability claims. Equal leak rates are assumed here."
        ),
    }
    (out / "pca_signature_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"Saved PCA signature analysis to {out}")


if __name__ == "__main__":
    main()
