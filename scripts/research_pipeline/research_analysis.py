"""Shared helpers for dissertation-oriented inverse-problem analyses."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Iterable

os.environ.setdefault("MPLCONFIGDIR", "/tmp/p4p-matplotlib-cache")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from scipy.optimize import nnls
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import ElasticNet, Lasso
import warnings

ROOT = Path(__file__).resolve().parents[2]
INVERSE_MODEL = ROOT / "inverse-model"
FORWARD_MODEL = ROOT / "forward-model-refined"
for _path in (ROOT, INVERSE_MODEL, FORWARD_MODEL):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from project_paths import add_project_paths  # noqa: E402

add_project_paths(include_root=True)

from .diagnostics import entropy_effective_rank  # noqa: E402


def fail_missing(path: str | Path, label: str) -> Path:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"{label} not found: {path}")
    return path


def ensure_output_dir(path: str | Path) -> Path:
    out = Path(path)
    out.mkdir(parents=True, exist_ok=True)
    return out


def read_json_optional(path: str | Path | None) -> dict:
    if not path:
        return {}
    path = fail_missing(path, "JSON input")
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(to_jsonable(payload), indent=2), encoding="utf-8")


def to_jsonable(value):
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value


def numeric_suffix_columns(columns: Iterable[str], prefix: str) -> list[str]:
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    found = []
    for col in columns:
        match = pattern.match(str(col))
        if match:
            found.append((int(match.group(1)), str(col)))
    return [col for _, col in sorted(found)]


def load_scenario_arrays(csv_path: str | Path, A: np.ndarray, metadata: dict | None = None) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, list[int], list[int], list[str]]:
    """Load x_true and measurement residuals from a scenario CSV."""
    path = fail_missing(csv_path, "Scenario CSV")
    metadata = metadata or {}
    df = pd.read_csv(path)
    leak_cols = numeric_suffix_columns(df.columns, "leak_")
    if not leak_cols:
        raise ValueError(f"No leak_* columns found in {path}")
    node_ids = [int(col.split("_", 1)[1]) for col in leak_cols]
    x_true = np.asarray(df.loc[:, leak_cols], dtype=float)

    noisy_cols = numeric_suffix_columns(df.columns, "head_noisy_")
    clean_cols = numeric_suffix_columns(df.columns, "head_")
    candidate_cols = noisy_cols or clean_cols
    if not candidate_cols:
        raise ValueError(f"No head_noisy_* or head_* columns found in {path}")

    sensor_nodes = [int(v) for v in metadata.get("sensor_nodes", [])]
    prefix = "head_noisy_" if noisy_cols else "head_"
    if sensor_nodes:
        selected = [f"{prefix}{node}" for node in sensor_nodes if f"{prefix}{node}" in df.columns]
        if len(selected) == A.shape[0]:
            measurement_cols = selected
        else:
            measurement_cols = candidate_cols[: A.shape[0]]
            sensor_nodes = [int(col.rsplit("_", 1)[1]) for col in measurement_cols]
    elif len(candidate_cols) == A.shape[0]:
        measurement_cols = candidate_cols
        sensor_nodes = [int(col.rsplit("_", 1)[1]) for col in measurement_cols]
    else:
        measurement_cols = candidate_cols[: A.shape[0]]
        sensor_nodes = [int(col.rsplit("_", 1)[1]) for col in measurement_cols]

    if len(measurement_cols) != A.shape[0]:
        raise ValueError(
            f"Measurement column count ({len(measurement_cols)}) does not match A rows ({A.shape[0]}). "
            "Provide metadata with matching sensor_nodes."
        )
    y = np.asarray(df.loc[:, measurement_cols], dtype=float)
    return df, x_true, y, node_ids, sensor_nodes, measurement_cols


def singular_diagnostics(A: np.ndarray, tol: float = 1e-10) -> dict:
    m, n = A.shape
    s = np.linalg.svd(A, compute_uv=False)
    if s.size == 0:
        rank = 0
        cond = float("inf")
        eff_rank = 0.0
        energy = np.array([])
    else:
        rank = int(np.sum(s > tol * s[0]))
        cond = float(s[0] / s[-1]) if s[-1] > 1e-15 else float("inf")
        eff_rank = entropy_effective_rank(s)
        energy = np.cumsum(s**2) / (np.sum(s**2) + 1e-30)
    return {
        "shape": list(A.shape),
        "num_sensors": int(m),
        "num_candidate_nodes": int(n),
        "rank": rank,
        "null_space_dimension": int(max(n - rank, 0)),
        "effective_rank": eff_rank,
        "singular_values": s,
        "condition_number": cond,
        "cumulative_energy": energy,
        "problem_type": "underdetermined" if m < n else "overdetermined" if m > n else "square",
    }


def column_metrics(A: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    norms = np.linalg.norm(A, axis=0)
    denom = np.where(norms > 1e-15, norms, 1.0)
    A_norm = A / denom
    corr = np.clip(A_norm.T @ A_norm, -1.0, 1.0)
    zero = norms <= 1e-15
    if np.any(zero):
        corr[zero, :] = 0.0
        corr[:, zero] = 0.0
        np.fill_diagonal(corr, 1.0)
    return norms, corr


def top_correlated_pairs(corr: np.ndarray, node_ids: list[int], n: int = 25) -> list[dict]:
    rows = []
    for i in range(corr.shape[0]):
        for j in range(i + 1, corr.shape[1]):
            rows.append(
                {
                    "node_i": int(node_ids[i]),
                    "node_j": int(node_ids[j]),
                    "correlation": float(corr[i, j]),
                    "abs_correlation": float(abs(corr[i, j])),
                }
            )
    return sorted(rows, key=lambda r: r["abs_correlation"], reverse=True)[:n]


def solve_ridge(A: np.ndarray, y: np.ndarray, alpha: float, non_negative: bool = True) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    lhs = A.T @ A + float(alpha) * np.eye(A.shape[1])
    transform = np.linalg.pinv(lhs) @ A.T
    x = y2 @ transform.T
    if non_negative:
        x = np.clip(x, 0.0, None)
    return x[0] if single else x


def solve_lasso(A: np.ndarray, y: np.ndarray, alpha: float, non_negative: bool = True, max_iter: int = 50000) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    scales = np.linalg.norm(A, axis=0)
    scales = np.where(scales > 1e-15, scales, 1.0)
    A_scaled = A / scales
    out = np.zeros((y2.shape[0], A.shape[1]), dtype=float)
    for i, row in enumerate(y2):
        model = Lasso(alpha=float(alpha), fit_intercept=False, max_iter=max_iter, positive=bool(non_negative))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=ConvergenceWarning)
            model.fit(A_scaled, row)
        out[i] = model.coef_ / scales
    return out[0] if single else out


def solve_elastic_net(
    A: np.ndarray,
    y: np.ndarray,
    alpha: float,
    l1_ratio: float = 0.5,
    non_negative: bool = True,
    max_iter: int = 50000,
) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    scales = np.linalg.norm(A, axis=0)
    scales = np.where(scales > 1e-15, scales, 1.0)
    A_scaled = A / scales
    out = np.zeros((y2.shape[0], A.shape[1]), dtype=float)
    for i, row in enumerate(y2):
        model = ElasticNet(
            alpha=float(alpha),
            l1_ratio=float(l1_ratio),
            fit_intercept=False,
            max_iter=max_iter,
            positive=bool(non_negative),
        )
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", category=ConvergenceWarning)
            model.fit(A_scaled, row)
        out[i] = model.coef_ / scales
    return out[0] if single else out


def solve_lstsq_batch(A: np.ndarray, y: np.ndarray) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    x = np.vstack([np.linalg.lstsq(A, row, rcond=None)[0] for row in y2])
    return x[0] if single else x


def solve_pinv(A: np.ndarray, y: np.ndarray) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    x = y2 @ np.linalg.pinv(A).T
    return x[0] if single else x


def solve_nnls_batch(A: np.ndarray, y: np.ndarray) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    x = np.vstack([nnls(A, row)[0] for row in y2])
    return x[0] if single else x


def solve_truncated_svd(A: np.ndarray, y: np.ndarray, rank: int) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    u, s, vt = np.linalg.svd(A, full_matrices=False)
    r = max(1, min(int(rank), len(s)))
    inv = vt[:r].T @ np.diag(1.0 / np.maximum(s[:r], 1e-30)) @ u[:, :r].T
    x = y2 @ inv.T
    return x[0] if single else x


def prediction_metrics(x_true: np.ndarray, x_pred: np.ndarray, A: np.ndarray, y_true: np.ndarray, top_ks: Iterable[int] = (1, 3, 5), threshold: float = 1e-8) -> dict:
    if x_true.ndim == 1:
        x_true = x_true.reshape(1, -1)
    if x_pred.ndim == 1:
        x_pred = x_pred.reshape(1, -1)
    y_pred = x_pred @ A.T
    rows = {}
    for k in top_ks:
        rows[f"top_{int(k)}_accuracy"] = topk_accuracy(x_true, x_pred, int(k))
    rows["localisation_error"] = localisation_error(x_true, x_pred)
    rows["l2_error"] = float(np.sqrt(np.mean((x_true - x_pred) ** 2)))
    rows["nrmse"] = float(np.sqrt(np.mean((y_true - y_pred) ** 2)) / (np.mean(np.abs(y_true)) + 1e-30))
    rows["sparsity_pred"] = float(np.mean(np.sum(np.abs(x_pred) > threshold, axis=1) / x_pred.shape[1]))
    rows["mean_nonzero_pred"] = float(np.mean(np.sum(np.abs(x_pred) > threshold, axis=1)))
    rows["residual_norm"] = float(np.mean(np.linalg.norm(y_true - y_pred, axis=1)))
    return rows


def topk_accuracy(x_true: np.ndarray, x_pred: np.ndarray, k: int, threshold: float = 1e-8) -> float:
    hits = []
    for truth, pred in zip(x_true, x_pred):
        true_nodes = set(np.where(truth > threshold)[0].tolist())
        if not true_nodes:
            continue
        top = set(np.argsort(-np.abs(pred))[: max(1, int(k))].tolist())
        hits.append(1.0 if true_nodes.issubset(top) else 0.0)
    return float(np.mean(hits)) if hits else 0.0


def localisation_error(x_true: np.ndarray, x_pred: np.ndarray, threshold: float = 1e-8) -> float:
    errors = []
    for truth, pred in zip(x_true, x_pred):
        true_nodes = np.where(truth > threshold)[0]
        k = max(1, len(true_nodes))
        pred_nodes = np.argsort(-np.abs(pred))[:k]
        if len(true_nodes) == 0:
            continue
        errors.append(float(np.mean([np.min(np.abs(pred_nodes - node)) for node in true_nodes])))
    return float(np.mean(errors)) if errors else 0.0


def prediction_rows(model_name: str, x_true: np.ndarray, x_pred: np.ndarray, top_ks: Iterable[int] = (1, 3, 5)) -> list[dict]:
    rows = []
    max_k = max(int(k) for k in top_ks)
    for i, (truth, pred) in enumerate(zip(x_true, x_pred)):
        true_nodes = np.where(truth > 1e-8)[0].astype(int).tolist()
        ranked = np.argsort(-np.abs(pred))[:max_k].astype(int).tolist()
        row = {
            "sample": int(i),
            "model": model_name,
            "true_nodes": ";".join(map(str, true_nodes)),
            "pred_top1": int(ranked[0]) if ranked else -1,
            "pred_top_nodes": ";".join(map(str, ranked)),
            "pred_top_scores": ";".join(f"{float(pred[j]):.12g}" for j in ranked),
        }
        for k in top_ks:
            row[f"top_{int(k)}_success"] = int(set(true_nodes).issubset(set(ranked[: int(k)]))) if true_nodes else 0
        for j, val in enumerate(pred):
            row[f"pred_{j}"] = float(val)
        rows.append(row)
    return rows


def parse_int_list(text: str, allow_all: bool = False) -> list[int | str]:
    out: list[int | str] = []
    for item in str(text).split(","):
        item = item.strip()
        if not item:
            continue
        if allow_all and item.lower() == "all":
            out.append("all")
        else:
            out.append(int(item))
    return out


def parse_float_list(text: str) -> list[float]:
    return [float(item.strip()) for item in str(text).split(",") if item.strip()]


def load_network_graph(network_path: str | Path) -> tuple[dict, nx.Graph, dict[int, tuple[float, float]], list[int]]:
    raw = read_json_optional(network_path)
    nodes_raw = raw.get("nodes", [])
    node_ids = [int(n.get("id", n)) if isinstance(n, dict) else int(n) for n in nodes_raw]
    positions: dict[int, tuple[float, float]] = {}
    for idx, rec in enumerate(nodes_raw):
        node = node_ids[idx]
        if isinstance(rec, dict):
            positions[node] = (float(rec.get("x", rec.get("lon", idx))), float(rec.get("y", rec.get("lat", 0.0))))
        else:
            positions[node] = (float(idx), 0.0)
    graph = nx.Graph()
    graph.add_nodes_from(node_ids)
    for edge in raw.get("edges", []):
        if isinstance(edge, dict):
            src, tgt = int(edge["source"]), int(edge["target"])
            weight = float(edge.get("length", 1.0))
        else:
            src, tgt = int(edge[0]), int(edge[1])
            weight = 1.0
        graph.add_edge(src, tgt, weight=max(weight, 1e-9))
    return raw, graph, positions, node_ids


def sensor_nodes_from_metadata_or_network(metadata: dict, network_raw: dict) -> list[int]:
    if metadata.get("sensor_nodes"):
        return [int(v) for v in metadata["sensor_nodes"]]
    sensors = []
    for rec in network_raw.get("nodes", []):
        if isinstance(rec, dict) and str(rec.get("type", "")).lower() == "sensor":
            sensors.append(int(rec["id"]))
    return sensors


def save_basic_line_plot(path: Path, x, y, title: str, xlabel: str, ylabel: str, xscale: str | None = None, yscale: str | None = None, label: str | None = None) -> None:
    plt.figure(figsize=(7.2, 4.6))
    plt.plot(x, y, marker="o", linewidth=1.6, label=label)
    if xscale:
        plt.xscale(xscale)
    if yscale:
        plt.yscale(yscale)
    if label:
        plt.legend()
    plt.title(title)
    plt.xlabel(xlabel)
    plt.ylabel(ylabel)
    plt.grid(alpha=0.3, which="both")
    plt.tight_layout()
    plt.savefig(path, dpi=220)
    plt.close()
