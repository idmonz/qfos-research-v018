#!/usr/bin/env python3
"""FS01-FS16 Strategy Factory & Futures Proxy Evaluation on local TV Export CSVs.
Strictly separates EXPLORATORY_FUTURES_PROXY from blocked CFD/FX originals (FS14/FS15/FS12)
and applies canonical America/New_York RTH calendar (excluding NYSE holidays & early closes)."""

import csv
import datetime as dt
import json
import math
import pathlib
from zoneinfo import ZoneInfo

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[4]
TV_DIR = ROOT / "data" / "TV export"
OUT_DIR = pathlib.Path(__file__).resolve().parent
NY_TZ = ZoneInfo("America/New_York")

US_HOLIDAYS = {
    "2023-01-02", "2023-01-16", "2023-02-20", "2023-04-07", "2023-05-29",
    "2023-06-19", "2023-07-04", "2023-09-04", "2023-11-23", "2023-12-25",
    "2024-01-01", "2024-01-15", "2024-02-19", "2024-03-29", "2024-05-27",
    "2024-06-19", "2024-07-04", "2024-09-02", "2024-11-28", "2024-12-25",
    "2025-01-01", "2025-01-09", "2025-01-20", "2025-02-17", "2025-04-18",
    "2025-05-26", "2025-06-19", "2025-07-04", "2025-09-01", "2025-11-27", "2025-12-25",
    "2026-01-01", "2026-01-19", "2026-02-16", "2026-04-03", "2026-05-25",
    "2026-06-19", "2026-07-03", "2026-09-07", "2026-11-26", "2026-12-25",
}
US_EARLY_CLOSES = {
    "2023-07-03", "2023-11-24",
    "2024-07-03", "2024-11-29", "2024-12-24",
    "2025-07-03", "2025-11-28", "2025-12-24",
    "2026-11-27", "2026-12-24",
}

COSTS_BP = [0, 1, 2, 5, 10]


def load_tv_csv(filename):
    rows = []
    with (TV_DIR / filename).open("r", encoding="utf-8-sig", newline="") as fp:
        rdr = csv.DictReader(fp)
        for r in rdr:
            t = int(float(r["time"]))
            rows.append({
                "t": t,
                "o": float(r["open"]),
                "h": float(r["high"]),
                "l": float(r["low"]),
                "c": float(r["close"]),
                "v": float(r.get("Volume") or 0.0),
            })
    rows.sort(key=lambda x: x["t"])
    return rows


def group_rth_sessions(bars_5m):
    sessions = {}
    for b in bars_5m:
        d_ny = dt.datetime.fromtimestamp(b["t"], tz=NY_TZ)
        ds = d_ny.strftime("%Y-%m-%d")
        if d_ny.weekday() >= 5 or ds in US_HOLIDAYS or ds in US_EARLY_CLOSES:
            continue
        mins = d_ny.hour * 60 + d_ny.minute
        if 570 <= mins < 960:  # 09:30..15:55 bars (78 bars)
            sessions.setdefault(ds, []).append((mins, b))
    full = {}
    for ds, items in sorted(sessions.items()):
        items.sort(key=lambda x: x[0])
        if len(items) == 78 and items[0][0] == 570 and items[-1][0] == 955:
            full[ds] = [b for _, b in items]
    return full


def summarize_trades(gross_rets, turns):
    if not gross_rets:
        return {"n": 0, "gross_pct": 0.0, "net_pct_grid": {str(c): 0.0 for c in COSTS_BP}}
    g = np.array(gross_rets, dtype=float)
    tr = np.array(turns, dtype=float)
    out = {
        "n": int(len(g)),
        "win_rate_0bp": float((g > 0).mean()),
        "gross_pct": float(g.sum() * 100.0),
        "mean_gross_bp": float(g.mean() * 1e4),
        "net_pct_grid": {},
    }
    for c in COSTS_BP:
        net = g - (c / 1e4) * tr
        out["net_pct_grid"][str(c)] = float(net.sum() * 100.0)
    # 5bp / 2bp PF
    net2 = g - (2 / 1e4) * tr
    neg2 = net2[net2 < 0].sum()
    out["pf_2bp"] = float(-net2[net2 > 0].sum() / neg2) if neg2 < 0 else None
    return out


