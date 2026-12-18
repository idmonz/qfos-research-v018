export class AdapterError extends Error {
  constructor(code, message, details = {}) {
    super(`ADAPTER_FAIL_CLOSED [${code}]: ${message}`);
    this.name = 'AdapterError';
    this.code = code;
    this.details = details;
  }
}

const M = 60_000;
const H = 3_600_000;

export const US_EQUITY_HOLIDAYS = new Set([
  // 2023
  '2023-01-02', '2023-01-16', '2023-02-20', '2023-04-07', '2023-05-29',
  '2023-06-19', '2023-07-04', '2023-09-04', '2023-11-23', '2023-12-25',
  // 2024
  '2024-01-01', '2024-01-15', '2024-02-19', '2024-03-29', '2024-05-27',
  '2024-06-19', '2024-07-04', '2024-09-02', '2024-11-28', '2024-12-25',
  // 2025 (includes 2025-01-09 National Day of Mourning)
  '2025-01-01', '2025-01-09', '2025-01-20', '2025-02-17', '2025-04-18',
  '2025-05-26', '2025-06-19', '2025-07-04', '2025-09-01', '2025-11-27', '2025-12-25',
  // 2026
  '2026-01-01', '2026-01-19', '2026-02-16', '2026-04-03', '2026-05-25',
  '2026-06-19', '2026-07-03', '2026-09-07', '2026-11-26', '2026-12-25'
]);

export const US_EQUITY_EARLY_CLOSES = new Set([
  '2023-07-03', '2023-11-24',
  '2024-07-03', '2024-11-29', '2024-12-24',
  '2025-07-03', '2025-11-28', '2025-12-24',
  '2026-11-27', '2026-12-24'
]);

const nyFmt = new Intl.DateTimeFormat('en-US', {
  timeZone: 'America/New_York',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  weekday: 'short',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23'
});

const berlinFmt = new Intl.DateTimeFormat('en-US', {
  timeZone: 'Europe/Berlin',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  weekday: 'short',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23'
});

const WD_MAP = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 };

export function tzParts(t, fmt) {
  const p = Object.fromEntries(fmt.formatToParts(t).map((x) => [x.type, x.value]));
  const date = `${p.year}-${p.month}-${p.day}`;
  const w = WD_MAP[p.weekday];
  const m = +p.hour * 60 + +p.minute;
  return { date, w, hour: +p.hour, minute: +p.minute, second: +p.second, m };
}

export const nyClock = (t) => tzParts(t, nyFmt);
export const berlinClock = (t) => tzParts(t, berlinFmt);

export function isFullUsEquityDay(dateStr) {
  const d = new Date(`${dateStr}T12:00:00Z`).getUTCDay();
  if (d === 0 || d === 6) return false;
  if (US_EQUITY_HOLIDAYS.has(dateStr)) return false;
  if (US_EQUITY_EARLY_CLOSES.has(dateStr)) return false;
  return true;
}

const pos = (x) => Number.isFinite(x) && x > 0;
const mid = (q) => (q.bid + q.ask) / 2;

export function checkQuotes(quotes, { maxSpreadBps = 250 } = {}) {
  if (!Array.isArray(quotes) || quotes.length === 0) {
    throw new AdapterError('EMPTY_QUOTES', 'Quotes array is empty');
  }
  for (let i = 0; i < quotes.length; i++) {
    const q = quotes[i];
    if (!Number.isSafeInteger(q.t) || q.t < 1e11 || q.t >= 1e14) {
      throw new AdapterError('INVALID_QUOTE_TS', `Quote[${i}] invalid ms timestamp: ${q.t}`);
    }
    if (!pos(q.bid) || !pos(q.ask) || q.ask < q.bid) {
      throw new AdapterError('INVALID_QUOTE_BBO', `Quote[${i}] invalid bid/ask`, { q });
    }
    const spreadBps = ((q.ask - q.bid) / mid(q)) * 1e4;
    if (spreadBps > maxSpreadBps) {
      throw new AdapterError('EXCESSIVE_SPREAD', `Quote[${i}] spread ${spreadBps.toFixed(2)}bp > ${maxSpreadBps}bp`);
    }
    if (q.available_ts != null && (!Number.isSafeInteger(q.available_ts) || q.available_ts < q.t)) {
      throw new AdapterError('INVALID_AVAILABLE_TS', `Quote[${i}] available_ts < t`);
    }
    if (i > 0) {
      const prev = quotes[i - 1];
      if (q.t < prev.t) {
        throw new AdapterError('OUT_OF_ORDER_QUOTES', `Quotes out of order at ${i}: ${prev.t} -> ${q.t}`);
      }
      if (q.t === prev.t) {
        // Only allow equal timestamp when strictly monotonic integer seq/updateId is provided on both
        if (
          !Number.isSafeInteger(prev.seq) ||
          !Number.isSafeInteger(q.seq) ||
          q.seq <= prev.seq
        ) {
          throw new AdapterError(
            'AMBIGUOUS_SAME_TS_SEQUENCE',
            `Duplicate quote timestamp ${q.t} at index ${i} without strictly increasing seq`
          );
        }
      }
    }
  }
}

