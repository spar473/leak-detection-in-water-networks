"""Approved 2026-09-26 wrap-up: stored-score analyses, without hydraulic inference.

All output is post-hoc descriptive. The fixed analysis plan is written and hashed
before reading outcomes. Existing packages are read-only. Run with the documented
PYTHONPATH (scripts;forward-model-refined;inverse-model) and system Python.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
import platform
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import scipy
from network_design import localisation_validation as lv
from research_pipeline.hierarchical_bootstrap import build_nested_index, resample_indices
from research_pipeline.nonlinear_estimation import rank_with_tie_blocks
from scipy.cluster.hierarchy import cut_tree, linkage
from scipy.spatial.distance import squareform
from scipy.stats import hypergeom
from threadpoolctl import threadpool_info, threadpool_limits

from representation_study.candidate_density.selection import select_from_records
from representation_study.config import CONFIG, ROOT

PRIMARY = ROOT / "results/candidate_density/candidate_density_20260921"
FOLLOWUP = ROOT / "results/candidate_density/candidate_density_followup_20260923"
PARENT = ROOT / "data/network_design/titahi_bay_gloaming_hill/parent"
DEFAULT_OUT = ROOT / "results/candidate_density/candidate_density_wrapup_20260926"
METHODS = ("linear_nearest_signature", "nonlinear_one_sparse")
METRICS = ("top1", "top3", "top5", "top10", "within500")
KS = (1, 3, 5, 10)
HEADLINE = (0.05, 0.10, 0.20)
ZONES = (2, 4, 8, 16, 32)
BOOTSTRAP_B, BOOTSTRAP_SEED = 2000, 20260802
POSTHOC = "post-hoc descriptive"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def write_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def json_safe(value):
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(v) for v in value]
    if isinstance(value, np.generic):
        return json_safe(value.item())
    if isinstance(value, float) and not np.isfinite(value):
        return None
    return value


def provenance(inputs: list[Path], plan: Path) -> dict:
    return {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "code_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "branch": subprocess.check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip(),
        "working_tree": subprocess.check_output(["git", "status", "--short"], cwd=ROOT, text=True).splitlines(),
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "scipy": scipy.__version__},
        "analysis_plan_sha256": sha256(plan),
        "predeclaration_sha256": {
            rel(p): sha256(p) for p in inputs if "PREDECLARATION" in p.name or "ADDENDUM" in p.name
        },
        "input_sha256": {rel(p): sha256(p) for p in inputs},
        "source_sha256": {rel(Path(__file__)): sha256(Path(__file__))},
        "bootstrap": {"B": BOOTSTRAP_B, "seed": BOOTSTRAP_SEED, "confidence": 0.95,
                      "clustering": "state_id -> case_id -> (sigma_mm, replicate)"},
        "evidence_status": POSTHOC,
        "runtime_citable": False,
        "workload_isolation": {"blas_environment": {k: os.environ.get(k) for k in
                               ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")},
                               "threadpools": threadpool_info(), "hydraulic_solves": 0},
    }


def payloads(path: Path):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


def trial_key(d: dict) -> tuple:
    return d["case_id"], float(d["sigma_mm"]), int(d["replicate"]), d["estimator"]


def meta(d: dict) -> dict:
    return {k: d[k] for k in ("case_id", "state_id", "sigma_mm", "replicate", "estimator",
                              "true_parent_node_id", "magnitude_fraction")}


def graph_and_distances(pool: list[str]):
    pipes = pd.read_csv(PARENT / "parent_pipes.csv").to_dict("records")
    graph = lv.build_parent_graph(pipes)
    distances = {node: nx.single_source_dijkstra_path_length(graph, node, weight="weight") for node in pool}
    matrix = np.array([[distances[a][b] for b in pool] for a in pool])
    return graph, distances, matrix


def blocks_for(records: list[dict], estimator: str):
    """Exactly the retained block-minimum rules; no new score tolerance."""
    if estimator == METHODS[1]:
        return rank_with_tie_blocks(np.array([r["relative_residual"] for r in records]), 1e-9)
    scores = np.array([r["score"] for r in records], dtype=float)
    order = np.argsort(-scores, kind="stable")
    tolerance = 1e-12 + 1e-9 * max(float(np.max(np.abs(scores))), 1.0)
    labels = np.empty(len(records), dtype=int)
    block, anchor = -1, np.inf
    for i in order:
        if block < 0 or abs(float(scores[i] - anchor)) > tolerance:
            block += 1
            anchor = float(scores[i])
        labels[i] = block
    return order, labels


def interval_for(labels: np.ndarray, indices: list[int]) -> tuple[int, int]:
    """Best member's rank interval, accounting for multiple members in one block."""
    block = min(labels[i] for i in indices)
    start = int(np.count_nonzero(labels < block)) + 1
    size = int(np.count_nonzero(labels == block))
    members = sum(labels[i] == block for i in indices)
    return start, start + size - members


def select(d: dict, members: list[str]):
    kwargs = {"true_node_id": d["true_parent_node_id"]}
    if d["estimator"] == METHODS[0]:
        kwargs["tie_priority_key"] = d["tie_priority_key"]
    else:
        kwargs.update(trial_keys=tuple(d["stable_rng_keys"]), continuity_scale=d["continuity_scale"])
    return select_from_records(d["candidate_records"], tuple(members), estimator=d["estimator"], **kwargs)


class RandomPool:
    """Without-replacement probabilities with specified always-included nodes."""

    def __init__(self, optional_count: int, fixed_count: int):
        self.n = optional_count
        self.p = np.arange(fixed_count, optional_count + fixed_count + 1)
        self.s = self.p - fixed_count
        b = np.arange(optional_count + 1)[:, None]
        self.none = hypergeom.pmf(0, optional_count, b, self.s[None, :])
        self.winner = self.none[:-1] - self.none[1:]

    def topk(self, k: int, optional_better: int, fixed_better: int):
        return hypergeom.cdf(k - 1 - fixed_better, self.n, optional_better, self.s)

    def within(self, order: np.ndarray, fixed: np.ndarray, near: np.ndarray) -> np.ndarray:
        first = next(i for i, index in enumerate(order) if fixed[index])
        prefix = order[:first]
        # All preceding nodes are optional; the first fixed node is present for certain.
        return self.winner[:first].T @ near[prefix].astype(float) + self.none[first] * float(near[order[first]])


