#!/usr/bin/env python3
"""Export-preview parity fixtures (FastAPI side).

Drives the real FastAPI `/api/export/preview` endpoint via TestClient against
the configured fixture DB (`C3PA_DB_PATH`, default `data/explorer.db`) for every
case in `tests/export_cases.json` and writes the RAW response JSON to
`tests/expected/export_<id>.json` (gitignored).

`tests/jbrowser_export_parity.test.js` runs the browser export port on the same
DB and compares. Scope is deliberately unsplit totals and max-doc-label cap
counts; split assignment intentionally differs between editions (see
docs/export_api.md#seeded-determinism).

Local runs skip with a clear message when the fixture DB is absent; in CI a
missing DB is a hard failure (same policy as tests/gen_fastapi_fixtures.py).
"""

import json
import os
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

DB_PATH = os.path.abspath(
    os.environ.get("C3PA_DB_PATH") or os.path.join(ROOT, "data", "explorer.db")
)
CASES_PATH = os.path.join(ROOT, "tests", "export_cases.json")
EXPECTED_DIR = os.path.join(ROOT, "tests", "expected")

# opts key -> FastAPI /api/export/preview query parameter
OPT_QUERY_KEYS = {
    "format": "format",
    "split": "split",
    "split_train": "split_train",
    "split_eval": "split_eval",
    "split_test": "split_test",
    "seed": "seed",
    "stratify": "stratify",
    "exclude_other": "exclude_other",
    "max_doc_label_pct": "max_doc_label_pct",
}
CHECK_FIELDS = (
    "valid",
    "total_units",
    "original_total",
    "capped_units_removed",
    "counts",
)


def query_value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def build_query(case):
    params = {}
    for key, value in (case.get("params") or {}).items():
        if value is not None and value != "":
            params[key] = query_value(value)
    for key, value in (case.get("opts") or {}).items():
        if key in OPT_QUERY_KEYS and value is not None:
            params[OPT_QUERY_KEYS[key]] = query_value(value)
    return urllib.parse.urlencode(params)


def main() -> int:
    if not os.path.exists(DB_PATH):
        message = (
            f"Fixture DB not found: {DB_PATH}\n"
            "Build the small CI fixture with:\n"
            "  python tests/make_fixture_db.py"
        )
        if os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS"):
            print(f"ERROR: {message}", file=sys.stderr)
            return 1
        print(f"Skipping export fixture generation: {message}")
        return 0

    from fastapi.testclient import TestClient
    from backend.main import app

    os.makedirs(EXPECTED_DIR, exist_ok=True)
    cases = json.load(open(CASES_PATH, encoding="utf-8"))["cases"]
    client = TestClient(app)
    written = 0
    for case in cases:
        qs = build_query(case)
        url = "/api/export/preview" + ("?" + qs if qs else "")
        res = client.get(url)
        if res.status_code != 200:
            raise SystemExit(
                f"Export case {case['id']}: expected 200 from {url}, got {res.status_code}"
            )
        payload = res.json()
        if not payload.get("valid"):
            raise SystemExit(f"Export case {case['id']}: preview invalid: {payload}")
        expect = case.get("expect") or {}
        for key in CHECK_FIELDS:
            if key in expect and payload.get(key) != expect[key]:
                raise SystemExit(
                    f"Export case {case['id']}: {key} drifted: API={payload.get(key)!r} "
                    f"expected={expect[key]!r}"
                )
        out = os.path.join(EXPECTED_DIR, f"export_{case['id']}.json")
        with open(out, "wb") as fh:
            fh.write(res.content)
        written += 1
        print(f"  {case['id']}: {url} -> {os.path.relpath(out, ROOT)}")
    print(f"Wrote {written} export preview fixture files to {EXPECTED_DIR}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