export function computeAtrFromDaily(dailyBars, period) {
  if (!Array.isArray(dailyBars) || dailyBars.length < period + 1) {
    throw new AdapterError('INSUFFICIENT_DAILY_FOR_ATR', `Need >= ${period + 1} daily bars for ATR(${period})`);
  }
  const bars = dailyBars.slice(-(period + 1));
  let sumTr = 0;
  for (let i = 1; i < bars.length; i++) {
    const prev = bars[i - 1];
    const cur = bars[i];
    if (!pos(prev.c) || !pos(cur.h) || !pos(cur.l) || cur.h < cur.l) {
      throw new AdapterError('INVALID_DAILY_BAR_ATR', 'Invalid OHLC in daily ATR bars');
    }
    const tr = Math.max(cur.h - cur.l, Math.abs(cur.h - prev.c), Math.abs(cur.l - prev.c));
    sumTr += tr;
  }
  return sumTr / period;
}

export function ibs(sessions, quotes, opts = {}) {
  checkQuotes(quotes, opts);
  let entry = null;
  const out = [];
  let qi = 0;
  let lastCheck = 0;
  const historyDaily = [];

  for (const s of sessions) {
    if (!Number.isSafeInteger(s.check) || s.check <= lastCheck) {
      throw new AdapterError('INVALID_SESSION_ORDER', 'Session check timestamp not strictly increasing');
    }
    const ck = nyClock(s.check);
    if (!isFullUsEquityDay(ck.date)) {
      throw new AdapterError(
        'NON_TRADING_OR_EARLY_CLOSE_DAY',
        `IBS rejected session on ${ck.date} (weekday=${ck.w}) — not a full US RTH trading day`
      );
    }
    if (ck.hour !== 15 || ck.minute !== 55 || ck.second !== 0) {
      throw new AdapterError(
        'INVALID_IBS_DECISION_CLOCK',
        `IBS decision clock must be 15:55:00 NY, got ${ck.hour}:${ck.minute}:${ck.second} on ${ck.date}`
      );
    }
    if (!Array.isArray(s.bars) || s.bars.length !== 77) {
      throw new AdapterError('INCOMPLETE_RTH_BARS', `IBS requires 77 5m bars (09:30..15:50), got ${s.bars?.length}`);
    }
    const firstBarClock = nyClock(s.bars[0].t);
    if (firstBarClock.date !== ck.date || firstBarClock.hour !== 9 || firstBarClock.minute !== 30) {
      throw new AdapterError(
        'INVALID_RTH_OPEN_BAR',
        `First bar must be 09:30 NY on ${ck.date}, got ${firstBarClock.date} ${firstBarClock.hour}:${firstBarClock.minute}`
      );
    }
    for (let i = 0; i < 77; i++) {
      const b = s.bars[i];
      if (
        b.t !== s.check - (77 - i) * 5 * M ||
        !pos(b.h) ||
        !pos(b.l) ||
        !pos(b.c) ||
        (b.o != null && (!pos(b.o) || b.h < b.o || b.l > b.o)) ||
        b.h < b.c ||
        b.c < b.l
      ) {
        throw new AdapterError('CORRUPT_RTH_BAR', `Invalid 5m RTH bar at index ${i} on ${ck.date}`);
      }
    }
    lastCheck = s.check;

    const H = Math.max(...s.bars.map((x) => x.h));
    const L = Math.min(...s.bars.map((x) => x.l));
    const C = s.bars.at(-1).c;
    const score = H > L ? (C - L) / (H - L) : null;

    // Causal ATR20 computation from priorDaily or accumulated history
    let causalAtr20 = null;
    if (Array.isArray(s.priorDaily) && s.priorDaily.length >= 21) {
      if (s.priorDaily.some((d) => d.t >= s.bars[0].t)) {
        throw new AdapterError('LOOKAHEAD_ATR_DAILY', 'priorDaily contains bar >= session open');
      }
      causalAtr20 = computeAtrFromDaily(s.priorDaily, 20);
    } else if (historyDaily.length >= 21) {
      causalAtr20 = computeAtrFromDaily(historyDaily, 20);
    } else if (pos(s.atr20) && opts.allowExternalAtrFallback) {
      causalAtr20 = s.atr20;
    }
    historyDaily.push({ t: s.bars[0].t, h: H, l: L, c: C });

    const decisionAvailable = Math.max(s.check, s.available_ts ?? s.check);
    const action = score !== null && (entry ? score > 0.5 : score < 0.1);
    if (!action) continue;

    while (qi < quotes.length && (quotes[qi].available_ts ?? quotes[qi].t) <= decisionAvailable) qi++;
    const fill = quotes[qi];
    if (!fill || fill.t >= s.check + 5 * M) {
      out.push({ status: 'NO_QUOTE', t: s.check, date: ck.date });
      continue;
    }
    if (entry) {
      out.push({
        entry,
        exit: { t: fill.t, p: fill.bid, score, date: ck.date },
        grossRet: fill.bid / entry.p - 1
      });
      entry = null;
    } else {
      if (!pos(causalAtr20)) {
        out.push({ status: 'ATR_UNAVAILABLE_FAIL_CLOSED', t: s.check, date: ck.date });
        continue;
      }
      entry = { t: fill.t, p: fill.ask, score, riskScale: 1 / causalAtr20, atr20: causalAtr20, date: ck.date };
    }
  }
  return { out, open: entry };
}

