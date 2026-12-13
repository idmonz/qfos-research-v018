from boot import AUTH, check, checkdisk, sha, private, digest, canon
from dataclasses import dataclass
from decimal import Decimal as D, ROUND_DOWN
from pathlib import Path
import numpy as np
import os, json, tempfile


@dataclass(frozen=True)
class InstrumentSpec:
    venue: str
    symbol: str
    kind: str
    base: str
    quote: str
    settle: str
    multiplier: D
    tick: D | None
    step: D | None
    minimum: D | None
    start: int
    end: int
    source: str

    def __post_init__(self):
        check(
            self.kind in ("SPOT", "LINEAR", "INVERSE")
            and self.settle == (self.base if self.kind == "INVERSE" else self.quote)
            and self.multiplier > 0
            and self.start < self.end
            and self.source,
            "instrument",
        )

    def order(self, desired, held, px, t):
        check(
            self.start <= t < self.end
            and None not in (self.tick, self.step, self.minimum),
            "unknown rules",
        )
        check(px > 0 and px % self.tick == 0, "tick")
        units = (desired - held) / self.step
        delta = units.to_integral_value(rounding=ROUND_DOWN) * self.step
        val = abs(delta) * self.multiplier * (1 if self.kind == "INVERSE" else px)
        return delta if val >= self.minimum else D(0)

    def pnl(self, q, a, b):
        return (
            q
            * self.multiplier
            * ((1 / a - 1 / b) if self.kind == "INVERSE" else (b - a))
        )

    def funding(self, q, mark, rate):
        check(self.kind != "SPOT", "spot funding")
        return (
            -q * self.multiplier * rate * (1 / mark if self.kind == "INVERSE" else mark)
        )


@dataclass(frozen=True)
class Clock:
    event: int
    receive: int
    available: int
    decision: int
    arrival: int
    fill: int
    settlement: int

    def verify(self, status, ttl, feed, expected):
        check(
            status == "VALID"
            and feed == expected
            and feed in ("AS_RECEIVED", "HISTORICAL_REVISED"),
            "quality",
        )
        check(
            self.event
            <= self.receive
            <= self.available
            < self.decision
            <= self.arrival
            <= self.fill
            <= self.settlement
            and self.decision - self.receive <= ttl,
            "clock",
        )


def net(orders):
    out = {}
    for account, spec, delta in orders:
        key = (account, spec)
        out[key] = out.get(key, D(0)) + delta
    return out


def fill(held, delta, part, cancel="CONFIRMED"):
    check(0 <= part <= 1, "partial")
    return held + delta * part, (
        "FROZEN" if part < 1 and cancel != "CONFIRMED" else "RECONCILED"
    )


def value(wallet, locks, fx):
    check(
        set(wallet) <= set(fx)
        and set(locks) <= set(wallet)
        and all(0 <= locks.get(k, 0) <= v and fx[k] > 0 for k, v in wallet.items()),
        "balance",
    )
    return sum(v * fx[k] for k, v in wallet.items())


def intent(auth, signed, cost):
    check(
        set(auth) == set(AUTH) and all(type(v) is int and not v for v in auth.values()),
        "authority",
    )
    return dict(planned=signed, estimated=cost, dispatch=False, order_calls=0)


def publish(p, b):
    p.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(b)
        f.flush()
        os.fsync(f.fileno())
    try:
        try:
            os.link(temp, p)
            return "NEW"
        except FileExistsError:
            check(p.read_bytes() == b, "conflict")
            return "REUSED"
    finally:
        temp.unlink()


def journal(cache, key, states):
    slots = [cache / "state0.json", cache / "state1.json"]
    cache.mkdir(parents=True, exist_ok=True)
    if states is None:
        valid = []
        for p in slots:
            try:
                z = json.loads(p.read_bytes())
                d = z["value"]
                if d["key"] == key and digest(canon(d)) == z["hash"]:
                    valid.append(d)
            except (OSError, ValueError, KeyError):
                pass
        return max(valid, key=lambda d: d["generation"], default=None)
    checkdisk()
    d = dict(key=key, **states)
    p = slots[d["generation"] % 2]
    tmp = p.with_suffix(".pending")
    with tmp.open("wb") as f:
        f.write(canon(dict(value=d, hash=digest(canon(d)))))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, p)


def risk(w, c):
    return np.sqrt(np.maximum(0, np.einsum("...i,...ij,...j->...", w, c, w) * 365))


def run(
    w,
    O,
    fc,
    S,
    ts,
    bp=10,
    capital=10000.0,
    monthly=0.0,
    slip=0.0,
    cache=None,
    stop=None,
):
    """Linear mark-to-market. Daily variation margin resets book cost at next open."""
    n, m = w.shape
    fee = bp / 20000
    sl = slip / 10000
    check(
        O.shape == (n + 1, m)
        and fc.shape == w.shape
        and S.shape == (n, m, m)
        and len(ts) == n + 1
        and np.all(np.diff(ts) == 86400000),
        "shape",
    )
    check(
        np.isfinite(O).all()
        and (O > 0).all()
        and np.isfinite(fc).all()
        and np.isfinite(w).all()
        and abs(w).sum(1).max() <= 1 + 1e-10
        and 0 <= fee + sl < 0.05,
        "data",
    )
    nav = float(capital)
    held = np.zeros(m)
    rows = []
    at = 0
    gen = 0
    mo = ts.astype("datetime64[ms]").astype("datetime64[M]")
    if cache:
        key = digest(
            canon(
                [sha("account.py"), bp, capital, monthly, slip]
                + [digest(x.tobytes()) for x in (w, O, fc, S, ts)]
            )
        )
        d = journal(cache, key, None)
        if d:
            rows = d["rows"]
            at = len(rows)
            nav = rows[-1][0]
            held = np.array(rows[-1][9 : 9 + m])
            gen = d["generation"]
    forecast = risk(w, S)
    for j in range(at, n):
        px = O[j]
        nextpx = O[j + 1]
        ops = monthly if j == 0 or mo[j] != mo[j - 1] else 0
        base = nav - ops
        old = held * px
        post = base
        for _ in range(12):
            post = base - (fee + sl) * np.abs(w[j] * post - old).sum()
        q = w[j] * post / px
        dollar = abs((q - held) * px).sum()
        entry = fee * dollar
        pnl = q @ (nextpx - px)
        fund = -q @ fc[j]
        terminal = abs(q * nextpx).sum() if j == n - 1 else 0.0
        exitfee = fee * terminal
        slipcost = sl * (dollar + terminal)
        end = post + pnl + fund - exitfee - sl * terminal
        check(
            post > 0
            and end > 0
            and abs(end - nav - pnl - fund + entry + exitfee + ops + slipcost) < 1e-8,
            "cash",
        )
        rows.append(
            [
                end,
                end / nav - 1,
                pnl,
                fund,
                entry,
                exitfee,
                abs(w[j]).sum(),
                forecast[j],
                (dollar + terminal) / nav,
                *q,
                ops,
                slipcost,
                post,
                abs(old / nav).sum(),
                w[j].sum(),
                post - abs(q * px).sum(),
                terminal,
            ]
        )
        held = q
        nav = end
        if cache and ((j + 1) % 7 == 0 or j == n - 1):
            gen += 1
            journal(cache, key, dict(generation=gen, rows=rows))
            if stop and gen == stop:
                raise InterruptedError("checkpoint")
    return np.array(rows)
