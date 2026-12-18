export default function microV2(windows, opts = {}) {
  const { maxEdgeGapMs = 5000, maxInternalGapMs = 5000 } = opts;
  const avg = (a) => a.reduce((s, x) => s + x, 0) / a.length;
  const q = (a, p) => [...a].sort((a, b) => a - b)[Math.ceil(p * a.length) - 1];
  const cov = (x, y) => {
    const u = avg(x);
    const v = avg(y);
    return avg(x.map((p, i) => (p - u) * (y[i] - v)));
  };
  const ols = (x, y) => {
    const a = cov(x, x);
    const b = cov(y, y);
    const c = cov(x, y);
    return a > 0 && b > 0 ? { beta: c / a, r2: (c * c) / (a * b), n: x.length } : null;
  };

  return windows
    .slice()
    .sort((a, b) => a.t - b.t || a.symbol.localeCompare(b.symbol))
    .map((w) => {
      const { symbol, t, end, stop, d } = w;
      const n = Array.isArray(d) ? d.length : 0;
      const hasSeqAndVals =
        n > 0 &&
        d.every(
          (x, i) =>
            Number.isSafeInteger(x.T) &&
            x.T >= t &&
            x.T < end &&
            +x.p > 0 &&
            +x.q > 0 &&
            typeof x.m === 'boolean' &&
            (!i || (x.a === d[i - 1].a + 1 && x.T >= d[i - 1].T))
        );
      const startGapMs = n > 0 ? d[0].T - t : end - t;
      const endGapMs = n > 0 ? end - d.at(-1).T : end - t;
      let maxInternalGap = 0;
      for (let i = 1; i < n; i++) {
        maxInternalGap = Math.max(maxInternalGap, d[i].T - d[i - 1].T);
      }
      const edgeOk =
        (w.hasPreTradeProof === true || startGapMs <= maxEdgeGapMs) &&
        (w.hasPostTradeProof === true || endGapMs <= maxEdgeGapMs) &&
        maxInternalGap <= maxInternalGapMs;
      const hasReceiveTs = n > 0 && d.every((x) => Number.isSafeInteger(x.receive_ts));

      const rejectReasons = [];
      if (stop !== 'end covered') rejectReasons.push(`STOP_STATUS_${stop}`);
      if (!hasSeqAndVals) rejectReasons.push('SEQ_OR_VALUE_FAILURE');
      if (!edgeOk) rejectReasons.push('BOUNDARY_OR_INTERNAL_GAP_EXCEEDED');

      const ok = rejectReasons.length === 0;
      const base = {
        symbol,
        t,
        end,
        stop,
        n,
        capability: 'M0_TRADES_BARS',
        timingNote: hasReceiveTs
          ? 'MEASURED_RECEIVE_TS'
          : 'SIMULATED_LATENCY_NO_HISTORICAL_RECEIVE_TS',
        startGapMs,
        endGapMs,
        maxInternalGapMs: maxInternalGap,
        coverageAccepted: ok,
        rejectReasons
      };
      if (!ok) return base;

      const dr = d.slice(1).map((x, i) => +x.p - +d[i].p);
      const c = cov(dr.slice(1), dr.slice(0, -1));
      const px = q(
        d.map((x) => +x.p),
        0.5
      );
      const bars = Array.from({ length: 60 }, () => ({ signed: 0, usd: 0, last: null }));
      for (const x of d) {
        const b = bars[Math.floor((x.T - t) / 5000)];
        const v = +x.p * +x.q;
        b.signed += (x.m ? -1 : 1) * v;
        b.usd += v;
        b.last = +x.p;
      }
      const v = [];
      const r = [];
      for (let i = 1; i < bars.length; i++) {
        const a = bars[i - 1];
        const b = bars[i];
        if (a.last === null || b.last === null) continue;
        v.push(b.signed / 1e5);
        r.push(1e4 * Math.log(b.last / a.last));
      }
      const contemporaneous = ols(v, r);
      const lead = ols(v.slice(0, -1), r.slice(1));
      const volume = d.reduce((s, x) => s + +x.q * +x.p, 0);
      return {
        ...base,
        px,
        rollCov: c,
        rollSpreadBp: c < 0 ? (2e4 * Math.sqrt(-c)) / px : null,
        contemporaneous,
        lead,
        volume
      };
    });
}
