export default function sessionV2(pages, opts = {}) {
  const { strictMarkOnly = false } = opts;
  const H = 36e5;
  const D = 24 * H;
  const Q = H / 4;
  const costs = [0, 2, 5, 10, 20];
  const sy = ['BTCUSDT', 'ETHUSDT'];
  const clocks = [10, 10.25, 11, 12];
  const fmt = new Intl.DateTimeFormat('en-US', {
    timeZone: 'America/New_York',
    hour: 'numeric',
    hourCycle: 'h23'
  });
  const req = (c, m) => {
    if (!c) throw new Error(`SESSION_FAIL_CLOSED: ${m}`);
  };
  const mean = (a) => a.reduce((s, v) => s + v, 0) / a.length;
  const sum = (a) => a.reduce((s, v) => s + v, 0);
  const records = [];
  const coverage = [];

  for (const symbol of sy) {
    for (const y of [2025, 2026]) {
      const lo = Date.UTC(y, 8, 1);
      const hi = Date.UTC(y, 10, 30);
      const subset = (k) =>
        pages
          .filter((x) => x.sym === symbol && x.y === y && x.k === k)
          .sort((a, b) => a.t - b.t)
          .flatMap((x) => x.data ?? []);
      const [fq, ss, ff] = ['q', 's', 'f'].map(subset);
      for (const [a, step] of [
        [fq, Q],
        [ss, H]
      ]) {
        req(
          a.length === (hi - lo) / step &&
            a.every(
              (b, i) =>
                b[0] === lo + step * i &&
                b[6] === b[0] + step - 1 &&
                +b[1] > 0 &&
                +b[4] > 0 &&
                +b[7] > 0
            ),
          `bar coverage ${symbol} ${y}`
        );
      }
      const F = new Map(ff.map((x) => [Math.round(x.fundingTime / H) * H, x]));
      req(
        F.size === (hi - lo) / (8 * H) &&
          ff.every(
            (x) =>
              x.symbol === symbol &&
              Math.abs(x.fundingTime - Math.round(x.fundingTime / H) * H) < 1000 &&
              Number.isFinite(+x.fundingRate)
          ),
        `funding coverage ${symbol} ${y}`
      );

      const at = (t) => fq[(t - lo) / Q];
      const st = (t) => ss[(t - lo) / H];
      const h = [];
      const flags = {
        days: 0,
        missingMarks: 0,
        entryBoundaries: 0,
        exitBoundaries: 0
      };

      for (let d = lo; d < hi; d += D) {
        const wd = new Date(d).getUTCDay();
        if (wd === 0 || wd === 6) continue;
        const t = [d + 13 * H, d + 14 * H].find((z) => +fmt.format(new Date(z)) === 9);
        req(t, 'NY clock');
        const s = st(t);
        const fp = [0, 1, 2, 3].map((i) => at(t + i * Q));
        const spotV = +s[7];
        const perpV = sum(fp.map((x) => +x[7]));
        const spotSide = Math.sign(+s[4] - +s[1]);
        const perpSide = Math.sign(+fp[3][4] - +fp[0][1]);

        if (h.length >= 20) {
          const vols = h.slice(-20);
          const sg = spotV > mean(vols.map((x) => x[0])) ? spotSide : 0;
          const pg = perpV > mean(vols.map((x) => x[1])) ? perpSide : 0;
          const rec = {
            date: new Date(d).toISOString().slice(0, 10),
            symbol,
            y,
            signal_close_ts: t + H - 1,
            available_ts: t + H,
            spot: sg,
            perp: pg,
            mom: perpSide,
            ungatedSpot: spotSide,
            fills: {}
          };

          for (const n of clocks) {
            for (const mode of ['exit13', 'hold2h']) {
              const start = t + (n - 9) * H;
              const end = mode === 'exit13' ? t + 4 * H : start + 2 * H;
              const pin = +at(start)[1];
              const pout = +at(end)[1];
              req(pin > 0 && pout > 0, 'invalid execution clock');
              let fund = 0;
              let entryBound = 0;
              let exitBound = 0;
              let missing = false;
              let entryBoundMissing = false;
              let exitBoundMissing = false;

              for (let k = Math.ceil(start / H) * H; k <= end; k += H) {
                if (k % (8 * H) !== 0) continue;
                const f = F.get(k);
                req(f, 'funding gap');
                const has = f.markPrice !== '' && f.markPrice != null && +f.markPrice > 0;
                if (strictMarkOnly && !has) {
                  throw new Error(`STRICT_MARK_MISSING at ${symbol} ${k}`);
                }
                const mark = has ? +f.markPrice : +at(k)[1];
                const amt = -(+f.fundingRate) * mark / pin;
                if (k === start) {
                  entryBound += amt;
                  entryBoundMissing ||= !has;
                  flags.entryBoundaries++;
                } else if (k === end) {
                  exitBound += amt;
                  exitBoundMissing ||= !has;
                  flags.exitBoundaries++;
                } else {
                  fund += amt;
                  missing ||= !has;
                  if (!has) flags.missingMarks++;
                }
              }

              rec.fills[`${n}_${mode}`] = {
                start,
                end,
                fill_ts: start,
                pin,
                pout,
                ret: pout / pin - 1,
                turn: 1 + pout / pin,
                fund,
                entryBound,
                exitBound,
                missing,
                entryBoundMissing,
                exitBoundMissing,
                priceProxyWarning: 'M0_BAR_OPEN_PROXY_NO_HISTORICAL_BBO'
              };
            }
          }
          flags.days++;
          records.push(rec);
        }
        h.push([spotV, perpV]);
      }
      coverage.push({ symbol, y, q: fq.length, s: ss.length, f: ff.length, ...flags });
    }
  }

  const stats = (rows, key, k, cb = 5) => {
    const x = rows.map((r) => {
      const f = r.fills[k];
      const z = r[key];
      const p = z * f.ret;
      const interior = z * f.fund;
      const eb = z * f.entryBound;
      const xb = z * f.exitBound;
      // 3-way boundary stress: interior only, adverse boundaries (worst sign), favorable boundaries (best sign)
      const adv = interior + Math.min(0, eb) + Math.min(0, xb);
      const fav = interior + Math.max(0, eb) + Math.max(0, xb);
      return {
        p,
        f: interior,
        eb,
        xb,
        adv,
        fav,
        t: Math.abs(z) * f.turn,
        z
      };
    });
    const gross = sum(x.map((v) => v.p));
    const fundInterior = sum(x.map((v) => v.f));
    const entryBound = sum(x.map((v) => v.eb));
    const exitBound = sum(x.map((v) => v.xb));
    const fundAdverse = sum(x.map((v) => v.adv));
    const fundFavorable = sum(x.map((v) => v.fav));
    const turn = sum(x.map((v) => v.t));
    const n = x.filter((v) => v.z).length;
    return {
      n,
      grossPct: gross * 100,
      fundInteriorPct: fundInterior * 100,
      entryBoundPct: entryBound * 100,
      exitBoundPct: exitBound * 100,
      turn,
      netPctInterior: costs.map((c) => 100 * (gross + fundInterior - (c / 1e4) * turn)),
      netPctAdverseBound: costs.map((c) => 100 * (gross + fundAdverse - (c / 1e4) * turn)),
      netPctFavorableBound: costs.map((c) => 100 * (gross + fundFavorable - (c / 1e4) * turn))
    };
  };

  const cells = [];
  for (const symbol of sy) {
    for (const y of [2025, 2026]) {
      const rows = records.filter((x) => x.symbol === symbol && x.y === y);
      for (const key of ['spot', 'perp', 'mom']) {
        for (const mode of ['exit13', 'hold2h']) {
          for (const clock of clocks) {
            cells.push({ symbol, y, signal: key, mode, clock, ...stats(rows, key, `${clock}_${mode}`) });
          }
        }
      }
    }
  }
  return { records, coverage, cells, costs };
}
