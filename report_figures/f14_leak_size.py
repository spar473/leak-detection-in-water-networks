"""Existing noiseless accuracy and descriptive finite-response linearisation error."""

import numpy as np
import pandas as pd
from inputs import FigureStopped, frame, read_json, signature_inputs
from style import EST, METHODS, C, canvas, finish, heading, percent, save

STEM = "f14_leak_size"


def describe():
    accuracy = frame("leak_accuracy")
    accuracy = accuracy[(accuracy.metric == "top1") & accuracy.magnitude_fraction.isin([0.05, 0.1, 0.2])].copy()
    if len(accuracy) != 6 or not accuracy.n_trials.eq(27).all():
        raise FigureStopped("Expected six noiseless Top-1 rows with 27 cases each")
    tensor, states, columns, _, _, _ = signature_inputs()
    signals = read_json("leak_signals")
    trials = frame("leak_trials")
    clean = trials[trials.noiseless & (trials.estimator == METHODS[0]) & trials.magnitude_fraction.isin([0.05, 0.1, 0.2])]
    if len(clean) != 81 or not clean.case_id.is_unique:
        raise FigureStopped("Expected 81 unique existing noiseless cases for linearisation summary")
    rows = []
    for row in clean.rename(columns={"_source_row": "source_row"}).itertuples():
        state = states.index[states.state.eq(row.state_id)].item()
        position = columns.loc[columns.parent_node_id.eq(row.true_parent_node_id), "candidate_position"].item()
        response = np.asarray(signals[row.case_id + "|verification"]["signal_m"])
        prediction = row.true_magnitude_m3s * tensor[state, :, position]
        if response.shape != (12,) or np.linalg.norm(response) == 0:
            raise FigureStopped("Invalid existing finite-leak response")
        rows.append(
            dict(
                tensor_position=state,
                candidate_position=position,
                magnitude_fraction=row.magnitude_fraction,
                linearisation_error=float(np.linalg.norm(response - prediction) / np.linalg.norm(response)),
                source_trial_row=row.source_row,
            )
        )
    return accuracy, pd.DataFrame(rows)


def build(out_dir):
    accuracy, errors = describe()
    fig = canvas(70)
    axes = fig.subplots(1, 2)
    fig.subplots_adjust(left=0.10, right=0.985, bottom=0.23, top=0.78, wspace=0.35)
    ax, bx = axes
    for method in METHODS:
        s = accuracy[accuracy.estimator.eq(method)].sort_values("magnitude_fraction")
        ax.plot(100 * s.magnitude_fraction, s.value, clip_on=False, **EST[method])
    percent(ax, "Top-1 accuracy (%)")
    heading(ax, "a", "Noiseless recovery")
    fig.legend(*ax.get_legend_handles_labels(), loc="upper center", bbox_to_anchor=(0.52, 1.0), ncol=2)
    for fraction, s in errors.groupby("magnitude_fraction"):
        offsets = np.linspace(-0.6, 0.6, len(s))
        bx.plot(100 * fraction + offsets, 100 * s.linearisation_error, ls="none", marker="o", mfc="white", mec=C["grey"], ms=2.5)
    median = errors.groupby("magnitude_fraction").linearisation_error.median()
    bx.plot(100 * median.index, 100 * median, color=C["navy"], marker="o", label="Median (27 cases)")
    bx.set_ylabel("Relative linearisation error (%)")
    bx.set_ylim(bottom=0)
    bx.legend(loc="upper left", fontsize=8)
    heading(bx, "b", "Finite-leak response error")
    finish(bx)
    for axis in axes:
        axis.set_xticks([5, 10, 20])
        axis.set_xlim(3, 22)
        axis.set_xlabel("Leak size (% of demand)")
    errors.to_csv(out_dir / "f14_linearisation_error.csv", index=False, lineterminator="\n", float_format="%.17g")
    fig._data_plot = dict(
        accuracy=[dict(x=line.get_xdata().tolist(), y=line.get_ydata().tolist()) for line in ax.lines],
        error_points=[line.get_ydata().tolist() for line in bx.lines[:-1]],
        error_medians=bx.lines[-1].get_ydata().tolist(),
    )
    return save(fig, out_dir, STEM)
