#!/usr/bin/env python3
"""Complete Provenance, Formula Equivalence & Causality Audit of all 21 User Pine Originals.
Never copies or redistributes raw .ps source code into Git; writes catalog metadata only."""

import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[4]
PINE_DIR = ROOT / ".qfos_v031_cache" / "pine_handoff_21" / "pine_originals"
MANIFEST = ROOT / ".qfos_v031_cache" / "pine_handoff_21" / "PINE_SOURCE_MANIFEST.json"
OUT_PATH = pathlib.Path(__file__).resolve().parent / "PINE_PROVENANCE_AND_CAUSALITY_CATALOG.json"

SPECS = {
    "01-Price-Memory-Trend.ps": {
        "family": "trend_adaptive_ema",
        "role": "SIGNAL_OR_OVERLAY",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Exact algebra: m1 = m_{t-1} + s*(p_t - m_{t-1}); m_t = d*m1 + (1-d)*p_t => m_t = d*(1-s)*m_{t-1} + (1 - d*(1-s))*p_t. With defaults memoryStrength=0.12, memoryDecay=0.96, equals single EMA with alpha = 1 - 0.96*0.88 = 0.1552 (N_eq = 11.887), plus EMA(|p - m|, 34) * 1.6 hysteresis bands.",
        "repaint_hazards": ["None on bar close; barstate.islast used only for HUD table."],
        "ablation_group": "Q40-PINE-MEMORY-KERNEL-ABLATION-P1",
    },
    "02-AI-Predictive-Flow.ps": {
        "family": "knn_pattern_oscillator",
        "role": "SIGNAL_EXPERIMENTAL",
        "causal_status": "CAUSAL_CONFIRMED_WITH_NORMALIZATION_BUG",
        "math_equivalence": "Rolling memory matrix (mem=500, len=10) storing 4 normalized features and ahead=2 log-base target y = log(ema14[0]/ema14[2]); kNN weights w_i = 1 - d_i/sum(d) sum to (k-1) instead of 1.0, amplifying oscillator scale by (k-1).",
        "repaint_hazards": ["barstate.isconfirmed guards mutation; unnormalized kNN weights distort magnitude."],
        "ablation_group": "CATALOG_AUDITED_BUG_IDENTIFIED",
    },
    "03-Acceleration-Shifts.ps": {
        "family": "second_derivative_momentum",
        "role": "SIGNAL",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Normalized price velocity/acceleration relative to SMA/EMA(50) trend filter with threshold=2.5 and pyramiding flags.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "FS07_CATALOG_CANDIDATE",
    },
    "04-Volatility-Aggregation-Model.ps": {
        "family": "volatility_regime_envelope",
        "role": "RISK_FILTER_OR_BANDS",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Aggregated multi-horizon volatility envelope with 2018-01-01 start-date gate.",
        "repaint_hazards": ["None on bar close; barstate.isfirst initializes buffers."],
        "ablation_group": "VOLATILITY_OVERLAY",
    },
    "05-Universal-Z-Score-Valuation.ps": {
        "family": "zscore_mean_reversion",
        "role": "SIGNAL",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Composite Z-score across price/oscillator series over lookback=100; equivalent to standardized multi-oscillator mean-reversion score.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "Q40-PINE-HAZARD-REV-P1 (simple Z-score baseline)",
    },
    "06-SuperTrend-Cluster-.ps": {
        "family": "supertrend_ensemble",
        "role": "REGIME_FILTER_OR_EXIT",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Weighted consensus vote across 5 ATR-SuperTrend parameterizations.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "FS07_CATALOG_CANDIDATE",
    },
    "07-Volatility-Adjusted-Trail.ps": {
        "family": "volatility_adaptive_trailing_stop",
        "role": "EXIT_TRAIL",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "EMA(8) +/- dynMult * ATR(14) where dynMult = clamp(baseMult * (ATR/SMA(ATR))^sensExp * (1 + persGain*|EMA(sign(slope))|)), forming a state-ratcheting trailing stop.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "Q40-PINE-MEMORY-KERNEL-ABLATION-P1",
    },
    "08-Quantum-Divergence-Oscillator.ps": {
        "family": "multi_tf_pivot_divergence",
        "role": "NON_CAUSAL_VISUAL_WARNING",
        "causal_status": "REPAINT_RISK_PIVOT_BACKDATE_AND_HTF",
        "math_equivalence": "Composite oscillator + ta.pivotlow/ta.pivothigh divergence detection + request.security(60/240/D).",
        "repaint_hazards": [
            "ta.pivothigh/pivotlow confirms only i_bullRight/i_bearRight bars AFTER the pivot, backdating plotted lines/labels onto historical bars.",
            "request.security HTF calls require explicit [1] + lookahead_off for strict realtime bar-close parity."
        ],
        "ablation_group": "EXCLUDED_FROM_DIRECT_SIGNALS_WITHOUT_DELAY_SHIFT",
    },
    "09-Fusion-Trend-Reversion-System.ps": {
        "family": "hybrid_trend_reversion",
        "role": "SIGNAL",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Blends trend filter with extreme mean-reversion trigger.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "FS02_FS04_COMPARISON",
    },
    "10-Z-Trend-Bands.ps": {
        "family": "zscore_trend_bands",
        "role": "SIGNAL_OR_BANDS",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Trend-conditioned Z-score breakout/reversion bands.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "Q40-PINE-HAZARD-REV-P1",
    },
    "11-Z-Score-Flow.ps": {
        "family": "zscore_flow_oscillator",
        "role": "SIGNAL",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Z-scored smoothed price/volume flow oscillator.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "FLOW_PROXY_CATALOG",
    },
    "12-Liquidity-Structure-Order-Flow_LIQ_RC2.ps": {
        "family": "ltf_volume_and_oi_proxy_zones",
        "role": "ORDER_FLOW_PROXY_WARNING",
        "causal_status": "PROXY_ONLY_AND_LTF_HIST_REALTIME_ASYMMETRY",
        "math_equivalence": "Uses request.security_lower_tf candle-direction volume/OI proxy to label 'order flow' zones; not true L2/L3 MBP OFI.",
        "repaint_hazards": [
            "Candle-sign volume is an M0 bar proxy, not signed exchange trades or L2 order book events.",
            "Historical LTF array stride vs realtime intrabar updates can diverge across barstate.isrealtime."
        ],
        "ablation_group": "Q40-PINE-FLOW-PROXY-VS-REAL-P1",
    },
    "13-Supply-Demand-Cumulative-Volume-Delta-Flow.ps": {
        "family": "candle_sign_cvd_zones",
        "role": "ORDER_FLOW_PROXY",
        "causal_status": "CAUSAL_BAR_CLOSE_BUT_CANDLE_PROXY",
        "math_equivalence": "Breakout candle body >= momMult*ATR(14); zone CVD computed from close>open ? volume : close<open ? -volume : 0 (pure OHLCV sign proxy, zero tick/taker data).",
        "repaint_hazards": ["Polylines redraw dynamically on historical bars back to zone birth; candle-sign delta != true taker CVD."],
        "ablation_group": "Q40-PINE-FLOW-PROXY-VS-REAL-P1",
    },
    "14-Dynamic-Z-Score-Divergence.ps": {
        "family": "zscore_pivot_divergence",
        "role": "NON_CAUSAL_VISUAL_WARNING",
        "causal_status": "REPAINT_RISK_PIVOT_BACKDATE",
        "math_equivalence": "ta.pivotlow / ta.pivothigh on dynamic Z-score line.",
        "repaint_hazards": ["Pivot detection lags by lookbackRight bars; visual markers are backdated to pivot bar."],
        "ablation_group": "EXCLUDED_WITHOUT_LOOKBACK_RIGHT_SHIFT",
    },
    "15-Volume-Weighted-Bands.ps": {
        "family": "vwap_band_deviation",
        "role": "SIGNAL_OR_BANDS",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "24-bar volume-weighted moving average +/- 1.0*ATR smoothed bands.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "FS05_FS06_BASELINE",
    },
    "16-CVD-Profiles-.ps": {
        "family": "ltf_cvd_profile",
        "role": "ORDER_FLOW_PROXY_WARNING",
        "causal_status": "LOOKAHEAD_ON_DAY_BOUNDARY_AND_CANDLE_PROXY",
        "math_equivalence": "Aggregates lower-timeframe candle-direction volume into price buckets; uses request.security('1D', [last_bar_time, time_close], lookahead=barmerge.lookahead_on) for daily session anchors.",
        "repaint_hazards": [
            "Explicit lookahead = barmerge.lookahead_on on 1D [last_bar_time, time_close]!",
            "Uses LTF bar direction rather than true trade aggressor flags."
        ],
        "ablation_group": "Q40-PINE-FLOW-PROXY-VS-REAL-P1",
    },
    "17-Volatility-Weighted-Cloud.ps": {
        "family": "volatility_weighted_ma_cloud",
        "role": "REGIME_FILTER",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Volatility-weighted moving average cloud.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "VOLATILITY_OVERLAY",
    },
    "18-Dynamic-Z-Score-Deviation.ps": {
        "family": "zscore_deviation_reversion",
        "role": "SIGNAL",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "ALMA+ZLMA combo MA + RSI(14) Z-score deviation (|z_price|>2.0, |z_rsi|>threshold, confirmation close > close[1]).",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "Q40-PINE-HAZARD-REV-P1",
    },
    "19-Time-Based-Reversion.ps": {
        "family": "duration_hazard_reversion",
        "role": "SIGNAL",
        "causal_status": "CAUSAL_BAR_CLOSE",
        "math_equivalence": "Counts consecutive bars close > MA(50) (streakUp) and close < MA(50) (streakDown); compares to rolling SMA(streak + 1, 50). Extreme hazard when streak > 2.0 * streakAvg; Safe Uptrend/Downtrend transition when returning to neutral.",
        "repaint_hazards": ["None on bar close."],
        "ablation_group": "Q40-PINE-HAZARD-REV-P1",
    },
    "20-ML-Kernel-Regression.ps": {
        "family": "causal_nadaraya_watson_kernel",
        "role": "SMOOTHER_AND_BREAKOUT_BANDS",
        "causal_status": "CAUSAL_BACKWARD_SMOOTHER_NOT_FORECAST",
        "math_equivalence": "Backward-only Gaussian Nadaraya-Watson smoother sum_{i=0}^{L-1} exp(-i^2/(2h^2))*close[i] / sum K(i) with adaptive ATR bandwidth, EMA residual bands, and state hysteresis. Smooths past closes rather than forecasting future returns.",
        "repaint_hazards": ["barstate.isconfirmed guards state; strictly causal backward kernel (not centered non-causal Watson!)."],
        "ablation_group": "Q40-PINE-MEMORY-KERNEL-ABLATION-P1",
    },
    "21-Open-Interest-Footprint.ps": {
        "family": "ltf_oi_delta_footprint",
        "role": "ORDER_FLOW_PROXY_WARNING",
        "causal_status": "NON_IDENTIFIED_OI_DIRECTION_AND_NESTED_SECURITY",
        "math_equivalence": "Requests lower-timeframe OI change and assigns direction from candle close-close[1]; OI delta cannot identify buyer vs seller aggressor or open-vs-close mix without trader-level books.",
        "repaint_hazards": [
            "Nested request.security inside request.security_lower_tf.",
            "OI change signed by price move is not causal order flow."
        ],
        "ablation_group": "FLOW_PROXY_CATALOG",
    },
}


