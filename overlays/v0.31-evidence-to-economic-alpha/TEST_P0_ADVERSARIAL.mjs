import assert from 'node:assert/strict';
import v30FactoryInit from '../v0.30-executable-strategy-lab/factory.mjs';
import {
  ibs,
  turnaround,
  rangeBreakout,
  monday,
  nyClock,
  berlinClock,
  isFullUsEquityDay,
  AdapterError
} from './factory_v2.mjs';
import {
  verifyV030InputsPreflight,
  assertTimestampUnitMs,
  PreflightError,
  EXPECTED_STACK_SHA256
} from './preflight.mjs';
import sessionV2 from './session_v2.mjs';
import ibsTransferV2 from './ibs_transfer_v2.mjs';
import microV2 from './micro_v2.mjs';

const M = 60_000;
const H = 3_600_000;
const D = 86_400_000;
const v30 = v30FactoryInit();

let passed = 0;
let failed = 0;
const results = [];

function test(name, fn) {
  try {
    fn();
    passed++;
    results.push({ name, status: 'PASS' });
  } catch (err) {
    failed++;
    results.push({ name, status: 'FAIL', error: err.message });
    console.error(`FAIL [${name}]: ${err.message}`);
  }
}

// =========================================================================
// PART 1: Reproduce all 3 v0.30/factory.mjs defects AND prove v0.31 blocks them
// =========================================================================

test('P0-1: Reproduce v0.30 IBS accepting Sunday NY 01:00 and prove v0.31 rejects it', () => {
  // Sunday 2026-10-18 01:00 NY (EDT = UTC-4 => 05:00 UTC)
  const checkSun = Date.UTC(2026, 9, 18, 5, 0, 0);
  const bars = Array.from({ length: 77 }, (_, i) => ({
    t: checkSun - (77 - i) * 5 * M,
    o: 100,
    h: 105,
    l: 95,
    c: i === 76 ? 95.5 : 100
  }));
  const quotes = [
    { t: checkSun + M, bid: 95.4, ask: 95.6 },
    { t: checkSun + D + M, bid: 102, ask: 102.2 }
  ];
  // v0.30 accepts Sunday 01:00 when rthFull=true is blindly trusted!
  const r30 = v30.ibs([{ rthFull: true, check: checkSun, bars, atr20: 5 }], quotes);
  assert.ok(r30.open !== null, 'Expected v0.30 to wrongly accept Sunday NY 01:00');
  // v0.31 fails closed
  assert.throws(
    () => ibs([{ rthFull: true, check: checkSun, bars, atr20: 5 }], quotes),
    (e) => e instanceof AdapterError && e.code === 'NON_TRADING_OR_EARLY_CLOSE_DAY'
  );
});

test('P0-2: Reproduce v0.30 Turnaround accepting 39x1m bars & same-tick fill, prove v0.31 blocks both', () => {
  // Monday 2026-10-19 09:05 Europe/Berlin (CEST = UTC+2 => 07:05 UTC)
  const monStart = Date.UTC(2026, 9, 19, 6, 0, 0);
  const monTrig = Date.UTC(2026, 9, 19, 7, 5, 0);
  const tueDead = Date.UTC(2026, 9, 20, 20, 55, 0);
  // 39 1-minute bars masquerading as 39 daily bars
  const fakeDaily = Array.from({ length: 39 }, (_, i) => ({
    t: monStart - (40 - i) * M,
    close: 20000
  }));
  const quotes = [
    { t: monTrig, bid: 19900, ask: 19902 },
    { t: tueDead + M, bid: 20050, ask: 20052 }
  ];
  const r30 = v30.turnaround([{ start: monStart, deadline: tueDead, daily: fakeDaily }], quotes);
  assert.equal(r30.length, 1, 'Expected v0.30 to wrongly accept 39x1m bars + same-tick fill');
  assert.equal(r30[0].entry.t, monTrig, 'Expected v0.30 to fill on exact trigger tick');

  assert.throws(
    () => turnaround([{ start: monStart, deadline: tueDead, daily: fakeDaily }], quotes),
    (e) => e instanceof AdapterError && (e.code === 'WEEKEND_DAILY_BAR' || e.code === 'DUPLICATE_DAILY_DATE' || e.code === 'DAILY_BAR_SPACING_VIOLATION')
  );
});

