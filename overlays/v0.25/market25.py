"""Input-only screen. Use complete clocks and exact settlement times, no interpolation."""

from base25 import D, I, W, B, DAY, sys, np, ms, sha, read, save, dt, check, emit, csv
from zipfile import ZipFile
import pandas as pd

root = W / "data/qfos_f7_spot_perp_vol_term_v1/raw/binance_vision"
start = ms("2025-01-01")
stop = ms("2026-07-31")
begin = ms("2025-02-01")
step = 900000


def main():
    proof = {}
    cache = {}
    stamps = np.arange(start, stop + 1, step)
    for src in ["um", "spot"]:
        months = []
        for p in sorted((root / src).rglob("BTCUSDT-15m-*.zip")):
            if not "2025-01" <= p.stem[-7:] <= "2026-07":
                continue
            h = sha(p)
            check(h == p.with_suffix(".zip.CHECKSUM").read_text().split()[0], p.name)
            proof[src + "/" + p.name] = h
            with ZipFile(p) as z:
                check(len(z.namelist()) == 1, "one")
                with z.open(z.namelist()[0]) as f:
                    tab = pd.read_csv(
                        f,
                        header=None,
                        skiprows=int(src == "um"),
                        usecols=[0, 1, 2, 3, 4, 6, 7, 10],
                    )
                div = 1000 if src == "spot" else 1
                check(
                    ((tab[6] - tab[0] + 1) == step * div).all()
                    and (tab[0] % div == 0).all(),
                    "time scale",
                )
                tab[0] = tab[0] // div
                months.append(tab[[0, 1, 2, 3, 4, 7, 10]].to_numpy(float))
        v = np.vstack(months)[: len(stamps)]
        check(
            len(months) == 19
            and np.array_equal(v[:, 0], stamps)
            and np.isfinite(v).all(),
            src + " interval",
        )
        check(
            np.all(v[:, 1:5] > 0)
            and np.all(v[:, 2] >= v[:, 3])
            and np.all(v[:, 5] >= v[:, 6])
            and np.all(v[:, 5] > 0),
            "bounds",
        )
        cache[src] = v
    for f in (I / "public").glob("*.receipt"):
        rec = read(f)
        check(sha(f.with_suffix("")) == rec["sha256"], "external")
        proof[f.stem] = rec

    def index(prefix):
        lookup = {}
        for p in (I / "public").glob(prefix + "*.json"):
            obj = read(p)
            for v in obj.get("result", obj)["data"]:
                ts = int(v[0])
                if ts < start or ts > stop:
                    continue
                if ts in lookup:
                    check(v == lookup[ts], "revision")
                lookup[ts] = v
        return lookup

    for n, clock in [("okx", stamps[::16]), ("dvol", stamps[::96])]:
        a = index(n)
        missing = [int(j) for j in clock if j not in a]
        check(not missing, (n, len(missing), missing[:2]))
        rows = np.array([a[j] for j in clock], float)
        check(np.isfinite(rows).all() and (rows[:, 1:5] > 0).all(), "prices")
        if n == "okx":
            check(np.all(rows[:, -1] == 1), "unfinished")
        cache[n] = rows
    rates = {}
    for p in sorted((I / "public").glob("yield*.csv")):
        for x in csv.DictReader(p.open(encoding="utf-8-sig")):
            date = ms(dt.datetime.strptime(x["Date"], "%m/%d/%Y").date().isoformat())
            if date <= stop and x["3 Mo"]:
                rates[date] = float(x["3 Mo"]) / 100
    day = stamps[::96]
    known = np.array([max(t for t in rates if t <= j - 3 * DAY) for j in day])
    check(max(day - known) <= 10 * DAY, "rate age")
    cache["rates"] = np.array([rates[t] for t in known])
    cache["release_proxy"] = known
    sys.path.insert(0, str(B / "parent/package/code"))
    from dataset_v11 import verify

    inputs = read(D.parent / "v0.22/Q22_SOURCE_LOCK.json")["local_files"]
    for p, h in inputs.items():
        if "/C8/" in p:
            check(sha(W / p) == h, p)
            proof[p.split("/C8/")[1]] = h
    data, _ = verify(B / "parent/package/datasets/C8/perp")
    check(list(data)[0] == "BTCUSDT", "column")
    cash = np.zeros((len(day) - 1, 8))
    unit = np.zeros(len(stamps) - 1)
    count = 0
    for j, v in enumerate(data.values()):
        bars = {r[0]: float(r[1]) for r in v["perp"]}
        if j == 0:
            cache["open8"] = np.empty((len(day), 8))
        cache["open8"][:, j] = [bars[k] for k in day]
        for tt, r, mark in v["f"]:
            if start < tt <= stop:
                check(mark is not None, "mark")
                cash[np.searchsorted(day, tt) - 1, j] += mark * r
                if j == 0:
                    unit[np.searchsorted(stamps, tt) - 1] += r * mark
                count += 1
        if j == 0:
            cache["funds"] = np.array(
                [(tt, r, k) for tt, r, k in v["f"] if start < tt <= stop], float
            )
    check(
        count == (len(day) - 1) * 24
        and np.allclose(unit.reshape(-1, 96).sum(1), cash[:, 0]),
        "funding",
    )
    mismatch = abs(cache["um"][::96, 1] - cache["open8"][:, 0])
    print("daily px error", mismatch.max(), sum(mismatch > 1e-7))
    cache.update(clock=stamps, carry8=cash, unit=unit)
    save("market.npz", **cache)
    emit(
        "DATA_RECEIPTS.json",
        dict(
            sources=proof,
            start=start,
            stop=stop,
            begin=begin,
            rows={k: len(x) for k, x in cache.items()},
            funding_events=count,
            BTC_daily_mismatch=int(sum(mismatch > 1e-7)),
            max_price_gap=float(max(mismatch)),
            max_rate_age=float(max(day - known) / DAY),
            market_hash=sha(I / "market.npz"),
        ),
    )
    print("PASS", len(proof), len(stamps), count)


if __name__ == "__main__":
    main()
