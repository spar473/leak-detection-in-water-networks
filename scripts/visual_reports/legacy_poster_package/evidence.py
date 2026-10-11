"""Prepare inspectable plotted CSVs and the two approved inverse analyses."""

from __future__ import annotations

import json
import shutil
import time

import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import hypergeom
from threadpoolctl import threadpool_limits

from .common import (
    CD,
    DESIGN,
    EP45,
    EXACT,
    KS,
    LABELS,
    LOC,
    METHODS,
    N45,
    RAW45,
    REPAIR,
    REVIEW,
    WRAP,
    array_hash,
    assert_permutations,
    environment,
    incident_burden,
    record_figure,
    sha256,
    write_json,
)


def bvls_kkt(matrix, observations, coefficients):
    """Relative KKT with a floating-point bound activity tolerance.

    BVLS can return bound values with signed roundoff. The retained adapter takes
    abs(x), leaving tiny positive values. Strict x>0 is not a valid numerical
    activity test. This changes the audit only, never coefficients or fits.
    """
    tolerance = 64 * np.finfo(float).eps * np.max(np.abs(coefficients), axis=1)
    active = coefficients > tolerance[:, None]
    gradient = (coefficients @ matrix.T - observations) @ matrix / matrix.shape[0]
    scale = np.maximum(np.max(np.abs(observations @ matrix), axis=1) / matrix.shape[0], np.finfo(float).tiny)
    violation = (
        np.maximum(np.max(np.where(active, np.abs(gradient), 0), axis=1), np.max(np.where(active, 0, np.maximum(-gradient, 0)), axis=1))
        / scale
    )
    return violation, tolerance


def network_tables(out):
    for size in (45, 179):
        if size == 45:
            nodes = pd.read_csv(N45 / "nodes.csv")
            nodes["identity"] = nodes.node_index.astype(str)
            nodes["source"] = nodes.is_source
            nodes["sensor"] = nodes.is_sensor
            nodes["truth"] = False
            pipes = pd.read_csv(N45 / "pipes.csv")
            a, b = pipes.source.astype(str), pipes.target.astype(str)
            sources = [N45 / f for f in ("network.json", "nodes.csv", "pipes.csv", "sensor_nodes.csv")]
            caption = (
                "Historical 45-node benchmark: 45 total nodes, 61 pipes, 12 pressure sensors and one "
                "source/reference point. All 44 non-source junctions were eligible leak locations in the "
                "historical point/set study. No nine-site truth subset is imposed. This dataset is distinct from"
                " the controlled map_reduced arm and is not presented as a reduction of the 179-node network. "
                "Coordinates use the retained local projected frame; the scale bar denotes projected coordinate "
                "metres."
            )
        else:
            nodes = pd.read_csv(EXACT / "exact_reduced_nodes.csv")
            parent = pd.read_csv(DESIGN / "parent/parent_nodes.csv")
            nodes = nodes.merge(parent[["parent_node_id", "x_m", "y_m"]], on="parent_node_id", validate="one_to_one")
            nodes["identity"] = nodes.parent_node_id
            nodes["source"] = nodes.is_source_boundary
            nodes["sensor"] = nodes.is_sensor
            truths = set(pd.read_csv(EXACT / "leak_candidate_records.csv").parent_node_id)
            nodes["truth"] = nodes.parent_node_id.isin(truths)
            pipes = pd.read_csv(EXACT / "exact_reduced_pipes.csv")
            a, b = pipes.from_parent_node_id, pipes.to_parent_node_id
            sources = [
                EXACT / f
                for f in (
                    "exact_reduced_network.json",
                    "exact_reduced_nodes.csv",
                    "exact_reduced_pipes.csv",
                    "sensor_nodes.csv",
                    "leak_candidate_records.csv",
                )
            ]
            sources += [DESIGN / "parent/parent_nodes.csv"]
            caption = (
                "Exact-reduced network: 179 total nodes, 259 hydraulically equivalent links, 12 pressure sensors"
                " and one source/reference point. Coral markers identify the nine unique retained tested truth "
                "locations (ten original records include one duplicated location); the searchable pool comprises"
                " all 178 non-source nodes. The reduction is exact for the controlled steady-state resistance "
                "model. This network and the historical 45-node benchmark have separate experimental lineages. "
                "Coordinates use retained Parent identities and the local projected frame; the scale bar denotes"
                " projected coordinate metres. Straight segments connect retained nodes and do not imply a new "
                "physical pipe route."
            )
        assert len(nodes) == size and len(pipes) == (61 if size == 45 else 259)
        assert int(nodes.sensor.sum()) == 12 and int(nodes.source.sum()) == 1
        lookup = nodes.set_index("identity")
        records = [
            {
                "kind": "node",
                "identity": r.identity,
                "x": r.x_m,
                "y": r.y_m,
                "source": bool(r.source),
                "sensor": bool(r.sensor),
                "truth": bool(r.truth),
            }
            for r in nodes.itertuples()
        ]
        for i, (s, t) in enumerate(zip(a, b)):
            records.append(
                {
                    "kind": "edge",
                    "identity": i,
                    "source_id": s,
                    "target_id": t,
                    "x": lookup.loc[s, "x_m"],
                    "y": lookup.loc[s, "y_m"],
                    "x2": lookup.loc[t, "x_m"],
                    "y2": lookup.loc[t, "y_m"],
                }
            )
        xb = float(nodes.x_m.min() + 0.05 * (nodes.x_m.max() - nodes.x_m.min()))
        yb = float(nodes.y_m.min() - 0.13 * (nodes.y_m.max() - nodes.y_m.min()))
        records.append({"kind": "scale_bar", "identity": "projected_scale", "x": xb, "y": yb, "x2": xb + 500, "y2": yb, "length_m": 500})
        metadata = {
            "status": "COMPLETE",
            "evidence_role": "retained design facts",
            "network": str(sources[0]),
            "counts": {
                "nodes": size,
                "links": len(pipes),
                "sensors": 12,
                "source": 1,
                "search_candidates": size - 1,
                "tested_truth_markers": int(nodes.truth.sum()),
            },
            "coordinates": "retained local projected x_m/y_m",
            "scale_bar_projected_m": 500,
        }
        record_figure(out, f"network_{size}", pd.DataFrame(records), caption, metadata, sources)