test('P0-3: Reproduce v0.30 RangeBreakout accepting 2-quote hollow 3h range, prove v0.31 blocks it', () => {
  // Note: v0.30 broker() uses NY+7h. Use a day where NY+7h aligns, e.g., 2026-10-15 (EDT = UTC-4, NY+7h = UTC+3)
  // 03:00 broker = 00:00 UTC, 06:00 broker = 03:00 UTC, 18:00 broker = 15:00 UTC
  const start = Date.UTC(2026, 9, 15, 0, 0, 0);
  const cut = Date.UTC(2026, 9, 15, 3, 0, 0);
  const end = Date.UTC(2026, 9, 15, 15, 0, 0);
  // Only 2 quotes at the edges of a 3-hour window (178-minute interior gap!)
  const quotes = [
    { t: start + 1000, bid: 150.0, ask: 150.02 },
    { t: cut - 1000, bid: 150.2, ask: 150.22 },
    { t: cut + M, bid: 150.3, ask: 150.32 },
    { t: end + 1000, bid: 150.5, ask: 150.52 }
  ];
  const r30 = v30.rangeBreakout([{ start, cut, end }], quotes);
  assert.equal(r30.length, 1, 'Expected v0.30 to wrongly accept 2-quote hollow 3h range');
  assert.equal(r30[0].why, 'TIME');

  // With Berlin clock (UTC+2 in Oct: 03:00 Berlin = 01:00 UTC, 06:00 Berlin = 04:00 UTC, 18:00 Berlin = 16:00 UTC)
  const bStart = Date.UTC(2026, 9, 15, 1, 0, 0);
  const bCut = Date.UTC(2026, 9, 15, 4, 0, 0);
  const bEnd = Date.UTC(2026, 9, 15, 16, 0, 0);
  const bQuotes = [
    { t: bStart + 1000, bid: 150.0, ask: 150.02 },
    { t: bCut - 1000, bid: 150.2, ask: 150.22 },
    { t: bCut + M, bid: 150.3, ask: 150.32 },
    { t: bEnd + 1000, bid: 150.5, ask: 150.52 }
  ];
  const r31 = rangeBreakout([{ start: bStart, cut: bCut, end: bEnd }], bQuotes);
  assert.equal(r31[0].status, 'RANGE_COVERAGE_GAP_BLOCKED');
});

// =========================================================================
// PART 2: Adversarial & Mutation Tests for v0.31 P0 Hardening (>= 18 tests)
// =========================================================================

test('CAL-1: US Equity holiday (2026-04-03 Good Friday) & early close (2026-11-27) rejected by IBS', () => {
  assert.equal(isFullUsEquityDay('2026-04-03'), false);
  assert.equal(isFullUsEquityDay('2026-11-27'), false);
  assert.equal(isFullUsEquityDay('2025-01-09'), false); // Jimmy Carter National Day of Mourning
  assert.equal(isFullUsEquityDay('2026-10-15'), true);
});

test('CAL-2: IBS rejects valid weekday if check time is 13:00 NY instead of 15:55 NY', () => {
  // 2026-10-15 13:00 NY (EDT -> 17:00 UTC)
  const badCheck = Date.UTC(2026, 9, 15, 17, 0, 0);
  const bars = Array.from({ length: 77 }, (_, i) => ({
    t: badCheck - (77 - i) * 5 * M,
    o: 100, h: 105, l: 95, c: 95.5
  }));
  assert.throws(
    () => ibs([{ check: badCheck, bars }], [{ t: badCheck + M, bid: 95.5, ask: 95.6 }]),
    (e) => e instanceof AdapterError && e.code === 'INVALID_IBS_DECISION_CLOCK'
  );
});

