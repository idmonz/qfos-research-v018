"""Verify sealed aggregate artifact and optional private evidence without trading authority."""

from shared import *
import csv, argparse, subprocess


def verify(d=None):
    subprocess.run(
        [sys.executable, "-B", str(Q / "tools/verify_v019.py"), str(B)], check=True
    )
    seal = "PACKAGE_SHA256_v020_OVERLAY.json"
    files = {
        f.relative_to(P).as_posix(): sha(f)
        for f in P.rglob("*")
        if f.is_file() and f.name != seal and "__pycache__" not in f.parts
    }
    check(load(P / seal) == files, "overlay inventory")
    check(
        all(Path(f).suffix in [".py", ".csv", ".md", ".json", ".txt"] for f in files),
        "payload",
    )
    acc = load(P / "Q20_ACCEPTANCE.json")
    check(
        acc["authority"] == load(P / "design.json")["authority"] == 0
        and not any(
            acc[k]
            for k in [
                "live",
                "testnet",
                "pool",
                "formal_T1",
                "promotions",
                "execution_authority",
            ]
        ),
        "authority",
    )
    for f in (P / "receipts").glob("*_freeze.json"):
        check(all(files[k] == v for k, v in load(f)["hashes"].items()), "frozen code")

    def read(k):
        with (P / k).open(encoding="utf8", newline="") as f:
            return list(csv.DictReader(f))

    pairs = read("comparison.csv")
    trials = read("trial_registry_delta.csv")
    check(
        len(pairs) == 665 and min(float(r["holm"]) for r in pairs) > 0.05, "contrasts"
    )
    check(
        len(trials) == len(set(r["trial_id"] for r in trials)) == 876
        and all(r["authority"] == "0" for r in trials),
        "registry",
    )
    check(
        len(read("micro.csv")) == 64
        and len(read("metrics.csv")) == 80
        and len(read("carry.csv")) == 4,
        "cells",
    )
    for k, v in load(P / "receipts/replication.json")["repeat"].items():
        check(files.get(k, files.get("receipts/" + k)) == v, "replication")
    if d:
        for k, v in load(P / "receipts/private_hashes.json").items():
            check(
                (d / k).stat().st_size == v["bytes"] and sha(d / k) == v["sha256"],
                "private artifact " + k,
            )
        from vault_core import read_shards

        for k in ["rebuilt", "early_projection"]:
            read_shards(d / k, load(d / k / "export_manifest.json"))
    print(
        json.dumps(
            dict(
                status="PASS",
                Q20_files=len(files) + 1,
                authority=0,
                private_evidence=bool(d),
                registry=len(trials),
                seal=sha(P / seal),
            )
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--private", type=Path)
    verify(p.parse_args().private)
