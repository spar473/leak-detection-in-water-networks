"""Standalone discussion figures and explicit crosswalks from on-disk evidence.

Staircase: actual retained operation prefixes, with Map as an off-path
approximation counterfactual. This is the execution brief's structural figure,
not a claim to have run the broader predeclaration's E5 hydraulic/rung sweep.
Metrics: saved E2/E3/E4 summaries, separately for retained and exploratory
magnitudes. No solver calls or hand-entered quantitative observations.
"""
import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from visual_reports.p4p_figure_style import P4P, apply_p4p_style, export_figure, finish_axis

from representation_study.config import CONFIG, ROOT
from representation_study.manifest import write_json
from representation_study.noise import sha256_of

STUDY = ROOT / "data/network_design/titahi_bay_gloaming_hill"
ARM_LABELS = {"E2": "Exact truth → Exact", "E3": "Parent truth → Exact", "E4": "Parent truth → Map"}
COLORS = {"E2": P4P["mahina"], "E3": P4P["blue"], "E4": P4P["coral"]}
MARKERS = {"E2": "o", "E3": "s", "E4": "^"}
STYLES = {"E2": "--", "E3": "-", "E4": ":"}


def manifest(stem, outputs, sources, description):
    write_json(stem.with_suffix('.json'), {
        "surface": "discussion", "status": "candidate", "description": description,
        "generator": str(Path(__file__).relative_to(ROOT)), "generator_sha256": sha256_of(Path(__file__)),
        "predeclaration_sha256": CONFIG.predeclaration_sha256,
        "source_sha256": {str(p.relative_to(ROOT)): sha256_of(p) for p in sources},
        "output_sha256": {p.name: sha256_of(p) for p in outputs},
        "manual_values_used": False, "no_locked_test_reruns": True, "no_retained_evidence_modifications": True,
    })


