import { readFileSync } from 'node:fs';
import { writeFileSync } from 'node:fs';

export function auditV030MlAndPortfolio(v30Dir, outPath = null) {
  const mlRes = JSON.parse(readFileSync(`${v30Dir}/ML_RESULTS.json`, 'utf8'));
  const pfRes = JSON.parse(readFileSync(`${v30Dir}/PORTFOLIO_RESULTS.json`, 'utf8'));
  const pfLedgerText = readFileSync(`${v30Dir}/PORTFOLIO_MATRIX.jsonl`, 'utf8').trim();
  const pfRows = pfLedgerText ? pfLedgerText.split('\n').map((l) => JSON.parse(l)) : [];

  const mlAudit = (mlRes.result || []).map((row) => {
    const g2 = row.costGrid?.find((c) => c.f === 2);
    const g5 = row.costGrid?.find((c) => c.f === 5);
    return {
      symbol: row.symbol,
      name: row.name,
      trainN: row.trainN,
      testN: row.testN,
      returnR2VsZero: row.returnR2VsZero,
      pricePersistenceR2: row.pricePersistenceR2,
      net2bpPct: g2?.netPct ?? null,
      n2bp: g2?.n ?? null,
      net5bpPct: g5?.netPct ?? null,
      n5bp: g5?.n ?? null
    };
  });

  const pfAudit = (pfRes.outputs || []).map((out) => {
    if (out.status) return out;
    const rows = pfRows.filter((r) => r.y === out.y && r.fee === out.fee && r.core === out.core && r.reg === out.reg);
    const sumMixAdd = rows.reduce((s, r) => s + r.mix, 0) * 100;
    const compMix = (rows.reduce((nav, r) => nav * (1 + r.mix), 1) - 1) * 100;
    const sumCoreAdd = rows.reduce((s, r) => s + r.C, 0) * 100;
    const compCore = (rows.reduce((nav, r) => nav * (1 + r.C), 1) - 1) * 100;
    const sumBaseAdd = rows.reduce((s, r) => s + r.base, 0) * 100;
    const compBase = (rows.reduce((nav, r) => nav * (1 + r.base), 1) - 1) * 100;
    const esSampleCount = Math.ceil(rows.length * 0.05);
    return {
      y: out.y,
      fee: out.fee,
      core: out.core,
      reg: out.reg,
      n: rows.length,
      es05TailSampleCount: esSampleCount,
      es05LowSampleWarning: esSampleCount < 10,
      reportedMixPct: out.mix?.pct,
      recomputedAddMixPct: sumMixAdd,
      compoundedMixNavPct: compMix,
      addVsCompDiffPp: compMix - sumMixAdd,
      reportedCoreFullPct: out.coreFull?.pct,
      compoundedCoreFullPct: compCore,
      reportedBasePct: out.base?.pct,
      compoundedBasePct: compBase,
      maxAccountingError: out.maxAccountingError
    };
  });

  const report = {
    schema: 'qfos-v031-ml-portfolio-audit/v1',
    ml_code_findings: [
      'v0.30/ml.mjs line 229 defines unused dead helper `sd=a=>Math.sqrt(avg(a.map(x=>(x-avg(a.slice(0,0)))**2)))` (returns NaN if called; not invoked in main loop).',
      'v0.30/ml.mjs enforces 1h decision-to-execution lag (`p=x[i+2][1]`, `q=x[i+3][1]`) and purges `train` at `t+3H < T` and `test` at `t+H >= T`, which is causally clean for OHLCV, but omits 8h funding rates across holding periods and assumes additive fixed-notional bps rather than compounded NAV.'
    ],
    portfolio_code_findings: [
      'v0.30/portfolio.mjs uses additive daily returns (`s+=v`) rather than compounded NAV, uses fixed 75/25 notional mix without contract-level order netting or collateral checks, and reports ES05 over n=61 (tail k=4) and n=33 (tail k=2) where small-sample quantile variance is very large.',
      'v0.30/portfolio.mjs missed 2026 overlap because it only joined Sep-Nov session dates (when v0.29 STACK had EQ1/EQ2 empty after 2026-06-29), whereas v0.29 STACK has 2026 H1 (180 days) and v0.24 portfolio.npz covers all of 2026-01-01..2026-11-30.'
    ],
    mlAudit,
    pfAudit
  };
  if (outPath) writeFileSync(outPath, JSON.stringify(report, null, 2) + '\n', 'utf8');
  return report;
}

if (import.meta.url === `file://${process.argv[1]?.replace(/\\/g, '/')}` || process.argv[1]?.endsWith('ml_portfolio_audit.mjs')) {
  const v30Dir = process.argv[2] || '../v0.30-executable-strategy-lab';
  const outPath = process.argv[3] || null;
  const res = auditV030MlAndPortfolio(v30Dir, outPath);
  if (!outPath) console.log(JSON.stringify(res, null, 2));
}
