"""Public historical OHLC only. No authentication, exchange account or trading endpoints."""

from shared import *
from datetime import date, timedelta, datetime, timezone
import subprocess, time


def acquire(d):
    records = []
    a = date(2023, 7, 1)
    end = date(2026, 12, 1)
    while a <= end:
        b = min(a + timedelta(days=239), end)
        for name in ["BTC-USD", "USDT-USD"]:
            url = f"https://api.exchange.coinbase.com/products/{name}/candles?granularity=86400&start={a}T00:00:00Z&end={b}T00:00:00Z"
            f = d / f"{name}-{a}.json"
            check(not f.exists(), "immutable")
            subprocess.run(
                [
                    "curl.exe",
                    "--retry",
                    "2",
                    "--max-time",
                    "30",
                    "-fsSL",
                    url,
                    "-o",
                    str(f),
                ],
                check=True,
            )
            x = load(f)
            check(x and all(len(z) == 6 for z in x), "schema")
            records.append(
                dict(
                    url=url,
                    name=name,
                    file=f.name,
                    sha256=sha(f),
                    rows=len(x),
                    observed_at=datetime.now(timezone.utc).isoformat(),
                )
            )
            time.sleep(0.32)
        a = b + timedelta(days=1)
    dump(d / "spot.json", records)


if __name__ == "__main__":
    acquire(Path(sys.argv[1]))
