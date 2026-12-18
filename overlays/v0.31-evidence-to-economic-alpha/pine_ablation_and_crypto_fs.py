#!/usr/bin/env python3
"""Causal ablation experiments for user-provided 21 Pine indicators (P1, P2, P3)
and Crypto FS04/FS08 across 2023-2026 BTCUSDT & ETHUSDT 1h + funding + sampled M2/metrics."""

import datetime as dt
import json
import math
import pathlib
import numpy as np

OV = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(__file__).resolve().parents[4]
HIST = ROOT / ".qfos_v031_cache" / "historical"
CACHE_DAILY = ROOT / ".qfos_v031_cache" / "daily_sleeves_pine_fs.json"

H_MS = 3_600_000
COST_GRID_BP = [0, 2, 5, 10, 20]


def load_asset_1h(sym):
    perp = json.loads((HIST / f"{sym}_perp_1h.json").read_bytes())
    fund = json.loads((HIST / f"{sym}_funding.json").read_bytes())
    ts = np.array([int(r[0]) for r in perp], dtype=np.int64)
    o = np.array([float(r[1]) for r in perp], dtype=np.float64)
    h = np.array([float(r[2]) for r in perp], dtype=np.float64)
    l = np.array([float(r[3]) for r in perp], dtype=np.float64)
    c = np.array([float(r[4]) for r in perp], dtype=np.float64)
    v = np.array([float(r[5]) for r in perp], dtype=np.float64)
    qv = np.array([float(r[7]) for r in perp], dtype=np.float64)

    f_map = {round(int(r["fundingTime"]) / H_MS) * H_MS: float(r["fundingRate"]) for r in fund}
    # Associate settlement T_f with bar k such that open_ms[k] + H_MS == T_f (position held across T_f instant)
    f_bar = np.zeros(len(ts), dtype=np.float64)
    applied_f = set()
    for k in range(len(ts)):
        t_end = int(ts[k]) + H_MS
        if t_end in f_map and t_end not in applied_f:
            f_bar[k] = f_map[t_end]
            applied_f.add(t_end)
    return {"ts": ts, "o": o, "h": h, "l": l, "c": c, "v": v, "qv": qv, "f_bar": f_bar}


def ema_arr(x, alpha):
    out = np.empty_like(x)
    out[0] = x[0]
    one_m = 1.0 - alpha
    for i in range(1, len(x)):
        out[i] = alpha * x[i] + one_m * out[i - 1]
    return out


def verify_pine01_equivalence(close):
    d = 0.96
    s = 0.12
    mem = np.empty_like(close)
    mem[0] = close[0]
    for i in range(1, len(close)):
        m1 = mem[i - 1] + s * (close[i] - mem[i - 1])
        mem[i] = d * m1 + (1.0 - d) * close[i]
    alpha_eq = 1.0 - d * (1.0 - s)
    ema = ema_arr(close, alpha_eq)
    max_abs = float(np.max(np.abs(mem - ema)))
    max_rel = float(np.max(np.abs(mem - ema) / np.maximum(np.abs(ema), 1e-12)))
    return {
        "alpha_formula": "1 - d*(1 - s) = 1 - 0.96*0.88 = 0.1552",
        "alpha_eq": alpha_eq,
        "max_abs_diff": max_abs,
        "max_rel_diff": max_rel,
        "equivalent_rel_lt_1e12": bool(max_rel < 1e-12),
    }


