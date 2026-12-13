"""Public archive and one engineering snapshot. No account calls."""

import concurrent.futures as cf, hashlib, json, time, urllib.request
from pathlib import Path

D = Path(__file__).resolve().parent
R = D / "internal/public"


def fetch(n, url, checksum=False):
    p = R / n
    r = R / (n + ".receipt")
    if r.exists():
        a = json.loads(r.read_bytes())
        assert (
            a["url"] == url
            and a["sha256"] == hashlib.sha256(p.read_bytes()).hexdigest()
        )
        return p.read_bytes()

    def get(u):
        with urllib.request.urlopen(
            urllib.request.Request(u, headers={"User-Agent": "QFOS Offline Research"}),
            timeout=15,
        ) as z:
            return z.read()

    t = time.time_ns() // 1000000
    data = get(url)
    end = time.time_ns() // 1000000
    h = hashlib.sha256(data).hexdigest()
    if checksum:
        assert get(url + ".CHECKSUM").decode().split()[0] == h
    p.write_bytes(data)
    r.write_text(
        json.dumps(dict(sent=t, received=end, url=url, sha256=h, checksum=checksum))
    )
    return data


def archive(arg):
    kind, month = arg
    sub = "" if kind == "fundingRate" else "1h/"
    url = f"https://data.binance.vision/data/futures/cm/monthly/{kind}/BTCUSD_PERP/{sub}BTCUSD_PERP-{kind if not sub else '1h'}-{month}.zip"
    for i in range(3):
        try:
            fetch(kind + month + ".zip", url, True)
            return
        except Exception as e:
            print(kind, month, type(e).__name__, flush=True)
            time.sleep(i + 1)


def capture():
    base = "https://www.deribit.com/api/v2/public/"
    contracts = json.loads(
        fetch(
            "options.json",
            base + "get_instruments?currency=BTC&kind=option&expired=false",
        )
    )["result"]
    btc = json.loads(
        fetch(
            "hedge.json", base + "get_order_book?instrument_name=BTC-PERPETUAL&depth=5"
        )
    )["result"]
    price = btc["index_price"]
    valid = [
        x
        for x in contracts
        if x["option_type"] == "call"
        and x["is_active"]
        and x["expiration_timestamp"] >= btc["timestamp"] + 7 * 86400000
    ]
    inst = min(
        valid, key=lambda x: (x["expiration_timestamp"], abs(x["strike"] - price))
    )
    opt = json.loads(
        fetch(
            "call.json",
            base
            + "get_order_book?instrument_name="
            + inst["instrument_name"]
            + "&depth=5",
        )
    )["result"]
    print(inst["instrument_name"], bool(opt["bids"]), bool(opt["asks"]), flush=True)


if __name__ == "__main__":
    R.mkdir(parents=True, exist_ok=True)
    with cf.ThreadPoolExecutor(4) as pool:
        jobs = [
            pool.submit(archive, (k, f"{2025 + i // 12}-{i % 12 + 1:02}"))
            for i in range(1, 19)
            for k in ["klines", "fundingRate", "markPriceKlines"]
        ]
        for n, url in [
            ("cm.json", "https://dapi.binance.com/dapi/v1/exchangeInfo"),
            (
                "local.json",
                "https://data-api.binance.vision/api/v3/exchangeInfo?symbol=BTCUSDT",
            ),
            ("perp.json", "https://fapi.binance.com/fapi/v1/exchangeInfo"),
        ]:
            try:
                fetch(n, url)
            except Exception as e:
                print(n, type(e).__name__)
        for name, s, e in [
            ("fund0", 1738368000000, 1764287999999),
            ("fund1", 1764288000000, 1782863999999),
            ("july", 1782864000000, 1785456000000),
        ]:
            fetch(
                name + ".json",
                f"https://dapi.binance.com/dapi/v1/fundingRate?symbol=BTCUSD_PERP&startTime={s}&endTime={e}&limit=1000",
            )
        try:
            capture()
        except Exception as e:
            print("option", str(e)[:85])
        for j in jobs:
            j.result()
    print(len(list(R.glob("*.receipt"))))