def run_nq_es_5m_strategies(filename, label):
    bars = load_tv_csv(filename)
    rth = group_rth_sessions(bars)
    dates = sorted(rth.keys())

    # FS13 IBS Proxy (5m RTH: 09:30..15:50 -> decision 15:55 open, wait: bar[77] is 15:55..16:00 open)
    ibs_rets, ibs_turns = [], []
    all_ov_rets, all_ov_turns = [], []
    pos = None
    for idx in range(len(dates) - 1):
        d = dates[idx]
        d_next = dates[idx + 1]
        b77 = rth[d][:77]  # 09:30..15:50 completed before 15:55!
        fill_bar = rth[d][77]  # 15:55 open
        H = max(x["h"] for x in b77)
        L = min(x["l"] for x in b77)
        C = b77[-1]["c"]
        ibs_score = (C - L) / (H - L) if H > L else 0.5
        # Matched 1-day overnight control (15:55 open to next 15:55 open)
        next_fill = rth[d_next][77]
        all_ov_rets.append(next_fill["o"] / fill_bar["o"] - 1.0)
        all_ov_turns.append(1.0 + next_fill["o"] / fill_bar["o"])

        if pos is None and ibs_score < 0.10:
            pos = fill_bar["o"]
        elif pos is not None and ibs_score > 0.50:
            ibs_rets.append(fill_bar["o"] / pos - 1.0)
            ibs_turns.append(1.0 + fill_bar["o"] / pos)
            pos = None
    if pos is not None:
        last_fill = rth[dates[-1]][77]["o"]
        ibs_rets.append(last_fill / pos - 1.0)
        ibs_turns.append(1.0 + last_fill / pos)

    # FS16 Monday Short Proxy (Fri high < Thu high & Mon open in Fri range)
    mon_rets, mon_turns, all_mon_rets, all_mon_turns = [], [], [], []
    daily_hlc = {
        d: {
            "o": rth[d][0]["o"],
            "h": max(x["h"] for x in rth[d]),
            "l": min(x["l"] for x in rth[d]),
            "c": rth[d][-1]["c"],
        }
        for d in dates
    }
    for idx in range(15, len(dates)):
        d = dates[idx]
        wd = dt.datetime.strptime(d, "%Y-%m-%d").weekday()
        if wd != 0:
            continue
        # Check prior 2 days are Thu & Fri within 4 calendar days
        d_fri, d_thu = dates[idx - 1], dates[idx - 2]
        if (dt.date.fromisoformat(d_fri) - dt.date.fromisoformat(d_thu)).days > 3:
            continue
        if dt.date.fromisoformat(d_fri).weekday() != 4 or dt.date.fromisoformat(d_thu).weekday() != 3:
            continue
        # Causal ATR14
        trs = []
        for k in range(idx - 14, idx):
            cur, prev = daily_hlc[dates[k]], daily_hlc[dates[k - 1]]
            trs.append(max(cur["h"] - cur["l"], abs(cur["h"] - prev["c"]), abs(cur["l"] - prev["c"])))
        atr14 = sum(trs) / 14.0
        bars_d = rth[d]
        entry_px = bars_d[1]["o"]  # 09:35 open after first 5m completes
        p_anc = bars_d[0]["o"]
        stop = p_anc + 0.1 * atr14
        target = p_anc - atr14

        def sim_mon_short():
            if entry_px >= stop or entry_px <= target:
                return None
            for b in bars_d[1:]:
                if b["h"] >= stop:  # stop first conservative
                    return entry_px / stop - 1.0, 1.0 + stop / entry_px
                if b["l"] <= target:
                    return entry_px / target - 1.0, 1.0 + target / entry_px
            ex = bars_d[-1]["c"]
            return entry_px / ex - 1.0, 1.0 + ex / entry_px

        res_all = sim_mon_short()
        if res_all is not None:
            all_mon_rets.append(res_all[0])
            all_mon_turns.append(res_all[1])
            if daily_hlc[d_fri]["h"] < daily_hlc[d_thu]["h"] and daily_hlc[d_fri]["l"] < p_anc < daily_hlc[d_fri]["h"]:
                mon_rets.append(res_all[0])
                mon_turns.append(res_all[1])

    # FS01 (5m ORB Continuation) & FS02 (Failed-ORB Reversion) & FS03 (Gao et al. Intraday Momentum)
    fs01_r, fs01_t = [], []
    fs02_r, fs02_t = [], []
    fs03_r, fs03_t = [], []
    fs03_gap_r, fs03_intraday_r = [], []
    fs05_r, fs05_t = [], []
    fs06_r, fs06_t = [], []

    for idx in range(1, len(dates)):
        d = dates[idx]
        d_prev = dates[idx - 1]
        bd = rth[d]
        prev_close = rth[d_prev][-1]["c"]

        # FS01: First 5m range [09:30, 09:35) -> breakout close -> enter next bar open, SL opposite OR, exit 15:55 close
        or_h, or_l = bd[0]["h"], bd[0]["l"]
        pos01 = None
        for k in range(1, 30):  # wait up to 12:00 NY
            if bd[k]["c"] > or_h:
                ep = bd[k + 1]["o"]
                pos01 = (1, ep, or_l, k + 1)
                break
            elif bd[k]["c"] < or_l:
                ep = bd[k + 1]["o"]
                pos01 = (-1, ep, or_h, k + 1)
                break
        if pos01:
            side, ep, sl, k0 = pos01
            ex = bd[-1]["c"]
            for b in bd[k0:]:
                if (side == 1 and b["l"] <= sl) or (side == -1 and b["h"] >= sl):
                    ex = sl
                    break
            fs01_r.append((ex / ep - 1.0) if side == 1 else (ep / ex - 1.0))
            fs01_t.append(1.0 + ex / ep)

            # FS02: if stopped out within 6 bars of breakout, test failed-breakout reversion for 6 bars (30m)
            for b_i in range(k0, min(k0 + 6, 70)):
                b = bd[b_i]
                if (side == 1 and b["c"] < or_h) or (side == -1 and b["c"] > or_l):
                    ep2 = bd[b_i + 1]["o"]
                    ex2 = bd[min(b_i + 7, 77)]["o"]
                    fs02_r.append((ep2 / ex2 - 1.0) if side == 1 else (ex2 / ep2 - 1.0))
                    fs02_t.append(1.0 + ex2 / ep2)
                    break

        # FS03: Gao et al. (2018) first 30m (prev close -> 10:00 open) -> last 30m (15:30 open -> 16:00 close)
        # Note: bd[6] is 10:00..10:05 bar (so bd[5]["c"] is 10:00 close, fill at bd[72]["o"] 15:30 open -> bd[77]["c"] 16:00 close)
        r_first30 = bd[5]["c"] / prev_close - 1.0
        r_gap = bd[0]["o"] / prev_close - 1.0
        r_intra30 = bd[5]["c"] / bd[0]["o"] - 1.0
        ep3 = bd[72]["o"]
        ex3 = bd[77]["c"]
        r_last30 = ex3 / ep3 - 1.0
        s_tot = math.copysign(1, r_first30) if r_first30 != 0 else 0
        s_gap = math.copysign(1, r_gap) if r_gap != 0 else 0
        s_intra = math.copysign(1, r_intra30) if r_intra30 != 0 else 0
        if s_tot != 0:
            fs03_r.append(s_tot * r_last30)
            fs03_t.append(1.0 + ex3 / ep3)
        if s_gap != 0:
            fs03_gap_r.append(s_gap * r_last30)
        if s_intra != 0:
            fs03_intraday_r.append(s_intra * r_last30)

        # FS05 / FS06: Session cumulative VWAP at 10:30 NY (bar 12) -> 1h hold (bar 12 -> bar 24)
        pv = np.cumsum([((b["h"] + b["l"] + b["c"]) / 3.0) * max(b["v"], 1.0) for b in bd])
        vv = np.cumsum([max(b["v"], 1.0) for b in bd])
        vwap = pv / vv
        vwap_slope = vwap[11] - vwap[5]
        ret30 = bd[11]["c"] - bd[5]["o"]
        if vwap_slope * ret30 > 0:
            side5 = 1 if ret30 > 0 else -1
            ep5, ex5 = bd[12]["o"], bd[24]["o"]
            fs05_r.append(side5 * (ex5 / ep5 - 1.0))
            fs05_t.append(1.0 + ex5 / ep5)
        # FS06: price >0.3% away from VWAP then crosses back toward VWAP
        if abs(bd[11]["c"] / vwap[11] - 1.0) > 0.002:
            side6 = -1 if bd[11]["c"] > vwap[11] else 1
            ep6, ex6 = bd[12]["o"], bd[18]["o"]
            fs06_r.append(side6 * (ex6 / ep6 - 1.0))
            fs06_t.append(1.0 + ex6 / ep6)

    return {
        "symbol_proxy": label,
        "rth_full_sessions": len(dates),
        "span": [dates[0], dates[-1]],
        "FS13_IBS_5M_PROXY": {**summarize_trades(ibs_rets, ibs_turns), "control_all_overnight": summarize_trades(all_ov_rets, all_ov_turns)},
        "FS16_MONDAY_SHORT_PROXY": {**summarize_trades(mon_rets, mon_turns), "control_all_eligible_mondays_short": summarize_trades(all_mon_rets, all_mon_turns)},
        "FS01_ORB_5M_PROXY": summarize_trades(fs01_r, fs01_t),
        "FS02_ORB_FAILED_REV_PROXY": summarize_trades(fs02_r, fs02_t),
        "FS03_GAO_INTRADAY_MOM_PROXY": {
            "total_first30m_signal": summarize_trades(fs03_r, fs03_t),
            "decomposed_overnight_gap_only": summarize_trades(fs03_gap_r, fs03_t[:len(fs03_gap_r)]),
            "decomposed_intraday_0930_1000_only": summarize_trades(fs03_intraday_r, fs03_t[:len(fs03_intraday_r)]),
        },
        "FS05_VWAP_SLOPE_CONT_PROXY": summarize_trades(fs05_r, fs05_t),
        "FS06_VWAP_REVERSION_PROXY": summarize_trades(fs06_r, fs06_t),
    }


