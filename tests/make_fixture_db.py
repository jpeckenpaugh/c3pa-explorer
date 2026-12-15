#!/usr/bin/env python3
"""Build a small, deterministic fixture DB for tests and CI.

The canonical snapshot archive checked into the repo (`builds.json` →
`c3pa-db_v0.1_<db8>.tar.gz`) is the single source of truth. This script
extracts its `explorer.db`, keeps the first N documents from each subset
(default 5 DB + 5 WS), and writes a compact SQLite DB with the same schema
and the `manifest` provenance table. It never builds the 400-document corpus
and needs no dataset submodule or network access.

Defaults come from the checked-in fixture profile (`tests/fixture-profile.json`,
overridable with `C3PA_FIXTURE_PROFILE`) with precedence:
CLI flag > environment variable > profile > built-in default.
See `scripts/fixture_profile.py` for the environment override names.

Usage:
    python tests/make_fixture_db.py
    python tests/make_fixture_db.py --out /tmp/explorer.db --docs-per-subset 2
    C3PA_DB_PATH=data/explorer.db ./scripts/tests.sh
"""

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import tarfile
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from backend.db import SCHEMA  # noqa: E402
from fixture_profile import resolve_profile  # noqa: E402

DEFAULT_ARCHIVE = os.path.join(ROOT, "snapshots", "c3pa-db_v0.1_663586da.tar.gz")
DEFAULT_OUT = os.path.join(ROOT, "data", "explorer.db")

MANIFEST_SCHEMA = "CREATE TABLE IF NOT EXISTS manifest (key TEXT PRIMARY KEY, value TEXT)"


def parse_args(argv):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--archive", default=None,
                    help="canonical snapshot tar.gz (default: profile snapshot.archive, "
                         "then builds.json registry)")
    ap.add_argument("--out", default=None,
                    help="fixture DB path to write (default: C3PA_DB_PATH > profile db_path)")
    ap.add_argument("--docs-per-subset", type=int, default=None,
                    help="documents to keep from each subset (default: "
                         "C3PA_FIXTURE_DOCS_PER_SUBSET > profile docs_per_subset > 5)")
    return ap.parse_args(argv)


def file_sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def archive_path_from_registry():
    try:
        bpath = os.path.join(ROOT, "snapshots", "builds.json")
        if not os.path.exists(bpath):
            bpath = os.path.join(ROOT, "builds.json")
        builds = json.load(open(bpath, encoding="utf-8"))
        name = builds["builds"][0]["file"]
        p = os.path.join(ROOT, "snapshots", name)
        return p if os.path.exists(p) else os.path.join(ROOT, name)
    except Exception:
        return DEFAULT_ARCHIVE


def extract_db(archive, dest):
    with tarfile.open(archive, "r:gz") as tf:
        members = [m for m in tf.getmembers() if m.isfile() and m.name.lower().endswith(".db")]
        if len(members) != 1:
            raise SystemExit(f"expected exactly one .db in {archive}; got {[m.name for m in members]}")
        src = tf.extractfile(members[0])
        with open(dest, "wb") as out:
            while True:
                chunk = src.read(1024 * 1024)
                if not chunk:
                    break
                out.write(chunk)
        return members[0].name


def copy_docs(conn, doc_ids):
    marks = ",".join("?" for _ in doc_ids)
    conn.execute(
        f"INSERT INTO documents SELECT * FROM src.documents WHERE doc_id IN ({marks})",
        doc_ids,
    )
    conn.execute(
        f"INSERT INTO annotations SELECT * FROM src.annotations WHERE doc_id IN ({marks})",
        doc_ids,
    )
    conn.execute(
        f"INSERT INTO text_units SELECT * FROM src.text_units WHERE doc_id IN ({marks})",
        doc_ids,
    )
    conn.execute(
        "INSERT INTO unit_labels SELECT * FROM src.unit_labels WHERE unit_id IN "
        f"(SELECT unit_id FROM src.text_units WHERE doc_id IN ({marks}))",
        doc_ids,
    )
    conn.execute(
        "INSERT INTO alignment SELECT * FROM src.alignment WHERE unit_id IN "
        f"(SELECT unit_id FROM src.text_units WHERE doc_id IN ({marks}))",
        doc_ids,
    )
    has_manifest = conn.execute(
        "SELECT 1 FROM src.sqlite_master WHERE type='table' AND name='manifest'"
    ).fetchone()
    if has_manifest:
        conn.execute("INSERT INTO manifest SELECT * FROM src.manifest")


