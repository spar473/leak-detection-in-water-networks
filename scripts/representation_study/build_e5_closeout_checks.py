"""Build the final E5 closeout checks from retained artifacts only."""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "results/representation/e5_closeout_20260916"
STAGE2 = ROOT / "results/representation/e5_stage2_20260916"
E5_ORIGINAL = ROOT / "results/representation/e5_20260915"
E5_RERUN = ROOT / "results/representation/e5_rerun_noisebank_20260916"
E3 = ROOT / "results/representation/execution_20260912/comparison/E3/case_results.csv"
E4 = ROOT / "results/representation/execution_20260912/comparison/E4/case_results.csv"
PREDECLARATION = ROOT / "docs/STAGE1_PREDECLARATION.md"
SENSITIVITY = ROOT / "data/network_design/titahi_bay_gloaming_hill/sensitivity_validation"
PARENT_HEADS = (
    ROOT
    / "data/network_design/titahi_bay_gloaming_hill/parent_hydraulic/parent_anchor_heads.csv"
)
EXPECTED_PREDECLARATION_SHA256 = (
    "b4ce5b62caeec3d533a26bc8e4242400bc2d3c8f8ae6acce9d9c646c606ac88d"
)
SELECTED_STATES = (195, 34, 114)
MAGNITUDE_FRACTIONS = (0.01, 0.05, 0.10, 0.20)
POSITIVE_NOISE_MM = (0.05, 0.10, 0.20, 0.50, 1.00)
EFFECTIVELY_ZERO_TOLERANCE_M3S = 1e-12


