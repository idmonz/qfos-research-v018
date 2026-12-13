"""Pre-entry eligibility precedes post-decision quote checks."""

from common26 import b, np, emit, save, table, check, P, read
from micro25 import c
from lab_toxicity import percentile90
from collections import Counter


def main():
    stream = []
    for x in c.plan(b.B):
        if x["eligible"]:
            stream.append(read(c.e.path(b.B, x, "json")))
    rule = next(a for a in read(P / "perp.json")["symbols"] if a["symbol"] == "BTCUSDT")
    filters = {x["filterType"]: x for x in rule["filters"]}
    tick = float(filters["PRICE_FILTER"]["tickSize"])
    lot = float(filters["LOT_SIZE"]["stepSize"])
    minval = float(filters["MIN_NOTIONAL"]["notional"])
    days = np.arange(b.ms("2026-09-01"), b.ms("2026-12-01"), b.DAY) // b.DAY
    past = []
    rows = []
    events = []
    counts = Counter()
    for d in days:
        left = d * 86400 - 64
        right = (d + 1) * 86400 + 1
        g, chain, f = c.merge(
            b.B,
            [r for r in stream if r["ref"] + 3700 > left and r["ref"] < right],
            left,
            right,
        )
        good, dec, _ = c.masks(g, chain, f, np.arange(left + 1, right + 1))
        mid = (g[:, 13] + g[:, 14]) * 0.005
        gain = fee = low = high = 0.0
        cnt = Counter()
        for sec in range(120, 86400, 300):
            j = 63 + sec
            if not dec[j]:
                cnt["pre_missing"] += 1
                continue
            flow = int(g[j - 59 : j + 1, 3].sum())
            threshold = percentile90(past)
            past.append(abs(flow))
            if threshold is None:
                cnt["warm"] += 1
                continue
            if abs(flow) <= threshold or (mid[j] - mid[j - 60]) * flow > 0:
                cnt["no_signal"] += 1
                continue
            cnt["signal"] += 1
            side = -np.sign(flow)
            if not good[j + 1] or chain[j + 1] != chain[j]:
                cnt["entry_gap"] += 1
                continue
            book = g[j + 1 : j + 62, 13:15] * 0.01
            b0, a0 = book[0]
            entry = a0 if side > 0 else b0
            if (
                entry * 0.001 < minval
                or lot > 0.001
                or abs(entry / tick - round(entry / tick)) > 1e-6
            ):
                cnt["current_rule_conflict"] += 1
            if not good[j + 2 : j + 62].all() or np.any(
                chain[j + 2 : j + 62] != chain[j]
            ):
                cnt["post_gap"] += 1
                cnt["resync"] += int(np.any(chain[j + 2 : j + 62] != chain[j]))
                continue
            check(np.all(book[:, 0] < book[:, 1]), "BBO")
            exitpx = book[-1, 0 if side > 0 else 1]
            gross = 0.001 * side * (exitpx - entry)
            cost = 0.001 * 0.0005 * (entry + exitpx)
            px = b0 if side > 0 else a0
            crossed = (book[1:33, 1] < px) if side > 0 else (book[1:33, 0] > px)
            has = bool(crossed.any())
            cnt["trade_through" if has else "no_cross"] += 1
            cnt["cancel_race"] += int(has and not crossed[:30].any())
            bound = 0.001 * (side * (exitpx - px) - 0.0002 * px - 0.0005 * exitpx)
            low += min(0, bound)
            high += max(0, bound)
            events.append([d, sec, side, entry, exitpx, px, has, gross, cost, bound])
            gain += gross
            fee += cost
            cnt["priced"] += 1
        counts.update(cnt)
        rows.append(
            dict(
                day=c.iso(int(d)),
                **{
                    k: cnt[k]
                    for k in "pre_missing warm no_signal signal entry_gap post_gap resync priced trade_through no_cross cancel_race current_rule_conflict".split()
                },
                gross=gain,
                fee=fee,
                net_known=gain - fee,
                passive_low=low,
                passive_high=high,
            )
        )
    check(
        sum(counts[k] for k in ["pre_missing", "warm", "no_signal", "signal"]) == 26208,
        "all decisions",
    )
    check(
        sum(counts[k] for k in ["priced", "entry_gap", "post_gap"]) == counts["signal"],
        "all signals",
    )
    table("EXECUTION_DAYS.csv", rows)
    save("micro26.npz", dict(events=np.array(events)))
    result = dict(
        counts=counts,
        totals={
            k: sum(x[k] for x in rows)
            for k in ["gross", "fee", "net_known", "passive_low", "passive_high"]
        },
        tick=tick,
        lot=lot,
        min_notional=minval,
        source="current snapshot only",
        identified=False,
        conditional="0 to full at fixed quote, observed exit, any queue position. No global bound for lost exit or slippage. No-cross is not proof of no fill.",
    )
    emit("EXECUTION.json", result)
    print(result)


if __name__ == "__main__":
    main()
