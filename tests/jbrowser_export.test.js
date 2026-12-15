// Phase 3 — export port tests. Drives browser/js/query/export-service.js +
// export.js against the REAL canonical snapshot (builds.json entry), and
// validates the produced ZIP the way a user downloads it: parseable central
// directory, meta.json present, split files present, CSV parses.
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { fileURLToPath } from "node:url";
import initSqlJs from "../frontend/sqljs/vendor/sql.js/sql-wasm.js";
import { extractSingleDbFromTarGz } from "../frontend/sqljs/js/core/snapshot-targz.js";
import { createExportHandler } from "../frontend/sqljs/js/query/export-service.js";
import { applyMaxDocLabelCap } from "../frontend/sqljs/js/query/export.js";
import { parseUnitParams } from "../frontend/sqljs/js/query/filters.js";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.dirname(HERE);
const SQLJS_DIR = path.join(ROOT, "frontend", "sqljs", "vendor", "sql.js");
const SNAPSHOTS_DIR = path.join(ROOT, "snapshots");
const builds = JSON.parse(fs.readFileSync(path.join(SNAPSHOTS_DIR, "builds.json"), "utf8"));
const entry = builds.builds[0];

let sql;
let db;

test("export: open canonical snapshot", async () => {
  const archive = new Uint8Array(fs.readFileSync(path.join(SNAPSHOTS_DIR, entry.file)));
  const { bytes } = await extractSingleDbFromTarGz(archive);
  sql = await initSqlJs({ locateFile: (f) => path.join(SQLJS_DIR, f) });
  db = new sql.Database(bytes);
  db.run("PRAGMA foreign_keys=ON");
  assert.ok(bytes.length > 1_000_000);
});

test("export: preview returns valid with partitions summing to 100", async () => {
  // RAW query-string params exactly as the bridge supplies from the URL
  // (strings + comma-joined lists), reproducing the exclude_labels path that
  // previously failed with "exclude_labels.map is not a function".
  const params = { subset: "DB", limit: "50", offset: "0", exclude_labels: "Others", evidence_threshold: "1", min_support: "2" };
  const r = createExportHandler(db).preview(params, { format: "csv", split: true, splitTrain: 70, splitEval: 15, splitTest: 15, seed: 42, stratify: true, excludeOther: true, maxDocLabelPct: 0 });
  assert.equal(r.valid, true, JSON.stringify(r).slice(0, 200));
  assert.ok(r.total_units > 0);
  assert.ok(r.counts.train > 0);
  assert.ok(r.counts.eval > 0, "eval split should be populated with 3-way split");
  assert.ok(r.counts.test > 0);
});

test("export: preview without split reports a single data bucket", async () => {
  const params = parseUnitParams({ subset: "WS" });
  const r = createExportHandler(db).preview(params, { format: "csv", split: false });
  assert.equal(r.valid, true);
  assert.ok(r.counts.data > 0);
});

test("export: build produces a parseable ZIP with meta.json + split files", async () => {
  const params = { subset: "DB", limit: "50", offset: "0", exclude_labels: "Others" };
  const { zip, zipFilename, meta } = await createExportHandler(db).download(
    params,
    { format: "csv", split: true, splitTrain: 70, splitEval: 15, splitTest: 15, seed: 42, stratify: true, excludeOther: true, maxDocLabelPct: 0 }
  );
  assert.match(zipFilename, /^c3pa_export_[\d-]+\.zip$/);
  assert.ok(zip.length > 1000);

  // find EOCD → central directory → entry names + sizes
  const bytesStr = new Uint8Array(zip);
  let eocd = -1;
  for (let i = bytesStr.length - 22; i >= 0; i--) {
    if (bytesStr[i] === 0x50 && bytesStr[i + 1] === 0x4b && bytesStr[i + 2] === 0x05 && bytesStr[i + 3] === 0x06) { eocd = i; break; }
  }
  assert.ok(eocd >= 0, "EOCD present");
  const u16 = (o) => bytesStr[o] | (bytesStr[o + 1] << 8);
  const u32 = (o) => bytesStr[o] | (bytesStr[o + 1] << 8) | (bytesStr[o + 2] << 16) | (bytesStr[o + 3] << 24);
  const cdCount = u16(eocd + 10);
  let ptr = u32(eocd + 16);
  const names = [];
  for (let i = 0; i < cdCount; i++) {
    assert.equal(bytesStr[ptr], 0x50);
    assert.equal(bytesStr[ptr + 1], 0x4b);
    assert.equal(bytesStr[ptr + 2], 0x01);
    assert.equal(bytesStr[ptr + 3], 0x02);
    const nameLen = u16(ptr + 28);
    const extraLen = u16(ptr + 30);
    const commentLen = u16(ptr + 32);
    const nameBytes = bytesStr.slice(ptr + 46, ptr + 46 + nameLen);
    names.push(new TextDecoder().decode(nameBytes));
    ptr += 46 + nameLen + extraLen + commentLen;
  }
  assert.ok(names.includes("meta.json"), `meta.json in zip (got ${names.slice(0, 5)})`);
  assert.ok(names.some((n) => n.startsWith("train_")), "train_* present");
  assert.ok(names.some((n) => n.startsWith("eval_")), "eval_* present");
  assert.ok(names.some((n) => n.startsWith("test_")), "test_* present");

  assert.equal(meta.counts.train + meta.counts.eval + meta.counts.test, meta.total);
  assert.equal(meta.selected_fields.length, 6, "default fields");
});

