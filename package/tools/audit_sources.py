"""Independent source/hash/time-axis/Parquet checks without the ingest modules."""

import hashlib
import json
import math
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import duckdb
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
DAY = 86_400_000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes(), parse_constant=lambda value: require(False, value))


def compact(value, *, sort=False):
    return json.dumps(value, sort_keys=sort, ensure_ascii=True, allow_nan=False,
                      separators=(",", ":")).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def ms(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp() * 1000)


def verify_identity(manifest, key):
    body = manifest.copy()
    expected = body.pop(key)
    require(digest(compact(body, sort=True)) == expected, key)


def check_rows(rows, spec):
    kind, symbol = spec["kind"], spec["symbol"]
    start, end = ms(spec["start"]), ms(spec["end"])
    missing = 0
    if kind == "funding":
        timestamps = [row["fundingTime"] for row in rows]
        require(start <= timestamps[0] <= start + DAY // 3 + 60_000 and
                end - DAY // 3 - 60_000 <= timestamps[-1] <= end, f"funding boundaries: {symbol}")
        for row in rows:
            require(list(row) == ["symbol", "fundingTime", "fundingRate", "markPrice", "rateType"],
                    f"funding key order: {symbol}")
            require(row["symbol"] == symbol and isinstance(row["fundingRate"], str)
                    and Decimal(row["fundingRate"]).is_finite(), f"funding schema: {symbol}")
            mark = row["markPrice"]
            require(isinstance(mark, str), f"funding mark type: {symbol}")
            if mark == "":
                require(row["fundingTime"] < ms("2024-01-01"), f"evaluation mark absent: {symbol}")
                missing += 1
            else:
                require(Decimal(mark).is_finite() and Decimal(mark) > 0, f"funding mark: {symbol}")
        require(all(0 < b - a <= DAY // 3 + 60_000 for a, b in zip(timestamps, timestamps[1:])),
                f"funding spacing: {symbol}")
    else:
        timestamps = [row[0] for row in rows]
        require(timestamps == list(range(start, end + 1, DAY)), f"daily grid: {symbol}/{kind}")
        for row in rows:
            require(len(row) == 12 and type(row[6]) is int and row[6] == row[0] + DAY - 1,
                    f"bar close clock: {symbol}/{kind}")
            require(type(row[8]) is int and all(isinstance(row[i], str) for i in (1, 2, 3, 4, 5, 7, 9, 10, 11)),
                    f"bar types: {symbol}/{kind}")
            o, h, low, close, q, buy = map(Decimal, (row[1], row[2], row[3], row[4], row[7], row[10]))
            require(all(n.is_finite() for n in (o, h, low, close, q, buy)) and
                    0 < low <= min(o, close) <= max(o, close) <= h and 0 <= buy <= q,
                    f"bar values: {symbol}/{kind}")
    require(all(type(t) is int for t in timestamps) and len(set(timestamps)) == len(rows),
            f"integer unique timestamps: {symbol}/{kind}")
    return timestamps, missing


def audit():
    spec = load(ROOT / "specs/C8_vault_spec.json")
    stage_root, lake_root = ROOT / "datasets/C9_stage", ROOT / "datasets/C8"
    stage, lake = [load(p / "manifest.json") for p in (stage_root, lake_root)]
    verify_identity(stage, "manifest_sha256")
    verify_identity(lake, "lake_id")
    expected_spec = digest(compact(spec, sort=True))
    require(stage["spec_hash"] == lake["spec_sha256"] == expected_spec, "spec digest")
    require(stage["authority"] == lake["authority"] == 0 and stage["missing"] == [] and
            stage["status"] == "READY_FOR_FULL_IMPORT" and
            lake["status"] == "VERIFIED_FULL_CONNECTOR_EXPORTS_NOT_HTTP_WIRE", "lake acceptance state")
    require(lake["source_dataset_id"] == spec["source_dataset_id"], "source dataset identity")
    perp_root = lake_root / "perp"
    perp = load(perp_root / "manifest.json")
    verify_identity(perp, "dataset_id")
    require(perp["authority"] == 0 and perp["status"] == "VERIFIED_CONNECTOR_PROJECTION_NOT_PROMOTED"
            and lake["perp_dataset_id"] == perp["dataset_id"] and
            perp["config"] == load(ROOT / "registry/C7_page_manifest.json") and
            perp["config_sha256"] == digest(compact(perp["config"], sort=True)), "perpetual projection manifest")
    projection_path = perp_root / "projection.json"
    require(sha(projection_path) == perp["projection_sha256"], "projection digest")
    projection = load(projection_path)
    parquet_root = lake_root / "parquet" / lake["lake_id"]
    parquet = load(parquet_root / "manifest.json")
    require(parquet["lake_id"] == lake["lake_id"] and parquet["authority"] == 0 and
            parquet["format"] == "Parquet-derived-not-source", "Parquet identity")
    files = {name.replace("\\", "/"): value for name, value in parquet["files"].items()}
    require(set(files) == {p.relative_to(parquet_root).as_posix() for p in parquet_root.rglob("*.parquet")},
            "Parquet file inventory")
    exports = {}
    for path in sorted((ROOT / "exports").glob("*.json")):
        file_hash = sha(path)
        require((stage_root / "objects" / (file_hash + ".raw")).read_bytes() == path.read_bytes(),
                f"stage byte lineage: {path.name}")
        exports[file_hash] = (path.name, load(path))
    require(len(exports) == 10 and len(list((stage_root / "objects").glob("*.raw"))) == 10,
            "source file inventory")
    require({p.name for p in (lake_root / "raw").glob("*.raw")} == set(lake["objects"]),
            "lake object inventory")
    for name, size in lake["objects"].items():
        path = lake_root / "raw" / name
        require(path.stat().st_size == size and sha(path) + ".raw" == name, f"lake object hash: {name}")
    details = {}
    array_values = {}
    with duckdb.connect() as db:
        for record in spec["arrays"]:
            symbol, kind = record["symbol"], record["kind"]
            key = f"{symbol}/{kind}"
            stage_record, lake_record = stage["records"][key], lake["records"][key]
            export_name, export = exports[stage_record["export_sha256"]]
            rows = export[kind]
            array_sha = digest(compact(rows))
            for receipt in (stage_record, lake_record):
                require((receipt["array_sha256"], receipt["rows"], receipt["source_page"]) ==
                        (array_sha, len(rows), record["page"]), f"array receipt: {key}")
            require((array_sha, len(rows), export["symbol"]) == (record["sha256"], record["rows"], symbol),
                    f"frozen spec: {key}")
            raw = lake_root / "raw" / lake_record["source_file"]
            derived = stage_root / "derived_exports" / (symbol + ".json")
            require(sha(raw) == lake_record["export_sha256"] and raw.read_bytes() == derived.read_bytes()
                    and compact(load(raw)[kind]) == compact(rows), f"lake normalization: {key}")
            timestamps, warmup_missing = check_rows(rows, record)
            relative = f"kind={kind}/symbol={symbol}/part-000.parquet"
            partition = parquet_root / relative
            expected = files[relative]
            file_sha = sha(partition)
            table = pq.ParquetFile(partition).read()
            raw_back = list(map(json.loads, table["raw_json"].to_pylist()))
            require(expected == {"sha256": file_sha, "rows": len(rows)}
                    and timestamps == table["timestamp_ms"].to_pylist()
                    and digest(compact(raw_back)) == array_sha, f"Parquet round-trip: {key}")
            if kind == "funding":
                columns = {"funding_rate": [r["fundingRate"] for r in rows],
                           "mark_price": [r["markPrice"] or None for r in rows]}
            else:
                columns = {name: [r[index] for r in rows] for index, name in
                           enumerate(("open", "high", "low", "close"), 1)}
            require(all(table[name].to_pylist() == values for name, values in columns.items()),
                    f"Parquet decimal columns: {key}")
            count = db.execute("SELECT count(*), count(DISTINCT timestamp_ms), min(timestamp_ms), "
                               "max(timestamp_ms) FROM read_parquet(?)", [str(partition)]).fetchone()
            require(count == (len(rows), len(rows), timestamps[0], timestamps[-1]), f"DuckDB count: {key}")
            details[key] = {"rows": len(rows), "sha256": array_sha, "export": export_name,
                            "export_sha256": stage_record["export_sha256"],
                            "derived_export_sha256": lake_record["export_sha256"],
                            "partition_sha256": file_sha, "first_ms": timestamps[0],
                            "last_ms": timestamps[-1], "warmup_missing_marks": warmup_missing,
                            "max_gap_ms": max(b-a for a, b in zip(timestamps, timestamps[1:]))}
            array_values[key] = rows
    for symbol in spec["symbols"]:
        rows, funding = array_values[f"{symbol}/klines"], array_values[f"{symbol}/funding"]
        pm = perp["records"][symbol]
        raw = perp_root / "raw" / pm["file"]
        normalized = lake_root / "_perp_exports" / (symbol + ".json")
        require(sha(raw) == pm["export_sha256"] and normalized.read_bytes() == raw.read_bytes(),
                f"perpetual byte lineage: {symbol}")
        require(compact(load(raw)["klines"]) == compact(rows) and
                compact(load(raw)["funding"]) == compact(funding), f"projection source arrays: {symbol}")
        bars = [[r[0], *map(float, (r[1], r[2], r[3], r[4], r[7], r[10]))] for r in rows]
        funds = [[r["fundingTime"], float(r["fundingRate"]),
                  float(r["markPrice"]) if r["markPrice"] else None] for r in funding]
        require(projection[symbol] == {"perp": bars, "f": funds}
                and all(math.isfinite(value) for row in bars for value in row), f"projection rows: {symbol}")
    total = sum(r["rows"] for r in details.values())
    require(len(details) == len(files) == 20 and total == stage["rows"] == lake["rows"] == 44_248,
            "array/partition/row coverage")
    require(set(details) == set(stage["records"]) == set(lake["records"]), "stage/lake inventory")
    return {"status": "PASS", "authority": 0, "rows": total, "arrays": len(details),
            "partitions": len(files), "export_files": len(exports), "details": details,
            "warmup_missing_marks": sum(row["warmup_missing_marks"] for row in details.values()),
            "stage_manifest_sha256": stage["manifest_sha256"], "lake_id": lake["lake_id"],
            "perp_dataset_id": perp["dataset_id"], "source_dataset_id": lake["source_dataset_id"],
            "projection_sha256": perp["projection_sha256"], "evaluation_missing_marks": 0}


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2, allow_nan=False))
