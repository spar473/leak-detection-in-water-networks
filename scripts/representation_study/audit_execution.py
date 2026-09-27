"""Read-only independent audit of saved representation results and document links.

No experiment, scientific gate, or retained file is changed. Checks are audit
observations, not new acceptance criteria. Historical link failures are not
silently repaired or treated as invalidation of historical scientific results.
"""
import argparse
import hashlib
import itertools
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import unquote

import networkx as nx
import numpy as np
import pandas as pd

from representation_study.config import ROOT
from representation_study.manifest import write_json


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def document_inventory(output):
    paths = subprocess.check_output(['git', 'ls-files', '-z', '*.md'], cwd=ROOT).decode().split('\0')
    inventory, links, inline_paths = [], [], []
    for name in filter(None, paths):
        path = ROOT / name
        if not path.exists():
            inventory.append({'path': name, 'role': 'missing_checkout', 'sha256': None, 'lines': 0})
            continue
        text = path.read_text(encoding='utf-8-sig')
        historical = ('archive/' in name or name.startswith(('results/', 'data/', 'mid-year-report/')))
        frozen = any(t in name.upper() for t in ('PROTOCOL', 'PREDECLARATION', 'PREREGISTRATION', 'FREEZE'))
        role = 'frozen_contract' if frozen else 'retained_or_historical' if historical else 'project_document'
        if Path(name).name in {'STAGE0_INVENTORY.md', 'REGRESSION_OVERVIEW.md', 'NETWORK_REDESIGN_COMPLETE_RESEARCH.md',
                               'Point-Estimation Model Validation.md', 'network_redesign_option_b_design_note.md'}:
            role = 'dated_snapshot_or_retained_report'
        inventory.append({'path': name, 'role': role, 'sha256': digest(path), 'lines': len(text.splitlines()),
                          'coverage': 'inventory and explicit Markdown-link scan; semantic review is separately scoped'})
        # Scan explicit Markdown links outside fenced code, not prose backticks
        # or illustrative commands. Preserve unresolved historical path strings.
        outside = re.sub(r'```.*?```', '', text, flags=re.S)
        for target in re.findall(r'\]\((<[^>]+>|[^\s)]+)(?:\s+"[^"]*")?\)', outside):
            target = unquote(target.strip('<>')).split('#')[0]
            if not target or re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', target):
                continue
            candidate = (path.parent / target).resolve()
            links.append({'document': name, 'target': target, 'exists': candidate.exists(), 'role': role})
        for target in re.findall(r'`([^`\n]+)`', outside):
            if (re.search(r'[\s*<>=|]', target) or '...' in target or
                    not re.match(r'^(?:results|data|docs|scripts|tests|archive|forward-model-refined|inverse-model)/', target)):
                continue
            target = target.split('#')[0]
            target = re.sub(r':(?::|\d).*$', '', target)
            found = (ROOT / target).exists() or (path.parent / target).exists()
            inline_paths.append({'document': name, 'target': target, 'exists': found, 'role': role,
                                 'interpretation': 'Literal path scan; historical or planned absence is not automatically a defect.'})
    pd.DataFrame(inventory).to_csv(output / 'document_inventory.csv', index=False)
    pd.DataFrame(links).to_csv(output / 'document_links.csv', index=False)
    pd.DataFrame(inline_paths).to_csv(output / 'document_inline_paths.csv', index=False)
    return {'documents': len(inventory), 'explicit_local_links': len(links),
            'missing_links': sum(not x['exists'] for x in links),
            'literal_paths': len(inline_paths), 'unresolved_literal_paths': sum(not x['exists'] for x in inline_paths),
            'scope': 'All tracked Markdown inventoried; current guides and representation evidence reviewed in depth. '
                     'Historical appendices/reports sampled, not independently revalidated claim by claim.'}