export function turnaround(weeks, quotes, opts = {}) {
  const { includeLive = true, minLatencyMs = 1 } = opts;
  checkQuotes(quotes, opts);
  const out = [];

  for (const w of weeks) {
    const n = includeLive ? 39 : 40;
    if (!Array.isArray(w.daily) || w.daily.length < n) {
      throw new AdapterError('INSUFFICIENT_DAILY_BARS', `Need ${n} daily bars for Turnaround Tuesday`);
    }
    const a = w.daily.slice(-n);
    const startClock = berlinClock(w.start);
    const seenDates = new Set();
    for (let i = 0; i < a.length; i++) {
      const d = a[i];
      if (!Number.isSafeInteger(d.t) || !pos(d.close) || d.t >= w.start) {
        throw new AdapterError('INVALID_TURNAROUND_DAILY_BAR', `Daily bar ${i} invalid or >= week start`);
      }
      const dc = berlinClock(d.t);
      if (dc.w === 0 || dc.w === 6) {
        throw new AdapterError('WEEKEND_DAILY_BAR', `Daily bar ${i} falls on weekend ${dc.date}`);
      }
      if (seenDates.has(dc.date)) {
        throw new AdapterError('DUPLICATE_DAILY_DATE', `Multiple bars on same date ${dc.date} (e.g. 1m bars passed as daily)`);
      }
      seenDates.add(dc.date);
      if (i > 0 && d.t - a[i - 1].t < 18 * H) {
        throw new AdapterError(
          'DAILY_BAR_SPACING_VIOLATION',
          `Daily bars ${i - 1}->${i} spaced by ${(d.t - a[i - 1].t) / M}m (< 18h)`
        );
      }
    }

    const b = quotes.filter((x) => x.t >= w.start && x.t < w.deadline);
    const trigIdx = b.findIndex((x) => {
      const z = berlinClock(x.t);
      const sma = (a.reduce((s, r) => s + r.close, 0) + (includeLive ? mid(x) : 0)) / 40;
      return z.w === 1 && z.m >= 545 && mid(x) < sma;
    });
    if (trigIdx < 0) continue;

    const trigger = b[trigIdx];
    const triggerAvail = Math.max(trigger.t, trigger.available_ts ?? trigger.t);
    // Causal fill: strictly AFTER trigger quote and minimum decision latency
    const fill = b.find((x, idx) => idx > trigIdx && x.t >= triggerAvail + minLatencyMs);
    if (!fill) {
      out.push({
        trigger: { t: trigger.t, mid: mid(trigger) },
        status: 'NO_CAUSAL_FOLLOWUP_QUOTE',
        nonCausalSameTickDiagnostic: { t: trigger.t, p: trigger.ask }
      });
      continue;
    }

    const exit = quotes.find((x) => x.t >= w.deadline && x.t < w.deadline + 5 * M);
    if (!exit || berlinClock(exit.t).w !== 2) {
      out.push({
        trigger: { t: trigger.t, mid: mid(trigger) },
        entry: { t: fill.t, p: fill.ask },
        status: 'EXIT_DATA_BLOCKED'
      });
      continue;
    }
    out.push({
      trigger: { t: trigger.t, mid: mid(trigger), berlinDate: startClock.date },
      entry: { t: fill.t, p: fill.ask },
      exit: { t: exit.t, p: exit.bid },
      notional: 10_000,
      sma: includeLive ? '39+live' : '40 closed',
      grossRet: exit.bid / fill.ask - 1,
      nonCausalSameTickDiagnostic: { t: trigger.t, p: trigger.ask, grossRet: exit.bid / trigger.ask - 1 }
    });
  }
  return out;
}