def analytic_bounds(d: dict, distance: dict[str, float], random: RandomPool, fixed_ids: set[str]) -> np.ndarray:
    records = d["candidate_records"]
    ids = [r["node_id"] for r in records]
    _, blocks = blocks_for(records, d["estimator"])
    truth = ids.index(d["true_parent_node_id"])
    fixed = np.array([node in fixed_ids for node in ids])
    before = blocks < blocks[truth]
    same = blocks == blocks[truth]
    optional_low = int(np.count_nonzero(before & ~fixed))
    fixed_low = int(np.count_nonzero(before & fixed))
    optional_high = int(np.count_nonzero((before | same) & ~fixed))
    fixed_high = int(np.count_nonzero((before | same) & fixed)) - 1
    result = np.empty((len(random.p), len(METRICS), 2), dtype=float)
    for j, k in enumerate(KS):
        result[:, j, 0] = random.topk(k, optional_high, fixed_high)
        result[:, j, 1] = random.topk(k, optional_low, fixed_low)
    near = np.array([distance[node] <= 500 for node in ids])
    valid = np.array([bool(r["verified_gate_passed"]) for r in records])
    # Put nearer nodes first/last inside every block to obtain exact distance bounds.
    order_near_first = np.lexsort((np.arange(len(ids)), ~near, blocks))
    order_far_first = np.lexsort((np.arange(len(ids)), near, blocks))
    result[:, -1, 0] = random.within(order_far_first, fixed, near & valid)
    result[:, -1, 1] = random.within(order_near_first, fixed, near & valid)
    # Retained primary data has one invalid candidate, strictly below the forced truth.
    # It cannot win any of these pools; record this fact rather than excluding the row.
    invalid_can_precede_truth = np.any((~valid) & (blocks <= blocks[truth]))
    if invalid_can_precede_truth:
        raise ValueError("Stored invalid winner could precede truth: analytic joint accounting needs review")
    return result


def deterministic_values(d: dict, members: list[str], distance: dict[str, float]):
    chosen = select(d, members)
    rows = [r for r in d["candidate_records"] if r["node_id"] in set(members)]
    _, blocks = blocks_for(rows, d["estimator"])
    ids = [r["node_id"] for r in rows]
    lo, hi = interval_for(blocks, [ids.index(d["true_parent_node_id"])])
    value = np.zeros((len(METRICS), 3), dtype=float)  # observed, pessimistic, optimistic
    if chosen.gate_passed:
        value[0, 0] = chosen.winner_node_id == d["true_parent_node_id"]
        for j, k in enumerate(KS):
            if j:
                value[j, 0] = chosen.true_location_rank <= k
            value[j, 1:] = hi <= k, lo <= k
        winning = [ids[i] for i in np.flatnonzero(blocks == 0)]
        near = [distance[node] <= 500 for node in winning]
        value[-1] = distance[chosen.winner_node_id] <= 500, all(near), any(near)
    return value, chosen.gate_passed, lo, hi


def bootstrap_weights(frame: pd.DataFrame) -> np.ndarray:
    frame = frame.reset_index(drop=True).copy()
    frame["scenario_id"] = frame["case_id"]
    frame["replicate_id"] = frame["sigma_mm"].astype(str) + "|" + frame["replicate"].astype(str)
    tree = build_nested_index(frame)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    weights = np.empty((BOOTSTRAP_B, len(frame)))
    for b in range(BOOTSTRAP_B):
        indices = resample_indices(tree, rng)
        weights[b] = np.bincount(indices, minlength=len(frame)) / len(indices)
    return weights