def epanet_tables(out):
    n = pd.read_csv(EP45 / "canonical_node_comparison.csv", float_precision="round_trip")
    p = pd.read_csv(EP45 / "canonical_pipe_comparison.csv", float_precision="round_trip")
    table = pd.concat(
        [
            pd.DataFrame(
                {
                    "kind": "head",
                    "identity": n.node_id,
                    "local_value": -n.local_transformed_head_m,
                    "epanet_value": -n.epanet_source_referenced_head_m,
                    "unit": "m",
                }
            ),
            pd.DataFrame(
                {
                    "kind": "flow",
                    "identity": p.pipe_id,
                    "local_value": p.local_transformed_flow_m3s * 1000,
                    "epanet_value": p.epanet_flow_m3s * 1000,
                    "unit": "L/s",
                }
            ),
        ],
        ignore_index=True,
    )
    for size in (45, 179):
        if size == 45:
            sources = [
                EP45 / f
                for f in (
                    "canonical_node_comparison.csv",
                    "canonical_pipe_comparison.csv",
                    "validation_summary.json",
                    "validation_config.yaml",
                    "canonical_n45.inp",
                )
            ]
            expected = json.loads((EP45 / "validation_summary.json").read_text())["canonical"]["metrics"]
            role, status = "retained historical independent validation", "COMPLETE"
            extra = "Historical local and EPANET H-W parameterisations differ slightly; this is the retained baseline comparison."
        else:
            folder = out / "computations/epanet_179"
            table = pd.read_csv(folder / "comparison.csv", float_precision="round_trip")
            summary = json.loads((folder / "validation_summary.json").read_text())
            sources = [
                EXACT / "exact_reduced_network.json",
                folder / "run_config.json",
                folder / "resistance_preservation.csv",
                folder / "toolkit_resistance_preservation.csv",
                folder / "validation_summary.json",
                folder / "comparison.csv",
                folder / "exact_179.inp",
            ]
            role = "new independent matched-equation EPANET validation"
            status = "COMPLETE" if summary["all_gates_passed"] else "COMPLETE WITH CAVEAT"
            extra = (
                "Explicit equivalent resistance is preserved after both WNTR and EPANET import at relative "
                "tolerance 1e-10; synthetic equivalent diameters are not physical pipe measurements. "
                f"EPANET warning code {summary['metrics']['epanet_warning_code']} is retained; "
                "source-zero/elevation-zero comparison does not validate physical pressure plausibility. "
                "See the numerical gates in metadata."
            )
        errors = {}
        for kind in ("head", "flow"):
            block = table[table.kind == kind]
            e = np.abs(block.local_value - block.epanet_value)
            errors[kind] = 100 * (
                e.mean() / np.abs(block.epanet_value).max() if kind == "head" else e.sum() / np.abs(block.epanet_value).sum()
            )
        if size == 45:
            np.testing.assert_allclose(errors["head"], expected["head_normalised_mae"] * 100, rtol=1e-9)
            np.testing.assert_allclose(errors["flow"], expected["flow_normalised_l1_error"] * 100, rtol=1e-8)
        table["error_percent"] = table.kind.map(errors)
        caption = (
            f"Independent local/EPANET comparison for the {'historical' if size == 45 else 'Exact-reduced'} "
            f"{size}-node baseline: {size} source-referenced nodal head drops and "
            f"{61 if size == 45 else 259} signed pipe flows. "
            "Identity lines denote equality. Head error is 100 × mean absolute discrepancy / maximum "
            "absolute EPANET head drop; flow error is 100 × summed absolute discrepancy / summed absolute "
            "EPANET flow. "
            "Head drops are H_source−H_node; positive signed flow follows each stored source→target orientation, with Q_EPANET=−Q_local. "
            + extra
        )
        metadata = {
            "status": status,
            "evidence_role": role,
            "error_percent": errors,
            "head_count": size,
            "flow_count": 61 if size == 45 else 259,
            "state": "baseline" if size == 45 else 0,
        }
        if size == 179:
            metadata["validation"] = summary
        record_figure(out, f"epanet_validation_{size}", table, caption, metadata, sources)


