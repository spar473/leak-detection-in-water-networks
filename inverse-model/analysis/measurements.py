"""Synthetic linear measurement helpers for inverse experiments."""

from __future__ import annotations

import numpy as np


def make_measurements(
    x_true: np.ndarray,
    A: np.ndarray,
    sigma_abs: float,
    sigma_rel: float,
    sensor_noise_std: float,
    rng: np.random.RandomState,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute y = A x + noise and return noisy and clean measurements."""
    y_clean = x_true @ A.T
    sensor_scales = np.ones(y_clean.shape[1])
    if sensor_noise_std > 0.0:
        sensor_scales = rng.normal(1.0, sensor_noise_std, size=y_clean.shape[1])
        sensor_scales = np.clip(sensor_scales, 0.0, None)

    noise_scale = (sigma_abs + sigma_rel * np.abs(y_clean)) * sensor_scales
    noise = rng.normal(0.0, noise_scale, size=y_clean.shape)
    return y_clean + noise, y_clean
