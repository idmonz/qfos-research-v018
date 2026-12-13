"""Independent cross-checks for frozen Q23. No optimizer or additional comparison."""

from experiment import (
    D,
    I,
    Q,
    reg,
    sha,
    read,
    dataset,
    np,
    check,
    output,
    publish,
    canon,
    csv,
    hashlib,
)
from bisect import bisect_left
from math import fsum
from datetime import datetime, timezone


def check_signals(ctx, f):
    data, w, o, fc, s, t, ts = ctx
    c = np.array([[x[4] for x in v["perp"]] for v in data.values()]).T
    l = np.diff(np.log(c), axis=0)
    scores = {}
    errors = []
    for i in range(-7, len(ts) - 1):
        date = int(ts[0]) + 86400000 * i
        j = t + i - 1
        if (
            datetime.fromtimestamp(
                (int(date) - 86400000) / 1000, timezone.utc
            ).weekday()
            == 0
        ):
            r = l[j - 91 : j - 1]
            u = r.mean(axis=1)
            a = np.array(
                [
                    sum(m * y for m, y in zip(u, col) if m < 0)
                    / sum(m * m for m in u if m < 0)
                    - sum(m * y for m, y in zip(u, col) if m > 0)
                    / sum(m * m for m in u if m > 0)
                    for col in r.T
                ]
            )
            X = np.stack([np.ones(8), s[j].sum(1)], axis=1)
            for k, x in [("A", a), ("L", -np.maximum(0, r[-30:].max(0)))]:
                order = sorted(range(8), key=lambda v: -x[v])
                target = np.array(
                    [
                        0.25 if v in order[:2] else -0.25 if v in order[-2:] else 0.0
                        for v in range(8)
                    ]
                )
                z = target - X @ np.linalg.lstsq(X, target, rcond=None)[0]
                scores[k] = z / abs(z).sum()
        if i < 0:
            continue
        for k, z in scores.items():
            p = z * min(1, 0.06 / np.sqrt(365 * z @ s[j] @ z))
            errors.append(abs(f[k][i] - p).max())
    check(len(errors) == 2130 and max(errors) < 1e-10, "rank")
    return max(errors)


def main():
    ctx = dataset()
    data, w, o, fc, s, t, ts = ctx
    with np.load(I / "books.npz") as book:
        z = {n: book[n] for n in book.files}
    report = {
        "signal_error": check_signals(ctx, {k: z[k + "_target"] for k in "AL"}),
        "books": {},
        "assumptions": "independent rank projection, exact signed trade solution, direct settlement integration, shared C8 data, targets for composites conditional on C7",
    }
    clk = ts.tolist()
    events = [[] for _ in ts[:-1]]
    for j, v in enumerate(data.values()):
        for time, rate, mark in v["f"]:
            i = bisect_left(clk, time) - 1
            if 0 <= i < len(events):
                events[i].append((j, rate, mark))
    names = [n[:-7] for n in z if n.endswith("_ledger")]
    for key in names:
        a = z[key + "_ledger"]
        target = z[key + "_target"]
        cash = 10000.0
        old = np.zeros(8)
        diff = []
        for i, weight in enumerate(target):
            p = o[t + i]
            end = o[t + i + 1]
            pos = old * p
            eq = cash
            for count in range(10):
                sign = np.sign(weight * eq - pos)
                eq = (cash + 0.0005 * (pos @ sign)) / (1 + 0.0005 * (weight @ sign))
                if np.array_equal(sign, np.sign(weight * eq - pos)):
                    break
            q = weight * eq / p
            funding = fsum(-q[j] * r * m for j, r, m in events[i])
            fee = 0.0005 * (
                abs((q - old) * p).sum()
                + (abs(q * end).sum() if i == len(a) - 1 else 0)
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
        error = np.max(diff, axis=0)
        check(max(error) < 1e-7 and error[-1] < 1e-9, key)
        report["books"][key] = dict(
            nav_funding_fee_qty=error.tolist(),
            target=hashlib.sha256(target.tobytes()).hexdigest(),
            ledger=hashlib.sha256(a.tobytes()).hexdigest(),
        )
    stat = read(D / "Q23_STATS.json")
    with (I / "pairs.csv").open() as f:
        rows = list(csv.DictReader(f))
    ps = sorted(v["block"]["14"]["p"] for v in stat.values())
    for k, v in stat.items():
        r = [x for x in rows if x["arm"] == k]
        check([int(x["utc"]) for x in r] == clk[:-1], k)
        delta = (
            fsum(float(x["candidate"]) - float(x["base"]) for x in r) * 36500 / len(r)
        )
        h = min(
            1, max((8 - j) * p for j, p in enumerate(ps) if p <= v["block"]["14"]["p"])
        )
        check(
            abs(v["annual_pp"] - delta) < 1e-9 and abs(h - v["holm"]) < 1e-10, "stats"
        )
    report.update(
        funding_events=sum(map(len, events)),
        paired=len(rows),
        private_files={x: sha(I / x) for x in ["books.npz", "pairs.csv"]},
        registration=sha(D / "Q23_PREREGISTRATION.json"),
    )
    output("Q23_VERIFICATION.json", report)
    lines = []

    def record(kind, arm, detail):
        lines.append(
            canon(
                dict(
                    kind=kind,
                    arm=arm,
                    parent=reg["parent"],
                    seq=len(lines) + 1,
                    previous=hashlib.sha256(lines[-1]).hexdigest()
                    if lines
                    else reg["Q22"]["Q22_LOCAL_TRIAL_LEDGER.jsonl"],
                    authority=0,
                    registration=report["registration"],
                    detail=detail,
                )
            )
        )

    for k, v in stat.items():
        record(
            "standalone" if len(k) == 1 else "increment",
            k,
            dict(
                passed=v["screen"],
                holm=v["holm"],
                effect=v["annual_pp"],
                result=sha(D / "Q23_STATS.json"),
            ),
        )
    for k in ("EQ1", "EQ2"):
        record("parity", k, report["books"][k])
        record("diagnostic", k + "_HEDGE", report["books"][k + "_HEDGE"])
    for k, r in [
        ("U09", "no independent pool or selection window"),
        ("U10", "U09 missing and execution unproven"),
        ("C11-12", "original high frequency clock absent"),
        ("Grid", "queue and full inventory execution missing"),
        ("MM", "no maker queue, cancel and hedge proof"),
        ("Carry", "no synchronous two-sided quotes"),
        ("Options", "no eligible chain and exercise marks"),
    ]:
        record("blocked", k, dict(reason=r, result=None))
    for n in ["Q23_MATCHED_CONTROLS.csv", "Q23_COST_AND_CAPITAL_EFFICIENCY.csv"]:
        with (D / n).open() as f:
            for j, x in enumerate(csv.DictReader(f)):
                record(
                    "diagnostic_cell",
                    x.get("arm", x.get("model")),
                    dict(file=n, index=j, digest=hashlib.sha256(canon(x)).hexdigest()),
                )
    publish(D / "Q23_LOCAL_TRIAL_LEDGER.jsonl", b"\n".join(lines) + b"\n")
    print(
        len(names),
        report["signal_error"],
        max(max(v["nav_funding_fee_qty"]) for v in report["books"].values()),
        len(lines),
    )


if __name__ == "__main__":
    main()
