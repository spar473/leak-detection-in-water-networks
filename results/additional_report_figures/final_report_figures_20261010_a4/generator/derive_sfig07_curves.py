"""Derive the plotted values for sfig07_method_shortlist from retained rows only.

No hydraulic solve, estimator fit, bootstrap or tuning is run. Inputs:
  * historical n45 repaired route: scores.npy + 7 Oct common-seed order + locked trial index
  * Exact P=178 five-method evaluation (7 Oct): rankings.npy, scores.npy, observation_index.csv
  * SNR grid trial rows (nonlinear one-sparse truth-rank intervals and seeded Top-k)
  * n45 pipes.csv and Parent parent_pipes.csv for the incident-pipe burden proxy
Sparse estimators (LASSO, NNLS/BVLS) return only their active support: positions beyond the
support are seeded tie-fill among zero coefficients and are NOT counted (shortlist = first
min(k, support) locations). Retained tie-fill Top-k is kept in a separate column.
Usage: python derive_sfig07_curves.py <repo_root> <out_dir>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
F7 = ROOT / "results/final_report_figures_20261007_v1"
METHODS = ["nearest_signature", "ridge", "lasso", "nnls_bvls", "oracle_ml"]
SPARSE = {"lasso", "nnls_bvls"}


def incidence(src, dst, nodes):
    ix = {n: i for i, n in enumerate(nodes)}
    m = np.zeros((len(nodes), len(src)), bool)
    for j, (a, b) in enumerate(zip(src, dst)):
        m[ix[a], j] = m[ix[b], j] = True
    return m, ix


def curves(scope, pos, order_nodes, inc, lengths, sup, K):
    n = len(pos)
    cum = np.logical_or.accumulate(inc[order_nodes[:, :K]], axis=1)
    bur = (cum * lengths).sum(2)
    rows = []
    for k in range(1, K + 1):
        kk = np.minimum(k, sup)
        hit = pos < kk
        b = np.where(kk > 0, bur[np.arange(n), np.maximum(kk, 1) - 1], 0.0)
        rows.append(dict(k=k, n=n, hits=int(hit.sum()), coverage=hit.mean(),
                         mean_returned=kk.mean(), mean_burden_m=b.mean(),
                         retained_topk_hits_incl_tiefill=int((pos < k).sum()),
                         retained_mean_burden_m=bur[:, k - 1].mean()))
    return rows


out = []
# ---------------- historical n45 (44 eligible junctions) ----------------
pipes = pd.read_csv(ROOT / "data/current/titahi_bay_gloaming_hill_n45_sensors12/pipes.csv")
inc45, ix45 = incidence(pipes.source, pipes.target, list(range(45)))
S45 = np.load(ROOT / "results/workstreams/point_vs_set_estimation_v1_repaired/"
              "titahi_bay_gloaming_hill_n45_sensors12__repaired/scores.npy", mmap_mode="r")
li = pd.read_csv(F7 / "computations/historical_45/locked_trial_index.csv.gz")
order45 = np.load(F7 / "computations/historical_45/repair_common_seed_order.npy")
pos45 = (order45 == li.true_column.values[:, None]).argmax(1)
assert (order45[np.arange(len(li)), pos45] == li.true_column.values).all()
for m in METHODS:
    idx = np.where(li.method.values == m)[0]
    if m in SPARSE:
        s = np.asarray(S45[li.row_index.values[idx]], dtype=float)
        sup = (s > (64 * np.finfo(np.float32).eps * np.abs(s).max(1))[:, None]).sum(1)
    else:
        sup = np.full(len(idx), 44)
    nodes = order45[idx, :44].astype(int) + 1  # column c <-> junction N(c+1); node 0 is the source
    for r in curves("historical_n45", pos45[idx], nodes, inc45, pipes.length_m.values, sup, 44):
        out.append(dict(scope="historical_n45", method=m, **r))

# ---------------- Exact P=178 ----------------
cfg = json.load(open(F7 / "computations/shortlist_179/run_config.json"))
pool = cfg["search_pool"]
pp = pd.read_csv(ROOT / "data/network_design/titahi_bay_gloaming_hill/parent/parent_pipes.csv")
nodesP = sorted(set(pp.from_parent_node_id) | set(pp.to_parent_node_id))
incP, ixP = incidence(pp.from_parent_node_id, pp.to_parent_node_id, nodesP)
poolrows = np.array([ixP[p] for p in pool])
rk = np.load(F7 / "computations/shortlist_179/rankings.npy")
sc = np.load(F7 / "computations/shortlist_179/scores.npy")
ob = pd.read_csv(F7 / "computations/shortlist_179/observation_index.csv")
assert all(pool[c] == t for c, t in zip(ob.true_column, ob.truth_id))
tc = ob.true_column.values
for mi, m in enumerate(METHODS):
    pos = np.array([np.where(rk[mi, i] == tc[i])[0][0] for i in range(len(ob))])
    if m in SPARSE:
        s = sc[mi]
        sup = (s > (64 * np.finfo(float).eps * np.abs(s).max(1))[:, None]).sum(1)
    else:
        sup = np.full(len(ob), 178)
    for r in curves("exact_p178", pos, poolrows[rk[mi].astype(int)], incP, pp.length_m.values, sup, 178):
        out.append(dict(scope="exact_p178", method=m, **r))
cur = pd.DataFrame(out)
cur.to_csv(OUT / "sfig07_method_shortlist_curves.csv", index=False)

# ---------------- nonlinear one-sparse (same 243 observations) ----------------
t = pd.read_csv(ROOT / "results/candidate_density/snr_detectability_20260926_v2/05_analysis/trial_rows.csv")
t = t[t.sigma_mm == 0.1]
key = ob[["case_id", "replicate", "noise_sha256"]]
rows = []
for est in ["nonlinear_one_sparse", "linear_nearest_signature"]:
    e = key.merge(t[t.estimator == est], on=["case_id", "replicate"], how="left", suffixes=("", "_snr"))
    assert len(e) == 243 and (e.noise_sha256 == e.noise_sha256_snr).all(), est
    for k in [1, 3, 5, 10]:
        assert (e[f"top{k}_low"] == (e.truth_rank_high <= k)).all()
        assert (e[f"top{k}_high"] == (e.truth_rank_low <= k)).all()
    for k in range(1, 179):
        d = dict(estimator=est, k=k, n=243,
                 hits_tie_low=int((e.truth_rank_high <= k).sum()),
                 hits_tie_high=int((e.truth_rank_low <= k).sum()))
        if k in (1, 3, 5, 10):
            d["seeded_hits"] = int(e[f"top{k}"].sum())
        rows.append(d)
pd.DataFrame(rows).to_csv(OUT / "sfig07_snr_grid_rank_intervals.csv", index=False)
print("written", OUT)