export function rangeBreakout(days, quotes, opts = {}) {
  const {
    maxRangeGapMs = 60_000,
    minRangeMinuteCoverage = 0.95,
    brokerClockFn = berlinClock
  } = opts;
  checkQuotes(quotes, opts);
  const out = [];

  for (const d of days) {
    const sc = brokerClockFn(d.start);
    const cc = brokerClockFn(d.cut);
    const ec = brokerClockFn(d.end);
    if (sc.m !== 180 || cc.m !== 360 || ec.m !== 1080 || d.cut <= d.start || d.end <= d.cut) {
      out.push({ day: d.start, status: 'INVALID_SESSION_CLOCKS' });
      continue;
    }
    const b = quotes.filter((x) => x.t >= d.start && x.t < d.cut);
    if (!b.length || b[0].t > d.start + M || b.at(-1).t < d.cut - M) {
      out.push({ day: d.start, status: 'RANGE_DATA_BLOCKED' });
      continue;
    }

    // Check dense sub-window continuity across [d.start, d.cut)
    const totalMinutes = Math.round((d.cut - d.start) / M);
    const populatedMinutes = new Set(b.map((x) => Math.floor((x.t - d.start) / M)));
    let maxGap = b[0].t - d.start;
    for (let i = 1; i < b.length; i++) {
      maxGap = Math.max(maxGap, b[i].t - b[i - 1].t);
    }
    maxGap = Math.max(maxGap, d.cut - b.at(-1).t);

    if (
      populatedMinutes.size / totalMinutes < minRangeMinuteCoverage ||
      maxGap > maxRangeGapMs
    ) {
      out.push({
        day: d.start,
        status: 'RANGE_COVERAGE_GAP_BLOCKED',
        minuteCoverage: populatedMinutes.size / totalMinutes,
        maxGapMs: maxGap
      });
      continue;
    }

    const high = Math.max(...b.map((x) => mid(x)));
    const low = Math.min(...b.map((x) => mid(x)));
    if (!(high > low)) continue;

    let posState = null;
    const afterCut = quotes.filter((x) => x.t > d.cut && x.t <= d.end + M);
    for (let k = 0; k < afterCut.length; k++) {
      const x = afterCut[k];
      if (x.t >= d.end) {
        if (posState) {
          const exitPx = posState.side > 0 ? x.bid : x.ask;
          out.push({
            day: d.start,
            ...posState,
            end: x.t,
            exit: exitPx,
            why: 'TIME',
            grossRet: posState.side > 0 ? exitPx / posState.entry - 1 : posState.entry / exitPx - 1
          });
          posState = null;
        }
        break;
      }
      if (!posState) {
        const up = x.ask >= high;
        const down = x.bid <= low;
        if (up && down) {
          out.push({ day: d.start, status: 'DUAL_TOUCH_NO_IDENTIFICATION' });
          break;
        }
        if (up || down) {
          // Causal fill on trigger/next available quote without favorable mid assumption
          const fillPx = up ? Math.max(high, x.ask) : Math.min(low, x.bid);
          posState = {
            time: x.t,
            side: up ? 1 : -1,
            entry: fillPx,
            stop: up ? low : high,
            riskUnits: 100 / (high - low),
            high,
            low
          };
        }
      } else if (posState.side > 0 ? x.bid <= low : x.ask >= high) {
        const exitPx = posState.side > 0 ? Math.min(low, x.bid) : Math.max(high, x.ask);
        out.push({
          day: d.start,
          ...posState,
          end: x.t,
          exit: exitPx,
          why: 'STOP',
          grossRet: posState.side > 0 ? exitPx / posState.entry - 1 : posState.entry / exitPx - 1
        });
        posState = null;
        break;
      }
    }
    if (posState) out.push({ day: d.start, ...posState, status: 'EXIT_DATA_BLOCKED' });
  }
  return out;
}

