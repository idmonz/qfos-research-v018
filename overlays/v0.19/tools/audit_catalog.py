"""Recompute the current V4 metadata catalog, with no raw-data outcome access."""

import argparse
import hashlib
import json
import sys
import tarfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from export_research_vault import Capture, iso_ms
from vault_core import decode, file_sha, require, sha


def load(path):
    return decode(path.read_bytes())


def git_blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode("ascii") + raw).hexdigest()


def source_catalog(capture, upstream, pin):
    inventory = decode(capture.raw("m3_manifest_inventory.json"))
    require(len({r[0] for r in inventory}) == len(inventory) == capture.receipt["manifest_list"]["count"],
            "complete M3 inventory receipt")
    require(len(capture.receipt["objects"]) == len(inventory), "manifest GET inventory")
    loaded = []
    for i, (key, size, _) in enumerate(inventory):
        raw, _ = capture.verified(f"catalog/{i:05d}.json", key)
        require(len(raw) == size and key.startswith("m3/BTCUSDT/manifests/"), "list and GET identity")
        manifest = decode(raw)
        require(manifest["symbol"] == "BTCUSDT" and not any(manifest["authority"].values())
                and manifest["batch"].get("r2_manifest_key", key) == key, "catalog manifest schema")
        loaded.append((key, manifest, raw))
    eligible, proofs = upstream.evaluate_continuity(loaded)
    counts = Counter(p["status"] for p in proofs)
    selected = {p["current"]["manifest_key"]: p["current"] for p in proofs if p["research_history_eligible"]}
    require(all(selected.get(row["manifest_key"]) == row for row in pin), "current catalog pinned pilot continuity")
    hours, days, _, last_event_ms, _ = upstream._proven_duration_and_days([m for _, m, _ in eligible])
    lag = (iso_ms(capture.receipt["completed_at_utc"])-last_event_ms)/1000
    return {"status": "PASS", "authority": 0, "scope": "R2 list plus GET of M3 manifests; raw objects revalidated for the fixed pilot only",
            "listed_and_get_verified": len(loaded), "manifest_list_sha256": sha(capture.raw("m3_manifest_inventory.json")),
            "research_eligible": len(eligible), "proof_counts": dict(counts), "proven_clean_union_hours": hours,
            "proven_utc_days": len(days), "last_proven_event_utc": datetime.fromtimestamp(last_event_ms/1000, timezone.utc).isoformat(),
            "last_proven_event_age_seconds_at_read": lag, "read_completed_at_utc": capture.receipt["completed_at_utc"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stream", type=Path, required=True)
    parser.add_argument("--snapshots", type=Path, required=True)
    parser.add_argument("--pinned-lab", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.pinned_lab.resolve()))
    import sync_m3_r2_catalog_v4 as upstream
    pin = load(Path(__file__).resolve().parents[1]/"specs/M3_PILOT_PIN.json")
    pinned = {Path(name).name: digest for name, digest in pin["source_blob_shas"].items()}
    for name, digest in pinned.items():
        require(git_blob((args.snapshots/name).read_bytes()) == digest, "archived Git blob SHA")
    registry = load(args.snapshots/"FOUNDATION_DATA_REGISTRY_V2.json")
    entries = registry["foundations"]
    foundation_summary = {f["dataset_id"]: f["state"] for f in entries}
    f0name, f1name = "F0_BTC_SPOT_PERP_15M_V2.json", "F1_BTC_DERIVATIVES_STATE_V1.json"
    f0, f1 = [load(args.snapshots/n) for n in (f0name, f1name)]
    f2 = load(args.snapshots/"F2_FOUNDATION_READINESS.json")
    require((f2["minimum_unique_exact_aligned_bars"], f2["reference_expected_intervals"],
             f2["minimum_distinct_utc_days"]) == (605, 672, 7), "frozen F2 coverage gate")
    require(not any(registry["authority"].values()) and all(
        not any(x["authority"].values()) and x["performance_trial_consumed"] is False
        for x in (f0, f1, f2)), "foundation authority")
    previous = load(args.snapshots/"M3_CATALOG.json")
    deployed = load(args.snapshots/"M3_VPS_CATALOG.json")
    with tarfile.open(args.stream) as tar:
        current = source_catalog(Capture(tar), upstream, pin["pilot_chain"])
    print(json.dumps({
        "authority": 0, "status": "PASS", "catalog_archive_sha256": file_sha(args.stream),
        "historical_git_blobs_verified": pinned, "pinned_upstream_commit": pin["source_commit"],
        "pinned_module_sha256": {p.name: file_sha(p) for p in sorted(args.pinned_lab.glob("*.py"))},
        "git_catalog_snapshot": {"observed_at_utc": previous["observed_at_utc"], "manifests": previous["manifest_count"],
                                 "eligible": previous["research_eligible_manifest_count"]},
        "deployed_checkout_catalog_snapshot": {"observed_at_utc": deployed["observed_at_utc"],
                                              "manifests": deployed["manifest_count"]},
        "m3_current_metadata": current,
        "foundation_registry_observed_at_utc": registry["observed_at_utc"],
        "foundation_registry_states": foundation_summary,
        "f0": {"manifest_sha256": file_sha(args.snapshots/f0name), "schema": f0["schema"],
               "coverage": f0["coverage"], "interval": f0["interval"], "created_at_utc": f0["created_at_utc"],
               "availability_semantics": f0["availability_semantics"]},
        "f1": {"manifest_sha256": file_sha(args.snapshots/f1name), "schema": f1["schema"],
               "capabilities": f1["capabilities"], "interval": f1["interval"], "created_at_utc": f1["created_at_utc"],
               "availability_semantics": f1["availability_semantics"]},
        "f2_archived_readiness": {k: f2[k] for k in ("observed_at_utc", "status", "policy_id",
             "minimum_unique_exact_aligned_bars", "reference_expected_intervals", "unique_exact_aligned_bars",
             "minimum_distinct_utc_days", "distinct_utc_days")},
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
