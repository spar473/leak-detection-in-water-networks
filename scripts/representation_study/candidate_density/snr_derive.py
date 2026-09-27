"""Stored-record SNR summaries and random177 density curves; no new inference."""
from __future__ import annotations

import argparse
import csv
import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

from representation_study.candidate_density.snr_detectability import DECLARATION, OUT
from representation_study.candidate_density.snr_inference import BASE, EVIDENCE, FRACTIONS, RETAINED, SIGMAS
from representation_study.candidate_density.wrapup_density import (
    KS,
    METHODS,
    METRICS,
    RandomPool,
    analytic_bounds,
    blocks_for,
    bootstrap_weights,
    graph_and_distances,
    json_safe,
    provenance,
    rel,
    sha256,
    write_json,
)
from representation_study.gates import require

BIN_EDGES = (0., .01, .02, .05, .1, .2, .5, 1., 2., 5., 10., 20., 50., 100., 200., 500., 1000., np.inf)


def bundles(out):
    for stage in ("02_g_anchor", "03_pilot/key_replay", "04_full"):
        with (out / stage / "trial_bundles.jsonl").open(encoding="utf-8") as handle:
            for line in handle:
                result = json.loads(line)
                require(result["passed"], "derive_only_passed_attempts")
                yield from result["bundles"]


def density_bounds(payload, distances, random):
    """Exact retained bounds, with explicit joint failure bounds if needed."""
    records = payload["candidate_records"]
    valid = np.array([bool(r["verified_gate_passed"]) for r in records])
    ids = [r["node_id"] for r in records]
    truth = ids.index(payload["true_parent_node_id"])
    _, blocks = blocks_for(records, payload["estimator"])
    if not np.any(~valid & (blocks <= blocks[truth])):
        return analytic_bounds(payload, distances, random, {ids[truth]}), "exact retained combinatorial tie bounds"
    # Some random pools can select an unacceptable non-winning P178 candidate.
    # Preserve zero-score failures; do not silently count those pools as correct.
    result = np.empty((178, 5, 2))
    fixed = np.arange(178) == truth
    order_valid_first = np.lexsort((np.arange(178), ~valid, blocks))
    order_invalid_first = np.lexsort((np.arange(178), valid, blocks))
    p_valid_low = random.within(order_invalid_first, fixed, valid)
    p_valid_high = random.within(order_valid_first, fixed, valid)
    before = int(np.count_nonzero(blocks < blocks[truth]))
    through = int(np.count_nonzero(blocks <= blocks[truth])) - 1
    for j, k in enumerate(KS):
        rank_low, rank_high = random.topk(k, through, 0), random.topk(k, before, 0)
        result[:, j, 0] = np.maximum(0, rank_low + p_valid_low - 1)
        result[:, j, 1] = np.minimum(rank_high, p_valid_high)
    success = valid & np.array([distances[node] <= 500 for node in ids])
    result[:, -1, 0] = random.within(np.lexsort((np.arange(178), success, blocks)), fixed, success)
    result[:, -1, 1] = random.within(np.lexsort((np.arange(178), ~success, blocks)), fixed, success)
    return result, "conservative Frechet joint gate/rank bounds; exact distance tie bounds"


def interval_summary(weights, data, values):
    """Joint state/case/condition resamples; missing support stays missing."""
    denominator = weights.sum(axis=1)
    supported = denominator > 0
    draws = weights[supported] @ values.reshape(len(data), -1)
    draws /= denominator[supported, None]
    ci = np.clip(np.quantile(draws, [.025, .975], axis=0).reshape(2, *values.shape[1:]), 0, 1)
    return values.mean(axis=0), ci, int(supported.sum())