def historical(out):
    from research_pipeline import point_set_estimation as pse

    folder = out / "computations/historical_45"
    folder.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    trials = pd.read_csv(
        RAW45 / "trials.csv.gz",
        usecols=[
            "row_index",
            "partition",
            "state_id",
            "scenario_id",
            "replicate_id",
            "method",
            "true_node",
            "true_column",
            "magnitude_fraction",
        ],
    )
    locked = trials[trials.partition.eq("locked_test")].reset_index(drop=True)
    assert locked.groupby("method").size().to_dict() == dict.fromkeys(METHODS, 42840)
    stored_scores = np.load(RAW45 / "scores.npy", mmap_mode="r")
    scores = np.asarray(stored_scores[locked.row_index.to_numpy()], dtype=float)
    order, _, _ = pse.ranked_order_with_tiebreak(scores, np.random.default_rng(20260917))
    order = order.astype(np.uint8)
    assert_permutations(order, 44)
    np.save(folder / "repair_common_seed_order.npy", order)
    locked.to_csv(folder / "locked_trial_index.csv.gz", index=False)
    geometry = np.load(RAW45 / "precompute.npz")
    nodes = geometry["node_ids"][geometry["candidate_positions"]]
    truth = locked.true_column.to_numpy(int)
    rank = np.argmax(order == truth[:, None], axis=1) + 1
    summary = pd.read_csv(REPAIR / "analysis/repair_comparison_metrics.csv")
    summary = summary[summary.arm.eq("raw__repaired")].set_index("method")
    rows = []
    for method in METHODS:
        keep = locked.method.eq(method).to_numpy()
        for k in KS:
            coverage = float(np.mean(rank[keep] <= k))
            np.testing.assert_allclose(coverage, summary.loc[method, f"coverage_k{k}"], rtol=0, atol=1e-15)
            burden = incident_burden(order[keep], k, nodes, geometry["edge_ends"], geometry["edge_lengths"])
            rows.append(
                {
                    "method": method,
                    "label": LABELS[method],
                    "k": k,
                    "coverage": coverage,
                    "coverage_percent": coverage * 100,
                    "n": int(keep.sum()),
                    "hits": int((rank[keep] <= k).sum()),
                    "planned_n": 47520,
                    "failed_or_excluded": 4680,
                    "mean_burden_m": burden.mean(),
                }
            )
    caption = (
        "Historical point-to-shortlist coverage over all 44 eligible non-source junctions, using the "
        "authoritative raw-column repaired route. k is the number of returned locations. "
        "Each method has 42,840 retained locked-test trials, conditional on usable retained trials, from"
        " 47,520 planned slots: one unusable state (3,960 slots) and 24 failed scenarios (720 slots) are"
        " excluded. "
        "Retained conditions are 11 usable locked-test states, 5/10/20% single leaks and 30 replicates of 0.1 mm Gaussian sensor noise. "
        "Top-1/3/5/10 are directly retained in the repair comparison table; common-seed exact-score tie ordering uses seed 20260917. "
        "LASSO and NNLS/BVLS use repaired routes; Ridge alpha is relative 1e-4 and repaired LASSO alpha "
        "is 1e-6. Oracle MF is a known-true-magnitude diagnostic ranking, non-deployable and not a "
        "general upper bound. "
        "Mean incident-pipe burden is retained in the CSV under the same ordering, without a second "
        "axis. Historical and new 179-node percentages describe separate experimental scopes and are not"
        " a controlled network-size comparison."
    )
    sources = [REPAIR / "analysis/repair_comparison_metrics.csv"] + [
        RAW45 / f
        for f in (
            "trials.csv.gz",
            "scores.npy",
            "order.npy",
            "precompute.npz",
            "run_config.json",
            "states.csv",
            "failures.csv",
            "solver_summary.csv",
        )
    ]
    record_figure(
        out,
        "shortlist_coverage_45",
        pd.DataFrame(rows),
        caption,
        {
            "status": "COMPLETE WITH CAVEAT",
            "evidence_role": "retained repaired coverage; new consistent burden extraction",
            "retained_n_per_method": 42840,
            "planned_n_per_method": 47520,
            "denominator": "conditional retained usable trials",
            "tie_seed": 20260917,
            "solver_route": "raw__repaired",
            "top3": "directly retained",
            "historical_solver_summary": pd.read_csv(RAW45 / "solver_summary.csv").to_dict("records"),
        },
        sources,
    )
    pool45(out, locked, scores, order)
    write_json(
        folder / "extraction_summary.json",
        {
            "elapsed_seconds": time.perf_counter() - started,
            "coverage_reconciliation": "passed all 20 values",
            "ordering_seed": 20260917,
            "new_hydraulic_solves": 0,
            "new_estimator_fits": 0,
        },
    )