def now_local() -> str:
    return datetime.now().astimezone().isoformat(timespec="microseconds")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative(path: Path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def json_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if pd.isna(value):
        return None
    return value


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.write_text(
        json.dumps(json_value(payload), indent=2, sort_keys=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def distribution(values: pd.Series | np.ndarray) -> dict[str, float | int]:
    series = pd.Series(values, dtype=float)
    quantiles = series.quantile([0.25, 0.50, 0.75, 0.90, 0.95, 0.99])
    return {
        "n": int(len(series)),
        "minimum": float(series.min()),
        "q1": float(quantiles.loc[0.25]),
        "median": float(quantiles.loc[0.50]),
        "q3": float(quantiles.loc[0.75]),
        "iqr": float(quantiles.loc[0.75] - quantiles.loc[0.25]),
        "mean": float(series.mean()),
        "p90": float(quantiles.loc[0.90]),
        "p95": float(quantiles.loc[0.95]),
        "p99": float(quantiles.loc[0.99]),
        "maximum": float(series.max()),
    }


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def check_cpu_attribution() -> dict[str, Any]:
    started_at = now_local()
    trial_path = STAGE2 / "k0_nonlinear_sequential.jsonl"
    summary_path = STAGE2 / "k0_nonlinear_sequential_summary.json"
    trials = load_jsonl(trial_path)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    threshold = float(summary["cleanliness"]["external_load_threshold_percent"])
    samples: list[dict[str, Any]] = []
    for trial in trials:
        for sample in trial["cpu_samples"]:
            samples.append({"trial_location": trial["location"], **sample})
    flagged = [sample for sample in samples if sample["system_cpu_percent"] >= threshold]
    sample_fields = sorted({key for sample in samples for key in sample})
    per_process_fields = [
        field
        for field in sample_fields
        if "process_cpu" in field.lower() or "runner_cpu" in field.lower()
    ]
    if per_process_fields:
        raise RuntimeError(
            "Unexpected per-process CPU telemetry exists; attribution logic must be extended"
        )
    return {
        "check": "Was the NOT_CLEAN trigger self-load?",
        "started_at": started_at,
        "completed_at": now_local(),
        "stage2_outcome_retained": summary["outcome_classification"],
        "stage2_outcome_changed": False,
        "telemetry": {
            "scope": "system-wide CPU utilisation only",
            "normalisation": (
                "psutil.cpu_percent system-wide percentage on a 0-100 scale across "
                "all 28 logical CPUs; it is not a 0-2800 summed-core scale"
            ),
            "logical_cpu_count": 28,
            "total_samples": len(samples),
            "threshold_percent": threshold,
            "flagged_sample_count": len(flagged),
            "sample_fields": sample_fields,
            "runner_or_worker_cpu_recorded": False,
            "flagged_samples": [
                {
                    "timestamp": sample["timestamp"],
                    "trial_location": sample["trial_location"],
                    "system_cpu_percent": sample["system_cpu_percent"],
                    "runner_cpu_percent": None,
                    "residual_system_minus_runner_percent": None,
                }
                for sample in flagged
            ],
        },
        "classification": "UNDETERMINABLE",
        "classification_reason": (
            "The retained samples contain system-wide utilisation but no runner/worker "
            "per-process CPU measurement. Residual load cannot be computed and is not "
            "estimated from timings, process counts, or thread counts."
        ),
        "threading_configuration_during_run": {
            "OMP_NUM_THREADS": "not recorded",
            "MKL_NUM_THREADS": "not recorded",
            "OPENBLAS_NUM_THREADS": "not recorded",
            "NUMEXPR_NUM_THREADS": "not recorded",
            "BLAS_backend": "not recorded",
            "reason": (
                "Neither the JSONL, sequential summary, run log, nor Stage 2 manifest "
                "records thread environment variables or NumPy BLAS configuration."
            ),
        },
        "sources": {
            relative(trial_path): sha256(trial_path),
            relative(summary_path): sha256(summary_path),
        },
    }


def check_magnitude_designation() -> tuple[dict[str, Any], dict[str, Any]]:
    started_at = now_local()
    source_path = E5_RERUN / "1F_linear/k610_trials.csv"
    frame = pd.read_csv(source_path)
    full = distribution(frame["relative_magnitude_error"])
    subset = frame[frame["magnitude_fraction"].isin([0.05, 0.10, 0.20])].copy()
    subset_stats = distribution(subset["relative_magnitude_error"])
    designation = {
        "check": "Is the 1% magnitude level predeclared as exploratory?",
        "started_at": started_at,
        "completed_at": now_local(),
        "classification": "PREDECLARED_EXPLORATORY",
        "governing_text": [
            {
                "path": relative(PREDECLARATION),
                "line": 62,
                "text": (
                    "| Magnitudes (fraction of state total consumption) | 0.05, "
                    "0.10, 0.20 | Retained |"
                ),
            },
            {
                "path": relative(PREDECLARATION),
                "line": 63,
                "text": "| | 0.01 | **Exploratory**, new |",
            },
            {
                "path": relative(PREDECLARATION),
                "line": 124,
                "text": "- The 0.01 noiseless result is reported, not gated.",
            },
        ],
        "predeclaration_sha256": sha256(PREDECLARATION),
        "reporting_consequence": (
            "Decision 5's all-1,728-trial mean, median, and IQR remain the headline. "
            "The retained-magnitude subset is reported alongside and never instead."
        ),
        "source": relative(source_path),
    }
    subset_payload = {
        "check": "Predeclared retained-magnitude subset",
        "generated_at": now_local(),
        "label": (
            "predeclared headline subset (per STAGE1_PREDECLARATION.md L62-L63)"
        ),
        "selection": "magnitude_fraction in {0.05, 0.10, 0.20}; no other filter",
        "headline_all_trials": full,
        "predeclared_headline_subset": subset_stats,
        "row_accounting": {
            "all_trials": len(frame),
            "subset_trials": len(subset),
            "exploratory_1_percent_trials": int((frame["magnitude_fraction"] == 0.01).sum()),
            "accounting_closes": len(frame) == len(subset) + int(
                (frame["magnitude_fraction"] == 0.01).sum()
            ),
        },
        "source_sha256": sha256(source_path),
    }
    return designation, subset_payload


def unique_candidate_columns() -> list[tuple[str, int]]:
    rows = pd.read_csv(SENSITIVITY / "candidate_columns.csv")
    result: list[tuple[str, int]] = []
    seen: set[str] = set()
    for row in rows.itertuples():
        node = str(row.parent_node_id)
        if node not in seen:
            result.append((node, int(row.column_index)))
            seen.add(node)
    if len(result) != 9:
        raise RuntimeError(f"Expected 9 unique candidates, found {len(result)}")
    return result


def check_state195() -> dict[str, Any]:
    started_at = now_local()
    matrix_path = SENSITIVITY / "A_exact_reduced.npy"
    state_path = SENSITIVITY / "state_index.csv"
    sensor_path = SENSITIVITY / "sensor_rows.csv"
    candidates_path = SENSITIVITY / "candidate_columns.csv"
    trial_path = E5_RERUN / "1F_linear/k610_trials.csv"
    matrix = np.load(matrix_path, mmap_mode="r")
    state_index = pd.read_csv(state_path)
    sensors = pd.read_csv(sensor_path)["parent_node_id"].astype(str).tolist()
    heads = pd.read_csv(PARENT_HEADS).set_index("state")
    candidates = unique_candidate_columns()
    trials = pd.read_csv(trial_path)
    top_count = math.ceil(len(trials) * 0.10)
    top_decile = trials.nlargest(top_count, "relative_magnitude_error", keep="first")
    state195_top = top_decile[top_decile["state"] == 195]
    top_candidate_counts = state195_top["true_location"].value_counts().to_dict()

    per_state: dict[str, Any] = {}
    signal_scale_by_state: dict[int, float] = {}
    for state in SELECTED_STATES:
        row = state_index[state_index["state"].astype(str) == str(state)].iloc[0]
        tensor_index = int(row["tensor_index"])
        total_demand = float(row["total_consumption_m3s"])
        norms = {
            node: float(np.linalg.norm(matrix[tensor_index, :, column]))
            for node, column in candidates
        }
        norm_values = np.asarray(list(norms.values()))
        sensor_heads = heads.loc[state, sensors].astype(float).to_numpy()
        signal_scale_by_state[state] = float(norm_values.mean() * total_demand)
        signals: dict[str, Any] = {}
        for fraction in MAGNITUDE_FRACTIONS:
            signal_values = norm_values * total_demand * fraction
            mean_signal = float(signal_values.mean())
            signals[str(fraction)] = {
                "mean_l2_signal_m": mean_signal,
                "distribution_l2_signal_m": distribution(signal_values),
                "snr_using_mean_signal_and_expected_noise_l2": {
                    str(sigma): mean_signal / (sigma * 1e-3 * math.sqrt(len(sensors)))
                    for sigma in POSITIVE_NOISE_MM
                },
            }
        per_state[str(state)] = {
            "total_demand_m3s": total_demand,
            "baseline_sensor_head_m": distribution(sensor_heads),
            "baseline_quantity_note": (
                "Solver head at the 12 sensor nodes. Elevation is not a hydraulic "
                "input in this controlled model, so it is the available pressure-head "
                "proxy; it is not field pressure."
            ),
            "sensitivity_column_l2_norm": distribution(norm_values),
            "candidate_column_norms": norms,
            "mean_linear_leak_signature_by_magnitude": signals,
        }

    appearing = sorted(top_candidate_counts)
    per_state["195"]["top_decile_true_candidates"] = {
        node: {
            "top_decile_trial_count": int(top_candidate_counts[node]),
            "sensitivity_column_l2_norm": per_state["195"]["candidate_column_norms"][node],
        }
        for node in appearing
    }
    other_mean = float(np.mean([signal_scale_by_state[34], signal_scale_by_state[114]]))
    ratio_to_other_mean = signal_scale_by_state[195] / other_mean
    ratio_to_state34 = signal_scale_by_state[195] / signal_scale_by_state[34]
    ratio_to_state114 = signal_scale_by_state[195] / signal_scale_by_state[114]
    verdict = "WEAK_SIGNAL" if ratio_to_other_mean < 0.80 else "NOT_EXPLAINED"
    return {
        "check": "Why demand state 195?",
        "started_at": started_at,
        "completed_at": now_local(),
        "verdict": verdict,
        "verdict_basis": {
            "state195_mean_signal_scale_to_mean_of_states34_and114": ratio_to_other_mean,
            "state195_to_state34": ratio_to_state34,
            "state195_to_state114": ratio_to_state114,
            "interpretation": (
                "For a fixed leak fraction, mean ||A*x|| scales with the reported "
                "mean-column-norm times total demand. The same state ratio therefore "
                "holds at every magnitude and positive noise level."
            ),
        },
        "top_decile_accounting": {
            "global_top_decile_n": len(top_decile),
            "state195_n": len(state195_top),
            "state195_share": len(state195_top) / len(top_decile),
            "candidate_counts_sum": int(sum(top_candidate_counts.values())),
        },
        "snr_definition": (
            "mean candidate ||A*x||_2 divided by sigma_m*sqrt(12), the expected "
            "L2 scale of 12 independent sensor-noise components. Sigma=0 is omitted "
            "because its SNR is infinite."
        ),
        "states": per_state,
        "sources": {
            relative(matrix_path): sha256(matrix_path),
            relative(state_path): sha256(state_path),
            relative(sensor_path): sha256(sensor_path),
            relative(candidates_path): sha256(candidates_path),
            relative(PARENT_HEADS): sha256(PARENT_HEADS),
            relative(trial_path): sha256(trial_path),
        },
    }


def load_linear_arm(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path)
    return frame[frame["method"] == "linear_nearest_signature"].copy()


def ratio_summary(frame: pd.DataFrame) -> dict[str, Any]:
    ratios = frame["estimated_magnitude_m3s"] / frame["true_magnitude_m3s"]
    signed_relative = ratios - 1.0
    signed_absolute = (
        frame["estimated_magnitude_m3s"] - frame["true_magnitude_m3s"]
    )
    return {
        "n": len(frame),
        "q_hat_over_q_true": distribution(ratios),
        "share_q_hat_over_q_true_below_0_1": float((ratios < 0.1).mean()),
        "share_q_hat_over_q_true_below_0_5": float((ratios < 0.5).mean()),
        "share_q_hat_over_q_true_above_1": float((ratios > 1.0).mean()),
        "share_q_hat_over_q_true_above_2": float((ratios > 2.0).mean()),
        "q_hat_exactly_zero": {
            "count": int((frame["estimated_magnitude_m3s"] == 0.0).sum()),
            "share": float((frame["estimated_magnitude_m3s"] == 0.0).mean()),
        },
        "q_hat_effectively_zero": {
            "tolerance_m3s": EFFECTIVELY_ZERO_TOLERANCE_M3S,
            "rule": "abs(q_hat) <= tolerance",
            "count": int(
                (frame["estimated_magnitude_m3s"].abs() <= EFFECTIVELY_ZERO_TOLERANCE_M3S).sum()
            ),
            "share": float(
                (frame["estimated_magnitude_m3s"].abs() <= EFFECTIVELY_ZERO_TOLERANCE_M3S).mean()
            ),
        },
        "signed_relative_error_q_hat_minus_q_true_over_q_true": distribution(
            signed_relative
        ),
        "signed_error_m3s": distribution(signed_absolute),
    }


def arm_bias_breakdown(frame: pd.DataFrame) -> dict[str, Any]:
    location = {
        "exact_hit": ratio_summary(frame[frame["exact_location_correct"].astype(bool)]),
        "wrong_location_any_non_exact": ratio_summary(
            frame[~frame["exact_location_correct"].astype(bool)]
        ),
    }
    noise = {
        str(sigma): ratio_summary(group)
        for sigma, group in frame.groupby("sigma_mm", sort=True)
    }
    return {"overall": ratio_summary(frame), "by_location_outcome": location, "by_sigma_mm": noise}


def check_e4_bias() -> dict[str, Any]:
    started_at = now_local()
    e4 = load_linear_arm(E4)
    e3 = load_linear_arm(E3)
    e4_result = arm_bias_breakdown(e4)
    e3_result = arm_bias_breakdown(e3)
    overall = e4_result["overall"]
    below_point_one = overall["share_q_hat_over_q_true_below_0_1"]
    above_two = overall["share_q_hat_over_q_true_above_2"]
    verdict = "MIXED"
    description = (
        "E4 is dominated by near-zero underestimation but also has a substantial "
        "opposite tail: "
        f"{below_point_one:.1%} of trials have q_hat/q_true < 0.1, while "
        f"{above_two:.1%} exceed 2. The relative-error median near one is mainly "
        "the signature of collapsed estimates; the much larger mean comes from the "
        "overestimation tail."
    )
    return {
        "check": "Is E4 systematically underestimating leak size?",
        "started_at": started_at,
        "completed_at": now_local(),
        "estimator": "linear_nearest_signature",
        "verdict": verdict,
        "verdict_explanation": description,
        "proposed_description": (
            "E4's magnitude recovery is mixed and strongly asymmetric: most fitted "
            "magnitudes collapse toward zero, while a substantial minority overshoot "
            "by more than 2x and create the extreme positive tail. Its median relative "
            "error near one is therefore not evidence of balanced error around the truth."
        ),
        "E4": e4_result,
        "E3_contrast": e3_result,
        "sources": {relative(E4): sha256(E4), relative(E3): sha256(E3)},
    }


APPROVED_CLAIM = (
    "Exact reduction substantially lowers the cost of exhaustive nonlinear "
    "one-sparse inversion without changing its answer. At 179 nodes, all nine "
    "trials completed correctly, with a mean estimator time of 9.3 s. At the "
    "770-node parent, the original nine trials ran under 24-way contention and "
    "none finished within the 45-minute cap. A later sequential check of three "
    "trials, which did not meet the clean-machine criterion, completed two "
    "correctly in 866 s and 1,952 s; the third reached the cap after 663 "
    "evaluations. Parent-scale nonlinear inversion is therefore feasible in the "
    "tested setup, but roughly two orders of magnitude more expensive. A clean "
    "parent-scale runtime was not established."
)


def verify_claim3() -> dict[str, Any]:
    started_at = now_local()
    k610_path = E5_ORIGINAL / "1F_nonlinear/k610_trials.jsonl"
    k0_path = E5_ORIGINAL / "1F_nonlinear/k0_trials.jsonl"
    sequential_path = STAGE2 / "k0_nonlinear_sequential_summary.json"
    k610 = load_jsonl(k610_path)
    k0 = load_jsonl(k0_path)
    sequential = json.loads(sequential_path.read_text(encoding="utf-8"))
    completed_610 = [row for row in k610 if row["status"] == "completed"]
    mean_610 = float(np.mean([row["elapsed_seconds"] for row in completed_610]))
    clean_correct_610 = sum(bool(row["exact_location_correct"]) for row in completed_610)
    original_k0_completed = sum(row["status"] == "completed" for row in k0)
    original_k0_timeouts = sum(row["status"] == "retained_failure_timeout" for row in k0)
    sequential_completed = [
        row for row in sequential["trials"] if row["status"] == "completed"
    ]
    sequential_timeout = next(
        row for row in sequential["trials"] if row["status"] == "retained_failure_timeout"
    )
    completed_times = sorted(float(row["estimator_internal_seconds"]) for row in sequential_completed)
    ratios = [value / mean_610 for value in completed_times]
    checks = [
        {
            "claim": "9/9 completed correctly at 179 nodes",
            "artifact_value": f"{len(completed_610)}/9 completed; {clean_correct_610}/9 exact",
            "passed": len(completed_610) == 9 and clean_correct_610 == 9,
        },
        {
            "claim": "mean estimator time 9.3 s",
            "artifact_value": mean_610,
            "passed": round(mean_610, 1) == 9.3,
        },
        {
            "claim": "original k=0 completed 0/9 under 24-way contention",
            "artifact_value": {
                "completed": original_k0_completed,
                "timeouts": original_k0_timeouts,
            },
            "passed": original_k0_completed == 0 and original_k0_timeouts == 9,
        },
        {
            "claim": "sequential completions at 866 s and 1,952 s",
            "artifact_value": completed_times,
            "passed": [round(value) for value in completed_times] == [866, 1952],
        },
        {
            "claim": "third trial reached cap after 663 evaluations",
            "artifact_value": {
                "status": sequential_timeout["status"],
                "evaluations": sequential_timeout["hydraulic_evaluations"],
                "timeout_seconds": sequential["timeout_seconds_per_trial"],
            },
            "passed": (
                sequential_timeout["hydraulic_evaluations"] == 663
                and sequential["timeout_seconds_per_trial"] == 2700
            ),
        },
        {
            "claim": "completed parent trials are roughly two orders more expensive",
            "artifact_value": {
                "ratios_to_179_node_mean": ratios,
                "required_range": [50.0, 500.0],
            },
            "passed": all(50.0 <= ratio <= 500.0 for ratio in ratios),
        },
    ]
    return {
        "check": "Approved Claim 3 numerical verification",
        "started_at": started_at,
        "completed_at": now_local(),
        "approved_wording": APPROVED_CLAIM,
        "checks": checks,
        "all_checks_passed": all(check["passed"] for check in checks),
        "sources": {
            relative(k610_path): sha256(k610_path),
            relative(k0_path): sha256(k0_path),
            relative(sequential_path): sha256(sequential_path),
            relative(STAGE2 / "contention_classification.json"): sha256(
                STAGE2 / "contention_classification.json"
            ),
        },
    }


def corrections_register_search() -> dict[str, Any]:
    return {
        "generated_at": now_local(),
        "classification": "NOT_FOUND",
        "search_scope": (
            "Tracked and unignored repository paths and full Git path history were "
            "searched case-insensitively for correction, corrections register, "
            "retraction, and errata names/text."
        ),
        "result": (
            "Historical finding from the 2026-09-16 closeout check: no project-wide "
            "corrections-and-retractions register was then indexed. The 2026-09-26 "
            "documentation sync created docs/CORRECTIONS.md; this historical check "
            "does not describe the current repository state."
        ),
        "related_but_not_registers": [
            "docs/RESEARCH_LOG.md (dated narrative, not a numbered register)",
            "docs/Point-Estimation Model Validation.md section 131 (workstream-specific prose)",
            "docs/archive/E5_INTERPRETATION_NOTE.md (E5 interpretation decisions)",
        ],
    }


def main() -> None:
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {OUTPUT}")
    predeclaration_hash = sha256(PREDECLARATION)
    if predeclaration_hash != EXPECTED_PREDECLARATION_SHA256:
        raise RuntimeError(
            "Frozen predeclaration hash mismatch: "
            f"{predeclaration_hash} != {EXPECTED_PREDECLARATION_SHA256}"
        )

    cpu = check_cpu_attribution()
    designation, subset = check_magnitude_designation()
    state195 = check_state195()
    e4_bias = check_e4_bias()
    claim = verify_claim3()
    register = corrections_register_search()

    OUTPUT.mkdir(parents=True)
    write_json(OUTPUT / "cpu_attribution.json", cpu)
    write_json(OUTPUT / "magnitude_level_designation.json", designation)
    write_json(OUTPUT / "tail_predeclared_subset.json", subset)
    write_json(OUTPUT / "state195_diagnostic.json", state195)
    write_json(OUTPUT / "e4_magnitude_bias.json", e4_bias)
    write_json(OUTPUT / "claim3_verification.json", claim)
    write_json(OUTPUT / "corrections_register_search.json", register)


if __name__ == "__main__":
    main()
