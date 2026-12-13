"""One engineering capture. Does not perform an economic observation."""

import time, urllib.request, datetime, json
from base25 import D, I, sha, digest, read, emit, check, write


def inspect(k, j, recv):
    if k.endswith("quote"):
        if k == "OKX_quote":
            d = j["data"][0]
            check(d["instId"] == "BTC-USDT", "instrument")
            t, b, a = int(d["ts"]), float(d["bidPx"]), float(d["askPx"])
        else:
            d = j["result"]
            check(d["instrument_name"] == "BTC-PERPETUAL", "instrument")
            t, b, a = d["timestamp"], d["best_bid_price"], d["best_ask_price"]
        return dict(
            source_ms=t, age_ms=recv - t, valid=0 < b < a and 0 <= recv - t <= 5000
        )
    if k == "OKX_spot":
        x = j["data"][0]
        check(x["instId"] == "BTC-USDT", "instrument")
        tick, lot, active = x["tickSz"], x["lotSz"], x["state"] == "live"
    else:
        x = next(a for a in j["symbols"] if a["symbol"] == "BTCUSDT")
        f = {a["filterType"]: a for a in x["filters"]}
        tick, lot, active = (
            f["PRICE_FILTER"]["tickSize"],
            f["LOT_SIZE"]["stepSize"],
            x["status"] == "TRADING",
        )
        if k == "Binance_linear":
            check(x["contractType"] == "PERPETUAL", "type")
    return dict(
        active=active,
        tick=tick,
        lot=lot,
        valid=active and float(tick) > 0 and float(lot) > 0,
    )


def main():
    p = D / "FUTURE_OBSERVATION_CONTRACT_V2.json"
    h = sha(p)
    check(
        h == "5aa07093d111d7164c15858e05057a056296c042d54d0d7fcc13629f7e7be4d0", "lock"
    )
    r = read(p)
    raw = I / "engineering"
    check(not (D / "ENGINEERING_RECEIPT.json").exists(), "preserve original")
    raw.mkdir(exist_ok=False)
    records = {}
    for k, url in r["requests"].items():
        sent = time.time_ns() // 1000000
        check(
            sent > datetime.datetime.fromisoformat(r["locked"]).timestamp() * 1000,
            "late lock",
        )
        t = time.monotonic_ns()
        v = records[k] = dict(sent=sent, accepted=False)
        try:
            with urllib.request.urlopen(url, timeout=10) as page:
                b = page.read()
            v.update(
                received=time.time_ns() // 1000000,
                elapsed_ms=(time.monotonic_ns() - t) / 1e6,
                sha256=digest(b),
            )
            write(raw / (k + ".json"), b)
            v.update(inspect(k, json.loads(b), v["received"]))
            v.update(
                accepted=v["valid"]
                and v["elapsed_ms"] <= 5000
                and v["received"] >= sent
            )
        except Exception as e:
            v.update(error=type(e).__name__, code=getattr(e, "code", None))
        print(k, v)
    emit(
        "ENGINEERING_RECEIPT.json",
        dict(contract=h, observations=records, independent_days=0, authority=0),
    )


if __name__ == "__main__":
    main()