def signals_to_daily_returns(ts, o, c, f_bar, w_sig, start_idx=200):
    """w_sig[t] computed at close of bar t -> active during bar k = t+1 ([o[k], o[k+1])).
    Returns dict {date_str: {fee_bp: ret}}, total turnover, trade_bars."""
    n = len(ts)
    # Bar k has return r_k = o[k+1]/o[k] - 1 (last bar uses c[n-1]/o[n-1] - 1)
    r_bar = np.zeros(n, dtype=np.float64)
    r_bar[:-1] = o[1:] / o[:-1] - 1.0
    r_bar[-1] = c[-1] / o[-1] - 1.0

    # Active weight on bar k is w_sig[k-1]
    w_act = np.zeros(n, dtype=np.float64)
    w_act[start_idx + 1 :] = w_sig[start_idx : n - 1]
    dw = np.abs(np.diff(w_act, prepend=0.0))

    # Build day map
    dates = [dt.datetime.fromtimestamp(int(t) / 1000, dt.timezone.utc).strftime("%Y-%m-%d") for t in ts]
    uniq_dates = sorted(set(dates))
    date_to_idx = {d: i for i, d in enumerate(uniq_dates)}
    d_idx = np.array([date_to_idx[d] for d in dates], dtype=np.int32)

    gross_h = w_act * r_bar - w_act * f_bar
    # Additive hourly within-day aggregation (exact fixed-notional intraday pnl sums)
    res_by_fee = {}
    for fee in COST_GRID_BP:
        net_h = gross_h - (fee / 1e4) * dw
        d_ret = np.bincount(d_idx, weights=net_h, minlength=len(uniq_dates))
        res_by_fee[str(fee)] = d_ret

    active_entries = int(np.sum(dw[1:] > 1e-12))
    total_turn = float(np.sum(dw))
    exposure_frac = float(np.mean(np.abs(w_act[start_idx + 1 :]) > 1e-12))
    return uniq_dates, res_by_fee, {"active_transitions": active_entries, "total_turnover": total_turn, "exposure_frac": exposure_frac}


def summarize_period(uniq_dates, d_ret_by_fee, mask_fn):
    idx = [i for i, d in enumerate(uniq_dates) if mask_fn(d)]
    out = {"n_days": len(idx), "net_pct": {}, "sharpe": {}, "mdd_pct": {}}
    if not idx:
        return out
    for fee in COST_GRID_BP:
        r = d_ret_by_fee[str(fee)][idx]
        eq = np.cumsum(r)
        peak = np.maximum.accumulate(np.r_[0.0, eq])
        mdd = float(np.max(peak - np.r_[0.0, eq]) * 100.0)
        sd = float(np.std(r))
        sr = float(np.mean(r) / sd * math.sqrt(365.0)) if sd > 1e-12 else 0.0
        out["net_pct"][str(fee)] = float(np.sum(r) * 100.0)
        out["sharpe"][str(fee)] = sr
        out["mdd_pct"][str(fee)] = mdd
    return out


def eval_strategy_multi(ts_b, o_b, c_b, f_b, w_b, ts_e, o_e, c_e, f_e, w_e, start_idx=200):
    db, rb, met_b = signals_to_daily_returns(ts_b, o_b, c_b, f_b, w_b, start_idx)
    de, re, met_e = signals_to_daily_returns(ts_e, o_e, c_e, f_e, w_e, start_idx)
    assert db == de, "Date mismatch between BTC and ETH"
    rb_eq = {str(fee): 0.5 * (rb[str(fee)] + re[str(fee)]) for fee in COST_GRID_BP}
    periods = {
        "2023_2024_cal": lambda d: d[:4] in ("2023", "2024"),
        "2025": lambda d: d[:4] == "2025",
        "2026": lambda d: d[:4] == "2026",
        "2025_2026": lambda d: d[:4] in ("2025", "2026"),
    }
    summary = {
        "btc": {p: summarize_period(db, rb, fn) for p, fn in periods.items()},
        "eth": {p: summarize_period(de, re, fn) for p, fn in periods.items()},
        "ew_50_50": {p: summarize_period(db, rb_eq, fn) for p, fn in periods.items()},
        "activity_btc": met_b,
        "activity_eth": met_e,
    }
    daily_5bp = {d: float(rb_eq["5"][i]) for i, d in enumerate(db)}
    return summary, daily_5bp