test('CAL-3: IBS rejects causal ATR lookahead if priorDaily contains bar >= session open', () => {
  // 2026-10-15 15:55 NY (EDT -> 19:55 UTC), open 09:30 NY (13:30 UTC)
  const check = Date.UTC(2026, 9, 15, 19, 55, 0);
  const bars = Array.from({ length: 77 }, (_, i) => ({
    t: check - (77 - i) * 5 * M,
    o: 100, h: 105, l: 95, c: 95.5
  }));
  const priorDaily = Array.from({ length: 21 }, (_, i) => ({
    t: Date.UTC(2026, 9, 15, 13, 30, 0) - (20 - i) * D,
    h: 105, l: 95, c: 100
  }));
  assert.throws(
    () => ibs([{ check, bars, priorDaily }], [{ t: check + M, bid: 95.5, ask: 95.6 }]),
    (e) => e instanceof AdapterError && e.code === 'LOOKAHEAD_ATR_DAILY'
  );
});

test('CAL-4: IBS accepts valid weekday session with causal priorDaily ATR20 & post-check quote', () => {
  const check = Date.UTC(2026, 9, 15, 19, 55, 0);
  const bars = Array.from({ length: 77 }, (_, i) => ({
    t: check - (77 - i) * 5 * M,
    o: 100, h: 105, l: 95, c: i === 76 ? 95.5 : 100
  }));
  const priorDaily = Array.from({ length: 21 }, (_, i) => ({
    t: Date.UTC(2026, 9, 14, 13, 30, 0) - (20 - i) * D,
    h: 105, l: 95, c: 100
  }));
  const res = ibs([{ check, bars, priorDaily }], [{ t: check + M, bid: 95.5, ask: 95.6 }]);
  assert.ok(res.open !== null && Math.abs(res.open.atr20 - 10) < 1e-9);
});

test('DST-1: Turnaround uses Europe/Berlin rather than NY+7h during US/EU DST divergence week (2026-03-23)', () => {
  // US sprang forward 2026-03-08 (EDT=UTC-4), EU sprang forward 2026-03-29 (CET=UTC+1 on 2026-03-23!)
  // So on 2026-03-23 09:05 Berlin = 08:05 UTC (whereas NY+7h would falsely say 05:05+7h? 08:05 UTC is 04:05 NY -> 11:05, 2h error!)
  const t = Date.UTC(2026, 2, 23, 8, 5, 0);
  assert.equal(berlinClock(t).hour, 9);
  assert.equal(berlinClock(t).minute, 5);
  assert.equal(nyClock(t).hour, 4); // NY+7h would give 11:05 instead of 09:05!
});

test('TURN-1: Turnaround enforces next-quote causal fill (cannot fill on trigger tick)', () => {
  // Build 39 distinct weekday daily bars ending Friday 2026-10-16
  const daily = [];
  let cur = Date.UTC(2026, 7, 1);
  while (daily.length < 39) {
    const c = berlinClock(cur);
    if (c.w >= 1 && c.w <= 5) daily.push({ t: cur, close: 20000 });
    cur += D;
  }
  const monStart = Date.UTC(2026, 9, 19, 6, 0, 0);
  const monTrig = Date.UTC(2026, 9, 19, 7, 5, 0);
  const tueDead = Date.UTC(2026, 9, 20, 20, 55, 0);
  // Ensure daily bars are strictly before monStart
  const cleanDaily = [];
  let back = monStart - D;
  while (cleanDaily.length < 39) {
    if (berlinClock(back).w >= 1 && berlinClock(back).w <= 5) cleanDaily.unshift({ t: back, close: 20000 });
    back -= D;
  }
  const quotes = [
    { t: monTrig, bid: 19900, ask: 19902 },
    { t: monTrig + 500, bid: 19910, ask: 19912 },
    { t: tueDead + 1000, bid: 20050, ask: 20052 }
  ];
  const res = turnaround([{ start: monStart, deadline: tueDead, daily: cleanDaily }], quotes);
  assert.equal(res.length, 1);
  assert.equal(res[0].entry.t, monTrig + 500);
  assert.equal(res[0].entry.p, 19912);
  assert.equal(res[0].nonCausalSameTickDiagnostic.t, monTrig);
});

