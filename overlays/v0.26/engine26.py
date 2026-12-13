"""Historical holdings, net turnover and inverse BTC wallet. No execution transport."""

from common26 import b, np, read, check, P, H, DAY, emit, save, table, I
import pandas as pd
from decimal import Decimal as N
from zipfile import ZipFile
from fast_accounting import InversePosition, funding_cashflow
from fast_paired_execution import Filters, matched_quantity
from economy25 import metrics, ledger
from types import SimpleNamespace
import ast, asyncio


def dec(x):
    return N(str(x))


def snap(k):
    s = next(x for x in read(P / (k + ".json"))["symbols"] if x["symbol"] == "BTCUSDT")
    v = {x["filterType"]: x for x in s["filters"]}
    lot = v["LOT_SIZE"]
    return Filters(
        *map(
            N,
            [
                lot["stepSize"],
                lot["minQty"],
                lot["maxQty"],
                v["MIN_NOTIONAL"]["notional"]
                if k == "perp"
                else v["NOTIONAL"]["minNotional"],
            ],
        )
    )


def select(name, keys, **scope):
    # Import only offline classes / functions. No REST client or order transport loaded.
    from dataclasses import dataclass
    from typing import Any
    import __future__ as future

    nodes = ast.parse((I / name).read_bytes()).body
    module = ast.Module(
        [
            n
            for n in nodes
            if isinstance(n, (ast.ClassDef, ast.FunctionDef)) and n.name in keys
        ],
        [],
    )
    env = dict(dataclass=dataclass, np=np, Any=Any, __name__=__name__, **scope)
    exec(compile(module, name, "exec", flags=future.annotations.compiler_flag), env)
    return SimpleNamespace(**env)


def shadow(q, spot, linear, indices):
    from enum import StrEnum

    action = select("btc_domain.py", ["Action"], StrEnum=StrEnum).Action
    cls = select("btc_broker.py", ["ShadowBroker", "BrokerOrder"], Action=action)

    async def run():
        rows = []
        for f in [0.0, 0.5, 1.0]:
            broker = cls.ShadowBroker(f)
            for j in indices:
                intent = SimpleNamespace(
                    client_order_id=str(j),
                    action=action.SHORT,
                    quantity=q,
                    limit_price=linear[j],
                )
                fill = await broker.place_entry(intent)
                rows.append(
                    dict(
                        hour=int(j),
                        scenario=f,
                        status=fill.status,
                        unhedged=q - fill.filled_quantity,
                        one_hour_before_cost=q * (spot[j + 1] - spot[j])
                        - fill.filled_quantity * (linear[j + 1] - linear[j]),
                    )
                )
        return rows

    return asyncio.run(run())


def pmt(px):
    mem = px[0]
    dev = 0
    v = 0
    states = []
    oldhi = oldlo = mem
    for j, x in enumerate(px):
        mem = (mem + 0.12 * (x - mem)) * 0.96 + 0.04 * x
        dev += 2 / 35 * (abs(x - mem) - dev)
        hi = mem + 1.6 * dev
        lo = mem - 1.6 * dev
        if j and x > hi and px[j - 1] <= oldhi:
            v = 1
        if j and x < lo and px[j - 1] >= oldlo:
            v = -1
        oldhi, oldlo = hi, lo
        states.append(v)
    return np.array(states)


