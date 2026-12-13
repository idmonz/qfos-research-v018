"""Lossless raw retained in capture. Only integer-scaled positive MARKET is eligible for the diagnostic projection."""

from shared import *
import orjson, zipfile, tarfile, gzip, math
import numpy as np, pandas as pd
from collections import Counter
from decimal import Decimal
from sortedcontainers import SortedDict


def units(x, n):
    y = Decimal(x) * n
    check(y.is_finite() and y == int(y) and y >= 0, "scale")
    return int(y)


def classify(e):
    if e.get("e") != "trade":
        return "unknown"
    if e.get("X") == "NA" and e.get("p") == "0" and e.get("q") == "0":
        return "NA00"
    if e.get("X") != "MARKET":
        return "unknown"
    try:
        return (
            "MARKET"
            if units(e["p"], 100) > 0 and units(e["q"], 1000) > 0
            else "badMarket"
        )
    except (ValueError, KeyError, ArithmeticError, TypeError):
        return "badMarket"


def flow(b, a, B, A):
    return (
        (B[1] if B[0] >= b[0] else 0)
        - (b[1] if B[0] <= b[0] else 0)
        - (A[1] if A[0] <= a[0] else 0)
        + (a[1] if A[0] >= a[0] else 0)
    )


def qnt(x):
    return np.percentile(x, [0, 50, 95, 99, 100]).tolist()


