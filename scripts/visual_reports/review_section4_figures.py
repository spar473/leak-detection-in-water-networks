"""Review, stage and verify the controlled Section 4 figure refinement."""
from __future__ import annotations

import argparse
import difflib
import json
import re
import shutil
import subprocess
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import pymupdf as fitz
import refine_section4_figures as plots
import review_report_figure_pilot as pilot_review

ROOT, OUT, PREVIOUS, APPROVED = plots.ROOT, plots.OUT, plots.PREVIOUS, plots.APPROVED
F2,F5,F8,F6 = plots.STEMS
SOURCE=pilot_review.SOURCE
PT=72/25.4
CAPTIONS={
    F2:pilot_review.CAPTIONS[F2+"_B"].replace(
        "Open endpoint markers join the observed state minimum and maximum, a descriptive range rather than a CI.",
        "Open endpoints and segments show descriptive minimum–maximum values across states, not confidence intervals."),
    F5:pilot_review.CAPTIONS[F5+"_A"],
    F8:("Accuracy against sensor SNR (RMS clean head signal over 12 sensors divided by noise standard deviation σ), "
        "P=178, Parent-to-Exact. The grid contains 4,752 trials per estimator: eight leak sizes × nine truths × "
        "three states × [noiseless + seven noise levels × three repeats]; none are excluded. "
        "(a,b) Pooled Top-1 and within-500-m accuracy in 17 fixed noisy bins. Lines are pessimistic tie endpoints; "
        "hatching extends to optimistic endpoints and pale bands retain the hierarchical 95% CI envelopes. "
        "Separate ∞ markers show 216 noiseless trials per estimator. The shared table gives bin upper bounds "
        "and exact trial/site counts; the first lower bound is zero and the final noisy bin is unbounded "
        "(its upper ∞ denotes a bin bound, not noiseless trials). "
        "(c,d) Seeded Top-1 for four sensor-node and five non-sensor truths, separately by estimator; "
        "x is geometric-mean SNR within bin/type and bars are within-bin/type hierarchical 95% CIs. "
        "Filled/solid marks identify linear, open/dashed nonlinear; circles identify sensor-node truths and "
        "squares non-sensor truths in these lower panels. Retained intervals use B=2,000, seed 20260802, "
        "state→case→(σ,repeat). Bins share common random numbers and are not independent. "
        "Pooled panels are an approved descriptive characterisation; truth-type splits are post-hoc. "
        "No detection threshold or causal truth-type effect is identified."),
    F6:("Shortlist coverage against incident-pipe-length burden for (a) nearest signature and "
        "(b) nonlinear one-sparse (Exact-to-Exact; nine fixed truths, 12 sensors, three selected states; "
        "1,296 headline trials per estimator; 5/10/20% leaks, all declared noise conditions). "
        "Curves identify pool size P; successive markers increase shortlist size k=1 to min(P,10). "
        "P=9 always contains the truth. Bands at P=9/178 show hierarchical 95% coverage CIs "
        "(B=2,000, seed 20260802; state→case→(σ,repeat)). Crosses at P=20/45/90 show p5–p95 "
        "across 50 nested chains in both coverage and burden, not CIs. Coverage uses retained seeded "
        "ranks, separately from formal candidate-density H1 scoring. Burden counts each Parent pipe "
        "incident to the returned set once; it is not travel, excavation cost or a connected search zone. "
        "Post-hoc descriptive; no operating k is selected.")}


def reference_caption(stem):
    if stem in [F2,F5]:
        return pilot_review.CAPTIONS[stem+('_B' if stem==F2 else '_A')]
    text=(APPROVED/'FIGURE_CAPTIONS.md').read_text(encoding='utf-8')
    section='## Figure 6' if stem==F8 else '## Figure D-coverage'
    return text.split(section,1)[1].split('**Caption.**',1)[1].split('\n\n',1)[0].strip()


def path_for(stem,variant):
    return OUT/'reference'/f'{stem}.pdf' if variant=='reference' else OUT/'figures'/f'{stem}_{plots.SUFFIX[stem]}.pdf'


def caption(stem,variant):
    return reference_caption(stem) if variant=='reference' else CAPTIONS[stem]


def tex(text):
    formula='‖Δh_clean‖₂ / (σ√12)'
    if formula in text:
        text=text.replace(formula,r'$\|\Delta h_{\mathrm{clean}}\|_2 / (\sigma\sqrt{12})$')
    return pilot_review.tex(text)


