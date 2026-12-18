#!/usr/bin/env python3
"""Novel Economic Alpha Research (N1, N2, N3) for QFOS v4.0 (overlays/v0.31):
- N1: Funding-Relative Session & Idiosyncratic Single-Asset vs Dual-Asset Volume NY Session (2023-2026)
- N2: BIS WP 1087 Constrained Two-Leg Spot+Perp Cash-and-Carry vs US Treasury Yield (2023-2026)
- N3: Ex-Ante Deribit DVOL + Realized-Vol Tail-Cost Regime Gate vs Simple RV Threshold (2023-2024 fit -> 2025-2026 test)
Saves NOVEL_ALPHA_RESULTS.json and cached daily returns in .qfos_v031_cache/daily_sleeves_novel.json."""

import csv
import datetime as dt
import json
import math
import pathlib
from zoneinfo import ZoneInfo
import numpy as np

OV = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(__file__).resolve().parents[4]
HIST = ROOT / ".qfos_v031_cache" / "historical"
CACHE_DAILY = ROOT / ".qfos_v031_cache" / "daily_sleeves_novel.json"
YIELD_DIR = ROOT / "overlays" / "v0.25" / "internal" / "public"

NY_TZ = ZoneInfo("America/New_York")
H_MS = 3_600_000
D_MS = 86_400_000
COST_GRID_BP = [0, 2, 5, 10, 20]


def align_asset(sym, cur):
    perp = json.loads((HIST / f"{sym}_perp_1h.json").read_bytes())
    spot_raw = json.loads((HIST / f"{sym}_spot_1h.json").read_bytes())
    mark_raw = json.loads((HIST / f"{sym}_mark_1h.json").read_bytes())
    prem_raw = json.loads((HIST / f"{sym}_prem_1h.json").read_bytes())
    fund_raw = json.loads((HIST / f"{sym}_funding.json").read_bytes())
    dvol_raw = json.loads((HIST / f"{cur}_deribit_dvol_1h.json").read_bytes())

    ts = np.array([int(r[0]) for r in perp], dtype=np.int64)
    n = len(ts)
    ts_idx = {int(t): i for i, t in enumerate(ts)}

    po = np.array([float(r[1]) for r in perp], dtype=np.float64)
    ph = np.array([float(r[2]) for r in perp], dtype=np.float64)
    pl = np.array([float(r[3]) for r in perp], dtype=np.float64)
    pc = np.array([float(r[4]) for r in perp], dtype=np.float64)
    pqv = np.array([float(r[7]) for r in perp], dtype=np.float64)

    # Align Spot with explicit missing-bar flag (Binance Spot 1h had 1 maintenance bar in 2023)
    so = np.full(n, np.nan)
    sc = np.full(n, np.nan)
    spot_ok = np.zeros(n, dtype=bool)
    for r in spot_raw:
        t = int(r[0])
        if t in ts_idx:
            i = ts_idx[t]
            so[i] = float(r[1])
            sc[i] = float(r[4])
            spot_ok[i] = True
    # Forward-fill single halted Spot bar cleanly
    for i in range(1, n):
        if not spot_ok[i]:
            so[i] = sc[i - 1] if not math.isnan(sc[i - 1]) else po[i]
            sc[i] = so[i]

    mh = np.full(n, np.nan)
    mc = np.full(n, np.nan)
    for r in mark_raw:
        t = int(r[0])
        if t in ts_idx:
            i = ts_idx[t]
            mh[i] = float(r[2])
            mc[i] = float(r[4])

    prem_c = np.zeros(n, dtype=np.float64)
    for r in prem_raw:
        t = int(r[0])
        if t in ts_idx:
            prem_c[ts_idx[t]] = float(r[4])

    # Funding settled at end of bar k (i.e. t_end = ts[k] + H_MS)
    f_map = {round(int(r["fundingTime"]) / H_MS) * H_MS: float(r["fundingRate"]) for r in fund_raw}
    f_bar = np.zeros(n, dtype=np.float64)
    for k in range(n):
        t_end = int(ts[k]) + H_MS
        if t_end in f_map:
            f_bar[k] = f_map[t_end]

    dvol = np.full(n, np.nan)
    for r in dvol_raw:
        t = int(r[0])
        if t in ts_idx:
            dvol[ts_idx[t]] = float(r[4])
    for i in range(1, n):
        if math.isnan(dvol[i]):
            dvol[i] = dvol[i - 1]
    if math.isnan(dvol[0]):
        dvol[0] = dvol[1]

    return {
        "ts": ts,
        "ts_idx": ts_idx,
        "po": po,
        "ph": ph,
        "pl": pl,
        "pc": pc,
        "pqv": pqv,
        "so": so,
        "sc": sc,
        "spot_ok": spot_ok,
        "mh": mh,
        "mc": mc,
        "prem_c": prem_c,
        "f_bar": f_bar,
        "f_map": f_map,
        "dvol": dvol,
    }


def load_tbill_3m_daily():
    # Load yield2024, yield2025, yield2026 from overlays/v0.25/internal/public
    raw = {}
    for yr in (2024, 2025, 2026):
        p = YIELD_DIR / f"yield{yr}.csv"
        with p.open("r", encoding="utf-8") as fp:
            rdr = csv.DictReader(fp)
            for row in rdr:
                d_str = dt.datetime.strptime(row["Date"].strip(), "%m/%d/%Y").strftime("%Y-%m-%d")
                val = row.get("3 Mo", "").strip()
                if val:
                    raw[d_str] = float(val) / 100.0
    # Forward-fill across all calendar days 2023-01-01..2026-12-18 (2023 uses 2024-01-02 backfilled ONLY as reference; comparisons start 2024)
    first_val = raw[min(raw.keys())]
    out_daily = {}
    last = first_val
    cur = dt.date(2023, 1, 1)
    end = dt.date(2026, 12, 18)
    while cur <= end:
        ds = cur.isoformat()
        if ds in raw:
            last = raw[ds]
        out_daily[ds] = last / 365.0
        cur += dt.timedelta(days=1)
    return out_daily


