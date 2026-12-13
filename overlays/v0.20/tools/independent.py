"""Independent post-run audit. No role in eligibility or selection."""

from shared import *
from itertools import combinations
from scipy.stats import rankdata
import numpy as np, pandas as pd


def overfit(r):
    groups = np.array_split(np.arange(len(r)), 10)
    ranks = []

    def ratio(a):
        return a.mean(0) / a.std(axis=0, ddof=1)

    for train in combinations(range(10), 5):
        mask = np.zeros(len(r), bool)
        mask[np.concatenate([groups[i] for i in train])] = 1
        best = np.argmax(ratio(r[mask]))
        ranks.append(rankdata(ratio(r[~mask]))[best] / (1 + r.shape[1]))
    return np.mean(np.array(ranks) <= 0.5)


def independently(w, a, O, F, fee):
    # Bracket the post-trade equity root; cash accounting independently accumulated.
    nav = np.full(len(w), 1e4)
    q = np.zeros_like(w[:, 0])
    maximum = np.zeros(9)
    for j, (px, nxt, fc) in enumerate(zip(O, O[1:], F)):
        target = w[:, j]
        mv = q * px
        lo = 0.9 * nav
        hi = nav
        if fee:
            for _ in range(45):
                mid = (lo + hi) / 2
                low = mid + fee * abs(mid[:, None] * target - mv).sum(1) < nav
                lo = np.where(low, mid, lo)
                hi = np.where(low, hi, mid)
        new = target * hi[:, None] / px
        turn = abs((new - q) * px).sum(1)
        exit = abs(new * nxt).sum(1) if j == len(F) - 1 else np.zeros(len(w))
        pnl = (new * (nxt - px)).sum(1)
        fund = -(new * fc).sum(1)
        after = nav + pnl + fund - fee * (turn + exit)
        rows = np.c_[
            after,
            after / nav - 1,
            pnl,
            fund,
            turn * fee,
            exit * fee,
            abs(target).sum(1),
            a[:, j, 7],
            (turn + exit) / nav,
        ]
        maximum = np.maximum(maximum, np.max(abs(a[:, j] - rows), axis=0))
        nav = after
        q = new
    check(maximum.max() < 1e-7 and maximum[1] < 1e-12, "cash replay")
    return maximum


def run(d, out):
    data, (W, O, F, S, st, *_) = inputs()
    cfg = load(P / "design.json")["daily"]
    # Compute BTC funding independently using explicit endpoint inclusion.
    btc = data["BTCUSDT"]
    ts = np.array([k[0] for k in btc["perp"]])
    events = np.array(
        [[t, r * m] for t, r, m in btc["f"] if t > ts[st] and t <= ts[-1]]
    )
    g = np.array(
        [
            events[(events[:, 0] > l) & (events[:, 0] <= r), 1].sum()
            for l, r in zip(ts[st:], ts[st + 1 :])
        ]
    )
    check(np.max(abs(g - F[st:, 0])) < 1e-10, "BTC interval")
    report = []
    for bp, lag in cfg["cases"]:
        case = f"{bp}bp_lag{lag}"
        p = np.load(d / f"daily_{case}.npz", allow_pickle=False)
        w = np.concatenate([p["weights"], p["matched_weights"]])
        a = np.concatenate([p["raw"], p["matched"]])
        v = np.sqrt(
            365 * np.einsum("bti,tij,btj->bt", w, S[st - lag : len(O) - 1 - lag], w)
        )
        check(abs(v - a[:, :, 7]).max() < 1e-10 and v.max() < 0.0600000001, "forecast")
        errors = independently(w, a, O[st:], F[st:], bp / 20000)
        mask = np.isin(p["names"], cfg["candidates"])
        r = p["raw"][mask, :, 1].T
        report.append(
            dict(
                case=case,
                paths=len(w),
                days=len(v[0]),
                max_NAV=errors[0],
                max_return=errors[1],
                max_ledger_field=errors.max(),
                max_risk_error=abs(v - a[:, :, 7]).max(),
                local_CSCV_PBO_including_ties=overfit(r),
            )
        )
    for bp in [0, 10, 20, 40]:
        a = np.load(d / f"carry_{bp}.npy")
        check(
            abs(
                np.cumsum(a[:, 13] * g + a[:, 14] + a[:, 15] - a[:, 16] - a[:, 17])
                + 10000
                - a[:, 0]
            ).max()
            < 1e-7,
            "two venue accounting",
        )
    dump(
        out / "independent.json",
        dict(
            daily=report,
            carry_paths=4,
            CSCV="Post hoc, 7 fixed candidate return paths, 10 chronological blocks, 252 symmetric partitions per case, median ties adverse; noncausal diagnostic only. No global PBO or DSR claim.",
        ),
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