def export_reviews():
    (OUT/'captions').mkdir(exist_ok=True)
    (OUT/'qa/pdf_renders').mkdir(exist_ok=True)
    text='# Section 4 stage-2 captions\n\nF2/F5 carry approved decisions; F8/F6 are proposals for review.\n\n'
    checks={}
    for stem in plots.STEMS:
        text+=f'## {stem}\n\n{CAPTIONS[stem]}\n\n'
        (OUT/'captions'/f'{stem}.tex').write_text(tex(CAPTIONS[stem]),encoding='utf-8')
        for variant in ['reference','refined']:
            d=fitz.open(path_for(stem,variant))
            p=d[0]
            checks[stem+'_'+variant]={'width_mm':p.rect.width/PT,'height_mm':p.rect.height/PT,
                                     'fonts':[f[3] for f in p.get_fonts(full=True)],'vector_paths':len(p.get_drawings())}
            for gray in [False,True]:
                p.get_pixmap(dpi=180,colorspace=fitz.csGRAY if gray else fitz.csRGB).save(
                    str(OUT/'qa/pdf_renders'/f'{stem}_{variant}{"_gray" if gray else ""}.png'))
    plots.dump(OUT/'qa/pdf_checks.json',checks)
    (OUT/'CAPTIONS.md').write_text(text,encoding='utf-8')
    for gray in [False,True]:
        doc=fitz.open()
        for stem in plots.STEMS:
            p=doc.new_page(width=420*PT,height=297*PT)
            p.insert_font(fontname='TimesNR',fontfile=r'C:\Windows\Fonts\times.ttf')
            for col,variant in enumerate(['reference','refined']):
                x=col*210*PT
                p.insert_text((x+25*PT,18*PT),f'{stem}: {variant} | 144 mm natural width',fontsize=10)
                d=fitz.open(path_for(stem,variant))
                rect=fitz.Rect(x+33*PT,30*PT,x+177*PT,30*PT+d[0].rect.height)
                if gray:
                    p.insert_image(rect,stream=d[0].get_pixmap(dpi=350,colorspace=fitz.csGRAY).tobytes('png'))
                else:
                    p.show_pdf_page(rect,d,0)
                spare=p.insert_textbox(fitz.Rect(x+25*PT,rect.y1+5*PT,x+185*PT,278*PT),
                                        caption(stem,variant),fontsize=10,fontname='TimesNR',lineheight=1.1)
                assert spare>=0,(stem,variant,spare)
                p.insert_text((x+25*PT,287*PT),'Print A3 landscape at 100%; each half is an A4 placement column.',fontsize=8)
        doc.save(OUT/('GRAYSCALE_PROOF_A3.pdf' if gray else 'TRUE_SIZE_COMPARISON_A3.pdf'))
    doc=fitz.open()
    for stem in plots.STEMS:
        for variant in ['reference','refined']:
            p=doc.new_page(width=210*PT,height=297*PT)
            p.insert_font(fontname='TimesNR',fontfile=r'C:\Windows\Fonts\times.ttf')
            p.insert_text((25*PT,18*PT),f'A4 placement: {stem}, {variant}',fontsize=10)
            d=fitz.open(path_for(stem,variant))
            rect=fitz.Rect(33*PT,30*PT,177*PT,30*PT+d[0].rect.height)
            p.show_pdf_page(rect,d,0)
            spare=p.insert_textbox(fitz.Rect(25*PT,rect.y1+5*PT,185*PT,277*PT),caption(stem,variant),
                                    fontsize=12,fontname='TimesNR',lineheight=1.05)
            assert spare>=0,(stem,variant,spare)
    doc.save(OUT/'PLACEMENT_A4_12pt_TIMES.pdf')


