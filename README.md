# C3PA Explorer

[![LIVIVE - interactive project showcase](docs/assets/livive-banner-728x90.svg)](https://www.livive.net/#project=c3pa-explorer)

**Live demo:** [c3pa.livive.net](https://c3pa.livive.net/) · **Project page:** [livive.net / C3PA Explorer](https://www.livive.net/#project=c3pa-explorer) · **GitHub Pages:** [jpeckenpaugh.github.io/c3pa-explorer](https://jpeckenpaugh.github.io/c3pa-explorer/)

<a href="https://c3pa.livive.net/">
  <video src="https://raw.githubusercontent.com/jpeckenpaugh/c3pa-explorer/main/demos/latest/demo.webm" controls muted loop playsinline width="728" poster="https://raw.githubusercontent.com/jpeckenpaugh/c3pa-explorer/main/demos/latest/thumb.webp"></video>
</a>

*30s showcase demo (hosted in this repo). Click the video or use the [live interactive demo](https://c3pa.livive.net/).*

[![CI and Deploy to Pages](https://github.com/jpeckenpaugh/c3pa-explorer/actions/workflows/pages.yml/badge.svg)](https://github.com/jpeckenpaugh/c3pa-explorer/actions/workflows/pages.yml)

A proof-of-concept web app for exploring the [C3PA Dataset](https://github.com/MaazBinMusa/C3PA_Dataset)
(400 expert-annotated privacy policies, CCPA/CPRA) at both the **source** level
(verbatim annotator spans) and the **derived** level (deterministically
re-extracted text units).

CI (`.github/workflows/pages.yml`, "CI and Deploy to Pages") runs the scripted
test suite on pull requests and pushes (Python 3.10 + 3.12, Node 20) against a
deterministic fixture DB. On pull requests it performs a HEAD check of the
canonical snapshot URL; on non-PR runs it performs a full hash/byte check.
Pushes to `main` deploy GitHub Pages only after the `test` job passes. The badge
above reflects live workflow status.

One repo, two runtimes:

- **FastAPI edition** — the full app with a Python backend over a normalized
  SQLite database (`backend/` + `frontend/`).
- **Browser edition** — the same SPA running entirely in the browser on
  [sql.js](https://sql.js.org/en/) (SQLite → WebAssembly) against a prebuilt,
  hash-verified snapshot. This is what GitHub Pages serves at
  **https://jpeckenpaugh.github.io/c3pa-explorer/**.

Both editions share the SPA and the same SQLite schema. The browser edition
simply swaps the network API for an in-page sql.js worker that reproduces the
same JSON shapes.

## Two data layers

**SOURCE** — verbatim from the C3PA repo: 400 documents (HTML + crawl metadata)
and 45,121 annotator spans (`ra1`–`ra6`, `Text`, `Label`).

**DERIVED** — produced by `backend/extract.py`, a fully deterministic, rule-based
pipeline (no trained models):

```
HTML
  -> DOM structural pass     drop chrome: nav/header/footer/menu/cookie/chat/...
  -> leaf text blocks        paragraphs; <ul>/<ol> join the text flow
  -> lead-in + list merge    a block ending ":" joins a following list
  -> rule-based splitter     abbreviation/initial/decimal/URL/email guards
  -> unit classifier         complete-thought sentencehood + typed fragments
  -> 3-tier annotation re-alignment   (annotation_in_sentence /
                              sentence_in_annotation_paragraph / partial_overlap)
```

Units are `sentence` or `fragment`; fragment types include `heading`,
`list_item`, `lead_in`, `short`, `nav`, `phone`, `email`, `url`, `copyright`,
`other`. Label categories apply to **sentences only**: `single_label`,
`multi_label`, `unlabeled` (measurement-relative — not a verified negative;
positive-unlabeled caution). Fragments carry a distinct `not-eligible` state
by design. See the rationale comment in `backend/extract.py:classify_unit`.

Every row keeps provenance (`source_html`, `source_csv`, `crawl_path`); the
`alignment` table records the exact annotation→unit mapping for auditable
labels. The full extraction rules and rationale are in
[docs/extraction_logic.md](docs/extraction_logic.md).

## What you can do

- **Dashboard** — corpus stats, label distribution, fragment sub-types, annotator coverage.
- **Documents** — browse/search all 400 policies (DB/WS subsets, URLs).
- **Document detail** — three tabs: *Source* (verbatim spans + alignment status),
  *Sentences*, and *Fragments*. Click any unit to see exactly which annotations
  support it and via which alignment strategy.
- **Unit explorer** — filter a slice (label subset, unit kind, fragment type,
  label category, subset, min annotators, high-confidence, full-text) then
  **export** as a timestamped ZIP archive with partition files
  (`train_*`/`eval_*`/`test_*` or `data_*`) and `meta.json` (FastAPI edition).

## Repo layout

```text
.
├── backend/                  # FastAPI app + ingest/extract/export pipeline
├── frontend/                 # SPA (browser + FastAPI modes) incl. sql.js engine
├── docs/                     # extraction logic, export API, README assets
├── scripts/                  # local entry scripts + snapshot/notebook utilities
├── tools/                    # site builder, static server, test-runner helper
├── tests/                    # automated tests + fixture/support files
├── notebooks/                # Colab notebook for rebuilding the snapshot DB
├── demos/                    # showcase demo media (README/video assets)
├── snapshots/                # published snapshot registry + canonical artifacts
├── .github/workflows/        # CI + Pages workflow
├── Dockerfile                # container image (fixture DB baked in)
├── docker-compose.yml        # app/test compose services
├── Makefile                  # local + Docker convenience targets
└── requirements.txt          # pinned Python dependencies
```

| Path | Contents |
| :--- | :--- |
| `backend/` | FastAPI app (`api/`, `services/`, `schemas/`, `core/`) and data pipeline (`db.py`, `extract.py`, `ingest.py`, `export.py`). |
| `frontend/` | The single SPA (Bootstrap 5, no build step) used by both runtimes; includes `sqljs/` WASM worker/bridge/query ports. |
| `docs/` | Project docs: [extraction logic](docs/extraction_logic.md), [export API](docs/export_api.md), and README assets. |
| `scripts/` | `install.sh`/`run.sh`/`tests.sh`/`parse.sh` plus snapshot packaging/verification and notebook tooling. |
| `tools/` | `build_site.py` (assembles `site/`), `serve.py` (local static browser-edition server), test-runner helper. |
| `tests/` | 9 automated test files (8 JS + 1 Python) + 2 test-support scripts + 1 manifest (`fixtures.manifest.json`). |
| `snapshots/` | Published snapshot registry (`builds.json`) and canonical snapshot artifacts (`.tar.gz` + `meta_*.md`). |
| `.github/workflows/pages.yml` | CI matrix + snapshot verification; deploys Pages on `main` after tests pass. |
| `Dockerfile`, `docker-compose.yml`, `.dockerignore` | Self-contained container demo/test environment (fixture DB baked in; full DB can be mounted). |
| `Makefile` | Convenience wrappers for local and Docker workflows. |
| `c3pa-sentence-label-parser/` | Git submodule (C3PA dataset/parser source) for full DB rebuilds only. |

## Two engines, one frontend

The SPA defaults to the **sql.js (WASM) engine**: on load it auto-loads the
latest hash-verified snapshot (or restores the one cached in your browser) and runs
every query in a Web Worker — no server, no network calls after the snapshot
download. A **DB icon** in the top nav opens a modal that shows snapshot
details (schema version, dataset commit, hashes, integrity, row counts) and can
switch the engine to a **FastAPI backend** — same origin, or a remote origin
such as `http://localhost:8765` — for users who prefer a Python backend.
The switch is persisted per-browser; the single swap point is
`frontend/js/core/api.js`.

## Prerequisites / environment

- **Python 3.10–3.12** (matches the CI matrix). `install.sh` prefers `python3.12`, then `python3`.
- **Node 20** for the JS test runner (`node --test`), matching CI.
- **Git**. The `c3pa-sentence-label-parser/` dataset submodule is optional and only needed to rebuild the DB from source.

Environment variables used by the scripts/app:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `PYTHON` | `.venv/bin/python` (`tests.sh`) | Python interpreter used by the test script |
| `C3PA_DB_PATH` | `data/explorer.db` | SQLite DB path used by the backend/tests |
| `PORT` | `8765` | FastAPI listen port (`run.sh` / `backend.main`) |

Fast/CI-equivalent local test path (no dataset download, no full 400-document build): build the deterministic fixture DB and run the suite against it (see [Testing](#testing)).

## Quickstart

### FastAPI edition (full backend)

```bash
# Clone with the dataset submodule (only needed to rebuild the DB from source)
git clone --recurse-submodules https://github.com/jpeckenpaugh/c3pa-explorer.git

./install.sh     # creates .venv, installs deps, builds data/explorer.db
./run.sh         # http://localhost:8765  (interactive API docs at /docs)
./tests.sh       # backend + frontend + browser-edition parity suite
```

The submodule is **optional**: `backend.ingest` clones the C3PA dataset itself
if the dataset dir is missing, and the Colab notebook (`notebooks/`) does the
same on Google's servers. Cloners who only want the browser edition can skip it.

### Browser edition

Option A — the live demo (no local anything): **https://jpeckenpaugh.github.io/c3pa-explorer/**

Option B — locally, served statically:

```bash
python3 tools/serve.py      # http://127.0.0.1:8011
```

On load the app auto-loads the published snapshot (`snapshots/builds.json` +
`snapshots/c3pa-db_v0.1_663586da.tar.gz` on the same origin); you can also pick
a local snapshot file or a notebook-built `explorer.db` via the file picker, or
point the DB icon at a FastAPI backend.

### Make / Docker

Make targets are convenience wrappers; the existing scripts (`install.sh`, `run.sh`, `tests.sh`, etc.) keep working.

```bash
make install        # local venv + deps
make run            # run FastAPI locally (./run.sh)
make test           # local scripted suite (./tests.sh)
make fixture-db     # build deterministic fixture DB at data/explorer.db
make test-fixture   # fixture-backed local suite (CI-equivalent data path)
```

Docker provides a self-contained runtime/test environment (Python 3.12-slim + Node 20, non-root user, default CMD serves FastAPI on port 8765 with no reload). The image bakes a deterministic fixture DB for immediate demo use (10 documents: 5 per subset). To use a full local DB instead, mount `./data` and/or set `C3PA_DB_PATH` (the compose `app` service mounts `./data:/app/data` and sets `C3PA_DB_PATH=/app/data/explorer.db`).

```bash
make docker-build   # or: docker compose build
make docker-up      # start app at http://localhost:8765
make docker-down    # stop
make docker-run     # one-shot container (ephemeral baked fixture DB)
make docker-test    # run fixture-backed suite in container (compose test profile)
make docker-shell   # shell in app container
```

Equivalent compose commands: `docker compose up --build` (app), `docker compose run --rm --profile test test` (fixture-backed suite). The `test` service runs with `PYTHON=python3` and `C3PA_DB_PATH=/app/data/explorer.db`.

## Snapshot trust model

The snapshot archive `c3pa-db_v0.1_<db8>.tar.gz` contains `explorer.db` +
`meta_*.md`. Its **envelope hash** (the tar.gz itself) and the inner **db hash**
are both recorded in `snapshots/builds.json` under `file` / `envelope_hash` /
`db_sha256`. This is SHA-256 verification, not a cryptographic signature: the
app verifies any snapshot it loads against the recorded values, so a snapshot
that matches a published build imports as *known good*.

The canonical download URL is
`https://raw.githubusercontent.com/jpeckenpaugh/c3pa-explorer/main/snapshots/c3pa-db_v0.1_663586da.tar.gz`
(also recorded as `canonical_url` in `snapshots/meta_663586da.md`). Verify it with:

```bash
python3 scripts/verify_snapshot.py --mode head   # HTTP 200 only (PR CI)
python3 scripts/verify_snapshot.py --mode full   # download + envelope/db hashes
```

CI runs the HEAD check on pull requests and the full hash check on `main`
pushes and the weekly schedule.

Rebuilding a snapshot:

```bash
# 1) build the DB (needs the dataset)
.venv/bin/python -m backend.ingest
# 2) package it (zip -> tar.gz + meta + builds.json registry)
.venv/bin/python scripts/package_snapshot.py --zip explorer.zip --out-dir snapshots --builds snapshots/builds.json
```

## Rebuilding the site

`site/` is a build output, not a committed folder. Regenerate it whenever you
want to preview the exact deployable locally:

```bash
python3 tools/build_site.py    # stages frontend + snapshots into site/
```

`.github/workflows/pages.yml` is the only workflow. Pull requests and pushes run
the `test` job (Python 3.10 + 3.12, Node 20): it installs
`requirements.txt`, builds a deterministic fixture DB (`python
tests/make_fixture_db.py --out data/explorer.db`), verifies the canonical
snapshot URL (HEAD check on PRs; full hash/byte check on non-PR runs), then runs
`./tests.sh` with `C3PA_DB_PATH=data/explorer.db` and `PYTHON=python`. On push
to `main`, the `deploy` job runs only after `test` passes and assembles `site/`
fresh from the repo before publishing to GitHub Pages. No regeneration
discipline is required, and no drift is possible because `site/` is never a
second source of truth.

## Testing

Full scripted `./tests.sh` suite (fixture-backed / CI-equivalent).

Local one-command path (builds the full DB, keeps the original experience):

```bash
./install.sh
./tests.sh
```

Fast local/CI-equivalent path (no dataset, no 400-document build; Python deps
still required via `pip install -r requirements.txt`):

```bash
python3 tests/make_fixture_db.py --out data/explorer.db
C3PA_DB_PATH=data/explorer.db PYTHON=python3 ./tests.sh
```

`make_fixture_db.py` deterministically extracts the first 5 documents from each
subset of the checked-in canonical snapshot, so the suite is self-contained and
offline. `tests.sh` uses `.venv/bin/python` by default and honors `PYTHON=...`;
all Python and parity tests read `data/explorer.db` unless `C3PA_DB_PATH` points
elsewhere. In CI a missing fixture DB fails loudly instead of skipping parity.

The suite (in order, fail-fast) covers:

- Python backend API tests (`python -m unittest discover -s tests -p "test_*.py" -v`, `tests/test_api.py`)
- Colab notebook source-sync check (`scripts/check_notebook_sync.py`)
- FastAPI fixture generation for parity (`tests/gen_fastapi_fixtures.py`)
- JS frontend unit tests (Node native runner, `tests/frontend/*.test.js`)
- JS browser tests: FastAPI↔sql.js JSON parity, bridge/URL parsing, snapshot archive, published-snapshot, and export ports (`tests/jbrowser_*.test.js`)

Test-count note (repo files): 9 automated test files (8 JS + 1 Python) + 2 test-support scripts (`tests/gen_fastapi_fixtures.py`, `tests/make_fixture_db.py`) + 1 manifest (`tests/fixtures.manifest.json`) = 12 files under `tests/`. The notebook sync check is run by the suite but is a script outside `tests/`.

## API (FastAPI edition)

- `GET /api/stats`, `GET /api/labels`, `GET /api/fragment-types`
- `GET /api/documents[?subset=&q=&limit=&offset=]`, `/api/documents/{doc_id}`,
  `/api/documents/{doc_id}/rendered`, `/api/documents/{doc_id}/annotations`, `/html`
- `GET /api/units[?subset=&doc_id=&category=&unit_kind=&fragment_type=&labels=&min_annotators=&high_confidence=&q=&limit=&offset=]`
- `GET /api/annotations[?doc_id=&ranumb=&label=&status=&limit=&offset=]`
- `GET /api/alignment?unit_id=`
- `GET /api/export?format=&split=&...` — timestamped ZIP with partition files
- `GET /api/search?q=` — global multi-entity search

See [docs/export_api.md](docs/export_api.md) for the export field, split, and
ZIP layout reference. Interactive docs at `http://localhost:8765/docs`.

## Limitations / scope

- **Rule-based extraction has known edge cases.** The deterministic pipeline is intentionally auditable but not perfect; see [docs/extraction_logic.md](docs/extraction_logic.md).
- **C3PA-specific coupling.** The schema, ingestion, and labels are tailored to the C3PA dataset/annotation shape.
- **Derived labels are measurement-relative.** `unlabeled` means no aligned annotator label was observed by this pipeline; it is not a verified negative. Fragments are `not-eligible` by design. See extraction/export caveats.
- **Browser edition is client-side.** It runs on sql.js/WASM in the browser, so very large snapshots may be limited by device/browser memory and performance (the published C3PA snapshot is manageable).
- **CI is fixture-backed.** CI runs the scripted suite against a deterministic 10-document fixture DB (5 docs per subset), not a full 400-document ingest.
- **Dependency pinning is partial.** Python dependencies are pinned at the top level in `requirements.txt`, but transitive dependencies may still drift without a lockfile.

## License / credit

Code is open source. Data and annotations remain under the C3PA dataset's terms;
cite the C3PA paper (EMNLP 2024) if you use derived data:

> Musa, M. B., Winston, S. M., Allen, G., Schiller, J., Moore, K., Quick, S., Melvin, J., Srinivasan, P., Diamantis, M. E., Nithyanand, R. (2024). *C3PA: An Open Dataset of Expert-Annotated and Regulation-Aware Privacy Policies to Enable Scalable Regulatory Compliance Audits.* EMNLP 2024.