def main(argv=None):
    args = parse_args(argv)
    resolved = resolve_profile()
    profile_archive = resolved["snapshot.archive"]
    archive = os.path.abspath(args.archive or profile_archive)
    if args.archive and os.path.abspath(args.archive) != os.path.abspath(profile_archive):
        # Explicit CLI archive: only enforce an expected hash if env supplies one.
        expected_sha = os.environ.get("C3PA_FIXTURE_ARCHIVE_SHA256") or ""
    else:
        expected_sha = resolved["snapshot.archive_sha256"]
    if not os.path.exists(archive) and not args.archive:
        archive = os.path.abspath(archive_path_from_registry())
    if not os.path.exists(archive):
        raise SystemExit(f"canonical snapshot archive not found: {archive}")

    archive_sha = file_sha256(archive)
    if expected_sha and archive_sha != expected_sha:
        raise SystemExit(
            f"snapshot archive SHA-256 mismatch for {archive}: "
            f"got {archive_sha}, expected {expected_sha}"
        )

    out_path = os.path.abspath(args.out or resolved["db_path"])
    docs_per_subset = (args.docs_per_subset if args.docs_per_subset is not None
                       else resolved["docs_per_subset"])
    if docs_per_subset < 1:
        raise SystemExit("--docs-per-subset must be >= 1")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    for suffix in ("", "-wal", "-shm"):
        try:
            os.remove(out_path + suffix)
        except FileNotFoundError:
            pass

    with tempfile.TemporaryDirectory(prefix="c3pa-fixture-") as tmp:
        src_path = os.path.join(tmp, "source.db")
        member = extract_db(archive, src_path)

        conn = sqlite3.connect(out_path)
        try:
            conn.execute("PRAGMA foreign_keys = OFF")
            conn.execute("PRAGMA journal_mode = DELETE")
            conn.executescript(SCHEMA)
            conn.executescript(MANIFEST_SCHEMA)
            conn.execute("ATTACH DATABASE ? AS src", (src_path,))

            doc_ids = []
            for subset in ("DB", "WS"):
                rows = conn.execute(
                    "SELECT doc_id FROM src.documents WHERE subset = ? ORDER BY num LIMIT ?",
                    (subset, docs_per_subset),
                ).fetchall()
                doc_ids.extend(r[0] for r in rows)
            if not doc_ids:
                raise SystemExit(f"no documents found in {member} of {archive}")

            copy_docs(conn, doc_ids)
            conn.commit()
            conn.execute("DETACH DATABASE src")
            conn.execute("VACUUM")
        finally:
            conn.close()

    conn = sqlite3.connect(out_path)
    try:
        counts = {
            table: conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in ("documents", "annotations", "text_units", "unit_labels", "alignment")
        }
    finally:
        conn.close()

    print(f"profile: {resolved['profile_loaded'] or 'built-in defaults'}")
    print(f"source : {archive} ({member})")
    print(f"archive_sha256: {archive_sha}")
    print(f"fixture: {out_path} ({os.path.getsize(out_path):,} bytes)")
    print(f"fixture_sha256: {file_sha256(out_path)}")
    print(f"docs   : {doc_ids[0]} .. {doc_ids[-1]} ({len(doc_ids)} total; {docs_per_subset}/subset)")
    print("counts : " + json.dumps(counts, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
