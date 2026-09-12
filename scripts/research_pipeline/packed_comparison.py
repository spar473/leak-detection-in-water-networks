"""Shared packed-comparison input, RNG and linear-ranking conventions."""
from __future__ import annotations

import hashlib
from pathlib import Path

import numpy as np
from network_design import localisation_validation as lv
from network_design.build_localisation_validation import SCORE_CONFIG, STUDY_SEED, TIEBREAK_SEED, state_seed

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "data/network_design/titahi_bay_gloaming_hill/localisation_validation"
RUN_SEED = 20260907


def stable_rng(*keys: object) -> np.random.Generator:
    payload = ":".join([str(RUN_SEED), *(str(key) for key in keys)]).encode("utf-8")
    seed = int.from_bytes(hashlib.sha256(payload).digest()[:8], "little", signed=False)
    return np.random.default_rng(seed)

def noise_condition_id(sigma_mm: float) -> str:
    return f"sensor_noise_{sigma_mm:g}mm".replace(".", "p")

def extra_noise_vector(state_id: int, scenario: int, replicate: int, sigma_mm: float, n_sensors: int) -> np.ndarray:
    """Fresh synthetic sensor noise for an exploratory level beyond the retained 0.1 mm draws.

    Not part of the frozen Phase-8 ``noise_realizations.npy``; drawn from this
    script's own seed stream (tagged so it can never collide with the existing
    tie-break draws keyed on plain ``(state_id, scenario, replicate)``).
    """
    rng = stable_rng(state_id, scenario, replicate, "extra_sensor_noise_mm", sigma_mm)
    return rng.normal(0.0, sigma_mm / 1000.0, size=n_sensors)

def live_linear_order(
    context: object,
    raw_matrix: np.ndarray,
    observation: np.ndarray,
    state_id: int,
    scenario: int,
    replicate: int,
    sigma_mm: float,
    scenario_count: int,
) -> np.ndarray:
    """Nearest-signature location order for a noise level with no retained order.

    Reuses the exact Phase-8 chain (``score_estimator`` -> ``aggregate_scores``
    -> ``tolerance_rank_order``) so the observation is the only new ingredient.
    This was verified to reproduce ``unique_location_order.npy`` exactly for
    the clean and 0.1 mm conditions before being trusted for the new ones.
    """
    label = f"{state_id}_extra_noise_{sigma_mm:g}mm"
    row_index = replicate * scenario_count + scenario
    base = state_seed(label, STUDY_SEED + 9)
    key = np.asarray([np.uint64(base) * np.uint64(100000) + np.uint64(row_index)], dtype=np.uint64)
    priority = lv.tie_priorities(key, context.equivalence.n_locations, TIEBREAK_SEED)
    scores, _ = lv.score_estimator("nearest_signature", raw_matrix, observation[None, :], SCORE_CONFIG, None)
    location_scores = context.equivalence.aggregate_scores(scores, "nearest_signature")
    order, _, _ = lv.tolerance_rank_order(location_scores, priority)
    return order[0].astype(int)

def load_retained_arrays() -> dict[str, np.ndarray]:
    with np.load(EVIDENCE / "truth_observations.npz", allow_pickle=False) as stored:
        arrays = {name: np.asarray(stored[name]) for name in stored.files}
    arrays["noise"] = np.load(EVIDENCE / "noise_realizations.npy", mmap_mode="r")
    arrays["linear_order"] = np.load(EVIDENCE / "unique_location_order.npy", mmap_mode="r")
    return arrays

def unique_sensitivity(context: object, state_position: int) -> np.ndarray:
    record_matrix = np.asarray(context.sensitivities["exact_reduced"][state_position + 1])
    columns = [records[0] for records in context.equivalence.location_to_records]
    return record_matrix[:, columns]
