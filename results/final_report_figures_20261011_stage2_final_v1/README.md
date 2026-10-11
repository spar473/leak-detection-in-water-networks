# Final Section 4 figure suite

The accepted stage-2 figures with the user's final targeted corrections.
F2 B and F5 A graphics/captions are unchanged. F8 separates the final noisy
interval from noiseless observations. F6 retains all five pool encodings and
qualifications on a shorter canvas. No live manuscript edits, experiments,
statistical recalculations, commits or pushes were made.

- [Final four-figure register](FIGURE_REGISTER.md): file paths, full captions,
  input hashes, provenance and verification status; [JSON](FIGURE_REGISTER.json).
- [Exact measurements](MEASUREMENTS.csv) and [placement/page-budget report](PLACEMENT_REPORT.md).
- [True-size comparison](TRUE_SIZE_COMPARISON_A3.pdf) and
  [grayscale proof](GRAYSCALE_PROOF_A3.pdf): accepted stage 2 left, corrected
  suite right. Print A3 landscape at **100%**, without fit-to-page.
- [A4 placement sheets](PLACEMENT_A4_12pt_TIMES.pdf) and
  [temporary Section 4 build](integration/proposed/SECTION4.pdf), with 12 pt
  Times New Roman body/captions and 144 mm figures.
- [Captions](CAPTIONS.md), [verification](qa/final_checks.json),
  [manifest](manifest.json) and [freeze record](FREEZE.json).

Production PDF/SVG/PNG files are in `figures/`; plotted data and retained
metadata are in `source/`. Prior packages remain byte-preserved. The new
`scripts/visual_reports/finalize_section4_figures.py` entry point reuses the
existing stage-2 render/review code, adjusting only text and placement before
export. The script refuses further mutation after this package is frozen.
Further corrections require a fresh version. Live manuscript integration
remains withheld.