def pool45(out, trials, scores, order):
    folder = out / "computations/candidate_pool_45"
    folder.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    rng = np.random.default_rng(20261007)
    chains = {t: np.asarray([rng.permutation([c for c in range(44) if c != t]) for _ in range(50)]) for t in range(44)}
    write_json(
        folder / "chains.json",
        {
            "seed": 20261007,
            "truth_in_every_pool": True,
            "candidate_nodes": list(range(1, 45)),
            "column_note": "zero-based score columns map to historical nodes 1..44",
            "competitor_column_permutations_by_truth": chains,
        },
    )
    write_json(
        folder / "run_config.json",
        {
            "evidence_role": "NEW post-hoc descriptive analysis",
            "P_max": 44,
            "P_markers": [1, 3, 9, 20, 44],
            "n_chains": 50,
            "seed": 20261007,
            "nested": True,
            "truth_inclusion": "true leak guaranteed in every pool",
            "methods": ["nearest_signature", "oracle_ml"],
            "n_retained_trials_per_method": 42840,
            "n_states": 11,
            "magnitudes": [0.05, 0.1, 0.2],
            "sigma_mm": 0.1,
            "replicates": 30,
            "tie_policy": "restrict full exact-score common-seed ranking (20260917); analytic pessimistic/optimistic exact-tie envelopes",
            "environment": environment(),
        },
    )
    curve_rows, chain_rows = [], []
    for method in ("nearest_signature", "oracle_ml"):
        selected = trials.method.eq(method).to_numpy()
        s, o = scores[selected], order[selected]
        truth = trials.loc[selected, "true_column"].to_numpy(int)
        inverse = np.argsort(o, axis=1)
        rank = inverse[np.arange(len(o)), truth]
        true_score = s[np.arange(len(s)), truth]
        better = (s > true_score[:, None]).sum(axis=1)
        worse_rank = (s >= true_score[:, None]).sum(axis=1) - 1
        for k in KS:
            for P in range(1, 45):
                lookup = hypergeom.cdf(min(k, P) - 1, 43, np.arange(44), P - 1)
                curve_rows.append(
                    {
                        "layer": "expected",
                        "method": method,
                        "metric": f"top{k}",
                        "P": P,
                        "n": len(o),
                        "value": lookup[rank].mean(),
                        "low": lookup[worse_rank].mean(),
                        "high": lookup[better].mean(),
                    }
                )
        total = np.zeros((50, 44, 4), dtype=float)
        for t in range(44):
            mask = truth == t
            for chain, permutation in enumerate(chains[t]):
                precedes = inverse[mask][:, permutation] < rank[mask, None]
                restricted_rank = np.column_stack([np.ones(mask.sum(), int), 1 + np.cumsum(precedes, axis=1)])
                for j, k in enumerate(KS):
                    total[chain, :, j] += (restricted_rank <= k).sum(axis=0)
        for chain in range(50):
            for P in (1, 3, 9, 20, 44):
                for j, k in enumerate(KS):
                    chain_rows.append(
                        {
                            "method": method,
                            "chain": chain,
                            "P": P,
                            "metric": f"top{k}",
                            "n": len(o),
                            "value": total[chain, P - 1, j] / len(o),
                        }
                    )
        for P in (1, 3, 9, 20, 44):
            for j, k in enumerate(KS):
                values = total[:, P - 1, j] / len(o)
                curve_rows.append(
                    {
                        "layer": "chains",
                        "method": method,
                        "metric": f"top{k}",
                        "P": P,
                        "n": len(o),
                        "n_chains": 50,
                        "value": values.mean(),
                        "chain_p5": np.percentile(values, 5),
                        "chain_p95": np.percentile(values, 95),
                    }
                )
        assert np.allclose(total[:, 0, :], len(o))
    pd.DataFrame(chain_rows).to_csv(folder / "chain_metrics.csv", index=False, float_format="%.17g")
    table = pd.DataFrame(curve_rows)
    caption = (
        "New post-hoc descriptive historical candidate-pool analysis from retained repaired-run "
        "candidatewise scores, without new hydraulic simulations or estimator fits. "
        "P denotes locations searched; k denotes returned shortlist size. Panels show nearest signature "
        "and Oracle MF (known-magnitude diagnostic; non-deployable and not an upper bound). "
        "The true leak is guaranteed to be contained in every pool. Pools contain the truth plus P−1 "
        "locations from the other 43 eligible junctions; each of 50 chains uses nested competitor "
        "permutations, seed 20261007. "
        "The same 42,840 retained trials per method span 44 truths, 11 usable locked-test states, "
        "5/10/20% leaks, 0.1 mm noise and 30 replicates. Planned historical slots were 47,520 per "
        "method; results are conditional on retained usable trials. "
        "Main lines are exact random-pool expectations under the retained common-seed ordering; hatched "
        "envelopes place exact ties before/after truth. Markers show retained-score chain means; bars "
        "show chain 5th–95th percentiles, not confidence intervals. "
        "P=44 is the full historical universe. P≤k gives 100% coverage by truth inclusion and "
        "returned-set capacity. Estimators differ legitimately from the 179-node pool figure; these are "
        "separate experimental scopes."
    )
    record_figure(
        out,
        "candidate_pool_45",
        table,
        caption,
        {
            "status": "COMPLETE WITH CAVEAT",
            "evidence_role": "new post-hoc descriptive derivation",
            "P_max": 44,
            "truth_guaranteed_in_pool": True,
            "chain_seed": 20261007,
            "n_chains": 50,
            "interval_meanings": {"low_high": "exact-tie ordering envelope", "chain_p5_p95": "chain percentiles, not confidence intervals"},
            "elapsed_seconds": time.perf_counter() - started,
            "new_hydraulic_solves": 0,
            "new_estimator_fits": 0,
        },
        [RAW45 / f for f in ("trials.csv.gz", "scores.npy", "precompute.npz", "run_config.json")]
        + [folder / "chains.json", folder / "run_config.json"],
    )


