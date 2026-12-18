export default function ibsTransferV2(pages, funding, opts = {}) {
  const { strictMarkOnly = false } = opts;
  const D = 864e5;
  const H = 36e5;
  const cost = [0, 2, 5, 10, 20];
  const opt = [];
  const trades = [];
  const S = ['BTCUSDT', 'ETHUSDT'];
  const sum = (a) => a.reduce((s, x) => s + x, 0);

  for (const s of S) {
    const a = pages
      .filter((p) => p.k === 'h' && p.sym === s)
      .sort((x, y) => x.t - y.t)
      .flatMap((p) => p.data);
    const m = new Map(a.map((x) => [x[0], x]));
    const f = new Map(
      funding
        .filter((p) => p.sym === s)
        .flatMap((x) => x.data)
        .map((x) => [Math.round(x.fundingTime / H) * H, x])
    );
    if (m.size !== a.length || a.some((b, i) => b[0] !== a[0][0] + i * H)) {
      throw new Error(`IBS_TRANSFER_COVERAGE_ERROR: ${s}`);
    }

    function carry(start, end, pin) {
      let value = 0;
      let n = 0;
      let miss = 0;
      let entryBound = 0;
      let exitBound = 0;
      let entryBoundMiss = 0;
      let exitBoundMiss = 0;

      for (let t = Math.ceil(start / (8 * H)) * 8 * H; t <= end; t += 8 * H) {
        const x = f.get(t);
        if (!x) throw new Error(`IBS_MISSING_FUNDING_RATE: ${s} ${t}`);
        const hasMark = x.markPrice !== '' && x.markPrice != null && +x.markPrice > 0;
        if (strictMarkOnly && !hasMark) {
          throw new Error(`STRICT_MARK_MISSING: ${s} ${t}`);
        }
        const mark = +x.markPrice;
        const amt = hasMark ? -(+x.fundingRate) * mark / pin : 0;
        if (t === start) {
          if (hasMark) entryBound += amt;
          else entryBoundMiss++;
          continue;
        }
        if (t === end) {
          if (hasMark) exitBound += amt;
          else exitBoundMiss++;
          continue;
        }
        n++;
        if (hasMark) value += amt;
        else miss++;
      }
      return { value, n, miss, entryBound, exitBound, entryBoundMiss, exitBoundMiss };
    }

    for (const y of [2023, 2024, 2025, 2026]) {
      for (const lag of [0, 1]) {
        const lo = Date.UTC(y, 0, 1);
        const hi = Math.min(Date.UTC(y + 1, 0, 1), a.at(-1)[0] + H);
        const days = [];
        for (let t = lo; t < hi; t += D) {
          const z = Array.from({ length: 23 }, (_, i) => m.get(t + i * H));
          const ex = m.get(t + (23 + lag) * H);
          if (z.some((x) => !x) || !ex || ex[0] >= hi) continue;
          const high = Math.max(...z.map((x) => +x[2]));
          const low = Math.min(...z.map((x) => +x[3]));
          const c = +z.at(-1)[4];
          days.push({
            t,
            signal_close_ts: z.at(-1)[6],
            available_ts: z.at(-1)[6] + 1,
            exec: ex[0],
            o: +ex[1],
            ibs: high === low ? null : (c - low) / (high - low)
          });
        }
        for (const policy of ['IBS', 'LOW_1DAY', 'ALL_1DAY', 'ALWAYS_HOLD']) {
          let pos = null;
          const ev = [];
          const ticket = (aDay, bDay, forced) => {
            const C = carry(aDay.exec, bDay.exec, aDay.o);
            const gross = bDay.o / aDay.o - 1;
            ev.push({
              s,
              y,
              lag,
              policy,
              start: aDay.exec,
              end: bDay.exec,
              pin: aDay.o,
              pout: bDay.o,
              ibs: aDay.ibs,
              forced,
              gross,
              turn: 1 + bDay.o / aDay.o,
              fund: C
            });
          };
          for (let i = 0; i < days.length; i++) {
            const d = days[i];
            const last = i === days.length - 1;
            if (policy === 'LOW_1DAY' || policy === 'ALL_1DAY') {
              if (!last && (policy === 'ALL_1DAY' || (d.ibs !== null && d.ibs < 0.1))) {
                ticket(d, days[i + 1], false);
              }
              continue;
            }
            if (pos && (last || (policy === 'IBS' && d.ibs !== null && d.ibs > 0.5))) {
              ticket(pos, d, last);
              pos = null;
              continue;
            }
            if (!last && !pos && (policy === 'ALWAYS_HOLD' || (d.ibs !== null && d.ibs < 0.1))) {
              pos = d;
            }
          }
          trades.push(...ev);
          const gross = sum(ev.map((x) => x.gross));
          const turn = sum(ev.map((x) => x.turn));
          const fund = sum(ev.map((x) => x.fund.value));
          const missing = sum(ev.map((x) => x.fund.miss));
          const entryB = sum(ev.map((x) => x.fund.entryBound));
          const exitB = sum(ev.map((x) => x.fund.exitBound));
          const advBound = sum(ev.map((x) => Math.min(0, x.fund.entryBound) + Math.min(0, x.fund.exitBound)));
          const favBound = sum(ev.map((x) => Math.max(0, x.fund.entryBound) + Math.max(0, x.fund.exitBound)));
          const dayDen = Math.max(1, days.length - 1);
          opt.push({
            s,
            y,
            lag,
            policy,
            days: days.length,
            n: ev.length,
            exposureFraction: sum(ev.map((x) => (x.end - x.start) / D)) / dayDen,
            grossPct: 100 * gross,
            turn,
            fundInteriorPct: missing ? null : 100 * fund,
            entryBoundaryPct: 100 * entryB,
            exitBoundaryPct: 100 * exitB,
            fundingMissingMarks: missing,
            verifiedInteriorNetPct: missing ? null : cost.map((c) => 100 * (gross + fund - (turn * c) / 1e4)),
            verifiedAdverseBoundNetPct: missing ? null : cost.map((c) => 100 * (gross + fund + advBound - (turn * c) / 1e4)),
            verifiedFavorableBoundNetPct: missing ? null : cost.map((c) => 100 * (gross + fund + favBound - (turn * c) / 1e4)),
            priceOnlyNetPct: cost.map((c) => 100 * (gross - (turn * c) / 1e4)),
            forced: ev.filter((x) => x.forced).length
          });
        }
      }
    }
  }
  return { cost, opt, trades };
}
