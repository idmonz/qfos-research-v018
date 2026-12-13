"""Verify legacy inputs and test mechanisms only. No alternative P&L estimation."""

import csv
import hashlib
import json
import sys
from pathlib import Path

D = Path(__file__).resolve().parent
W = D.parents[1]
P = W / ".qfos_v021_work/parent"
Q = D.parent / "v0.22"
q18 = "789ae30801ad418b672cb60fbb31553d378726b9"
q22 = "6938780b6242e6ccee0806838df5a73c50212b87"
pins = {
    "package/code/alternative_v10.py": "25eb9ad24f5bac66db8a02d4cb4b54d56476be78",
    "package/code/alternative_v12.py": "c8be5077e4d8f2497b1775ac15b2a3b7132b20c9",
    "package/code/execution_v10.py": "12caa124aa60f88543c798f8a2d49d448c9cbbfc",
    "package/code/carry_transfer_v11.py": "eb46620696160fedece9a11164099370d1e987c9",
    "overlays/v0.22/native.py": "4cc6edc2808e2928244dcea22b19245d4ca56cba",
    "overlays/v0.22/Q22_PORTFOLIO_COMPARISONS.csv": "472c6a10254331f6904bb6c72608d8b67c7656b5",
    "overlays/v0.22/Q22_REPORT_KO.md": "5e8282c1b81f843df1be6bf7e312832a2933150e",
    "overlays/v0.22/STRATEGY_SOURCE_LOCK.json": "eb31d7c3ffc565415126b22781a1368a00dee98a",
}


def check(cond):
    if not cond:
        raise ValueError("mechanism or source drift")


def rejects(f):
    try:
        f()
    except ValueError:
        return True
    raise ValueError("fail-open")


def main():
    refs = {}
    for n, oid in pins.items():
        parent = n.startswith("package/")
        b = ((P if parent else W) / n).read_bytes()
        check(
            hashlib.sha1(b"blob " + str(len(b)).encode() + b"\0" + b).hexdigest() == oid
        )
        refs[n] = {
            "commit": q18 if parent else q22,
            "pr": None if parent else 5,
            "blob": oid,
            "sha256": hashlib.sha256(b).hexdigest(),
        }
    sys.path[:0] = [str(Q), str(P / "package/code")]
    from types import SimpleNamespace

    import numpy as np
    import pandas as pd
    from account import publish
    from alternative_v10 import put_spread_terminal
    from alternative_v12 import executable_straddle
    from carry_transfer_v11 import Collateral
    from execution_v10 import Replay, inventory_quote
    from native import signal_check

    source = json.loads((Q / "STRATEGY_SOURCE_LOCK.json").read_bytes())["files"]
    pine = {}
    for f in ("Acceleration Shifts.ps", "Volume Weighted Bands.ps"):
        p = W / "referneces/tradingview indicators" / f
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        check(h in source.values())
        pine[f] = h
    fr = pd.DataFrame(
        {
            "close": [100.0] * 48,
            "volume": [10.0] * 48,
            "high": [101.0] * 48,
            "low": [99.0] * 48,
        }
    )
    out = SimpleNamespace(
        basis=np.r_[np.full(23, np.nan), np.full(25, 100.0)],
        atr=np.r_[np.full(13, np.nan), np.full(35, 2.0)],
        buy=np.zeros(48, bool),
        sell=np.zeros(48, bool),
    )
    signal_check(fr, out)
    out.buy[-1] = True
    rejects(lambda: signal_check(fr, out))
    with (Q / "Q22_PORTFOLIO_COMPARISONS.csv").open() as src:
        prior = {
            r["path"]: float(r["CAGR_pct"])
            for r in csv.DictReader(src)
            if r["path"].startswith("U03")
        }
    c = Collateral(100, {"A": 0, "B": 0})
    c.submit("A", 60, 5)
    c.submit("B", 40, 8)
    c.advance(5)
    check(c.equity() == 100 and not c.margin_check({"A": 60, "B": 40}))
    c.advance(8)
    check(c.margin_check({"A": 60, "B": 40}))
    m = Replay()
    m.event({"t": 0, "seq": 1, "type": "book", "bids": [(99, 2)], "asks": [(101, 2)]})
    m.submit("b", 1, 99, 1, 0)
    trade = {"type": "trade", "price": 99, "qty": 1, "aggressor": -1}
    m.event(dict(trade, t=11, seq=2))
    check(m.q == 0)
    m.event(dict(trade, t=12, seq=3, qty=1.5))
    check(m.q == 0.5)
    m.cancel("b", 12)
    m.event(dict(trade, t=23, seq=4))
    check(m.q == 0.5 and len(m.fills) == 1)
    m.event({"t": 24, "seq": 5, "type": "book", "bids": [(89, 2)], "asks": [(91, 2)]})
    check(abs(m.nav() - (90 - 99 - 99 * 0.0002) * 0.5) < 1e-10)
    rejects(lambda: m.event(dict(trade, t=25, seq=7)))
    check(
        m.blocked == "SEQUENCE_GAP"
        and inventory_quote(100, 1, 1, 1, 1, 1, 1) == (98, 100)
    )
    check([put_spread_terminal(x, 100, 90, 3) for x in (80, 95, 105)] == [7, 2, -3])
    call = {
        "side": "CALL",
        "exchange_at": 2,
        "available_at": 3,
        "expiry": 5000,
        "strike": 90,
        "underlying": "fixture",
        "currency": "unit",
        "unit": 1,
        "bid": 2,
        "ask": 3,
        "bid_size": 2,
        "ask_size": 1,
        "source_sha256": "1" * 64,
    }
    put = dict(call, side="PUT")
    check(executable_straddle(call, put, 1, 4)["premium"] == 6)
    rejects(lambda: executable_straddle(call, put, 1, 1003))
    rejects(lambda: executable_straddle(call, dict(put, strike=91), 1, 4))
    receipt = {
        "verified": refs,
        "source_pine": pine,
        "Q22_inherited_CAGR_pct": prior,
        "probes": {
            "Pine": "constant-price VWB, spurious crossover rejected",
            "Grid": "open residual inventory marked after adverse price move",
            "MM": "queue ahead, partial fill, cancel latency, gap stop, inventory skew",
            "Carry": "margin unavailable during collateral transfer",
            "Options": "bounded spread, executable ask, stale or mismatched rejected",
        },
        "fixture_only": True,
        "new_economics": dict.fromkeys(["Pine", "Grid", "MM", "Carry", "Options"]),
        "authority": 0,
    }
    publish(
        D / "Q24_ALTERNATIVES.json",
        (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode(),
    )
    print("PASS 5 capability checks, 0 profit estimates")


if __name__ == "__main__":
    main()
