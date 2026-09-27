"""Post-hoc blindspot analyses of the candidate-density Stage 2 records.

Everything here is POST-HOC. It reads the retained Stage 2 outputs, which had
already been seen, and writes only to
``results/candidate_density/candidate_density_20260921/08_posthoc_blindspot/``. Nothing is
re-solved or re-fitted: winners for new pools come from
``selection.select_from_records`` over the stored per-candidate records. G2
established that this rule equals a direct search.

Analyses:
  A1 primary-claim sensitivity to truth location (leave-one-out, sensor split)
  A2 monotonicity under nesting and a hypergeometric prediction of chain means
  A3 truth-rank distribution at P = 178
  A4 noiseless linear failures at P = 178
  A5 wrong-answer distance and within-distance accuracy by pool
  A6 coverage at a matched survey-length budget
  A7 structured pools: nearest-first, farthest-first, most-confusable-first
  A8 H2 at fixed pool size across chains
"""
from __future__ import annotations

import json
import time

import networkx as nx
import numpy as np
import pandas as pd
from network_design.localisation_validation import sha256_of
from research_pipeline import point_set_estimation as pse
from research_pipeline.hierarchical_bootstrap import paired_contrast_bootstrap
from research_pipeline.pilot_objectives import whiten_columns
from scipy import stats
from scipy.special import comb

from representation_study.arms import study_context
from representation_study.candidate_density.chains import build_chains
from representation_study.candidate_density.config import CD_CONFIG, canonical_pool
from representation_study.candidate_density.derive import (
    SEPARABILITY_NOISE_SD,
    ParentGeometry,
    macro_average,
    stream_payloads,
)
from representation_study.candidate_density.selection import select_from_records
from representation_study.candidate_density.stage1 import (
    POOL_A,
    code_provenance,
    package_versions,
    selection_kwargs,
    utc_now,
    write_csv,
    write_json,
)
from representation_study.config import CONFIG, ROOT
from representation_study.estimators import METHODS

BASE = CD_CONFIG.results_root
OUT = BASE / "08_posthoc_blindspot"
SLICES = BASE / "05_rung_slices/slices_long.csv.gz"
RECORDS = BASE / "04_inference_pool178/candidate_records.jsonl"
HEADLINE = (0.05, 0.1, 0.2)
SENSOR_TRUTHS = tuple(node for node in CD_CONFIG.truth_ids if node in set(CONFIG.sensor_ids))
STRUCTURED_SIZES = (20, 45, 90)
BUDGETS_M = (150, 300, 500, 750, 1000, 1500)
POSTHOC = "post-hoc: computed after the Stage 2 results had been seen"


def load_slices() -> pd.DataFrame:
    frame = pd.read_csv(SLICES)
    frame["chain"] = frame["chain"].astype(str)
    for column in [c for c in frame.columns if c.startswith("covered") or c == "correct"]:
        frame[column] = frame[column].astype(str).eq("True")
    frame["headline"] = frame["magnitude_fraction"].isin(HEADLINE)
    return frame


def claim_rows(frame: pd.DataFrame, locations: tuple[str, ...], label: str) -> list[dict]:
    headline = frame[frame["headline"] & frame["pool_size"].isin([9, 178]) & (frame["chain"] == "none")
                     & frame["true_parent_node_id"].isin(locations)].copy()
    headline["scenario_id"] = headline["case_id"]
    headline["replicate_id"] = headline["sigma_mm"].astype(str) + "_" + headline["replicate"].astype(str)
    headline["pool_label"] = headline["pool_size"].astype(str)
    headline["correct_value"] = headline["correct"].astype(float)
    rows = []
    for estimator in METHODS:
        subset = headline[headline["estimator"] == estimator]
        outcome = paired_contrast_bootstrap(subset, method_column="pool_label", method_a="178",
                                            method_b="9", value_column="correct_value")
        top9 = macro_average(subset[subset["pool_size"] == 9], "correct")
        top178 = macro_average(subset[subset["pool_size"] == 178], "correct")
        rows.append({"subset": label, "n_locations": len(locations), "estimator": estimator,
                     "top1_p9": top9, "top1_p178": top178, "macro_difference": top178 - top9,
                     "ci_low": outcome.ci_low, "ci_high": outcome.ci_high,
                     "verdict": "supported" if outcome.ci_high < -0.05 else
                     "equivalent" if -0.05 <= outcome.ci_low and outcome.ci_high <= 0.05 else "inconclusive"})
    return rows


