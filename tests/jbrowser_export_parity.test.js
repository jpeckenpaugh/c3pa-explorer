// Explicit API-vs-browser export parity check.
//
// tests/gen_export_fixtures.py runs FastAPI `/api/export/preview` against the
// configured fixture DB (C3PA_DB_PATH) for every case in tests/export_cases.json
// and writes tests/expected/export_<id>.json. This suite runs the sql.js export
// port (frontend/sqljs/js/query/export-service.js) against the SAME fixture DB
// and requires exact equality for unsplit totals and max-doc-label cap counts.
//
// Split (train/eval/test) assignment is intentionally NOT compared: the Python
// edition shuffles with CPython's MT19937 (`random.Random(seed)`) while the
// browser edition uses its own deterministic seeded PRNG, so the same seed
// produces different document assignments across editions. See
// docs/export_api.md ("Seeded determinism"). Do not "fix" split counts here
// unless the PRNG implementations are deliberately unified.

import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import initSqlJs from "../frontend/sqljs/vendor/sql.js/sql-wasm.js";
import { createExportHandler } from "../frontend/sqljs/js/query/export-service.js";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.dirname(HERE);
const SQLJS_DIR = path.join(ROOT, "frontend", "sqljs", "vendor", "sql.js");
const DB_PATH = path.resolve(ROOT, process.env.C3PA_DB_PATH || path.join("data", "explorer.db"));
const CASES_PATH = path.join(HERE, "export_cases.json");
const EXPECTED_DIR = path.join(HERE, "expected");

const CHECK_FIELDS = [
  "valid",
  "total_units",
  "original_total",
  "capped_units_removed",
  "counts",
  "split_enabled",
  "max_doc_label_pct",
  "warnings",
];

function jsOptions(opts = {}) {
  return {
    format: opts.format,
    split: opts.split,
    splitTrain: opts.split_train,
    splitEval: opts.split_eval,
    splitTest: opts.split_test,
    seed: opts.seed,
    stratify: opts.stratify,
    excludeOther: opts.exclude_other,
    maxDocLabelPct: opts.max_doc_label_pct,
  };
}

const cases = JSON.parse(fs.readFileSync(CASES_PATH, "utf8")).cases;

if (!fs.existsSync(DB_PATH)) {
  if (process.env.CI || process.env.GITHUB_ACTIONS) {
    test("export parity: fixture DB present", () => {
      assert.fail(`fixture DB not found at ${DB_PATH}; build it with tests/make_fixture_db.py`);
    });
  } else {
    console.error(`Skipping export parity suite: fixture DB not found at ${DB_PATH}`);
  }
} else {
  const SQL = await initSqlJs({ locateFile: (file) => path.join(SQLJS_DIR, file) });
  const db = new SQL.Database(new Uint8Array(fs.readFileSync(DB_PATH)));
  const handler = createExportHandler(db);

  for (const c of cases) {
    test(`export parity: ${c.id} (API fixture vs browser preview)`, () => {
      const expected = JSON.parse(
        fs.readFileSync(path.join(EXPECTED_DIR, `export_${c.id}.json`), "utf8")
      );
      const actual = handler.preview(c.params || {}, jsOptions(c.opts));

      for (const key of CHECK_FIELDS) {
        assert.deepEqual(
          actual[key],
          expected[key],
          `export parity mismatch for ${c.id}.${key}: browser=${JSON.stringify(actual[key])} API=${JSON.stringify(expected[key])}`
        );
      }

      // Guard the known-expected numbers independently of the generated file.
      for (const [key, value] of Object.entries(c.expect || {})) {
        assert.deepEqual(actual[key], value, `known expectation for ${c.id}.${key}`);
        assert.deepEqual(expected[key], value, `API fixture for ${c.id}.${key}`);
      }
    });
  }
}