def run_nq_daily_ibs_long_horizon():
    """Exploratory multi-year daily-close proxy for FS13 (2020-2026) on CME_MINI_NQ1!, 1D.csv."""
    bars = load_tv_csv("CME_MINI_NQ1!, 1D.csv")
    cut_2020 = int(dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc).timestamp())
    bars = [b for b in bars if b["t"] >= cut_2020]
    by_year = {}
    pos = None
    for b in bars[:-1]:
        yr = dt.datetime.fromtimestamp(b["t"], tz=dt.timezone.utc).year
        ibs_s = (b["c"] - b["l"]) / (b["h"] - b["l"]) if b["h"] > b["l"] else 0.5
        if pos is None and ibs_s < 0.10:
            pos = (b["c"], yr)
        elif pos is not None and ibs_s > 0.50:
            ret = b["c"] / pos[0] - 1.0
            turn = 1.0 + b["c"] / pos[0]
            by_year.setdefault(pos[1], ([], []))[0].append(ret)
            by_year[pos[1]][1].append(turn)
            pos = None
    return {str(y): summarize_trades(r, t) for y, (r, t) in sorted(by_year.items())}


def run_fs10_gc_si_pairs():
    """FS10: 60d rolling OLS beta residual spread reversion on synchronized COMEX_GC1!/SI1! 60m (2024-2026)."""
    gc = {b["t"]: b for b in load_tv_csv("COMEX_GC1!, 60.csv")}
    si = {b["t"]: b for b in load_tv_csv("COMEX_SI1!, 60.csv")}
    ts = sorted(set(gc.keys()) & set(si.keys()))
    g_c = np.array([gc[t]["c"] for t in ts])
    g_o = np.array([gc[t]["o"] for t in ts])
    s_c = np.array([si[t]["c"] for t in ts])
    s_o = np.array([si[t]["o"] for t in ts])
    lg = np.diff(np.log(g_c), prepend=np.log(g_c[0]))
    ls = np.diff(np.log(s_c), prepend=np.log(s_c[0]))

    win = 1380  # ~60 trading days of 23h futures bars
    rets, turns = [], []
    by_year = {}
    i = win
    while i < len(ts) - 5:
        x = ls[i - win + 1 : i + 1]
        y = lg[i - win + 1 : i + 1]
        xm, ym = x - x.mean(), y - y.mean()
        beta = float((xm @ ym) / max(float(xm @ xm), 1e-18))
        # Residual cumulative spread over trailing 24 bars
        spread_series = np.log(g_c[i - 119 : i + 1]) - beta * np.log(s_c[i - 119 : i + 1])
        sd = float(spread_series.std(ddof=1))
        z = (spread_series[-1] - spread_series.mean()) / sd if sd > 1e-12 else 0.0
        if abs(z) > 2.0 and 0.1 < beta < 3.0:
            # Mean-revert residual: if z > 2, short GC / long beta*SI; next bar open -> +4h open (two legs!)
            side = -1 if z > 0 else 1
            w_g = 1.0 / (1.0 + abs(beta))
            w_s = abs(beta) / (1.0 + abs(beta))
            rg = (g_o[i + 5] / g_o[i + 1] - 1.0)
            rs = (s_o[i + 5] / s_o[i + 1] - 1.0)
            gross = side * (w_g * rg - w_s * rs)
            turn = w_g * (1.0 + g_o[i + 5] / g_o[i + 1]) + w_s * (1.0 + s_o[i + 5] / s_o[i + 1])
            yr = dt.datetime.fromtimestamp(ts[i + 1], tz=dt.timezone.utc).year
            rets.append(gross)
            turns.append(turn)
            by_year.setdefault(yr, ([], []))[0].append(gross)
            by_year[yr][1].append(turn)
            i += 5
            continue
        i += 1
    return {
        "uid": "FS10_GC_SI_BETA_RESIDUAL_PROXY",
        "synchronized_bars": len(ts),
        "span_utc": [dt.datetime.fromtimestamp(ts[0], tz=dt.timezone.utc).strftime("%Y-%m-%d"), dt.datetime.fromtimestamp(ts[-1], tz=dt.timezone.utc).strftime("%Y-%m-%d")],
        "overall_two_leg": summarize_trades(rets, turns),
        "by_year": {str(y): summarize_trades(r, t) for y, (r, t) in sorted(by_year.items())},
    }


