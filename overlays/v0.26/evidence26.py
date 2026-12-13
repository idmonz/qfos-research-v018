"""Bounded engineering receipt and three-venue REST clock diagnostic."""

from common26 import W, P, I, sys, read, sha, check, emit, put, canon
import gzip, json, subprocess

L = W / "qfos_alpha_research_lab"
A = L / "scripts"
sys.path.insert(0, str(A))
import collect_f2_cross_venue_pit as lab

R = I / "lab"


def main():
    rec = read(R / "record.json")
    for k, h in rec["sha256"].items():
        check(sha(R / k) == h, k)
    batches = {}
    incarnations = []
    for n in ["m3", "restart"]:
        d = R / n
        h = read(d / "heartbeat/BTCUSDT.json")
        x = {
            k: h[k]
            for k in [
                "observed_at_utc",
                "status",
                "first_bridge_complete",
                "runtime_seconds",
                "trade_events_total",
                "depth_events_total",
                "sequence_gaps_total",
                "rebootstrap_count",
                "m3_qualified",
            ]
        }
        ids = set()
        counts = []
        for f in sorted(d.rglob("*.gz")):
            with gzip.open(f) as z:
                rows = [json.loads(row) for row in z]
            ids.update(r["collector_incarnation_id"] for r in rows)
            counts.append(
                dict(
                    hash=sha(f),
                    events=len(rows),
                    first=rows[0]["received_at_ms"],
                    last=rows[-1]["received_at_ms"],
                )
            )
        check(len(ids) == 1 and h["status"] == "STOPPED", "pilot")
        incarnations.append(ids.pop())
        batches[n] = dict(state=x, batches=counts)
    check(len(set(incarnations)) == 2, "incarnation")
    monitor = read(R / "restart/monitor.json")["history"]
    by, ok = [read(R / (n + ".json")) for n in ["bybit", "okx"]]
    start = max(min(x["open_time_ms"] for x in item["bars"]) for item in (by, ok))
    end = min(max(x["close_time_ms"] for x in item["bars"]) for item in (by, ok))
    url = f"https://fapi.binance.com/fapi/v1/klines?symbol=BTCUSDT&interval=15m&startTime={start}&endTime={end}"
    cache = R / "aligned.json"
    if not cache.exists():
        rows, t0, t1 = lab.get_json(url)
        put(cache, canon(dict(data=rows, start=t0, received=t1)))
    a = read(cache)
    bars = [
        dict(open_time_ms=x[0], close_time_ms=x[6], available_at_ms=a["received"])
        for x in a["data"]
        if x[6] <= end and x[6] < a["received"]
    ]
    trio = lab.align_closed_bars([by, ok, dict(venue="BINANCE", bars=bars)])
    check(all(x["available_at_ms"] > x["close_time_ms"] for x in trio), "availability")
    hist = {}
    for k in ["M3_CATALOG", "M3_BOUNDARY_CONTINUITY_LEDGER", "F2_FOUNDATION_READINESS"]:
        f = L / "automation/state" / (k + ".json")
        hist[k] = dict(observed=read(f)["observed_at_utc"], hash=sha(f))
    opt = read(P / "call.json")["result"]
    hedge = read(P / "hedge.json")["result"]
    spec = next(
        x
        for x in read(P / "options.json")["result"]
        if x["instrument_name"] == opt["instrument_name"]
    )
    option = {
        k: spec[k]
        for k in [
            "instrument_name",
            "expiration_timestamp",
            "strike",
            "contract_size",
            "settlement_currency",
            "settlement_period",
        ]
    }
    q = read(R / "opt.gz.manifest.json")
    check(q["asset_sha256"] == sha(R / "opt.gz"), "option")
    option.update(
        two_sided=bool(opt["bids"] and opt["asks"]),
        hedge_two_sided=bool(hedge["bids"] and hedge["asks"]),
        snapshot_gap_ms=abs(opt["timestamp"] - hedge["timestamp"]),
        lab_chain=q["instrument_count"],
        lab_sample=q["greek_sample_count"],
        lab_trades=q["trade_count"],
        lab_sha256=q["asset_sha256"],
        realized_settlement=False,
    )
    head = (
        subprocess.check_output(["git", "-C", str(L), "rev-parse", "HEAD"])
        .decode()
        .strip()
    )
    scripts = {
        k: sha(A / k)
        for k in [
            "collect_binance_m3_v4.py",
            "collect_binance_m3.py",
            "collect_deribit_options_pit.py",
            "collect_f2_cross_venue_pit.py",
            "evaluate_f2_foundation_readiness.py",
            "run_f2_vps_cycle.py",
            "m3_lifecycle_lock_v1.py",
        ]
    }
    emit(
        "PILOT.json",
        dict(
            lab_commit=head,
            modules=scripts,
            history=hist,
            market=batches,
            restart_distinct=True,
            qualified_heartbeat_samples=sum(x["m3_qualified"] for x in monitor),
            F2=dict(
                providers=rec["f2"],
                bybit=by["closed_bar_count"],
                okx=ok["closed_bar_count"],
                rest_intersection=len(trio),
                url=url,
                source_hash=sha(cache),
                binance_received=a["received"],
                bybit_hash=sha(R / "bybit.json"),
                okx_hash=sha(R / "okx.json"),
                eligible_m3_bars=0,
            ),
            options=option,
            connectivity="bounded only",
            continuous=False,
            VPS="UNKNOWN",
            economic_T0=None,
            economic_days=0,
            qualification=False,
            operations=False,
        ),
    )
    print(len(trio), option)


if __name__ == "__main__":
    main()
