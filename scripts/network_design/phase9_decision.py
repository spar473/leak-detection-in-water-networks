"""Pure analysis helpers for the Phase 9 exact-sufficiency decision.

The functions in this module consume published Phase 5--8 evidence.  They do
not construct or mutate a network, a demand vector, a sensitivity matrix, or
an estimator result.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path

import numpy as np
import pandas as pd

NUMERIC_LOCALISATION_COLUMNS = (
    "location_equivalence_top1",
    "raw_exact_record_top1",
    "location_top3_recall",
    "location_top5_recall",
    "raw_record_top3_recall",
    "raw_record_top5_recall",
    "mean_parent_distance_m",
    "median_parent_distance_m",
    "p90_parent_distance_m",
    "maximum_parent_distance_m",
    "median_parent_hop",
    "p90_parent_hop",
    "median_true_location_rank",
    "p90_true_location_rank",
    "mean_top3_survey_burden_m",
    "mean_top5_survey_burden_m",
    "support_recall",
    "support_precision",
    "mean_support_size",
    "median_magnitude_absolute_error_m3s",
    "median_magnitude_relative_error",
    "median_truth_location_coefficient_m3s",
    "median_total_coefficient_mass_m3s",
    "median_incorrect_coefficient_mass_m3s",
)

WORKSTREAM_PACKAGES = (
    ("canonical_parent", "parent"),
    ("parent_experiment", "parent_experiment"),
    ("parent_hydraulic", "parent_hydraulic"),
    ("controlled_map", "map_reduced"),
    ("exact_reduced", "exact_reduced"),
    ("hydraulic_validation", "hydraulic_comparison"),
    ("sensitivity_validation", "sensitivity_validation"),
    ("localisation_validation", "localisation_validation"),
    ("phase9_decision", "phase9_decision"),
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_manifest(directory: Path) -> dict:
    """Verify all files declared by one immutable evidence package."""
    manifest_path = directory / "MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    problems: list[str] = []
    checked = 0
    for name, expected in sorted(manifest["files"].items()):
        path = directory / name
        if not path.is_file():
            problems.append(f"{name}: missing")
            continue
        checked += 1
        if path.stat().st_size != int(expected["bytes"]):
            problems.append(f"{name}: byte count mismatch")
        if sha256_file(path) != expected["sha256"]:
            problems.append(f"{name}: sha256 mismatch")
    return {
        "manifest": manifest_path.as_posix(),
        "manifest_sha256": sha256_file(manifest_path),
        "declared_files": len(manifest["files"]),
        "files_checked": checked,
        "all_match": not problems,
        "problems": problems,
    }


def manifest_dataset_id(manifest: dict) -> str:
    """Return the single package identity field used by an evidence manifest."""
    identities = [
        value
        for key, value in manifest.items()
        if key.endswith("dataset_id") and isinstance(value, str)
    ]
    if len(identities) != 1:
        raise ValueError(f"expected one dataset identity, found {len(identities)}")
    return identities[0]


def build_workstream_manifest(study_dir: Path) -> dict:
    """Build the compact, reference-only Option-B closeout manifest."""
    packages = []
    for role, directory_name in WORKSTREAM_PACKAGES:
        directory = study_dir / directory_name
        verification = verify_manifest(directory)
        if not verification["all_match"]:
            raise ValueError(f"{directory_name} manifest does not verify: {verification['problems']}")
        manifest = json.loads((directory / "MANIFEST.json").read_text(encoding="utf-8"))
        packages.append(
            {
                "role": role,
                "dataset_id": manifest_dataset_id(manifest),
                "manifest_path": f"data/network_design/titahi_bay_gloaming_hill/{directory_name}/MANIFEST.json",
                "manifest_sha256": verification["manifest_sha256"],
                "declared_files": verification["declared_files"],
            }
        )

    snapshot_path = study_dir / "parent" / "source_snapshot.json"
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    decision = json.loads(
        (study_dir / "phase9_decision" / "decision_summary.json").read_text(encoding="utf-8")
    )
    if decision["decision"]["outcome"] != "A":
        raise ValueError("workstream closeout requires the retained Phase 9 Outcome A decision")

    return {
        "schema_version": 1,
        "workstream_id": "titahi_bay_gloaming_hill_option_b_network_redesign_v1",
        "status": "complete",
        "source_snapshot": {
            "source_snapshot_id": snapshot["source_snapshot_id"],
            "record_path": "data/network_design/titahi_bay_gloaming_hill/parent/source_snapshot.json",
            "record_sha256": sha256_file(snapshot_path),
            "frozen_assets_path": "data/previous_generated/map_backed_titahi_bay_20260613/raw_gis",
            "all_files_match_expected": snapshot["all_files_match_expected"],
        },
        "packages": packages,
        "headline": {
            "parent": {"nodes": 770, "hydraulic_edges": 869},
            "exact_reduced": {"nodes": 179, "hydraulic_edges": 259},
            "controlled_map": {"nodes": 45, "hydraulic_edges": 61},
            "exact_reduction": {
                "node_reduction_percent": 76.7532,
                "edge_reduction_percent": 70.1956,
            },
            "exact_max_retained_node_head_difference_m": 2.6020852139652106e-18,
            "exact_sensitivity": {
                "classification": "numerical_precision",
                "deduplicated_effective_rank": "9/9",
            },
            "exact_localisation": "Parent-equivalent for all five established estimators",
            "observed_parent_over_exact_forward_speedup": decision["runtime"]["observed_speedup"][
                "parent_over_exact"
            ],
        },
        "decision": {
            "value": "stop_at_exact_reduction",
            "recommended_representation": "exact_reduced",
            "phase10_required": False,
        },
        "human_readable_closeout": (
            "data/network_design/titahi_bay_gloaming_hill/NETWORK_REDESIGN_CLOSEOUT.csv"
        ),
        "limitations_register": "docs/network_redesign_option_b_design_note.md#57-final-limitations-register",
    }


def max_metric_difference(
    frame: pd.DataFrame,
    key_columns: Iterable[str],
    metric_columns: Iterable[str],
) -> float:
    """Return the largest finite Parent/Exact absolute difference."""
    parent = frame[frame["arm"] == "parent"].set_index(list(key_columns))
    exact = frame[frame["arm"] == "exact_reduced"].set_index(list(key_columns))
    if not parent.index.equals(exact.index):
        raise ValueError("Parent and Exact metric keys do not align")
    differences: list[float] = []
    for column in metric_columns:
        if column not in frame:
            continue
        left = parent[column].to_numpy(dtype=float)
        right = exact[column].to_numpy(dtype=float)
        if not np.array_equal(np.isnan(left), np.isnan(right)):
            raise ValueError(f"Parent and Exact NaN patterns differ for {column}")
        finite = np.isfinite(left) & np.isfinite(right)
        if finite.any():
            differences.append(float(np.max(np.abs(left[finite] - right[finite]))))
    return max(differences, default=0.0)


def summarise_benchmark(rows: pd.DataFrame) -> pd.DataFrame:
    """Summarise comparable solve timings and observed speed-up ratios."""
    required = {"arm", "elapsed_s", "task", "repetition"}
    if not required.issubset(rows.columns):
        raise ValueError(f"benchmark rows are missing {sorted(required - set(rows.columns))}")
    summaries = []
    for (arm, task), group in rows.groupby(["arm", "task"], sort=True):
        values = group["elapsed_s"].to_numpy(dtype=float)
        summaries.append(
            {
                "arm": arm,
                "task": task,
                "n": len(values),
                "median_s": float(np.median(values)),
                "p25_s": float(np.quantile(values, 0.25)),
                "p75_s": float(np.quantile(values, 0.75)),
                "min_s": float(np.min(values)),
                "max_s": float(np.max(values)),
            }
        )
    result = pd.DataFrame(summaries)
    parent = result[result["arm"] == "parent"].set_index("task")["median_s"]
    result["parent_over_arm_speedup"] = [
        float(parent.loc[row.task] / row.median_s) for row in result.itertuples()
    ]
    return result


def ridge_post_analysis(package: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Analyse the published Phase 8 Ridge rows without rerunning estimators."""
    candidate = pd.read_csv(package / "candidate_level_metrics.csv")
    candidate = candidate[
        (candidate["estimator"] == "ridge")
        & (candidate["noise_condition"] == "sensor_noise_0p1mm")
    ]
    keys = ["magnitude_fraction", "true_location_index", "true_parent_node_id", "true_candidate_ids"]
    metric_columns = [
        "location_equivalence_top1",
        "location_top3_recall",
        "location_top5_recall",
        "median_parent_distance_m",
        "p90_parent_distance_m",
        "median_true_location_rank",
        "median_magnitude_absolute_error_m3s",
        "median_magnitude_relative_error",
        "median_truth_location_coefficient_m3s",
        "median_total_coefficient_mass_m3s",
        "median_incorrect_coefficient_mass_m3s",
    ]
    parent = candidate[candidate["arm"] == "parent"].set_index(keys)
    map_rows = candidate[candidate["arm"] == "map_reduced"].set_index(keys)
    joined = parent[metric_columns].join(map_rows[metric_columns], lsuffix="_parent", rsuffix="_map")
    for metric in metric_columns:
        joined[f"{metric}_delta_map_minus_parent"] = joined[f"{metric}_map"] - joined[f"{metric}_parent"]
    detail = joined.reset_index()

    state = pd.read_csv(package / "state_level_metrics.csv")
    state = state[
        (state["estimator"] == "ridge")
        & (state["noise_condition"] == "sensor_noise_0p1mm")
    ]
    state_keys = ["state_id"]
    state_metrics = [
        "location_equivalence_top1",
        "location_top3_recall",
        "location_top5_recall",
        "median_parent_distance_m",
        "p90_parent_distance_m",
        "median_magnitude_relative_error",
    ]
    pstate = state[state["arm"] == "parent"].set_index(state_keys)
    mstate = state[state["arm"] == "map_reduced"].set_index(state_keys)
    state_joined = pstate[state_metrics].join(mstate[state_metrics], lsuffix="_parent", rsuffix="_map")
    for metric in state_metrics:
        state_joined[f"{metric}_delta_map_minus_parent"] = (
            state_joined[f"{metric}_map"] - state_joined[f"{metric}_parent"]
        )
    state_detail = state_joined.reset_index()

    top1_by_candidate = detail.groupby(
        ["true_location_index", "true_parent_node_id", "true_candidate_ids"], as_index=False
    ).agg(
        top1_parent=("location_equivalence_top1_parent", "mean"),
        top1_map=("location_equivalence_top1_map", "mean"),
        top1_delta_map_minus_parent=("location_equivalence_top1_delta_map_minus_parent", "mean"),
    )
    deltas = top1_by_candidate["top1_delta_map_minus_parent"].to_numpy()
    positive = top1_by_candidate[top1_by_candidate["top1_delta_map_minus_parent"] > 0]
    negative = top1_by_candidate[top1_by_candidate["top1_delta_map_minus_parent"] < 0]

    noise = pd.read_csv(package / "noise_level_metrics.csv")
    noise = noise[noise["estimator"] == "ridge"]
    noise_pivot = noise.pivot(index="noise_condition", columns="arm", values="location_equivalence_top1_macro")

    sets = pd.read_csv(package / "set_metrics.csv")
    sets = sets[
        (sets["estimator"] == "ridge")
        & (sets["noise_condition"] == "sensor_noise_0p1mm")
    ]
    set_summary = sets.groupby(["arm", "k"], as_index=False).mean(numeric_only=True)

    confusion = pd.read_csv(package / "c2_c8_confusion.csv")
    confusion = confusion[
        (confusion["estimator"] == "ridge")
        & (confusion["noise_condition"] == "sensor_noise_0p1mm")
        & (confusion["true_parent_node_id"] != confusion["predicted_parent_node_id"])
    ]
    confusion_summary = confusion.groupby("arm")["confusion_rate"].mean()

    all_confusion = pd.read_csv(package / "c2_c8_confusion.csv")
    all_confusion = all_confusion[
        (all_confusion["noise_condition"] == "sensor_noise_0p1mm")
        & (all_confusion["true_parent_node_id"] != all_confusion["predicted_parent_node_id"])
    ]
    all_confusion_summary = all_confusion.groupby("arm")["confusion_rate"].mean()

    calibration = {}
    for arm in ("parent", "map_reduced"):
        group = candidate[candidate["arm"] == arm]
        calibration[arm] = {
            "median_of_candidate_median_absolute_error_m3s": float(
                group["median_magnitude_absolute_error_m3s"].median()
            ),
            "median_of_candidate_median_relative_error": float(
                group["median_magnitude_relative_error"].median()
            ),
            "median_truth_location_coefficient_m3s": float(
                group["median_truth_location_coefficient_m3s"].median()
            ),
            "median_total_coefficient_mass_m3s": float(
                group["median_total_coefficient_mass_m3s"].median()
            ),
            "median_incorrect_coefficient_mass_m3s": float(
                group["median_incorrect_coefficient_mass_m3s"].median()
            ),
        }

    distance = {}
    for arm in ("parent", "map_reduced"):
        row = noise[
            (noise["arm"] == arm) & (noise["noise_condition"] == "sensor_noise_0p1mm")
        ].iloc[0]
        distance[arm] = {
            "median_of_candidate_median_parent_distance_m": float(
                row["median_of_candidate_median_parent_distance_m"]
            ),
            "p90_of_candidate_p90_parent_distance_m": float(
                row["p90_of_candidate_p90_parent_distance_m"]
            ),
        }

    state_deltas = state_detail["location_equivalence_top1_delta_map_minus_parent"].to_numpy()

    summary = {
        "source": "existing Phase 8 metric tables only; no estimator was rerun",
        "noisy_top1": {
            "parent": float(noise_pivot.loc["sensor_noise_0p1mm", "parent"]),
            "map": float(noise_pivot.loc["sensor_noise_0p1mm", "map_reduced"]),
            "delta": float(
                noise_pivot.loc["sensor_noise_0p1mm", "map_reduced"]
                - noise_pivot.loc["sensor_noise_0p1mm", "parent"]
            ),
        },
        "no_noise_top1": {
            "parent": float(noise_pivot.loc["no_noise", "parent"]),
            "map": float(noise_pivot.loc["no_noise", "map_reduced"]),
            "delta": float(noise_pivot.loc["no_noise", "map_reduced"] - noise_pivot.loc["no_noise", "parent"]),
        },
        "candidate_direction_counts": {
            "improved": int(np.sum(deltas > 0)),
            "deteriorated": int(np.sum(deltas < 0)),
            "unchanged": int(np.sum(deltas == 0)),
        },
        "candidate_concentration": {
            "improving_locations": positive[
                ["true_candidate_ids", "true_parent_node_id", "top1_delta_map_minus_parent"]
            ].to_dict(orient="records"),
            "deteriorating_locations": negative[
                ["true_candidate_ids", "true_parent_node_id", "top1_delta_map_minus_parent"]
            ].to_dict(orient="records"),
            "sum_positive_candidate_deltas": float(positive["top1_delta_map_minus_parent"].sum()),
            "sum_negative_candidate_deltas": float(negative["top1_delta_map_minus_parent"].sum()),
            "interpretation": "the pooled gain is concentrated in C2, C8, C6/C9 and C7 rather than broad across locations",
        },
        "state_direction_counts": {
            "improved": int(np.sum(state_detail["location_equivalence_top1_delta_map_minus_parent"] > 0)),
            "deteriorated": int(np.sum(state_detail["location_equivalence_top1_delta_map_minus_parent"] < 0)),
            "unchanged": int(np.sum(state_detail["location_equivalence_top1_delta_map_minus_parent"] == 0)),
        },
        "state_delta_distribution": {
            "min": float(np.min(state_deltas)),
            "p25": float(np.quantile(state_deltas, 0.25)),
            "median": float(np.median(state_deltas)),
            "p75": float(np.quantile(state_deltas, 0.75)),
            "max": float(np.max(state_deltas)),
        },
        "c2_c8_cross_confusion_rate": {
            arm: float(value) for arm, value in confusion_summary.items()
        },
        "c2_c8_cross_confusion_rate_all_estimators": {
            arm: float(value) for arm, value in all_confusion_summary.items()
        },
        "c1": {
            "parent_top1": float(
                top1_by_candidate.loc[top1_by_candidate["true_candidate_ids"] == "C1", "top1_parent"].iloc[0]
            ),
            "map_top1": float(
                top1_by_candidate.loc[top1_by_candidate["true_candidate_ids"] == "C1", "top1_map"].iloc[0]
            ),
        },
        "top_k": {
            str(int(k)): {
                arm: float(group.loc[group["arm"] == arm, "truth_location_recall_macro"].iloc[0])
                for arm in ("parent", "map_reduced")
            }
            for k, group in set_summary.groupby("k")
        },
        "physical_distance": distance,
        "coefficient_calibration": calibration,
    }
    return detail, state_detail, summary | {"candidate_summary": top1_by_candidate.to_dict(orient="records")}


