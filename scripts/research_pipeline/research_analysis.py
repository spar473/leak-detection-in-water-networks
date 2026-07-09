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
from scipy.optimize import lsq_linear, nnls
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
from metrics import LeakLocalizationMetrics  # noqa: E402
from metrics.ambiguity import ambiguity_metrics_for_sample  # noqa: E402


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


def solve_positive_ridge(A: np.ndarray, y: np.ndarray, alpha: float, tol: float = 1e-10) -> np.ndarray:
    """True non-negative Ridge via bounded least squares on an augmented system."""
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    alpha = float(alpha)
    if alpha < 0:
        raise ValueError("alpha must be non-negative")
    if alpha == 0.0:
        rows = [nnls(A, row)[0] for row in y2]
        x = np.vstack(rows)
        return x[0] if single else x
    A_aug = np.vstack([A, np.sqrt(alpha) * np.eye(A.shape[1])])
    zero_tail = np.zeros(A.shape[1], dtype=float)
    rows = []
    for row in y2:
        y_aug = np.concatenate([row, zero_tail])
        result = lsq_linear(A_aug, y_aug, bounds=(0.0, np.inf), method="trf", tol=tol, lsq_solver="exact")
        if not result.success:
            raise RuntimeError(f"Positive Ridge solve failed: {result.message}")
        rows.append(np.clip(result.x, 0.0, None))
    x = np.vstack(rows)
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


def warn_nnls_fallback_once() -> None:
    if getattr(warn_nnls_fallback_once, "_warned", False):
        return
    warnings.warn(
        "scipy.optimize.nnls reached its iteration cap for at least one row; falling back to bounded least squares for those rows.",
        RuntimeWarning,
        stacklevel=2,
    )
    warn_nnls_fallback_once._warned = True


def solve_nnls_batch(A: np.ndarray, y: np.ndarray, maxiter: int | None = None) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    iteration_cap = int(maxiter) if maxiter is not None else max(1000, 20 * A.shape[1])
    rows = []
    for row in y2:
        try:
            rows.append(nnls(A, row, maxiter=iteration_cap)[0])
        except RuntimeError as exc:
            if "Maximum number of iterations reached" not in str(exc):
                raise
            warn_nnls_fallback_once()
            result = lsq_linear(
                A,
                row,
                bounds=(0.0, np.inf),
                method="trf",
                tol=1e-10,
                lsq_solver="exact",
                max_iter=iteration_cap,
            )
            if not result.success:
                raise RuntimeError(f"NNLS fallback failed: {result.message}") from exc
            rows.append(np.clip(result.x, 0.0, None))
    x = np.vstack(rows)
    return x[0] if single else x


def solve_truncated_svd(A: np.ndarray, y: np.ndarray, rank: int) -> np.ndarray:
    single = y.ndim == 1
    y2 = y.reshape(1, -1) if single else y
    u, s, vt = np.linalg.svd(A, full_matrices=False)
    r = max(1, min(int(rank), len(s)))
    inv = vt[:r].T @ np.diag(1.0 / np.maximum(s[:r], 1e-30)) @ u[:, :r].T
    x = y2 @ inv.T
    return x[0] if single else x


