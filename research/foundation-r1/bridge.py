"""Single-symbol, historical plumbing check. No execution backend."""

from base import (
    R as R,
    doc as doc,
    now as now,
    F,
    Q,
    T,
    U,
    W,
    branches,
    check,
    collections,
    digest,
    json,
    load,
    maps,
    q21,
    rd,
    sha,
    src,
    sys,
)
import csv
import gzip
from decimal import Decimal as D
import numpy as np


def offline(event, args):
    if event in (
        "socket.connect",
        "socket.sendto",
        "socket.getaddrinfo",
        "socket.bind",
    ):
        raise PermissionError("offline")


sys.addaudithook(offline)
E = F / "private/evidence_fixture"
sys.path[:0] = list(
    map(
        str,
        [
            U / "quant112/src",
            U / "btc12/src",
            U / "fast17",
            U / "lab112/scripts",
            U / "lab109/src",
            Q / "tools",
            E / "tools",
        ],
    )
)


def verify_modules():
    for c in maps.values():
        for f in c["files"]:
            if f["unit"] in ("quant112", "lab109", "lab112", "fast17", "btc12", "btc7"):
                check(sha(U / f["unit"] / f["source_path"]) == f["sha256"], "unit hash")
    files = rd("INTAKE.json")["packages"]["QFOS_Research_v0.21_overlay.zip"]["files"]
    for name, h in files.items():
        check(sha(F / "proof/q21" / name) == h, "overlay hash")
    check(
        sha(E / "tools/build_index.py")
        == digest(
            src("evidence", branches("evidence")["main"], "tools/build_index.py")
        ),
        "validator hash",
    )


verify_modules()
from small_account_v1 import accounting as quant
from fastbot.carry.margin import Bracket, MarginModel, initial_margin
from fastbot.coinm_overlay.accounting import InversePosition, funding_cashflow
from fastbot.coinm_overlay.margin import CoinTier, CoinMargin
from fastbot.v8_directional.accounting import funding_pnl
from btc_trader.binance_order_contract import InstrumentRules
from btc_trader.domain import Action, OrderIntent
from qfos_lab.directional_v2.microstructure import rpi_quantity
import collect_f2_cross_venue_pit as lab
import calendar21 as cal

AUTH = {
    k: 0
    for k in [
        "live",
        "testnet",
        "promotion",
        "allocation",
        "order",
        "position",
        "deploy",
        "register",
    ]
}


def canon(x):
    return json.dumps(
        x,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        default=str,
    ).encode()


def instrument(symbol, kind, face, currency, margin):
    return quant.Instrument(
        symbol,
        kind,
        "BTC",
        currency,
        margin,
        "FIXTURE",
        D(".001" if kind == "LINEAR" else 1),
        D(".001" if kind == "LINEAR" else 1),
        D(10000),
        D(5),
        D(".1"),
        D(face),
        "2020-01-01T00:00:00Z",
        "2030-01-01T00:00:00Z",
        digest(b"R1 FIXTURE"),
    )


def gate(authority):
    check(
        set(authority) == set(AUTH)
        and all(type(v) is int and v == 0 for v in authority.values()),
        "authority",
    )
    raise PermissionError("ORDER_BLOCKED")


