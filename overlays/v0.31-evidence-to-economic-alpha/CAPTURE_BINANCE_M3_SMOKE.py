#!/usr/bin/env python3
"""Bounded 90s read-only public Binance USD-M M3 (depth@100ms + bookTicker + aggTrade) capture
for BTCUSDT and ETHUSDT with official REST snapshot synchronization and L0/M3 preflight.
Research only; zero API keys, zero orders, zero background daemon."""

import asyncio
import gzip
import hashlib
import json
import math
import pathlib
import statistics
import sys
import time
import requests
import websockets

ROOT = pathlib.Path(__file__).resolve().parents[4]
CACHE_DIR = ROOT / ".qfos_v031_cache" / "m3_capture"
OUT_JSONL_GZ = CACHE_DIR / "dual_m3_smoke.jsonl.gz"
OUT_SUMMARY = pathlib.Path(__file__).resolve().parent / "LIVE_M3_DUAL_SMOKE_RECEIPT.json"

SYMBOLS = ["BTCUSDT", "ETHUSDT"]
DURATION_SEC = 90


def sync_book(snapshot_asks, snapshot_bids, last_update_id, buffered_depths):
    asks = {float(p): float(q) for p, q in snapshot_asks if float(q) > 0}
    bids = {float(p): float(q) for p, q in snapshot_bids if float(q) > 0}
    prev_u = None
    synced = False
    applied = []
    for ev in buffered_depths:
        U = int(ev["U"])
        u = int(ev["u"])
        pu = int(ev["pu"])
        if u <= last_update_id:
            continue
        if not synced:
            if U <= last_update_id + 1 <= u:
                synced = True
            else:
                continue
        else:
            if pu != prev_u:
                return None, f"SEQUENCE_BREAK_PU_{pu}_NE_{prev_u}"
        before_bids = sorted(((p, q) for p, q in bids.items() if q > 0), reverse=True)[:20]
        before_asks = sorted(((p, q) for p, q in asks.items() if q > 0))[:20]
        for p_str, q_str in ev.get("b", []):
            p, q = float(p_str), float(q_str)
            if q == 0:
                bids.pop(p, None)
            else:
                bids[p] = q
        for p_str, q_str in ev.get("a", []):
            p, q = float(p_str), float(q_str)
            if q == 0:
                asks.pop(p, None)
            else:
                asks.pop(p, None)
                asks[p] = q
        after_bids = sorted(((p, q) for p, q in bids.items() if q > 0), reverse=True)[:20]
        after_asks = sorted(((p, q) for p, q in asks.items() if q > 0))[:20]
        if after_bids and after_asks and after_bids[0][0] < after_asks[0][0]:
            applied.append({
                "E": int(ev["E"]),
                "T": int(ev.get("T", ev["E"])),
                "rx": int(ev["_rx_ms"]),
                "U": U,
                "u": u,
                "pu": pu,
                "before_top": [before_bids[0], before_asks[0]] if before_bids and before_asks else None,
                "after_top": [after_bids[0], after_asks[0]],
                "top20_bids": after_bids,
                "top20_asks": after_asks,
            })
        prev_u = u
    if not synced:
        return None, "FAILED_TO_ANCHOR_SNAPSHOT"
    return applied, "SYNCED"


def depth_walk_cost_bps(levels, notional_usd, is_buy):
    """Exact depth walk slippage in bps relative to mid/best; here relative to top-of-book best price."""
    if not levels:
        return None
    best_p = levels[0][0]
    rem = notional_usd
    spent = 0.0
    qty_filled = 0.0
    for p, q in levels:
        lvl_usd = p * q
        take_usd = min(rem, lvl_usd)
        take_q = take_usd / p
        spent += take_usd
        qty_filled += take_q
        rem -= take_usd
        if rem <= 1e-9:
            break
    if rem > 1e-6 or qty_filled <= 0:
        return None
    vwap = spent / qty_filled
    return ((vwap / best_p) - 1.0) * 1e4 if is_buy else (1.0 - (vwap / best_p)) * 1e4


def compute_bbo_ofi(prev_top, cur_top):
    bp0, bq0 = prev_top[0]
    ap0, aq0 = prev_top[1]
    bp1, bq1 = cur_top[0]
    ap1, aq1 = cur_top[1]
    v = 0.0
    if bp1 >= bp0:
        v += bq1
    if bp1 <= bp0:
        v -= bq0
    if ap1 <= ap0:
        v -= aq1
    if ap1 >= ap0:
        v += aq0
    return v


