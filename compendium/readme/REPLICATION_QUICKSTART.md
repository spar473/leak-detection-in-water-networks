# Replication Quick Start

## Supported environments

Use CPython 3.12. The full test/external-validation environment and the
benchmark-reproduction environment are intentionally separate because retained
evidence shows parameter selections can change across numerical dependency
sets.

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements-external-validation.lock.txt
python -m pip install -r requirements-dev.txt
```

Create a separate benchmark environment when reproducing benchmark selections:

```bash
python -m venv <benchmark-environment>
<benchmark-python> -m pip install -r requirements-lock.txt
```

Do not layer the external-validation lock over the benchmark lock.

## Verify before rerunning experiments

```bash
python -m pytest
python -m ruff check .
git diff --check
```

Known environment- or retained-evidence-dependent failures are documented in
`docs/REPRODUCTION.md`. Do not change frozen expectations merely to make a live
run pass.

## Safe execution order

1. Select or generate a network in a new directory.
2. Record network, sensor, candidate, demand, leak, seed, and measurement-mode
   assumptions.
3. Compute or validate the sensitivity matrix and metadata hashes.
4. Freeze training/calibration/test roles before selecting parameters.
5. Run inverse experiments into a new result directory, retaining failures in
   denominators.
6. Generate derived tables and figures beside the result package.
7. Update narrative documentation only after checking machine-readable data.

Print the maintained baseline command map without writing outputs:

```bash
python scripts/reproduce_current_baseline.py
```

For exact workstream commands, expected nonzero exits, environment pins, and
frozen output rules, use `docs/REPRODUCTION.md`. It is the command authority;
this page is only the entry point.

## Computational setup in place of laboratory equipment

The experiment setup is captured by:

- `pyproject.toml` and the root requirements/lock files;
- network and scenario `metadata.json` files;
- ordered `sensor_nodes.csv` and candidate tables;
- sensitivity matrix metadata and hashes;
- preregistration/protocol hashes;
- result manifests, failure ledgers, and command histories;
- Git commit and file SHA-256 values in the generated compendium manifests.

## Reproducing figures

Figure builders must consume retained source CSV/JSON/NPY data. Do not digitise
values from rendered images. The shared design and QA standard is
`docs/FIGURE_GUIDE.md`; result-specific manifests and captions remain beside
their figures.

## Large omitted raw evidence

The Canvas archive is deliberately curated below 2 GB. Consult
`00_READ_ME/OMITTED_FILES.csv` for every tracked file not included. Rehydrate
those files from the Git commit in `00_READ_ME/BUILD_REPORT.md` before attempting
a full raw-evidence audit. Git LFS payloads are excluded because they total more
than the complete Canvas allowance; pointer text is never included as a
substitute for scientific data.
