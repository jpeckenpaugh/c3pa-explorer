<p align="center">
  <a href="https://www.livive.net/">
    <img src="docs/assets/livive-banner.png" alt="Livive — interactive portfolio of games, AI/ML, vision, language, and dev tools" width="100%">
  </a>
</p>

# c3pa-explorer

An in-browser explorer for the C3PA dataset — 400 expert-annotated CCPA/CPRA
privacy policies — with verbatim source spans, deterministic derived text units,
auditable annotation alignment, and audit-ready export slices.

[![CI and Deploy to Pages](https://github.com/jpeckenpaugh/c3pa-explorer/actions/workflows/pages.yml/badge.svg)](https://github.com/jpeckenpaugh/c3pa-explorer/actions/workflows/pages.yml)
[![Live demo](https://img.shields.io/badge/demo-c3pa.livive.net-blue.svg)](https://c3pa.livive.net/)

**▶ [Explore in the browser](https://c3pa.livive.net/)** — browse all 400
policies, inspect annotation provenance, and slice the corpus with no backend.

<p align="center">
  <a href="https://c3pa.livive.net/">
    <img src="demos/latest/demo.gif" alt="30-second C3PA Explorer demo: dashboard, snapshot audit, document browser, annotation provenance, and export slicer" width="100%">
  </a>
</p>
<p align="center"><sub>30-second demo · <a href="https://c3pa.livive.net/">Explore live</a> · <a href="https://www.livive.net/p/c3pa-explorer/">Livive project page</a></sub></p>

## What it is

- **Two data layers.** Inspect verbatim policy documents and 45,121 annotator
  spans, or 121,287 deterministically extracted sentences and fragments with
  exact annotation-to-unit alignment.
- **Two runtimes, one schema.** FastAPI over SQLite for local analysis, or a
  fully client-side sql.js/WASM edition on GitHub Pages with no backend.
- **Hash-verified snapshots.** The browser loads a published snapshot whose
  SHA-256 envelope and DB hashes are checked before any query runs.
- **Auditable by design.** Every derived row keeps `source_html`, `source_csv`,
  crawl provenance, and the 3-tier alignment strategy that produced it.
- **Filter and export.** Narrow by label, unit kind, fragment type, annotator,
  confidence, subset, or text; download a timestamped ZIP slice from the
  FastAPI edition.

## Quick start

FastAPI edition (local backend + SPA):

```sh
./scripts/install.sh
./scripts/run.sh          # http://localhost:8765
```

Browser-only static edition:

```sh
python3 tools/serve.py    # http://127.0.0.1:8011
```

Run the test suite (Python API, JS unit, parity, snapshot, and export tests):

```sh
./scripts/tests.sh
```

For the dataset-free CI-equivalent fixture path (no 400-document rebuild):

```sh
./scripts/install.sh --fixture   # lockfile deps + deterministic fixture DB
make test-fixture                # or: PYTHON=.venv/bin/python ./scripts/tests.sh
```

The fixture profile (`tests/fixture-profile.json`) records the DB path, docs per
subset and snapshot archive/hash; see
[docs/development.md](docs/development.md#tests).

For Docker, environment variables, and the full test matrix, see
[docs/development.md](docs/development.md).

## Documentation

| Doc | Contents |
| --- | --- |
| [Overview](docs/overview.md) | data layers, runtimes, what you can do, scope |
| [Development](docs/development.md) | setup, tests, Docker/Make, env vars, CI |
| [Snapshot & trust model](docs/snapshot.md) | published snapshot, hashes, rebuild/verification |
| [Extraction logic](docs/extraction_logic.md) | deterministic HTML → text units, 3-tier alignment |
| [Export API](docs/export_api.md) | export fields, splits, ZIP layout |

## Project layout

```
backend/                    FastAPI app, ingest/extract/export pipeline
frontend/                   SPA (browser + FastAPI modes), sql.js engine
docs/                       documentation and README assets
scripts/                    install/run/test entry points, snapshot tooling
tools/                      site builder, static server, helpers
tests/                      backend, JS, parity, and export test suites
demos/                      showcase demo media and screenshots
snapshots/                  published snapshot registry + canonical artifacts
docker/                     Dockerfile and compose configuration
c3pa-sentence-label-parser/ optional submodule for dataset/parser rebuilds
```

## License

This repository does not currently include a standalone `LICENSE` file. The
C3PA dataset and its annotations remain subject to the
[C3PA dataset](https://github.com/MaazBinMusa/C3PA_Dataset) terms; cite the paper
if you use derived data:

> Musa, M. B., Winston, S. M., Allen, G., Schiller, J., Moore, K., Quick, S.,
> Melvin, J., Srinivasan, P., Diamantis, M. E., Nithyanand, R. (2024). *C3PA: An
> Open Dataset of Expert-Annotated and Regulation-Aware Privacy Policies to
> Enable Scalable Regulatory Compliance Audits.* EMNLP 2024.

-----

[![Mapped by AI-Atlas](https://getaiatlas.com/api/badge/jpeckenpaugh/c3pa-explorer)](https://getaiatlas.com/projects/jpeckenpaugh/c3pa-explorer)
