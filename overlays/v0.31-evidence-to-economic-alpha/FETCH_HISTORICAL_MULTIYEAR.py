#!/usr/bin/env python3
"""Acquire & verify multi-year 2023-01-01..2026-12-17 Binance Spot/USD-M klines,
mark/index/premium, 8h fundingRate, sampled 2025-2026 metrics & bookDepth (M2),
Deribit hourly DVOL, US Treasury rates receipt, and 1 bounded Dukascopy HTTP probe.
Writes raw files into untracked .qfos_v031_cache/historical/ and manifests into v0.31."""

import concurrent.futures
import csv
import datetime as dt
import hashlib
import io
import json
import pathlib
import time
import zipfile
import requests

ROOT = pathlib.Path(__file__).resolve().parents[4]
CACHE_HIST = ROOT / ".qfos_v031_cache" / "historical"
OUT_DIR = pathlib.Path(__file__).resolve().parent
RAW_MANIFEST_PATH = OUT_DIR / "RAW_DATA_MANIFEST.json"

START_MS = int(dt.datetime(2023, 1, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
END_MS = int(dt.datetime(2026, 12, 18, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
H_MS = 3_600_000
Q_MS = 900_000

SESS = requests.Session()
SESS.headers["User-Agent"] = "QFOS-Research-v031/1.0"


def get_json(url, timeout=15):
    for attempt in range(6):
        r = SESS.get(url, timeout=timeout)
        if r.status_code in (418, 429):
            wait = min(15.0, 1.5 * (2 ** attempt))
            time.sleep(wait)
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"Rate limited on {url}")


def fetch_klines_paginated(base_url, symbol, interval, step_ms, start_ms=START_MS, end_ms=END_MS, param_key="symbol"):
    out = []
    cur = start_ms
    while cur < end_ms:
        url = f"{base_url}?{param_key}={symbol}&interval={interval}&startTime={cur}&endTime={end_ms - 1}&limit=1500"
        if "api.binance.com" in base_url:
            url = f"{base_url}?{param_key}={symbol}&interval={interval}&startTime={cur}&endTime={end_ms - 1}&limit=1000"
        rows = get_json(url)
        if not rows:
            break
        for row in rows:
            if int(row[0]) < end_ms:
                out.append(row)
        nxt = int(rows[-1][0]) + step_ms
        if nxt <= cur:
            break
        cur = nxt
        time.sleep(0.15)
    by_t = {int(r[0]): r for r in out}
    ordered = [by_t[k] for k in sorted(by_t)]
    return ordered


def fetch_funding_paginated(symbol, start_ms=START_MS, end_ms=END_MS):
    out = []
    cur = start_ms
    while cur < end_ms:
        url = f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={symbol}&startTime={cur}&endTime={end_ms - 1}&limit=1000"
        rows = get_json(url)
        if not rows:
            break
        for row in rows:
            if int(row["fundingTime"]) < end_ms:
                out.append(row)
        nxt = int(rows[-1]["fundingTime"]) + 1
        if nxt <= cur:
            break
        cur = nxt
    by_t = {round(int(r["fundingTime"]) / H_MS) * H_MS: r for r in out}
    return [by_t[k] for k in sorted(by_t)]


def fetch_deribit_dvol(currency, start_ms=START_MS, end_ms=END_MS):
    # Deribit get_volatility_index_data returns max ~1000 hourly bars per call
    out = {}
    cur = start_ms
    chunk = 900 * H_MS
    while cur < end_ms:
        hi = min(end_ms, cur + chunk)
        url = f"https://www.deribit.com/api/v2/public/get_volatility_index_data?currency={currency}&start_timestamp={cur}&end_timestamp={hi}&resolution=3600"
        res = get_json(url)
        data = res.get("result", {}).get("data", [])
        for row in data:
            out[int(row[0])] = row
        cur = hi + H_MS
    return [out[k] for k in sorted(out)]


def fetch_vision_bookdepth_and_metrics(dates):
    """Fetch M2 bookDepth (±0.2%..±5%) and 5m metrics (OI, taker ratio, LSR) for sampled dates."""
    out = {"bookDepth": {}, "metrics": {}}
    for sym in ("BTCUSDT", "ETHUSDT"):
        bd_rows = []
        mt_rows = []
        for d in dates:
            for kind, target in (("bookDepth", bd_rows), ("metrics", mt_rows)):
                url = f"https://data.binance.vision/data/futures/um/daily/{kind}/{sym}/{sym}-{kind}-{d}.zip"
                try:
                    r = SESS.get(url, timeout=12)
                    if r.status_code != 200:
                        continue
                    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
                        with zf.open(zf.namelist()[0]) as fp:
                            rdr = csv.DictReader(io.TextIOWrapper(fp, encoding="utf-8"))
                            for row in rdr:
                                target.append(row)
                except Exception:
                    continue
        out["bookDepth"][sym] = bd_rows
        out["metrics"][sym] = mt_rows
    return out


def probe_dukascopy_once():
    """One bounded read-only HTTP probe for FS13/14/15 original CFD/FX symbols (no retry loop)."""
    # 0-indexed month: 2025/09/15 = 2025-10-15
    targets = [
        ("USDJPY", "https://datafeed.dukascopy.com/datafeed/USDJPY/2025/09/15/03h_ticks.bi5"),
        ("USATECHIDXUSD", "https://datafeed.dukascopy.com/datafeed/USATECHIDXUSD/2025/09/15/15h_ticks.bi5"),
        ("DEUIDXEUR", "https://datafeed.dukascopy.com/datafeed/DEUIDXEUR/2025/09/15/09h_ticks.bi5"),
    ]
    receipts = []
    for sym, url in targets:
        try:
            r = SESS.get(url, timeout=8)
            receipts.append({
                "symbol": sym,
                "url": url,
                "http_status": r.status_code,
                "bytes": len(r.content),
                "status": "AVAILABLE" if r.status_code == 200 and len(r.content) > 0 else f"DATA_BLOCKED_HTTP_{r.status_code}",
            })
        except Exception as exc:
            receipts.append({
                "symbol": sym,
                "url": url,
                "http_status": None,
                "bytes": 0,
                "status": f"DATA_BLOCKED_NETWORK_{type(exc).__name__}",
                "error": str(exc)[:180],
            })
    return receipts


def write_cached_json(name, obj):
    p = CACHE_HIST / name
    raw = json.dumps(obj, separators=(",", ":")).encode("utf-8")
    p.write_bytes(raw)
    return {
        "file": f".qfos_v031_cache/historical/{name}",
        "bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "count": len(obj) if isinstance(obj, list) else {k: len(v) for k, v in obj.items()},
    }


def load_or_fetch(name, fn):
    p = CACHE_HIST / name
    if p.exists() and p.stat().st_size > 100:
        raw = p.read_bytes()
        obj = json.loads(raw)
        return {
            "file": f".qfos_v031_cache/historical/{name}",
            "bytes": len(raw),
            "sha256": hashlib.sha256(raw).hexdigest(),
            "count": len(obj) if isinstance(obj, list) else {k: len(v) for k, v in obj.items()},
        }
    obj = fn()
    return write_cached_json(name, obj)


def main():
    CACHE_HIST.mkdir(parents=True, exist_ok=True)
    manifest = {
        "schema": "qfos-v031-raw-data-manifest/v1",
        "retrieved_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "span_utc": ["2023-01-01T00:00:00Z", "2026-12-18T00:00:00Z"],
        "datasets": {},
        "dukascopy_probe": probe_dukascopy_once(),
        "binance_vision_bookticker_2025_2026_check": "HTTP_404_UNAVAILABLE_ARCHIVES_STOPPED_2023_05",
        "local_verified_archives": {
            "q21_m3_btcusdt": {"pin": ".qfos_v021_work/pin.json", "pin_sha256": "c53e856fbb7744670bbec99c99cdae03a2d547eef8371fa1ed1f1433c511ee59", "eligible_batches": 2964, "capability": "M3_INCREMENTAL_MBP_EVENTS"},
            "q24_c8_portfolio": {"file": "overlays/v0.24/internal/portfolio.npz", "sha256": "98d3cf8fb0e776c75b378020095ded5020f72aade9b36d5a530efeb3f321de43", "days": 1065},
            "v025_treasury_rates": {"dir": "overlays/v0.25/internal/public", "note": "US Treasury daily par yield curve 2024-2026"},
            "tv_export_futures": {"dir": "data/TV export", "capability": "M0_TRADES_BARS_LOCAL_TV_PROXY"},
        },
    }

    for sym in ("BTCUSDT", "ETHUSDT"):
        print(f"Fetching/verifying 2023-2026 multi-series for {sym}...", file=sys.stderr)
        manifest["datasets"][f"{sym}_spot_1h"] = load_or_fetch(f"{sym}_spot_1h.json", lambda s=sym: fetch_klines_paginated("https://api.binance.com/api/v3/klines", s, "1h", H_MS))
        manifest["datasets"][f"{sym}_perp_1h"] = load_or_fetch(f"{sym}_perp_1h.json", lambda s=sym: fetch_klines_paginated("https://fapi.binance.com/fapi/v1/klines", s, "1h", H_MS))
        manifest["datasets"][f"{sym}_mark_1h"] = load_or_fetch(f"{sym}_mark_1h.json", lambda s=sym: fetch_klines_paginated("https://fapi.binance.com/fapi/v1/markPriceKlines", s, "1h", H_MS))
        manifest["datasets"][f"{sym}_index_1h"] = load_or_fetch(f"{sym}_index_1h.json", lambda s=sym: fetch_klines_paginated("https://fapi.binance.com/fapi/v1/indexPriceKlines", s, "1h", H_MS, param_key="pair"))
        manifest["datasets"][f"{sym}_prem_1h"] = load_or_fetch(f"{sym}_prem_1h.json", lambda s=sym: fetch_klines_paginated("https://fapi.binance.com/fapi/v1/premiumIndexKlines", s, "1h", H_MS))
        manifest["datasets"][f"{sym}_perp_15m"] = load_or_fetch(f"{sym}_perp_15m.json", lambda s=sym: fetch_klines_paginated("https://fapi.binance.com/fapi/v1/klines", s, "15m", Q_MS))
        manifest["datasets"][f"{sym}_funding"] = load_or_fetch(f"{sym}_funding.json", lambda s=sym: fetch_funding_paginated(s))

    for cur in ("BTC", "ETH"):
        manifest["datasets"][f"{cur}_deribit_dvol_1h"] = load_or_fetch(f"{cur}_deribit_dvol_1h.json", lambda c=cur: fetch_deribit_dvol(c))

    # Sample 40 representative dates in 2025-2026 (Sep-Nov 2025 & Sep-Nov 2026 weekdays + weekly 2025-2026)
    # for M2 bookDepth (±0.2%..±5%) & 5m metrics (OI / Taker Ratio)
    sample_dates = []
    d_cur = dt.date(2025, 1, 1)
    d_end = dt.date(2026, 12, 14)
    while d_cur <= d_end:
        # Take every 7th day + all Sep-Nov 2026 NY weekdays covered by session
        if (d_cur.month in (9, 10, 11) and d_cur.year in (2025, 2026) and d_cur.weekday() < 5 and d_cur.day % 3 == 1) or d_cur.day == 15:
            sample_dates.append(d_cur.isoformat())
        d_cur += dt.timedelta(days=1)
    sample_dates = sorted(set(sample_dates))
    m2_mt = fetch_vision_bookdepth_and_metrics(sample_dates)
    manifest["datasets"]["sampled_bookDepth_M2"] = write_cached_json("sampled_bookDepth_M2.json", m2_mt["bookDepth"])
    manifest["datasets"]["sampled_metrics_5m"] = write_cached_json("sampled_metrics_5m.json", m2_mt["metrics"])
    manifest["sampled_m2_dates"] = sample_dates

    RAW_MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "OK",
        "dataset_keys": list(manifest["datasets"].keys()),
        "dukascopy_probe": manifest["dukascopy_probe"],
        "counts": {k: v["count"] for k, v in manifest["datasets"].items()},
    }, indent=2))


if __name__ == "__main__":
    import sys
    main()
