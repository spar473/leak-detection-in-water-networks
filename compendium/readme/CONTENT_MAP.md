# Compendium Content Map

## 00_READ_ME

Navigation, archive policy, authorship boundary, build receipt, full included
file manifest, and explicit omission ledger.

## 01_Project_Administration

Canvas requirement coverage, the team/contribution statement, contribution
record, and final submission checklist. This is one joint team archive; it does
not create separate student compendium folders.

## 02_Project_Records_and_Research

Project guides, chronological research log, corrections, the compiled meeting
notes and the curated seven-page meeting extract, validation contracts,
repository-maintenance decisions, archived protocols, closeouts, and source
audits. Start with:

- `docs/PROJECT_GUIDE.md`
- `docs/RESEARCH_LOG.md`
- `docs/VALIDATION_CONTRACTS.md`
- `docs/CORRECTIONS.md`
- `docs/COMPLETE_DOCUMENTATION.md`

The compiled project meeting notes are in `Curated_Records/meetings/joint/`
with a provenance note and hash.

The supplied 224-page portfolio PDF is intentionally excluded. Its documented
meeting material is limited to source pages 5-6 and 74-78 and is stored under
`Curated_Records/meetings/tpil529/` with hashes and selection notes.

## 03_Reports_Portfolio_and_Figures

Mid-year report sources and exports, report-support documents, final report
figure code and outputs, poster/portfolio material, and retained report
development audits. Generated figures remain paired with their source tables,
captions, and manifests wherever present.

- `Report_Figure_Packages/` holds the report figure and report-support result
  packages (`final/`, `final_report_figures_*`, `report_support_20260928/`),
  included in full. In the repository they sit under `results/`; they are
  presented here with the other report material, and `FILE_MANIFEST.csv` records
  each file's original repository path.
- `Report_Development_Archive/` holds historical report working records (Chapter
  3 compression plan, section source audits, evidence extracts). Its `README.md`
  maps the former repository-root paths cited by older provenance records to
  their current locations.

## 04_Source_Code_and_Tests

Forward and inverse implementations, maintained scripts, packaged localisation
extension, automated tests, dependency files, and CI/tool configuration.

## 05_Input_Data_and_Network_Models

Current canonical data, network JSON/CSV files, sensor and candidate lists,
scenario inputs, GIS-derived provenance, the Parent/Exact/Map network-design
packages, crosswalks, and dataset cards. Public GIS geometry is contextual; it
is not a field-calibrated digital twin.

## 06_Experimental_Data_and_Results

Current, representation, candidate-density, and other primary result packages
are included in full subject to the hard archive budget; the report figure and
report-support packages are in section 03. For the
largest historical workstreams, the archive retains their indexes, manifests,
protocols, summaries, tables, and figures while omitting bulky duplicate or
regenerable raw arrays. Every excluded tracked file is listed in
`00_READ_ME/OMITTED_FILES.csv`.

## Evidence classes

- **Primary/current:** data and results used for current report claims.
- **Frozen:** preregistered or hash-protected evidence that must not be edited.
- **Historical/superseded:** retained to show failed approaches, corrections,
  or earlier interpretations; not a current claim authority.
- **Diagnostic/oracle:** useful for understanding limits but not deployable
  evidence.
- **Omitted from ZIP:** still tracked in GitHub, but excluded for size or
  duplication. The omission ledger records why.

## Physical-equipment applicability

No physical test rig, physical sensor, equipment serial number, laboratory
calibration certificate, material lot, CAD assembly, or field media was used.
The research setup is fully computational. Software versions, hashes, seeds,
solver tolerances, synthetic sensor layouts, numerical validation gates, and
dataset manifests are the applicable setup/calibration records.
