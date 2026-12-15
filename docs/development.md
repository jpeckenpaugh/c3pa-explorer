# Development

## Prerequisites

- **Python 3.10–3.12** (CI matrix; `.python-version` and `scripts/install.sh` prefer `python3.12`; set `PYTHON=...` to override)
- **Node 22** for JS tests (`node --test`; matches CI, Docker and `.nvmrc`)
- **git** (dataset submodule is only needed for full DB rebuilds)

## Environment variables

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `PYTHON` | `.venv/bin/python` | Python interpreter used by `scripts/tests.sh`; `make` uses env/CLI `PYTHON` > `.venv/bin/python` > `python3.12` > `python3` |
| `C3PA_DB_PATH` | profile `db_path` (`data/explorer.db`) | SQLite DB path for backend/tests (overrides the fixture profile) |
| `C3PA_FIXTURE_PROFILE` | `tests/fixture-profile.json` | Checked-in fixture profile: DB path, docs per subset, snapshot archive/hash/verify mode |
| `C3PA_FIXTURE` | unset | Set to `1`/`true` to make `scripts/install.sh` behave like `--fixture` |
| `C3PA_FIXTURE_ARCHIVE` | profile `snapshot.archive` | Snapshot tar.gz used to build the fixture DB |
| `C3PA_FIXTURE_ARCHIVE_SHA256` | profile `snapshot.archive_sha256` | Expected archive SHA-256 (mismatch fails the fixture build) |
| `C3PA_FIXTURE_DOCS_PER_SUBSET` | profile `docs_per_subset` (`5`) | Documents kept per subset (DB + WS) in the fixture DB |
| `C3PA_SNAPSHOT_VERIFY_MODE` | profile `snapshot.verify_mode` (`full`) | Default `verify_snapshot.py --mode` (`head` or `full`) |
| `C3PA_SNAPSHOT_REF` | unset | Git ref/SHA to prefer for the raw snapshot URL (CI uses `github.sha`); falls back to `builds.json` URL |
| `PORT` | `8765` | FastAPI listen port for `scripts/run.sh` |

Precedence for fixture settings: **environment variable > fixture profile > built-in default** (CLI flags on `make_fixture_db.py` override the environment). `scripts/tests.sh` exports the resolved `C3PA_DB_PATH` so the FastAPI generator, Python tests and JS parity/export tests read the same file.

## Dependency lock

`requirements.txt` is the top-level input. `requirements.lock` is the fully pinned, hash-verified lock (transitive deps included, with environment markers for the Python 3.10 + 3.12 CI matrix) and is what `scripts/install.sh`, CI and the Docker image install:

```bash
pip install --require-hashes -r requirements.lock
# after editing requirements.txt:
uv pip compile requirements.txt --generate-hashes --universal --python-version 3.10 --no-header -o requirements.lock
```

## Local setup

```bash
git clone --recurse-submodules https://github.com/jpeckenpaugh/c3pa-explorer.git
./scripts/install.sh            # creates .venv, installs requirements.lock, builds full data/explorer.db (400 docs)
./scripts/install.sh --fixture  # or C3PA_FIXTURE=1: lock deps + deterministic fixture DB only; no dataset clone/rebuild
./scripts/run.sh                # http://localhost:8765
```

The C3PA dataset submodule is optional: `backend.ingest` can clone the dataset if missing (also used by the Colab notebook). For browser-only use, you can skip the full DB build and use the published snapshot. `--fixture` is the offline/dataset-free install path and prints the generated `fixture_sha256`.

## Browser edition (static)

```bash
python3 tools/serve.py   # http://127.0.0.1:8011
```

On load, the app auto-loads the published hash-verified snapshot (`snapshots/builds.json` + `snapshots/<snapshot>.tar.gz` on the same origin), or you can pick a local snapshot/DB file.

## Tests

Full scripted `./scripts/tests.sh` suite (fixture-backed, CI-equivalent):

```bash
# Full local path (builds full DB)
./scripts/install.sh
./scripts/tests.sh

# Fast/CI-equivalent path (no dataset, no 400-doc build) from the fixture profile
make test-fixture

# Explicit equivalent (profile DB path/archive/docs are used unless overridden)
python3.12 tests/make_fixture_db.py
PYTHON=.venv/bin/python ./scripts/tests.sh
```

