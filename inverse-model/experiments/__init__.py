"""Experiment entrypoints for inverse model benchmarks."""

try:
    from .full_experiment import ExperimentConfig, run_full_experiment
except ImportError:
    ExperimentConfig = None
    run_full_experiment = None

__all__ = ["ExperimentConfig", "run_full_experiment"]
