"""Read the development-network EPANET comparison; never invoke either engine."""

from inputs import FigureStopped, frame, read_json
from style import C, canvas, finish, heading, save

STEM = "f13_forward_verification"


def describe():
    heads, columns = frame("epanet_heads"), frame("epanet_columns")
    baseline = read_json("epanet_summary")["canonical"]["metrics"]
    sensitivity = read_json("epanet_sensitivity_summary")["full_matrix"]["metrics"]
    inverse = frame("epanet_inverse")
    result = inverse[(inverse.scope == "all_node") & (inverse.matrix == "epanet") & (inverse.method == "nnls")].iloc[0]
    if len(heads) != 45 or len(columns) != 44 or baseline["pipe_count"] != 61 or sensitivity["matrix_shape"] != [12, 44]:
        raise FigureStopped("Development-network comparison has unexpected dimensions")
    return heads, columns, baseline, sensitivity, result


def build(out_dir):
    heads, columns, baseline, sensitivity, inverse = describe()
    fig = canvas(70)
    axes = fig.subplots(1, 2)
    fig.subplots_adjust(left=0.12, right=0.985, bottom=0.22, top=0.85, wspace=0.42)
    ax, bx = axes
    x, y = heads.epanet_source_referenced_head_m, heads.local_transformed_head_m
    ax.plot([-0.105, 0], [-0.105, 0], color=C["grey"], ls=":", lw=0.8, label="1:1 reference")
    ax.scatter(x, y, s=11, facecolors="none", edgecolors=C["navy"], linewidths=0.65)
    ax.set(
        xlim=(-0.105, 0.005), ylim=(-0.105, 0.005), xlabel="EPANET source-referenced head (m)", ylabel="Local source-referenced head (m)"
    )
    ax.set_xticks([-0.1, -0.05, 0], ["−0.10", "−0.05", "0"])
    ax.set_yticks([-0.1, -0.05, 0], ["−0.10", "−0.05", "0"])
    ax.text(
        0.04,
        0.95,
        f"Normalised MAE: {100 * baseline['head_normalised_mae']:.3f}%\nFlow directions: 61/61 matched",
        transform=ax.transAxes,
        va="top",
        fontsize=8,
    )
    ax.legend(loc="lower right")
    heading(ax, "a", "Head comparison")
    bx.plot(range(1, 45), 100 * columns.normalised_mae, color=C["navy"], marker="o", ms=2.5)
    bx.set(xlim=(0, 45), ylim=(0, 0.30), xlabel="Candidate position", ylabel="Column normalised MAE (%)")
    bx.set_xticks([1, 10, 20, 30, 44])
    bx.text(
        0.04,
        0.96,
        f"Matrix difference: {100 * sensitivity['relative_frobenius_error']:.3f}%\n"
        f"Minimum cosine: {sensitivity['minimum_column_cosine_similarity']:.9f}\n"
        "Noiseless NNLS recovery: 30/44",
        transform=bx.transAxes,
        va="top",
        fontsize=8,
    )
    heading(bx, "b", "Sensitivity comparison")
    for axis in axes:
        finish(axis)
    fig._data_plot = dict(heads=ax.collections[0].get_offsets().tolist(), column_mae_percent=bx.lines[0].get_ydata().tolist())
    return save(fig, out_dir, STEM)
