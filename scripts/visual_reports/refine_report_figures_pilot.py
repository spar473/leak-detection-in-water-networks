"""F2/F5 print refinement from retained tables only; no inference or resampling.

Run from repository root with --out pointing to a new versioned package.
STAGE_A_AUDIT.md records the figure contracts before the first render.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FuncFormatter, NullLocator  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
APPROVED = ROOT / "results/additional_report_figures/final_report_figures_20261010_a4"
sys.path.insert(0, str(APPROVED / "generator"))
from p4p_style import P4P, apply_style, finish  # noqa: E402

F2, F5 = "fig02_exactness_and_cost", "fig05_candidate_density"
METHODS = ["linear_nearest_signature", "nonlinear_one_sparse"]
METHOD_LABELS = ["Nearest signature (linear)", "Nonlinear one-sparse"]
MM = 1 / 25.4
LEDGER: list[dict] = []
QA: dict = {"figures": {}, "checks": {}}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def style() -> None:
    apply_style()
    plt.rcParams.update({"font.size": 8.5, "xtick.labelsize": 8,
                         "ytick.labelsize": 8, "legend.fontsize": 8,
                         "axes.labelsize": 8.5, "axes.titlesize": 9})


def canvas(height):
    return plt.figure(figsize=(144 * MM, height * MM))


def title(ax, letter, label):
    ax.set_title(f"({letter})  {label}", loc="left", fontsize=9, pad=5)


def save(fig, out: Path, stem: str, alt: str):
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    outside = []
    for text in fig.findobj(matplotlib.text.Text):
        if text.get_visible() and text.get_text():
            bb = text.get_window_extent(renderer)
            if bb.x0 < -1 or bb.y0 < -1 or bb.x1 > fig.bbox.width + 1 or bb.y1 > fig.bbox.height + 1:
                outside.append(text.get_text())
    QA["figures"][stem] = {
        "width_mm": 144, "height_mm": round(float(fig.get_size_inches()[1] * 25.4), 3),
        "ordinary_text_min_pt": min(t.get_fontsize() for t in fig.findobj(matplotlib.text.Text)
                                    if t.get_visible() and t.get_text()),
        "text_outside_canvas": outside, "alt_text": alt,
    }
    out.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "svg", "png"):
        path = out / f"{stem}.{ext}"
        if path.exists():
            raise FileExistsError(path)
        fig.savefig(path, dpi=400, facecolor="white")
    plt.close(fig)


def log_times(ax):
    ax.set_xscale("log")
    ax.set_xlim(0.16, 3500)
    ax.set_xticks([1, 10, 100, 1000], ["1", "10", "100", "1000"])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_yticks([])
    finish(ax, "x")
    ax.spines["left"].set_visible(False)


def fidelity(fig, box, data, summary=False):
    ax = fig.add_axes(box)
    for x, key, color, marker in [(0, "exact", P4P["navy"], "o"), (1, "map", P4P["coral"], "^")]:
        s = data[data.series == f"a:{key}_336_states"]
        lo, hi = s.value_m.min(), s.value_m.max()
        if summary:
            ax.plot([x, x], [lo, hi], color=color, lw=1.2)
            ax.scatter([x, x], [lo, hi], s=20, marker=marker, facecolor="white", edgecolor=color, zorder=4)
        else:
            jitter = np.linspace(-0.10, 0.10, len(s))
            ax.scatter(x + jitter, s.value_m, s=3.2, color=color, marker=marker, alpha=.60, linewidths=0)
        role = "fidelity_range_inputs" if summary else "fidelity_state_points"
        LEDGER.extend(s.assign(figure=f"F2_{'B' if summary else 'A'}", role=role).to_dict("records"))
        ax.annotate("2.60e−18" if key == "exact" else "0.382", (x, hi), xytext=(0, 7),
                    textcoords="offset points", ha="center", fontsize=8)
    ax.set_yscale("log")
    ax.set_ylim(3e-21, 150)
    ax.set_xlim(-.5, 1.5)
    ax.set_yticks([1e-18, 1e-12, 1e-6, 1], ["1e−18", "1e−12", "1e−6", "1"])
    ax.yaxis.set_minor_locator(NullLocator())
    ax.set_xticks([0, 1], ["Exact\n179 nodes", "Map\n45 nodes"])
    ax.set_ylabel("Max. head difference (m)")
    finish(ax)
    title(ax, "a", "Difference from Parent")
    fig.text(.12, .055, "Parent baseline: 770 nodes", fontsize=8)
    return ax


def f2_a(data, out):
    fig = canvas(66)
    fidelity(fig, [.12, .27, .32, .61], data)
    specs = [("forward_40_solve_suite_median", "40 forward solves", "median of 3 runs"),
             ("linear_full_sweep", "Linear full sweep", "1,728 scored trials"),
             ("nonlinear_per_trial", "Nonlinear one-sparse", "mean/trial, 9 clean trials")]
    fig.text(.51, .96, "(b)  Three timing workloads", fontsize=9, va="top")
    for i, (key, name, qualifier) in enumerate(specs):
        ax = fig.add_axes([.56, .25 + (2-i)*.225, .40, .10])
        s = data[data.series == "b:" + key].sort_values("nodes")
        for row in s.itertuples():
            c, mk, fill = ((P4P["navy"], "o", P4P["navy"]) if row.nodes == 770 else
                           (P4P["blue"], "s", "white") if row.nodes == 179 else
                           (P4P["coral"], "^", "white") if row.nodes == 45 else
                           (P4P["grey_navy"], ".", P4P["grey_navy"]))
            ax.plot(row.seconds, 0, marker=mk, ms=4.8 if row.nodes in [770,179,45] else 3,
                    mfc=fill, mec=c, ls="none")
        parent = s.loc[s.nodes == 770, "seconds"].item()
        exact = s.loc[s.nodes == 179, "seconds"].item()
        ax.text(0, 1.55, f"{name}  ({parent/exact:.1f}×)", transform=ax.transAxes, fontsize=8)
        ax.text(0, .95, qualifier, transform=ax.transAxes, fontsize=8, color=P4P["grey_navy"])
        ax.set_ylim(-.8, .8)
        log_times(ax)
        if i < 2:
            ax.tick_params(labelbottom=False)
        else:
            ax.set_xlabel("Wall time (s; log scale)")
        LEDGER.extend(s.assign(figure="F2_A", role="timing").to_dict("records"))
    handles = [Line2D([], [], ls="none", marker=mk, mfc=fc, mec=c, label=lab, ms=4.5)
               for mk,fc,c,lab in [("o",P4P["navy"],P4P["navy"],"Parent"),
                                  ("s","white",P4P["blue"],"Exact"), ("^","white",P4P["coral"],"Map")]]
    fig.legend(handles=handles, loc="lower right", bbox_to_anchor=(.99, .005), ncol=3,
               fontsize=8, columnspacing=.9, handletextpad=.3)
    save(fig, out, F2 + "_A", "Exact and Map head errors across 336 states, and three separate timing ladders. "
         "Exact preserves numerical precision; Parent/Exact timing ratios are workload-specific.")


def f2_b(data, out):
    fig = canvas(58)
    fidelity(fig, [.12, .30, .32, .56], data, summary=True)
    ax = fig.add_axes([.49, .13, .50, .73])
    ax.axis("off")
    title(ax, "b", "Measured wall time (s)")
    x = [0, .58, .78, .97]
    for xp, label in zip(x, ["Separate workload", "Parent", "Exact", "Map"], strict=True):
        ax.text(xp, .86, label, fontsize=8, ha="left" if xp == 0 else "right", weight="bold")
    ax.plot([0, 1], [.81, .81], lw=.6, color=P4P["grey_navy"])
    spec = [("forward_40_solve_suite_median", "40 forward solves\nmedian of 3 runs", .64),
            ("linear_full_sweep", "Sequential linear\nfull sweep; 1,728 trials", .36),
            ("nonlinear_per_trial", "Sequential nonlinear\none-sparse\nmean/trial (n = 9)", .08)]
    for key, name, y in spec:
        s = data[data.series == "b:" + key].set_index("nodes")
        ax.text(0, y, name, fontsize=8, va="center", linespacing=1.25)
        for xp, n in zip(x[1:], [770,179,45], strict=True):
            v = s.loc[n,"seconds"] if n in s.index else None
            ax.text(xp, y+.035, f"{v:.3f}" if v is not None else "—", ha="right", fontsize=8)
        ratio = s.loc[770,"seconds"] / s.loc[179,"seconds"]
        ax.text(.78, y-.08, f"{ratio:.1f}×", ha="right", fontsize=8, color=P4P["blue"])
        if 45 in s.index:
            ratio = s.loc[770,"seconds"] / s.loc[45,"seconds"]
            ax.text(.97, y-.08, f"{ratio:.1f}×", ha="right", fontsize=8, color=P4P["grey_navy"])
        shown = s.loc[s.index.isin([770,179,45])].reset_index()
        LEDGER.extend(shown.assign(figure="F2_B", role="timing_table_inputs").to_dict("records"))
    ax.set_xlim(0,1)
    ax.set_ylim(-.08,1)
    fig.text(.51, .015, "Ratios: Parent / arm; — = not measured", fontsize=8)
    save(fig, out, F2 + "_B", "Descriptive range of head errors for Exact and Map, with a table of separate workload times. "
         "Exact head error is at numerical precision. Unmeasured Map inversion times are shown as dashes.")


def pool_axis(ax, ylabel=True):
    ax.set_xscale("log")
    ax.set_xlim(8, 200)
    ax.set_xticks([9,20,45,90,178], ["9","20","45","90","178"])
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_ylim(0, 1)
    ax.set_yticks([0,.25,.5,.75,1])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v*100:.0f}"))
    ax.set_ylabel("Accuracy (%)" if ylabel else "")
    ax.axvline(9, color=P4P["pipe_grey"], lw=.6, zorder=0)
    ax.axvline(178, color=P4P["pipe_grey"], lw=.6, zorder=0)
    finish(ax)


def density(ax, data, panel, metric, method_i, variant, ci=True, extras=False):
    col = P4P["navy"] if method_i == 0 else P4P["blue"]
    s = data[(data.series_id == f"{panel}:{metric}:random177") & (data.P >= 9)].sort_values("P")
    dash = "-" if metric == "top1" else (0,(4,2))
    if ci:
        ax.fill_between(s.P, s.ci_low, s.ci_high, facecolor=P4P["mahina"], alpha=.20, linewidth=0, zorder=1)
    ax.fill_between(s.P, s.plot_y, s.tie_high, facecolor="none", edgecolor=col,
                    hatch="////", linewidth=.3, alpha=.48, zorder=2)
    ax.plot(s.P, s.plot_y, color=col, ls=dash, lw=1.3, zorder=4)
    anchors = s[s.P.isin([9,178])]
    ax.plot(anchors.P, anchors.plot_y, ls="none", marker="o" if metric == "top1" else "^",
            ms=4, mfc=col if metric == "top1" else "white", mec=col, zorder=6)
    LEDGER.extend(s.assign(figure="F5_"+variant, role="random_curve").to_dict("records"))
    if metric == "top1":
        ax.plot(s.P, 1/s.P, color=P4P["grey_navy"], lw=.7, ls=":", zorder=3)
        ax.text(16, .055, "chance 1/P", fontsize=8, color=P4P["grey_navy"])
    if extras:
        fixed = data[data.series_id == f"{panel}:top1:fixed9"].sort_values("P")
        ax.plot(fixed.P, fixed.plot_y, color=P4P["grey_navy"], ls=(0,(4,1,1,1)), lw=1.0, zorder=4)
        chain = data[data.series_id == f"{panel}:top1:retained_chains"].sort_values("P")
        ax.errorbar(chain.P, chain.plot_y, yerr=[chain.plot_y-chain.chain_p5,chain.chain_p95-chain.plot_y],
                    fmt="s", ls="none", ms=4.2, color=col, mfc="white", mec=col, ecolor=col,
                    capsize=2, elinewidth=.9, zorder=7)
        LEDGER.extend(fixed.assign(figure="F5_"+variant,role="fixed9_curve").to_dict("records"))
        LEDGER.extend(chain.assign(figure="F5_"+variant,role="seeded_chain_range").to_dict("records"))


def h1_notes(fig, claim, y):
    for x, method in zip([.11,.57], METHODS, strict=True):
        s = claim["per_estimator"][method]
        fig.text(x, y, f"H1 seeded: {s['macro_difference']*100:.1f} pp "
                 f"[{s['ci_low']*100:.1f}, {s['ci_high']*100:.1f}]", fontsize=8)


def f5_a(data, claim, out):
    fig = canvas(76)
    for i, panel in enumerate("ab"):
        ax = fig.add_axes([.10+i*.465,.34,.405,.36])
        pool_axis(ax, i==0)
        density(ax,data,panel,"top1",i,"A",extras=True)
        density(ax,data,panel,"within500",i,"A",ci=False)
        title(ax,panel,METHOD_LABELS[i])
        ax.set_xlabel("Candidate pool size P")
    fig.text(.10,.965,"Fixed nine truth sites; expanded search pools; 12 sensors", fontsize=8.5, va="top")
    fig.legend(handles=[Line2D([],[],color=P4P["navy"],label="Top-1 (solid)"),
                        Line2D([],[],color=P4P["navy"],ls="--",label="Within 500 m (dashed)"),
                        Patch(facecolor=P4P["mahina"],alpha=.20,label="95% CI envelope (Top-1)"),
                        Patch(facecolor="white",edgecolor=P4P["navy"],hatch="////",label="Tie endpoints (hatching)")],
               loc="upper center",bbox_to_anchor=(.52,.925),ncol=2,fontsize=8,columnspacing=1)
    fig.text(.10,.125,"Dash-dot: nine truths + random fill; squares: retained seeded pools",fontsize=8)
    fig.text(.10,.075,"Square bars: chain p5–p95 (50 chains at P = 20, 45, 90); not CIs",fontsize=8)
    h1_notes(fig,claim,.015)
    save(fig,out,F5+"_A","Two estimator panels show Top-1 and within-500-m random-pool accuracy for P9 to P178. "
         "Top-1 CI envelopes, hatched tie intervals and seeded chain ranges have distinct encodings. "
         "Separate H1 text reports the fixed-nine seeded contrast, not the curve endpoint contrast.")


def f5_b(data, claim, out):
    fig = canvas(100)
    for r,metric in enumerate(["top1","within500"]):
        for c,panel in enumerate("ab"):
            ax=fig.add_axes([.10+c*.465,.55-r*.30,.405,.20])
            pool_axis(ax,c==0)
            density(ax,data,panel,metric,c,"B",extras=(r==0))
            title(ax,"abcd"[r*2+c],"Top-1" if r==0 else "Within 500 m")
            if r==1:
                ax.set_xlabel("Candidate pool size P")
    for x,label in zip([.30,.765],METHOD_LABELS,strict=True):
        fig.text(x,.932,label,ha="center",fontsize=9,weight="bold")
    fig.text(.10,.99,"Nine fixed truth sites; candidate pools vary (12 sensors)",fontsize=8.5,va="top")
    fig.legend(handles=[Patch(facecolor=P4P["mahina"],alpha=.20,label="95% CI envelope"),
                        Patch(facecolor="white",edgecolor=P4P["navy"],hatch="////",label="Tie endpoints"),
                        Line2D([],[],color=P4P["grey_navy"],ls="-.",label="Nine truths + random"),
                        Line2D([],[],ls="none",marker="s",mfc="white",mec=P4P["navy"],label="Seeded pools / chain range")],
               loc="upper center",bbox_to_anchor=(.52,.895),ncol=2,fontsize=8,columnspacing=1)
    fig.text(.10,.095,"Squares: p5–p95 over 50 chains at P = 20, 45, 90; endpoints n = 1",fontsize=8)
    fig.text(.10,.055,"H1: fixed-nine seeded P178 − P9; paired hierarchical 95% CI",fontsize=8)
    h1_notes(fig,claim,.015)
    save(fig,out,F5+"_B","Four panels separate Top-1 and within-500-m metrics for two estimators. "
         "Both retain original hierarchical CI envelopes and tie endpoints. Top-1 additionally shows the "
         "fixed-nine curve and descriptive seeded chain ranges. H1 contrasts are separately labelled.")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--rerender",action="store_true",help="Archive and refine this pilot's own draft exports")
    args=parser.parse_args()
    out=args.out.resolve()
    if args.rerender:
        old=json.loads((out/"manifest.json").read_text(encoding="utf-8"))
        assert old["generator"]==str(Path(__file__).relative_to(ROOT))
        attempt=out/"qa"/f"layout_attempt_{len(list((out/'qa').glob('layout_attempt_*')))+1:02}"
        attempt.mkdir()
        for p in (out/"figures").glob("*"):
            if p.stem in [F2+"_A",F2+"_B",F5+"_A",F5+"_B"] and p.suffix in [".pdf",".svg",".png"]:
                shutil.copy2(p,attempt/p.name)
                p.unlink()
        shutil.copy2(out/"qa/render_checks.json",attempt/"render_checks.json")
        style()
        d2=pd.read_csv(out/"source"/f"{F2}.csv")
        d5=pd.read_csv(out/"source"/f"{F5}.csv")
        claim=json.loads((out/"source/primary_claim.json").read_text(encoding="utf-8"))
        f2_a(d2,out/"figures")
        f2_b(d2,out/"figures")
        f5_a(d5,claim,out/"figures")
        f5_b(d5,claim,out/"figures")
        QA["checks"]=old["checks"]
        pd.DataFrame(LEDGER).to_csv(out/"source/plotted_mark_ledger.csv",index=False)
        write_json(out/"qa/render_checks.json",QA)
        old.update(figures=QA["figures"],generator_sha256=sha(Path(__file__)))
        old["outputs"]={str(p.relative_to(out)):sha(p) for p in out.rglob("*") if p.is_file() and p.name!="manifest.json"}
        write_json(out/"manifest.json",old)
        print(json.dumps(QA,indent=2))
        return
    if (out/"manifest.json").exists() or (out/"figures").exists():
        raise FileExistsError("Choose a fresh versioned output directory")
    for sub in ["source","reference/generator","retained_reference","figures","supporting","qa","captions"]:
        (out/sub).mkdir(parents=True,exist_ok=True)
    protected={str(p.relative_to(ROOT)):sha(p) for p in APPROVED.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    write_json(out/"source/original_package_sha256.json",protected)
    original_manifest=json.loads((APPROVED/"generator/build_manifest.json").read_text(encoding="utf-8"))
    verified=[]
    for fig_id in [F2,F5,"fig08_snr_accuracy","fig06_coverage_burden"]:
        for rec in original_manifest["figures"][fig_id]["inputs"]:
            p=ROOT/rec["path"]
            assert sha(p)==rec["sha256"],str(p)
            verified.append(rec)
    claim_path=ROOT/"results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json"
    claim=json.loads(claim_path.read_text(encoding="utf-8"))
    shutil.copy2(claim_path,out/"source/primary_claim.json")
    for name in [F2,F5]:
        shutil.copy2(APPROVED/"source"/f"{name}.csv",out/"source"/f"{name}.csv")
        for ext in ["pdf","svg","png"]:
            shutil.copy2(APPROVED/"figures"/f"{name}.{ext}",out/"retained_reference"/f"{name}.{ext}")
    subprocess.run([sys.executable,str(APPROVED/"generator/build_figures.py"),str(ROOT),str(out/"reference"),"fig02","fig05"],
                   check=True,cwd=ROOT)
    for name in [F2,F5]:
        old=pd.read_csv(APPROVED/"source"/f"{name}.csv")
        new=pd.read_csv(out/"reference/source"/f"{name}.csv")
        pd.testing.assert_frame_equal(old,new,check_exact=False,rtol=1e-12,atol=0)
    style()
    d2=pd.read_csv(out/"source"/f"{F2}.csv")
    d5=pd.read_csv(out/"source"/f"{F5}.csv")
    for method,panel in zip(METHODS,"ab",strict=True):
        chain=d5[d5.series_id==f"{panel}:top1:retained_chains"].set_index("P")
        h=claim["per_estimator"][method]
        assert np.isclose(chain.loc[9,"plot_y"],h["macro_top1_p9"])
        assert np.isclose(chain.loc[178,"plot_y"],h["macro_top1_p178"])
        assert np.isclose(chain.loc[178,"plot_y"]-chain.loc[9,"plot_y"],h["macro_difference"])
        assert (chain.loc[[20,45,90],"n_chains"]==50).all()
        assert (chain.loc[[9,178],"n_chains"]==1).all()
    f2_a(d2,out/"figures")
    f2_b(d2,out/"figures")
    f5_a(d5,claim,out/"figures")
    f5_b(d5,claim,out/"figures")
    pd.DataFrame(LEDGER).to_csv(out/"source/plotted_mark_ledger.csv",index=False)
    for stem,label in [(F2,"F2_E5_gates_and_full_timing_ladders"),(F5,"F5_full_range_pool_policy_reference")]:
        for ext in ["pdf","svg","png"]:
            shutil.copy2(out/"reference/figures"/f"{stem}.{ext}",out/"supporting"/f"{label}.{ext}")
    for rel,digest in protected.items():
        assert sha(ROOT/rel)==digest,rel
    QA["checks"]={"upstream_manifest_inputs_match":len(verified),"original_package_files_unchanged":len(protected),
                   "reference_regeneration_values_match":True,"seeded_H1_endpoints_match":True,
                   "no_simulation_fit_or_bootstrap_executed":True,
                   "source_csv_copies_byte_identical":all(sha(out/"source"/f"{s}.csv")==sha(APPROVED/"source"/f"{s}.csv")
                                                          for s in [F2,F5])}
    write_json(out/"qa/render_checks.json",QA)
    write_json(out/"manifest.json",{"generator":str(Path(__file__).relative_to(ROOT)),"generator_sha256":sha(Path(__file__)),
               "inputs":verified+[{"path":str(claim_path.relative_to(ROOT)),"sha256":sha(claim_path)}],
               "figures":QA["figures"],"checks":QA["checks"],
               "statistics":"Original hierarchical intervals and chain percentiles reused, no resampling",
               "display_selection":"Main F5 P9–178; P1–8 retained in source/reference. No trials excluded.",
               "outputs":{str(p.relative_to(out)):sha(p) for p in out.rglob("*") if p.is_file() and p.name!="manifest.json"}})
    print(json.dumps(QA,indent=2))


if __name__=="__main__":
    main()