def stage():
    dest=OUT/'integration'
    snapshot=dest/'source_snapshot'
    snapshot.mkdir(parents=True,exist_ok=True)
    external={str(p.relative_to(SOURCE)):plots.sha(p) for p in SOURCE.rglob('*') if p.is_file()}
    baseline=dest/'external_source_sha256.json'
    if baseline.exists():
        assert json.loads(baseline.read_text(encoding='utf-8'))==external, 'External manuscript changed since staging began'
    else:
        plots.dump(baseline,external)
    for name in ['main.tex','references.bib']:
        shutil.copy2(SOURCE/name,snapshot/name)
    for name in ['sections','final_report_figures_20261010_a4/figures']:
        shutil.copytree(SOURCE/name,snapshot/name,dirs_exist_ok=True)
    raw=(snapshot/'main.tex').read_text(encoding='utf-8')
    for profile in ['reference','approved_adjusted','proposed']:
        b=dest/profile
        (b/'fonts').mkdir(parents=True,exist_ok=True)
        for name in ['times.ttf','timesbd.ttf','timesi.ttf','timesbi.ttf']:
            shutil.copy2(Path(r'C:\Windows\Fonts')/name,b/'fonts'/name)
        shutil.copy2(snapshot/'references.bib',b/'references.bib')
        text=raw.replace('[11pt,a4paper','[12pt,a4paper',1).replace('font=small,','font=normalsize,',1)
        text=text.replace(r'\usepackage[T1]{fontenc}'+'\n'+r'\usepackage{lmodern}',
                          r'\usepackage{fontspec}'+'\n'+r'\setmainfont{times.ttf}[Path=fonts/,BoldFont=timesbd.ttf,ItalicFont=timesi.ttf,BoldItalicFont=timesbi.ttf]')
        text=text.replace(r'\input{sections/',r'\input{../source_snapshot/sections/')
        text=text.replace('{final_report_figures_20261010_a4/figures/','{../source_snapshot/final_report_figures_20261010_a4/figures/')
        def figure(stem):
            variant='refined' if profile=='proposed' or (profile=='approved_adjusted' and stem in [F2,F5]) else 'reference'
            p=path_for(stem,variant).relative_to(OUT).as_posix()
            label='fig:pilot-f2' if stem==F2 else 'fig:stage2-'+stem[:5]
            return ('\n\\begin{figure}[!htbp]\n\\centering\n\\includegraphics[width=144mm]{../../'+p+'}\n'
                    '\\caption{'+tex(caption(stem,variant))+'}\n\\label{'+label+'}\n\\end{figure}\n')
        for title,body,stem in [('Model Verification and Numerical Validity',pilot_review.S41,None),
                                ('Reduction Fidelity and Computational Cost',pilot_review.S42,F2),
                                ('Candidate-Space Effects and Ambiguity',None,F5),
                                ('Noise, Leak Strength and Sensor Availability',None,F8),
                                ('Point versus Set Localisation and Inspection Burden',None,F6)]:
            slot='\\section{'+title+'}\n\\placeholder{Content to be drafted.}'
            assert slot in text,title
            replacement='\\section{'+title+'}\n'+body if body else slot
            text=text.replace(slot,replacement+(figure(stem) if stem else ''))
        (b/'main_stage.tex').write_text(text,encoding='utf-8')
        (b/'changes.patch').write_text(''.join(difflib.unified_diff(raw.splitlines(True),text.splitlines(True),
                                    fromfile='external/main.tex',tofile=f'{profile}/main_stage.tex')),encoding='utf-8')
    (dest/'README.md').write_text(
        '# Temporary manuscript placement test\n\nThree profiles share 12 pt Times New Roman body/captions and 144 mm figures. '
        'reference carries approved F2 B/F5 A before minor annotations plus original F8/F6; approved_adjusted '
        'isolates the minor F2/F5 caption/annotation changes; proposed adds the F8/F6 proposals. '
        'Source inputs are copied from the user-confirmed Downloads/ENGSCI700-FInal-Research-Report. '
        'Only staging restores supplied main-7 Section 4.1/4.2 wording and inserts the four figure slots. '
        'Other Results placeholders remain visible; no interpretation paragraphs were invented. '
        'Every edit appears in changes.patch. Other chapter content, source files and final manuscript remain unchanged. '
        'Final paragraph flow and 25-page Introduction-to-Conclusions compliance '
        'are not established by incomplete text.\n',encoding='utf-8')