# --- Pine Family 1: 19-Time-Based-Reversion vs 05/18 Z-Score ---
def build_p1_signals(c):
    n = len(c)
    # 50-period SMA
    sma50 = np.full(n, np.nan)
    sd50 = np.full(n, np.nan)
    cs = np.cumsum(np.r_[0.0, c])
    cs2 = np.cumsum(np.r_[0.0, c * c])
    sma50[49:] = (cs[50:] - cs[:-50]) / 50.0
    var50 = np.maximum((cs2[50:] - cs2[:-50]) / 50.0 - sma50[49:] ** 2, 1e-12)
    sd50[49:] = np.sqrt(var50)

    streak_up = np.zeros(n)
    streak_dn = np.zeros(n)
    for i in range(50, n):
        if c[i] > sma50[i]:
            streak_up[i] = streak_up[i - 1] + 1
            streak_dn[i] = 0
        elif c[i] < sma50[i]:
            streak_dn[i] = streak_dn[i - 1] + 1
            streak_up[i] = 0

    # Pine 19 avgLength = 50 -> rolling mean of (streak + 1)
    avg_up = np.full(n, np.nan)
    avg_dn = np.full(n, np.nan)
    for i in range(100, n):
        avg_up[i] = np.mean(streak_up[i - 49 : i + 1] + 1.0)
        avg_dn[i] = np.mean(streak_dn[i - 49 : i + 1] + 1.0)

    # Variant A: Counter-streak reversion (streak >= 2.0 * avg), hold until streak breaks or max 24h
    w_counter = np.zeros(n)
    hold_rem = 0
    cur_pos = 0.0
    for i in range(120, n):
        if cur_pos == -1.0 and (streak_up[i] == 0 or hold_rem <= 0):
            cur_pos = 0.0
        elif cur_pos == 1.0 and (streak_dn[i] == 0 or hold_rem <= 0):
            cur_pos = 0.0
        if cur_pos == 0.0:
            if streak_up[i] >= 2.0 * avg_up[i]:
                cur_pos = -1.0
                hold_rem = 24
            elif streak_dn[i] >= 2.0 * avg_dn[i]:
                cur_pos = 1.0
                hold_rem = 24
        else:
            hold_rem -= 1
        w_counter[i] = cur_pos

    # Variant B: Pine 19 exact "Safe Trend" (avg < streak < 1.5*avg), flat at exhaustion >= 1.5*avg
    w_safe = np.zeros(n)
    for i in range(120, n):
        if avg_up[i] < streak_up[i] < 1.5 * avg_up[i]:
            w_safe[i] = 1.0
        elif avg_dn[i] < streak_dn[i] < 1.5 * avg_dn[i]:
            w_safe[i] = -1.0
        else:
            w_safe[i] = 0.0

    # Control: Simple Z-Score Reversion (|Z_50| > 2.0, exit |Z_50| < 0.5)
    w_z = np.zeros(n)
    pos = 0.0
    for i in range(120, n):
        z = (c[i] - sma50[i]) / sd50[i]
        if pos == 0.0:
            if z > 2.0:
                pos = -1.0
            elif z < -2.0:
                pos = 1.0
        elif abs(z) < 0.5:
            pos = 0.0
        w_z[i] = pos

    w_long = np.ones(n)
    return {
        "P1_19_COUNTER_STREAK_2X": w_counter,
        "P1_19_SAFE_TREND": w_safe,
        "CTRL_SIMPLE_ZSCORE_2_0": w_z,
        "CTRL_ALWAYS_LONG": w_long,
    }


