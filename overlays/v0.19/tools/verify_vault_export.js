"use strict";
// Independent Node reader for the frozen UTF-8 projection format.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const crypto = require("node:crypto");

const root = process.argv[2];
const hash = (bytes) => crypto.createHash("sha256").update(bytes).digest("hex");
function canonical(v) {
  if (typeof v === "number") {
    assert(Number.isSafeInteger(v), "safe JSON integer");
    return JSON.stringify(v);
  }
  if (v === null || typeof v === "boolean" || typeof v === "string") {
    if (typeof v === "string") assert(v.isWellFormed(), "invalid Unicode");
    return JSON.stringify(v);
  }
  if (Array.isArray(v)) return "[" + v.map(canonical).join(",") + "]";
  assert(typeof v === "object", "unexpected payload type");
  return "{" + Object.keys(v).sort().map(k => canonical(k) + ":" + canonical(v[k])).join(",") + "}";
}

const read = (name) => fs.readFileSync(path.join(root, name));
const bytes = read("export_manifest.json");
const manifest = JSON.parse(bytes);
assert.equal(canonical(manifest), bytes.toString("utf8"));
assert.equal(manifest.authority, 0);
const expected = new Set(["export_manifest.json"]);
const results = {};
for (const data of manifest.datasets) {
  assert(!Object.hasOwn(results, data.kind));
  const rows = [];
  for (const [i, info] of data.chunks.entries()) {
    assert.equal(info.file, data.kind + "." + String(i).padStart(5, "0") + ".json");
    assert(!expected.has(info.file));
    expected.add(info.file);
    const raw = read(info.file);
    assert.equal(info.bytes, raw.length);
    assert(raw.length <= 65536);
    assert.equal(hash(raw), info.file_sha256);
    const entry = JSON.parse(raw);
    assert.equal(canonical(entry), raw.toString("utf8"));
    const {sha256, ...payload} = entry;
    assert.equal(hash(canonical(payload)), sha256);
    assert.equal(payload.chunk_index, i);
    assert.equal(payload.offset, rows.length);
    assert.equal(payload.row_count, payload.rows.length);
    assert.equal(info.offset, rows.length);
    assert.equal(info.rows, payload.rows.length);
    assert(payload.rows.length > 0 && payload.rows.length <= 100);
    assert.deepEqual(payload.source_manifest_ids, data.source_manifest_ids);
    assert.equal(payload.kind, data.kind);
    assert.equal(payload.dataset_id, manifest.dataset_id);
    rows.push(...payload.rows);
  }
  assert.equal(rows.length, data.rows);
  assert.equal(hash(canonical(rows)), data.ordered_rows_sha256);
  results[data.kind] = rows;
}
assert.deepEqual(fs.readdirSync(root).sort(), [...expected].sort());
const state = results.M3_STATE_1M;
for (const [i, row] of state.entries()) {
  assert.equal(row.interval_end_ms, row.interval_start_ms + 60000);
  assert.equal(row.feature_available_at_ms, row.interval_end_ms);
  assert(row.exported_at_ms >= row.feature_available_at_ms);
  if (i) assert.equal(row.interval_start_ms, state[i-1].interval_end_ms);
  if (row.source_max_received_at_ms !== null)
    assert(row.source_max_received_at_ms < row.interval_end_ms, "future feature input");
}
const windows = [];
for (const name of ["root", "rotation"]) {
  const chk = results.M3_BOOK_CHECKPOINT.filter(r => r.window === name);
  assert.equal(chk[0].kind, "anchor");
  let last = chk[0].last_depth_u;
  const start = chk[0].start_ms;
  const sides = {bid: new Map(), ask: new Map()};
  for (const item of chk.slice(1)) {
    assert.equal(item.kind, "level");
    const side = sides[item.side];
    assert(!side.has(+item.price) && +item.quantity > 0);
    side.set(+item.price, +item.quantity);
  }
  const events = results.M3_RAW_PILOT.filter(r => r.window === name);
  let trades = 0, invalidTrades = 0;
  for (const wrapper of events) {
    const raw = wrapper.original_event_row;
    assert(wrapper.effective_available_at_ms >= raw.received_at_ms &&
      raw.event.E <= raw.received_at_ms && raw.event.T <= raw.received_at_ms);
    assert(wrapper.effective_available_at_ms >= start && wrapper.effective_available_at_ms < start+60000);
    if (raw.type !== "depthUpdate") {
      assert(["trade", "aggTrade"].includes(raw.type));
      const bad = !Number.isFinite(+raw.event.p) || +raw.event.p <= 0 ||
        !Number.isFinite(+raw.event.q) || +raw.event.q <= 0;
      assert.deepEqual(wrapper.quality_flags, bad ? ["NONPOSITIVE_OR_NONFINITE_TRADE"] : []);
      if (bad) invalidTrades++;
      trades++;
      continue;
    }
    assert(raw.event.pu === last && raw.event.u > last);
    last = raw.event.u;
    for (const [side, changes] of [["bid", raw.event.b], ["ask", raw.event.a]]) {
      for (const [price, qty] of changes)
        if (+qty > 0) sides[side].set(+price, +qty);
        else sides[side].delete(+price);
    }
  }
  const close = state.find(r => r.interval_start_ms === start);
  assert(close && !close.missing_mask);
  assert.equal(close.trade_intensity, invalidTrades ? null : trades);
  assert.equal(close.trade_intensity_missing_mask, Boolean(invalidTrades));
  assert.equal(close.observed_invalid_trade_events, invalidTrades);
  const best = (side) => [...sides[side]].sort((a,b) => side === "bid" ? b[0]-a[0] : a[0]-b[0]);
  const bid = best("bid"), ask = best("ask");
  const mid = (bid[0][0]+ask[0][0])/2;
  let max = 0;
  const compare = (a, b) => {
    const diff = Math.abs(a-(+b));
    assert(diff <= Math.max(1e-10, Math.abs(a)*1e-12), "independent state mismatch");
    max = Math.max(max, diff);
  };
  compare(mid, close.midprice);
  compare((ask[0][0]-bid[0][0])*10000/mid, close.spread_bps);
  for (const n of [1,5,10,20]) {
    const b = bid.slice(0,n).reduce((sum, r) => sum+r[1], 0);
    const a = ask.slice(0,n).reduce((sum, r) => sum+r[1], 0);
    compare(b, close.depth_bid_ask_1_5_10_20[n].bid);
    compare(a, close.depth_bid_ask_1_5_10_20[n].ask);
    compare((b-a)/(b+a), close.imbalance_1_5_10_20[n]);
  }
  windows.push({window:name, events:events.length, checkpoint_rows:chk.length,
    invalid_trade_events:invalidTrades, max_abs_state_error:max});
}
for (const row of results.F2_PIT_15M) {
  const venues = Object.keys(row.venues).sort();
  assert.deepEqual(venues, ["BINANCE", "BYBIT", "OKX"]);
  assert(row.open_time_ms % 900000 === 0);
  for (const venue of venues) {
    assert.equal(row.venues[venue].open_time_ms, row.open_time_ms);
    assert.equal(row.venue_available_at_ms[venue], row.venues[venue].available_at_ms);
    assert(row.venue_available_at_ms[venue] >= row.open_time_ms+900000);
  }
  assert.equal(row.available_at_ms, Math.max(...Object.values(row.venue_available_at_ms)));
}
console.log(JSON.stringify({status:"PASS", authority:0, windows, files:expected.size,
  rows_by_kind:Object.fromEntries(Object.entries(results).map(([k, v]) => [k, v.length])),
  export_manifest_sha256:hash(bytes)}, null, 2));