def block_boot_ci(diff, block=7, B=2000, seed=45064):
    n = len(diff)
    if n == 0:
        return [0.0, 0.0]
    rng = np.random.default_rng(seed)
    n_blocks = math.ceil(n / block)
    means = np.empty(B, dtype=np.float64)
    idx_base = np.arange(block)
    for b in range(B):
        starts = rng.integers(0, n, size=n_blocks)
        pick = (starts[:, None] + idx_base[None, :]).ravel()[:n] % n
        means[b] = float(np.sum(diff[pick]) * 100.0)
    return [float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))]


def metrics_from_daily(dates, ret_arr):
    if len(ret_arr) == 0:
        return {"n_days": 0}
    eq = np.cumsum(ret_arr)
    peak = np.maximum.accumulate(np.r_[0.0, eq])
    mdd = float(np.max(peak - np.r_[0.0, eq]) * 100.0)
    sd = float(np.std(ret_arr))
    sr = float(np.mean(ret_arr) / sd * math.sqrt(365.0)) if sd > 1e-12 else 0.0
    comp = float((np.prod(1.0 + ret_arr) - 1.0) * 100.0)
    return {
        "n_days": len(ret_arr),
        "fixed_pct": float(np.sum(ret_arr) * 100.0),
        "comp_pct": comp,
        "ann_vol_pct": float(sd * math.sqrt(365.0) * 100.0),
        "sharpe": sr,
        "mdd_pct": mdd,
    }


