"""Independent telescoping fill account. Rebuild from parent quantities and event records."""

from common26 import b, np, P, load, check, table, read, emit, I, sha
import pandas as pd


def cash(q, p):
    orders = np.diff(q, prepend=0.0, append=0.0)
    signed = orders * p
    return -sum(signed), sum(abs(signed))


def main():
    a = load("ledger.npz")
    m = b.load("market.npz")
    t = a["t"]
    n = len(t) - 1
    j = 31 * 96
    stop = j + 4 * n
    s = m["spot"][j : stop + 1 : 4, 1]
    p = m["um"][j : stop + 1 : 4, 1]
    ok = m["okx"][j // 16 : stop // 16 + 1, 1]
    base = b.parent(t[::24])
    z = np.zeros(n)
    q = float(2000 // (s[0] * 0.001)) * 0.001
    carry = a["q"]
    flows = m["funds"]
    for i in range(0, n, 24):
        if (t[i] // b.DAY + 3) % 7 == 0:
            f = [
                rate
                for d, rate, _ in flows
                if t[i] - 7 * b.DAY - 3600000 < d <= t[i] - 3600000
            ]
            value = q if sum(f) > 0 else 0.0
        elif i == 0:
            value = 0.0
        check(np.allclose(carry[i : i + 24], value), "gate")
    # Independent closed-form inverse terminal balance.
    cm = pd.concat(
        [
            pd.read_csv(x, usecols=["open_time", "open"])
            for x in sorted(P.glob("klines*.zip"))
        ]
    )
    start, close = cm.open.iloc[[0, n]]
    btc = int(2000 / start * 100000) / 100000
    events = sum([read(P / f"fund{i}.json") for i in [0, 1]], [])
    earned = sum(
        2000 * float(v["fundingRate"]) / float(v["markPrice"])
        for v in events
        if t[0] < v["fundingTime"] <= t[-1]
    )
    residual = btc + earned + 2000 / close - 2000 / start

    def inverse(mult):
        fee = mult * 0.0005
        return (residual - fee * (2000 / close + 2000 / start)) * s[-1] * (
            1 - 2 * fee
        ) - btc * s[0] * (1 + 2 * fee)

    check(abs(q - read(I.parent / "BOOK_INFO.json")["linear_qty"]) < 1e-10, "lot")
    o = m["open8"][31 : 31 + n // 24 + 1]
    history = m["carry8"][31 : 31 + n // 24]
    errors = {}
    risk = []
    for k, x in a.items():
        if x.ndim != 3:
            continue
        eq, _, leg = k.partition("_")
        if eq in ["EQ1", "EQ2"]:
            core = base[eq][:, 9:17] * base[eq + "_scale"] * (0.75 if leg else 1)
        else:
            core = np.zeros((n // 24, 8))
            leg = k
        signal = leg.removesuffix("_DELAY")
        y = {"ALWAYS": z + q, "GATE": carry, "VENUE": carry}.get(signal, z)
        u = -y
        if leg.endswith("_DELAY"):
            u = np.r_[0, u[:-1]]
        if signal in ["MEMORY", "MEMFLOW"]:
            sign = a["trend"]
            if signal == "MEMFLOW":
                sign = sign * (sign * a["signed"] < 0)
            u = np.repeat(0.01 * sign, 12)
        spotgain, spotturn = cash(y[::4], ok) if signal == "VENUE" else cash(y, s)
        gain, turn = cash(np.repeat(core[:, 0], 24) + u, p)
        for i in range(1, 8):
            v, w = cash(core[:, i], o[:, i])
            gain += v
            turn += w
        fund = -np.sum(core * history)
        for stamp, rate, mark in flows:
            if t[0] < stamp <= t[-1]:
                fund -= u[int((stamp - t[0] - 1) // 3600000)] * mark * rate
        for mult in (1, 2):
            net = gain + spotgain + fund - mult * (0.0005 * turn + 0.001 * spotturn)
            if signal == "INVERSE":
                net += inverse(mult)
            errors[k + "_" + str(mult)] = abs(x[mult - 1, -1, 0] - 10000 - net)
            check(errors[k + "_" + str(mult)] < 1e-7, k)
        if leg in [
            "ALWAYS",
            "GATE",
            "VENUE",
            "INVERSE",
            "MEMORY",
            "MEMFLOW",
        ] and eq not in ["EQ1", "EQ2"]:
            # Full-notional reserve stress. Report shortfalls, never invent cross venue offsets.
            gross = a["gross_" + k]
            risk.append(
                dict(
                    model=k,
                    interval_hours=4 if k == "VENUE" else 1,
                    peak=gross.max(),
                    p99=np.quantile(gross, 0.99),
                    min_spare_5000=5000 - gross.max(),
                    min_spare_20pct_call=5000 - 1.2 * gross.max(),
                    min_spare_5pct_depeg=4750 - gross.max(),
                )
            )
    table("CAPITAL.csv", risk)
    v = load("micro26.npz")["events"]
    net = sum(v[:, 2] * (v[:, 4] - v[:, 3]) * 0.001 - (v[:, 3] + v[:, 4]) * 0.0000005)
    check(
        abs(net - read(I.parent / "EXECUTION.json")["totals"]["net_known"]) < 1e-8, "M3"
    )
    emit(
        "AUDIT26.json",
        dict(
            checked=len(errors),
            max_terminal_error=max(errors.values()),
            errors=errors,
            known_episodes=len(v),
            known_net=net,
            scope="Same source tapes and signal states, terminal cash independently aggregated, not actual fills",
            private={p: sha(I / p) for p in ["micro26.npz", "ledger.npz"]},
        ),
    )
    print(len(errors), max(errors.values()))


if __name__ == "__main__":
    main()
