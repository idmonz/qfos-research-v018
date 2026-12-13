"""Per mandate also take the earliest whole V3 root chain in the captured V4 inventory. QA only, no labels."""

from shared import *
import argparse, tarfile, subprocess, gzip, orjson
from collections import Counter
from tempfile import TemporaryDirectory
from export_research_vault import Capture, build_m3_export
from read_vault_inputs import REMOTE
from wire import classify
from vault_core import canonical, make_shards, read_shards


def first(d, lab):
    sys.path.insert(0, str(lab))
    import sync_m3_r2_catalog_v4 as v4

    with tarfile.open(d / "catalog.tar") as t:
        c = Capture(t)
        inv = load(P / "source_manifest.json")["M3_catalog"]
        check(
            hashlib.sha256(c.raw("m3_manifest_inventory.json")).hexdigest()
            == inv["manifest_list_sha256"],
            "inventory",
        )
        entries = []
        for i, (key, *_) in enumerate(json.loads(c.raw("m3_manifest_inventory.json"))):
            raw, _ = c.verified(f"catalog/{i:05d}.json", key)
            entries.append((key, json.loads(raw), raw))
        _, proofs = v4.evaluate_continuity(entries)
        versions = {k: m["schema"] for k, m, _ in entries}
        pin = []
        for p in proofs:
            item = p["current"]
            if not pin:
                if p["status"] == "ROOT_SNAPSHOT_ACCEPTED" and versions[
                    item["manifest_key"]
                ].endswith("/v3"):
                    pin.append(item)
            elif p["status"] == "BOUNDARY_CONTINUITY_PASS":
                pin.append(item)
            else:
                break
        check(
            len(pin) == 2 and all("/2026/08/17/" in r["batch_key"] for r in pin),
            "earliest V3 chain",
        )
        return pin


def acquire(d, pin, host, identity):
    # Reuse only the fixed object GET and LIST helpers. Restrict to the two pinned August objects plus manifests.
    src = (
        "PIN = "
        + repr(pin)
        + "\nMODE = 'm3'\n"
        + REMOTE.replace("2026/11/04", "2026/08/17")
    )
    cmd = [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=yes",
        "-o",
        "IdentitiesOnly=yes",
        "-i",
        identity,
        host,
        "sudo -n /bin/bash -c 'set -a; . /etc/qfos-m3.env; set +a; cd /opt/qfos_alpha_research_lab; export PYTHONPATH=scripts; exec .venv_m3/bin/python -B -'",
    ]
    with (d / "first.tar").open("xb") as f:
        subprocess.run(cmd, input=src.encode("ascii"), stdout=f, check=True)


def run(d, lab, host, identity):
    pin = first(d, lab)
    if host:
        acquire(d, pin, host, identity)
    from m3_r2_manifest_v3 import summarize_batch
    from sync_m3_r2_catalog_v4 import evaluate_continuity
    from sortedcontainers import SortedDict
    from wire import units

    with TemporaryDirectory(dir=d) as scratch, tarfile.open(d / "first.tar") as t:
        c = Capture(t)
        paths = []
        loaded = []
        counts = Counter()
        delay = []
        bid = SortedDict()
        ask = SortedDict()
        for i, item in enumerate(pin):
            raw, _ = c.verified(
                f"m3/{i}.manifest.json", item["manifest_key"], item["manifest_sha256"]
            )
            x = json.loads(raw)
            path = Path(scratch) / Path(item["batch_key"]).name
            c.verified(
                f"m3/{i}.jsonl.gz", item["batch_key"], item["batch_sha256"], path
            )
            check(path.stat().st_size == x["batch"]["bytes"], "length")
            y = summarize_batch(
                path,
                symbol="BTCUSDT",
                object_key=item["batch_key"],
                manifest_key=item["manifest_key"],
            )
            check(
                all(
                    y[k] == x[k]
                    for k in [
                        "schema",
                        "source",
                        "source_contract",
                        "batch",
                        "coverage",
                        "segments",
                    ]
                ),
                "V3",
            )
            paths.append(path)
            loaded.append((item["manifest_key"], x, raw))
            with gzip.open(path) as f:
                for line in f:
                    row = orjson.loads(line)
                    e = row.get("event", {})
                    if e:
                        delay.append(row["received_at_ms"] - e["E"])
                    if row["type"] == "trade":
                        counts[classify(e)] += 1
                    else:
                        counts[row["type"]] += 1
                        for side, updates in [
                            (bid, e.get("b", row.get("bids"))),
                            (ask, e.get("a", row.get("asks"))),
                        ]:
                            for px, sz in updates:
                                p = units(px, 100)
                                v = units(sz, 1000)
                                if v:
                                    side[p] = v
                                else:
                                    side.pop(p, None)
                        check(bid.peekitem(-1)[0] < ask.peekitem(0)[0], "crossed")
        accepted, proofs = evaluate_continuity(loaded)
        check(len(accepted) == 2 and [p["current"] for p in proofs] == pin, "V4")
        projected, info = build_m3_export(
            paths,
            [m for _, m, _ in loaded],
            pin,
            int(
                __import__("datetime")
                .datetime.fromisoformat(c.receipt["completed_at_utc"])
                .timestamp()
                * 1000
            ),
        )
        root = d / "early_projection"
        root.mkdir()
        lineage = [p["manifest_sha256"] for p in pin]
        shards = [
            make_shards(root, "Q20_EARLY", k, r, lineage)
            for k, r in zip(
                ["M3_RAW_PILOT", "M3_BOOK_CHECKPOINT", "M3_STATE_1M"], projected
            )
        ]
        exp = dict(authority=0, dataset_id="Q20_EARLY", datasets=shards)
        (root / "export_manifest.json").write_bytes(canonical(exp))
        dump(
            d / "early.json",
            dict(
                status="QA_ONLY",
                counts=dict(counts),
                max_rx_E_ms=max(delay),
                coverage=info,
                readback=read_shards(root, exp),
                proofs=[p["status"] for p in proofs],
                hashes=[
                    {k: p[k] for k in ["batch_sha256", "manifest_sha256"]} for p in pin
                ],
            ),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("d", type=Path)
    p.add_argument("lab", type=Path)
    p.add_argument("--host")
    p.add_argument("--identity")
    run(**vars(p.parse_args()))