def staircase(output):
    output.mkdir(parents=True, exist_ok=True)
    stats_path = STUDY / 'exact_reduced/reduction_statistics.json'
    operations_path = STUDY / 'exact_reduced/exact_reduction_operations.json'
    hydraulic_path = STUDY / 'hydraulic_comparison/hydraulic_comparison_summary.json'
    map_path = STUDY / 'map_reduced/hydraulic_validation.json'
    stats, operations, hydraulic, map_info = [json.loads(p.read_text()) for p in (stats_path, operations_path, hydraulic_path, map_path)]
    n, e = stats['parent_nodes'], stats['parent_pipes']
    prefixes = [{"prefix": 0, "nodes": n, "edges": e, "operation": "parent"}]
    for op in operations:
        n -= int(op['operation'] in ('prune_dead_end', 'contract_series'))
        e -= 1
        prefixes.append({"prefix": op['sequence'], "nodes": n, "edges": e, "operation": op['operation']})
    table_path = output / 'staircase_prefixes.csv'
    pd.DataFrame(prefixes).to_csv(table_path, index=False)
    arms = [{"arm": "parent", "nodes": stats['parent_nodes'], "edges": stats['parent_pipes'], "max_head_error_m": 0.0},
            {"arm": "exact_reduced", "nodes": stats['exact_reduced_nodes'], "edges": stats['exact_reduced_hydraulic_edges'],
             "max_head_error_m": hydraulic['parent_vs_exact_reduced']['worst_state_max_abs_head_diff_m']},
            {"arm": "map_reduced", "nodes": map_info['num_nodes'], "edges": map_info['num_edges'],
             "max_head_error_m": hydraulic['parent_vs_map_reduced']['worst_state_max_abs_head_error_m']}]
    arm_path = output / 'staircase_arm_values.csv'
    pd.DataFrame(arms).to_csv(arm_path, index=False)
    # Rendering begins only after derived values have been persisted.
    curve, arm_values = pd.read_csv(table_path), pd.read_csv(arm_path)
    apply_p4p_style('discussion')
    fig = plt.figure(figsize=(11.5, 7.2))
    gs = fig.add_gridspec(2, 2, height_ratios=[0.6, 2], width_ratios=[2.7, 1], hspace=0.45, wspace=0.4)
    flow = fig.add_subplot(gs[0, :])
    flow.set_axis_off()
    steps = ['Parent', 'Dead-end pruning', 'Series merge', 'Parallel merge', 'Exact reduced']
    for i, title in enumerate(steps):
        flow.text(i / 4, 0.65, title, ha='center', va='center', fontsize=10, color=P4P['navy'], transform=flow.transAxes)
        if i < 4:
            flow.annotate('', xy=((i+1)/4-0.10, 0.65), xytext=(i/4+0.10, 0.65), xycoords='axes fraction',
                          arrowprops={'arrowstyle': '->', 'color': P4P['grey_navy']})
    op_counts = stats['operations_by_type']
    flow.text(0.5, 0.12,
              f"Repeated to a fixed point: {op_counts['prune_dead_end']} prunes, {op_counts['contract_series']} series merges, "
              f"{op_counts['merge_parallel']} parallel merges. Actual interleaving shown below.",
              ha='center', fontsize=9, transform=flow.transAxes)
    axis = fig.add_subplot(gs[1, 0])
    axis.step(curve.prefix, curve.nodes, where='post', color=P4P['blue'], label='Nodes')
    axis.step(curve.prefix, curve.edges, where='post', color=P4P['grey_navy'], linestyle='--', label='Edges')
    pure_end = int(curve[curve.operation != 'prune_dead_end'].iloc[1].prefix) - 1
    checkpoints = [curve.iloc[0], curve[curve.prefix == pure_end].iloc[0], curve.iloc[-1]]
    for row in checkpoints:
        axis.plot(row.prefix, row.nodes, 'o', color=P4P['blue'])
        axis.annotate(f"{int(row.nodes)} nodes", (row.prefix, row.nodes), xytext=(0, 13),
                      textcoords='offset points', ha='center', fontsize=9)
    axis.set(xlabel='Exact operation prefix', ylabel='Graph size', ylim=(0, stats['parent_pipes']*1.13))
    axis.legend(loc='upper right')
    finish_axis(axis, surface='discussion', grid_axis='y')
    counter = fig.add_subplot(gs[1, 1])
    counter.set_axis_off()
    map_row = arm_values[arm_values.arm == 'map_reduced'].iloc[0]
    exact_row = arm_values[arm_values.arm == 'exact_reduced'].iloc[0]
    counter.text(0, 0.9, 'Approximation cost\ncounterfactual', fontsize=12, fontweight='bold')
    counter.scatter([0.08], [0.68], marker='^', s=100, color=P4P['coral'], edgecolors=P4P['navy'])
    counter.text(0.22, 0.68, f"Map\n{int(map_row.nodes)} nodes / {int(map_row.edges)} edges", va='center')
    counter.text(0, 0.42, f"Retained maximum head error\nMap: {map_row.max_head_error_m:.4f} m\n"
                 f"Exact: {exact_row.max_head_error_m:.3g} m", fontsize=10, linespacing=1.6)
    counter.text(0, 0.13, 'Map is outside the exact\nreduction sequence.', fontsize=10)
    counter.set(xlim=(-0.05, 1.1), ylim=(0, 1))
    fig.suptitle('Network representation: exact reduction and the Map counterfactual', fontsize=14, y=0.99)
    fig.text(0.07, 0.01, 'SYNTHETIC • Structural counts from retained operation logs; head errors from retained hydraulic comparison.\n'
             'No new intermediate-rung hydraulic or localisation experiment is represented.', fontsize=8.5)
    stem = output / 'dfig01_reduction_staircase'
    outputs = export_figure(fig, stem, 'discussion', overwrite=True)
    plt.close(fig)
    manifest(stem, outputs, [stats_path, operations_path, hydraulic_path, map_path, table_path, arm_path],
             'Actual 611-prefix graph-size staircase; Map is an off-path approximation-cost counterfactual. '
             'Retained head-error numbers are historical evidence, not new E5 sweep results.')


