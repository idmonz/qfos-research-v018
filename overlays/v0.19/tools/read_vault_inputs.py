"""Read the fixed M3/F2 research inputs through an existing VPS SSH/R2 identity.

Streams an inspection archive to a caller-supplied private path. The remote
program uses only S3 GetObject and ListObjectsV2. Secrets stay on the VPS.
"""

import argparse
import json
import os
import subprocess
from pathlib import Path


REMOTE = r'''
import hashlib, io, json, re, sys, tarfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from botocore.exceptions import ClientError
from collect_f2_cross_venue_pit import r2_client

client, bucket = r2_client()
if bucket != "qfos-m3-research":
    raise ValueError("unexpected R2 bucket")

def add_bytes(archive, name, data):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    archive.addfile(info, io.BytesIO(data))

def stream_object(archive, name, key, inspect=False):
    try:
        obj = client.get_object(Bucket=bucket, Key=key)
    except ClientError as error:
        code = str(error.response["Error"].get("Code", "UNKNOWN"))
        return {"key": key, "state": "GET_FAILED", "code": code}, None
    length = int(obj["ContentLength"])
    meta = obj.get("Metadata") or {}
    declared_sha = meta.get("qfos-sha256") or meta.get("sha256")
    if declared_sha is not None and not re.fullmatch("[0-9a-f]{64}", declared_sha):
        raise ValueError("invalid R2 hash metadata")
    with obj["Body"] as body:
        if inspect:
            if length > 1024 * 1024:
                raise ValueError("F2 latest pointer over size limit")
            raw = body.read()
            if len(raw) != length:
                raise ValueError("F2 pointer content length")
            add_bytes(archive, name, raw)
        else:
            info = tarfile.TarInfo(name)
            info.size = length
            archive.addfile(info, body)
            raw = None
    return {"key": key, "state": "GET", "bytes": length, "get_metadata_sha256": declared_sha}, raw

def list_m3(archive, receipt):
    manifests = []
    try:
        pages = client.get_paginator("list_objects_v2")
        for page in pages.paginate(Bucket=bucket, Prefix="m3/BTCUSDT/manifests/"):
            for row in page.get("Contents", []):
                if re.fullmatch(r"m3/BTCUSDT/manifests/\d{4}/\d{2}/\d{2}/[^/]+\.manifest\.json", row["Key"]):
                    manifests.append([row["Key"], int(row["Size"]), row["LastModified"].isoformat()])
        add_bytes(archive, "m3_manifest_inventory.json", json.dumps(manifests, separators=(",", ":")).encode())
        receipt["manifest_list"] = {"state": "LIST", "count": len(manifests)}
    except ClientError as error:
        receipt["manifest_list"] = {"state": "LIST_FAILED", "code": str(error.response["Error"].get("Code", "UNKNOWN"))}
    return manifests

def read_m3(archive, receipt):
    list_m3(archive, receipt)

    for i, item in enumerate(PIN):
        for kind in ("manifest", "batch"):
            key = item[f"{kind}_key"]
            if not re.fullmatch(r"m3/BTCUSDT/(?:batches|manifests)/2026/11/04/[A-Za-z0-9_.]+", key):
                raise ValueError("M3 pilot scope")
            name = f"m3/{i}." + ("manifest.json" if kind == "manifest" else "jsonl.gz")
            receipt["objects"][name], _ = stream_object(archive, name, key)

def read_catalog(archive, receipt):
    manifests = list_m3(archive, receipt)
    def read_manifest(entry):
        key, listed_size, _ = entry
        try:
            obj = client.get_object(Bucket=bucket, Key=key)
        except ClientError as error:
            return {"key": key, "state": "GET_FAILED", "code": str(error.response["Error"].get("Code", "UNKNOWN"))}, None
        length = int(obj["ContentLength"])
        if not 0 < length == listed_size <= 1024 * 1024:
            raise ValueError("M3 manifest size changed or outside bounds")
        with obj["Body"] as body:
            raw = body.read()
        meta = obj.get("Metadata") or {}
        expected = meta.get("qfos-sha256") or meta.get("sha256")
        if expected != hashlib.sha256(raw).hexdigest() or length != len(raw):
            raise ValueError("M3 manifest GET digest/length")
        return {"key": key, "state": "GET", "bytes": length, "get_metadata_sha256": expected}, raw
    with ThreadPoolExecutor(max_workers=6) as pool:
        for index, (record, data) in enumerate(pool.map(read_manifest, manifests)):
            name = f"catalog/{index:05d}.json"
            receipt["objects"][name] = record
            if data is not None:
                add_bytes(archive, name, data)

def read_f2(archive, receipt):
    name = "f2/latest.json"
    receipt["objects"][name], raw = stream_object(archive, name, "f2/BTCUSDT/status/latest.json", inspect=True)
    if raw is not None:
        status = json.loads(raw)
        try:
            if hashlib.sha256(raw).hexdigest() != receipt["objects"][name]["get_metadata_sha256"]:
                raise ValueError("F2 pointer metadata digest")
            # Compare the version on the wire. The deployed helper can predate
            # the V3 publisher. Use the approved V3 status schema and gates.
            authority = status["authority"]
            if (status["schema"] != "qfos-f2-cross-venue-collector-status/v2"
                or status["collector_contract"] != "QFOS_F2_BTC_CROSS_VENUE_PROSPECTIVE_PIT_V3"
                or status["status"] != "PROSPECTIVE_COLLECTION_ACTIVE"
                or status["strict_pit_for_collected_batch"] is not True
                or status["historical_rest_backfill_promoted_to_strict_pit"] is not False
                or status["r2_roundtrip_integrity_pass"] is not True
                or status["performance_trial_consumed"] is not False
                or status["foundation_ready"] is not False
                or int(status["aligned_closed_bar_count"]) <= 0
                or authority != dict(validated_alpha=False, pool=False, portfolio=False, execution=False)):
                raise ValueError("F2 V3 pointer schema or authority")
            for kind, suffix, name in (("manifest", r"\.json\.gz\.manifest\.json", "f2/manifest.json"),
                                       ("asset", r"\.json\.gz", "f2/asset.json.gz")):
                key = status[f"{kind}_key"]
                if not re.fullmatch(r"f2/BTCUSDT/prospective/\d{4}/\d{2}/\d{2}/F2_BTCUSDT_\d{8}T\d{6}Z" + suffix, key):
                    raise ValueError("F2 object scope")
                receipt["objects"][name], _ = stream_object(archive, name, key)
        except (KeyError, TypeError, ValueError) as error:
            receipt["f2_status_validation"] = str(error)

started = datetime.now(timezone.utc)
receipt = {"schema": "qfos-v019-r2-stream/v1", "authority": 0,
           "started_at_utc": started.isoformat(), "objects": {}}
with tarfile.open(fileobj=sys.stdout.buffer, mode="w|") as archive:
    if MODE in ("m3", "all"):
        read_m3(archive, receipt)
    if MODE in ("f2", "all"):
        read_f2(archive, receipt)
    if MODE == "catalog":
        read_catalog(archive, receipt)
    if MODE == "heartbeat":
        key = "m3/BTCUSDT/status/heartbeat.json"
        receipt["objects"]["heartbeat.json"], _ = stream_object(archive, "heartbeat.json", key, inspect=True)
    receipt["completed_at_utc"] = datetime.now(timezone.utc).isoformat()
    add_bytes(archive, "r2_transport_receipt.json", json.dumps(receipt, sort_keys=True).encode())
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pin", type=Path, required=True)
    parser.add_argument("--host", required=True)
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plane", choices=("m3", "f2", "catalog", "heartbeat", "all"), default="all")
    args = parser.parse_args()
    pin = json.loads(args.pin.read_bytes())["pilot_chain"]
    if len(pin) != 4:
        raise ValueError("expected four pinned batches")
    remote_source = ("PIN = " + repr(pin) + "\nMODE = " + repr(args.plane) + "\n" + REMOTE).encode("ascii")
    command = [
        "ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-o", "IdentitiesOnly=yes",
        "-o", "ConnectTimeout=15", "-i", str(args.identity), args.host,
        "sudo -n /bin/bash -c 'set -a; . /etc/qfos-m3.env; set +a; "
        "cd /opt/qfos_alpha_research_lab; export PYTHONPATH=scripts; exec .venv_m3/bin/python -B -'",
    ]
    with args.output.open("xb") as output:
        result = subprocess.run(command, input=remote_source, stdout=output, check=False)
    if result.returncode:
        raise SystemExit(result.returncode)
    print(json.dumps({"status": "STREAM_COMPLETE", "bytes": os.stat(args.output).st_size, "authority": 0}))


if __name__ == "__main__":
    main()
