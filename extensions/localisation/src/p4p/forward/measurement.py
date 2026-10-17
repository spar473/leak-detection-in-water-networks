#!/usr/bin/env python3
"""
Measurement model for sensor readings with heteroscedastic noise.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class MeasurementModel:
    """
    Simulate sensor measurements with absolute + relative noise.

    Noise model:
        noise ~ Normal(0, sigma_abs + sigma_rel * |signal|)

    Per-sensor variability can be enabled via sensor_noise_std, which samples a
    multiplicative factor per sensor at initialization.
    """

    sensor_nodes: list[int]
    sigma_abs: float = 0.0
    sigma_rel: float = 0.0
    sensor_noise_std: float = 0.0
    seed: int | None = None

    def __post_init__(self) -> None:
        self.sensor_nodes = list(self.sensor_nodes)
        if self.sensor_noise_std > 0.0:
            rng = np.random.RandomState(self.seed)
            scale = rng.normal(1.0, self.sensor_noise_std, size=len(self.sensor_nodes))
            self.sensor_scales = np.clip(scale, 0.0, None)
        else:
            self.sensor_scales = np.ones(len(self.sensor_nodes))

    def measure(self, heads: np.ndarray, seed: int | None = None) -> np.ndarray:
        """Return noisy sensor readings."""
        readings = np.asarray(heads)[self.sensor_nodes]
        if self.sigma_abs <= 0.0 and self.sigma_rel <= 0.0:
            return readings.copy()

        rng = np.random.RandomState(seed) if seed is not None else np.random
        sigma = (self.sigma_abs + self.sigma_rel * np.abs(readings)) * self.sensor_scales
        noise = rng.normal(0.0, sigma, size=readings.shape)
        return readings + noise