test('RANGE-1: Same-timestamp quote ties rejected without monotonic seq, accepted with seq', () => {
  const bStart = Date.UTC(2026, 9, 15, 1, 0, 0);
  const bCut = Date.UTC(2026, 9, 15, 4, 0, 0);
  const bEnd = Date.UTC(2026, 9, 15, 16, 0, 0);
  const denseNoSeq = Array.from({ length: 180 }, (_, i) => ({
    t: bStart + i * M,
    bid: 150.0,
    ask: 150.02
  }));
  denseNoSeq.push({ t: bStart + 10 * M, bid: 150.01, ask: 150.03 }); // duplicate ts without seq!
  denseNoSeq.sort((a, b) => a.t - b.t);
  assert.throws(
    () => rangeBreakout([{ start: bStart, cut: bCut, end: bEnd }], denseNoSeq),
    (e) => e instanceof AdapterError && e.code === 'AMBIGUOUS_SAME_TS_SEQUENCE'
  );

  // With monotonic seq, accepted cleanly
  const denseWithSeq = denseNoSeq.map((q, idx) => ({ ...q, seq: idx + 1 }));
  denseWithSeq.push({ t: bCut + M, seq: 999, bid: 150.1, ask: 150.12 });
  denseWithSeq.push({ t: bEnd + M, seq: 1000, bid: 150.2, ask: 150.22 });
  const res = rangeBreakout([{ start: bStart, cut: bCut, end: bEnd }], denseWithSeq);
  assert.equal(res[0].why, 'TIME');
  assert.equal(res[0].entry, 150.12);
});

test('MONDAY-1: Monday rejects untrusted validThuFriMon=true if Thursday was Good Friday or holiday', () => {
  // 2026-04-06 is Monday after 2026-04-03 Good Friday (so Fri 04-03 is NOT a full US RTH trading day!)
  const monOpen = Date.UTC(2026, 3, 6, 13, 30, 0); // 09:30 EDT
  const monClose = Date.UTC(2026, 3, 6, 20, 0, 0); // 16:00 EDT
  const priorDaily = Array.from({ length: 15 }, (_, i) => ({
    t: Date.UTC(2026, 3, 3, 13, 30, 0) - (14 - i) * D,
    h: 500, l: 490, c: 495
  }));
  const quotes = [{ t: monOpen + 5 * M + 1000, bid: 494, ask: 494.1 }];
  const res = monday(
    [{ validThuFriMon: true, openTime: monOpen, closeTime: monClose, open: 494, priorDaily, firstM5: { t: monOpen, h: 495, l: 493, c: 494 } }],
    quotes
  );
  assert.equal(res[0].status, 'INVALID_THU_FRI_SEQUENCE');
});

test('PREFLIGHT-1: Microsecond 16-digit timestamps rejected fail-closed', () => {
  assert.throws(
    () => assertTimestampUnitMs(1756684800000000, 'test_ts'),
    (e) => e instanceof PreflightError && e.code === 'TIMESTAMP_UNIT_MICROSECONDS'
  );
});

test('PREFLIGHT-2: Seconds 10-digit timestamps rejected fail-closed', () => {
  assert.throws(
    () => assertTimestampUnitMs(1756684800, 'test_ts'),
    (e) => e instanceof PreflightError && e.code === 'TIMESTAMP_UNIT_SECONDS'
  );
});