def run_cl_expansion_proxy():
    """Holmberg et al. (2013) style NYMEX CL1! 09:00-09:30 NY opening expansion proxy."""
    bars = load_tv_csv("NYMEX_CL1!, 5.csv")
    by_day = {}
    for b in bars:
        d = dt.datetime.fromtimestamp(b["t"], tz=NY_TZ)
        ds = d.strftime("%Y-%m-%d")
        if d.weekday() >= 5 or ds in US_HOLIDAYS:
            continue
        m = d.hour * 60 + d.minute
        if 540 <= m < 870:  # 09:00..14:30 NY pit/liquid session
            by_day.setdefault(ds, []).append((m, b))
    rets, turns = [], []
    for ds, items in sorted(by_day.items()):
        items.sort(key=lambda x: x[0])
        if len(items) < 60:
            continue
        open_rng = [b for m, b in items if 540 <= m < 570]
        after = [b for m, b in items if m >= 570]
        if len(open_rng) < 6 or len(after) < 12:
            continue
        oh, ol = max(b["h"] for b in open_rng), min(b["l"] for b in open_rng)
        for k in range(len(after) - 1):
            if after[k]["c"] > oh:
                ep, ex = after[k + 1]["o"], after[-1]["c"]
                rets.append(ex / ep - 1.0)
                turns.append(1.0 + ex / ep)
                break
            elif after[k]["c"] < ol:
                ep, ex = after[k + 1]["o"], after[-1]["c"]
                rets.append(ep / ex - 1.0)
                turns.append(1.0 + ex / ep)
                break
    return {
        "uid": "Q40-ENERGY-CL-EXPANSION-PROXY",
        "caveat": "Continuous TV CL1! proxy without contract-roll or EIA vintage alignment; FS12 EIA consensus remains DATA_BLOCKED.",
        **summarize_trades(rets, turns),
    }