export function monday(weeks, quotes, opts = {}) {
  const { includeEqual = false, anchor = 'open' } = opts;
  checkQuotes(quotes, opts);
  const out = [];

  for (const d of weeks) {
    // Never trust external validThuFriMon alone: verify canonical NY calendar & daily bars
    if (!Number.isSafeInteger(d.openTime) || !Number.isSafeInteger(d.closeTime)) {
      throw new AdapterError('INVALID_MONDAY_TIMESTAMPS', 'Missing openTime/closeTime');
    }
    const oc = nyClock(d.openTime);
    const cc = nyClock(d.closeTime);
    if (oc.w !== 1 || oc.hour !== 9 || oc.minute !== 30 || !isFullUsEquityDay(oc.date)) {
      out.push({ day: d.openTime, status: 'INVALID_MONDAY_RTH_CLOCK', date: oc.date });
      continue;
    }
    if (cc.date !== oc.date || cc.hour !== 16 || cc.minute !== 0) {
      out.push({ day: d.openTime, status: 'INVALID_MONDAY_CLOSE_CLOCK', date: oc.date });
      continue;
    }
    if (!Array.isArray(d.priorDaily) || d.priorDaily.length < 15) {
      out.push({ day: d.openTime, status: 'INSUFFICIENT_PRIOR_DAILY_FOR_MONDAY', date: oc.date });
      continue;
    }
    if (d.priorDaily.some((x) => x.t >= d.openTime)) {
      throw new AdapterError('MONDAY_LOOKAHEAD_DAILY', 'priorDaily contains bar >= Monday open');
    }
    const thu = d.priorDaily.at(-2);
    const fri = d.priorDaily.at(-1);
    const thuC = nyClock(thu.t);
    const friC = nyClock(fri.t);
    if (
      !isFullUsEquityDay(thuC.date) ||
      !isFullUsEquityDay(friC.date) ||
      fri.t <= thu.t ||
      fri.t - thu.t > 4 * 24 * H
    ) {
      out.push({ day: d.openTime, status: 'INVALID_THU_FRI_SEQUENCE', date: oc.date });
      continue;
    }

    const atr14 = computeAtrFromDaily(d.priorDaily, 14);
    const thuHigh = thu.h;
    const friHigh = fri.h;
    const friLow = fri.l;
    if (!pos(d.open)) continue;
    if (!(includeEqual ? friHigh <= thuHigh : friHigh < thuHigh)) continue;
    if (!(d.open > friLow && d.open < friHigh)) continue;

    // Require completed first M5 bar [09:30, 09:35)
    if (!d.firstM5 || d.firstM5.t !== d.openTime || !pos(d.firstM5.c) || !pos(d.firstM5.h)) {
      out.push({ day: d.openTime, status: 'MISSING_FIRST_M5_BAR', date: oc.date });
      continue;
    }

    const signal = d.openTime + 5 * M;
    const a = quotes.find((x) => (x.available_ts ?? x.t) > signal && x.t < Math.min(signal + M, d.closeTime));
    if (!a) {
      out.push({ day: d.openTime, status: 'ENTRY_DATA_BLOCKED', date: oc.date });
      continue;
    }
    const p = anchor === 'entry' ? a.bid : d.open;
    const stop = p + 0.1 * atr14;
    const target = p - atr14;
    if (a.ask >= stop || a.ask <= target) {
      out.push({ day: d.openTime, status: 'ENTRY_OUTSIDE_BRACKET', date: oc.date });
      continue;
    }
    const b = quotes.find((x) => x.t > a.t && (x.t >= d.closeTime || x.ask >= stop || x.ask <= target));
    if (!b || b.t > d.closeTime + M) {
      out.push({ day: d.openTime, status: 'EXIT_DATA_BLOCKED', date: oc.date });
      continue;
    }
    const why = b.t >= d.closeTime ? 'TIME' : b.ask >= stop ? 'STOP' : 'TARGET';
    out.push({
      date: oc.date,
      anchor,
      entry: { t: a.t, p: a.bid },
      exit: { t: b.t, p: b.ask },
      stop,
      target,
      why,
      atr14,
      grossRet: a.bid / b.ask - 1,
      riskUnits: 100 / (stop - a.bid)
    });
  }
  return out;
}

export default () => ({
  ibs,
  turnaround,
  rangeBreakout,
  monday,
  nyClock,
  berlinClock,
  isFullUsEquityDay,
  checkQuotes,
  computeAtrFromDaily
});