test('PREFLIGHT-3: Tampered marketPage SHA-256 or STACK SHA-256 fails closed', () => {
  const row = [1756684800000, '100', '101', '99', '100.5', '10', 1756685699999, '1000', 10, '5', '500', '0'];
  const man = {
    marketPages: [{ sym: 'BTCUSDT', y: 2025, k: 'q', t: 1756684800000, step: 900000, n: 1, err: null, count: 1, sha256: 'deadbeef' }],
    ibsFunding: []
  };
  const inp = {
    marketPages: [{ sym: 'BTCUSDT', y: 2025, k: 'q', t: 1756684800000, err: null, data: [row] }],
    ibsFunding: [],
    matrices: { 'STACK_RETURN_MATRIX_PART1.csv': 'date,EQ1\n', 'STACK_RETURN_MATRIX_PART2.csv': 'date,EQ1\n' }
  };
  assert.throws(
    () => verifyV030InputsPreflight(man, inp),
    (e) => e instanceof PreflightError && e.code === 'RAW_SHA256_MISMATCH'
  );
  // Even if vendor drift allowed, wrong STACK SHA fails closed
  assert.throws(
    () => verifyV030InputsPreflight(man, inp, { allowVendorRetentionDrift: true, expectedStackSha: EXPECTED_STACK_SHA256 }),
    (e) => e instanceof PreflightError && e.code === 'STACK_MATRIX_SHA_MISMATCH'
  );
});

test('MICRO-1: Hollow micro window with 30s missing tail rejected even when stop="end covered"', () => {
  const t0 = Date.UTC(2026, 11, 16, 0, 0, 0);
  const end = t0 + 300_000;
  // Last trade is 30 seconds before end, yet stop string claims "end covered"
  const d = Array.from({ length: 50 }, (_, i) => ({
    a: 1000 + i,
    T: t0 + i * 5000,
    p: '90000',
    q: '0.1',
    m: i % 2 === 0
  }));
  const res = microV2([{ symbol: 'BTCUSDT', t: t0, end, stop: 'end covered', d }]);
  assert.equal(res[0].coverageAccepted, false);
  assert.ok(res[0].rejectReasons.includes('BOUNDARY_OR_INTERNAL_GAP_EXCEEDED'));
  assert.equal(res[0].timingNote, 'SIMULATED_LATENCY_NO_HISTORICAL_RECEIVE_TS');
});

test('FUNDING-1: session_v2 strictMarkOnly rejects missing markPrice and separates exitBound at 16:00 UTC', () => {
  const lo = Date.UTC(2025, 8, 1);
  const hi = Date.UTC(2025, 10, 30);
  const makeKl = (step, n) =>
    Array.from({ length: n }, (_, i) => [lo + i * step, '100', '101', '99', '100.5', '10', lo + (i + 1) * step - 1, '1000', 10, '5', '500', '0']);
  const qRows = makeKl(900_000, (hi - lo) / 900_000);
  const sRows = makeKl(H, (hi - lo) / H);
  const fRows = Array.from({ length: (hi - lo) / (8 * H) }, (_, i) => ({
    symbol: 'BTCUSDT',
    fundingTime: lo + i * 8 * H,
    fundingRate: '0.0001',
    markPrice: i === 200 ? '' : '100'
  }));
  const pages = [];
  for (const sym of ['BTCUSDT', 'ETHUSDT']) {
    for (const y of [2025, 2026]) {
      const yLo = Date.UTC(y, 8, 1);
      const yHi = Date.UTC(y, 10, 30);
      const qY = Array.from({ length: (yHi - yLo) / 900_000 }, (_, i) => [yLo + i * 900_000, '100', '101', '99', '100.5', '10', yLo + (i + 1) * 900_000 - 1, '1000', 10, '5', '500', '0']);
      const sY = Array.from({ length: (yHi - yLo) / H }, (_, i) => [yLo + i * H, '100', '101', '99', '100.5', '10', yLo + (i + 1) * H - 1, '1000', 10, '5', '500', '0']);
      const fY = Array.from({ length: (yHi - yLo) / (8 * H) }, (_, i) => ({
        symbol: sym,
        fundingTime: yLo + i * 8 * H,
        fundingRate: '0.0001',
        markPrice: sym === 'BTCUSDT' && y === 2025 && i % 3 === 2 ? '' : '100'
      }));
      pages.push({ sym, y, k: 'q', t: yLo, data: qY });
      pages.push({ sym, y, k: 's', t: yLo, data: sY });
      pages.push({ sym, y, k: 'f', t: yLo, data: fY });
    }
  }
  assert.throws(() => sessionV2(pages, { strictMarkOnly: true }), /STRICT_MARK_MISSING/);
  const sRes = sessionV2(pages, { strictMarkOnly: false });
  // 10:00 NY (14:00 UTC) -> hold2h exits at 12:00 NY (16:00 UTC) which is an exact 8h funding boundary!
  const exitCell = sRes.cells.find((c) => c.symbol === 'ETHUSDT' && c.y === 2025 && c.signal === 'mom' && c.mode === 'hold2h' && c.clock === 10);
  assert.ok(Math.abs(exitCell.exitBoundPct) > 0, 'Expected non-zero exitBoundPct at 12:00 NY = 16:00 UTC');
});