def mappings(output):
    output.mkdir(parents=True, exist_ok=True)
    parent_path = STUDY / 'parent/parent_nodes.csv'
    exact_path = STUDY / 'exact_reduced/exact_reduced_node_parent_crosswalk.csv'
    map_path = STUDY / 'map_reduced/map_reduced_node_parent_crosswalk.csv'
    eligibility_path = STUDY / 'exact_reduced/exact_reduction_eligibility.csv'
    parent = pd.read_csv(parent_path)[['parent_node_id', 'node_index']].rename(columns={'node_index': 'parent_node_index'})
    exact = pd.read_csv(exact_path)[['parent_node_id', 'exact_reduced_node_index']]
    map_nodes = pd.read_csv(map_path)[['parent_node_id', 'map_reduced_node_index']]
    status = pd.read_csv(eligibility_path)[['parent_node_id', 'final_status']]
    wide = (parent.merge(exact, on='parent_node_id', how='left')
            .merge(map_nodes, on='parent_node_id', how='left').merge(status, on='parent_node_id'))
    for col in ('exact_reduced_node_index', 'map_reduced_node_index'):
        wide[col] = wide[col].astype('Int64')
    wide['sensor'] = wide.parent_node_id.isin(CONFIG.sensor_ids)
    wide['candidate'] = wide.parent_node_id.isin(CONFIG.candidate_ids)
    wide.to_csv(output / 'parent_to_reduced_nodes.csv', index=False)
    comparisons = []
    for experiment, truth, inverse in (('E2', 'exact_reduced', 'exact_reduced'), ('E3', 'parent', 'exact_reduced'),
                                        ('E4', 'parent', 'map_reduced')):
        for row in wide.to_dict('records'):
            comparisons.append({**row, 'experiment': experiment, 'truth_arm': truth, 'inversion_arm': inverse,
                                'truth_node_index': row[f'{truth}_node_index'], 'inversion_node_index': row[f'{inverse}_node_index']})
    pd.DataFrame(comparisons).to_csv(output / 'comparison_node_mapping.csv', index=False)
    manifest(output / 'mapping_manifest', [], [parent_path, exact_path, map_path, eligibility_path,
             output / 'parent_to_reduced_nodes.csv', output / 'comparison_node_mapping.csv'],
             'All Parent nodes retain explicit indices or blank absence in each arm. No nearest-node or surrogate mapping. '
             'All sensors and candidate locations survive unchanged in both reduced representations.')