def replay(d):
    q = load(d / "quality.json")
    check(
        q["export_manifest_sha256"]
        == sha(d / "rebuilt/export_manifest.json")
        == sha(Q / "export_manifest.json"),
        "Q19 pin",
    )
    from vault_core import read_shards

    read_shards(d / "rebuilt", load(Q / "export_manifest.json"))
    states = [
        x
        for f in sorted((d / "rebuilt").glob("M3_STATE_1M.*.json"))
        for x in load(f)["rows"]
    ]
    end = iter(states)
    ref = next(end)
    start = ref["interval_end_ms"] - 60000
    windows = q["m3"]["windows"]
    b, a = SortedDict(), SortedDict()

    def update(side, rows):
        for p, v in rows:
            p = units(p, 100)
            v = units(v, 1000)
            check(p > 0, "price")
            if v:
                side[p] = v
            else:
                side.pop(p, None)

    def top():
        return [b.peekitem(-i - 1) for i in range(20)], [
            a.peekitem(i) for i in range(20)
        ]

    prev = root = last = None
    rx = available = 0
    trade_id = None
    gaps = 0
    count = Counter()
    checks = 0
    with tarfile.open(d / "m3.tar") as arc:
        for j, obj in enumerate(q["m3"]["objects"]):
            path = d / f"batch={j}"
            path.mkdir()
            trades = []
            depth = []
            with arc.extractfile(f"m3/{j}.jsonl.gz") as f:
                check(
                    hashlib.file_digest(f, "sha256").hexdigest() == obj["batch_sha256"],
                    "raw",
                )
            with gzip.GzipFile(fileobj=arc.extractfile(f"m3/{j}.jsonl.gz")) as f:
                for ordinal, line in enumerate(f):
                    r = orjson.loads(line)
                    if r["type"] == "depth_snapshot":
                        check(root is None, "duplicate")
                        root = r["lastUpdateId"]
                        update(b, r["bids"])
                        update(a, r["asks"])
                        from export_research_vault import iso_ms

                        available = max(available, iso_ms(r["retrieved_at_utc"]))
                        continue
                    e = r["event"]
                    t = r["received_at_ms"]
                    T = e["T"]
                    E = e["E"]
                    check(t >= rx and t >= max(E, T), "clock")
                    rx = t
                    available = max(t, available)
                    while ref and available >= ref["interval_end_ms"]:
                        B, A = prev
                        for n in (1, 5, 10, 20):
                            for k, x in [("bid", B), ("ask", A)]:
                                check(
                                    sum(v for _, v in x[:n])
                                    == units(
                                        ref["depth_bid_ask_1_5_10_20"][str(n)][k], 1000
                                    ),
                                    "decimal depth",
                                )
                        check(
                            B[0][0] + A[0][0] == units(ref["midprice"], 200),
                            "decimal mid",
                        )
                        checks += 9
                        ref = next(end, None)
                    if e["e"] == "trade":
                        typ = classify(e)
                        i = e["t"]
                        check(trade_id is None or i > trade_id, "trade ID")
                        gaps += 0 if trade_id is None else i - trade_id - 1
                        trade_id = i
                        trades.append(
                            (
                                ordinal,
                                t,
                                available,
                                T,
                                E,
                                i,
                                typ,
                                e["X"],
                                e["p"],
                                e["q"],
                                e["m"],
                                units(e["p"], 100) if typ == "MARKET" else None,
                                units(e["q"], 1000) if typ == "MARKET" else None,
                            )
                        )
                    else:
                        check(
                            e["e"] == "depthUpdate"
                            and (
                                e["U"] <= root < e["u"]
                                if last is None
                                else last == e["pu"] < e["u"]
                            ),
                            "bridge",
                        )
                        last = e["u"]
                        update(b, e["b"])
                        update(a, e["a"])
                        B, A = top()
                        check(B[0][0] < A[0][0], "cross")
                        fs = [flow(*z) for z in zip(*prev, B, A)] if prev else [0] * 20
                        den = sum(s[0][1] for s in prev) if prev else 1
                        sizes = [
                            sum(v for _, v in s[:n])
                            for n in (1, 5, 10, 20)
                            for s in (B, A)
                        ]
                        depth.append(
                            (
                                ordinal,
                                t,
                                available,
                                T,
                                E,
                                last,
                                B[0][0],
                                A[0][0],
                                *sizes,
                                fs[0],
                                fs[0] / den,
                                *[sum(fs[:n]) / den for n in (5, 10, 20)],
                                *[
                                    v
                                    for side in (B, A)
                                    for level in side[:5]
                                    for v in level
                                ],
                            )
                        )
                        prev = B, A
            check(len(depth) + len(trades) + (j == 0) == obj["events"], "count")
            pd.DataFrame(
                trades, columns="row rx av T E id cls X raw_p raw_q maker p q".split()
            ).to_parquet(path / "trades.parquet", index=False)
            pd.DataFrame(
                depth,
                columns="row rx av T E u bid ask b1 a1 b5 a5 b10 a10 b20 a20 ofi ofiN f5 f10 f20".split()
                + [f"{s}{k}{i}" for s in "ba" for i in range(5) for k in "pv"],
            ).to_parquet(path / "depth.parquet", index=False)
            print("streamed", j, flush=True)
    check(ref is None, "truncated")
    return dict(
        decimal_checks=checks,
        missing_ids=gaps,
        windows=windows,
        first=start,
        minutes=len(states),
    )


def read(d, k):
    return pd.concat(
        [
            pd.read_parquet(d / f"batch={i}/{k}.parquet").assign(batch=i)
            for i in range(4)
        ],
        ignore_index=True,
    )


def archive(d, k, lo, hi):
    z = d / (k + ".zip")
    check(sha(z) == (d / (k + ".CHECKSUM")).read_text().split()[0], "vision checksum")
    col = "id" if k == "trades" else "first_trade_id"
    return pd.concat(
        [x[(x[col] >= lo) & (x[col] <= hi)] for x in pd.read_csv(z, chunksize=200000)],
        ignore_index=True,
    )