test('FUNDING-2: ibs_transfer_v2 separates exitBound at 00:00 UTC for lag=1', () => {
  const start = Date.UTC(2023, 0, 1);
  const end = Date.UTC(2026, 11, 17);
  const hours = (end - start) / H;
  const pages = [];
  const funding = [];
  for (const sym of ['BTCUSDT', 'ETHUSDT']) {
    const hData = Array.from({ length: hours }, (_, i) => {
      const hr = i % 24;
      const o = 100;
      const h = 105;
      const l = 95;
      const c = hr === 22 && (Math.floor(i / 24) % 5 === 0) ? 95.2 : 103;
      return [start + i * H, String(o), String(h), String(l), String(c), '10', start + (i + 1) * H - 1, '1000', 10, '5', '500', '0'];
    });
    const fData = Array.from({ length: Math.floor(hours / 8) }, (_, i) => ({
      symbol: sym,
      fundingTime: start + i * 8 * H,
      fundingRate: '0.0001',
      markPrice: '100'
    }));
    pages.push({ sym, k: 'h', t: start, data: hData });
    funding.push({ sym, t: start, data: fData });
  }
  const res = ibsTransferV2(pages, funding);
  const lag1 = res.opt.find((o) => o.s === 'BTCUSDT' && o.y === 2025 && o.lag === 1 && o.policy === 'IBS');
  assert.ok(lag1 && lag1.n > 0);
  assert.ok(Math.abs(lag1.entryBoundaryPct) > 0 && Math.abs(lag1.exitBoundaryPct) > 0, 'Expected both entry and exit 00:00 UTC boundary funding tracked');
});

test('QUOTES-1: Rejects inverted BBO (ask < bid) and excessive spread (>250bp)', () => {
  const check = Date.UTC(2026, 9, 15, 19, 55, 0);
  const bars = Array.from({ length: 77 }, (_, i) => ({
    t: check - (77 - i) * 5 * M, o: 100, h: 105, l: 95, c: 95.5
  }));
  assert.throws(
    () => ibs([{ check, bars }], [{ t: check + M, bid: 100, ask: 99 }]),
    (e) => e instanceof AdapterError && e.code === 'INVALID_QUOTE_BBO'
  );
  assert.throws(
    () => ibs([{ check, bars }], [{ t: check + M, bid: 100, ask: 105 }]),
    (e) => e instanceof AdapterError && e.code === 'EXCESSIVE_SPREAD'
  );
});

test('MONDAY-2: Monday anchor="open" vs anchor="entry" differ cleanly and reject missing first M5', () => {
  const monOpen = Date.UTC(2026, 9, 19, 13, 30, 0); // Mon 2026-10-19 09:30 EDT
  const monClose = Date.UTC(2026, 9, 19, 20, 0, 0);
  const priorDaily = [];
  let back = monOpen - D;
  while (priorDaily.length < 15) {
    const c = nyClock(back);
    if (isFullUsEquityDay(c.date)) priorDaily.unshift({ t: back, h: 510, l: 490, c: 500 });
    back -= D;
  }
  // Ensure Fri high < Thu high
  priorDaily[priorDaily.length - 2].h = 520;
  priorDaily[priorDaily.length - 1].h = 510;
  priorDaily[priorDaily.length - 1].l = 490;

  const quotes = [
    { t: monOpen + 5 * M + 1000, bid: 500.5, ask: 500.6 },
    { t: monClose + 1000, bid: 498, ask: 498.1 }
  ];
  const missM5 = monday([{ openTime: monOpen, closeTime: monClose, open: 500, priorDaily }], quotes);
  assert.equal(missM5[0].status, 'MISSING_FIRST_M5_BAR');

  const baseInput = [{ openTime: monOpen, closeTime: monClose, open: 500, priorDaily, firstM5: { t: monOpen, h: 501, l: 499, c: 500.5 } }];
  const rOpen = monday(baseInput, quotes, { anchor: 'open' });
  const rEntry = monday(baseInput, quotes, { anchor: 'entry' });
  assert.equal(rOpen[0].stop, 500 + 0.1 * rOpen[0].atr14);
  assert.equal(rEntry[0].stop, 500.5 + 0.1 * rEntry[0].atr14);
});

