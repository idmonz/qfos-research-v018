#!/usr/bin/env python3
"""Step 5: 2025 & 2026 EQ1/EQ2 Common-Calendar Portfolio Integration,
Exact 00:00 UTC Contract-Level Netting, Free-Cash Overlay, Alpha Health, and Trial Ledger."""

import csv
import datetime as dt
import hashlib
import json
import math
import pathlib
import numpy as np

OV = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(__file__).resolve().parents[4]
WT = pathlib.Path(__file__).resolve().parents[2]
CACHE = ROOT / ".qfos_v031_cache"
HIST = CACHE / "historical"


def load_btc_daily_00utc():
    perp = json.loads((HIST / "BTCUSDT_perp_1h.json").read_bytes())
    by_day = {}
    for r in perp:
        t = int(r[0])
        if (t % 86_400_000) == 0:
            d = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
            by_day[d] = float(r[1])
    days = sorted(by_day.keys())
    ret = {}
    for i in range(len(days) - 1):
        ret[days[i]] = by_day[days[i + 1]] / by_day[days[i]] - 1.0
    return ret


def load_ew_btc_eth_00utc_with_funding():
    """Exact 00:00 UTC daily open-to-open return + settled 8h funding for 50/50 BTC+ETH long (+1.0)."""
    h_ms = 3_600_000
    d_ms = 86_400_000
    asset_daily = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        perp = json.loads((HIST / f"{sym}_perp_1h.json").read_bytes())
        fund = json.loads((HIST / f"{sym}_funding.json").read_bytes())
        f_map = {round(int(r["fundingTime"]) / h_ms) * h_ms: float(r["fundingRate"]) for r in fund}
        by_day_open = {}
        day_fund = {}
        for r in perp:
            t = int(r[0])
            t_end = t + h_ms
            if (t % d_ms) == 0:
                d = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
                by_day_open[d] = float(r[1])
            if t_end in f_map:
                # Funding settled at end of hour (e.g. 08:00, 16:00, next-day 00:00 UTC) belongs to holding day of bar `t`
                d_hold = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
                day_fund[d_hold] = day_fund.get(d_hold, 0.0) + f_map[t_end]
        days = sorted(by_day_open.keys())
        ret = {}
        for i in range(len(days) - 1):
            d = days[i]
            ret[d] = (by_day_open[days[i + 1]] / by_day_open[d] - 1.0) - day_fund.get(d, 0.0)
        asset_daily[sym] = ret
    common = sorted(set(asset_daily["BTCUSDT"].keys()) & set(asset_daily["ETHUSDT"].keys()))
    return {d: 0.5 * (asset_daily["BTCUSDT"][d] + asset_daily["ETHUSDT"][d]) for d in common}


def load_panel_a_stack():
    rows = {}
    for fn in ("STACK_RETURN_MATRIX_PART1.csv", "STACK_RETURN_MATRIX_PART2.csv"):
        with (WT / "overlays" / "v0.29-liquidity-intelligence" / fn).open("r", encoding="utf-8") as fp:
            for row in csv.DictReader(fp):
                d = row["date"].strip()
                if row["EQ1"].strip() and row["EQ2"].strip():
                    rows[d] = {
                        "EQ1": float(row["EQ1"]) / 1e4,
                        "EQ2": float(row["EQ2"]) / 1e4,
                    }
    return rows


def load_panel_b_npz():
    npz_path = ROOT / "overlays" / "v0.24" / "internal" / "portfolio.npz"
    sha = hashlib.sha256(npz_path.read_bytes()).hexdigest()
    assert sha == "98d3cf8fb0e776c75b378020095ded5020f72aade9b36d5a530efeb3f321de43", f"npz sha mismatch: {sha}"
    z = np.load(npz_path, allow_pickle=False)
    ts = z["ts"]
    dates = [dt.datetime.fromtimestamp(int(t) / 1000, dt.timezone.utc).strftime("%Y-%m-%d") for t in ts[:-1]]
    return {
        "sha256": sha,
        "dates": dates,
        "EQ1_ledger": z["EQ1_ledger"],
        "EQ2_ledger": z["EQ2_ledger"],
    }


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf(p):
    # Acklam / bisection on norm_cdf to 1e-12 precision (bounded, dependency-free)
    lo, hi = -10.0, 10.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if norm_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def deflated_sharpe(ret_arr, n_trials, sr_cross_sd_daily):
    n = len(ret_arr)
    if n < 5 or n_trials <= 1 or sr_cross_sd_daily <= 1e-12:
        return None
    mu = float(np.mean(ret_arr))
    sd = float(np.std(ret_arr))
    if sd <= 1e-12:
        return 0.0
    sr_d = mu / sd
    z = (ret_arr - mu) / sd
    skew = float(np.mean(z ** 3))
    kurt = float(np.mean(z ** 4))  # raw kurtosis
    gamma = 0.5772156649015329
    sr0 = sr_cross_sd_daily * ((1.0 - gamma) * norm_ppf(1.0 - 1.0 / n_trials) + gamma * norm_ppf(1.0 - 1.0 / (n_trials * math.e)))
    denom_sq = max(1.0 - skew * sr_d + ((kurt - 1.0) / 4.0) * (sr_d ** 2), 1e-9)
    z_stat = (sr_d - sr0) * math.sqrt(n - 1) / math.sqrt(denom_sq)
    return float(norm_cdf(z_stat))


def block_boot_ci(diff, block=7, B=2000, seed=45064):
    n = len(diff)
    if n == 0:
        return [0.0, 0.0]
    rng = np.random.default_rng(seed)
    n_blocks = math.ceil(n / block)
    idx_base = np.arange(block, dtype=np.int64)
    starts = rng.integers(0, n, size=(B, n_blocks))
    pick = (starts[:, :, None] + idx_base[None, None, :]).reshape(B, -1)[:, :n] % n
    vals = np.sum(diff[pick], axis=1) * 100.0
    return [float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))]


