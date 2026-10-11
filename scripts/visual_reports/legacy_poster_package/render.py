"""Data-only Matplotlib renderers: no research data loading or experiments."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.ticker import ScalarFormatter

from .common import FIGURES, KS, LABELS, METHODS, write_json

PALETTE = {
    "navy": "#0C0C48",
    "blue": "#1F2BD4",
    "azure": "#00CAEF",
    "mahina": "#A5AAEE",
    "grey": "#62627A",
    "pipe": "#C8C8D8",
    "coral": "#D8572A",
    "white": "#FFFFFF",
}
METHOD_STYLE = {
    "nearest_signature": ("azure", "o"),
    "ridge": ("mahina", "^"),
    "lasso": ("blue", "D"),
    "nnls_bvls": ("navy", "s"),
    "oracle_ml": ("grey", "v"),
}
METRIC_STYLE = {
    "top1": ("navy", "-", "Top-1"),
    "top3": ("blue", "--", "Top-3"),
    "top5": ("azure", (0, (2, 1)), "Top-5"),
    "top10": ("mahina", "-.", "Top-10"),
}
SIZES_MM = {"network": (144, 115), "epanet_validation": (144, 80), "shortlist_coverage": (144, 110), "candidate_pool": (144, 96)}


def style(surface):
    poster = surface == "poster"
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 14 if poster else 8.5,
            "axes.labelsize": 16 if poster else 8.5,
            "axes.titlesize": 18 if poster else 9.5,
            "xtick.labelsize": 13 if poster else 8,
            "ytick.labelsize": 13 if poster else 8,
            "legend.fontsize": 13 if poster else 7.5,
            "text.color": PALETTE["navy"],
            "axes.labelcolor": PALETTE["grey"],
            "xtick.color": PALETTE["grey"],
            "ytick.color": PALETTE["grey"],
            "axes.edgecolor": PALETTE["grey"],
            "axes.linewidth": 0.9 if poster else 0.65,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "svg.fonttype": "none",
            "savefig.facecolor": "white",
        }
    )
    return {
        "poster": poster,
        "scale": 240 / 144 if poster else 1,
        "direct": 13 if poster else 7.5,
        "marker": 8 if poster else 4.5,
        "line": 2.1 if poster else 1.3,
    }


def new_figure(kind, settings):
    w, h = SIZES_MM[kind]
    return plt.figure(figsize=(w * settings["scale"] / 25.4, h * settings["scale"] / 25.4))


def finish(axis, grid=None):
    axis.spines[["top", "right"]].set_visible(False)
    if grid:
        axis.grid(axis=grid, color=PALETTE["pipe"], linewidth=0.5, alpha=0.55)
        axis.set_axisbelow(True)


def bool_column(data, name):
    return data[name].fillna(False).astype(str).str.lower().eq("true")


def network(table, size, s):
    fig = new_figure("network", s)
    ax = fig.add_axes([0.055, 0.075, 0.89, 0.78])
    edges = table[table.kind.eq("edge")]
    nodes = table[table.kind.eq("node")]
    segments = np.stack([edges[["x", "y"]].to_numpy(), edges[["x2", "y2"]].to_numpy()], axis=1)
    ax.add_collection(LineCollection(segments, colors=PALETTE["pipe"], linewidths=0.7 if s["poster"] else 0.4, zorder=1))
    ax.scatter(
        nodes.x, nodes.y, s=10 * s["scale"] ** 2, facecolor="white", edgecolor=PALETTE["navy"], linewidth=0.35 * s["scale"], zorder=2
    )
    truth = nodes[bool_column(nodes, "truth")]
    if len(truth):
        ax.scatter(truth.x, truth.y, s=62 * s["scale"] ** 2, color="white", linewidth=0, zorder=3)
        ax.scatter(
            truth.x,
            truth.y,
            s=35 * s["scale"] ** 2,
            color=PALETTE["coral"],
            edgecolor=PALETTE["navy"],
            linewidth=0.55 * s["scale"],
            zorder=4,
        )
    sensors = nodes[bool_column(nodes, "sensor")]
    source = nodes[bool_column(nodes, "source")]
    ax.scatter(
        sensors.x,
        sensors.y,
        s=19 * s["scale"] ** 2,
        marker="s",
        color=PALETTE["azure"],
        edgecolor=PALETTE["navy"],
        linewidth=0.6 * s["scale"],
        zorder=5,
    )
    ax.scatter(
        source.x,
        source.y,
        s=43 * s["scale"] ** 2,
        marker="^",
        color=PALETTE["mahina"],
        edgecolor=PALETTE["navy"],
        linewidth=0.7 * s["scale"],
        zorder=6,
    )
    xmin, xmax = nodes.x.min(), nodes.x.max()
    ymin, ymax = nodes.y.min(), nodes.y.max()
    dy = ymax - ymin
    scale_bar = table[table.kind.eq("scale_bar")].iloc[0]
    xb, yb, scale = scale_bar.x, scale_bar.y, scale_bar.length_m
    ax.plot([xb, scale_bar.x2], [yb, scale_bar.y2], color=PALETTE["navy"], linewidth=1.4 * s["scale"])
    ax.text(xb + scale / 2, yb - 0.028 * dy, f"{scale:g} m", ha="center", va="top", fontsize=s["direct"])
    ax.set_xlim(xmin - 0.06 * (xmax - xmin), xmax + 0.06 * (xmax - xmin))
    ax.set_ylim(ymin - 0.22 * dy, ymax + 0.035 * dy)
    ax.set_aspect("equal")
    ax.axis("off")
    name = "Historical" if size == 45 else "Exact"
    fig.text(
        0.5,
        0.945,
        f"{name} · {size} nodes · {len(edges)} {'pipes' if size == 45 else 'links'}",
        ha="center",
        va="top",
        fontsize=18 if s["poster"] else 9.5,
        fontweight="bold",
    )
    handles = [
        Line2D(
            [],
            [],
            marker="s",
            linestyle="none",
            markerfacecolor=PALETTE["azure"],
            markeredgecolor=PALETTE["navy"],
            label="12 sensors",
            markersize=s["marker"],
        )
    ]
    if size == 179:
        handles.append(
            Line2D(
                [],
                [],
                marker="o",
                linestyle="none",
                markerfacecolor=PALETTE["coral"],
                markeredgecolor=PALETTE["navy"],
                label="9 tested truth sites",
                markersize=s["marker"],
            )
        )
    handles.append(
        Line2D(
            [],
            [],
            marker="^",
            linestyle="none",
            markerfacecolor=PALETTE["mahina"],
            markeredgecolor=PALETTE["navy"],
            label="Supply point",
            markersize=s["marker"],
        )
    )
    fig.legend(
        handles=handles,
        loc="upper center",
        bbox_to_anchor=(0.5, 0.913),
        ncol=len(handles),
        frameon=False,
        handletextpad=0.45,
        columnspacing=1.1,
    )
    return fig


def error_label(value):
    if value >= 0.01:
        return f"{value:.3f}%"
    if value >= 1e-5:
        return f"{value:.4f}%"
    return f"{value:.2e}%"


def epanet(table, size, s):
    fig = new_figure("epanet_validation", s)
    axes = fig.subplots(1, 2)
    fig.subplots_adjust(left=0.155, right=0.98, bottom=0.23, top=0.84, wspace=0.68)
    for j, (ax, kind) in enumerate(zip(axes, ("head", "flow"))):
        block = table[table.kind.eq(kind)]
        x, y = block.local_value.to_numpy(), block.epanet_value.to_numpy()
        if kind == "flow":
            bound = max(np.max(np.abs(x)), np.max(np.abs(y))) * 1.07
            lo, hi = -bound, bound
        else:
            lo = min(x.min(), y.min())
            hi = max(x.max(), y.max())
            pad = max(hi - lo, 1e-15) * 0.055
            lo -= pad
            hi += pad
        ax.plot([lo, hi], [lo, hi], linestyle="--", color=PALETTE["grey"], linewidth=0.5 * s["scale"], zorder=1)
        ax.scatter(x, y, s=7 * s["scale"] ** 2, color=PALETTE["blue"], edgecolor="white", linewidth=0.2 * s["scale"], zorder=2)
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_aspect("equal", adjustable="box")
        label = "Head drop from source (m)" if kind == "head" else "Signed pipe flow (L/s)"
        ax.set_xlabel("Local model\n" + label)
        ax.set_ylabel("EPANET 2.2\n" + label)
        ax.set_title(
            f"({'a' if j == 0 else 'b'}) {'Nodal head' if kind == 'head' else 'Pipe flow'}",
            loc="left",
            fontweight="bold",
            pad=5 * s["scale"],
        )
        annotation = "Normalised MAE" if kind == "head" else "Normalised L1 error"
        ax.text(
            0.025,
            0.965,
            annotation + "\n" + error_label(float(block.error_percent.iloc[0])),
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=s["direct"],
        )
        ax.tick_params(length=2 * s["scale"], pad=2)
        ax.locator_params(axis="both", nbins=4)
        # Fix only in-range ticks. Locator proposals outside the view are not
        # rendered, but must not masquerade as clipped text in the audit.
        ticks = ax.xaxis.get_major_locator().tick_values(lo, hi)
        ticks = ticks[(ticks >= lo) & (ticks <= hi)]
        ax.set_xticks(ticks)
        ax.set_yticks(ticks)
        finish(ax)
    return fig


def spread_labels(values, spacing=11):
    """Move label positions only; all data markers retain exact x values."""
    positions = np.asarray(values, float).copy()
    for i in range(1, len(positions)):
        positions[i] = max(positions[i], positions[i - 1] + spacing)
    positions -= max(positions[-1] - 96, 0)
    if positions[0] < 5:
        positions += 5 - positions[0]
    return positions


def shortlist(table, size, s):
    fig = new_figure("shortlist_coverage", s)
    ax = fig.add_axes([0.30, 0.14, 0.675, 0.81])
    ys = np.arange(len(METHODS))[::-1]
    for method, y in zip(METHODS, ys):
        block = table[table.method.eq(method)].set_index("k").loc[list(KS)]
        values = block.coverage_percent.to_numpy()
        colour, marker = METHOD_STYLE[method]
        colour = PALETTE[colour]
        ax.plot(values, np.full(4, y), color=colour, alpha=0.65, linewidth=s["line"], zorder=2)
        ax.annotate(
            "",
            xy=(values[-1], y),
            xytext=(values[0], y),
            arrowprops={"arrowstyle": "-|>", "color": colour, "alpha": 0.5, "lw": s["line"], "shrinkB": s["marker"] + 2},
            zorder=2,
        )
        label_x = spread_labels(values)
        for j, (k, v, xtext) in enumerate(zip(KS, values, label_x)):
            offset = 0
            if j and abs(v - values[j - 1]) < 1:
                offset = -0.055
            ax.plot(
                v,
                y + offset,
                marker=marker,
                linestyle="none",
                markersize=s["marker"] + (1.1 if k == 1 else 0),
                markerfacecolor=colour if k == 1 else "white",
                markeredgecolor=PALETTE["navy"] if k == 1 else colour,
                markeredgewidth=0.9 * s["scale"],
                zorder=4,
            )
            if abs(xtext - v) > 1:
                ax.plot([v, xtext], [y + 0.085, y + 0.185], color=PALETTE["pipe"], linewidth=0.55 * s["scale"], zorder=1)
            ax.text(xtext, y + 0.22, f"{v:.1f}%", ha="center", va="bottom", fontsize=s["direct"], fontweight="bold" if k == 1 else "normal")
            ax.text(xtext, y - 0.16, f"k={k}", ha="center", va="top", fontsize=s["direct"], color=PALETTE["grey"])
            if abs(xtext - v) > 1:
                ax.plot([v, xtext], [y - 0.075, y - 0.135], color=PALETTE["pipe"], linewidth=0.45 * s["scale"], zorder=1)
    ax.set_xlim(0, 100)
    ax.set_ylim(-0.52, 4.65)
    ax.set_xticks([0, 20, 40, 60, 80, 100])
    ax.set_yticks(ys, [LABELS[m].replace(" (diagnostic)", "\n(diagnostic)") for m in METHODS])
    ax.tick_params(axis="y", length=2, pad=5)
    ax.set_xlabel("Coverage of the true leak location (%)", labelpad=7 * s["scale"])
    finish(ax, grid="x")
    return fig


def pool(table, size, s):
    fig = new_figure("candidate_pool", s)
    axes = fig.subplots(1, 2, sharey=True)
    fig.subplots_adjust(left=0.105, right=0.98, bottom=0.26, top=0.885, wspace=0.18)
    models = ("nearest_signature", "oracle_ml") if size == 45 else ("linear_nearest_signature", "nonlinear_one_sparse")
    for j, (ax, method) in enumerate(zip(axes, models)):
        selected = table[table.method.eq(method)]
        for metric, (colour, dash, label) in METRIC_STYLE.items():
            colour = PALETTE[colour]
            block = selected[selected.metric.eq(metric) & selected.layer.eq("expected")].sort_values("P")
            val = block.value.to_numpy() if size == 45 else block.high.to_numpy()
            if size == 179:
                sites = selected[selected.metric.eq(metric) & selected.layer.eq("site")]
                for site_id, site in sites.groupby("site"):
                    (line,) = ax.plot(
                        site.P, site.high * 100, color=colour, linestyle=dash, linewidth=0.3 * s["scale"], alpha=0.09, zorder=1
                    )
                    line.set_gid(f"site:{metric}:{site_id}")
                band = ax.fill_between(
                    block.P, block.high_ci_low * 100, block.high_ci_high * 100, color=colour, alpha=0.07, linewidth=0, zorder=1
                )
                band.set_gid(f"ci:{metric}")
                ref = selected[selected.metric.eq(metric) & selected.layer.eq("fixed_nine")].sort_values("P")
                (line,) = ax.plot(ref.P, ref.high * 100, color=colour, linestyle=dash, linewidth=0.6 * s["scale"], alpha=0.45, zorder=2)
                line.set_gid(f"fixed_nine:{metric}")
            band = ax.fill_between(
                block.P,
                block.low * 100,
                block.high * 100,
                facecolor="none",
                edgecolor=colour,
                hatch="///",
                alpha=0.11,
                linewidth=0,
                zorder=2,
            )
            band.set_gid(f"ties:{metric}")
            (line,) = ax.plot(block.P, val * 100, color=colour, linestyle=dash, linewidth=s["line"], label=label, zorder=3)
            line.set_gid(f"expected:{metric}")
            points = selected[selected.metric.eq(metric) & selected.layer.eq("chains")].sort_values("P")
            marker = "o" if j == 0 else ("v" if size == 45 else "s")
            means = points.value.to_numpy() * 100
            if "chain_p5" in points:
                lo = points.chain_p5.to_numpy() * 100
                hi = points.chain_p95.to_numpy() * 100
                errors = np.array([np.maximum(0, means - lo), np.maximum(0, hi - means)])
                bars = ax.errorbar(
                    points.P,
                    means,
                    yerr=errors,
                    fmt="none",
                    color=colour,
                    linewidth=0.6 * s["scale"],
                    capsize=2 * s["scale"],
                    zorder=4,
                    clip_on=False,
                )
                bars.lines[2][0].set_gid(f"chain_ranges:{metric}")
            (line,) = ax.plot(
                points.P,
                means,
                linestyle="none",
                marker=marker,
                markersize=s["marker"] - 1,
                markerfacecolor=colour,
                markeredgecolor=PALETTE["navy"],
                markeredgewidth=0.55 * s["scale"],
                zorder=5,
                clip_on=False,
            )
            line.set_gid(f"chains:{metric}")
        ax.set_xscale("log")
        ax.set_xlim(1, size - 1)
        ax.set_ylim(0, 104)
        ticks = [1, 3, 9, 20, 44] if size == 45 else [1, 3, 9, 20, 45, 90, 178]
        ax.set_xticks(ticks)
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.minorticks_off()
        ax.set_yticks([0, 20, 40, 60, 80, 100], ["0%", "20%", "40%", "60%", "80%", "100%"])
        ax.set_xlabel("Candidate pool P")
        panel = LABELS[method]
        if method == "oracle_ml":
            panel = "Oracle MF (diagnostic)"
        ax.set_title(f"({'a' if j == 0 else 'b'}) {panel}", loc="left", fontweight="bold", pad=5 * s["scale"])
        finish(ax, grid="y")
    axes[0].set_ylabel("Top-k coverage")
    handles = [
        Line2D([], [], color=PALETTE[c], linestyle=dash, linewidth=s["line"], label=label) for c, dash, label in METRIC_STYLE.values()
    ]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.09), ncol=4, frameon=False, handlelength=2.5, columnspacing=1.2)
    # A short visual key distinguishes constructions without paragraphs in plots.
    keys = [
        Line2D(
            [],
            [],
            linestyle="none",
            marker="o",
            markerfacecolor=PALETTE["grey"],
            markeredgecolor=PALETTE["navy"],
            markersize=s["marker"] - 1,
            label="Nested pools; bars: chain percentiles",
        )
    ]
    if size == 179:
        keys.insert(0, Line2D([], [], color=PALETTE["grey"], linewidth=0.6 * s["scale"], alpha=0.5, label="Fixed-nine reference"))
    fig.legend(
        handles=keys, loc="lower center", bbox_to_anchor=(0.5, 0.025), ncol=len(keys), frameon=False, handlelength=1.8, columnspacing=1
    )
    return fig


def draw_from_csv(csv, surface="report"):
    path = Path(csv)
    name = path.stem
    size = int(name.rsplit("_", 1)[1])
    kind = name.rsplit("_", 1)[0]
    table = pd.read_csv(path, float_precision="round_trip")
    settings = style(surface)
    return {"network": network, "epanet_validation": epanet, "shortlist_coverage": shortlist, "candidate_pool": pool}[kind](
        table, size, settings
    )


def render_all(out):
    checks = []
    for surface in ("report", "poster"):
        folder = out / surface
        folder.mkdir(exist_ok=True)
        for name in FIGURES:
            fig = draw_from_csv(out / "05_plotted_data" / f"{name}.csv", surface)
            fig.canvas.draw()
            renderer = fig.canvas.get_renderer()
            clipping = []
            from matplotlib.text import Text

            for artist in fig.findobj(Text):
                if not artist.get_visible() or not artist.get_text() or not artist.get_text().strip():
                    continue
                bounds = artist.get_window_extent(renderer)
                if (
                    bounds.width
                    and bounds.height
                    and (bounds.x0 < -1 or bounds.y0 < -1 or bounds.x1 > fig.bbox.width + 1 or bounds.y1 > fig.bbox.height + 1)
                ):
                    clipping.append(artist.get_text())
            if clipping:
                print(f"render clipping {surface}/{name}: {clipping}", flush=True)
            for ext in ("pdf", "svg", "png"):
                fig.savefig(folder / f"{name}.{ext}", dpi=350 if surface == "report" else 300)
            checks.append(
                {
                    "figure": name,
                    "surface": surface,
                    "width_mm": fig.get_figwidth() * 25.4,
                    "height_mm": fig.get_figheight() * 25.4,
                    "clipped_text": clipping,
                    "minimum_visible_font_pt": min(t.get_fontsize() for t in fig.findobj(Text) if t.get_visible() and t.get_text()),
                }
            )
            plt.close(fig)
    write_json(out / "07_metadata/render_checks.json", checks)
    contact_sheet(out)


def contact_sheet(out):
    from PIL import Image, ImageDraw

    canvas = Image.new("RGB", (1800, 2100), "white")
    draw = ImageDraw.Draw(canvas)
    for i, name in enumerate(FIGURES):
        # Rows compare equivalent figure types, columns show historical / Exact.
        col = 0 if name.endswith("_45") else 1
        row = i % 4
        im = Image.open(out / "report" / f"{name}.png").convert("RGB")
        im.thumbnail((860, 475))
        x = col * 900 + (900 - im.width) // 2
        y = row * 525 + 35
        canvas.paste(im, (x, y))
        draw.text((col * 900 + 20, row * 525 + 10), name, fill=PALETTE["navy"])
    canvas.save(out / "contact_sheet.png")
    # Grayscale preview retains line/marker/hatch distinctions at report size.
    canvas.convert("L").save(out / "contact_sheet_grayscale.png")
