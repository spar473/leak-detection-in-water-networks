"""Controlled stage-2 F8/F6 refinement; retained rows only, no scientific reruns."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import refine_report_figures_pilot as pilot  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import NullLocator  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
APPROVED = ROOT / "results/additional_report_figures/final_report_figures_20261010_a4"
PREVIOUS = ROOT / "results/additional_report_figures/final_report_figures_20261011_pilot_v1"
OUT = ROOT / "results/additional_report_figures/final_report_figures_20261011_stage2_v1"
F2, F5 = pilot.F2, pilot.F5
F8, F6 = "fig08_snr_accuracy", "fig06_coverage_burden"
STEMS = [F2,F5,F8,F6]
SUFFIX = {F2:"B_approved", F5:"A_final", F8:"refined", F6:"refined"}
P4P = pilot.P4P
METHODS = pilot.METHODS
LABELS = pilot.METHOD_LABELS
ROWS: list[dict] = []
POINTS: list[dict] = []


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def dump(p, value):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(value,indent=2,ensure_ascii=False),encoding="utf-8")


def rows(frame, figure, role):
    ROWS.extend(frame.assign(figure=figure,role=role).to_dict("records"))


def point_records(ax, x, y, lo, hi, figure, series):
    # Capture actual artist input coordinates for independent retained-row QA.
    for xv,yv,lv,hv in zip(x,y,lo,hi,strict=True):
        POINTS.append(dict(figure=figure,series_id=series,x=float(xv),y=float(yv),low=float(lv),high=float(hv)))


def percent(ax, ylabel="Accuracy (%)"):
    ax.set_ylim(-.025,1.045)
    ax.set_yticks([0,.25,.5,.75,1],["0","25","50","75","100"])
    ax.set_ylabel(ylabel)
    pilot.finish(ax)


def save(fig, stem, alt):
    fig.canvas.draw()
    renderer=fig.canvas.get_renderer()
    texts=[t for t in fig.findobj(matplotlib.text.Text) if t.get_visible() and t.get_text()]
    overlaps=[]
    for i,a in enumerate(texts):
        aa=a.get_window_extent(renderer)
        for b in texts[i+1:]:
            bb=b.get_window_extent(renderer)
            width=min(aa.x1,bb.x1)-max(aa.x0,bb.x0)
            height=min(aa.y1,bb.y1)-max(aa.y0,bb.y0)
            if width>1 and height>1:
                overlaps.append([a.get_text(),b.get_text()])
    pilot.save(fig,OUT/"figures",stem+"_"+SUFFIX[stem],alt)
    pilot.QA["figures"][stem+"_"+SUFFIX[stem]]["text_bbox_overlaps"]=overlaps


def f5_final(d, claim):
    fig=pilot.canvas(76)
    for i,panel in enumerate("ab"):
        ax=fig.add_axes([.10+i*.465,.28,.405,.42])
        pilot.pool_axis(ax,i==0)
        pilot.density(ax,d,panel,"top1",i,"stage2",extras=True)
        pilot.density(ax,d,panel,"within500",i,"stage2",ci=False)
        pilot.title(ax,panel,LABELS[i])
        ax.set_xlabel("Candidate pool size P")
    fig.text(.10,.965,"Fixed nine truth sites; expanded search pools; 12 sensors",fontsize=8.5,va="top")
    fig.legend(handles=[Line2D([],[],color=P4P["navy"],label="Top-1 (solid)"),
                        Line2D([],[],color=P4P["navy"],ls="--",label="Within 500 m (dashed)"),
                        Patch(facecolor=P4P["mahina"],alpha=.20,label="95% CI envelope (Top-1)"),
                        Patch(facecolor="white",edgecolor=P4P["navy"],hatch="////",label="Tie endpoints (hatching)")],
               loc="upper center",bbox_to_anchor=(.52,.925),ncol=2,fontsize=8,columnspacing=1)
    fig.text(.10,.085,"Seeded H1: P178 − P9, change [paired hierarchical 95% CI], pp",fontsize=8)
    pilot.h1_notes(fig,claim,.025)
    save(fig,F5,"Approved F5 A with fewer technical footer lines. All retained curves and intervals are unchanged; "
         "seeded H1 contrasts and paired hierarchical intervals remain below the axes.")


def snr_axis(ax, noiseless=False):
    ax.set_xscale("log")
    ax.set_xlim(1.2e-3,2.4e4 if noiseless else 3e3)
    if noiseless:
        ax.set_xticks([.01,1,100,12000],["0.01","1","100","∞"])
        ax.axvline(4500,color=P4P["pipe_grey"],ls=":",lw=.7)
    else:
        ax.set_xticks([.01,1,100,1000],["0.01","1","100","1000"])
    ax.xaxis.set_minor_locator(NullLocator())
    percent(ax)


def f8_refined(d, support):
    fig=pilot.canvas(104)
    fig.legend(handles=[Line2D([],[],color=P4P["navy"],marker="o",ms=3.5,label="Nearest signature"),
                        Line2D([],[],color=P4P["blue"],ls="--",marker="s",ms=3.5,label="Nonlinear one-sparse"),
                        Patch(facecolor=P4P["mahina"],alpha=.20,label="95% CI envelope"),
                        Patch(facecolor="white",edgecolor=P4P["navy"],hatch="////",label="Tie endpoints")],
               loc="upper center",bbox_to_anchor=(.53,1.0),ncol=2,fontsize=8,columnspacing=1.1)
    for c,metric in enumerate(["top1","within500"]):
        ax=fig.add_axes([.10+c*.465,.66,.405,.185])
        snr_axis(ax,True)
        if c:
            ax.set_ylabel("")
        pilot.title(ax,"ab"[c],"Top-1" if c==0 else "Within 500 m")
        for j,panel in enumerate("ab"):
            col=P4P["navy"] if j==0 else P4P["blue"]
            mk="o" if j==0 else "s"
            style="-" if j==0 else "--"
            s=d[d.series_id==f"{panel}:{metric}:low"].sort_values("plot_x")
            z=d[d.series_id==f"{panel}:{metric}:noiseless"]
            ax.fill_between(s.plot_x,s.ci_low,s.ci_high,color=col,alpha=.075,lw=0,zorder=1)
            ax.fill_between(s.plot_x,s.plot_y,s.tie_high,facecolor="none",edgecolor=col,
                            hatch="////",alpha=.40,lw=.25,zorder=2)
            ax.plot(s.plot_x,s.plot_y,color=col,ls=style,marker=mk,ms=2.9,mec=P4P["navy"],mew=.4,lw=1.05,zorder=4)
            # Separate noiseless points by tiny display offsets only, as before.
            zx=z.plot_x*(.85 if j==0 else 1.18)
            ax.errorbar(zx,z.plot_y,yerr=[z.plot_y-z.ci_low,z.ci_high-z.plot_y],fmt=mk,
                        color=col,mec=P4P["navy"],ms=3.6,elinewidth=.7,capsize=1.5,zorder=5)
            rows(s,F8,"pooled_noisy_tie_and_ci")
            rows(z,F8,"separate_noiseless_ci")
            point_records(ax,s.plot_x,s.plot_y,s.ci_low,s.ci_high,F8,s.series_id.iloc[0])
            point_records(ax,z.plot_x,z.plot_y,z.ci_low,z.ci_high,F8,z.series_id.iloc[0])
    fig.text(.54,.565,"Sensor SNR (log scale); ∞ = noiseless",ha="center",fontsize=8.5,color=P4P["grey_navy"])
    fig.text(.015,.530,"Shared noisy-bin support: upper SNR bound, trials and sites",fontsize=8)
    bins=support[support.group_kind.eq("pooled_bin")].reset_index(drop=True)
    cols=np.linspace(.16,.985,len(bins))
    for yp,label in [(.489,"Upper"),(.454,"Trials"),(.419,"Sites")]:
        fig.text(.015,yp,label,fontsize=8,color=P4P["grey_navy"])
    for xp,r in zip(cols,bins.itertuples(),strict=True):
        upper="∞" if np.isinf(r.snr_upper) else f"{r.snr_upper:g}"
        for yp,txt in [(.489,upper),(.454,str(r.n_trials_per_estimator)),(.419,str(r.n_sites))]:
            fig.text(xp,yp,txt,ha="center",fontsize=8)
    table=fig.add_axes([.012,.477,.98,.001])
    table.axis("off")
    table.plot([0,1],[0,0],color=P4P["pipe_grey"],lw=.5,transform=table.transAxes)
    rows(d[d.series_id=="a:support"],F8,"shared_exact_support_counts")
    for c,method in enumerate(METHODS):
        ax=fig.add_axes([.10+c*.465,.16,.405,.185])
        snr_axis(ax)
        ax.set_ylabel("Seeded Top-1 (%)" if c==0 else "")
        ax.set_xlabel("Sensor SNR")
        pilot.title(ax,"cd"[c],"Linear: truth type" if c==0 else "Nonlinear: truth type")
        for tt,col,mk in [("sensor_node",P4P["navy"],"o"),("non_sensor",P4P["azure"],"s")]:
            s=d[d.series_id==f"c:{method}:{tt}"].sort_values("plot_x")
            ax.errorbar(s.plot_x,s.plot_y,yerr=[s.plot_y-s.ci_low,s.ci_high-s.plot_y],
                        color=col,ls="-" if c==0 else "--",marker=mk,ms=3.2,
                        mfc=col if c==0 else "white",mec=P4P["navy"],mew=.6,
                        elinewidth=.55,capsize=1.15,lw=1.0,zorder=3)
            rows(s,F8,"seeded_truth_type_ci")
            point_records(ax,s.plot_x,s.plot_y,s.ci_low,s.ci_high,F8,s.series_id.iloc[0])
    fig.legend(handles=[Line2D([],[],ls="none",marker="o",mfc=P4P["navy"],mec=P4P["navy"],label="Sensor-node truths"),
                        Line2D([],[],ls="none",marker="s",mfc=P4P["azure"],mec=P4P["navy"],label="Non-sensor truths")],
               loc="lower center",bbox_to_anchor=(.52,-.005),ncol=2,fontsize=8)
    save(fig,F8,"Two pooled SNR metric panels, a shared exact noisy-bin support table, and two estimator facets "
         "of seeded truth-type Top-1. All noisy/noiseless values, tie endpoints and original hierarchical intervals retained.")


def f6_refined(d):
    fig=pilot.canvas(76)
    styles={9:(P4P["azure"],"o","-"),20:(P4P["mahina"],"s",":"),
            45:(P4P["grey_navy"],"^","-."),90:(P4P["blue"],"D",(0,(5,2))),
            178:(P4P["navy"],"v",(0,(2,1.4)))}
    fig.text(.10,.975,"P = candidate-pool size; k = shortlist size",fontsize=8.5,va="top")
    fig.legend(handles=[Line2D([],[],color=col,marker=mk,ls=ls,ms=3.8,mec=P4P["navy"],mew=.5,label=f"P = {p}")
                        for p,(col,mk,ls) in styles.items()],loc="upper center",bbox_to_anchor=(.52,.94),
               ncol=5,fontsize=8,columnspacing=.95,handlelength=1.7,handletextpad=.4)
    for c,method in enumerate(METHODS):
        ax=fig.add_axes([.10+c*.465,.28,.405,.51])
        percent(ax,"Top-k coverage (%)" if c==0 else "")
        ax.set_xlim(0,2250)
        ax.set_xticks([0,1000,2000])
        ax.set_xlabel("Mean incident pipe length (m)")
        pilot.title(ax,"ab"[c],LABELS[c])
        for p,(col,mk,ls) in styles.items():
            s=d[d.series_id==f"{method}:P{p}"].sort_values("k")
            if p in [9,178]:
                ax.fill_between(s.mean_burden_m,s.band_low,s.band_high,facecolor=col,alpha=.14,lw=0,zorder=1)
            else:
                ax.errorbar(s.mean_burden_m,s.coverage,yerr=[s.coverage-s.band_low,s.band_high-s.coverage],
                            xerr=[s.mean_burden_m-s.burden_p5_m,s.burden_p95_m-s.mean_burden_m],
                            fmt="none",ecolor=P4P["grey_navy"],elinewidth=.5,alpha=.65,capsize=0,zorder=2)
            ax.plot(s.mean_burden_m,s.coverage,color=col,ls=ls,marker=mk,ms=3.5,mec=P4P["navy"],mew=.55,lw=1.15,zorder=4)
            if p in [9,178]:
                first,last=s.iloc[0],s.iloc[-1]
                ax.annotate("k = 1",(first.mean_burden_m,first.coverage),xytext=(0,12) if p==9 else (3,-11),
                            textcoords="offset points",fontsize=8,color=P4P["grey_navy"],ha="center" if p==9 else "left")
                ax.annotate(f"k = {int(last.k)}",(last.mean_burden_m,last.coverage),xytext=(5,0),
                            textcoords="offset points",fontsize=8,color=P4P["grey_navy"],va="center")
            rows(s,F6,"endpoint_hierarchical_ci" if p in [9,178] else "intermediate_chain_percentiles")
            point_records(ax,s.mean_burden_m,s.coverage,s.band_low,s.band_high,F6,s.series_id.iloc[0])
    fig.text(.10,.07,"Bands: endpoint 95% CIs; crosses: intermediate chain p5–p95",fontsize=8)
    fig.text(.10,.015,"Successive points increase k; burden is an incident-pipe-length proxy",fontsize=8)
    save(fig,F6,"Two coverage–burden panels with five pool-size curves distinguished by shapes and dashes. "
         "All shortlist points and intervals retained; endpoint CIs are bands and intermediate chain ranges are crosses.")


def build(rerender=False):
    if not (OUT/"DESIGN_CONTRACT.md").exists():
        raise FileNotFoundError("Write the stage-2 design contract before rendering")
    if (OUT/"manifest.json").exists() and not rerender:
        raise FileExistsError("Stage already built; use --rerender only for its own drafts")
    if rerender:
        attempt=OUT/"qa"/f"layout_attempt_{len(list((OUT/'qa').glob('layout_attempt_*')))+1:02}"
        shutil.copytree(OUT/"figures",attempt)
        for stem in [F5,F8,F6]:
            for ext in ["pdf","svg","png"]:
                (OUT/"figures"/f"{stem}_{SUFFIX[stem]}.{ext}").unlink()
    for sub in ["source","figures","reference","qa"]:
        (OUT/sub).mkdir(exist_ok=True)
    if not rerender:
        protected={str(p.relative_to(ROOT)):sha(p) for base in [APPROVED,PREVIOUS]
                   for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
        dump(OUT/"source/protected_packages_sha256.json",protected)
        inputs=[]
        manifest=json.loads((APPROVED/"generator/build_manifest.json").read_text(encoding="utf-8"))
        for stem in STEMS:
            for r in manifest["figures"][stem]["inputs"]:
                assert sha(ROOT/r["path"])==r["sha256"]
                inputs.append(r)
            shutil.copy2(APPROVED/"source"/f"{stem}.csv",OUT/"source"/f"{stem}.csv")
            ref=PREVIOUS/"figures"/f"{stem}_{'B' if stem==F2 else 'A'}" if stem in [F2,F5] else APPROVED/"figures"/stem
            for ext in ["pdf","svg","png"]:
                shutil.copy2(ref.with_suffix('.'+ext),OUT/"reference"/f"{stem}.{ext}")
        for stem in [F8,F6]:
            p=ROOT/"results/additional_report_figures/report_support_20260928/figures/paper"/f"{stem}.caption.json"
            meta=json.loads(p.read_text(encoding="utf-8"))
            shutil.copy2(p,OUT/"source"/p.name)
            for r in meta["sources"]:
                # Preserve recorded source hashes and verify live retained evidence.
                assert sha(ROOT/r["path"])==r["sha256"],r["path"]
                inputs.append(r)
        for name,p in [("snr_support.csv",ROOT/"results/additional_report_figures/report_support_20260928/tables/snr_support.csv"),
                       ("primary_claim.json",PREVIOUS/"source/primary_claim.json")]:
            shutil.copy2(p,OUT/"source"/name)
            inputs.append({"path":str(p.relative_to(ROOT)),"sha256":sha(p)})
        dump(OUT/"source/inputs.json",inputs)
        for ext in ["pdf","svg","png"]:
            shutil.copy2(PREVIOUS/"figures"/f"{F2}_B.{ext}",OUT/"figures"/f"{F2}_{SUFFIX[F2]}.{ext}")
        ref=OUT/"regenerated_reference"
        if ref.exists() and list(ref.rglob("*.pdf")):
            backup=OUT/"qa"/f"partial_reference_{len(list((OUT/'qa').glob('partial_reference_*')))+1:02}"
            assert ref.resolve().is_relative_to(OUT.resolve()) and backup.resolve().is_relative_to(OUT.resolve())
            ref.rename(backup)
        (ref/"generator").mkdir(parents=True,exist_ok=True)
        subprocess.run([sys.executable,str(APPROVED/"generator/build_figures.py"),str(ROOT),
                        str(OUT/"regenerated_reference"),"fig08","fig06"],check=True,cwd=ROOT)
    pilot.style()
    f5_final(pd.read_csv(OUT/"source"/f"{F5}.csv"),json.loads((OUT/"source/primary_claim.json").read_text(encoding="utf-8")))
    f8_refined(pd.read_csv(OUT/"source"/f"{F8}.csv"),pd.read_csv(OUT/"source/snr_support.csv"))
    f6_refined(pd.read_csv(OUT/"source"/f"{F6}.csv"))
    pd.DataFrame(ROWS).to_csv(OUT/"source/retained_row_ledger.csv",index=False)
    pd.DataFrame(POINTS).to_csv(OUT/"source/point_interval_ledger.csv",index=False)
    pd.DataFrame(pilot.LEDGER).to_csv(OUT/"source/F5_retained_row_ledger.csv",index=False)
    dump(OUT/"qa/render_checks.json",pilot.QA)
    dump(OUT/"manifest.json",{"generator":str(Path(__file__).relative_to(ROOT)),"sha256":sha(Path(__file__)),
                               "scope":"F2 B/F5 A approved; F8/F6 proposed, no manuscript replacement",
                               "statistics":"All retained values and intervals reused; no inference/resampling",
                               "figures":pilot.QA["figures"]})
    print(json.dumps(pilot.QA,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rerender",action="store_true")
    build(parser.parse_args().rerender)