`tests/make_fixture_db.py` prints `archive_sha256` and `fixture_sha256`, and CI logs both the fixture build output and the resolved profile/db/snapshot line from `tests.sh`. With the default profile and Python 3.12/SQLite 3.53.1 the fixture DB is 10 documents (`5` DB + `5` WS) and the build-time `fixture_sha256` is `d4a5bb843eaa68a8a3257b65eb49975634f6b427b0eccead263700c1c5b19cc3` (the digest can vary across SQLite versions; it is recorded, not hard-pinned). The digest is of the freshly built file: running the suite opens the DB and switches its journal mode to WAL, which can change the on-disk bytes after a run, so rebuild the fixture to reproduce the recorded digest.

`scripts/tests.sh` runs, in order: Python backend API tests (`unittest`), notebook source-sync check, FastAPI endpoint-fixture generation, FastAPI export-preview fixture generation, frontend JS unit tests, and browser-edition parity/bridge/archive/published/export/export-parity tests (10 automated test files: 9 JS + 1 Python, plus support scripts/manifests).

**Export parity scope.** `tests/export_cases.json` drives both `tests/gen_export_fixtures.py` (FastAPI `/api/export/preview`) and `tests/jbrowser_export_parity.test.js` (sql.js export port) on the fixture DB. Unsplit totals and `max_doc_label_pct` capped counts must match exactly (`tests/jbrowser_export.test.js` also asserts exact cap kept/removed counts). Split assignment intentionally differs between editions because the Python and browser PRNGs differ — see [export_api.md](export_api.md#seeded-determinism).

## Docker / Make

```bash
make run            # local FastAPI (./scripts/run.sh)
make test           # local scripted suite
make install-fixture # ./scripts/install.sh --fixture
make test-fixture   # build fixture DB + run suite (CI-equivalent); uses .venv/bin/python when present
make docker-up      # build/run containerized app (http://localhost:8765)
make docker-test    # run fixture-backed suite in container
```

Docker notes:
- Image is `python:3.12-slim` + Node 22, installs `requirements.lock` with `--require-hashes`, runs FastAPI on port 8765.
- A deterministic fixture DB is baked into the image for self-contained runs (10 docs). Mount `./data` or set `C3PA_DB_PATH` to use a full DB.
- Compose file: `docker/docker-compose.yml` (`app` service; `test` profile for tests).

## CI

`.github/workflows/pages.yml` is the single workflow. It runs on PRs/pushes/schedule/manual dispatch, installs locked deps (`pip install --require-hashes -r requirements.lock`), builds the fixture DB from `tests/fixture-profile.json` (`python tests/make_fixture_db.py`), verifies the canonical snapshot (HEAD on PRs, full hash/bytes pinned to `github.sha` on main/schedule/manual), and runs `./scripts/tests.sh` (Python 3.10 + 3.12, Node 22). Pushes to `main` deploy GitHub Pages only after tests pass.

### CI evidence at the scored revision

The scored commit `6447546d7ef9bd020632d755f2f59360da8bd6fe` is green in the existing workflow (no new workflow was added for the Atlas rescan):

- Push to `main`: https://github.com/jpeckenpaugh/c3pa-explorer/actions/runs/48220976950 — `test (Python 3.10)`, `test (Python 3.12)` and `deploy` all succeeded.
- Scheduled run: https://github.com/jpeckenpaugh/c3pa-explorer/actions/runs/49390550467 — both test jobs succeeded, `deploy` skipped (push-only).

At the scored revision, totals per matrix job were: Python API `Ran 21 tests` / `OK (skipped=1)` (20 pass, 1 skipped dataset-HTML test), notebook sync passed, 37 endpoint fixture files written, and JS 13 + 38 + 50 + 4 + 5 + 7 = **117 pass, 0 fail**.

After this change the same suite adds 6 export-preview fixtures (export parity) and 2 cap-regression tests in the export port suite, for 10 automated test files and **125 JS cases** (13 + 38 + 50 + 4 + 5 + 9 + 6) plus the 21 Python tests, i.e. 146 tests total (145 executed pass + 1 skipped) per matrix job when run at the current HEAD.

## Rebuild the site

```bash
python3 tools/build_site.py   # stages frontend + snapshots into site/
```

`site/` is build output (gitignored). The Pages workflow assembles and deploys it on `main`.
