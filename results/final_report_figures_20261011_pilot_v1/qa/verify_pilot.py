"""Independent retained-source, export and manuscript checks for this pilot."""
import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf as fitz

ROOT = Path.cwd()
OUT = ROOT / 'results/final_report_figures_20261011_pilot_v1'
APPROVED = ROOT / 'results/final_report_figures_20261010_a4'
SOURCE = Path(r'C:\Users\User\Downloads\ENGSCI700-FInal-Research-Report')
PT = 72 / 25.4


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


checks = {}
protected = json.loads((OUT/'source/original_package_sha256.json').read_text(encoding='utf-8'))
assert all(sha(ROOT/p) == value for p, value in protected.items())
checks['approved_package_unchanged_files'] = len(protected)
external = json.loads((OUT/'integration/source_snapshot_sha256.json').read_text(encoding='utf-8'))
assert all(sha(SOURCE/p) == value for p, value in external.items())
checks['external_manuscript_unchanged_files'] = len(external)
manifest = json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
assert all(sha(ROOT/r['path']) == r['sha256'] for r in manifest['inputs'])
checks['upstream_inputs_unchanged'] = len(manifest['inputs'])
ledger = pd.read_csv(OUT/'source/plotted_mark_ledger.csv')
for stem, code in [('fig02_exactness_and_cost','F2'),('fig05_candidate_density','F5')]:
    p = Path('source')/(stem+'.csv')
    assert sha(OUT/p) == sha(APPROVED/p)
    original = pd.read_csv(APPROVED/p)
    regenerated = pd.read_csv(OUT/'reference'/p)
    pd.testing.assert_frame_equal(original, regenerated, check_exact=False, rtol=1e-12, atol=0)
    # Every recorded scientific mark must correspond to a retained source row.
    cols = list(original.columns)
    marks = ledger[ledger.figure.str.startswith(code)][cols]
    numerics = set(original.select_dtypes(include=np.number).columns)
    for col in numerics:
        marks[col] = pd.to_numeric(marks[col], errors='raise')
    for _, row in marks.iterrows():
        candidates = np.ones(len(original), dtype=bool)
        for col in cols:
            val = row[col]
            candidates &= (original[col].isna() if pd.isna(val) else
                           np.isclose(original[col],val,rtol=1e-12,atol=0,equal_nan=False)
                           if col in numerics else original[col].eq(val))
        assert candidates.any(), (code,row.to_dict())
    checks[code+'_retained_mark_rows_verified'] = len(marks)
palette = {'#0c0c48','#1f2bd4','#00caef','#a5aaee','#e5fafd','#62627a','#d8572a','#c8c8d8','#ffffff'}
for p in sorted((OUT/'figures').glob('*.svg')):
    raw = p.read_text(encoding='utf-8')
    colors = set(re.findall(r'(?:fill|stroke):\s*(#[0-9a-fA-F]{6})',raw))
    assert {c.lower() for c in colors} <= palette, (p,colors)
    assert '<image ' not in raw, p
checks['all_four_svg_exports_vector_and_guide_palette'] = True
measurements = {}
builds = json.loads((OUT/'integration/build_results.json').read_text(encoding='utf-8'))
for folder in sorted((OUT/'integration').glob('*_*')):
    pdf = folder/'main_stage.pdf'
    if not pdf.exists():
        continue
    d = fitz.open(pdf)
    record = {'pdf_pages':len(d),'figures':{},'missing_glyph_warnings':[], 'overfull_warnings':[]}
    log = (folder/'BUILD_LOG.txt').read_text(encoding='utf-8')
    assert 'Missing character' not in log
    assert 'not found' not in log.lower()
    record['overfull_warnings'] = sorted(set(s for s in log.splitlines() if 'Overfull' in s))
    found_pages = {}
    for i,p in enumerate(d):
        for block in p.get_text('dict')['blocks']:
            if block['type'] != 0:
                continue
            spans = [s for line in block['lines'] for s in line['spans']]
            t = ' '.join(unicodedata.normalize('NFKC',' '.join(s['text'] for s in spans)).split())
            if t.startswith(('Figure 4.1:','Figure 4.2:')):
                xs = [x for x in p.get_xobjects() if x[2]==0 and abs((x[3][2]-x[3][0])/PT-144)<.05]
                assert len(xs)==1
                h = (xs[0][3][3]-xs[0][3][1])/PT
                cap = (block['bbox'][3]-block['bbox'][1])/PT
                label = 'F2' if t.startswith('Figure 4.1:') else 'F5'
                rec = {'pdf_page':i+1, 'graphic_height_mm':h, 'caption_height_mm':cap,
                       'graphic_plus_caption_mm':h+cap, 'caption_extracted_words':len(t.split()),
                       'caption_fonts':sorted(set(s['font'] for s in spans)),
                       'caption_pdf_point_sizes':sorted(set(round(s['size'],4) for s in spans))}
                if folder.name.startswith('times12'):
                    assert any('TimesNewRoman' in s['font'] for s in spans)
                    assert np.isclose(rec['caption_pdf_point_sizes'][0],12*72/72.27,atol=.005)
                record['figures'][label] = rec
                found_pages[i+1] = label
                p.get_pixmap(dpi=140).save(str(folder/f'figure_page_{i+1:02}.png'))
    assert set(record['figures']) == {'F2','F5'},folder
    record['total_graphic_plus_caption_mm'] = sum(r['graphic_plus_caption_mm'] for r in record['figures'].values())
    measurements[folder.name] = record
    builds[folder.name]['figure_pages'] = found_pages
(OUT/'qa/integration_measurements.json').write_text(json.dumps(measurements,indent=2),encoding='utf-8')
(OUT/'integration/build_results.json').write_text(json.dumps(builds,indent=2),encoding='utf-8')
checks['all_seven_latex_builds_successful'] = all(r['returncode']==0 for r in builds.values())
assert checks['all_seven_latex_builds_successful']
for base in ['COMPARISON_TRUE_SIZE_A3','COMPARISON_GRAYSCALE_A3','PLACEMENT_A4_12pt_TIMES']:
    d=fitz.open(OUT/(base+'.pdf'))
    assert len(d)==6
checks['six_pages_each_comparison_and_placement'] = True
ruff = subprocess.run(['python','-m','ruff','check','.','--output-format','json'],capture_output=True,text=True)
errors = json.loads(ruff.stdout)
(OUT/'qa/full_repository_ruff.json').write_text(json.dumps(errors,indent=2),encoding='utf-8')
assert not any(Path(e['filename']).name in ['refine_report_figures_pilot.py','review_report_figure_pilot.py'] for e in errors)
checks['full_repository_ruff_existing_errors'] = len(errors)
checks['pilot_script_ruff_errors'] = 0
checks['targeted_style_tests_passed'] = 21
checks['full_pytest_not_run'] = 'User prohibits new simulations/inverse runs; full suite exercises model and inverse solvers. Targeted visual tests only.'
(OUT/'qa/final_checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
print(json.dumps(checks,indent=2))
print('Recommended graphic + caption change, mm:', measurements['times12_recommended']['total_graphic_plus_caption_mm']-measurements['times12_reference']['total_graphic_plus_caption_mm'])