# --- Pine Family 3: EMA(0.1552) -> +01 Memory Band -> +20 Causal NW Kernel -> +07 Vol Trail ---
def build_p3_signals(c, h, l):
    n = len(c)
    alpha = 1.0 - 0.96 * (1.0 - 0.12)  # 0.1552
    mem = ema_arr(c, alpha)

    # 01 Price Memory bands: EMA(|c - mem|, 34) * 1.6
    alpha_dev = 2.0 / (34.0 + 1.0)
    dev = ema_arr(np.abs(c - mem), alpha_dev)
    band = 1.6 * dev

    # Step 0: raw sign(c - mem)
    w0_ls = np.where(c > mem, 1.0, -1.0)
    w0_lf = np.where(c > mem, 1.0, 0.0)

    # Step 1: exact 01 hysteresis bands
    w1_ls = np.zeros(n)
    st = 1.0
    for i in range(1, n):
        if st == 1.0 and c[i] < mem[i] - band[i]:
            st = -1.0
        elif st == -1.0 and c[i] > mem[i] + band[i]:
            st = 1.0
        w1_ls[i] = st
    w1_lf = np.maximum(w1_ls, 0.0)

    # Step 2: +20 Causal Backward Gaussian Nadaraya-Watson kernel slope (window=50, h=8.0)
    win = 50
    idx_lag = np.arange(win, dtype=np.float64)
    weights = np.exp(-(idx_lag ** 2) / (2.0 * (8.0 ** 2)))
    weights /= np.sum(weights)
    nw = np.empty(n)
    nw[:win] = c[:win]
    for i in range(win, n):
        # reverse window so lag 0 corresponds to c[i]
        nw[i] = float(np.dot(weights, c[i - win + 1 : i + 1][::-1]))
    nw_slope = np.r_[0.0, np.diff(nw)]
    w2_ls = np.where((w1_ls == 1.0) & (nw_slope > 0), 1.0, np.where((w1_ls == -1.0) & (nw_slope < 0), -1.0, 0.0))
    w2_lf = np.where((w1_ls == 1.0) & (nw_slope > 0), 1.0, 0.0)

    # Step 3: +07 Vol-Adjusted Trail (ATR14/stddev20 hybrid proxy: rolling 20-bar TR mean * 2.5 ratchet)
    tr = np.maximum(h - l, np.maximum(np.abs(h - np.r_[c[0], c[:-1]]), np.abs(l - np.r_[c[0], c[:-1]])))
    atr20 = ema_arr(tr, 2.0 / 21.0)
    w3_lf = np.zeros(n)
    in_pos = False
    trail = -1e18
    for i in range(60, n):
        if not in_pos:
            if w2_lf[i] == 1.0:
                in_pos = True
                trail = c[i] - 2.5 * atr20[i]
        else:
            trail = max(trail, c[i] - 2.5 * atr20[i])
            if c[i] < trail or w1_ls[i] == -1.0:
                in_pos = False
                trail = -1e18
        w3_lf[i] = 1.0 if in_pos else 0.0

    # 00:00 UTC daily-rebalanced version of STEP1 Long-Flat (tests 00:00 UTC netting against EQ1/EQ2 in Step 5)
    return {
        "P3_STEP0_EMA01552_LS": w0_ls,
        "P3_STEP0_EMA01552_LF": w0_lf,
        "P3_STEP1_MEMORY_BAND_LS": w1_ls,
        "P3_STEP1_MEMORY_BAND_LF": w1_lf,
        "P3_STEP2_PLUS_NW_KERNEL_LS": w2_ls,
        "P3_STEP2_PLUS_NW_KERNEL_LF": w2_lf,
        "P3_STEP3_PLUS_VOL_TRAIL_LF": w3_lf,
    }


