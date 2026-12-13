"""Separately reconstruct D via partial regression, trade cash, carry, risk and Holm."""

import csv
import hashlib
from bisect import bisect_left
from datetime import datetime, timezone
from math import fsum, isclose

from portfolio24 import (
    REG,
    D,
    I,
    Q,
    canon,
    e,
    np,
    output,
    publish,
    read,
    reg,
    require,
    sha,
)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def verify_d(data, t, s, ts, z):
    bars = np.array([v["perp"] for v in data.values()], float)
    l = np.diff(np.log(bars[:, :, 4]), axis=1).T
    v = np.log(bars[:, :, 5]).T
    errors = []
    beta_errors = []
    coefficients = {int(row[0]): row[1:] for row in z["D_coeff"]}
    for i in range(-7, len(ts) - 1):
        j = t + i - 1
        if datetime.fromtimestamp(bars[0, j, 0] / 1e3, timezone.utc).weekday() == 0:
            r = l[j - 91 : j - 1]
            dv = v[j - 90 : j] - v[j - 97 : j - 7]
            vals = []
            for k in range(8):
                others = [p for p in range(8) if p != k]
                f = np.median(dv[:, others], axis=1)
                m = r[:, others].mean(1)
                u = np.column_stack([np.ones(90), m, abs(m)])
                resid = f - u @ np.linalg.solve(u.T @ u, u.T @ f)
                vals.append(resid @ r[:, k] / (resid @ resid))
            beta_errors.append(max(abs(coefficients[j] - vals)))
            order = sorted(range(8), key=lambda a: -vals[a])
            y = np.array(
                [
                    0.25 if k in order[:2] else -0.25 if k in order[-2:] else 0
                    for k in range(8)
                ]
            )
            X = np.stack([np.ones(8), s[j].sum(1)], axis=1)
            h = y - X @ np.linalg.pinv(X) @ y
            h = h / abs(h).sum()
        if i >= 0:
            h0 = h * min(1, 0.06 / np.sqrt(365 * h @ s[j] @ h))
            errors.append(max(abs(h0 - z["D_target"][i])))
    require(
        len(errors) == 1065 and max(errors + beta_errors) < 1e-10,
        "D partial regression",
    )
    return {
        "max_target": max(errors),
        "max_coefficient": max(beta_errors),
        "rebalances_checked": len(beta_errors),
    }


def solve(cash, pos, w, keep):
    target = np.where(keep, 0, w)
    pos = np.where(keep, 0, pos)
    eq = cash
    for _ in range(10):
        sign = np.sign(target * eq - pos)
        eq = (cash + 0.0005 * (pos @ sign)) / (1 + 0.0005 * (target @ sign))
        if np.array_equal(sign, np.sign(target * eq - pos)):
            return eq
    raise ValueError("unstable fee direction")


