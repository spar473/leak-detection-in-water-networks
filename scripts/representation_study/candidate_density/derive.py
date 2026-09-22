"""Candidate-density Stage 2 Part B: integrity, full G1, slice derivation, tables.

Part A ran inference once at P = 178 and stored a record for every candidate of
every trial. This module derives every smaller pool from those records and
builds the declared tables. It re-solves nothing and re-fits nothing: every
number here is a function of the stored records plus the trial keys.

Reporting rules come from the pre-declaration as amended by Addendum 2:
macro-averaging over the 9 truth locations, headline magnitudes separated from
the exploratory one, and chained pool sizes summarised as a mean with a 5th-95th
percentile band across the 50 chains.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import math
import time
from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
from network_design.localisation_validation import sha256_of
from research_pipeline import point_set_estimation as pse
from research_pipeline.hierarchical_bootstrap import paired_contrast_bootstrap
from research_pipeline.pilot_objectives import whiten_columns
from scipy import stats

from representation_study.arms import study_context
from representation_study.candidate_density.chains import build_chains
from representation_study.candidate_density.config import CD_CONFIG, POOL_SIZES, canonical_pool
from representation_study.candidate_density.selection import REQUIRED_FIELDS, select_from_records
from representation_study.candidate_density.stage1 import (
    ANCHOR_CSV,
    OUTPUT_ROOT,
    POOL_A,
    anchor_map,
    code_provenance,
    file_hashes,
    g1_comparison_row,
    git,
    package_versions,
    selection_kwargs,
    summarize_g1,
    utc_now,
    write_csv,
    write_json,
)
from representation_study.candidate_density.stage2 import (
    STAGE2_COMMIT,
    STAGE2_OUTPUT,
    manifest_inputs,
    read_case_results,
)
from representation_study.config import CONFIG, ROOT
from representation_study.estimators import METHODS
from representation_study.gates import require

RUNG_OUTPUT = OUTPUT_ROOT / "05_rung_slices"
TABLES_OUTPUT = OUTPUT_ROOT / "06_tables"

EXPECTED_TRIAL_ROWS = 3456
EXPECTED_CANDIDATE_ROWS = 615168
POOL_SIZE = 178

HEADLINE_MAGNITUDES = (0.05, 0.1, 0.2)
EXPLORATORY_MAGNITUDE = 0.01
TOP_K = (1, 3, 5, 10)
CURVE_K = tuple(range(1, 11))
EQUIVALENCE_MARGIN = 0.05

#: Separability is magnitude dependent but noise-fixed. 1e-4 m is the retained
#: noise level (0.1 mm) and the repository's own sensor-noise constant.
SEPARABILITY_NOISE_SD = 1e-4
FAMILY_THRESHOLD = 0.98

#: The chained rungs are summarised across chains, never pooled into one number.
CHAINED_SIZES = (20, 45, 90)
SINGLE_SIZES = (9, 178)

LONG_COLUMNS = (
    "pool_size", "chain", "estimator", "case_id", "state_id", "sigma_mm", "replicate",
    "magnitude_fraction", "true_parent_node_id", "predicted_parent_node_id",
    "true_location_rank", "tie_set_size", "disposition", "winner_q_hat",
    "true_magnitude_m3s", "relative_magnitude_error", "graph_distance_m",
    "graph_distance_hops", "correct",
    *[f"covered_k{k}" for k in TOP_K],
    *[f"burden_k{k}_m" for k in CURVE_K],
    *[f"covered_curve_k{k}" for k in CURVE_K],
    "top10",
)


# --------------------------------------------------------------------------
# shared structures
# --------------------------------------------------------------------------
def pool_catalog(context) -> list[tuple[int, int | None, tuple[str, ...]]]:
    """Every declared rung: two fixed pools plus 50 chains at three sizes."""
    full = canonical_pool(context)
    chains, _ = build_chains(context)
    catalog: list[tuple[int, int | None, tuple[str, ...]]] = [
        (9, None, tuple(chains[0][9])),
        (178, None, tuple(full)),
    ]
    for size in CHAINED_SIZES:
        for chain in sorted(chains):
            catalog.append((size, chain, tuple(chains[chain][size])))
    require(
        len(catalog) == len(SINGLE_SIZES) + len(CHAINED_SIZES) * CD_CONFIG.n_chains,
        "pool_catalog_size", actual=len(catalog),
    )
    require(tuple(catalog[0][2]) == tuple(CD_CONFIG.truth_ids), "pool_catalog_p9_order")
    return catalog


class ParentGeometry:
    """Parent-graph distances and the canonical survey-burden rule.

    ``point_set_estimation.set_geometry_metrics`` defines survey burden as the
    total length of pipe with at least one endpoint in the set; its
    ``incident_length_lookup`` helper indexes nodes by integer id, which this
    network's ``PN####`` ids are not, so the same rule is applied directly to the
    Parent graph here.
    """

    def __init__(self, context):
        self.graph = context.parent_graph
        self.nodes = list(self.graph.nodes())
        self.index = {node: position for position, node in enumerate(self.nodes)}
        ends, lengths = [], []
        for source, target, data in self.graph.edges(data=True):
            ends.append((self.index[source], self.index[target]))
            lengths.append(float(data.get("weight", 1.0)))
        self.ends = np.asarray(ends, dtype=int).reshape(-1, 2)
        self.lengths = np.asarray(lengths, dtype=float)
        self.total_length_m = float(self.lengths.sum())
        self._burden_cache: dict[tuple[str, ...], float] = {}
        self._metres: dict[str, dict[str, float]] = {}
        self._hops: dict[str, dict[str, float]] = {}

    def distance_m(self, source: str, target: str) -> float:
        if source not in self._metres:
            self._metres[source] = nx.single_source_dijkstra_path_length(
                self.graph, source, weight="weight"
            )
        return float(self._metres[source][target])

    def distance_hops(self, source: str, target: str) -> float:
        if source not in self._hops:
            self._hops[source] = nx.single_source_shortest_path_length(self.graph, source)
        return float(self._hops[source][target])

    def burden_m(self, members: tuple[str, ...]) -> float:
        key = tuple(sorted(members))
        cached = self._burden_cache.get(key)
        if cached is not None:
            return cached
        in_set = np.zeros(len(self.nodes), dtype=bool)
        in_set[[self.index[node] for node in key]] = True
        incident = in_set[self.ends[:, 0]] | in_set[self.ends[:, 1]]
        value = float(self.lengths[incident].sum())
        self._burden_cache[key] = value
        return value


def stream_payloads(path: Path):
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            yield json.loads(line)


# --------------------------------------------------------------------------
# B1 integrity
# --------------------------------------------------------------------------
def ranking_key(estimator: str) -> str:
    return "score" if estimator == "linear_nearest_signature" else "relative_residual"


def b1_integrity(run_dir: Path, context, pool: tuple[str, ...]) -> dict:
    started = time.perf_counter()
    rows = read_case_results(run_dir / "case_results.csv")
    require(len(rows) == EXPECTED_TRIAL_ROWS, "b1_trial_rows",
            expected=EXPECTED_TRIAL_ROWS, actual=len(rows))
    keys = [(r["case_id"], float(r["sigma_mm"]), int(r["replicate"]), r["estimator"]) for r in rows]
    require(len(set(keys)) == len(keys), "b1_trial_rows_unique",
            duplicates=len(keys) - len(set(keys)))

    anchors = anchor_map()
    missing_anchor = [key for key in keys if key not in anchors]
    require(not missing_anchor, "b1_anchor_coverage", missing=missing_anchor[:5])

    dispositions: dict[str, int] = {}
    for row in rows:
        dispositions[row["disposition"]] = dispositions.get(row["disposition"], 0) + 1

    # Noise and truth are the study's fixed design: they must equal the anchor's.
    noise_mismatch, truth_mismatch = [], []
    magnitude_differences = []
    by_key = {key: row for key, row in zip(keys, rows)}
    for key, row in by_key.items():
        anchor = anchors[key]
        if row["noise_sha256"] != anchor["noise_sha256"]:
            noise_mismatch.append(list(key))
        if row["true_parent_node_id"] != anchor["true_parent_node_id"]:
            truth_mismatch.append(list(key))
        magnitude_differences.append(
            abs(float(row["true_magnitude_m3s"]) - float(anchor["true_magnitude_m3s"]))
        )

    candidate_rows = 0
    trials_seen = 0
    field_failures, nan_failures, order_failures, pool_size_failures = [], [], [], []
    for payload in stream_payloads(run_dir / "candidate_records.jsonl"):
        trials_seen += 1
        records = payload["candidate_records"]
        candidate_rows += len(records)
        if len(records) != POOL_SIZE or payload["candidate_pool_size"] != POOL_SIZE:
            pool_size_failures.append(payload["trial_key"])
        if tuple(record["node_id"] for record in records) != tuple(pool):
            order_failures.append(payload["trial_key"])
        key_field = ranking_key(payload["estimator"])
        for record in records:
            if any(field not in record for field in REQUIRED_FIELDS):
                field_failures.append(payload["trial_key"])
                break
        values = [record[key_field] for record in records]
        if any(value is None or not math.isfinite(float(value)) for value in values):
            nan_failures.append([payload["trial_key"], key_field])

    require(trials_seen == EXPECTED_TRIAL_ROWS, "b1_jsonl_trials", actual=trials_seen)
    require(candidate_rows == EXPECTED_CANDIDATE_ROWS, "b1_candidate_rows",
            expected=EXPECTED_CANDIDATE_ROWS, actual=candidate_rows)
    require(not pool_size_failures, "b1_pool_size", sample=pool_size_failures[:3])
    require(not order_failures, "b1_candidate_order", sample=order_failures[:3])
    require(not field_failures, "b1_required_fields", sample=field_failures[:3])
    require(not nan_failures, "b1_ranking_key_finite", sample=nan_failures[:3])
    require(not noise_mismatch, "b1_noise_matches_anchor", sample=noise_mismatch[:3])
    require(not truth_mismatch, "b1_truth_matches_anchor", sample=truth_mismatch[:3])

    consolidation = verify_consolidation(run_dir)
    orphans = json.loads((run_dir / "orphans_dropped.json").read_text(encoding="utf-8"))
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))

    summary = {
        "checked_at": utc_now(),
        "wall_clock_seconds": time.perf_counter() - started,
        "trial_rows": {"expected": EXPECTED_TRIAL_ROWS, "actual": len(rows),
                       "unique_keys": len(set(keys)), "missing": 0},
        "candidate_rows": {"expected": EXPECTED_CANDIDATE_ROWS, "actual": candidate_rows,
                           "required_fields_present": True, "ranking_keys_finite": True,
                           "candidate_order_matches_canonical": True},
        "noise_and_truth_match_anchor": {
            "anchor": ANCHOR_CSV.relative_to(ROOT).as_posix(),
            "noise_sha256_mismatches": len(noise_mismatch),
            "true_node_mismatches": len(truth_mismatch),
            "max_abs_true_magnitude_difference_m3s": max(magnitude_differences),
        },
        "disposition_counts": dispositions,
        "winning_fit_gate_failed": dispositions.get("winning_fit_gate_failed", 0),
        "consolidation": consolidation,
        "orphans_dropped": orphans,
        "commit_size_note_in_manifest": manifest.get("commit_size_note"),
        "jsonl_bytes": (run_dir / "candidate_records.jsonl").stat().st_size,
        "csv_gz_bytes": (run_dir / "candidate_records.csv.gz").stat().st_size,
    }
    return summary


def verify_consolidation(run_dir: Path) -> dict:
    """The consolidated .csv.gz must equal the JSONL row-for-row, and its hash."""
    sentinel = json.loads((run_dir / "RUN_COMPLETE.json").read_text(encoding="utf-8"))
    consolidated = run_dir / "candidate_records.csv.gz"
    recorded = sentinel["consolidated_candidate_records"]["sha256"]
    actual = sha256_of(consolidated)
    require(actual == recorded, "b1_consolidated_sha256", expected=recorded, actual=actual)

    compared = 0
    mismatches = []
    payloads = stream_payloads(run_dir / "candidate_records.jsonl")
    payload = next(payloads, None)
    position = 0
    with gzip.open(consolidated, "rb") as raw:
        with io.TextIOWrapper(raw, encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                if payload is None:
                    mismatches.append({"reason": "csv_gz_longer_than_jsonl", "row": compared})
                    break
                record = payload["candidate_records"][position]
                if (
                    row["node_id"] != record["node_id"]
                    or int(row["candidate_position"]) != record["candidate_position"]
                    or row["case_id"] != payload["case_id"]
                    or row["estimator"] != payload["estimator"]
                    or float(row["sigma_mm"]) != float(payload["sigma_mm"])
                    or int(row["replicate"]) != int(payload["replicate"])
                ):
                    mismatches.append({"row": compared, "csv": row["node_id"],
                                       "jsonl": record["node_id"]})
                compared += 1
                position += 1
                if position == len(payload["candidate_records"]):
                    payload = next(payloads, None)
                    position = 0
    require(not mismatches, "b1_consolidated_rows", sample=mismatches[:3])
    require(compared == EXPECTED_CANDIDATE_ROWS, "b1_consolidated_row_count",
            expected=EXPECTED_CANDIDATE_ROWS, actual=compared)
    require(payload is None, "b1_consolidated_covers_jsonl")
    return {
        "rows_compared": compared,
        "row_for_row_identical": True,
        "sha256": actual,
        "sha256_matches_run_complete": True,
        "commit_guidance": (
            "candidate_records.csv.gz is the committable artifact; the JSONL is "
            "over GitHub's 100 MB limit."
        ),
    }


# --------------------------------------------------------------------------
# B2 full G1 and B3 slice derivation, in one pass over the records
# --------------------------------------------------------------------------
def derive_slices_and_g1(run_dir: Path, context, catalog, geometry: ParentGeometry) -> dict:
    started = time.perf_counter()
    g1_dir = RUNG_OUTPUT / "g1_full"
    g1_dir.mkdir(parents=True, exist_ok=True)
    long_path = RUNG_OUTPUT / "slices_long.csv.gz"
    temporary = long_path.with_suffix(long_path.suffix + ".tmp")

    anchors = anchor_map()
    truth_nine = tuple(CD_CONFIG.truth_ids)
    g1_rows = []
    written = 0
    slice_gate_failures = 0

    with temporary.open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed:
            with io.TextIOWrapper(compressed, encoding="utf-8", newline="") as text_handle:
                writer = csv.DictWriter(
                    text_handle, fieldnames=list(LONG_COLUMNS), lineterminator="\n"
                )
                writer.writeheader()
                for payload in stream_payloads(run_dir / "candidate_records.jsonl"):
                    key = tuple(payload["trial_key"])
                    g1_rows.append(g1_comparison_row(payload, anchors[key]))
                    kwargs = selection_kwargs(payload, payload["true_parent_node_id"])
                    records = payload["candidate_records"]
                    for size, chain, members in catalog:
                        selection = select_from_records(
                            records, members, estimator=payload["estimator"], **kwargs
                        )
                        row = slice_row(payload, size, chain, members, selection, geometry)
                        if row["disposition"] != "ok":
                            slice_gate_failures += 1
                        writer.writerow(row)
                        written += 1
    temporary.replace(long_path)

    expected_rows = EXPECTED_TRIAL_ROWS * len(catalog)
    require(written == expected_rows, "b3_long_rows", expected=expected_rows, actual=written)
    require(len(g1_rows) == EXPECTED_TRIAL_ROWS, "b2_g1_rows", actual=len(g1_rows))

    g1_summary = summarize_g1(g1_rows)
    write_csv(g1_dir / "g1_full_rows.csv", g1_rows)
    write_json(g1_dir / "g1_summary.json", g1_summary)
    require(g1_summary["passed"], "b2_g1_full_hard_gate",
            mismatches=g1_summary["hard_untied_mismatches"][:10])

    slice_summary = {
        "generated_at": utc_now(),
        "wall_clock_seconds": time.perf_counter() - started,
        "pools": len(catalog),
        "pool_sizes": list(POOL_SIZES),
        "chains_per_chained_size": CD_CONFIG.n_chains,
        "chained_sizes": list(CHAINED_SIZES),
        "trial_rows": EXPECTED_TRIAL_ROWS,
        "long_rows_written": written,
        "long_rows_expected": expected_rows,
        "slice_winning_fit_gate_failed": slice_gate_failures,
        "truth_pool_p9": list(truth_nine),
        "ranking_storage": (
            "true_location_rank plus the ordered top-10 node ids per row; "
            "coverage and burden at k are precomputed from that ordering."
        ),
        "burden_definition": (
            "point_set_estimation.set_geometry_metrics survey_length_m: total "
            "Parent pipe length with at least one endpoint in the set."
        ),
        "parent_total_pipe_length_m": geometry.total_length_m,
    }
    write_json(RUNG_OUTPUT / "slice_summary.json", slice_summary)
    return {"g1": g1_summary, "slices": slice_summary, "long_path": long_path}


def slice_row(payload, size, chain, members, selection, geometry: ParentGeometry) -> dict:
    """One derived rung result for one trial, with its set metrics precomputed."""
    disposition = "ok" if selection.gate_passed else "winning_fit_gate_failed"
    true_node = payload["true_parent_node_id"]
    rank = selection.true_location_rank
    order = selection.order_node_ids
    failed = disposition != "ok"

    row = {
        "pool_size": size,
        "chain": "none" if chain is None else chain,
        "estimator": payload["estimator"],
        "case_id": payload["case_id"],
        "state_id": payload["state_id"],
        "sigma_mm": payload["sigma_mm"],
        "replicate": payload["replicate"],
        "magnitude_fraction": payload["magnitude_fraction"],
        "true_parent_node_id": true_node,
        "predicted_parent_node_id": "" if failed else selection.winner_node_id,
        "true_location_rank": rank,
        "tie_set_size": len(selection.tie_set_node_ids),
        "disposition": disposition,
        "winner_q_hat": "" if failed else selection.q_hat,
        "true_magnitude_m3s": payload["true_magnitude_m3s"],
        "relative_magnitude_error": "",
        "graph_distance_m": "",
        "graph_distance_hops": "",
        "correct": False if failed else selection.winner_node_id == true_node,
        "top10": json.dumps(order[:10], separators=(",", ":")),
    }
    if not failed:
        true_magnitude = float(payload["true_magnitude_m3s"])
        row["relative_magnitude_error"] = abs(selection.q_hat - true_magnitude) / true_magnitude
        row["graph_distance_m"] = geometry.distance_m(true_node, selection.winner_node_id)
        row["graph_distance_hops"] = geometry.distance_hops(true_node, selection.winner_node_id)
    # A failed slice winner is not covered at any k; the burden of the set it
    # would have handed a crew is still well defined, so it is still reported.
    for k in TOP_K:
        row[f"covered_k{k}"] = (not failed) and 0 < rank <= k
    for k in CURVE_K:
        row[f"covered_curve_k{k}"] = (not failed) and 0 < rank <= k
        row[f"burden_k{k}_m"] = (
            geometry.burden_m(tuple(order[: min(k, size)])) if k <= size else ""
        )
    return row


# --------------------------------------------------------------------------
# B4 tables
# --------------------------------------------------------------------------
def magnitude_band(fraction: float) -> str:
    return "exploratory" if float(fraction) == EXPLORATORY_MAGNITUDE else "headline"


def coerce_bool(series: pd.Series) -> pd.Series:
    """Booleans read back from CSV, whether pandas inferred them or not."""
    if series.dtype == bool:
        return series
    mapped = series.astype(str).str.strip().map({"True": True, "False": False})
    require(not mapped.isna().any(), "boolean_column_unparsed",
            column=str(series.name), sample=sorted(set(series.astype(str)))[:5])
    return mapped.astype(bool)


def band(frame: pd.DataFrame, column: str) -> dict:
    """Mean and 5th-95th percentile across chains, the declared chained summary."""
    values = frame[column].to_numpy(dtype=float)
    finite = values[np.isfinite(values)]
    if finite.size == 0:
        return {"mean": float("nan"), "p5": float("nan"), "p95": float("nan"), "chains": 0}
    return {
        "mean": float(np.mean(finite)),
        "p5": float(np.quantile(finite, 0.05)),
        "p95": float(np.quantile(finite, 0.95)),
        "chains": int(finite.size),
    }


def macro_average(frame: pd.DataFrame, value: str, how: str = "mean") -> float:
    """Per-location statistic first, then the unweighted mean over locations."""
    if frame.empty:
        return float("nan")
    column = frame[value]
    if column.dtype == bool:
        column = column.astype(float)
    grouped = column.groupby(frame["true_parent_node_id"], observed=True)
    if how == "mean":
        per_location = grouped.mean()
    elif how == "median":
        per_location = grouped.median()
    elif how == "p90":
        per_location = grouped.quantile(0.9)
    else:
        raise ValueError(f"unknown aggregation: {how}")
    finite = per_location.to_numpy(dtype=float)
    finite = finite[np.isfinite(finite)]
    return float(np.mean(finite)) if finite.size else float("nan")


def pool_groups(frame: pd.DataFrame):
    """Yield (pool_size, chain, subframe) for every derived rung."""
    for size in sorted(frame["pool_size"].unique()):
        subset = frame[frame["pool_size"] == size]
        if size in SINGLE_SIZES:
            yield int(size), None, subset
        else:
            for chain in sorted(subset["chain"].unique()):
                yield int(size), int(chain), subset[subset["chain"] == chain]


def summarise_over_chains(records: list[dict], keys: list[str], values: list[str]) -> list[dict]:
    """Collapse per-chain rows into mean and 5th-95th percentile rows."""
    frame = pd.DataFrame(records)
    output = []
    for group_key, group in frame.groupby(keys, observed=True, dropna=False):
        group_key = group_key if isinstance(group_key, tuple) else (group_key,)
        row = dict(zip(keys, group_key))
        size = int(row["pool_size"])
        row["chains"] = 1 if size in SINGLE_SIZES else len(group)
        for value in values:
            if size in SINGLE_SIZES:
                row[value] = float(group[value].iloc[0])
                row[f"{value}_p5"] = ""
                row[f"{value}_p95"] = ""
            else:
                stats_ = band(group, value)
                row[value] = stats_["mean"]
                row[f"{value}_p5"] = stats_["p5"]
                row[f"{value}_p95"] = stats_["p95"]
        output.append(row)
    return output


def build_point_tables(frame: pd.DataFrame) -> dict:
    per_chain_top1, per_chain_distance, per_chain_magnitude = [], [], []
    for size, chain, subset in pool_groups(frame):
        for estimator in METHODS:
            for label in ("headline", "exploratory"):
                selected = subset[
                    (subset["estimator"] == estimator) & (subset["magnitude_band"] == label)
                ]
                if selected.empty:
                    continue
                base = {
                    "pool_size": size,
                    "chain": "none" if chain is None else chain,
                    "estimator": estimator,
                    "magnitude_band": label,
                }
                failed = int((selected["disposition"] != "ok").sum())
                per_chain_top1.append({
                    **base,
                    "top1_accuracy": macro_average(selected, "correct"),
                    "chance": 1.0 / size,
                    "n_trials": int(len(selected)),
                    "winning_fit_gate_failed": failed,
                })
                scored = selected[selected["disposition"] == "ok"]
                per_chain_distance.append({
                    **base,
                    "distance_error_median_m": macro_average(scored, "graph_distance_m", "median"),
                    "distance_error_p90_m": macro_average(scored, "graph_distance_m", "p90"),
                    "distance_error_median_hops": macro_average(
                        scored, "graph_distance_hops", "median"
                    ),
                    "n_trials": int(len(selected)),
                    "n_scored": int(len(scored)),
                    "winning_fit_gate_failed": failed,
                })
                values = scored["relative_magnitude_error"].to_numpy(dtype=float)
                values = values[np.isfinite(values)]
                per_chain_magnitude.append({
                    **base,
                    "relative_error_mean": float(np.mean(values)) if values.size else float("nan"),
                    "relative_error_median": float(np.median(values)) if values.size else float("nan"),
                    "relative_error_iqr": (
                        float(np.quantile(values, 0.75) - np.quantile(values, 0.25))
                        if values.size else float("nan")
                    ),
                    "n_trials": int(len(selected)),
                    "n_scored": int(values.size),
                    "winning_fit_gate_failed": failed,
                })

    keys = ["pool_size", "chain", "estimator", "magnitude_band"]
    group_keys = ["pool_size", "estimator", "magnitude_band"]
    top1 = summarise_over_chains(per_chain_top1, group_keys,
                                 ["top1_accuracy", "chance", "n_trials", "winning_fit_gate_failed"])
    distance = summarise_over_chains(
        per_chain_distance, group_keys,
        ["distance_error_median_m", "distance_error_p90_m", "distance_error_median_hops",
         "n_trials", "n_scored", "winning_fit_gate_failed"],
    )
    magnitude = summarise_over_chains(
        per_chain_magnitude, group_keys,
        ["relative_error_mean", "relative_error_median", "relative_error_iqr",
         "n_trials", "n_scored", "winning_fit_gate_failed"],
    )
    write_csv(TABLES_OUTPUT / "point_top1_accuracy.csv", sort_rows(top1))
    write_csv(TABLES_OUTPUT / "point_distance_error.csv", sort_rows(distance))
    write_csv(TABLES_OUTPUT / "point_magnitude_error.csv", sort_rows(magnitude))
    write_csv(TABLES_OUTPUT / "point_top1_per_chain.csv", sort_rows(per_chain_top1, keys))
    return {"top1": top1, "distance": distance, "magnitude": magnitude}


def build_set_tables(frame: pd.DataFrame) -> dict:
    per_chain, per_chain_curve = [], []
    for size, chain, subset in pool_groups(frame):
        for estimator in METHODS:
            selected = subset[
                (subset["estimator"] == estimator) & (subset["magnitude_band"] == "headline")
            ]
            if selected.empty:
                continue
            base = {
                "pool_size": size,
                "chain": "none" if chain is None else chain,
                "estimator": estimator,
            }
            for k in TOP_K:
                if k >= size:
                    continue
                per_chain.append({
                    **base,
                    "k": k,
                    "coverage": macro_average(selected, f"covered_k{k}"),
                    "burden_m": macro_average(selected, f"burden_k{k}_m"),
                    "burden_fraction_of_network": macro_average(selected, f"burden_k{k}_m")
                    / PARENT_TOTAL_LENGTH[0],
                    "n_trials": int(len(selected)),
                    "winning_fit_gate_failed": int((selected["disposition"] != "ok").sum()),
                })
            for k in CURVE_K:
                if k > size:
                    continue
                per_chain_curve.append({
                    **base,
                    "k": k,
                    "coverage": macro_average(selected, f"covered_curve_k{k}"),
                    "burden_m": macro_average(selected, f"burden_k{k}_m"),
                })

    table = summarise_over_chains(
        per_chain, ["pool_size", "estimator", "k"],
        ["coverage", "burden_m", "burden_fraction_of_network", "n_trials",
         "winning_fit_gate_failed"],
    )
    curve = summarise_over_chains(
        per_chain_curve, ["pool_size", "estimator", "k"], ["coverage", "burden_m"]
    )
    write_csv(TABLES_OUTPUT / "set_coverage_burden.csv", sort_rows(table))
    write_csv(TABLES_OUTPUT / "set_coverage_burden_curve.csv", sort_rows(curve))
    return {"coverage_burden": table, "curve": curve}


PARENT_TOTAL_LENGTH = [1.0]


def sort_rows(rows: list[dict], keys: list[str] | None = None) -> list[dict]:
    keys = keys or ["pool_size", "estimator", "magnitude_band", "k"]
    present = [key for key in keys if rows and key in rows[0]]
    return sorted(rows, key=lambda row: tuple(str(row[key]) for key in present))


# --------------------------------------------------------------------------
# structural and diagnostic
# --------------------------------------------------------------------------
def build_structural_tables(context, catalog, frame: pd.DataFrame) -> dict:
    tensor = np.load(POOL_A, mmap_mode="r", allow_pickle=False)
    pool = canonical_pool(context)
    position = {node: index for index, node in enumerate(pool)}
    magnitudes = (
        frame[["state_id", "magnitude_fraction", "true_magnitude_m3s"]]
        .drop_duplicates()
        .astype({"state_id": int, "magnitude_fraction": float, "true_magnitude_m3s": float})
    )
    magnitude_lookup: dict[tuple[int, float], float] = {}
    for row in magnitudes.itertuples():
        key = (int(row.state_id), float(row.magnitude_fraction))
        previous = magnitude_lookup.setdefault(key, float(row.true_magnitude_m3s))
        # The leak magnitude is fraction x consumer total, so it is a function of
        # the state and the fraction alone. If that ever stopped holding, the
        # separability table would silently use one location's magnitude for all.
        require(previous == float(row.true_magnitude_m3s), "separability_magnitude_unique",
                state=key[0], fraction=key[1], seen=previous, also=float(row.true_magnitude_m3s))
    fractions = sorted({fraction for _, fraction in magnitude_lookup})

    distances_by_state, families = {}, []
    for state in CONFIG.states:
        matrix = np.asarray(tensor[CONFIG.states.index(state)], dtype=float)
        whitened = whiten_columns(matrix, SEPARABILITY_NOISE_SD**2)
        distances_by_state[state] = pse.separability_matrix(whitened, list(range(len(pool))))
        labels = pse.single_linkage_families(matrix, FAMILY_THRESHOLD)
        sizes = pse.family_sizes(labels)
        families.append({
            "state_id": state,
            "threshold": FAMILY_THRESHOLD,
            "pool_size": len(pool),
            "n_families": int(len(np.unique(labels))),
            "largest_family": int(np.max(sizes)),
            "singletons": int(np.sum(sizes == 1)),
            "note": "descriptive only; single-linkage chaining is not used as evidence",
        })

    per_chain = []
    for size, chain, members in catalog:
        member_positions = [position[node] for node in members]
        member_index = {node: index for index, node in enumerate(members)}
        for state in CONFIG.states:
            block = distances_by_state[state][np.ix_(member_positions, member_positions)]
            for fraction in fractions:
                magnitude = magnitude_lookup.get((state, fraction))
                if magnitude is None:
                    continue
                mask = pse.separability_sets(block, magnitude, pse.SEPARABILITY_ALPHA)
                for node in CD_CONFIG.truth_ids:
                    per_chain.append({
                        "pool_size": size,
                        "chain": "none" if chain is None else chain,
                        "state_id": state,
                        "magnitude_fraction": fraction,
                        "magnitude_band": magnitude_band(fraction),
                        "true_parent_node_id": node,
                        "separability_set_size": int(mask[member_index[node]].sum()),
                    })

    table = summarise_over_chains(
        per_chain,
        ["pool_size", "state_id", "magnitude_fraction", "magnitude_band", "true_parent_node_id"],
        ["separability_set_size"],
    )
    write_csv(TABLES_OUTPUT / "structural_separability_sets.csv",
              sort_rows(table, ["pool_size", "state_id", "magnitude_fraction",
                                "true_parent_node_id"]))
    write_csv(TABLES_OUTPUT / "structural_single_linkage_families.csv", families)
    write_json(TABLES_OUTPUT / "structural_parameters.json", {
        "separability_alpha": pse.SEPARABILITY_ALPHA,
        "separability_critical_distance": pse.separability_critical_distance(),
        "noise_sd_m": SEPARABILITY_NOISE_SD,
        "noise_sd_mm": SEPARABILITY_NOISE_SD * 1000.0,
        "noise_basis": "retained noise level, equal to the repository sensor-noise constant",
        "whitening": "pilot_objectives.whiten_columns with isotropic noise variance",
        "distance": "point_set_estimation.separability_matrix (amplitude-adjusted)",
        "family_threshold": FAMILY_THRESHOLD,
        "family_linkage": "single, descriptive only",
        "tensor_sha256": sha256_of(POOL_A),
    })
    return {"separability": table, "families": families, "per_chain": per_chain}


def build_diagnostic_tables(run_dir: Path, context, catalog, frame: pd.DataFrame) -> dict:
    pool = canonical_pool(context)
    low_demand, definition = low_demand_stratum_178(context, pool)

    unacceptable_by_trial = []
    for payload in stream_payloads(run_dir / "candidate_records.jsonl"):
        if payload["estimator"] != "nonlinear_one_sparse":
            continue
        unacceptable_by_trial.append(
            {record["node_id"] for record in payload["candidate_records"]
             if not record["hydraulically_acceptable"]}
        )

    per_chain = []
    for size, chain, members in catalog:
        member_set = set(members)
        low_in_pool = member_set & low_demand
        fits_all = len(unacceptable_by_trial) * len(member_set)
        fits_low = len(unacceptable_by_trial) * len(low_in_pool)
        fits_other = fits_all - fits_low
        bad_all = sum(len(bad & member_set) for bad in unacceptable_by_trial)
        bad_low = sum(len(bad & low_in_pool) for bad in unacceptable_by_trial)
        per_chain.append({
            "pool_size": size,
            "chain": "none" if chain is None else chain,
            "nonlinear_trials": len(unacceptable_by_trial),
            "in_pool_fits": fits_all,
            "unacceptable_fits": bad_all,
            "unacceptable_rate": bad_all / fits_all if fits_all else float("nan"),
            "low_demand_in_pool": len(low_in_pool),
            "low_demand_fits": fits_low,
            "low_demand_unacceptable": bad_low,
            "low_demand_rate": bad_low / fits_low if fits_low else float("nan"),
            "other_fits": fits_other,
            "other_unacceptable": bad_all - bad_low,
            "other_rate": (bad_all - bad_low) / fits_other if fits_other else float("nan"),
        })
    unacceptable = summarise_over_chains(
        per_chain, ["pool_size"],
        ["nonlinear_trials", "in_pool_fits", "unacceptable_fits", "unacceptable_rate",
         "low_demand_in_pool", "low_demand_fits", "low_demand_unacceptable",
         "low_demand_rate", "other_fits", "other_unacceptable", "other_rate"],
    )

    ties = []
    for size, chain, subset in pool_groups(frame):
        for estimator in METHODS:
            selected = subset[subset["estimator"] == estimator]
            ties.append({
                "pool_size": size,
                "chain": "none" if chain is None else chain,
                "estimator": estimator,
                "trials": int(len(selected)),
                "tied_trials": int((selected["tie_set_size"] > 1).sum()),
                "all_tied_trials": int((selected["tie_set_size"] == size).sum()),
                "tied_fraction": float((selected["tie_set_size"] > 1).mean()),
                "winning_fit_gate_failed": int((selected["disposition"] != "ok").sum()),
            })
    tie_table = summarise_over_chains(
        ties, ["pool_size", "estimator"],
        ["trials", "tied_trials", "all_tied_trials", "tied_fraction",
         "winning_fit_gate_failed"],
    )

    write_csv(TABLES_OUTPUT / "diagnostic_unacceptable_fits.csv", sort_rows(unacceptable))
    write_csv(TABLES_OUTPUT / "diagnostic_ties_and_gate_failures.csv", sort_rows(tie_table))
    write_json(TABLES_OUTPUT / "diagnostic_low_demand_definition.json", definition)
    return {"unacceptable": unacceptable, "ties": tie_table, "low_demand": definition}


def low_demand_stratum_178(context, pool) -> tuple[set[str], dict]:
    """Bottom quartile of state-114 base demand among the 178, as declared."""
    position = context.states.state_ids.index(114)
    demands = context.demands[CD_CONFIG.arm]["controlled"][position]
    ranked = sorted(
        (float(demands[context.arm_indices[CD_CONFIG.arm][node]]), node) for node in pool
    )
    count = math.ceil(len(pool) / 4)
    chosen = {node for _, node in ranked[:count]}
    return chosen, {
        "definition": "lowest ceil(178/4) candidates by (state-114 demand, node ID)",
        "defined_on": "the full 178 pool, then intersected with each smaller pool",
        "count": count,
        "maximum_selected_demand_m3s": max(value for value, node in ranked if node in chosen),
        "selected_node_ids": sorted(chosen),
    }


# --------------------------------------------------------------------------
# primary claim and H2
# --------------------------------------------------------------------------
def primary_claim(frame: pd.DataFrame) -> dict:
    headline = frame[
        (frame["magnitude_band"] == "headline")
        & (frame["pool_size"].isin([9, 178]))
        & (frame["chain"] == "none")
    ].copy()
    headline["state_id"] = headline["state_id"].astype(int)
    headline["scenario_id"] = headline["case_id"]
    headline["replicate_id"] = (
        headline["sigma_mm"].astype(str) + "_" + headline["replicate"].astype(str)
    )
    headline["pool_label"] = headline["pool_size"].astype(int).astype(str)
    headline["correct_value"] = headline["correct"].astype(float)

    results = {}
    for estimator in METHODS:
        subset = headline[headline["estimator"] == estimator]
        outcome = paired_contrast_bootstrap(
            subset,
            method_column="pool_label",
            method_a="178",
            method_b="9",
            value_column="correct_value",
        )
        top1 = {
            label: macro_average(subset[subset["pool_label"] == label], "correct")
            for label in ("9", "178")
        }
        verdict = (
            "supported"
            if outcome.ci_high < -EQUIVALENCE_MARGIN
            else "equivalent"
            if outcome.ci_low >= -EQUIVALENCE_MARGIN and outcome.ci_high <= EQUIVALENCE_MARGIN
            else "inconclusive"
        )
        results[estimator] = {
            **outcome.as_dict(),
            "macro_top1_p9": top1["9"],
            "macro_top1_p178": top1["178"],
            "macro_difference": top1["178"] - top1["9"],
            "chance_p9": 1 / 9,
            "chance_p178": 1 / 178,
            "verdict": verdict,
            "trials_per_pool": int(len(subset) / 2),
        }
    return {
        "claim": "top-1 at P = 178 minus top-1 at P = 9, per estimator, headline magnitudes",
        "equivalence_margin": EQUIVALENCE_MARGIN,
        "decision_rule": (
            "supported if the upper bound is below -0.05; equivalent if the whole "
            "CI lies within +/-0.05; otherwise inconclusive"
        ),
        "bootstrap": {
            "implementation": "research_pipeline.hierarchical_bootstrap.paired_contrast_bootstrap",
            "resamples_B": 2000,
            "seed": 20260802,
            "confidence": 0.95,
            "clustering": "state_id -> scenario_id (case) -> replicate_id (sigma, replicate)",
            "point_estimate_basis": (
                "bootstrap point estimate is the unweighted paired difference; the "
                "macro-averaged difference over the 9 truth locations is reported "
                "alongside it"
            ),
        },
        "per_estimator": results,
    }


def h2_spearman(frame: pd.DataFrame, separability_rows: list[dict]) -> dict:
    separability = pd.DataFrame(separability_rows)
    separability = separability[separability["magnitude_band"] == "headline"]
    grouped = (
        separability.groupby(["pool_size", "true_parent_node_id"], observed=True)[
            "separability_set_size"
        ]
        .mean()
        .reset_index()
    )
    headline = frame[frame["magnitude_band"] == "headline"]
    results = {}
    for estimator in METHODS:
        subset = headline[headline["estimator"] == estimator]
        accuracy = (
            subset.groupby(["pool_size", "true_parent_node_id"], observed=True)["correct"]
            .mean()
            .reset_index()
            .rename(columns={"correct": "top1"})
        )
        merged = grouped.merge(accuracy, on=["pool_size", "true_parent_node_id"])
        rho, p_value = stats.spearmanr(
            merged["separability_set_size"], merged["top1"]
        )
        results[estimator] = {
            "spearman_rho": float(rho),
            "p_value": float(p_value),
            "n_points": int(len(merged)),
            "direction": "negative" if rho < 0 else "positive",
        }
    return {
        "hypothesis": "H2: the decrease tracks the size of the true node's separability set",
        "status": "descriptive only, as pre-declared",
        "unit": "pool size x truth location",
        "per_estimator": results,
    }


# --------------------------------------------------------------------------
# orchestration
# --------------------------------------------------------------------------
def manifest(purpose: str, started: float, extra: dict) -> dict:
    return {
        "schema_version": 1,
        "purpose": purpose,
        "status": "complete",
        "generated_at": utc_now(),
        "wall_clock_seconds": time.perf_counter() - started,
        "predeclaration_commit": STAGE2_COMMIT,
        "predeclaration_sha256": CD_CONFIG.predeclaration_sha256,
        "addendum_01_commit": STAGE2_COMMIT,
        "addendum_01_sha256": CD_CONFIG.addendum_01_sha256,
        "addendum_02_commit": STAGE2_COMMIT,
        "addendum_02_sha256": CD_CONFIG.addendum_02_sha256,
        "governing_addendum": "CANDIDATE_DENSITY_ADDENDUM_02.md",
        "code_commit": git("rev-parse", "HEAD"),
        "code_provenance": code_provenance(),
        "package_versions": package_versions(),
        "seeds": {"chain": CD_CONFIG.chain_seed, "bootstrap": 20260802},
        "input_sha256": file_hashes(manifest_inputs()),
        **extra,
    }


def run_derivation(run_dir: Path = STAGE2_OUTPUT) -> dict:
    started = time.perf_counter()
    require((run_dir / "RUN_COMPLETE.json").exists(), "b_run_complete_present", path=str(run_dir))
    manifest_json = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    require(manifest_json["status"] == "complete", "b_run_status",
            actual=manifest_json["status"])

    context = study_context()
    pool = canonical_pool(context)
    catalog = pool_catalog(context)
    geometry = ParentGeometry(context)
    PARENT_TOTAL_LENGTH[0] = geometry.total_length_m
    RUNG_OUTPUT.mkdir(parents=True, exist_ok=True)
    TABLES_OUTPUT.mkdir(parents=True, exist_ok=True)

    print("B1: integrity", flush=True)
    integrity = b1_integrity(run_dir, context, pool)
    write_json(RUNG_OUTPUT / "integrity.json", integrity)

    print("B2/B3: full G1 and slice derivation", flush=True)
    derived = derive_slices_and_g1(run_dir, context, catalog, geometry)

    print("B4: tables", flush=True)
    frame = pd.read_csv(derived["long_path"], low_memory=False)
    frame["magnitude_band"] = frame["magnitude_fraction"].map(magnitude_band)
    frame["chain"] = frame["chain"].astype(str)
    # ``astype(bool)`` on an object column of "True"/"False" strings silently
    # yields all-True, which would make every point metric perfect. Coerce the
    # boolean columns explicitly instead.
    for column in ["correct", *[f"covered_k{k}" for k in TOP_K],
                   *[f"covered_curve_k{k}" for k in CURVE_K]]:
        frame[column] = coerce_bool(frame[column])

    point = build_point_tables(frame)
    sets = build_set_tables(frame)
    structural = build_structural_tables(context, catalog, frame)
    diagnostic = build_diagnostic_tables(run_dir, context, catalog, frame)
    claim = primary_claim(frame)
    h2 = h2_spearman(frame, structural["per_chain"])
    write_json(TABLES_OUTPUT / "primary_claim.json", claim)
    write_json(TABLES_OUTPUT / "h2_separability_spearman.json", h2)

    rung_outputs = [
        RUNG_OUTPUT / "integrity.json",
        RUNG_OUTPUT / "slice_summary.json",
        RUNG_OUTPUT / "slices_long.csv.gz",
        RUNG_OUTPUT / "g1_full" / "g1_full_rows.csv",
        RUNG_OUTPUT / "g1_full" / "g1_summary.json",
    ]
    write_json(RUNG_OUTPUT / "manifest.json", manifest(
        "Candidate-density Stage 2 Part B: integrity, full G1, and rung slices",
        started,
        {
            "source_run": run_dir.relative_to(ROOT).as_posix(),
            "source_run_sha256": {
                "case_results.csv": sha256_of(run_dir / "case_results.csv"),
                "candidate_records.csv.gz": sha256_of(run_dir / "candidate_records.csv.gz"),
            },
            "gate_results": {"B1_integrity": integrity, "B2_g1_full": derived["g1"]},
            "slice_summary": derived["slices"],
            "output_sha256": {
                path.relative_to(RUNG_OUTPUT).as_posix(): sha256_of(path)
                for path in rung_outputs if path.exists()
            },
        },
    ))
    table_paths = sorted(p for p in TABLES_OUTPUT.iterdir()
                         if p.is_file() and p.name != "manifest.json")
    write_json(TABLES_OUTPUT / "manifest.json", manifest(
        "Candidate-density Stage 2 Part B: declared metric tables",
        started,
        {
            "source_slices": (RUNG_OUTPUT / "slices_long.csv.gz").relative_to(ROOT).as_posix(),
            "source_slices_sha256": sha256_of(RUNG_OUTPUT / "slices_long.csv.gz"),
            "reporting_rules": {
                "macro_average": "per truth location, then unweighted mean over the 9",
                "headline_magnitudes": list(HEADLINE_MAGNITUDES),
                "exploratory_magnitude": EXPLORATORY_MAGNITUDE,
                "chained_summary": "mean with 5th-95th percentile across the 50 chains",
                "top_k_reported_where": "k < P",
                "gate_failed_handling": (
                    "counted as incorrect for point metrics and not covered at any "
                    "k for set metrics; prediction, distance and magnitude columns "
                    "are blank, and every table reports n and the gate-failed count"
                ),
            },
            "primary_claim": claim,
            "h2": h2,
            "output_sha256": {p.name: sha256_of(p) for p in table_paths},
        },
    ))

    return {
        "integrity": integrity,
        "g1": derived["g1"],
        "slices": derived["slices"],
        "point": point,
        "sets": sets,
        "structural": {"families": structural["families"]},
        "diagnostic": diagnostic,
        "primary_claim": claim,
        "h2": h2,
        "wall_clock_seconds": time.perf_counter() - started,
    }
