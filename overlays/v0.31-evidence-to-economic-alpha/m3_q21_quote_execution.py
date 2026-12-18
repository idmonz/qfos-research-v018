#!/usr/bin/env python3
"""True Historical M3 Quote-Aware Execution, OFI, FS09 Resiliency & Inventory-MM Diagnostic
on Q21 Frozen Local Archive (.qfos_v021_work/pin.json + state/*.grid).
Must be run with .qfos_v020_work/env/Scripts/python.exe (has isal + numpy).
Research only; zero orders; read-only on .qfos_v021_work."""

import datetime as dt
import gzip
import hashlib
import json
import math
import pathlib
import sys
import zlib
from collections import defaultdict
from zoneinfo import ZoneInfo

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[4]
V21 = ROOT / ".qfos_v021_work"
PIN_PATH = V21 / "pin.json"
EXPECTED_PIN_SHA256 = "c53e856fbb7744670bbec99c99cdae03a2d547eef8371fa1ed1f1433c511ee59"
V30_INPUTS = ROOT / ".qfos_v031_cache" / "v030_inputs.json"
OUT_PATH = pathlib.Path(__file__).resolve().parent / "M3_Q21_EXECUTION_AND_OFI_RESULTS.json"

NY_TZ = ZoneInfo("America/New_York")
DAY_SEC = 86400


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def verify_pin_and_sample_units():
    pin_bytes = PIN_PATH.read_bytes()
    pin_sha = sha256_bytes(pin_bytes)
    if pin_sha != EXPECTED_PIN_SHA256:
        raise RuntimeError(f"Q21 pin.json SHA256 mismatch: {pin_sha} != {EXPECTED_PIN_SHA256}")
    rows = [r for r in json.loads(pin_bytes) if r.get("eligible")]

    # Cross-check batch 0117 raw vs state grid scaling
    sample_r = next(r for r in rows if r["i"] == 117)
    st_json = json.loads((V21 / "state" / f"{sample_r['i']:04d}.json").read_text(encoding="utf-8"))
    grid_bytes = (V21 / "state" / f"{sample_r['i']:04d}.grid").read_bytes()
    if sha256_bytes(grid_bytes) != st_json["grid_hash"]:
        raise RuntimeError("Sample 0117 grid_hash mismatch")
    g = np.frombuffer(zlib.decompress(grid_bytes), "<i8").reshape(-1, 24)
    nonzero = np.flatnonzero(g[:, 2] > 0)
    idx0 = int(nonzero[0])
    scale = 100 // int(sample_r.get("price_scale", 10))
    bid_usd = float(g[idx0, 13] * scale) * 0.01
    ask_usd = float(g[idx0, 14] * scale) * 0.01
    raw_first_depth = None
    with gzip.open(V21 / "raw" / f"{sample_r['i']:04d}.gz", "rt", encoding="utf-8") as gz:
        for line in gz:
            obj = json.loads(line)
            if obj.get("type") == "depthUpdate":
                raw_first_depth = obj
                break
    return {
        "pin_sha256": pin_sha,
        "eligible_batches": len(rows),
        "sample_0117_check": {
            "avail_sec": int(st_json["ref"]) + idx0,
            "grid_bid_usd": bid_usd,
            "grid_ask_usd": ask_usd,
            "grid_bbo_bid_btc": float(g[idx0, 22]) * 1e-3,
            "grid_bbo_ask_btc": float(g[idx0, 23]) * 1e-3,
            "raw_first_depth_E": raw_first_depth["event"]["E"] if raw_first_depth else None,
            "price_scale": sample_r.get("price_scale", 10),
        },
    }, rows


