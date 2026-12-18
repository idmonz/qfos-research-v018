import { createHash } from 'node:crypto';
import { readFile } from 'node:fs/promises';

export class PreflightError extends Error {
  constructor(code, message, details = {}) {
    super(`PREFLIGHT_FAIL_CLOSED [${code}]: ${message}`);
    this.name = 'PreflightError';
    this.code = code;
    this.details = details;
  }
}

export function sha256Hex(bufOrStr) {
  return createHash('sha256').update(bufOrStr).digest('hex');
}

export const EXPECTED_STACK_SHA256 =
  'c3db53b6f5118e49713f73c312dce81c07e7a3436514cfde5f4472038ee7eb24';

export function assertTimestampUnitMs(ts, label = 'timestamp') {
  if (!Number.isSafeInteger(ts) || ts <= 0) {
    throw new PreflightError('INVALID_TIMESTAMP', `${label} is not a positive safe integer: ${ts}`);
  }
  // Reject 16-digit microseconds (e.g. 1.7e15) or seconds (1.7e9) when milliseconds (1.7e12) are declared
  if (ts >= 1e14) {
    throw new PreflightError(
      'TIMESTAMP_UNIT_MICROSECONDS',
      `${label} looks like microseconds (${ts}); explicit provenance & conversion required`
    );
  }
  if (ts < 1e11) {
    throw new PreflightError(
      'TIMESTAMP_UNIT_SECONDS',
      `${label} looks like seconds (${ts}); milliseconds required`
    );
  }
}

export function concatenateStackMatrices(matrices) {
  const p1 = matrices?.['STACK_RETURN_MATRIX_PART1.csv'];
  const p2 = matrices?.['STACK_RETURN_MATRIX_PART2.csv'];
  const s1 = typeof p1 === 'string' ? p1 : p1?.content;
  const s2 = typeof p2 === 'string' ? p2 : p2?.content;
  if (typeof s1 !== 'string' || typeof s2 !== 'string') {
    throw new PreflightError('MISSING_STACK_MATRICES', 'Both STACK_RETURN_MATRIX_PART1.csv and PART2.csv are required');
  }
  const n1 = s1.replace(/\r\n/g, '\n');
  const n2 = s2.replace(/\r\n/g, '\n');
  const lines2 = n2.split('\n');
  const body2 = lines2.slice(1).join('\n');
  const prefix = n1.endsWith('\n') ? n1 : n1 + '\n';
  return prefix + body2;
}