# --- Pine Family 2: 13/16 Candle CVD Proxy vs Actual Taker/OI + M2 BookDepth on Sampled 66 Days ---
def eval_p2_sampled_days(btc, eth):
    mt = json.loads((HIST / "sampled_metrics_5m.json").read_bytes())
    bd = json.loads((HIST / "sampled_bookDepth_M2.json").read_bytes())
    results = {}

    for sym, d_arr in (("BTCUSDT", btc), ("ETHUSDT", eth)):
        # Index 1h bars by open_ms
        ts = d_arr["ts"]
        o, h, l, c, v, f_bar = d_arr["o"], d_arr["h"], d_arr["l"], d_arr["c"], d_arr["v"], d_arr["f_bar"]
        ts_to_i = {int(t): i for i, t in enumerate(ts)}

        # Aggregate 5m metrics into 1h buckets keyed by hour_open_ms
        m_hourly = {}
        for row in mt[sym]:
            t_ms = int(dt.datetime.strptime(row["create_time"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
            # metric timestamp at hh:05..hh:55 or hh:00 belongs to closed hour ending at ceil?
            # e.g. 00:05..00:55 + next 01:00 -> belongs to hour ending at hh+1 if mm>0 else hh
            h_close = ((t_ms + H_MS - 1) // H_MS) * H_MS
            h_open = h_close - H_MS
            rec = m_hourly.setdefault(h_open, {"takers": [], "oi_last": None, "ts_last": -1})
            lr = float(row["sum_taker_long_short_vol_ratio"])
            oi = float(row["sum_open_interest"])
            if lr > 0:
                rec["takers"].append(math.log(lr))
            if t_ms > rec["ts_last"]:
                rec["ts_last"] = t_ms
                rec["oi_last"] = oi

        # Aggregate bookDepth M2 ±1% bid/ask USD notional keyed by hour_close <= T_close (last snapshot in bar)
        bd_by_ts = {}
        for row in bd[sym]:
            pct_val = float(row["percentage"])
            if pct_val not in (-1.0, 1.0):
                continue
            t_ms = int(dt.datetime.strptime(row["timestamp"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
            rec = bd_by_ts.setdefault(t_ms, {})
            rec[pct_val] = abs(float(row["notional"]))
        bd_hourly = {}
        for t_ms, rec in bd_by_ts.items():
            if -1.0 in rec and 1.0 in rec:
                h_open = (t_ms // H_MS) * H_MS
                prev = bd_hourly.get(h_open)
                if prev is None or t_ms > prev[0]:
                    min1 = min(rec[-1.0], rec[1.0])
                    imb1 = (rec[-1.0] - rec[1.0]) / (rec[-1.0] + rec[1.0] + 1e-9)
                    bd_hourly[h_open] = (t_ms, min1, imb1)

        # Sampled dates that exist in both metrics and bookDepth
        sample_hours = sorted(set(m_hourly.keys()) & set(bd_hourly.keys()) & set(ts_to_i.keys()))
        # Compute features per hour
        clv = np.where((h - l) > 1e-9, ((c - l) - (h - c)) / (h - l) * v, 0.0)
        # trailing 12h candle CVD z-score (works continuously across sampled single days since prior 1h klines exist!)
        clv_z = np.zeros(len(ts))
        for i in range(24, len(ts)):
            w = clv[i - 23 : i + 1]
            sd = float(np.std(w))
            clv_z[i] = (clv[i] - float(np.mean(w))) / sd if sd > 1e-12 else 0.0

        # Realized M2 25th pct depth threshold calibrated on 2025 sampled hours
        depths_2025 = [bd_hourly[t][1] for t in sample_hours if dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).year == 2025]
        depth_p25_2025 = float(np.quantile(depths_2025, 0.25)) if depths_2025 else 0.0
        takers_2025 = [float(np.mean(m_hourly[t]["takers"])) for t in sample_hours if m_hourly[t]["takers"] and dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).year == 2025]
        taker_hi_2025 = float(np.quantile(takers_2025, 0.80)) if takers_2025 else 0.1
        taker_lo_2025 = float(np.quantile(takers_2025, 0.20)) if takers_2025 else -0.1

        # Build event-level 4h hold comparison across valid sampled hours (with i+4 < len(ts))
        trades = {k: [] for k in ("CANDLE_CVD_PROXY", "REAL_TAKER_OI", "REAL_TAKER_OI_M2_GATED", "MATCHED_BAR_LONG")}
        for t in sample_hours:
            i = ts_to_i[t]
            if i + 5 >= len(ts):
                continue
            prev_t = t - H_MS
            if (
                prev_t not in m_hourly
                or m_hourly[prev_t]["oi_last"] is None
                or m_hourly[t]["oi_last"] is None
                or m_hourly[prev_t]["oi_last"] <= 0
                or m_hourly[t]["oi_last"] <= 0
            ):
                continue
            yr = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).year
            # 4h hold over [i+1 .. i+4] (open[i+5]/open[i+1] - 1) and funding settled in those 4 bars
            r4 = float(o[i + 5] / o[i + 1] - 1.0)
            f4 = float(np.sum(f_bar[i + 1 : i + 5]))
            trades["MATCHED_BAR_LONG"].append((yr, 1.0, r4 - f4))

            # 1) Candle CVD proxy
            if abs(clv_z[i]) > 1.5:
                s = 1.0 if clv_z[i] > 0 else -1.0
                trades["CANDLE_CVD_PROXY"].append((yr, s, s * r4 - s * f4))

            # 2) Real taker log ratio + positive OI expansion
            tk = float(np.mean(m_hourly[t]["takers"])) if m_hourly[t]["takers"] else 0.0
            oi_chg = m_hourly[t]["oi_last"] / m_hourly[prev_t]["oi_last"] - 1.0
            s_real = 0.0
            if tk >= taker_hi_2025 and oi_chg > 0:
                s_real = 1.0
            elif tk <= taker_lo_2025 and oi_chg > 0:
                s_real = -1.0
            if s_real != 0.0:
                trades["REAL_TAKER_OI"].append((yr, s_real, s_real * r4 - s_real * f4))
                _, d1, imb1 = bd_hourly[t]
                # Require adequate depth (>= p25) and non-adverse 1% imbalance
                if d1 >= depth_p25_2025 and s_real * imb1 > -0.15:
                    trades["REAL_TAKER_OI_M2_GATED"].append((yr, s_real, s_real * r4 - s_real * f4))

        sym_res = {
            "sample_hours": len(sample_hours),
            "cal_2025_thresholds": {"depth_1pct_p25_usd": depth_p25_2025, "taker_log_p20": taker_lo_2025, "taker_log_p80": taker_hi_2025},
            "variants": {},
        }
        for name, rows in trades.items():
            sym_res["variants"][name] = {}
            for split_name, yr_set in (("2025_cal", {2025}), ("2026_test", {2026}), ("all_sampled", {2025, 2026})):
                sub = [x[2] for x in rows if x[0] in yr_set]
                n_tr = len(sub)
                gross_bp = 1e4 * float(np.mean(sub)) if n_tr else 0.0
                sym_res["variants"][name][split_name] = {
                    "n_trades": n_tr,
                    "gross_0bp_mean_bp": gross_bp,
                    "net_2bp_mean_bp": gross_bp - 4.0 if n_tr else 0.0,
                    "net_5bp_mean_bp": gross_bp - 10.0 if n_tr else 0.0,
                    "sum_gross_pct": 100.0 * float(np.sum(sub)) if n_tr else 0.0,
                    "sum_net5bp_pct": 100.0 * float(np.sum([x - 0.0010 for x in sub])) if n_tr else 0.0,
                }
        results[sym] = sym_res
    return results


# --- Crypto FS04 & FS08 ---
def build_crypto_fs_signals(c, h, l):
    n = len(c)
    r1 = np.r_[0.0, c[1:] / c[:-1] - 1.0]
    rv24 = np.zeros(n)
    rng_ratio = np.zeros(n)
    hi24 = np.zeros(n)
    lo24 = np.zeros(n)
    for i in range(25, n):
        rv24[i] = float(np.std(r1[i - 23 : i + 1]))
        hi24[i] = float(np.max(h[i - 24 : i]))
        lo24[i] = float(np.min(l[i - 24 : i]))
        rng_ratio[i] = (h[i] - l[i]) / max(c[i - 1] * rv24[i], 1e-9)

    # Calibrate 2023-2024 thresholds strictly
    # Assume first 17520 bars ~ 2023-2024 (24*365*2 = 17520)
    cal_end = 17544
    rng_p95 = float(np.quantile(rng_ratio[200:cal_end], 0.95))
    rv_p10 = float(np.quantile(rv24[200:cal_end], 0.10))

    # FS04: 1h extreme shock (|r1| > 2.5*rv24) excluding top-5% structural blowout range -> 1h fade
    w_fs04 = np.zeros(n)
    for i in range(200, n):
        if rv24[i - 1] > 1e-6 and abs(r1[i]) > 2.5 * rv24[i - 1] and rng_ratio[i] < rng_p95:
            w_fs04[i] = -1.0 if r1[i] > 0 else 1.0

    # FS08: Volatility compression (rv24[i-1] < rv_p10) + 24h range breakout -> 4h hold
    w_fs08 = np.zeros(n)
    hold = 0
    pos = 0.0
    for i in range(200, n):
        if hold > 0:
            hold -= 1
            if hold == 0:
                pos = 0.0
        if pos == 0.0 and rv24[i - 1] < rv_p10:
            if c[i] > hi24[i]:
                pos = 1.0
                hold = 3
            elif c[i] < lo24[i]:
                pos = -1.0
                hold = 3
        w_fs08[i] = pos

    return w_fs04, w_fs08, {"fs04_rng_ratio_p95_23_24": rng_p95, "fs08_rv24_p10_23_24": rv_p10}


def main():
    btc = load_asset_1h("BTCUSDT")
    eth = load_asset_1h("ETHUSDT")
    assert np.array_equal(btc["ts"], eth["ts"]), "BTC/ETH hourly grids must match"

    eq_check = verify_pine01_equivalence(btc["c"])

    # P1
    p1_b = build_p1_signals(btc["c"])
    p1_e = build_p1_signals(eth["c"])
    p1_res = {}
    daily_cache = {}
    for name in p1_b:
        res, d5 = eval_strategy_multi(btc["ts"], btc["o"], btc["c"], btc["f_bar"], p1_b[name], eth["ts"], eth["o"], eth["c"], eth["f_bar"], p1_e[name])
        p1_res[name] = res
        daily_cache[name] = d5

    # P2
    p2_res = eval_p2_sampled_days(btc, eth)

    # P3
    p3_b = build_p3_signals(btc["c"], btc["h"], btc["l"])
    p3_e = build_p3_signals(eth["c"], eth["h"], eth["l"])
    p3_res = {}
    for name in p3_b:
        res, d5 = eval_strategy_multi(btc["ts"], btc["o"], btc["c"], btc["f_bar"], p3_b[name], eth["ts"], eth["o"], eth["c"], eth["f_bar"], p3_e[name])
        p3_res[name] = res
        daily_cache[name] = d5

    # Also build exact 00:00 UTC rebalanced version of P3_STEP1_MEMORY_BAND_LF for Step 5 netting demo
    ts_b = btc["ts"]
    is_00utc = (ts_b % 86_400_000) == 0
    w_daily_b = np.copy(p3_b["P3_STEP1_MEMORY_BAND_LF"])
    w_daily_e = np.copy(p3_e["P3_STEP1_MEMORY_BAND_LF"])
    for k in range(1, len(ts_b)):
        # Signal computed at 23:00 bar close (avail at 00:00 UTC next day) -> is_00utc[k+1] means bar k ends at 00:00 UTC!
        if k + 1 < len(ts_b) and not is_00utc[k + 1]:
            w_daily_b[k] = w_daily_b[k - 1]
            w_daily_e[k] = w_daily_e[k - 1]
    res_d, d5_d = eval_strategy_multi(btc["ts"], btc["o"], btc["c"], btc["f_bar"], w_daily_b, eth["ts"], eth["o"], eth["c"], eth["f_bar"], w_daily_e)
    p3_res["P3_STEP1_00UTC_DAILY_LF"] = res_d
    daily_cache["P3_STEP1_00UTC_DAILY_LF"] = d5_d

    # Record exact 00:00 UTC positions (+1 / 0 USD-M sign at 00:00 UTC bar start)
    daily_pos_00utc = {}
    for k in range(200, len(ts_b) - 1):
        if is_00utc[k + 1]:
            d_str = dt.datetime.fromtimestamp(int(ts_b[k + 1]) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
            daily_pos_00utc[d_str] = [float(w_daily_b[k]), float(w_daily_e[k]), float(btc["o"][k + 1]), float(eth["o"][k + 1])]

    # Crypto FS04 & FS08
    fs04_b, fs08_b, th_b = build_crypto_fs_signals(btc["c"], btc["h"], btc["l"])
    fs04_e, fs08_e, th_e = build_crypto_fs_signals(eth["c"], eth["h"], eth["l"])
    res_fs04, d5_fs04 = eval_strategy_multi(btc["ts"], btc["o"], btc["c"], btc["f_bar"], fs04_b, eth["ts"], eth["o"], eth["c"], eth["f_bar"], fs04_e)
    res_fs08, d5_fs08 = eval_strategy_multi(btc["ts"], btc["o"], btc["c"], btc["f_bar"], fs08_b, eth["ts"], eth["o"], eth["c"], eth["f_bar"], fs08_e)
    daily_cache["FS04_CRYPTO"] = d5_fs04
    daily_cache["FS08_CRYPTO"] = d5_fs08

    pine_out = {
        "schema": "qfos-v031-pine-ablation-results/v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "pine01_exact_ema_equivalence": eq_check,
        "Q40-PINE-HAZARD-REV-P1": p1_res,
        "Q40-PINE-FLOW-PROXY-VS-REAL-P1": p2_res,
        "Q40-PINE-MEMORY-KERNEL-ABLATION-P1": p3_res,
    }
    (OV / "PINE_ABLATION_RESULTS.json").write_text(json.dumps(pine_out, indent=2) + "\n", encoding="utf-8")

    fs_crypto_out = {
        "schema": "qfos-v031-fs-crypto-results/v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "calibration_thresholds": {"btc": th_b, "eth": th_e},
        "FS04_CRYPTO_SHOCK_REV_1H": res_fs04,
        "FS08_CRYPTO_VOL_COMPRESSION_4H": res_fs08,
    }
    (OV / "FS_CRYPTO_RESULTS.json").write_text(json.dumps(fs_crypto_out, indent=2) + "\n", encoding="utf-8")

    CACHE_DAILY.write_text(json.dumps({"daily_5bp": daily_cache, "p3_00utc_positions": daily_pos_00utc}, separators=(",", ":")), encoding="utf-8")

    print(json.dumps({
        "status": "OK",
        "pine01_max_abs_diff": eq_check["max_abs_diff"],
        "p1_counter_25_26_ew_5bp": p1_res["P1_19_COUNTER_STREAK_2X"]["ew_50_50"]["2025_2026"]["net_pct"]["5"],
        "p3_step0_lf_25_26_5bp": p3_res["P3_STEP0_EMA01552_LF"]["ew_50_50"]["2025_2026"]["net_pct"]["5"],
        "p3_step1_lf_25_26_5bp": p3_res["P3_STEP1_MEMORY_BAND_LF"]["ew_50_50"]["2025_2026"]["net_pct"]["5"],
        "p3_step2_lf_25_26_5bp": p3_res["P3_STEP2_PLUS_NW_KERNEL_LF"]["ew_50_50"]["2025_2026"]["net_pct"]["5"],
        "p3_step3_lf_25_26_5bp": p3_res["P3_STEP3_PLUS_VOL_TRAIL_LF"]["ew_50_50"]["2025_2026"]["net_pct"]["5"],
        "fs04_25_26_5bp": res_fs04["ew_50_50"]["2025_2026"]["net_pct"]["5"],
        "fs08_25_26_5bp": res_fs08["ew_50_50"]["2025_2026"]["net_pct"]["5"],
    }, indent=2))


if __name__ == "__main__":
    main()