def load_utc_day_grid(rows_by_day, day_ordinal: int):
    """Merge all eligible Q21 .grid tiles covering UTC day `day_ordinal` (days since 1970-01-01)
    using exact calendar21.py causality & conflict rules."""
    start = day_ordinal * DAY_SEC - 64
    end = (day_ordinal + 1) * DAY_SEC + 1
    n = end - start
    g = np.zeros((n, 24), dtype=np.int64)
    flag = np.zeros(n, dtype=np.uint8)
    chain = np.full(n, -1, dtype=np.int64)
    cand = rows_by_day.get(day_ordinal, [])
    # Deduplicate by batch i, preserve pin order
    seen_i = set()
    rows = []
    for r in cand:
        if r["i"] not in seen_i:
            seen_i.add(r["i"])
            rows.append(r)

    for r in rows:
        st_path = V21 / "state" / f"{r['i']:04d}.json"
        gr_path = V21 / "state" / f"{r['i']:04d}.grid"
        if not st_path.exists() or not gr_path.exists():
            continue
        st = json.loads(st_path.read_text(encoding="utf-8"))
        gb = gr_path.read_bytes()
        if sha256_bytes(gb) != st["grid_hash"]:
            raise RuntimeError(f"grid_hash mismatch on batch {r['i']}")
        x = np.frombuffer(zlib.decompress(gb), "<i8").reshape(-1, 24)
        ref = int(st["ref"])
        ids = np.flatnonzero(x[:, 0])
        ii = ref + ids - start
        mask = (ii >= 0) & (ii < n)
        ii = ii[mask]
        k = ids[mask]
        if len(ii) == 0:
            continue
        if r.get("quarantine"):
            flag[ii] |= 128
        conflict = ii[(chain[ii] >= 0) & (chain[ii] != r["root"])]
        flag[conflict] |= 64
        if r["root"] == r["i"] and len(ids):
            idx0 = ref + int(ids[0]) - start
            if 0 <= idx0 < n:
                flag[idx0] |= 128
        chain[ii] = r["root"]
        g[ii, 0] = np.maximum(g[ii, 0], x[k, 0])
        g[ii, 1:13] += x[k, 1:13]
        g[ii, 18:22] += x[k, 18:22]
        depth = x[k, 2] > 0
        dst = ii[depth]
        src = k[depth]
        scale = 100 // int(r.get("price_scale", 10))
        g[dst, 13:18] = x[src, 13:18]
        g[dst, 13:15] *= scale
        g[dst, 22:24] = x[src, 22:24]

    t = np.arange(start + 1, end + 1, dtype=np.int64)
    ok = g[:, 2] > 0
    age = 1000 * t - g[:, 17]
    good = ok & (age > 0) & (age <= 1000) & (flag == 0) & (g[:, 6] == 0)
    reset = np.r_[True, np.diff(chain) != 0]
    same = good & ~reset
    s = slice(63, 63 + DAY_SEC)
    return t[s], g[s], good[s], same[s]


def ny_session_sec(date_str: str, hour: int, minute: int) -> int:
    y, m, d = map(int, date_str.split("-"))
    local = dt.datetime(y, m, d, hour, minute, 0, tzinfo=NY_TZ)
    return int(local.astimezone(dt.timezone.utc).timestamp())


