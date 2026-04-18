"""Metrics package."""

from .base import LeakLocalizationMetrics, print_metrics

__all__ = ["LeakLocalizationMetrics", "print_metrics"]


# Rename for convenience
def rename():
    """For backwards compatibility if needed."""
    pass
