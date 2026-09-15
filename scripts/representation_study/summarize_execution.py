"""Postprocess saved study rows only: common Parent distances and ambiguity families.

Cluster accuracy is an explicitly post-hoc diagnostic requested in the execution
brief. It reuses complete_linkage_families' established default cosine threshold
on saved Parent signatures, with the same labels for every representation.
No hydraulic truth or estimator trials are run by this module.
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from research_pipeline.point_set_estimation import complete_linkage_families

from representation_study.arms import cases, study_context
from representation_study.config import CONFIG, ROOT, verify_predeclaration
from representation_study.manifest import write_json
from representation_study.noise import sha256_of


def wilson(hits, n):
    from statistics import NormalDist
    z = NormalDist().inv_cdf((1 + CONFIG.confidence_level) / 2)
    p = hits / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return float(center - half), float(center + half)


def summarize(paths, output):
    verify_predeclaration()
    output.mkdir(parents=True, exist_ok=True)
    context = study_context()
    frames, source_hashes = [], {}
    for path in paths:
        frame = pd.read_csv(path)
        frame["source_csv"] = path.relative_to(ROOT).as_posix()
        frames.append(frame)
        source_hashes[path.relative_to(ROOT).as_posix()] = sha256_of(path)
    rows = pd.concat(frames, ignore_index=True)
    locations = list(CONFIG.candidate_ids)
    columns = [group[0] for group in context.equivalence.location_to_records]
    labels, family_rows = {}, []
    for state in CONFIG.states:
        position = next(c.state_position for c in cases(context) if c.state == state)
        matrix = np.asarray(context.sensitivities["parent"][position + 1])[:, columns]
        labels[state] = complete_linkage_families(matrix)
        for node, family in zip(locations, labels[state]):
            family_rows.append({"state_id": state, "parent_node_id": node, "family": int(family),
                                "definition": "complete_linkage_families default cosine threshold 0.98",
                                "basis": "Parent signatures, shared across E2/E3/E4", "status": "post_hoc"})
    rows["cluster_correct_posthoc"] = [
        labels[int(r.state_id)][locations.index(r.true_parent_node_id)]
        == labels[int(r.state_id)][locations.index(r.predicted_parent_node_id)] for r in rows.itertuples()]
    rows["graph_distance_m_recomputed"] = [context.length[locations.index(r.true_parent_node_id),
                                                         locations.index(r.predicted_parent_node_id)] for r in rows.itertuples()]
    # Use saved true-location rank for fixed-cardinality Top-k; keep seeded
    # point accuracy separate because an objective tie can change the point.
    for k in (3, 5):
        rows[f"top{k}_rank_correct"] = rows.true_location_rank <= k
    summary = []
    dimensions = ["experiment", "truth_arm", "inversion_arm", "estimator", "sigma_mm", "magnitude_label"]
    for key, group in rows.groupby(dimensions, sort=True):
        item = dict(zip(dimensions, key))
        count = len(group)
        item.update(n=count, n_cases=group.case_id.nunique(), replicates=','.join(map(str, sorted(group.replicate.unique()))))
        for name, column in (("exact", "exact_location_correct"), ("top3", "top3_rank_correct"),
                             ("top5", "top5_rank_correct"), ("cluster_posthoc", "cluster_correct_posthoc")):
            hits = int(group[column].sum())
            item.update({f"{name}_hits": hits, f"{name}_accuracy": hits / count})
            lo, hi = wilson(hits, count)
            item.update({f"{name}_wilson_low": lo, f"{name}_wilson_high": hi})
        for name, column in (("distance_m", "graph_distance_m"), ("relative_magnitude_error", "relative_magnitude_error"),
                             ("absolute_magnitude_error_m3s", "absolute_magnitude_error_m3s"), ("runtime_seconds", "runtime_seconds")):
            item.update({f"mean_{name}": float(group[column].mean()), f"median_{name}": float(group[column].median()),
                         f"p90_{name}": float(group[column].quantile(0.9))})
        item.update(unacceptable_fit_rows=int((group.n_unacceptable_fits > 0).sum()),
                    true_candidate_unacceptable_rows=int(group.true_candidate_unacceptable.sum()),
                    bounded_fallbacks=int(group.n_bounded_fallbacks.sum()))
        summary.append(item)
    pd.DataFrame(summary).to_csv(output / "metrics_by_noise.csv", index=False)
    rows.to_csv(output / "case_metrics.csv", index=False)
    pd.DataFrame(family_rows).to_csv(output / "parent_confusable_families.csv", index=False)
    # Paired contrasts use case means across the three paired noise realizations.
    # Resampling cases preserves the within-case dependence across replicates.
    contrasts = []
    for sigma in CONFIG.noise_mm:
        for label in ("retained", "exploratory"):
            group = rows[(rows.sigma_mm == sigma) & (rows.magnitude_label == label)]
            cells = group.groupby(["case_id", "experiment", "estimator"]).exact_location_correct.mean().unstack([1, 2])
            pairs = [("linearisation", ("E2", "nonlinear_one_sparse"), ("E2", "linear_nearest_signature"))]
            for method in ("linear_nearest_signature", "nonlinear_one_sparse"):
                pairs += [("exact_reduction", ("E3", method), ("E2", method)),
                          ("approximation_cost", ("E4", method), ("E3", method))]
            for contrast, left, right in pairs:
                if left not in cells or right not in cells:
                    continue
                differences = (cells[left] - cells[right]).to_numpy(float)
                rng = np.random.default_rng(CONFIG.study_seed)
                estimates = differences[rng.integers(0, len(differences), (CONFIG.bootstrap_resamples, len(differences)))].mean(axis=1)
                lo, hi = np.quantile(estimates, [(1-CONFIG.confidence_level)/2, (1+CONFIG.confidence_level)/2])
                contrasts.append({"contrast": contrast, "left": '|'.join(left), "right": '|'.join(right),
                                  "sigma_mm": sigma, "magnitude_label": label, "n_cases": len(differences),
                                  "difference": float(differences.mean()), "low": float(lo), "high": float(hi)})
    pd.DataFrame(contrasts).to_csv(output / "paired_accuracy_contrasts.csv", index=False)
    # Rows at each physical leak location are balanced. This audit makes the
    # pooled and location-macro denominator equivalence inspectable.
    rows.groupby(dimensions + ["true_parent_node_id"]).size().rename("n").reset_index().to_csv(
        output / "location_denominators.csv", index=False)
    source_hashes["data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/A_parent.npy"] = sha256_of(
        ROOT / "data/network_design/titahi_bay_gloaming_hill/sensitivity_validation/A_parent.npy")
    write_json(output / "metrics_manifest.json", {
        "predeclaration_sha256": CONFIG.predeclaration_sha256, "source_sha256": source_hashes,
        "generator_sha256": sha256_of(Path(__file__)), "rows": len(rows),
        "distance": "Shortest Parent pipe-path length in metres, common physical graph for all arms",
        "maximum_distance_recalculation_error_m": float(np.max(np.abs(rows.graph_distance_m - rows.graph_distance_m_recomputed))),
        "cluster": "Post-hoc: existing complete-linkage cosine-0.98 family definition applied to each state's saved Parent signatures",
        "top_k": "Top-3 predeclared; Top-5 supplementary post-hoc. Both fixed-cardinality ranks; exact point uses seeded prediction.",
        "confidence": "Wilson 95% for proportions; contrasts bootstrap case means, 10000 paired case resamples",
        "no_hydraulic_or_estimator_reruns": True,
        "output_sha256": {p.name: sha256_of(p) for p in output.glob('*.csv')},
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources", type=Path, nargs='+', required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    summarize([p.resolve() for p in args.sources], args.output.resolve())


if __name__ == '__main__':
    main()