def a1_location_sensitivity(frame: pd.DataFrame) -> list[dict]:
    truth = tuple(CD_CONFIG.truth_ids)
    rows = claim_rows(frame, truth, "all nine")
    for node in truth:
        rows += claim_rows(frame, tuple(n for n in truth if n != node), f"without {node}")
    rows += claim_rows(frame, tuple(n for n in truth if n not in ("PN0019", "PN0048")),
                       "without PN0019 and PN0048")
    rows += claim_rows(frame, tuple(n for n in truth if n not in SENSOR_TRUTHS), "non-sensor truths only")
    rows += claim_rows(frame, SENSOR_TRUTHS, "sensor-node truths only")
    return rows


def a2_monotonicity(frame: pd.DataFrame) -> tuple[dict, list[dict]]:
    key = ["estimator", "case_id", "sigma_mm", "replicate"]
    p9 = frame[frame["pool_size"] == 9].set_index(key)
    p178 = frame[frame["pool_size"] == 178].set_index(key)
    joined = p9.join(p178, lsuffix="_9", rsuffix="_178")
    gained = (~joined["correct_9"]) & joined["correct_178"]
    lost = joined["correct_9"] & (~joined["correct_178"])
    chain_rows = frame[frame["chain"] != "none"].set_index(["chain", "pool_size", *key])
    violations = {est: {"violations": 0, "tied": 0, "comparisons": 0} for est in METHODS}
    for chain in sorted(frame.loc[frame["chain"] != "none", "chain"].unique()):
        for small, large in ((9, 20), (20, 45), (45, 90), (90, 178)):
            a = (p9 if small == 9 else chain_rows.loc[(chain, small)])
            b = (p178 if large == 178 else chain_rows.loc[(chain, large)]).reindex(a.index)
            flip = (~a["correct"]) & b["correct"]
            tied = flip & ((a["tie_set_size"] > 1) | (b["tie_set_size"] > 1))
            for est in METHODS:
                mask = a.index.get_level_values("estimator") == est
                violations[est]["violations"] += int(flip[mask].sum())
                violations[est]["tied"] += int(tied[mask].sum())
                violations[est]["comparisons"] += int(mask.sum())
    summary = {
        "status": POSTHOC,
        "p9_to_p178": {"wrong_at_9_right_at_178": int(gained.sum()), "right_at_9_wrong_at_178": int(lost.sum()),
                       "trials": int(len(joined))},
        "nested_chain_violations": violations,
        "reading": ("With truth in every pool and pools nested, adding candidates can only turn a hit "
                    "into a miss, except through tie resolution. H1's direction was therefore "
                    "guaranteed by design; the confirmatory test measured its size."),
    }
    # Hypergeometric prediction: a trial correct at P = 9 stays correct at P iff
    # none of its (rank_178 - 1) non-truth beaters is among the P - 9 drawn.
    predictions = []
    beaters = (joined["true_location_rank_178"] - 1).where(joined["correct_9"], 0).astype(int)
    for size in STRUCTURED_SIZES:
        drawn = size - 9
        predicted = np.where(joined["correct_9"], comb(169 - beaters, drawn) / comb(169, drawn), 0.0)
        tmp = joined.assign(predicted=predicted, headline=joined["headline_9"])
        observed = frame[(frame["pool_size"] == size)]
        for est in METHODS:
            for band, is_headline in (("headline", True), ("exploratory", False)):
                p = tmp[(tmp.index.get_level_values("estimator") == est) & (tmp["headline"] == is_headline)]
                o = observed[(observed["estimator"] == est) & (observed["headline"] == is_headline)]
                predictions.append({"pool_size": size, "estimator": est, "magnitude_band": band,
                                    "predicted_top1_trial_mean": float(p["predicted"].mean()),
                                    "observed_top1_chain_mean": float(o["correct"].mean()),
                                    "abs_difference": abs(float(p["predicted"].mean()) - float(o["correct"].mean()))})
    return summary, predictions


