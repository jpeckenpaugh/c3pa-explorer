# Development

## Prerequisites

- **Python 3.10–3.12** (CI matrix; `scripts/install.sh` prefers `python3.12`, then `python3`)
- **Node 20** for JS tests (`node --test`, matches CI)
- **git** (dataset submodule is only needed for full DB rebuilds)

## Environment variables

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `PYTHON` | `.venv/bin/python` | Python interpreter used by `scripts/tests.sh` |
| `C3PA_DB_PATH` | `data/explorer.db` | SQLite DB path for backend/tests |
| `PORT` | `8765` | FastAPI listen port for `scripts/run.sh` |

## Local setup

```bash
git clone --recurse-submodules https://github.com/jpeckenpaugh/c3pa-explorer.git
./scripts/install.sh   # creates .venv, installs deps, builds data/explorer.db
./scripts/run.sh       # http://localhost:8765
```

The C3PA dataset submodule is optional: `backend.ingest` can clone the dataset if missing (also used by the Colab notebook). For browser-only use, you can skip the full DB build and use the published snapshot.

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

# Fast/CI-equivalent path (no dataset, no 400-doc build)
python3 tests/make_fixture_db.py --out data/explorer.db
C3PA_DB_PATH=data/explorer.db PYTHON=python3 ./scripts/tests.sh
```

`scripts/tests.sh` runs, in order: Python backend API tests (`unittest`), notebook source-sync check, FastAPI fixture generation, frontend JS unit tests, and browser-edition parity/bridge/archive/published/export tests (9 automated test files: 8 JS + 1 Python, plus support scripts/manifest).

## Docker / Make

```bash
make run            # local FastAPI (./scripts/run.sh)
make test           # local scripted suite
make test-fixture   # build fixture DB + run suite (CI-equivalent)
make docker-up      # build/run containerized app (http://localhost:8765)
make docker-test    # run fixture-backed suite in container
```

Docker notes:
- Image is `python:3.12-slim` + Node 20, runs FastAPI on port 8765.
- A deterministic fixture DB is baked into the image for self-contained runs (10 docs). Mount `./data` or set `C3PA_DB_PATH` to use a full DB.
- Compose file: `docker/docker-compose.yml` (`app` service; `test` profile for tests).

## CI

`.github/workflows/pages.yml` runs on PRs/pushes/schedule/manual dispatch. It builds a deterministic fixture DB, verifies the canonical snapshot (HEAD on PRs, full hash/bytes on main/schedule/manual), and runs `./scripts/tests.sh` (Python 3.10 + 3.12, Node 20). Pushes to `main` deploy GitHub Pages only after tests pass.

## Rebuild the site

```bash
python3 tools/build_site.py   # stages frontend + snapshots into site/
```

`site/` is build output (gitignored). The Pages workflow assembles and deploys it on `main`.
