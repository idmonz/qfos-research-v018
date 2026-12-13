"""Independent content and receipt-clock parity against the original GET streams."""

import argparse
import gzip
import json
import tarfile
from decimal import Decimal, localcontext
from pathlib import Path

from vault_core import canonical, decode, require, sha


def extracted(out):
    manifest = decode((out/"export_manifest.json").read_bytes())
    data = {d["kind"]: [row for c in d["chunks"] for row in decode((out/c["file"]).read_bytes())["rows"]]
            for d in manifest["datasets"]}
    return manifest, data


def check_raw_and_state(capture, pin, data):
    observed = data["M3_STATE_1M"]
    checkpoints = data["M3_BOOK_CHECKPOINT"]
    anchor_map = {row["window"]: row for row in checkpoints if row["kind"] == "anchor"}
    anchors_expected, windows_expected = {}, {name: [] for name in anchor_map}
    bid, ask = {}, {}
    last_u = None
    index, invalid, trades, depth = 0, 0, 0, 0
    fields_compared = 0
    worst = Decimal(0)

    def book_levels(side, raw):
        for value, size in raw:
            if Decimal(size) <= 0:
                side.pop(Decimal(value), None)
            else:
                side[Decimal(value)] = (value, size)

    def check_close(row):
        nonlocal fields_compared, worst
        t = observed[index]
        top_b = sorted(bid, reverse=True)[:20]
        top_a = sorted(ask)[:20]
        valid = depth > 0 and len(top_b) == len(top_a) == 20 and top_b[0] < top_a[0]
        require(valid is not t["missing_mask"], "independent minute book coverage")
        require(t["trade_intensity"] == (trades if valid and not invalid else None) and
                t["observed_invalid_trade_events"] == invalid, "independent minute trade coverage")
        if not valid:
            return
        def check(actual, target):
            nonlocal fields_compared, worst
            delta = abs(actual-Decimal(target))
            require(delta <= Decimal("1e-20"), "independent minute book state")
            fields_compared += 1
            worst = max(worst, delta)
        with localcontext() as ctx:
            ctx.prec = 50
            midpoint = (top_b[0]+top_a[0])/2
            check(midpoint, t["midprice"])
            check((top_a[0]-top_b[0])*10000/midpoint, t["spread_bps"])
            for n in (1, 5, 10, 20):
                b = sum(Decimal(bid[k][1]) for k in top_b[:n])
                a = sum(Decimal(ask[k][1]) for k in top_a[:n])
                check(b, t["depth_bid_ask_1_5_10_20"][str(n)]["bid"])
                check(a, t["depth_bid_ask_1_5_10_20"][str(n)]["ask"])
                check((b-a)/(b+a), t["imbalance_1_5_10_20"][str(n)])

    for batch, manifest_sha in enumerate(pin):
        with gzip.GzipFile(fileobj=capture.extractfile(f"m3/{batch}.jsonl.gz")) as stream:
            for ordinal, raw in enumerate(stream):
                row = json.loads(raw)
                if row["type"] == "depth_snapshot":
                    require(batch == 0 and not bid and not ask, "independent snapshot")
                    book_levels(bid, row["bids"])
                    book_levels(ask, row["asks"])
                    continue
                t = row["received_at_ms"]
                while index < len(observed) and t >= observed[index]["interval_end_ms"]:
                    check_close(observed[index])
                    index += 1
                    invalid = trades = depth = 0
                event = row["event"]
                trade = row["type"] in {"trade", "aggTrade"}
                bad = trade and any(not Decimal(event[k]).is_finite() or Decimal(event[k]) <= 0 for k in ("p", "q"))
                for window, anchor in anchor_map.items():
                    start = anchor["start_ms"]
                    if start <= t < start+60_000:
                        if window not in anchors_expected:
                            anchors_expected[window] = {
                                (side, price, qty) for side, book in (("bid", bid), ("ask", ask))
                                for price, qty in book.values()}
                            require(anchor["last_depth_u"] == last_u, "independent checkpoint last update")
                        windows_expected[window].append((manifest_sha, ordinal, row))
                if index < len(observed) and t >= observed[index]["interval_start_ms"]:
                    invalid += bool(bad)
                    trades += bool(trade)
                    depth += not trade
                if not trade:
                    book_levels(bid, event["b"])
                    book_levels(ask, event["a"])
                    last_u = event["u"]
    require(index == len(observed), "independent state grid coverage")
    for name, rows in windows_expected.items():
        view = [(r["manifest_sha256"], r["row_ordinal_0based"], r["original_event_row"])
                for r in data["M3_RAW_PILOT"] if r["window"] == name]
        require(rows == view, "independent raw sample source offsets or original bytes")
        levels = {(r["side"], r["price"], r["quantity"]) for r in checkpoints
                  if r["kind"] == "level" and r["window"] == name}
        require(anchors_expected[name] == levels, "independent checkpoint source parity")
    return {"minute_state_rows": index, "book_fields_compared": fields_compared,
            "maximum_absolute_decimal_delta": str(worst), "raw_windows": {k: len(v) for k, v in windows_expected.items()}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--m3", type=Path, required=True)
    p.add_argument("--f2", type=Path, required=True)
    p.add_argument("--export", type=Path, required=True)
    q = p.parse_args()
    own, data = extracted(q.export)
    index = {d["kind"]: d for d in own["datasets"]}
    with tarfile.open(q.m3) as tar:
        m3 = check_raw_and_state(tar, index["M3_RAW_PILOT"]["source_manifest_ids"], data)
    with tarfile.open(q.f2) as tar, gzip.GzipFile(fileobj=tar.extractfile("f2/asset.json.gz")) as asset:
        reference = json.load(asset, parse_float=str)["rows"]
    actual = data["F2_PIT_15M"]
    require(len(actual) == len(reference) and all(
        {k: v[k] for k in r} == r for v, r in zip(actual, reference, strict=True)), "independent F2 source equality")
    print(json.dumps({"status": "PASS", "authority": 0, "m3": m3, "f2_original_rows": len(actual),
                      "export_manifest_sha256": sha(canonical(own))}, indent=2))


if __name__ == "__main__":
    main()
