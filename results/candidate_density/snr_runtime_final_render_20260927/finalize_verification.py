"""Record manual visual review and finalize the already checked delivery."""
import ast
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path(__file__).resolve().parents[3]
out = root / 'results/candidate_density/snr_detectability_20260926_v2'
dest = out / '07_verification'

def sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()

raw = json.loads((dest / 'validated/inference_verification.json').read_text())
tables = json.loads((dest / 'table_export_verification.json').read_text())
assert raw['passed'] and tables['passed']
analysis = json.loads((out / '05_analysis/manifest.json').read_text())
snapshot = root / 'results/candidate_density/snr_runtime_verify_20260927_214539/snr_derive.py'
current = root / 'scripts/representation_study/candidate_density/snr_derive.py'
assert sha(snapshot) == analysis['source_sha256'][str(current.relative_to(root)).replace('\\', '/')]
assert ast.dump(ast.parse(snapshot.read_text()), include_attributes=False) == ast.dump(ast.parse(current.read_text()), include_attributes=False)
gates = {}
for name in ['01_g_head', '02_g_anchor', '03_pilot', '03_pilot/key_replay', '04_full']:
    path = out / name / 'verdict.json'
    verdict = json.loads(path.read_text())
    assert verdict['passed']
    gates[name] = {'passed': True, 'sha256': sha(path)}
pdfs, svgs = list((out / '06_figures_v3').rglob('*.pdf')), list((out / '06_figures_v3').rglob('*.svg'))
assert len(pdfs) == 26 and len(svgs) == 4
for path in pdfs:
    with path.open('rb') as handle:
        assert handle.read(5) == b'%PDF-'
        handle.seek(-128, 2)
        assert b'%%EOF' in handle.read()
for path in svgs:
    assert ET.parse(path).getroot().tag.endswith('svg')
evidence = [dest / 'validated/inference_verification.json', dest / 'table_export_verification.json',
            out / 'inference_manifest.json', out / '05_analysis/manifest.json',
            out / '06_figures_v3/paper/manifest.json', out / '06_figures_v3/presentation/manifest.json',
            snapshot, current, root / 'scripts/representation_study/candidate_density/snr_verify.py',
            root / 'scripts/representation_study/candidate_density/snr_delivery_verify.py']
report = {
    'passed': True, 'status': 'verified_complete', 'verified_utc': datetime.now(timezone.utc).isoformat(),
    'paired_trials': 4752, 'rows_per_estimator': 4752, 'estimator_rows': 9504,
    'candidate_records': 1691712, 'raw_density_values': 8458560, 'gates': gates,
    'active_figures': '06_figures_v3', 'figure_count': 26, 'export_count': 56,
    'raw_audit_hash_comparisons': len(raw['hash_checks']), 'table_export_hash_comparisons': len(tables['hash_checks']),
    'aggregation_max_absolute_difference': tables['aggregation_max_absolute_difference'],
    'visual_review': {
        'passed': True, 'scope': 'All 26 PNGs through contact sheets; paper figures and representative presentation PNGs inspected individually. Shortened SNR slide labels confirmed; no observed overlapping labels or clipping in final originals.',
        'PDF_SVG_scope': 'All 26 PDF file headers and EOF markers and all four SVG XML documents checked, plus export hashes; not individually rendered or visually inspected.',
    },
    'analysis_source': {'calculation_snapshot_sha256': sha(snapshot), 'current_sha256': sha(current), 'AST_identical': True, 'difference': 'Ruff line wrapping after calculation only'},
    'limitations': [
        '35244 reused anchor/pilot nonlinear candidate records lack auxiliary raw optimizer status/messages and backend flags; no refits or invented fields.',
        '453 hydraulically unacceptable search fits, 2 independent candidate verification failures and 3 bounded fallbacks are retained. All selected winners passed; maximum nonlinear winner continuity 9.925676561711304e-10, below 1e-9.',
        'Selected nine truth sites and three states; descriptive characterization, not random-network population accuracy or hypothesis evidence.',
        'Interrupted and resumed run; wall time is not a continuous cold runtime benchmark.',
        'Prior failed launcher/export/audit implementations preserved; final active verification is this report and validated/inference_verification.json, not the failed completed/inference_verification.json.',
    ],
    'inference_rerun_for_verification': False,
    'verification_scope': 'SNR run and delivery; not a clean full repository test-suite claim',
    'evidence_sha256': {str(p.relative_to(root)).replace('\\', '/'): sha(p) for p in evidence},
}
(dest / 'delivery_verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
pointer = root / 'results/candidate_density/snr_runtime_current.json'
state = json.loads(pointer.read_text())
state.update(status='complete', phase='verified', updated_utc=datetime.now(timezone.utc).isoformat(), delivery_verification=str(dest / 'delivery_verification.json'))
pointer.write_text(json.dumps(state, indent=2) + '\n', encoding='utf-8')
(Path(state['runtime_directory']) / 'pipeline_state.json').write_text(json.dumps(state, indent=2) + '\n', encoding='utf-8')
print(json.dumps({'passed': True, 'pairs': 4752, 'exports': 56, 'dashboard': 'VERIFIED COMPLETE'}))