def rows(n):
    with (D / n).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def main():
    data, _w, o, _fc, s, t, ts = e.dataset()
    with np.load(I / "portfolio.npz") as f:
        z = {n: f[n] for n in f.files}
    require(np.array_equal(z["ts"], ts) and np.all(np.diff(ts) == 86400000), "calendar")
    clk = ts.tolist()
    events = [[] for _ in ts[:-1]]
    for j, v in enumerate(data.values()):
        for time, rate, mark in v["f"]:
            i = bisect_left(clk, time) - 1
            if 0 <= i < len(events):
                events[i].append((j, rate, mark))
    # Actual timestamps may trail nominal settlement by milliseconds.
    # Check completeness on the nominal grid only, keep actual times for cash.
    grid = np.arange(clk[0] + 28800000, clk[-1] + 1, 28800000)
    jitter = {}
    for symbol, v in data.items():
        observed = np.array([r[0] for r in v["f"] if clk[0] < r[0] <= clk[-1]])
        require(
            len(observed) == len(grid) and np.all(abs(observed - grid) < 1000),
            "settlement grid",
        )
        jitter[symbol] = int(max(abs(observed - grid)))
    require(sum(map(len, events)) == 25560, "settlements")
    stat = read(D / "Q24_STATISTICAL_REVIEW.json")
    basic = rows("Q24_PORTFOLIO_COMPARISONS.csv")
    exposures = read(D / "Q24_EXPOSURES.json")
    audit = {
        "D": verify_d(data, t, s, ts, z),
        "funding_events": sum(map(len, events)),
        "books": {},
    }
    audit["max_settlement_offset_ms"] = jitter
    audit["daily_event_counts"] = {
        str(k): sum(len(line) == k for line in events)
        for k in sorted(set(map(len, events)))
    }
    for row in basic:
        name = row["model"]
        a = z[name + "_ledger"]
        target = z[name + "_target"]
        cash = 10000.0
        old = np.zeros(8)
        diff = []
        for i, v in enumerate(target):
            p = o[t + i]
            end = o[t + i + 1]
            pos = old * p
            keep = (
                (v * pos > 0) & (abs(v - pos / cash) <= 0.005) & name.endswith("BAND")
            )
            eq = solve(cash, pos, v, keep)
            q = np.where(keep, old, v * eq / p)
            sizes = q * p / eq
            gross = sum(abs(sizes))
            vol = np.sqrt(365 * sizes @ s[t + i - 1] @ sizes)
            if gross > 1 + 1e-12 or vol > 0.06 + 1e-12:
                u = sizes / max(1, gross, vol / 0.06)
                q = u * solve(cash, pos, u, False) / p
            funding = fsum(-q[k] * rate * mark for k, rate, mark in events[i])
            fee = 0.0005 * (
                fsum(abs((q - old) * p))
                + (fsum(abs(q * end)) if i == len(target) - 1 else 0)
            )
            cash += fsum(q * (end - p)) + funding - fee
            diff.append(
                [
                    abs(cash - a[i, 0]),
                    abs(funding - a[i, 3]),
                    abs(fee - a[i, 4] - a[i, 5]),
                    max(abs(q - a[i, 9:17])),
                ]
            )
            old = q
        err = np.max(diff, axis=0)
        require(max(err) < 1e-7 and err[-1] < 1e-9, (name, err))
        cov = np.cov(z[name + "_asset"].T, a[:, 1])
        rc = cov[:-1, -1] / cov[-1, -1]
        expected = [exposures["euler"][name][sym] for sym in data]
        hhi = sum((abs(rc) / sum(abs(rc))) ** 2)
        require(
            max(abs(rc - expected)) < 1e-10 and abs(hhi - float(row["hhi"])) < 1e-10,
            "covariance",
        )
        if name in ["EQ1", "EQ2"]:
            with np.load(Q / "internal/books.npz") as parent:
                require(np.array_equal(parent[name + "_ledger"], a), "Q23 baseline")
        audit["books"][name] = {
            "max_nav_funding_fee_quantity": err.tolist(),
            "target": digest(target.tobytes()),
            "ledger": digest(a.tobytes()),
            "max_share_error": max(abs(rc - expected)),
        }
    pairs = rows(I / "paired.csv")
    require(len(pairs) == 9585, "pairs")
    adjusted = 0.0
    for i, name in enumerate(
        sorted(stat, key=lambda k: stat[k]["blocks"]["14"]["endpoint"]["p"])
    ):
        r = stat[name]
        adjusted = max(adjusted, min(1.0, (9 - i) * r["blocks"]["14"]["endpoint"]["p"]))
        sub = [line for line in pairs if line["model"] == name]
        require([int(x["date"]) for x in sub] == clk[:-1], "paired dates")
        delta = z[name + "_ledger"][:, 1] - (
            z[r["base"] + "_ledger"][:, 1] if r["base"] != "CASH" else 0.0
        )
        require(
            np.array_equal(delta, [float(x["delta"]) for x in sub])
            and abs(delta.mean() * 36500 - r["annual_pp"]) < 1e-9
            and isclose(r["holm"], adjusted),
            "stat",
        )
    cost = rows("Q24_COST_AND_CAPITAL_EFFICIENCY.csv")
    matched = rows("Q24_MATCHED.csv")
    require(
        (len(stat), len(basic), len(cost), len(matched)) == (9, 11, 286, 12), "coverage"
    )
    require(
        len(
            {
                tuple(
                    x[k]
                    for k in (
                        "model",
                        "monthly",
                        "capital",
                        "rt_bp",
                        "extra_day",
                        "impact_bp",
                    )
                )
                for x in cost
            }
        )
        == 286,
        "duplicate",
    )
    for x in cost:
        require(
            abs(
                sum(float(x[k]) for k in ("price", "funding"))
                - sum(float(x[k]) for k in ("fee", "slippage", "opex", "net_profit"))
            )
            < 1e-7,
            "cost identity",
        )
    lines = []
    prev = digest((Q / "Q23_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines()[-1])
    require(
        prev == "f7f3372a144cf2212e46dfe767550217995076c09103a8c47c6f3e7727fb1e00",
        "ledger anchor",
    )

    def append(model, kind, detail):
        nonlocal prev
        line = canon(
            {
                "seq": len(lines) + 1,
                "previous": prev,
                "parent": reg["parent"],
                "registration": REG,
                "model": model,
                "arm": model,
                "kind": kind,
                "detail": detail,
                "authority": 0,
            }
        )
        lines.append(line)
        prev = digest(line)

    for x in basic:
        k = x["model"]
        append(
            k,
            "paired_test" if k in stat else "reproduction",
            {
                "tape": audit["books"][k]["ledger"],
                "status": ("PASS" if stat[k]["pass"] else "NOT_ACCEPTED")
                if k in stat
                else "EXACT_Q23",
                "failed": stat[k]["failed_gates"] if k in stat else [],
            },
        )
    for fname, kind, records in [
        ("Q24_MATCHED.csv", "matched_control", matched),
        ("Q24_COST_AND_CAPITAL_EFFICIENCY.csv", "diagnostic_cell", cost),
    ]:
        for i, x in enumerate(records):
            append(
                x["model"],
                kind,
                {"file": fname, "index": i, "digest": digest(canon(x))},
            )
    for k, reason in {
        "U09": "independent observations unavailable",
        "U10": "actual holdings and execution sequence not certified",
        "Pine": "no new point-in-time execution parity",
        "Grid": "fill ordering not validated",
        "Carry": "no new synchronous executable cross-venue curve",
        "MM": "no validated queue fills",
        "Options": "no new executable chain and hedge panel",
        "future": "prospective clock not started",
    }.items():
        append(k, "blocked_new_economics", {"reason": reason})
    publish(D / "Q24_LOCAL_TRIAL_LEDGER.jsonl", b"\n".join(lines) + b"\n")
    audit.update(
        ledger_last=prev,
        ledger_rows=len(lines),
        paired_rows=len(pairs),
        registration=REG,
        provenance=reg["source"],
        local={n: sha(I / n) for n in ("portfolio.npz", "paired.csv")},
        scope="C8 only. Separate D ranks, signed quantity solve, event settlements and HHI. EQ targets and covariance inputs shared. 286 cash identities, 11 full books, 9 paired means and Holm on recorded raw p.",
    )
    output("Q24_VERIFICATION.json", audit)
    print(
        "PASS",
        len(lines),
        prev,
        np.max(
            [x["max_nav_funding_fee_quantity"] for x in audit["books"].values()], axis=0
        ),
    )


if __name__ == "__main__":
    main()
