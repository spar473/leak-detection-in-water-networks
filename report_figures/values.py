"""Compare retained display values with the supplied prose and report tables.

Only descriptive aggregation of already plotted values is allowed here. No trial
scoring, inference, model calls, fitting or resampling occurs.
"""

import re
from decimal import Decimal

import numpy as np
import pandas as pd
from f04_signatures import describe
from inputs import LOCK, frame, path, read_json
from style import METHODS


def build_values(out):
    records = []

    def add(figure, check, value, expected, key, rows, tolerance=None, comparison="=", role="report_context"):
        expected_str = str(expected)
        if tolerance is None:
            tolerance = float(Decimal(expected_str).as_tuple().exponent)
            tolerance = 0.5 * 10**tolerance
        okay = (
            abs(float(value) - float(expected)) <= tolerance + 1e-12 if comparison == "=" else float(value) <= float(expected) + tolerance
        )
        records.append(
            dict(
                figure=figure,
                check=check,
                value=float(value),
                expected=expected_str,
                tolerance=tolerance,
                comparison=comparison,
                status=("BOUND OK" if comparison != "=" else "MATCH") if okay else "MISMATCH",
                source=LOCK[key]["path"],
                source_row=str(rows),
                role=role,
            )
        )

    signatures = describe()
    add(
        "f04_signatures",
        "Candidate columns",
        signatures["unit"].shape[2],
        178,
        "signature_columns",
        "2–179",
        tolerance=0,
        role="input_contract",
    )
    fields = [
        "median_nearest_cosine",
        "share_above_0_99",
        "share_above_0_999",
        "share_above_0_999999",
        "sensor_median_cosine",
        "non_sensor_median_cosine",
        "shown_pair_cosine",
        "non_sensor_shown_pair_cosine",
    ]
    for row in signatures["summary"].itertuples():
        for field in fields:
            records.append(
                dict(
                    figure="f04_signatures",
                    check=field,
                    value=float(getattr(row, field)),
                    expected="",
                    tolerance=np.nan,
                    comparison="",
                    status="DESCRIPTIVE",
                    source=LOCK["signature_tensor"]["path"],
                    source_row=f"tensor[{row.tensor_position}, :, :]",
                    role="post-hoc direction summary",
                    tensor_position=row.tensor_position,
                    demand_state=row.demand_state,
                )
            )
    for field, expected, tolerance in [
        ("share_above_0_99", 96.6, 0.05),
        ("share_above_0_999", 90.4, 0.05),
        ("sensor_median_cosine", 0.995, 0.0005),
        ("non_sensor_median_cosine", 1.000, 0.0005),
    ]:
        value = float(signatures["summary"].iloc[0][field]) * (100 if field.startswith("share_") else 1)
        add(
            "f04_signatures",
            "External approximate preview: " + field,
            value,
            expected,
            "signature_tensor",
            "tensor[0, :, :]",
            tolerance=tolerance,
            role="external preview comparison; no target adjustment",
        )
    d = frame("fidelity")
    for key, expected in [("exact", "2.602e-18"), ("map", "0.382")]:
        s = d[d.series.eq(f"a:{key}_336_states")]
        r = s.loc[s.value_m.idxmax()]
        add(
            "f05_fidelity_cost",
            key.title() + " maximum head difference (m)",
            r.value_m,
            expected,
            "fidelity",
            int(r._source_row),
            role="plotted",
        )
    for key, node, expected in [
        ("forward_40_solve_suite_median", 179, "76.0"),
        ("forward_40_solve_suite_median", 45, "184.8"),
        ("linear_full_sweep", 179, "90.7"),
        ("nonlinear_per_trial", 179, "139.9"),
    ]:
        s = d[d.series.eq("b:" + key)].set_index("nodes")
        p, r = s.loc[770], s.loc[node]
        add(
            "f05_fidelity_cost",
            key + f" Parent / {node} ratio",
            p.seconds / r.seconds,
            expected,
            "fidelity",
            f"{int(p._source_row)}, {int(r._source_row)}",
            role="plotted",
        )
    claim = read_json("contrast")
    for method, expected in zip(METHODS, ["25.5", "19.1"], strict=True):
        add(
            "f07_candidate_pool",
            method + " Top-1 decrease (pp)",
            -100 * claim["per_estimator"][method]["macro_difference"],
            expected,
            "contrast",
            "per_estimator." + method + ".macro_difference",
            role="plotted",
        )
        expected_values = ["54.2", "28.8", "-37.8", "-13.3"] if method == METHODS[0] else ["53.9", "34.9", "-28.7", "-10.0"]
        for field, expect in zip(["macro_top1_p9", "macro_top1_p178", "ci_low", "ci_high"], expected_values, strict=True):
            add(
                "f07_candidate_pool",
                method + " " + field + " (%)",
                100 * claim["per_estimator"][method][field],
                expect,
                "contrast",
                "per_estimator." + method + "." + field,
                role="plotted" if field.startswith("ci_") else "report_context",
            )
    ecdf = frame("discharge")
    mag = frame("magnitude")
    mag = mag[
        (mag.grid == "snr_detectability_20260926_v2") & (mag.magnitude_band == "headline_5_10_20pct") & (mag.sigma_scope == "sigma_0.1mm")
    ]
    for method, expected, count in zip(METHODS, ["0.438", "0.109"], [72, 87], strict=True):
        row = mag[(mag.estimator == method) & (mag.split == "all")].iloc[0]
        add(
            "f06_discharge_error",
            method + " P178 all-trial median relative error",
            row.rel_err_median,
            expected,
            "magnitude",
            int(row._source_row),
        )
        all_rows = ecdf[(ecdf.panel == "a") & (ecdf.estimator == method) & ~ecdf.series_id.str.endswith((":p90", ":p95"))]
        add(
            "f06_discharge_error",
            method + " ECDF median agrees with retained table",
            all_rows.plot_x.median(),
            str(row.rel_err_median),
            "discharge",
            ",".join(map(str, all_rows._source_row.tolist())),
            tolerance=1e-12,
            role="plotted_source_validation",
        )
        correct = ecdf[ecdf.series_id.eq(f"a:{method}:correct_location")]
        add(
            "f06_discharge_error",
            method + " correct-location count",
            len(correct),
            count,
            "discharge",
            f"{correct._source_row.min()}–{correct._source_row.max()}",
            tolerance=0,
            role="plotted",
        )
        add(
            "f06_discharge_error",
            method + " denominator",
            len(all_rows),
            243,
            "discharge",
            "all " + method + " relative ECDF rows",
            tolerance=0,
        )
    p9 = frame("p9_metrics")
    for method, expected in zip(METHODS, ["0.450", "0.091"], strict=True):
        row = p9[(p9.experiment == "E3") & (p9.estimator == method) & (p9.sigma_mm == 0.1) & (p9.magnitude_label == "retained")].iloc[0]
        add(
            "f06_discharge_error",
            method + " P9 median relative error; separate study",
            row.median_relative_magnitude_error,
            expected,
            "p9_metrics",
            int(row._source_row),
        )
    groups = frame("groups")
    for method in METHODS:
        for group, sigma, numerator, denominator, comparison in [
            ("original_sensor_node", 0.1, 63, 108, "="),
            ("original_non_sensor", 0.1, 24, 135, "<="),
            ("new_retained", 0.1, 10, 108, "="),
            ("new_retained", 0, 108 if method == METHODS[1] else 56, 108, "="),
        ]:
            r = groups[
                (groups.estimator == method) & (groups.metric == "top1_seeded") & (groups.group == group) & (groups.sigma_mm == sigma)
            ].iloc[0]
            add(
                "f08_truth_groups",
                f"{method} {group}, sigma={sigma}: hits",
                r.plot_y * r.n_trials,
                numerator,
                "groups",
                int(r._source_row),
                tolerance=1e-8,
                comparison=comparison,
                role="plotted",
            )
            add(
                "f08_truth_groups",
                f"{method} {group}, sigma={sigma}: denominator",
                r.n_trials,
                denominator,
                "groups",
                int(r._source_row),
                tolerance=0,
            )
    attractor = frame("attractor")
    for method, expected in zip(METHODS, ["87.9", "85.2"], strict=True):
        r = attractor[(attractor.estimator == method) & (attractor.snr_group == "snr_lt_0.5")].iloc[0]
        add(
            "f09_snr_accuracy",
            method + " SNR<0.5 predictions on sensors (%)",
            100 * r.share_predictions_on_sensor_nodes,
            expected,
            "attractor",
            int(r._source_row),
        )
        add(
            "f09_snr_accuracy",
            method + " sensor share of candidate pool (%)",
            100 * r.pool_share_reference,
            "6.7",
            "attractor",
            int(r._source_row),
        )
        add(
            "f09_snr_accuracy",
            method + " SNR<0.5 sensor-truth trial share (%)",
            100 * r.share_sensor_node_truths,
            "40.9",
            "attractor",
            int(r._source_row),
        )
    mechanism = frame("sensor_mechanism")
    summary = frame("sensor_summary")
    claims = frame("sensor_claims")
    for n, expected in [(9, "16.0"), (6, "17.6")]:
        r = summary[(summary.sensor_count == n) & (summary.metric == "top1")].iloc[0]
        add("f10_sensor_subsets", f"{n} sensors overall Top-1 (%)", 100 * r.value, expected, "sensor_summary", int(r._source_row))
        r = mechanism[(mechanism.sensor_count == n) & (mechanism.subset == "pooled")].iloc[0]
        for field, expect in [
            ("on_active_top1_seeded", "40.5" if n == 9 else "60.9"),
            ("off_active_top1_seeded", "5.0" if n == 9 else "3.6"),
        ]:
            add(
                "f10_sensor_subsets",
                f"{n} sensors {field} (%)",
                100 * r[field],
                expect,
                "sensor_mechanism",
                int(r._source_row),
                role="plotted",
            )
    coverage = frame("coverage")
    for k, expected, burden in [(5, "44.1", "741.5"), (10, "48.8", "1520.4")]:
        r = coverage[(coverage.estimator == METHODS[0]) & (coverage.pool_size == 178) & (coverage.k == k)].iloc[0]
        add(
            "f11_coverage_burden",
            f"Nearest signature Top-{k} coverage (%)",
            100 * r.coverage,
            expected,
            "coverage",
            int(r._source_row),
            role="plotted",
        )
        add(
            "f11_coverage_burden",
            f"Nearest signature Top-{k} burden (m)",
            r.mean_burden_m,
            burden,
            "coverage",
            int(r._source_row),
            role="plotted",
        )
    report = path("report").read_text(encoding="utf-8")
    table_magnitude = table_at(report, "tab:results-magnitude-error")
    report_rows = [
        line for line in table_magnitude.splitlines() if "&" in line and ("Nearest-signature" in line or "Nonlinear one-sparse" in line)
    ]
    for line in report_rows:
        method = METHODS[0] if line.startswith("Nearest") else METHODS[1]
        split = "correct_location" if "Correct location" in line else "all"
        r = mag[(mag.estimator == method) & (mag.split == split)].iloc[0]
        nums = re.findall(r"\d+(?:\.\d+)?", line)
        for field, expected in zip(
            ["n_trials", "rel_err_median", "rel_err_median_ci_low", "rel_err_median_ci_high", "rel_err_p90"], nums, strict=True
        ):
            add(
                "f06_discharge_error",
                f"tab:results-magnitude-error {method} {split} {field}",
                r[field],
                expected,
                "magnitude",
                int(r._source_row),
                role="report_table",
            )
    sensor_table = table_at(report, "tab:results-sensor-count")
    rows = [line for line in sensor_table.splitlines() if re.match(r"^\s*(12|9|6|3)\s*&", line)]
    for line in rows:
        nums = re.findall(r"\d[\d,]*(?:\.\d+)?", line)
        nums = [x.replace(",", "") for x in nums]
        n = int(nums[0])
        r = claims[claims.claim.str.startswith(f"Linear sensor count {n}, top1;")].iloc[0]
        m = mechanism[(mechanism.sensor_count == n) & ((mechanism.subset == "pooled") if n != 12 else (mechanism.subset == "0"))].iloc[0]
        fields = ["subsets", "trials", "on-sensor share", "tie low", "tie high", "CI low", "CI high"]
        vals = [
            r.n_subsets,
            r.n,
            100 * m.share_truth_on_active_sensor,
            100 * r.tie_interval_low,
            100 * r.tie_interval_high,
            100 * r.ci_low,
            100 * r.ci_high,
        ]
        for field, value, expected in zip(fields, vals, nums[1:], strict=True):
            key = "sensor_mechanism" if field == "on-sensor share" else "sensor_claims"
            add(
                "f10_sensor_subsets",
                f"tab:results-sensor-count {n} sensors {field}",
                value,
                expected,
                key,
                int(m._source_row) if key == "sensor_mechanism" else int(r._source_row),
                role="report_table",
            )
    # Approximate externally supplied values are checks, never adjustment targets.
    expected_truths = ["8.9e-4", "0.154", "9.2e-6", "1.8e-4", "2.5e-6", "4.1e-5", "8.4e-6", "0.318", "9.6e-3"]
    for position, expected in enumerate(expected_truths):
        add(
            "f04_signatures",
            f"Truth position {position}: one minus nearest cosine",
            signatures["separation"][0, position],
            expected,
            "signature_tensor",
            f"tensor[0, :, {position}]; nearest {signatures['nearest'][0, position]}",
            role="external rounded comparison; descriptive state-0 truth direction",
        )
    from f12_reduction_sequence import describe as reduction_description
    from f13_forward_verification import describe as verification_description
    from f14_leak_size import describe as leak_description

    ops, stats, curve, selected, bound, identity = reduction_description()
    for operation, expected in [("prune_dead_end", 230), ("contract_series", 361), ("merge_parallel", 19)]:
        add(
            "f12_reduction_sequence",
            operation.replace("_", " ") + " count",
            sum(o["operation"] == operation for o in ops),
            expected,
            "reduction_operations",
            f"JSON entries filtered by operation={operation}",
            tolerance=0,
            role="plotted",
        )
    for field, expected in [("retained_protected", 45), ("retained_unprotected_junction_degree_3_plus", 134)]:
        add(
            "f12_reduction_sequence",
            field.replace("_", " "),
            stats["final_node_status_counts"][field],
            expected,
            "reduction_statistics",
            "final_node_status_counts." + field,
            tolerance=0,
            role="plotted",
        )
    for prefix, expected in zip(selected, [770, 561, 466, 370, 275, 179], strict=True):
        row = curve[curve.prefix.eq(prefix)].iloc[0]
        add(
            "f12_reduction_sequence",
            f"Nodes after {prefix} operations",
            row.node_count,
            expected,
            "reduction_curve",
            int(row._source_row),
            tolerance=0,
            role="plotted",
        )
    add(
        "f12_reduction_sequence",
        "Numerical precision bound (m)",
        bound,
        "1.4e-15",
        "hydraulic_summary",
        "parent_vs_exact_reduced.acceptance.threshold_m",
        role="plotted",
    )
    add("f12_reduction_sequence", "Identity tolerance (m)", identity, "1e-9", "reduction_gate", "tolerance_m", tolerance=0, role="plotted")
    heads, columns, baseline, sensitivity, inverse = verification_description()
    for field, expected in [("node_count", 45), ("pipe_count", 61), ("active_pipe_count", 61)]:
        add(
            "f13_forward_verification",
            field.replace("_", " "),
            baseline[field],
            expected,
            "epanet_summary",
            "canonical.metrics." + field,
            tolerance=0,
            role="plotted context",
        )
    add(
        "f13_forward_verification",
        "Head normalised MAE (%)",
        100 * baseline["head_normalised_mae"],
        "0.146",
        "epanet_summary",
        "canonical.metrics.head_normalised_mae",
        role="plotted",
    )
    add(
        "f13_forward_verification",
        "Flow normalised L1 error (%)",
        100 * baseline["flow_normalised_l1_error"],
        "0.0045",
        "epanet_summary",
        "canonical.metrics.flow_normalised_l1_error",
    )
    add(
        "f13_forward_verification",
        "Flow directions matched",
        baseline["active_flow_direction_agreement"] * baseline["active_pipe_count"],
        61,
        "epanet_summary",
        "canonical.metrics.active_flow_direction_agreement * active_pipe_count",
        tolerance=0,
        role="plotted",
    )
    for dimension, expected in enumerate([12, 44]):
        add(
            "f13_forward_verification",
            f"Sensitivity dimension {dimension}",
            sensitivity["matrix_shape"][dimension],
            expected,
            "epanet_sensitivity_summary",
            f"full_matrix.metrics.matrix_shape[{dimension}]",
            tolerance=0,
        )
    for expected, check in [
        ("0.201", "Report relative Frobenius difference (%)"),
        ("0.20", "Request rounded relative Frobenius difference (%)"),
    ]:
        add(
            "f13_forward_verification",
            check,
            100 * sensitivity["relative_frobenius_error"],
            expected,
            "epanet_sensitivity_summary",
            "full_matrix.metrics.relative_frobenius_error",
            role="plotted",
        )
    add(
        "f13_forward_verification",
        "Minimum column cosine",
        columns.cosine_similarity.min(),
        "0.999999998",
        "epanet_columns",
        int(columns.loc[columns.cosine_similarity.idxmin(), "_source_row"]),
        role="plotted",
    )
    add(
        "f13_forward_verification",
        "EPANET-matrix noiseless NNLS hits",
        inverse.top1_rate * inverse.case_count,
        30,
        "epanet_inverse",
        int(inverse._source_row),
        tolerance=1e-12,
        role="plotted",
    )
    add(
        "f13_forward_verification",
        "Noiseless NNLS trials",
        inverse.case_count,
        44,
        "epanet_inverse",
        int(inverse._source_row),
        tolerance=0,
        role="plotted",
    )
    local = frame("epanet_inverse").query("scope == 'all_node' and matrix == 'current_local' and method == 'nnls'").iloc[0]
    add(
        "f13_forward_verification",
        "Local-matrix noiseless NNLS hits",
        local.top1_rate * local.case_count,
        19,
        "epanet_inverse",
        int(local._source_row),
        tolerance=1e-12,
    )
    accuracy, errors = leak_description()
    for fraction, expected in [(0.05, "88.9"), (0.1, "77.8"), (0.2, "63.0")]:
        row = accuracy[(accuracy.estimator == METHODS[0]) & accuracy.magnitude_fraction.eq(fraction)].iloc[0]
        add(
            "f14_leak_size",
            f"Nearest signature: {fraction * 100:g}% leak Top-1 (%)",
            100 * row.value,
            expected,
            "leak_accuracy",
            int(row._source_row),
            role="plotted",
        )
    for method, expected in [(METHODS[0], 62), (METHODS[1], 81)]:
        rows = accuracy[accuracy.estimator.eq(method)]
        add(
            "f14_leak_size",
            method + " noiseless hits out of 81",
            (rows.value * rows.n_trials).sum(),
            expected,
            "leak_accuracy",
            ",".join(map(str, rows._source_row)),
            tolerance=1e-12,
            role="report context from aggregate rows",
        )
    for fraction, median in errors.groupby("magnitude_fraction").linearisation_error.median().items():
        records.append(
            dict(
                figure="f14_leak_size",
                check=f"Median relative linearisation error, {fraction * 100:g}% leak",
                value=median,
                expected="",
                tolerance=np.nan,
                comparison="",
                status="DESCRIPTIVE",
                source=LOCK["leak_signals"]["path"] + "; " + LOCK["signature_tensor"]["path"] + "; " + LOCK["leak_trials"]["path"],
                source_row="verification profile, matching state/candidate and existing true_magnitude_m3s",
                role="post-hoc response summary",
            )
        )
    result = pd.DataFrame(records)
    result.to_csv(out / "figure_values.csv", index=False, lineterminator="\n")
    return result


def table_at(report, label):
    position = report.index("\\label{" + label + "}")
    start = report.rfind("\\begin{table}", 0, position)
    end = report.index("\\end{table}", position) + len("\\end{table}")
    return report[start:end]
