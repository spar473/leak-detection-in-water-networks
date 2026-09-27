"""Authorised linear sensor-count sweep, reusing Parent truth and sensitivities.

No hydraulic solve is run. The 12-sensor anchor and five seeded distinct subsets
at each of 9/6/3 sensors use the same retained Parent observations and noise.
Existing evidence is read-only. CIs condition on the five sampled subsets.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
from network_design import localisation_validation as lv
from network_design.build_localisation_validation import SCORE_CONFIG
from research_pipeline import nonlinear_estimation as nle
from threadpoolctl import threadpool_limits

from representation_study.arms import Case
from representation_study.candidate_density.wrapup_density import (
    FOLLOWUP,
    HEADLINE,
    METHODS,
    METRICS,
    PRIMARY,
    ROOT,
    blocks_for,
    bootstrap_weights,
    deterministic_values,
    graph_and_distances,
    json_safe,
    payloads,
    provenance,
    rel,
    sha256,
    write_json,
)
from representation_study.config import CONFIG
from representation_study.estimators import linear_priority_key
from representation_study.noise import array_hash

OUT = ROOT / "results/candidate_density/sensor_count_20260926"
SEED = 20260926
TRUTH_ROOT = ROOT / "data/network_design/titahi_bay_gloaming_hill/localisation_validation"


def run(out: Path, stage1: Path):
    verdict = json.loads((stage1 / "acceptance.json").read_text(encoding="utf-8"))
    if not all(value["passed"] for value in verdict.values()):
        raise RuntimeError("Stage 1's approved gates failed; no sensor sweep is authorised to continue")
    if json.loads((stage1 / "manifest.json").read_text(encoding="utf-8"))["status"] != "complete":
        raise RuntimeError("Complete Stage 1 before starting the sensor-count sweep")
    if out.exists():
        raise FileExistsError(f"New result package required: {out}")
    out.mkdir(parents=True)
    rng = np.random.default_rng(SEED)
    subsets = [(12, 0, tuple(range(12)))]
    for count in (9, 6, 3):
        choices = list(itertools.combinations(range(12), count))
        subsets.extend((count, i, choices[int(index)]) for i, index in enumerate(rng.choice(len(choices), 5, replace=False)))
    plan = {"approval": "Kevin's superseding Stage 0 approval, 2026-09-26, Stage 4 go after Stage 1",
            "sensor_counts": [12, 9, 6, 3], "subsets_each_non_anchor": 5, "seed": SEED,
            "sampling": "enumerate sensor-index combinations in canonical sensor order; select five without replacement, counts 9/6/3",
            "truth": "retained Parent clean_residuals, original nine, states195/34/114, magnitudes5/10/20%",
            "inversion": "exact_reduced, P178; row slices of retained 3x12x178 sensitivity tensor",
            "noise": "retained 0.1mm bank, replicates0/1/2, same noise rows projected into each subset",
            "metrics": list(METRICS), "bootstrap": "density hierarchical bootstrap, B2000 seed20260802, state/case/condition",
            "CI_scope": "conditional on these five subsets; common trial resamples, then mean over subsets",
            "anchor": "12 sensors calculated under the identical retained-Parent-truth path; GF1 replicate0 compared diagnostically",
            "hydraulic_solves": 0, "runtime_citable": False, "evidence_status": "post-hoc descriptive sensor-count characterisation"}
    write_json(out / "analysis_plan.json", plan)
    inputs = [TRUTH_ROOT / "truth_observations.npz", TRUTH_ROOT / "noise_realizations.npy",
              PRIMARY / "04_inference_pool178/candidate_records.jsonl",
              PRIMARY / "01_sensitivity_pool178/A_pool178.npy", PRIMARY / "01_sensitivity_pool178/candidate_columns.csv",
              FOLLOWUP / "02_gf1_anchor/candidate_records.jsonl", FOLLOWUP / "02_gf1_anchor/trial_rows.csv",
              stage1 / "manifest.json", stage1 / "analysis_plan.json", ROOT / "docs/CANDIDATE_DENSITY_PREDECLARATION.md",
              ROOT / "docs/CANDIDATE_DENSITY_FOLLOWUP_PREDECLARATION.md"]
    manifest = provenance(inputs, out / "analysis_plan.json")
    manifest["source_sha256"][rel(Path(__file__))] = sha256(Path(__file__))
    manifest["status"] = "started"
    write_json(out / "manifest.json", manifest)
    pd.DataFrame([{"sensor_count": count, "subset": subset, "sensor_indices": json.dumps(indices),
                   "sensor_node_ids": json.dumps([CONFIG.sensor_ids[j] for j in indices])}
                  for count, subset, indices in subsets]).to_csv(out / "subsets.csv", index=False)
    first = next(payloads(PRIMARY / "04_inference_pool178/candidate_records.jsonl"))
    pool = [r["node_id"] for r in first["candidate_records"]]
    _, distances, _ = graph_and_distances(pool)
    tensor = np.load(PRIMARY / "01_sensitivity_pool178/A_pool178.npy", allow_pickle=False)
    bank = np.load(TRUTH_ROOT / "noise_realizations.npy", mmap_mode="r", allow_pickle=False)
    with np.load(TRUTH_ROOT / "truth_observations.npz", allow_pickle=False) as archive:
        clean = archive["clean_residuals"]
        magnitudes = archive["magnitudes"]
        states = archive["state_ids"].astype(int).tolist()
    rows, records_out = [], out / "candidate_records.csv.gz"
    fields = ["case_id", "state_id", "sigma_mm", "replicate", "magnitude_fraction", "sensor_count", "subset",
              "candidate_position", "node_id", "score", "q_hat", "objective", "tie_block", "rank"]
    with gzip.open(records_out, "wt", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(fields)
        for count, subset, sensor_indices in subsets:
            indices = np.array(sensor_indices)
            for state_position, state in enumerate(CONFIG.states):
                original_position = states.index(state)
                matrix = np.asarray(tensor[state_position, indices, :], dtype=float)
                for site, node in enumerate(CONFIG.candidate_ids):
                    for magnitude_index, fraction in enumerate(HEADLINE):
                        scenario = site * 3 + magnitude_index
                        case = Case(state, original_position, node, site, fraction, scenario)
                        q_true = float(magnitudes[original_position, scenario])
                        signal = clean[original_position, scenario, indices]
                        for replicate in range(3):
                            noise = np.asarray(bank[original_position, replicate, scenario, indices], dtype=float)
                            observation = signal + noise
                            with threadpool_limits(limits=1):
                                score, _ = lv.score_estimator("nearest_signature", matrix, observation[None, :], SCORE_CONFIG, None)
                                q_hat = nle.linear_start_magnitudes(matrix, observation)
                            residual = observation[:, None] - matrix * q_hat[None, :]
                            objectives = (residual * residual).sum(axis=0)
                            key = int(linear_priority_key(case, .1, replicate)[0])
                            records = [{"node_id": candidate, "score": float(score[0, j]), "q_hat": float(q_hat[j]),
                                        "objective": float(objectives[j]), "verified_gate_passed": True}
                                       for j, candidate in enumerate(pool)]
                            d = {"case_id": case.case_id, "state_id": state, "sigma_mm": .1, "replicate": replicate,
                                 "magnitude_fraction": fraction, "estimator": METHODS[0], "true_parent_node_id": node,
                                 "candidate_records": records, "tie_priority_key": key}
                            values, passed, lo, hi = deterministic_values(d, pool, distances[node])
                            priorities = lv.tie_priorities(np.array([key], dtype=np.uint64), 178, CONFIG.linear_tie_seed)
                            order, _, _ = lv.tolerance_rank_order(score, priorities)
                            winner = int(order[0, 0])
                            ranks = np.empty(178, int)
                            ranks[order[0]] = np.arange(1, 179)
                            _, labels = blocks_for(records, METHODS[0])
                            for j, candidate in enumerate(pool):
                                writer.writerow([case.case_id, state, .1, replicate, fraction, count, subset, j, candidate,
                                                 score[0, j], q_hat[j], objectives[j], labels[j], ranks[j]])
                            row = {k: d[k] for k in ("case_id", "state_id", "sigma_mm", "replicate", "magnitude_fraction",
                                                     "estimator", "true_parent_node_id")}
                            row.update(sensor_count=count, subset=subset, winner=pool[winner],
                                       winner_q_hat=q_hat[winner], true_magnitude_m3s=q_true,
                                       relative_magnitude_error=abs(q_hat[winner] - q_true) / q_true,
                                       winner_distance_m=distances[node][pool[winner]],
                                       noise_sha256=array_hash(noise), clean_sha256=array_hash(signal),
                                       accepted=passed, rank_low=lo, rank_high=hi, stored_rank=int(ranks[pool.index(node)]))
                            row.update({f"{metric}_{end}": values[j, t] for j, metric in enumerate(METRICS)
                                        for t, end in enumerate(("value", "low", "high"))})
                            rows.append(row)
            print(f"Sensor count {count}, subset {subset}: retained 243 trials", flush=True)
    trials = pd.DataFrame(rows)
    trials.to_csv(out / "trial_rows.csv", index=False)
    summary, subset_summary = [], []
    for count, group in trials.groupby("sensor_count"):
        keys = ["case_id", "state_id", "sigma_mm", "replicate", "estimator", "true_parent_node_id", "magnitude_fraction"]
        columns = [f"{metric}_{end}" for metric in METRICS for end in ("value", "low", "high")]
        average = group.groupby(keys, as_index=False)[columns].mean()
        weights = bootstrap_weights(average)
        array = average[columns].to_numpy()
        intervals = np.quantile(weights @ array, [.025, .975], axis=0)
        for j, metric in enumerate(METRICS):
            row = {"sensor_count": count, "metric": metric, "n_subsets": group.subset.nunique(),
                   "trials_per_subset": 243, "total_trials": len(group)}
            for t, end in enumerate(("value", "low", "high")):
                row[end] = array[:, j * 3 + t].mean()
                row[end + "_ci_low"], row[end + "_ci_high"] = intervals[0, j * 3 + t], intervals[1, j * 3 + t]
            summary.append(row)
        for subset, sub in group.groupby("subset"):
            for metric in METRICS:
                subset_summary.append({"sensor_count": count, "subset": subset, "metric": metric,
                                       "value": sub[f"{metric}_value"].mean(), "n": len(sub)})
    pd.DataFrame(summary).to_csv(out / "summary.csv", index=False)
    pd.DataFrame(subset_summary).to_csv(out / "subset_summary.csv", index=False)
    anchor = pd.read_csv(FOLLOWUP / "02_gf1_anchor/trial_rows.csv")
    anchor = anchor[anchor.estimator.eq(METHODS[0]) & anchor.sigma_mm.eq(.1)]
    joined = trials[trials.sensor_count.eq(12) & trials.replicate.eq(0)].merge(anchor,
                on=["case_id", "state_id", "sigma_mm", "replicate", "estimator"], suffixes=("", "_gf1"))
    comparison = {"role": "diagnostic; does not introduce a new acceptance gate", "comparisons": len(joined),
                  "prediction_mismatches": int(joined.winner.ne(joined.predicted_parent_node_id).sum()),
                  "rank_mismatches": int(joined.stored_rank.ne(joined.true_location_rank).sum()),
                  "truth_source": "retained Parent truth_observations.npz; all subsets share it"}
    write_json(out / "anchor_comparison.json", comparison)
    manifest.update(status="complete", attempted_trials=len(trials), accepted_trials=int(trials.accepted.sum()),
                    failed_trials=int((~trials.accepted).sum()), candidate_records=len(trials) * 178,
                    anchor_comparison=comparison, subset_seed=SEED, hydraulic_solves=0,
                    sensitivity_rebuilds=0, truth_arm="Parent", inference_arm="exact_reduced")
    (out / "README.md").write_text(
        "# Sensor-count characterisation, 2026-09-26\n\nPost-hoc descriptive. Linear only, P178, Parent retained truth, "
        "three states, nine primary truths, three headline magnitudes, current sigma0.1mm, three repeats. "
        "Five distinct seeded subsets each at 9/6/3 sensors, 12-sensor anchor. No hydraulic solve or sensitivity build.\n\n"
        "`analysis_plan.json`, `subsets.csv`, `trial_rows.csv`, `candidate_records.csv.gz`, `summary.csv` and "
        "`subset_summary.csv` retain the full design and outputs. `anchor_comparison.json` compares GF1 diagnostically. "
        "CIs are the density hierarchical bootstrap (2000, seed20260802, state/case/condition), conditional on sampled subsets. "
        "Subset spread is displayed separately; CIs do not claim uncertainty over all possible placements. "
        "Every trial stays in the denominator. Runtime is not citable.\n", encoding="utf-8")
    manifest["output_sha256"] = {rel(p): sha256(p) for p in out.rglob("*") if p.is_file() and p.name != "manifest.json"}
    write_json(out / "manifest.json", json_safe(manifest))


def panel_sensor(axis, evidence, *, surface):
    """Mean accuracy with retained subset points and conditional trial CIs."""
    from representation_study.candidate_density.wrapup_figures import METRIC_STYLE, axis_probability, metrics_for

    for metric in metrics_for(surface):
        colour, dash, label = METRIC_STYLE[metric]
        means = evidence["summary"][evidence["summary"].metric.eq(metric)].sort_values("sensor_count")
        subsets = evidence["subsets"][evidence["subsets"].metric.eq(metric)]
        axis.scatter(subsets.sensor_count, subsets.value, color=colour, marker="o", s=14 if surface == "report" else 30,
                     alpha=.4, edgecolor=colour, linewidth=.4, zorder=2)
        axis.fill_between(means.sensor_count, means.value_ci_low, means.value_ci_high, color=colour, alpha=.09, linewidth=0)
        axis.plot(means.sensor_count, means.value, color=colour, linestyle=dash, label=label, marker="o",
                  markersize=4 if surface == "report" else 6, zorder=3)
    axis.set_xticks(evidence["summary"].sensor_count.unique())
    axis.set_xlim(2.5, 12.5)
    axis.set_xlabel("Number of sensors")
    axis.set_ylabel("Accuracy")
    axis_probability(axis, surface=surface)


def build_sensor(evidence, surface):
    import matplotlib.pyplot as plt

    from representation_study.candidate_density.wrapup_figures import CANVAS

    figure, axis = plt.subplots(figsize=CANVAS[surface])
    panel_sensor(axis, evidence, surface=surface)
    return figure, axis


SURFACE_BUILDERS = {surface: build_sensor for surface in ("report", "slides")}


def build_manifest(out, surface, outputs):
    from representation_study.candidate_density.wrapup_figures import CANVAS, STYLE

    return {"surface": surface, "evidence_status": "post-hoc descriptive", "STYLE": STYLE,
            "analysis_manifest_sha256": sha256(out / "manifest.json"),
            "source_sha256": {rel(out / filename): sha256(out / filename)
                              for filename in ("summary.csv", "subset_summary.csv", "subsets.csv")},
            "generator": {"path": rel(Path(__file__)), "sha256": sha256(Path(__file__))},
            "nominal_figure_inches": CANVAS[surface], "manual_values_used": False,
            "uncertainty": "95% density hierarchical bootstrap, B2000 seed20260802 state/case/condition; "
                           "conditional on five sampled subsets. Small points are individual subset means, not CIs.",
            "denominators": {"trials_per_subset": 243, "subset_counts": {"12": 1, "9": 5, "6": 5, "3": 5},
                             "attempted": 3888, "failed": 0, "truth_sites": 9, "states": 3},
            "caption": "Linear only, Parent truth, P178, current sigma0.1mm, three repeats, headline5/10/20%. "
                       "Each small point is one seeded distinct sensor subset; bold lines average them. "
                       "The 12-sensor point is the anchor. Shading is conditional trial uncertainty; it does not "
                       "estimate uncertainty over all possible sensor placements. Stored sensitivity rows were sliced; "
                       "no hydraulic solves were run. All attempted trials remain in denominators.",
            "outputs": [{"path": rel(p), "sha256": sha256(p)} for p in outputs],
            "runtime_citable": False, "no_modification_of_retained_evidence": True}


def render(out):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from visual_reports.p4p_figure_style import P4P, apply_p4p_style, export_figure

    from representation_study.candidate_density.wrapup_figures import CANVAS, PROFILES

    evidence = {"summary": pd.read_csv(out / "summary.csv"), "subsets": pd.read_csv(out / "subset_summary.csv")}
    directory = out / "figures"
    directory.mkdir()
    for surface, builder in SURFACE_BUILDERS.items():
        apply_p4p_style(PROFILES[surface])
        figure, axis = builder(evidence, surface)
        figure.legend(*axis.get_legend_handles_labels(), loc="lower center", bbox_to_anchor=(.5, .065),
                      ncol=2 if surface == "slides" else 3, fontsize=11 if surface == "slides" else 7.8)
        figure.text(.5, .01, "Post-hoc descriptive · linear · Parent truth · P178 · sigma0.1mm\n"
                    "243 trials/subset; conditional hierarchical CIs; small points: subset means",
                    color=P4P["grey_navy"], ha="center", va="bottom", fontsize=9 if surface == "slides" else 7)
        figure.subplots_adjust(left=.13 if surface == "slides" else .09, right=.97, top=.94,
                               bottom=.35 if surface == "slides" else .28)
        outputs = export_figure(figure, directory / surface / f"F_sensor_{surface}", surface=PROFILES[surface],
                                expected_canvas=CANVAS[surface] if surface == "slides" else None)
        write_json(directory / surface / "manifest.json", build_manifest(out, surface, outputs))
        plt.close(figure)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--stage1", type=Path, default=ROOT / "results/candidate_density/candidate_density_wrapup_20260926_v2")
    parser.add_argument("--figures-only", action="store_true")
    args = parser.parse_args()
    if args.figures_only:
        render(args.out.resolve())
    else:
        try:
            run(args.out.resolve(), args.stage1.resolve())
        except Exception as error:
            manifest_path = args.out / "manifest.json"
            if manifest_path.exists():
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                manifest.update(status="execution_error", error_type=type(error).__name__, error=str(error))
                write_json(manifest_path, manifest)
            raise
