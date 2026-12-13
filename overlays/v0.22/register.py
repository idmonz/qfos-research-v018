from boot import *
from sources import specification


def main():
    check(load("Q22_ACCOUNTING_PARITY.json")["status"] == "PASS", "P2")
    s = sha("STRATEGY_SOURCE_LOCK.json")
    p = load("Q22_SOURCE_LOCK.json")
    ds = dict(
        C8=dict(
            universe="C8 frozen: BTC ETH SOL BNB XRP ADA DOGE LINK, linear USDT. Not a reconstructed PIT listing universe.",
            observed="2024-01-01 through terminal 2026-12-01 UTC",
            n=1065,
            sizing="frozen weights lag1; post-cost target × NAV / open; full net at portfolio level, no rounding",
            clock="prior 20 completed close returns strictly ending before signal-day open, then one daily bar delay; fills open to open; terminal flatten",
            cost="10/20/40 bp round trip split evenly, no separate slippage, 1k/10k USDT x 0/5/10 per month once at first evaluation open. Primary 10bp 10k zero. No yield.",
            funding="C8 actual rate times settlement mark, (open,next] on actual inventory",
            risk="60d original ex ante 6% forecast, gross <=1; report entry covariance separately, no hindsight scaling",
            gross_net="sum abs and signed weights",
        ),
        S6=dict(
            universe="frozen BTC ETH BNB ADA XRP DOT USDT spot, static selection, 2021-10-01 warmup, revised native metadata not historically certified",
            observed="2022-01-01 through 2024-12-31 UTC",
            n=1096,
            sizing="v13 and v14 unmodified, fixed 1000 USDT historical native filters, no leverage, 5 monthly once",
            clock="completed D to D+2 opening per frozen contracts; preserve native lag, min/lot, terminal dust",
            cost="10 fee + 2 adverse bp per side, original FEE2/FEE3 and LAG1 vs primary for sensitivity; fixed target opex diagnostics only; no linear rescale of native lots",
            funding="none",
            risk="v13 C_GROSS and C_RISK, v14 GROSS_CONTROL and RISK_CONTROL per stored recipes",
            gross_net="long only gross=net",
        ),
        A2=dict(
            universe="BTCUSDT and ETHUSDT immutable daily spot archives separately",
            observed="2023-01-01 to 2024-12-31 inclusive UTC, warmup from 2022, calibration Aug 1-Dec 31 2022 excluding terminal",
            n=731,
            sizing="1 or 0 post-fee fraction, comparator constant pre-evaluation mean exposure. Last open flat. No pooling",
            clock="close index i-2 -> open i, last row terminal, one initial NAV and daily returns as original #123",
            cost="primary 10+5 and stress 20+10 bp fee plus adverse per side; original monthly 5 external; 1000/10000 x 0/5/10 monthly full factorial versus past-match",
            funding="none",
            risk="same gross & risk per day identical to tested single asset by construction; calibration match primary, same-window retrospective only",
            gross_net="long only gross=net",
        ),
    )
    arms = [
        ("U00", "C8", "EQ1", "frozen", "parity", None),
        ("U01", "C8", "EQ2", "EQ1", "parity+descriptive control", None),
        (
            "U02",
            "C8",
            "cross venue carry",
            "EQ1",
            "carry",
            "missing synchronous legs, settlement, FX and collateral. NO_TRADE",
        ),
        (
            "U03A",
            "A2",
            "Acceleration Shifts default",
            "past matched constant spot",
            "trend",
            None,
        ),
        ("U03B", "S6", "VWB", "GROSS_CONTROL", "trend", None),
        ("U04", "C8", "Hourly Consensus", "EQ1", "execution", "paired coverage 0/38"),
        ("U05", "S6", "W1", "C_GROSS", "trend", None),
        (
            "U06",
            "C8",
            "Reference Price Residual",
            "EQ1",
            "state",
            "T0 only. no prior label and direction freeze",
        ),
        (
            "U07",
            "C8",
            "M3 liquidity",
            "EQ1",
            "micro",
            "10 consecutive weeks <12. STATE_TEST_BLOCKED",
        ),
        (
            "U08F",
            "C8",
            "Funding/Basis",
            "EQ1",
            "exposure",
            "registration only, no effective observation and settlement receipts",
        ),
        (
            "U08V",
            "C8",
            "EQ1 w reduced by min(1,0.06/annualized20d forecast sd of lagged weight vector); zero volatility => unchanged. Does the short-window overlay increase mean return after costs?",
            "EQ1",
            "risk",
            None,
        ),
        (
            "U09",
            "C8",
            "combined risk budget",
            "EQ1",
            "integration",
            "no additional aligned eligible sleeves and independent selection window",
        ),
        (
            "U10",
            "C8",
            "hedged portfolio",
            "U09",
            "hedge",
            "U09 unavailable; hedge timing incomplete",
        ),
    ]
    stats = dict(
        family="Q22-HIST-5",
        primary=["U03A.BTC", "U03A.ETH", "U03B", "U05", "U08V"],
        endpoint="paired arithmetic daily net return difference annualized x365, report CAGR separately",
        method="paired circular moving-block bootstrap; 19999 centered draws; two-sided plus one, percentile interval, primary 14d sensitivity 7d/28d; Holm across 5, missing slots reserved p=1 for correction only",
        seed="22001213 + block length, NumPy default_rng, same paired calendar when aligned",
        power="80% MDE normal approximation using bootstrap SE, two sided Bonferroni .05/5, report nominal power at 0.5pp; dependence/selection unknown",
        success="positive mean, corrected p<.05, all intervals positive and largest-month deletion remains positive, primary result survives upper cost. consumed in all cases, no promotion",
        stop="parity failure, missing time/cost, nonpositive NAV, unverified causal signal or ledger mismatch blocks affected path. TV certification unavailable; original Python ports only. C8 risk-neutral and equal gross controls use smaller lagged daily exposure of pair. No tuning.",
    )
    if (D / "Q22_PREREGISTRATION.json").exists():
        return
    reg = []
    for uid, group, name, com, fam, reason in arms:
        reg.append(
            dict(
                hypothesis_id=uid,
                family_id=fam,
                parent_run_id=q21,
                baseline=com,
                candidate=name,
                source_hashes=[sha("Q22_SOURCE_LOCK.json"), s, sha("account.py")],
                consumed=True,
                protected=False,
                selection_grid="only listed variants; no ranking",
                universe_and_terms=ds[group],
                multiplicity_family=stats["family"],
                falsification=stats["stop"],
                command="python -B evaluate.py" if not reason else None,
                blocked=reason,
            )
        )
    rec = dict(
        at=utc(),
        family=stats,
        terms=ds,
        arms=reg,
        source_contracts=[specification(i)["sha256"] for i in (0, 1)],
        P2=sha("PARITY_PREREG.json"),
        reconciliation="lag0 confirm known reference numbers separately, not a new trial",
        nulls="global tests, DSR, PBO, independent bets unknown",
        no_new_holdout=True,
        authority=AUTH,
    )
    once("Q22_PREREGISTRATION.json", rec)
    put(
        "Q22_PREREGISTRATION.sha256",
        sha("Q22_PREREGISTRATION.json") + "  Q22_PREREGISTRATION.json\n",
    )


if __name__ == "__main__":
    main()
