"""Controlled model mismatch and sensor noise for hydraulic benchmarks."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class SensorObservation:
    observed: np.ndarray
    assumed_sigma: np.ndarray
    actual_sigma: np.ndarray
    common_bias: float


def lognormal_multipliers(size: int, coefficient_of_variation: float, rng: np.random.Generator) -> np.ndarray:
    """Draw positive, mean-one multipliers with the requested CV."""
    cv = float(coefficient_of_variation)
    if size < 0:
        raise ValueError("size must be non-negative")
    if cv < 0.0 or not np.isfinite(cv):
        raise ValueError("coefficient_of_variation must be finite and non-negative")
    if cv == 0.0:
        return np.ones(size, dtype=float)
    sigma = float(np.sqrt(np.log1p(cv**2)))
    return rng.lognormal(mean=-0.5 * sigma**2, sigma=sigma, size=size)


def perturb_demands(
    demands: np.ndarray,
    coefficient_of_variation: float,
    rng: np.random.Generator,
    *,
    source_index: int = 0,
) -> np.ndarray:
    """Perturb non-source demands while retaining a balancing source demand."""
    result = np.asarray(demands, dtype=float).copy()
    if result.ndim != 1 or not 0 <= source_index < result.size:
        raise ValueError("demands must be one-dimensional and source_index must be valid")
    demand_indices = np.asarray([index for index in range(result.size) if index != source_index], dtype=int)
    if np.any(result[demand_indices] < 0.0) or not np.all(np.isfinite(result)):
        raise ValueError("non-source demands must be finite and non-negative")
    result[demand_indices] *= lognormal_multipliers(len(demand_indices), coefficient_of_variation, rng)
    result[source_index] = -float(np.sum(result[demand_indices]))
    return result


def perturb_positive_parameters(
    parameters: np.ndarray,
    coefficient_of_variation: float,
    rng: np.random.Generator,
) -> np.ndarray:
    """Apply positive multiplicative uncertainty to pipe parameters."""
    values = np.asarray(parameters, dtype=float)
    if values.ndim != 1 or np.any(values <= 0.0) or not np.all(np.isfinite(values)):
        raise ValueError("parameters must be a one-dimensional positive finite array")
    return values * lognormal_multipliers(values.size, coefficient_of_variation, rng)


def simulate_sensor_observation(
    clean_response: np.ndarray,
    relative_noise: float,
    absolute_noise_std: float,
    common_bias_std: float,
    rng: np.random.Generator,
) -> SensorObservation:
    """Add heteroscedastic sensor noise without exposing oracle weights.

    Noise is generated using the clean per-sensor response. Inference receives
    a single conservative noise scale estimated from the observed response,
    rather than the unobservable clean-response variance at each sensor.
    """
    clean = np.asarray(clean_response, dtype=float)
    relative = float(relative_noise)
    absolute = float(absolute_noise_std)
    bias_std = float(common_bias_std)
    if clean.ndim != 1 or clean.size == 0 or not np.all(np.isfinite(clean)):
        raise ValueError("clean_response must be a non-empty finite vector")
    if min(relative, absolute, bias_std) < 0.0 or not np.all(np.isfinite([relative, absolute, bias_std])):
        raise ValueError("noise parameters must be finite and non-negative")
    actual_sigma = np.sqrt(absolute**2 + (relative * np.abs(clean)) ** 2)
    common_bias = float(rng.normal(0.0, bias_std)) if bias_std > 0.0 else 0.0
    observed = clean + common_bias + rng.normal(0.0, actual_sigma, size=clean.shape)
    observed_rms = float(np.linalg.norm(observed) / np.sqrt(observed.size))
    assumed_scale = max(float(np.sqrt(absolute**2 + (relative * observed_rms) ** 2)), 1e-8)
    return SensorObservation(
        observed=observed,
        assumed_sigma=np.full_like(clean, assumed_scale),
        actual_sigma=actual_sigma,
        common_bias=common_bias,
    )