def compute_stats(r, tbill, btc_r, core_r, n_trials, sr_cross_sd_daily):
    n = len(r)
    if n == 0:
        return {"n_days": 0}
    fixed_pct = float(np.sum(r) * 100.0)
    comp_pct = float((np.prod(1.0 + r) - 1.0) * 100.0)
    cagr_pct = float(((np.prod(1.0 + r)) ** (365.0 / n) - 1.0) * 100.0)
    sd = float(np.std(r))
    ann_vol = sd * math.sqrt(365.0) * 100.0
    sr = float(np.mean(r) / sd * math.sqrt(365.0)) if sd > 1e-12 else 0.0

    ex = r - tbill
    sd_ex = float(np.std(ex))
    sr_ex = float(np.mean(ex) / sd_ex * math.sqrt(365.0)) if sd_ex > 1e-12 else 0.0

    down = r[r < 0.0]
    dd_dev = float(np.sqrt(np.mean(down ** 2))) if len(down) > 0 else 0.0
    sortino = float(np.mean(r) / dd_dev * math.sqrt(365.0)) if dd_dev > 1e-12 else 0.0

    eq = np.cumsum(r)
    peak = np.maximum.accumulate(np.r_[0.0, eq])
    mdd = float(np.max(peak - np.r_[0.0, eq]) * 100.0)

    k_es = max(1, math.ceil(n * 0.05))
    z_sorted = np.sort(r)
    es05 = float(-np.mean(z_sorted[:k_es]) * 100.0)

    btc_var = float(np.var(btc_r))
    btc_beta = float(np.cov(r, btc_r, bias=True)[0, 1] / btc_var) if btc_var > 1e-14 else 0.0
    corr_core = float(np.corrcoef(r, core_r)[0, 1]) if sd > 1e-12 and float(np.std(core_r)) > 1e-12 else 0.0

    return {
        "n_days": n,
        "fixed_pct": fixed_pct,
        "comp_pct": comp_pct,
        "cagr_pct": cagr_pct,
        "ann_vol_pct": ann_vol,
        "sharpe_0pct": sr,
        "sharpe_vs_tbill": sr_ex,
        "sortino": sortino,
        "mdd_pct": mdd,
        "es05_pct": es05,
        "es05_tail_k": k_es,
        "btc_beta": btc_beta,
        "corr_with_core": corr_core,
        "dsr": deflated_sharpe(r, n_trials, sr_cross_sd_daily),
    }


def evaluate_portfolio_block(dates, core_r, sleeves_dict, tbill_r, btc_r, core_name, panel_name, sub_windows, n_trials, sr_cross_sd, contract_net_savings=None, free_cash_frac=None):
    n = len(dates)
    out = {"core": core_name, "panel": panel_name, "sleeves": {}, "effective_breadth": {}}

    # Core-only baselines
    # 1) 100% Core, 2) 75% Core + 25% ZeroCash, 3) 75% Core + 25% T-Bill
    core100 = core_r
    base75_cash = 0.75 * core_r
    base75_tbill = 0.75 * core_r + 0.25 * tbill_r

    for sname, s_r in sleeves_dict.items():
        # Fixed 75/25 un-netted (plus netted if provided)
        mix75 = 0.75 * core_r + 0.25 * s_r
        max_acct_err = float(np.max(np.abs(mix75 - (base75_cash + 0.25 * s_r))))
        assert max_acct_err < 1e-12, f"Accounting residual {max_acct_err}"

        # Causal trailing-60d Vol-Matched Core scale_t = clip(std_60d(Mix)/std_60d(Core), 0, 2.0)
        vol_matched_core = np.zeros(n, dtype=np.float64)
        invvol_blend = np.zeros(n, dtype=np.float64)
        for i in range(n):
            if i < 60:
                vol_matched_core[i] = np.nan
                invvol_blend[i] = 0.75 * core_r[i] + 0.25 * s_r[i]
            else:
                sc = float(np.std(core_r[i - 60 : i]))
                sm = float(np.std(mix75[i - 60 : i]))
                ss = float(np.std(s_r[i - 60 : i]))
                scale = min(2.0, sm / sc) if sc > 1e-12 else 0.75
                vol_matched_core[i] = scale * core_r[i]
                # Shrunk inverse-vol blend (floored std to avoid infinite leverage on tiny carry vol)
                ic = 1.0 / max(sc, 0.0005)
                isv = 1.0 / max(ss, 0.0005)
                w_core = ic / (ic + isv)
                w_core = 0.5 * w_core + 0.5 * 0.75  # 50% shrinkage toward 75/25 prior
                invvol_blend[i] = w_core * core_r[i] + (1.0 - w_core) * s_r[i]

        net_sav = contract_net_savings.get(sname) if contract_net_savings else None
        mix75_netted = mix75 + net_sav if net_sav is not None else mix75

        s_res = {"max_accounting_error": max_acct_err, "windows": {}}
        for wname, idx in sub_windows.items():
            if len(idx) == 0:
                continue
            r_c100 = core100[idx]
            r_b75c = base75_cash[idx]
            r_b75t = base75_tbill[idx]
            r_m75 = mix75[idx]
            r_m75_net = mix75_netted[idx]
            r_slv = s_r[idx]
            r_tb = tbill_r[idx]
            r_btc = btc_r[idx]
            r_iv = invvol_blend[idx]

            # Tail co-drawdown: days when core is in worst 5% of this window
            k_w = max(1, math.ceil(len(idx) * 0.05))
            worst_idx = np.argsort(r_c100)[:k_w]
            tail_mean_sleeve = float(np.mean(r_slv[worst_idx]) * 100.0)
            tail_neg_prob = float(np.mean(r_slv[worst_idx] < 0.0))

            w_out = {
                "core_100": compute_stats(r_c100, r_tb, r_btc, r_c100, n_trials, sr_cross_sd),
                "base_75_zero_cash": compute_stats(r_b75c, r_tb, r_btc, r_c100, n_trials, sr_cross_sd),
                "base_75_tbill": compute_stats(r_b75t, r_tb, r_btc, r_c100, n_trials, sr_cross_sd),
                "sleeve_100": compute_stats(r_slv, r_tb, r_btc, r_c100, n_trials, sr_cross_sd),
                "mix_75_25_unnetted": compute_stats(r_m75, r_tb, r_btc, r_c100, n_trials, sr_cross_sd),
                "causal_invvol_shrink": compute_stats(r_iv, r_tb, r_btc, r_c100, n_trials, sr_cross_sd),
                "tail_co_drawdown": {"k_worst_core": k_w, "mean_sleeve_bp": tail_mean_sleeve * 100.0, "prob_sleeve_neg": tail_neg_prob},
                "paired_ci_vs_base75_cash_pct": {"b7": block_boot_ci(r_m75 - r_b75c, 7), "b14": block_boot_ci(r_m75 - r_b75c, 14)},
                "paired_ci_vs_base75_tbill_pct": {"b7": block_boot_ci(r_m75 - r_b75t, 7), "b14": block_boot_ci(r_m75 - r_b75t, 14)},
                "paired_ci_vs_core100_pct": {"b7": block_boot_ci(r_m75 - r_c100, 7), "b14": block_boot_ci(r_m75 - r_c100, 14)},
            }
            if net_sav is not None:
                w_out["mix_75_25_netted"] = compute_stats(r_m75_net, r_tb, r_btc, r_c100, n_trials, sr_cross_sd)
                w_out["contract_netting_saving_bp"] = float(np.sum(net_sav[idx]) * 1e4)

            # Vol-matched comparison on post-60d indices inside window
            vm_idx = [j for j in idx if not math.isnan(vol_matched_core[j])]
            if len(vm_idx) >= 20:
                r_vm_c = vol_matched_core[vm_idx]
                r_vm_m = mix75[vm_idx]
                w_out["vol_matched_post60d"] = {
                    "n_days": len(vm_idx),
                    "vol_matched_core": compute_stats(r_vm_c, tbill_r[vm_idx], btc_r[vm_idx], core_r[vm_idx], n_trials, sr_cross_sd),
                    "mix_75_25_post60d": compute_stats(r_vm_m, tbill_r[vm_idx], btc_r[vm_idx], core_r[vm_idx], n_trials, sr_cross_sd),
                    "paired_ci_mix_minus_vmcore_b7_pct": block_boot_ci(r_vm_m - r_vm_c, 7),
                }

            # Free-cash overlay on Carry sleeves (keep 100% Core intact, deploy min(25%, 50% of col22 free cash))
            if free_cash_frac is not None and sname in ("S1A_CARRY_HURDLE_10_5", "S1B_CARRY_STATIC_10_5"):
                alloc = np.minimum(0.25, 0.50 * np.maximum(free_cash_frac, 0.0))
                rem_free = free_cash_frac - alloc
                assert float(np.min(rem_free)) > 0.0, "Negative remaining free cash buffer!"
                fc_mix = core100 + alloc * s_r
                fc_tbill = core100 + alloc * tbill_r
                w_out["free_cash_overlay_100_core"] = {
                    "mean_alloc_frac": float(np.mean(alloc[idx])),
                    "min_remaining_free_cash_frac": float(np.min(rem_free[idx])),
                    "core_100_plus_free_cash_sleeve": compute_stats(fc_mix[idx], r_tb, r_btc, r_c100, n_trials, sr_cross_sd),
                    "core_100_plus_free_cash_tbill": compute_stats(fc_tbill[idx], r_tb, r_btc, r_c100, n_trials, sr_cross_sd),
                    "paired_ci_vs_core100_b7_pct": block_boot_ci((fc_mix - core100)[idx], 7),
                    "paired_ci_vs_fc_tbill_b7_pct": block_boot_ci((fc_mix - fc_tbill)[idx], 7),
                }
            s_res["windows"][wname] = w_out
        out["sleeves"][sname] = s_res

    # Effective breadth N_eff across Core + 5 sleeves in key windows
    mat_cols = [core_r] + [sleeves_dict[k] for k in sleeves_dict]
    mat = np.column_stack(mat_cols)
    for wname, idx in sub_windows.items():
        if len(idx) < 30:
            continue
        sub = mat[idx]
        with np.errstate(divide="ignore", invalid="ignore"):
            corr = np.corrcoef(sub, rowvar=False)
        corr = np.nan_to_num(corr, nan=0.0)
        np.fill_diagonal(corr, 1.0)
        n_eff = float((np.trace(corr) ** 2) / np.sum(corr * corr))
        out["effective_breadth"][wname] = {"k_series": mat.shape[1], "n_eff": n_eff}
    return out