def audit(d, info):
    tr = read(d, "trades")
    dep = read(d, "depth")
    m = tr.cls == "MARKET"
    n = tr.cls == "NA00"
    lo, hi = tr.id.min(), tr.id.max()
    v = archive(d, "trades", lo, hi).set_index("id")
    check(v.index.is_unique, "duplicates")
    vv = v.reindex(tr.id)
    pos = vv.price.gt(0) & vv.qty.gt(0)
    result = np.select(
        [vv.price.isna(), pos, (vv.price == 0) & (vv.qty == 0)],
        ["absent", "positive", "zeros"],
        "other",
    )
    agree = (
        (tr.p.values == np.rint(vv.price.values * 100))
        & (tr.q.values == np.rint(vv.qty.values * 1000))
        & (tr.maker.values == vv.is_buyer_maker.values)
        & (tr["T"].values == vv.time.values)
    )
    agg = archive(d, "aggTrades", lo, hi)
    agg = agg[agg.last_trade_id <= hi].sort_values("first_trade_id")
    l = tr.id.searchsorted(agg.first_trade_id)
    r = tr.id.searchsorted(agg.last_trade_id, side="right")
    cs = np.r_[0, tr.q.fillna(0).cumsum()]
    qty = cs[r] - cs[l]
    aq = np.rint(agg.quantity.values * 1000)
    hit = np.zeros(len(tr) + 1, int)
    np.add.at(hit, l, 1)
    np.add.at(hit, r, -1)
    hit = hit.cumsum()[:-1]
    info.update(
        classes=tr.cls.value_counts().to_dict(),
        by_batch=pd.crosstab(tr.batch, tr.cls).to_dict(),
        matched_archive=pd.crosstab(tr.cls, result).to_dict(),
        market_field_mismatches=int((m & ~agree).sum()),
        archive_rows=len(v),
        extra_archive_ids=int((~v.index.isin(tr.id)).sum()),
        market_mBTC=int(tr.q.sum()),
        vision_mBTC=int(round(v.qty.sum() * 1000)),
        agg_complete_groups=len(l),
        agg_qty_diff_groups=int((qty != aq).sum()),
        agg_complete_mBTC=int(aq.sum()),
        market_same_range_mBTC=int(qty.sum()),
        agg_id_coverage=pd.crosstab(tr.cls, hit).to_dict(),
        marker_maker=int(tr.maker[n].sum()),
        clock_ms={},
        pilot={},
    )
    for label, x in [("book", dep), ("trades", tr[m]), ("markers", tr[n])]:
        info["clock_ms"][label] = dict(
            rx_E=qnt(x.rx - x.E),
            E_T=qnt(x.E - x["T"]),
            T_reversals=int((x["T"].diff() < 0).sum()),
        )
    for k, w in info["windows"].items():
        x = dep[(dep.av >= w["start_ms"]) & (dep.av < w["end_ms"])]
        info["pilot"][k] = dict(
            updates=len(x),
            ofi_BTC=float(x.ofi.sum() / 1000),
            norm=float(x.ofiN.sum()),
            absolute_BTC=float(x.ofi.abs().sum() / 1000),
        )
    start = info["first"]
    stop = start + 60000 * info["minutes"]
    grid = tr[(tr.av >= start) & (tr.av < stop)].copy()
    grid["minute"] = (grid.av - start) // 60000
    grid["unknown"] = ~grid.cls.isin(["MARKET", "NA00"])
    grid["marker"] = grid.cls == "NA00"
    grid["signed"] = grid.q * np.where(grid.maker, -1, 1)
    minutes = grid.groupby("minute").agg(
        unknown=("unknown", "sum"),
        markers=("marker", "sum"),
        market=("q", "count"),
        volume=("q", "sum"),
        signed=("signed", "sum"),
    )
    check(len(minutes) == 239, "minute coverage")
    minutes.to_parquet(d / "conditional_market_only.parquet")
    info["minute_QA"] = dict(
        old_masked=int((minutes.markers > 0).sum()),
        conditional_observable=int(
            ((minutes.market > 0) & (minutes.unknown == 0)).sum()
        ),
        official_unmasked=0,
        markers_by_activity_half=minutes.groupby(
            minutes.market >= minutes.market.median()
        )
        .markers.sum()
        .tolist(),
    )
    dump(d / "wire.json", info)


if __name__ == "__main__":
    d = Path(sys.argv[1])
    audit(d, replay(d))