def a3_rank_distribution(frame: pd.DataFrame) -> list[dict]:
    p178 = frame[(frame["pool_size"] == 178) & frame["headline"]]
    rows = []
    for (est, node, sigma), group in p178.groupby(["estimator", "true_parent_node_id", "sigma_mm"]):
        ranks = group["true_location_rank"].astype(float)
        rows.append({"estimator": est, "true_parent_node_id": node, "is_sensor": node in SENSOR_TRUTHS,
                     "sigma_mm": sigma, "n": len(group), "rank_median": ranks.median(),
                     "rank_p25": ranks.quantile(0.25), "rank_p75": ranks.quantile(0.75),
                     "rank_p90": ranks.quantile(0.9), "top1": float((ranks == 1).mean()),
                     "top10": float((ranks <= 10).mean())})
    return rows


def a4_noiseless_linear(frame: pd.DataFrame) -> tuple[list[dict], list[dict], list[dict]]:
    clean = frame[(frame["pool_size"] == 178) & frame["headline"] & (frame["sigma_mm"] == 0)]
    summary = (clean.groupby(["estimator", "magnitude_fraction"])["correct"].mean()
               .rename("top1").reset_index().to_dict("records"))
    by_location = (clean.groupby(["estimator", "true_parent_node_id"])["correct"].mean()
                   .rename("top1").reset_index().to_dict("records"))
    misses = clean[~clean["correct"]][["estimator", "case_id", "state_id", "magnitude_fraction",
                                       "true_parent_node_id", "predicted_parent_node_id",
                                       "true_location_rank", "tie_set_size", "graph_distance_m",
                                       "relative_magnitude_error"]]
    return summary, by_location, misses.to_dict("records")


def chain_mean(frame: pd.DataFrame, group: list[str], value_fn) -> pd.DataFrame:
    """Per chain first, then the mean and 5-95% band across chains."""
    per_chain = frame.groupby(["pool_size", "chain", *group]).apply(value_fn, include_groups=False)
    per_chain = per_chain.rename("value").reset_index()
    return (per_chain.groupby(["pool_size", *group])["value"]
            .agg(mean="mean", p5=lambda x: x.quantile(0.05), p95=lambda x: x.quantile(0.95))
            .reset_index())


def a5_distance(frame: pd.DataFrame) -> list[dict]:
    headline = frame[frame["headline"]].copy()
    headline["within_250m"] = headline["graph_distance_m"] <= 250
    headline["within_500m"] = headline["graph_distance_m"] <= 500
    out = []
    for name, fn in (
        ("top1", lambda g: g["correct"].mean()),
        ("within_250m", lambda g: g["within_250m"].mean()),
        ("within_500m", lambda g: g["within_500m"].mean()),
        ("wrong_answer_median_distance_m", lambda g: g.loc[~g["correct"], "graph_distance_m"].median()),
        ("wrong_answer_p25_distance_m", lambda g: g.loc[~g["correct"], "graph_distance_m"].quantile(0.25)),
        ("wrong_answer_share_to_other_truth_site",
         lambda g: g.loc[~g["correct"], "predicted_parent_node_id"].isin(CD_CONFIG.truth_ids).mean()),
    ):
        table = chain_mean(headline, ["estimator", "sigma_mm"], fn)
        table.insert(0, "metric", name)
        out += table.to_dict("records")
    return out


def a6_burden_matched(frame: pd.DataFrame) -> list[dict]:
    headline = frame[frame["headline"]].copy()
    burden = headline[[f"burden_k{k}_m" for k in range(1, 11)]].apply(pd.to_numeric, errors="coerce").to_numpy()
    rank = headline["true_location_rank"].to_numpy()
    failed = (headline["disposition"] != "ok").to_numpy()
    out = []
    for budget in BUDGETS_M:
        # Largest k whose top-k set fits the budget; covered iff truth rank <= that k.
        fits = np.where(np.isnan(burden), False, burden <= budget)
        k_max = np.where(fits.any(axis=1), 10 - np.argmax(fits[:, ::-1], axis=1), 0)
        headline[f"b{budget}"] = (~failed) & (rank >= 1) & (rank <= k_max)
        table = chain_mean(headline, ["estimator"], lambda g, c=f"b{budget}": g[c].mean())
        table.insert(0, "budget_m", budget)
        out += table.to_dict("records")
    return out


