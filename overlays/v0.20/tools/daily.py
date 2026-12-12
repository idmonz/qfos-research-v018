"""Historical policy laboratory. No external portfolio writes."""

from shared import *
from optimizer import solve, shrink, confidence
import pandas as pd, numpy as np, gzip
from c12_portfolio import cap, risk, stats, match, replay, hac, holm
from micro import blocks


def action(target, cur, policy):
    same = target * cur > 0
    inside = same & (abs(target - cur) <= 0.005)
    if policy == "PARTIAL":
        return (target + cur) / 2, np.zeros_like(same)
    w = target.copy()
    if policy == "EDGE":
        w = np.where(same & ~inside, target + 0.005 * np.sign(cur - target), target)
    return w, inside


def policy_path(w, O, F, S, bp, policy):
    q = np.zeros(O.shape[1])
    nav = 10000
    fee = bp / 20000
    path = []
    for x, px, nxt, fc, cov in zip(w, O[:-1], O[1:], F, S, strict=True):
        y, keep = action(x, q * px / nav, policy)
        post = nav
        for _ in range(20):
            new = np.where(keep, q, y * post / px)
            post = nav - fee * abs((new - q) * px).sum()
        a = np.where(keep, q, y * post / px) * px / post
        if abs(a).sum() > 1 + 1e-12 or risk(a, cov) > 0.06 + 1e-12:
            a = cap(a, cov)
            post = nav
            for _ in range(20):
                post = nav - fee * abs(a * post - q * px).sum()
        path.append(a)
        q = a * post / px
        nav = post + q @ (nxt - px - fc)
    return np.array(path)


def factor(y, X):
    X = np.column_stack([np.ones(len(y)), X])
    h = np.linalg.pinv(X.T @ X)
    b = h @ X.T @ y
    v = (y - X @ b) * (X @ h[:, 0])
    s = v @ v + 2 * sum((1 - j / 15) * (v[j:] @ v[:-j]) for j in range(1, 15))
    return dict(
        alpha_pp=b[0] * 36500,
        alpha_half95_pp=1.96 * np.sqrt(max(0, s)) * 36500,
        beta_btc=b[1],
        beta_alt_minus_btc=b[2],
    )


def describe(a, dates, X):
    r = a[:, 1]
    m = stats(a)
    return m | dict(
        sortino=r.mean()
        * np.sqrt(365)
        / max(1e-30, np.sqrt(np.mean(np.minimum(0, r) ** 2))),
        ES05_loss=-np.sort(r)[: int(np.ceil(len(r) * 0.05))].mean(),
        p05=np.quantile(r, 0.05),
        p50=np.median(r),
        p95=np.quantile(r, 0.95),
        worst=r.min(),
        max_gross=a[:, 6].max(),
        peak_forecast=a[:, 7].max(),
        idle_capital=1 - a[:, 6].mean(),
        post180_annual_pp=r[180:].mean() * 36500,
        **{
            "net_" + str(y): 100 * (np.prod(1 + r[dates.year == y]) - 1)
            for y in [2024, 2025, 2026]
        },
        **factor(r, X),
    )


def reconstruct(a, O):
    prev = np.r_[10000, a[:-1, 0]]
    return a[:, 9:] * O[:-1] / (prev - a[:, 4])[:, None]


def compare(case, name, ref, mode, a, b, dates, rng):
    diff = a[:, 1] - b[:, 1]
    e, l, h, p = hac(diff)
    low, high, _ = blocks(diff, 14, rng)
    return dict(
        case=case,
        model=name,
        ref=ref,
        mode=mode,
        cagr=stats(a)["cagr"],
        ref_cagr=stats(b)["cagr"],
        delta_pp=stats(a)["cagr"] - stats(b)["cagr"],
        annual_pp=e,
        lo=l,
        hi=h,
        p=p,
        block_lo=low * 36500,
        block_hi=high * 36500,
        gross=a[:, 6].mean(),
        ref_gross=b[:, 6].mean(),
        forecast=a[:, 7].mean(),
        ref_forecast=b[:, 7].mean(),
        saved_fees=b[:, 4:6].sum() - a[:, 4:6].sum(),
        price_fund_delta=a[:, 2:4].sum() - b[:, 2:4].sum(),
        annual_wins=sum(
            int(diff[dates.year == y].mean() > 0) for y in [2024, 2025, 2026]
        ),
    )


