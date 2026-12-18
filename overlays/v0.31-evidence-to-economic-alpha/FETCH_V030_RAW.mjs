import { readFile, writeFile, mkdir } from 'node:fs/promises';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { sha256Hex } from './preflight.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
const V30 = resolve(HERE, '../v0.30-executable-strategy-lab');
const V29 = resolve(HERE, '../v0.29-liquidity-intelligence');
const DEFAULT_OUT = resolve(HERE, '../../../.qfos_v031_cache/v030_inputs.json');

async function getJson(url) {
  const res = await fetch(url, { headers: { 'User-Agent': 'QFOS-Research-v031/1.0' } });
  if (!res.ok) {
    const txt = await res.text();
    throw new Error(`HTTP ${res.status} on ${url}: ${txt.slice(0, 200)}`);
  }
  return await res.json();
}

async function fetchKlineOrFundingPage(p, limitOverride = null) {
  const end = p.end ?? p.t + p.n * p.step - 1;
  const limit = limitOverride ?? p.n;
  let url;
  if (p.k === 'h') {
    url = `https://fapi.binance.com/fapi/v1/klines?symbol=${p.sym}&interval=1h&startTime=${p.t}&endTime=${end}&limit=${limit}`;
  } else if (p.k === 'q') {
    url = `https://fapi.binance.com/fapi/v1/klines?symbol=${p.sym}&interval=15m&startTime=${p.t}&endTime=${end}&limit=${limit}`;
  } else if (p.k === 's') {
    url = `https://api.binance.com/api/v3/klines?symbol=${p.sym}&interval=1h&startTime=${p.t}&endTime=${end}&limit=${limit}`;
  } else if (p.k === 'f' || !p.k) {
    url = `https://fapi.binance.com/fapi/v1/fundingRate?symbol=${p.sym}&startTime=${p.t}&endTime=${end}&limit=${limit}`;
  } else {
    throw new Error(`Unsupported page kind: ${p.k}`);
  }
  return await getJson(url);
}

async function fetchAggTradeWindow(w) {
  const pageLimit = w.pageLimit ?? 15;
  const out = [];
  let stop = 'not started';
  let first = await getJson(
    `https://fapi.binance.com/fapi/v1/aggTrades?symbol=${w.symbol}&startTime=${w.t}&endTime=${w.end - 1}&limit=1000`
  );
  if (!Array.isArray(first) || first.length === 0) {
    return { ...w, stop: 'empty/invalid response', d: [] };
  }
  let page = 1;
  let batch = first;
  while (true) {
    for (const row of batch) {
      if (row.T >= w.end) {
        stop = 'end covered';
        return { ...w, stop, d: out };
      }
      if (row.T >= w.t) out.push(row);
    }
    if (batch.length < 1000) {
      stop = 'end covered';
      break;
    }
    if (page >= pageLimit) {
      stop = 'page limit';
      break;
    }
    const nextId = batch.at(-1).a + 1;
    batch = await getJson(
      `https://fapi.binance.com/fapi/v1/aggTrades?symbol=${w.symbol}&fromId=${nextId}&limit=1000`
    );
    page++;
    if (!Array.isArray(batch) || batch.length === 0) {
      stop = 'empty continuation';
      break;
    }
  }
  return { ...w, stop, d: out };
}

async function runPool(items, worker, concurrency = 4) {
  const results = new Array(items.length);
  let idx = 0;
  async function next() {
    while (idx < items.length) {
      const i = idx++;
      results[i] = await worker(items[i], i);
    }
  }
  await Promise.all(Array.from({ length: concurrency }, next));
  return results;
}

async function main() {
  const outPath = process.argv[2] ? resolve(process.argv[2]) : DEFAULT_OUT;
  const manifest = JSON.parse(await readFile(resolve(V30, 'DATA_MANIFEST.json'), 'utf8'));
  const part1 = await readFile(resolve(V29, 'STACK_RETURN_MATRIX_PART1.csv'), 'utf8');
  const part2 = await readFile(resolve(V29, 'STACK_RETURN_MATRIX_PART2.csv'), 'utf8');

  console.error(`Fetching ${manifest.marketPages.length} marketPages...`);
  const marketPages = await runPool(
    manifest.marketPages,
    async (p) => {
      const data = await fetchKlineOrFundingPage(p);
      return { ...p, data };
    },
    4
  );

  console.error(`Fetching ${manifest.ibsFunding.length} ibsFunding pages...`);
  const ibsFunding = await runPool(
    manifest.ibsFunding,
    async (p) => {
      const data = await fetchKlineOrFundingPage(p, 800);
      return { ...p, data };
    },
    4
  );

  console.error(`Fetching ${manifest.aggregateTrades.length} aggTrades windows...`);
  const aggregateTrades = await runPool(
    manifest.aggregateTrades,
    async (w) => {
      try {
        return await fetchAggTradeWindow(w);
      } catch (err) {
        return { ...w, stop: `fetch_error: ${err.message}`, d: [] };
      }
    },
    2
  );

  const inputs = {
    retrievedAtUtc: new Date().toISOString(),
    marketPages,
    ibsFunding,
    aggregateTrades,
    matrices: {
      'STACK_RETURN_MATRIX_PART1.csv': part1,
      'STACK_RETURN_MATRIX_PART2.csv': part2
    }
  };

  await mkdir(dirname(outPath), { recursive: true });
  await writeFile(outPath, JSON.stringify(inputs), 'utf8');

  let mpExact = 0;
  let ibsExact = 0;
  let aggExact = 0;
  const drift = [];
  for (let i = 0; i < manifest.marketPages.length; i++) {
    const h = sha256Hex(JSON.stringify(marketPages[i].data));
    if (h === manifest.marketPages[i].sha256) mpExact++;
    else drift.push({ kind: 'marketPages', i, sym: manifest.marketPages[i].sym, k: manifest.marketPages[i].k, t: manifest.marketPages[i].t, expected: manifest.marketPages[i].sha256, got: h, count: marketPages[i].data.length, expectedCount: manifest.marketPages[i].count });
  }
  for (let i = 0; i < manifest.ibsFunding.length; i++) {
    const h = sha256Hex(JSON.stringify(ibsFunding[i].data));
    if (h === manifest.ibsFunding[i].sha256) ibsExact++;
    else drift.push({ kind: 'ibsFunding', i, sym: manifest.ibsFunding[i].sym, t: manifest.ibsFunding[i].t, expected: manifest.ibsFunding[i].sha256, got: h, count: ibsFunding[i].data.length, expectedCount: manifest.ibsFunding[i].count });
  }
  for (let i = 0; i < manifest.aggregateTrades.length; i++) {
    const h = sha256Hex(JSON.stringify(aggregateTrades[i].d));
    if (h === manifest.aggregateTrades[i].sha256) aggExact++;
    else drift.push({ kind: 'aggregateTrades', i, symbol: manifest.aggregateTrades[i].symbol, t: manifest.aggregateTrades[i].t, expected: manifest.aggregateTrades[i].sha256, got: h, count: aggregateTrades[i].d.length, expectedCount: manifest.aggregateTrades[i].count, stop: aggregateTrades[i].stop, expectedStop: manifest.aggregateTrades[i].stop });
  }

  console.log(JSON.stringify({
    outPath,
    marketPagesExact: `${mpExact}/${manifest.marketPages.length}`,
    ibsFundingExact: `${ibsExact}/${manifest.ibsFunding.length}`,
    aggTradesExact: `${aggExact}/${manifest.aggregateTrades.length}`,
    driftCount: drift.length,
    drift
  }, null, 2));
}

main();
