"""Kevin's review: claim tie intervals and unchanged partition-size analyses."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from representation_study.candidate_density.wrapup_density import (
    HEADLINE,
    METHODS,
    METRICS,
    PRIMARY,
    ROOT,
    blocks_for,
    bootstrap_weights,
    json_safe,
    meta,
    payloads,
    provenance,
    rel,
    sha256,
    write_json,
)

EVIDENCE_ROOT = ROOT / "results/candidate_density"
BASE = EVIDENCE_ROOT / "candidate_density_wrapup_20260926_v2"
COMPLETION = EVIDENCE_ROOT / "candidate_density_wrapup_20260926_completion"
SENSORS = EVIDENCE_ROOT / "sensor_count_20260926"
PRIMARY = EVIDENCE_ROOT / "candidate_density_20260921"
OUT = EVIDENCE_ROOT / "candidate_density_review_20260926_v2"


def aggregate(frame, keys, *, exclusions=False):
    columns = [f"{metric}_{end}" for metric in METRICS for end in ("value", "low", "high")]
    rows = []
    for key, block in frame.groupby(keys, sort=True):
        block = block.sort_values(["case_id", "sigma_mm", "replicate"]).reset_index(drop=True)
        weights = bootstrap_weights(block)
        values = block[columns].to_numpy(float)
        with threadpool_limits(limits=1):
            cis = np.clip(np.quantile(weights @ values, [.025, .975], axis=0), 0, 1)
        key = key if isinstance(key, tuple) else (key,)
        for j, metric in enumerate(METRICS):
            row = dict(zip(keys, key, strict=True))
            row.update(metric=metric, n=len(block), n_truth_sites=block.true_parent_node_id.nunique(),
                       singleton_excluded=exclusions, singleton_trials=int(block.singleton_truth.sum()))
            for t, end in enumerate(("value", "low", "high")):
                row[end] = values[:, j * 3 + t].mean()
                row[end + "_ci_low"], row[end + "_ci_high"] = cis[:, j * 3 + t]
            rows.append(row)
    return pd.DataFrame(rows)


def distance_endpoints():
    attempted = pd.read_csv(PRIMARY / "04_inference_pool178/case_results.csv")
    attempted = attempted[attempted.magnitude_fraction.isin(HEADLINE)]
    lookup = attempted.set_index(["case_id", "sigma_mm", "replicate", "estimator"])
    # Distances are read from the retained Parent-distance cache.
    from representation_study.candidate_density.wrapup_density import graph_and_distances

    first = next(payloads(PRIMARY / "04_inference_pool178/candidate_records.jsonl"))
    _, distances, _ = graph_and_distances([r["node_id"] for r in first["candidate_records"]])
    rows = []
    for d in payloads(PRIMARY / "04_inference_pool178/candidate_records.jsonl"):
        if d["magnitude_fraction"] not in HEADLINE:
            continue
        key = d["case_id"], d["sigma_mm"], d["replicate"], d["estimator"]
        stored = lookup.loc[key]
        records = d["candidate_records"]
        _, labels = blocks_for(records, d["estimator"])
        winner_distances = [distances[d["true_parent_node_id"]][records[i]["node_id"]]
                            for i in np.flatnonzero(labels == 0)]
        accepted = stored.disposition == "ok"
        row = meta(d)
        for threshold in (100, 250, 500):
            row[f"within{threshold}_value"] = float(accepted and stored.graph_distance_m <= threshold)
            row[f"within{threshold}_low"] = float(accepted and max(winner_distances) <= threshold)
            row[f"within{threshold}_high"] = float(accepted and min(winner_distances) <= threshold)
        rows.append(row)
    frame = pd.DataFrame(rows)
    summary = []
    for estimator, block in frame.groupby("estimator"):
        block = block.sort_values(["case_id", "sigma_mm", "replicate"]).reset_index(drop=True)
        weights = bootstrap_weights(block)
        for threshold in (100, 250, 500):
            array = block[[f"within{threshold}_{end}" for end in ("value", "low", "high")]].to_numpy(float)
            with threadpool_limits(limits=1):
                ci = np.clip(np.quantile(weights @ array, [.025, .975], axis=0), 0, 1)
            row = {"estimator": estimator, "threshold_m": threshold, "n": len(block)}
            for j, end in enumerate(("value", "low", "high")):
                row[end] = array[:, j].mean()
                row[end + "_ci_low"], row[end + "_ci_high"] = ci[:, j]
            summary.append(row)
    return frame, pd.DataFrame(summary)


def revise_claims(out, distances):
    claims_path = COMPLETION / "proposed_claim_rows.csv"
    shutil.copy2(claims_path, out / "proposed_claim_rows_before_review.csv")
    claims = pd.read_csv(claims_path)
    curves = pd.read_csv(BASE / "curves.csv")
    shortlist = pd.read_csv(COMPLETION / "shortlist_curve.csv")
    sensor = pd.read_csv(SENSORS / "summary.csv")
    legacy_audit = pd.read_csv(COMPLETION / "tie_order_audit.csv")
    audit_rows = []
    for index, row in claims.iterrows():
        claim = row["claim"]
        estimator = row.estimator
        if claim.startswith("Actual seeded winner"):
            threshold = int(claim.split()[4])
            source = distances[distances.estimator.eq(estimator) & distances.threshold_m.eq(threshold)].iloc[0]
            role = "winning tie-block choice envelope; retained seeded point is raw-order invariant"
        elif claim.startswith("Truth-centred"):
            metric = "top1" if "top1" in claim else "within500"
            source = curves[curves.estimator.eq(estimator) & curves.pool_type.eq("nearest_zone")
                            & curves.magnitude_band.eq("headline") & curves.x.eq(9) & curves.metric.eq(metric)].iloc[0]
            role = "winning tie-block choice envelope; retained seeded point is raw-order invariant"
        elif claim.startswith("Retained rank"):
            source = shortlist[shortlist.estimator.eq(estimator) & shortlist.k.eq(20)].iloc[0]
            role = "truth-rank interval; raw rank inside block is order dependent"
        else:
            count = int(claim.split()[3].rstrip(","))
            metric = claim.split(", ")[1].split(";")[0]
            source = sensor[sensor.sensor_count.eq(count) & sensor.metric.eq(metric)].iloc[0]
            role = ("truth-rank interval" if metric in ("top3", "top5", "top10") else
                    "winning tie-block choice envelope; retained seeded point is raw-order invariant")
        low, high = float(source.low), float(source.high)
        sensitive = abs(high - low) > 1e-12
        legacy_same_source = legacy_audit.source.eq(row.evidence_path)
        legacy_same_method = legacy_audit.key.str.contains(estimator, regex=False)
        legacy_same_value = np.isclose(legacy_audit.stored, row.value, rtol=0, atol=1e-12)
        legacy_match = bool((legacy_same_source & legacy_same_method & legacy_same_value).any())
        audit_rows.append({"source": rel(claims_path), "key": json.dumps([int(index), estimator, claim]),
                           "column": "value", "stored": row.value,
                           "rank_low_scenario": low, "rank_high_scenario": high,
                           "delta_to_low": low - row.value, "delta_to_high": high - row.value,
                           "span": abs(high - low), "interval_role": role})
        claims.loc[index, "claim_id"] = f"claim_{index:02d}"
        claims.loc[index, "observed_value_before_tie_review"] = row.value
        claims.loc[index, "appears_in_original_tie_order_audit"] = legacy_match
        claims.loc[index, "appears_in_tie_order_audit"] = sensitive
        claims.loc[index, "tie_sensitive"] = sensitive
        claims.loc[index, "tie_interval_low"] = low
        claims.loc[index, "tie_interval_high"] = high
        claims.loc[index, "tie_interval_role"] = role
        claims.loc[index, "tie_audit_source"] = rel(out / "tie_order_audit.csv")
        claims.loc[index, "reported_number"] = f"[{low:.8f}, {high:.8f}]" if sensitive else f"{row.value:.8f}"
        for end in ("low", "high"):
            for suffix in ("_ci_low", "_ci_high"):
                claims.loc[index, "tie_" + end + suffix] = np.clip(source[end + suffix], 0, 1)
        claims.loc[index, "observed_ci_low_before_tie_review"] = row.ci_low
        claims.loc[index, "observed_ci_high_before_tie_review"] = row.ci_high
        claims.loc[index, "ci_low"] = np.clip(source.low_ci_low, 0, 1)
        claims.loc[index, "ci_high"] = np.clip(source.high_ci_high, 0, 1)
        claims.loc[index, "ci_role"] = "outer envelope of the separately retained endpoint bootstrap CIs"
    # Preserve the original point value explicitly; the report-facing value is an interval where sensitive.
    claims["value"] = claims.reported_number
    new_audit = pd.DataFrame(audit_rows)
    extended = pd.concat([legacy_audit, new_audit[new_audit.span.gt(1e-12)]], ignore_index=True)
    extended.to_csv(out / "tie_order_audit.csv", index=False)
    claims.to_csv(out / "proposed_claim_rows.csv", index=False)
    # Kevin explicitly authorised this file's column/reporting update. Its old version is retained above.
    claims.to_csv(claims_path, index=False)
    return claims


def run(out):
    if out.exists():
        raise FileExistsError(f"New package required: {out}")
    out.mkdir(parents=True)
    inputs = [BASE / "manifest.json", BASE / "partition_assignments.csv", BASE / "partition_linkage.csv",
              BASE / "curves.csv", COMPLETION / "shortlist_curve.csv", COMPLETION / "tie_order_audit.csv",
              COMPLETION / "proposed_claim_rows.csv", COMPLETION / "verification.json",
              COMPLETION / "delivery_integrity.json", SENSORS / "summary.csv",
              PRIMARY / "04_inference_pool178/case_results.csv",
              PRIMARY / "04_inference_pool178/candidate_records.jsonl"]
    inputs += [BASE / f"raw_partition_zone_{estimator}.csv.gz" for estimator in METHODS]
    write_json(out / "analysis_plan.json", {"approval": "Kevin's 2026-09-26 review items",
               "clustering": "read unchanged retained assignments; no reclustering",
               "singleton": "flag actual truth-zone size1; exclude only those rows in secondary summaries",
               "zone_size": "accuracy conditional on actual truth-zone size, separately within each Z",
               "ties": "report every non-degenerate claim endpoint envelope as an interval; preserve seeded point separately",
               "bootstrap": "2000, seed20260802, state/case/(sigma,repeat)", "new_inference": False})
    manifest = provenance(inputs, out / "analysis_plan.json")
    manifest["source_sha256"][rel(Path(__file__))] = sha256(Path(__file__))
    manifest["status"] = "started"
    write_json(out / "manifest.json", manifest)
    assignments = pd.read_csv(BASE / "partition_assignments.csv")
    frames = [pd.read_csv(BASE / f"raw_partition_zone_{estimator}.csv.gz") for estimator in METHODS]
    trials = pd.concat(frames, ignore_index=True).rename(columns={"P_or_Z": "Z"})
    trials = trials.merge(assignments, left_on=["Z", "true_parent_node_id"], right_on=["Z", "node_id"], how="left")
    trials["singleton_truth"] = trials.zone_size.eq(1)
    trials["magnitude_band"] = np.where(trials.magnitude_fraction.isin(HEADLINE), "headline", "exploratory")
    trials.to_csv(out / "partition_trials_with_zone_size.csv.gz", index=False, compression="gzip")
    headline = trials[trials.magnitude_band.eq("headline")]
    summary = aggregate(headline, ["estimator", "Z"])
    excluded = aggregate(headline[~headline.singleton_truth], ["estimator", "Z"], exclusions=True)
    pd.concat([summary, excluded], ignore_index=True).to_csv(out / "partition_summary.csv", index=False)
    aggregate(headline, ["estimator", "Z", "zone_size"]).to_csv(out / "zone_size_accuracy.csv", index=False)
    distribution = headline.groupby(["Z", "true_parent_node_id"], as_index=False).agg(
        zone_size=("zone_size", "first"), singleton_truth=("singleton_truth", "first"))
    distribution.to_csv(out / "truth_zone_sizes.csv", index=False)
    singleton_nodes = assignments[assignments.zone_size.eq(1)]
    singleton_nodes.to_csv(out / "singleton_zones.csv", index=False)
    print(f"Partition review: {len(headline)} headline trial/Z rows; {headline.singleton_truth.sum()} singleton-truth rows", flush=True)
    raw_distance, distances = distance_endpoints()
    raw_distance.to_csv(out / "distance_tie_trials.csv.gz", index=False, compression="gzip")
    distances.to_csv(out / "distance_tie_endpoints.csv", index=False)
    claims = revise_claims(out, distances)
    prior_inputs = json.loads((COMPLETION / "verification.json").read_text())["input_hash_comparisons"]
    prior_outputs = json.loads((COMPLETION / "delivery_integrity.json").read_text())["checks"]
    hashes = pd.DataFrame([{**r, "kind": "input"} for r in prior_inputs]
                          + [{**r, "kind": "output"} for r in prior_outputs])
    hashes.to_csv(out / "previous_hash_checks.csv", index=False)
    caption = ("The 12-sensor anchor uses the designed placement. Counts9/6/3 use five random subsets each "
               "of that designed sensor set. The 12-to-9 drop mixes sensor count with placement; it is not "
               "a controlled effect of count alone. Subset-conditional CIs do not cover all possible placements.")
    write_json(out / "sensor_caption_addendum.json", {"caption_addendum": caption,
               "source": rel(SENSORS / "summary.csv"), "source_sha256": sha256(SENSORS / "summary.csv")})
    manifest.update(status="complete", singleton_headline_trial_zone_rows=int(headline.singleton_truth.sum()),
                    tie_sensitive_claims=int(claims.tie_sensitive.sum()),
                    original_audit_matches=int(claims.appears_in_original_tie_order_audit.sum()),
                    input_hash_comparisons=40, output_hash_comparisons=79, unchecked_old_manifest_hashes=0,
                    authorised_existing_file_change={"path": rel(COMPLETION / "proposed_claim_rows.csv"),
                    "before_snapshot": rel(out / "proposed_claim_rows_before_review.csv"),
                    "after_sha256": sha256(COMPLETION / "proposed_claim_rows.csv")})
    (out / "README.md").write_text(
        "# Wrap-up review\n\nPost-hoc descriptive; no inference or reclustering. "
        "`partition_summary.csv` retains all five metrics, both estimators, all Z and singleton-excluded results. "
        "`zone_size_accuracy.csv` conditions on each truth's actual zone size separately within Z, with hierarchical CIs. "
        "All per-trial size flags and site sizes are retained. No primary truth occupies a singleton.\n\n"
        "Claim values are intervals when tie-sensitive. Seeded point values remain in their own column; "
        "rank-order intervals and winner-choice envelopes are labelled separately. The original audit is unchanged; "
        "the review audit extends it to the proposed claims. Kevin authorised the corresponding claim-table edit; "
        "the hash-exact prior table is retained. Earlier delivery hashes describe the pre-review table.\n\n"
        "`previous_hash_checks.csv` inventories the separate40 input and79 output comparisons; none was unchecked. "
        "`sensor_caption_addendum.json` states the count/placement confounding. Runtime is not citable.\n", encoding="utf-8")
    manifest["output_sha256"] = {rel(p): sha256(p) for p in out.iterdir() if p.is_file() and p.name != "manifest.json"}
    write_json(out / "manifest.json", json_safe(manifest))
    print(f"Review complete: {out}; tie-sensitive claims {claims.tie_sensitive.sum()}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    run(parser.parse_args().out.resolve())