def classify_phase8_artifact(path: Path) -> tuple[str, str, str]:
    """Return category, role, and recommended Git treatment."""
    name = path.name
    if path.suffix == ".npy":
        return (
            "large_reproducible_array",
            "supports exact prediction/order audit and avoids expensive regeneration",
            "Git LFS (already configured); do not place the binary in ordinary Git",
        )
    if name == "truth_observations_checkpoint.npz":
        return (
            "restart_checkpoint",
            "restart aid; redundant with the completed truth artefact",
            "keep locally or in LFS; not essential to reproduce final reported numbers",
        )
    if path.suffix == ".npz":
        return (
            "nonlinear_truth_evidence",
            "avoids expensive parent truth regeneration and supports audit",
            "retain; ordinary Git is acceptable at current size, or LFS if policy changes",
        )
    if path.suffix in {".png", ".pdf"}:
        return ("plot", "report figure", "commit if cited; reproducibly regenerate otherwise")
    if name in {"README.md", "PREREGISTRATION.json", "metadata.json", "schema.json", "MANIFEST.json"}:
        return ("provenance", "defines protocol, schema, interpretation, or hashes", "commit in ordinary Git")
    if path.suffix in {".csv", ".json"}:
        return ("machine_readable_summary", "reproduces reported metrics or validation", "commit in ordinary Git")
    return ("other", "supporting artefact", "review individually")


def audit_artifacts(package: Path) -> pd.DataFrame:
    rows = []
    for path in sorted(item for item in package.rglob("*") if item.is_file()):
        category, role, treatment = classify_phase8_artifact(path)
        rows.append(
            {
                "relative_path": path.relative_to(package).as_posix(),
                "bytes": path.stat().st_size,
                "mib": path.stat().st_size / (1024**2),
                "category": category,
                "role": role,
                "git_recommendation": treatment,
            }
        )
    return pd.DataFrame(rows)


def choose_outcome(
    *,
    upstream_valid: bool,
    fidelity_passed: bool,
    runtime_evidence_complete: bool,
    runtime_manageable: bool,
    concrete_workflow_blocked: bool,
) -> str:
    """Evidence-led decision without hard-coding the expected outcome."""
    if not upstream_valid or not runtime_evidence_complete:
        return "C"
    if not fidelity_passed:
        return "C"
    if not runtime_manageable or concrete_workflow_blocked:
        return "B"
    return "A"