def prediction_metrics(
    x_true: np.ndarray,
    x_pred: np.ndarray,
    A: np.ndarray,
    y_true: np.ndarray,
    top_ks: Iterable[int] = (1, 3, 5),
    threshold: float = 1e-8,
    graph: nx.Graph | None = None,
    coordinates: np.ndarray | None = None,
    geographic_coordinates: np.ndarray | None = None,
    node_ids: list[int] | None = None,
    top_k: int = 5,
) -> dict:
    if x_true.ndim == 1:
        x_true = x_true.reshape(1, -1)
    if x_pred.ndim == 1:
        x_pred = x_pred.reshape(1, -1)
    y_pred = x_pred @ A.T
    rows = LeakLocalizationMetrics.all_metrics(
        x_true,
        x_pred,
        A,
        y_true=y_true,
        graph=graph,
        coordinates=coordinates,
        geographic_coordinates=geographic_coordinates,
        node_ids=node_ids,
        top_k=top_k,
    )
    for k in top_ks:
        rows[f"top_{int(k)}_accuracy"] = LeakLocalizationMetrics.top_k_accuracy(x_true, x_pred, int(k))
    graph_error = float(rows.get("mean_graph_distance", float("nan")))
    rows["localisation_error"] = graph_error if np.isfinite(graph_error) else localisation_error(x_true, x_pred)
    rows["l2_error"] = float(np.sqrt(np.mean((x_true - x_pred) ** 2)))
    rows["nrmse"] = float(np.sqrt(np.mean((y_true - y_pred) ** 2)) / (np.mean(np.abs(y_true)) + 1e-30))
    rows["sparsity_pred"] = float(np.mean(np.sum(np.abs(x_pred) > threshold, axis=1) / x_pred.shape[1]))
    rows["mean_nonzero_pred"] = float(np.mean(np.sum(np.abs(x_pred) > threshold, axis=1)))
    rows["residual_norm"] = float(np.mean(np.linalg.norm(y_true - y_pred, axis=1)))
    return rows


def solver_metadata_from_name(model_name: str, alpha: float | None = None) -> dict[str, object]:
    """Return additive solver metadata columns for research CSV rows."""
    name = str(model_name).lower()
    if name in {"nnls", "ols_nnls"}:
        return {
            "solver_name": model_name,
            "objective": "least_squares_nonnegative",
            "regularisation": "none",
            "alpha": alpha,
            "nonnegative_mode": "true_constraint",
            "post_hoc_clipping": False,
            "true_nonnegative_constraint": True,
        }
    if name in {"positive_ridge", "ridge_positive"} or name.startswith("positive_ridge"):
        return {
            "solver_name": model_name,
            "objective": "ridge_nonnegative",
            "regularisation": "l2",
            "alpha": alpha,
            "nonnegative_mode": "true_constraint",
            "post_hoc_clipping": False,
            "true_nonnegative_constraint": True,
        }
    if name == "ridge" or name.startswith("ridge_alpha_") or name.startswith("base_ridge") or name.startswith("refined_base_ridge"):
        return {
            "solver_name": model_name,
            "objective": "ridge",
            "regularisation": "l2",
            "alpha": alpha,
            "nonnegative_mode": "posthoc_clip",
            "post_hoc_clipping": True,
            "true_nonnegative_constraint": False,
        }
    if name == "lasso" or name.startswith("base_lasso") or name.startswith("refined_base_lasso"):
        return {
            "solver_name": model_name,
            "objective": "lasso",
            "regularisation": "l1",
            "alpha": alpha,
            "nonnegative_mode": "true_constraint",
            "post_hoc_clipping": False,
            "true_nonnegative_constraint": True,
        }
    if "clipped" in name:
        objective = "truncated_svd" if "tsvd" in name else "least_squares"
        return {
            "solver_name": model_name,
            "objective": objective,
            "regularisation": "spectral_truncation" if "tsvd" in name else "none",
            "alpha": alpha,
            "nonnegative_mode": "posthoc_clip",
            "post_hoc_clipping": True,
            "true_nonnegative_constraint": False,
        }
    if "tsvd" in name:
        return {
            "solver_name": model_name,
            "objective": "truncated_svd",
            "regularisation": "spectral_truncation",
            "alpha": alpha,
            "nonnegative_mode": "none",
            "post_hoc_clipping": False,
            "true_nonnegative_constraint": False,
        }
    return {
        "solver_name": model_name,
        "objective": "least_squares",
        "regularisation": "none",
        "alpha": alpha,
        "nonnegative_mode": "none",
        "post_hoc_clipping": False,
        "true_nonnegative_constraint": False,
    }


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


