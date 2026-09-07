#!/usr/bin/env python3
"""Audit what the ``nnls_bvls`` row of the point-versus-set package actually is.

82.1% of the "NNLS" solves in the raw-column package did not come out of
``scipy.optimize.nnls``; they came out of the fallback. That makes the row label a
claim about provenance that has to be checked rather than asserted, and it is a
gate on how the whole section is written: if the fallback solves a *different*
optimisation problem, the row is a different estimator and every sentence about
"NNLS" is wrong in substance rather than merely in name.

Four questions, four independently-checkable answers:

1. **What bounds is the fallback invoked with?** Read off the source text of the
   wrapper rather than from memory, so the answer cannot drift from the code.
2. **What triggers the fallback?** Censused over the full grid by replaying the
   exact per-state noise stream the runner used. The replay is validated against
   the stored ``scores.npy`` and against ``failures.csv`` before any count is
   believed.
3. **Was the fallback path live when the mid-year 43.2% / 68.2% figures were
   produced?** Answered from the code that produced them and from the commit
   history, not from recollection.
4. **How much of the A0 -> C2a difference is numerical?** NNLS is exactly
   scale-equivariant under positive column scaling, so in exact arithmetic the two
   arms are the *same estimator* and any difference is solver noise. Quantified
   against both stored packages and re-checked in float64.

Nothing here modifies an estimator, a solver, a placement, or a stored package.
"""

from __future__ import annotations