def summaries(frame, values, group_columns, *, kind, density=False):
    output = []
    for key, group in frame.groupby(group_columns, sort=True, dropna=False):
        positions = group.index.to_numpy()
        # Apply the retained hierarchy within the displayed cell/bin, matching
        # the wrap-up's conditional summaries. Identical sorted keys and seed
        # pair the two estimators and all metrics/P values in that group.
        mean, ci, supported = interval_summary(bootstrap_weights(group), group, values[positions])
        keys = (key,) if not isinstance(key, tuple) else key
        metadata = dict(zip(group_columns, keys, strict=True))
        metadata.update(summary_type=kind, n_trials=len(group), n_sites=group.true_parent_node_id.nunique(),
                        n_states=group.state_id.nunique(), n_magnitudes=group.magnitude_fraction.nunique(),
                        n_failed_winners=int((~group.winner_gate_passed).sum()),
                        bootstrap_supported_draws=supported, bootstrap_missing_draws=2000 - supported)
        if "snr_bin" in group_columns:
            metadata.update(snr=float(np.exp(np.log(group.snr.to_numpy()).mean())),
                            snr_min=float(group.snr.min()), snr_max=float(group.snr.max()))
        points = range(178) if density else (None,)
        for p in points:
            for j, metric in enumerate(METRICS):
                point_mean, point_ci = (mean[p, j], ci[:, p, j]) if density else (mean[j], ci[:, j])
                row = {**metadata, "metric": metric}
                if density:
                    row.update(P=p + 1, pool_type="random177")
                    endings = ("low", "high")
                else:
                    endings = ("value", "low", "high")
                for end, label in enumerate(endings):
                    row[label] = float(point_mean[end])
                    row[f"{label}_ci_low"], row[f"{label}_ci_high"] = point_ci[:, end]
                output.append(row)
    return pd.DataFrame(output)


