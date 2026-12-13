"""Offline fixture contracts. A reserve is part of wallet equity, never additional equity."""

from boot import R, sys, checked, check
from account import D, value, net, intent, AUTH


def convert(wallet, locks, source, dest, size, rate, fee, confirmed):
    check(
        confirmed and source != dest and rate > 0 and size > 0 and 0 <= fee < 1,
        "conversion",
    )
    check(wallet[source] - locks.get(source, 0) >= size, "locked balance")
    out = dict(wallet)
    out[source] -= size
    out[dest] = out.get(dest, D(0)) + size * rate * (1 - fee)
    return out


def idle_opportunity(wallet, locks, fx, annual, days):
    check(days >= 0 and annual >= 0, "rate")
    return (
        (value(wallet, locks, fx) - sum(v * fx[k] for k, v in locks.items()))
        * annual
        * days
        / D(365)
    )


def plan(lines, marks, rate):
    raw = net(lines)
    check(rate >= 0, "fee")

    def amount(s, q):
        p = marks[s]
        check(p > 0, "mark")
        return abs(q) * s.multiplier * (1 if s.kind == "INVERSE" else p)

    # No sum across currencies
    out = {}
    for (a, s), q in raw.items():
        gross = sum(amount(s, u) for acct, inst, u in lines if a == acct and inst == s)
        out[a, s] = intent(AUTH, q, amount(s, q) * rate) | dict(
            before=gross * rate, unit=s.quote
        )
    return out


def hedge(fills, deadline):
    check(deadline >= 0 and fills == sorted(fills, key=lambda v: v[0]), "timeline")
    first = None
    balance = D(0)
    for t, q in fills:
        if first is not None and t - first > deadline:
            return "LATE"
        balance += q
        if balance and first is None:
            first = t
        if not balance:
            first = None
    return "ORPHAN" if balance else "MATCHED"


def integrated_fixture():
    checked()
    sys.path.insert(0, str(R))
    import bridge as b

    a = b.inverse(3)
    check(a["usd_face"] == 300 and a["btc_funding"] == D(".0000006"), "quant-fast")
    check(b.rpi_quantity({"q": "1"})["normal_qty"] is None, "lab")
    inst = b.InstrumentRules(D(".001"), D(".1"), D(".001"), D("10"))
    check(inst.check(D(".01"), D(50000), reduce_only=False), "BTC")
    return a