def multi(w, O, F, S, bp):
    # C12 vectorized fixed-point ledger, input is already delayed.
    W = np.array(w)
    a = replay(
        np.pad(W, ((0, 0), (1, 1), (0, 0))),
        np.vstack((O[:1], O)),
        np.vstack((F[:1], F)),
        np.concatenate((S[:1], S, S[-1:])),
        1,
        bp,
        0,
    )
    check(a[:, :, 6].max() <= 1 + 1e-10 and a[:, :, 7].max() <= 0.06 + 1e-10, "caps")
    return a


def run(d, out):
    cfg = load(P / "design.json")
    plan = cfg["daily"]
    rng = np.random.default_rng(cfg["seed"])
    data, (W, O0, F0, S0, st, *_) = inputs()
    O = O0[st:]
    F = F0[st:]
    bars = np.array([a["perp"] for a in data.values()], float).transpose(1, 0, 2)
    dt = pd.to_datetime(bars[st:-1, 0, 0], unit="ms", utc=True)
    ret = (O[1:] - O[:-1] - F) / O[:-1]
    X = np.c_[
        ret[:, 0],
        ret[:, 1:].mean(1) - ret[:, 0],
        *[np.sum(W[k][st:-1] * ret, axis=1) for k in ("F_X", "F_FUND", "REV")],
    ]
    with gzip.open(B / "results/C12B_execution/execution_daily.json.gz") as f:
        bands = json.load(f)
    summary = []
    pairs = []
    attrib = []
    solver = []
    for bp, lag in plan["cases"]:
        case = f"{bp}bp_lag{lag}"
        print(case, flush=True)
        with gzip.open(B / "results/C7_full" / f"{case}.json.gz") as f:
            ref = json.load(f)["ledger"]
        sl = slice(st - lag, len(O0) - 1 - lag)
        S = S0[sl]
        wt = {k: W[k][sl] for k in ["EQ1", "EQ2", "FAM_EW", "T30"]}
        eq = wt["EQ1"]
        wt["CASH"] = np.zeros_like(eq)
        wt["ERC_SAFE"] = reconstruct(np.array(ref["ERC_SAFE"]), O)
        for k in ["EQ1", "EQ2", "FAM_EW"]:
            for v in ["BAND", "EDGE"]:
                wt[v + "_" + k] = policy_path(wt[k], O, F, S, bp, v)
        wt["PARTIAL"] = policy_path(eq, O, F, S, bp, "PARTIAL")
        D = np.array([shrink(c) for c in S])
        wt["SHRINK"] = cap(eq, D)
        old = np.array(ref["EQ1"])[:, 1]
        rel = np.array(
            [confidence(old[: max(0, i // 90 * 90 - 2 - lag)]) for i in range(len(eq))]
        )
        wt["ROBUST"] = wt["SHRINK"] * rel[:, None]
        prev = np.zeros(8)
        path = []
        kkt = []
        for i, x in enumerate(eq):
            prev, err = solve(prev, x, S[i], bp / 20000, rel[i])
            kkt.append(err)
            path.append(prev)
        wt["MPC"] = np.array(path)
        solver.append(
            dict(case=case, solves=len(path), maxima=np.max(kkt, axis=0).tolist())
        )
        keys = plan["baselines"] + plan["candidates"]
        check(set(wt) == set(keys), "design")
        led = dict(zip(keys, multi([wt[k] for k in keys], O, F, S, bp)))
        for k in ["EQ1", "EQ2", "FAM_EW", "T30", "ERC_SAFE"]:
            check(np.max(abs(led[k] - np.array(ref[k])[:, :9])) < 1e-7, "base " + k)
        for k, y in bands[case].items():
            check(np.max(abs(led["BAND_" + k] - y)) < 1e-7, "band " + k)
        for k, a in led.items():
            v = wt[k]
            pre = np.r_[10000, a[:-1, 0]]
            q = v * (pre - a[:, 4])[:, None] / O[:-1]
            trade = abs(np.diff(q, axis=0, prepend=np.zeros((1, 8))) * O[:-1])
            trade[-1] += abs(q[-1] * O[-1])
            price = q * (O[1:] - O[:-1])
            fund = -q * F
            fees = trade * bp / 20000
            check(
                abs((price + fund - fees).sum(1) - np.diff(np.r_[10000, a[:, 0]])).max()
                < 1e-8,
                "instrument identity",
            )
            impact = 0.001 * np.sum((trade / pre[:, None]) ** 2, axis=1)
            vol = bars[st - 1 : -2, :, 4] * bars[st - 1 : -2, :, 5]
            marginal = 365 * v * np.einsum("ijk,ik->ij", S, v)
            wealth = np.r_[10000, a[:, 0]]
            draw = wealth[1:] < np.maximum.accumulate(wealth)[1:]
            hot = np.sqrt(S[:, 0, 0] * 365) > 0.6
            for j, asset in enumerate(data):
                attrib.append(
                    dict(
                        case=case,
                        model=k,
                        asset=asset,
                        price=price[:, j].sum(),
                        funding=fund[:, j].sum(),
                        fees=fees[:, j].sum(),
                        risk_contribution=marginal[:, j].mean(),
                        turnover=(trade[:, j] / pre).sum(),
                        max_prior_dollar_volume_share=(trade[:, j] / vol[:, j]).max(),
                    )
                )
            summary.append(
                dict(
                    case=case,
                    model=k,
                    **describe(a, dt, X),
                    annual_impact_stressed_pp=(a[:, 1] - impact).mean() * 36500,
                    highvol_days=int(hot.sum()),
                    hot_pp=a[hot, 1].mean() * 36500,
                    cool_pp=a[~hot, 1].mean() * 36500,
                    underwater_days=int(draw.sum()),
                    worst_common_20pct_shock=-0.2 * abs(v.sum(1)).max(),
                    worst_adverse_20pct=-0.2 * a[:, 6].max(),
                )
            )
        panel = []
        tags = []
        for k in plan["candidates"]:
            band = "BAND_" + (k[5:] if k.startswith("EDGE_") else "EQ1")
            for base in ["CASH", "T30", "EQ1", "EQ2", "FAM_EW", "ERC_SAFE", band]:
                pairs.append(compare(case, k, base, "raw", led[k], led[base], dt, rng))
                if base == "CASH":
                    continue
                for mode in ("risk", "gross"):
                    tags.append((k, base, mode))
                    panel.extend(match(wt[k], wt[base], S, mode))
        paths = multi(panel, O, F, S, bp)
        for i, (k, base, mode) in enumerate(tags):
            a, b = paths[2 * i : 2 * i + 2]
            idx = 7 if mode == "risk" else 6
            check(abs(a[:, idx] - b[:, idx]).max() < 1e-10, "match")
            pairs.append(compare(case, k, base, mode, a, b, dt, rng))
        np.savez_compressed(
            d / f"daily_{case}.npz",
            time=dt.asi8,
            raw=np.array(list(led.values())),
            names=keys,
            weights=np.array([wt[k] for k in keys]),
            tags=tags,
            matched=paths,
            matched_weights=panel,
            calibration=rel,
            kkt=kkt,
        )
    df = pd.DataFrame(pairs)
    df["holm"] = holm(df.p.to_numpy())
    df.to_csv(out / "comparison.csv", index=False)
    pd.DataFrame(summary).to_csv(out / "metrics.csv", index=False)
    pd.DataFrame(attrib).to_csv(out / "attribution.csv", index=False)
    dump(
        out / "solver.json",
        dict(
            order="primal_inf stationarity_inf complementarity duality_gap primal_limit_violation iterations".split(),
            cells=solver,
        ),
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
