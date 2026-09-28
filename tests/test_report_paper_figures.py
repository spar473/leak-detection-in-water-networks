"""The paper-suite restyle must never change plotted data (synthetic figure only)."""
from __future__ import annotations

import numpy as np
from representation_study.candidate_density import report_paper_figures as rpf


def test_polish_keeps_data_and_labels_panels():
    figure, axes = rpf.plt.subplots(1, 2)
    for axis, title in zip(axes, ("Linear nearest signature", "5%"), strict=True):
        axis.plot([1, 2, 3], [0.1, 0.5, 0.9], marker="o", markersize=8, linewidth=2.5)
        axis.set_title(title)
    before = [line.get_xydata().copy() for axis in axes for line in axis.get_lines()]
    rpf.polish(figure, "synthetic")
    after = [line.get_xydata() for axis in axes for line in axis.get_lines()]
    assert all(np.array_equal(a, b) for a, b in zip(before, after, strict=True))
    assert [axis.get_title(loc="left") for axis in axes] == [r"$\mathbf{(a)}$ Linear", r"$\mathbf{(b)}$ 5%"]
    assert all(line.get_markersize() <= 3.8 and line.get_linewidth() <= 1.3 for axis in axes for line in axis.get_lines())
    rpf.plt.close(figure)


def test_existing_letter_is_not_doubled():
    figure, axis = rpf.plt.subplots()
    rpf.panel_label(axis, "c", "Nonlinear one-sparse")
    rpf.polish(figure, "synthetic")
    assert axis.get_title(loc="left") == r"$\mathbf{(c)}$ Nonlinear"
    rpf.plt.close(figure)
