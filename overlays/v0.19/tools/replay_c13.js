"use strict";
// Adapter for the C13 functions archived verbatim from the original Page.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");
const vm = require("node:vm");

const overlay = path.resolve(__dirname, "..");
const base = path.resolve(process.argv[2]);
const read = (root, name) => fs.readFileSync(path.join(root, name));
const json = (root, name) => JSON.parse(read(root, name));
const hash = (value) => crypto.createHash("sha256").update(value).digest("hex");
const c13Source = read(overlay, "experiments/C13_v019/original_c13.js");
const engine = vm.runInNewContext(
  c13Source.toString("utf8") + "\n({normalize, replay, pitAsOf})",
  Object.create(null), { filename: "original_c13.js", timeout: 2000 },
);
const reference = json(overlay, "experiments/C13_v019/original_receipt.json");
const parity = json(overlay, "specs/C13_PARITY.json");
const pinned = json(base, "specs/C8_vault_spec.json");
assert.equal(reference.authority, 0);
assert.equal(parity.authority, 0);
assert.equal(pinned.authority, 0);

const row = (key, event, available, revision, value) => ({key, event, available, revision, value});
const baseVintage = row("x", 10, 20, 0, "first");
const laterVintage = row("x", 10, 21, 1, "revision");
const asOf = (rows, cutoff) => JSON.parse(JSON.stringify(engine.pitAsOf(rows, cutoff)));
assert.deepEqual(asOf([baseVintage, laterVintage], 20), []);
assert.deepEqual(asOf([baseVintage, laterVintage], 22), [laterVintage]);
assert.deepEqual(asOf([baseVintage, laterVintage], 21), asOf([baseVintage], 21));
assert.throws(() => asOf([row("x", 10, 9, 0, "")], 22), /PIT schema/);
assert.throws(() => asOf([baseVintage, {...baseVintage, value: "conflict"}], 22), /ambiguous vintage/);

const result = [];
const data = {};
let maxError = 0;
let metricsCompared = 0;
for (const symbol of parity.symbols) {
  const perp = json(base, "exports/" + symbol + ".json");
  const carry = json(base, "exports/" + symbol + "_carry.json");
  assert.equal(perp.symbol, symbol);
  assert.equal(carry.symbol, symbol);
  const sources = {...perp, ...carry};
  const specs = pinned.arrays.filter((p) => p.symbol === symbol);
  assert.equal(specs.length, 4);
  data[symbol] = {hashes: {}, used_funding: 0};
  for (const spec of specs) {
    const a = sources[spec.kind];
    const digest = hash(JSON.stringify(a));
    assert.equal(a.length, spec.rows);
    assert.equal(digest, spec.sha256);
    data[symbol].hashes[spec.kind] = digest;
  }
  const inputs = engine.normalize(perp, carry);
  data[symbol].used_funding = inputs.used.length;
  assert.equal(inputs.used.length, reference.receipts[symbol].counts.usedFunding);
  for (const [bp, gate, lag] of parity.cases) {
    const expected = reference.summaries.filter((r) => r.symbol === symbol &&
      r.bp === bp && r.gate === gate && r.lag === lag);
    assert.equal(expected.length, 1);
    const {ledger, ...a} = engine.replay(inputs, bp, gate, lag);
    assert.equal(ledger.length, parity.intervals_per_cell);
    assert(ledger.every((r, i) => r.length === 13 && r.every(Number.isFinite) &&
      r[0] === Date.parse(reference.start) + i * 86400000));
    assert(a.accountError < 1e-6 && a.maxGross <= 0.500000001);
    if (bp === 0) assert.equal(a.fees, 0);
    assert.deepEqual(Object.keys(a).sort(), Object.keys(expected[0]).filter((k) => k !== "symbol").sort());
    let cellError = 0;
    for (const [key, value] of Object.entries(a)) {
      const target = expected[0][key];
      if (typeof value !== "number" || parity.integer_fields.includes(key)) {
        assert.equal(value, target);
      } else {
        assert(Number.isFinite(value) && Number.isFinite(target));
        const error = Math.abs(target - value);
        assert(error <= Math.max(parity.abs_tol, parity.rel_tol * Math.max(Math.abs(value), Math.abs(target))),
          `${symbol}/${bp}/${gate}/${lag}/${key}: ${error}`);
        cellError = Math.max(cellError, error);
      }
      metricsCompared++;
    }
    maxError = Math.max(maxError, cellError);
    result.push({symbol, bp, gate, lag, intervals: a.n, max_abs_error: cellError,
      max_gross: a.maxGross, max_accounting_abs_error: a.accountError});
  }
}
assert.equal(result.length, reference.summaries.length);
console.log(JSON.stringify({status: "PASS", authority: 0, scope: parity.comparison,
  original_JS_sha256: hash(c13Source), source_array_digests: data, cells: result.length,
  numeric_and_identity_fields_compared: metricsCompared, max_abs_error: maxError,
  remote_daily_ledger: "UNVERIFIED", intervals: result.length * parity.intervals_per_cell,
  targeted_checks_passed: 8, reports: result}, null, 2));
