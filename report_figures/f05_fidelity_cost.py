"""Port the approved fidelity range and separate-workload wall-time table."""

from inputs import frame
from style import C, canvas, finish, heading, points, save

STEM = "f05_fidelity_cost"


def build(out_dir):
    d = frame("fidelity")
    fig = canvas(70)
    ax = fig.add_axes([0.12, 0.25, 0.30, 0.57])
    for x, key, color, marker in [(0, "exact", C["navy"], "o"), (1, "map", C["coral"], "^")]:
        s = d[d.series.eq(f"a:{key}_336_states")]
        lo, hi = s.value_m.min(), s.value_m.max()
        ax.plot([x, x], [lo, hi], color=color, lw=1.2)
        ax.plot([x, x], [lo, hi], ls="none", marker=marker, ms=4, mfc="white", mec=color)
        ax.annotate(
            rf"${hi / 1e-18:.3f}\times10^{{−18}}$" if key == "exact" else f"{hi:.3f}",
            (x, hi),
            xytext=(0, 7),
            textcoords="offset points",
            ha="center",
            fontsize=10 if key == "exact" else 8,
        )
        # Range endpoints trace to the two corresponding original per-state rows.
        points(ax, s.loc[[s.value_m.idxmin(), s.value_m.idxmax()]], x="display_x", y="value_m", ls="none", alpha=0)
    ax.set_yscale("log")
    ax.set_ylim(3e-21, 150)
    ax.set_xlim(-0.5, 1.5)
    ax.set_yticks([1e-18, 1e-12, 1e-6, 1], [r"$10^{−18}$", r"$10^{−12}$", r"$10^{−6}$", "1"])
    # Mathtext superscripts are 70% of base size: 10 pt keeps exponents at 7 pt.
    ax.tick_params(axis="y", labelsize=10)
    ax.set_xticks([0, 1], ["Exact\n179 nodes", "Map\n45 nodes"])
    ax.set_ylabel("Max. head difference (m)")
    finish(ax)
    heading(ax, "a", "Difference from Parent")
    fig.text(0.12, 0.03, "Parent: 770 nodes", fontsize=8)
    table = fig.add_axes([0.49, 0.22, 0.50, 0.60])
    table.axis("off")
    heading(table, "b", "Wall time (s)")
    xs = [0, 0.58, 0.79, 0.99]
    for x, label in zip(xs, ["Separate workload", "Parent", "Exact", "Map"], strict=True):
        table.text(x, 0.90, label, fontsize=8, ha="left" if x == 0 else "right", weight="bold")
    table.plot([0, 1], [0.84, 0.84], color=C["pipe"], lw=0.6)
    specs = [
        ("forward_40_solve_suite_median", "40 forward solves\nmedian of 3 runs", 0.67),
        ("linear_full_sweep", "Sequential linear\nfull sweep; 1,728 trials", 0.38),
        ("nonlinear_per_trial", "Sequential nonlinear\none-sparse; mean/trial\n9 clean trials", 0.09),
    ]
    for key, name, y in specs:
        s = d[d.series.eq("b:" + key)].set_index("nodes")
        table.text(0, y, name, fontsize=8, va="center", linespacing=1.15)
        for x, n in zip(xs[1:], [770, 179, 45], strict=True):
            v = s.loc[n, "seconds"] if n in s.index else None
            table.text(x, y + 0.025, f"{v:.3f}" if v is not None else "—", ha="right", fontsize=8)
            if n in [179, 45] and v is not None:
                table.text(x, y - 0.065, f"{s.loc[770, 'seconds'] / v:.1f}×", ha="right", fontsize=8, color=C["blue"])
    table.set_xlim(0, 1)
    table.set_ylim(-0.1, 1)
    fig.text(0.50, 0.07, "Ratios: Parent ÷ reduced; — = unmeasured", fontsize=8)
    return save(fig, out_dir, STEM, "fidelity")
