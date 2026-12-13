"""Validate immutable GET captures and create bounded outcome-blind private exports."""

import argparse
import gzip
import importlib
import json
import shutil
import sys
import tarfile
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, localcontext
from pathlib import Path
from tempfile import TemporaryDirectory

from vault_core import canonical, decode, file_sha, make_shards, read_shards, require, sha

MINUTE = 60_000
BAR = 15 * MINUTE
VENUES = {"BINANCE", "BYBIT", "OKX"}
F2_AUTHORITY = dict(validated_alpha=False, pool=False, portfolio=False, execution=False)
LEVELS = (1, 5, 10, 20)
TRADE_BAD = "NONPOSITIVE_OR_NONFINITE_TRADE"


def iso_ms(iso):
    dt = datetime.fromisoformat(iso)
    require(dt.tzinfo is not None, "missing timezone")
    delta = dt.astimezone(timezone.utc) - datetime(1970, 1, 1, tzinfo=timezone.utc)
    return delta.days * 86_400_000 + delta.seconds * 1000 + delta.microseconds // 1000


def now_ms():
    return iso_ms(datetime.now(timezone.utc).isoformat())


def field_int(value, name):
    require(type(value) is int and 0 <= value < 2**53, name)
    return value


def decimal_string(value, *, positive=False):
    require(isinstance(value, str), "market decimal was not a string")
    number = Decimal(value)
    require(number.is_finite() and (number > 0 if positive else number >= 0), "market decimal bounds")
    return number


def trade_quality(event):
    try:
        decimal_string(event["p"], positive=True)
        decimal_string(event["q"], positive=True)
    except (ValueError, InvalidOperation):
        return [TRADE_BAD]
    return []


class Capture:
    def __init__(self, archive):
        self.archive = archive
        listed = archive.getmembers()
        require(len({m.name for m in listed}) == len(listed) and all(m.isfile() for m in listed),
                "transport duplicate or special member")
        self.receipt = decode(self.raw("r2_transport_receipt.json"))
        require(self.receipt["schema"] == "qfos-v019-r2-stream/v1" and self.receipt["authority"] == 0,
                "transport receipt identity")

    def raw(self, name):
        with self.archive.extractfile(name) as handle:
            return handle.read()

    def verified(self, name, key, expected=None, target=None):
        record = self.receipt["objects"][name]
        require(record["state"] == "GET" and record["key"] == key and
                record["bytes"] == self.archive.getmember(name).size, f"GET receipt: {name}")
        if target is None:
            raw = self.raw(name)
            digest = sha(raw)
        else:
            with self.archive.extractfile(name) as src, target.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            require(target.stat().st_size == record["bytes"], f"GET byte length: {name}")
            digest, raw = file_sha(target), None
        require(digest == record["get_metadata_sha256"] and (expected is None or digest == expected),
                f"GET SHA-256 mismatch: {name}")
        return raw, digest


class Book:
    def __init__(self):
        self.bids, self.asks = {}, {}
        self.root = self.last_id = None

    @staticmethod
    def merge(side, updates):
        for price, size in updates:
            key = decimal_string(price, positive=True)
            qty = decimal_string(size)
            if qty:
                side[key] = (price, size)
            else:
                side.pop(key, None)

    def snapshot(self, snapshot):
        require(self.root is None and not self.bids and not self.asks, "duplicate snapshot root")
        self.root = field_int(snapshot["lastUpdateId"], "root sequence ID")
        self.merge(self.bids, snapshot["bids"])
        self.merge(self.asks, snapshot["asks"])
        require(self.bids and self.asks, "empty root book")

    def depth(self, event):
        low, high, prev = (field_int(event[k], k) for k in ("U", "u", "pu"))
        require(low <= high and self.root is not None, "missing root or depth ordering")
        if self.last_id is None:
            require(low <= self.root < high, "root snapshot bridge")
        else:
            require(prev == self.last_id < high, "previous final depth ID mismatch")
        self.merge(self.bids, event["b"])
        self.merge(self.asks, event["a"])
        self.last_id = high

    def checkpoint(self, window, start, previous):
        require(self.last_id is not None and previous is not None, "checkpoint before verified root")
        levels = [dict(kind="anchor", window=window, start_ms=start,
                       last_depth_u=self.last_id, prior_row=previous)]
        for name, side in (("bid", self.bids), ("ask", self.asks)):
            levels.extend(dict(kind="level", window=window, side=name, price=price, quantity=size)
                          for _, (price, size) in sorted(side.items(), reverse=name == "bid"))
        return levels

    def state(self):
        bid = sorted(self.bids, reverse=True)[:LEVELS[-1]]
        ask = sorted(self.asks)[:LEVELS[-1]]
        if len(bid) < LEVELS[-1] or len(ask) < LEVELS[-1] or bid[0] >= ask[0]:
            return None
        with localcontext() as context:
            context.prec = 28
            mid = (bid[0]+ask[0])/2
            depth, imbalance = {}, {}
            for n in LEVELS:
                b = sum(Decimal(self.bids[p][1]) for p in bid[:n])
                a = sum(Decimal(self.asks[p][1]) for p in ask[:n])
                depth[str(n)] = {"bid": str(b), "ask": str(a)}
                imbalance[str(n)] = str((b-a)/(b+a))
            return {"midprice": str(mid), "spread_bps": str((ask[0]-bid[0])*10_000/mid),
                    "depth_bid_ask_1_5_10_20": depth, "imbalance_1_5_10_20": imbalance}