def build_trial_ledger_and_health(all_dates, sleeves, panel_b):
    # Compile exhaustive global trial ledger across v0.31 hypotheses
    trials = []
    tid = 0

    def add_t(uid, group, label, window, cost_desc, net_pct, sharpe, status, note=""):
        nonlocal tid
        tid += 1
        trials.append({
            "trial_id": tid,
            "uid": uid,
            "group": group,
            "label": label,
            "window": window,
            "cost": cost_desc,
            "net_pct": net_pct,
            "sharpe": sharpe,
            "status": status,
            "note": note,
        })

    q21 = json.loads((OV / "M3_Q21_EXECUTION_AND_OFI_RESULTS.json").read_bytes())
    for row in q21["experiment_b1_ny_session_quotes"]["bar_vs_causal_m3_bbo_comparisons"]:
        add_t("Q40-BTC-M3-QUOTE-SESSION-2026", "M3_SESSION_BBO", f"{row['signal']}_{row['clock']}_{row['mode']}", "2026-09..11", "5bp+M3_BBO", row["m3_bbo_net5bp_pct"], None, "DIAGNOSTIC_EXEC_PARITY")
    for hz, hobj in q21["experiment_b2_ofi_fs09_mm"]["evaluation_2026_10_16_to_12_11"]["horizons"].items():
        for sig, sobj in hobj.items():
            add_t("Q40-BTC-M3-OFI-AND-RESILIENCY-P1", "M3_OFI", f"{hz}_{sig}", "2026-10-16..12-11", "1bp_rt_BBO", sobj["exec_bbo_1bp_rt_mean_bp"] / 100.0, None, "REJECTED_FEE_DOMINATED")
    add_t("Q40-BTC-M3-OFI-AND-RESILIENCY-P1", "M3_FS09", "fs09_resiliency", "2026-10-16..12-11", "2bp_rt_BBO", q21["experiment_b2_ofi_fs09_mm"]["evaluation_2026_10_16_to_12_11"]["fs09_resiliency"]["mean_bbo_2bp_rt_bp"] / 100.0, None, "INCONCLUSIVE_N4_COST_NEG")
    add_t("Q40-BTC-M3-OFI-AND-RESILIENCY-P1", "M3_MM_UPPER", "as_1s_inventory_mm", "2026-10-16..12-11", "2bp_maker_fee", round(q21["experiment_b2_ofi_fs09_mm"]["evaluation_2026_10_16_to_12_11"]["inventory_mm_diagnostic"]["net_2bp_maker_fee_usd"] / 1e4, 4), None, "REJECTED_ADVERSE_SELECTION")

    pn = json.loads((OV / "PINE_ABLATION_RESULTS.json").read_bytes())
    for fam in ("Q40-PINE-HAZARD-REV-P1", "Q40-PINE-MEMORY-KERNEL-ABLATION-P1"):
        for k, v in pn[fam].items():
            s = v["ew_50_50"]["2025_2026"]
            add_t(fam, fam, k, "2025-2026", "5bp/side", s["net_pct"]["5"], s["sharpe"]["5"], "DIAGNOSTIC_NEGATIVE" if s["net_pct"]["5"] <= 0 else "DIAGNOSTIC_POSITIVE")
    for sym in ("BTCUSDT", "ETHUSDT"):
        for k, v in pn["Q40-PINE-FLOW-PROXY-VS-REAL-P1"][sym]["variants"].items():
            t = v["2026_test"]
            add_t("Q40-PINE-FLOW-PROXY-VS-REAL-P1", "PINE_FLOW", f"{sym}_{k}", "2026_sampled", "5bp/side", t["sum_net5bp_pct"], None, "DIAGNOSTIC")

    fs_fut = json.loads((OV / "FS_FUTURES_PROXY_RESULTS.json").read_bytes())
    for bkey, sym in (("nq_5m_proxy", "NQ1!"), ("es_5m_proxy", "ES1!")):
        blk = fs_fut[bkey]
        for fk in ("FS13_IBS_5M_PROXY", "FS16_MONDAY_SHORT_PROXY", "FS01_ORB_5M_PROXY", "FS02_ORB_FAILED_REV_PROXY", "FS05_VWAP_SLOPE_CONT_PROXY", "FS06_VWAP_REVERSION_PROXY"):
            net2 = blk[fk]["net_pct_grid"]["2"]
            add_t("Q40-FS-PROXY-EQUITIES-FUTURES", "FS_FUTURES_PROXY", f"{fk}_{sym}", "2026-05..07", "2bp/side", net2, None, "PROXY_SMALL_N" if blk[fk]["n"] < 30 else ("PROXY_POSITIVE" if net2 > 0 else "PROXY_NEGATIVE"))
        add_t("Q40-FS-PROXY-EQUITIES-FUTURES", "FS_FUTURES_PROXY", f"FS03_GAO_{sym}", "2026-05..07", "2bp/side", blk["FS03_GAO_INTRADAY_MOM_PROXY"]["total_first30m_signal"]["net_pct_grid"]["2"], None, "PROXY_GAP_DRIVEN")
    for yr in ("2024", "2025", "2026"):
        add_t("Q40-FS-PROXY-EQUITIES-FUTURES", "FS_FUTURES_PROXY", f"FS13_DAILY_NQ_{yr}", yr, "2bp/side", fs_fut["nq_1d_ibs_close_proxy_2020_2026"][yr]["net_pct_grid"]["2"], None, "PROXY_DIAGNOSTIC")
    add_t("Q40-FS-PROXY-EQUITIES-FUTURES", "FS_FUTURES_PROXY", "FS10_GC_SI_PAIRS_60M", "2024-2026", "2bp/side", fs_fut["fs10_gc_si_pairs"]["overall_two_leg"]["net_pct_grid"]["2"], None, "REJECTED_NEG_GROSS_AND_NET")
    add_t("Q40-FS-PROXY-EQUITIES-FUTURES", "FS_FUTURES_PROXY", "CL1_EXPANSION_PROXY", "2026-05..07", "2bp/side", fs_fut["cl_expansion_proxy"]["net_pct_grid"]["2"], None, "PROXY_NO_ROLL_NO_EIA")
    fs_cr = json.loads((OV / "FS_CRYPTO_RESULTS.json").read_bytes())
    for k in ("FS04_CRYPTO_SHOCK_REV_1H", "FS08_CRYPTO_VOL_COMPRESSION_4H"):
        s = fs_cr[k]["ew_50_50"]["2025_2026"]
        add_t("Q40-FS-PROXY-EQUITIES-FUTURES", "FS_CRYPTO", k, "2025-2026", "5bp/side", s["net_pct"]["5"], s["sharpe"]["5"], "REJECTED_COST_DESTROYED")

    nv = json.loads((OV / "NOVEL_ALPHA_RESULTS.json").read_bytes())
    for k, v in nv["N1_funding_and_idio_session"]["n1a_ny_session"].items():
        s = v["2025_2026"]
        add_t("Q40-FUNDING-RELATIVE-AND-IDIO-SESSION-P1", "N1_SESSION", k, "2025-2026", "5bp/side", s["net_pct"]["5"], s["sharpe"]["5"], "FROZEN_PRIMARY" if k == nv["N1_funding_and_idio_session"]["frozen_cal_2023_2024_pick"] else "SENSITIVITY_OR_CONTROL")
    for k, v in nv["N1_funding_and_idio_session"]["n1b_funding_relative"].items():
        s = v["2025_2026"]
        add_t("Q40-FUNDING-RELATIVE-AND-IDIO-SESSION-P1", "N1_FUND_REL", k, "2025-2026", "5bp/side", s["net_pct"]["5"], s["sharpe"]["5"], "DIAGNOSTIC")
    for k, v in nv["N2_constrained_spot_perp_carry"]["configs"].items():
        s = v["ew_50_50_periods"]["2025_2026"]
        add_t("Q40-SPOT-PERP-CONSTRAINED-CARRY-P1", "N2_CARRY", k, "2025-2026", "Spot/Perp_cfg", s["comp_pct"], s["sharpe"], "POSITIVE_ABS_BELOW_TBILL" if s["comp_pct"] < 8.27 else "ZERO_COST_UPPER")
    for k, v in nv["N3_dvol_tail_cost_regime_gate"]["gated_idio_session_eval"].items():
        s = v["2025_2026"]
        add_t("Q40-DVOL-COST-REGIME-GATE-P1", "N3_GATE", k, "2025-2026", "5bp/side", s["fixed_pct"], s["sharpe"], "ML_REJECTED_NO_INC_VALUE" if "ML" in k else "CONTROL")

    # Compute cross-sectional std of daily Sharpes across all daily candidate sleeves in 2025-2026
    idx_2526 = [i for i, d in enumerate(all_dates) if d[:4] in ("2025", "2026")]
    daily_srs = []
    for k, arr in sleeves.items():
        sub = arr[idx_2526]
        sd = float(np.std(sub))
        if sd > 1e-12:
            daily_srs.append(float(np.mean(sub) / sd))
    sr_cross_sd = float(np.std(daily_srs)) if len(daily_srs) > 1 else 0.05

    # Alpha Health & Decay 2024 -> 2025 -> 2026
    health_series = {
        "N2_HURDLE_CARRY_10_5": sleeves["S1A_CARRY_HURDLE_10_5"],
        "N2_STATIC_CARRY_10_5": sleeves["S1B_CARRY_STATIC_10_5"],
        "N1_IDIO_NY_FROZEN_5BP": sleeves["S2_IDIO_NY_FROZEN_5BP"],
        "N1_FUND_REL_UNWIND_5BP": sleeves["S3_FUND_REL_UNWIND_5BP"],
        "P3_PINE_00UTC_DAILY_5BP": sleeves["S4_PINE_00UTC_DAILY_5BP"],
        "EQ1_NPZ_CORE": np.array([panel_b["EQ1_ledger"][panel_b["dates"].index(d), 1] if d in panel_b["dates"] else np.nan for d in all_dates]),
        "EQ2_NPZ_CORE": np.array([panel_b["EQ2_ledger"][panel_b["dates"].index(d), 1] if d in panel_b["dates"] else np.nan for d in all_dates]),
    }
    yearly_decay = {}
    for hname, vec in health_series.items():
        yearly_decay[hname] = {}
        for yr in ("2024", "2025", "2026"):
            ysub = np.array([vec[i] for i, d in enumerate(all_dates) if d[:4] == yr and not math.isnan(vec[i])])
            if len(ysub) > 0:
                sd = float(np.std(ysub))
                yearly_decay[hname][yr] = {
                    "n_days": len(ysub),
                    "fixed_pct": float(np.sum(ysub) * 100.0),
                    "sharpe": float(np.mean(ysub) / sd * math.sqrt(365.0)) if sd > 1e-12 else 0.0,
                }

    ew_long_daily = load_ew_btc_eth_00utc_with_funding()
    ew_long_vec = np.array([ew_long_daily.get(d, 0.0) for d in all_dates], dtype=np.float64)
    short_bench = {}
    for wlabel, yfn in (("2024", lambda d: d[:4] == "2024"), ("2025", lambda d: d[:4] == "2025"), ("2026_ytd_334d", lambda d: d[:4] == "2026"), ("2025_2026_699d", lambda d: d[:4] in ("2025", "2026"))):
        idx_w = [i for i, d in enumerate(all_dates) if yfn(d)]
        r_short_100 = -ew_long_vec[idx_w]
        r_short_94 = -0.88 * ew_long_vec[idx_w]  # 94% short + 6% long = -0.88 net exposure
        eq1_sub = np.array([panel_b["EQ1_ledger"][panel_b["dates"].index(all_dates[i]), :] for i in idx_w])
        eq2_sub = np.array([panel_b["EQ2_ledger"][panel_b["dates"].index(all_dates[i]), :] for i in idx_w])

        def _blk(r, net_exp=None):
            sd = float(np.std(r))
            out_b = {
                "n_days": len(r),
                "fixed_pct": float(np.sum(r) * 100.0),
                "comp_pct": float((np.prod(1.0 + r) - 1.0) * 100.0),
                "sharpe": float(np.mean(r) / sd * math.sqrt(365.0)) if sd > 1e-12 else 0.0,
            }
            if net_exp is not None:
                out_b["mean_net_exposure"] = float(np.mean(net_exp))
                out_b["pct_days_net_short"] = float(np.mean(net_exp < 0.0) * 100.0)
                out_b["min_max_net_exposure"] = [float(np.min(net_exp)), float(np.max(net_exp))]
            return out_b

        short_bench[wlabel] = {
            "ALWAYS_SHORT_BTC_ETH_100PCT": _blk(r_short_100),
            "STATIC_94PCT_SHORT_NET_MINUS_0_88": _blk(r_short_94),
            "EQ1_ACTUAL_NET_BOOK": _blk(eq1_sub[:, 1], eq1_sub[:, 21]),
            "EQ2_ACTUAL_NET_BOOK": _blk(eq2_sub[:, 1], eq2_sub[:, 21]),
        }

    lifecycle = {
        "EQ1_NPZ_CORE": {
            "status": "WATCH",
            "eight_drivers": {
                "economic_mechanism": "Multi-factor 8-perp risk-budgeted cross-sectional/trend core",
                "market_regime": "2024 (+14.15%) and 2025 (+12.26%) positive; 2026 YTD (-2.68%) choppy sideways drawdown",
                "risk_premium": "Low net exposure vs static short; near market-neutral average exposure",
                "transaction_cost": "5bp/side turnover already deducted in ledger",
                "liquidity_capacity": "8 liquid Binance USD-M perps",
                "crowding_competition": "Moderate factor compression in 2026 H1",
                "execution_latency": "00:00 UTC daily close-to-open",
                "sample_contamination": "CONSUMED_HISTORICAL (2024-2026-11)"
            }
        },
        "EQ2_NPZ_CORE": {
            "status": "WATCH",
            "eight_drivers": {
                "economic_mechanism": "Q24 C8 frozen portfolio variant (EQ2)",
                "market_regime": "2024 +15.58%, 2025 +11.37%, 2026 YTD -2.68% (Sharpe 2.55 -> 1.80 -> -0.59)",
                "risk_premium": "Controlled net exposure compared with historical 94%-short structural tilt",
                "transaction_cost": "5bp/side rebalance & band hysteresis",
                "liquidity_capacity": "8 liquid Binance USD-M perps",
                "crowding_competition": "2026 alpha decay across short-horizon crypto factors",
                "execution_latency": "00:00 UTC daily rebalance",
                "sample_contamination": "CONSUMED_HISTORICAL (2024-2026-11)"
            }
        },
        "N2_SPOT_PERP_CARRY": {
            "status": "DECAYING",
            "eight_drivers": {
                "economic_mechanism": "BIS WP 1087 delta-neutral Spot long (2/3) + Perp short (1/3 margin) convenience yield",
                "market_regime": "2024 bull funding (+7.79% comp) -> 2025-2026 funding compression (+1.50% hurdle / +3.91% static)",
                "risk_premium": "Fell below US 3M T-Bill risk-free opportunity cost (+8.28% in 2025-2026)",
                "transaction_cost": "Two-leg Spot 10bp + Perp 5bp + spread (~30bp RT on deployed 2/3 capital)",
                "liquidity_capacity": "High on Spot+Perp, constrained in p05 thin-book regimes",
                "crowding_competition": "Institutional basis arbitrage compressed annualized perp funding to ~1-4%",
                "execution_latency": "Low sensitivity (1h close -> next 1h open); min MR 0.276, 0 liquidations",
                "sample_contamination": "CONSUMED_HISTORICAL"
            }
        },
        "N1_IDIO_NY_SESSION": {
            "status": "NO_INCREMENTAL_EVIDENCE",
            "eight_drivers": {
                "economic_mechanism": "Single-asset abnormal NY hour volume continuation (10:00 NY, 2h hold)",
                "market_regime": "Episodic: 2025 -8.36%, 2026 +8.18% (5bp) for frozen 1.25x pick",
                "risk_premium": "Paired gain vs ungated (+30.33 pp) is +41.70 pp fee reduction and -11.37 pp gross edge",
                "transaction_cost": "Taker 5bp/side absorbs gross intraday momentum; 7d CI [-22.19, +80.57] pp crosses 0",
                "liquidity_capacity": "Good during NY RTH (BTC 1bp cap p50 ~$1.98M, p05 ~$36k)",
                "crowding_competition": "NY open order-flow spikes arbitrage quickly",
                "execution_latency": "Bar close -> first M3 BBO differs only -0.049..+0.017 pp vs bar open",
                "sample_contamination": "CONSUMED_HISTORICAL"
            }
        },
        "N1_FUND_REL_POST_UNWIND": {
            "status": "WATCH",
            "eight_drivers": {
                "economic_mechanism": "Post-8h-funding unwind against crowded premium ([T_f, T_f+2h))",
                "market_regime": "2023-24 -12.64% -> 2025 -0.89% -> 2026 +4.43% (net 5bp, n=66 events in 2025-26)",
                "risk_premium": "Avoids pre-settlement adverse selection suffered by RECEIVER_2H (-15.93% net 5bp)",
                "transaction_cost": "Small positive gross edge (+6.84% 25-26) compresses to +3.54% at 5bp/side",
                "liquidity_capacity": "Moderate around 00:00/08:00/16:00 UTC transitions",
                "crowding_competition": "Low event count in calm 2025 funding regime (19 events)",
                "execution_latency": "Enters immediately after T_f settlement",
                "sample_contamination": "CONSUMED_HISTORICAL"
            }
        },
        "M3_5S_OFI_AND_NAIVE_MM": {
            "status": "NO_INCREMENTAL_EVIDENCE",
            "eight_drivers": {
                "economic_mechanism": "Cont-Kukanov-Stoikov 5s OFI & 1s passive Avellaneda-Stoikov quoting (M3 upper bound)",
                "market_regime": "484,458 non-overlapping 5s bins (Oct-Dec 2026)",
                "risk_premium": "Strong 5s mid R2 (0.00251, 80x M0) and +0.1043 bp gross BBO, but zero taker margin",
                "transaction_cost": "Break-even 0.052 bp/side; loses -1.90 bp at 1bp/side and -9.90 bp at 5bp/side",
                "liquidity_capacity": "Small top-of-book depth relative to queue turnover; MM loses -$100.6k gross",
                "crowding_competition": "HFT colocation speed (<10ms) vs research 1906ms p50 WS latency",
                "execution_latency": "5s OFI evaluated at 0ms upper bound still fails at 1bp/side fee",
                "sample_contamination": "CONSUMED_HISTORICAL_M3_ARCHIVE"
            }
        },
        "PINE_21_CONTINUOUS_1H_TREND_REV": {
            "status": "NO_INCREMENTAL_EVIDENCE",
            "eight_drivers": {
                "economic_mechanism": "21 Pine indicators (01=EMA 0.1552+hysteresis, 19 streak hazard, 20 causal NW kernel)",
                "market_regime": "2023-24 trend (+56.56% LF) collapsed in 2025-26 choppy markets (-6.72% LS / -30.70% LF)",
                "risk_premium": "Kernel (P3 STEP2) and trail (STEP3) add turnover and degrade net 5bp returns",
                "transaction_cost": "Hysteresis cuts turnover 6.3x vs raw EMA, yet taker 5bp still yields negative net",
                "liquidity_capacity": "Ample at 1h horizon",
                "crowding_competition": "Retail Pine trend/oscillator signals lack proprietary edge",
                "execution_latency": "1h bar close -> next 1h open",
                "sample_contamination": "CONSUMED_HISTORICAL"
            }
        },
        "PINE_P2_REAL_FLOW_M2_GATED": {
            "status": "WATCH",
            "eight_drivers": {
                "economic_mechanism": "Binance 5m Taker+OI flow gated by M2 ±1% bookDepth & imbalance (66d sample)",
                "market_regime": "Improves 2026 4h gross expectancy vs ungated flow (BTC +1.90->+6.34 bp, ETH +1.45->+8.60 bp)",
                "risk_premium": "Maker-feasible (+2.34 bp BTC / +4.60 bp ETH at 2bp/side), taker-negative at 5bp/side",
                "transaction_cost": "Requires maker/rebate queue execution (M4 MBO verification needed in v4.1)",
                "liquidity_capacity": "Explicitly filtered by >= p25 M2 depth",
                "crowding_competition": "Separates true exchange aggressor flow from 16.ps lookahead candle proxies",
                "execution_latency": "Needs MBO fill probability modeling",
                "sample_contamination": "CONSUMED_HISTORICAL (66d sampled dates)"
            }
        },
        "FS10_GC_SI_PAIRS": {
            "status": "NO_INCREMENTAL_EVIDENCE",
            "eight_drivers": {
                "economic_mechanism": "60m rolling beta residual pairs reversion on COMEX GC1!/SI1! (2024-2026 n=523)",
                "market_regime": "Progressive deterioration: 2024 +1.22% -> 2025 -3.89% -> 2026 -6.37% gross",
                "risk_premium": "No structural reversion edge (-9.04% gross, -29.97% at 2bp/side)",
                "transaction_cost": "Two-leg execution doubles cost drag",
                "liquidity_capacity": "EXPLORATORY_PROXY continuous TV export (no roll cost)",
                "crowding_competition": "Precious metals ratio drifted structurally with macro trends",
                "execution_latency": "60m close -> next open",
                "sample_contamination": "CONSUMED_PROXY_DIAGNOSTIC"
            }
        },
        "FS04_FS08_CRYPTO": {
            "status": "DECAYING",
            "eight_drivers": {
                "economic_mechanism": "1h shock fade (FS04) & 4h low-RV range compression breakout (FS08)",
                "market_regime": "FS04 fails gross (-19.38% 25-26); FS08 decayed from 2025 (+2.41% 5bp) to 2026 (-4.79% 5bp)",
                "risk_premium": "FS08 gross (+6.26% 25-26) entirely consumed by 5bp/side fees (-2.39%)",
                "transaction_cost": "Taker fees eliminate thin 4h breakout edge",
                "liquidity_capacity": "Post-compression breakouts coincide with thinning p05 depth",
                "crowding_competition": "Breakout bots compete at exact 24h high/low boundaries",
                "execution_latency": "Breakout slippage underestimated by 1h bar open",
                "sample_contamination": "CONSUMED_HISTORICAL"
            }
        },
        "FS12_FS14_FS15_CFD_FX_EIA": {
            "status": "DATA_BLOCKED",
            "eight_drivers": {
                "economic_mechanism": "EIA WTI event (FS12), DE40 Turnaround (FS14), USDJPY OCO & BoC FX Fixing (FS15)",
                "market_regime": "Unobserved on true vendor tick quotes",
                "risk_premium": "Unknown without PIT EIA surprises and Dukascopy bid/ask ticks",
                "transaction_cost": "FX/CFD spreads & overnight swap blocked",
                "liquidity_capacity": "External probe returned ReadTimeout (USDJPY, USATECHIDXUSD) & HTTP 503 (DEUIDXEUR)",
                "crowding_competition": "Cannot test against placebo/fixing windows without tick archive",
                "execution_latency": "Tick-level OCO bracket resolution blocked",
                "sample_contamination": "UNCONSUMED_DUE_TO_DATA_BLOCK"
            }
        },
        "N3_ML_LOGIT_DVOL_GATE": {
            "status": "NO_INCREMENTAL_EVIDENCE",
            "eight_drivers": {
                "economic_mechanism": "5-feature L2 logistic gate predicting top-quartile chop (2023-24 fit -> 2025-26 eval)",
                "market_regime": "2025-2026 ML gate (+1.69% comp, SR 0.14) underperformed 1-var RV24 p75 (+4.20% comp, SR 0.27)",
                "risk_premium": "Zero incremental value over simple realized-volatility cutoff",
                "transaction_cost": "Threshold gating only",
                "liquidity_capacity": "N/A (daily filter)",
                "crowding_competition": "DVOL implied vol lagged short-term realized chop",
                "execution_latency": "00:00 UTC daily decision",
                "sample_contamination": "CONSUMED_HISTORICAL"
            }
        },
    }

    alpha_health = {
        "schema": "qfos-v031-alpha-health-and-prospective/v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data_hygiene_status": "ALL_2025_2026_EVALUATIONS_CONSUMED_HISTORICAL",
        "official_promotions": 0,
        "authority": 0,
        "prospective_untouched_contract_preserved": {
            "uid": "Q37-T28-TRI-GROUP-P0",
            "status": "PREPARED_NOT_ACTIVATED",
            "T0": None,
            "eligible_days": 0,
            "scheduled_freeze": "2026-12-27T11:00:00Z",
            "first_possible_shadow": "2026-12-28T00:00:00Z",
            "fixed_end": "2027-06-28T00:00:00Z",
        },
        "yearly_health_2024_2025_2026": yearly_decay,
        "lifecycle_classifications": lifecycle,
        "short_concentration_and_always_short_diagnostic": short_bench,
        "root_causes_of_decay": {
            "Spot_Perp_Carry": "Funding compression in 2025-2026 drove trailing annualized Carry net below US Treasury 3M yield (~3.8-4.3% p.a.).",
            "Idiosyncratic_NY_Session": "2025 directional drawdown offset 2026 recovery when thresholded strictly on 2023-2024; value comes mainly from turnover suppression.",
            "Pine_Trend_and_FS08": "Choppy mean-reverting 2025-2026 ranges wiped out 1h trend gains net of 5bp/side taker fees.",
        },
    }
    return trials, sr_cross_sd, alpha_health