def compile_all():
    engine=ROOT/'.tmp/figure_pilot_tex/bin/tectonic.exe'
    results={}
    for profile in ['reference','approved_adjusted','proposed']:
        b=OUT/'integration'/profile
        proc=subprocess.run([str(engine),'--keep-logs','--keep-intermediates','main_stage.tex'],cwd=b,
                            capture_output=True,text=True,encoding='utf-8',errors='replace')
        log=proc.stdout+proc.stderr
        (b/'BUILD_LOG.txt').write_text(log,encoding='utf-8')
        results[profile]={'returncode':proc.returncode}
        print(profile,proc.returncode,flush=True)
        if proc.returncode:
            continue
        d=fitz.open(b/'main_stage.pdf')
        record=results[profile]
        record.update(pdf_pages=len(d),figures={},missing_glyphs='Missing character' in log,
                      missing_files='not found' in log.lower(),
                      overfull_warnings=sorted(set(s for s in log.splitlines() if 'Overfull' in s)))
        for i,p in enumerate(d):
            for block in p.get_text('dict')['blocks']:
                if block['type']!=0:
                    continue
                spans=[s for line in block['lines'] for s in line['spans']]
                t=' '.join(unicodedata.normalize('NFKC',' '.join(s['text'] for s in spans)).split())
                match=re.match(r'Figure 4\.([1-4]):',t)
                if not match:
                    continue
                stem=plots.STEMS[int(match[1])-1]
                xs=[x for x in p.get_xobjects() if x[2]==0 and abs((x[3][2]-x[3][0])/PT-144)<.05]
                assert len(xs)==1,(profile,stem,len(xs))
                h=(xs[0][3][3]-xs[0][3][1])/PT
                backgrounds=[item['rect'] for item in p.get_drawings()
                             if abs(item['rect'].width/PT-144)<.05 and abs(item['rect'].height/PT-h)<.05]
                assert len(backgrounds)==1,(profile,stem,len(backgrounds))
                graphic=backgrounds[0]
                # Inline mathematics can split one caption into several PDF
                # text blocks. Measure their union, stopping at the next
                # section heading; these staging slots have no following prose.
                blocks=[item for item in p.get_text('dict')['blocks'] if item['type']==0]
                stop=min([item['bbox'][1] for item in blocks
                          if item['bbox'][1]>block['bbox'][1] and
                          re.match(r'4\.[1-7]\s', ' '.join(s['text'] for line in item['lines'] for s in line['spans']))]
                         +[p.rect.height-20*PT])
                caption_blocks=[item for item in blocks if item['bbox'][1]>=graphic.y1 and item['bbox'][3]<stop]
                bounds=fitz.Rect(caption_blocks[0]['bbox'])
                for item in caption_blocks[1:]:
                    bounds |= fitz.Rect(item['bbox'])
                spans=[s for item in caption_blocks for line in item['lines'] for s in line['spans']]
                cap=bounds.height/PT
                record['figures'][stem]={'pdf_page':i+1,'graphic_height_mm':h,'caption_height_mm':cap,
                                         'graphic_plus_caption_mm':h+cap,
                                         'float_height_including_caption_gap_mm':(bounds.y1-graphic.y0)/PT,
                                         'graphic_bbox_pdf_pt':list(graphic),'caption_bbox_pdf_pt':list(bounds),
                                         'caption_fonts':sorted(set(s['font'] for s in spans)),
                                         'caption_pdf_pt_sizes':sorted(set(round(s['size'],4) for s in spans)),
                                         'caption_Times_pdf_pt_sizes':sorted(set(round(s['size'],4) for s in spans
                                                                                if 'TimesNewRoman' in s['font']))}
                p.get_pixmap(dpi=140).save(str(b/f'figure_page_{i+1:02}.png'))
        record['total_graphic_plus_caption_mm']=sum(r['graphic_plus_caption_mm'] for r in record['figures'].values())
        start=next(i for i,p in enumerate(d) if re.search(r'Chapter\s+4\s+Results',p.get_text()))
        end=next(i for i,p in enumerate(d) if i>start and re.search(r'Chapter\s+5\s+Discussion',p.get_text()))
        excerpt=fitz.open()
        excerpt.insert_pdf(d,from_page=start,to_page=end-1)
        excerpt.save(b/'SECTION4.pdf')
    plots.dump(OUT/'integration/build_results.json',results)