def inverse(t, spot):
    prices = []
    for p in sorted(P.glob("klines*.zip")):
        with ZipFile(p) as z:
            prices.append(pd.read_csv(z.open(z.namelist()[0])).iloc[:, :2].to_numpy())
    a = np.vstack(prices)[: len(t)]
    check(np.array_equal(t, a[:, 0]), "CM clock")
    cm = a[:, 1]
    inst = next(
        x for x in read(P / "cm.json")["symbols"] if x["symbol"] == "BTCUSD_PERP"
    )
    check(inst["contractSize"] == 100, "contract")
    q = N(2000) // (dec(cm[0]) * N(".00001")) * N(".00001")
    pos = InversePosition(q, dec(cm[0]), 20)
    raw = sum([read(P / n) for n in ["fund0.json", "fund1.json"]], [])
    raw = [x for x in raw if t[0] < x["fundingTime"] <= t[-1]]
    slots = np.array([x["fundingTime"] // (H * 8) for x in raw])
    check(
        np.array_equal(
            slots, np.arange(t[0] // (8 * H) + 1, t[0] // (8 * H) + 1 + len(raw))
        )
        and len(raw) >= 1541,
        "CM events",
    )
    tokens = np.zeros(len(t))
    for x in raw:
        s = x["fundingTime"]
        j = np.searchsorted(t, s)
        tokens[j] += float(
            funding_cashflow(
                pos,
                N(x["fundingRate"]),
                N(x["markPrice"]),
                settlement_ms=s,
                evaluated_at_ms=int(t[j]),
                purpose="SETTLED_EVALUATION",
            )
        )
    cum = tokens.cumsum()
    inv = np.array([float(pos.pnl_btc(dec(x))) for x in cm])
    combined = []
    for mult in [1, 2]:
        costs = np.full(len(t), float(pos.fee_btc(dec(cm[0]), N(".0005"))) * mult)
        costs[-1] += float(pos.fee_btc(dec(cm[-1]), N(".0005"))) * mult
        wallet = float(q) + inv + cum - costs
        check(wallet.min() > 0, "insolvent")
        # Keep all settled funding and fees denominated in BTC until terminal conversion.
        change = np.diff((float(q) + inv) * spot)
        funding = np.diff(cum * spot)
        fee = np.diff(costs * spot)
        fee[0] += costs[0] * spot[0] + float(q) * spot[0] * 0.001 * mult
        fee[-1] += wallet[-1] * spot[-1] * 0.001 * mult
        check(
            abs(
                (change + funding - fee).sum()
                - (
                    wallet[-1] * spot[-1] * (1 - 0.001 * mult)
                    - float(q) * spot[0] * (1 + 0.001 * mult)
                )
            )
            < 1e-7,
            "wallet",
        )
        combined.append((change, funding, fee, wallet[:-1] * spot[:-1] + 2000))
    return combined, dict(
        events=len(raw),
        contracts=20,
        btc=float(q),
        entry=cm[0],
        terminal=cm[-1],
        net_funding_btc=cum[-1],
        funding_usd_at_exit=cum[-1] * spot[-1],
        min_wallet_usd=min(combined[0][3]) - 2000,
    )


def main():
    m = b.load("market.npz")
    start = 31 * 96
    n = 514
    end = start + n * 96
    t = m["clock"][start : end + 1 : 4]
    check(t[-1] == b.ms("2026-06-30"), "end")
    s = m["spot"][start : end + 1 : 4, 1]
    p = m["um"][start : end + 1 : 4, 1]
    ok = m["okx"][start // 16 : end // 16 + 1, 1]
    o = m["open8"][31 : 31 + n + 1]
    unit = m["unit"][start:end].reshape(-1, 4).sum(1)
    carry = m["carry8"][31 : 31 + n]
    dates = t[::24]
    base = b.parent(dates)
    q = float(
        matched_quantity(
            N(2000) / dec(s[0]), dec(s[0]), dec(p[0]), snap("local"), snap("perp")
        )["qty"]
    )
    gate = np.zeros(n)
    for j, d in enumerate(dates[:-1]):
        if (d // DAY + 3) % 7 == 0:
            f = m["funds"]
            rates = f[(f[:, 0] <= d - H) & (f[:, 0] > d - H - 7 * DAY), 1]
            check(len(rates) == 21, "lag")
            gate[j] = q * (sum(rates) > 0)
        elif j:
            gate[j] = gate[j - 1]
    gate = np.repeat(gate, 24)
    h = np.arange(start, end, 48) // 16 - 2
    trend = pmt(m["spot"][15:end:16, 4])[h]
    flows = m["um"][:end, 5:7].reshape(-1, 16, 2).sum(1)
    signed = np.sign(2 * flows[h, 1] - flows[h, 0])
    z = np.zeros(n * 24)
    allq = z + q

    def mem(sig):
        return np.repeat(sig * 0.01, 12)

    jobs = dict(
        ALWAYS=(-allq, allq),
        GATE=(-gate, gate),
        VENUE=(-gate, gate),
        MEMORY=(mem(trend), z),
        MEMFLOW=(mem(trend * (trend * signed < 0)), z),
        INVERSE=(z, z),
    )
    inv, info = inverse(t, s)
    costs = select("quant_costs.py", ["compute_cost_returns", "CostReturns"])
    assumptions = SimpleNamespace(
        fee_bps_per_side=5.0, slippage_bps_per_side=0.0, funding_enabled=True
    )

    def daily(x):
        return x.reshape(n, -1).sum(1)

    def rep(x):
        return np.repeat(x, 24)

    def trade(x, px):
        v = abs(np.diff(x, prepend=0.0, append=0.0) * px)
        v[-2] += v[-1]
        return v[:-1]

    def account(eq, scale, k="", lag=False):
        a = (
            base[eq][:, 9:17]
            * base[eq + "_scale"]
            * np.broadcast_to(scale, (n,))[:, None]
        )
        u, y = jobs.get(k, (z, z))
        if lag:
            u = np.r_[0, u[:-1]]
        btc = rep(a[:, 0]) + u
        venue = k == "VENUE"
        yy, ss = (y[::4], ok) if venue else (y, s)
        calc = costs.compute_cost_returns(
            np.r_[btc, 0.0], np.r_[unit, 0.0], assumptions
        )
        check(abs((calc.fee * p).sum() - 0.0005 * trade(btc, p).sum()) < 1e-8, "quant")
        other = sum(trade(a[:, j], o[:, j]) for j in range(1, 8))
        turn = daily(trade(btc, p)) + other
        spot = daily(trade(yy, ss))
        price = (
            daily(btc * np.diff(p))
            + daily(yy * np.diff(ss))
            + (a[:, 1:] * np.diff(o[:, 1:], axis=0)).sum(1)
        )
        fund = -daily(calc.funding[:-1]) - (a[:, 1:] * carry[:, 1:]).sum(1)
        fee = 0.0005 * turn + 0.001 * spot
        cross = 0.0005 * daily(trade(rep(a[:, 0]), p) + trade(u, p) - trade(btc, p))
        gross = abs(btc * p[:-1]) + rep(abs(a[:, 1:] * o[:-1, 1:]).sum(1))
        gross += np.repeat(abs(yy * ss[:-1]), 4 if venue else 1)
        if k == "INVERSE":
            gross += inv[0][3]
        ledgers = []
        for j in [0, 1]:
            x, yf, fc = (
                [daily(col) for col in inv[j][:3]] if k == "INVERSE" else (0, 0, 0)
            )
            ledgers.append(
                ledger(
                    price + x,
                    fund + yf,
                    fee * (j + 1) + fc,
                    gross[::24],
                    np.zeros(n),
                    turn + spot,
                    cross * (j + 1),
                    0,
                )
            )
        return np.stack(ledgers), gross

    books = {}
    paths = {}

    def run(name, *args):
        books[name], paths[name] = account(*args)

    for eq in ["EQ1", "EQ2"]:
        run(eq, eq, 1)
        run(eq + "_IDLE", eq, 0.75)
        for k in jobs:
            run(eq + "_" + k, eq, 0.75, k)
    for k in jobs:
        run(k, "EQ2", 0, k)
    for k in ["GATE", "ALWAYS", "VENUE"]:
        run(k + "_DELAY", "EQ2", 0, k, True)

    def sigma(x):
        return (
            pd.Series(np.diff(np.r_[10000, x[0, :, 0]]))
            .shift(1)
            .rolling(60)
            .std()
            .to_numpy()
        )

    matches = []
    for k in jobs:
        name = "EQ2_" + k
        for typ in ["gross", "risk"]:
            if typ == "gross":
                scale = paths[name][::24] / paths["EQ2"][::24]
            else:
                scale = sigma(books[name]) / sigma(books["EQ2"])
            check(np.isfinite(scale[60:]).all(), typ)
            scale[:60] = 0.75
            ctrl = "MATCH_" + typ + "_" + k
            run(ctrl, "EQ2", scale)

            # Control starts from the frozen 75% benchmark at transition.
            # Keep actual realized history for the candidate, remove first 60 days of both PnLs.
            def net(a):
                return a[0, -1, 0] - a[0, 59, 0]

            matches.append(
                dict(
                    candidate=k,
                    mode=typ,
                    days=n - 60,
                    candidate_existing=net(books[name]),
                    control_from_idle=net(books[ctrl]),
                    max_scale=scale.max(),
                    max_control_gross=paths[ctrl].max(),
                    candidate_peak=paths[name][1440:].max(),
                )
            )
            del books[ctrl], paths[ctrl]
    rows = []
    for k, v in books.items():
        d = metrics(v[0])
        d["double_net"] = metrics(v[1])["net_USDT"]
        if "INVERSE" in k:
            d["annual_turn"] = None
        rows.append(
            dict(
                model=k,
                **d,
                peak_marked_gross=paths[k].max(),
                clock_hours=4 if "VENUE" in k else 1,
            )
        )
    table("RESULTS.csv", rows)
    table("MATCH.csv", matches)
    table("LEG_RISK.csv", shadow(q, s, p, np.flatnonzero(np.diff(gate, prepend=0) > 0)))
    scale = []
    for k in ["GATE", "ALWAYS", "VENUE"]:
        changes = np.count_nonzero(np.diff(jobs[k][1], prepend=0, append=0))
        for mult in [0.1, 1, 10]:
            x = books[k][0]
            conversion = (
                mult
                * 0.001
                * (
                    trade(jobs[k][1][::4], ok).sum()
                    if k == "VENUE"
                    else trade(jobs[k][1], s).sum()
                )
            )
            scale.append(
                dict(
                    book=k,
                    multiple=mult,
                    capital=5000 * mult,
                    changes=changes,
                    conversion=conversion,
                    after_fixed_and_conversion=mult * (x[-1, 0] - 10000)
                    - changes
                    - conversion,
                )
            )
    table("SCALE.csv", scale)
    emit(
        "BOOK_INFO.json",
        dict(
            inverse=info,
            linear_qty=q,
            days=n,
            pmt_bars=len(trend),
            memflow_bars=sum(trend * signed < 0),
            gated_hours=sum(gate > 0),
        ),
    )
    save(
        "ledger.npz",
        dict(
            t=t,
            q=gate,
            trend=trend,
            signed=signed,
            **books,
            **{"gross_" + k: v for k, v in paths.items()},
        ),
    )


if __name__ == "__main__":
    main()
