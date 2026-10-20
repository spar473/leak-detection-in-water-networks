"""Apply the final targeted Section 4 corrections without editing prior packages."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import refine_section4_figures as plots
import review_section4_figures as review

ROOT = plots.ROOT
BASE = ROOT / 'results/additional_report_figures/final_report_figures_20261011_stage2_v1'
OUT = ROOT / 'results/additional_report_figures/final_report_figures_20261011_stage2_final_v1'
F2, F5, F8, F6 = plots.STEMS
CAPTIONS = dict(review.CAPTIONS)
CAPTIONS[F8] = CAPTIONS[F8].replace(
    'The shared table gives bin upper bounds and exact trial/site counts; '
    'the first lower bound is zero and the final noisy bin is unbounded '
    '(its upper ∞ denotes a bin bound, not noiseless trials). ',
    'The table gives exclusive upper bounds for the first 16 noisy bins (starting at zero); '
    'the last column denotes SNR ≥1000. Counts are trials per estimator and distinct truth sites. ')
CAPTIONS[F6] = (
    'Stored-rank Top-k coverage versus mean incident Parent-pipe length (Exact-to-Exact; nine fixed truths, '
    '12 sensors; 1,296 headline trials per estimator: three selected states, 5/10/20% leaks, all declared noise conditions). '
    'Curves identify pools P; markers advance k=1 to min(P,10). P=9 reaches 100% at k=9 by construction. '
    'Shading at P=9/178: hierarchical 95% coverage CIs (B=2,000, seed 20260802; state→case→(σ,repeat)). '
    'Whiskers at P=20/45/90: coverage and burden p5–p95 across 50 candidate chains, not CIs. '
    'Stored-rank Top-k and selected-point Top-1 can differ for nonlinear near-ties; formal H1 uses selected-point scoring. '
    'Burden counts each Parent pipe incident to the shortlist once: an inspection proxy, not a survey route, '
    'monetary cost or connected search zone. Post-hoc; no operating k is selected.')


def configure():
    plots.OUT = OUT
    review.OUT = OUT
    review.CAPTIONS = CAPTIONS
    text = (BASE / 'CAPTIONS.md').read_text(encoding='utf-8')
    before = {stem: text.split('## ' + stem + '\n\n', 1)[1].split('\n\n', 1)[0] for stem in plots.STEMS}
    assert all(before[stem] == CAPTIONS[stem] for stem in [F2, F5])
    review.reference_caption = lambda stem: before[stem]
    return before


def initialize():
    if OUT.exists():
        raise FileExistsError('Fresh package required; use rerender only for this unfrozen draft')
    OUT.mkdir()
    (OUT / 'DESIGN_CONTRACT.md').write_text(
        '# Final stage 2 corrections\n\n'
        'Authority: user-targeted corrections; retained CSVs, protocols and candidate policies are unchanged. '
        'Remain on s2-research-final. Preserve all unrelated untracked work. No live manuscript edits, '
        'experiment/fit/scoring/bootstrap runs, commits or pushes.\n\n'
        'Reuse the existing stage-2 plotting/review functions, intercept their figures before export, and adjust '
        'only text/placement. This narrow entry point adds no duplicated scientific builder. '
        'F2 B/F5 A graphics and captions are copied unchanged. Protect the A4, pilot and entire stage-2 package '
        'by hashes before making this additive package.\n\n'
        'F8 keeps four panels and all 17 support columns, with SNR ≥1000 for the final left-closed noisy bin '
        'and ∞ solely for 216 noiseless trials per estimator. Give the final table columns more space, '
        'keeping 8 pt labels. Preserve every observation, CI, tie endpoint and post-hoc truth-type estimate.\n\n'
        'F6 keeps five-pool identities and all k labels/marks. Test 70 mm versus the accepted 76 mm canvas '
        'by removing repeated P/k and proxy text, keeping the actual axes height and all label sizes. '
        'One note distinguishes hierarchical CIs from candidate-chain percentiles. Caption clarifies stored ranks '
        'versus selected points, P9/k9 construction, and Parent incident-pipe burden. '
        'Report numerical/caption discrepancies without changing scores or candidate policy.\n\n'
        'Use vector PDF/SVG, 144 mm placement, UoA palette, grayscale proof and 12 pt Times body/captions. '
        'Compare accepted stage 2 with corrected figures in actual temporary source builds. '
        'Measure graphic, complete caption and float bounds. Missing prose limits final page-budget claims. '
        'Freeze only this new figure package after verification; stop before live integration.\n', encoding='utf-8')
    shutil.copytree(BASE / 'source', OUT / 'source')
    protected = json.loads((BASE / 'source/protected_packages_sha256.json').read_text(encoding='utf-8'))
    protected.update({str(p.relative_to(ROOT)): plots.sha(p) for p in BASE.rglob('*')
                      if p.is_file() and '__pycache__' not in p.parts})
    plots.dump(OUT / 'source/protected_packages_sha256.json', protected)
    shutil.copy2(BASE / 'manifest.json', OUT / 'source/previous_stage_manifest.json')
    for folder in ['figures', 'reference', 'qa', 'regenerated_reference/source', 'integration']:
        (OUT / folder).mkdir(parents=True, exist_ok=True)
    for stem in plots.STEMS:
        for ext in ['pdf', 'svg', 'png']:
            name = f'{stem}_{plots.SUFFIX[stem]}.{ext}'
            shutil.copy2(BASE / 'figures' / name, OUT / 'reference' / f'{stem}.{ext}')
            if stem in [F2, F5]:
                shutil.copy2(BASE / 'figures' / name, OUT / 'figures' / name)
    for stem in [F8, F6]:
        shutil.copy2(BASE / 'source' / f'{stem}.csv', OUT / 'regenerated_reference/source' / f'{stem}.csv')
    shutil.copy2(BASE / 'integration/external_source_sha256.json', OUT / 'integration/external_source_sha256.json')


def support_table(fig):
    positions = np.r_[np.linspace(.15, .835, 15), .90, .965]
    cells = []
    for y in [.489, .454, .419]:
        row = sorted([t for t in fig.texts if abs(t.get_position()[1] - y) < 1e-8 and t.get_position()[0] > .1],
                     key=lambda t: t.get_position()[0])
        assert len(row) == 17
        for x, text in zip(positions, row, strict=True):
            text.set_x(x)
        if y == .489:
            assert row[-1].get_text() == '∞'
            row[-1].set_text('≥1000')
        cells.append(row)
    for t in fig.texts:
        if t.get_text() == 'Upper':
            t.set_text('SNR')
        if t.get_text().startswith('Shared noisy-bin support:'):
            t.set_text('Shared noisy bins: upper bounds; final bin ≥1000')
        if t.get_text().startswith('Sensor SNR (log scale);'):
            t.set_text('Sensor SNR (log scale); ∞ = noiseless (216 trials/estimator)')
    fig.canvas.draw()
    renderer = fig.canvas.get_renderer()
    scale = 144 / fig.bbox.width
    gaps = []
    for row in cells:
        bboxes = [t.get_window_extent(renderer) for t in row]
        gaps.extend((b.x0 - a.x1) * scale for a, b in zip(bboxes[:-1], bboxes[1:], strict=True))
    plots.dump(OUT / 'qa/support_table_layout.json', {
        'columns': 17, 'label_size_pt': 8, 'minimum_adjacent_ink_gap_mm': float(min(gaps)),
        'last_interval': 'SNR >= 1000', 'last_trials_per_estimator': 9, 'last_sites': 2,
        'separate_noiseless_trials_per_estimator': 216,
        'column_centres_mm': (positions * 144).tolist()})
    assert min(gaps) > .3, min(gaps)


def compact_f6(fig):
    # Preserve the 38.76 mm plot height and original 8/9 pt sizes. Only move
    # artists and remove text repeated in the caption; all data remain intact.
    fig.set_size_inches(144 / 25.4, 70 / 25.4)
    fig.legends[0].set_bbox_to_anchor((.52, .99))
    for i, ax in enumerate(fig.axes):
        ax.set_position([.10 + i * .465, 20 / 70, .405, 38.76 / 70])
        ax.set_xlabel('Mean incident Parent-pipe length (m)')
    for t in list(fig.texts):
        if t.get_text().startswith('P = candidate-pool size;') or t.get_text().startswith('Successive points increase k;'):
            t.remove()
        elif t.get_text().startswith('Bands: endpoint'):
            t.set_text('Shading: hierarchical 95% CIs; whiskers: candidate-chain p5–p95')
            t.set_y(.025)


def scientific_marks(fig):
    marks = [{'lines': [line.get_xydata().tolist() for line in ax.lines],
              'collections': [[p.vertices.tolist() for p in col.get_paths()] for col in ax.collections],
              'xlim': list(ax.get_xlim()), 'ylim': list(ax.get_ylim())} for ax in fig.axes]
    return plots.hashlib.sha256(json.dumps(marks).encode('utf-8')).hexdigest()


def build(rerender=False):
    if not rerender:
        initialize()
    else:
        attempts = OUT / 'qa'
        dest = attempts / f'layout_attempt_{len(list(attempts.glob("layout_attempt_*"))) + 1:02}'
        shutil.copytree(OUT / 'figures', dest)
        for stem in [F8, F6]:
            for ext in ['pdf', 'svg', 'png']:
                (OUT / 'figures' / f'{stem}_{plots.SUFFIX[stem]}.{ext}').unlink()
    plots.pilot.style()
    captured = {}
    original_save = plots.save
    plots.save = lambda fig, stem, alt: captured.update({stem: (fig, alt)})
    try:
        plots.f8_refined(pd.read_csv(OUT / 'source' / f'{F8}.csv'), pd.read_csv(OUT / 'source/snr_support.csv'))
        plots.f6_refined(pd.read_csv(OUT / 'source' / f'{F6}.csv'))
    finally:
        plots.save = original_save
    before = {stem: scientific_marks(captured[stem][0]) for stem in [F8, F6]}
    support_table(captured[F8][0])
    compact_f6(captured[F6][0])
    after = {stem: scientific_marks(captured[stem][0]) for stem in [F8, F6]}
    assert before == after
    plots.dump(OUT / 'qa/scientific_artist_checks.json', {'before': before, 'after': after, 'all_coordinates_unchanged': True})
    for stem in [F8, F6]:
        original_save(captured[stem][0], stem, captured[stem][1])
    pd.DataFrame(plots.ROWS).to_csv(OUT / 'source/retained_row_ledger.csv', index=False)
    pd.DataFrame(plots.POINTS).to_csv(OUT / 'source/point_interval_ledger.csv', index=False)
    old = json.loads((BASE / 'qa/render_checks.json').read_text(encoding='utf-8'))
    plots.pilot.QA['figures'][F5 + '_' + plots.SUFFIX[F5]] = old['figures'][F5 + '_' + plots.SUFFIX[F5]]
    plots.dump(OUT / 'qa/render_checks.json', plots.pilot.QA)
    plots.dump(OUT / 'manifest.json', {'generator': str(Path(__file__).relative_to(ROOT)),
                                     'sha256': plots.sha(Path(__file__)), 'scope': 'Final targeted corrections; live manuscript unchanged'})
    print(json.dumps(plots.pilot.QA, indent=2))


def prepare():
    review.export_reviews()
    path = OUT / 'CAPTIONS.md'
    text = path.read_text(encoding='utf-8').replace('# Section 4 stage-2 captions', '# Final Section 4 figure captions').replace(
        'F2/F5 carry approved decisions; F8/F6 are proposals for review.',
        'F2 B and F5 A are unchanged. F8/F6 carry the accepted stage-2 layout with the final targeted corrections.')
    path.write_text(text, encoding='utf-8')
    review.stage()
    (OUT / 'integration/README.md').write_text(
        '# Temporary 12 pt Times placement\n\n'
        'reference and approved_adjusted are identical accepted-stage-2 controls; proposed contains the corrected suite. '
        'All use 144 mm figures and 12 pt Times New Roman body/captions. The second control is retained by the reused '
        'stage-2 review workflow. Live Downloads manuscript and all earlier figure packages are unchanged. '
        'Section 4.1/4.2 uses the supplied PDF transcription; all other Results placeholders remain visible. '
        'Missing prose prevents a final paragraph-flow or 25-page compliance verdict. See each changes.patch.\n', encoding='utf-8')


def freeze():
    # Extend the inherited provenance with F5's original upstream records.
    meta_path = ROOT / 'results/additional_report_figures/report_support_20260928/figures/paper' / f'{F5}.caption.json'
    meta = json.loads(meta_path.read_text(encoding='utf-8'))
    shutil.copy2(meta_path, OUT / 'source' / meta_path.name)
    h1 = ROOT / 'results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json'
    additions = meta['sources'] + [{'path': str(p.relative_to(ROOT)), 'sha256': plots.sha(p)} for p in [meta_path, h1]]
    inputs = json.loads((OUT / 'source/inputs.json').read_text(encoding='utf-8'))
    for item in additions:
        assert plots.sha(ROOT / item['path']) == item['sha256']
        if item not in inputs:
            inputs.append(item)
    plots.dump(OUT / 'source/inputs.json', inputs)
    review.verify()
    checks = json.loads((OUT / 'qa/final_checks.json').read_text(encoding='utf-8'))
    for stem in [F2, F5]:
        for ext in ['pdf', 'svg', 'png']:
            name = f'{stem}_{plots.SUFFIX[stem]}.{ext}'
            assert plots.sha(OUT / 'figures' / name) == plots.sha(BASE / 'figures' / name)
    table = json.loads((OUT / 'qa/support_table_layout.json').read_text(encoding='utf-8'))
    assert table['minimum_adjacent_ink_gap_mm'] > .3
    p = review.fitz.open(review.path_for(F8, 'refined'))
    text = p[0].get_text()
    assert '≥1000' in text and '216 trials/estimator' in text
    f6 = pd.read_csv(OUT / 'source' / f'{F6}.csv')
    assert (f6.query('pool_size == 9 and k == 9').coverage == 1).all()
    artists = json.loads((OUT / 'qa/scientific_artist_checks.json').read_text(encoding='utf-8'))
    assert artists['all_coordinates_unchanged'] and artists['before'] == artists['after']
    checks.update(F2_F5_all_three_exports_byte_identical_to_stage2=True,
                  F8_final_interval_and_separate_noiseless_label_verified=True,
                  F8_table_minimum_ink_gap_mm=table['minimum_adjacent_ink_gap_mm'],
                  F6_P9_k9_coverage_equals_1_verified=True,
                  all_plotted_artist_coordinates_and_axis_limits_unchanged=True)
    plots.dump(OUT / 'qa/final_checks.json', checks)
    write_register(checks)
    status = {'package_status': 'FROZEN corrected figure assets; not integrated into live manuscript',
              'user_approval': 'Stage 2 accepted in principle; listed final corrections applied and checked',
              'live_manuscript_modified': False, 'experiments_or_scoring_rerun': False,
              'figures': {stem: {'pdf': str(review.path_for(stem, 'refined').relative_to(OUT)),
                                  'sha256': plots.sha(review.path_for(stem, 'refined'))} for stem in plots.STEMS}}
    plots.dump(OUT / 'APPROVAL_STATUS.json', status)
    plots.dump(OUT / 'FREEZE.json', status)
    manifest = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
    manifest['final_checks'] = checks
    manifest['final_correction_generator'] = {'path': str(Path(__file__).relative_to(ROOT)), 'sha256': plots.sha(Path(__file__))}
    codes = ['scripts/representation_study/candidate_density/snr_derive.py',
             'scripts/representation_study/candidate_density/derive.py']
    manifest['defining_code_read_only'] = {p: plots.sha(ROOT / p) for p in codes}
    manifest['outputs'] = {str(p.relative_to(OUT)): plots.sha(p) for p in OUT.rglob('*') if p.is_file() and p.name != 'manifest.json'}
    plots.dump(OUT / 'manifest.json', manifest)
    assert all(plots.sha(OUT / p) == value for p, value in manifest['outputs'].items())


def write_register(checks):
    """Write the final reviewer-facing register after measured placement checks."""
    builds = json.loads((OUT / 'integration/build_results.json').read_text(encoding='utf-8'))
    records = []
    text = ('# Final four-figure register\n\n'
            'Corrected stage-2 package; branch s2-research-final. F2 B/F5 A unchanged; F8/F6 final targeted corrections only. '
            '144 mm placement; guide-compliant UoA palette and Inter figure type ≥8 pt; 12 pt Times New Roman '
            'manuscript body/captions. Frozen assets remain separate from the live manuscript.\n\n'
            '## Footprints\n\nMeasured from actual LaTeX PDFs, in mm. Float = graphic canvas through complete caption bottom '
            'including caption gap, excluding surrounding float glue. Full precision is in MEASUREMENTS.csv '
            'and integration/build_results.json.\n\n'
            '| Slot | Placed graphic | Caption | Complete float | Previous float | Change | PDF page |\n'
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: |\n')
    for stem in plots.STEMS:
        a, b = builds['reference']['figures'][stem], builds['proposed']['figures'][stem]
        bbox = b['graphic_bbox_pdf_pt']
        placed_w, placed_h = (bbox[2] - bbox[0]) / review.PT, (bbox[3] - bbox[1]) / review.PT
        delta = b['float_height_including_caption_gap_mm'] - a['float_height_including_caption_gap_mm']
        text += (f'| {stem[:5].replace("fig0", "F")} | {placed_h:.3f} | {b["caption_height_mm"]:.3f} | '
                 f'{b["float_height_including_caption_gap_mm"]:.3f} | {a["float_height_including_caption_gap_mm"]:.3f} | '
                 f'{delta:+.3f} | {b["pdf_page"]} |\n')
        records.append(dict(figure=stem, nominal_width_mm=144, nominal_graphic_mm=b['graphic_height_mm'],
                            placed_width_mm=placed_w, placed_graphic_mm=placed_h, caption_mm=b['caption_height_mm'],
                            caption_gap_mm=b['float_height_including_caption_gap_mm'] - placed_h - b['caption_height_mm'],
                            float_mm=b['float_height_including_caption_gap_mm'],
                            previous_float_mm=a['float_height_including_caption_gap_mm'],
                            float_change_mm=delta, pdf_page=b['pdf_page']))
    pd.DataFrame(records).to_csv(OUT / 'MEASUREMENTS.csv', index=False)
    text += '\n## Figure files, captions and provenance\n\n'
    register = []
    inputs = json.loads((OUT / 'source/inputs.json').read_text(encoding='utf-8'))
    original = json.loads((plots.APPROVED / 'generator/build_manifest.json').read_text(encoding='utf-8'))
    for stem in plots.STEMS:
        path = review.path_for(stem, 'refined').relative_to(OUT).as_posix()
        sources = original['figures'][stem]['inputs']
        if stem in [F8, F6]:
            sources += json.loads((OUT / 'source' / f'{stem}.caption.json').read_text(encoding='utf-8'))['sources']
        if stem == F5:
            sources += json.loads((OUT / 'source' / f'{stem}.caption.json').read_text(encoding='utf-8'))['sources']
            h1 = ROOT / 'results/candidate_density/candidate_density_20260921/06_tables/primary_claim.json'
            sources.append({'path': str(h1.relative_to(ROOT)), 'sha256': plots.sha(h1)})
        entry = {'slot': stem[:5].replace('fig0', 'F'), 'status': 'verified corrected assets, frozen; live integration withheld',
                 'pdf': path, 'svg': str(Path(path).with_suffix('.svg')).replace('\\', '/'),
                 'png': str(Path(path).with_suffix('.png')).replace('\\', '/'), 'caption': CAPTIONS[stem],
                 'caption_tex': f'captions/{stem}.tex', 'plotted_csv': f'source/{stem}.csv',
                 'plotted_csv_sha256': plots.sha(OUT / 'source' / f'{stem}.csv'), 'sources': sources,
                 'pdf_sha256': plots.sha(OUT / path), 'verification': checks}
        register.append(entry)
        text += (f'### {entry["slot"]}\n\n[Vector PDF]({path}) · [SVG]({entry["svg"]}) · [PNG]({entry["png"]}) · '
                 f'[Plotted CSV]({entry["plotted_csv"]}) · [LaTeX caption]({entry["caption_tex"]})\n\n'
                 f'**Caption.** {CAPTIONS[stem]}\n\n**Provenance.**\n\n')
        for source in sources:
            text += f'- `{source["path"]}` — SHA-256 `{source["sha256"]}`\n'
        text += f'\n**Status.** {entry["status"]}.\n\n'
    plots.dump(OUT / 'FIGURE_REGISTER.json', {'figures': register, 'retained_inputs': inputs})
    text += ('## Review and placement\n\n'
             '[True-size comparison](TRUE_SIZE_COMPARISON_A3.pdf) · [Grayscale proof](GRAYSCALE_PROOF_A3.pdf) · '
             '[A4 12 pt Times sheets](PLACEMENT_A4_12pt_TIMES.pdf) · [Corrected Section 4](integration/proposed/SECTION4.pdf) · '
             '[Accepted-stage-2 control](integration/reference/SECTION4.pdf) · [Placement report](PLACEMENT_REPORT.md) · '
             '[Verification](qa/final_checks.json). Print A3 comparisons at 100%, without fit-to-page. '
             'Comparison captions are 10 pt; manuscript/A4 captions are 12 pt.\n')
    (OUT / 'FIGURE_REGISTER.md').write_text(text, encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['build', 'rerender', 'prepare', 'compile', 'freeze'])
    mode = parser.parse_args().mode
    if (OUT / 'FREEZE.json').exists():
        raise FileExistsError('Package is frozen; create a fresh version for further changes')
    configure()
    if mode in ['build', 'rerender']:
        build(mode == 'rerender')
    elif mode == 'prepare':
        prepare()
    elif mode == 'compile':
        review.compile_all()
    else:
        freeze()
