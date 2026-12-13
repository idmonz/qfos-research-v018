"""Q21 receive-time state reuse. Conditional episodes are not observed private fills."""

from base25 import B, P, DAY, sys, np, csv, check, digest, ms, read, emit, save

sys.path.insert(0, str(P / "tools"))
import calendar21 as c


def main():
    dates = np.arange(ms("2026-09-01"), ms("2026-12-01"), DAY) // DAY
    calendar = {
        x["day"]: x
        for x in csv.DictReader((P / "calendar.csv").open(encoding="utf-8-sig"))
    }
    batch = {
        int(x["i"]): x
        for x in csv.DictReader((P / "batches.csv").open(encoding="utf-8-sig"))
    }
    stream = []
    for x in c.plan(B):
        if not x["eligible"]:
            continue
        r = read(c.e.path(B, x, "json"))
        b = batch[r["i"]]
        check(b["grid"] == r["grid_hash"], "index")
        stream.append(r)
    days = []
    tape = []
    for d in dates:
        left = d * 86400 - 64
        right = (d + 1) * 86400 + 1
        rows = [r for r in stream if r["ref"] + 3700 > left and r["ref"] < right]
        g, chain, f = c.merge(B, rows, left, right)
        ts = np.arange(left + 1, right + 1)
        good, dec, _ = c.masks(g, chain, f, ts)
        sel = slice(63, 63 + 86400)
        cal = calendar[c.iso(int(d))]
        check(int(good[sel].sum()) == int(cal["good"]), "quality parity")
        checks, groups = c.features(g)
        h = digest(
            np.column_stack([ts[sel], checks[sel], *[v[sel] for v in groups]])[dec[sel]]
            .astype("<f8")
            .tobytes()
        )
        check(h == cal["feature_sha256"], "feature parity")
        count = 0
        for sec in range(120, 86400, 300):
            j = 63 + sec
            if (
                not dec[j]
                or not good[j : j + 62].all()
                or np.any(chain[j : j + 62] != chain[j])
            ):
                continue
            count += 1
            levels = g[j + 1 : j + 62, 13:15] * 0.01
            bid, ask = levels[0]
            check(np.all(levels[:, 1] > levels[:, 0]) and bid > 0, "spread")
            lastbid, lastask = levels[-1]
            sign = int(np.sign(g[j - 59 : j + 1, 3].sum()))
            entry = ask if sign > 0 else bid
            end = lastbid if sign > 0 else lastask
            price = 0.001 * sign * (end - entry)
            fee = 0.0005 * 0.001 * abs(sign) * (entry + end)
            buy = np.flatnonzero(levels[1:31, 1] < bid)
            sell = np.flatnonzero(levels[1:31, 0] > ask)
            bi = int(buy[0] + 1) if len(buy) else 0
            si = int(sell[0] + 1) if len(sell) else 0
            q = int(bi > 0) - int(si > 0)
            exitpx = lastbid if q > 0 else lastask
            mmraw = 0.001 * (ask * (si > 0) - bid * (bi > 0) + q * exitpx)
            mmfee = 0.001 * (
                0.0002 * (bid * (bi > 0) + ask * (si > 0)) + 0.0005 * abs(q) * exitpx
            )
            tape.append(
                [
                    d,
                    sec,
                    sign,
                    bid,
                    ask,
                    lastbid,
                    lastask,
                    bi,
                    si,
                    q,
                    price,
                    fee,
                    mmraw,
                    mmfee,
                ]
            )
        days.append(
            dict(
                day=cal["day"],
                episodes=count,
                unusable=288 - count,
                feature_hash=h,
                qualified_day=int(cal["day_ok"]),
            )
        )
        if len(days) % 15 == 0:
            print(len(days), flush=True)
    a = np.array(tape)
    save("micro.npz", tape=a, days=dates)
    emit(
        "M3_QUALITY.json",
        dict(
            days=days,
            eligible=len(a),
            total=288 * len(days),
            nonzero_flow=int((a[:, 2] != 0).sum()),
            maker_buy=int((a[:, 7] > 0).sum()),
            maker_sell=int((a[:, 8] > 0).sum()),
            inventory_exits=int((a[:, 9] != 0).sum()),
            coverage="conditional on valid future quote streak. Invalid episodes excluded, not recorded as flat returns. No actual fill or full calendar qualification.",
        ),
    )
    print("PASS", len(a))


if __name__ == "__main__":
    main()
