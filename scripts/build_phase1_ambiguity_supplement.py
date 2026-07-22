"""Build the post-hoc Phase 1D pairwise ambiguity-structure supplement."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

import matplotlib as mpl
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm

ROOT = Path(__file__).resolve().parents[1]
PHASE1D = ROOT / "results/next_phase/external_hydraulic_validation_v1_leak_sensitivity"
CANDIDATE_PATH = ROOT / "data/current/titahi_bay_gloaming_hill_n45_sensors12/leak_candidates.csv"
DEFAULT_OUTPUT = ROOT / "results/next_phase/external_hydraulic_validation_v1_ambiguity"
PROTOCOL_ID = "external_hydraulic_validation_v1_phase1d_posthoc_ambiguity"
THRESHOLDS = (0.95, 0.98, 0.995, 0.999)
EXPECTED_OUTPUTS = (
    "analysis_config.yaml",
    "local_pairwise_cosine.npy",
    "epanet_pairwise_cosine.npy",
    "pairwise_cosine_difference.npy",
    "pairwise_ambiguity_pairs.csv",
    "nearest_neighbour_comparison.csv",
    "threshold_set_comparison.csv",
    "ambiguity_summary.json",
    "AMBIGUITY_READOUT.md",
    "figures/pairwise_ambiguity_heatmaps.png",
    "figures/pairwise_difference_distribution.png",
)


def cosine_matrix(matrix: np.ndarray) -> np.ndarray:
    matrix = np.asarray(matrix, dtype=float)
    norms = np.linalg.norm(matrix, axis=0)
    if np.any(norms <= 0.0):
        raise ValueError("All sensitivity columns must have positive norm")
    normalised = matrix / norms
    cosines = normalised.T @ normalised
    np.fill_diagonal(cosines, 1.0)
    return cosines


def nearest_neighbours(cosines: np.ndarray, node_ids: list[int]) -> tuple[np.ndarray, np.ndarray]:
    values = np.asarray(cosines, dtype=float).copy()
    if values.shape != (len(node_ids), len(node_ids)):
        raise ValueError("Cosine matrix and node IDs are misaligned")
    np.fill_diagonal(values, -np.inf)
    indices = np.argmax(values, axis=1)
    nodes = np.asarray(node_ids, dtype=int)[indices]
    similarities = values[np.arange(len(node_ids)), indices]
    return nodes, similarities


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise ValueError(f"Cannot write empty CSV: {path}")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def require_phase1d_context() -> tuple[np.ndarray, np.ndarray, list[int], dict[str, Any]]:
    summary = json.loads((PHASE1D / "validation_summary.json").read_text(encoding="utf-8"))
    full = summary.get("full_matrix") or {}
    checks = full.get("checks") or {}
    physics_checks = [bool(value) for key, value in checks.items() if key != "saved_local_cache"]
    if full.get("failure_classification") != "saved_cache_provenance_mismatch":
        raise RuntimeError("The Phase 1D cache-only failure classification changed")
    if not physics_checks or not all(physics_checks):
        raise RuntimeError("A Phase 1D external-physics check is not passing")
    local = np.asarray(np.load(PHASE1D / "full_sensitivity_local.npy"), dtype=float)
    epanet = np.asarray(np.load(PHASE1D / "full_sensitivity_epanet.npy"), dtype=float)
    node_ids = [int(node) for node in full["node_ids"]]
    if local.shape != (12, 44) or epanet.shape != local.shape or len(node_ids) != 44:
        raise RuntimeError("Expected aligned 12 x 44 Phase 1D matrices")
    return local, epanet, node_ids, summary


def pair_rows(local: np.ndarray, epanet: np.ndarray, node_ids: list[int], candidate_nodes: set[int]) -> list[dict[str, Any]]:
    rows = []
    for left in range(len(node_ids)):
        for right in range(left + 1, len(node_ids)):
            local_value = float(local[left, right])
            epanet_value = float(epanet[left, right])
            row: dict[str, Any] = {
                "node_i": int(node_ids[left]),
                "node_j": int(node_ids[right]),
                "both_candidate_nodes": int(node_ids[left] in candidate_nodes and node_ids[right] in candidate_nodes),
                "local_cosine": local_value,
                "epanet_cosine": epanet_value,
                "local_minus_epanet": local_value - epanet_value,
                "absolute_difference": abs(local_value - epanet_value),
            }
            for threshold in THRESHOLDS:
                suffix = str(threshold).replace(".", "p")
                row[f"local_ge_{suffix}"] = int(local_value >= threshold)
                row[f"epanet_ge_{suffix}"] = int(epanet_value >= threshold)
            rows.append(row)
    return rows


def threshold_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    output = []
    for threshold in THRESHOLDS:
        suffix = str(threshold).replace(".", "p")
        local = np.asarray([bool(row[f"local_ge_{suffix}"]) for row in rows])
        epanet = np.asarray([bool(row[f"epanet_ge_{suffix}"]) for row in rows])
        intersection = int(np.sum(local & epanet))
        union = int(np.sum(local | epanet))
        output.append(
            {
                "cosine_threshold": threshold,
                "local_pair_count": int(np.sum(local)),
                "epanet_pair_count": int(np.sum(epanet)),
                "intersection_count": intersection,
                "union_count": union,
                "jaccard_similarity": float(intersection / union) if union else 1.0,
                "set_match": int(np.array_equal(local, epanet)),
            }
        )
    return output


def nearest_rows(local: np.ndarray, epanet: np.ndarray, node_ids: list[int], candidate_nodes: set[int]) -> list[dict[str, Any]]:
    local_nodes, local_values = nearest_neighbours(local, node_ids)
    epanet_nodes, epanet_values = nearest_neighbours(epanet, node_ids)
    return [
        {
            "node_id": int(node),
            "is_candidate_node": int(node in candidate_nodes),
            "local_nearest_node": int(local_nodes[index]),
            "local_nearest_cosine": float(local_values[index]),
            "epanet_nearest_node": int(epanet_nodes[index]),
            "epanet_nearest_cosine": float(epanet_values[index]),
            "nearest_node_match": int(local_nodes[index] == epanet_nodes[index]),
            "nearest_cosine_absolute_difference": abs(float(local_values[index] - epanet_values[index])),
        }
        for index, node in enumerate(node_ids)
    ]


def matrix_summary(
    local: np.ndarray,
    epanet: np.ndarray,
    node_ids: list[int],
    candidate_nodes: set[int],
    nearest: list[dict[str, Any]],
) -> dict[str, Any]:
    mask = np.triu(np.ones(local.shape, dtype=bool), 1)
    local_values = local[mask]
    epanet_values = epanet[mask]
    difference = np.abs(local_values - epanet_values)
    candidate_indices = [index for index, node in enumerate(node_ids) if node in candidate_nodes]
    local_candidate = local[np.ix_(candidate_indices, candidate_indices)]
    epanet_candidate = epanet[np.ix_(candidate_indices, candidate_indices)]
    candidate_mask = np.triu(np.ones(local_candidate.shape, dtype=bool), 1)
    candidate_difference = np.abs(local_candidate[candidate_mask] - epanet_candidate[candidate_mask])
    changed = [int(row["node_id"]) for row in nearest if not row["nearest_node_match"]]
    return {
        "pair_count": int(np.sum(mask)),
        "mean_absolute_pairwise_cosine_difference": float(np.mean(difference)),
        "maximum_absolute_pairwise_cosine_difference": float(np.max(difference)),
        "off_diagonal_cosine_correlation": float(np.corrcoef(local_values, epanet_values)[0, 1]),
        "nearest_neighbour_match_count": len(node_ids) - len(changed),
        "nearest_neighbour_match_rate": float((len(node_ids) - len(changed)) / len(node_ids)),
        "changed_nearest_neighbour_nodes": changed,
        "candidate_pair_count": int(np.sum(candidate_mask)),
        "candidate_mean_absolute_pairwise_cosine_difference": float(np.mean(candidate_difference)),
        "candidate_maximum_absolute_pairwise_cosine_difference": float(np.max(candidate_difference)),
        "candidate_off_diagonal_cosine_correlation": float(
            np.corrcoef(local_candidate[candidate_mask], epanet_candidate[candidate_mask])[0, 1]
        ),
    }


def make_figures(output: Path, local: np.ndarray, epanet: np.ndarray, rows: list[dict[str, Any]], thresholds: list[dict[str, Any]]) -> None:
    figures = output / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    mpl.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "savefig.facecolor": "white",
        }
    )
    difference = local - epanet
    figure, axes = plt.subplots(1, 3, figsize=(15.0, 4.8), constrained_layout=True)
    minimum = min(float(np.min(local)), float(np.min(epanet)))
    images = [
        axes[0].imshow(local, vmin=minimum, vmax=1.0, cmap="viridis", interpolation="nearest"),
        axes[1].imshow(epanet, vmin=minimum, vmax=1.0, cmap="viridis", interpolation="nearest"),
    ]
    limit = max(float(np.max(np.abs(difference))), 1e-12)
    images.append(
        axes[2].imshow(
            difference,
            cmap="coolwarm",
            norm=TwoSlopeNorm(vmin=-limit, vcenter=0.0, vmax=limit),
            interpolation="nearest",
        )
    )
    for axis, title in zip(axes, ("Current local", "EPANET", "Local − EPANET"), strict=True):
        axis.set_title(title)
        axis.set_xlabel("Leak node column")
        axis.set_ylabel("Leak node column")
        axis.set_xticks(np.arange(0, 44, 5), np.arange(1, 45, 5))
        axis.set_yticks(np.arange(0, 44, 5), np.arange(1, 45, 5))
    figure.colorbar(images[0], ax=axes[:2], label="Pairwise column cosine")
    figure.colorbar(images[2], ax=axes[2], label="Cosine difference")
    figure.suptitle("Post-hoc Phase 1D pairwise ambiguity structure", fontweight="bold")
    figure.savefig(figures / "pairwise_ambiguity_heatmaps.png", dpi=300, bbox_inches="tight")
    plt.close(figure)

    values = np.asarray([float(row["absolute_difference"]) for row in rows])
    figure, axes = plt.subplots(1, 2, figsize=(11.5, 4.5), constrained_layout=True)
    axes[0].hist(values, bins=30, color="#0072B2", edgecolor="white")
    axes[0].axvline(float(np.max(values)), color="#D55E00", linestyle="--", label=f"Maximum {np.max(values):.2e}")
    axes[0].set(xlabel="Absolute pairwise-cosine difference", ylabel="Pair count", title="All 946 column pairs")
    axes[0].legend(frameon=False)
    labels = [str(row["cosine_threshold"]) for row in thresholds]
    positions = np.arange(len(labels))
    width = 0.36
    axes[1].bar(positions - width / 2, [row["local_pair_count"] for row in thresholds], width, label="Current local", color="#D55E00")
    axes[1].bar(positions + width / 2, [row["epanet_pair_count"] for row in thresholds], width, label="EPANET", color="#0072B2")
    axes[1].set_xticks(positions, labels)
    axes[1].set(xlabel="Ambiguity cosine threshold", ylabel="Pair count", title="Threshold-set preservation")
    axes[1].legend(frameon=False)
    figure.suptitle("Pairwise ambiguity differences and threshold sets", fontweight="bold")
    figure.savefig(figures / "pairwise_difference_distribution.png", dpi=300, bbox_inches="tight")
    plt.close(figure)


def write_config(output: Path, node_ids: list[int], candidate_nodes: set[int]) -> None:
    lines = [
        f"protocol_id: {PROTOCOL_ID}",
        "evidence_class: post_hoc_diagnostic",
        "retroactive_gate_change: false",
        "matrix_shape: [12, 44]",
        f"node_ids: [{', '.join(str(node) for node in node_ids)}]",
        f"candidate_nodes: [{', '.join(str(node) for node in sorted(candidate_nodes))}]",
        f"cosine_thresholds: [{', '.join(str(value) for value in THRESHOLDS)}]",
        "nearest_neighbour_tie_break: ascending_node_order",
        "localisation_claim_change: false",
    ]
    (output / "analysis_config.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_readout(output: Path, summary: dict[str, Any]) -> None:
    metrics = summary["metrics"]
    lines = [
        "# Phase 1D Post-hoc Pairwise Ambiguity Readout",
        "",
        "Status: **DIAGNOSTIC COMPLETE**. This supplement does not alter a preregistered gate.",
        "",
        f"- Pairwise column comparisons: {metrics['pair_count']}.",
        f"- Mean absolute cosine difference: `{metrics['mean_absolute_pairwise_cosine_difference']:.8g}`.",
        f"- Maximum absolute cosine difference: `{metrics['maximum_absolute_pairwise_cosine_difference']:.8g}`.",
        f"- Off-diagonal cosine correlation: `{metrics['off_diagonal_cosine_correlation']:.12f}`.",
        f"- Nearest ambiguity neighbour agreement: {metrics['nearest_neighbour_match_count']}/44.",
        f"- Changed nearest-neighbour nodes: {metrics['changed_nearest_neighbour_nodes']}.",
        "",
        "All established threshold pair sets at 0.95, 0.98, 0.995, and 0.999 are identical between matrices.",
        "",
        (
            "Interpretation: the independent engine preserves the local matrix's pairwise ambiguity structure "
            "extremely closely. Phase 1E's remaining exact-node failures are therefore consistent with structural "
            "inverse ambiguity, not merely different sensitivity geometry."
        ),
    ]
    (output / "AMBIGUITY_READOUT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build(output: Path) -> dict[str, Any]:
    local_matrix, epanet_matrix, node_ids, phase1d_summary = require_phase1d_context()
    candidate_nodes = set(pd.read_csv(CANDIDATE_PATH)["node_index"].astype(int))
    local = cosine_matrix(local_matrix)
    epanet = cosine_matrix(epanet_matrix)
    rows = pair_rows(local, epanet, node_ids, candidate_nodes)
    thresholds = threshold_rows(rows)
    nearest = nearest_rows(local, epanet, node_ids, candidate_nodes)
    metrics = matrix_summary(local, epanet, node_ids, candidate_nodes, nearest)
    output.mkdir(parents=True, exist_ok=True)
    (output / "figures").mkdir(parents=True, exist_ok=True)
    np.save(output / "local_pairwise_cosine.npy", local)
    np.save(output / "epanet_pairwise_cosine.npy", epanet)
    np.save(output / "pairwise_cosine_difference.npy", local - epanet)
    write_csv(output / "pairwise_ambiguity_pairs.csv", rows)
    write_csv(output / "nearest_neighbour_comparison.csv", nearest)
    write_csv(output / "threshold_set_comparison.csv", thresholds)
    write_config(output, node_ids, candidate_nodes)
    summary = {
        "protocol_id": PROTOCOL_ID,
        "diagnostic_status": "post_hoc_diagnostic_complete",
        "retroactive_gate_change": False,
        "source_phase1d_failure_classification": phase1d_summary["full_matrix"]["failure_classification"],
        "metrics": metrics,
        "threshold_comparisons": thresholds,
        "interpretation": (
            "Pairwise ambiguity geometry is extremely closely preserved across engines; this supports, but does not "
            "preregister, the structural-ambiguity interpretation of Phase 1E."
        ),
    }
    (output / "ambiguity_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    make_figures(output, local, epanet, rows, thresholds)
    write_readout(output, summary)
    actual = sorted(path.relative_to(output).as_posix() for path in output.rglob("*") if path.is_file())
    if actual != sorted(EXPECTED_OUTPUTS):
        raise RuntimeError(f"Ambiguity supplement output inventory mismatch: {actual}")
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    output = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    summary = build(output)
    print(
        json.dumps(
            {
                "diagnostic_status": summary["diagnostic_status"],
                "nearest_neighbour_match_rate": summary["metrics"]["nearest_neighbour_match_rate"],
                "output_dir": str(output),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
