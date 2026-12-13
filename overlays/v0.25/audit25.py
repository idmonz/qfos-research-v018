"""Independent trade cash + ending marks, direct funding event walk. No simulator imports."""

from base25 import (
    D,
    B,
    I,
    S,
    sys,
    reg,
    REG,
    np,
    load,
    parent,
    read,
    check,
    csv,
    digest,
    sha,
    canon,
    write,
    table,
    emit,
)

sys.path.insert(0, str(B / "parent/package/code"))
from dataset_v11 import verify


def flows(q, p, n):
    # Aggregate fills, assign terminal liquidation to final day. Carry marked inventory across resets.
    delta = np.diff(q, prepend=0.0, append=0.0)
    daily = (delta * p)[:-1].reshape(n, -1)
    closing = q.reshape(n, -1)[:-1, -1] * p[:: daily.shape[1]][1:-1]
    pnl = np.diff(np.r_[0.0, closing, 0.0]) - daily.sum(axis=1)
    turnover = abs(daily).sum(axis=1)
    pnl[-1] -= delta[-1] * p[-1]
    turnover[-1] += abs(delta[-1] * p[-1])
    return pnl, turnover


def episodes(t, days, name):
    out = np.zeros((len(days), 2))
    for day, sec, s, b, a, eb, ea, l, r, inv, *_ in t:
        if name == "MM":
            z = int(l != 0) - int(r != 0)
            check(z == inv, "inventory")
            fills = [
                (int(l != 0), b, 2),
                (-int(r != 0), a, 2),
                (-z, eb if z > 0 else ea, 5),
            ]
        else:
            fills = [(s, a if s > 0 else b, 5), (-s, eb if s > 0 else ea, 5)]
        for q, p, k in fills:
            out[int(day - days[0])] += [-0.001 * q * p, abs(q) * p * k / 1e7]
    return out