async def capture():
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    streams = "/".join(
        f"{s.lower()}@depth@100ms/{s.lower()}@bookTicker/{s.lower()}@aggTrade"
        for s in SYMBOLS
    )
    ws_url = f"wss://fstream.binance.com/stream?streams={streams}"
    raw_events = {s: {"depthUpdate": [], "bookTicker": [], "aggTrade": []} for s in SYMBOLS}
    snapshots = {}

    async with websockets.connect(ws_url, max_size=4 * 1024 * 1024, ping_interval=20) as ws:
        t0 = time.monotonic()
        # Buffer 1.5s before taking REST depth snapshots per Binance spec
        while time.monotonic() - t0 < 1.5:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
            rx_ms = int(time.time() * 1000)
            data = msg.get("data", {})
            sym = data.get("s")
            et = data.get("e")
            if sym in raw_events and et in raw_events[sym]:
                data["_rx_ms"] = rx_ms
                raw_events[sym][et].append(data)

        for sym in SYMBOLS:
            r = requests.get(
                f"https://fapi.binance.com/fapi/v1/depth?symbol={sym}&limit=1000",
                timeout=10,
            )
            r.raise_for_status()
            snap = r.json()
            snap["_retrieved_ms"] = int(time.time() * 1000)
            snapshots[sym] = snap

        while time.monotonic() - t0 < DURATION_SEC:
            msg = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
            rx_ms = int(time.time() * 1000)
            data = msg.get("data", {})
            sym = data.get("s")
            et = data.get("e")
            if sym in raw_events and et in raw_events[sym]:
                data["_rx_ms"] = rx_ms
                raw_events[sym][et].append(data)

    # Save raw gzipped JSONL in untracked cache
    with gzip.open(OUT_JSONL_GZ, "wt", encoding="utf-8") as gz:
        for sym in SYMBOLS:
            gz.write(json.dumps({"type": "depth_snapshot", "symbol": sym, **snapshots[sym]}) + "\n")
            for et in ["depthUpdate", "bookTicker", "aggTrade"]:
                for ev in raw_events[sym][et]:
                    gz.write(json.dumps({"type": et, "symbol": sym, **ev}) + "\n")

    raw_sha = hashlib.sha256(OUT_JSONL_GZ.read_bytes()).hexdigest()

    # Analyze L0/M3 synchronization, latency, spread, depth walk, and 5s OFI markout
    summary = {
        "schema": "qfos-v031-live-m3-dual-smoke/v1",
        "capture_duration_sec": DURATION_SEC,
        "raw_archive_cache_rel": ".qfos_v031_cache/m3_capture/dual_m3_smoke.jsonl.gz",
        "raw_archive_sha256": raw_sha,
        "symbols": {}
    }

    for sym in SYMBOLS:
        snap = snapshots[sym]
        depths = raw_events[sym]["depthUpdate"]
        tickers = raw_events[sym]["bookTicker"]
        trades = raw_events[sym]["aggTrade"]
        applied, status = sync_book(snap["asks"], snap["bids"], int(snap["lastUpdateId"]), depths)
        if not applied:
            summary["symbols"][sym] = {"status": status}
            continue

        lags_depth = [x["rx"] - x["E"] for x in applied]
        lags_bbo = [x["_rx_ms"] - int(x["E"]) for x in tickers]
        spreads = [
            ((x["after_top"][1][0] - x["after_top"][0][0]) / ((x["after_top"][1][0] + x["after_top"][0][0]) / 2)) * 1e4
            for x in applied
        ]
        top1_bid_usd = [x["after_top"][0][0] * x["after_top"][0][1] for x in applied]
        top1_ask_usd = [x["after_top"][1][0] * x["after_top"][1][1] for x in applied]
        top20_bid_usd = [sum(p * q for p, q in x["top20_bids"]) for x in applied]
        top20_ask_usd = [sum(p * q for p, q in x["top20_asks"]) for x in applied]

        walk_buy = {}
        walk_sell = {}
        for sz in [1000, 10000, 100000, 1000000]:
            b_costs = [c for c in (depth_walk_cost_bps(x["top20_asks"], sz, True) for x in applied) if c is not None]
            s_costs = [c for c in (depth_walk_cost_bps(x["top20_bids"], sz, False) for x in applied) if c is not None]
            walk_buy[str(sz)] = {
                "filled_pct": len(b_costs) / len(applied) * 100,
                "mean_bp": statistics.mean(b_costs) if b_costs else None,
                "p95_bp": sorted(b_costs)[int(0.95 * (len(b_costs) - 1))] if b_costs else None,
            }
            walk_sell[str(sz)] = {
                "filled_pct": len(s_costs) / len(applied) * 100,
                "mean_bp": statistics.mean(s_costs) if s_costs else None,
                "p95_bp": sorted(s_costs)[int(0.95 * (len(s_costs) - 1))] if s_costs else None,
            }

        # 1s / 5s OFI vs Mid return and BBO Executable Markout
        t_start = applied[0]["rx"]
        t_end = applied[-1]["rx"]
        n_sec = int((t_end - t_start) // 1000) + 1
        sec_ofi = [0.0] * n_sec
        sec_bid = [None] * n_sec
        sec_ask = [None] * n_sec
        for x in applied:
            idx = min(n_sec - 1, max(0, (x["rx"] - t_start) // 1000))
            if x["before_top"] is not None:
                sec_ofi[idx] += compute_bbo_ofi(x["before_top"], x["after_top"])
            sec_bid[idx] = x["after_top"][0][0]
            sec_ask[idx] = x["after_top"][1][0]
        for i in range(1, n_sec):
            if sec_bid[i] is None:
                sec_bid[i] = sec_bid[i - 1]
                sec_ask[i] = sec_ask[i - 1]

        ofi_5s_eval = {"n": 0, "mid_r2": None, "exec_bbo_long_mean_bp": None, "exec_bbo_short_mean_bp": None}
        xs, ys_mid, ys_exec_buy, ys_exec_sell = [], [], [], []
        for s in range(5, n_sec - 5, 5):
            if sec_bid[s] is None or sec_bid[s - 5] is None or sec_bid[s + 5] is None:
                continue
            ofi_val = sum(sec_ofi[s - 4 : s + 1])
            mid0 = (sec_bid[s] + sec_ask[s]) / 2
            mid1 = (sec_bid[s + 5] + sec_ask[s + 5]) / 2
            xs.append(ofi_val)
            ys_mid.append((mid1 / mid0 - 1) * 1e4)
            ys_exec_buy.append((sec_bid[s + 5] / sec_ask[s] - 1) * 1e4)
            ys_exec_sell.append((sec_bid[s] / sec_ask[s + 5] - 1) * 1e4)
        if len(xs) >= 5 and statistics.pstdev(xs) > 0 and statistics.pstdev(ys_mid) > 0:
            mx, my = statistics.mean(xs), statistics.mean(ys_mid)
            cov = sum((a - mx) * (b - my) for a, b in zip(xs, ys_mid))
            vx = sum((a - mx) ** 2 for a in xs)
            vy = sum((b - my) ** 2 for b in ys_mid)
            r2 = (cov * cov) / (vx * vy)
            bbo_signed = [
                eb if x > 0 else es
                for x, eb, es in zip(xs, ys_exec_buy, ys_exec_sell)
                if x != 0
            ]
            ofi_5s_eval = {
                "n": len(xs),
                "mid_r2_5s_lead": r2,
                "exec_bbo_0bp_mean_bp": statistics.mean(bbo_signed) if bbo_signed else None,
                "exec_bbo_5bp_rt_mean_bp": (statistics.mean(bbo_signed) - 10.0) if bbo_signed else None,
            }

        summary["symbols"][sym] = {
            "capability_level": "M3_INCREMENTAL_MBP_EVENTS",
            "sync_status": status,
            "depth_events_applied": len(applied),
            "bookTicker_events": len(tickers),
            "aggTrade_events": len(trades),
            "depth_rx_minus_event_ms": {
                "p50": sorted(lags_depth)[len(lags_depth) // 2],
                "p95": sorted(lags_depth)[int(0.95 * (len(lags_depth) - 1))],
                "max": max(lags_depth),
            },
            "bookTicker_rx_minus_event_ms": {
                "p50": sorted(lags_bbo)[len(lags_bbo) // 2] if lags_bbo else None,
                "p95": sorted(lags_bbo)[int(0.95 * (len(lags_bbo) - 1))] if lags_bbo else None,
            },
            "spread_bps": {
                "mean": statistics.mean(spreads),
                "p50": sorted(spreads)[len(spreads) // 2],
                "p95": sorted(spreads)[int(0.95 * (len(spreads) - 1))],
                "max": max(spreads),
            },
            "top1_bid_usd_mean": statistics.mean(top1_bid_usd),
            "top1_ask_usd_mean": statistics.mean(top1_ask_usd),
            "top20_bid_usd_mean": statistics.mean(top20_bid_usd),
            "top20_ask_usd_mean": statistics.mean(top20_ask_usd),
            "depth_walk_slippage_from_top_bp": {"buy": walk_buy, "sell": walk_sell},
            "ofi_5s_smoke": ofi_5s_eval,
        }

    OUT_SUMMARY.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    asyncio.run(capture())