def audit(output):
    output.mkdir(parents=True, exist_ok=True)
    execution = ROOT / 'results/representation/execution_20260912'
    paths = {'E2': ROOT / 'results/representation/E2_matched_20260912/case_results.csv',
             'E3': execution / 'comparison/E3/case_results.csv', 'E4': execution / 'comparison/E4/case_results.csv'}
    frames = {k: pd.read_csv(p) for k, p in paths.items()}
    rows = pd.concat(frames.values(), ignore_index=True)
    keys = ['case_id', 'sigma_mm', 'replicate', 'estimator']
    methods = ['linear_nearest_signature', 'nonlinear_one_sparse']
    candidates = sorted(rows.true_parent_node_id.unique())
    expected = set(itertools.product(frames['E2'].case_id.unique(),
                                    [(0., -1)] + list(itertools.product([.05, .1, .2, .5, 1.], range(3))), methods))
    expected = {(c, s, r, m) for c, (s, r), m in expected}
    network_path = ROOT / 'data/network_design/titahi_bay_gloaming_hill/parent/parent_pipes.csv'
    graph = nx.from_pandas_edgelist(pd.read_csv(network_path), 'from_parent_node_id', 'to_parent_node_id', 'length_m')
    distances = {(a, b): nx.shortest_path_length(graph, a, b, weight='length_m')
                 for a, b in itertools.product(candidates, repeat=2)}
    recalculated_distance = np.array([distances[a, b] for a, b in zip(rows.true_parent_node_id, rows.predicted_parent_node_id)])
    error = (rows.estimated_magnitude_m3s - rows.true_magnitude_m3s).abs()
    manifests = {k: json.loads(p.with_name('manifest.json').read_text()) for k, p in paths.items()}
    audit_rows = {}
    for arm, frame in frames.items():
        actual = set(frame[keys].itertuples(index=False, name=None))
        audit_rows[arm] = {'rows': len(frame), 'duplicate_keys': len(frame) - len(actual),
                           'missing_keys': len(expected - actual), 'unexpected_keys': len(actual - expected),
                           'status': manifests[arm]['status'], 'sha256': digest(paths[arm])}
    paired_noise = rows.groupby(keys).noise_sha256.nunique()
    diagnostic = rows[(rows.estimator == methods[1]) & (rows.n_unacceptable_fits > 0)].copy()
    diagnostic.to_csv(output / 'unacceptable_candidate_trials.csv', index=False)
    summary = rows.groupby(['experiment', 'estimator', 'sigma_mm', 'magnitude_label']).agg(
        n=('case_id', 'size'), exact=('exact_location_correct', 'mean'), top3=('top3_correct', 'mean'),
        median_distance_m=('graph_distance_m', 'median'), p90_distance_m=('graph_distance_m', lambda x: x.quantile(.9)),
        median_relative_error=('relative_magnitude_error', 'median')).reset_index()
    summary.to_csv(output / 'independent_summary.csv', index=False)
    published = pd.read_csv(execution / 'metrics/metrics_by_noise.csv')
    joined = summary.merge(published, on=['experiment', 'estimator', 'sigma_mm', 'magnitude_label'], suffixes=('_audit', '_saved'))
    fields = [('exact', 'exact_accuracy'), ('top3', 'top3_accuracy'),
              ('median_relative_error', 'median_relative_magnitude_error'),
              ('median_distance_m_audit', 'median_distance_m_saved'), ('p90_distance_m_audit', 'p90_distance_m_saved')]
    reconciliation = {a: float((joined[a] - joined[b]).abs().max()) for a, b in fields}
    sidecar = {
        'applies_to': [str(p.parent.relative_to(ROOT)) for p in paths.values()],
        'historical_manifests_unchanged': True,
        'asserted_each_solve': 'Historical true is overbroad: CountingSolver checks tolerance at construction; '
                               'inner search calls are counted, not individually gated. '
                               'Truth and reported nonlinear winners use CheckedSolver.',
        'n_solver_calls_total': 'The CSV counts calls through the search probe. A separate verifier is not included. '
                                'Per-case run-segment accounting records separate verification calls; '
                                'do not cite CSV totals as total compute.',
        'runtime_seconds': 'Elapsed estimator time includes winning-fit verification. It is not isolated CPU time; '
                           'pilot and extension have different host load. No cross-arm speedup claim is supported by these timings alone.',
        'scope': 'E1-E4, the structural staircase, and predeclared E5 hydraulic/rung sweep '
                 'completed; E5 includes the retained full-ladder nonlinear per-trial run.',
        'uncertainty': 'Wilson intervals are marginal descriptive intervals. Case-bootstrap intervals condition on these three '
                       'selected states and nine locations; they are not evidence of transfer to new networks or states.',
        'clusters': 'Post-hoc confusable signature families, not parent-to-reduced node aggregates. All crosswalks remain 1:1.',
    }
    write_json(output / 'metadata_clarifications.json', sidecar)
    protected = json.loads((execution / 'retained_integrity_start.json').read_text())
    integrity = [{'path': x['path'], 'expected': x['sha256'], 'actual': digest(ROOT / x['path']),
                  'unchanged': digest(ROOT / x['path']) == x['sha256']} for x in protected]
    toy_path = execution / 'E1_toy_verification/case_results.csv'
    toy = pd.read_csv(toy_path)
    toy_summary = toy.groupby('estimator').exact_location_correct.agg(['sum', 'size']).to_dict('index')
    result = {'arms': audit_rows, 'documents': document_inventory(output),
              'toy': {'sha256': digest(toy_path), 'location_recovery': toy_summary,
                      'nonlinear_max_relative_magnitude_error': float(toy[
                          toy.estimator == 'nonlinear_one_sparse'].relative_magnitude_error.max())},
              'nonfinite_required_metrics': int((~np.isfinite(rows[
                  ['graph_distance_m', 'true_magnitude_m3s', 'estimated_magnitude_m3s', 'runtime_seconds']])).sum().sum()),
              'exact_flag_disagreements': int((rows.exact_location_correct != (
                  rows.true_parent_node_id == rows.predicted_parent_node_id)).sum()),
              'top3_rank_disagreements': int((rows.top3_correct != (rows.true_location_rank <= 3)).sum()),
              'maximum_distance_error_m': float(np.max(np.abs(recalculated_distance - rows.graph_distance_m))),
              'maximum_absolute_magnitude_error_discrepancy': float((error - rows.absolute_magnitude_error_m3s).abs().max()),
              'maximum_relative_magnitude_error_discrepancy': float((
                  error / rows.true_magnitude_m3s - rows.relative_magnitude_error).abs().max()),
              'noise_hash_disagreements': int((paired_noise != 1).sum()), 'summary_reconciliation': reconciliation,
              'unacceptable_fit_trials_by_arm': diagnostic.groupby('experiment').size().to_dict(),
              'true_candidate_unacceptable_trials_by_arm': diagnostic.groupby('experiment').true_candidate_unacceptable.sum().to_dict(),
              'protected_integrity': integrity, 'source_sha256': {str(p.relative_to(ROOT)): digest(p) for p in paths.values()},
              'no_experiment_reruns': True, 'no_scientific_gate_changes': True}
    write_json(output / 'audit_results.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    audit(parser.parse_args().output.resolve())
