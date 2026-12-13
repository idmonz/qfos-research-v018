"""Public GET only. Cache original payloads locally, keep query receipts and hashes."""

import json, hashlib, datetime as dt, urllib.request, time
from pathlib import Path

D = Path(__file__).resolve().parent
P = D / "internal/public"


def utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def ms(y):
    return int(
        dt.datetime.fromisoformat(y).replace(tzinfo=dt.timezone.utc).timestamp() * 1000
    )


def grab(name, url):
    p = P / name
    rec = P / (name + ".receipt")
    if rec.exists():
        x = json.loads(rec.read_bytes())
        if x["url"] != url or hashlib.sha256(p.read_bytes()).hexdigest() != x["sha256"]:
            raise ValueError(name)
        return p.read_bytes()
    for i in range(3):
        try:
            t = utc()
            with urllib.request.urlopen(
                urllib.request.Request(
                    url, headers={"User-Agent": "QFOS Offline Research"}
                ),
                timeout=15,
            ) as f:
                b = f.read()
            r = utc()
            if name.endswith(".json"):
                j = json.loads(b)
                if j.get("code", "0") != "0" or "error" in j:
                    raise ValueError(name)
            p.write_bytes(b)
            rec.write_bytes(
                json.dumps(
                    dict(
                        url=url,
                        requested=t,
                        received=r,
                        sha256=hashlib.sha256(b).hexdigest(),
                        bytes=len(b),
                    )
                ).encode()
            )
            return b
        except Exception as err:
            print(name, type(err).__name__, flush=True)
            time.sleep(1 + i)
    raise ValueError("blocked " + name)


def main():
    P.mkdir(parents=True, exist_ok=True)
    start = ms("2025-01-01")
    end = ms("2026-08-01")
    try:
        cursor = end
        for i in range(55):
            name = f"okx_{i:02}.json"
            rows = json.loads(
                grab(
                    name,
                    "https://www.okx.com/api/v5/market/history-candles?instId=BTC-USDT&bar=4H&limit=100&after="
                    + str(cursor),
                )
            )["data"]
            cut = min(int(row[0]) for row in rows)
            if cut >= cursor:
                raise ValueError("nonmonotone")
            cursor = cut
            if cursor <= start:
                break
            time.sleep(0.12)
        print("OKX", i + 1, cursor, flush=True)
    except Exception as err:
        print("OKX blocked", str(err)[:45])
    try:
        for i, a in enumerate(range(start, end, 140 * 86400000)):
            url = f"https://www.deribit.com/api/v2/public/get_volatility_index_data?currency=BTC&start_timestamp={a}&end_timestamp={min(a + 140 * 86400000, end)}&resolution=1D"
            rows = json.loads(grab(f"dvol_{i}.json", url))["result"]["data"]
            print("DVOL", len(rows), flush=True)
    except Exception as err:
        print("DVOL blocked", type(err).__name__)
    for y in (2024, 2025, 2026):
        url = f"https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv"
        grab("yield" + str(y) + ".csv", url)


if __name__ == "__main__":
    main()
