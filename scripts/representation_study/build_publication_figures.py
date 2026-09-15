"""Paper-format diagnostics from saved E2/E3/E4 rows; no estimator reruns.

Each plotted table is written and re-read before rendering. PDF/SVG/350-dpi
PNG exports use the repository paper profile. Captions and provenance live in
JSON/CSV, preserving the execution brief's no-new-Markdown-report convention.
"""
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import LineCollection
from visual_reports.p4p_figure_style import P4P, P4P_SEQUENTIAL, apply_p4p_style, export_figure, finish_axis

from representation_study.audit_execution import digest
from representation_study.config import CONFIG, ROOT
from representation_study.manifest import write_json

ARMS = ('E2', 'E3', 'E4')
LABELS = {'E2': 'Exact → Exact', 'E3': 'Parent → Exact', 'E4': 'Parent → Map'}
COLORS = {'E2': P4P['mahina'], 'E3': P4P['blue'], 'E4': P4P['coral']}
STYLES = {'E2': '--', 'E3': '-', 'E4': ':'}
METHODS = {'linear_nearest_signature': 'Linear', 'nonlinear_one_sparse': 'Nonlinear'}
BASE = 'Synthetic, single-leak study; 12 fixed sensors, nine candidate locations, three selected demand states. '


class PaperFigures:
    def __init__(self, output):
        self.output = output
        self.records = []
        self.inputs = [ROOT / 'results/representation/E2_matched_20260912/case_results.csv'] + [
            ROOT / f'results/representation/execution_20260912/comparison/{arm}/case_results.csv' for arm in ('E3', 'E4')]
        self.rows = pd.concat([pd.read_csv(p) for p in self.inputs], ignore_index=True)
        self.focus = self.rows[(self.rows.sigma_mm == CONFIG.retained_noise_mm) & (self.rows.magnitude_label == 'retained')]
        self.output.mkdir(parents=True, exist_ok=True)
        (self.output / 'tables').mkdir(exist_ok=True)
        self.common_sources = [ROOT / 'docs/STAGE1_PREDECLARATION.md', ROOT / 'scripts/representation_study/config.py',
                               ROOT / 'scripts/representation_study/summarize_execution.py',
                               ROOT / 'scripts/visual_reports/p4p_figure_style.py']
        apply_p4p_style('paper')

    def table(self, name, rows):
        path = self.output / 'tables' / f'{name}.csv'
        rows.to_csv(path, index=False)
        return pd.read_csv(path), path

    def save(self, fig, name, caption, table, *, extra_sources=(), placement='supplementary'):
        files = export_figure(fig, self.output / name, 'paper')
        plt.close(fig)
        record = {'name': name, 'surface': 'paper', 'status': 'candidate, not journal-final', 'suggested_placement': placement,
                  'caption': BASE + caption, 'generator': str(Path(__file__).relative_to(ROOT)),
                  'generator_sha256': digest(__file__), 'plotted_table': str(table.relative_to(ROOT)),
                  'source_sha256': {str(p.relative_to(ROOT)): digest(p)
                                    for p in [*self.inputs, *self.common_sources, table, *extra_sources]},
                  'outputs': {p.name: digest(p) for p in files}, 'no_solver_runs': True,
                  'claim_boundary': 'New diagnostic summaries are post-hoc; candidate headline claim, not pre-registered.'}
        write_json(self.output / f'{name}.json', record)
        self.records.append(record)

    def confusion(self):
        nodes = list(CONFIG.candidate_ids)
        for method, label in METHODS.items():
            selected = self.focus[self.focus.estimator == method]
            count = selected.groupby(['experiment', 'true_parent_node_id', 'predicted_parent_node_id']).size()
            index = pd.MultiIndex.from_product([ARMS, nodes, nodes], names=count.index.names)
            data = count.reindex(index, fill_value=0).rename('count').reset_index()
            data['denominator'] = data.groupby(['experiment', 'true_parent_node_id'])['count'].transform('sum')
            data['percent'] = 100 * data['count'] / data.denominator
            data, path = self.table(f'confusion_{label.lower()}', data)
            fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.9), layout='constrained', sharey=True)
            for axis, arm in zip(axes, ARMS):
                matrix = data[data.experiment == arm].pivot(index='true_parent_node_id', columns='predicted_parent_node_id',
                                                         values='percent').loc[nodes, nodes].to_numpy()
                mark = axis.imshow(matrix, vmin=0, vmax=100, cmap=P4P_SEQUENTIAL)
                for i, j in np.argwhere(matrix >= 20):
                    axis.text(j, i, f'{matrix[i,j]:.0f}', ha='center', va='center', fontsize=7,
                              color='white' if matrix[i, j] > 60 else P4P['navy'])
                axis.set_xticks(range(9), [n[2:] for n in nodes], rotation=60, ha='right')
                axis.set_yticks(range(9), [n[2:] for n in nodes])
                axis.set_title(LABELS[arm])
            axes[0].set_ylabel('True node')
            fig.supxlabel('Predicted Parent node (PN prefix omitted)', fontsize=8.7)
            fig.colorbar(mark, ax=axes, label='Predictions within true location (%)', shrink=.85)
            self.save(fig, f'pfig01_confusion_{label.lower()}',
                      f'{label}; 0.1 mm noise and 5/10/20% leak fractions. Each true-location row has 27 trials. '
                      'Rows sum to 100%; labels shown for cells at least 20%. Identical E2/E3 panels demonstrate the comparison. '
                      'Counts remain conditional on the fixed candidate set.', path, placement='main or supplementary')

    def distributions(self):
        for name, column, xlabel in [('distance_ecdf', 'graph_distance_m', 'Parent pipe-path distance (m)'),
                                      ('magnitude_error_ecdf', 'signed_relative_error_percent', 'Signed magnitude error (%)')]:
            data = self.focus.copy()
            data['signed_relative_error_percent'] = 100 * (data.estimated_magnitude_m3s / data.true_magnitude_m3s - 1)
            records = []
            for (arm, method), group in data.groupby(['experiment', 'estimator']):
                for i, value in enumerate(np.sort(group[column]), 1):
                    records.append({'experiment': arm, 'estimator': method, 'value': value, 'ecdf_percent': 100*i/len(group)})
            data, path = self.table(name, pd.DataFrame(records))
            fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), layout='constrained', sharey=True, sharex=True)
            for axis, (method, label) in zip(axes, METHODS.items()):
                for arm in ARMS:
                    group = data[(data.experiment == arm) & (data.estimator == method)]
                    axis.step(group.value, group.ecdf_percent, where='post', color=COLORS[arm],
                              linestyle=STYLES[arm], label=LABELS[arm])
                axis.set_title(label)
                axis.set_xlabel(xlabel)
                axis.set_ylim(0, 101)
                if name == 'magnitude_error_ecdf':
                    axis.set_xscale('symlog', linthresh=100)
                    axis.axvline(0, color=P4P['grey_navy'], linewidth=.6)
                else:
                    axis.set_xlim(left=0)
                finish_axis(axis, surface='paper', grid_axis='y')
            axes[0].set_ylabel('Cumulative trials (%)')
            axes[-1].legend(loc='lower right')
            note = ('Signed error is 100(estimate/true − 1); negative means underestimation. '
                    'Symmetric-log x scale is linear between −100% and +100%; zeros and all tails are retained. '
                    if name == 'magnitude_error_ecdf' else 'Distances use one common physical Parent graph; exact hits remain at zero. ')
            self.save(fig, f'pfig02_{name}', '0.1 mm noise, retained leak fractions, 243 trials per arm/estimator. ' + note +
                      'Curves are empirical distributions, not confidence intervals. E2/E3 nearly or exactly overlap.', path,
                      placement='main')

    def regimes(self):
        for method, label in METHODS.items():
            selected = self.rows[self.rows.estimator == method]
            data = selected.groupby(['experiment', 'magnitude_fraction', 'sigma_mm']).exact_location_correct.agg(['mean', 'size'])
            data = data.reset_index().rename(columns={'mean': 'accuracy', 'size': 'n'})
            data['percent'] = 100 * data.accuracy
            data, path = self.table(f'regimes_{label.lower()}', data)
            fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7), layout='constrained', sharey=True)
            for axis, arm in zip(axes, ARMS):
                matrix = data[data.experiment == arm].pivot(index='magnitude_fraction', columns='sigma_mm', values='percent')
                mark = axis.imshow(matrix, vmin=0, vmax=100, cmap=P4P_SEQUENTIAL, aspect='auto')
                for i, j in np.ndindex(matrix.shape):
                    value = matrix.iloc[i, j]
                    axis.text(j, i, f'{value:.0f}', ha='center', va='center', fontsize=7,
                              color='white' if value > 60 else P4P['navy'])
                axis.set_xticks(range(len(matrix.columns)), [f'{n:g}' for n in matrix.columns], rotation=45)
                axis.set_yticks(range(len(matrix)), ['1%*', '5%', '10%', '20%'])
                axis.set_xlabel('Noise SD (mm)')
                axis.set_title(LABELS[arm])
            axes[0].set_ylabel('Leak / consumer demand')
            fig.colorbar(mark, ax=axes, label='Exact accuracy (%)', shrink=.85)
            self.save(fig, f'pfig03_regimes_{label.lower()}',
                      f'{label}; every designed noise and magnitude cell. *1% is exploratory, shown separately as its own row. '
                      'Each clean cell has 27 cases; each noisy cell has 81 trials. Cell percentages are descriptive; '
                      'colour limits are common across panels.', path)

    def states(self):
        data = self.focus.groupby(['experiment', 'estimator', 'state_id']).exact_location_correct.agg(['mean', 'size'])
        data, path = self.table('state_accuracy', data.reset_index().rename(columns={'mean': 'accuracy', 'size': 'n'}))
        fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7), sharey=True, layout='constrained')
        for axis, state in zip(axes, CONFIG.states):
            for offset, (method, label) in zip((-.08, .08), METHODS.items()):
                group = data[(data.state_id == state) & (data.estimator == method)].set_index('experiment').loc[list(ARMS)]
                axis.plot(np.arange(3) + offset, 100*group.accuracy, marker='o' if offset < 0 else 's', linestyle='none',
                          color=P4P['navy'] if offset < 0 else P4P['coral'], fillstyle='none' if offset < 0 else 'full', label=label)
            axis.set_xticks(range(3), ['Exact\nbaseline', 'Parent\n→ Exact', 'Parent\n→ Map'])
            axis.set_title(f'State {state}')
            axis.set_ylim(0, 105)
            finish_axis(axis, surface='paper', grid_axis='y')
        axes[0].set_ylabel('Exact accuracy (%)')
        axes[-1].legend(loc='lower right')
        self.save(fig, 'pfig04_state_accuracy', '0.1 mm noise and retained leak fractions; 81 trials per point. '
                  'Points display all three selected states separately. They are not independent-network replicates; '
                  'no state-level confidence interval is inferred from three states.', path, placement='main')

    def network(self):
        study = ROOT / 'data/network_design/titahi_bay_gloaming_hill/parent'
        node_path, edge_path = study / 'parent_nodes.csv', study / 'parent_pipes.csv'
        nodes, edges = pd.read_csv(node_path).set_index('parent_node_id'), pd.read_csv(edge_path)
        selected = self.focus[self.focus.estimator == 'nonlinear_one_sparse']
        data = selected.groupby(['experiment', 'true_parent_node_id']).exact_location_correct.agg(['mean', 'size']).reset_index()
        data = data.merge(nodes[['x_m', 'y_m']], left_on='true_parent_node_id', right_index=True)
        data['scale_bar_m'] = round((nodes.x_m.max() - nodes.x_m.min()) / 500) * 100
        data, path = self.table('spatial_accuracy', data.rename(columns={'mean': 'accuracy', 'size': 'n'}))
        segments = [[nodes.loc[e.from_parent_node_id, ['x_m', 'y_m']].to_numpy(float),
                     nodes.loc[e.to_parent_node_id, ['x_m', 'y_m']].to_numpy(float)] for e in edges.itertuples()]
        fig, axes = plt.subplots(1, 3, figsize=(7.2, 3.2), layout='constrained', sharex=True, sharey=True)
        for axis, arm in zip(axes, ARMS):
            axis.add_collection(LineCollection(segments, colors=P4P['pipe_grey'], linewidths=.5, zorder=0))
            group = data[data.experiment == arm]
            axis.scatter(nodes.loc[list(CONFIG.sensor_ids)].x_m, nodes.loc[list(CONFIG.sensor_ids)].y_m,
                         marker='s', facecolors='none', edgecolors=P4P['grey_navy'], s=36, linewidths=.7, label='Sensor', zorder=2)
            mark = axis.scatter(group.x_m, group.y_m, c=100*group.accuracy, cmap=P4P_SEQUENTIAL,
                                vmin=0, vmax=100, s=32, edgecolors=P4P['navy'], linewidths=.6, label='Candidate', zorder=3)
            scale = group.scale_bar_m.iloc[0]
            axis.plot([1700, 1700 + scale], [-180, -180], color=P4P['navy'], linewidth=1.5)
            axis.text(1700 + scale/2, -150, f'{scale:g} m', ha='center', va='bottom', fontsize=7)
            axis.autoscale_view()
            axis.set_aspect('equal')
            axis.set_title(LABELS[arm])
            axis.set_xlabel('Local x (m)')
            finish_axis(axis, surface='paper')
        axes[0].set_ylabel('Local y (m)')
        fig.colorbar(mark, ax=axes, label='Exact accuracy (%)', shrink=.8)
        self.save(fig, 'pfig05_spatial_accuracy', 'Nonlinear estimator, 0.1 mm noise, retained leak fractions; '
                  '27 trials per candidate. Circles are candidates and open squares are sensors; symbols can coincide. '
                  'Edges show Parent topology between retained projected node coordinates, not surveyed pipe geometry. '
                  'Public GIS context is representative-only, not a field-validated hydraulic model.', path,
                  extra_sources=(node_path, edge_path), placement='main')

    def snr(self):
        selected = self.rows[self.rows.sigma_mm > 0].copy()
        # Quantile bins are a post-hoc display choice, not an acceptance threshold.
        selected['bin'] = pd.qcut(selected.snr, 8, duplicates='drop')
        records = []
        from representation_study.summarize_execution import wilson
        for (method, arm, band), group in selected.groupby(['estimator', 'experiment', 'bin'], observed=True):
            low, high = wilson(int(group.exact_location_correct.sum()), len(group))
            records.append({'estimator': method, 'experiment': arm, 'snr_low': band.left, 'snr_high': band.right,
                            'median_snr': group.snr.median(), 'n': len(group), 'accuracy': group.exact_location_correct.mean(),
                            'low': low, 'high': high})
        data, path = self.table('snr_accuracy', pd.DataFrame(records))
        fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.9), layout='constrained', sharey=True, sharex=True)
        for axis, (method, label) in zip(axes, METHODS.items()):
            for arm in ARMS:
                group = data[(data.estimator == method) & (data.experiment == arm)].sort_values('median_snr')
                axis.errorbar(group.median_snr, 100*group.accuracy,
                              yerr=[100*(group.accuracy-group.low), 100*(group.high-group.accuracy)],
                              color=COLORS[arm], linestyle=STYLES[arm], marker='o', markersize=3, capsize=2, label=LABELS[arm])
            axis.set_xscale('log')
            axis.set_xlabel('Median clean-signal SNR in bin')
            axis.set_title(label)
            axis.set_ylim(0, 105)
            finish_axis(axis, surface='paper', grid_axis='y')
        axes[0].set_ylabel('Exact accuracy (%)')
        axes[-1].legend(loc='lower right')
        self.save(fig, 'pfig06_snr_accuracy', 'All noisy rows, including exploratory 1% leaks. Eight pooled quantile bins '
                  'are post-hoc visualization choices; bin counts and edges are in the source table. Whiskers are marginal '
                  'Wilson 95% intervals, not state-clustered transfer uncertainty. SNR and leak fraction remain confounded.', path)

    def run(self):
        self.confusion()
        self.distributions()
        self.regimes()
        self.states()
        self.network()
        self.snr()
        write_json(self.output / 'figure_catalog.json', {'figures': self.records,
                   'inspiration': ['results/final/nonlinear_vs_linear_packed_network/figures/fig03_magnitude_recovery.png',
                                   'results/workstreams/point_vs_set_estimation_synthesis_figures_v1/figures/paper/fig06_spatial_behaviour.png',
                                   'results/current/titahi_bay_gloaming_hill_n45_sensors12/research_analysis/error_maps/'],
                   'publication_limit': 'Candidate assets; journal dimensions, manuscript claims, '
                                        'and open scientific questions require review.'})
        pd.DataFrame([{'figure': r['name'], 'caption': r['caption'], 'placement': r['suggested_placement']}
                      for r in self.records]).to_csv(self.output / 'captions.csv', index=False)
        print(f'Exported {len(self.records)} paper figures as PDF, SVG and 350-dpi PNG.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    PaperFigures(parser.parse_args().output.resolve()).run()
