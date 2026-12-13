from shared import *
from datetime import datetime, timezone
import tarfile


def sources(d):
    c = load(d / "catalog.json")
    q = load(d / "quality.json")
    check(q["export_manifest_sha256"] == sha(Q / "export_manifest.json"), "Q19 digest")
    with tarfile.open(d / "catalog.tar") as a:
        manifests = [
            json.load(a.extractfile(k)) for k in a if k.name.startswith("catalog/")
        ]
    check(
        len(manifests) == c["m3_current_metadata"]["listed_and_get_verified"],
        "metadata",
    )
    return dict(
        overlay_parent=load(P / "design.json")["parents"],
        base_digest=sha(B / "PACKAGE_SHA256_v018.json"),
        C8=load(B / "datasets/C8/perp/manifest.json")["dataset_id"],
        C7=sha(B / "results/C7_full/manifest.json"),
        C12B=sha(B / "results/C12B_execution/execution_daily.json.gz"),
        C15_protocol=sha(d / "protocol.md"),
        M3_catalog=c["m3_current_metadata"],
        catalog_total_bytes=sum(x["batch"]["bytes"] for x in manifests),
        catalog_records=sum(x["coverage"]["total_records"] for x in manifests),
        lab_helpers=c["pinned_module_sha256"],
        M3=q["m3"],
        vault=q["export_manifest_sha256"],
        F2=q["f2"],
        foundation=c["foundation_registry_states"],
        coinbase=load(d / "spot.json"),
        vision=[
            dict(
                url=f"https://data.binance.vision/data/futures/um/daily/{k}/BTCUSDT/BTCUSDT-{k}-2026-11-04.zip",
                sha256=sha(d / (k + ".zip")),
                checksum_file_sha256=sha(d / (k + ".CHECKSUM")),
            )
            for k in ["trades", "aggTrades"]
        ],
    )


def freeze(d, stage):
    if stage == "micro":
        dump(P / "source_manifest.json", sources(d))
    files = [
        P / "design.json",
        P / "source_manifest.json",
        *sorted((P / "tools").glob("*.py")),
    ]
    dump(
        P / "receipts" / f"{stage}_freeze.json",
        dict(
            local_utc=datetime.now(timezone.utc).isoformat(),
            external_timestamp=False,
            stage=stage,
            hashes={f.relative_to(P).as_posix(): sha(f) for f in files},
        ),
    )


if __name__ == "__main__":
    freeze(Path(sys.argv[1]), sys.argv[2])