# --------------------------------------------------------------------------
# A7 structured pools and A8 fixed-P H2
# --------------------------------------------------------------------------
def separability_distances(pool: tuple[str, ...]) -> dict[int, np.ndarray]:
    tensor = np.load(POOL_A, mmap_mode="r", allow_pickle=False)
    out = {}
    for state in CONFIG.states:
        matrix = np.asarray(tensor[CONFIG.states.index(state)], dtype=float)
        whitened = whiten_columns(matrix, SEPARABILITY_NOISE_SD ** 2)
        out[state] = pse.separability_matrix(whitened, list(range(len(pool))))
    return out


def structured_pools(context, pool, distances) -> dict[tuple, tuple[str, ...]]:
    """(scheme, size, truth, state) -> ordered pool; always contains the truth nine."""
    graph = context.parent_graph
    truth = list(CD_CONFIG.truth_ids)
    others = [node for node in pool if node not in set(truth)]
    position = {node: index for index, node in enumerate(pool)}
    pools = {}
    for node in truth:
        metres = nx.single_source_dijkstra_path_length(graph, node, weight="weight")
        by_distance = sorted(others, key=lambda n: (metres[n], n))
        for state in CONFIG.states:
            sep = distances[state][position[node]]
            by_confusion = sorted(others, key=lambda n: (sep[position[n]], n))
            for size in STRUCTURED_SIZES:
                extra = size - 9
                for scheme, chosen in (("nearest_first", by_distance[:extra]),
                                       ("farthest_first", by_distance[-extra:]),
                                       ("most_confusable_first", by_confusion[:extra])):
                    members = set(truth) | set(chosen)
                    pools[(scheme, size, node, state)] = tuple(n for n in pool if n in members)
    return pools


def a7_structured(context, pool, distances, geometry) -> list[dict]:
    pools = structured_pools(context, pool, distances)
    rows = []
    for payload in stream_payloads(RECORDS):
        if payload["magnitude_fraction"] not in HEADLINE:
            continue
        node, state = payload["true_parent_node_id"], int(payload["state_id"])
        kwargs = selection_kwargs(payload, node)
        for scheme in ("nearest_first", "farthest_first", "most_confusable_first"):
            for size in STRUCTURED_SIZES:
                members = pools[(scheme, size, node, state)]
                selection = select_from_records(payload["candidate_records"], members,
                                                estimator=payload["estimator"], **kwargs)
                ok = selection.gate_passed
                rows.append({"scheme": scheme, "pool_size": size, "estimator": payload["estimator"],
                             "true_parent_node_id": node, "sigma_mm": payload["sigma_mm"],
                             "correct": ok and selection.winner_node_id == node,
                             "distance_m": geometry.distance_m(node, selection.winner_node_id) if ok else np.nan})
    frame = pd.DataFrame(rows)
    out = []
    for (scheme, size, est), group in frame.groupby(["scheme", "pool_size", "estimator"]):
        out.append({"scheme": scheme, "pool_size": size, "estimator": est,
                    "top1_macro": macro_average(group, "correct"),
                    "within_500m": float((group["distance_m"] <= 500).mean()),
                    "median_distance_m": float(group["distance_m"].median()),
                    "n_trials": len(group)})
    return out