def build_m3_export(files, manifests, pin, exported_at):
    book = Book()
    widths = [m["coverage"] for m in manifests]
    rotation = widths[1]["first_received_ms"] // MINUTE * MINUTE
    end_limit = widths[-1]["last_received_ms"] // MINUTE * MINUTE
    starts = {"rotation": rotation}
    raw, anchors = {k: [] for k in ("root", "rotation")}, {}
    state = []
    prev_anchor = None
    last_raw_receive = last_effective = -1
    previous_trade = -1
    seen = Counter()
    minute_start = None
    minute_counts, minute_sources, prior_sources = Counter(), set(), set()
    minute_max = None
    snapshot_time = -1
    trade_reject_count = 0

    def close_minute():
        require(minute_start is not None and minute_start + MINUTE <= end_limit, "non-complete minute")
        current = book.state() if minute_counts["depthUpdate"] else None
        trade_missing = current is None or bool(minute_counts[TRADE_BAD])
        flags = [] if current is not None else ["DEPTH_COVERAGE_UNAVAILABLE"]
        if minute_counts[TRADE_BAD]:
            flags.append(TRADE_BAD)
        record = {"symbol": "BTCUSDT", "interval_start_ms": minute_start,
                  "interval_end_ms": minute_start + MINUTE, "feature_available_at_ms": minute_start + MINUTE,
                  "source_max_received_at_ms": minute_max, "exported_at_ms": exported_at,
                  "segment_id": pin[0]["segment_id"], "bootstrap_id": pin[0]["bootstrap_id"],
                  "collector_incarnation_id": pin[0]["collector_incarnation_id"],
                  "source_manifest_hashes": sorted(prior_sources | minute_sources),
                  "interval_input_manifest_hashes": sorted(minute_sources), "missing_mask": current is None,
                  "quality_flags": flags, "trade_intensity_missing_mask": trade_missing,
                  "observed_invalid_trade_events": minute_counts[TRADE_BAD],
                  "trade_intensity": None if trade_missing else minute_counts["trade"] + minute_counts["aggTrade"]}
        if current:
            record.update(current)
        state.append(record)

    for batch_idx, (path, manifest, entry) in enumerate(zip(files, manifests, pin, strict=True)):
        per_batch = Counter()
        with gzip.open(path, "rb") as stream:
            for ordinal, line in enumerate(stream):
                row = decode(line)
                kind = row["type"]
                require(kind in {"depth_snapshot", "depthUpdate", "trade", "aggTrade"}, "unknown or gap event")
                require(all(row[k] == entry[k] for k in
                            ("segment_id", "bootstrap_id", "collector_incarnation_id")), "raw identity")
                per_batch[kind] += 1
                loc = {"manifest_sha256": entry["manifest_sha256"], "row_ordinal_0based": ordinal}
                if kind == "depth_snapshot":
                    require(batch_idx == 0 and row["symbol"] == "BTCUSDT", "non-root snapshot")
                    snapshot_time = iso_ms(row["retrieved_at_utc"])
                    book.snapshot(row)
                    continue
                event = row["event"]
                receive = field_int(row["received_at_ms"], "received_at_ms")
                event_time = field_int(event["E"], "exchange publish ms")
                transaction = field_int(event["T"], "exchange transaction ms")
                require(event["s"] == "BTCUSDT" and event["e"] == kind and
                        max(event_time, transaction) <= receive and receive >= last_raw_receive,
                        "raw event or receive clock")
                last_raw_receive = receive
                effective = max(receive, snapshot_time, last_effective)
                last_effective = effective
                if kind == "depthUpdate" and book.last_id is None:
                    starts["root"] = (effective // MINUTE + 1) * MINUTE
                    minute_start = starts["root"]
                    require(minute_start + MINUTE <= rotation and rotation + MINUTE <= end_limit,
                            "pilot windows outside verified coverage")
                trade_flags = trade_quality(event) if kind in {"trade", "aggTrade"} else []
                trade_reject_count += bool(trade_flags)
                if minute_start is not None:
                    while minute_start + MINUTE <= min(effective, end_limit):
                        close_minute()
                        prior_sources.update(minute_sources)
                        minute_start += MINUTE
                        minute_counts.clear()
                        minute_sources.clear()
                        minute_max = None
                    for window, start in starts.items():
                        if start <= effective < start + MINUTE:
                            if window not in anchors:
                                anchors[window] = book.checkpoint(window, start, prev_anchor)
                            raw[window].append(loc | {"window": window, "effective_available_at_ms": effective,
                                                      "quality_flags": trade_flags,
                                                      "original_event_row": row})
                    if minute_start <= effective < end_limit:
                        minute_counts[kind] += 1
                        minute_counts.update(trade_flags)
                        minute_sources.add(entry["manifest_sha256"])
                        minute_max = max(receive, minute_max if minute_max is not None else receive)
                if kind == "depthUpdate":
                    book.depth(event)
                    if minute_start is not None and effective < minute_start:
                        prior_sources.add(entry["manifest_sha256"])
                else:
                    trade = field_int(event["t"] if kind == "trade" else event["a"], "trade sequence")
                    require(trade > previous_trade, "trade order or duplicate")
                    previous_trade = trade
                prev_anchor = loc
        require(sum(per_batch.values()) == manifest["coverage"]["total_records"] and
                per_batch["depthUpdate"] == manifest["coverage"]["depth_events"] and
                per_batch["trade"] == manifest["coverage"]["raw_trade_events"] and
                per_batch["aggTrade"] == manifest["coverage"]["agg_trade_events"] and
                per_batch["depth_snapshot"] == entry["snapshot_count"] and
                book.last_id == entry["last_depth_u"], "raw coverage or end sequence")
        seen.update(per_batch)
    require(state and len(state) == (end_limit-starts["root"])//MINUTE, "complete minute grid")
    require(set(anchors) == set(raw) and all(raw.values()), "raw or checkpoint window missing")
    rotation_sources = {r["manifest_sha256"] for r in raw["rotation"]}
    require(rotation_sources == {pin[0]["manifest_sha256"], pin[1]["manifest_sha256"]},
            "rotation window did not cross the verified boundary")
    require(all(not state[(ts-starts["root"])//MINUTE]["missing_mask"] for ts in starts.values()),
            "pilot window is not clean")
    details = {"events_scanned": sum(seen.values()), "events_by_type": dict(seen), "windows": {
        k: {"start_ms": ts, "end_ms": ts+MINUTE, "rows": len(raw[k]), "checkpoint_rows": len(anchors[k]),
            "flagged_invalid_trade_rows": sum(bool(row["quality_flags"]) for row in raw[k])}
        for k, ts in starts.items()}, "complete_minutes": len(state),
        "missing_depth_minutes": sum(r["missing_mask"] for r in state),
        "missing_trade_intensity_minutes": sum(r["trade_intensity_missing_mask"] for r in state),
        "flagged_invalid_trade_rows": trade_reject_count}
    return (raw["root"]+raw["rotation"], anchors["root"]+anchors["rotation"], state), details


def venue_clock(leg, venue, opened, closed, observed):
    clock = field_int(leg["available_at_ms"], "venue actual availability")
    require(leg["open_time_ms"] == opened and leg["close_time_ms"] == closed and
            closed in {opened+BAR, opened+BAR-1} and opened+BAR <= clock <= observed and
            leg.get("venue", venue) == venue, "F2 venue clocks or schema")
    return clock


def f2_export(capture, validate_status):
    key = "f2/BTCUSDT/status/latest.json"
    raw, status_sha = capture.verified("f2/latest.json", key)
    status = decode(raw)
    validate_status(status)
    manifest_raw, manifest_sha = capture.verified("f2/manifest.json", status["manifest_key"], status["manifest_sha256"])
    payload_raw, payload_sha = capture.verified("f2/asset.json.gz", status["asset_key"], status["asset_sha256"])
    manifest = decode(manifest_raw)
    payload = decode(gzip.decompress(payload_raw), parse_float=str)
    published = datetime.fromisoformat(status["observed_at_utc"]).astimezone(timezone.utc)
    key_base = f"f2/BTCUSDT/prospective/{published:%Y/%m/%d}/F2_BTCUSDT_{published:%Y%m%dT%H%M%SZ}"
    require(manifest["schema"] == "qfos-f2-cross-venue-prospective-manifest/v3"
            and payload["schema"] == "qfos-f2-cross-venue-prospective-batch/v3"
            and manifest["asset_sha256"] == payload_sha and manifest["asset_bytes"] == len(payload_raw)
            and status["asset_key"] == key_base+".json.gz"
            and status["manifest_key"] == key_base+".json.gz.manifest.json", "F2 immutable manifest")
    for doc in (status, manifest, payload):
        require(doc["authority"] == F2_AUTHORITY and doc["performance_trial_consumed"] is False, "F2 authority")
        require(all(doc[name] == status[name] for name in
                    ("collector_contract", "dataset_id", "observed_at_utc", "availability_semantics",
                     "aligned_closed_bar_count", "first_open_time_ms", "last_open_time_ms")), "F2 linked metadata")
    require(manifest["strict_pit_for_collected_batch"] is True and
            manifest["historical_rest_backfill_promoted_to_strict_pit"] is False, "F2 PIT flags")
    provenance = {r["venue"]: r for r in payload["providers"]}
    require(set(provenance) == VENUES and len(payload["providers"]) == 3, "F2 provider provenance")
    source_identities = {name: {field: entry[field] for field in ("source", "instrument")}
                         for name, entry in provenance.items()}
    source_identities["BINANCE"]["source_manifest_sha256s"] = [
        r["manifest_sha256"] for r in provenance["BINANCE"]["accepted_manifest_provenance"]]
    observed = iso_ms(status["observed_at_utc"])
    last = -1
    rows = []
    for row in payload["rows"]:
        c, t, available = (field_int(row[v], v) for v in ("close_time_ms", "open_time_ms", "available_at_ms"))
        require(t % BAR == 0 and last < t and set(row["venues"]) == VENUES, "F2 unique exact intersection")
        clocks = {venue: venue_clock(leg, venue, t, c, observed) for venue, leg in row["venues"].items()}
        require(available == max(clocks.values()), "F2 joined availability")
        last = t
        rows.append(row | {"observed_at_utc": status["observed_at_utc"], "venue_available_at_ms": clocks,
                           "source_manifest_sha256": manifest_sha, "source_asset_sha256": payload_sha,
                           "venue_source_identities": source_identities,
                           "revision": row.get("revision"), "missing_mask": False})
    require(rows and len(rows) == status["aligned_closed_bar_count"] and
            rows[0]["open_time_ms"] == status["first_open_time_ms"] and
            last == status["last_open_time_ms"], "F2 row coverage")
    info = {"status": "PASS", "authority": 0, "observed_at_utc": status["observed_at_utc"],
            "pointer_age_seconds_at_read": (iso_ms(capture.receipt["completed_at_utc"])-observed)/1000,
            "rows": len(rows), "venues": sorted(VENUES), "pointer_sha256": status_sha,
            "manifest_sha256": manifest_sha, "asset_sha256": payload_sha,
            "asset_bytes": len(payload_raw), "contract": status["collector_contract"]}
    return rows, info


def m3_export(capture, pin, upstream, summarize, exported_at, scratch):
    manifests, files, loaded, details = [], [], [], []
    for index, entry in enumerate(pin):
        raw, md = capture.verified(f"m3/{index}.manifest.json", entry["manifest_key"], entry["manifest_sha256"])
        manifest = decode(raw)
        require(manifest["schema"] == "qfos-m3-r2-batch-manifest/v3" and manifest["symbol"] == "BTCUSDT"
                and not any(manifest["authority"].values()), "M3 manifest schema/authority")
        batch = manifest["batch"]
        require((batch["r2_manifest_key"], batch["r2_object_key"], batch["sha256"]) ==
                (entry["manifest_key"], entry["batch_key"], entry["batch_sha256"]), "M3 manifest key binding")
        target = scratch / Path(entry["batch_key"]).name
        _, digest = capture.verified(f"m3/{index}.jsonl.gz", entry["batch_key"], entry["batch_sha256"], target)
        require(target.stat().st_size == batch["bytes"], "M3 manifest byte length")
        independent = summarize(target, symbol="BTCUSDT", object_key=entry["batch_key"],
                                manifest_key=entry["manifest_key"])
        for field in ("schema", "symbol", "source", "source_contract", "batch", "coverage", "segments"):
            require(independent[field] == manifest[field], f"original V3 manifest recomputation: {index}/{field}")
        files.append(target)
        manifests.append(manifest)
        loaded.append((entry["manifest_key"], manifest, raw))
        details.append({"batch_sha256": digest, "manifest_sha256": md,
                        "compressed_bytes": batch["bytes"], "events": manifest["coverage"]["total_records"]})
    accepted, proofs = upstream.evaluate_continuity(loaded)
    require(len(accepted) == 4 and [p["status"] for p in proofs] ==
            ["ROOT_SNAPSHOT_ACCEPTED"] + ["BOUNDARY_CONTINUITY_PASS"]*3, "upstream V4 chain")
    require([p["current"] for p in proofs] == pin, "pinned proof chain identity")
    projections, summary = build_m3_export(files, manifests, pin, exported_at)
    return projections, summary | {"status": "PASS", "authority": 0, "root_bridge": "PASS",
                                  "v4_original_function_parity": "PASS", "objects": details,
                                  "read_completed_at_utc": capture.receipt["completed_at_utc"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--m3", type=Path, required=True)
    parser.add_argument("--f2", type=Path, required=True)
    parser.add_argument("--pinned-lab", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--exported-at-ms", type=int)
    args = parser.parse_args()
    config = decode((Path(__file__).resolve().parents[1]/"specs/M3_PILOT_PIN.json").read_bytes())
    pin = config["pilot_chain"]
    require(len(pin) == 4 and config["authority"] == 0, "pilot authority or inventory")
    sys.path.insert(0, str(args.pinned_lab.resolve()))
    m3_catalog = importlib.import_module("sync_m3_r2_catalog_v4")
    summary = importlib.import_module("m3_r2_manifest_v3").summarize_batch
    f2 = importlib.import_module("sync_f2_status_from_r2").validate_active_status
    instant = args.exported_at_ms if args.exported_at_ms is not None else now_ms()
    with tarfile.open(args.f2, "r") as f2tar:
        f2_rows, f2_receipt = f2_export(Capture(f2tar), f2)
    with TemporaryDirectory(dir=args.out.resolve().parent) as work, tarfile.open(args.m3, "r") as m3tar:
        projections, m3_receipt = m3_export(Capture(m3tar), pin, m3_catalog, summary, instant, Path(work))
    fields = ["M3_RAW_PILOT", "M3_BOOK_CHECKPOINT", "M3_STATE_1M", "F2_PIT_15M"]
    sources = [[r["manifest_sha256"] for r in pin]]*3 + [[f2_receipt["manifest_sha256"]]]
    dataset = "QFOS.V019." + sha(canonical({"m3_manifests": sources[0], "f2_manifest": sources[3]}))[:24]
    args.out.mkdir(exist_ok=False)
    entries = [make_shards(args.out, dataset, kind, rows, lineage)
               for kind, rows, lineage in zip(fields, (*projections, f2_rows), sources, strict=True)]
    export = {"dataset_id": dataset, "authority": 0, "schema_version": 1, "exported_at_ms": instant,
              "mode": "OUTCOME_BLIND_DATA_ONLY", "datasets": entries}
    payload = canonical(export)
    (args.out/"export_manifest.json").write_bytes(payload)
    readback = read_shards(args.out, decode((args.out/"export_manifest.json").read_bytes()))
    receipt = {"status": "PASS", "authority": 0, "m3": m3_receipt, "f2": f2_receipt, "export_readback": readback,
               "export_manifest_sha256": sha(payload), "datasets": [
                   {k: x[k] for k in ("kind", "rows", "source_manifest_ids", "ordered_rows_sha256")}
                   for x in entries]}
    with args.receipt.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(receipt, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    print(json.dumps(readback))


if __name__ == "__main__":
    main()