def observation():
    # Only frozen batch 177 is read. The bar completion clock is emulated locally.
    row = next(
        x
        for x in csv.DictReader((Q / "batches.csv").read_text().splitlines())
        if x["i"] == "177"
    )
    check(
        row["strict"] == "STRUCTURAL_PASS"
        and row["qa"] == "NO_LISTED_FLAG"
        and not row["flags"],
        "quality",
    )
    raw = T / "raw/0177.gz"
    g = T / "state/0177.grid"
    st = load(T / "state/0177.json")
    check(
        sha(raw) == st["raw"] == row["raw_sha256"]
        and sha(g) == st["grid_hash"] == row["grid"],
        "raw/grid",
    )
    check(
        st["i"] == 177
        and st["root"] == int(row["root"])
        and st["ref"] == int(row["first_rx"]) // 1000
        and int(row["price_scale"]) == 10,
        "clock",
    )
    start = st["ref"]
    end = int(row["last_rx"]) // 1000
    decision = end * 1000
    mat, chain, fl = cal.merge(T, [st], start, end)
    good, mask, _ = cal.masks(mat, chain, fl, np.arange(start, end) + 1)
    check(bool(mask[-1]) and good[-61:].all(), "masked")
    ctrl, groups = cal.features(mat)
    check(np.isfinite(ctrl[-1]).all(), "missing")
    stats = dict(received=0, trade=0, rpi_unknown=0, last_rx=0)
    markers = []
    sums = collections.defaultdict(lambda: [D(0), D(0), 0])

    def stream():
        with gzip.open(raw) as fh:
            for n, line in enumerate(fh, 1):
                e = json.loads(line)
                rx = e["received_at_ms"]
                if rx >= decision:
                    break
                check(stats["last_rx"] <= rx, "rx order")
                stats["received"] += 1
                stats["last_rx"] = rx
                if e.get("type") not in ("trade", "aggTrade"):
                    continue
                v = e["event"]
                check(v["s"] == "BTCUSDT" and v["T"] <= rx, "trade clock")
                stats["trade"] += 1
                if v.get("X") == "NA" and D(v["p"]) == D(v["q"]) == 0:
                    markers.append(n)
                else:
                    check(
                        v.get("X") == "MARKET" and D(v["q"]) > 0 and D(v["p"]) > 0,
                        "non-market",
                    )
                    if rpi_quantity(v)["normal_qty"] is None:
                        stats["rpi_unknown"] += 1
                    z = sums[v["T"] // 900000 * 900000]
                    z[0] += D(v["q"])
                    z[1] += D(v["q"]) * D(v["p"])
                    z[2] += 1
                yield n, e

    quarantine = []
    bars = lab.aggregate_m3_records(
        stream(),
        coverage_start_ms=int(row["first_rx"]),
        coverage_end_ms=decision - 1,
        source_available_at_ms=decision - 1,
        source_batch_key="M3_0177_LOCAL_PREFIX",
        source_batch_sha256=st["raw"],
        quarantine_lines=quarantine,
    )
    check(
        quarantine == markers and bars and len(markers) == int(mat[:, 5].sum()),
        "bar QA",
    )
    check(int(mat[:, 1].sum()) == stats["trade"], "trade reconciliation")
    for bar in bars:
        check(
            sums[bar["open_time_ms"]]
            == [D(bar["volume_base"]), D(bar["volume_quote"]), int(bar["trade_count"])],
            "independent totals",
        )
    stats["excluded_na00"] = len(markers)
    stats["closed_bars"] = len(bars)
    stats["line_digest"] = digest(canon(markers))
    bar = bars[-1]
    check(stats["last_rx"] == int(mat[-1, 0]), "join")
    m = json.loads(src("research", q21, "package/datasets/C8/perp/manifest.json"))
    symbols = [x["symbol"] for x in m["config"]["assets"]]
    fn = "daily_10bp_lag1.npz"
    path = W / ".qfos_v020_work" / fn
    expected = json.loads(
        src("research", q21, "overlays/v0.20/receipts/private_hashes.json")
    )[fn]["sha256"]
    check(sha(path) == expected, "ledger")
    with (
        np.load(path, allow_pickle=False) as z,
        np.load(T / "repro" / fn, allow_pickle=False) as z2,
    ):
        for key in ["time", "names", "weights"]:
            check(np.array_equal(z[key], z2[key]), key)
        day = decision // 86400000 * 86400000
        idx = list(z["time"]).index(day * 1000000)
        wi = z["weights"][list(z["names"]).index("EQ1"), idx]
        check(len(wi) == len(symbols) == 8, "axis")
        weight = str(wi[symbols.index("BTCUSDT")])
        wh = digest(wi.tobytes())
    return dict(
        batch=177,
        decision=decision,
        received=stats["last_rx"],
        available=decision - 1,
        bar_available=bar["available_at_ms"],
        bar_end=bar["close_time_ms"],
        qa=row["qa"],
        strict=row["strict"],
        bad_lines=len(set(quarantine) - set(markers)),
        symbol="BTCUSDT",
        kind="LINEAR",
        base="BTC",
        quote="USDT",
        volume_unit="BTC",
        quote_volume_unit="USDT",
        volume=bar["volume_base"],
        turnover=bar["volume_quote"],
        low=bar["low"],
        high=bar["high"],
        price=str(D(int(mat[-1, 14])) / 100),
        ofi=int(groups[0][-1, 0]),
        mlofi=groups[1][-1].tolist(),
        resilience=groups[2][-1].tolist(),
        flow=int(groups[3][-1, 0]),
        depth_clock=int(mat[-1, 17]),
        source_stats=stats,
        weight=weight,
        day=day,
        weights_hash=wh,
        ledger_hash=expected,
        raw_hash=st["raw"],
        grid_hash=st["grid_hash"],
        nav="10000",
        cash="10000",
        collateral="10000",
        fee_bps="5",
        basis="ONE_WAY",
        funding="0.0001",
        funding_settlement=day,
        funding_known=day + 1,
        authority=AUTH.copy(),
    )


def signal(x):
    check(
        x["batch"] == 177
        and x["strict"] == "STRUCTURAL_PASS"
        and x["qa"] == "NO_LISTED_FLAG"
        and x["bad_lines"] == 0,
        "quality",
    )
    t = x["decision"]
    check(
        x["day"] <= x["bar_end"] <= x["bar_available"] < t
        and 0 < t - x["bar_end"] <= 900000
        and t - x["day"] < 86400000,
        "bar clock",
    )
    check(
        x["depth_clock"] <= x["received"] <= x["available"] < t
        and t - x["depth_clock"] <= 1000,
        "receive clock",
    )
    check(
        (
            x["symbol"],
            x["kind"],
            x["base"],
            x["quote"],
            x["volume_unit"],
            x["quote_volume_unit"],
        )
        == ("BTCUSDT", "LINEAR", "BTC", "USDT", "BTC", "USDT"),
        "unit",
    )
    check(
        len(x["mlofi"]) == len(x["resilience"]) == 4
        and all(
            type(v) is int for v in [*x["mlofi"], *x["resilience"], x["flow"], x["ofi"]]
        )
        and x["ofi"] == x["mlofi"][0],
        "feature",
    )
    vol = D(x["volume"])
    check(
        vol.is_finite()
        and vol > 0
        and 0 < D(x["low"]) <= D(x["turnover"]) / vol <= D(x["high"]),
        "volume",
    )
    w = D(x["weight"])
    check(w.is_finite() and 0 < abs(w) <= 1, "weight")
    return dict(
        strategy="EQ1_FROZEN_10BP_LAG1",
        weight=w,
        context=digest(
            canon([x["ofi"], x["mlofi"], x["flow"], x["resilience"], x["volume"]])
        ),
    )


def settle(x, q, p, side):
    t = x["decision"]
    s = x["funding_settlement"]
    rate = D(x["funding"])
    check(s <= x["funding_known"] < t and abs(rate) < 1, "settlement")
    value = funding_pnl(
        side,
        float(q),
        s - 1,
        t,
        [dict(settlement_ts=s, rate=float(rate), settlement_mark=float(p))],
        coverage_proven=True,
    )
    check(
        value is not None and abs(D(str(value)) + side * q * p * rate) < D("1e-10"),
        "funding sign",
    )
    return str(value)


def connect(x):
    sig = signal(x)
    p = D(x["price"])
    nav = D(x["nav"])
    w = sig["weight"]
    side = 1 if w > 0 else -1
    check(
        D(x["cash"]) == nav and nav > 0 and 0 <= D(x["collateral"]) <= nav,
        "duplicate capital",
    )
    check(x["basis"] == "ONE_WAY" and D(x["fee_bps"]) == 5, "cost basis")
    inst = instrument("BTCUSDT", "LINEAR", 1, "USDT", "USDT")
    q = quant.sized_quantity(inst, abs(w) * nav, p)
    notional = quant.native_notional(inst, q, p)
    check(0 < q <= inst.max_qty and notional <= abs(w) * nav, "sizing")
    cost = quant.native_fee(inst, q, p, D(x["fee_bps"]) / 10000)
    margin = MarginModel([Bracket(D(0), D(100000), D(".005"), D(0), "FIXTURE")])
    im = initial_margin(notional, 1)
    mm = margin.maintenance(notional)
    check(D(x["collateral"]) > im + cost and im >= mm, "margin")
    funding = settle(x, q, p, side)
    check(
        InstrumentRules(inst.step, inst.tick, inst.min_qty, inst.min_notional).check(
            q, p, reduce_only=False
        ),
        "filter",
    )
    maker = load(U / "btc7/contracts/btcusdc_maker_shadow_evidence_contract_v1.json")
    check(
        maker["mode"] == "SHADOW_ONLY"
        and maker["reference_symbol"] == x["symbol"]
        and not any(maker["authority"].values()),
        "shadow",
    )
    intent = OrderIntent(
        "R1_DISABLED",
        "NO_ORDER",
        Action.NO_TRADE,
        0.0,
        0.0,
        0.0,
        (0.0, 0.0, 0.0),
        (0.0, 0.0, 0.0),
        0.0,
        0.0,
    )
    try:
        gate(x["authority"])
    except PermissionError as e:
        blocked = str(e)
    else:
        raise AssertionError("dispatch")
    return dict(
        signal=sig,
        portfolio_scope="BTC slice only, flat fixture",
        signed_target_btc=q * side,
        notional_usdt=notional,
        one_way_fee_usdt=cost,
        synthetic_existing_funding_usdt=funding,
        initial_usdt=im,
        maintenance_usdt=mm,
        order_status=blocked,
        action=intent.action.value,
        order_quantity=intent.quantity,
        order_calls=0,
        authority=x["authority"],
    )


def inverse(n=2):
    # Disjoint scenario. Never pool BTC and USDT.
    inst = instrument("BTCUSD", "INVERSE", 100, "USD", "BTC")
    p = D(50000)
    pos = InversePosition(D(".01"), p, n, side=-1)
    fee = pos.fee_btc(p, D(".0005"))
    cf = funding_cashflow(
        pos,
        D(".0001"),
        p,
        settlement_ms=1,
        evaluated_at_ms=2,
        purpose="SETTLED_EVALUATION",
        available_at_ms=2,
    )
    check(
        cf > 0
        and fee == quant.native_fee(inst, n, p, D(".0005"))
        and quant.native_notional(inst, n, p) == pos.notional_usd,
        "inverse",
    )
    mm = CoinMargin([CoinTier(D(0), D(100), D(".005"), D(0), "FIXTURE")]).state(
        pos, p, funding_btc=cf, fees_btc=fee
    )
    check(
        not mm["barrier_exceeded"]
        and mm["margin_balance_btc"] == pos.collateral_btc + cf - fee,
        "inverse margin",
    )
    return dict(
        usd_face=pos.notional_usd,
        btc_fee=fee,
        btc_funding=cf,
        btc_maintenance=mm["maintenance_btc"],
    )
