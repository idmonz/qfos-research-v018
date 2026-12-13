"""Historical inventory, self-financing PnL and allocation comparisons. No execution APIs."""

from base25 import np, ms, DAY, load, save, table, check, parent
import pandas as pd


def pine(close):
    ma = pd.Series(close).rolling(50).mean().to_numpy()

    def excess(v):
        k = np.arange(len(v))
        length = k - np.maximum.accumulate(np.where(~v, k, -1))
        avg = pd.Series(length + 1).rolling(50).mean().to_numpy()
        return length > 2 * avg

    up = excess(close > ma)
    down = excess(close < ma)
    return (np.r_[0, down[:-1].astype(int) - up[:-1].astype(int)]) * (~up & ~down)


def targets(m):
    c = m["clock"]
    j0 = np.searchsorted(c, ms("2025-02-01"))
    idx = np.arange(j0, len(c) - 1)
    per = m["um"]
    spot = m["spot"]
    ok = m["okx"]
    context = {}

    def put(name, x, period=1, loc=None):
        y = np.repeat(x, period)
        check(len(y) == len(idx) and np.isfinite(y).all(), name)
        b = np.zeros((len(y), 3))
        if loc in ["okx", "local"]:
            b[:, 0] = -y
            b[:, 1 if loc == "okx" else 2] = y
        else:
            b[:, 0 if loc is None else 2] = y
        context[name] = b

    day = c[j0::96]
    funds = m["funds"]
    for key, px, venue in [
        ("BASIS", ok[:, 1], "okx"),
        ("LOCAL", spot[::16, 1], "local"),
    ]:
        q = 0.0
        sizing = []
        for t in day[:-1]:
            if (t // DAY + 3) % 7 == 0:
                use = (funds[:, 0] <= t - 3600000) & (
                    funds[:, 0] > t - 3600000 - 7 * DAY
                )
                check(use.sum() == 21, "prior week")
                q = (
                    2000 / px[(t - c[0]) // (16 * 900000)]
                    if funds[use, 1].sum() > 0
                    else 0.0
                )
            sizing.append(q)
        put(key, sizing, 96, venue)
    j = idx[::16] // 16
    basis = per[15::16, 4] / ok[:-1, 4] - 1
    history = pd.Series(basis).shift(1).rolling(42)
    excess = basis > history.mean().to_numpy() + 2 * history.std(ddof=1).to_numpy()
    put("PREMIUM", excess[j - 2] * 2000 / ok[j, 1], 16, "okx")
    h = idx[::4]
    put("PINE", pine(spot[:, 4])[h - 2] * 1000 / per[h, 1], 4)

    def sm(x):
        return pd.Series(x).rolling(4).sum().to_numpy()[h - 2]

    flow = 2 * sm(per[:, 6]) / sm(per[:, 5]) - 1
    put("FLOW", np.where(abs(flow) > 0.20, np.sign(flow), 0) * 1000 / per[h, 1], 4)
    anchor = spot[(h // 96) * 96 - 2, 4]
    ref = 1000 / anchor
    put("PASSIVE", ref, 4, "spot")
    put(
        "GRID",
        ref * np.clip(1 + 0.25 * np.trunc((1 - spot[h - 2, 4] / anchor) / 0.01), 0, 2),
        4,
        "spot",
    )
    v = m["dvol"][:, 4]
    j = idx[::96] // 96
    high = v > pd.Series(v).shift(1).rolling(20).mean().to_numpy()
    put("VOL", -1000 * high[j - 2].astype(float) / per[j * 96, 1], 96)
    put("CASH", np.zeros(len(idx)))
    rv = []
    for k in range(j[0], j[-1] - 28, 30):
        l = np.diff(np.log(spot[k * 96 : (k + 30) * 96 + 1 : 96, 1]))
        iv = (v[k - 2] / 100) ** 2
        obs = 365 * np.mean(l * l)
        rv.append(
            dict(
                start=c[k * 96],
                known_index_day=c[(k - 2) * 96],
                implied_proxy=iv,
                realized=obs,
                difference=iv - obs,
            )
        )
    return context, j0, rv


def change(q, p):
    x = np.abs(np.diff(q, axis=0, prepend=q[:1] * 0) * p[:-1])
    x[-1] += abs(q[-1] * p[-1])
    return x


def daily(x):
    return x.reshape(-1, 96).sum(1)


def ledger(price, carry, fee, gross, earn, turn, offset, extra):
    pnl = price + carry - fee + earn
    end = 10000 + pnl.cumsum()
    pre = np.r_[10000, end[:-1]]
    check(np.isfinite(end).all() and min(end) > 0, "insolvent")
    return np.column_stack(
        [
            end,
            pnl / pre,
            price,
            carry,
            fee,
            gross / pre,
            earn,
            turn / pre,
            offset,
            pre - gross - extra,
        ]
    )


def account(m, b, j0, eq, scale, q, fraction, cash=False):
    o = m["open8"][j0 // 96 :]
    qa = b[eq][:, 9:17] * b[eq + "_scale"] * scale
    baseprice = (qa * np.diff(o, axis=0)).sum(1)
    basefund = -(qa * m["carry8"][j0 // 96 :]).sum(1)
    price = np.c_[m["um"][j0:, 1], np.zeros(len(q) + 1), m["spot"][j0:, 1]]
    price[::16, 1] = m["okx"][j0 // 16 :, 1]
    # The OKX position never changes between 4h boundaries. Mark on its own observed clock.
    y = q * fraction
    check(np.all(y[:, 1].reshape(-1, 16) == y[::16, 1, None]), "OKX clock")
    pnl = daily((y[:, [0, 2]] * np.diff(price[:, [0, 2]], axis=0)).sum(1))
    pnl += (y[::16, 1] * np.diff(price[::16, 1])).reshape(-1, 6).sum(1)
    funding = -daily(y[:, 0] * m["unit"][j0:])
    gross = abs(qa * o[:-1]).sum(1) + abs(y[::96] * price[:-1:96]).sum(1)
    gross -= (
        abs(qa[:, 0] * o[:-1, 0])
        + abs(y[::96, 0] * price[:-1:96, 0])
        - abs((qa[:, 0] + y[::96, 0]) * o[:-1, 0])
    )
    other = change(qa[:, 1:], o[:, 1:]).sum(1)
    combined = np.repeat(qa[:, 0], 96) + y[:, 0]
    btc = daily(change(combined, price[:, 0]))
    uncross = change(qa[:, 0], o[:, 0]) + daily(change(y[:, 0], price[:, 0]))
    savings = (uncross - btc) * 0.0005
    check(savings.min() > -1e-7, "double credit")
    spot = daily(change(y[:, 2], price[:, 2])) + change(
        y[::16, 1], price[::16, 1]
    ).reshape(-1, 6).sum(1)
    fee = 0.0005 * (other + btc) + 0.001 * spot
    earn = np.zeros(len(qa))
    extra = 2000 if cash else 0
    if cash:
        earn = 2000 * np.maximum(0, m["rates"][j0 // 96 : -1] - 0.01) / 365
        fee[[0, -1]] += 2
    return np.stack(
        [
            ledger(
                baseprice + pnl,
                basefund + funding,
                fee * mult,
                gross,
                earn,
                other + btc + spot,
                savings * mult,
                extra,
            )
            for mult in [1, 2]
        ]
    )


def metrics(x):
    nav = np.r_[10000, x[:, 0]]
    r = x[:, 1]
    sd = r.std(ddof=1)
    return dict(
        days=len(r),
        final=nav[-1],
        net_USDT=nav[-1] - 10000,
        annual_pp=36500 * r.mean(),
        CAGR_pct=100 * ((nav[-1] / 10000) ** (365 / len(r)) - 1),
        vol_pct=100 * np.sqrt(365) * sd,
        Sharpe=float(np.sqrt(365) * r.mean() / sd) if sd > 1e-15 else None,
        MDD_pct=100 * max(1 - nav / np.maximum.accumulate(nav)),
        ES05_pct=-100 * np.sort(r)[: int(np.ceil(len(r) * 0.05))].mean(),
        price=x[:, 2].sum(),
        funding=x[:, 3].sum(),
        fee=x[:, 4].sum(),
        reserve_income=x[:, 6].sum(),
        mean_reset_gross=x[:, 5].mean(),
        annual_turn=x[:, 7].mean() * 365,
        embedded_cross=x[:, 8].sum(),
        min_free=x[:, 9].min(),
    )


def study():
    m = load("market.npz")
    context, j, rv = targets(m)
    dates = m["clock"][j::96]
    b = parent(dates)
    out = {}
    zero = context["CASH"]
    cache = dict(ts=dates)
    for key in ["EQ1", "EQ2"]:
        for suffix, k in [("", 1.0), ("_IDLE", 0.875), ("_RESERVE", 0.75)]:
            out[key + suffix] = account(m, b, j, key, k, zero, 0)
    out["ZERO"] = account(m, b, j, "EQ1", 0, zero, 0)
    for n, q in context.items():
        cache[n + "_q"] = q
        out[n] = account(m, b, j, "EQ1", 0, q, 1, n == "CASH")
        for k in ["EQ1", "EQ2"]:
            out[k + "_" + n] = account(
                m, b, j, k, 0.75 if n == "CASH" else 0.875, q, 0.125, n == "CASH"
            )
    rows = [
        dict(model=k, **metrics(a[0]), double_net=metrics(a[1])["net_USDT"])
        for k, a in out.items()
    ]
    table("ECONOMIC_RESULTS.csv", rows)
    table("DVOL_DIAGNOSTIC.csv", rv)
    save("books.npz", **cache, **out)
    print(len(rows), len(rv), len(dates) - 1)


def micro():
    a = load("micro.npz")
    tapes = a["tape"]
    days = a["days"]
    ts = np.r_[days, days[-1] + 1] * DAY
    b = parent(ts)
    conditional = {"ts": ts}

    def total(col):
        return np.bincount(
            np.searchsorted(days, tapes[:, 0]),
            weights=tapes[:, col],
            minlength=len(days),
        )

    check((np.bincount(np.searchsorted(days, tapes[:, 0])) > 0).all(), "missing day")
    # Daily EQ cash flows include exact opening/closing differences on the reset interval.
    from dataset_v11 import verify
    from base25 import B

    data, _ = verify(B / "parent/package/datasets/C8/perp")
    bars = []
    for asset in data.values():
        z = {x[0]: x[1] for x in asset["perp"]}
        bars.append([z[t] for t in ts])
    o = np.array(bars).T
    for eq in ["EQ1", "EQ2", "ZERO"]:
        p = b[eq] if eq != "ZERO" else b["EQ2"] * 0
        scale = b[eq + "_scale"] if eq != "ZERO" else 0
        for n, cols in [("M3FLOW", (10, 11)), ("MM", (12, 13)), ("REF", None)]:
            u = 1 if eq == "ZERO" else 0.125
            w = scale * (0.875 if cols else 1)
            price = p[:, 2] * w
            fund = p[:, 3] * w
            qty = p[:, 9:17] * w
            turn = change(qty, o).sum(1)
            gross = abs(qty * o[:-1]).sum(1)
            fee = turn * 0.0005
            if cols:
                price = price + total(cols[0]) * u
                fee = fee + total(cols[1]) * u
            conditional[eq + "_" + n] = np.stack(
                [
                    ledger(price, fund, fee * k, gross, 0 * price, turn, 0 * turn, 0)
                    for k in [1, 2]
                ]
            )
    rows = []
    for k, v in conditional.items():
        if k == "ts":
            continue
        d = metrics(v[0])
        for n in ["annual_turn", "min_free", "mean_reset_gross"]:
            d[n] = None
        rows.append(dict(model=k, **d, double_net=metrics(v[1])["net_USDT"]))
    table("M3_CONDITIONAL.csv", rows)
    save("m3books.npz", **conditional)


if __name__ == "__main__":
    import sys
    from base25 import B

    sys.path.insert(0, str(B / "parent/package/code"))
    study()
    micro()