def shortlist179(out):
    from network_design import localisation_validation as lv
    from research_pipeline import point_set_estimation as pse

    folder = out / "computations/shortlist_179"
    folder.mkdir(parents=True, exist_ok=True)
    if (folder / "summary.json").exists():
        raise FileExistsError("completed evaluation cannot be overwritten")
    started = time.perf_counter()
    config = pse.ScoreConfig(noise_sd=1e-4, ridge_alpha_relative=1e-4, lasso_alpha=1e-6, solver_variant="repaired", column_scaling="raw")
    tensor = np.load(CD / "01_sensitivity_pool178/A_pool178.npy")
    columns = pd.read_csv(CD / "01_sensitivity_pool178/candidate_columns.csv")
    state_index = pd.read_csv(CD / "01_sensitivity_pool178/state_index.csv")
    assert tensor.shape == (3, 12, 178) and columns.candidate_position.to_list() == list(range(178))
    observations = np.load(LOC / "truth_observations.npz")
    noise = np.load(LOC / "noise_realizations.npy", mmap_mode="r")
    states = observations["state_ids"].astype(int).tolist()
    case_table = pd.read_csv(CD / "04_inference_pool178/case_results.csv")
    overlap = case_table[
        (case_table.estimator == "linear_nearest_signature")
        & (case_table.sigma_mm == 0.1)
        & case_table.magnitude_fraction.isin([0.05, 0.1, 0.2])
    ].copy()
    assert len(overlap) == 243
    payloads = {}
    with (CD / "04_inference_pool178/candidate_records.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            p = json.loads(line)
            if p["estimator"] == "linear_nearest_signature" and p["sigma_mm"] == 0.1 and p["magnitude_fraction"] in (0.05, 0.1, 0.2):
                payloads[(p["state_id"], p["scenario_index"], p["replicate"])] = p
    assert len(payloads) == 243
    rows, y_values, magnitudes, keys, expected_scores, expected_orders, matches = [], [], [], [], [], [], []
    for state in (195, 34, 114):
        pos = states.index(state)
        for site in range(9):
            for m, fraction in enumerate((0.05, 0.1, 0.2)):
                scenario = site * 3 + m
                for replicate in range(3):
                    p = payloads[(state, scenario, replicate)]
                    truth_id = p["true_parent_node_id"]
                    clean = observations["clean_residuals"][pos, scenario].astype(float)
                    epsilon = noise[pos, replicate, scenario].astype(float)
                    y = clean + epsilon
                    q = float(observations["magnitudes"][pos, scenario])
                    assert array_hash(epsilon) == p["noise_sha256"]
                    assert abs(q / p["true_magnitude_m3s"] - 1) < 1e-12
                    r = overlap[(overlap.state_id == state) & (overlap.scenario_index == scenario) & (overlap.replicate == replicate)].iloc[
                        0
                    ]
                    norm_rel = abs(np.linalg.norm(y) - r.observation_norm_m) / max(r.observation_norm_m, 1e-15)
                    rows.append(
                        {
                            "observation_index": len(rows),
                            "state_id": state,
                            "scenario_index": scenario,
                            "truth_id": truth_id,
                            "true_column": int(columns.index[columns.parent_node_id.eq(truth_id)][0]),
                            "magnitude_fraction": fraction,
                            "true_magnitude_m3s": q,
                            "sigma_mm": 0.1,
                            "replicate": replicate,
                            "noise_sha256": array_hash(epsilon),
                            "clean_sha256": array_hash(clean),
                            "observation_sha256": array_hash(y),
                            "observation_norm_relative_difference": norm_rel,
                            "case_id": p["case_id"],
                        }
                    )
                    y_values.append(y)
                    magnitudes.append(q)
                    keys.append(p["tie_priority_key"])
                    expected = np.array([c["score"] for c in p["candidate_records"]])
                    assert [c["node_id"] for c in p["candidate_records"]] == columns.parent_node_id.to_list()
                    expected_scores.append(expected)
                    priority = lv.tie_priorities(np.array([p["tie_priority_key"]], dtype=np.uint64), 178, 20260815)
                    expected_orders.append(lv.tolerance_rank_order(expected[None, :], priority)[0][0])
    index = pd.DataFrame(rows)
    Y, Q = np.array(y_values), np.array(magnitudes)
    priorities = lv.tie_priorities(np.array(keys, dtype=np.uint64), 178, 20260815)
    np.savez_compressed(folder / "observations.npz", observations=Y, magnitudes=Q, priorities=priorities)
    index.to_csv(folder / "observation_index.csv", index=False)
    write_json(
        folder / "run_config.json",
        {
            "evidence_role": "new post-hoc full-P178 five-method evaluation",
            "states": [195, 34, 114],
            "n_observations_per_method": 243,
            "methods": METHODS,
            "k": KS,
            "search_pool": columns.parent_node_id.to_list(),
            "truth_ids": index.truth_id.unique().tolist(),
            "sensor_ids": pd.read_csv(CD / "01_sensitivity_pool178/sensor_rows.csv").to_dict("records"),
            "magnitudes": [0.05, 0.1, 0.2],
            "sigma_mm": 0.1,
            "replicates": [0, 1, 2],
            "score_config": config.as_dict(),
            "tuning_source": "audited historical/Phase8 frozen settings transferred unchanged; no tuning on evaluation observations",
            "truth_source": "retained canonical Parent nonlinear truth; Exact inverse; independent candidate-density overlap"
            " reconciliation",
            "ties": {"seed": 20260815, "keys": "retained candidate-density tie_priority_key", "rtol": 1e-9, "atol": 1e-12},
            "failure_policy": "all 243 observations stay in denominator; failed fits count as misses at every k",
            "environment": environment(),
        },
    )
    table, trial_results, diagnostics = [], [], []
    parent_pipes = pd.read_csv(DESIGN / "parent/parent_pipes.csv")
    graph = nx.Graph()
    for r in parent_pipes.itertuples():
        s, t = r.from_parent_node_id, r.to_parent_node_id
        if not graph.has_edge(s, t) or r.length_m < graph[s][t]["weight"]:
            graph.add_edge(s, t, weight=r.length_m)
    edges = np.asarray([(s, t) for s, t in graph.edges()])
    lengths = np.array([d["weight"] for _, _, d in graph.edges(data=True)])
    all_scores, all_orders, all_valid = [], [], []
    for method in METHODS:
        score = np.full((243, 178), np.nan)
        valid = np.ones(243, bool)
        for state_pos, state in enumerate((195, 34, 114)):
            take = np.flatnonzero(index.state_id.to_numpy() == state)
            # State tensor order is declared, never inferred from alphabetical IDs.
            tensor_pos = int(state_index.loc[state_index.state.eq(state), "tensor_position"].iloc[0])
            A = tensor[tensor_pos]
            with threadpool_limits(limits=1):
                try:
                    values, diag = lv.score_estimator(method, A, Y[take], config, Q[take])
                    score[take] = values
                    diag.update({"state_id": state, "error": None})
                    if method in ("lasso", "nnls_bvls"):
                        violation = (
                            bvls_kkt(A, Y[take], values)[0]
                            if method == "nnls_bvls"
                            else pse.lasso_kkt_violation(A, Y[take], values, config.lasso_alpha)
                        )
                        valid[take] &= violation <= 1e-6
                        diag["independent_max_kkt_violation"] = float(violation.max())
                        diag["independent_failed_rows"] = int((violation > 1e-6).sum())
                except Exception as error:
                    # Retain failed block; never drop observations or invent scores.
                    valid[take] = False
                    diag = {"method": method, "state_id": state, "n_rows": len(take), "error": repr(error), "failed_rows": len(take)}
            diagnostics.append(diag)
        finite = np.isfinite(score).all(axis=1)
        valid &= finite
        ordering_score = np.where(np.isfinite(score), score, 0)
        order = lv.tolerance_rank_order(ordering_score, priorities)[0].astype(np.uint16)
        assert_permutations(order, 178)
        ranks = np.argmax(order == index.true_column.to_numpy()[:, None], axis=1) + 1
        if method == "nearest_signature":
            expected = np.asarray(expected_scores)
            diff = np.max(np.abs(score - expected), axis=1)
            relative = diff / np.maximum(np.max(np.abs(expected), axis=1), 1)
            expected_o = np.asarray(expected_orders)
            for i in range(243):
                matches.append(
                    {
                        "observation_index": i,
                        "noise_hash_match": True,
                        "magnitude_match": True,
                        "observation_norm_relative_difference": rows[i]["observation_norm_relative_difference"],
                        "score_max_absolute_difference": diff[i],
                        "score_relative_difference": relative[i],
                        "score_gate_passed": relative[i] <= 1e-8,
                        "rank_array_match": bool(np.array_equal(order[i], expected_o[i])),
                        "point_match": bool(order[i, 0] == expected_o[i, 0]),
                    }
                )
        for k in KS:
            hits = valid & (ranks <= k)
            burdens = incident_burden(order, k, columns.parent_node_id.to_numpy(), edges, lengths)
            table.append(
                {
                    "method": method,
                    "label": LABELS[method],
                    "k": k,
                    "coverage": hits.mean(),
                    "coverage_percent": hits.mean() * 100,
                    "hits": hits.sum(),
                    "n": 243,
                    "failed_n": int((~valid).sum()),
                    "mean_burden_m": burdens[valid].mean() if valid.any() else np.nan,
                    "burden_valid_n": int(valid.sum()),
                }
            )
        for i in range(243):
            trial_results.append(
                {
                    "observation_index": i,
                    "method": method,
                    "valid": bool(valid[i]),
                    "true_rank": int(ranks[i]),
                    "predicted_column": int(order[i, 0]),
                    "failure": "numerical failure" if not valid[i] else "",
                }
            )
        all_scores.append(score)
        all_orders.append(order)
        all_valid.append(valid)
        print(f"179 {method}: {int(valid.sum())}/243 numerically accepted", flush=True)
    np.save(folder / "scores.npy", np.asarray(all_scores))
    np.save(folder / "rankings.npy", np.asarray(all_orders, dtype=np.uint16))
    np.save(folder / "valid.npy", np.asarray(all_valid))
    pd.DataFrame(trial_results).to_csv(folder / "trial_results.csv", index=False)
    pd.DataFrame(diagnostics).to_csv(folder / "solver_diagnostics.csv", index=False)
    overlap_table = pd.DataFrame(matches)
    overlap_table.to_csv(folder / "retained_overlap_checks.csv", index=False)
    failed = int((~np.asarray(all_valid)).sum())
    gates = {
        "243_observations": len(index) == 243,
        "all_rankings_valid_permutations": True,
        "safe_integer_dtype": True,
        "noise_hashes": True,
        "magnitudes": True,
        "observation_norm": bool((overlap_table.observation_norm_relative_difference <= 1e-8).all()),
        "nearest_scores": bool(overlap_table.score_gate_passed.all()),
        "nearest_rank_arrays": bool(overlap_table.rank_array_match.all()),
        "nearest_points": bool(overlap_table.point_match.all()),
        "all_numerical_fits": failed == 0,
    }
    write_json(
        folder / "summary.json",
        {
            "gates": gates,
            "failed_method_observations": failed,
            "elapsed_seconds": time.perf_counter() - started,
            "new_hydraulic_solves": 0,
            "planned_method_observations": 1215,
            "all_gates_passed": all(gates.values()),
        },
    )
    caption = (
        "New post-hoc five-method full-pool evaluation on the 179-node Exact representation with all 178"
        " non-source search candidates and 12 sensors. "
        "Each method is evaluated on 243 observations: states 195/34/114 × nine retained truth sites × "
        "5/10/20% leaks × retained noise replicates 0/1/2 at sigma 0.1 mm. "
        "Observations reconstruct cached canonical-Parent nonlinear truth plus the retained shared "
        "noise; overlapping full-pool nearest-signature scores and rankings are checked against "
        "candidate-density evidence. "
        "Raw columns and frozen settings are transferred unchanged: Ridge relative alpha 1e-4; repaired "
        "non-negative LASSO alpha 1e-6; repaired constrained BVLS. No evaluation tuning occurs. "
        "All observations remain in denominators; numerical failures count as misses at all k. k=1/3/5/10 denotes returned shortlist size. "
        "Seeded tolerance-block ordering uses retained case keys, seed 20260815, rtol 1e-9 and atol "
        "1e-12; Top-1 is exactly the first returned location. "
        "Oracle MF uses true magnitude and is a non-deployable diagnostic, not a ceiling or general "
        "upper bound. Incident-pipe burden on canonical Parent geometry is retained separately. "
        "These percentages and historical 42,840-trial percentages have separate experimental scopes and"
        " do not form a controlled network-size comparison."
    )
    sources = [
        CD / f
        for f in (
            "01_sensitivity_pool178/A_pool178.npy",
            "01_sensitivity_pool178/candidate_columns.csv",
            "01_sensitivity_pool178/sensor_rows.csv",
            "01_sensitivity_pool178/state_index.csv",
            "04_inference_pool178/case_results.csv",
            "04_inference_pool178/candidate_records.jsonl",
        )
    ]
    sources += [
        LOC / "truth_observations.npz",
        LOC / "noise_realizations.npy",
        EXACT / "exact_reduced_network.json",
        DESIGN / "parent/parent_pipes.csv",
        folder / "run_config.json",
    ]
    record_figure(
        out,
        "shortlist_coverage_179",
        pd.DataFrame(table),
        caption,
        {
            "status": "COMPLETE" if all(gates.values()) else "COMPLETE WITH CAVEAT",
            "evidence_role": "new approved post-hoc evaluation",
            "denominator_per_method": 243,
            "P": 178,
            "k": KS,
            "failed_method_observations": failed,
            "gates": gates,
            "solver_diagnostics": diagnostics,
            "rank_dtype": "uint16",
            "environment": environment(),
        },
        sources,
    )


def pool179(out):
    curves = pd.read_csv(WRAP / "curves.csv")
    chains = pd.read_csv(WRAP / "chain_validation.csv")
    sites = pd.read_csv(WRAP / "per_site_curves.csv")
    rows = []
    for pool_type in ("random177", "fixed9_random169"):
        block = curves[curves.pool_type.eq(pool_type) & curves.magnitude_band.eq("headline")]
        for r in block.to_dict("records"):
            rows.append(
                {
                    "layer": "expected" if pool_type == "random177" else "fixed_nine",
                    "method": r["estimator"],
                    "P": r["x"],
                    **{
                        k: r[k]
                        for k in (
                            "metric",
                            "n",
                            "low",
                            "high",
                            "low_ci_low",
                            "low_ci_high",
                            "high_ci_low",
                            "high_ci_high",
                            "value",
                            "value_ci_low",
                            "value_ci_high",
                        )
                    },
                }
            )
    for r in chains.to_dict("records"):
        rows.append(
            {
                "layer": "chains",
                "method": r["estimator"],
                "P": r["P"],
                "metric": r["metric"],
                "n": 1296,
                "value": r["retained_chain_mean"],
                "chain_p5": r["chain_p5"],
                "chain_p95": r["chain_p95"],
                "n_chains": r["n_chains"],
            }
        )
    # The wrap-up chain table ends at P=90. Full-universe endpoints come from
    # their retained primary tables; Top-1 uses seeded point accuracy, not rank.
    point = pd.read_csv(CD / "06_tables/point_top1_accuracy.csv")
    sets = pd.read_csv(CD / "06_tables/set_coverage_burden.csv")
    cases = pd.read_csv(CD / "04_inference_pool178/case_results.csv")
    for method in ("linear_nearest_signature", "nonlinear_one_sparse"):
        for k in KS:
            if k == 1:
                value = float(
                    point[(point.pool_size == 178) & point.estimator.eq(method) & point.magnitude_band.eq("headline")].top1_accuracy.iloc[0]
                )
            else:
                value = float(sets[(sets.pool_size == 178) & sets.estimator.eq(method) & sets.k.eq(k)].coverage.iloc[0])
            rows.append(
                {
                    "layer": "chains",
                    "method": method,
                    "P": 178,
                    "metric": f"top{k}",
                    "n": 1296,
                    "n_chains": 1,
                    "value": value,
                    "chain_p5": np.nan,
                    "chain_p95": np.nan,
                }
            )
        subset = cases[cases.estimator.eq(method) & cases.magnitude_fraction.isin([0.05, 0.1, 0.2])]
        rows.append(
            {
                "layer": "chains",
                "method": method,
                "P": 178,
                "metric": "within500",
                "n": 1296,
                "n_chains": 1,
                "value": float((subset.graph_distance_m <= 500).mean()),
            }
        )
    for r in sites[sites.pool_type.eq("random177") & sites.magnitude_band.eq("headline")].to_dict("records"):
        rows.append(
            {
                "layer": "site",
                "method": r["estimator"],
                "P": r["x"],
                "metric": r["metric"],
                "n": 144,
                "site": r["true_parent_node_id"],
                "low": r["low"],
                "high": r["high"],
            }
        )
    table = pd.DataFrame(rows)
    assert set(table[table.layer.eq("chains")].P) == {9, 20, 45, 90, 178}
    caption = (
        "Retained candidate-density evidence on the 179-node Exact network: linear nearest signature and"
        " nonlinear one-sparse, with Top-1/3/5/10; within-500-m success remains in plotted data only. "
        "P denotes searched candidate locations and k denotes returned locations. P=45 is a 45-candidate"
        " search inside the 179-node network, not the historical 45-node network. "
        "Headline denominator is 1,296 trials per estimator: three states × nine truth sites × three "
        "magnitudes (5/10/20%) × 16 noise conditions (one clean plus five sigmas × three replicates). "
        "The 432 exploratory 1% trials are excluded. "
        "Truth is guaranteed in every pool. Dense random-pool curves condition on truth plus P−1 of 177 "
        "competitors. Main solid/dashed curves show the explicitly optimistic tie endpoint, not seeded "
        "point accuracy; hatching spans pessimistic/optimistic ties. "
        "Light bands are retained hierarchical 95% bootstrap intervals for that displayed endpoint "
        "(2,000 draws, seed 20260802; state→case→noise/repeat). "
        "Thin fixed-nine references retain all nine truths plus P−9 of 169 competitors. Markers use the "
        "actual declared P=9/20/45/90/178 fixed-nine/nested-chain study; P=20/45/90 bars are chain "
        "5th–95th percentiles, not confidence intervals. "
        "P=9 and P=178 are single endpoint pools; 50 nested chains use seed 20260921. P=178 Top-1 "
        "markers use seeded point accuracy; Top-3/5/10 markers retain the study's rank readouts. "
        "Nonlinear seeded winner and raw rank can differ inside ties. Reviewed tie interpretation "
        "follows the completion package; all layers remain distinguishable in source data. "
        "No nonlinear inference or new bootstrap was rerun. This figure and historical pool derivation "
        "have distinct estimator and evaluation scopes."
    )
    record_figure(
        out,
        "candidate_pool_179",
        table,
        caption,
        {
            "status": "COMPLETE WITH CAVEAT",
            "evidence_role": "retained post-hoc descriptive candidate-density analysis",
            "denominator_per_method": 1296,
            "exploratory_excluded_per_method": 432,
            "P_declared": [9, 20, 45, 90, 178],
            "P_max": 178,
            "truth_guaranteed_in_pool": True,
            "main_curve": "optimistic exact/near-tie endpoint; not seeded Top-1 accuracy",
            "bootstrap": {"B": 2000, "seed": 20260802, "clustering": "state -> case -> (sigma,repeat)", "confidence": 0.95},
            "chain_bars": "5th–95th chain percentiles, not confidence intervals",
            "no_new_nonlinear_inference": True,
        },
        [WRAP / f for f in ("curves.csv", "per_site_curves.csv", "chain_validation.csv", "manifest.json", "analysis_plan.json")]
        + [REVIEW / f for f in ("manifest.json", "tie_audit_scope.json", "tie_order_comparisons.csv")]
        + [
            CD / "03_pilot/chains.json",
            CD / "04_inference_pool178/manifest.json",
            CD / "04_inference_pool178/case_results.csv",
            CD / "06_tables/point_top1_accuracy.csv",
            CD / "06_tables/set_coverage_burden.csv",
        ],
    )


def correct_bvls_audit_from_saved(out):
    """Correct the exact-positivity audit; retain its initial reading verbatim.

    No estimator or hydraulic computation occurs. Raw score/ranking arrays stay
    byte-identical; all 243 rows remain in each denominator.
    """
    folder = out / "computations/shortlist_179"
    archive = folder / "initial_strict_support_audit"
    if archive.exists():
        raise FileExistsError("initial audit already preserved")
    archive.mkdir()
    for name in ("valid.npy", "summary.json", "trial_results.csv", "solver_diagnostics.csv"):
        shutil.copy2(folder / name, archive / name)
    shutil.copy2(out / "05_plotted_data/shortlist_coverage_179.csv", archive / "plotted_data.csv")
    score_path, order_path = folder / "scores.npy", folder / "rankings.npy"
    initial_hashes = {p.name: sha256(p) for p in (score_path, order_path)}
    scores = np.load(score_path)
    order = np.load(order_path)
    valid = np.load(folder / "valid.npy")
    obs = np.load(folder / "observations.npz")["observations"]
    tensor = np.load(CD / "01_sensitivity_pool178/A_pool178.npy")
    index = pd.read_csv(folder / "observation_index.csv")
    diag = pd.read_csv(folder / "solver_diagnostics.csv")
    checks = []
    for state_pos, state in enumerate((195, 34, 114)):
        take = np.flatnonzero(index.state_id.to_numpy() == state)
        values, tolerance = bvls_kkt(tensor[state_pos], obs[take], scores[3, take])
        previous = valid[3, take].copy()
        valid[3, take] = values <= 1e-6
        mask = diag.method.eq("nnls_bvls") & diag.state_id.eq(state)
        diag.loc[mask, "initial_strict_support_failed_rows"] = int((~previous).sum())
        diag.loc[mask, "independent_failed_rows"] = int((values > 1e-6).sum())
        diag.loc[mask, "independent_max_kkt_violation"] = values.max()
        for j, i in enumerate(take):
            checks.append(
                {
                    "observation_index": i,
                    "initial_strict_support_failed": not previous[j],
                    "bound_activity_tolerance_m3s": tolerance[j],
                    "boundary_kkt_violation": values[j],
                    "passed": values[j] <= 1e-6,
                }
            )
    np.save(folder / "valid.npy", valid)
    pd.DataFrame(checks).to_csv(folder / "bvls_boundary_checks.csv", index=False, float_format="%.17g")
    diag.to_csv(folder / "solver_diagnostics.csv", index=False)
    trials = pd.read_csv(folder / "trial_results.csv")
    trials.loc[trials.method.eq("nnls_bvls"), "valid"] = valid[3]
    trials.loc[trials.method.eq("nnls_bvls"), "failure"] = np.where(valid[3], "", "numerical failure")
    trials.to_csv(folder / "trial_results.csv", index=False)
    summary = json.loads((folder / "summary.json").read_text())
    summary["failed_method_observations"] = int((~valid).sum())
    summary["gates"]["all_numerical_fits"] = bool(valid.all())
    summary["all_gates_passed"] = all(summary["gates"].values())
    summary["bvls_audit_correction"] = (
        "Strict x>0 produced 94 floating-bound false failures. Activity tolerance = "
        "64*float64_eps*max(abs(x)); same 1e-6 relative KKT threshold. Initial reading retained; scores "
        "and ranks unchanged; no fits rerun."
    )
    write_json(folder / "summary.json", summary)
    table = pd.read_csv(out / "05_plotted_data/shortlist_coverage_179.csv")
    columns = pd.read_csv(CD / "01_sensitivity_pool178/candidate_columns.csv")
    pipes = pd.read_csv(DESIGN / "parent/parent_pipes.csv")
    graph = nx.Graph()
    for r in pipes.itertuples():
        s, t = r.from_parent_node_id, r.to_parent_node_id
        if not graph.has_edge(s, t) or r.length_m < graph[s][t]["weight"]:
            graph.add_edge(s, t, weight=r.length_m)
    edges = np.array(list(graph.edges()))
    lengths = np.array([d["weight"] for _, _, d in graph.edges(data=True)])
    rank = np.argmax(order[3] == index.true_column.to_numpy()[:, None], axis=1) + 1
    for k in KS:
        mask = table.method.eq("nnls_bvls") & table.k.eq(k)
        hits = valid[3] & (rank <= k)
        burden = incident_burden(order[3], k, columns.parent_node_id.to_numpy(), edges, lengths)
        table.loc[mask, ["hits", "coverage", "coverage_percent", "failed_n", "mean_burden_m", "burden_valid_n"]] = [
            hits.sum(),
            hits.mean(),
            hits.mean() * 100,
            (~valid[3]).sum(),
            burden[valid[3]].mean(),
            valid[3].sum(),
        ]
    table.to_csv(out / "05_plotted_data/shortlist_coverage_179.csv", index=False, float_format="%.17g")
    meta_path = out / "07_metadata/shortlist_coverage_179.json"
    meta = json.loads(meta_path.read_text())
    meta.update(
        {
            "status": "COMPLETE" if summary["all_gates_passed"] else "COMPLETE WITH CAVEAT",
            "failed_method_observations": summary["failed_method_observations"],
            "gates": summary["gates"],
            "solver_diagnostics": diag.to_dict("records"),
            "bvls_audit_correction": summary["bvls_audit_correction"],
        }
    )
    write_json(meta_path, meta)
    caption = out / "06_captions/shortlist_coverage_179.md"
    caption.write_text(
        caption.read_text(encoding="utf-8").rstrip()
        + " BVLS numerical audit uses a floating-point bound activity tolerance (64 × float64 epsilon × "
        "maximum coefficient); the initial strict-positivity audit is retained separately and no scores,"
        " rankings, fits or estimator settings changed.\n",
        encoding="utf-8",
    )
    assert initial_hashes == {p.name: sha256(p) for p in (score_path, order_path)}


def prepare(out):
    # Resume an interrupted authoring run without repeating completed inference.
    if not (out / "05_plotted_data/network_179.csv").exists():
        network_tables(out)
    if not (out / "05_plotted_data/epanet_validation_179.csv").exists():
        epanet_tables(out)
    if not (out / "computations/historical_45/extraction_summary.json").exists():
        historical(out)
    if not (out / "05_plotted_data/shortlist_coverage_179.csv").exists():
        shortlist179(out)
    if not (out / "05_plotted_data/candidate_pool_179.csv").exists():
        pool179(out)
