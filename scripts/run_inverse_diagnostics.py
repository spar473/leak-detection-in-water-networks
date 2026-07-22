"""Run inverse diagnostics analyses on current scenario datasets."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from research_pipeline.effective_network_deep_analysis import main as run_effective_network
from research_pipeline.ols_instability_analysis import DEFAULT_DATASETS, main as run_ols_instability
from research_pipeline.topology_localisation_analysis import main as run_topology_error


ROOT = Path(__file__).resolve().parents[1]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, default=ROOT / "data" / "current")
    parser.add_argument("--results-root", type=Path, default=ROOT / "results" / "current")
    parser.add_argument("--datasets", default=",".join(DEFAULT_DATASETS))
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--stages", default="ols,topology,effective", help="Comma-separated stages: ols, topology, effective")
    parser.add_argument("--models", default="ols_pinv_raw,ols_pinv_clipped,tsvd,ridge,lasso")
    parser.add_argument("--topology-models", default="ols_pinv_raw,ols_pinv_clipped,ridge,lasso")
    parser.add_argument("--cluster-counts", default="4,6,8,10,12,sqrt")
    parser.add_argument("--groupings", default="topology,geographic,sensor_voronoi,sensitivity,hybrid")
    parser.add_argument("--regional-solvers", default="ridge,nnls")
    parser.add_argument("--max-samples", type=int, default=None)
    parser.add_argument("--make-plots", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args(argv)


def _write_summary(results_root: Path, dataset_names: list[str]) -> Path:
    lines = [
        "# Inverse Diagnostics Summary",
        "",
        "This summary is generated from the OLS-instability, topology/localisation, and regional inverse diagnostics.",
        "",
        "## Key Findings Per Dataset",
        "",
    ]
    for dataset in dataset_names:
        base_dir = results_root / dataset / "inverse_diagnostics"
        ols_dir = base_dir / "ols_instability"
        topology_dir = base_dir / "topology_analysis"
        effective_dir = base_dir / "effective_network"
        summary_csv = ols_dir / "ols_instability_summary.csv"
        failure_csv = ols_dir / "ols_failure_cases.csv"
        lines.extend([f"### {dataset}", ""])
        if summary_csv.exists():
            df = pd.read_csv(summary_csv)
            raw = df[df["method"] == "ols_pinv_raw"]
            best_top3 = df.sort_values(["top3_any_hit_rate", "median_graph_localisation_error"], ascending=[False, True]).head(1)
            if not raw.empty:
                row = raw.iloc[0]
                lines.append(
                    f"- OLS: rank `{int(df['rank'].iloc[0])}` over `{int(df['num_unknowns'].iloc[0])}` unknowns; "
                    f"nullity `{int(df['nullity'].iloc[0])}`; raw median residual `{row['median_sensor_residual_norm']:.3g}`; "
                    f"raw median graph error `{row['median_graph_localisation_error']:.3g}`."
                )
            if not best_top3.empty:
                row = best_top3.iloc[0]
                lines.append(f"- Best OLS-stage top-3 method: `{row['method']}` with hit rate `{row['top3_any_hit_rate']:.2f}`.")
            if failure_csv.exists():
                lines.append(f"- OLS failure-case rows saved: `{len(pd.read_csv(failure_csv))}`.")
        else:
            lines.append("- OLS instability outputs were not found.")

        corr_csv = topology_dir / "topology_metric_correlations.csv"
        node_csv = topology_dir / "node_topology_error_analysis.csv"
        if corr_csv.exists() and node_csv.exists():
            corr = pd.read_csv(corr_csv)
            node_df = pd.read_csv(node_csv)
            if not corr.empty:
                strongest = corr.reindex(corr["spearman"].abs().sort_values(ascending=False).index).iloc[0]
                lines.append(
                    f"- Topology: strongest Spearman relation is `{strongest['metric']}` vs `{strongest['outcome']}` = `{strongest['spearman']:.2f}`."
                )
            active = node_df[node_df["true_leak_frequency"].fillna(0) > 0]
            if not active.empty:
                worst = active.sort_values("mean_graph_localisation_error", ascending=False).head(3)["node_id"].astype(int).tolist()
                lines.append(f"- Highest-error true leak nodes: `{', '.join(map(str, worst))}`.")
        else:
            lines.append("- Topology/localisation outputs were not found.")

        effective_csv = effective_dir / "effective_network_summary.csv"
        if effective_csv.exists():
            eff = pd.read_csv(effective_csv)
            if not eff.empty:
                row = eff.iloc[0]
                lines.append(
                    f"- Regional inverse: best config `{row['grouping_method']}` k=`{int(row['cluster_count'])}` "
                    f"`{row['aggregation']}`/`{row['solver']}`; node top-3 hit `{row['node_top3_any_hit_rate']:.2f}`; "
                    f"mean search reduction `{row['mean_search_space_reduction']:.2f}`."
                )
        else:
            lines.append("- Effective-network outputs were not found.")
        lines.append("")

    lines.extend(
        [
            "## Plots To Inspect",
            "",
            "- `ols_instability/singular_values.png`",
            "- `ols_instability/cumulative_singular_energy.png`",
            "- `ols_instability/residual_vs_localisation_error.png`",
            "- `ols_instability/method_comparison_boxplots.png`",
            "- `ols_instability/low_residual_bad_localisation_examples.png`",
            "- `topology_analysis/improved_network_topology_metrics.png`",
            "- `topology_analysis/confusion_edges_on_network.png`",
            "- `effective_network/direct_vs_regional_refinement.png`",
            "- `effective_network/cluster_count_vs_accuracy.png`",
            "",
            "## Strongest Evidence That OLS Is Unstable",
            "",
            "Use the rank/nullity rows, singular-value decay, high column-correlation pairs, and failure cases where raw OLS has low residual but poor graph localisation.",
            "",
            "## Topology And Effective-Network Evidence",
            "",
            "Use the topology correlations, error-coloured network map, common confusion edges, regional top-k rates, and search-space reduction curves to decide whether the failures are spatially structured.",
            "",
            "## Recommended Discussion Questions",
            "",
            "- Which singular directions are physically meaningful versus sensor-noise fitting?",
            "- Should evaluation prioritise residual fit, top-k localisation, or graph-distance error?",
            "- Which near-identical sensitivity-column node pairs are acceptable as regional ambiguity?",
            "- Which topology metrics are explanatory rather than incidental?",
            "- Which regional grouping is most defensible physically?",
            "",
            "## Next Implementation Priorities",
            "",
            "1. Decide the primary evaluation metric for regional refinement.",
            "2. Select a small number of high-error nodes and confusion pairs for deeper case study.",
            "3. Test whether sensor placement changes reduce the strongest topology-error relationships.",
            "",
        ]
    )
    out = results_root / "inverse_diagnostics_summary.md"
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def main(argv: list[str] | None = None) -> Path:
    args = parse_args(argv)
    dataset_names = [item.strip() for item in args.datasets.split(",") if item.strip()]
    stages = {item.strip().lower() for item in args.stages.split(",") if item.strip()}
    for dataset in dataset_names:
        dataset_dir = args.data_root / dataset
        pack_dir = args.results_root / dataset / "inverse_diagnostics"
        common = [
            "--network",
            str(dataset_dir / "network.json"),
            "--scenario-dir",
            str(dataset_dir / "scenario_2leaks"),
            "--seed",
            str(args.seed),
        ]
        suffix = []
        if args.make_plots:
            suffix.append("--make-plots")
        if args.overwrite:
            suffix.append("--overwrite")
        if args.max_samples is not None:
            suffix.extend(["--max-samples", str(args.max_samples)])

        if "ols" in stages or "all" in stages:
            run_ols_instability([*common, "--output-dir", str(pack_dir / "ols_instability"), "--models", args.models, *suffix])
        if "topology" in stages or "all" in stages:
            run_topology_error([*common, "--output-dir", str(pack_dir / "topology_analysis"), "--models", args.topology_models, *suffix])
        if "effective" in stages or "all" in stages:
            run_effective_network(
                [
                    *common,
                    "--output-dir",
                    str(pack_dir / "effective_network"),
                    "--cluster-counts",
                    args.cluster_counts,
                    "--groupings",
                    args.groupings,
                    "--solvers",
                    args.regional_solvers,
                    *suffix,
                ]
            )
    return _write_summary(args.results_root, dataset_names)


if __name__ == "__main__":
    main()