import argparse
import inspect
import json
import re
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
for _path in (ROOT / "scripts", ROOT / "forward-model-refined", ROOT / "inverse-model"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from research_pipeline import point_set_estimation as pse  # noqa: E402
from research_pipeline.pilot_evaluation import generate_state_observations, localise_nnls  # noqa: E402
from research_pipeline.pilot_masks import build_default_masks  # noqa: E402
from research_pipeline.pilot_state_generator import PilotStateConfig, generate_states  # noqa: E402
from utils.loaders import load_network_from_json  # noqa: E402

# Mirrors of the runner's frozen constants. Imported by value rather than by
# reference so that a replay drift shows up as a mismatch against the stored
# package instead of silently tracking a changed runner.
MAGNITUDE_FRACTIONS: tuple[float, ...] = (0.05, 0.10, 0.20)
N_NOISE_REPLICATES: int = 30
SENSOR_NOISE_SD: float = 1e-4
STUDY_SEED: int = 20260814

#: Escalation ladder for "would a bigger iteration cap have avoided the fallback?"
MAXITER_LADDER: tuple[int, ...] = (1000, 5000, 20000)

#: Failing rows drawn for the expensive escalation and agreement diagnostics.
ESCALATION_SUBSAMPLE: int = 300
AGREEMENT_SUBSAMPLE: int = 3000
AUDIT_SEED: int = 20260916

#: Rows re-solved in float64 for the scale-equivariance check, per column scaling.
EQUIVARIANCE_SUBSAMPLE: int = 4000

DATASET = "titahi_bay_gloaming_hill_n45_sensors12"


def state_seed(state_id: str, salt: int) -> int:
    """Byte-identical copy of the runner's per-state seed derivation."""
    import zlib

    digest = zlib.crc32(state_id.encode("utf-8"))
    return int((digest ^ (int(salt) & 0xFFFFFFFF)) % (2**32))


# --- question 1: the bounds --------------------------------------------------


def read_fallback_bounds() -> dict:
    """Extract the fallback call and its bounds from the wrapper's own source.

    Reading the source text rather than restating the bounds is deliberate: the
    single fact this whole audit gates on is what ``bounds=`` is set to, and a
    hand-copied answer would be exactly as trustworthy as the row label that
    turned out to need auditing.
    """
    source_file = Path(inspect.getsourcefile(localise_nnls))
    source, first_line = inspect.getsourcelines(localise_nnls)
    text = "".join(source)

    # A naive ``\([^)]*\)`` stops at the first close paren, which lands inside
    # ``bounds=(0.0, np.inf)`` and silently truncates the very argument list this
    # function exists to read. Scan for the balanced close instead.
    start = text.find("lsq_linear(")
    if start < 0:
        raise RuntimeError("no lsq_linear call found in localise_nnls; the fallback path has changed")
    depth = 0
    for position in range(start + len("lsq_linear"), len(text)):
        if text[position] == "(":
            depth += 1
        elif text[position] == ")":
            depth -= 1
            if depth == 0:
                stop = position + 1
                break
    else:
        raise RuntimeError("unbalanced parentheses in the localise_nnls fallback call")
    call_text = text[start:stop]
    offset = text[:start].count("\n")

    bounds = re.search(r"bounds\s*=\s*\(([^)]*)\)", call_text)
    method = re.search(r"method\s*=\s*[\"']([a-z_]+)[\"']", call_text)
    if bounds is None:
        raise RuntimeError(f"fallback call has no explicit bounds: {call_text}")

    lower_text, upper_text = (part.strip() for part in bounds.group(1).split(","))
    lower = float(eval(lower_text, {"np": np, "__builtins__": {}}))  # noqa: S307 - literal from our own source
    upper = float(eval(upper_text, {"np": np, "__builtins__": {}}))  # noqa: S307

    return {
        "file": str(source_file.relative_to(ROOT)).replace("\\", "/"),
        "line": int(first_line + offset),
        "call": " ".join(call_text.split()),
        "lower_bound": lower,
        "upper_bound": upper,
        "lower_bound_text": lower_text,
        "upper_bound_text": upper_text,
        "method": method.group(1) if method else None,
        "per_column_bounds": False,
        "same_feasible_set_as_nnls": bool(lower == 0.0 and np.isinf(upper) and upper > 0.0),
    }


# --- replay infrastructure ---------------------------------------------------


def load_dataset():
    dataset_dir = ROOT / "data" / "current" / DATASET
    network = load_network_from_json(dataset_dir / "network.json")
    sensors = pd.read_csv(dataset_dir / "sensor_nodes.csv")["sensor_node"].astype(int).tolist()
    masks = build_default_masks(network.num_nodes)
    return network, sensors, masks.leak_candidate_indices()


def classify_failure(error: BaseException) -> str:
    """Name the trigger in the terms the audit reports it in."""
    name = type(error).__name__
    message = str(error)
    if isinstance(error, np.linalg.LinAlgError):
        return "linalg_singular_active_set" if "singular" in message.lower() else f"linalg_other:{message[:40]}"
    if "Maximum number of iterations" in message:
        return "maxiter_reached"
    return f"{name}:{message[:40]}"


def census_state(
    A_S: np.ndarray,
    Y: np.ndarray,
    scaling: str,
    maxiter: int,
) -> tuple[list[str], np.ndarray, np.ndarray]:
    """Per-row trigger label plus the two solutions, for one observation block.

    Returns ``(triggers, x_pipeline, x_bvls)``. ``x_pipeline`` is exactly what the
    shipped wrapper produces (NNLS where it succeeded, BVLS where it did not);
    ``x_bvls`` is BVLS everywhere, which is the arm Task 3 proposes.
    """
    from scipy.optimize import lsq_linear, nnls

    A_fit, _ = pse.scale_columns(A_S, scaling)
    triggers: list[str] = []
    x_pipeline = np.empty((Y.shape[0], A_fit.shape[1]), dtype=float)
    x_bvls = np.empty_like(x_pipeline)
    for index, row in enumerate(Y):
        try:
            x_pipeline[index] = nnls(A_fit, row, maxiter=maxiter)[0]
            triggers.append("nnls_converged")
        except (RuntimeError, np.linalg.LinAlgError) as error:
            triggers.append(classify_failure(error))
            x_pipeline[index] = lsq_linear(A_fit, row, bounds=(0.0, np.inf), method="bvls").x
        x_bvls[index] = lsq_linear(A_fit, row, bounds=(0.0, np.inf), method="bvls").x
    return triggers, x_pipeline, x_bvls


def relative_kkt_violation(A: np.ndarray, x: np.ndarray, y: np.ndarray) -> float:
    """Scale-free stationarity residual for ``min ||Ax - y||`` subject to ``x >= 0``.

    The raw gradient is meaningless on its own here: column norms span four orders
    of magnitude, so an absolute tolerance would grade the strong columns and the
    weak ones on completely different scales. Dividing by ``max|A^T y|`` puts every
    row on the same footing.
    """
    gradient = A.T @ (A @ x - y)
    scale = float(np.max(np.abs(A.T @ y)))
    if scale <= 0.0:
        return 0.0
    support = x > 0.0
    stationarity = float(np.max(np.abs(gradient[support]))) if support.any() else 0.0
    dual = float(np.max(np.maximum(-gradient[~support], 0.0))) if (~support).any() else 0.0
    return float(max(stationarity, dual) / scale)


def run_census(scaling: str, package: Path, progress: bool = True) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Replay every NNLS solve in one package and label its trigger.

    The replay is only trustworthy if it lands on the same numbers the package was
    built from, so the reproduction check against ``scores.npy`` is run first and
    its result is carried into the manifest.
    """
    started = time.time()
    network, sensors, leak_nodes = load_dataset()
    partitions = generate_states(network, build_default_masks(network.num_nodes), PilotStateConfig(seed=STUDY_SEED))
    all_states = list(partitions.design) + list(partitions.validation) + list(partitions.locked_test)

    stored_trials = pd.read_csv(package / "trials.csv.gz")
    stored_scores = np.load(package / "scores.npy", mmap_mode="r")
    stored_nnls = stored_trials["method"].to_numpy() == "nnls_bvls"
    stored_index = {
        (state, scenario, int(replicate)): position
        for position, (state, scenario, replicate) in enumerate(
            zip(
                stored_trials.loc[stored_nnls, "state_id"],
                stored_trials.loc[stored_nnls, "scenario_id"],
                stored_trials.loc[stored_nnls, "replicate_id"],
            )
        )
    }
    stored_rows = np.flatnonzero(stored_nnls)

    rng = np.random.default_rng(AUDIT_SEED)
    records: list[dict] = []
    agreement: list[dict] = []
    max_score_deviation = 0.0
    n_compared = 0

    for state in all_states:
        if not state.usable:
            continue
        clean, scenarios, _ = generate_state_observations(network, state, leak_nodes, MAGNITUDE_FRACTIONS)
        if not scenarios:
            continue
        A_S = np.asarray(state.A_nominal, dtype=float)[sensors, :][:, leak_nodes]
        A_fit, norms = pse.scale_columns(A_S, scaling)
        noise_rng = np.random.default_rng(state_seed(state.state_id, STUDY_SEED))

        for replicate in range(N_NOISE_REPLICATES):
            noise = noise_rng.normal(0.0, SENSOR_NOISE_SD, clean.shape)
            Y = (clean + noise)[:, sensors]
            triggers, x_pipeline, x_bvls = census_state(A_S, Y, scaling, maxiter=max(1000, 20 * A_S.shape[1]))

            replay_scores = np.abs(x_pipeline) / norms[None, :]
            for row, scenario in enumerate(scenarios):
                key = (state.state_id, scenario["scenario_id"], replicate)
                position = stored_index.get(key)
                if position is not None:
                    stored = np.asarray(stored_scores[stored_rows[position]], dtype=float)
                    denominator = max(float(np.max(stored)), 1e-30)
                    deviation = float(np.max(np.abs(replay_scores[row] - stored))) / denominator
                    max_score_deviation = max(max_score_deviation, deviation)
                    n_compared += 1

                records.append(
                    {
                        "state_id": state.state_id,
                        "partition": state.partition,
                        "is_model_mismatch": bool(state.is_model_mismatch),
                        "scenario_id": scenario["scenario_id"],
                        "magnitude_fraction": float(scenario["magnitude_fraction"]),
                        "replicate_id": replicate,
                        "trigger": triggers[row],
                    }
                )

            # Solution agreement is a per-row float64 comparison and is sampled
            # rather than censused: the census answers "how often", the sample
            # answers "does it matter", and the second question does not need
            # 90,000 rows to answer.
            for row in rng.choice(len(scenarios), size=min(4, len(scenarios)), replace=False):
                row = int(row)
                y = Y[row]
                agreement.append(
                    {
                        "state_id": state.state_id,
                        "partition": state.partition,
                        "replicate_id": replicate,
                        "trigger": triggers[row],
                        "pipeline_objective": float(np.linalg.norm(A_fit @ x_pipeline[row] - y)),
                        "bvls_objective": float(np.linalg.norm(A_fit @ x_bvls[row] - y)),
                        "pipeline_kkt": relative_kkt_violation(A_fit, x_pipeline[row], y),
                        "bvls_kkt": relative_kkt_violation(A_fit, x_bvls[row], y),
                        "max_abs_coefficient_gap": float(np.max(np.abs(x_pipeline[row] - x_bvls[row]))),
                        "argmax_agrees": bool(
                            np.argmax(np.abs(x_pipeline[row]) / norms) == np.argmax(np.abs(x_bvls[row]) / norms)
                        ),
                        "pipeline_support": int(np.count_nonzero(x_pipeline[row] > 0.0)),
                        "bvls_support": int(np.count_nonzero(x_bvls[row] > 0.0)),
                    }
                )

        if progress:
            print(f"  [{scaling}] {state.state_id} done [{time.time() - started:.0f}s]", flush=True)

    census = pd.DataFrame(records)
    manifest = {
        "column_scaling": scaling,
        "n_solves": int(len(census)),
        "n_rows_compared_against_stored_scores": int(n_compared),
        "max_relative_score_deviation_vs_stored": float(max_score_deviation),
        "replay_reproduces_stored_package": bool(max_score_deviation < 1e-6),
        "census_runtime_s": round(time.time() - started, 1),
    }
    return census, pd.DataFrame(agreement), manifest


# --- question 3: maxiter escalation ------------------------------------------


def escalate_failing_rows(scaling: str, progress: bool = True) -> pd.DataFrame:
    """Would a larger iteration cap have avoided the fallback?

    If the answer is yes, the fallback is a tuning artefact and the fix is a
    number. If the answer is no, the active set genuinely cycles on these columns
    and no cap removes it, which makes an algorithm change the only repair.
    """
    from scipy.optimize import nnls

    network, sensors, leak_nodes = load_dataset()
    partitions = generate_states(network, build_default_masks(network.num_nodes), PilotStateConfig(seed=STUDY_SEED))
    all_states = [s for s in (list(partitions.design) + list(partitions.validation) + list(partitions.locked_test)) if s.usable]

    rng = np.random.default_rng(AUDIT_SEED + 1)
    collected: list[dict] = []
    for state in all_states:
        if len(collected) >= ESCALATION_SUBSAMPLE:
            break
        clean, scenarios, _ = generate_state_observations(network, state, leak_nodes, MAGNITUDE_FRACTIONS)
        if not scenarios:
            continue
        A_S = np.asarray(state.A_nominal, dtype=float)[sensors, :][:, leak_nodes]
        A_fit, _ = pse.scale_columns(A_S, scaling)
        noise_rng = np.random.default_rng(state_seed(state.state_id, STUDY_SEED))
        noise = noise_rng.normal(0.0, SENSOR_NOISE_SD, clean.shape)
        Y = (clean + noise)[:, sensors]

        order = rng.permutation(len(scenarios))
        for row in order:
            if len(collected) >= ESCALATION_SUBSAMPLE:
                break
            row = int(row)
            y = Y[row]
            try:
                nnls(A_fit, y, maxiter=MAXITER_LADDER[0])
                continue
            except (RuntimeError, np.linalg.LinAlgError) as error:
                trigger = classify_failure(error)
            record = {"state_id": state.state_id, "scenario_id": scenarios[row]["scenario_id"], "trigger": trigger}
            for cap in MAXITER_LADDER:
                try:
                    nnls(A_fit, y, maxiter=cap)
                    record[f"solved_at_maxiter_{cap}"] = True
                except (RuntimeError, np.linalg.LinAlgError):
                    record[f"solved_at_maxiter_{cap}"] = False
            collected.append(record)
        if progress:
            print(f"  [{scaling}] escalation {len(collected)}/{ESCALATION_SUBSAMPLE}", flush=True)
    return pd.DataFrame(collected)


# --- question 4: scale equivariance ------------------------------------------


def stored_scale_equivariance(raw_package: Path, unit_package: Path) -> tuple[pd.DataFrame, dict]:
    """Compare the A0 and C2a NNLS score vectors row for row.

    NNLS on ``A D^-1`` returns ``D x`` exactly whenever NNLS on ``A`` returns
    ``x``, for any positive diagonal ``D``. The pipeline divides the fitted
    coefficients back by the same norms, so in exact arithmetic the two arms hold
    *identical* score vectors and the two accuracy numbers must agree to the last
    digit. They do not, so the gap is a solver-stability measurement.
    """
    raw_trials = pd.read_csv(raw_package / "trials.csv.gz")
    unit_trials = pd.read_csv(unit_package / "trials.csv.gz")
    raw_scores = np.load(raw_package / "scores.npy", mmap_mode="r")
    unit_scores = np.load(unit_package / "scores.npy", mmap_mode="r")

    key = ["state_id", "scenario_id", "replicate_id"]
    raw_mask = (raw_trials["method"] == "nnls_bvls").to_numpy()
    unit_mask = (unit_trials["method"] == "nnls_bvls").to_numpy()
    raw_keys = raw_trials.loc[raw_mask, key].apply(tuple, axis=1).to_numpy()
    unit_keys = unit_trials.loc[unit_mask, key].apply(tuple, axis=1).to_numpy()
    if not np.array_equal(raw_keys, unit_keys):
        raise RuntimeError("the two packages are not row-aligned on (state, scenario, replicate)")

    raw_rows = np.flatnonzero(raw_mask)
    unit_rows = np.flatnonzero(unit_mask)
    partition = raw_trials.loc[raw_mask, "partition"].to_numpy()

    records: list[dict] = []
    block = 20000
    deviations = np.empty(len(raw_rows), dtype=float)
    argmax_agrees = np.empty(len(raw_rows), dtype=bool)
    for start in range(0, len(raw_rows), block):
        stop = min(start + block, len(raw_rows))
        a = np.asarray(raw_scores[raw_rows[start:stop]], dtype=float)
        b = np.asarray(unit_scores[unit_rows[start:stop]], dtype=float)
        scale = np.maximum(a.max(axis=1), 1e-30)
        deviations[start:stop] = np.max(np.abs(a - b), axis=1) / scale
        argmax_agrees[start:stop] = np.argmax(a, axis=1) == np.argmax(b, axis=1)

    for scope, selector in (("all", np.ones(len(raw_rows), dtype=bool)), ("locked_test", partition == "locked_test")):
        records.append(
            {
                "scope": scope,
                "n_rows": int(selector.sum()),
                "median_relative_score_deviation": float(np.median(deviations[selector])),
                "p99_relative_score_deviation": float(np.percentile(deviations[selector], 99.0)),
                "max_relative_score_deviation": float(np.max(deviations[selector])),
                "identical_to_float32_share": float(np.mean(deviations[selector] == 0.0)),
                "argmax_disagreement_share": float(np.mean(~argmax_agrees[selector])),
            }
        )

    locked = partition == "locked_test"
    summary = {
        "n_locked_test_nnls_rows": int(locked.sum()),
        "locked_test_argmax_disagreement_share": float(np.mean(~argmax_agrees[locked])),
        "locked_test_max_relative_deviation": float(np.max(deviations[locked])),
        "note": (
            "Stored scores are float32. A non-zero deviation is therefore an upper bound that "
            "includes storage rounding; the float64 re-solve below removes that confound."
        ),
    }
    return pd.DataFrame(records), summary


def fresh_scale_equivariance(progress: bool = True) -> pd.DataFrame:
    """Re-solve the same rows under both parameterisations in float64.

    Separates three things the stored comparison cannot: the exact-arithmetic
    identity (which holds), the float32 storage rounding (which is not the
    estimator's fault), and the genuine active-set divergence (which is).
    """
    from scipy.optimize import lsq_linear, nnls

    network, sensors, leak_nodes = load_dataset()
    partitions = generate_states(network, build_default_masks(network.num_nodes), PilotStateConfig(seed=STUDY_SEED))
    states = [s for s in partitions.locked_test if s.usable]

    rng = np.random.default_rng(AUDIT_SEED + 2)
    records: list[dict] = []
    per_state = max(1, EQUIVARIANCE_SUBSAMPLE // max(len(states), 1))

    def solve(A: np.ndarray, y: np.ndarray, route: str) -> tuple[np.ndarray, bool]:
        if route == "pipeline":
            try:
                return nnls(A, y, maxiter=max(1000, 20 * A.shape[1]))[0], False
            except (RuntimeError, np.linalg.LinAlgError):
                return lsq_linear(A, y, bounds=(0.0, np.inf), method="bvls").x, True
        return lsq_linear(A, y, bounds=(0.0, np.inf), method="bvls").x, False

    for state in states:
        clean, scenarios, _ = generate_state_observations(network, state, leak_nodes, MAGNITUDE_FRACTIONS)
        if not scenarios:
            continue
        A_S = np.asarray(state.A_nominal, dtype=float)[sensors, :][:, leak_nodes]
        A_unit, norms = pse.scale_columns(A_S, "unit")
        noise_rng = np.random.default_rng(state_seed(state.state_id, STUDY_SEED))
        noise = noise_rng.normal(0.0, SENSOR_NOISE_SD, clean.shape)
        Y = (clean + noise)[:, sensors]
        truth = np.asarray([leak_nodes.index(s["leak_node"]) for s in scenarios], dtype=int)

        for row in rng.choice(len(scenarios), size=min(per_state, len(scenarios)), replace=False):
            row = int(row)
            y = Y[row]
            for route in ("pipeline", "bvls_only"):
                x_raw, fell_back_raw = solve(A_S, y, route)
                x_unit, fell_back_unit = solve(A_unit, y, route)
                score_raw = np.abs(x_raw)
                score_unit = np.abs(x_unit) / norms
                scale = max(float(np.max(score_raw)), 1e-30)
                records.append(
                    {
                        "state_id": state.state_id,
                        "scenario_id": scenarios[row]["scenario_id"],
                        "route": route,
                        "fell_back_raw": bool(fell_back_raw),
                        "fell_back_unit": bool(fell_back_unit),
                        "relative_score_deviation": float(np.max(np.abs(score_raw - score_unit))) / scale,
                        "argmax_agrees": bool(np.argmax(score_raw) == np.argmax(score_unit)),
                        "raw_exact": bool(int(np.argmax(score_raw)) == int(truth[row])),
                        "unit_exact": bool(int(np.argmax(score_unit)) == int(truth[row])),
                        "objective_raw": float(np.linalg.norm(A_S @ x_raw - y)),
                        "objective_unit": float(np.linalg.norm(A_unit @ x_unit - y)),
                    }
                )
        if progress:
            print(f"  [equivariance] {state.state_id} ({len(records)} records)", flush=True)
    return pd.DataFrame(records)


def failure_log_attribution(packages: dict[str, Path]) -> pd.DataFrame:
    """Decompose each package's ``solver_fallback`` log by the method that raised it.

    The headline "82.1% of NNLS solves fell back" does not survive this. v1 logged
    two different failure modes through one channel -- an NNLS *fallback*, where
    ``scipy.optimize.nnls`` raised and BVLS answered, and a LASSO
    *non-convergence*, where coordinate descent returned without reaching its
    tolerance -- both under ``scope == "solver_fallback"``. Summing the channel and
    dividing by one estimator's solve count therefore charges LASSO's failures to
    NNLS's account. The split below is the same log read per method.
    """
    records = []
    for scaling, package in packages.items():
        failures = pd.read_csv(package / "failures.csv")
        config = json.loads((package / "run_config.json").read_text(encoding="utf-8"))
        per_method = int(config["n_rows"]) // max(len(config["methods"]), 1)
        fallback = failures[failures["scope"] == "solver_fallback"]
        combined = float(fallback["count"].fillna(0).sum())
        records.append(
            {
                "column_scaling": scaling,
                "method": "__all_methods_combined__",
                "n_log_entries": int(len(fallback)),
                "logged_count": int(combined),
                "solves_per_method": per_method,
                "rate_against_one_method": combined / max(per_method, 1),
                "interpretation": "what the v1 report divided; conflates two failure modes across two estimators",
            }
        )
        for method, group in fallback.groupby("method"):
            count = float(group["count"].fillna(0).sum())
            records.append(
                {
                    "column_scaling": scaling,
                    "method": str(method),
                    "n_log_entries": int(len(group)),
                    "logged_count": int(count),
                    "solves_per_method": per_method,
                    "rate_against_one_method": count / max(per_method, 1),
                    "interpretation": (
                        "NNLS solves answered by the BVLS fallback"
                        if method == "nnls_bvls"
                        else "coordinate-descent solves that did not reach tolerance (not a fallback)"
                    ),
                }
            )
    return pd.DataFrame(records)


# --- question 2 (mid-year) ---------------------------------------------------


def midyear_path_check() -> dict:
    """Did the mid-year 43.2% / 68.2% NNLS figures run through this fallback?

    Two independent lines of evidence, because a single one would be an assertion:
    what the mid-year script's solver call actually is, and whether the fallback
    wrapper even existed in the repository at the time.
    """
    script = ROOT / "scripts" / "validate_external_inverse_localisation.py"
    text = script.read_text(encoding="utf-8")
    uses_lsq_linear = "lsq_linear" in text
    guarded = bool(re.search(r"try:\s*\n\s*.*nnls\(", text))
    call = re.search(r"nnls\(matrix, observation, maxiter=(\d+)\)", text)

    def _git(*args: str) -> str:
        try:
            return subprocess.run(
                ["git", *args], cwd=ROOT, capture_output=True, text=True, check=True, timeout=60
            ).stdout.strip()
        except Exception as error:  # pragma: no cover - diagnostic path only
            return f"<git unavailable: {error}>"

    introduced = _git("log", "-S", "def localise_nnls", "--format=%H %ad %s", "--date=short", "--", "scripts/")
    midyear_commit = _git("log", "--format=%H %ad %s", "--date=short", "--", str(script.relative_to(ROOT)).replace("\\", "/"))

    return {
        "midyear_script": str(script.relative_to(ROOT)).replace("\\", "/"),
        "midyear_solver_call": call.group(0) if call else None,
        "midyear_solver_line": text[: text.find("nnls(matrix, observation")].count("\n") + 1 if call else None,
        "midyear_imports_lsq_linear": uses_lsq_linear,
        "midyear_nnls_call_is_guarded": guarded,
        "midyear_fallback_active": bool(uses_lsq_linear and guarded),
        "localise_nnls_introduced_by": introduced,
        "midyear_script_history": midyear_commit,
    }


# --- orchestration -----------------------------------------------------------


def run(output_root: Path, full_census: bool = True, progress: bool = True, steps: str = "all") -> dict:
    base = output_root
    audit_dir = base / "bvls_audit"
    audit_dir.mkdir(parents=True, exist_ok=True)

    bounds = read_fallback_bounds()
    if progress:
        print(f"bounds: [{bounds['lower_bound']}, {bounds['upper_bound']}] at {bounds['file']}:{bounds['line']}")

    packages = {
        "raw": base / DATASET,
        "unit": base / f"{DATASET}__unitcols",
    }

    attribution = failure_log_attribution(packages)
    attribution.to_csv(audit_dir / "failure_log_attribution.csv", index=False)
    if progress:
        print("[attribution] wrote failure_log_attribution.csv")
    if steps == "attribution":
        # Refresh the bounds and verdict in place rather than rewriting the whole
        # manifest: a census recorded by an earlier full run is expensive and must
        # not be discarded just because the cheap step ran again.
        manifest_path = audit_dir / "audit_manifest.json"
        existing = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        existing["bounds"] = bounds
        existing["verdict"] = (
            "same_feasible_set_labelling_fix"
            if bounds["same_feasible_set_as_nnls"]
            else "different_estimator_rename_required"
        )
        manifest_path.write_text(json.dumps(existing, indent=2, default=str), encoding="utf-8")
        return {"bounds": bounds, "verdict": existing["verdict"], "attribution_only": True}

    census_frames: list[pd.DataFrame] = []
    agreement_frames: list[pd.DataFrame] = []
    census_manifests: list[dict] = []
    if full_census:
        for scaling, package in packages.items():
            if progress:
                print(f"[census] replaying {scaling}-column grid")
            census, agreement, manifest = run_census(scaling, package, progress=progress)
            census["column_scaling"] = scaling
            agreement["column_scaling"] = scaling
            census_frames.append(census)
            agreement_frames.append(agreement)
            census_manifests.append(manifest)

    escalation_frames = []
    for scaling in packages:
        if progress:
            print(f"[escalation] {scaling}-column maxiter ladder")
        frame = escalate_failing_rows(scaling, progress=progress)
        frame["column_scaling"] = scaling
        escalation_frames.append(frame)

    if progress:
        print("[equivariance] stored-package comparison")
    stored_equivariance, stored_summary = stored_scale_equivariance(packages["raw"], packages["unit"])
    if progress:
        print("[equivariance] float64 re-solve")
    fresh = fresh_scale_equivariance(progress=progress)

    midyear = midyear_path_check()

    # --- write tables ---
    if census_frames:
        census = pd.concat(census_frames, ignore_index=True)
        census.to_csv(audit_dir / "fallback_trigger_rows.csv.gz", index=False, compression="gzip")
        summary = (
            census.groupby(["column_scaling", "trigger"]).size().rename("n_solves").reset_index()
        )
        totals = census.groupby("column_scaling").size().rename("n_total")
        summary = summary.merge(totals, on="column_scaling")
        summary["share"] = summary["n_solves"] / summary["n_total"]
        summary.to_csv(audit_dir / "fallback_triggers.csv", index=False)

        by_slice = (
            census.assign(fell_back=census["trigger"] != "nnls_converged")
            .groupby(["column_scaling", "partition", "magnitude_fraction"])["fell_back"]
            .agg(["mean", "size"])
            .rename(columns={"mean": "fallback_rate", "size": "n_solves"})
            .reset_index()
        )
        by_slice.to_csv(audit_dir / "fallback_rate_by_slice.csv", index=False)

        agreement = pd.concat(agreement_frames, ignore_index=True)
        agreement.to_csv(audit_dir / "fallback_solution_agreement_rows.csv.gz", index=False, compression="gzip")
        agreement_summary = (
            agreement.assign(fell_back=agreement["trigger"] != "nnls_converged")
            .groupby(["column_scaling", "fell_back"])
            .agg(
                n_rows=("bvls_objective", "size"),
                median_pipeline_kkt=("pipeline_kkt", "median"),
                p99_pipeline_kkt=("pipeline_kkt", lambda s: float(np.percentile(s, 99.0))),
                median_bvls_kkt=("bvls_kkt", "median"),
                p99_bvls_kkt=("bvls_kkt", lambda s: float(np.percentile(s, 99.0))),
                median_objective_gap=("bvls_objective", "median"),
                argmax_agreement=("argmax_agrees", "mean"),
                mean_pipeline_support=("pipeline_support", "mean"),
                mean_bvls_support=("bvls_support", "mean"),
            )
            .reset_index()
        )
        agreement_summary.to_csv(audit_dir / "fallback_solution_agreement.csv", index=False)
    else:
        summary = pd.DataFrame()
        agreement_summary = pd.DataFrame()
        by_slice = pd.DataFrame()

    escalation = pd.concat(escalation_frames, ignore_index=True)
    escalation.to_csv(audit_dir / "maxiter_escalation_rows.csv", index=False)
    escalation_summary = (
        escalation.groupby(["column_scaling", "trigger"])[[f"solved_at_maxiter_{c}" for c in MAXITER_LADDER]]
        .agg(["mean", "size"])
    )
    escalation_summary.columns = ["_".join(map(str, c)) for c in escalation_summary.columns]
    escalation_summary = escalation_summary.reset_index()
    escalation_summary.to_csv(audit_dir / "maxiter_escalation.csv", index=False)

    stored_equivariance.to_csv(audit_dir / "scale_equivariance_stored.csv", index=False)
    fresh.to_csv(audit_dir / "scale_equivariance_rows.csv", index=False)
    fresh_summary = (
        fresh.groupby("route")
        .agg(
            n_rows=("relative_score_deviation", "size"),
            median_relative_deviation=("relative_score_deviation", "median"),
            max_relative_deviation=("relative_score_deviation", "max"),
            argmax_agreement=("argmax_agrees", "mean"),
            raw_exact_accuracy=("raw_exact", "mean"),
            unit_exact_accuracy=("unit_exact", "mean"),
            raw_fallback_rate=("fell_back_raw", "mean"),
            unit_fallback_rate=("fell_back_unit", "mean"),
        )
        .reset_index()
    )
    fresh_summary["exact_accuracy_gap"] = fresh_summary["unit_exact_accuracy"] - fresh_summary["raw_exact_accuracy"]
    fresh_summary.to_csv(audit_dir / "scale_equivariance.csv", index=False)

    manifest = {
        "audit": "bvls_fallback_v1",
        "dataset": DATASET,
        "bounds": bounds,
        "verdict": (
            "same_feasible_set_labelling_fix"
            if bounds["same_feasible_set_as_nnls"]
            else "different_estimator_rename_required"
        ),
        "census": census_manifests,
        "midyear": midyear,
        "stored_equivariance": stored_summary,
        "maxiter_ladder": list(MAXITER_LADDER),
        "escalation_subsample": int(ESCALATION_SUBSAMPLE),
        "equivariance_subsample": int(EQUIVARIANCE_SUBSAMPLE),
        "audit_seed": AUDIT_SEED,
        "full_census": bool(full_census),
    }
    (audit_dir / "audit_manifest.json").write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--output",
        default=str(ROOT / "results" / "workstreams" / "point_vs_set_estimation_v1"),
        help="workstream root holding the two v1 packages",
    )
    parser.add_argument("--skip-census", action="store_true", help="skip the full-grid replay (diagnostics only)")
    parser.add_argument(
        "--only",
        choices=("all", "attribution"),
        default="all",
        help="'attribution' rewrites only the failure-log decomposition, which reads tables and re-solves nothing",
    )
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args()

    warnings.filterwarnings("ignore", category=UserWarning)
    manifest = run(Path(args.output), full_census=not args.skip_census, progress=not args.quiet, steps=args.only)
    print(json.dumps({k: v for k, v in manifest.items() if k != "census"}, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