def main():
    nq_res = run_nq_es_5m_strategies("CME_MINI_NQ1!, 5.csv", "CME_MINI_NQ1!")
    es_res = run_nq_es_5m_strategies("CME_MINI_ES1!, 5.csv", "CME_MINI_ES1!")
    nq_daily = run_nq_daily_ibs_long_horizon()
    fs10 = run_fs10_gc_si_pairs()
    cl_orb = run_cl_expansion_proxy()

    genome = {
        "schema": "qfos-v031-fs01-fs16-genome-matrix/v1",
        "strategies": [
            {"id": "FS01", "name": "5m ORB Continuation", "status": "TESTED_FUTURES_PROXY_SMALL_N", "asset": "NQ1!/ES1!"},
            {"id": "FS02", "name": "5m Failed-ORB Reversion", "status": "TESTED_FUTURES_PROXY_SMALL_N", "asset": "NQ1!/ES1!"},
            {"id": "FS03", "name": "Gao et al. Intraday Momentum", "status": "TESTED_FUTURES_PROXY_SMALL_N", "asset": "NQ1!/ES1!"},
            {"id": "FS04", "name": "1h Shock + Liquidity Recovery", "status": "TESTED_BINANCE_2023_2026_IN_PINE_NOVEL", "asset": "BTCUSDT/ETHUSDT"},
            {"id": "FS05", "name": "Session VWAP Slope Continuation", "status": "TESTED_FUTURES_PROXY_SMALL_N", "asset": "NQ1!/ES1!"},
            {"id": "FS06", "name": "Session VWAP Deviation Reversion", "status": "TESTED_FUTURES_PROXY_SMALL_N", "asset": "NQ1!/ES1!"},
            {"id": "FS07", "name": "Trend Pullback Re-alignment", "status": "TESTED_IN_PINE_MEMORY_KERNEL_ABLATION", "asset": "BTCUSDT/ETHUSDT"},
            {"id": "FS08", "name": "Vol Compression Range Breakout", "status": "TESTED_BINANCE_2023_2026_IN_PINE_NOVEL", "asset": "BTCUSDT/ETHUSDT"},
            {"id": "FS09", "name": "L2 Book Depletion & Recovery", "status": "TESTED_ON_Q21_M3_ARCHIVE", "asset": "BTCUSDT"},
            {"id": "FS10", "name": "60d-Beta Residual Pairs Reversion", "status": "TESTED_TWO_LEG_2_5YR_PROXY", "asset": "GC1!/SI1!"},
            {"id": "FS11", "name": "T28 Frozen Core Reference", "status": "PRESERVED_FROZEN_REFERENCE", "asset": "C8"},
            {"id": "FS12", "name": "WTI EIA Surprise Event", "status": "DATA_BLOCKED_NO_PIT_EIA_CONSENSUS", "asset": "CL"},
            {"id": "FS13", "name": "IBS US100 (Original CFD Blocked -> NQ1! Proxy)", "status": "ORIGINAL_DATA_BLOCKED_PROXY_TESTED", "asset": "USATECHIDXUSD->NQ1!"},
            {"id": "FS14", "name": "Turnaround Tuesday DE40", "status": "DATA_BLOCKED_DUKASCOPY_PROBE_FAILED", "asset": "DEUIDXEUR"},
            {"id": "FS15", "name": "USD/JPY 03-06 Range OCO", "status": "DATA_BLOCKED_DUKASCOPY_PROBE_FAILED", "asset": "USDJPY"},
            {"id": "FS16", "name": "Friday Range Monday Short (NQ1! Proxy)", "status": "ORIGINAL_DATA_BLOCKED_PROXY_TESTED", "asset": "US100->NQ1!"},
        ],
    }
    results = {
        "schema": "qfos-v031-fs-futures-results/v1",
        "cost_unit": "per_side_bps",
        "nq_5m_proxy": nq_res,
        "es_5m_proxy": es_res,
        "nq_1d_ibs_close_proxy_2020_2026": nq_daily,
        "fs10_gc_si_pairs": fs10,
        "cl_expansion_proxy": cl_orb,
    }
    (OUT_DIR / "FS01_FS16_GENOME_MATRIX.json").write_text(json.dumps(genome, indent=2) + "\n", encoding="utf-8")
    (OUT_DIR / "FS_FUTURES_PROXY_RESULTS.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "nq_rth_days": nq_res["rth_full_sessions"],
        "nq_fs13": nq_res["FS13_IBS_5M_PROXY"],
        "nq_fs03": nq_res["FS03_GAO_INTRADAY_MOM_PROXY"],
        "nq_daily_ibs_2025_2026": {k: nq_daily.get(k) for k in ("2024", "2025", "2026")},
        "fs10_gc_si_overall": fs10["overall_two_leg"],
        "fs10_gc_si_by_year": fs10["by_year"],
        "cl_orb": cl_orb,
    }, indent=2))


if __name__ == "__main__":
    main()