def main():
    pn_cache = json.loads((CACHE / "daily_sleeves_pine_fs.json").read_bytes())
    nv_cache = json.loads((CACHE / "daily_sleeves_novel.json").read_bytes())
    btc_daily = load_btc_daily_00utc()
    panel_a = load_panel_a_stack()
    panel_b = load_panel_b_npz()

    # Common date list from Panel B (2024-01-01..2026-11-30, 1065 days)
    dates_b = panel_b["dates"]
    n_b = len(dates_b)

    def to_vec(dmap, dates_list):
        return np.array([float(dmap.get(d, 0.0)) for d in dates_list], dtype=np.float64)

    sleeves_map = {
        "S1A_CARRY_HURDLE_10_5": nv_cache["N2_HURDLE_REALISTIC_10_5_CASH"],
        "S1B_CARRY_STATIC_10_5": nv_cache["N2_STATIC_ALWAYS_10_5"],
        "S2_IDIO_NY_FROZEN_5BP": nv_cache["N1_IDIO_NY_FROZEN_5BP"],
        "S2_ALT_IDIO_1_0_5BP": nv_cache["N1_IDIO_NY10_1_0_5BP"],
        "S3_FUND_REL_UNWIND_5BP": nv_cache["N1_FUND_REL_POST_UNWIND_5BP"],
        "S4_PINE_00UTC_DAILY_5BP": pn_cache["daily_5bp"]["P3_STEP1_00UTC_DAILY_LF"],
    }
    # S5_NON_ML_RV_GATED_MULTI = 50% N2_HURDLE_REALISTIC_10_5_CASH + 50% (N1_IDIO_NY_FROZEN_5BP * N3_GATE_RV24_BINARY)
    s5_map = {}
    for d in dates_b:
        g_rv = float(nv_cache["N3_GATE_RV24_BINARY"].get(d, 1.0))
        s5_map[d] = 0.5 * float(nv_cache["N2_HURDLE_REALISTIC_10_5_CASH"].get(d, 0.0)) + 0.5 * (float(nv_cache["N1_IDIO_NY_FROZEN_5BP"].get(d, 0.0)) * g_rv)
    sleeves_map["S5_NON_ML_RV_GATED_MULTI"] = s5_map

    sleeves_b = {k: to_vec(v, dates_b) for k, v in sleeves_map.items()}
    tbill_b = to_vec(nv_cache["US_TREASURY_3M"], dates_b)
    btc_b = to_vec(btc_daily, dates_b)

    # Panel A vs Panel B 514-day reconciliation
    dates_a = sorted(panel_a.keys())
    dates_a_set = set(dates_a)
    b_idx = {d: i for i, d in enumerate(dates_b)}
    eq1_a = np.array([panel_a[d]["EQ1"] for d in dates_a])
    eq2_a = np.array([panel_a[d]["EQ2"] for d in dates_a])
    eq1_b_ov = np.array([panel_b["EQ1_ledger"][b_idx[d], 1] for d in dates_a])
    eq2_b_ov = np.array([panel_b["EQ2_ledger"][b_idx[d], 1] for d in dates_a])

    recon = {
        "overlap_days": len(dates_a),
        "span_utc": [dates_a[0], dates_a[-1]],
        "eq1_corr": float(np.corrcoef(eq1_a, eq1_b_ov)[0, 1]),
        "eq2_corr": float(np.corrcoef(eq2_a, eq2_b_ov)[0, 1]),
        "eq1_stack_sum_pct": float(np.sum(eq1_a) * 100.0),
        "eq1_npz_sum_pct": float(np.sum(eq1_b_ov) * 100.0),
        "eq2_stack_sum_pct": float(np.sum(eq2_a) * 100.0),
        "eq2_npz_sum_pct": float(np.sum(eq2_b_ov) * 100.0),
        "eq1_max_abs_diff": float(np.max(np.abs(eq1_a - eq1_b_ov))),
        "eq1_median_abs_diff": float(np.median(np.abs(eq1_a - eq1_b_ov))),
        "eq2_max_abs_diff": float(np.max(np.abs(eq2_a - eq2_b_ov))),
        "explanation": "Zero date shift: v0.29 STACK matrix is USDT nominal PnL on a $10k flat start after warmup, whereas v0.24 portfolio.npz col 1 is Delta_NAV/prev_NAV compounding from 2024-01-01 (NAV ~$11.4k-$12.9k in 2025-2026).",
    }

    # Build global Trial Ledger & Alpha Health first to get total N_trials for DSR
    trials, sr_cross_sd, alpha_health = build_trial_ledger_and_health(dates_b, sleeves_b, panel_b)
    n_trials = len(trials)

    # Exact 00:00 UTC contract-level netting fee savings for S4_PINE_00UTC_DAILY_5BP on Panel B (EQ1 and EQ2)
    p3_pos = pn_cache["p3_00utc_positions"]
    net_savings_b = {}
    for core_key in ("EQ1", "EQ2"):
        ledger = panel_b[f"{core_key}_ledger"]
        sav = np.zeros(n_b, dtype=np.float64)
        q_slv_prev = np.zeros(2, dtype=np.float64)
        q_core_prev = np.zeros(2, dtype=np.float64)
        for j, d in enumerate(dates_b):
            prev_nav = 10000.0 if j == 0 else float(ledger[j - 1, 0])
            q_core_75 = 0.75 * ledger[j, 9:11]  # BTC, ETH contracts for 75% core
            if d in p3_pos:
                wb, we, pxb, pxe = p3_pos[d]
                q_slv = np.array([0.25 * prev_nav * 0.5 * wb / pxb, 0.25 * prev_nav * 0.5 * we / pxe], dtype=np.float64)
                px = np.array([pxb, pxe], dtype=np.float64)
                dq_c = q_core_75 - q_core_prev
                dq_s = q_slv - q_slv_prev
                gross_cost = 0.0005 * float(np.sum(px * (np.abs(dq_c) + np.abs(dq_s))))
                netted_cost = 0.0005 * float(np.sum(px * np.abs(dq_c + dq_s)))
                sav[j] = (gross_cost - netted_cost) / prev_nav
                q_slv_prev = q_slv
            q_core_prev = q_core_75
        net_savings_b[core_key] = {"S4_PINE_00UTC_DAILY_5BP": sav}

    # Sub-windows for Panel A (514d)
    win_a = {
        "2025_panelA": [i for i, d in enumerate(dates_a) if d[:4] == "2025"],
        "2026_H1_panelA": [i for i, d in enumerate(dates_a) if d[:4] == "2026"],
        "all_514d": list(range(len(dates_a))),
    }
    sleeves_a = {k: to_vec(v, dates_a) for k, v in sleeves_map.items()}
    tbill_a = to_vec(nv_cache["US_TREASURY_3M"], dates_a)
    btc_a = to_vec(btc_daily, dates_a)

    # Sub-windows for Panel B (1,065d)
    win_b = {
        "2024_cal": [i for i, d in enumerate(dates_b) if d[:4] == "2024"],
        "2025_full": [i for i, d in enumerate(dates_b) if d[:4] == "2025"],
        "2026_ytd_334d": [i for i, d in enumerate(dates_b) if d[:4] == "2026"],
        "2026_sep_nov_91d": [i for i, d in enumerate(dates_b) if d[:7] in ("2026-09", "2026-10", "2026-11")],
        "2025_2026_699d": [i for i, d in enumerate(dates_b) if d[:4] in ("2025", "2026")],
    }

    panel_a_eval = {}
    panel_b_eval = {}
    for core_key in ("EQ1", "EQ2"):
        core_a_vec = np.array([panel_a[d][core_key] for d in dates_a], dtype=np.float64)
        panel_a_eval[core_key] = evaluate_portfolio_block(dates_a, core_a_vec, sleeves_a, tbill_a, btc_a, core_key, "PANEL_A_V029_STACK_514D", win_a, n_trials, sr_cross_sd)

        ledger = panel_b[f"{core_key}_ledger"]
        core_b_vec = ledger[:, 1]
        prev_navs = np.r_[10000.0, ledger[:-1, 0]]
        fc_frac = ledger[:, 22] / prev_navs
        panel_b_eval[core_key] = evaluate_portfolio_block(dates_b, core_b_vec, sleeves_b, tbill_b, btc_b, core_key, "PANEL_B_V024_NPZ_1065D", win_b, n_trials, sr_cross_sd, contract_net_savings=net_savings_b[core_key], free_cash_frac=fc_frac)

    out = {
        "schema": "qfos-v031-portfolio-common-ledger-results/v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "data_hygiene_label": "CONSUMED_HISTORICAL_DIAGNOSTIC_NOT_OOS",
        "global_trial_count": n_trials,
        "daily_sr_cross_section_sd": sr_cross_sd,
        "panel_a_vs_panel_b_reconciliation": recon,
        "panel_a_v029_stack": panel_a_eval,
        "panel_b_v024_npz_full_2024_to_2026_11": panel_b_eval,
    }
    (OV / "PORTFOLIO_COMMON_LEDGER_RESULTS.json").write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    (OV / "ALPHA_HEALTH_AND_PROSPECTIVE.json").write_text(json.dumps(alpha_health, indent=2) + "\n", encoding="utf-8")
    with (OV / "TRIAL_LEDGER.jsonl").open("w", encoding="utf-8", newline="\n") as fp:
        for tr in trials:
            fp.write(json.dumps(tr) + "\n")

    # Export PORTFOLIO_DAILY_MATRIX.csv across Panel B dates_b
    eq1_l = panel_b["EQ1_ledger"]
    eq2_l = panel_b["EQ2_ledger"]
    with (OV / "PORTFOLIO_DAILY_MATRIX.csv").open("w", encoding="utf-8", newline="\n") as fp:
        cols = ["date", "STACK_EQ1", "STACK_EQ2", "NPZ_EQ1", "NPZ_EQ2", "NPZ_EQ1_FREE_CASH_FRAC", "NPZ_EQ2_FREE_CASH_FRAC", "BTC_00UTC_RET", "US_TBILL_3M"] + list(sleeves_map.keys())
        w = csv.writer(fp, lineterminator="\n")
        w.writerow(cols)
        for j, d in enumerate(dates_b):
            pnav1 = 10000.0 if j == 0 else float(eq1_l[j - 1, 0])
            pnav2 = 10000.0 if j == 0 else float(eq2_l[j - 1, 0])
            row = [
                d,
                f"{panel_a[d]['EQ1']:.8f}" if d in panel_a else "",
                f"{panel_a[d]['EQ2']:.8f}" if d in panel_a else "",
                f"{eq1_l[j, 1]:.8f}",
                f"{eq2_l[j, 1]:.8f}",
                f"{eq1_l[j, 22] / pnav1:.6f}",
                f"{eq2_l[j, 22] / pnav2:.6f}",
                f"{btc_b[j]:.8f}",
                f"{tbill_b[j]:.8f}",
            ] + [f"{sleeves_b[k][j]:.8f}" for k in sleeves_map.keys()]
            w.writerow(row)

    # Concise summary print
    pb_eq2 = panel_b_eval["EQ2"]["sleeves"]["S1A_CARRY_HURDLE_10_5"]["windows"]["2025_2026_699d"]
    print(json.dumps({
        "status": "OK",
        "global_trial_count": n_trials,
        "recon_eq1_corr": recon["eq1_corr"],
        "panelB_eq2_2526_core100_pct": pb_eq2["core_100"]["comp_pct"],
        "panelB_eq2_2526_base75_cash_pct": pb_eq2["base_75_zero_cash"]["comp_pct"],
        "panelB_eq2_2526_base75_tbill_pct": pb_eq2["base_75_tbill"]["comp_pct"],
        "panelB_eq2_2526_mix75_carry_pct": pb_eq2["mix_75_25_unnetted"]["comp_pct"],
        "panelB_eq2_2526_fc_overlay_carry_pct": pb_eq2["free_cash_overlay_100_core"]["core_100_plus_free_cash_sleeve"]["comp_pct"],
        "panelB_eq2_2526_fc_overlay_tbill_pct": pb_eq2["free_cash_overlay_100_core"]["core_100_plus_free_cash_tbill"]["comp_pct"],
        "panelB_eq2_s4_netting_saving_bp": panel_b_eval["EQ2"]["sleeves"]["S4_PINE_00UTC_DAILY_5BP"]["windows"]["2025_2026_699d"]["contract_netting_saving_bp"],
    }, indent=2))


if __name__ == "__main__":
    main()