def run(out, expected_hash):
    require(sha256(DECLARATION) == expected_hash, "approved_SNR_declaration_hash")
    require(json.loads((out / "04_full/verdict.json").read_text())["passed"], "full-before-derivation")
    destination = out / "05_analysis"
    require(not destination.exists(), "new_derivation_package")
    destination.mkdir()
    plan = {"predeclaration_sha256": expected_hash, "input_role": "Parent only; primary exact truth comparison only",
            "bootstrap": ("2000, seed20260802, state -> case -> (sigma,repeat) within each displayed cell/bin; "
                          "paired across estimators/metrics/P within that group"),
            "fixed_snr_bin_edges": json_safe(BIN_EDGES), "noiseless": "separate; mathematical SNR infinity",
            "density": "truth plus P-1 of177, P1..178; exact tie bounds unless potentially winning invalid fit",
            "invalid_random_pool_winner": "zero; explicit conservative joint rank/gate bounds if needed",
            "conditional_summary": "same hierarchy within each displayed cell/bin; sorted keys and seed paired across methods/P",
            "empty_bootstrap_support": "missing, never zero; counts saved", "runtime_citable": False}
    write_json(destination / "analysis_plan.json", plan)
    sources = [out / phase / "trial_bundles.jsonl" for phase in ("02_g_anchor", "03_pilot/key_replay", "04_full")]
    comparison_sources = [BASE / "candidate_density_20260921/08_posthoc_blindspot" / name for name in
                          ("a4_noiseless_top1_p178_by_location.csv", "a4_noiseless_top1_p178_by_magnitude.csv")]
    manifest = provenance([DECLARATION, *sources, *comparison_sources], destination / "analysis_plan.json")
    manifest.update(source_sha256={rel(Path(__file__)): sha256(Path(__file__))},
                    evidence_status="approved prospective descriptive", status="running")
    write_json(destination / "manifest.json", manifest)
    rows = [b["row"] for b in bundles(out)]
    frame = pd.DataFrame(rows).sort_values(["case_id", "sigma_mm", "replicate", "estimator"]).reset_index(drop=True)
    unique = ["case_id", "sigma_mm", "replicate", "estimator"]
    require(len(frame) == 9504 and not frame.duplicated(unique).any(), "G-accounting-rows")
    require(frame.groupby("estimator").size().to_dict() == dict.fromkeys(METHODS, 4752), "G-accounting-estimators")
    require(int(frame.origin.eq("GF1-reused").sum()) == 324, "G-accounting-GF1-once")
    frame.loc[frame.noiseless, "snr"] = np.inf
    frame["snr_kind"] = np.where(frame.noiseless, "noiseless_infinity", "finite")
    finite = np.isfinite(frame.snr)
    frame["snr_bin"] = -1
    frame.loc[finite, "snr_bin"] = np.searchsorted(BIN_EDGES, frame.loc[finite, "snr"], side="right") - 1
    frame.to_csv(destination / "trial_rows.csv", index=False)
    indices, arrays, method_frames = {}, {}, {}
    reference = frame[frame.estimator.eq(METHODS[0])].reset_index(drop=True)
    for method in METHODS:
        block = frame[frame.estimator.eq(method)].reset_index(drop=True)
        require(block[["case_id", "sigma_mm", "replicate"]].equals(reference[["case_id", "sigma_mm", "replicate"]]),
                "paired-estimator-bootstrap-keys")
        method_frames[method] = block
        indices[method] = {(r.case_id, r.sigma_mm, r.replicate): i for i, r in block.iterrows()}
        arrays[method] = np.empty((4752, 178, 5, 2))
    first = next(bundles(out))["payload"]
    pool = [r["node_id"] for r in first["candidate_records"]]
    _, distances, _ = graph_and_distances(pool)
    random = RandomPool(177, 1)
    with np.load(EVIDENCE / "truth_observations.npz", allow_pickle=False) as source:
        bank_states = source["state_ids"].astype(int).tolist()
    endpoint_checks, signatures, noise_identities, raw_methods = [], {}, [], []
    with gzip.open(destination / "raw_random177.csv.gz", "wt", encoding="utf-8", newline="") as raw_handle, \
            gzip.open(destination / "candidate_records.csv.gz", "wt", encoding="utf-8", newline="") as cand_handle, \
            (destination / "candidate_records.jsonl").open("w", encoding="utf-8", newline="\n") as payload_handle:
        raw_writer = csv.writer(raw_handle)
        raw_writer.writerow([*unique, "magnitude_fraction", "state_id", "true_parent_node_id", "P", "metric", "low", "high", "bound_role"])
        candidate_writer = None
        for bundle in bundles(out):
            d, row = bundle["payload"], bundle["row"]
            method = d["estimator"]
            value, role = density_bounds(d, distances[d["true_parent_node_id"]], random)
            position = indices[method][(d["case_id"], d["sigma_mm"], d["replicate"])]
            arrays[method][position] = value
            _, winning_labels = blocks_for(d["candidate_records"], method)
            winning_distances = [distances[d["true_parent_node_id"]][r["node_id"]]
                                 if r["verified_gate_passed"] else np.inf
                                 for i, r in enumerate(d["candidate_records"]) if winning_labels[i] == 0]
            method_frames[method].loc[position, "winning_distance_low_m"] = min(winning_distances)
            method_frames[method].loc[position, "winning_distance_high_m"] = max(winning_distances)
            raw_methods.append(role)
            truth_record = next(r for r in d["candidate_records"] if r["node_id"] == d["true_parent_node_id"])
            truth_valid = bool(truth_record["verified_gate_passed"])
            expected_one = np.full((5, 2), float(truth_valid))
            expected_full = np.array([[row[m + "_low"], row[m + "_high"]] for m in METRICS])
            exact = role.startswith("exact")
            one_pass = bool(np.allclose(value[0], expected_one, rtol=0, atol=1e-12))
            full_pass = bool(np.allclose(value[-1], expected_full, rtol=0, atol=1e-12)) if exact else bool(
                np.all(value[-1, :, 0] <= expected_full[:, 0] + 1e-12) and
                np.all(value[-1, :, 1] >= expected_full[:, 1] - 1e-12))
            endpoint_checks.append({"case_id": d["case_id"], "sigma_mm": d["sigma_mm"], "replicate": d["replicate"],
                                    "estimator": method, "P1_passed": one_pass, "P178_passed": full_pass, "bound_role": role})
            require(one_pass and full_pass, "A1a-SNR-endpoint-exactness", case_id=d["case_id"], estimator=method)
            prefix = [d[c] for c in unique] + [d["magnitude_fraction"], d["state_id"], d["true_parent_node_id"]]
            raw_writer.writerows([*prefix, p + 1, metric, *value[p, j], role]
                                 for p in range(178) for j, metric in enumerate(METRICS))
            d["retained_source_trial_key"] = d["trial_key"] if d["origin"] == "GF1-reused" else None
            d["trial_key"] = [d["case_id"], d["sigma_mm"], d["replicate"], method]
            d["snr"] = row["snr"] if d["sigma_mm"] else "infinity"
            d.update(truth_arm="parent", inversion_arm="exact_reduced", grid_case_id=d["case_id"],
                     retained_source_case_id=d["case_id"] if d["origin"] == "GF1-reused" else None,
                     retained_noise_source_case_id=f"s{d['state_id']}_{d['true_parent_node_id']}_f{RETAINED[d['scenario_index'] % 3]:.2f}",
                     bank_state_position=bank_states.index(d["state_id"]))
            payload_handle.write(json.dumps(json_safe(d), allow_nan=False, separators=(",", ":")) + "\n")
            for record in d["candidate_records"]:
                position = record["candidate_position"]
                diagnostics = d.get("candidate_fit_diagnostics") or []
                verification = d.get("candidate_verification_diagnostics") or []
                fit = diagnostics[position] if position < len(diagnostics) else {}
                verify = verification[position] if position < len(verification) else {}
                for source_field in ("status", "message", "converged", "q_initial", "n_hydraulic_flag_failures",
                                     "n_hydraulic_residual_failures", "n_hydraulic_relative_failures",
                                     "max_hydraulic_residual", "final_hydraulic_residual", "final_solve_converged_by_residual"):
                    record["optimizer_" + source_field] = fit.get(source_field)
                record["optimizer_diagnostics_available"] = bool(fit)
                record["optimizer_diagnostics_missing_reason"] = ("" if fit else
                    "not applicable to linear estimator" if method == METHODS[0] else "retained GF1/pilot recorder omitted raw fields")
                record["verification_backend_converged"] = verify.get("converged")
                record["verification_backend_message"] = verify.get("message")
                candidate_row = {**dict(zip(unique, d["trial_key"], strict=True)), **record}
                if candidate_writer is None:
                    candidate_writer = csv.DictWriter(cand_handle, fieldnames=list(candidate_row))
                    candidate_writer.writeheader()
                candidate_writer.writerow(candidate_row)
            signature_key = f"{d['case_id']}|{d['solver_profile']}"
            signatures.setdefault(signature_key, {"case_id": d["case_id"], "profile": d["solver_profile"],
                                                  "signal_m": d["clean_signal_m"], "sha256": d["clean_signal_sha256"]})
            if method == METHODS[0]:
                noise_identities.append({"case_id": d["case_id"], "state_id": d["state_id"],
                                         "sigma_mm": d["sigma_mm"], "replicate": d["replicate"],
                                         "source_scenario": d["scenario_index"], "noise_sha256": d["noise_sha256"],
                                         "bank_state_position": d["bank_state_position"],
                                         "retained_noise_source_case_id": d["retained_noise_source_case_id"]})
    pd.DataFrame(endpoint_checks).to_csv(destination / "endpoint_checks.csv", index=False)
    pd.DataFrame(noise_identities).to_csv(destination / "noise_identities.csv", index=False)
    write_json(destination / "truth_signatures.json", signatures)
    cell_summaries, bin_summaries, collapse, density, ecdf = [], [], [], [], []
    with threadpool_limits(limits=1):
        for method in METHODS:
            block = method_frames[method]
            metrics = block[[m + suffix for m in METRICS for suffix in ("", "_low", "_high")]].to_numpy().reshape(4752, 5, 3)
            cells = summaries(block, metrics, ["magnitude_fraction", "sigma_mm"], kind="cell")
            cell_summaries.append(cells.assign(estimator=method))
            finite_positions = block.index[np.isfinite(block.snr)]
            supported = block.loc[finite_positions]
            bin_summaries.append(summaries(supported, metrics, ["snr_bin"], kind="pooled_snr").assign(estimator=method))
            collapse.append(summaries(supported, metrics, ["magnitude_fraction", "snr_bin"],
                                      kind="SNR-collapse").assign(estimator=method))
            density.append(summaries(block, arrays[method], ["magnitude_fraction", "sigma_mm"],
                                     kind="density_cell", density=True).assign(estimator=method))
            for magnitude in FRACTIONS:
                selected = block[block.magnitude_fraction.eq(magnitude)]
                for sigma in SIGMAS:
                    group = selected[selected.sigma_mm.eq(sigma)]
                    weights = bootstrap_weights(group)
                    errors = group.graph_distance_m.fillna(np.inf).to_numpy()
                    all_errors = np.r_[errors, group.winning_distance_low_m, group.winning_distance_high_m]
                    for distance in np.unique(np.r_[0, 100, 250, 500, all_errors[np.isfinite(all_errors)]]):
                        v = np.column_stack((errors <= distance, group.winning_distance_high_m <= distance,
                                             group.winning_distance_low_m <= distance)).astype(float)
                        mean, ci, count = interval_summary(weights, group, v)
                        ecdf_row = {"estimator": method, "magnitude_fraction": magnitude, "sigma_mm": sigma,
                                    "distance_m": distance, "n_trials": len(group), "bootstrap_supported_draws": count}
                        for j, end in enumerate(("value", "low", "high")):
                            ecdf_row.update({end: mean[j], end + "_ci_low": ci[0, j], end + "_ci_high": ci[1, j]})
                        ecdf.append(ecdf_row)
    pd.concat(cell_summaries).to_csv(destination / "accuracy_by_cell.csv", index=False)
    pd.concat(bin_summaries).to_csv(destination / "accuracy_by_snr.csv", index=False)
    pd.concat(collapse).to_csv(destination / "snr_collapse.csv", index=False)
    pd.concat(density).to_csv(destination / "density_curves.csv", index=False)
    pd.concat(cell_summaries).query("sigma_mm == 0").to_csv(destination / "noiseless_accuracy.csv", index=False)
    pd.concat([pd.read_csv(p).assign(source=rel(p), truth_arm="exact_reduced", pooled_into_Parent_curves=False)
               for p in comparison_sources], ignore_index=True).to_csv(destination / "primary_comparison_only.csv", index=False)
    pd.DataFrame(ecdf).to_csv(destination / "localisation_ecdf.csv", index=False)
    pd.concat(method_frames.values())[[*unique, "graph_distance_m", "winning_distance_low_m",
                                      "winning_distance_high_m", "winner_gate_passed"]].to_csv(
                                          destination / "distance_interval_trials.csv", index=False)
    frame[[*unique, "magnitude_fraction", "true_magnitude_m3s", "q_hat", "relative_magnitude_error",
           "winner_gate_passed", "origin"]].to_csv(destination / "magnitude_error_trials.csv", index=False)
    snr_summary = pd.concat(bin_summaries + collapse)
    readouts = []
    for (kind, method, magnitude), group in snr_summary[snr_summary.metric.eq("top1")].groupby(
            ["summary_type", "estimator", "magnitude_fraction"], dropna=False):
        for threshold in (.5, .9):
            reached = group[group.value.gt(threshold)].sort_values("snr_bin")
            readouts.append({"summary_type": kind, "estimator": method, "magnitude_fraction": magnitude,
                             "descriptive_level": threshold, "reached": bool(len(reached)),
                             "first_supported_bin": reached.iloc[0].to_dict() if len(reached) else None})
    write_json(destination / "descriptive_readouts.json", json_safe(readouts))
    write_json(destination / "bin_edges.json", {"edges": json_safe(BIN_EDGES), "last_upper_edge": "infinity",
                                               "noiseless_excluded": True})
    manifest.update(status="complete", rows=9504, full_candidate_records=1691712, reused_rows=324,
                    new_rows=9180, endpoint_checks=9504, conservative_joint_bound_rows=sum("Frechet" in r for r in raw_methods),
                    unique_physical_truth_cases=216, stored_solver_profile_signatures=len(signatures),
                    nonlinear_raw_optimizer_diagnostic_rows=4554*178,
                    nonlinear_retained_rows_without_raw_optimizer_diagnostics=198*178,
                    missing_raw_diagnostic_reason="GF1/pilot retained formats omit fields; no refits or invented statuses",
                    gates={"G-accounting": {"passed": True}, "A1a_endpoints": {"passed": True}})
    manifest["output_sha256"] = {rel(p): sha256(p) for p in destination.iterdir() if p.is_file() and p.name != "manifest.json"}
    write_json(destination / "manifest.json", json_safe(manifest))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--declaration-sha256", required=True)
    args = parser.parse_args()
    run(args.out.resolve(), args.declaration_sha256)