def a8_fixed_pool_h2(context, pool, distances, frame: pd.DataFrame) -> list[dict]:
    chains, _ = build_chains(context)
    position = {node: index for index, node in enumerate(pool)}
    magnitudes = (frame[frame["headline"]][["state_id", "magnitude_fraction", "true_magnitude_m3s"]]
                  .drop_duplicates().groupby(["state_id", "magnitude_fraction"])["true_magnitude_m3s"].first())
    headline = frame[frame["headline"] & (frame["chain"] != "none")]
    accuracy = headline.groupby(["pool_size", "chain", "estimator", "true_parent_node_id"])["correct"].mean()
    rows = []
    for size in STRUCTURED_SIZES:
        sep_rows = []
        for chain, pools in chains.items():
            members = [position[n] for n in pools[size]]
            member_index = {n: i for i, n in enumerate(pools[size])}
            sizes = {n: [] for n in CD_CONFIG.truth_ids}
            for state in CONFIG.states:
                block = distances[state][np.ix_(members, members)]
                for fraction in HEADLINE:
                    mask = pse.separability_sets(block, float(magnitudes[(state, fraction)]), pse.SEPARABILITY_ALPHA)
                    for n in CD_CONFIG.truth_ids:
                        sizes[n].append(int(mask[member_index[n]].sum()))
            for n, values in sizes.items():
                sep_rows.append({"chain": str(chain), "true_parent_node_id": n, "sep": float(np.mean(values))})
        sep = pd.DataFrame(sep_rows)
        for est in METHODS:
            acc = accuracy.xs((size, est), level=("pool_size", "estimator")).rename("top1").reset_index()
            merged = sep.merge(acc, on=["chain", "true_parent_node_id"])
            # Within-location: centre both on each location's chain mean, so only
            # chain-to-chain membership variation at fixed P remains.
            centred = merged.assign(
                sep_c=merged["sep"] - merged.groupby("true_parent_node_id")["sep"].transform("mean"),
                top1_c=merged["top1"] - merged.groupby("true_parent_node_id")["top1"].transform("mean"))
            rho, p = stats.spearmanr(centred["sep_c"], centred["top1_c"])
            per_location = [stats.spearmanr(g["sep"], g["top1"])[0]
                            for _, g in merged.groupby("true_parent_node_id") if g["sep"].nunique() > 1]
            rows.append({"pool_size": size, "estimator": est, "n_points": len(merged),
                         "within_location_spearman_rho": float(rho), "p_value": float(p),
                         "median_per_location_rho": float(np.nanmedian(per_location)),
                         "locations_with_negative_rho": int(np.sum(np.asarray(per_location) < 0)),
                         "locations_tested": len(per_location)})
    return rows


def run() -> dict:
    started = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    frame = load_slices()
    context = study_context()
    pool = canonical_pool(context)
    geometry = ParentGeometry(context)
    write_csv(OUT / "a1_primary_claim_location_sensitivity.csv", a1_location_sensitivity(frame))
    mono, predictions = a2_monotonicity(frame)
    write_json(OUT / "a2_monotonicity.json", mono)
    write_csv(OUT / "a2_hypergeometric_prediction.csv", predictions)
    write_csv(OUT / "a3_truth_rank_p178.csv", a3_rank_distribution(frame))
    summary, by_location, misses = a4_noiseless_linear(frame)
    write_csv(OUT / "a4_noiseless_top1_p178_by_magnitude.csv", summary)
    write_csv(OUT / "a4_noiseless_top1_p178_by_location.csv", by_location)
    write_csv(OUT / "a4_noiseless_misses_p178.csv", misses)
    write_csv(OUT / "a5_distance_by_pool.csv", a5_distance(frame))
    write_csv(OUT / "a6_burden_matched_coverage.csv", a6_burden_matched(frame))
    distances = separability_distances(pool)
    write_csv(OUT / "a8_h2_fixed_pool.csv", a8_fixed_pool_h2(context, pool, distances, frame))
    write_csv(OUT / "a7_structured_pools.csv", a7_structured(context, pool, distances, geometry))
    inputs = [SLICES, RECORDS, POOL_A, BASE / "03_pilot/chains.json"]
    write_json(OUT / "manifest.json", {
        "schema_version": 1,
        "status": "complete",
        "evidence_status": POSTHOC,
        "purpose": "Blindspot analyses of retained Stage 2 records; no inference re-run",
        "generated_at": utc_now(),
        "wall_clock_seconds": time.perf_counter() - started,
        "code_provenance": code_provenance(),
        "package_versions": package_versions(),
        "input_sha256": {p.relative_to(ROOT).as_posix(): sha256_of(p) for p in inputs},
        "output_sha256": {p.name: sha256_of(p) for p in sorted(OUT.glob("*")) if p.name != "manifest.json"},
        "bootstrap": "paired_contrast_bootstrap defaults (B = 2000, seed 20260802), as the primary claim",
    })
    return {"outputs": sorted(p.name for p in OUT.glob("*"))}


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