def run():
    data, _ = verify(B / "parent/package/datasets/C8/perp")
    m = load("market.npz")
    t = load("micro.npz")
    ep = {k: episodes(t["tape"], t["days"], k) for k in ("MM", "M3FLOW")}
    check(
        digest((S / "Q24S_LOCAL_TRIAL_LEDGER.jsonl").read_bytes().splitlines()[-1])
        == reg["previous"],
        "original tail",
    )
    lines = []

    def add(kind, k, x):
        prev = digest(lines[-1]) if lines else reg["previous"]
        lines.append(
            canon(
                dict(
                    seq=326 + len(lines),
                    previous=prev,
                    registration=REG,
                    model=k,
                    kind=kind,
                    result=x,
                    authority=0,
                )
            )
        )

    stats = read("Q25_STATISTICS.json")
    for k, x in stats.items():
        add("registered", k, x)
    errors = {}
    memory = []
    for micro, cache, file in [
        (False, "books.npz", "ECONOMIC_RESULTS.csv"),
        (True, "m3books.npz", "M3_CONDITIONAL.csv"),
    ]:
        books = load(cache)
        ts = books["ts"]
        n = len(ts) - 1
        par = parent(ts)
        grid = ts[0] + np.arange(n * 96 + 1) * 900000
        j = np.searchsorted(m["clock"], ts[0])
        if not micro:
            check(np.array_equal(grid, m["clock"][j:]), "reset")
        streams = []
        for a in data.values():
            o = {v[0]: v[1] for v in a["perp"]}
            ticks = np.array(
                [
                    (at, rate * price)
                    for at, rate, price in a["f"]
                    if ts[0] < at <= ts[-1]
                ]
            )
            check(
                np.array_equal(
                    np.floor_divide(ticks[:, 0], 28800000),
                    np.arange(
                        ts[0] // 28800000 + int(not micro),
                        ts[-1] // 28800000 + int(micro),
                    ),
                ),
                "settlements",
            )
            streams.append(
                (
                    np.asarray([o[d] for d in ts]),
                    np.searchsorted(grid, ticks[:, 0]) - 1,
                    ticks[:, 1],
                )
            )
        with (D / file).open() as f:
            rows = list(csv.DictReader(f))
        for row in rows:
            k = row["model"]
            a, _, suffix = k.partition("_")
            eq = a in ["EQ1", "EQ2"]
            leg = suffix if eq or micro else k
            scale = (
                (
                    1
                    if leg in ("", "REF")
                    else 0.75
                    if leg in ("RESERVE", "CASH")
                    else 0.875
                )
                if eq
                else 0
            )
            core = (
                par[a][:, 9:17] * par[a + "_scale"] * scale if eq else np.zeros((n, 8))
            )
            q = np.zeros((96 * n, 3))
            if leg + "_q" in books:
                q = books[leg + "_q"] * (0.125 if eq else 1.0)
            price, fund, fee, interest = np.zeros((4, n))
            for idx, (p, ix, charge) in enumerate(streams):
                qty = core[:, idx]
                if idx == 0 and not micro:
                    qty = np.repeat(qty, 96) + q[:, 0]
                    p = m["um"][j:, 1]
                    at = ix
                else:
                    at = ix // 96
                cash, tr = flows(qty, p, n)
                price += cash
                fee += tr * 0.0005
                np.add.at(fund, ix // 96, -qty[at] * charge)
            if not micro:
                for qty, p in [
                    (q[::16, 1], m["okx"][j // 16 :, 1]),
                    (q[:, 2], m["spot"][j:, 1]),
                ]:
                    cash, tr = flows(qty, p, n)
                    price += cash
                    fee += tr * 0.001
                if leg == "CASH":
                    interest = (
                        2000 / 365 * np.clip(m["rates"][j // 96 : -1] - 0.01, 0, None)
                    )
                    fee[[0, -1]] += 2
                    check(books[k][0, :, 9].min() >= 0, "reserve")
            elif leg in ep:
                extra = ep[leg] * (0.125 if eq else 1.0)
                price += extra[:, 0]
                fee += extra[:, 1]
            for mult, ledger in enumerate(books[k], 1):
                nav = 10000 + (price + fund + interest - fee * mult).cumsum()
                diff = np.max(
                    abs(
                        ledger[:, [0, 1, 2, 3, 4, 6]]
                        - np.c_[
                            nav,
                            nav / np.r_[10000, nav[:-1]] - 1,
                            price,
                            fund,
                            fee * mult,
                            interest,
                        ]
                    )
                )
                check(
                    diff < 1e-7
                    and abs(
                        nav[-1]
                        - 10000
                        - float(row["net_USDT" if mult == 1 else "double_net"])
                    )
                    < 1e-7,
                    k,
                )
                errors[k + "_" + str(mult)] = diff
                add(
                    "account" if mult == 1 else "fee_stress",
                    k,
                    dict(
                        source=file,
                        fee_factor=mult,
                        daily_hash=digest(ledger.astype("<f8").tobytes()),
                        net=float(nav[-1] - 10000),
                    ),
                )
            memory.append(
                dict(
                    model="Q25_" + k,
                    scope="conditional" if micro else "historical",
                    source=file,
                    sha256=sha(D / file),
                    authority=0,
                    **{a: b for a, b in row.items() if a != "model"},
                )
            )
    table("Q25_MEMORY.csv", memory)
    for x in csv.DictReader((D / "DVOL_DIAGNOSTIC.csv").open()):
        add("diagnostic", "DVOL", x)
    for k, v in [
        (
            "settlements",
            "audit count assertion corrected for exchange timestamp offsets, no change to booked funding",
        ),
        ("FRED", "timeout, Treasury daily 3 Mo proxy"),
        ("calendar", "index key wrong, corrected to i before estimate"),
        ("Git", "alternates LF path correction before publication"),
    ]:
        add("implementation_stop", k, v)
    write("Q25_LOCAL_TRIAL_LEDGER.jsonl", b"\n".join(lines) + b"\n")
    emit(
        "Q25_ACCOUNTING.json",
        dict(
            previous=reg["previous"],
            tail=digest(lines[-1]),
            rows=len(lines),
            max_error=max(errors.values()),
            checked=len(errors),
            errors=errors,
            scope="Daily revaluation from same quantity and BBO tapes, independent trades, event settlements, no broker execution verification.",
            hashes={
                k: sha(I / k)
                for k in ["market.npz", "micro.npz", "books.npz", "m3books.npz"]
            },
        ),
    )
    print(len(lines), len(errors), max(errors.values()), digest(lines[-1]))


if __name__ == "__main__":
    run()