def prediction_rows(
    model_name: str,
    x_true: np.ndarray,
    x_pred: np.ndarray,
    A: np.ndarray | None = None,
    top_ks: Iterable[int] = (1, 3, 5),
    graph: nx.Graph | None = None,
    coordinates: np.ndarray | None = None,
    geographic_coordinates: np.ndarray | None = None,
    node_ids: list[int] | None = None,
) -> list[dict]:
    rows = []
    max_k = max(int(k) for k in top_ks)
    ranked_all = LeakLocalizationMetrics.ranked_indices(x_pred)

    def graph_dist(pred_idx: int, true_idx: int) -> float:
        return LeakLocalizationMetrics._graph_distance(graph, pred_idx, true_idx, node_ids=node_ids)

    def geo_dist(pred_idx: int, true_idx: int) -> float:
        if geographic_coordinates is not None:
            return LeakLocalizationMetrics._haversine_distance_m(geographic_coordinates, pred_idx, true_idx)
        return LeakLocalizationMetrics._coordinate_distance(coordinates, pred_idx, true_idx)

    for i, (truth, pred, ranked_row) in enumerate(zip(x_true, x_pred, ranked_all)):
        true_nodes = np.where(truth > 1e-8)[0].astype(int).tolist()
        ranked = ranked_row[:max_k].astype(int).tolist()
        row = {
            "sample": int(i),
            "model": model_name,
            "true_nodes": ";".join(map(str, true_nodes)),
            "pred_top1": int(ranked[0]) if ranked else -1,
            "pred_top_nodes": ";".join(map(str, ranked)),
            "pred_top_scores": ";".join(f"{float(pred[j]):.12g}" for j in ranked),
        }
        if A is not None and true_nodes and ranked:
            ambiguity = ambiguity_metrics_for_sample(true_nodes, ranked_row.astype(int).tolist(), A=A)
            row["ambiguity_top1"] = int(ambiguity["ambiguity_top1"])
            row["ambiguity_top3"] = int(ambiguity["ambiguity_top3"])
            row["ambiguity_top5"] = int(ambiguity["ambiguity_top5"])
            row["best_signature_corr"] = float(ambiguity["best_signature_corr"])
            row["true_ambiguity_family_size"] = int(ambiguity["true_ambiguity_family_size"])
            row["true_ambiguity_family_sizes"] = ";".join(map(str, ambiguity["true_family_sizes"]))
            row["predicted_same_ambiguity_family"] = int(bool(ambiguity["predicted_same_ambiguity_family"]))
        for k in top_ks:
            row[f"top_{int(k)}_success"] = int(set(true_nodes).issubset(set(ranked[: int(k)]))) if true_nodes else 0
        if true_nodes and ranked:
            row["graph_distance_top1"] = LeakLocalizationMetrics._nearest_distance(graph_dist, ranked[:1], true_nodes)
            row["min_graph_distance_to_top3"] = LeakLocalizationMetrics._nearest_distance(graph_dist, ranked[:3], true_nodes)
            row["min_graph_distance_to_top5"] = LeakLocalizationMetrics._nearest_distance(graph_dist, ranked[:5], true_nodes)
            row["geographic_distance_top1_m"] = LeakLocalizationMetrics._nearest_distance(geo_dist, ranked[:1], true_nodes)
            row["min_geographic_distance_to_top3_m"] = LeakLocalizationMetrics._nearest_distance(geo_dist, ranked[:3], true_nodes)
            row["min_geographic_distance_to_top5_m"] = LeakLocalizationMetrics._nearest_distance(geo_dist, ranked[:5], true_nodes)
            true_set = set(true_nodes)
            row["inspection_nodes_until_hit"] = next((rank + 1 for rank, node in enumerate(ranked_row.astype(int).tolist()) if node in true_set), len(pred) + 1)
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


def coordinate_arrays_from_network(raw: dict, node_ids: list[int]) -> tuple[np.ndarray | None, np.ndarray | None]:
    """Return x/y and lon/lat coordinate arrays aligned to candidate node IDs."""
    records = raw.get("nodes", [])
    by_id: dict[int, dict] = {}
    for rec in records:
        if isinstance(rec, dict):
            by_id[int(rec.get("id", len(by_id)))] = rec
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
