"""Independent stored-record coverage, units, checksums and score audit; no solves."""
from __future__ import annotations

import csv
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'results/candidate_density/snr_detectability_20260926_v2'
METHODS = ('linear_nearest_signature', 'nonlinear_one_sparse')
METRICS = ('top1', 'top3', 'top5', 'top10', 'within500')
FRACTIONS = (.001, .002, .005, .01, .02, .05, .1, .2)
SIGMAS = (.01, .02, .05, .1, .2, .5, 1.)
DECLARATION_SHA = '2201647c92f041946d763f7d00dd1f5fd90a13306351d0ea859217bb58b2ba03'


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def vector_digest(vector):
    return hashlib.sha256(np.asarray(vector, dtype='<f8').tobytes()).hexdigest()


def verify():
    destination = OUT / '07_verification/validated'
    destination.mkdir(exist_ok=True)
    if (destination / 'inference_verification.json').exists():
        raise FileExistsError('Preserve the completed verification; a new report directory is required.')
    checks, failures = Counter(), []

    def check(name, passed, identity=None):
        checks[name] += 1
        if not passed:
            failures.append({'check': name, 'identity': identity})

    columns = ROOT / 'results/candidate_density/candidate_density_20260921/01_sensitivity_pool178/candidate_columns.csv'
    with columns.open(newline='', encoding='utf-8') as handle:
        candidates = list(csv.DictReader(handle))
    pool = [r['parent_node_id'] for r in candidates]
    sites = [r['parent_node_id'] for r in candidates if r['truth_location'].lower() == 'true']
    check('pool_178_and_nine_truths', len(pool) == len(set(pool)) == 178 and len(sites) == 9)
    conditions = [(0., -1)] + list(itertools.product(SIGMAS, range(3)))
    expected = set(itertools.product((195, 34, 114), sites, FRACTIONS, conditions, METHODS))
    seen, physical, totals = set(), set(), Counter()
    diagnostics = {m: Counter() for m in METHODS}
    rows = []
    paths = [OUT / p / 'trial_bundles.jsonl' for p in ('02_g_anchor', '03_pilot/key_replay', '04_full')]
    bank_path = ROOT / 'data/network_design/titahi_bay_gloaming_hill/localisation_validation/noise_realizations.npy'
    bank = np.load(bank_path, mmap_mode='r', allow_pickle=False)
    with np.load(bank_path.with_name('truth_observations.npz'), allow_pickle=False) as observations:
        bank_states = observations['state_ids'].astype(int).tolist()
    for phase, path in zip(('anchor', 'pilot', 'full'), paths, strict=True):
        pairs = 0
        with path.open(encoding='utf-8') as handle:
            for line_number, line in enumerate(handle, 1):
                identity = f'{phase}:{line_number}'
                check('complete_checkpoint_line', line.endswith('\n'), identity)
                result = json.loads(line)
                check('paired_attempt_passed', result['passed'] is True, identity)
                check('two_estimators_per_pair', {b['row']['estimator'] for b in result['bundles']} == set(METHODS)
                      and len(result['bundles']) == 2, identity)
                pair_hashes = []
                for bundle in result['bundles']:
                    d, row = bundle['payload'], bundle['row']
                    method = row['estimator']
                    key = (row['state_id'], row['true_parent_node_id'], row['magnitude_fraction'],
                           (row['sigma_mm'], row['replicate']), method)
                    check('unique_and_declared_key', key not in seen and key in expected, identity)
                    seen.add(key)
                    physical.add(key[:3])
                    records = d['candidate_records']
                    check('canonical_178_candidate_records', [r['node_id'] for r in records] == pool
                          and [r['candidate_position'] for r in records] == list(range(178)), identity)
                    clean, noise = np.asarray(d['clean_signal_m']), np.asarray(d['noise_m'])
                    check('finite_12_sensor_vectors', clean.shape == noise.shape == (12,)
                          and np.isfinite(clean).all() and np.isfinite(noise).all(), identity)
                    check('clean_noise_observation_hashes', vector_digest(clean) == d['clean_signal_sha256']
                          and vector_digest(noise) == d['noise_sha256'] == row['noise_sha256']
                          and vector_digest(clean + noise) == d['observation_sha256'], identity)
                    sigma = row['sigma_mm']
                    expected_noise = (np.zeros(12) if sigma == 0 else np.asarray(
                        bank[bank_states.index(row['state_id']), row['replicate'], d['scenario_index']], dtype=float) * (sigma / .1))
                    check('retained_bank_scaled_common_draws', np.array_equal(noise, expected_noise), identity)
                    snr = np.linalg.norm(clean) / (sigma * .001 * np.sqrt(12)) if sigma else None
                    check('SNR_RMS_metres_over_sigma_metres', row['snr'] is None if sigma == 0 else
                          np.isclose(row['snr'], snr, rtol=1e-12, atol=0), identity)
                    check('winner_gate_and_rank', row['winner_gate_passed'] is True
                          and 1 <= row['truth_rank_low'] <= row['raw_truth_rank'] <= row['truth_rank_high'] <= 178, identity)
                    for metric in METRICS:
                        point, low, high = (row[metric + suffix] for suffix in ('', '_low', '_high'))
                        check('probability_and_tie_interval', 0 <= low <= point <= high <= 1, (identity, metric))
                        independent_point = (float(row['graph_distance_m'] <= 500) if metric == 'within500' else
                                             float(row['predicted_parent_node_id'] == row['true_parent_node_id']) if metric == 'top1'
                                             else float(row['raw_truth_rank'] <= int(metric[3:])))
                        check('rank_distance_point_score', point == independent_point, (identity, metric))
                    anchor_cell = row['magnitude_fraction'] in (.05, .1, .2) and (
                        sigma == 0 or (sigma == .1 and row['replicate'] == 0))
                    check('anchor_reused_only_covered_cells', (row['origin'] == 'GF1-reused') == anchor_cell, identity)
                    if phase == 'full' and method == METHODS[1]:
                        check('full_raw_optimizer_and_verifier_records', len(d['candidate_fit_diagnostics']) == 178
                              and len(d['candidate_verification_diagnostics']) == 178, identity)
                    for field in ('n_unacceptable_fits', 'n_candidate_verification_failures', 'bounded_fallbacks',
                                  'candidate_function_evaluations'):
                        diagnostics[method][field] += row[field]
                    residual = row['winner_relative_continuity']
                    if residual is not None:
                        diagnostics[method]['max_winner_relative_continuity'] = max(
                            diagnostics[method]['max_winner_relative_continuity'], residual)
                    else:
                        diagnostics[method]['winner_relative_continuity_not_applicable'] += 1
                    if method == METHODS[1]:
                        check('nonlinear_winner_strict_continuity', residual is not None
                              and np.isfinite(residual) and residual < 1e-9, identity)
                    pair_hashes.append((d['clean_signal_sha256'], d['noise_sha256'], d['observation_sha256']))
                    totals[method] += 1
                    totals['candidate_records'] += len(records)
                    rows.append(row)
                check('paired_observations_identical', len(set(pair_hashes)) == 1, identity)
                pairs += 1
        check('phase_pair_count', pairs == {'anchor': 162, 'pilot': 36, 'full': 4554}[phase], phase)
        totals[phase + '_pairs'] = pairs
    check('full_approved_grid_exactly_once', seen == expected)
    check('216_physical_truth_cases', len(physical) == 216)
    manifests = [OUT / 'inference_manifest.json']
    hashes = []
    for manifest_path in manifests:
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        for role in ('input_sha256', 'output_sha256', 'source_sha256'):
            for name, expected_hash in manifest[role].items():
                path = ROOT / name
                actual = digest(path) if path.is_file() else None
                # Source drift is reported separately from frozen data integrity.
                hashes.append({'role': role, 'path': name, 'expected': expected_hash, 'actual': actual,
                               'passed': actual == expected_hash})
                check('completed_manifest_' + role, actual == expected_hash, name)
    check('approved_declaration_SHA', digest(ROOT / 'docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md') == DECLARATION_SHA)
    report = {'passed': not failures, 'checks': dict(checks), 'failures': failures, 'totals': dict(totals),
              'diagnostics': {m: dict(v) for m, v in diagnostics.items()}, 'hash_checks': hashes,
              'scope': 'all stored paired attempts and all candidates; no hydraulic refits; derived tables/figures checked separately',
              'source_sha256': digest(Path(__file__))}
    (destination / 'inference_verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({k: report[k] for k in ('passed', 'totals', 'diagnostics')} |
                     {'failure_count': len(failures), 'first_failures': failures[:10]}), flush=True)
    if failures:
        raise RuntimeError('Stored-record verification failed; inspect inference_verification.json')


if __name__ == '__main__':
    verify()
