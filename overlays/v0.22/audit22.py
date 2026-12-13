"""Reconcile executions to a moving-average inventory book and individual funding events."""

from boot import *
from bisect import bisect_left
from math import fsum, log
from statistics import stdev


def audit():
    data, weights, o, _, _, t, ts = dataset()
    clocks = ts.tolist()
    events = [[] for _ in range(len(ts) - 1)]
    for j, market in enumerate(data.values()):
        for stamp, rate, mark in market["f"]:
            i = bisect_left(clocks, stamp) - 1
            if 0 <= i < len(events):
                check(mark is not None and mark > 0, "mark")
                events[i].append((j, rate, mark))
    result = {}
    for k in ["EQ1", "EQ2", "U08V"]:
        with np.load(private / (k + ".npz")) as f:
            a = f["ledger"]
            targets = f["target"]
        wallet = 10000.0
        prev = np.zeros(8)
        basis = prev.copy()
        entries = []
        for i, row in enumerate(a):
            p, z = o[t + i : t + i + 2]
            if k == "U08V":
                w = weights["EQ1"][t + i - 1]
                ret = [
                    fsum(
                        w[j] * log(v["perp"][l][4] / v["perp"][l - 1][4])
                        for j, v in enumerate(data.values())
                    )
                    for l in range(t + i - 21, t + i - 1)
                ]
                vol = stdev(ret) * 365**0.5
                check(
                    max(abs(targets[i] - w * (0.06 / vol if vol > 0.06 else 1)))
                    < 1e-11,
                    "exposure",
                )
            q = row[9:17]
            check(max(abs(q * p / row[19] - targets[i])) < 1e-11, "actual")
            fee = fsum(abs((q - prev) * p)) * 0.0005
            fund = fsum(-q[j] * r * m for j, r, m in events[i])
            realized = 0.0
            for j, (old, new) in enumerate(zip(prev, q)):
                if old * new <= 0:
                    realized += old * (p[j] - basis[j])
                    basis[j] = p[j]
                elif abs(new) > abs(old):
                    basis[j] = (basis[j] * old + (new - old) * p[j]) / new
                else:
                    realized += (old - new) * (p[j] - basis[j])
            floating = fsum(q * (z - basis))
            if i == len(a) - 1:
                fee += fsum(abs(q * z)) * 0.0005
                realized += floating
                floating = 0.0
            wallet += realized + fund - fee
            entries.append(
                [realized, floating, wallet, fee, fund, wallet + floating - row[0]]
            )
            prev = q
        b = np.array(entries)
        errors = [
            max(abs(b[:, 3] - a[:, 4] - a[:, 5])),
            max(abs(b[:, 4] - a[:, 3])),
            max(abs(b[:, 5])),
        ]
        check(max(errors) < 1e-7, "inventory")
        path = private / (k + "_inventory.npy")
        np.save(path, b, allow_pickle=False)
        result[k] = dict(
            days=len(a),
            events=sum(map(len, events)),
            max_fee_fund_nav=errors,
            terminal_balance=wallet,
            ledger=sha(path),
            independent_cap=k == "U08V",
        )
    save(
        "Q22_INVENTORY_CHECK.json",
        dict(
            checks=result,
            columns=[
                "realized",
                "unrealized",
                "wallet",
                "fees",
                "funding",
                "NAV residual",
            ],
            interval="(open, next open], before rebalance at next open",
            scope="independent calculation from original marks conditional on common executed quantities",
        ),
    )
    print(result)


if __name__ == "__main__":
    audit()
