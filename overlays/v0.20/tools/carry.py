"""Separate venue collateral. Candle diagnostic, not executable returns."""

from shared import *
import numpy as np, pandas as pd
from c12_portfolio import stats, hac, holm


def align(d, data):
    pairs = {}
    for r in load(P / "source_manifest.json")["coinbase"]:
        f = d / r["file"]
        check(sha(f) == r["sha256"], "Coinbase hash")
        m = pairs.setdefault(r["name"], {})
        for t, low, high, op, cl, vol in load(f):
            check(
                t * 1000 not in m and 0 < low <= op <= high and vol > 0,
                "Coinbase candle",
            )
            m[t * 1000] = op
    ts = [x[0] for x in data["BTCUSDT"]["perp"]]
    check(
        all(set(v) == set(ts) for v in pairs.values()), "complete spot and FX coverage"
    )
    return np.array([pairs["BTC-USD"][t] / pairs["USDT-USD"][t] for t in ts]), ts


def run(d, out):
    data, (_, O, F, _, st, *_) = inputs()
    spot, ts = align(d, data)
    perp = O[:, 0]
    fund = F[:, 0]
    spread = 0.5 * (np.diff(spot) / spot[:-1] - np.diff(perp) / perp[:-1])
    rows = []
    for bp in (0, 10, 20, 40):
        fee = bp / 20000
        A = Z = 5000.0
        q = 0.0
        ledger = []
        for i in range(st, len(perp) - 1):
            sig = spread[i - 61 : i - 1].std(ddof=1) * np.sqrt(365)
            g = min(0.4, 0.06 / max(sig, 1e-12))
            nav = A + Z
            s, p = spot[i], perp[i]
            total = s + p
            post = nav
            for _ in range(20):
                post = nav - fee * abs(g * post / total - q) * total
            x = g * post / total
            delta = abs(x - q)
            end = i == len(perp) - 2
            sc = fee * (delta * s + end * x * spot[i + 1])
            pc = fee * (delta * p + end * x * perp[i + 1])
            cash = A - fee * delta * s - x * s
            reserve = Z - fee * delta * p - x * p
            check(min(cash, reserve) >= 0 and g * sig <= 0.06 + 1e-10, "venue reserve")
            spotp = x * (spot[i + 1] - s)
            shortp = -x * (perp[i + 1] - p)
            funding = x * fund[i]
            A += spotp - sc
            Z += shortp + funding - pc
            check(
                min(A, Z) > 0
                and abs(A + Z - nav - spotp - shortp - funding + sc + pc) < 1e-8,
                "venue NAV",
            )
            turn = (delta * total + end * x * (spot[i + 1] + perp[i + 1])) / nav
            ledger.append(
                [
                    A + Z,
                    (A + Z) / nav - 1,
                    spotp + shortp,
                    funding,
                    fee * delta * total,
                    sc + pc - fee * delta * total,
                    g,
                    g * sig,
                    turn,
                    A,
                    Z,
                    cash,
                    reserve,
                    x,
                    spotp,
                    shortp,
                    sc,
                    pc,
                    ts[i],
                ]
            )
            q = x
        a = np.array(ledger)
        np.save(d / f"carry_{bp}.npy", a)
        est, lo, hi, pval = hac(a[:, 1])
        m = stats(a)
        rows.append(
            dict(
                bp=bp,
                **m,
                min_spot_cash=min(a[:, 11]),
                min_perp_excess=min(a[:, 12]),
                spot_price=a[:, 14].sum(),
                short_price=a[:, 15].sum(),
                annual_pp=est,
                lo=lo,
                hi=hi,
                p=pval,
                extra10_each_side_CAGR=100
                * (np.prod(1 + a[:, 1] - 0.001 * a[:, 8]) ** (365 / len(a)) - 1),
                haircut_final=a[-1, 0] - 0.02 * a[-1, 10],
                venue_default_final=a[-1, 9],
                tail_loss=-np.sort(a[:, 1])[:54].mean(),
            )
        )
    df = pd.DataFrame(rows)
    df["holm"] = holm(df.p.to_numpy())
    df.to_csv(out / "carry.csv", index=False)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
