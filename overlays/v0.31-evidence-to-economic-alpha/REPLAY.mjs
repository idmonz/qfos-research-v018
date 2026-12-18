import { readFile, writeFile } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { verifyV030InputsPreflight } from './preflight.mjs';
import sessionV2 from './session_v2.mjs';
import ibsTransferV2 from './ibs_transfer_v2.mjs';
import microV2 from './micro_v2.mjs';
import v30Session from '../v0.30-executable-strategy-lab/session.mjs';
import v30Ml from '../v0.30-executable-strategy-lab/ml.mjs';
import v30Ibs from '../v0.30-executable-strategy-lab/ibs_transfer.mjs';
import v30Micro from '../v0.30-executable-strategy-lab/micro.mjs';
import v30Lead from '../v0.30-executable-strategy-lab/micro_lead.mjs';
import v30Portfolio from '../v0.30-executable-strategy-lab/portfolio.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const V30 = resolve(HERE, '../v0.30-executable-strategy-lab');

function maxAbsJsonDiff(a, b) {
  if (typeof a === 'number' && typeof b === 'number') {
    if (!Number.isFinite(a) && !Number.isFinite(b)) return 0;
    return Math.abs(a - b);
  }
  if (Array.isArray(a) && Array.isArray(b)) {
    let m = 0;
    const n = Math.min(a.length, b.length);
    for (let i = 0; i < n; i++) m = Math.max(m, maxAbsJsonDiff(a[i], b[i]));
    return m;
  }
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    let m = 0;
    for (const k of Object.keys(a)) {
      if (k in b) m = Math.max(m, maxAbsJsonDiff(a[k], b[k]));
    }
    return m;
  }
  return a === b ? 0 : Infinity;
}

async function main() {
  const args = process.argv.slice(2);
  if (args.length < 1) {
    throw new Error('Usage: node REPLAY.mjs <inputs.json> [--out reconciliation.json] [--allow-agg-drift]');
  }
  const inputsPath = resolve(args[0]);
  const outIdx = args.indexOf('--out');
  const outPath = outIdx >= 0 ? resolve(args[outIdx + 1]) : null;
  const allowVendorRetentionDrift = args.includes('--allow-agg-drift');

  const manifest = JSON.parse(await readFile(resolve(V30, 'DATA_MANIFEST.json'), 'utf8'));
  const inputs = JSON.parse(await readFile(inputsPath, 'utf8'));

  // 1. Fail-closed preflight
  const preflight = verifyV030InputsPreflight(manifest, inputs, { allowVendorRetentionDrift });

  // 2. Run v0.30 modules from reconstructed raw inputs
  const s30 = v30Session(inputs.marketPages);
  const ml30 = v30Ml(inputs.marketPages);
  const ibs30 = v30Ibs(inputs.marketPages, inputs.ibsFunding);
  const micro30 = v30Micro(inputs.aggregateTrades);
  const lead30 = v30Lead(inputs.aggregateTrades);
  const pf30 = v30Portfolio(s30, inputs.matrices);

  // 3. Run v0.31 hardened causal & funding-boundary stress modules
  const s31 = sessionV2(inputs.marketPages);
  const ibs31 = ibsTransferV2(inputs.marketPages, inputs.ibsFunding);
  const micro31 = microV2(inputs.aggregateTrades);

  // 4. Compare against committed v0.30 outputs
  const refSession25 = JSON.parse(await readFile(resolve(V30, 'SESSION_RESULTS_2025.json'), 'utf8'));
  const refSession26 = JSON.parse(await readFile(resolve(V30, 'SESSION_RESULTS_2026.json'), 'utf8'));
  const refIbs = JSON.parse(await readFile(resolve(V30, 'IBS_RESULTS.json'), 'utf8'));
  const refMl = JSON.parse(await readFile(resolve(V30, 'ML_RESULTS.json'), 'utf8'));
  const refMicro = JSON.parse(await readFile(resolve(V30, 'MICRO_RESULTS.json'), 'utf8'));
  const refPf = JSON.parse(await readFile(resolve(V30, 'PORTFOLIO_RESULTS.json'), 'utf8'));

  const s25 = s30.cells.filter((c) => c.y === 2025);
  const s26 = s30.cells.filter((c) => c.y === 2026);
  const reconciliation = {
    schema: 'qfos-v031-raw-replay-reconciliation/v1',
    preflight: {
      passed: preflight.passed,
      stackSha256: preflight.stackSha256,
      totalPagesChecked: preflight.totalPagesChecked,
      exactHashMatches: preflight.exactHashMatches,
      driftPages: preflight.driftPages
    },
    v030_raw_to_output_parity: {
      session2025_maxAbsDiff: maxAbsJsonDiff(s25, refSession25.cells),
      session2026_maxAbsDiff: maxAbsJsonDiff(s26, refSession26.cells),
      ibs_maxAbsDiff: maxAbsJsonDiff(ibs30.opt, refIbs),
      ibs_exactJsonMatch: JSON.stringify(ibs30.opt) === JSON.stringify(refIbs),
      ml_maxAbsDiff: maxAbsJsonDiff(ml30.result, refMl),
      ml_exactJsonMatch: JSON.stringify(ml30.result) === JSON.stringify(refMl),
      micro_maxAbsDiff: maxAbsJsonDiff(micro30, refMicro.diagnostics),
      lead_maxAbsDiff: maxAbsJsonDiff(lead30.out, refMicro.lead),
      portfolio_exactJsonMatch: JSON.stringify(pf30.outputs) === JSON.stringify(refPf),
      portfolio_maxAbsDiff: maxAbsJsonDiff(pf30.outputs, refPf)
    },
    v031_funding_boundary_and_micro_stress: {
      session_coverage: s31.coverage,
      session_2026_eth_10_vs_12_boundary_stress: s31.cells.filter(
        (c) => c.symbol === 'ETHUSDT' && c.y === 2026 && c.signal === 'perp' && c.mode === 'hold2h'
      ),
      ibs_2026_eth_lag0_vs_lag1_boundary_stress: ibs31.opt.filter(
        (o) => o.s === 'ETHUSDT' && o.y === 2026 && o.policy === 'IBS'
      ),
      micro_v2_summary: micro31.map((w) => ({
        symbol: w.symbol,
        t: w.t,
        n: w.n,
        capability: w.capability,
        timingNote: w.timingNote,
        coverageAccepted: w.coverageAccepted,
        rejectReasons: w.rejectReasons,
        startGapMs: w.startGapMs,
        endGapMs: w.endGapMs,
        maxInternalGapMs: w.maxInternalGapMs
      }))
    }
  };

  if (outPath) {
    await writeFile(outPath, JSON.stringify(reconciliation, null, 2) + '\n', 'utf8');
  }
  console.log(JSON.stringify(reconciliation, null, 2));
}

main();