def summaries(metas: pd.DataFrame, values: np.ndarray, x: np.ndarray, pool_type: str,
              columns: tuple[str, ...]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Batch the identical hierarchical resamples across P, metrics and tie ends."""
    rows, sites = [], []
    for band, mask in (("headline", metas.magnitude_fraction.isin(HEADLINE)),
                       ("exploratory_1pct", metas.magnitude_fraction.eq(0.01))):
        if not mask.any():
            continue
        block = metas[mask]
        array = values[mask]
        weights = bootstrap_weights(block)
        flat = array.reshape(len(array), -1)
        with threadpool_limits(limits=1):
            draws = weights @ flat
        bounds = np.quantile(draws, [0.025, 0.975], axis=0).reshape(2, *array.shape[1:])
        mean = array.mean(axis=0)
        for p, point in enumerate(x):
            for j, metric in enumerate(METRICS):
                row = {"pool_type": pool_type, "estimator": block.estimator.iloc[0], "magnitude_band": band,
                       "x": int(point), "metric": metric, "n": len(block), "evidence_status": POSTHOC}
                for q, name in enumerate(columns):
                    row[name] = mean[p, j, q]
                    row[name + "_ci_low"] = bounds[0, p, j, q]
                    row[name + "_ci_high"] = bounds[1, p, j, q]
                rows.append(row)
        for node in sorted(block.true_parent_node_id.unique()):
            site_array = array[block.true_parent_node_id.to_numpy() == node].mean(axis=0)
            for p, point in enumerate(x):
                for j, metric in enumerate(METRICS):
                    sites.append({"pool_type": pool_type, "estimator": block.estimator.iloc[0],
                                  "magnitude_band": band, "true_parent_node_id": node, "x": int(point),
                                  "metric": metric, **{name: site_array[p, j, q] for q, name in enumerate(columns)}})
    return pd.DataFrame(rows), pd.DataFrame(sites)


def write_raw(path: Path, metas: pd.DataFrame, values: np.ndarray, x: np.ndarray,
              pool_type: str, columns: tuple[str, ...]) -> None:
    fields = list(metas.columns) + ["pool_type", "P_or_Z"] + [f"{m}_{c}" for m in METRICS for c in columns]
    with gzip.open(path, "wt", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        for i, row in enumerate(metas.itertuples(index=False, name=None)):
            for p, point in enumerate(x):
                writer.writerow([*row, pool_type, int(point), *values[i, p].ravel()])


def chain_gate(analytic: dict, metas: dict[str, pd.DataFrame], out: Path) -> tuple[dict, pd.DataFrame]:
    data = pd.read_csv(PRIMARY / "05_rung_slices/slices_long.csv.gz")
    data = data[data.pool_size.isin([9, 20, 45, 90]) & data.magnitude_fraction.isin(HEADLINE)].copy()
    for metric, column in zip(METRICS[:-1], ["correct", "covered_k3", "covered_k5", "covered_k10"], strict=True):
        data[metric] = data[column].astype(str).eq("True").astype(float)
    data["within500"] = data.graph_distance_m.le(500).astype(float)
    rows = []
    for estimator in METHODS:
        mask = metas[estimator].magnitude_fraction.isin(HEADLINE)
        values = analytic[estimator][mask].mean(axis=0)
        for p in (9, 20, 45, 90):
            subset = data[(data.estimator == estimator) & (data.pool_size == p)]
            chains = subset.groupby("chain", dropna=False)[list(METRICS)].mean()
            for j, metric in enumerate(METRICS):
                empirical = float(chains[metric].mean())
                low, high = values[p - 9, j]
                se = float(chains[metric].std(ddof=1) / np.sqrt(50)) if p != 9 else 0.0
                diff = empirical - float(np.clip(empirical, low, high))
                z = diff / se if se > 0 else (0.0 if diff == 0 else np.copysign(np.inf, diff))
                passed = low - 2 * se <= empirical <= high + 2 * se
                rows.append({"estimator": estimator, "P": p, "metric": metric,
                             "analytic_low": low, "analytic_high": high, "retained_chain_mean": empirical,
                             "SE": se, "difference_to_tie_interval": diff, "abs_difference_to_tie_interval": abs(diff),
                             "difference_to_low": empirical - low, "difference_to_high": empirical - high,
                             "z": z, "chain_p5": float(chains[metric].quantile(.05)),
                             "chain_p95": float(chains[metric].quantile(.95)),
                             "band_meaning": "5th-95th chain percentiles, not confidence intervals",
                             "gated": p != 9, "passed": passed, "n_chains": len(chains)})
    frame = pd.DataFrame(rows)
    frame.to_csv(out / "chain_validation.csv", index=False)
    gated = frame[frame.gated]
    verdict = {"passed": bool(gated.passed.all()), "points": len(gated),
               "maximum_absolute_difference_to_tie_interval": float(gated.abs_difference_to_tie_interval.max()),
               "maximum_absolute_z": float(gated.z.abs().max()),
               "rule": "retained 50-chain mean in [analytic_low - 2*SE, analytic_high + 2*SE]; SE=SD(ddof=1)/sqrt(50)",
               "failed_points": json_safe(gated[~gated.passed].to_dict("records"))}
    return verdict, frame


def source_inputs() -> list[Path]:
    return [PRIMARY / "04_inference_pool178/candidate_records.jsonl",
            PRIMARY / "04_inference_pool178/case_results.csv",
            PRIMARY / "04_inference_pool178/manifest.json",
            PRIMARY / "05_rung_slices/slices_long.csv.gz", PRIMARY / "03_pilot/chains.json",
            FOLLOWUP / "03_inference/candidate_records.jsonl", FOLLOWUP / "03_inference/trial_rows.csv",
            FOLLOWUP / "03_inference/manifest.json", FOLLOWUP / "02_gf1_anchor/candidate_records.jsonl",
            FOLLOWUP / "02_gf1_anchor/trial_rows.csv", PARENT / "parent_nodes.csv", PARENT / "parent_pipes.csv",
            *[ROOT / "docs" / name for name in (
                "CANDIDATE_DENSITY_PREDECLARATION.md", "CANDIDATE_DENSITY_ADDENDUM_01.md",
                "CANDIDATE_DENSITY_ADDENDUM_02.md", "CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md",
                "CANDIDATE_DENSITY_FOLLOWUP_ADDENDUM_01.md", "CANDIDATE_DENSITY_FOLLOWUP_ADDENDUM_02.md")]]


def run(out: Path, analytic_source: Path | None = None) -> None:
    if out.exists():
        raise FileExistsError(f"New evidence package required: {out}")
    if (platform.python_version(), np.__version__, scipy.__version__) != ("3.12.10", "2.5.1", "1.18.1"):
        raise RuntimeError("Use the retained candidate-density system environment")
    out.mkdir(parents=True)
    plan = {"evidence_status": POSTHOC, "approval": "Kevin's superseding Stage 0 approvals, 2026-09-26",
            "A1a": "truth + P-1 sampled uniformly without replacement from other 177; P=1..178",
            "A1b": "nine truths fixed + P-9 sampled uniformly without replacement from other 169; P=9..178",
            "A1b_gate": "P=20/45/90, both estimators, all five metrics: chain mean in tie bounds +/-2 SE across 50 chains",
            "A2a": "truth + P-1 nearest candidates by Parent shortest pipe path; ties by node ID; P=1..178; hard case",
            "A2b": {"method": "agglomerative average linkage of all 178 candidates on Parent pipe-path distance",
                     "candidate_order": "sorted node ID", "cut": "scipy.cluster.hierarchy.cut_tree, exactly Z zones",
                     "distance_arithmetic": "source each pair at its smaller node ID, mirror exactly; undirected shortest-path metric",
                     "Z": list(ZONES), "label_rule": "canonicalise labels by each zone's smallest node ID",
                     "pool": "zone containing primary truth; no boundary truth information used in clustering"},
            "A2c": "all 45 sites, matched three headline magnitudes and six conditions (replicate 0 for noisy levels); 54/site/method",
            "metrics": list(METRICS), "main_curves": "headline 5/10/20%; 1% exploratory stored separately",
            "analytic_lines": "optimistic tie-bound trial mean; pessimistic mean is carried as tie band, with CIs for both ends",
            "zone_lines": "retained seeded winner/rank replay trial mean; tie endpoints also retained",
            "distance": "Parent shortest pipe-path metres; within500 is inclusive",
            "bootstrap": {"B": BOOTSTRAP_B, "seed": BOOTSTRAP_SEED, "clustering": "state -> case -> (sigma, replicate)"},
            "endpoints": "P=1 all metrics exactly 1; P=178 matches retained metrics within tie intervals",
            "failed_cases": "never excluded; rejected winners count zero", "runtime_citable": False}
    write_json(out / "analysis_plan.json", plan)
    manifest = provenance(source_inputs(), out / "analysis_plan.json")
    if analytic_source:
        manifest["analytic_source"] = rel(analytic_source)
        manifest["input_sha256"].update({rel(p): sha256(p) for p in analytic_source.glob("raw_*.csv.gz")})
    manifest["status"] = "analysis_started"
    write_json(out / "manifest.json", manifest)
    primary = sorted(payloads(PRIMARY / "04_inference_pool178/candidate_records.jsonl"), key=trial_key)
    pool = [r["node_id"] for r in primary[0]["candidate_records"]]
    _, distances, _ = graph_and_distances(pool)
    all_metas, a1a, a1b = {}, {}, {}
    random_all = RandomPool(177, 1)
    for estimator in METHODS:
        trials = [d for d in primary if d["estimator"] == estimator]
        all_metas[estimator] = pd.DataFrame([meta(d) for d in trials])
        if analytic_source:
            for name, target, size in (("random177", a1a, 178), ("fixed9_random169", a1b, 170)):
                path = analytic_source / f"raw_{name}_{estimator}.csv.gz"
                frame = pd.read_csv(path, float_precision="round_trip")
                target[estimator] = frame[[f"{metric}_{end}" for metric in METRICS for end in ("low", "high")]].to_numpy().reshape(
                    len(trials), size, 5, 2)
                shutil.copyfile(path, out / path.name)
        else:
            a1a[estimator] = np.array([analytic_bounds(d, distances[d["true_parent_node_id"]], random_all,
                                                     {d["true_parent_node_id"]}) for d in trials])
            random = RandomPool(169, 9)
            a1b[estimator] = np.array([analytic_bounds(d, distances[d["true_parent_node_id"]], random,
                                                     set(CONFIG.candidate_ids)) for d in trials])
    # Gate before the remaining analyses and before the sensor sweep.
    verdict, _ = chain_gate(a1b, all_metas, out)
    endpoint = endpoint_checks(primary, all_metas, a1a)
    write_json(out / "acceptance.json", json_safe({"A1a_endpoints": endpoint, "A1b_chain_sampling": verdict}))
    manifest["gates"] = {"A1a_endpoints": endpoint, "A1b_chain_sampling": verdict}
    if not verdict["passed"] or not endpoint["passed"]:
        manifest["status"] = "gate_failed"
        manifest["output_sha256"] = {p.name: sha256(p) for p in out.iterdir() if p.is_file() and p.name != "manifest.json"}
        write_json(out / "manifest.json", json_safe(manifest))
        (out / "README.md").write_text(
            "# Wrap-up stored-score analysis\n\nPost-hoc descriptive. Gate failed; see acceptance.json. No later stage ran.\n",
            encoding="utf-8")
        manifest["output_sha256"]["README.md"] = sha256(out / "README.md")
        write_json(out / "manifest.json", json_safe(manifest))
        print(json.dumps(json_safe(manifest["gates"]), indent=2))
        return
    print("Approved chain and endpoint gates passed", flush=True)
    complete_analyses(out, primary, pool, distances, all_metas, a1a, a1b, manifest)


def endpoint_checks(primary, metas, a1a) -> dict:
    retained = pd.read_csv(PRIMARY / "04_inference_pool178/case_results.csv")
    by_key = {(r.case_id, float(r.sigma_mm), int(r.replicate), r.estimator): r for r in retained.itertuples()}
    failures = []
    for estimator in METHODS:
        trials = [d for d in primary if d["estimator"] == estimator]
        values = a1a[estimator]
        for i, d in enumerate(trials):
            if not np.array_equal(values[i, 0], np.ones((5, 2))):
                failures.append({"key": list(trial_key(d)), "endpoint": 1})
            r = by_key[trial_key(d)]
            v = [bool(r.exact_location_correct), *[r.true_location_rank <= k for k in (3, 5, 10)], r.graph_distance_m <= 500]
            if r.disposition == "winning_fit_gate_failed":
                v = [False] * 5
            if any(not (values[i, -1, j, 0] <= v[j] <= values[i, -1, j, 1]) for j in range(5)):
                failures.append({"key": list(trial_key(d)), "endpoint": 178})
    return {"passed": not failures, "trials": len(primary), "P1": "all five metrics and both tie ends exactly 1",
            "P178": "every retained per-trial metric contained in exact tie-end bounds", "failures": failures}


def complete_analyses(out, primary, pool, distances, metas, a1a, a1b, manifest):
    curves, sites = [], []
    for estimator in METHODS:
        for name, values, x in (("random177", a1a[estimator], np.arange(1, 179)),
                                ("fixed9_random169", a1b[estimator], np.arange(9, 179))):
            raw_path = out / f"raw_{name}_{estimator}.csv.gz"
            if not raw_path.exists():
                write_raw(raw_path, metas[estimator], values, x, name, ("low", "high"))
            table, site = summaries(metas[estimator], values, x, name, ("low", "high"))
            curves.append(table)
            sites.append(site)
    print("Analytic raw values and bootstrap curves retained", flush=True)
    # Fix and retain actual partitions before evaluating any partition-zone outcome.
    sorted_pool = sorted(pool)
    distance_matrix = np.array([[distances[a][b] for b in sorted_pool] for a in sorted_pool])
    manifest["distance_arithmetic"] = {"maximum_directional_roundoff_m": float(np.max(np.abs(distance_matrix - distance_matrix.T))),
                                       "method": "mirror sorted-node upper triangle exactly"}
    distance_matrix = np.triu(distance_matrix) + np.triu(distance_matrix, k=1).T
    tree = linkage(squareform(distance_matrix, checks=True), method="average")
    assignments, zone_sizes, zone_pools = [], [], {}
    for z in ZONES:
        labels = cut_tree(tree, n_clusters=[z]).ravel()
        groups = sorted(([sorted_pool[i] for i in np.flatnonzero(labels == label)]
                         for label in np.unique(labels)), key=lambda members: members[0])
        mapping = {node: members for members in groups for node in members}
        zone_pools[z] = mapping
        for label, members in enumerate(groups):
            assignments += [{"Z": z, "zone": label, "node_id": node, "zone_size": len(members)} for node in members]
        sizes = [len(members) for members in groups]
        zone_sizes.append({"Z": z, "mean_zone_size": float(np.mean(sizes)), "min_zone_size": min(sizes),
                           "max_zone_size": max(sizes), "zone_count": len(groups)})
    pd.DataFrame(assignments).to_csv(out / "partition_assignments.csv", index=False)
    pd.DataFrame(zone_sizes).to_csv(out / "partition_sizes.csv", index=False)
    np.savetxt(out / "partition_linkage.csv", tree, delimiter=",", header="left,right,average_distance_m,node_count", comments="")
    rejection_counts = {}
    for estimator in METHODS:
        trials = [d for d in primary if d["estimator"] == estimator]
        nearest = np.empty((len(trials), 178, 5, 3))
        partition = np.empty((len(trials), len(ZONES), 5, 3))
        rejected = {"nearest": 0, "partition": 0}
        for i, d in enumerate(trials):
            truth = d["true_parent_node_id"]
            ordered = [truth] + sorted((n for n in pool if n != truth), key=lambda n: (distances[truth][n], n))
            for p in range(1, 179):
                members = set(ordered[:p])
                canonical = [n for n in pool if n in members]
                values, passed, _, _ = deterministic_values(d, canonical, distances[truth])
                nearest[i, p - 1] = values
                rejected["nearest"] += not passed
            for j, z in enumerate(ZONES):
                members = set(zone_pools[z][truth])
                canonical = [n for n in pool if n in members]
                values, passed, _, _ = deterministic_values(d, canonical, distances[truth])
                partition[i, j] = values
                rejected["partition"] += not passed
            if (i + 1) % 300 == 0:
                print(f"{estimator}: nearest and partition replay {i + 1}/{len(trials)}", flush=True)
        for name, array, x in (("nearest_zone", nearest, np.arange(1, 179)),
                               ("partition_zone", partition, np.array(ZONES))):
            write_raw(out / f"raw_{name}_{estimator}.csv.gz", metas[estimator], array, x, name,
                      ("value", "low", "high"))
            table, site = summaries(metas[estimator], array, x, name, ("value", "low", "high"))
            curves.append(table)
            sites.append(site)
        rejection_counts[estimator] = rejected
    pd.concat(curves).to_csv(out / "curves.csv", index=False)
    pd.concat(sites).to_csv(out / "per_site_curves.csv", index=False)
    shortlist_and_distance(out, primary, distances)
    site_map_values(out)
    audit_ties(out, primary, pool)
    caption_audit(out)
    manifest["status"] = "complete"
    manifest["denominators"] = {"primary_trials_per_estimator": 1728, "headline_trials_per_estimator": 1296,
                                "exploratory_trials_per_estimator": 432, "sites_map_trials_per_site_estimator": 54}
    manifest["rejected_winner_counts"] = rejection_counts
    manifest["unacceptable_candidate_fits"] = {
        estimator: sum(not r["hydraulically_acceptable"] for d in primary if d["estimator"] == estimator
                       for r in d["candidate_records"]) for estimator in METHODS}
    manifest["output_sha256"] = {p.relative_to(out).as_posix(): sha256(p) for p in out.rglob("*")
                                  if p.is_file() and p.name != "manifest.json"}
    (out / "README.md").write_text(
        "# Stored-score wrap-up, 2026-09-26\n\nEverything here is **post-hoc descriptive**. No inference was run.\n\n"
        "`analysis_plan.json` fixed the approved rules before calculation; its hash is in `manifest.json`.\n"
        "`acceptance.json` and `chain_validation.csv` retain the approved endpoint and chain-sampling gates.\n"
        "`raw_*.csv.gz` contains every trial, P or Z, metric and tie endpoint. `curves.csv` and `per_site_curves.csv` "
        "contain averaged curves; `shortlist_curve.csv`, `distance_ecdf.csv` and `distance_thresholds.csv` provide A3/A4.\n"
        "`partition_assignments.csv`, `partition_linkage.csv` and `partition_sizes.csv` preserve the fixed average-linkage zones.\n"
        "`site_map.csv` uses matched 54-trial denominators at all 45 sites. `tie_order_audit.csv` and "
        "`tie_audit_scope.json` identify changed retained rank-based numbers and the endpoint convention.\n"
        "`caption_audit.json` records the retained chain-band labelling review. Figures are generated solely from these files.\n\n"
        "CIs: 95% hierarchical percentile bootstrap, 2,000 draws, seed 20260802, state → case → (sigma, replicate). "
        "Chain p5–p95 ranges are chain percentiles, not confidence intervals. Only three state clusters. "
        "Raw 1% magnitude rows are exploratory; headline curves use 5/10/20%. "
        "Analytic bold lines use the optimistic tie endpoint; both endpoint means and CIs are retained. "
        "Nearest zones are centred on truth and constitute a hard case, not an operational estimator. "
        "Runtime is not citable.\n\n"
        "Run: `python scripts/representation_study/candidate_density/wrapup_density.py --out <new-directory>`. "
        "Use system Python and the repository's documented PYTHONPATH. Existing packages are never overwritten.\n",
        encoding="utf-8")
    manifest["output_sha256"]["README.md"] = sha256(out / "README.md")
    write_json(out / "manifest.json", json_safe(manifest))
    print(f"Complete: {out}", flush=True)


def shortlist_and_distance(out: Path, primary: list[dict], distances: dict):
    retained = pd.read_csv(PRIMARY / "04_inference_pool178/case_results.csv")
    retained = retained[retained.magnitude_fraction.isin(HEADLINE)]
    keys = {trial_key(d): d for d in primary}
    shortlist, ecdf, thresholds, raw = [], [], [], []
    for estimator in METHODS:
        block = retained[retained.estimator.eq(estimator)].sort_values(["case_id", "sigma_mm", "replicate"])
        meta_frame = block[["case_id", "state_id", "sigma_mm", "replicate", "estimator",
                            "true_parent_node_id", "magnitude_fraction"]].reset_index(drop=True)
        weights = bootstrap_weights(meta_frame)
        rank_bounds = []
        for row in block.itertuples():
            d = keys[(row.case_id, float(row.sigma_mm), int(row.replicate), estimator)]
            records = d["candidate_records"]
            ids = [r["node_id"] for r in records]
            _, labels = blocks_for(records, estimator)
            lo, hi = interval_for(labels, [ids.index(d["true_parent_node_id"])])
            rank_bounds.append((lo, hi))
        rank_bounds = np.array(rank_bounds)
        ok = block.disposition.eq("ok").to_numpy()
        for k in range(1, 21):
            value = ok & block.true_location_rank.le(k).to_numpy()
            low, high = ok & (rank_bounds[:, 1] <= k), ok & (rank_bounds[:, 0] <= k)
            array = np.array([value, low, high], dtype=float).T
            ci = np.quantile(weights @ array, [.025, .975], axis=0)
            shortlist.append({"estimator": estimator, "k": k, "n": len(block),
                              **{name: float(array[:, j].mean()) for j, name in enumerate(("value", "low", "high"))},
                              **{name + suffix: float(ci[q, j]) for j, name in enumerate(("value", "low", "high"))
                                 for q, suffix in enumerate(("_ci_low", "_ci_high"))}, "evidence_status": POSTHOC})
        errors = np.where(ok, block.graph_distance_m.to_numpy(float), np.inf)
        x = np.unique(np.r_[0, errors[np.isfinite(errors)], 100, 250, 500])
        cdf = (errors[:, None] <= x[None, :]).astype(float)
        with threadpool_limits(limits=1):
            draws = weights @ cdf
        ci = np.quantile(draws, [.025, .975], axis=0)
        for j, distance in enumerate(x):
            entry = {"estimator": estimator, "distance_m": distance, "fraction": cdf[:, j].mean(),
                     "ci_low": ci[0, j], "ci_high": ci[1, j], "n": len(block), "failed_winners": int((~ok).sum()),
                     "evidence_status": POSTHOC}
            ecdf.append(entry)
            if distance in (100, 250, 500):
                thresholds.append(entry)
        for i, row in enumerate(meta_frame.to_dict("records")):
            raw.append({**row, "rank_low": rank_bounds[i, 0], "rank_high": rank_bounds[i, 1],
                        "stored_rank": block.true_location_rank.iloc[i], "distance_m": errors[i], "accepted_winner": ok[i]})
    pd.DataFrame(shortlist).to_csv(out / "shortlist_curve.csv", index=False)
    pd.DataFrame(ecdf).to_csv(out / "distance_ecdf.csv", index=False)
    pd.DataFrame(thresholds).to_csv(out / "distance_thresholds.csv", index=False)
    pd.DataFrame(raw).to_csv(out / "shortlist_distance_trials.csv.gz", index=False, compression="gzip")


def site_map_values(out: Path):
    original = pd.read_csv(PRIMARY / "04_inference_pool178/case_results.csv")
    original = original[original.magnitude_fraction.isin(HEADLINE)
                        & (original.sigma_mm.eq(0) | original.replicate.eq(0))].copy()
    original["stratum"] = "O"
    follow = pd.read_csv(FOLLOWUP / "03_inference/trial_rows.csv")
    columns = ["stratum", "estimator", "true_parent_node_id", "case_id", "state_id", "sigma_mm", "replicate",
               "magnitude_fraction", "graph_distance_m", "disposition"]
    combined = pd.concat([original[columns], follow[columns]], ignore_index=True)
    rows = []
    for (estimator, node), block in combined.groupby(["estimator", "true_parent_node_id"]):
        values = (block.graph_distance_m.le(500) & block.disposition.eq("ok")).to_numpy(float)
        weights = bootstrap_weights(block)
        ci = np.quantile(weights @ values, [.025, .975])
        rows.append({"estimator": estimator, "node_id": node, "stratum": block.stratum.iloc[0], "n": len(block),
                     "within500": values.mean(), "ci_low": ci[0], "ci_high": ci[1], "evidence_status": POSTHOC})
    pd.DataFrame(rows).to_csv(out / "site_map.csv", index=False)
    combined.to_csv(out / "site_map_trials.csv.gz", index=False, compression="gzip")


def caption_audit(out: Path):
    # Inspect retained captions/metadata, never modify any figure or package.
    entries, flagged = [], []
    for path in (PRIMARY / "07_figures").glob("*.json"):
        content = json.loads(path.read_text(encoding="utf-8"))
        records = content.get("figures", [content])
        for record in records:
            caption = record.get("caption_draft", "")
            uncertainty = record.get("uncertainty", "")
            if "chain" in (caption + uncertainty).lower():
                entries.append({"path": rel(path), "figure_id": record.get("figure_id"),
                                "caption": caption, "uncertainty": uncertainty})
                if "percentile" not in (caption + uncertainty).lower() and "CI" in uncertainty:
                    flagged.append(entries[-1])
    write_json(out / "caption_audit.json", {"reviewed_chain_mentions": entries, "mislabelled_chain_CIs": flagged,
                                          "scope": "retained JSON captions/manifests plus generator rendering text; packages unchanged"})


def audit_ties(out: Path, primary: list[dict], pool: list[str]):
    """Recompute retained rank-derived aggregates at both interval endpoints.

    A rank interval does not define the identity of every top-k member. For burden
    and budget coverage we therefore retain explicit endpoint scenarios: move
    truth first/last inside its block, preserving every other member's stored order.
    These are rank-endpoint scenarios, not universal extrema of survey burden.
    Seeded point winners are unchanged by this audit.
    """
    from representation_study.candidate_density.followup import (
        by_condition,
        descriptive,
        new_frame,
        original_nine_frame,
        weighted_summary,
    )

    inputs = {trial_key(d): d for d in primary}
    slices = pd.read_csv(PRIMARY / "05_rung_slices/slices_long.csv.gz")
    chains = json.loads((PRIMARY / "03_pilot/chains.json").read_text(encoding="utf-8"))
    catalog = {(int(c["chain_index"]), int(p)): members for c in chains["chains"]
               for p, members in c["ordered_pools"].items()}
    lo_rank, hi_rank = np.empty(len(slices), int), np.empty(len(slices), int)
    burden_low = slices[[f"burden_k{k}_m" for k in range(1, 11)]].to_numpy(float).copy()
    burden_high = burden_low.copy()
    graph = lv.build_parent_graph(pd.read_csv(PARENT / "parent_pipes.csv").to_dict("records"))
    edges = [(a, b, data["weight"]) for a, b, data in graph.edges(data=True)]
    cache = {}

    def burden(ids):
        key = tuple(sorted(ids))
        if key not in cache:
            members = set(ids)
            cache[key] = sum(length for a, b, length in edges if a in members or b in members)
        return cache[key]

    intervals = []
    for i, row in enumerate(slices.itertuples()):
        d = inputs[(row.case_id, float(row.sigma_mm), int(row.replicate), row.estimator)]
        p = int(row.pool_size)
        members = pool if p == 178 else list(CONFIG.candidate_ids) if p == 9 else catalog[(int(float(row.chain)), p)]
        members_set = set(members)
        records = [r for r in d["candidate_records"] if r["node_id"] in members_set]
        ids = [r["node_id"] for r in records]
        _, labels = blocks_for(records, row.estimator)
        truth = ids.index(row.true_parent_node_id)
        lo, hi = interval_for(labels, [truth])
        lo_rank[i], hi_rank[i] = lo, hi
        if lo != hi:
            intervals.append({"package": "primary", "pool_size": p, "chain": row.chain, **meta(d),
                              "stored_rank": row.true_location_rank, "rank_low": lo, "rank_high": hi})
            if lo <= 10:
                chosen = select(d, list(members))
                order = chosen.order_node_ids
                tied = [node for node in order if labels[ids.index(node)] == labels[truth] and node != row.true_parent_node_id]
                prefix, suffix = order[:lo - 1], order[hi:]
                first = prefix + [row.true_parent_node_id] + tied + suffix
                last = prefix + tied + [row.true_parent_node_id] + suffix
                for k in range(1, 11):
                    if lo <= k < hi and row.disposition == "ok":
                        burden_low[i, k - 1], burden_high[i, k - 1] = burden(first[:k]), burden(last[:k])
        if (i + 1) % 100000 == 0:
            print(f"Tie audit: primary slices {i + 1}/{len(slices)}", flush=True)
    changed, comparisons = [], []

    def compare(path: Path, keys: list[str], left: pd.DataFrame, right: pd.DataFrame, columns: list[str]):
        old = pd.read_csv(path)
        old_index = old.set_index(keys)
        left_index, right_index = left.set_index(keys), right.set_index(keys)
        for key, row in old_index.iterrows():
            if key not in left_index.index or key not in right_index.index:
                continue
            a, b = left_index.loc[key], right_index.loc[key]
            for column in columns:
                if column not in row or column not in a or column not in b:
                    continue
                stored, low, high = float(row[column]), float(a[column]), float(b[column])
                if not np.isfinite(stored) or not np.isfinite(low) or not np.isfinite(high):
                    continue
                entry = {"source": rel(path), "key": json.dumps(key if isinstance(key, tuple) else (key,)),
                         "column": column, "stored": stored, "rank_low_scenario": low, "rank_high_scenario": high,
                         "delta_to_low": low - stored, "delta_to_high": high - stored, "span": abs(high - low)}
                comparisons.append(entry)
                if low != stored or high != stored:
                    # Round-off at the last decimal is retained separately, not represented as a tie effect.
                    if max(abs(low - stored), abs(high - stored)) > 1e-12:
                        changed.append(entry)

    # Primary declared Top-k coverage and incident-pipe burden at k=1..10.
    h = slices.magnitude_fraction.isin(HEADLINE).to_numpy()
    endpoint_tables = []
    for rank, burdens in ((lo_rank, burden_low), (hi_rank, burden_high)):
        rows = []
        for k in range(1, 11):
            values = slices.loc[h, ["pool_size", "chain", "estimator"]].copy()
            values["coverage"] = ((rank[h] >= 1) & (rank[h] <= k) & slices.loc[h, "disposition"].eq("ok").to_numpy()).astype(float)
            values["burden_m"] = burdens[h, k - 1]
            means = values.groupby(["pool_size", "chain", "estimator"], dropna=False)[["coverage", "burden_m"]].mean().reset_index()
            for (p, estimator), group in means.groupby(["pool_size", "estimator"]):
                row = {"pool_size": p, "estimator": estimator, "k": k}
                for name in ("coverage", "burden_m"):
                    row[name] = group[name].mean()
                    row[name + "_p5"] = group[name].quantile(.05) if len(group) > 1 else np.nan
                    row[name + "_p95"] = group[name].quantile(.95) if len(group) > 1 else np.nan
                total = sum(length for _, _, length in edges)
                for suffix in ("", "_p5", "_p95"):
                    row["burden_fraction_of_network" + suffix] = row["burden_m" + suffix] / total
                rows.append(row)
        endpoint_tables.append(pd.DataFrame(rows))
    for name in ("set_coverage_burden.csv", "set_coverage_burden_curve.csv"):
        compare(PRIMARY / "06_tables" / name, ["pool_size", "estimator", "k"], *endpoint_tables,
                [c for c in endpoint_tables[0] if c.startswith(("coverage", "burden"))])
    # Blindspot rank summaries and rank-derived hypergeometric predictions.
    ranks_frames = []
    for ranks in (lo_rank, hi_rank):
        data = slices[h & slices.pool_size.eq(178).to_numpy()].copy()
        data["rank"] = ranks[h & slices.pool_size.eq(178).to_numpy()]
        rows = []
        for (estimator, node, sigma), group in data.groupby(["estimator", "true_parent_node_id", "sigma_mm"]):
            rows.append({"estimator": estimator, "true_parent_node_id": node, "sigma_mm": sigma,
                         "rank_median": group["rank"].median(), "rank_p25": group["rank"].quantile(.25),
                         "rank_p75": group["rank"].quantile(.75), "rank_p90": group["rank"].quantile(.90),
                         "top10": group["rank"].le(10).mean()})
        ranks_frames.append(pd.DataFrame(rows))
    compare(PRIMARY / "08_posthoc_blindspot/a3_truth_rank_p178.csv", ["estimator", "true_parent_node_id", "sigma_mm"],
            *ranks_frames, ["rank_median", "rank_p25", "rank_p75", "rank_p90", "top10"])
    from scipy.special import comb

    hypergeom_tables = []
    key_columns = ["estimator", "case_id", "sigma_mm", "replicate"]
    p9 = slices[slices.pool_size.eq(9)].set_index(key_columns)
    for ranks in (lo_rank, hi_rank):
        frame = slices[slices.pool_size.eq(178)].copy()
        frame["rank_endpoint"] = ranks[slices.pool_size.eq(178)]
        frame = frame.set_index(key_columns)
        hit9 = p9.correct.reindex(frame.index).astype(str).eq("True").to_numpy()
        beaters = np.where(hit9, frame.rank_endpoint.to_numpy() - 1, 0)
        rows = []
        for p in (20, 45, 90):
            prediction = np.where(hit9, comb(169 - beaters, p - 9) / comb(169, p - 9), 0.0)
            data = frame.reset_index().assign(prediction=prediction)
            for estimator in METHODS:
                for band, mask in (("headline", data.magnitude_fraction.isin(HEADLINE)),
                                   ("exploratory", data.magnitude_fraction.eq(.01))):
                    subset = data[mask & data.estimator.eq(estimator)]
                    observed = slices[slices.pool_size.eq(p) & slices.estimator.eq(estimator)
                                      & (slices.magnitude_fraction.isin(HEADLINE) if band == "headline"
                                         else slices.magnitude_fraction.eq(.01))]
                    predicted = subset.prediction.mean()
                    rows.append({"pool_size": p, "estimator": estimator, "magnitude_band": band,
                                 "predicted_top1_trial_mean": predicted,
                                 "abs_difference": abs(predicted - observed.correct.astype(str).eq("True").mean())})
        hypergeom_tables.append(pd.DataFrame(rows))
    compare(PRIMARY / "08_posthoc_blindspot/a2_hypergeometric_prediction.csv",
            ["pool_size", "estimator", "magnitude_band"], *hypergeom_tables,
            ["predicted_top1_trial_mean", "abs_difference"])
    # Survey-budget coverage under explicit truth-first/truth-last block orders.
    budget_frames = []
    for ranks, burdens in ((lo_rank, burden_low), (hi_rank, burden_high)):
        rows = []
        for budget in (150, 300, 500, 750, 1000, 1500):
            fits = burdens <= budget
            max_k = np.where(fits.any(axis=1), 10 - np.argmax(fits[:, ::-1], axis=1), 0)
            data = slices.loc[h, ["pool_size", "chain", "estimator"]].copy()
            data["coverage"] = (slices.loc[h, "disposition"].eq("ok").to_numpy()
                                & (ranks[h] >= 1) & (ranks[h] <= max_k[h])).astype(float)
            means = data.groupby(["pool_size", "chain", "estimator"], dropna=False).coverage.mean().reset_index()
            for (p, estimator), group in means.groupby(["pool_size", "estimator"]):
                rows.append({"pool_size": p, "estimator": estimator, "budget_m": budget, "mean": group.coverage.mean(),
                             "p5": group.coverage.quantile(.05), "p95": group.coverage.quantile(.95)})
        budget_frames.append(pd.DataFrame(rows))
    compare(PRIMARY / "08_posthoc_blindspot/a6_burden_matched_coverage.csv", ["budget_m", "pool_size", "estimator"],
            *budget_frames, ["mean", "p5", "p95"])
    # Follow-up summaries: the exact original location-bootstrap RNG path is replayed.
    original, new = original_nine_frame(), new_frame()
    combined = pd.concat([original, new], ignore_index=True)
    combined["is_sensor"] = combined.true_parent_node_id.isin(CONFIG.sensor_ids)
    follow_payloads = {trial_key(d): d for d in payloads(FOLLOWUP / "03_inference/candidate_records.jsonl")}
    low, high = [], []
    for row in combined.itertuples():
        key = row.case_id, float(row.sigma_mm), int(row.replicate), row.estimator
        d = inputs[key] if row.stratum == "O" else follow_payloads[key]
        records = d["candidate_records"]
        ids = [r["node_id"] for r in records]
        _, labels = blocks_for(records, row.estimator)
        members = [row.true_parent_node_id] if row.stratum == "O" else json.loads(row.boundary_set)
        a, b = interval_for(labels, [ids.index(node) for node in members])
        low.append(a)
        high.append(b)
        if a != b:
            intervals.append({"package": "followup", "pool_size": 178, "chain": "none", **meta(d),
                              "stored_rank": row.representative_rank, "rank_low": a, "rank_high": b,
                              "boundary_set": json.dumps(members)})
    descs, splits, conditions, locations, weighted = [], [], [], [], []
    for ranks in (low, high):
        data = combined.copy()
        data["representative_rank"] = ranks
        for k in KS:
            data[f"covered_k{k}"] = data.disposition.eq("ok") & data.representative_rank.le(k)
        desc = descriptive(data)
        descs.append(pd.DataFrame(desc))
        splits.append(pd.DataFrame(descriptive(data.assign(stratum=data.stratum + "_"
                                   + np.where(data.is_sensor, "sensor", "nonsensor")))))
        conditions.append(pd.DataFrame(by_condition(data)))
        locations.append(data.groupby(["stratum", "estimator", "true_parent_node_id"]).covered_k5.mean().reset_index())
        weighted.append(pd.DataFrame(weighted_summary(desc)))
    base = FOLLOWUP / "04_tables"
    rank_columns = [c for c in descs[0] if c.startswith("covered_k") or c == "representative_rank_median"]
    compare(base / "stratum_summary.csv", ["stratum", "estimator"], *descs, rank_columns)
    compare(base / "stratum_summary_by_sensor.csv", ["stratum", "estimator"], *splits, rank_columns)
    compare(base / "stratum_by_noise.csv", ["stratum", "estimator", "sigma_mm"], *conditions, ["covered_k5"])
    compare(base / "per_location.csv", ["stratum", "estimator", "true_parent_node_id"], *locations, ["covered_k5"])
    compare(base / "parent_uniform_weighted.csv", ["estimator"], *weighted, ["covered_k5"])
    pd.DataFrame(intervals).to_csv(out / "tie_trial_intervals.csv.gz", index=False, compression="gzip")
    pd.DataFrame(comparisons).to_csv(out / "tie_order_comparisons.csv", index=False)
    pd.DataFrame(changed).to_csv(out / "tie_order_audit.csv", index=False)
    write_json(out / "tie_audit_scope.json", {
        "changed_reported_cells": len(changed), "compared_cells": len(comparisons), "interval_trial_rows": len(intervals),
        "primary_slice_rows": len(slices), "followup_comparator_and_main_rows": len(combined),
        "rank_interval": "best boundary-member rank; for several members in earliest block high=end-members+1",
        "burden_scenarios": "move truth first/last in its block; preserve other members' stored order; not universal burden bounds",
        "unchanged_by_raw_tie_order": ["seeded point winners, point accuracy, distance and magnitude error", "structural metrics",
                                        "H1, H2, C1, C2, C3 and noise/state-diversity point accuracies"],
        "scope_notes": ["raw per-trial rank intervals retained separately; audit CSV identifies aggregate reported cells",
                        "GF1's recorded failed verdict and additive revised verdict remain unchanged",
                        "primary blindspot hypergeometric table's rank-dependent predictions are included"]})


def complete_from_retained(out: Path, source: Path):
    """Complete the original k1..20 brief without rewriting the retained attempt."""
    if out.exists():
        raise FileExistsError(f"New result package required: {out}")
    out.mkdir(parents=True)
    plan = {"evidence_status": POSTHOC, "source_package": rel(source),
            "purpose": "A3 k1..20, complete A5 source inventory, reviewed figure suite",
            "shortlist": "retained stored rank and both truth-block endpoints, k1..20",
            "new_inference": False, "new_acceptance_gates": False,
            "bootstrap": {"B": BOOTSTRAP_B, "seed": BOOTSTRAP_SEED,
                          "clustering": "state_id -> case_id -> (sigma_mm, replicate)"}}
    write_json(out / "analysis_plan.json", plan)
    raw_path = source / "shortlist_distance_trials.csv.gz"
    raw = pd.read_csv(raw_path)
    rows = []
    for estimator, group in raw.groupby("estimator", sort=False):
        weights = bootstrap_weights(group.reset_index(drop=True))
        for k in range(1, 21):
            array = np.column_stack([group.accepted_winner & group[column].le(k)
                                     for column in ("stored_rank", "rank_high", "rank_low")]).astype(float)
            with threadpool_limits(limits=1):
                ci = np.quantile(weights @ array, [.025, .975], axis=0)
            row = {"estimator": estimator, "k": k, "n": len(group), "evidence_status": POSTHOC}
            for j, end in enumerate(("value", "low", "high")):
                row[end] = array[:, j].mean()
                row[end + "_ci_low"], row[end + "_ci_high"] = ci[:, j]
            rows.append(row)
    pd.DataFrame(rows).to_csv(out / "shortlist_curve.csv", index=False)
    misses_path = PRIMARY / "08_posthoc_blindspot/a4_noiseless_misses_p178.csv"
    misses = pd.read_csv(misses_path)
    intervals = raw[raw.sigma_mm.eq(0)].set_index(["case_id", "estimator"])
    extra = []
    for row in misses.itertuples():
        bounds = intervals.loc[(row.case_id, row.estimator)]
        low, high, stored = float(bounds.rank_low), float(bounds.rank_high), float(row.true_location_rank)
        extra.append({"source": rel(misses_path), "key": json.dumps([row.case_id, row.estimator]),
                      "column": "true_location_rank", "stored": stored,
                      "rank_low_scenario": low, "rank_high_scenario": high,
                      "delta_to_low": low - stored, "delta_to_high": high - stored, "span": high - low})
    comparisons = pd.concat([pd.read_csv(source / "tie_order_comparisons.csv"), pd.DataFrame(extra)], ignore_index=True)
    changed = comparisons[(comparisons.delta_to_low.abs() > 1e-12) | (comparisons.delta_to_high.abs() > 1e-12)]
    comparisons.to_csv(out / "tie_order_comparisons.csv", index=False)
    changed.to_csv(out / "tie_order_audit.csv", index=False)
    inventory = []
    for root, directories in ((PRIMARY, ("06_tables", "08_posthoc_blindspot", "07_figures/posthoc_data")),
                              (FOLLOWUP, ("04_tables",))):
        for directory in directories:
            for path in sorted((root / directory).glob("*.csv")):
                columns = pd.read_csv(path, nrows=0).columns
                rank_columns = [c for c in columns if "rank" in c or "covered" in c or "coverage" in c]
                status = "audited aggregate or trial rank" if rank_columns else "no raw-rank-derived numeric columns"
                if path.name == "spatial_example_trial.csv":
                    # Both illustrated truths have singleton best blocks; top-k and burden are unaffected.
                    status = "two illustrated noiseless PN0019 trials; singleton truth block, unchanged"
                inventory.append({"path": rel(path), "sha256": sha256(path),
                                  "rank_columns": json.dumps(rank_columns), "audit_status": status})
    pd.DataFrame(inventory).to_csv(out / "tie_source_inventory.csv", index=False)
    scope = json.loads((source / "tie_audit_scope.json").read_text(encoding="utf-8"))
    scope.update(changed_reported_cells=len(changed), compared_cells=len(comparisons),
                 source_inventory="tie_source_inventory.csv",
                 state_diversity_scope="Forty-state point-accuracy results are unaffected. Raw rank_p9/rank_p178 "
                 "are not accompanied by full candidate scores and cannot be interval-audited without inference; "
                 "they are not used in the reported state-diversity claim.")
    write_json(out / "tie_audit_scope.json", scope)
    shutil.copy2(source / "acceptance.json", out / "acceptance.json")
    inputs = [source / "manifest.json", source / "analysis_plan.json", source / "acceptance.json", raw_path,
              source / "tie_order_comparisons.csv", source / "tie_audit_scope.json", misses_path]
    manifest = provenance(inputs, out / "analysis_plan.json")
    manifest.update(status="complete", source_package=rel(source), new_inference=False,
                    changed_reported_cells=len(changed), analysis_outputs_reused=True)
    (out / "README.md").write_text(
        "# Wrap-up completion and reviewed figures\n\nPost-hoc descriptive. Primary analyses and raw values remain in "
        f"`../{source.name}/`; no inference or gate change. This package completes the original A3 k1..20 requirement, "
        "adds the retained noiseless-miss ranks to A5, and indexes every reported rank-derived CSV source. "
        "`tie_order_audit.csv` is the exhaustive list of changed reported cells, including old value, both endpoints "
        "and signed changes. Burden values are explicit truth-first/last scenarios, not global tie-order extrema. "
        "Forty-state raw ranks have no retained full scores; their point-accuracy claim is unchanged.\n\n"
        "`figures/report/` and `figures/slides/` are the reviewed surfaces. Their separate manifests retain captions, "
        "data hashes, layout and uncertainty. The first map render in the source package is preserved as a layout "
        "attempt; use this suite. Every plotted value is read from retained files. No report or slide deck was supplied, "
        "so embedding at final placed size is not verified.\n", encoding="utf-8")
    manifest["output_sha256"] = {rel(p): sha256(p) for p in out.iterdir() if p.is_file() and p.name != "manifest.json"}
    write_json(out / "manifest.json", json_safe(manifest))
    print(f"Completion tables retained: {out}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--analytic-source", type=Path, help="Reuse immutable analytic raw values from an incomplete attempt")
    parser.add_argument("--complete-source", type=Path, help="Complete A3/A5 from a retained wrap-up package")
    args = parser.parse_args()
    if args.complete_source:
        complete_from_retained(args.out.resolve(), args.complete_source.resolve())
    else:
        run(args.out.resolve(), args.analytic_source.resolve() if args.analytic_source else None)
