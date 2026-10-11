"""Shared paths, provenance, and definitions for the approved eight figures."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
for folder in (ROOT / "scripts", ROOT / "forward-model-refined"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))
N45 = ROOT / "data/current/titahi_bay_gloaming_hill_n45_sensors12"
DESIGN = ROOT / "data/network_design/titahi_bay_gloaming_hill"
EXACT = DESIGN / "exact_reduced"
LOC = DESIGN / "localisation_validation"
REPAIR = ROOT / "results/workstreams/point_vs_set_estimation_v1_repaired"
RAW45 = REPAIR / "titahi_bay_gloaming_hill_n45_sensors12__repaired"
EP45 = ROOT / "results/next_phase/external_hydraulic_validation_v1"
CD = ROOT / "results/candidate_density/candidate_density_20260921"
WRAP = ROOT / "results/candidate_density/candidate_density_wrapup_20260926_v2"
REVIEW = ROOT / "results/candidate_density/candidate_density_wrapup_20260926_completion"
FIGURES = tuple(f"{name}_{size}" for size in (45, 179) for name in ("network", "epanet_validation", "shortlist_coverage", "candidate_pool"))
METHODS = ("nearest_signature", "ridge", "lasso", "nnls_bvls", "oracle_ml")
KS = (1, 3, 5, 10)
LABELS = {
    "nearest_signature": "Nearest signature",
    "ridge": "Ridge",
    "lasso": "LASSO",
    "nnls_bvls": "NNLS/BVLS",
    "oracle_ml": "Oracle MF (diagnostic)",
    "linear_nearest_signature": "Linear nearest signature",
    "nonlinear_one_sparse": "Nonlinear one-sparse",
}


def clean_json(value):
    if isinstance(value, dict):
        return {str(k): clean_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean_json(v) for v in value]
    if isinstance(value, np.ndarray):
        return clean_json(value.tolist())
    if isinstance(value, np.generic):
        return clean_json(value.item())
    if isinstance(value, float) and not np.isfinite(value):
        return None
    if isinstance(value, Path):
        return str(value)
    return value


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clean_json(value), indent=2, allow_nan=False) + "\n", encoding="utf-8")


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def array_hash(array):
    return hashlib.sha256(np.asarray(array, dtype="<f8").tobytes(order="C")).hexdigest()


def environment():
    packages = {}
    for name in ("numpy", "scipy", "pandas", "matplotlib", "scikit-learn", "wntr", "nbformat", "nbclient"):
        try:
            packages[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            packages[name] = None
    return {"python": platform.python_version(), "platform": platform.platform(), "executable": sys.executable, "packages": packages}


def git_info():
    def command(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()

    return {
        "branch": command("branch", "--show-current"),
        "head": command("rev-parse", "HEAD"),
        "working_tree": command("status", "--short").splitlines(),
    }


def record_figure(out, name, table, caption, metadata, sources):
    csv = out / "05_plotted_data" / f"{name}.csv"
    csv.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(csv, index=False, float_format="%.17g")
    (out / "06_captions").mkdir(exist_ok=True)
    (out / "06_captions" / f"{name}.md").write_text(caption.strip() + "\n", encoding="utf-8")
    hashes = {p.relative_to(ROOT).as_posix(): sha256(p) for p in sources}
    metadata.update(
        {
            "figure": name,
            "plotted_data": csv.relative_to(out).as_posix(),
            "sources": hashes,
            "oracle_definition": "Known-true-magnitude residual ranking; non-deployable diagnostic; not a general upper bound.",
            "burden_definition": "Total unique graph-edge length incident to at least one shortlisted location; a search-extent "
            "proxy, not measured travel or cost.",
        }
    )
    write_json(out / "07_metadata" / f"{name}.json", metadata)


def assert_permutations(order, width):
    if not np.issubdtype(order.dtype, np.integer) or np.iinfo(order.dtype).max < width - 1:
        raise ValueError("unsafe ranking dtype")
    if not np.array_equal(np.sort(order, axis=-1), np.broadcast_to(np.arange(width), order.shape)):
        raise ValueError("ranking is not a candidate permutation")


def incident_burden(order, k, candidate_ids, edge_ends, lengths):
    candidates = np.asarray(candidate_ids)
    result = np.zeros(len(order), dtype=float)
    for i, row in enumerate(order):
        selected = candidates[row[:k]]
        result[i] = lengths[np.isin(edge_ends[:, 0], selected) | np.isin(edge_ends[:, 1], selected)].sum()
    return result