export function verifyV030InputsPreflight(manifest, inputs, options = {}) {
  const { allowVendorRetentionDrift = false, expectedStackSha = EXPECTED_STACK_SHA256 } = options;
  if (!manifest || !Array.isArray(manifest.marketPages) || !Array.isArray(manifest.ibsFunding)) {
    throw new PreflightError('INVALID_MANIFEST', 'Manifest missing marketPages or ibsFunding');
  }
  if (!inputs || !Array.isArray(inputs.marketPages) || !Array.isArray(inputs.ibsFunding)) {
    throw new PreflightError('INVALID_INPUTS', 'inputs.json missing marketPages or ibsFunding');
  }
  if (inputs.marketPages.length !== manifest.marketPages.length) {
    throw new PreflightError(
      'PAGE_COUNT_MISMATCH',
      `marketPages count ${inputs.marketPages.length} != manifest ${manifest.marketPages.length}`
    );
  }
  if (inputs.ibsFunding.length !== manifest.ibsFunding.length) {
    throw new PreflightError(
      'FUNDING_PAGE_COUNT_MISMATCH',
      `ibsFunding count ${inputs.ibsFunding.length} != manifest ${manifest.ibsFunding.length}`
    );
  }

  const pageReports = [];
  for (let i = 0; i < manifest.marketPages.length; i++) {
    const exp = manifest.marketPages[i];
    const got = inputs.marketPages[i];
    if (!got || got.sym !== exp.sym || got.k !== exp.k || got.t !== exp.t) {
      throw new PreflightError('PAGE_IDENTITY_MISMATCH', `marketPages[${i}] identity mismatch`, { exp, got });
    }
    if (got.err != null || exp.err != null) {
      throw new PreflightError('PAGE_ERROR_PRESENT', `marketPages[${i}] contains error`, { err: got.err ?? exp.err });
    }
    const rows = got.data;
    if (!Array.isArray(rows) || rows.length !== exp.count) {
      throw new PreflightError(
        'ROW_COUNT_MISMATCH',
        `marketPages[${i}] (${exp.sym} ${exp.k} ${exp.t}) row count ${rows?.length} != ${exp.count}`
      );
    }
    // Check timestamp unit & monotonicity
    let prevTs = -1;
    for (let r = 0; r < rows.length; r++) {
      const row = rows[r];
      if (exp.k === 'f') {
        if (row.symbol !== exp.sym) {
          throw new PreflightError('FUNDING_SYMBOL_MISMATCH', `marketPages[${i}] row ${r} symbol=${row.symbol}`);
        }
        assertTimestampUnitMs(row.fundingTime, `marketPages[${i}].data[${r}].fundingTime`);
        if (row.fundingTime <= prevTs) {
          throw new PreflightError('NON_MONOTONIC_FUNDING', `marketPages[${i}] fundingTime not strictly increasing at ${r}`);
        }
        if (!Number.isFinite(+row.fundingRate)) {
          throw new PreflightError('INVALID_FUNDING_RATE', `marketPages[${i}] invalid fundingRate at ${r}`);
        }
        prevTs = row.fundingTime;
      } else {
        if (!Array.isArray(row) || row.length < 11) {
          throw new PreflightError('INVALID_KLINE_ROW', `marketPages[${i}] row ${r} malformed kline`);
        }
        assertTimestampUnitMs(row[0], `marketPages[${i}].data[${r}][0]`);
        assertTimestampUnitMs(row[6], `marketPages[${i}].data[${r}][6]`);
        if (row[0] <= prevTs) {
          throw new PreflightError('NON_MONOTONIC_KLINE', `marketPages[${i}] openTime not strictly increasing at ${r}`);
        }
        if (exp.step && r > 0 && row[0] - prevTs !== exp.step) {
          throw new PreflightError('KLINE_STEP_GAP', `marketPages[${i}] gap at ${r}: ${row[0] - prevTs} != ${exp.step}`);
        }
        if (!(+row[1] > 0 && +row[2] >= +row[3] && +row[4] > 0 && +row[7] >= 0)) {
          throw new PreflightError('INVALID_KLINE_VALUES', `marketPages[${i}] invalid OHLCV at ${r}`);
        }
        prevTs = row[0];
      }
    }
    const sha = sha256Hex(JSON.stringify(rows));
    const exactMatch = sha === exp.sha256;
    if (!exactMatch && !allowVendorRetentionDrift) {
      throw new PreflightError(
        'RAW_SHA256_MISMATCH',
        `marketPages[${i}] (${exp.sym} ${exp.k} ${exp.t}) sha256 ${sha} != expected ${exp.sha256}`
      );
    }
    pageReports.push({ kind: 'marketPages', index: i, sym: exp.sym, k: exp.k, t: exp.t, count: rows.length, exactMatch, sha256: sha, expectedSha256: exp.sha256 });
  }

  for (let i = 0; i < manifest.ibsFunding.length; i++) {
    const exp = manifest.ibsFunding[i];
    const got = inputs.ibsFunding[i];
    if (!got || got.sym !== exp.sym || got.t !== exp.t) {
      throw new PreflightError('IBS_FUNDING_IDENTITY_MISMATCH', `ibsFunding[${i}] identity mismatch`);
    }
    const rows = got.data;
    if (!Array.isArray(rows) || rows.length !== exp.count) {
      throw new PreflightError('IBS_FUNDING_COUNT_MISMATCH', `ibsFunding[${i}] count ${rows?.length} != ${exp.count}`);
    }
    let prevTs = -1;
    for (let r = 0; r < rows.length; r++) {
      assertTimestampUnitMs(rows[r].fundingTime, `ibsFunding[${i}].data[${r}].fundingTime`);
      if (rows[r].fundingTime <= prevTs) {
        throw new PreflightError('NON_MONOTONIC_IBS_FUNDING', `ibsFunding[${i}] non-monotonic at ${r}`);
      }
      prevTs = rows[r].fundingTime;
    }
    const sha = sha256Hex(JSON.stringify(rows));
    const exactMatch = sha === exp.sha256;
    if (!exactMatch && !allowVendorRetentionDrift) {
      throw new PreflightError('IBS_FUNDING_SHA_MISMATCH', `ibsFunding[${i}] sha256 ${sha} != ${exp.sha256}`);
    }
    pageReports.push({ kind: 'ibsFunding', index: i, sym: exp.sym, t: exp.t, count: rows.length, exactMatch, sha256: sha, expectedSha256: exp.sha256 });
  }

  // Verify aggregateTrades manifest if present
  if (Array.isArray(manifest.aggregateTrades)) {
    if (!Array.isArray(inputs.aggregateTrades) || inputs.aggregateTrades.length !== manifest.aggregateTrades.length) {
      throw new PreflightError('AGG_WINDOW_COUNT_MISMATCH', 'aggregateTrades window count mismatch');
    }
    for (let i = 0; i < manifest.aggregateTrades.length; i++) {
      const exp = manifest.aggregateTrades[i];
      const got = inputs.aggregateTrades[i];
      if (!got || got.symbol !== exp.symbol || got.t !== exp.t || got.end !== exp.end) {
        throw new PreflightError('AGG_IDENTITY_MISMATCH', `aggregateTrades[${i}] identity mismatch`);
      }
      const rows = got.d ?? [];
      if (rows.length !== exp.count) {
        if (!allowVendorRetentionDrift) {
          throw new PreflightError('AGG_COUNT_MISMATCH', `aggregateTrades[${i}] count ${rows.length} != ${exp.count}`);
        }
      }
      let prevA = -1;
      let prevT = -1;
      for (let r = 0; r < rows.length; r++) {
        const x = rows[r];
        assertTimestampUnitMs(x.T, `aggregateTrades[${i}].d[${r}].T`);
        if (x.T < got.t || x.T >= got.end) {
          throw new PreflightError('AGG_OUT_OF_WINDOW', `aggregateTrades[${i}] trade at ${x.T} outside [${got.t}, ${got.end})`);
        }
        if (r > 0 && (x.a !== prevA + 1 || x.T < prevT)) {
          throw new PreflightError('AGG_SEQUENCE_GAP', `aggregateTrades[${i}] sequence/time gap at ${r}: ${prevA} -> ${x.a}`);
        }
        prevA = x.a;
        prevT = x.T;
      }
      const sha = sha256Hex(JSON.stringify(rows));
      const exactMatch = sha === exp.sha256;
      if (!exactMatch && !allowVendorRetentionDrift && exp.count > 0) {
        throw new PreflightError('AGG_SHA_MISMATCH', `aggregateTrades[${i}] sha256 ${sha} != ${exp.sha256}`);
      }
      pageReports.push({
        kind: 'aggregateTrades',
        index: i,
        symbol: exp.symbol,
        t: exp.t,
        end: exp.end,
        stop: got.stop,
        expectedStop: exp.stop,
        count: rows.length,
        expectedCount: exp.count,
        exactMatch,
        sha256: sha,
        expectedSha256: exp.sha256
      });
    }
  }

  // Verify pinned STACK_RETURN_MATRIX SHA-256
  const concat = concatenateStackMatrices(inputs.matrices);
  const stackSha = sha256Hex(concat);
  if (stackSha !== expectedStackSha) {
    throw new PreflightError(
      'STACK_MATRIX_SHA_MISMATCH',
      `Concatenated STACK matrix SHA-256 ${stackSha} != expected ${expectedStackSha}`
    );
  }

  return {
    passed: true,
    stackSha256: stackSha,
    totalPagesChecked: pageReports.length,
    exactHashMatches: pageReports.filter((p) => p.exactMatch).length,
    driftPages: pageReports.filter((p) => !p.exactMatch),
    pageReports
  };
}

export async function runPreflightFromFiles(manifestPath, inputsPath, options = {}) {
  const manifest = JSON.parse(await readFile(manifestPath, 'utf8'));
  const inputs = JSON.parse(await readFile(inputsPath, 'utf8'));
  return verifyV030InputsPreflight(manifest, inputs, options);
}