test("export: every ZIP entry carries the CRC-32 of its uncompressed payload", async () => {
  const params = parseUnitParams({ subset: "DB", limit: "20", offset: "0" });
  const { zip } = await createExportHandler(db).download(
    params,
    { format: "csv", split: true, splitTrain: 80, splitEval: 10, splitTest: 10, seed: 42, stratify: true }
  );
  const b = new Uint8Array(zip);
  let eocd = -1;
  for (let i = b.length - 22; i >= 0; i--) {
    if (b[i] === 0x50 && b[i + 1] === 0x4b && b[i + 2] === 0x05 && b[i + 3] === 0x06) { eocd = i; break; }
  }
  assert.ok(eocd >= 0, "EOCD present");
  const u16 = (o) => b[o] | (b[o + 1] << 8);
  const u32 = (o) => b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24);
  const cdCount = u16(eocd + 10);
  let ptr = u32(eocd + 16);
  for (let i = 0; i < cdCount; i++) {
    const storedCrc = u32(ptr + 16);
    const nameLen = u16(ptr + 28);
    const compSize = u32(ptr + 20);
    const localOffset = u32(ptr + 42);
    const nameBytes = b.slice(ptr + 46, ptr + 46 + nameLen);
    const name = new TextDecoder().decode(nameBytes);
    const lhNameLen = u16(localOffset + 26);
    const lhExtraLen = u16(localOffset + 28);
    const dataStart = localOffset + 30 + lhNameLen + lhExtraLen;
    const inflated = await inflateRaw(new Uint8Array(b.slice(dataStart, dataStart + compSize)));
    assert.equal(zlib.crc32(inflated) >>> 0, storedCrc >>> 0, `CRC-32 mismatch for ${name}`);
    ptr += 46 + nameLen + u16(ptr + 30) + u16(ptr + 32);
  }
});

test("export: CSV header exactly matches FastAPI default field list", async () => {
  const params = parseUnitParams({ subset: "DB", limit: "10", offset: "0" });
  const { zip, meta } = await createExportHandler(db).download(params, { format: "csv", split: true, splitTrain: 80, splitEval: 10, splitTest: 10, seed: 42, stratify: false });
  assert.deepEqual(meta.selected_fields, ["id", "doc_id", "text", "label", "label_name", "split"]);

  // pull the train_* entry raw from the zip and check its first line
  const bytesStr = new Uint8Array(zip);
  let eocd = -1;
  for (let i = bytesStr.length - 22; i >= 0; i--) {
    if (bytesStr[i] === 0x50 && bytesStr[i + 1] === 0x4b && bytesStr[i + 2] === 0x05 && bytesStr[i + 3] === 0x06) { eocd = i; break; }
  }
  const u16 = (o) => bytesStr[o] | (bytesStr[o + 1] << 8);
  const u32 = (o) => bytesStr[o] | (bytesStr[o + 1] << 8) | (bytesStr[o + 2] << 16) | (bytesStr[o + 3] << 24);
  const cdCount = u16(eocd + 10);
  let ptr = u32(eocd + 16);
  let trainLocalOffset = -1;
  for (let i = 0; i < cdCount; i++) {
    const nameLen = u16(ptr + 28);
    const nameBytes = bytesStr.slice(ptr + 46, ptr + 46 + nameLen);
    const nm = new TextDecoder().decode(nameBytes);
    if (nm.startsWith("train_")) trainLocalOffset = u32(ptr + 42);
    ptr += 46 + nameLen + u16(ptr + 30) + u16(ptr + 32);
  }
  assert.ok(trainLocalOffset >= 0, "train_ entry found in central dir");
  // local header: nameLen at +26, extraLen at +28, data starts at +30
  const lhNameLen = u16(trainLocalOffset + 26);
  const lhExtraLen = u16(trainLocalOffset + 28);
  const dataStart = trainLocalOffset + 30 + lhNameLen + lhExtraLen;
  const compSize = u32(trainLocalOffset + 18);
  const inflated = await inflateRaw(new Uint8Array(bytesStr.slice(dataStart, dataStart + compSize)));
  const csvText = new TextDecoder().decode(inflated);
  assert.equal(csvText.split(/\r?\n/)[0], "id,doc_id,text,label,label_name,split");
});