def main():
    man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    catalog = []
    for row in man["files"]:
        name = row["name"]
        p = PINE_DIR / name
        raw = p.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        assert sha == row["sha256"], f"SHA mismatch on {name}"
        txt = raw.decode("utf-8", errors="replace")
        lines = txt.splitlines()
        spec = SPECS[name]
        catalog.append({
            "name": name,
            "bytes": len(raw),
            "sha256": sha,
            "lines": len(lines),
            "pine_version": next((l.strip() for l in lines if l.strip().startswith("//@version")), "unknown"),
            "is_indicator_only": "indicator(" in txt and "strategy(" not in txt,
            "imports": [l.strip() for l in lines if l.strip().startswith("import ")],
            **spec,
        })

    out = {
        "schema": "qfos-v031-pine-provenance-catalog/v1",
        "source_zip_sha256": "c0e42ae953db4a17f23baac97b70055c603a3da8a629c691894707154727023a",
        "verified_count": len(catalog),
        "all_indicators_not_strategies": all(c["is_indicator_only"] for c in catalog),
        "platform_parity_note": "Python/JS ports verify internal mathematical equivalence only; exact TradingView platform runtime parity requires TradingView chart bar exports.",
        "catalog": catalog,
    }
    OUT_PATH.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Cataloged {len(catalog)}/21 Pine scripts -> {OUT_PATH.name}")


if __name__ == "__main__":
    main()