test('RANGE-2: Dual-touch breakout quote triggers DUAL_TOUCH_NO_IDENTIFICATION fail-closed', () => {
  const bStart = Date.UTC(2026, 9, 15, 1, 0, 0);
  const bCut = Date.UTC(2026, 9, 15, 4, 0, 0);
  const bEnd = Date.UTC(2026, 9, 15, 16, 0, 0);
  const quotes = Array.from({ length: 180 }, (_, i) => ({
    t: bStart + i * M,
    bid: i % 2 === 0 ? 150.0 : 150.1,
    ask: i % 2 === 0 ? 150.02 : 150.12
  }));
  // Single wide quote touching both high and low simultaneously
  quotes.push({ t: bCut + M, bid: 149.9, ask: 150.2 });
  const res = rangeBreakout([{ start: bStart, cut: bCut, end: bEnd }], quotes);
  assert.equal(res[0].status, 'DUAL_TOUCH_NO_IDENTIFICATION');
});

test('PREFLIGHT-4: Non-monotonic klines and step gaps rejected fail-closed', () => {
  const r1 = [1756684800000, '100', '101', '99', '100.5', '10', 1756685699999, '1000', 10, '5', '500', '0'];
  const r2 = [1756686600000, '100', '101', '99', '100.5', '10', 1756687499999, '1000', 10, '5', '500', '0']; // 30m gap!
  const man = {
    marketPages: [{ sym: 'BTCUSDT', y: 2025, k: 'q', t: 1756684800000, step: 900000, n: 2, err: null, count: 2, sha256: 'x' }],
    ibsFunding: []
  };
  const inp = {
    marketPages: [{ sym: 'BTCUSDT', y: 2025, k: 'q', t: 1756684800000, err: null, data: [r1, r2] }],
    ibsFunding: [],
    matrices: { 'STACK_RETURN_MATRIX_PART1.csv': 'date,EQ1\n', 'STACK_RETURN_MATRIX_PART2.csv': 'date,EQ1\n' }
  };
  assert.throws(
    () => verifyV030InputsPreflight(man, inp, { allowVendorRetentionDrift: true }),
    (e) => e instanceof PreflightError && e.code === 'KLINE_STEP_GAP'
  );
});

test('DST-2: Turnaround rejects US-holiday-shifted or weekend daily bars', () => {
  const monStart = Date.UTC(2026, 9, 19, 6, 0, 0);
  const tueDead = Date.UTC(2026, 9, 20, 20, 55, 0);
  const badDaily = Array.from({ length: 39 }, (_, i) => ({
    t: Date.UTC(2026, 9, 18, 12, 0, 0) - i * D, // starts on Sunday!
    close: 20000
  })).reverse();
  assert.throws(
    () => turnaround([{ start: monStart, deadline: tueDead, daily: badDaily }], [{ t: monStart + M, bid: 19900, ask: 19902 }]),
    (e) => e instanceof AdapterError && e.code === 'WEEKEND_DAILY_BAR'
  );
});

const summary = {
  schema: 'qfos-v031-p0-adversarial-tests/v1',
  passed,
  failed,
  total: passed + failed,
  results
};
console.log(JSON.stringify(summary, null, 2));
if (failed > 0) process.exit(1);
