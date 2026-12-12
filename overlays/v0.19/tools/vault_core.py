"""Portable canonical payload serialization and fail-closed shard readback."""

import hashlib
import json
from pathlib import Path

SAFE_INT = (1 << 53) - 1
MAX_ROWS = 100
MAX_BYTES = 65_536


def require(check, message):
    if not check:
        raise ValueError(message)


def sha(payload):
    return hashlib.sha256(payload).hexdigest()


def file_sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def unique_fields(items):
    obj = dict(items)
    require(len(obj) == len(items), "duplicate JSON key")
    return obj


def decode(raw, **kw):
    def fail_constant(x):
        raise ValueError(f"unsupported number {x}")
    return json.loads(raw, object_pairs_hook=unique_fields, parse_constant=fail_constant, **kw)


def canonical(value):
    def emit(item):
        if isinstance(item, str):
            item.encode("utf-8", "strict")
            return json.dumps(item, ensure_ascii=False)
        if item is None or type(item) is bool:
            return json.dumps(item)
        if type(item) is int:
            require(abs(item) <= SAFE_INT, "integer outside JS safe range")
            return str(item)
        if isinstance(item, list):
            return "[" + ",".join(map(emit, item)) + "]"
        if isinstance(item, dict):
            fields = sorted(item, key=lambda k: k.encode("utf-16-be"))
            return "{" + ",".join(emit(k) + ":" + emit(item[k]) for k in fields) + "}"
        raise ValueError(f"unsupported canonical type {type(item).__name__}")
    return emit(value).encode("utf-8")


def make_shards(out, dataset, kind, rows, sources):
    require(bool(rows) and len(set(sources)) == len(sources), f"empty {kind} or duplicate sources")
    result = []
    offset = 0
    while offset < len(rows):
        index = len(result)
        count = min(MAX_ROWS, len(rows) - offset)
        while count > 0:
            batch = rows[offset:offset+count]
            core = {"dataset_id": dataset, "schema_version": 1, "kind": kind, "chunk_index": index,
                    "offset": offset, "row_count": count, "rows": batch, "source_manifest_ids": sources}
            raw = canonical(core | {"sha256": sha(canonical(core))})
            if len(raw) <= MAX_BYTES:
                break
            count //= 2
        require(count > 0, f"row exceeds shard size bound: {kind}/{offset}")
        name = f"{kind}.{index:05d}.json"
        with (out/name).open("xb") as file:
            file.write(raw)
        result.append({"file": name, "file_sha256": sha(raw), "bytes": len(raw), "chunk_index": index,
                       "offset": offset, "rows": count})
        offset += count
    return {"kind": kind, "rows": len(rows), "source_manifest_ids": sources, "chunks": result,
            "ordered_rows_sha256": sha(canonical(rows))}


def read_shards(out, manifest):
    require(manifest["authority"] == 0, "export authority")
    entries = manifest["datasets"]
    require(len({x["kind"] for x in entries}) == len(entries), "duplicate dataset kind")
    expected_names = set()
    for entry in entries:
        rows = []
        for index, r in enumerate(entry["chunks"]):
            name = r["file"]
            require(name == f'{entry["kind"]}.{index:05d}.json' and Path(name).name == name and
                    name not in expected_names, "unexpected or duplicate shard name")
            expected_names.add(name)
            raw = (out/name).read_bytes()
            require(len(raw) == r["bytes"] <= MAX_BYTES and sha(raw) == r["file_sha256"], "shard file hash")
            value = decode(raw)
            require(canonical(value) == raw, "shard canonical bytes")
            digest = value.pop("sha256")
            require(sha(canonical(value)) == digest, "shard payload hash")
            require(value["kind"] == entry["kind"] and value["dataset_id"] == manifest["dataset_id"]
                    and value["schema_version"] == 1 and value["source_manifest_ids"] == entry["source_manifest_ids"]
                    and value["chunk_index"] == r["chunk_index"] == index
                    and value["offset"] == r["offset"] == len(rows), "shard identity or offset")
            chunk = value["rows"]
            require(0 < len(chunk) == r["rows"] == value["row_count"] <= MAX_ROWS, "row count")
            rows.extend(chunk)
        require(len(rows) == entry["rows"] and sha(canonical(rows)) == entry["ordered_rows_sha256"],
                "dataset stream identity")
    require({p.name for p in out.glob("*.json") if p.name != "export_manifest.json"} == expected_names,
            "unexpected or missing export files")
    return {"status": "PASS", "authority": 0, "shards": len(expected_names),
            "rows_by_kind": {entry["kind"]: entry["rows"] for entry in entries}}