def run_experiment_b1_ny_session_quotes(rows_by_day):
    """Compare v0.30 BTCUSDT 2026 Sep-Nov bar-open proxy vs causal Q21 M3 BBO quote fills."""
    if not V30_INPUTS.exists():
        return {"status": "SKIPPED_MISSING_V030_INPUTS"}
    inputs = json.loads(V30_INPUTS.read_text(encoding="utf-8"))
    # Reconstruct exact BTCUSDT 2026 signals & funding per v0.30/session.mjs
    H_MS = 3_600_000
    Q_MS = 900_000
    D_MS = 86_400_000
    lo = int(dt.datetime(2026, 9, 1, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)
    hi = int(dt.datetime(2026, 11, 30, 0, 0, tzinfo=dt.timezone.utc).timestamp() * 1000)

    def subset(k):
        pages = [x for x in inputs["marketPages"] if x["sym"] == "BTCUSDT" and x.get("y") == 2026 and x["k"] == k]
        pages.sort(key=lambda x: x["t"])
        return [row for p in pages for row in p["data"]]

    fq, ss, ff = subset("q"), subset("s"), subset("f")
    F = {round(x["fundingTime"] / H_MS) * H_MS: x for x in ff}
    at = lambda t_ms: fq[(t_ms - lo) // Q_MS]
    st = lambda t_ms: ss[(t_ms - lo) // H_MS]

    hist = []
    signals = []
    for d_ms in range(lo, hi, D_MS):
        d_utc = dt.datetime.fromtimestamp(d_ms / 1000, tz=dt.timezone.utc)
        if d_utc.weekday() >= 5:
            continue
        t_ms = None
        for cand in (d_ms + 13 * H_MS, d_ms + 14 * H_MS):
            if dt.datetime.fromtimestamp(cand / 1000, tz=NY_TZ).hour == 9:
                t_ms = cand
                break
        s_bar = st(t_ms)
        fp = [at(t_ms + i * Q_MS) for i in range(4)]
        spot_v = float(s_bar[7])
        perp_v = sum(float(x[7]) for x in fp)
        spot_side = int(math.copysign(1, float(s_bar[4]) - float(s_bar[1]))) if float(s_bar[4]) != float(s_bar[1]) else 0
        perp_side = int(math.copysign(1, float(fp[3][4]) - float(fp[0][1]))) if float(fp[3][4]) != float(fp[0][1]) else 0
        if len(hist) >= 20:
            vols = hist[-20:]
            sg = spot_side if spot_v > sum(x[0] for x in vols) / 20 else 0
            pg = perp_side if perp_v > sum(x[1] for x in vols) / 20 else 0
            signals.append({
                "date": d_utc.strftime("%Y-%m-%d"),
                "t_9ny_ms": t_ms,
                "spot": sg,
                "perp": pg,
                "mom": perp_side,
            })
        hist.append((spot_v, perp_v))

    # Cache loaded UTC day grids for Sep-Nov 2026
    day_cache = {}
    def get_sec_quote(target_sec: int, max_wait_sec: int = 5):
        day_ord = target_sec // DAY_SEC
        if day_ord not in day_cache:
            day_cache[day_ord] = load_utc_day_grid(rows_by_day, day_ord)
        t_arr, g_arr, good_arr, _ = day_cache[day_ord]
        pos = int(np.searchsorted(t_arr, target_sec))
        for offset in range(max_wait_sec + 1):
            idx = pos + offset
            if idx >= len(t_arr):
                break
            if good_arr[idx]:
                bid = float(g_arr[idx, 13]) * 0.01
                ask = float(g_arr[idx, 14]) * 0.01
                mid = (bid + ask) / 2.0
                return {
                    "t_sec": int(t_arr[idx]),
                    "delay_sec": offset,
                    "rx_ms": int(g_arr[idx, 0]),
                    "bid": bid,
                    "ask": ask,
                    "mid": mid,
                    "spread_bp": (ask - bid) / mid * 1e4,
                    "top1_bid_usd": float(g_arr[idx, 22]) * 1e-3 * bid,
                    "top1_ask_usd": float(g_arr[idx, 23]) * 1e-3 * ask,
                    "top20_bid_usd": float(g_arr[idx, 15]) * 1e-3 * bid,
                    "top20_ask_usd": float(g_arr[idx, 16]) * 1e-3 * ask,
                }
        return None

    clocks = [(10, 0, "10"), (10, 15, "10.25"), (11, 0, "11"), (12, 0, "12")]
    clock_stats = defaultdict(list)
    events = []
    for sig in signals:
        t9_sec = sig["t_9ny_ms"] // 1000
        row_ev = {"date": sig["date"], "spot": sig["spot"], "perp": sig["perp"], "mom": sig["mom"], "fills": {}}
        for hr, mn, cname in clocks:
            offset_sec = (hr - 9) * 3600 + mn * 60
            entry_sec = t9_sec + offset_sec
            for mode in ("exit13", "hold2h"):
                exit_sec = (t9_sec + 4 * 3600) if mode == "exit13" else (entry_sec + 2 * 3600)
                q_in = get_sec_quote(entry_sec, 10)
                q_out = get_sec_quote(exit_sec, 10)
                bar_in = float(at(entry_sec * 1000)[1])
                bar_out = float(at(exit_sec * 1000)[1])
                # interior funding
                fund = 0.0
                for k_ms in range(((entry_sec * 1000 + H_MS - 1) // H_MS) * H_MS, exit_sec * 1000, H_MS):
                    if k_ms % (8 * H_MS) == 0 and k_ms > entry_sec * 1000:
                        f = F[k_ms]
                        mark = float(f["markPrice"]) if f.get("markPrice") else float(at(k_ms)[1])
                        fund += -float(f["fundingRate"]) * mark / bar_in
                if q_in:
                    clock_stats[cname].append(q_in)
                row_ev["fills"][f"{cname}_{mode}"] = {
                    "bar_ret": bar_out / bar_in - 1.0,
                    "bar_turn": 1.0 + bar_out / bar_in,
                    "fund": fund,
                    "q_in": q_in,
                    "q_out": q_out,
                }
        events.append(row_ev)

    # Compare Bar Proxy vs Causal M3 BBO Execution across matched covered days
    comparisons = []
    for sig_key in ("spot", "perp", "mom"):
        for cname in ("10", "10.25", "11", "12"):
            for mode in ("exit13", "hold2h"):
                key = f"{cname}_{mode}"
                active = [e for e in events if e[sig_key] != 0]
                covered = [e for e in active if e["fills"][key]["q_in"] and e["fills"][key]["q_out"]]
                bar_net_5bp = 0.0
                bbo_gross = 0.0
                bbo_net_5bp = 0.0
                bbo_net_2bp = 0.0
                spreads_in = []
                spreads_out = []
                for e in covered:
                    z = e[sig_key]
                    fl = e["fills"][key]
                    bar_net_5bp += (z * (fl["bar_ret"] + fl["fund"]) - 0.0005 * fl["bar_turn"]) * 100.0
                    qin, qout = fl["q_in"], fl["q_out"]
                    spreads_in.append(qin["spread_bp"])
                    spreads_out.append(qout["spread_bp"])
                    if z > 0:
                        ret_bbo = qout["bid"] / qin["ask"] - 1.0
                        turn_bbo = 1.0 + qout["bid"] / qin["ask"]
                    else:
                        # Short sells at bid, covers at ask (negative return is gain on short)
                        ret_bbo = qout["ask"] / qin["bid"] - 1.0
                        turn_bbo = 1.0 + qout["ask"] / qin["bid"]
                    bbo_gross += (z * ret_bbo) * 100.0
                    bbo_net_2bp += (z * (ret_bbo + fl["fund"]) - 0.0002 * turn_bbo) * 100.0
                    bbo_net_5bp += (z * (ret_bbo + fl["fund"]) - 0.0005 * turn_bbo) * 100.0
                comparisons.append({
                    "signal": sig_key,
                    "clock": cname,
                    "mode": mode,
                    "active_n": len(active),
                    "m3_covered_n": len(covered),
                    "bar_proxy_net5bp_pct": bar_net_5bp,
                    "m3_bbo_gross_pct": bbo_gross,
                    "m3_bbo_net2bp_pct": bbo_net_2bp,
                    "m3_bbo_net5bp_pct": bbo_net_5bp,
                    "bbo_minus_bar_5bp_pp": bbo_net_5bp - bar_net_5bp,
                    "mean_entry_spread_bp": float(np.mean(spreads_in)) if spreads_in else None,
                    "mean_exit_spread_bp": float(np.mean(spreads_out)) if spreads_out else None,
                })

    quote_profile = {}
    for cname, qlist in clock_stats.items():
        # Deduplicate by t_sec
        uniq = {q["t_sec"]: q for q in qlist}.values()
        sp = [q["spread_bp"] for q in uniq]
        t1 = [min(q["top1_bid_usd"], q["top1_ask_usd"]) for q in uniq]
        t20 = [min(q["top20_bid_usd"], q["top20_ask_usd"]) for q in uniq]
        quote_profile[cname] = {
            "days_covered": len(sp),
            "mean_spread_bp": float(np.mean(sp)),
            "p95_spread_bp": float(np.percentile(sp, 95)),
            "mean_min_top1_usd": float(np.mean(t1)),
            "mean_min_top20_usd": float(np.mean(t20)),
        }

    return {
        "uid": "Q40-BTC-M3-QUOTE-SESSION-2026",
        "total_ny_weekdays_checked": len(signals),
        "quote_profile_by_ny_clock": quote_profile,
        "bar_vs_causal_m3_bbo_comparisons": comparisons,
    }


def run_experiment_b2_ofi_fs09_mm(rows_by_day):
    """Multi-month M3 OFI, FS09 Depth Resiliency, and Inventory-Aware Avellaneda-Stoikov diagnostic."""
    all_days = sorted(rows_by_day.keys())
    # Split: 2026-08-17..2026-10-15 calibration, 2026-10-16..2026-12-11 evaluation
    cal_cut = dt.date(2026, 10, 16).toordinal() - dt.date(1970, 1, 1).toordinal()

    # Sample every 2nd day across the 118-day span (~58 full days, >3.5M continuous 1s states) for clean speed & power
    sampled_days = [d for i, d in enumerate(all_days) if i % 2 == 0]

    def process_split(day_list, split_name, fs09_thresh=None):
        # Accumulate 5s / 30s / 300s OFI and BBO outcomes
        h_stats = {h: {"x_ofi1": [], "x_ofi20": [], "x_trd": [], "y_mid": [], "eb": [], "es": []} for h in (5, 30, 300)}
        fs09_events = []
        fs09_cal_spread = []
        fs09_cal_dep = []
        mm_days = []

        for d_ord in day_list:
            t_arr, g_arr, good_arr, same_arr = load_utc_day_grid(rows_by_day, d_ord)
            if same_arr.sum() < 10_000:
                continue
            bid = g_arr[:, 13] * 0.01
            ask = g_arr[:, 14] * 0.01
            mid = (bid + ask) * 0.5
            spread_bp = np.where(mid > 0, (ask - bid) / mid * 1e4, np.nan)
            ofi1 = g_arr[:, 8] * 1e-3
            ofi20 = g_arr[:, 11] * 1e-3
            trd = g_arr[:, 3] * 1e-3
            top20_depth = (g_arr[:, 15] + g_arr[:, 16]) * 1e-3
            bid_dep = g_arr[:, 19] * 1e-3
            ask_dep = g_arr[:, 21] * 1e-3
            bid_rep = g_arr[:, 18] * 1e-3
            ask_rep = g_arr[:, 20] * 1e-3

            # Continuity run length
            run = np.zeros(len(same_arr), dtype=np.int64)
            cur = 0
            for idx in range(len(same_arr)):
                if same_arr[idx]:
                    cur += 1
                else:
                    cur = 0
                run[idx] = cur

            # Non-overlapping horizon grids
            for h in (5, 30, 300):
                step = h
                for idx in range(max(h, 30), len(t_arr) - h, step):
                    if run[idx + h] < 2 * h + 1:
                        continue
                    if mid[idx] <= 0 or mid[idx + h] <= 0 or ask[idx] <= 0 or bid[idx] <= 0:
                        continue
                    o1 = float(ofi1[idx - h + 1 : idx + 1].sum())
                    o20 = float(ofi20[idx - h + 1 : idx + 1].sum())
                    tr = float(trd[idx - h + 1 : idx + 1].sum())
                    ym = float((mid[idx + h] / mid[idx] - 1.0) * 1e4)
                    eb = float((bid[idx + h] / ask[idx] - 1.0) * 1e4)
                    es = float((bid[idx] / ask[idx + h] - 1.0) * 1e4)
                    h_stats[h]["x_ofi1"].append(o1)
                    h_stats[h]["x_ofi20"].append(o20)
                    h_stats[h]["x_trd"].append(tr)
                    h_stats[h]["y_mid"].append(ym)
                    h_stats[h]["eb"].append(eb)
                    h_stats[h]["es"].append(es)

            # FS09 metrics over 30s windows
            if split_name == "calibration":
                valid_30 = np.flatnonzero(run >= 60)[::30]
                for idx in valid_30:
                    fs09_cal_spread.append(float(spread_bp[idx]))
                    fs09_cal_dep.append(float(np.abs(trd[idx - 29 : idx + 1]).sum()))
            elif fs09_thresh is not None:
                sp_hi, flow_hi, sp_norm = fs09_thresh
                idx = 60
                while idx < len(t_arr) - 360:
                    if run[idx + 360] >= 420:
                        f30 = float(trd[idx - 29 : idx + 1].sum())
                        if abs(f30) >= flow_hi and spread_bp[idx] >= sp_hi:
                            # Wait for causal spread normalization + depth recovery within 60s
                            rec_idx = None
                            for j in range(idx + 1, idx + 61):
                                if spread_bp[j] <= sp_norm and top20_depth[j] >= top20_depth[idx]:
                                    rec_idx = j
                                    break
                            if rec_idx is not None:
                                # Reversion side = opposite of shock f30
                                side = -1 if f30 > 0 else 1
                                ret_bbo = (
                                    (bid[rec_idx + 300] / ask[rec_idx] - 1.0)
                                    if side > 0
                                    else (bid[rec_idx] / ask[rec_idx + 300] - 1.0)
                                ) * 1e4
                                fs09_events.append({"side": side, "ret_bbo_0bp": float(ret_bbo)})
                                idx = rec_idx + 300
                                continue
                    idx += 30

            # Inventory-aware Avellaneda-Stoikov MM simulation diagnostic (M3 NO-MBO upper bound!)
            # Passive fill model: quote bid_q, ask_q from 1s AS reservation price; fill only when
            # subsequent 1s has aggressive trade crossing or best price moving strictly through quote.
            # Bounded inventory |q| <= 3 units (0.01 BTC/unit), stop/flat at day end or continuity break.
            inv = 0
            cash = 0.0
            fills = 0
            gross_spread_cap = 0.0
            gamma = 0.1
            sigma_bp = 2.0
            unit_btc = 0.01
            valid_mm = np.flatnonzero(same_arr)
            if len(valid_mm) >= 3600:
                for idx in valid_mm[:-1]:
                    if not same_arr[idx + 1]:
                        if inv != 0:
                            # Close inventory aggressively at BBO on continuity break
                            px_flat = bid[idx] if inv > 0 else ask[idx]
                            cash += inv * unit_btc * px_flat
                            inv = 0
                        continue
                    m0 = mid[idx]
                    half_sp = max(0.05, m0 * 0.00015)  # 1.5bp baseline half-spread
                    skew = -inv * m0 * 0.00005  # inventory skew
                    q_bid = min(bid[idx], m0 - half_sp + skew)
                    q_ask = max(ask[idx], m0 + half_sp + skew)
                    # Conservative fill condition: next-second ask <= q_bid (or bid >= q_ask)
                    if inv < 3 and ask[idx + 1] <= q_bid:
                        inv += 1
                        cash -= unit_btc * q_bid
                        fills += 1
                    elif inv > -3 and bid[idx + 1] >= q_ask:
                        inv -= 1
                        cash += unit_btc * q_ask
                        fills += 1
                if inv != 0:
                    last_i = valid_mm[-1]
                    cash += inv * unit_btc * (bid[last_i] if inv > 0 else ask[last_i])
                    inv = 0
                mm_days.append({"day_ord": int(d_ord), "fills": fills, "gross_pnl_usd_0bp": float(cash), "maker_2bp_rebate_or_fee_usd": float(cash - fills * unit_btc * float(np.mean(mid[valid_mm])) * 0.0002)})

        out_h = {}
        for h, d in h_stats.items():
            n = len(d["y_mid"])
            if n < 20:
                continue
            ym = np.array(d["y_mid"])
            eb = np.array(d["eb"])
            es = np.array(d["es"])
            res_feats = {}
            for fname, xlist in (("ofi_l1", d["x_ofi1"]), ("ofi_l20", d["x_ofi20"]), ("m0_signed_trade", d["x_trd"])):
                x = np.array(xlist)
                xm, ymean = x - x.mean(), ym - ym.mean()
                vx, vy = float(xm @ xm), float(ymean @ ymean)
                r2 = float((xm @ ymean) ** 2 / (vx * vy)) if vx > 0 and vy > 0 else 0.0
                sign = np.sign(x)
                nz = sign != 0
                bbo_0 = np.where(sign[nz] > 0, eb[nz], es[nz])
                res_feats[fname] = {
                    "n_non_overlap": int(n),
                    "n_active": int(nz.sum()),
                    "mid_r2": r2,
                    "exec_bbo_0bp_mean_bp": float(bbo_0.mean()),
                    "exec_bbo_1bp_rt_mean_bp": float(bbo_0.mean() - 2.0),
                    "exec_bbo_5bp_rt_mean_bp": float(bbo_0.mean() - 10.0),
                    "exec_bbo_0bp_sum_bp": float(bbo_0.sum()),
                }
            out_h[f"{h}s"] = res_feats

        cal_thresh = None
        if split_name == "calibration" and fs09_cal_spread:
            cal_thresh = (
                float(np.percentile(fs09_cal_spread, 95)),
                float(np.percentile(fs09_cal_dep, 95)),
                float(np.percentile(fs09_cal_spread, 50)),
            )

        fs09_summary = None
        if fs09_events:
            arr = np.array([e["ret_bbo_0bp"] for e in fs09_events])
            fs09_summary = {
                "n_events": len(arr),
                "mean_bbo_0bp": float(arr.mean()),
                "mean_bbo_2bp_rt_bp": float(arr.mean() - 4.0),
                "mean_bbo_5bp_rt_bp": float(arr.mean() - 10.0),
                "win_rate_0bp": float((arr > 0).mean()),
            }

        mm_summary = {
            "days": len(mm_days),
            "total_fills": int(sum(x["fills"] for x in mm_days)),
            "gross_pnl_0bp_usd": float(sum(x["gross_pnl_usd_0bp"] for x in mm_days)),
            "net_2bp_maker_fee_usd": float(sum(x["maker_2bp_rebate_or_fee_usd"] for x in mm_days)),
            "warning": "M3_NO_MBO_QUEUE_UPPER_BOUND_NO_OWN_IMPACT",
        }
        return {"horizons": out_h, "cal_thresh": cal_thresh, "fs09_resiliency": fs09_summary, "inventory_mm_diagnostic": mm_summary}

    cal_days = [d for d in sampled_days if d < cal_cut]
    eval_days = [d for d in sampled_days if d >= cal_cut]
    cal_res = process_split(cal_days, "calibration")
    eval_res = process_split(eval_days, "evaluation", fs09_thresh=cal_res["cal_thresh"])
    return {
        "uid": "Q40-BTC-M3-OFI-AND-RESILIENCY-P1",
        "sampled_days_cal": len(cal_days),
        "sampled_days_eval": len(eval_days),
        "calibration_2026_08_17_to_10_15": cal_res,
        "evaluation_2026_10_16_to_12_11": eval_res,
    }


def main():
    meta, rows = verify_pin_and_sample_units()
    rows_by_day = defaultdict(list)
    for r in rows:
        d0 = int(r["coverage"]["first_event_ms"] // 1000) // DAY_SEC
        d1 = int(r["coverage"]["last_event_ms"] // 1000) // DAY_SEC
        for d in range(d0, d1 + 1):
            rows_by_day[d].append(r)

    b1 = run_experiment_b1_ny_session_quotes(rows_by_day)
    b2 = run_experiment_b2_ofi_fs09_mm(rows_by_day)

    out = {
        "schema": "qfos-v031-m3-q21-execution-and-ofi/v1",
        "pin_verification": meta,
        "experiment_b1_ny_session_quotes": b1,
        "experiment_b2_ofi_fs09_mm": b2,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "pin_verified": meta["eligible_batches"],
        "b1_quote_profile": b1.get("quote_profile_by_ny_clock"),
        "b1_eth_note": "Q21 archive is BTCUSDT only; ETHUSDT M3 calibrated via live 90s smoke",
        "b2_eval_horizons": b2["evaluation_2026_10_16_to_12_11"]["horizons"],
        "b2_eval_fs09": b2["evaluation_2026_10_16_to_12_11"]["fs09_resiliency"],
        "b2_eval_mm": b2["evaluation_2026_10_16_to_12_11"]["inventory_mm_diagnostic"],
    }, indent=2))


if __name__ == "__main__":
    main()