def metric_figures(metrics, output):
    output.mkdir(parents=True, exist_ok=True)
    summary_path = metrics / 'metrics_by_noise.csv'
    data = pd.read_csv(summary_path)
    apply_p4p_style('discussion')
    for magnitude_label in ('retained', 'exploratory'):
        fig, axes = plt.subplots(3, 2, figsize=(11.5, 10), sharex=True)
        metrics_to_plot = [('exact_accuracy', 'Exact-location accuracy'), ('top3_accuracy', 'Top-3 accuracy'),
                           ('mean_distance_m', 'Mean Parent distance (m)'),
                           ('median_relative_magnitude_error', 'Median relative magnitude error'),
                           ('cluster_posthoc_accuracy', 'Cluster accuracy (post-hoc)'), ('median_runtime_seconds', 'Median runtime (s)')]
        for axis, (metric, ylabel) in zip(axes.flat, metrics_to_plot):
            for experiment in ('E2', 'E3', 'E4'):
                for method, filled in (('linear_nearest_signature', False), ('nonlinear_one_sparse', True)):
                    group = data[(data.experiment == experiment) & (data.estimator == method)
                                 & (data.magnitude_label == magnitude_label)].sort_values('sigma_mm')
                    if group.empty:
                        continue
                    axis.plot(group.sigma_mm, group[metric], color=COLORS[experiment], linestyle=STYLES[experiment],
                              marker=MARKERS[experiment], markerfacecolor=COLORS[experiment] if filled else 'white',
                              label=f"{ARM_LABELS[experiment]} · {'nonlinear' if filled else 'linear'}")
            axis.set_ylabel(ylabel)
            if 'accuracy' in metric:
                axis.set_ylim(-0.025, 1.025)
            elif metric == 'median_runtime_seconds':
                axis.set_yscale('log')
            else:
                axis.set_ylim(bottom=0)
            finish_axis(axis, surface='discussion', grid_axis='y')
        for axis in axes[-1]:
            axis.set_xlabel('Sensor noise SD (mm)')
        handles, labels = axes[0, 0].get_legend_handles_labels()
        fig.legend(handles, labels, loc='upper center', bbox_to_anchor=(0.5, 0.95), ncol=2, fontsize=9)
        fig.suptitle(f"Localisation metrics across representations — {magnitude_label} magnitudes", fontsize=14, y=0.99)
        fig.subplots_adjust(top=0.83, bottom=0.13, hspace=0.32, wspace=0.35)
        n_values = ', '.join(str(int(n)) for n in sorted(
            data[(data.magnitude_label == magnitude_label) & (data.sigma_mm > 0)].n.unique()))
        fig.text(0.07, 0.025, f"SYNTHETIC • Noisy points: n={n_values} per estimator/arm/noise level; three paired replicates.\n"
                 'Descriptive curves; uncertainty and paired case-bootstrap intervals are in the source tables.\n'
                 'Common Parent distances/families; E2/E3 accuracy curves overlap. '
                 'Filled: nonlinear; open: linear. Map: approximation counterfactual.\n'
                 'Runtime includes estimator/verification work; pilot and new-run timings have different host load.', fontsize=8.5)
        stem = output / f'dfig02_metrics_{magnitude_label}'
        outputs = export_figure(fig, stem, 'discussion')
        plt.close(fig)
        manifest(stem, outputs, [summary_path, metrics / 'metrics_manifest.json'],
                 'Six descriptive metric curves by arm and estimator; clusters are post-hoc and runtime is observational. '
                 'No causal claim from point differences; paired uncertainty tables accompany these curves.')
    contrast_path = metrics / 'paired_accuracy_contrasts.csv'
    contrasts = pd.read_csv(contrast_path)
    shown = contrasts[(contrasts.sigma_mm == CONFIG.retained_noise_mm)
                      & (contrasts.magnitude_label == 'retained')].copy()
    fig, axis = plt.subplots(figsize=(10, 4.5))
    labels = []
    for position, row in enumerate(shown.itertuples()):
        method = 'nonlinear' if 'nonlinear' in row.left else 'linear'
        title = {'linearisation': 'Nonlinear − linear, Exact baseline',
                 'exact_reduction': f'Parent→Exact − Exact baseline ({method})',
                 'approximation_cost': f'Parent→Map − Parent→Exact ({method})'}[row.contrast]
        labels.append(title)
        color = P4P['coral'] if row.contrast == 'approximation_cost' else P4P['blue']
        axis.errorbar(row.difference, position,
                      xerr=[[row.difference-row.low], [row.high-row.difference]],
                      fmt='o', color=color, capsize=4, markersize=6)
    axis.axvline(0, color=P4P['grey_navy'], linestyle='--', linewidth=1)
    axis.set_yticks(range(len(labels)), labels)
    axis.invert_yaxis()
    axis.set_xlabel('Paired exact-accuracy difference (proportion)')
    axis.set_title(f'Paired accuracy contrasts at {CONFIG.retained_noise_mm:g} mm noise')
    finish_axis(axis, surface='discussion', grid_axis='x')
    fig.subplots_adjust(left=0.40, bottom=0.24)
    fig.text(0.05, 0.025, 'SYNTHETIC • Points and 95% intervals: paired bootstrap over location × magnitude × state cases.\n'
             'Three noise replicates remain paired within each case. No directional claim from point estimates alone.', fontsize=8.5)
    stem = output / 'dfig03_paired_accuracy_contrasts'
    outputs = export_figure(fig, stem, 'discussion')
    plt.close(fig)
    manifest(stem, outputs, [contrast_path, metrics / 'metrics_manifest.json'],
             'Point estimates and 95% paired case-bootstrap intervals at retained noise and magnitudes; '
             'zero line separates direction, not practical significance.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=('structure', 'metrics'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--metrics', type=Path)
    args = parser.parse_args()
    if args.stage == 'structure':
        staircase(args.output.resolve())
        mappings(args.output.resolve())
    else:
        metric_figures(args.metrics.resolve(), args.output.resolve())


if __name__ == '__main__':
    main()
