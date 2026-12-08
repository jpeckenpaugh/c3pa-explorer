# Snapshot & trust model

The browser edition loads a prebuilt SQLite snapshot. The canonical artifacts live in `snapshots/`:

- `snapshots/builds.json` — published registry (file, URL, hashes, counts, metadata)
- `snapshots/c3pa-db_v0.1_<db8>.tar.gz` — archive containing `explorer.db` + `meta_*.md`
- `snapshots/meta_<db8>.md` — human-readable metadata

## Verification

The registry records both:
- **envelope hash** (`sha256` of the `.tar.gz`)
- **DB hash** (`sha256` of extracted `explorer.db`)

This is SHA-256 verification (not a cryptographic signature). The app verifies snapshots it loads against recorded values.

```bash
python3 scripts/verify_snapshot.py --mode head   # HTTP 200 check
python3 scripts/verify_snapshot.py --mode full   # download + envelope/db hash check
```

## Rebuilding / packaging

```bash
# Build DB from source dataset
.venv/bin/python -m backend.ingest

# Package snapshot + update registry
.venv/bin/python scripts/package_snapshot.py --zip explorer.zip --out-dir snapshots --builds snapshots/builds.json
```

The Colab notebook at `docs/notebooks/build_snapshot_colab.ipynb` can also rebuild the snapshot DB.