async function inflateRaw(data) {
  const ds = new DecompressionStream("deflate-raw");
  const w = ds.writable.getWriter();
  const r = ds.readable.getReader();
  const chunks = [];
  w.write(data); w.close();
  while (true) {
    const { done, value } = await r.read();
    if (done) break;
    chunks.push(new Uint8Array(value));
  }
  const total = chunks.reduce((s, c) => s + c.length, 0);
  const out = new Uint8Array(total);
  let o = 0;
  for (const c of chunks) { out.set(c, o); o += c.length; }
  return out;
}

test("export: max doc label cap removes rows and is reported (canonical snapshot, exact counts)", async () => {
  const params = parseUnitParams({ subset: "WS" });
  const r = createExportHandler(db).preview(params, { format: "csv", split: false, maxDocLabelPct: 5 });
  assert.equal(r.valid, true);
  // Exact FastAPI /api/export/preview counts on the canonical snapshot:
  // original 64,847 WS units, cap 5% keeps 12,295 and removes 52,552.
  assert.equal(r.original_total, 64847);
  assert.equal(r.total_units, 12295);
  assert.equal(r.capped_units_removed, 52552);
  assert.deepEqual(r.counts, { data: 12295 });
  assert.equal(r.max_doc_label_pct, 5);
});

// Regression: `labelCounts[l] ?? 0 >= maxAllowed` parsed as
// `labelCounts[l] ?? (0 >= maxAllowed)` because `>=` binds tighter than `??`,
// which capped every label at one unit per document regardless of maxPct.
test("export: applyMaxDocLabelCap enforces percentage cap per label on known input", () => {
  const rows = [
    ...Array.from({ length: 5 }, (_, i) => ({ id: `a${i + 1}`, doc_id: "D1", label: "A" })),
    ...Array.from({ length: 3 }, (_, i) => ({ id: `b${i + 1}`, doc_id: "D1", label: "B" })),
    ...Array.from({ length: 2 }, (_, i) => ({ id: `c${i + 1}`, doc_id: "D1", label: "C" })),
  ];
  // docTotal 10, maxPct 30 => maxAllowed = ceil(3) = 3 per label:
  // A keeps a1..a3 (a4,a5 removed), B keeps all 3, C keeps all 2 => 8 kept, 2 removed.
  const [kept, removed] = applyMaxDocLabelCap(rows, 30);
  assert.equal(kept.length, 8);
  assert.equal(removed, 2);
  assert.deepEqual(
    kept.map((r) => r.id),
    ["a1", "a2", "a3", "b1", "b2", "b3", "c1", "c2"]
  );
});

test("export: applyMaxDocLabelCap uses a floor of one unit and counts each label of multi-label rows", () => {
  // docTotal 3, maxPct 10 => maxAllowed = max(1, ceil(0.3)) = 1.
  const small = [
    { id: "m1", doc_id: "D1", label: ["X", "Y"] },
    { id: "m2", doc_id: "D1", label: ["X"] },
    { id: "m3", doc_id: "D1", label: ["Y"] },
  ];
  const [keptSmall, removedSmall] = applyMaxDocLabelCap(small, 10);
  assert.deepEqual(keptSmall.map((r) => r.id), ["m1"]);
  assert.equal(removedSmall, 2);

  // docTotal 10, maxPct 20 => maxAllowed = 2; only the first two stay.
  const sameLabel = Array.from({ length: 10 }, (_, i) => ({
    id: `x${i + 1}`,
    doc_id: "D2",
    label: "SAME",
  }));
  const [keptSame, removedSame] = applyMaxDocLabelCap(sameLabel, 20);
  assert.deepEqual(keptSame.map((r) => r.id), ["x1", "x2"]);
  assert.equal(removedSame, 8);
});