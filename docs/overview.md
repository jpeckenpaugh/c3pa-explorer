# Overview

C3PA Explorer is a proof-of-concept web app for exploring the [C3PA dataset](https://github.com/MaazBinMusa/C3PA_Dataset) (400 expert-annotated CCPA/CPRA privacy policies). It supports inspection at two levels:

- **Source** — verbatim policy documents and 45,121 annotator spans (`ra1`–`ra6`, text, label).
- **Derived** — deterministically extracted text units (sentences/fragments) with auditable annotation-to-unit alignment.

## Two runtimes

One SPA, same SQLite schema:

- **FastAPI edition** (`backend/` + `frontend/`): Python backend over a normalized SQLite DB.
- **Browser edition** (`frontend/sqljs/`): runs entirely client-side via sql.js (SQLite/WASM) against a hash-verified prebuilt snapshot. This is what GitHub Pages serves.

The frontend defaults to the browser (sql.js) engine and can switch to a FastAPI backend from the DB icon in the nav.

## Data layers

### Source
Verbatim from the C3PA repo: 400 documents (HTML + crawl metadata) and 45,121 annotator spans.

### Derived
Produced by `backend/extract.py` (deterministic, rule-based, no trained models):

```text
HTML
  -> DOM structural pass     drop chrome: nav/header/footer/menu/cookie/chat/...
  -> leaf text blocks        paragraphs; <ul>/<ol> join the text flow
  -> lead-in + list merge    a block ending ":" joins a following list
  -> rule-based splitter     abbreviation/initial/decimal/URL/email guards
  -> unit classifier         complete-thought sentencehood + typed fragments
  -> 3-tier annotation re-alignment
```

Units are `sentence` or `fragment` (`heading`, `list_item`, `lead_in`, `short`, `nav`, `phone`, `email`, `url`, `copyright`, `other`). Label categories apply to **sentences only** (`single_label`, `multi_label`, `unlabeled` as measurement-relative, not a verified negative). Fragments are `not-eligible` by design.

Every row keeps provenance (`source_html`, `source_csv`, `crawl_path`); the `alignment` table records exact annotation→unit mappings. See [extraction_logic.md](extraction_logic.md) for full rules/rationale.

## What you can do

- **Dashboard** — corpus stats, label distribution, fragment sub-types, annotator coverage.
- **Documents** — browse/search all 400 policies.
- **Document detail** — *Source* (verbatim spans + alignment status), *Sentences*, and *Fragments* tabs; inspect which annotations support a unit and by which strategy.
- **Unit explorer** — filter by label/unit kind/fragment type/category/subset/annotators/confidence/text; export a timestamped ZIP (FastAPI edition).

## Repo layout

```text
.
├── backend/                  # FastAPI app + ingest/extract/export pipeline
├── frontend/                 # SPA (browser + FastAPI modes) incl. sql.js engine
├── docs/                     # docs and README assets
├── scripts/                  # local entry scripts + snapshot/notebook utilities
├── tools/                    # site builder, static server, helpers
├── tests/                    # automated tests + fixture/support files
├── demos/                    # showcase demo media
├── snapshots/                # published snapshot registry + canonical artifacts
├── docker/                   # Dockerfile + compose
├── .github/workflows/        # CI + Pages workflow
├── Makefile                  # local + Docker convenience targets
├── requirements.txt          # top-level Python dependencies
├── requirements.lock         # fully pinned, hash-verified Python lockfile
├── tests/fixture-profile.json # DB path, docs/subset, snapshot archive/hash
└── c3pa-sentence-label-parser/  # submodule (dataset/parser source for rebuilds)
```

## Limitations / scope

- Extraction/alignment is deterministic and rule-based; known edge cases and biases are documented in [extraction_logic.md](extraction_logic.md).
- Data/model scope is C3PA/privacy-policy specific (CCPA/CPRA). Derived labels are measurement-relative (`unlabeled` is not a verified negative).
- Browser edition runs on sql.js/WASM; very large snapshots may be limited by browser/device memory/perf (C3PA snapshot is manageable).
- CI is fixture-backed (deterministic 10-doc fixture from `tests/fixture-profile.json`), not a full 400-doc ingest.
- Python dependencies are fully pinned (including transitive deps) with hashes in `requirements.lock`; CI and Docker use Python 3.10/3.12 and Node 22.
- Browser and FastAPI export splits use different seeded PRNGs, so split assignment intentionally differs across editions; unsplit totals and label-cap counts match exactly.