# --- N1: Funding-Relative & Idiosyncratic Volume NY Session ---
def run_n1(btc, eth):
    ts = btc["ts"]
    ts_idx = btc["ts_idx"]
    n = len(ts)
    all_dates = sorted({dt.datetime.fromtimestamp(int(t) / 1000, dt.timezone.utc).strftime("%Y-%m-%d") for t in ts})
    date_i = {d: i for i, d in enumerate(all_dates)}
    nd = len(all_dates)

    # Track N1a: NY 10:00 & 11:00 weekdays 2023-2026
    # Map NY date & local hour -> ts_open_ms
    ny_bars = {}
    for i, t in enumerate(ts):
        d_ny = dt.datetime.fromtimestamp(int(t) / 1000, dt.timezone.utc).astimezone(NY_TZ)
        if d_ny.weekday() < 5 and d_ny.hour in (9, 10, 11):
            ny_bars[(d_ny.date().isoformat(), d_ny.hour)] = i

    ny_dates = sorted({d for (d, h) in ny_bars if (d, 9) in ny_bars and (d, 10) in ny_bars and (d, 11) in ny_bars})
    variants_n1a = [
        "NY10_UNGATED_MOM",
        "NY10_COMMON_VOL_1_0",
        "NY10_DUAL_SURGE_1_0",
        "NY10_IDIO_SINGLE_1_0",
        "NY10_DUAL_SURGE_1_25",
        "NY10_IDIO_SINGLE_1_25",
        "NY11_UNGATED_MOM",
        "NY11_COMMON_VOL_1_0",
        "NY11_DUAL_SURGE_1_0",
        "NY11_IDIO_SINGLE_1_0",
    ]
    n1a_daily = {v: {str(fee): np.zeros(nd) for fee in COST_GRID_BP} for v in variants_n1a}
    n1a_trades = {v: [] for v in variants_n1a}  # (year, btc_turn, eth_turn, ew_gross, active_legs)

    hist_vol_btc = {10: [], 11: []}
    hist_vol_eth = {10: [], 11: []}

    for d_str in ny_dates:
        yr = int(d_str[:4])
        di = date_i.get(d_str)
        if di is None:
            continue
        for clock in (10, 11):
            i_pre = ny_bars[(d_str, clock - 1)]
            i_ent = ny_bars[(d_str, clock)]
            if i_ent + 2 >= n:
                continue
            # Prior 20 same-clock weekday volume median (causal!)
            vb = float(btc["pqv"][i_pre])
            ve = float(eth["pqv"][i_pre])
            med_b = float(np.median(hist_vol_btc[clock][-20:])) if len(hist_vol_btc[clock]) >= 20 else None
            med_e = float(np.median(hist_vol_eth[clock][-20:])) if len(hist_vol_eth[clock]) >= 20 else None
            hist_vol_btc[clock].append(vb)
            hist_vol_eth[clock].append(ve)
            if med_b is None or med_e is None:
                continue

            rb_pre = float(btc["pc"][i_pre] / btc["po"][i_pre] - 1.0)
            re_pre = float(eth["pc"][i_pre] / eth["po"][i_pre] - 1.0)
            sb = 1.0 if rb_pre > 0 else (-1.0 if rb_pre < 0 else 0.0)
            se = 1.0 if re_pre > 0 else (-1.0 if re_pre < 0 else 0.0)

            # 2h hold [i_ent .. i_ent+2) including exact settled funding across [i_ent, i_ent+1]
            ret2_b = float(btc["po"][i_ent + 2] / btc["po"][i_ent] - 1.0)
            fun2_b = float(btc["f_bar"][i_ent] + btc["f_bar"][i_ent + 1])
            ret2_e = float(eth["po"][i_ent + 2] / eth["po"][i_ent] - 1.0)
            fun2_e = float(eth["f_bar"][i_ent] + eth["f_bar"][i_ent + 1])

            vr_b = vb / med_b
            vr_e = ve / med_e

            allocs = {}
            prefix = f"NY{clock}"
            allocs[f"{prefix}_UNGATED_MOM"] = (0.5 * sb, 0.5 * se)
            allocs[f"{prefix}_COMMON_VOL_1_0"] = (0.5 * sb if vr_b > 1.0 else 0.0, 0.5 * se if vr_e > 1.0 else 0.0)
            both_1 = (vr_b > 1.0) and (vr_e > 1.0)
            allocs[f"{prefix}_DUAL_SURGE_1_0"] = (0.5 * sb if both_1 else 0.0, 0.5 * se if both_1 else 0.0)
            # Idiosyncratic single-asset surge allocates 1.0 weight to the single surging asset (matched gross cap=1.0 when active)
            if (vr_b > 1.0) and (vr_e <= 1.0):
                allocs[f"{prefix}_IDIO_SINGLE_1_0"] = (sb, 0.0)
            elif (vr_e > 1.0) and (vr_b <= 1.0):
                allocs[f"{prefix}_IDIO_SINGLE_1_0"] = (0.0, se)
            else:
                allocs[f"{prefix}_IDIO_SINGLE_1_0"] = (0.0, 0.0)

            if clock == 10:
                both_125 = (vr_b > 1.25) and (vr_e > 1.25)
                allocs["NY10_DUAL_SURGE_1_25"] = (0.5 * sb if both_125 else 0.0, 0.5 * se if both_125 else 0.0)
                if (vr_b > 1.25) and (vr_e <= 1.25):
                    allocs["NY10_IDIO_SINGLE_1_25"] = (sb, 0.0)
                elif (vr_e > 1.25) and (vr_b <= 1.25):
                    allocs["NY10_IDIO_SINGLE_1_25"] = (0.0, se)
                else:
                    allocs["NY10_IDIO_SINGLE_1_25"] = (0.0, 0.0)

            for vname, (wb, we) in allocs.items():
                gross = wb * (ret2_b - fun2_b) + we * (ret2_e - fun2_e)
                turn = 2.0 * (abs(wb) + abs(we))  # entry + exit notional fraction
                n1a_trades[vname].append((yr, di, gross, turn, 1 if (abs(wb) + abs(we)) > 0 else 0))
                for fee in COST_GRID_BP:
                    n1a_daily[vname][str(fee)][di] += gross - (fee / 1e4) * turn

    # Aggregate N1a tables & decomposition
    periods = {
        "2023_2024_cal": lambda y: y in (2023, 2024),
        "2025": lambda y: y == 2025,
        "2026": lambda y: y == 2026,
        "2025_2026": lambda y: y in (2025, 2026),
    }
    n1a_summary = {}
    for vname in variants_n1a:
        n1a_summary[vname] = {}
        for pname, pfn in periods.items():
            sub = [x for x in n1a_trades[vname] if pfn(x[0])]
            act = [x for x in sub if x[4] == 1]
            gross_bp = 1e4 * sum(x[2] for x in sub) / max(len(act), 1)
            tot_turn = sum(x[3] for x in sub)
            d_mask = [i for i, d in enumerate(all_dates) if pfn(int(d[:4]))]
            row = {
                "ny_days": len(sub),
                "active_days": len(act),
                "avg_roundturn_notional": tot_turn / max(len(sub), 1),
                "gross_bp_per_active": gross_bp,
                "net_pct": {},
                "sharpe": {},
            }
            for fee in COST_GRID_BP:
                m = metrics_from_daily([all_dates[i] for i in d_mask], n1a_daily[vname][str(fee)][d_mask])
                row["net_pct"][str(fee)] = m["fixed_pct"]
                row["sharpe"][str(fee)] = m["sharpe"]
            n1a_summary[vname][pname] = row

    # Calibration freeze pick on 2023-2024 among Idio variants at 5bp/side
    idio_candidates = ["NY10_IDIO_SINGLE_1_0", "NY10_IDIO_SINGLE_1_25", "NY11_IDIO_SINGLE_1_0"]
    frozen_idio_pick = max(idio_candidates, key=lambda v: n1a_summary[v]["2023_2024_cal"]["sharpe"]["5"])

    # Paired bootstrap & fee-savings vs directional decomposition for frozen_idio_pick vs controls
    n1a_decomp = {}
    idx_2526 = [i for i, d in enumerate(all_dates) if d[:4] in ("2025", "2026")]
    clock_prefix = frozen_idio_pick[:4]  # NY10 or NY11
    for ctrl in (f"{clock_prefix}_UNGATED_MOM", f"{clock_prefix}_DUAL_SURGE_1_0"):
        diff0 = n1a_daily[frozen_idio_pick]["0"][idx_2526] - n1a_daily[ctrl]["0"][idx_2526]
        diff5 = n1a_daily[frozen_idio_pick]["5"][idx_2526] - n1a_daily[ctrl]["5"][idx_2526]
        gross_edge_diff_pct = float(np.sum(diff0) * 100.0)
        net5_diff_pct = float(np.sum(diff5) * 100.0)
        fee_savings_pct = net5_diff_pct - gross_edge_diff_pct
        n1a_decomp[f"{frozen_idio_pick}_minus_{ctrl}_2025_2026"] = {
            "gross_directional_diff_pct": gross_edge_diff_pct,
            "fee_turnover_savings_5bp_pct": fee_savings_pct,
            "total_net5bp_diff_pct": net5_diff_pct,
            "ci95_7d_net5bp_pct": block_boot_ci(diff5, block=7, B=2000),
            "ci95_14d_net5bp_pct": block_boot_ci(diff5, block=14, B=2000),
        }

    # Track N1b: 8h Funding-Relative Session around 00:00, 08:00, 16:00 UTC
    # Freeze 2023-2024 p90(|prem_c|) strictly
    cal_end = 17544
    p90_prem_b = float(np.quantile(np.abs(btc["prem_c"][:cal_end]), 0.90))
    p90_prem_e = float(np.quantile(np.abs(eth["prem_c"][:cal_end]), 0.90))

    n1b_names = ["FUND_REL_POST_UNWIND_2H", "FUND_REL_RECEIVER_2H"]
    n1b_daily = {v: {str(fee): np.zeros(nd) for fee in COST_GRID_BP} for v in n1b_names}
    n1b_counts = {v: {"2023_2024_cal": 0, "2025": 0, "2026": 0, "2025_2026": 0} for v in n1b_names}

    for k in range(2, n - 2):
        t_open = int(ts[k])
        # Is t_open an 8h funding settlement timestamp (00:00, 08:00, 16:00 UTC)?
        if (t_open % 28_800_000) != 0:
            continue
        yr = dt.datetime.fromtimestamp(t_open / 1000, dt.timezone.utc).year
        d_str = dt.datetime.fromtimestamp(t_open / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
        di = date_i[d_str]

        # 1) POST_UNWIND_2H: signal from bar k-1 ([T_f-1h, T_f)), enter at k ([T_f, T_f+2h))
        # (Note: NO funding settled at T_f applies since entered after T_f!)
        for asset, p90, scale in ((btc, p90_prem_b, 0.5), (eth, p90_prem_e, 0.5)):
            prem_prev = float(asset["prem_c"][k - 1])
            r_pre = float(asset["pc"][k - 1] / asset["po"][k - 1] - 1.0)
            if abs(prem_prev) > p90 and prem_prev * r_pre > 0:
                w = -scale * (1.0 if prem_prev > 0 else -1.0)
                ret2 = float(asset["po"][k + 2] / asset["po"][k] - 1.0)
                fun2 = float(asset["f_bar"][k] + asset["f_bar"][k + 1])  # 0 unless 8h crosses (2h < 8h so 0)
                gross = w * (ret2 - fun2)
                turn = 2.0 * abs(w)
                if yr in (2023, 2024):
                    n1b_counts["FUND_REL_POST_UNWIND_2H"]["2023_2024_cal"] += 1
                elif yr == 2025:
                    n1b_counts["FUND_REL_POST_UNWIND_2H"]["2025"] += 1
                    n1b_counts["FUND_REL_POST_UNWIND_2H"]["2025_2026"] += 1
                elif yr == 2026:
                    n1b_counts["FUND_REL_POST_UNWIND_2H"]["2026"] += 1
                    n1b_counts["FUND_REL_POST_UNWIND_2H"]["2025_2026"] += 1
                for fee in COST_GRID_BP:
                    n1b_daily["FUND_REL_POST_UNWIND_2H"][str(fee)][di] += gross - (fee / 1e4) * turn

        # 2) RECEIVER_2H: signal from bar k-2 ([T_f-2h, T_f-1h)), enter at k-1 ([T_f-1h, T_f+1h)) collecting T_f funding!
        for asset, p90, scale in ((btc, p90_prem_b, 0.5), (eth, p90_prem_e, 0.5)):
            prem_prev2 = float(asset["prem_c"][k - 2])
            if abs(prem_prev2) > p90:
                w = -scale * (1.0 if prem_prev2 > 0 else -1.0)
                ret2 = float(asset["po"][k + 1] / asset["po"][k - 1] - 1.0)
                # T_f settles at end of bar k-1 -> f_bar[k-1]
                fun2 = float(asset["f_bar"][k - 1] + asset["f_bar"][k])
                gross = w * (ret2 - fun2)
                turn = 2.0 * abs(w)
                if yr in (2023, 2024):
                    n1b_counts["FUND_REL_RECEIVER_2H"]["2023_2024_cal"] += 1
                elif yr == 2025:
                    n1b_counts["FUND_REL_RECEIVER_2H"]["2025"] += 1
                    n1b_counts["FUND_REL_RECEIVER_2H"]["2025_2026"] += 1
                elif yr == 2026:
                    n1b_counts["FUND_REL_RECEIVER_2H"]["2026"] += 1
                    n1b_counts["FUND_REL_RECEIVER_2H"]["2025_2026"] += 1
                for fee in COST_GRID_BP:
                    n1b_daily["FUND_REL_RECEIVER_2H"][str(fee)][di] += gross - (fee / 1e4) * turn

    n1b_summary = {}
    for vname in n1b_names:
        n1b_summary[vname] = {"asset_leg_events": n1b_counts[vname]}
        for pname, pfn in periods.items():
            d_mask = [i for i, d in enumerate(all_dates) if pfn(int(d[:4]))]
            row = {"net_pct": {}, "sharpe": {}}
            for fee in COST_GRID_BP:
                m = metrics_from_daily([all_dates[i] for i in d_mask], n1b_daily[vname][str(fee)][d_mask])
                row["net_pct"][str(fee)] = m["fixed_pct"]
                row["sharpe"][str(fee)] = m["sharpe"]
            n1b_summary[vname][pname] = row

    daily_out = {
        "N1_IDIO_NY_FROZEN_5BP": {d: float(n1a_daily[frozen_idio_pick]["5"][i]) for i, d in enumerate(all_dates)},
        "N1_IDIO_NY10_1_0_5BP": {d: float(n1a_daily["NY10_IDIO_SINGLE_1_0"]["5"][i]) for i, d in enumerate(all_dates)},
        "N1_DUAL_NY10_1_0_5BP": {d: float(n1a_daily["NY10_DUAL_SURGE_1_0"]["5"][i]) for i, d in enumerate(all_dates)},
        "N1_UNGATED_NY10_5BP": {d: float(n1a_daily["NY10_UNGATED_MOM"]["5"][i]) for i, d in enumerate(all_dates)},
        "N1_FUND_REL_POST_UNWIND_5BP": {d: float(n1b_daily["FUND_REL_POST_UNWIND_2H"]["5"][i]) for i, d in enumerate(all_dates)},
        "N1_FUND_REL_RECEIVER_5BP": {d: float(n1b_daily["FUND_REL_RECEIVER_2H"]["5"][i]) for i, d in enumerate(all_dates)},
    }
    return {
        "uid": "Q40-FUNDING-RELATIVE-AND-IDIO-SESSION-P1",
        "frozen_cal_2023_2024_pick": frozen_idio_pick,
        "calibration_thresholds": {"prem_p90_btc": p90_prem_b, "prem_p90_eth": p90_prem_e},
        "n1a_ny_session": n1a_summary,
        "n1a_idio_decomposition_2025_2026": n1a_decomp,
        "n1b_funding_relative": n1b_summary,
    }, daily_out, all_dates


# --- N2: Constrained Spot+Perp Cash-and-Carry (BIS WP 1087) ---
def simulate_carry_asset(d_arr, tbill_daily, fee_spot_bp, fee_perp_bp, spread_bp, hurdle_mode="HURDLE_10PCT", idle_tbill=False):
    """Exact $10,000 split-collateral two-leg carry simulation (Spot +2/3 equity, Perp 2x short -Q)."""
    ts = d_arr["ts"]
    so, sc, spot_ok = d_arr["so"], d_arr["sc"], d_arr["spot_ok"]
    po, pc, mh, mc, prem_c, f_bar = d_arr["po"], d_arr["pc"], d_arr["mh"], d_arr["mc"], d_arr["prem_c"], d_arr["f_bar"]
    n = len(ts)

    c_s = (fee_spot_bp + 0.5 * spread_bp) / 1e4
    c_p = (fee_perp_bp + 0.5 * spread_bp) / 1e4

    # Track 8h trailing settlements strictly up to closed bar t
    hist_f = []
    # State variables
    active = False
    cash_idle = 10000.0
    q = 0.0
    perp_cash = 0.0  # collateral + settled funding - realized pnl
    perp_entry = 0.0

    # Diagnostics
    min_margin_ratio = 99.0
    liquidations = 0
    rebalances = 0
    entries = 0
    exits = 0
    total_fund_usd = 0.0
    total_fee_usd = 0.0
    max_basis_bp = 0.0
    max_acct_err = 0.0

    hourly_eq = np.zeros(n, dtype=np.float64)
    hourly_active = np.zeros(n, dtype=np.int32)
    need_rebalance = False

    # Precompute 24h UTC close index -> date
    for k in range(n):
        t_ms = int(ts[k])
        d_str = dt.datetime.fromtimestamp(t_ms / 1000, dt.timezone.utc).strftime("%Y-%m-%d")

        # Determine target state using info available strictly BEFORE bar k open (closed bar k-1)
        if k < 200:
            target_active = False
        elif hurdle_mode == "ALWAYS":
            target_active = True
        else:
            ann_7d = (sum(hist_f[-21:]) / 21.0) * 1095.0 if len(hist_f) >= 21 else 0.0
            p_prev = float(prem_c[k - 1])
            if not active:
                target_active = (ann_7d > 0.10) and (p_prev >= -0.0005)
            else:
                target_active = ann_7d >= 0.0

        # Execute transitions / safety rebalances at bar k open (if spot trading isn't halted)
        ps_k = float(so[k])
        pp_k = float(po[k])
        if spot_ok[k]:
            if (not active) and target_active:
                # Enter: allocate E -> +Q Spot + 0.5*Q*pp_k Perp margin
                denom = ps_k * (1.0 + c_s) + pp_k * (0.5 + c_p)
                q = cash_idle / denom
                fee_now = q * (ps_k * c_s + pp_k * c_p)
                total_fee_usd += fee_now
                perp_cash = 0.5 * q * pp_k
                perp_entry = pp_k
                cash_idle = 0.0
                active = True
                entries += 1
                need_rebalance = False
            elif active and (not target_active):
                # Exit at open
                spot_proceeds = q * ps_k * (1.0 - c_s)
                perp_pnl = -q * (pp_k - perp_entry)
                perp_fee = q * pp_k * c_p
                fee_now = q * ps_k * c_s + perp_fee
                total_fee_usd += fee_now
                cash_idle = spot_proceeds + perp_cash + perp_pnl - perp_fee
                q = 0.0
                perp_cash = 0.0
                perp_entry = 0.0
                active = False
                exits += 1
                need_rebalance = False
            elif active and need_rebalance:
                # Safety margin rebalance to restore 2:1 collateral ratio
                # Mark equity at open prices (approx, realized through delta Q fees)
                eq_open = q * ps_k + perp_cash - q * (pp_k - perp_entry)
                # Solve for q_new keeping equity balance after incremental two-leg fees on |q_new - q|
                q_new = q
                for _ in range(10):
                    fee_est = abs(q_new - q) * (ps_k * c_s + pp_k * c_p)
                    q_new = max((eq_open - fee_est) / (ps_k + 0.5 * pp_k), 0.0)
                dq = abs(q_new - q)
                fee_now = dq * (ps_k * c_s + pp_k * c_p)
                total_fee_usd += fee_now
                # Reset perp entry to current perp_open and realize perp PnL
                perp_cash = 0.5 * q_new * pp_k
                perp_entry = pp_k
                q = q_new
                rebalances += 1
                need_rebalance = False

        # During bar k: check intrabar worst mark-price margin ratio AND apply settled funding at end of bar k
        if active:
            hourly_active[k] = 1
            mh_k = float(mh[k])
            if q * mh_k > 0:
                mr_worst = (perp_cash - q * (mh_k - perp_entry)) / (q * mh_k)
                if mr_worst < min_margin_ratio:
                    min_margin_ratio = mr_worst
                if mr_worst < 0.05:
                    liquidations += 1
                elif mr_worst < 0.20:
                    need_rebalance = True

            # Settle funding at end of bar k (held across settlement)
            fund_cash = q * float(f_bar[k]) * float(mc[k])  # short perp receives +f_bar when f_bar > 0!
            # Exact contract funding formula uses markPrice at settlement or perp close (use mc[k])
            perp_cash += fund_cash
            total_fund_usd += fund_cash

            eq_end = q * float(sc[k]) + perp_cash - q * (float(pc[k]) - perp_entry)
            basis_bp = abs(float(pc[k]) / float(sc[k]) - 1.0) * 1e4
            if basis_bp > max_basis_bp:
                max_basis_bp = basis_bp
            # Check conservation of equity identity vs next open if no tx
            if perp_cash - q * (float(pc[k]) - perp_entry) < 0.30 * (q * float(pc[k])):
                need_rebalance = True
            hourly_eq[k] = eq_end
        else:
            if idle_tbill:
                cash_idle *= (1.0 + tbill_daily.get(d_str, 0.0) / 24.0)
            hourly_eq[k] = cash_idle

        # Append closed bar k funding if non-zero (strictly 8h schedule)
        if ((int(ts[k]) + H_MS) % 28_800_000) == 0:
            hist_f.append(float(f_bar[k]))

    # Extract daily UTC returns (end of 23:00 UTC bar -> next day's 23:00 UTC bar)
    daily_eq = {}
    for k in range(n):
        if ((int(ts[k]) + H_MS) % D_MS) == 0:
            d_str = dt.datetime.fromtimestamp(int(ts[k]) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
            daily_eq[d_str] = float(hourly_eq[k])

    dates_sorted = sorted(daily_eq.keys())
    daily_ret = {}
    prev_e = 10000.0
    for d in dates_sorted:
        e = daily_eq[d]
        daily_ret[d] = (e / prev_e - 1.0) if prev_e > 0 else 0.0
        prev_e = e

    return {
        "final_equity_usd": float(hourly_eq[-1]),
        "total_funding_usd": float(total_fund_usd),
        "total_fee_usd": float(total_fee_usd),
        "entries": entries,
        "exits": exits,
        "rebalances": rebalances,
        "liquidations": liquidations,
        "min_hourly_margin_ratio": float(min_margin_ratio),
        "max_basis_spread_bp": float(max_basis_bp),
        "active_hours_pct": float(np.mean(hourly_active) * 100.0),
        "daily_ret": daily_ret,
    }


def run_n2(btc, eth, tbill_daily, all_dates):
    # Realistic default: BTC half-spread ~0.01bp, ETH ~0.035bp, Spot 10bp, Perp 5bp
    configs = [
        ("N2_HURDLE_REALISTIC_10_5_CASH", "HURDLE_10PCT", False, 10.0, 5.0),
        ("N2_HURDLE_REALISTIC_10_5_TBILL", "HURDLE_10PCT", True, 10.0, 5.0),
        ("N2_HURDLE_MAKER_2_2_CASH", "HURDLE_10PCT", False, 2.0, 2.0),
        ("N2_HURDLE_ZERO_0_0_CASH", "HURDLE_10PCT", False, 0.0, 0.0),
        ("N2_HURDLE_STRESS_20_10_CASH", "HURDLE_10PCT", False, 20.0, 10.0),
        ("N2_STATIC_ALWAYS_10_5", "ALWAYS", False, 10.0, 5.0),
    ]
    res = {}
    daily_out = {}
    periods = {
        "2023": lambda d: d[:4] == "2023",
        "2024": lambda d: d[:4] == "2024",
        "2025": lambda d: d[:4] == "2025",
        "2026": lambda d: d[:4] == "2026",
        "2025_2026": lambda d: d[:4] in ("2025", "2026"),
    }

    # Precompute Treasury 3M daily returns on all_dates
    tbill_arr = np.array([tbill_daily[d] for d in all_dates], dtype=np.float64)
    tbill_summary = {p: metrics_from_daily([d for d in all_dates if fn(d)], np.array([tbill_daily[d] for d in all_dates if fn(d)])) for p, fn in periods.items()}
    daily_out["US_TREASURY_3M"] = {d: float(tbill_daily[d]) for d in all_dates}

    for cname, mode, idle_tb, fs, fp in configs:
        rb = simulate_carry_asset(btc, tbill_daily, fs, fp, 0.02, mode, idle_tb)
        re = simulate_carry_asset(eth, tbill_daily, fs, fp, 0.07, mode, idle_tb)
        ew_daily = {d: 0.5 * (rb["daily_ret"][d] + re["daily_ret"][d]) for d in all_dates}
        daily_out[cname] = ew_daily
        res[cname] = {
            "btc_account": {k: v for k, v in rb.items() if k != "daily_ret"},
            "eth_account": {k: v for k, v in re.items() if k != "daily_ret"},
            "ew_50_50_periods": {p: metrics_from_daily([d for d in all_dates if fn(d)], np.array([ew_daily[d] for d in all_dates if fn(d)])) for p, fn in periods.items()},
        }
        # Also excess Sharpe over US T-Bill in 2024, 2025, 2026
        for p in ("2024", "2025", "2026", "2025_2026"):
            mask = [d for d in all_dates if periods[p](d)]
            ex = np.array([ew_daily[d] - tbill_daily[d] for d in mask])
            sd = float(np.std(ex))
            res[cname]["ew_50_50_periods"][p]["excess_sharpe_vs_tbill"] = float(np.mean(ex) / sd * math.sqrt(365.0)) if sd > 1e-12 else 0.0

    return {
        "uid": "Q40-SPOT-PERP-CONSTRAINED-CARRY-P1",
        "treasury_3m_benchmark": tbill_summary,
        "configs": res,
    }, daily_out


# --- N3: DVOL + RV Tail-Cost Regime Gate ---
def fit_ridge_logistic(X, y, l2=10.0, steps=40):
    n, p = X.shape
    Xb = np.column_stack([np.ones(n), X])
    w = np.zeros(p + 1, dtype=np.float64)
    pen = np.eye(p + 1) * l2
    pen[0, 0] = 0.0
    for _ in range(steps):
        z = np.clip(Xb @ w, -20.0, 20.0)
        pr = 1.0 / (1.0 + np.exp(-z))
        g = Xb.T @ (pr - y) + pen @ w
        H = (Xb.T * (pr * (1.0 - pr))) @ Xb + pen + 1e-8 * np.eye(p + 1)
        step = np.linalg.solve(H, g)
        w -= step
        if float(np.max(np.abs(step))) < 1e-8:
            break
    return w


def run_n3(btc, all_dates, daily_idio):
    ts = btc["ts"]
    po, ph, pl, pc, f_bar, dvol = btc["po"], btc["ph"], btc["pl"], btc["pc"], btc["f_bar"], btc["dvol"]
    n = len(ts)
    # Build daily features strictly at 00:00 UTC (using data ending at 23:00 UTC prior day = k-1)
    idx_00 = [k for k in range(n) if (int(ts[k]) % D_MS) == 0 and k >= 168 and k + 24 <= n]
    feats = []
    dates_n3 = []
    targets_chop = []
    r1h = np.r_[0.0, pc[1:] / pc[:-1] - 1.0]

    for k in idx_00:
        d_str = dt.datetime.fromtimestamp(int(ts[k]) / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
        # Strictly causal features up to bar k-1
        dvol_now = float(dvol[k - 1])
        dvol_chg = float(dvol[k - 1] - dvol[k - 25])
        rv_24h = float(np.std(r1h[k - 24 : k]) * math.sqrt(8760.0) * 100.0)
        rv_7d = float(np.std(r1h[k - 168 : k]) * math.sqrt(8760.0) * 100.0)
        dvol_minus_rv = dvol_now - rv_7d
        rv_ratio = rv_24h / max(rv_7d, 1e-3)
        abs_fund_24h = float(np.sum(np.abs(f_bar[k - 24 : k])) * 1e4)
        feats.append([dvol_now, dvol_chg, dvol_minus_rv, rv_ratio, abs_fund_24h])
        dates_n3.append(d_str)

        # Next 24h choppiness / whipsaw ratio over [k .. k+24)
        rng24 = float(np.max(ph[k : k + 24]) - np.min(pl[k : k + 24])) / float(po[k])
        absret24 = abs(float(pc[k + 23] / po[k] - 1.0))
        targets_chop.append(rng24 / (absret24 + 0.005))

    X = np.array(feats, dtype=np.float64)
    chop = np.array(targets_chop, dtype=np.float64)
    cal_mask = np.array([d[:4] in ("2023", "2024") for d in dates_n3])
    eval25_mask = np.array([d[:4] == "2025" for d in dates_n3])
    eval26_mask = np.array([d[:4] == "2026" for d in dates_n3])
    eval2526_mask = np.array([d[:4] in ("2025", "2026") for d in dates_n3])

    chop_p75 = float(np.quantile(chop[cal_mask], 0.75))
    y_cal = (chop[cal_mask] >= chop_p75).astype(np.float64)
    mu = np.mean(X[cal_mask], axis=0)
    sd = np.maximum(np.std(X[cal_mask], axis=0), 1e-9)
    Xs = (X - mu) / sd
    w = fit_ridge_logistic(Xs[cal_mask], y_cal, l2=10.0)
    logits = np.column_stack([np.ones(len(X)), Xs]) @ w
    probs = 1.0 / (1.0 + np.exp(-np.clip(logits, -20.0, 20.0)))

    prob_p75 = float(np.quantile(probs[cal_mask], 0.75))
    dvol_p75 = float(np.quantile(X[cal_mask, 0], 0.75))
    # rv_24h is recovered as X[:, 3] * (X[:, 0] - X[:, 2])
    rv24_vec = X[:, 3] * np.maximum(X[:, 0] - X[:, 2], 1e-3)
    rv24_p75 = float(np.quantile(rv24_vec[cal_mask], 0.75))

    gate_ml = (probs <= prob_p75).astype(np.float64)
    gate_dvol = (X[:, 0] <= dvol_p75).astype(np.float64)
    gate_rv24 = (rv24_vec <= rv24_p75).astype(np.float64)

    # Apply gates to frozen Idiosyncratic NY Session daily return (aligned by date)
    base_ret = np.array([daily_idio.get(d, 0.0) for d in dates_n3], dtype=np.float64)
    policies = {
        "UNGATED": np.ones(len(dates_n3)),
        "SIMPLE_DVOL_P75_GATE": gate_dvol,
        "SIMPLE_RV24_P75_GATE": gate_rv24,
        "ML_DVOL_RV_LOGIT_P75_GATE": gate_ml,
    }

    eval_out = {}
    for pname, g in policies.items():
        r_g = base_ret * g
        eval_out[pname] = {}
        for sname, msk in (("2023_2024_cal", cal_mask), ("2025", eval25_mask), ("2026", eval26_mask), ("2025_2026", eval2526_mask)):
            sub = r_g[msk]
            z = sorted(sub)
            k_es = max(1, math.ceil(len(z) * 0.05))
            met = metrics_from_daily([dates_n3[i] for i in range(len(dates_n3)) if msk[i]], sub)
            met["es05_pct"] = float(-np.mean(z[:k_es]) * 100.0) if z else 0.0
            met["active_frac"] = float(np.mean(g[msk])) if len(sub) else 0.0
            eval_out[pname][sname] = met

    ml_sr_2526 = eval_out["ML_DVOL_RV_LOGIT_P75_GATE"]["2025_2026"]["sharpe"]
    rv_sr_2526 = eval_out["SIMPLE_RV24_P75_GATE"]["2025_2026"]["sharpe"]
    ug_sr_2526 = eval_out["UNGATED"]["2025_2026"]["sharpe"]
    ml_adds_value = (ml_sr_2526 > max(rv_sr_2526, ug_sr_2526))

    daily_out = {
        "N3_GATE_ML_BINARY": {d: float(gate_ml[i]) for i, d in enumerate(dates_n3)},
        "N3_GATE_DVOL_BINARY": {d: float(gate_dvol[i]) for i, d in enumerate(dates_n3)},
        "N3_GATE_RV24_BINARY": {d: float(gate_rv24[i]) for i, d in enumerate(dates_n3)},
        "N1_IDIO_X_DVOL_GATE_5BP": {d: float(base_ret[i] * gate_dvol[i]) for i, d in enumerate(dates_n3)},
        "N1_IDIO_X_ML_GATE_5BP": {d: float(base_ret[i] * gate_ml[i]) for i, d in enumerate(dates_n3)},
    }
    return {
        "uid": "Q40-DVOL-COST-REGIME-GATE-P1",
        "fit_window": "2023-2024",
        "features": ["DVOL", "dDVOL_24h", "DVOL_minus_RV7d", "RV24h_over_RV7d", "abs_fund_24h_bp"],
        "logit_weights_std": [float(x) for x in w],
        "thresholds_2023_2024": {"chop_p75": chop_p75, "ml_prob_p75": prob_p75, "dvol_p75": dvol_p75, "rv24_p75": rv24_p75},
        "gated_idio_session_eval": eval_out,
        "ml_beats_simple_baseline_2025_2026": bool(ml_adds_value),
    }, daily_out


def main():
    btc = align_asset("BTCUSDT", "BTC")
    eth = align_asset("ETHUSDT", "ETH")
    assert np.array_equal(btc["ts"], eth["ts"]), "Hourly timestamp mismatch"
    tbill_daily = load_tbill_3m_daily()

    n1_res, n1_daily, all_dates = run_n1(btc, eth)
    n2_res, n2_daily = run_n2(btc, eth, tbill_daily, all_dates)
    n3_res, n3_daily = run_n3(btc, all_dates, n1_daily["N1_IDIO_NY_FROZEN_5BP"])

    out = {
        "schema": "qfos-v031-novel-alpha-results/v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "N1_funding_and_idio_session": n1_res,
        "N2_constrained_spot_perp_carry": n2_res,
        "N3_dvol_tail_cost_regime_gate": n3_res,
    }
    (OV / "NOVEL_ALPHA_RESULTS.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    merged_daily = {}
    merged_daily.update(n1_daily)
    merged_daily.update(n2_daily)
    merged_daily.update(n3_daily)
    CACHE_DAILY.write_text(json.dumps(merged_daily, separators=(",", ":")), encoding="utf-8")

    print(json.dumps({
        "status": "OK",
        "n1_frozen_pick": n1_res["frozen_cal_2023_2024_pick"],
        "n1_idio_2526_5bp_pct": n1_res["n1a_ny_session"][n1_res["frozen_cal_2023_2024_pick"]]["2025_2026"]["net_pct"]["5"],
        "n1_ungated_2526_5bp_pct": n1_res["n1a_ny_session"]["NY10_UNGATED_MOM"]["2025_2026"]["net_pct"]["5"],
        "n2_hurdle_10_5_cash_2526_comp_pct": n2_res["configs"]["N2_HURDLE_REALISTIC_10_5_CASH"]["ew_50_50_periods"]["2025_2026"]["comp_pct"],
        "n2_hurdle_10_5_min_mr_btc": n2_res["configs"]["N2_HURDLE_REALISTIC_10_5_CASH"]["btc_account"]["min_hourly_margin_ratio"],
        "n2_hurdle_10_5_min_mr_eth": n2_res["configs"]["N2_HURDLE_REALISTIC_10_5_CASH"]["eth_account"]["min_hourly_margin_ratio"],
        "n2_static_10_5_2526_comp_pct": n2_res["configs"]["N2_STATIC_ALWAYS_10_5"]["ew_50_50_periods"]["2025_2026"]["comp_pct"],
        "n2_tbill_2526_comp_pct": n2_res["treasury_3m_benchmark"]["2025_2026"]["comp_pct"],
        "n3_ml_beats_simple": n3_res["ml_beats_simple_baseline_2025_2026"],
    }, indent=2))


if __name__ == "__main__":
    main()
