#!/usr/bin/env python3
"""Build DATA_QUALITY_AND_CAPABILITY_RECEIPT.json and EXECUTION_COST_AND_CAPACITY.json
from verified Q21 M3 replay, live dual M3 capture, 2023-2026 Binance/Deribit series,
and sampled 2025-2026 bookDepth (M2) + metrics datasets."""

import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import os
import pathlib
import statistics
import tarfile
import requests

OV = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(__file__).resolve().parents[4]
HIST = ROOT / ".qfos_v031_cache" / "historical"

H_MS = 3_600_000
Q_MS = 900_000
EIGHT_H_MS = 28_800_000


def audit_series_kline(path, step_ms, ts_idx=0):
    rows = json.loads(path.read_bytes())
    ts = [int(r[ts_idx]) for r in rows]
    dups = len(ts) - len(set(ts))
    non_mono = sum(1 for i in range(1, len(ts)) if ts[i] <= ts[i - 1])
    gaps = [
        {"at_ms": ts[i], "gap_bars": (ts[i] - ts[i - 1]) // step_ms - 1}
        for i in range(1, len(ts))
        if ts[i] - ts[i - 1] != step_ms
    ]
    return {
        "rows": len(rows),
        "first_utc": dt.datetime.fromtimestamp(ts[0] / 1000, dt.timezone.utc).isoformat(),
        "last_utc": dt.datetime.fromtimestamp(ts[-1] / 1000, dt.timezone.utc).isoformat(),
        "duplicates": dups,
        "non_monotonic": non_mono,
        "missing_bar_intervals": len(gaps),
        "total_missing_bars": sum(g["gap_bars"] for g in gaps),
        "event_vs_available_rule": f"bar_open_ms + {step_ms}ms (close_time + 1ms)",
    }


def audit_funding(path):
    rows = json.loads(path.read_bytes())
    raw_ts = [int(r["fundingTime"]) for r in rows]
    grid_ts = [round(t / H_MS) * H_MS for t in raw_ts]
    max_skew_ms = max(abs(a - b) for a, b in zip(raw_ts, grid_ts))
    gaps = sum(1 for i in range(1, len(grid_ts)) if grid_ts[i] - grid_ts[i - 1] != EIGHT_H_MS)
    rates = [float(r["fundingRate"]) for r in rows]
    return {
        "rows": len(rows),
        "first_utc": dt.datetime.fromtimestamp(grid_ts[0] / 1000, dt.timezone.utc).isoformat(),
        "last_utc": dt.datetime.fromtimestamp(grid_ts[-1] / 1000, dt.timezone.utc).isoformat(),
        "duplicates": len(grid_ts) - len(set(grid_ts)),
        "max_settlement_clock_skew_ms": max_skew_ms,
        "non_8h_gaps": gaps,
        "mean_rate_bp": 1e4 * statistics.fmean(rates),
        "min_rate_bp": 1e4 * min(rates),
        "max_rate_bp": 1e4 * max(rates),
        "event_vs_available_rule": "exact settlement timestamp round(fundingTime/1h)*1h; position open at T_f+ms is NOT settled on T_f",
    }


def pct(xs, q):
    if not xs:
        return None
    s = sorted(xs)
    idx = (len(s) - 1) * q
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return s[lo]
    return s[lo] * (hi - idx) + s[hi] * (idx - lo)


def summarize_bookdepth(path):
    # Single parse of sampled_bookDepth_M2.json
    data = json.loads(path.read_bytes())
    out = {}
    for sym, rows in data.items():
        # Group by timestamp and separate 2025 vs 2026
        by_ts = {}
        for r in rows:
            ts = r["timestamp"]
            p = float(r["percentage"])
            notional = abs(float(r["notional"]))
            rec = by_ts.setdefault(ts, {})
            rec[p] = notional
        by_year = {"2025": {}, "2026": {}, "all": {}}
        keys = [-5.0, -2.0, -1.0, -0.2, 0.2, 1.0, 2.0, 5.0]
        for ykey in ("2025", "2026", "all"):
            for k in keys:
                by_year[ykey][str(k)] = []
            by_year[ykey]["min_side_1pct"] = []
            by_year[ykey]["min_side_02pct"] = []
        for ts, rec in by_ts.items():
            yr = ts[:4]
            targets = ["all"] + ([yr] if yr in ("2025", "2026") else [])
            for t in targets:
                for k in keys:
                    if k in rec:
                        by_year[t][str(k)].append(rec[k])
                if -1.0 in rec and 1.0 in rec:
                    by_year[t]["min_side_1pct"].append(min(rec[-1.0], rec[1.0]))
                if -0.2 in rec and 0.2 in rec:
                    by_year[t]["min_side_02pct"].append(min(rec[-0.2], rec[0.2]))
        sym_res = {"snapshots_total": len(by_ts), "by_period": {}}
        for ykey, buckets in by_year.items():
            sym_res["by_period"][ykey] = {
                "n_snapshots": len(buckets["min_side_1pct"]),
                "bid_02pct_usd": {"p05": pct(buckets["-0.2"], 0.05), "p50": pct(buckets["-0.2"], 0.50), "mean": statistics.fmean(buckets["-0.2"]) if buckets["-0.2"] else None},
                "ask_02pct_usd": {"p05": pct(buckets["0.2"], 0.05), "p50": pct(buckets["0.2"], 0.50), "mean": statistics.fmean(buckets["0.2"]) if buckets["0.2"] else None},
                "bid_1pct_usd": {"p05": pct(buckets["-1.0"], 0.05), "p50": pct(buckets["-1.0"], 0.50), "mean": statistics.fmean(buckets["-1.0"]) if buckets["-1.0"] else None},
                "ask_1pct_usd": {"p05": pct(buckets["1.0"], 0.05), "p50": pct(buckets["1.0"], 0.50), "mean": statistics.fmean(buckets["1.0"]) if buckets["1.0"] else None},
                "bid_5pct_usd": {"p05": pct(buckets["-5.0"], 0.05), "p50": pct(buckets["-5.0"], 0.50)},
                "ask_5pct_usd": {"p05": pct(buckets["5.0"], 0.05), "p50": pct(buckets["5.0"], 0.50)},
                "min_side_02pct_usd": {"p05": pct(buckets["min_side_02pct"], 0.05), "p50": pct(buckets["min_side_02pct"], 0.50), "mean": statistics.fmean(buckets["min_side_02pct"]) if buckets["min_side_02pct"] else None},
                "min_side_1pct_usd": {"p05": pct(buckets["min_side_1pct"], 0.05), "p50": pct(buckets["min_side_1pct"], 0.50), "mean": statistics.fmean(buckets["min_side_1pct"]) if buckets["min_side_1pct"] else None},
            }
        out[sym] = sym_res
    return out


def audit_metrics(path):
    data = json.loads(path.read_bytes())
    out = {}
    for sym, rows in data.items():
        ratios = [float(r["sum_taker_long_short_vol_ratio"]) for r in rows if float(r["sum_taker_long_short_vol_ratio"]) > 0]
        ois = [float(r["sum_open_interest_value"]) for r in rows if float(r["sum_open_interest_value"]) > 0]
        out[sym] = {
            "rows": len(rows),
            "first_ts": rows[0]["create_time"],
            "last_ts": rows[-1]["create_time"],
            "mean_taker_ls_vol_ratio": statistics.fmean(ratios),
            "p05_taker_ls_vol_ratio": pct(ratios, 0.05),
            "p95_taker_ls_vol_ratio": pct(ratios, 0.95),
            "mean_oi_usd": statistics.fmean(ois),
            "p05_oi_usd": pct(ois, 0.05),
        }
    return out


def audit_local_lake_and_external_probes():
    """Verify local read-only foundation lake catalogs/samples (C8, F0, F2, M3) and
    perform single bounded HTTP HEAD checks on Tardis first-of-month L2 & CFTC COT."""
    # 1) C8 manifest
    c8_man_path = ROOT / "QFOS_Research_v0.18" / "datasets" / "C8" / "manifest.json"
    c8_bytes = c8_man_path.read_bytes()
    c8_man = json.loads(c8_bytes)
    c8_info = {
        "path": "QFOS_Research_v0.18/datasets/C8/manifest.json",
        "sha256": hashlib.sha256(c8_bytes).hexdigest(),
        "lake_id": c8_man.get("lake_id"),
        "row_count": c8_man.get("rows"),
        "symbols_count": len({k.split("/")[0] for k in c8_man.get("records", {})}),
        "records_count": len(c8_man.get("records", {})),
    }

    # 2) F0 BTC Spot/Perp 15m V2 causality lag & row count (streamed read-only)
    f0_path = ROOT / "qfos_alpha_research_lab" / "automation" / "foundation" / "F0_BTC_SPOT_PERP_15M_V2" / "foundation.csv.gz"
    f0_rows = 0
    f0_lags = []
    f0_first = None
    f0_last = None
    with gzip.open(f0_path, "rt", encoding="utf-8-sig", newline="") as fp:
        rdr = csv.DictReader(fp)
        for idx, row in enumerate(rdr):
            f0_rows += 1
            if idx == 0:
                f0_first = int(row["open_time_ms"])
            f0_last = int(row["open_time_ms"])
            if idx < 25:
                f0_lags.append(int(row["available_at_ms"]) - int(row["open_time_ms"]))
    f0_info = {
        "path": "qfos_alpha_research_lab/automation/foundation/F0_BTC_SPOT_PERP_15M_V2/foundation.csv.gz",
        "rows": f0_rows,
        "first_open_utc": dt.datetime.fromtimestamp(f0_first / 1000, dt.timezone.utc).isoformat() if f0_first else None,
        "last_open_utc": dt.datetime.fromtimestamp(f0_last / 1000, dt.timezone.utc).isoformat() if f0_last else None,
        "sample_available_minus_open_ms_min_max": [min(f0_lags), max(f0_lags)] if f0_lags else None,
    }

    # 3) F2 local archive tar sample (Binance/Bybit/OKX)
    f2_tar_path = ROOT / ".qfos_v019_work" / "private_evidence" / "f2_input_stream.tar"
    with tarfile.open(f2_tar_path, "r") as tf:
        ptr = json.load(tf.extractfile("f2/latest.json"))
        raw_gz = tf.extractfile("f2/asset.json.gz").read()
    sha_ok = hashlib.sha256(raw_gz).hexdigest() == ptr["asset_sha256"]
    f2_payload = json.loads(gzip.decompress(raw_gz))
    f2_rows = f2_payload.get("rows", [])
    cross_spreads_bp = []
    for r in f2_rows:
        closes = [float(v["close"]) for v in r["venues"].values()]
        if closes and min(closes) > 0:
            cross_spreads_bp.append((max(closes) / min(closes) - 1.0) * 1e4)
    f2_tar_info = {
        "path": ".qfos_v019_work/private_evidence/f2_input_stream.tar",
        "observed_at_utc": ptr.get("observed_at_utc"),
        "asset_sha256": ptr.get("asset_sha256"),
        "sha256_verified": bool(sha_ok),
        "rows": len(f2_rows),
        "venues": sorted(f2_rows[0]["venues"].keys()) if f2_rows else [],
        "cross_venue_close_spread_bp_mean": statistics.fmean(cross_spreads_bp) if cross_spreads_bp else None,
    }

    # 4) M3_CATALOG & F2_FOUNDATION_READINESS state snapshots + R2 env availability check
    m3_cat = json.loads((ROOT / "qfos_alpha_research_lab" / "automation" / "state" / "M3_CATALOG.json").read_bytes())
    f2_rdy = json.loads((ROOT / "qfos_alpha_research_lab" / "automation" / "state" / "F2_FOUNDATION_READINESS.json").read_bytes())
    r2_keys_present = all(
        bool(os.environ.get(k))
        for k in ("QFOS_R2_ACCOUNT_ID", "QFOS_R2_ACCESS_KEY_ID", "QFOS_R2_SECRET_ACCESS_KEY", "QFOS_R2_BUCKET")
    )

    # 5) Single bounded HTTP probes for Tardis free first-of-month L2 & CFTC COT archive (no retry loop)
    ext_probes = []
    probe_targets = [
        (
            "TARDIS_L2_FIRST_OF_MONTH_SAMPLE",
            "https://datasets.tardis.dev/v1/binance-futures/incremental_book_L2/2025/09/01/BTCUSDT.csv.gz",
            "FIRST_OF_MONTH_SAMPLE_BIASED_NOT_CONTINUOUS_OOS",
        ),
        (
            "CFTC_COT_HISTORICAL_COMPRESSED",
            "https://www.cftc.gov/files/dea/history/deafut2025.zip",
            "WEEKLY_FRIDAY_1530_ET_RELEASE_LAG_VS_TUESDAY_CUTOFF",
        ),
    ]
    sess = requests.Session()
    sess.headers["User-Agent"] = "QFOS-Research-v031/1.0"
    for name, url, caveat in probe_targets:
        try:
            r = sess.head(url, timeout=8, allow_redirects=True)
            ext_probes.append({
                "id": name,
                "url": url,
                "http_status": r.status_code,
                "content_length": r.headers.get("Content-Length"),
                "status": "AVAILABLE_FREE_SAMPLE_ONLY" if r.status_code in (200, 206) else f"HTTP_{r.status_code}",
                "caveat": caveat,
            })
        except Exception as exc:
            ext_probes.append({
                "id": name,
                "url": url,
                "http_status": None,
                "status": f"PROBE_BLOCKED_{type(exc).__name__}",
                "error": str(exc)[:160],
                "caveat": caveat,
            })

    return {
        "local_lake_c8_manifest": c8_info,
        "local_lake_f0_15m_v2": f0_info,
        "local_lake_f2_tar_sample": f2_tar_info,
        "lab_state_snapshots": {
            "m3_catalog": {
                "observed_at_utc": m3_cat.get("observed_at_utc"),
                "manifest_count": m3_cat.get("manifest_count"),
                "research_eligible_manifest_count": m3_cat.get("research_eligible_manifest_count"),
            },
            "f2_foundation_readiness": {
                "observed_at_utc": f2_rdy.get("observed_at_utc"),
                "accepted_manifest_count": f2_rdy.get("accepted_manifest_count"),
                "total_history_unique_exact_aligned_bars": f2_rdy.get("total_history_unique_exact_aligned_bars"),
                "unique_exact_aligned_bars": f2_rdy.get("unique_exact_aligned_bars"),
            },
        },
        "r2_read_only_env_status": "CONFIGURED" if r2_keys_present else "OFFLINE_ENV_NOT_CONFIGURED_LOCAL_Q21_FROZEN_ARCHIVE_USED",
        "external_archive_probes_tardis_cftc": ext_probes,
    }


def main():
    raw_manifest = json.loads((OV / "RAW_DATA_MANIFEST.json").read_bytes())
    live_m3 = json.loads((OV / "LIVE_M3_DUAL_SMOKE_RECEIPT.json").read_bytes())
    q21_m3 = json.loads((OV / "M3_Q21_EXECUTION_AND_OFI_RESULTS.json").read_bytes())

    series_audits = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        series_audits[f"{sym}_spot_1h"] = audit_series_kline(HIST / f"{sym}_spot_1h.json", H_MS)
        series_audits[f"{sym}_perp_1h"] = audit_series_kline(HIST / f"{sym}_perp_1h.json", H_MS)
        series_audits[f"{sym}_mark_1h"] = audit_series_kline(HIST / f"{sym}_mark_1h.json", H_MS)
        series_audits[f"{sym}_index_1h"] = audit_series_kline(HIST / f"{sym}_index_1h.json", H_MS)
        series_audits[f"{sym}_prem_1h"] = audit_series_kline(HIST / f"{sym}_prem_1h.json", H_MS)
        series_audits[f"{sym}_perp_15m"] = audit_series_kline(HIST / f"{sym}_perp_15m.json", Q_MS)
        series_audits[f"{sym}_funding"] = audit_funding(HIST / f"{sym}_funding.json")
    for cur in ("BTC", "ETH"):
        series_audits[f"{cur}_deribit_dvol_1h"] = audit_series_kline(HIST / f"{cur}_deribit_dvol_1h.json", H_MS)

    m2_summary = summarize_bookdepth(HIST / "sampled_bookDepth_M2.json")
    metrics_summary = audit_metrics(HIST / "sampled_metrics_5m.json")
    lake_and_probes = audit_local_lake_and_external_probes()

    dq = {
        "schema": "qfos-v031-data-quality-and-capability-receipt/v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "capability_classification": {
            "M3_INCREMENTAL_MBP_EVENTS": [
                {
                    "id": "Q21_FROZEN_M3_ARCHIVE_BTCUSDT",
                    "batches": 2964,
                    "span_utc": ["2026-08-16T17:40:45Z", "2026-12-12T07:54:53Z"],
                    "clock": "causal_1s_received_at_ms_bin",
                    "pin_sha256": raw_manifest["local_verified_archives"]["q21_m3_btcusdt"]["pin_sha256"],
                },
                {
                    "id": "V031_LIVE_DUAL_M3_CAPTURE",
                    "symbols": ["BTCUSDT", "ETHUSDT"],
                    "duration_sec": live_m3["capture_duration_sec"],
                    "raw_sha256": live_m3["raw_archive_sha256"],
                    "btc_depth_updates": live_m3["symbols"]["BTCUSDT"]["depth_events_applied"],
                    "eth_depth_updates": live_m3["symbols"]["ETHUSDT"]["depth_events_applied"],
                    "btc_rx_minus_event_p50_ms": live_m3["symbols"]["BTCUSDT"]["depth_rx_minus_event_ms"]["p50"],
                    "eth_rx_minus_event_p50_ms": live_m3["symbols"]["ETHUSDT"]["depth_rx_minus_event_ms"]["p50"],
                },
            ],
            "M2_MULTI_LEVEL_SNAPSHOTS": {
                "id": "BINANCE_VISION_BOOKDEPTH_SAMPLED_66D_2025_2026",
                "dates_count": len(raw_manifest["sampled_m2_dates"]),
                "bands": ["±0.2%", "±1.0%", "±2.0%", "±3.0%", "±4.0%", "±5.0%"],
                "summary": m2_summary,
            },
            "M0_TRADES_BARS": [
                "2023-2026 Binance Spot/Perp/Mark/Index/Premium 1h & Perp 15m klines",
                "2023-2026 Binance 8h Funding settlement ledger",
                "2023-2026 Deribit BTC & ETH DVOL 1h",
                "2025-2026 Sampled 5m Binance USD-M Metrics (OI & Taker Long/Short Vol Ratio)",
                "Local TradingView export futures proxies (CME/COMEX/NYMEX)",
            ],
            "DATA_BLOCKED": {
                "binance_vision_bookticker_2025_2026": raw_manifest["binance_vision_bookticker_2025_2026_check"],
                "dukascopy_cfd_fx_bi5": raw_manifest["dukascopy_probe"],
            },
        },
        "series_integrity_audits": series_audits,
        "sampled_metrics_5m_summary": metrics_summary,
        "local_data_lake_and_external_probes": lake_and_probes,
    }
    (OV / "DATA_QUALITY_AND_CAPABILITY_RECEIPT.json").write_text(json.dumps(dq, indent=2) + "\n", encoding="utf-8")

    # Execution cost & capacity calibration without double-counting mid-spread
    # Capacity at <= 1.0 bp marginal book-walk impact using linear depth interpolation on ±0.2% band (20 bp)
    cap_table = {}
    for sym in ("BTCUSDT", "ETHUSDT"):
        s25 = m2_summary[sym]["by_period"]["2025"]
        s26 = m2_summary[sym]["by_period"]["2026"]
        sall = m2_summary[sym]["by_period"]["all"]
        # Within 20 bp (±0.2%), 1 bp slice upper bound assuming uniform/conservative density ~ 1/20 of min_side_02pct
        cap_p50_1bp_usd = (sall["min_side_02pct_usd"]["p50"] or 0.0) / 20.0
        cap_p05_1bp_usd = (sall["min_side_02pct_usd"]["p05"] or 0.0) / 20.0
        live_sym = live_m3["symbols"][sym]
        cap_table[sym] = {
            "live_m3_mean_spread_bp": live_sym["spread_bps"]["mean"],
            "live_m3_half_spread_bp": 0.5 * live_sym["spread_bps"]["mean"],
            "live_m3_top1_min_side_usd": min(live_sym["top1_bid_usd_mean"], live_sym["top1_ask_usd_mean"]),
            "live_m3_top20_min_side_usd": min(live_sym["top20_bid_usd_mean"], live_sym["top20_ask_usd_mean"]),
            "live_m3_depth_walk_slippage_from_top_bp": live_sym["depth_walk_slippage_from_top_bp"],
            "m2_2025_min_side_02pct_p50_usd": s25["min_side_02pct_usd"]["p50"],
            "m2_2026_min_side_02pct_p50_usd": s26["min_side_02pct_usd"]["p50"],
            "m2_2026_min_side_02pct_p05_usd": s26["min_side_02pct_usd"]["p05"],
            "m2_1bp_impact_capacity_p50_usd": cap_p50_1bp_usd,
            "m2_1bp_impact_capacity_p05_stress_usd": cap_p05_1bp_usd,
        }

    # Include Q21 44-day BTC M3 quote vs bar open summary
    b1 = q21_m3["experiment_b1_ny_session_quotes"]
    b2 = q21_m3["experiment_b2_ofi_fs09_mm"]
    b2_eval_horizons = b2["evaluation_2026_10_16_to_12_11"]["horizons"]

    ec = {
        "schema": "qfos-v031-execution-cost-and-capacity/v1",
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "non_double_counted_cost_equation": {
            "formula": "total_round_turn_cost_bp = 2 * venue_fee_bp + (half_spread_entry_bp + half_spread_exit_bp) + (walk_impact_entry_bp(Q) + walk_impact_exit_bp(Q)) + arrival_delay_bp(dt) + settled_funding_bp",
            "bar_open_proxy_justification": "Bar-open mid/last avoids synthetic half-spread double-counting on top of conservative 5bp/side taker fee when empirically BBO half-spread is ~0.007 bp (BTC) to ~0.035 bp (ETH), i.e., <0.14% of a 5bp taker fee.",
            "quote_stress_multiplier_under_p05_book": "In p05 thin-book regimes (±0.2% min-side depth drops 55-77x vs p50: BTC $39.70M->$721.6k, ETH $18.23M->$237.0k), large orders ($100k-$1M) incur depth walk outside top-20, whereas small research sizes ($1k-$10k) stay within <0.02 bp of BBO.",
        },
        "venue_fee_benchmarks_per_side_bp": {
            "usdm_perp_vip0_taker_default": 5.0,
            "usdm_perp_maker_rebate_tier": 0.0,
            "usdm_perp_aggressive_stress": 10.0,
            "spot_standard_taker": 10.0,
            "spot_bnb_or_institutional_taker": 7.5,
            "spot_perp_combined_two_leg_per_entry_bp": 15.0,
        },
        "q21_btc_m3_session_comparison": {
            "ny_weekdays_covered": b1["total_ny_weekdays_checked"],
            "ny_clock_spread_bp_10_to_12": {k: v["mean_spread_bp"] for k, v in b1["quote_profile_by_ny_clock"].items()},
            "bar_open_vs_m3_bbo_diff_range_pp": [
                min(r["bbo_minus_bar_5bp_pp"] for r in b1["bar_vs_causal_m3_bbo_comparisons"]),
                max(r["bbo_minus_bar_5bp_pp"] for r in b1["bar_vs_causal_m3_bbo_comparisons"]),
            ],
            "note": "Exact Q21 M3 BBO fills differed from bar-open fills by -0.049 pp to +0.017 pp cumulative over 15-44 trades.",
        },
        "q21_btc_m3_ofi_vs_fee_breakeven": b2_eval_horizons,
        "q21_btc_m3_fs09_eval": b2["evaluation_2026_10_16_to_12_11"]["fs09_resiliency"],
        "q21_btc_m3_inventory_mm_eval": b2["evaluation_2026_10_16_to_12_11"]["inventory_mm_diagnostic"],
        "asset_depth_and_capacity": cap_table,
        "strategy_horizon_cost_survival": {
            "hft_ofi_5s": {"gross_bbo_0bp_per_trade_bp": b2_eval_horizons["5s"]["ofi_l1"]["exec_bbo_0bp_mean_bp"], "breakeven_fee_per_side_bp": 0.052, "verdict": "UNTRADABLE_AT_TAKER_FEES"},
            "intraday_session_2h": {"typical_gross_per_active_trade_bp": "15-35 bp when surge-filtered", "breakeven_fee_per_side_bp": "7.5-17.5 bp", "capacity_p05_usd": min(cap_table["BTCUSDT"]["m2_1bp_impact_capacity_p05_stress_usd"], cap_table["ETHUSDT"]["m2_1bp_impact_capacity_p05_stress_usd"])},
            "spot_perp_carry_multiweek": {"round_turn_two_leg_fee_bp": 30.0, "required_annualized_funding_to_breakeven_30d_pct": 3.65, "empirical_hurdle_pct": 10.0},
        },
    }
    (OV / "EXECUTION_COST_AND_CAPACITY.json").write_text(json.dumps(ec, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": "OK",
        "series_audited": len(series_audits),
        "m2_btc_1bp_cap_p50_usd": cap_table["BTCUSDT"]["m2_1bp_impact_capacity_p50_usd"],
        "m2_eth_1bp_cap_p50_usd": cap_table["ETHUSDT"]["m2_1bp_impact_capacity_p50_usd"],
    }, indent=2))


if __name__ == "__main__":
    main()