def verify():
    checks={}
    protected=json.loads((OUT/'source/protected_packages_sha256.json').read_text(encoding='utf-8'))
    assert all(plots.sha(ROOT/p)==value for p,value in protected.items())
    checks['protected_package_files_unchanged']=len(protected)
    inputs=json.loads((OUT/'source/inputs.json').read_text(encoding='utf-8'))
    assert all(plots.sha(ROOT/r['path'])==r['sha256'] for r in inputs)
    checks['retained_inputs_verified']=len(inputs)
    external=json.loads((OUT/'integration/external_source_sha256.json').read_text(encoding='utf-8'))
    assert all(plots.sha(SOURCE/p)==value for p,value in external.items())
    checks['external_manuscript_files_unchanged']=len(external)
    for stem in plots.STEMS:
        assert plots.sha(OUT/'source'/f'{stem}.csv')==plots.sha(APPROVED/'source'/f'{stem}.csv')
    checks['all_four_source_csvs_byte_identical']=True
    assert plots.sha(path_for(F2,'refined'))==plots.sha(PREVIOUS/'figures'/f'{F2}_B.pdf')
    checks['approved_F2_B_pdf_byte_identical']=True
    for stem in [F8,F6]:
        pd.testing.assert_frame_equal(pd.read_csv(OUT/'source'/f'{stem}.csv'),
                                      pd.read_csv(OUT/'regenerated_reference/source'/f'{stem}.csv'),check_exact=False,rtol=1e-12,atol=0)
    points=pd.read_csv(OUT/'source/point_interval_ledger.csv')
    for stem in [F8,F6]:
        source=pd.read_csv(OUT/'source'/f'{stem}.csv')
        use=points[points.figure.eq(stem)]
        expected=source[~source.series_id.str.endswith(':support')] if stem==F8 else source
        assert len(use)==len(expected),(stem,len(use),len(expected))
        for sid,group in use.groupby('series_id'):
            src=source[source.series_id.eq(sid)].sort_values('plot_x')
            group=group.sort_values('x')
            for a,b in [('x','plot_x'),('y','plot_y'),('low','ci_low' if stem==F8 else 'band_low'),
                        ('high','ci_high' if stem==F8 else 'band_high')]:
                assert np.allclose(group[a],src[b],rtol=1e-12,atol=0),(stem,sid,a)
        checks[stem+'_points_and_intervals_verified']=len(use)
    # Reconcile tie endpoints, chain x ranges and F5 helper inputs as source rows.
    for file,stems in [('retained_row_ledger.csv',[F8,F6]),('F5_retained_row_ledger.csv',[F5])]:
        ledger=pd.read_csv(OUT/'source'/file)
        for stem in stems:
            source=pd.read_csv(OUT/'source'/f'{stem}.csv')
            frame=ledger if stem==F5 else ledger[ledger.figure.eq(stem)]
            numeric=set(source.select_dtypes(include=np.number).columns)
            for _,row in frame.iterrows():
                found=np.ones(len(source),dtype=bool)
                for col in source.columns:
                    value=row[col]
                    found &= source[col].isna() if pd.isna(value) else (
                        np.isclose(source[col],float(value),rtol=1e-12,atol=0) if col in numeric else source[col].eq(value))
                assert found.any(),(stem,row.to_dict())
    support=pd.read_csv(OUT/'source/snr_support.csv').query("group_kind=='pooled_bin'")
    src=pd.read_csv(OUT/'source'/f'{F8}.csv')
    a=src[src.series_id.eq('a:support')]
    b=src[src.series_id.eq('b:support')]
    assert np.array_equal(a.plot_y,b.plot_y)
    assert np.array_equal(a.plot_y,support.n_trials_per_estimator)
    assert np.array_equal(a.n_sites,support.n_sites)
    assert support.n_trials_per_estimator.sum()==4536
    checks['all_17_shared_noisy_bin_trial_and_site_counts_verified']=True
    claim=json.loads((OUT/'source/primary_claim.json').read_text(encoding='utf-8'))
    h1={method:{k:claim['per_estimator'][method][k] for k in ['macro_difference','ci_low','ci_high']} for method in plots.METHODS}
    checks['formal_H1_values_retained']=h1
    palette={v.lower() for v in plots.P4P.values()}
    for stem in [F5,F8,F6]:
        raw=path_for(stem,'refined').with_suffix('.svg').read_text(encoding='utf-8')
        colors={c.lower() for c in re.findall(r'(?:fill|stroke):\s*(#[0-9a-fA-F]{6})',raw)}
        assert colors<=palette,(stem,colors-palette)
        assert '<image ' not in raw
    checks['new_svg_palette_and_vector_checks_pass']=True
    pdfs=json.loads((OUT/'qa/pdf_checks.json').read_text(encoding='utf-8'))
    assert all(np.isclose(v['width_mm'],144,atol=.01) and v['vector_paths']>0 for v in pdfs.values())
    checks['all_four_figures_144mm_vector_PDFs']=True
    for name in ['TRUE_SIZE_COMPARISON_A3.pdf','GRAYSCALE_PROOF_A3.pdf','PLACEMENT_A4_12pt_TIMES.pdf']:
        proof=fitz.open(OUT/name)
        text=''.join(p.get_text() for p in proof)
        assert all(c not in text for c in ['?','\ufffd','\x00']),name
        assert '∞' in text and 'σ' in text and '→' in text,name
    checks['review_proof_caption_glyphs_verified']=True
    renders=json.loads((OUT/'qa/render_checks.json').read_text(encoding='utf-8'))
    assert all(v['ordinary_text_min_pt']>=8 and not v['text_outside_canvas'] for v in renders['figures'].values())
    assert all(not v['text_bbox_overlaps'] for v in renders['figures'].values())
    checks['minimum_8pt_figure_text_no_clipping_or_text_overlap']=True
    builds=json.loads((OUT/'integration/build_results.json').read_text(encoding='utf-8'))
    assert all(v['returncode']==0 and len(v['figures'])==4 and not v['missing_files'] and not v['missing_glyphs'] for v in builds.values())
    for build in builds.values():
        for f in build['figures'].values():
            assert any('TimesNewRoman' in font for font in f['caption_fonts'])
            # The original SNR formula has a typeset 8 pt subscript; ordinary
            # caption text remains 12 pt in every profile.
            assert np.isclose(max(f['caption_Times_pdf_pt_sizes']),12*72/72.27,atol=.005)
    checks['all_three_12pt_Times_manuscript_builds_pass']=True
    checks['no_simulation_fit_scoring_or_bootstrap_executed']=True
    measurements=[]
    for stem in plots.STEMS:
        a=builds['reference']['figures'][stem]
        b=builds['proposed']['figures'][stem]
        measurements.append(dict(figure=stem,width_mm=144,
                                 reference_graphic_mm=a['graphic_height_mm'],proposed_graphic_mm=b['graphic_height_mm'],
                                 graphic_change_mm=b['graphic_height_mm']-a['graphic_height_mm'],
                                 reference_float_mm=a['float_height_including_caption_gap_mm'],
                                 proposed_float_mm=b['float_height_including_caption_gap_mm'],
                                 float_change_mm=b['float_height_including_caption_gap_mm']-a['float_height_including_caption_gap_mm']))
    pd.DataFrame(measurements).to_csv(OUT/'MEASUREMENTS.csv',index=False)
    plots.dump(OUT/'APPROVAL_STATUS.json',{
        F2:{'decision':'Approved Version B; byte-identical graphic, descriptive min–max caption clarified',
            'pdf_sha256':plots.sha(path_for(F2,'refined'))},
        F5:{'decision':'Approved Version A; minor footer cleanup, formal H1 and paired intervals preserved',
            'pdf_sha256':plots.sha(path_for(F5,'refined'))},
        F8:{'decision':'PROPOSED; STOP for review before final-manuscript replacement',
            'pdf_sha256':plots.sha(path_for(F8,'refined'))},
        F6:{'decision':'PROPOSED; STOP for review before final-manuscript replacement',
            'pdf_sha256':plots.sha(path_for(F6,'refined'))},
        'final_manuscript_modified':False,'experiments_rerun':False})
    plots.dump(OUT/'qa/final_checks.json',checks)
    manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
    manifest.update(final_checks=checks,review_generator={'path':str(Path(__file__).relative_to(ROOT)),'sha256':plots.sha(Path(__file__))},
                    inputs=inputs,protected_packages='source/protected_packages_sha256.json')
    dependencies=[Path(__file__),Path(plots.__file__),Path(plots.pilot.__file__),Path(pilot_review.__file__),
                  APPROVED/'generator/p4p_style.py',ROOT/'docs/FIGURE_GUIDE.md',ROOT/'docs/CORRECTIONS.md']
    manifest['production_dependencies']={str(p.relative_to(ROOT)):plots.sha(p) for p in dependencies}
    reference_pdf=Path(r'C:\Users\User\Downloads\main-7.pdf')
    manifest['external_reference_pdf']={'path':str(reference_pdf),'sha256':plots.sha(reference_pdf)}
    manifest['outputs']={str(p.relative_to(OUT)):plots.sha(p) for p in OUT.rglob('*') if p.is_file() and p.name!='manifest.json'}
    plots.dump(OUT/'manifest.json',manifest)
    assert all(plots.sha(OUT/p)==value for p,value in manifest['outputs'].items())
    print(json.dumps(checks,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['prepare','compile','verify'])
    mode=parser.parse_args().mode
    if mode=='prepare':
        export_reviews()
        stage()
    elif mode=='compile':
        compile_all()
    else:
        verify()
